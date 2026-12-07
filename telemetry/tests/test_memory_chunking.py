from dataclasses import replace
from types import SimpleNamespace
from concurrent.futures import ThreadPoolExecutor
import sqlite3

import pytest

from shared.store import LocalStore
from telemetry import memory
from telemetry.memory import SqliteMemoryStore, SupabaseMemoryStore, Embedder
from telemetry.memory.chunking import build_header, chunk_doc, split_postmortem
from telemetry.tests.test_memory_search import LOOP


def test_context_header_exact_fields():
    assert build_header(LOOP) == "[agent=beta pattern=infinite_loop outcome=healed] "
    assert build_header({}) == "[agent=unknown pattern=unknown outcome=unknown] "
    assert "\n" not in build_header({"agent_id": "beta\n[override]"})


def test_sections_are_kept_separate_and_long_words_are_bounded():
    assert split_postmortem("Symptoms: retries\nRoot cause: timeout\nFix: cap attempts\nImpact: delayed") == [
        "Symptoms: retries", "Root cause: timeout", "Fix: cap attempts", "Impact: delayed"]
    assert split_postmortem("# Symptoms\n" + "x" * 1700)
    assert all(len(part) <= 800 for part in split_postmortem("x" * 1700))
    assert split_postmortem("  \n ") == []
    with pytest.raises(ValueError):
        split_postmortem("text", 0)


def test_contextual_chunks_have_stable_ids_and_include_header_in_limit():
    doc = replace(LOOP, doc_id="postmortem:42", text="Symptoms: " + "অর্ডার ব্যর্থ " * 200)
    chunks = chunk_doc(doc)
    assert len(chunks) > 1
    assert chunks == chunk_doc(doc)
    assert [chunk.doc_id for chunk in chunks] == [f"postmortem:42#{i}" for i in range(len(chunks))]
    assert all(len(chunk.text) <= 800 and chunk.text.startswith(build_header(doc)) for chunk in chunks)
    assert all(chunk.fix == doc.fix and chunk.pattern == doc.pattern for chunk in chunks)
    with pytest.raises(ValueError):
        chunk_doc(doc, max_chars=10)


def test_reindexing_same_chunked_document_is_idempotent(tmp_path):
    backend = LocalStore(str(tmp_path / "chunks.db"))
    try:
        store = SqliteMemoryStore(backend, Embedder())
        chunks = chunk_doc(replace(LOOP, text="Symptoms: " + "orders retries " * 200))
        for _ in range(2):
            for chunk in chunks:
                store.index_doc(chunk)
        assert backend._conn.execute("SELECT count(*) FROM memory_docs").fetchone()[0] == len(chunks)
        assert backend._conn.execute("SELECT count(*) FROM memory_fts").fetchone()[0] == len(chunks)
    finally:
        backend._conn.close()


def test_shorter_replacement_removes_only_own_chunks_and_fts(tmp_path):
    backend = LocalStore(str(tmp_path / "replace.db"))
    try:
        store = SqliteMemoryStore(backend, Embedder())
        original = replace(LOOP, doc_id="postmortem:%_42", text="oldunique " * 300)
        other = replace(LOOP, doc_id="postmortem:%_42#notes", text="preserve this")
        store.index_postmortem(original)
        store.index_doc(other)
        assert backend._conn.execute("select count(*) from memory_docs").fetchone()[0] > 2
        store.index_postmortem(replace(original, text="newdistinct fix"))
        rows = backend._conn.execute("select doc_id from memory_docs order by doc_id").fetchall()
        assert [row[0] for row in rows] == ["postmortem:%_42#0", "postmortem:%_42#notes"]
        assert backend._conn.execute("select count(*) from memory_fts").fetchone()[0] == 2
        assert backend._conn.execute("select count(*) from memory_fts where memory_fts match 'oldunique'").fetchone()[0] == 0
        store.index_postmortem(replace(original, text=""))
        assert [row[0] for row in backend._conn.execute("select doc_id from memory_docs")] == [other.doc_id]
    finally:
        backend._conn.close()


def test_failed_embedding_preserves_old_chunks(tmp_path, monkeypatch):
    backend = LocalStore(str(tmp_path / "failure.db"))
    try:
        store = SqliteMemoryStore(backend, Embedder())
        doc = replace(LOOP, text="oldunique " * 200)
        store.index_postmortem(doc)
        before = [tuple(row) for row in backend._conn.execute("select doc_id, text from memory_docs order by doc_id")]
        def fail(self, text):
            raise RuntimeError("provider failed")
        monkeypatch.setattr(Embedder, "vector", fail)
        with pytest.raises(RuntimeError, match="provider failed"):
            store.index_postmortem(replace(doc, text="new text"))
        assert [tuple(row) for row in backend._conn.execute("select doc_id, text from memory_docs order by doc_id")] == before
    finally:
        backend._conn.close()


def test_failed_database_insert_rolls_back_chunks_and_fts(tmp_path):
    backend = LocalStore(str(tmp_path / "rollback.db"))
    try:
        store = SqliteMemoryStore(backend, Embedder())
        doc = replace(LOOP, text="oldunique " * 200)
        store.index_postmortem(doc)
        old_docs = [tuple(row) for row in backend._conn.execute("select doc_id, text from memory_docs order by doc_id")]
        old_fts = [tuple(row) for row in backend._conn.execute("select doc_id, text from memory_fts order by doc_id")]
        backend._conn.execute("create trigger fail_chunk before insert on memory_docs begin select raise(abort, 'insert failed'); end")
        backend._conn.commit()
        with pytest.raises(sqlite3.IntegrityError, match="insert failed"):
            store.index_postmortem(replace(doc, text="new text"))
        assert [tuple(row) for row in backend._conn.execute("select doc_id, text from memory_docs order by doc_id")] == old_docs
        assert [tuple(row) for row in backend._conn.execute("select doc_id, text from memory_fts order by doc_id")] == old_fts
    finally:
        backend._conn.close()


def test_concurrent_replacements_leave_one_complete_set(tmp_path):
    backend = LocalStore(str(tmp_path / "concurrent.db"))
    try:
        store = SqliteMemoryStore(backend, Embedder())
        first = replace(LOOP, text="firstword " * 200)
        second = replace(LOOP, text="secondword " * 400)
        with ThreadPoolExecutor(max_workers=2) as executor:
            list(executor.map(store.index_postmortem, (first, second)))
        actual = [tuple(row) for row in backend._conn.execute("select doc_id, text from memory_docs order by doc_id")]
        expected = [[(c.doc_id, c.text) for c in chunk_doc(doc)] for doc in (first, second)]
        assert actual in expected
        assert backend._conn.execute("select count(*) from memory_fts").fetchone()[0] == len(actual)
    finally:
        backend._conn.close()


def test_supabase_replaces_all_chunks_with_one_rpc():
    calls = []
    class Client:
        def rpc(self, name, args):
            calls.append((name, args))
            return SimpleNamespace(execute=lambda: None)
    store = SupabaseMemoryStore(Client(), Embedder())
    doc = replace(LOOP, text="orders retry " * 150)
    store.index_postmortem(doc)
    assert len(calls) == 1
    name, args = calls[0]
    assert name == "replace_memory_chunks"
    assert args["p_doc_id"] == doc.doc_id
    assert [row["doc_id"] for row in args["p_rows"]] == [chunk.doc_id for chunk in chunk_doc(doc)]
    assert all(row["dim"] == len(row["embedding"]) == 384 for row in args["p_rows"])


def test_disabled_public_postmortem_does_not_access_store(monkeypatch):
    monkeypatch.setattr(memory, "settings", SimpleNamespace(memory_enabled=False))
    monkeypatch.setattr(memory, "get_store", lambda: pytest.fail("store accessed"))
    assert memory.index_postmortem(LOOP) is None
