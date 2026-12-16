import json
import threading
from pathlib import Path

from http.server import ThreadingHTTPServer

from lodestar.ingest import ingest
from lodestar.mock_agent import make_handler
from lodestar.models import NOT_TESTED
from lodestar.probe import probe_record

ROOT = Path(__file__).resolve().parent.parent
CARDS = ROOT / "samples/agent-cards"


def _serve(card_path: str, mode: str):
    card = json.loads(Path(card_path).read_text(encoding="utf-8"))
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(card, mode))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread


def test_probe_ok():
    server, t = _serve(str(CARDS / "weather.json"), "ok")
    try:
        port = server.server_address[1]
        rec = ingest(str(CARDS / "weather.json"))
        rec.endpoints = [f"http://127.0.0.1:{port}/"]
        r = probe_record(rec, card_uri=f"http://127.0.0.1:{port}/.well-known/agent-card.json")
        assert r.is_healthy is True
        assert r.conformance is True
        assert r.task_conformance is True
        assert r.task_category == "WORKING"
        assert r.latency_ms >= 0
    finally:
        server.shutdown()
        server.server_close()
        t.join(timeout=2)


def test_probe_404():
    server, t = _serve(str(CARDS / "legal.json"), "404")
    try:
        port = server.server_address[1]
        rec = ingest(str(CARDS / "legal.json"))
        rec.endpoints = [f"http://127.0.0.1:{port}/"]
        r = probe_record(rec, card_uri=f"http://127.0.0.1:{port}/.well-known/agent-card.json")
        assert r.is_healthy is True
        assert r.task_conformance is False
        assert r.task_category == "404"
    finally:
        server.shutdown()
        server.server_close()
        t.join(timeout=2)


def test_probe_badjson():
    server, t = _serve(str(CARDS / "translation.json"), "badjson")
    try:
        port = server.server_address[1]
        rec = ingest(str(CARDS / "translation.json"))
        rec.endpoints = [f"http://127.0.0.1:{port}/"]
        r = probe_record(rec, card_uri=f"http://127.0.0.1:{port}/.well-known/agent-card.json")
        assert r.task_conformance is False
        assert r.task_category == "BAD_JSON"
    finally:
        server.shutdown()
        server.server_close()
        t.join(timeout=2)


def test_probe_passive_never_sends_task():
    server, t = _serve(str(CARDS / "weather.json"), "ok")
    try:
        port = server.server_address[1]
        rec = ingest(str(CARDS / "weather.json"))
        rec.endpoints = [f"http://127.0.0.1:{port}/"]
        r = probe_record(rec, card_uri=f"http://127.0.0.1:{port}/.well-known/agent-card.json",
                         passive=True)
        assert r.is_healthy is True
        assert r.conformance is True
        assert r.task_conformance is False
        assert r.task_category == NOT_TESTED
        assert r.latency_ms == -1          # 从未发出 message/send
        assert any("未测" in d for d in r.details)
    finally:
        server.shutdown()
        server.server_close()
        t.join(timeout=2)
