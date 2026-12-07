import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from shared.store import LocalStore
from telemetry import memory
from telemetry.memory import Embedder, SqliteMemoryStore, SupabaseMemoryStore
from telemetry.memory.importer import import_file
from telemetry.tests.test_memory_search import FakeSupabase


HEADER = "agent_id,pattern,symptoms,root_cause,fix,outcome,created_at\n"
ROW = "beta,infinite_loop,বারবার অর্ডার ব্যর্থ,timeout,সীমিত পুনরায় চেষ্টা,healed,2026-11-01T10:00:00Z\n"


@pytest.fixture
def store(tmp_path, monkeypatch):
    backend = LocalStore(str(tmp_path / "history.db"))
    adapter = SqliteMemoryStore(backend, Embedder())
    monkeypatch.setattr(memory, "get_store", lambda: adapter)
    monkeypatch.setattr(memory, "settings", SimpleNamespace(memory_enabled=True))
    yield adapter
    backend._conn.close()


def test_csv_bom_duplicates_and_existing_docs(store):
    result = import_file(("\ufeff" + HEADER + ROW + ROW).encode(), format="csv")
    assert result == {"imported": 1, "skipped": 1, "errors": []}
    assert import_file((HEADER + ROW).encode(), format="csv")["skipped"] == 1
    row = store.db.execute("select kind, text from memory_docs").fetchone()
    assert row["kind"] == "import" and "অর্ডার" in row["text"]


def test_oversized_multiline_csv_error_starts_on_actual_line(store):
    import csv

    huge = '"before ""quoted""\n' + "x" * (csv.field_size_limit() + 1) + '\ncontinued"'
    bad = ROW.replace("timeout", huge)
    data = HEADER + "\n" + ROW + bad + ROW.replace("beta", "next")
    result = import_file(data.encode(), format="csv")
    assert result == {"imported": 2, "skipped": 0,
                      "errors": [{"line": 4, "message": "CSV field exceeds the size limit"}]}


def test_provider_outage_stops_import_and_keeps_progress(store, monkeypatch):
    original = store.index_doc
    attempted = []

    def index(doc):
        attempted.append(doc.agent_id)
        if doc.agent_id == "next":
            raise memory.MemoryUnavailable("synthetic provider details")
        original(doc)

    monkeypatch.setattr(store, "index_doc", index)
    data = HEADER + ROW + ROW.replace("beta", "next") + ROW.replace("beta", "last")
    result = import_file(data.encode(), format="csv")
    assert attempted == ["beta", "next"]
    assert result["imported"] == 1 and result["errors"][0]["line"] == 3
    assert "provider details" not in str(result)


def test_jsonl_errors_are_per_line_and_good_rows_import(store, tmp_path):
    good = dict(agent_id="beta", pattern="token_spike", symptoms="Synthetic spike",
                root_cause="loop", fix="limit", outcome="healed", created_at="2026-11-01T10:00:00Z")
    bad = {**good, "outcome": "not-valid"}
    path = tmp_path / "history.jsonl"
    path.write_text(json.dumps(good) + "\n{bad\n" + json.dumps(bad) + "\n", encoding="utf-8")
    result = import_file(path)
    assert result["imported"] == 1
    assert [error["line"] for error in result["errors"]] == [2, 3]


def test_invalid_encoding_format_and_limits(store, tmp_path):
    assert "UTF-8" in import_file(b"\xff", format="csv")["errors"][0]["message"]
    assert import_file(b"stuff", format="xml")["errors"]
    assert import_file(b"x" * (5 * 1024 * 1024 + 1), format="csv")["errors"]
    assert import_file((HEADER + ROW * 3).encode(), format="csv", max_rows=2)["errors"]
    result = import_file(b"{bad\n{bad\n{bad\n", format="jsonl", max_rows=2)
    assert [entry["line"] for entry in result["errors"]] == [1, 2, 3]
    assert "limit" in result["errors"][-1]["message"]


def test_numeric_timestamp_is_not_accepted(store):
    row = dict(agent_id="beta", pattern="token_spike", symptoms="spike",
               root_cause="loop", fix="limit", outcome="healed", created_at=123)
    result = import_file(json.dumps(row).encode(), format="jsonl")
    assert result["imported"] == 0 and result["errors"][0]["line"] == 1


def test_missing_column_and_disabled_memory(store, monkeypatch):
    assert import_file(b"agent_id,symptoms\na,b\n", format="csv")["errors"]
    monkeypatch.setattr(memory, "settings", SimpleNamespace(memory_enabled=False))
    result = import_file((HEADER + ROW).encode(), format="csv")
    assert result["imported"] == 0 and result["errors"]


def test_sample_imports_twenty_synthetic_rows(store):
    sample = Path(__file__).parents[1] / "memory/examples/incident-history.sample.csv"
    result = import_file(sample)
    assert result == {"imported": 20, "skipped": 0, "errors": []}


def test_fake_supabase_duplicate_import_matches_sqlite(monkeypatch):
    adapter = SupabaseMemoryStore(FakeSupabase(), Embedder())
    monkeypatch.setattr(memory, "get_store", lambda: adapter)
    monkeypatch.setattr(memory, "settings", SimpleNamespace(memory_enabled=True))
    data = (HEADER + ROW + ROW).encode("utf-8")
    assert import_file(data, format="csv") == {"imported": 1, "skipped": 1, "errors": []}
    assert import_file(data, format="csv")["skipped"] == 2
