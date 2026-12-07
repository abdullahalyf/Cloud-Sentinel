"""Background memory indexing is nonblocking and preserves completed events."""
from dataclasses import replace
from threading import Event, Thread
from time import perf_counter_ns
from types import SimpleNamespace

import pytest

from shared.store import LocalStore
from telemetry import memory
from telemetry.memory import MemoryDoc, SqliteMemoryStore, events
from telemetry.memory.embed import Embedder


@pytest.fixture
def backend(monkeypatch, tmp_path):
    assert events.flush(5)
    path = str(tmp_path / "source.db")
    db = LocalStore(path)
    store = SqliteMemoryStore(db, Embedder())
    monkeypatch.setattr(memory, "settings", SimpleNamespace(memory_enabled=True, memory_min_vector_score=0.0))
    monkeypatch.setattr(memory, "get_store", lambda: store)
    worker = events.Worker(path)
    monkeypatch.setattr(events, "_worker", worker)
    yield store
    assert events.flush(5)
    assert worker.close()
    db._conn.close()


def doc():
    return MemoryDoc("verdict:42", "verdict", "beta", "semantic_loop",
                     "orders API retries; reason: repeated failures", None, None, "2026-01-01")


def test_verdict_and_applied_heal_replace_same_document(backend):
    initial = doc()
    memory.on_event({"event": "verdict", "action": "PAUSE", "doc": initial})
    healed = replace(initial, text=initial.text + "\nApplied fix: bound retries", fix="bound retries", outcome="healed")
    memory.on_event({"event": "heal.applied", "doc_id": initial.doc_id, "fix": "bound retries"})
    memory.on_event({"event": "heal.applied", "doc_id": initial.doc_id, "fix": "bound retries"})
    memory.on_event({"event": "verdict", "action": "PAUSE", "doc": initial})
    assert events.flush(5)
    results = backend.search_similar("orders retries", k=10)
    assert [result.doc for result in results] == [healed]


def test_postmortem_is_chunked_and_reindexed(backend):
    report = replace(doc(), doc_id="postmortem:7", kind="postmortem", text="Symptoms: " + "loop " * 500)
    memory.on_event({"event": "postmortem", "doc": report})
    assert events.flush(5)
    assert len(backend.db.execute("select doc_id from memory_docs").fetchall()) > 1
    memory.on_event({"event": "postmortem", "doc": replace(report, text="Symptoms: loop fixed")})
    assert events.flush(5)
    assert [row[0] for row in backend.db.execute("select doc_id from memory_docs")] == ["postmortem:7#0"]


def test_disabled_and_unfinished_events_are_ignored(backend, monkeypatch):
    memory.on_event({"event": "verdict", "action": "WARN", "doc": doc()})
    memory.on_event({"event": "heal.proposed", "doc_id": doc().doc_id, "fix": "proposed only"})
    monkeypatch.setattr(memory, "settings", SimpleNamespace(memory_enabled=False))
    memory.on_event({"event": "verdict", "action": "KILL", "doc": doc()})
    assert events.flush(5)
    assert backend.db.execute("select count(*) from memory_docs").fetchone()[0] == 0


def test_slow_indexer_does_not_block_caller(backend, monkeypatch):
    started, release = Event(), Event()
    original = backend.embedder

    class SlowEmbedder:
        provider, model = original.provider, original.model
        def vector(self, text):
            started.set()
            assert release.wait(5)
            return original.vector(text)

    monkeypatch.setattr(backend, "embedder", SlowEmbedder())
    try:
        start = perf_counter_ns()
        memory.on_event({"event": "verdict", "action": "PAUSE", "doc": doc()})
        elapsed = (perf_counter_ns() - start) / 1_000_000_000
        assert started.wait(2)
        print(f"background event enqueue: {elapsed * 1000:.3f} ms")
        assert elapsed < 0.25
    finally:
        release.set()
    assert events.flush(5)
    assert backend.search_similar("orders retries")[0].doc == doc()


def test_direct_submission_does_not_report_acceptance_before_commit(backend, monkeypatch):
    entered, release, returned = Event(), Event(), Event()
    original = events._worker.submit

    def blocked_submit(*args):
        entered.set()
        if not release.wait(5):
            raise TimeoutError("test did not release the outbox")
        return original(*args)

    monkeypatch.setattr(events._worker, "submit", blocked_submit)
    thread = Thread(target=lambda: (memory.on_event({"event": "verdict", "action": "PAUSE", "doc": doc()}),
                                    returned.set()), daemon=True)
    try:
        thread.start()
        assert entered.wait(2)
        returned_without_disk = returned.wait(0.25)
    finally:
        release.set()
        thread.join(5)
    assert not returned_without_disk, "submission reported acceptance before the outbox committed"
    assert returned.is_set()
    assert events.flush(5)
    assert backend.get_doc(doc().doc_id) is not None


def test_indexer_recovers_after_failure(backend, monkeypatch):
    original = backend.commit_event_document
    calls = []

    def fails_once(document, item_id, token):
        calls.append(document.doc_id)
        if len(calls) == 1:
            raise RuntimeError("provider failed")
        return original(document, item_id, token)

    monkeypatch.setattr(backend, "commit_event_document", fails_once)
    memory.on_event({"event": "verdict", "action": "PAUSE", "doc": doc()})
    memory.on_event({"event": "verdict", "action": "KILL", "doc": replace(doc(), doc_id="verdict:43")})
    assert events.flush(5)
    assert calls.count("verdict:42") == 2
    assert calls.count("verdict:43") == 1
    assert backend.get_doc("verdict:42") is not None
    assert backend.get_doc("verdict:43") is not None


def test_heal_before_verdict_is_retried(backend):
    memory.on_event({"event": "heal.applied", "doc_id": "verdict:missing", "fix": "bounded retries"})
    assert not events.flush(0.1)
    assert backend.get_doc("verdict:missing") is None
    missing = replace(doc(), doc_id="verdict:missing")
    memory.on_event({"event": "verdict", "action": "PAUSE", "doc": missing})
    assert events.flush(5)
    healed = backend.get_doc("verdict:missing")
    assert healed.outcome == "healed" and healed.fix == "bounded retries"


def test_older_delayed_heal_does_not_replace_newer_fix(backend, monkeypatch):
    original = backend.commit_event_document
    failed = False
    def fail_first_heal(document, item_id, token):
        nonlocal failed
        if document.fix == "first" and not failed:
            failed = True
            raise RuntimeError("temporary failure")
        return original(document, item_id, token)
    monkeypatch.setattr(backend, "commit_event_document", fail_first_heal)
    assert memory.on_event({"event": "verdict", "action": "PAUSE", "doc": doc()})
    assert memory.on_event({"event": "heal.applied", "doc_id": doc().doc_id, "fix": "first"})
    assert memory.on_event({"event": "heal.applied", "doc_id": doc().doc_id, "fix": "second"})
    assert events.flush(5)
    assert backend.get_doc(doc().doc_id).fix == "second"


def test_outbox_replays_after_worker_restart(backend):
    worker = events._worker
    original = backend.commit_event_document
    backend.commit_event_document = lambda *_: (_ for _ in ()).throw(RuntimeError("provider unavailable"))
    assert memory.on_event({"event": "verdict", "action": "PAUSE", "doc": doc()})
    assert not events.flush(0.1)
    assert worker.close()
    backend.commit_event_document = original
    events._worker = events.Worker(worker.path)
    try:
        assert events.flush(5)
        assert backend.get_doc(doc().doc_id) == doc()
    finally:
        assert events._worker.close()
        events._worker = worker


def test_outbox_write_failure_is_reported(backend, monkeypatch):
    def fail(*_args):
        raise OSError("disk unavailable")
    monkeypatch.setattr(events._worker, "submit", fail)
    assert not memory.on_event({"event": "verdict", "action": "PAUSE", "doc": doc()})


@pytest.mark.parametrize("abandoned", [False, True])
def test_poison_event_retained_and_next_event_can_run(tmp_path, abandoned):
    worker = events.Worker(str(tmp_path / "outbox.db"))
    assert worker.close()  # Drive the worker by hand without sleeping through backoff.
    worker.submit("verdict:1", {"event": "verdict", "marker": "poison"})
    worker.submit("verdict:1", {"event": "verdict", "marker": "next"})
    with worker._connect() as db:
        db.execute("UPDATE memory_event_outbox SET payload='invalid-poison-json' WHERE id=1")
    for attempt in range(events.MAX_ATTEMPTS):
        item_id, payload, completed, token = worker._claim()
        assert item_id == 1 and completed == attempt
        worker._finish(item_id, "stale-token", completed, True)
        if abandoned:
            with worker._connect() as db:
                db.execute("UPDATE memory_event_outbox SET lease_until=0 WHERE id=1")
        else:
            worker._finish(item_id, token, completed, True)
            with worker._connect() as db:
                db.execute("UPDATE memory_event_outbox SET next_attempt=0 WHERE id=1")
    if abandoned:
        assert worker._claim() is None
    next_id, _, _, token = worker._claim()
    assert next_id == 2
    worker._finish(next_id, token, 0, False)
    assert worker._claim() is None and not worker.flush(0)
    with worker._connect() as db:
        saved = db.execute("SELECT id,payload,attempts FROM memory_event_dead_letters").fetchone()
        assert saved[0] == 1 and "poison" in saved[1] and saved[2] == events.MAX_ATTEMPTS
