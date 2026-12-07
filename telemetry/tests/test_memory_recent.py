from types import SimpleNamespace
from datetime import datetime, timezone

import pytest

from shared.store import LocalStore
from telemetry import memory
from telemetry.memory import Embedder, MemoryDoc, SqliteMemoryStore, SupabaseMemoryStore


def doc(doc_id, created_at):
    return MemoryDoc(doc_id, "verdict", "beta", "infinite_loop", "synthetic retry loop",
                     None, None, created_at)


class FakeClient:
    def __init__(self):
        self.rows = {}
        self.calls = []

    def table(self, name):
        assert name == "memory_docs"
        return self

    def upsert(self, row, on_conflict):
        self.rows[row["doc_id"]] = row
        return SimpleNamespace(execute=lambda: None)

    def rpc(self, name, params):
        assert name == "list_recent_memory"
        self.calls.append((name, params))
        self.count = params["p_limit"]
        return self

    def execute(self):
        rows = sorted(self.rows.values(), key=lambda row: row["doc_id"])
        def instant(row):
            try:
                dt = datetime.fromisoformat(row["created_at"].replace("Z", "+00:00"))
                return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)
            except (ValueError, OverflowError):
                return datetime.min.replace(tzinfo=timezone.utc)
        rows.sort(key=instant, reverse=True)
        return SimpleNamespace(data=[{key: row[key] for key in MemoryDoc.__dataclass_fields__}
                                     for row in rows[:self.count]])


@pytest.fixture(params=["sqlite", "supabase"])
def store(request, tmp_path):
    if request.param == "supabase":
        return SupabaseMemoryStore(FakeClient(), Embedder())
    backend = LocalStore(str(tmp_path / "recent.db"))
    request.addfinalizer(backend._conn.close)
    return SqliteMemoryStore(backend, Embedder())


def test_recent_orders_limits_and_returns_documents(store):
    assert store.list_recent() == []
    old = doc("old", "2026-11-01T00:00:00Z")
    a = doc("a", "2026-12-01T00:00:00Z")
    b = doc("b", "2026-12-01T00:00:00Z")
    for item in (old, b, a):
        store.index_doc(item)
    assert store.list_recent(2) == [a, b]
    assert store.list_recent() == [a, b, old]
    assert store.list_recent(0) == []
    assert store.list_recent(-1) == []
    if isinstance(store, SupabaseMemoryStore):
        assert ("list_recent_memory", {"p_limit": 2}) in store.client.calls


def test_recent_orders_instants_not_offset_text(store):
    items = [doc("older", "2026-12-01T10:00:00+02:00"),
             doc("newer", "2026-12-01T09:00:00Z"),
             doc("tie-b", "2026-12-01T04:00:00-05:00"),
             doc("tie-a", "2026-12-01T09:00:00"),
             doc("micro", "2026-12-01T09:00:00.000001Z"),
             doc("invalid", "not-a-timestamp")]
    for item in items:
        store.index_doc(item)
    assert [item.doc_id for item in store.list_recent()] == ["micro", "newer", "tie-a", "tie-b", "older", "invalid"]
    assert [item.doc_id for item in store.list_recent(2)] == ["micro", "newer"]


def test_public_recent_respects_feature_flag(monkeypatch):
    monkeypatch.setattr(memory, "settings", SimpleNamespace(memory_enabled=False))
    monkeypatch.setattr(memory, "get_store", lambda: pytest.fail("disabled memory opened store"))
    assert memory.list_recent() == []
    monkeypatch.setattr(memory, "settings", SimpleNamespace(memory_enabled=True))
    item = doc("a", "2026-12-01T00:00:00Z")
    monkeypatch.setattr(memory, "get_store", lambda: SimpleNamespace(list_recent=lambda limit: [item][:limit]))
    assert memory.list_recent(1) == [item]
    assert memory.list_recent(0) == []
