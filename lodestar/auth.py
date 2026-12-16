"""鉴权信息提取层：只读地从卡片字段与描述中摘取鉴权方式、凭据保管线索。

严格区分两类来源，绝不混为一谈：
- 「卡片声明」：结构化字段 securitySchemes / security / authentication / auth，
  以及描述文字里自述的账号/密钥/令牌要求；
- 「工具实测」：本工具不测鉴权，鉴权一栏永远是摘录，不代表验证过。

未声明就是「未声明」，不推测成「无需鉴权」或「安全」。
本模块不发送任何网络请求，不读取任何凭据内容。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from .models import AgentRecord

AUTH_FIELDS = ("securitySchemes", "security", "authentication", "auth")

_SENT_SPLIT = re.compile(r"(?<=[。！？；;.!?])\s+|\n+|(?<=[。！？；;])")
_CRED_RE = re.compile(
    r"credential|secret|api[\s-]?key|token|password|private[\s-]?key|"
    r"no[\s-]?account|public by construction|"
    r"凭据|秘密|密钥|令牌|口令|无需账号|按设计公开|凭据保管",
    re.IGNORECASE,
)

_MAX_SCHEMES = 5
_MAX_NOTES = 5
_NOTE_CHARS = 120


@dataclass
class AuthInfo:
    schemes: list[str] = field(default_factory=list)   # 卡片声明的鉴权方式
    notes: list[str] = field(default_factory=list)     # 卡片自述的凭据保管线索
    declared: bool = False                              # 是否有结构化鉴权字段

    def to_dict(self) -> dict[str, Any]:
        return {"schemes": self.schemes, "notes": self.notes,
                "declared": self.declared}


def _scheme_labels(value: Any) -> list[str]:
    """把常见鉴权字段形态压成简短标签，便于放进表格单元格。"""
    out: list[str] = []
    if isinstance(value, dict):
        for name, spec in value.items():
            if isinstance(spec, dict):
                typ = spec.get("type") or spec.get("scheme") or ""
                out.append(f"{name}({typ})" if typ else str(name))
            elif spec not in (None, "", True, False):
                out.append(f"{name}={spec}")
            else:
                out.append(str(name))
    elif isinstance(value, list):
        for item in value:
            if isinstance(item, str) and item.strip():
                out.append(item.strip())
            elif isinstance(item, dict):
                label = (item.get("scheme") or item.get("name")
                         or item.get("type") or ",".join(str(k) for k in item))
                out.append(str(label))
    elif isinstance(value, str) and value.strip():
        out.append(value.strip())
    return out


def extract_auth(record: AgentRecord) -> AuthInfo:
    """从归一化记录里只读提取鉴权信息；不发请求、不读凭据内容。"""
    raw = record.raw or {}
    labels: list[str] = []
    for key in AUTH_FIELDS:
        value = raw.get(key)
        if value in (None, "", [], {}):
            continue
        labels.extend(_scheme_labels(value))

    seen: set[str] = set()
    schemes: list[str] = []
    for label in labels:
        if label not in seen:
            seen.add(label)
            schemes.append(label)

    notes: list[str] = []
    texts = [record.description or ""]
    texts.extend((getattr(s, "description", "") or "") for s in (record.skills or []))
    for text in texts:
        for sentence in _SENT_SPLIT.split(text):
            sentence = sentence.strip()
            if not sentence or not _CRED_RE.search(sentence):
                continue
            if len(sentence) > _NOTE_CHARS:
                sentence = sentence[:_NOTE_CHARS - 1].rstrip() + "…"
            if sentence not in notes:
                notes.append(sentence)

    return AuthInfo(schemes=schemes[:_MAX_SCHEMES],
                    notes=notes[:_MAX_NOTES],
                    declared=bool(schemes))
