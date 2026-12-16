import copy
import json
from pathlib import Path

from loadstar.signing import verify_card

ROOT = Path(__file__).resolve().parent.parent
CARD = ROOT / "samples/agent-cards/finance.signed.json"
JWKS = ROOT / "samples/keys/jwks.json"


def test_verified():
    card = json.loads(CARD.read_text(encoding="utf-8"))
    v = verify_card(card, jwks=str(JWKS))
    assert v["status"] == "verified"
    assert v["verified_count"] == 1


def test_tampered_card_rejected():
    card = json.loads(CARD.read_text(encoding="utf-8"))
    card["description"] = "被篡改的描述"
    v = verify_card(card, jwks=str(JWKS))
    assert v["status"] == "failed"
    assert v["verified_count"] == 0


def test_tampered_signature_rejected():
    card = json.loads(CARD.read_text(encoding="utf-8"))
    card["signatures"][0]["signature"] = "A" + card["signatures"][0]["signature"][1:]
    v = verify_card(card, jwks=str(JWKS))
    assert v["status"] == "failed"


def test_unsigned():
    card = json.loads((ROOT / "samples/agent-cards/weather.json").read_text(encoding="utf-8"))
    v = verify_card(card, jwks=str(JWKS))
    assert v["status"] == "unsigned"


def test_missing_key():
    card = json.loads(CARD.read_text(encoding="utf-8"))
    v = verify_card(card, jwks={})
    assert v["status"] == "no_key"
