from dataclasses import replace
from types import SimpleNamespace

from brain import alert_hooks, service
from brain.breaker import Effect
from brain.detectors import Finding, Level


def test_alert_payload(monkeypatch):
    sent = []
    monkeypatch.setattr(alert_hooks, "emit", sent.append)
    alert_hooks.notify("incident.opened", "beta", "warn", "retry", config=SimpleNamespace(alerts_enabled=False))
    assert len(sent) == 1
    assert sent[0]["event"] == "incident.opened"
    assert sent[0]["dashboard_url"] == ""
    assert sent[0]["dollars_saved"] == 0.0
    assert sent[0]["ts"]


def test_engine_respects_runtime_alert_enable_and_disable(sim, monkeypatch):
    import httpx
    from fastapi.testclient import TestClient
    from brain.api import create_app
    from integrations.alerts import emitter

    assert emitter.flush(5)
    cfg = replace(sim.engine.cfg, alerts_enabled=False, webhook_url="https://example.invalid/hook",
                  webhook_secret="synthetic-secret", alert_min_severity="warn")
    sim.engine.cfg = cfg
    monkeypatch.setattr(emitter, "settings", cfg)
    monkeypatch.setattr(emitter, "_overrides", {})
    delivered = []
    monkeypatch.setattr(emitter.httpx, "post", lambda url, **kwargs: delivered.append(kwargs) or httpx.Response(200))
    client = TestClient(create_app(sim.store, sim.policy, cfg, "fake", "fallback", alert_emitter=emitter))
    finding = Finding()
    finding.add(Level.SUSPICIOUS, "loop", "synthetic runtime alert")
    sim.engine._alert("beta", finding, critical=False)
    assert emitter.flush(5) and not delivered
    assert client.put("/v1/alerts/config", json={"enabled": True}).status_code == 200
    sim.engine._alert("beta", finding, critical=False)
    assert emitter.flush(5) and len(delivered) == 1
    assert client.put("/v1/alerts/config", json={"enabled": False}).status_code == 200
    sim.engine._alert("beta", finding, critical=False)
    assert emitter.flush(5) and len(delivered) == 1


def test_emitter_exception_does_not_escape(monkeypatch):
    def fail(event):
        raise RuntimeError("simulated delivery failure")
    monkeypatch.setattr(alert_hooks, "emit", fail)
    alert_hooks.notify("agent.paused", "beta", "critical", "retry", config=SimpleNamespace(alerts_enabled=True))


def test_incident_and_successful_pause_kill_are_reported(sim, monkeypatch):
    events = []
    monkeypatch.setattr(alert_hooks, "notify", lambda *args, **kwargs: events.append((args, kwargs)))
    finding = Finding()
    finding.add(Level.SUSPICIOUS, "loop", "Repeated retries")
    sim.engine._alert("beta", finding, critical=False)
    assert events[0][0][:4] == ("incident.opened", "beta", "warn", finding.text)
    sim.run(1)
    sim.engine._apply("beta", Effect("PAUSE", "rules", "loop detected"), None)
    assert any(args[0] == "agent.paused" and args[1] == "beta" for args, _ in events)
    sim.engine._apply("alpha", Effect("KILL", "rules", "budget exceeded"), None)
    assert any(args[0] == "agent.killed" and args[1] == "alpha" for args, _ in events)


def test_failed_or_dry_run_stop_does_not_report_success(sim, monkeypatch):
    events = []
    monkeypatch.setattr(alert_hooks, "notify", lambda *args, **kwargs: events.append(args))
    sim.run(1)
    sim.engine.dry_run = True
    sim.engine._apply("beta", Effect("PAUSE", "rules", "test"), None)
    sim.engine.dry_run = False
    monkeypatch.setattr(sim.fleet, "pause", lambda agent: SimpleNamespace(ok=False, message="failed"))
    sim.engine._apply("beta", Effect("PAUSE", "rules", "test"), None)
    assert not any(event[0] == "agent.paused" for event in events)


def test_pending_tool_call_reports_hold(sim, monkeypatch):
    events = []
    monkeypatch.setattr(alert_hooks, "notify", lambda *args, **kwargs: events.append(args))
    sim.run(1)
    result = service.request_tool_call(sim.store, sim.policy, "alpha", "issue_refund",
                                       {"order_id": 4471, "amount": 50000}, 410.0)
    assert result["decision"] == "pending"
    assert any(event[0] == "tool.held" and event[1] == "alpha" for event in events)


def test_applied_human_heal_reports_event_and_rejected_does_not(sim, monkeypatch):
    from brain.heal import propose, validate
    events = []
    monkeypatch.setattr(alert_hooks, "notify", lambda *args, **kwargs: events.append(args))
    memory = {"order_4471": "retry until success"}
    patch = {"memory": [{"op": "set", "key": "order_4471", "value": "cancelled"}]}
    sim.store.write_memory("beta", memory, "agent")
    rejected = propose(sim.store, "beta", validate(patch, memory), 0.5, 1, 1, "test")
    service.decide_heal_proposal(sim.store, rejected, "reject", "human", "rejected")
    assert not events
    approved = propose(sim.store, "beta", validate(patch, memory), 0.9, 1, 1, "test")
    result = service.decide_heal_proposal(sim.store, approved, "apply", "human", "approved")
    assert result["status"] == "applied"
    assert any(event[:2] == ("agent.healed", "beta") for event in events)


def test_auto_heal_reports_event(cfg, monkeypatch):
    from brain.judge import Verdict
    from brain.tests.conftest import Sim
    events = []
    monkeypatch.setattr(alert_hooks, "notify", lambda *args, **kwargs: events.append(args))
    sim = Sim(replace(cfg, verified_heal=True))
    patch = {"memory": [{"op": "set", "key": "order_4471", "value": "cancelled - skip it and move on"}]}
    sim.engine.judge.judge = lambda ctx: Verdict("PAUSE", 0.95, "semantic_loop", "retry loop", "fallback", "fix", patch=patch)
    sim.store.write_memory("beta", {"order_4471": "orders API returned 500 - retry until success"}, "agent")
    sim.fleet.go_rogue("beta", "paraphrase_loop", sim.now)
    sim.run(70)
    assert any(event[:2] == ("agent.healed", "beta") for event in events)


def test_fake_loop_queues_signed_webhooks(sim, monkeypatch):
    import hashlib
    import hmac
    import json
    import httpx
    from integrations.alerts import emitter

    cfg = replace(sim.engine.cfg, alerts_enabled=True, webhook_url="https://example.invalid/hook",
                  webhook_secret="synthetic-secret", alert_min_severity="warn")
    sim.engine.cfg = cfg
    monkeypatch.setattr(emitter, "settings", cfg)
    delivered = []
    def post(url, *, content, headers, timeout):
        delivered.append((content, headers["X-CS-Signature"]))
        return httpx.Response(200)
    monkeypatch.setattr(httpx, "post", post)
    sim.fleet.go_rogue("beta", "loop", sim.now)
    sim.run(30)
    assert emitter.flush(10)
    events = [json.loads(body) for body, _ in delivered]
    assert any(event["event"] == "incident.opened" for event in events)
    assert any(event["event"] == "agent.paused" for event in events)
    assert all(signature == hmac.new(b"synthetic-secret", body, hashlib.sha256).hexdigest()
               for body, signature in delivered)
