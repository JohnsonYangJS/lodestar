from pathlib import Path

from lodestar.ingest import detect_kind, ingest
from lodestar.validate import validate_record

ROOT = Path(__file__).resolve().parent.parent
CARDS = ROOT / "samples/agent-cards"


def test_detect_kind():
    assert detect_kind({"name": "x", "supportedInterfaces": [], "signatures": []}) == "a2a"
    assert detect_kind({"name": "io.github.x/y", "packages": []}) == "mcp"


def test_ingest_a2a():
    rec = ingest(str(CARDS / "weather.json"))
    assert rec.source == "a2a"
    assert rec.version == "2.1.0"
    assert rec.endpoints == ["http://127.0.0.1:8801/"]
    assert any(s.name == "Current Weather" for s in rec.skills)
    ok, errs = validate_record(rec)
    assert ok, errs


def test_ingest_mcp():
    rec = ingest(str(ROOT / "samples/mcp-servers/server.json"))
    assert rec.source == "mcp"
    assert "npm:@demo/search-mcp" in rec.endpoints
    ok, errs = validate_record(rec)
    assert ok, errs


def test_bad_card_fails_validation():
    rec = ingest(str(CARDS / "bad-card.json"))
    ok, errs = validate_record(rec)
    assert not ok
    assert any("version" in e for e in errs)
