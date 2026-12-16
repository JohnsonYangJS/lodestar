"""执行端适配器测试：全部用 fake 观测，不驱动真实二进制、不读凭据。"""

from lodestar.exec_adapter import build_record, probe_exec
from lodestar.models import AgentRecord
from lodestar.validate import validate_record


def _fake_obs(key, *, alive=False, acp=True, health=True, **over):
    obs = {
        "key": key,
        "label": key,
        "resolved_path": f"/fake/{key}",
        "observed_at": "2026-12-16T00:00:00+00:00",
        "kind": "executable",
        "help_head": "Usage: x\n  sub-a  do a\n  sub-b  do b",
        "version_head": "x 1.2.3",
        "a2a": False,
        "acp": {
            "command": f"/fake/{key} acp",
            "alive": alive,
            "latency_ms": 700,
            "protocolVersion": 1,
            "name": key,
            "title": key.upper(),
            "version": "9.9.9",
            "capability_keys": ["loadSession", "mcpCapabilities"],
        } if acp else None,
    }
    if key == "ecs-openclaw":
        obs["health"] = {"ran": True, "ok": health}
    obs.update(over)
    return obs


def test_exec_record_valid_and_fields():
    rec = build_record(_fake_obs("minimax-code", alive=True))
    assert rec.source == "exec"
    assert rec.id == "exec-minimax-code"
    assert rec.name == "MINIMAX-CODE"          # 来自 ACP agentInfo.title
    assert rec.version == "9.9.9"
    assert rec.protocol_version == "acp/1"
    assert any(s.id == "acp:loadSession" for s in rec.skills)
    assert "stdio://acp" in rec.endpoints
    ok, errs = validate_record(rec)
    assert ok, errs


def test_no_acp_record_valid_without_endpoints():
    rec = build_record(_fake_obs("codex", alive=False, acp=False, version_head="Codex 1.0"))
    assert rec.source == "exec"
    assert rec.version == "Codex 1.0"
    assert rec.endpoints == []
    assert "无 ACP 接口" in rec.description
    ok, errs = validate_record(rec)
    assert ok, errs


def test_openclaw_health_adds_ws_endpoint():
    rec = build_record(_fake_obs("ecs-openclaw", alive=True, health=True))
    assert any("18789" in e for e in rec.endpoints)
    rec2 = build_record(_fake_obs("ecs-openclaw", alive=True, health=False))
    assert not any("18789" in e for e in rec2.endpoints)


def test_probe_exec_alive(monkeypatch):
    import lodestar.exec_adapter as ea
    monkeypatch.setattr(ea, "acp_handshake", lambda cmd, timeout=20: {
        "alive": True, "latency_ms": 654, "title": "MiniMax Code",
        "version": "0.8.8", "capability_keys": ["loadSession"],
    })
    rec = build_record(_fake_obs("minimax-code", alive=True))
    r = probe_exec(rec)
    assert r.alive is True
    assert r.method == "acp-initialize"
    assert r.latency_ms == 654
    assert any("MiniMax Code" in d for d in r.details)


def test_probe_exec_no_acp_is_null_not_false(monkeypatch):
    import lodestar.exec_adapter as ea
    monkeypatch.setattr(
        ea, "acp_handshake", lambda cmd, timeout=20: (_ for _ in ()).throw(
            AssertionError("不应为无 ACP 端发起握手")))
    rec = build_record(_fake_obs("codex", alive=False, acp=False))
    r = probe_exec(rec)
    assert r.alive is None          # 无法判定，而非「死」
    assert r.method == "none"
    assert any("null" in d for d in r.details)


def test_probe_exec_dead_acp(monkeypatch):
    import lodestar.exec_adapter as ea
    monkeypatch.setattr(ea, "acp_handshake", lambda cmd, timeout=20: {
        "alive": False, "latency_ms": -1, "note": "超时",
    })
    rec = build_record(_fake_obs("minimax-code", alive=True))
    r = probe_exec(rec)
    assert r.alive is False
