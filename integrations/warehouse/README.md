# Analytics warehouse

Opt in with `python -m integrations.warehouse report --days 7`; this exports the configured `get_store()` to `data/warehouse`, then writes `reports/report.md` and one CSV per metric. `python -m integrations.warehouse export` only exports. Use `--root PATH` to select a different output directory. Install dependencies with `python -m pip install -r requirements.txt`.

Each run publishes a complete snapshot under `runs/<id>/<table>/date=YYYY-MM-DD/`.
The exporter scans source rows in ID order and hashes each UTC day's projected contents.
It writes Parquet for new or changed days and reuses identical partitions by hard link
(file copy on filesystems without hard links). A source scan is needed to capture edits,
deletions, and late arrivals. Use `python -m integrations.warehouse export --full`
to regenerate all files. Older manifests are rebuilt automatically. The latest manifest
is replaced after all tables succeed. Old snapshots can be removed independently.
Each table is bounded by its initial maximum ID. Concurrent changes can affect the
export, and the tables do not share one transaction. Reports default to a rolling seven days.

Exported columns are an analytics projection: IDs, agent, timestamps, numeric costs, pattern, action, alert rule and tool decision. Prompt previews, tool arguments, secrets and free-text reasons are excluded. The ROI dataset contains the same positive savings estimates and action types as `eval.roi.saved_by_action`. Mean pause time is an approximation based on the most recent alert for the agent in the previous hour; unmatched actions are excluded. Tool risk counts held/denied/rewritten or human/MCP/timeout decisions. These are indicators, not causal attribution.

Run `python -m pytest telemetry/tests/test_warehouse.py -q` for regression checks. Run `python -m integrations.warehouse.benchmark --spans 1000000` for an isolated SQLite synthetic benchmark. It generates the demo simulator's span shape directly rather than waiting for the simulator's paced network traffic; seeding time is excluded from the reported export and query times. It never opens the configured database.

Preview obsolete snapshots with `python -m integrations.warehouse prune --root data/warehouse --keep 3`.
Add `--apply` to remove the listed directories. The current manifest's snapshot always counts
toward the limit. Remaining slots go to the most recently modified run directories, including
abandoned exports. A retention count of one keeps just the published snapshot.
Export, report and prune coordinate through a local SQLite lock in the warehouse root.
Stop older versions and external Parquet readers before applying retention.
