"""执行端适配器：把本机真实执行工具接进 loadstar 的发现/信任管线。

这五个端（codex / WorkBuddy / mac dsh / ecs openclaw / minimax code）都是
*执行端*，不是 A2A 服务：它们不发布 Agent Card，也没有 A2A HTTP 端点。
原有的摄取层（只认 agent-card.json / MCP server.json / OASF）因此对它们
0/5 有原生来源。本模块不伪造卡片，而是：

1. 用只读命令（--help / --version / health / ACP initialize 握手）观察每个端
   真实暴露了什么，归一化成 source="exec" 的 AgentRecord，让它们能进 store、
   search、report；
2. 用真实的 ACP initialize 握手给出存活信号（ExecProbeResult），
   与 A2A 的 is_healthy 区分开，避免「活着但不是 A2A」被误判成死。

严格的安全边界（与 evidence/real-endpoints-2026-12-16 一致）：
- 不读、不打印、不外发任何 token / 密钥 / 凭据内容；不登录任何账号。
- 只做 ACP 协议握手（initialize），不发送模型提示、不产生调用费用。
- stderr 一律丢弃，避免日志文本夹带凭据；只取 stdout 首行等公开字段。
- 全部为本地命令 / 本地端口，不接任何外部或付费服务。
"""

from __future__ import annotations

import glob
import json
import select
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any

from .models import AgentRecord, ExecProbeResult, Skill, utcnow

# 只取公开的非敏感字段；ACP initialize 的业务数据不进入记录。
_HELP_LINES = 12
_ACP_INIT = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": 1,
        "clientInfo": {"name": "loadstar", "version": "0.1"},
        "clientCapabilities": {},
    },
}


def _resolve(primary: str, patterns: list[str]) -> str | None:
    """解析可执行文件绝对路径：先看固定路径，再 glob，最后 PATH。"""
    p = Path(primary).expanduser()
    if p.exists():
        return str(p)
    for pat in patterns:
        hits = sorted(glob.glob(str(Path(pat).expanduser())))
        if hits:
            return hits[0]
    found = shutil.which(primary)
    return found


def _run_help(cmd: list[str], timeout: int = 15) -> str:
    """执行只读的 --help / --version，返回 stdout 的前若干行（公开文本）。"""
    try:
        out = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout, check=False,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return ""
    lines = [ln.rstrip() for ln in out.stdout.splitlines() if ln.strip()]
    return "\n".join(lines[:_HELP_LINES])


def acp_handshake(cmd: list[str], timeout: int = 20) -> dict[str, Any]:
    """真实 ACP initialize 握手；只抽取非敏感协议字段。

    ACP server 答完 initialize 后不会自行退出（会等后续会话消息），所以读到
    第一个合法 result 就终止进程。stderr 直接丢弃。
    """
    out: dict[str, Any] = {"command": " ".join(cmd)}
    t0 = time.monotonic()
    proc: subprocess.Popen[str] | None = None
    try:
        proc = subprocess.Popen(
            cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True, bufsize=1,
        )
        assert proc.stdin is not None and proc.stdout is not None
        proc.stdin.write(json.dumps(_ACP_INIT) + "\n")
        proc.stdin.flush()
        deadline = time.monotonic() + timeout
        first: dict[str, Any] | None = None
        while time.monotonic() < deadline:
            ready, _, _ = select.select([proc.stdout], [], [], 0.5)
            if not ready:
                continue
            line = proc.stdout.readline()
            if not line:
                break
            line = line.strip()
            if not line.startswith("{"):
                continue
            try:
                cand = json.loads(line)
            except json.JSONDecodeError:
                continue
            if cand.get("id") == 1 and "result" in cand:
                first = cand
                break
        out["latency_ms"] = int((time.monotonic() - t0) * 1000)
        if first:
            res = first.get("result", {}) or {}
            info = res.get("agentInfo", {}) or {}
            out.update({
                "alive": True,
                "protocolVersion": res.get("protocolVersion"),
                "name": info.get("name"),
                "title": info.get("title"),
                "version": info.get("version"),
                "capability_keys": sorted((res.get("agentCapabilities") or {}).keys()),
            })
        else:
            out.update({"alive": False, "note": f"超时 {timeout}s 内未收到 initialize 应答"})
    except (FileNotFoundError, OSError):
        out.update({"alive": False, "note": "命令不存在", "latency_ms": -1})
    finally:
        if proc is not None:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=3)
    return out


def _openclaw_health(cmd: str | None, timeout: int = 15) -> dict[str, Any]:
    """只记录 openclaw health 的退出码与是否出现 ok，不保存完整输出。"""
    if not cmd:
        return {"ran": False, "ok": False}
    try:
        out = subprocess.run(
            [cmd, "health"], capture_output=True, text=True, timeout=timeout, check=False,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return {"ran": True, "ok": False}
    return {"ran": True, "ok": out.returncode == 0 and "ok" in out.stdout.lower()}


# 五个真实端的注册表：路径解析规则 + 是否有 ACP 接口。全部本机、只读。
_REGISTRY: list[dict[str, Any]] = [
    {
        "key": "codex",
        "label": "Codex CLI",
        "primary": "~/.nvm/versions/node/v24.11.1/bin/codex",
        "patterns": ["~/.nvm/versions/node/*/bin/codex"],
        "acp": False,
    },
    {
        "key": "workbuddy",
        "label": "WorkBuddy",
        "primary": "/Applications/WorkBuddy.app",
        "patterns": [],
        "acp": False,
    },
    {
        "key": "mac-dsh",
        "label": "mac dsh (DeepSeek Harness)",
        "primary": "~/.local/share/dsh/bin/dsh-mac",
        "patterns": ["~/.local/share/dsh/bin/dsh-mac"],
        "acp": False,
    },
    {
        "key": "ecs-openclaw",
        "label": "ECS OpenClaw",
        "primary": "~/.nvm/versions/node/v24.11.1/bin/openclaw",
        "patterns": ["~/.nvm/versions/node/*/bin/openclaw"],
        "acp": True,
    },
    {
        "key": "minimax-code",
        "label": "MiniMax Code",
        "primary": "~/.minimax-code/bin/mcode",
        "patterns": ["~/.minimax-code/bin/mcode"],
        "acp": True,
    },
]


def observe(spec: dict[str, Any]) -> dict[str, Any]:
    """对一个真实端做只读观察，返回非敏感的观测事实。"""
    path = _resolve(spec["primary"], spec["patterns"])
    obs: dict[str, Any] = {
        "key": spec["key"],
        "label": spec["label"],
        "resolved_path": path,
        "observed_at": utcnow(),
        "kind": "executable" if path else "missing",
    }
    key = spec["key"]
    if path and key == "workbuddy":
        # GUI 应用：只取版本，不驱动。
        try:
            out = subprocess.run(
                ["/usr/libexec/PlistBuddy", "-c", "Print :CFBundleShortVersionString",
                 str(Path(path) / "Contents/Info.plist")],
                capture_output=True, text=True, timeout=15, check=False,
            )
            obs["version"] = out.stdout.strip() if out.returncode == 0 else ""
        except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
            obs["version"] = ""
        obs["a2a"] = False
        obs["note"] = "GUI 桌面应用，无可驱动的 CLI/ACP/A2A；不登录、不驱动"
    elif path:
        help_text = _run_help([path, "--help"])
        version_text = _run_help([path, "--version"])
        obs["help_head"] = help_text
        obs["version_head"] = version_text.splitlines()[0] if version_text else ""
        obs["a2a"] = False
        if spec["acp"]:
            obs["acp"] = acp_handshake([path, "acp"])
        if key == "ecs-openclaw":
            obs["health"] = _openclaw_health(path)
    else:
        obs["note"] = "未解析到可执行文件"
    return obs


def build_record(obs: dict[str, Any]) -> AgentRecord:
    """把只读观测转成 source=exec 的 AgentRecord（纯函数，不碰凭据）。"""
    key = obs["key"]
    acp = obs.get("acp") or {}
    alive = acp.get("alive") is True
    name = (acp.get("title") or acp.get("name") or obs.get("label") or key)
    version = (acp.get("version") or obs.get("version_head") or obs.get("version") or "")

    # skills 用观察到的能力/接口名，如实标注是 capability 而非 A2A skill。
    skill_names: list[str] = []
    if alive and acp.get("capability_keys"):
        skill_names = [f"acp:{c}" for c in acp["capability_keys"]]
    head = obs.get("help_head", "")
    if not skill_names and head:
        # 从帮助首块里抽出子命令名，作为「暴露的命令面」证据。
        for line in head.splitlines():
            s = line.strip()
            if s and not s.startswith(("-", "Usage", "Commands", "Options")) and len(s) < 40:
                skill_names.append(s)
    skills = [Skill(id=s, name=s, tags=["observed"]) for s in skill_names[:12]]

    endpoints: list[str] = []
    if key == "ecs-openclaw":
        endpoints.append("stdio://openclaw-acp")
        if obs.get("health", {}).get("ok"):
            endpoints.append("ws://127.0.0.1:18789 (health=ok)")
    if alive:
        endpoints.append("stdio://acp")

    desc_bits = [f"本机真实执行端：{obs.get('label', key)}"]
    if alive:
        desc_bits.append(f"ACP initialize 握手应答（{acp.get('latency_ms', -1)}ms）")
    if obs.get("health", {}).get("ran"):
        desc_bits.append("openclaw health=" + ("ok" if obs["health"]["ok"] else "非 ok"))
    if not alive and not spec_has_acp(key):
        desc_bits.append("无 ACP 接口；未发现 A2A Agent Card")

    return AgentRecord(
        id=f"exec-{key}",
        source="exec",
        source_uri=obs.get("resolved_path") or key,
        name=str(name),
        description="；".join(desc_bits),
        provider={"organization": "", "url": ""},
        version=str(version),
        protocol_version="acp/1" if alive else "exec-cli",
        endpoints=endpoints,
        skills=skills,
        signatures=[],
        raw={"observed": obs},
    )


def spec_has_acp(key: str) -> bool:
    return any(s["key"] == key and s["acp"] for s in _REGISTRY)


def discover() -> list[AgentRecord]:
    """发现全部五个真实端，返回可直接写入 store 的 AgentRecord。"""
    return [build_record(observe(spec)) for spec in _REGISTRY]


def probe_exec(record: AgentRecord, timeout: int = 20) -> ExecProbeResult:
    """对 exec 记录做真实存活探测：优先 ACP initialize 握手。

    与 A2A 的 probe_record 分开：这里测的是「驱动时应答」的执行端存活，
    不是「卡片可达 + message/send」。无 ACP 接口的端返回 alive=None（无法判定），
    而不是 false（死），避免把「活着但非 A2A」或「无接口」误判成死。
    """
    obs = (record.raw or {}).get("observed", {})
    detail: list[str] = []
    method = "none"
    alive: bool | None = None
    latency = -1

    acp_cmd = None
    cached = obs.get("acp") or {}
    if cached.get("command"):
        acp_cmd = cached["command"].split(" ")
    else:
        path = obs.get("resolved_path")
        if path and spec_has_acp(obs.get("key", "")):
            acp_cmd = [path, "acp"]

    if acp_cmd:
        method = "acp-initialize"
        r = acp_handshake(acp_cmd, timeout=timeout)
        alive = r.get("alive")
        latency = int(r.get("latency_ms", -1))
        detail.append(f"acp initialize: alive={alive}, latency={latency}ms")
        if r.get("title") or r.get("name"):
            detail.append(f"agentInfo: {r.get('title') or r.get('name')} {r.get('version', '')}".strip())
        if r.get("capability_keys"):
            detail.append("capabilities: " + ",".join(r["capability_keys"]))
        if r.get("note"):
            detail.append(r["note"])
    else:
        detail.append("无 ACP 接口：无法用请求/响应探针判定存活（alive=null，非 false）")
        if obs.get("health", {}).get("ran"):
            detail.append("openclaw health=" + ("ok（独立旁路信号）" if obs["health"]["ok"] else "非 ok"))

    return ExecProbeResult(
        endpoint=record.id,
        method=method,
        alive=alive,
        latency_ms=latency,
        details=detail,
    )
