"""主动探测层：三个独立信号（沿用社区 a2a-registry 的设计）。

- is_healthy       : GET 卡片地址可达且返回 JSON
- conformance      : 结构校验通过
- task_conformance : POST JSON-RPC message/send 得到合法应答（带分类）；
  passive=True 时跳过这一步，标为 NOT_TESTED——用于只读检查陌生第三方。
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

from .models import NOT_TESTED, AgentRecord, ProbeResult

USER_AGENT = "lodestar-probe/0.1"


def _classify_http_error(exc: Exception) -> str:
    if isinstance(exc, urllib.error.HTTPError):
        code = exc.code
        if code == 404:
            return "404"
        if code == 405:
            return "405"
        if code in (400, 401, 402, 403):
            return str(code)
        return "BAD_RESPONSE"
    if isinstance(exc, urllib.error.URLError):
        return "DNS"
    if isinstance(exc, TimeoutError):
        return "TIMEOUT"
    return "OTHER"


def probe_record(record: AgentRecord, card_uri: str | None = None,
                 timeout: int = 4, passive: bool = False) -> ProbeResult:
    """探测一个 Agent。

    passive=True 时只做只读检查（GET 卡片/描述地址 + 结构校验），
    绝不向声明的端点 POST 真实任务；任务应答如实标为「未测」。
    用于检查陌生的第三方 Agent——描述文件不可信，不执行其中任何指令。
    """
    result = ProbeResult()
    details = result.details

    # 1) is_healthy：GET 卡片来源
    target = card_uri or record.source_uri
    try:
        if target.startswith(("http://", "https://")):
            req = urllib.request.Request(target, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = resp.read().decode("utf-8")
                status = resp.status
            json.loads(body)
            result.is_healthy = status == 200
            details.append(f"is_healthy: HTTP {status}, JSON 可解析")
        else:
            # 本地文件：视为可达
            result.is_healthy = True
            details.append("is_healthy: 本地文件来源，跳过网络探测")
    except Exception as exc:  # noqa: BLE001
        details.append(f"is_healthy: 失败 ({_classify_http_error(exc)}): {exc}")

    # 2) conformance：结构校验
    from .validate import validate_record  # 局部导入避免循环
    ok, errs = validate_record(record)
    result.conformance = ok
    details.append("conformance: " + ("通过" if ok else "失败: " + "; ".join(errs)))

    # 3) 任务应答：第三方只读检查时不发送任何真实任务
    if passive:
        result.task_category = NOT_TESTED
        details.append("task_conformance: 未测（第三方只读检查，不发送真实任务）")
        return result

    # 4) task_conformance：真实 message/send（仅本地/mock 使用）
    if not record.endpoints:
        result.task_category = "NO_TRANSPORTS"
        details.append("task_conformance: NO_TRANSPORTS（无端点）")
        return result
    endpoint = record.endpoints[0]
    if not endpoint.startswith(("http://", "https://")):
        result.task_category = "NO_TRANSPORTS"
        details.append(f"task_conformance: NO_TRANSPORTS（非 HTTP 端点 {endpoint}）")
        return result

    payload = json.dumps({
        "jsonrpc": "2.0",
        "id": "probe-1",
        "method": "message/send",
        "params": {
            "message": {
                "role": "user",
                "parts": [{"kind": "text", "text": "ping"}],
                "messageId": "probe-msg-1",
            }
        },
    }).encode("utf-8")
    req = urllib.request.Request(
        endpoint,
        data=payload,
        headers={"Content-Type": "application/json", "User-Agent": USER_AGENT},
        method="POST",
    )
    try:
        import time
        t0 = time.monotonic()
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
        result.latency_ms = int((time.monotonic() - t0) * 1000)
        data: Any = json.loads(raw)
        if isinstance(data, dict) and ("result" in data or "error" not in data):
            result.task_conformance = True
            result.task_category = "WORKING"
            details.append("task_conformance: WORKING")
        else:
            result.task_category = "BAD_RESPONSE"
            details.append("task_conformance: BAD_RESPONSE")
    except urllib.error.HTTPError as exc:
        result.task_category = _classify_http_error(exc)
        details.append(f"task_conformance: {result.task_category} (HTTP {exc.code})")
    except json.JSONDecodeError:
        result.task_category = "BAD_JSON"
        details.append("task_conformance: BAD_JSON")
    except Exception as exc:  # noqa: BLE001
        result.task_category = _classify_http_error(exc)
        details.append(f"task_conformance: {result.task_category}: {exc}")
    return result
