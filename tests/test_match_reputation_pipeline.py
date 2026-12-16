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
    score, reasons = composite_score(v, p, r)
    assert score is not None and 85 < score <= 100
    assert any("验签通过不代表组织身份属实" in x for x in reasons)


def test_composite_unknown():
    score, reasons = composite_score(None, None, None)
    assert score is None
    assert any("未知" in x for x in reasons)


def test_composite_skips_unchecked_conformance():
    v = VerificationResult(status="verified")
    p = ProbeResult(is_healthy=False, conformance=False, conformance_tested=False,
                    task_category=NOT_TESTED)
    score, reasons = composite_score(v, p, None)
    assert score is not None
    assert any("结构合规未核" in x for x in reasons)
    assert not any(x.startswith("conformance=") for x in reasons)


def test_composite_skips_untested_task_weight():
    v = VerificationResult(status="verified")
    p = ProbeResult(is_healthy=True, conformance=True, task_category=NOT_TESTED)
    score, reasons = composite_score(v, p, None)
    # 未测任务不参与打分也不当 0 分：仅签名/合规/存活三个已测信号，均为好
    assert score == 100.0
    assert any("任务应答未测" in x for x in reasons)
