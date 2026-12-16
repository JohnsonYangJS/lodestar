"""呈现层测试：四态映射、exec 未知语义、HTML 离线无外部资源。"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lodestar.models import (  # noqa: E402
    NOT_TESTED, AgentRecord, ProbeResult, ReputationSummary, VerificationResult,
)
from lodestar.render import (  # noqa: E402
    alive_cell, build_row, composite_cell, conformance_cell, health_cell,
    render_html, render_report_text, render_table, reputation_cell, task_cell,
    verification_cell,
)


def _record(source="a2a", name="Demo Agent"):
    return AgentRecord(id="x1", source=source, source_uri="demo://x",
                       name=name, description="d")


def test_verification_cell_states():
    assert verification_cell(VerificationResult(status="verified"))["state"] == "good"
    assert verification_cell(VerificationResult(status="unsigned"))["state"] == "unknown"
    assert verification_cell(VerificationResult(status="failed"))["state"] == "bad"
    assert verification_cell(None)["state"] == "unknown"


def test_health_and_alive_three_states():
    assert health_cell(ProbeResult(is_healthy=True, task_conformance=True))["state"] == "good"
    assert health_cell(ProbeResult(is_healthy=True, task_category="404"))["state"] == "bad"
    assert health_cell(None)["state"] == "unknown"
    assert alive_cell(True)["state"] == "good"
    assert alive_cell(False)["state"] == "bad"
    assert alive_cell(None)["state"] == "unknown"
    assert "未知" in alive_cell(None)["text"]


def test_exec_composite_is_unknown_not_a_score():
    row = build_row(_record("exec"), exec_alive=None, composite=47.6)
    assert row["composite"]["state"] == "unknown"
    assert "非 A2A" in row["composite"]["text"]
    assert row["health"]["state"] == "unknown"
    assert row["conformance"]["text"] == "不适用"
    assert composite_cell(_record("exec"), 0.0)["state"] == "unknown"


def test_reputation_missing_vs_bad():
    assert reputation_cell(None)["state"] == "unknown"
    assert reputation_cell(ReputationSummary())["state"] == "unknown"
    assert reputation_cell(ReputationSummary(count=1, adjusted=1.0))["state"] == "bad"
    assert reputation_cell(ReputationSummary(count=1, adjusted=5.0))["state"] == "good"


def test_untested_task_is_unknown_not_bad():
    p = ProbeResult(is_healthy=True, conformance=True, task_category=NOT_TESTED)
    assert task_cell(p)["state"] == "unknown"
    assert "未测" in task_cell(p)["text"]
    assert health_cell(p)["state"] == "warn"
    assert "未测" in health_cell(p)["text"]


def test_unchecked_conformance_is_unknown_not_failed():
    p = ProbeResult(conformance=False, conformance_tested=False)
    assert conformance_cell(p)["state"] == "unknown"
    assert "未核" in conformance_cell(p)["text"]


def test_identity_is_always_unknown_and_provider_is_self_declared():
    from lodestar.render import identity_cell, provider_text
    row = build_row(_record())
    assert row["identity"]["state"] == "unknown"
    assert "未核验" in row["identity"]["text"]
    assert identity_cell()["state"] == "unknown"
    rec = _record()
    rec.provider = {"organization": "Acme Agent Co", "url": "https://acme.example"}
    assert provider_text(rec) == "Acme Agent Co"
    assert "https://" not in provider_text(rec)  # HTML 不引入外部链接
    assert provider_text(_record()) == "未声明"


def test_render_table_report_and_html():
    row = build_row(
        _record(), verification=VerificationResult(status="unsigned"),
        probe=ProbeResult(is_healthy=False, task_category="404"),
        reputation=ReputationSummary(count=2, adjusted=2.0),
        composite=20.0, reasons=["缺失: 无信誉记录"],
    )
    table = render_table([row])
    assert "Demo Agent" in table and "综合分" in table and "身份归属" in table and "?" in table
    report = render_report_text(row)
    assert "信任边界" in report and "验签通过" in report
    assert "接入前判断" in report and "身份归属" in report and "声明提供方" in report
    page = render_html([row], generated_at="2026-01-01 00:00 UTC")
    assert "<!doctype html>" in page.lower()
    assert "信任边界" in page and "2026-01-01" in page
    assert "接入前判断报告" in page and "身份归属" in page
    for token in ("http://", "https://", "<script", "@import", "/home/user/", "your-account"):
        assert token not in page, token
