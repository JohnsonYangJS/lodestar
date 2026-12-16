"""把各层信号拼成可解释的综合信任报告。"""

from __future__ import annotations

from .models import (
    NOT_TESTED, AgentRecord, ProbeResult, ReputationSummary, TrustReport,
    VerificationResult,
)

WEIGHTS = {
    "signature": 0.20,
    "conformance": 0.15,
    "task_conformance": 0.25,
    "reputation": 0.25,
    "healthy": 0.15,
}


def composite_score(
    verification: VerificationResult | None,
    probe: ProbeResult | None,
    reputation: ReputationSummary | None,
) -> tuple[float | None, list[str]]:
    parts: list[tuple[str, float, float]] = []  # (name, weight, value 0..1)
    missing: list[str] = []

    if verification is None:
        missing.append("签名核验未执行")
    else:
        parts.append(("signature", WEIGHTS["signature"],
                      1.0 if verification.status == "verified" else 0.0))

    if probe is None:
        missing.append("探测未执行")
    else:
        if not probe.conformance_tested:
            missing.append("结构合规未核（摄取失败）")
        else:
            parts.append(("conformance", WEIGHTS["conformance"],
                          1.0 if probe.conformance else 0.0))
        if probe.task_category == NOT_TESTED:
            # 只读检查第三方时没有真实调用，不把「未测」当 0 分惩罚
            missing.append("任务应答未测（第三方只读检查）")
        else:
            parts.append(("task_conformance", WEIGHTS["task_conformance"],
                          1.0 if probe.task_conformance else 0.0))
        parts.append(("healthy", WEIGHTS["healthy"],
                      1.0 if probe.is_healthy else 0.0))

    if not reputation or reputation.count == 0:
        missing.append("无信誉记录")
    else:
        parts.append(("reputation", WEIGHTS["reputation"],
                      (reputation.adjusted or 0.0) / 5.0))

    if not parts:
        return None, ["所有信号均缺失 -> 综合分为「未知」，不伪造 0 分"]

    total_w = sum(w for _, w, _ in parts)
    score = sum(w * v for _, w, v in parts) / total_w * 100.0
    reasons = [f"{name}={v:.2f}(权重{w:.2f})" for name, w, v in parts]
    reasons.append(f"有效权重覆盖 {total_w:.2f}/{sum(WEIGHTS.values()):.2f}")
    if missing:
        reasons.append("缺失: " + "、".join(missing))
    reasons.append("说明: 验签通过不代表组织身份属实或输出可靠")
    return round(score, 1), reasons


def build_report(
    record: AgentRecord,
    verification: VerificationResult | None = None,
    probe: ProbeResult | None = None,
    reputation: ReputationSummary | None = None,
) -> TrustReport:
    score, reasons = composite_score(verification, probe, reputation)
    return TrustReport(
        record=record,
        verification=verification,
        probe=probe,
        reputation=reputation,
        composite=score,
        reasons=reasons,
    )
