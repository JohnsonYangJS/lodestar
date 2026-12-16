"""鉴权栏测试：只读摘录、区分声明与实测、未声明如实标注。"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lodestar.auth import extract_auth  # noqa: E402
from lodestar.ingest import ingest_document  # noqa: E402
from lodestar.render import (  # noqa: E402
    auth_cell, build_row, render_html, render_report_text,
)


def _card(**extra):
    doc = {
        "protocolVersion": "1.0",
        "name": "Demo Agent",
        "description": "A demo agent.",
        "skills": [{"id": "s1", "name": "S1", "description": "Does a thing."}],
    }
    doc.update(extra)
    return ingest_document(doc, "https://example.invalid/card.json")


def test_undeclared_auth_is_honest_and_extracts_credential_notes():
    rec = _card(description=(
        "No account, no API key and no sign up. "
        "Possession of the task id is the only credential, so treat it as a secret."
    ))
    info = extract_auth(rec)
    assert info.declared is False
    assert info.schemes == []
    assert any("only credential" in n for n in info.notes)
    assert any("no API key" in n for n in info.notes)
    cell = auth_cell(info)
    assert cell["state"] == "unknown"
    assert "未声明" in cell["text"]


def test_declared_schemes_are_labeled_as_card_claim():
    rec = _card(securitySchemes={
        "oauth": {"type": "oauth2"},
        "apikey": {"type": "apiKey"},
    })
    info = extract_auth(rec)
    assert info.declared is True
    assert "oauth(oauth2)" in info.schemes
    assert "apikey(apiKey)" in info.schemes
    cell = auth_cell(info)
    assert cell["state"] == "warn"
    assert "卡片声明" in cell["text"]


def test_auth_notes_from_skill_descriptions_and_cap():
    skills = [
        {"id": f"s{i}", "name": f"S{i}",
         "description": "The address is public by construction. A separate secret reads the mail."}
        for i in range(6)
    ]
    rec = _card(skills=skills)
    info = extract_auth(rec)
    assert len(info.notes) <= 5  # 上限，避免刷屏
    assert any("public by construction" in n for n in info.notes)


def test_report_text_and_html_show_auth_section():
    rec = _card(description="No account. The task id is the only credential, treat it as a secret.")
    row = build_row(rec)  # build_row 自行只读提取鉴权
    assert row["auth"]["state"] == "unknown"
    assert any("only credential" in n for n in row["auth_notes"])
    text = render_report_text(row)
    assert "鉴权" in text
    assert "凭据保管" in text
    assert "未实测" in text
    page = render_html([row], generated_at="2026-01-01 00:00 UTC")
    assert "凭据保管（卡片自述）" in page
    assert "卡片声明/自述" in page
    for token in ("<script", "@import", "/home/user/", "your-account"):
        assert token not in page, token
