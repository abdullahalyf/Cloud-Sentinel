from __future__ import annotations

import argparse
import json
from pathlib import Path

from brain.postmortem import build_postmortem
from integrations.storage import archive_report
from shared.store import get_store


def main() -> int:
    parser = argparse.ArgumentParser(description="Archive a CloudSentinel incident postmortem")
    parser.add_argument("command", choices=["archive"])
    parser.add_argument("--incident-id", "--incident", required=True, type=int)
    parser.add_argument("--directory", type=Path, default=Path("data/postmortems"))
    parser.add_argument("--expires-in", type=int, default=3600)
    args = parser.parse_args()
    if args.incident_id < 1 or args.expires_in < 1:
        parser.error("incident ID and expiry must be positive")
    store = get_store()
    report = build_postmortem(store, args.incident_id, _index_memory=False)
    if report is None:
        parser.exit(1, "Incident not found.\n")
    result = archive_report(report, store=store, directory=args.directory, expires_in=args.expires_in)
    print(json.dumps(result, ensure_ascii=False))
    return 1 if result["error"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
