"""统一数据模型：把 A2A Agent Card 与 MCP server.json 归一化到同一结构。"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# 任务应答未测（例如对第三方只做只读检查，不发送真实任务）。
# 与「任务失败」区分：未测不参与打分，呈现为「未知」而非 0 分。
NOT_TESTED = "NOT_TESTED"


@dataclass
class Skill:
    id: str
    name: str
    description: str = ""
    tags: list[str] = field(default_factory=list)

    def text(self) -> str:
        return " ".join([self.id, self.name, self.description, *self.tags])


@dataclass
class AgentRecord:
    id: str
    source: str                      # "a2a" | "mcp"
    source_uri: str                  # 本地路径或 URL
    name: str
    description: str
    provider: dict[str, str] = field(default_factory=dict)
    version: str = ""
    protocol_version: str = ""
    endpoints: list[str] = field(default_factory=list)
    skills: list[Skill] = field(default_factory=list)
    signatures: list[dict[str, Any]] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)
    ingested_at: str = field(default_factory=utcnow)

    def search_text(self) -> str:
        parts = [self.name, self.description]
        for s in self.skills:
            parts.append(s.text())
        return " ".join(p for p in parts if p)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        return d

    @staticmethod
    def from_dict(d: dict[str, Any]) -> "AgentRecord":
        skills = [Skill(**s) if isinstance(s, dict) else s for s in d.get("skills", [])]
        return AgentRecord(
            id=d["id"],
            source=d.get("source", ""),
            source_uri=d.get("source_uri", ""),
            name=d.get("name", ""),
            description=d.get("description", ""),
            provider=d.get("provider", {}),
            version=d.get("version", ""),
            protocol_version=d.get("protocol_version", ""),
            endpoints=d.get("endpoints", []),
            skills=skills,
            signatures=d.get("signatures", []),
            raw=d.get("raw", {}),
            ingested_at=d.get("ingested_at", utcnow()),
        )


@dataclass
class VerificationResult:
    status: str                      # unsigned | verified | failed | no_key | error
    verified_count: int = 0
    details: list[str] = field(default_factory=list)
    note: str = (
        "JWS 仅证明卡片完整性与签名者持钥；不证明密钥属于 provider 声明的组织，"
        "也不证明 Agent 输出可靠。"
    )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ProbeResult:
    is_healthy: bool = False
    conformance: bool = False
    conformance_tested: bool = True     # False=摄取失败，结构未核（不是「不通过」）
    task_conformance: bool = False
    task_category: str = "NOT_PROBED"
    checked_at: str = field(default_factory=utcnow)
    latency_ms: int = -1
    details: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ExecProbeResult:
    """执行端的存活探测结果（ACP 视角，区别于 A2A 的 ProbeResult）。

    alive=None 表示「无可用接口、无法判定」，不是「死」；这样避免把
    「活着但只在被驱动时应答的执行端」误判成 false。
    """
    endpoint: str
    method: str = "none"              # acp-initialize | none
    alive: bool | None = None
    latency_ms: int = -1
    details: list[str] = field(default_factory=list)
    checked_at: str = field(default_factory=utcnow)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ReputationEvent:
    ts: str
    subject: str
    rating: int                      # 0..5
    reviewer: str
    note: str = ""
    task_ref: str = ""
    kind: str = "usage"              # usage | audit | self

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ReputationSummary:
    count: int = 0
    mean: float | None = None
    adjusted: float | None = None    # 带证据下限的贝叶斯式调整

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class TrustReport:
    record: AgentRecord
    verification: VerificationResult | None = None
    probe: ProbeResult | None = None
    reputation: ReputationSummary | None = None
    composite: float | None = None   # 0..100，信号缺失时为 None(未知)
    coverage: float = 0.0            # 已测权重 / 全部权重，0..1；与分数一起读
    reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "record": self.record.to_dict(),
            "verification": self.verification.to_dict() if self.verification else None,
            "probe": self.probe.to_dict() if self.probe else None,
            "reputation": self.reputation.to_dict() if self.reputation else None,
            "composite": self.composite,
            "coverage": self.coverage,
            "reasons": self.reasons,
        }
