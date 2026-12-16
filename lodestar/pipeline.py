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
TOTAL_WEIGHT = sum(WEIGHTS.values())  # 固定分母，避免「按已覆盖权重归一化」把证据不足洗成高分


def composite_score(
    verification: VerificationResult | None,
    probe: ProbeResult | None,
    reputation: ReputationSummary | None,
) -> tuple[float | None, list[str], float]:
    """综合分 = 已测信号加权和 / 全部权重；coverage = 已测权重 / 全部权重。

    未知/缺失信号（未签名、无公钥、验签错误、结构未核、任务未测、无信誉记录）
    一律不进分子、也不进 coverage——这与报告页脚「信号缺失给「未知」不给 0 分」
    保持一致。分数与证据覆盖必须一起读：分数低可能只是证据少，不等于对象差。

    返回 (score, reasons, coverage)；没有任何已测信号时 score 为 None、coverage 为 0。
    """
    parts: list[tuple[str, float, float]] = []  # (name, weight, value 0..1)
    unknown: list[str] = []  # 未知/缺失信号：只进说明，不进分子与 coverage

    # 签名：只有「verified / failed」是实测结论；unsigned/no_key/error 都是「未验」
    if verification is None:
        unknown.append("签名核验未执行")
    elif verification.status == "verified":
        parts.append(("signature", WEIGHTS["signature"], 1.0))
    elif verification.status == "failed":
        # 验签失败是实测的否定信号（卡片带签名但验不过），不是「缺失」
        parts.append(("signature", WEIGHTS["signature"], 0.0))
    else:
        label = {
            "unsigned": "未签名（卡片未声明 signature，非验签失败）",
            "no_key": "无公钥（未验）",
            "error": "验签错误（未验）",
        }.get(verification.status, verification.status)
        unknown.append(f"签名：{label}")

    if probe is None:
        unknown.append("探测未执行")
    else:
        if not probe.conformance_tested:
            unknown.append("结构合规未核（摄取失败）")
        else:
            parts.append(("conformance", WEIGHTS["conformance"],
                          1.0 if probe.conformance else 0.0))
        if probe.task_category == NOT_TESTED:
            # 只读检查第三方时没有真实调用，不把「未测」当 0 分惩罚
            unknown.append("任务应答未测（第三方只读检查）")
        else:
            parts.append(("task_conformance", WEIGHTS["task_conformance"],
                          1.0 if probe.task_conformance else 0.0))
        parts.append(("healthy", WEIGHTS["healthy"],
                      1.0 if probe.is_healthy else 0.0))

    if not reputation or reputation.count == 0:
        unknown.append("信誉无记录")
    else:
        parts.append(("reputation", WEIGHTS["reputation"],
                      (reputation.adjusted or 0.0) / 5.0))

    if not parts:
        return None, ["所有信号均缺失 -> 综合分为「未知」，不伪造 0 分"], 0.0

    numerator = sum(w * v for _, w, v in parts)
    covered = sum(w for _, w, _ in parts)
    score = numerator / TOTAL_WEIGHT * 100.0
    coverage = covered / TOTAL_WEIGHT
    reasons = [f"{name}={v:.2f}(权重{w:.2f})" for name, w, v in parts]
    reasons.append(
        f"证据覆盖 {coverage:.0%}（已测权重 {covered:.2f}/{TOTAL_WEIGHT:.2f}）")
    reasons.append(
        f"计分口径：分数 = 已测信号加权和 / 全部权重 {TOTAL_WEIGHT:.2f}；"
        "缺失信号既不进分子，也不进证据覆盖")
    if unknown:
        reasons.append("未知/缺失（不计分）: " + "、".join(unknown))
    reasons.append("说明: 验签通过不代表组织身份属实或输出可靠；综合分不是接入放行结论")
    return round(score, 1), reasons, round(coverage, 4)


def build_report(
    record: AgentRecord,
    verification: VerificationResult | None = None,
    probe: ProbeResult | None = None,
    reputation: ReputationSummary | None = None,
) -> TrustReport:
    score, reasons, coverage = composite_score(verification, probe, reputation)
    return TrustReport(
        record=record,
        verification=verification,
        probe=probe,
        reputation=reputation,
        composite=score,
        coverage=coverage,
        reasons=reasons,
    )
