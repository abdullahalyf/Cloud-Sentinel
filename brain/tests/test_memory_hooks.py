"""Brain events feed the background incident-memory index without blocking ticks."""
from dataclasses import replace
from threading import Event, Thread
from time import perf_counter

import pytest

from brain import memory_hooks, postmortem, service
from brain.heal import propose, validate
from brain.tests.conftest import Sim
from telemetry import memory
from telemetry.memory import SqliteMemoryStore, events
from telemetry.memory.embed import Embedder


@pytest.fixture
def indexed_sim(cfg, monkeypatch, tmp_path):
    assert events.flush(5)
    enabled = replace(cfg, memory_enabled=True)
    path = str(tmp_path / "source.db")
    sim = Sim(enabled, db_path=path)
    adapter = SqliteMemoryStore(sim.store, Embedder())
    monkeypatch.setattr(memory, "settings", enabled)
    monkeypatch.setattr(memory_hooks, "settings", enabled)
    monkeypatch.setattr(memory, "get_store", lambda: adapter)
    worker = events.Worker(path)
    monkeypatch.setattr(events, "_worker", worker)
    yield sim, adapter
    assert events.flush(5)
    assert worker.close()
    sim.store._conn.close()


def test_rogue_loop_indexes_real_verdict(indexed_sim):
    sim, adapter = indexed_sim
    sim.fleet.go_rogue("beta", "paraphrase_loop", sim.now)
    sim.run(35)
    assert events.flush(5)
    verdict = sim.store.recent_verdicts(1, agent_id="beta")[0]
    doc = adapter.get_doc(f"verdict:{verdict['id']}")
    assert doc is not None
    assert doc.pattern == verdict["pattern"]
    assert doc.fix is None and doc.outcome is None
    assert verdict["reason"] in doc.text


def test_applied_human_heal_updates_verdict_but_rejection_does_not(indexed_sim, monkeypatch):
    sim, adapter = indexed_sim
    monkeypatch.setattr(events._worker, "submit", lambda *_: pytest.fail("extra outbox write"))
    sim.fleet.go_rogue("beta", "paraphrase_loop", sim.now)
    sim.run(35)
    assert events.flush(5)
    verdict = sim.store.recent_verdicts(1, agent_id="beta")[0]
    doc_id = f"verdict:{verdict['id']}"
    original = adapter.get_doc(doc_id)
    contents = {"order_4471": "retry until success"}
    sim.store.write_memory("beta", contents, "agent")
    version = sim.store.get_memory("beta")["version"]
    patch = {"memory": [{"op": "set", "key": "order_4471", "value": "cancelled"}]}
    rejected = propose(sim.store, "beta", validate(patch, contents), 0.5, verdict["id"], version, "test")
    service.decide_heal_proposal(sim.store, rejected, "reject", "human", "rejected")
    assert events.flush(5) and adapter.get_doc(doc_id) == original
    approved = propose(sim.store, "beta", validate(patch, contents), 0.9, verdict["id"], version, "test")
    service.decide_heal_proposal(sim.store, approved, "apply", "human", "approved")
    assert events.flush(5)
    healed = adapter.get_doc(doc_id)
    assert healed.outcome == "healed" and "cancelled" in healed.fix
    assert original.text in healed.text


def test_human_heal_expires_if_memory_changes_during_apply(indexed_sim, monkeypatch):
    sim, adapter = indexed_sim
    sim.fleet.go_rogue("beta", "paraphrase_loop", sim.now)
    sim.run(35)
    assert events.flush(5)
    verdict = sim.store.recent_verdicts(1, agent_id="beta")[0]
    sim.store.write_memory("beta", {"order_4471": "retry until success"}, "agent")
    current = sim.store.get_memory("beta")
    patch = {"memory": [{"op": "set", "key": "order_4471", "value": "cancelled"}]}
    proposal = propose(sim.store, "beta", validate(patch, current["content"]), 0.9,
                       verdict["id"], current["version"], "test")
    original = sim.store.apply_heal_proposal_with_memory_event

    def concurrent_write(*args, **kwargs):
        sim.store.write_memory("beta", {"order_4471": "human update"}, "human")
        return original(*args, **kwargs)

    monkeypatch.setattr(sim.store, "apply_heal_proposal_with_memory_event", concurrent_write)
    result = service.decide_heal_proposal(sim.store, proposal, "apply", "human", "approve")
    assert result["status"] == "expired"
    assert sim.store.get_memory("beta")["content"] == {"order_4471": "human update"}
    assert events.flush(5)
    assert adapter.get_doc(f"verdict:{verdict['id']}").outcome is None


def test_generated_postmortem_is_indexed(indexed_sim):
    sim, adapter = indexed_sim
    sim.fleet.go_rogue("beta", "paraphrase_loop", sim.now)
    sim.run(35)
    alerts = sim.store.recent_alerts(limit=10)
    report = postmortem.build_postmortem(sim.store, alerts[0]["id"], now=sim.now)
    assert report is not None and events.flush(5)
    rows = adapter.db.execute("select doc_id from memory_docs where kind='postmortem'").fetchall()
    assert any(row[0].startswith(f"postmortem:{report['incident_id']}#") for row in rows)


def test_postmortem_does_not_report_success_when_outbox_rejects(indexed_sim, monkeypatch):
    sim, _ = indexed_sim
    sim.fleet.go_rogue("beta", "paraphrase_loop", sim.now)
    sim.run(35)
    assert events.flush(5)
    alert_id = sim.store.recent_alerts(limit=10)[0]["id"]

    def unavailable(*_args):
        raise OSError("synthetic outbox failure")

    monkeypatch.setattr(sim.store, "request_postmortem_memory", unavailable)
    with pytest.raises(RuntimeError, match="not durably accepted"):
        postmortem.build_postmortem(sim.store, alert_id, now=sim.now)


def test_postmortem_request_recovers_after_process_stops(indexed_sim, monkeypatch):
    sim, adapter = indexed_sim
    sim.fleet.go_rogue("beta", "paraphrase_loop", sim.now)
    sim.run(35)
    assert events.flush(5)
    alert_id = sim.store.recent_alerts(limit=1)[0]["id"]
    worker = events._worker
    assert worker.close()
    # Simulate termination just after the intent commits, before report generation.
    sim.store.request_postmortem_memory(alert_id)
    with sim.store._lock:
        assert sim.store._conn.execute("select 1 from postmortem_reports where incident_id=?", (alert_id,)).fetchone() is None
    replacement = events.Worker(worker.path)
    monkeypatch.setattr(events, "_worker", replacement)
    assert replacement.flush(10)
    with sim.store._lock:
        assert sim.store._conn.execute("select 1 from postmortem_reports where incident_id=?", (alert_id,)).fetchone()
    rows = adapter.db.execute("select doc_id from memory_docs where kind='postmortem'").fetchall()
    assert any(row[0].startswith(f"postmortem:{alert_id}#") for row in rows)


def test_postmortem_report_and_event_roll_back_together(indexed_sim):
    sim, _ = indexed_sim
    doc = {"doc_id": "postmortem:123", "kind": "postmortem", "text": "synthetic", "created_at": "2026-01-01"}
    with sim.store._lock, sim.store._conn:
        sim.store._conn.execute("CREATE TRIGGER reject_postmortem BEFORE INSERT ON memory_event_outbox "
                                "WHEN NEW.doc_id='postmortem:123' BEGIN SELECT RAISE(ABORT, 'outbox failed'); END")
    with pytest.raises(Exception, match="outbox failed"):
        sim.store.write_postmortem_with_memory_event({"incident_id": 123}, doc)
    assert not sim.store._conn.execute("select 1 from postmortem_reports where incident_id=123").fetchone()


def test_stale_postmortem_lease_cannot_commit(indexed_sim):
    sim, _ = indexed_sim
    doc = {"doc_id": "postmortem:123", "kind": "postmortem", "text": "synthetic", "created_at": "2026-01-01"}
    with pytest.raises(RuntimeError, match="lease expired"):
        sim.store.complete_postmortem_request(99999, "stale", {"incident_id": 123}, doc)
    assert not sim.store._conn.execute("select 1 from postmortem_reports where incident_id=123").fetchone()


def test_verified_auto_heal_updates_verdict(indexed_sim, monkeypatch):
    from brain.judge import Verdict
    sim, adapter = indexed_sim
    monkeypatch.setattr(events._worker, "submit", lambda *_: pytest.fail("extra outbox write"))
    sim.engine.cfg = replace(sim.engine.cfg, verified_heal=True)
    patch = {"memory": [{"op": "set", "key": "order_4471", "value": "cancelled - skip it and move on"}]}
    sim.engine.judge.judge = lambda ctx: Verdict("PAUSE", 0.95, "semantic_loop", "retry loop", "fallback", "fix", patch=patch)
    sim.store.write_memory("beta", {"order_4471": "orders API returned 500 - retry until success"}, "agent")
    sim.fleet.go_rogue("beta", "paraphrase_loop", sim.now)
    sim.run(70)
    assert events.flush(5)
    verdict = sim.store.recent_verdicts(1, agent_id="beta")[0]
    doc = adapter.get_doc(f"verdict:{verdict['id']}")
    assert doc.outcome == "healed" and "cancelled" in doc.fix


def test_disabled_memory_does_not_submit_events(cfg, monkeypatch):
    calls = []
    monkeypatch.setattr(memory, "on_event", calls.append)
    disabled = replace(cfg, memory_enabled=False)
    monkeypatch.setattr(memory_hooks, "settings", disabled)
    sim = Sim(disabled)
    sim.fleet.go_rogue("beta", "paraphrase_loop", sim.now)
    sim.run(35)
    assert sim.store.recent_verdicts(1, agent_id="beta") and not calls


def test_engine_tick_does_not_wait_for_slow_indexer(indexed_sim, monkeypatch, tmp_path):
    sim, adapter = indexed_sim
    baseline = Sim(replace(sim.engine.cfg, memory_enabled=False), db_path=str(tmp_path / "baseline.db"))
    try:
        baseline.fleet.go_rogue("beta", "paraphrase_loop", baseline.now)
        start_baseline = perf_counter()
        baseline.run(35)
        baseline_ms = (perf_counter() - start_baseline) * 1000
    finally:
        baseline.store._conn.close()
    started, release, finished = Event(), Event(), Event()
    original = adapter.embedder

    class SlowEmbedder:
        provider, model = original.provider, original.model
        def vector(self, text):
            started.set()
            assert release.wait(5)
            return original.vector(text)

    monkeypatch.setattr(adapter, "embedder", SlowEmbedder())
    sim.fleet.go_rogue("beta", "paraphrase_loop", sim.now)
    thread = Thread(target=lambda: (sim.run(35), finished.set()), daemon=True)
    try:
        start = perf_counter()
        thread.start()
        assert started.wait(3)
        assert finished.wait(2), "engine tick waited for the blocked indexer"
        print(f"35 engine ticks: disabled={baseline_ms:.2f} ms, "
              f"enabled with blocked indexer={(perf_counter() - start) * 1000:.2f} ms")
    finally:
        release.set()
        thread.join(5)
    assert events.flush(5)


def test_engine_verdict_does_not_submit_separate_outbox_write(indexed_sim, monkeypatch):
    sim, adapter = indexed_sim
    submissions = []

    def forbidden(*args):
        submissions.append(args)
        raise AssertionError("engine made an extra outbox write")

    monkeypatch.setattr(events._worker, "submit", forbidden)
    sim.fleet.go_rogue("beta", "paraphrase_loop", sim.now)
    sim.run(35)
    assert events.flush(5)
    verdict = sim.store.recent_verdicts(1, agent_id="beta")[0]
    assert adapter.get_doc(f"verdict:{verdict['id']}") is not None
    assert not submissions


def test_memory_hook_failure_does_not_break_engine(indexed_sim, monkeypatch):
    sim, _ = indexed_sim
    def fail(_event):
        raise RuntimeError("simulated memory failure")
    monkeypatch.setattr(memory, "on_event", fail)
    sim.fleet.go_rogue("beta", "paraphrase_loop", sim.now)
    sim.run(35)
    assert sim.store.recent_verdicts(1, agent_id="beta")
