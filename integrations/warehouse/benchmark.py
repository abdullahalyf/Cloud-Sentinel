"""Reproducible synthetic benchmark; never touches the configured database."""
import argparse
import os
import tempfile
import time
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--spans", type=int, default=1_000_000)
    args = parser.parse_args()
    if args.spans < 1:
        parser.error("--spans must be positive")
    with tempfile.TemporaryDirectory() as directory:
        os.environ["SUPABASE_URL"] = ""
        os.environ["SUPABASE_KEY"] = ""
        os.environ["LOCAL_DB_PATH"] = str(Path(directory) / "synthetic.db")
        from shared.contracts import SpanRow
        from shared.store import get_store
        from integrations.warehouse.export import export
        from integrations.warehouse.reports import report

        store = get_store()
        # The demo simulator emits chat spans. Generate the same synthetic span shape
        # directly so one million rows don't require network calls or hours of sleeps.
        for start in range(0, args.spans, 5000):
            store.insert_spans([SpanRow(agent_id=f"sim-{i % 4}", operation="chat", name="synthetic chat", cost_usd=0.001)
                                for i in range(start, min(start + 5000, args.spans))])
        root = Path(directory) / "warehouse"
        t0 = time.perf_counter()
        manifest = export(root, store)
        t1 = time.perf_counter()
        result = report(root)
        t2 = time.perf_counter()
        assert manifest["counts"]["spans"] == args.spans
        assert abs(sum(row["spend_usd"] for row in result["daily_spend"]) - args.spans * 0.001) < 0.01
        print(f"synthetic spans={args.spans}; export={t1-t0:.2f}s; query/report={t2-t1:.2f}s; total={t2-t0:.2f}s")
        # Windows cannot remove an open SQLite file when the temporary directory exits.
        store._conn.close()


if __name__ == "__main__":
    main()
