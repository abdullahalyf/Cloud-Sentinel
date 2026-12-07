"""Measure offline SQLite retrieval with synthetic incidents."""
import argparse
from contextlib import closing
from statistics import median
from time import perf_counter

import numpy as np

from shared.store import LocalStore
from telemetry.memory import Embedder, MemoryDoc, SqliteMemoryStore


def benchmark(count: int, repeats: int) -> tuple[float, float]:
    """Return warm-query median and p95 milliseconds for a synthetic corpus."""
    backend = LocalStore(":memory:")
    with closing(backend._conn):
        memory = SqliteMemoryStore(backend, Embedder())
        for number in range(count):
            memory.index_doc(MemoryDoc(
                f"benchmark:{number:06d}", "incident", "synthetic", "infinite_loop",
                f"Orders API retries after failure on synthetic order {number}",
                "Limit retries", "healed", "2026-11-30T00:00:00Z"))
        query = "orders API failure retries"
        assert memory.search_similar(query)
        durations = []
        for _ in range(repeats):
            started = perf_counter()
            assert memory.search_similar(query)
            durations.append((perf_counter() - started) * 1000)
    return median(durations), float(np.percentile(durations, 95))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--counts", type=int, nargs="+", default=[5000, 10000])
    parser.add_argument("--repeats", type=int, default=30)
    args = parser.parse_args()
    if args.repeats < 1 or min(args.counts) < 1:
        parser.error("counts and repeats must be positive")
    print("documents,median_ms,p95_ms", flush=True)
    for count in args.counts:
        median_ms, p95_ms = benchmark(count, args.repeats)
        print(f"{count},{median_ms:.3f},{p95_ms:.3f}", flush=True)


if __name__ == "__main__":
    main()
