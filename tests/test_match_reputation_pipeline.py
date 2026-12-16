from pathlib import Path

from lodestar.ingest import ingest
from lodestar.match import search
from lodestar.models import NOT_TESTED, ProbeResult, ReputationEvent, VerificationResult
from lodestar.pipeline import composite_score
from lodestar.reputation import summarize

ROOT = Path(__file__).resolve().parent.parent
CARDS = ROOT / "samples/agent-cards"


def _records():
    return [
        ingest(str(CARDS / n))
        for n in ("weather.json", "translation.json", "legal.json", "finance.json")
    ]


def test_search_chinese():
    hits = search(_records(), "合同审查", top_k=3)
    assert hits[0][0].name == "Legal Contract Agent"


def test_search_english():
    hits = search(_records(), "weather forecast", top_k=3)
    assert hits[0][0].name == "Weather Agent"


def test_reputation_summary():
    events = [
        ReputationEvent(ts="", subject="x", rating=5, reviewer="a", kind="usage"),
        ReputationEvent(ts="", subject="x", rating=4, reviewer="b", kind="usage"),
        ReputationEvent(ts="", subject="y", rating=1, reviewer="c", kind="usage"),
    ]
    s = summarize(events, "x")
    assert s.count == 2
    assert s.mean == 4.5
    assert s.adjusted is not None and 2.5 < s.adjusted < 4.5
    assert summarize(events, "z").count == 0


def test_composite_all_signals():
    v = VerificationResult(status="verified")
    p = ProbeResult(is_healthy=True, conformance=True, task_conformance=True,
                    task_category="WORKING")
    r = summarize([ReputationEvent(ts="", subject="x", rating=5,
                                   reviewer="a", kind="usage")], "x")
    score, reasons, coverage = composite_score(v, p, r)
    assert score is not None and 85 < score <= 100
    assert coverage == 1.0
    assert any("验签通过不代表组织身份属实" in x for x in reasons)


def test_composite_unknown():
    score, reasons, coverage = composite_score(None, None, None)
    assert score is None
    assert coverage == 0.0
    assert any("未知" in x for x in reasons)


def test_composite_skips_unchecked_conformance():
    v = VerificationResult(status="verified")
    p = ProbeResult(is_healthy=False, conformance=False, conformance_tested=False,
                    task_category=NOT_TESTED)
    score, reasons, coverage = composite_score(v, p, None)
    assert score is not None
    assert any("结构合规未核" in x for x in reasons)
    assert not any(x.startswith("conformance=") for x in reasons)


def test_composite_skips_untested_task_weight():
    v = VerificationResult(status="verified")
    p = ProbeResult(is_healthy=True, conformance=True, task_category=NOT_TESTED)
    score, reasons, coverage = composite_score(v, p, None)
    # 未测任务不进分子也不进覆盖：已测=签名0.20+合规0.15+存活0.15=0.50，
    # 分母固定为 1.00 -> 50/100、覆盖 50%（不再归一化成 100）。
    assert score == 50.0
    assert coverage == 0.5
    assert any("任务应答未测" in x for x in reasons)


def test_unsigned_is_unknown_not_zero_and_no_longer_sixty():
    """回归：未签名 + 合规 + 可达（任务未测、无信誉）的陌生卡片不得再得 60/100。

    对应 2026-12-16 实测的 AI SENSE 卡片形态：未签名被当作「未知」而非测得 0 分，
    且不进分子/覆盖；已测只有 合规0.15 + 存活0.15 = 0.30 -> 30/100、覆盖 30%。
    """
    v = VerificationResult(status="unsigned")
    p = ProbeResult(is_healthy=True, conformance=True, task_category=NOT_TESTED)
    score, reasons, coverage = composite_score(v, p, None)
    assert score == 30.0
    assert coverage == 0.3
    assert not any(x.startswith("signature=") for x in reasons)  # 未签名不进分子
    assert any("未签名" in x for x in reasons)
    assert any("证据覆盖 30%" in x for x in reasons)


def test_failed_signature_is_a_measured_negative():
    """验签失败是实测否定信号，按 0 计入分子（区别于未签名的未知）。"""
    v = VerificationResult(status="failed")
    p = ProbeResult(is_healthy=True, conformance=True, task_category=NOT_TESTED)
    score, reasons, coverage = composite_score(v, p, None)
    assert any(x.startswith("signature=") for x in reasons)
    assert coverage == 0.5  # 签名权重 0.20 计入已测覆盖，但值为 0

