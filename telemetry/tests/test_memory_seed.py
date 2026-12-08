from contextlib import closing
from dataclasses import replace
import json
import os
import subprocess
import sys
from types import SimpleNamespace

import pytest

from shared.store import LocalStore
from telemetry.memory import Embedder, SqliteMemoryStore, SupabaseMemoryStore
from telemetry.memory import seed
from telemetry.tests.test_memory_search import LOOP, QUERY


@pytest.fixture
def sqlite_store(tmp_path):
    backend = LocalStore(str(tmp_path / "seed.db"))
    with closing(backend._conn):
        yield SqliteMemoryStore(backend, Embedder())


def test_seed_data_is_synthetic_complete_and_stable():
    records = [json.loads(line) for line in seed.DEMO_FILE.read_text(encoding="utf-8").splitlines()]
    assert len(records) == 20
    assert all(record["source"] == "synthetic" and record["company"] == "ShopBD" for record in records)
    assert {row["pattern"] for row in records} == {
        "infinite_loop", "semantic_loop", "token_bomb", "risky_tool", "prompt_injection", "budget_exceeded"}
    docs = seed.demo_documents()
    assert len({doc.doc_id for doc in docs}) == 20
    assert all(doc.doc_id.startswith("demo:shopbd:") and doc.fix and doc.outcome for doc in docs)
    assert docs == seed.demo_documents()


def test_disabled_does_not_open_store(monkeypatch):
    monkeypatch.setattr(seed, "settings", SimpleNamespace(memory_enabled=False))
    monkeypatch.setattr(seed, "get_store", lambda: pytest.fail("disabled memory opened"))
    assert seed.ensure_demo_seed() == 0
    assert seed.seed_demo(force=True) == 0


def test_empty_seed_idempotent_and_finds_orders(sqlite_store, monkeypatch):
    monkeypatch.setattr(seed, "settings", SimpleNamespace(memory_enabled=True))
    monkeypatch.setattr(seed, "get_store", lambda: sqlite_store)
    assert seed.ensure_demo_seed() == 20
    assert seed.ensure_demo_seed() == 0
    assert seed.seed_demo(force=True) == 20
    assert sqlite_store.db.execute("select count(*) from memory_docs").fetchone()[0] == 20
    assert sqlite_store.db.execute("select count(*) from memory_fts").fetchone()[0] == 20
    result = sqlite_store.search_similar(QUERY)
    assert result[0].doc.pattern == "infinite_loop"


def test_seed_matches_paraphrased_order_status_with_detector_filter(sqlite_store):
    for doc in seed.demo_documents():
        sqlite_store.index_doc(doc)
    matches = sqlite_store.search_similar(
        "Where is the order? Check its current status. Ask orders_api for the order details again.",
        pattern="semantic_loop",
    )
    assert any(match.doc.doc_id == "demo:shopbd:orders-loop-01" for match in matches)


def test_nonempty_store_is_preserved_and_force_keeps_other_data(sqlite_store, monkeypatch):
    monkeypatch.setattr(seed, "settings", SimpleNamespace(memory_enabled=True))
    monkeypatch.setattr(seed, "get_store", lambda: sqlite_store)
    sqlite_store.index_doc(LOOP)
    assert seed.ensure_demo_seed() == 0
    assert sqlite_store.db.execute("select count(*) from memory_docs").fetchone()[0] == 1
    assert seed.seed_demo(force=True) == 20
    assert sqlite_store.db.execute("select count(*) from memory_docs").fetchone()[0] == 21
    assert sqlite_store.search_similar(LOOP.text)[0].doc == LOOP


def test_failure_can_resume_with_force(sqlite_store, monkeypatch):
    monkeypatch.setattr(seed, "settings", SimpleNamespace(memory_enabled=True))
    monkeypatch.setattr(seed, "get_store", lambda: sqlite_store)
    original = sqlite_store.index_doc
    def fail_after_first(doc):
        if sqlite_store.db.execute("select count(*) from memory_docs").fetchone()[0] == 1:
            raise RuntimeError("synthetic provider failure")
        original(doc)
    monkeypatch.setattr(sqlite_store, "index_doc", fail_after_first)
    with pytest.raises(RuntimeError, match="provider failure"):
        seed.ensure_demo_seed()
    monkeypatch.setattr(sqlite_store, "index_doc", original)
    assert seed.seed_demo(force=True) == 20
    assert sqlite_store.db.execute("select count(*) from memory_docs").fetchone()[0] == 20


def test_fake_supabase_empty_and_existing(monkeypatch):
    class Client:
        def __init__(self):
            self.rows = {}
        def table(self, name):
            assert name == "memory_docs"
            return self
        def select(self, columns):
            assert columns == "doc_id"
            return self
        def limit(self, count):
            assert count == 1
            return self
        def upsert(self, row, on_conflict):
            assert on_conflict == "doc_id"
            self.rows[row["doc_id"]] = row
            return self
        def execute(self):
            return SimpleNamespace(data=list(self.rows.values())[:1])
    client = Client()
    monkeypatch.setattr(seed, "settings", SimpleNamespace(memory_enabled=True))
    monkeypatch.setattr(seed, "get_store", lambda: SupabaseMemoryStore(client, Embedder()))
    assert seed.ensure_demo_seed() == 20
    assert seed.ensure_demo_seed() == 0
    assert seed.seed_demo(force=True) == 20
    assert len(client.rows) == 20


def test_cli_runs_offline_with_temporary_sqlite(tmp_path):
    env = os.environ.copy()
    env.update({"CS_MEMORY_ENABLED": "true", "CS_EMBED_PROVIDER": "hash", "CS_EMBED_MODEL": "",
                "LOCAL_DB_PATH": str(tmp_path / "cli.db"), "SUPABASE_URL": "", "SUPABASE_KEY": ""})
    command = [sys.executable, "-m", "telemetry.memory.seed", "--demo"]
    first = subprocess.run(command, env=env, text=True, capture_output=True, timeout=30)
    second = subprocess.run(command, env=env, text=True, capture_output=True, timeout=30)
    assert first.returncode == 0, first.stderr
    assert "Seeded 20" in first.stdout
    assert second.returncode == 0, second.stderr
    assert "no incidents seeded" in second.stdout
