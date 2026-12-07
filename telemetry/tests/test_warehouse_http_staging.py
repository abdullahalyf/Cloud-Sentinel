"""Opt-in end-to-end warehouse test, against an explicitly selected staging project."""
import os
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit
from uuid import uuid4

import duckdb
import pytest

from integrations.warehouse.export import export
from integrations.warehouse.reports import report
from shared.store import LocalStore, SupabaseStore, WAREHOUSE_COLUMNS


def test_warehouse_http_staging(tmp_path):
    url = os.environ.get("CS_TEST_SUPABASE_URL", "")
    key = os.environ.get("CS_TEST_SUPABASE_KEY", "")
    ref = os.environ.get("CS_TEST_SUPABASE_REF", "")
    if not (url and key and ref):
        pytest.skip("Explicit staging URL, secret key and project ref required")
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or parsed.hostname != f"{ref}.supabase.co"
            or parsed.username or parsed.password or parsed.port
            or parsed.path not in ("", "/") or parsed.query or parsed.fragment):
        pytest.fail("Staging URL does not match the explicitly selected project ref")

    source = SupabaseStore(url, key)
    local = LocalStore(":memory:")
    agent = "fj7-staging-" + uuid4().hex
    now = datetime.now(timezone.utc)
    stamp = (now - timedelta(minutes=5)).isoformat()
    rows = {
        "spans": {"agent_id": agent, "created_at": stamp, "operation": "chat", "cost_usd": 1.25},
        "verdicts": {"agent_id": agent, "created_at": stamp, "source": "fallback", "action": "PAUSE", "confidence": 0.9, "pattern": "token_spike", "reason": "synthetic"},
        "actions": {"agent_id": agent, "created_at": stamp, "action": "PAUSE", "actor": "test", "reason": "synthetic", "usd_saved_estimate": 5},
        "alerts": {"agent_id": agent, "created_at": stamp, "severity": "warning", "rule": "token_spike", "message": "synthetic"},
        "tool_calls": {"agent_id": agent, "created_at": stamp, "tool_name": "fj7_synthetic_tool", "decision": "deny", "decided_by": ""},
    }
    try:
        for table, row in rows.items():
            result = source._db.table(table).insert(row).execute().data
            assert result and result[0]["agent_id"] == agent
            local._insert(table, {**row, "id": result[0]["id"]})
        remote_manifest = export(tmp_path / "remote", source, page_size=2)
        refreshed = export(tmp_path / "remote", source, page_size=2)
        assert refreshed["counts"] == remote_manifest["counts"]
        assert refreshed["partitions"] == remote_manifest["partitions"]
        remote_manifest = refreshed
        local_manifest = export(tmp_path / "local", local, page_size=2)
        db = duckdb.connect()
        try:
            for table in (*WAREHOUSE_COLUMNS, "roi"):
                columns = WAREHOUSE_COLUMNS["actions" if table == "roi" else table]
                column_list = ", ".join(columns)
                def fetch(root, manifest):
                    path = str(root / "runs" / manifest["run"] / table / "date=*" / "*.parquet")
                    return db.execute(f"SELECT {column_list} FROM read_parquet(?, hive_partitioning=true) WHERE agent_id = ?", [path, agent]).fetchall()
                assert fetch(tmp_path / "remote", remote_manifest) == fetch(tmp_path / "local", local_manifest)
                assert len(fetch(tmp_path / "remote", remote_manifest)) == 1
        finally:
            db.close()
        remote_report = report(tmp_path / "remote", 7, now)
        local_report = report(tmp_path / "local", 7, now)
        assert [r for r in remote_report["daily_spend"] if r["agent_id"] == agent] == local_report["daily_spend"]
        assert [r for r in remote_report["top_tools_by_risk"] if r["tool_name"] == "fj7_synthetic_tool"] == local_report["top_tools_by_risk"]
        assert (tmp_path / "remote" / "reports" / "report.md").exists()
    finally:
        # Delete only this test's UUID-tagged fixtures, even after an assertion failure.
        for table in reversed(rows):
            source._db.table(table).delete().eq("agent_id", agent).execute()
        for table in rows:
            assert not source._db.table(table).select("id").eq("agent_id", agent).limit(1).execute().data


def test_staging_scenario_with_fake_api(tmp_path, monkeypatch):
    """Check the staging scenario and cleanup even when CI has no cloud credentials."""
    from telemetry.tests.test_supabase_store_reads import make_supabase

    source, fake = make_supabase(monkeypatch)
    monkeypatch.setenv("CS_TEST_SUPABASE_URL", "https://test.supabase.co")
    monkeypatch.setenv("CS_TEST_SUPABASE_KEY", "fake")
    monkeypatch.setenv("CS_TEST_SUPABASE_REF", "test")
    monkeypatch.setattr(__import__(__name__, fromlist=["SupabaseStore"]), "SupabaseStore", lambda *_: source)
    test_warehouse_http_staging(tmp_path)
    assert all(not fake.tables.get(table) for table in WAREHOUSE_COLUMNS)
