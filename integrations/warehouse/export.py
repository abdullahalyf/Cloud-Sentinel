"""Export a bounded, privacy-conscious analytics projection to daily Parquet files."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from collections import defaultdict

import duckdb

from integrations.warehouse.retention import snapshot_lock
from shared.store import WAREHOUSE_COLUMNS, get_store

SAVING_ACTIONS = {"KILL", "PAUSE", "TOOL_DENY", "TOOL_REWRITE"}


def _reuse_partitions(root: Path, run: Path, table: str, previous: dict, hashes: dict) -> list[str]:
    """Carry identical days forward into this self-contained snapshot."""
    old_id = previous.get("run", "")
    old_hashes = previous.get("partitions", {}).get(table, {})
    changed = []
    for day, digest in hashes.items():
        if not re.fullmatch(r"[0-9a-f]{32}", old_id) or old_hashes.get(day) != digest:
            changed.append(day)
            continue
        partition = Path(table) / f"date={day}"
        files = list((root / "runs" / old_id / partition).glob("*.parquet"))
        if not files:
            changed.append(day)
            continue
        dest = run / partition
        dest.mkdir(parents=True)
        for file in files:
            try:
                os.link(file, dest / file.name)
            except OSError:
                shutil.copyfile(file, dest / file.name)
    return changed


def export(root: Path, store=None, page_size: int = 1000, *, full: bool = False) -> dict:
    """Publish an export only after every table succeeds; old snapshots remain intact.

    High-water IDs bound each table, but this is not a cross-table database snapshot.
    """
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    with snapshot_lock(root):
        return _export(root, store, page_size, full)


def _export(root, store, page_size, full):
    if page_size < 1:
        raise ValueError("page_size must be positive")
    store = store or get_store()
    latest = root / "latest.json"
    previous = json.loads(latest.read_text(encoding="utf-8")) if latest.exists() and not full else {}
    partitions = {}
    run_id = uuid4().hex
    run = root / "runs" / run_id
    run.mkdir(parents=True)
    highwater = {table: store.warehouse_highwater(table) for table in WAREHOUSE_COLUMNS}
    counts = {}
    db = duckdb.connect()
    db.execute("SET TimeZone = 'UTC'")
    try:
        for table, cols in WAREHOUSE_COLUMNS.items():
            source = run / (table + ".jsonl")
            roi_file = run / "roi.jsonl"
            count = roi_count = after = 0
            digests = {table: defaultdict(hashlib.sha256), "roi": defaultdict(hashlib.sha256)}
            with source.open("w", encoding="utf-8") as output, roi_file.open("w", encoding="utf-8") if table == "actions" else open(os.devnull, "w") as roi:
                while after < highwater[table]:
                    rows = store.warehouse_page(table, after, page_size)
                    if not rows:
                        break
                    for row in rows:
                        row_id = int(row["id"])
                        if row_id <= after:
                            raise ValueError("warehouse page IDs must increase")
                        if row_id > highwater[table]:
                            break
                        after = row_id
                        stamp = datetime.fromisoformat(str(row["created_at"]).replace("Z", "+00:00"))
                        if stamp.tzinfo is None:
                            raise ValueError("warehouse timestamps must include a timezone")
                        row = {col: row.get(col) for col in cols}
                        row["created_at"] = stamp.astimezone(timezone.utc).isoformat()
                        line = json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n"
                        output.write(line)
                        day = row["created_at"][:10]
                        encoded = line.encode("utf-8")
                        digests[table][day].update(encoded)
                        count += 1
                        if table == "actions" and row.get("action") in SAVING_ACTIONS and float(row.get("usd_saved_estimate") or 0) > 0:
                            roi.write(line)
                            digests["roi"][day].update(encoded)
                            roi_count += 1
                    if int(rows[-1]["id"]) > highwater[table]:
                        break
            counts[table] = count
            datasets = [(table, source)]
            if table == "actions":
                datasets.append(("roi", roi_file))
            for name, file in datasets:
                hashes = {day: h.hexdigest() for day, h in digests[name].items()}
                partitions[name] = hashes
                changed = _reuse_partitions(root, run, name, previous, hashes)
                if changed:
                    # JSON types are explicitly declared so all-null pages remain queryable.
                    types = {col: ("BIGINT" if col == "id" else "DOUBLE" if col in ("cost_usd", "usd_saved_estimate") else "VARCHAR") for col in cols}
                    source_path = str(file).replace("'", "''")
                    schema = "{" + ", ".join(f"'{key}': '{value}'" for key, value in types.items()) + "}"
                    db.execute(f"CREATE OR REPLACE TEMP VIEW input_rows AS SELECT *, CAST(CAST(created_at AS TIMESTAMPTZ) AS DATE) AS date FROM read_json('{source_path}', columns = {schema}, format = 'newline_delimited')")
                    db.execute("CREATE OR REPLACE TEMP TABLE changed_days (day DATE)")
                    db.executemany("INSERT INTO changed_days VALUES (?)", [(day,) for day in changed])
                    db.execute("COPY (SELECT * FROM input_rows WHERE date IN (SELECT day FROM changed_days)) "
                               "TO ? (FORMAT PARQUET, PARTITION_BY (date), OVERWRITE_OR_IGNORE)",
                               [str(run / name)])
                file.unlink()
            if table == "actions":
                counts["roi"] = roi_count
    finally:
        db.close()
    manifest = {"version": 2, "run": run_id, "counts": counts, "highwater": highwater, "partitions": partitions}
    temporary = root / (".latest-" + run_id + ".json")
    temporary.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    os.replace(temporary, root / "latest.json")
    return manifest
