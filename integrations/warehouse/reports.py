"""DuckDB reports over the latest complete Parquet export."""
from __future__ import annotations

import csv
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import duckdb

from integrations.warehouse.retention import snapshot_lock
from shared.store import WAREHOUSE_COLUMNS

QUERIES = {
    "daily_spend": "SELECT date, agent_id, round(sum(coalesce(cost_usd, 0)), 4) AS spend_usd FROM spans GROUP BY 1,2 ORDER BY 1,2",
    "incidents_by_pattern": "SELECT coalesce(pattern, 'unknown') AS pattern, count(*) AS incidents FROM verdicts WHERE action IN ('PAUSE','KILL') GROUP BY 1 ORDER BY 2 DESC,1",
    "mean_time_to_pause": """SELECT count(*) AS matched_pauses, avg(seconds) AS mean_seconds FROM (
        SELECT epoch(CAST(p.created_at AS TIMESTAMPTZ) - max(CAST(a.created_at AS TIMESTAMPTZ))) AS seconds
        FROM actions p JOIN alerts a ON p.agent_id = a.agent_id AND CAST(a.created_at AS TIMESTAMPTZ) <= CAST(p.created_at AS TIMESTAMPTZ)
        AND CAST(a.created_at AS TIMESTAMPTZ) >= CAST(p.created_at AS TIMESTAMPTZ) - INTERVAL 1 HOUR
        WHERE p.action = 'PAUSE' GROUP BY p.id, p.created_at)""",
    "weekly_savings": "SELECT date_trunc('week', date) AS week, round(sum(usd_saved_estimate), 4) AS saved_usd FROM roi GROUP BY 1 ORDER BY 1",
    "top_tools_by_risk": "SELECT tool_name, count(*) AS interventions FROM tool_calls WHERE lower(coalesce(decision, '')) IN ('deny', 'denied', 'rewrite', 'rewritten', 'hold', 'held', 'pending', 'timeout') OR decided_by IN ('human', 'mcp', 'timeout') GROUP BY 1 ORDER BY 2 DESC,1",
}


def report(root: Path, days: int = 7, now: datetime | None = None) -> dict:
    if days < 1:
        raise ValueError("days must be positive")
    root = Path(root)
    with snapshot_lock(root):
        return _report(root, days, now)


def _report(root, days, now):
    manifest = json.loads((root / "latest.json").read_text(encoding="utf-8"))
    run_id = manifest["run"]
    if len(run_id) != 32 or any(c not in "0123456789abcdef" for c in run_id):
        raise ValueError("invalid warehouse manifest")
    run = root / "runs" / run_id
    end = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    cutoff = end - timedelta(days=days)
    db = duckdb.connect()
    db.execute("SET TimeZone = 'UTC'")
    results = {}
    try:
        for name in (*WAREHOUSE_COLUMNS, "roi"):
            cols = WAREHOUSE_COLUMNS["actions" if name == "roi" else name]
            if manifest["counts"].get(name, 0):
                path = str(run / name / "date=*" / "*.parquet").replace("'", "''")
                query = f"SELECT * FROM read_parquet('{path}', hive_partitioning=true) WHERE CAST(created_at AS TIMESTAMPTZ) >= ? AND CAST(created_at AS TIMESTAMPTZ) <= ?"
                # A temporary table supports bound parameters, unlike CREATE VIEW.
                db.execute(f"CREATE TEMP TABLE {name} AS " + query, [cutoff, end])
            else:
                columns = [f"CAST(NULL AS {'BIGINT' if c == 'id' else 'DOUBLE' if c in ('cost_usd', 'usd_saved_estimate') else 'VARCHAR'}) AS {c}" for c in cols]
                db.execute(f"CREATE TEMP TABLE {name} AS SELECT " + ", ".join(columns) + ", CAST(NULL AS DATE) AS date WHERE false")
        out = root / "reports"
        out.mkdir(parents=True, exist_ok=True)
        markdown = ["# Warehouse report", "", f"Window: last {days} days (UTC); export {run_id}.", "", "Pause latency is an estimate: time from the most recent alert for the same agent within one hour to a PAUSE action. Unmatched pauses are excluded.", "", "Tool risk is the count of held, denied, or rewritten calls, including human/MCP/timeout decisions.", ""]
        for name, query in QUERIES.items():
            cursor = db.execute(query)
            headers = [x[0] for x in cursor.description]
            rows = cursor.fetchall()
            results[name] = [dict(zip(headers, row)) for row in rows]
            with (out / (name + ".csv")).open("w", encoding="utf-8", newline="") as file:
                writer = csv.writer(file)
                writer.writerow(headers)
                for row in rows:
                    writer.writerow("'" + v if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@"))
                                    else v for v in row)
            markdown.extend([f"## {name.replace('_', ' ').title()}", "", "| " + " | ".join(headers) + " |", "| " + " | ".join(['---'] * len(headers)) + " |"])
            markdown.extend("| " + " | ".join(str(v).replace('|', '\\|').replace('\n', ' ') if v is not None else '' for v in row) + " |" for row in rows)
            markdown.append("")
        (out / "report.md").write_text("\n".join(markdown), encoding="utf-8")
        return results
    finally:
        db.close()
