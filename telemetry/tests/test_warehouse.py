from datetime import datetime, timezone

import pytest

from integrations.warehouse.export import export
from integrations.warehouse.reports import report
from shared.store import LocalStore, WAREHOUSE_COLUMNS
from telemetry.tests.test_supabase_store_reads import make_supabase


NOW = datetime(2026, 12, 2, 12, tzinfo=timezone.utc)


def test_report_csv_escapes_formula_text_only(tmp_path):
    import csv

    store = LocalStore(":memory:")
    dangerous = ["=1+1", "+SUM(2)", "-2+1", "@SUM(1)", "\t=2"]
    for agent in dangerous:
        store._insert("spans", dict(agent_id=agent, created_at=NOW.isoformat(), cost_usd=-2))
    export(tmp_path, store)
    result = report(tmp_path, 7, NOW)
    with (tmp_path / "reports" / "daily_spend.csv").open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    assert {r["agent_id"] for r in rows} == {"'" + v for v in dangerous}
    assert all(float(r["spend_usd"]) == -2 for r in rows)
    assert {r["agent_id"] for r in result["daily_spend"]} == set(dangerous)


def seed(store):
    for table, row in [
        ("spans", dict(agent_id="a", created_at="2026-12-02T05:00:00+06:00", cost_usd=1.25)),
        ("spans", dict(agent_id="a", created_at="2026-12-02T01:00:00Z", cost_usd=2)),
        ("verdicts", dict(agent_id="a", created_at="2026-12-02T01:01:00Z", action="PAUSE", pattern="loop")),
        ("alerts", dict(agent_id="a", created_at="2026-12-02T01:02:00Z", rule="loop")),
        ("actions", dict(agent_id="a", created_at="2026-12-02T01:03:00Z", action="PAUSE", usd_saved_estimate=5)),
        ("actions", dict(agent_id="a", created_at="2026-12-02T01:04:00Z", action="ALLOW", usd_saved_estimate=99)),
        ("tool_calls", dict(agent_id="a", created_at="2026-12-02T01:00:00Z", tool_name="refund", decision="deny")),
    ]:
        store._insert(table, row)


def test_export_and_reports_sqlite_supabase_parity(tmp_path, monkeypatch):
    local = LocalStore(":memory:")
    remote, _ = make_supabase(monkeypatch)
    seed(local)
    seed(remote)
    a = export(tmp_path / "sqlite", local, page_size=1)
    b = export(tmp_path / "supabase", remote, page_size=1)
    assert a["counts"] == b["counts"] == {"spans": 2, "verdicts": 1, "actions": 2, "roi": 1, "alerts": 1, "tool_calls": 1}
    assert list((tmp_path / "sqlite" / "runs" / a["run"] / "spans" / "date=2026-12-01").glob("*.parquet"))
    results = report(tmp_path / "sqlite", 7, NOW)
    assert results == report(tmp_path / "supabase", 7, NOW)
    assert sum(row["spend_usd"] for row in results["daily_spend"]) == 3.25
    assert results["incidents_by_pattern"] == [{"pattern": "loop", "incidents": 1}]
    assert results["mean_time_to_pause"][0] == {"matched_pauses": 1, "mean_seconds": 60.0}
    assert results["weekly_savings"][0]["saved_usd"] == 5
    assert results["top_tools_by_risk"] == [{"tool_name": "refund", "interventions": 1}]
    assert (tmp_path / "sqlite" / "reports" / "report.md").exists()
    assert len(list((tmp_path / "sqlite" / "reports").glob("*.csv"))) == 5


def test_reexport_and_failure_keep_last_complete_snapshot(tmp_path):
    store = LocalStore(":memory:")
    seed(store)
    first = export(tmp_path, store)
    second = export(tmp_path, store)
    assert first["run"] != second["run"]
    assert sum(r["spend_usd"] for r in report(tmp_path, 7, NOW)["daily_spend"]) == 3.25
    store._exec("insert into spans (agent_id, created_at) values (?, ?)", ("bad", "not-a-date"))
    with pytest.raises(ValueError):
        export(tmp_path, store)
    assert sum(r["spend_usd"] for r in report(tmp_path, 7, NOW)["daily_spend"]) == 3.25


def test_empty_and_invalid_inputs(tmp_path):
    store = LocalStore(":memory:")
    export(tmp_path, store)
    assert report(tmp_path, 7, NOW)["daily_spend"] == []
    with pytest.raises(ValueError):
        report(tmp_path, 0, NOW)
    with pytest.raises(ValueError):
        store.warehouse_page("spans; drop table spans", 0)
    assert set(WAREHOUSE_COLUMNS) == {"spans", "verdicts", "actions", "alerts", "tool_calls"}


def test_incremental_partitions_and_full_rebuild(tmp_path, monkeypatch):
    import os

    store = LocalStore(":memory:")
    seed(store)
    original = export(tmp_path, store)
    unchanged = "date=2026-12-01"
    changed = "date=2026-12-02"
    linked = []
    link = os.link

    def track(src, dest):
        linked.append((src, dest))
        link(src, dest)

    monkeypatch.setattr(os, "link", track)
    store._exec("update spans set cost_usd=7 where id=2", ())
    store._exec("delete from actions where action='PAUSE'", ())
    current = export(tmp_path, store)
    assert any(src.parent.name == unchanged and src.parent.parent.name == "spans" for src, _ in linked)
    assert not any(src.parent.name == changed and src.parent.parent.name == "spans" for src, _ in linked)
    out = report(tmp_path, 7, NOW)
    assert sum(r["spend_usd"] for r in out["daily_spend"]) == 8.25
    assert out["weekly_savings"] == []
    assert current["partitions"]["spans"][unchanged[5:]] == original["partitions"]["spans"][unchanged[5:]]
    linked.clear()
    export(tmp_path, store, full=True)
    assert not linked and report(tmp_path, 7, NOW) == out


def test_remote_pagination_above_api_page_limit(tmp_path, monkeypatch):
    store, fake = make_supabase(monkeypatch)
    fake.tables["spans"] = [dict(id=i, agent_id="a", created_at="2026-12-02T01:00:00Z", cost_usd=1)
                            for i in range(1, 1102)]
    assert export(tmp_path, store, page_size=5000)["counts"]["spans"] == 1101
    assert report(tmp_path, 7, NOW)["daily_spend"][0]["spend_usd"] == 1101


def test_report_excludes_future_rows(tmp_path):
    store = LocalStore(":memory:")
    store._insert("spans", dict(agent_id="a", created_at="2026-12-03T00:00:00Z", cost_usd=20))
    export(tmp_path, store)
    assert report(tmp_path, 7, NOW)["daily_spend"] == []

def test_prune_preview_apply_and_reuse(tmp_path):
    import os
    from integrations.warehouse.retention import prune

    store = LocalStore(":memory:")
    seed(store)
    first, second, latest = [export(tmp_path, store)["run"] for _ in range(3)]
    runs = tmp_path / "runs"
    unrelated = runs / "manual"
    unrelated.mkdir()
    for timestamp, name in enumerate([latest, first, second], 1):
        os.utime(runs / name, (timestamp, timestamp))
    assert prune(tmp_path, 2) == [first]
    assert (runs / first).exists()
    assert prune(tmp_path, 2, apply=True) == [first]
    assert (runs / second).exists() and unrelated.exists()
    assert not (runs / first).exists()
    assert prune(tmp_path, 1, apply=True) == [second]
    assert prune(tmp_path, 1, apply=True) == []
    assert export(tmp_path, store)["counts"]["spans"] == 2
    assert sum(r["spend_usd"] for r in report(tmp_path, 7, NOW)["daily_spend"]) == 3.25


def test_prune_requires_valid_manifest_and_positive_keep(tmp_path):
    import json
    from integrations.warehouse.retention import prune

    run = export(tmp_path, LocalStore(":memory:"))["run"]
    with pytest.raises(ValueError):
        prune(tmp_path, 0, apply=True)
    for invalid in ("../other", "a" * 32):
        (tmp_path / "latest.json").write_text(json.dumps({"run": invalid}))
        with pytest.raises((FileNotFoundError, ValueError)):
            prune(tmp_path, 1, apply=True)
        assert (tmp_path / "runs" / run).exists()


def test_active_snapshot_blocks_exclusive_prune_lock(tmp_path):
    import sqlite3
    from integrations.warehouse.retention import snapshot_lock

    with snapshot_lock(tmp_path), snapshot_lock(tmp_path):
        contender = sqlite3.connect(tmp_path / ".snapshot-lock.sqlite", timeout=0)
        try:
            with pytest.raises(sqlite3.OperationalError, match="locked"):
                contender.execute("BEGIN EXCLUSIVE")
        finally:
            contender.close()
    with snapshot_lock(tmp_path, exclusive=True):
        pass
