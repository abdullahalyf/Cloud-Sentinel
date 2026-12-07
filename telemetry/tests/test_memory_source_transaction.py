"""Source and outbox writes must commit or roll back together."""
import json
import sqlite3
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from types import SimpleNamespace

import pytest

from shared.contracts import HealProposalRow, MemoryConflict, VerdictRow
from shared.store import LocalStore, SupabaseStore
from telemetry import memory
from telemetry.memory import SqliteMemoryStore, events
from telemetry.memory.embed import Embedder


def verdict():
    return VerdictRow("synthetic", "fallback", "PAUSE", 0.9, "token_spike",
                      "too many tokens", "limit retries")


def test_verdict_and_event_survive_reopening_source_database(tmp_path):
    path = str(tmp_path / "source.db")
    store = LocalStore(path)
    verdict_id = store.insert_verdict_with_memory_event(verdict(), "synthetic spike")
    store._conn.close()
    reopened = LocalStore(path)
    try:
        row = reopened._conn.execute("SELECT doc_id, payload FROM memory_event_outbox").fetchone()
        assert row["doc_id"] == f"verdict:{verdict_id}"
        doc = json.loads(row["payload"])["doc"]
        assert doc["text"] == ("Symptoms: synthetic spike\nReason: too many tokens"
                               "\nSuggested fix (not yet applied): limit retries")
        assert reopened._conn.execute("SELECT count(*) FROM verdicts WHERE id=?", (verdict_id,)).fetchone()[0] == 1
    finally:
        reopened._conn.close()


def test_failed_outbox_insert_rolls_back_verdict():
    store = LocalStore(":memory:")
    try:
        store._conn.executescript("""CREATE TRIGGER reject_memory_event BEFORE INSERT ON memory_event_outbox
            BEGIN SELECT RAISE(ABORT, 'outbox unavailable'); END;""")
        with pytest.raises(sqlite3.IntegrityError):
            store.insert_verdict_with_memory_event(verdict(), "synthetic spike")
        assert store._conn.execute("SELECT count(*) FROM verdicts").fetchone()[0] == 0
        assert store._conn.execute("SELECT count(*) FROM memory_event_outbox").fetchone()[0] == 0
    finally:
        store._conn.close()


def test_non_intervention_is_not_stored_as_intervention():
    store = LocalStore(":memory:")
    row = verdict()
    row.action = "WARN"
    try:
        with pytest.raises(ValueError):
            store.insert_verdict_with_memory_event(row, "synthetic spike")
        assert store._conn.execute("SELECT count(*) FROM verdicts").fetchone()[0] == 0
    finally:
        store._conn.close()


def test_heal_and_event_commit_together():
    store = LocalStore(":memory:")
    patch = {"memory": [{"op": "set", "key": "retries", "value": 3}]}
    try:
        result = store.write_memory_with_heal_event("synthetic", {"retries": 3}, "human", 42, patch)
        assert result["content"] == {"retries": 3}
        row = store._conn.execute("SELECT payload FROM memory_event_outbox").fetchone()
        payload = json.loads(row["payload"])
        assert payload["event"] == "heal.applied" and payload["doc_id"] == "verdict:42"
        assert json.loads(payload["fix"]) == patch
    finally:
        store._conn.close()


def test_failed_outbox_insert_rolls_back_heal():
    store = LocalStore(":memory:")
    try:
        store._conn.executescript("""CREATE TRIGGER reject_memory_event BEFORE INSERT ON memory_event_outbox
            BEGIN SELECT RAISE(ABORT, 'outbox unavailable'); END;""")
        with pytest.raises(sqlite3.IntegrityError):
            store.write_memory_with_heal_event("synthetic", {"retries": 3}, "human", 42, {"memory": []})
        assert store.get_memory("synthetic") is None
        assert store._conn.execute("SELECT count(*) FROM memory_event_outbox").fetchone()[0] == 0
    finally:
        store._conn.close()


def test_stale_heal_does_not_write_memory_or_event():
    store = LocalStore(":memory:")
    try:
        store.write_memory("synthetic", {"retries": 1}, "human")
        with pytest.raises(MemoryConflict):
            store.write_memory_with_heal_event("synthetic", {"retries": 3}, "human", 42,
                                               {"memory": [{"value": 3}]}, base_version=0)
        assert store.get_memory("synthetic")["content"] == {"retries": 1}
        assert store._conn.execute("SELECT count(*) FROM memory_event_outbox").fetchone()[0] == 0
    finally:
        store._conn.close()


def test_proposal_memory_and_event_roll_back_together():
    store = LocalStore(":memory:")
    patch = {"memory": [{"op": "set", "key": "retries", "value": 3}]}
    try:
        proposal_id = store.insert_heal_proposal(
            HealProposalRow("synthetic", "memory_patch", patch, 0.9, "pending", 42, 0, "synthetic"))
        store._conn.executescript("""CREATE TRIGGER reject_memory_event BEFORE INSERT ON memory_event_outbox
            BEGIN SELECT RAISE(ABORT, 'outbox unavailable'); END;""")
        with pytest.raises(sqlite3.IntegrityError):
            store.apply_heal_proposal_with_memory_event(proposal_id, "synthetic", {"retries": 3},
                                                        "human", 42, patch, "approved", 0)
        assert store.get_heal_proposal(proposal_id)["status"] == "pending"
        assert store.get_memory("synthetic") is None
        assert store._conn.execute("SELECT count(*) FROM memory_event_outbox").fetchone()[0] == 0
    finally:
        store._conn.close()


def test_concurrent_stores_assign_distinct_versions(tmp_path):
    path = str(tmp_path / "shared.db")
    first, second = LocalStore(path), LocalStore(path)
    barrier = Barrier(2)

    def write(store, value):
        barrier.wait(timeout=5)
        store.write_memory_with_heal_event("synthetic", {"retries": value}, "human", 42,
                                           {"memory": [{"value": value}]})

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(write, first, 1), pool.submit(write, second, 2)]
            for future in futures:
                future.result(timeout=10)
        versions = [row[0] for row in first._conn.execute("SELECT version FROM agent_memory ORDER BY version")]
        assert versions == [1, 2]
        assert first._conn.execute("SELECT count(*) FROM memory_event_outbox").fetchone()[0] == 2
    finally:
        first._conn.close()
        second._conn.close()


def test_plain_write_and_atomic_heal_serialize_versions(tmp_path):
    path = str(tmp_path / "mixed-writers.db")
    first, second = LocalStore(path), LocalStore(path)
    barrier = Barrier(2)

    def plain():
        barrier.wait(timeout=5)
        first.write_memory("synthetic", {"retries": 1}, "human")

    def heal():
        barrier.wait(timeout=5)
        second.write_memory_with_heal_event("synthetic", {"retries": 2}, "human", 42,
                                            {"memory": [{"value": 2}]})

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(plain), pool.submit(heal)]
            for future in futures:
                future.result(timeout=10)
        versions = [row[0] for row in first._conn.execute("SELECT version FROM agent_memory ORDER BY version")]
        assert versions == [1, 2]
        assert first._conn.execute("SELECT count(*) FROM memory_event_outbox").fetchone()[0] == 1
    finally:
        first._conn.close()
        second._conn.close()


def test_worker_can_consume_event_from_source_transaction(tmp_path, monkeypatch):
    path = str(tmp_path / "source.db")
    store = LocalStore(path)
    adapter = SqliteMemoryStore(store, Embedder())
    monkeypatch.setattr(memory, "settings", SimpleNamespace(memory_enabled=True))
    monkeypatch.setattr(memory, "get_store", lambda: adapter)
    verdict_id = store.insert_verdict_with_memory_event(verdict(), "synthetic spike")
    worker = events.Worker(path)
    try:
        assert worker.flush(5)
        doc = adapter.get_doc(f"verdict:{verdict_id}")
        assert doc is not None and "synthetic spike" in doc.text
        assert store._conn.execute("SELECT count(*) FROM memory_event_outbox").fetchone()[0] == 0
    finally:
        assert worker.close()
        store._conn.close()


def test_sqlite_worker_rejects_different_source_database(tmp_path, monkeypatch):
    store = LocalStore(str(tmp_path / "source.db"))
    adapter = SqliteMemoryStore(store, Embedder())
    monkeypatch.setattr(memory, "settings", SimpleNamespace(memory_enabled=True))
    monkeypatch.setattr(memory, "get_store", lambda: adapter)
    verdict_id = store.insert_verdict_with_memory_event(verdict(), "synthetic")
    payload = json.loads(store._conn.execute("SELECT payload FROM memory_event_outbox").fetchone()[0])
    worker = events.Worker.__new__(events.Worker)
    worker.path = str(tmp_path / "different.db")
    try:
        with pytest.raises(RuntimeError, match="must share one persistent database"):
            worker._process(1, "token", payload)
        assert adapter.get_doc(f"verdict:{verdict_id}") is None
        assert store._conn.execute("SELECT count(*) FROM memory_event_outbox").fetchone()[0] == 1
    finally:
        store._conn.close()


def test_default_sqlite_worker_uses_source_outbox(tmp_path, monkeypatch):
    path = str(tmp_path / "source.db")
    store = LocalStore(path)
    adapter = SqliteMemoryStore(store, Embedder())
    monkeypatch.setattr(memory, "settings", SimpleNamespace(memory_enabled=True, local_db_path=path,
                                                             use_supabase=False))
    monkeypatch.setattr(memory, "get_store", lambda: adapter)
    monkeypatch.setattr(events, "_worker", None)
    verdict_id = store.insert_verdict_with_memory_event(verdict(), "synthetic spike")
    worker = events.start()
    try:
        assert worker.path == path
        assert worker.flush(5)
        assert adapter.get_doc(f"verdict:{verdict_id}") is not None
    finally:
        assert worker.close()
        store._conn.close()


def test_worker_recovers_committed_verdict_after_process_exit(tmp_path, monkeypatch):
    path = str(tmp_path / "crash.db")
    script = """
import os, sys
from shared.contracts import VerdictRow
from shared.store import LocalStore
store = LocalStore(sys.argv[1])
store.insert_verdict_with_memory_event(
    VerdictRow('synthetic', 'fallback', 'PAUSE', 0.9, 'token_spike', 'too many tokens'),
    'synthetic crash recovery')
os._exit(0)
"""
    subprocess.run([sys.executable, "-c", script, path], check=True, timeout=30)
    store = LocalStore(path)
    adapter = SqliteMemoryStore(store, Embedder())
    monkeypatch.setattr(memory, "settings", SimpleNamespace(memory_enabled=True))
    monkeypatch.setattr(memory, "get_store", lambda: adapter)
    worker = events.Worker(path)
    try:
        assert worker.flush(5)
        assert "synthetic crash recovery" in adapter.get_doc("verdict:1").text
        assert store._conn.execute("SELECT count(*) FROM memory_event_outbox").fetchone()[0] == 0
    finally:
        assert worker.close()
        store._conn.close()


def test_supabase_atomic_writes_use_one_rpc_each():
    class Response:
        def __init__(self, data):
            self.data = data
        def execute(self):
            return self

    class Client:
        def __init__(self):
            self.calls = []
        def rpc(self, name, params):
            self.calls.append((name, params))
            if name == "fj3_insert_verdict":
                return Response(42)
            return Response({"agent_id": "synthetic", "version": 1, "content": '{"retries":3}'})

    store = SupabaseStore.__new__(SupabaseStore)
    store._db = Client()
    assert store.insert_verdict_with_memory_event(verdict(), "synthetic spike") == 42
    result = store.write_memory_with_heal_event("synthetic", {"retries": 3}, "human", 42,
                                                 {"memory": [{"value": 3}]})
    assert result["content"] == {"retries": 3}
    assert [name for name, _ in store._db.calls] == ["fj3_insert_verdict", "fj3_write_heal"]
    assert json.loads(store._db.calls[1][1]["p_patch"]) == {"memory": [{"value": 3}]}


def test_supabase_plain_write_uses_shared_version_lock_when_enabled(monkeypatch):
    from shared import store as store_module

    class Response:
        def execute(self):
            return SimpleNamespace(data={"agent_id": "synthetic", "version": 1, "content": '{"retries":1}'})

    class Client:
        def __init__(self):
            self.calls = []
        def rpc(self, name, params):
            self.calls.append((name, params))
            return Response()

    store = SupabaseStore.__new__(SupabaseStore)
    store._db = Client()
    monkeypatch.setattr(store_module, "settings", SimpleNamespace(memory_enabled=True))
    result = store.write_memory("synthetic", {"retries": 1}, "human")
    assert result["content"] == {"retries": 1}
    assert store._db.calls[0][0] == "fj3_write_memory"


def test_supabase_worker_uses_shared_claim_and_retry_rpc():
    class Response:
        def __init__(self, data):
            self.data = data
        def execute(self):
            return self

    class Client:
        def __init__(self):
            self.calls = []
        def rpc(self, name, params):
            self.calls.append((name, params))
            if name == "fj3_claim_memory_event":
                return Response({"id": 7, "payload": {"event": "heal.applied", "doc_id": "verdict:42",
                                                      "fix": "bounded"}, "attempts": 2})
            return Response(True)

    worker = events.SupabaseWorker.__new__(events.SupabaseWorker)
    worker.client = Client()
    item_id, payload, attempts, token = worker._claim()
    assert (item_id, attempts, json.loads(payload)["doc_id"]) == (7, 2, "verdict:42")
    worker._finish(item_id, token, attempts, True)
    assert worker.client.calls[1] == ("fj3_finish_memory_event",
                                      {"p_id": 7, "p_token": token, "p_retry": True})


def test_supabase_test_worker_limits_claims_to_its_document_ids():
    class Client:
        def __init__(self):
            self.calls = []
        def rpc(self, name, params):
            self.calls.append((name, params))
            return SimpleNamespace(execute=lambda: SimpleNamespace(data=None))

    worker = events.SupabaseWorker.__new__(events.SupabaseWorker)
    worker.client = Client()
    worker.doc_ids = frozenset({"verdict:2", "verdict:1"})
    assert worker._claim() is None
    name, params = worker.client.calls[0]
    assert name == "fj3_claim_memory_event"
    assert params["p_doc_ids"] == ["verdict:1", "verdict:2"]


def test_supabase_scoped_flush_ignores_unrelated_events():
    class Query:
        def __init__(self, client):
            self.client = client
        def select(self, *_): return self
        def in_(self, column, values):
            self.client.filters.append((column, values))
            return self
        def order(self, *_args, **_kwargs): return self
        def limit(self, *_): return self
        def lte(self, *_): return self
        def execute(self):
            self.client.calls += 1
            return SimpleNamespace(data=[{"id": 5}] if self.client.calls == 1 else [])

    class Client:
        def __init__(self):
            self.filters, self.calls = [], 0
        def table(self, _): return Query(self)

    worker = events.SupabaseWorker.__new__(events.SupabaseWorker)
    worker.client = Client()
    worker.doc_ids = frozenset({"verdict:2", "verdict:1"})
    assert worker.flush(1)
    assert worker.client.filters == [("doc_id", ["verdict:1", "verdict:2"])] * 4


def test_supabase_worker_fences_document_commit(monkeypatch):
    class Response:
        def __init__(self, data):
            self.data = data
        def execute(self):
            return self

    class Client:
        def __init__(self):
            self.calls = []
            self.valid = False
        def rpc(self, name, params):
            self.calls.append((name, params))
            return Response(self.valid)

    class Adapter:
        embedder = Embedder()
        def get_doc(self, doc_id):
            return None

    worker = events.SupabaseWorker.__new__(events.SupabaseWorker)
    worker.client = Client()
    monkeypatch.setattr(memory, "settings", SimpleNamespace(memory_enabled=True))
    monkeypatch.setattr(memory, "get_store", Adapter)
    doc = memory.MemoryDoc("verdict:42", "verdict", "synthetic", "token_spike",
                           "synthetic incident", None, None, "2026-01-01")
    payload = {"event": "verdict", "doc": vars(doc)}
    with pytest.raises(RuntimeError, match="lease expired"):
        worker._process(7, "stale", payload)
    worker.client.valid = True
    assert worker._process(7, "current", payload)
    name, params = worker.client.calls[-1]
    assert name == "fj3_commit_memory_document"
    assert params["p_token"] == "current" and params["p_row"]["doc_id"] == doc.doc_id


def test_sqlite_expired_worker_cannot_overwrite_or_acknowledge(tmp_path):
    store = LocalStore(str(tmp_path / "fence.db"))
    adapter = SqliteMemoryStore(store, Embedder())
    doc = memory.MemoryDoc("verdict:42", "verdict", "synthetic", "token_spike",
                           "newer fix", "bounded", "healed", "2026-01-01")
    stale = memory.MemoryDoc("verdict:42", "verdict", "synthetic", "token_spike",
                             "old verdict", None, None, "2026-01-01")
    try:
        adapter.index_doc(doc)
        with store._conn:
            cursor = store._conn.execute(
                "INSERT INTO memory_event_outbox(doc_id,payload,lease_token,lease_until) VALUES(?,?,?,?)",
                (doc.doc_id, "{}", "stale", time.time() - 1))
            item_id = cursor.lastrowid
        assert not adapter.commit_event_document(stale, item_id, "stale")
        assert adapter.get_doc(doc.doc_id) == doc
        assert store._conn.execute("SELECT count(*) FROM memory_event_outbox").fetchone()[0] == 1
        with store._conn:
            store._conn.execute("UPDATE memory_event_outbox SET lease_token=?,lease_until=? WHERE id=?",
                                ("current", time.time() + 60, item_id))
        assert adapter.commit_event_document(stale, item_id, "current")
        assert adapter.get_doc(doc.doc_id) == doc
        assert store._conn.execute("SELECT count(*) FROM memory_event_outbox").fetchone()[0] == 0
    finally:
        store._conn.close()


def test_sqlite_postmortem_chunks_require_current_lease(tmp_path):
    store = LocalStore(str(tmp_path / "chunks.db"))
    adapter = SqliteMemoryStore(store, Embedder())
    doc = memory.MemoryDoc("postmortem:42", "postmortem", "synthetic", "token_spike",
                           "Symptoms: synthetic incident", None, None, "2026-01-01")
    try:
        with store._conn:
            cursor = store._conn.execute(
                "INSERT INTO memory_event_outbox(doc_id,payload,lease_token,lease_until) VALUES(?,?,?,?)",
                (doc.doc_id, "{}", "expired", time.time() - 1))
            item_id = cursor.lastrowid
        assert not adapter.commit_event_chunks(doc, item_id, "expired")
        assert store._conn.execute("SELECT count(*) FROM memory_docs").fetchone()[0] == 0
        with store._conn:
            store._conn.execute("UPDATE memory_event_outbox SET lease_token=?,lease_until=? WHERE id=?",
                                ("current", time.time() + 60, item_id))
        assert adapter.commit_event_chunks(doc, item_id, "current")
        assert adapter.get_doc("postmortem:42#0") is not None
        assert store._conn.execute("SELECT count(*) FROM memory_event_outbox").fetchone()[0] == 0
    finally:
        store._conn.close()


def test_two_sqlite_workers_retry_heal_before_verdict(tmp_path, monkeypatch):
    path = str(tmp_path / "two-workers.db")
    store = LocalStore(path)
    adapter = SqliteMemoryStore(store, Embedder())
    monkeypatch.setattr(memory, "settings", SimpleNamespace(memory_enabled=True))
    monkeypatch.setattr(memory, "get_store", lambda: adapter)
    patch = {"memory": [{"op": "set", "key": "retries", "value": 3}]}
    store.write_memory_with_heal_event("synthetic", {"retries": 3}, "human", 1, patch)
    assert store.insert_verdict_with_memory_event(verdict(), "synthetic") == 1
    first, second = events.Worker(path), events.Worker(path)
    try:
        assert first.flush(8)
        doc = adapter.get_doc("verdict:1")
        assert doc.outcome == "healed" and json.loads(doc.fix) == patch
        assert store._conn.execute("SELECT count(*) FROM memory_event_outbox").fetchone()[0] == 0
    finally:
        assert first.close()
        assert second.close()
        store._conn.close()
