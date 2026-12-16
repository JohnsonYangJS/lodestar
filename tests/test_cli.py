import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CARDS = ROOT / "samples/agent-cards"
JWKS = ROOT / "samples/keys/jwks.json"


def run(args, data_dir):
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT)
    cmd = [sys.executable, "-m", "loadstar.cli", "--data-dir", str(data_dir), *args]
    out = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_cli_flow():
    with tempfile.TemporaryDirectory() as d:
        assert run(["init"], d)["status"] == "ready"

        rec = run(["ingest", str(CARDS / "weather.json")], d)
        assert rec["source"] == "a2a" and rec["valid"] is True
        rid = rec["id"]

        listed = run(["list"], d)
        assert any(x["id"] == rid for x in listed)

        hits = run(["search", "天气", "--top-k", "3"], d)
        assert hits[0]["id"] == rid

        rep = run(["repute", rid, "--rating", "5", "--reviewer", "tester"], d)
        assert rep["count"] == 1

        report = run(["report", rid, "--timeout", "1"], d)
        assert report["verification"]["status"] == "unsigned"
        assert report["composite"] is not None

        signed = run(["ingest", str(CARDS / "finance.signed.json")], d)
        v = run(["verify", signed["id"], "--jwks", str(JWKS)], d)
        assert v["status"] == "verified"
