from __future__ import annotations

import argparse
from pathlib import Path

from integrations.warehouse.export import export
from integrations.warehouse.reports import report
from integrations.warehouse.retention import prune


def main() -> None:
    parser = argparse.ArgumentParser(description="Export and report on the CloudSentinel warehouse")
    parser.add_argument("command", choices=("export", "report", "prune"))
    parser.add_argument("--days", type=int, default=7)
    parser.add_argument("--root", type=Path, default=Path("data/warehouse"))
    parser.add_argument("--full", action="store_true", help="Rebuild all Parquet partitions")
    parser.add_argument("--keep", type=int, help="Number of snapshots to retain (default 3)")
    parser.add_argument("--apply", action="store_true", help="Delete the listed obsolete snapshots")
    args = parser.parse_args()
    if args.command == "prune":
        if args.keep is not None and args.keep < 1:
            parser.error("--keep must be positive")
        runs = prune(args.root, 3 if args.keep is None else args.keep, apply=args.apply)
        print("Removed" if args.apply else "Would remove", len(runs), "warehouse runs")
        for run in runs:
            print(run)
        return
    if args.keep is not None or args.apply:
        parser.error("--keep and --apply require the prune command")
    if args.days < 1:
        parser.error("--days must be positive")
    manifest = export(args.root, full=args.full)
    print("Exported:", manifest["counts"])
    if args.command == "report":
        report(args.root, args.days)
        print("Report:", args.root / "reports" / "report.md")


if __name__ == "__main__":
    main()
