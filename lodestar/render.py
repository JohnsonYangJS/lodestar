"""呈现层：把信任信号渲染成人一眼能看懂的摘要与离线 HTML 报告。

本模块只做「呈现」，不改动任何信号、权重或分数：
- 四态 好 / 需留意 / 差 / 未知；「未知」用独立文案与样式（灰、虚线边框、? 前缀），
  绝不伪装成 0 分或「差」。
- 执行端（source=exec）不是 A2A 对象，A2A 综合分对其不适用，显示「未知（非 A2A）」。
- 呈现内容不含本机绝对路径、凭据或任何外部资源引用。
"""

from __future__ import annotations

import html
import unicodedata
from datetime import datetime, timezone
from typing import Any

from .auth import AuthInfo, extract_auth
from .models import (
    NOT_TESTED, AgentRecord, ProbeResult, ReputationSummary, VerificationResult,
)

BOUNDARY = (
    "信任边界：这是接入前判断依据、不是安全背书，不替你做接入决策；"
    "验签通过 ≠ 组织身份属实（本工具不核验密钥归属）≠ 输出可靠；"
    "信号缺失给「未知」不给 0 分，综合分必须与证据覆盖一起读、覆盖不足不等于对象差；"
    "鉴权一栏是卡片声明/自述的摘录、本工具不实测鉴权；"
    "执行端存活「未知」表示无可判定接口，不是「死」。"
    "研究预览、本地优先，这是信任工具箱，不是门户。"
)

MARKS = {"good": "✓", "warn": "!", "bad": "✗", "unknown": "?"}


def _cell(state: str, text: str) -> dict[str, str]:
    return {"state": state, "text": text}


def mark(cell: dict[str, str]) -> str:
    return MARKS.get(cell.get("state", "unknown"), "?")


def verification_cell(v: VerificationResult | None) -> dict[str, str]:
    status = v.status if v else None
    table = {
        "verified": ("good", "已验签"),
        "unsigned": ("unknown", "未签名"),
        "no_key": ("unknown", "无公钥"),
        "error": ("unknown", "验签错误"),
        "failed": ("bad", "验签失败"),
    }
    state, text = table.get(status or "", ("unknown", "未核签"))
    return _cell(state, text)


def health_cell(probe: ProbeResult | None) -> dict[str, str]:
    if probe is None:
        return _cell("unknown", "未探测")
    if probe.is_healthy and probe.task_conformance:
        return _cell("good", "可达 · 任务正常")
    if probe.is_healthy and probe.task_category == NOT_TESTED:
        return _cell("warn", "卡片可达（任务未测）")
    if probe.is_healthy:
        return _cell("bad", f"可达·失败{probe.task_category}")
    return _cell("bad", "不可达")


def conformance_cell(probe: ProbeResult | None) -> dict[str, str]:
    if probe is None or not probe.conformance_tested:
        return _cell("unknown", "未核")
    return _cell("good" if probe.conformance else "bad",
                 "通过" if probe.conformance else "不通过")


def task_cell(probe: ProbeResult | None) -> dict[str, str]:
    if probe is None:
        return _cell("unknown", "未探测")
    if probe.task_category == NOT_TESTED:
        return _cell("unknown", "未测（只读）")
    if probe.task_conformance:
        return _cell("good", "正常")
    cat = probe.task_category or "异常"
    return _cell("bad", f"异常({cat})")


def alive_cell(alive: bool | None) -> dict[str, str]:
    if alive is True:
        return _cell("good", "存活（ACP 握手）")
    if alive is False:
        return _cell("bad", "探测失败")
    return _cell("unknown", "未知（无接口）")


def reputation_cell(rep: ReputationSummary | None) -> dict[str, str]:
    if not rep or not rep.count:
        return _cell("unknown", "无记录")
    value = rep.adjusted if rep.adjusted is not None else rep.mean
    if value is None:
        return _cell("unknown", "无记录")
    state = "good" if value >= 3.5 else "bad" if value <= 2.5 else "warn"
    return _cell(state, f"{value:.1f}/5({rep.count}条)")


def provider_text(record: AgentRecord) -> str:
    """声明的提供方（只取组织名，不带 URL，保证 HTML 离线无外部链接）。"""
    org = (record.provider or {}).get("organization", "")
    return org.strip() or "未声明"


def identity_cell() -> dict[str, str]:
    """密钥归属 / 域名绑定：本工具不核验，永远如实标为未知。"""
    return _cell("unknown", "未核验")


def auth_cell(info: AuthInfo) -> dict[str, str]:
    """鉴权一栏：只呈现卡片声明/自述，本工具不实测，未声明即如实标注。"""
    if info.declared and info.schemes:
        shown = "、".join(info.schemes[:3])
        if len(info.schemes) > 3:
            shown += f" 等{len(info.schemes)}项"
        return _cell("warn", f"{shown}（卡片声明）")
    return _cell("unknown", "未声明（卡片自述）")


def composite_cell(record: AgentRecord, composite: float | None,
                   coverage: float = 1.0) -> dict[str, str]:
    if record.source == "exec":
        return _cell("unknown", "未知（非 A2A）")
    if composite is None:
        return _cell("unknown", "未知（证据不足）")
    # 证据覆盖不足时按「未知」呈现：低分可能只是证据少，不等于对象差。
    if coverage < 0.6:
        return _cell("unknown", f"{composite:.0f}/100 · 证据覆盖{coverage:.0%}")
    state = "good" if composite >= 70 else "bad" if composite < 40 else "warn"
    return _cell(state, f"{composite:.0f}/100 · 覆盖{coverage:.0%}")


def build_row(
    record: AgentRecord,
    *,
    verification: VerificationResult | None = None,
    probe: ProbeResult | None = None,
    reputation: ReputationSummary | None = None,
    exec_alive: bool | None = None,
    composite: float | None = None,
    coverage: float = 1.0,
    reasons: list[str] | None = None,
) -> dict[str, Any]:
    """把一个 Agent 的各层信号整理成呈现用的一行（纯函数）。"""
    is_exec = record.source == "exec"
    auth = extract_auth(record)  # 只读摘录，不联网、不读凭据
    if is_exec:
        health = alive_cell(exec_alive)
        conf = _cell("unknown", "不适用")
        task = _cell("unknown", "不适用")
        why = list(reasons or []) or ["执行端非 A2A 服务，A2A 信号与综合分不适用"]
    else:
        health = health_cell(probe)
        conf = conformance_cell(probe)
        task = task_cell(probe)
        why = list(reasons or [])
    return {
        "id": record.id,
        "name": record.name,
        "source": record.source,
        "provider": provider_text(record),      # 卡片自述的提供方（未做外部身份核验）
        "identity": identity_cell(),            # 密钥归属：本工具不核验，恒为未知
        "verify": verification_cell(verification),
        "auth": auth_cell(auth),                # 卡片声明/自述，非工具实测
        "auth_notes": auth.notes,               # 凭据保管线索（卡片自述）
        "health": health,
        "conformance": conf,
        "task": task,
        "reputation": reputation_cell(reputation),
        "composite": composite_cell(record, composite, coverage),
        "why": why,
    }


# ------------------------------- 终端呈现 -------------------------------

TABLE_COLUMNS = [
    ("Agent", "name", 22),
    ("来源", "source", 6),
    ("身份归属", "identity", 12),
    ("签名", "verify", 10),
    ("鉴权", "auth", 22),
    ("存活", "health", 18),
    ("合规", "conformance", 8),
    ("任务应答", "task", 15),
    ("信誉", "reputation", 15),
    ("综合分", "composite", 24),
]


def _display_width(s: str) -> int:
    return sum(2 if unicodedata.east_asian_width(c) in ("W", "F") else 1 for c in s)


def _pad(s: str, width: int) -> str:
    if _display_width(s) <= width:
        return s + " " * (width - _display_width(s))
    out = ""
    for c in s:
        if _display_width(out + c) > width - 1:
            break
        out += c
    return out + "…" + " " * max(0, width - _display_width(out + "…"))


def _value(row: dict[str, Any], key: str) -> str:
    v = row.get(key, "")
    if isinstance(v, dict):
        return f"{mark(v)} {v['text']}"
    return str(v)


def render_table(rows: list[dict[str, Any]]) -> str:
    """结论摘要表：每个 Agent 一行，十秒内看出可信 / 不可信 / 未知。"""
    header = "  ".join(_pad(h, w) for h, _, w in TABLE_COLUMNS)
    rule = "  ".join("-" * w for _, _, w in TABLE_COLUMNS)
    lines = [header, rule]
    for row in rows:
        lines.append("  ".join(_pad(_value(row, k), w) for _, k, w in TABLE_COLUMNS))
    return "\n".join(lines)


def render_report_text(row: dict[str, Any], *, verbose: bool = False) -> str:
    """接入前判断报告：给「要不要接入这个第三方」提供依据，结论在前、边界附末尾。"""
    lines = [
        f"接入前判断 · {row['name']}",
        f"声明提供方（卡片自述，未做外部身份核验）: {row.get('provider', '未声明')}",
        f"来源 {row['source']}   id {row['id']}",
        "",
    ]
    for label, key in (
        ("身份归属", "identity"), ("签名", "verify"), ("鉴权", "auth"),
        ("存活", "health"), ("结构合规", "conformance"), ("任务应答", "task"),
        ("信誉", "reputation"), ("综合分", "composite"),
    ):
        cell = row[key]
        lines.append(f"{_pad(label, 10)}{mark(cell)} {cell['text']}")
    if row.get("auth_notes"):
        lines.append("")
        lines.append("凭据保管（卡片自述，本工具未实测、未读取凭据）：")
        for note in row["auth_notes"]:
            lines.append(f"  - {note}")
    if row.get("why"):
        lines.append("")
        lines.append("判定依据：" + "；".join(row["why"]))
    if verbose:
        lines.append("")
        lines.append("提示：完整原始信号用 --json 查看。")
    lines += ["", BOUNDARY]
    return "\n".join(lines)


# ------------------------------- HTML 呈现 -------------------------------

_HTML_CSS = """
:root{color-scheme:dark}
*{box-sizing:border-box}
body{margin:0;background:#0e0e12;color:#e8e8ef;
  font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif;
  line-height:1.6}
.wrap{max-width:1180px;margin:0 auto;padding:40px 24px 64px}
h1{font-size:30px;margin:0 0 8px;font-weight:700}
.brand{color:#b48cf2}
.sub{color:#9a9aa8;margin:0 0 28px;font-size:14px}
.note{background:#17171f;border:1px solid #2a2a36;border-radius:10px;
  padding:12px 16px;font-size:13px;color:#b9b9c6;margin-bottom:24px}
table{width:100%;border-collapse:collapse;font-size:13px}
th,td{text-align:left;padding:12px 10px;border-bottom:1px solid #262630;vertical-align:top}
th{color:#8f8f9c;font-weight:600;font-size:12px;letter-spacing:.04em}
tbody tr:hover{background:#15151d}
.pill{display:inline-block;padding:2px 9px;border-radius:999px;font-size:12px;
  border:1px solid;white-space:nowrap}
.good{color:#7ee2a8;border-color:#2e7d52;background:#10251a}
.warn{color:#f0c674;border-color:#8a6d2f;background:#241f12}
.bad{color:#ff9a9a;border-color:#8a3b3b;background:#281414}
.unknown{color:#cfcfe0;border-color:#72727f;border-style:dashed;background:#1b1b22}
details{margin-top:6px;font-size:12px;color:#9a9aa8}
summary{cursor:pointer}
details ul{margin:6px 0 0;padding-left:18px}
footer{margin-top:36px;padding:18px 20px;border:1px solid #33333f;border-radius:10px;
  background:#15151d;color:#c7c7d2;font-size:13px}
.meta{margin-top:10px;color:#6f6f7d;font-size:12px}
"""


def render_html(rows: list[dict[str, Any]], generated_at: str | None = None) -> str:
    """单文件、可离线打开的 HTML 报告，不引用任何外部资源。"""
    ts = generated_at or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    out: list[str] = [
        "<!doctype html><html lang=\"zh-CN\"><head><meta charset=\"utf-8\">",
        "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">",
        "<title>lodestar 信任报告</title><style>", _HTML_CSS, "</style></head><body>",
        "<div class=\"wrap\">",
        "<h1><span class=\"brand\">lodestar</span> 接入前判断报告</h1>",
        f"<p class=\"sub\">生成时间 {html.escape(ts)} · 本地生成 · 研究预览</p>",
        "<div class=\"note\">用途：给「要不要接入这个第三方 Agent」提供依据，不是安全背书。"
        "✓ 可信迹象 · ! 需留意 · ✗ 异常 · ? 未知（灰底虚线，区别于「差」）。"
        "身份归属一栏恒为「未核验」——本工具不证明密钥属于声明的组织。"
        "鉴权一栏是卡片声明/自述的摘录、本工具不实测；综合分必须与证据覆盖一起读，覆盖不足不等于对象差。"
        "原始 JSON 未展示，可用 --json 查看。</div>",
        "<table><thead><tr>",
    ]
    for h, _, _ in TABLE_COLUMNS:
        out.append(f"<th>{html.escape(h)}</th>")
    out.append("</tr></thead><tbody>")
    for row in rows:
        out.append("<tr>")
        out.append(f"<td>{html.escape(str(row['name']))}<br>"
                   f"<span style=\"color:#6f6f7d;font-size:11px\">{html.escape(str(row['id']))}</span><br>"
                   f"<span style=\"color:#6f6f7d;font-size:11px\">提供方（自述）{html.escape(str(row.get('provider', '未声明')))}</span></td>")
        out.append(f"<td>{html.escape(str(row['source']))}</td>")
        for _, key, _ in TABLE_COLUMNS[2:]:
            cell = row[key]
            cls = html.escape(cell["state"])
            out.append(f"<td><span class=\"pill {cls}\">{mark(cell)} "
                       f"{html.escape(cell['text'])}</span>")
            if key == "health" and row.get("why"):
                out.append("<details><summary>判定依据</summary><ul>")
                for reason in row["why"]:
                    out.append(f"<li>{html.escape(str(reason))}</li>")
                out.append("</ul></details>")
            if key == "auth" and row.get("auth_notes"):
                out.append("<details><summary>凭据保管（卡片自述）</summary><ul>")
                for note in row["auth_notes"]:
                    out.append(f"<li>{html.escape(str(note))}</li>")
                out.append("</ul></details>")
            out.append("</td>")
        out.append("</tr>")
    out += [
        "</tbody></table>",
        f"<footer>{html.escape(BOUNDARY)}</footer>",
        "<div class=\"meta\">lodestar · 厂商中立、可自建的 Agent 发现与信任工具箱（MVP）</div>",
        "</div></body></html>",
    ]
    return "\n".join(out)
