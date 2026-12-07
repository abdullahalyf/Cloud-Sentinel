"""
How much time incident memory adds to one gray-zone judgement (TM-3).

    python -m brain.memory_bench                      # 1,000 and 10,000 memory docs
    python -m brain.memory_bench --counts 1000 --repeats 20

For each case it times what TM-3 adds before the LLM call: build the query, search (hash
embedder, SQLite file), and build the user message with the <similar_incidents> block, minus
building the message without it. The LLM call itself is not included, and neither is a network
embedder (CS_EMBED_PROVIDER=gemini or ollama would add the time of one request per search).
The memory docs are synthetic, spread evenly over the judge's and the demo seed's pattern names.
No network, and nothing outside a temporary folder is written.
"""
from __future__ import annotations

import argparse
import random
import tempfile
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from time import perf_counter

import numpy as np

from brain.detectors import Finding, Level
from brain.judge import JudgeContext, build_user_message
from brain.memory_hint import find_similar, guess_pattern, search_patterns
from brain.state import Snapshot
from shared.config import settings
from shared.store import LocalStore
from telemetry.memory import Embedder, MemoryDoc, SqliteMemoryStore

LIMIT_MS = 150.0   # the TM-3 budget for the p95 of the added time
NAMES = ("infinite_loop", "semantic_loop", "token_spike", "token_bomb", "memory_leak", "bad_tool_call",
         "risky_tool", "prompt_injection", "unsafe_tool_input", "budget_exceeded")
WORDS = ("order invoice customer payment refund shipping report export search status retry timeout "
         "error failed loop tool api database memory token budget agent request response queue").split()
# name → (the detector rule, its reason). One stored name, two stored names, and no name filter.
CASES = {
    "one name (loop_exact)": ("loop_exact", "the same request repeated, tool calls keep failing"),
    "two names (token_spike)": ("token_spike", "token rate above the soft limit for this agent"),
    "no name filter (budget_exceeded)": ("budget_exceeded", "agent budget exceeded, requests keep going"),
}


def _text(rng: random.Random, name: str, number: int) -> str:
    return (f"{name} incident {number}: symptoms {' '.join(rng.choices(WORDS, k=18))}. "
            f"Root cause {' '.join(rng.choices(WORDS, k=10))}. Fix {' '.join(rng.choices(WORDS, k=8))}.")


def _context(rng: random.Random, rule: str, reason: str) -> JudgeContext:
    snapshot = Snapshot("beta", 5000, 0.04, 1.5, 9000, 0.1, 0.5, 2, 0.85, True, 1, 90, 17, 14)
    finding = Finding()
    finding.add(Level.SUSPICIOUS, rule, reason)
    order = rng.randrange(10_000)
    prompts = [{"t": i, "tokens": 400, "prompt": f"{verb} order {order} payment status, "
                f"{' '.join(rng.choices(WORDS, k=6))}"} for i, verb in enumerate(("Fetch", "Get", "Retrieve"))]
    return JudgeContext(snapshot, finding, prompts, [{"tool": "orders_api", "status": "error"}],
                        {"order": "retry until success"})


def benchmark(count: int, repeats: int, folder: Path) -> list[dict]:
    """One row per case: p50, p95 and max of the added milliseconds over `repeats` judgements."""
    rng = random.Random(count)
    cfg = replace(settings, memory_enabled=True, memory_k=3)
    backend = LocalStore(str(folder / f"memory_{count}.db"))
    rows = []
    with closing(backend._conn):
        memory = SqliteMemoryStore(backend, Embedder())
        for number in range(count):
            name = NAMES[number % len(NAMES)]
            memory.index_doc(MemoryDoc(f"bench:{number:06d}", "incident", "synthetic", name,
                                       _text(rng, name, number), "Limit retries", "healed",
                                       "2026-12-01T00:00:00Z"))
        for label, (rule, reason) in CASES.items():
            added, found_least = [], cfg.memory_k
            for i in range(repeats + 1):
                ctx = _context(rng, rule, reason)
                start = perf_counter()
                build_user_message(ctx, cfg)
                plain = perf_counter() - start
                start = perf_counter()
                matches = find_similar(ctx, cfg, search=memory.search_similar, budget_seconds=60)
                build_user_message(replace(ctx, similar=matches), cfg)
                with_memory = perf_counter() - start
                if i:   # the first call warms the caches and is not counted
                    added.append((with_memory - plain) * 1000)
                    found_least = min(found_least, len(matches))
            rows.append({"docs": count, "case": label, "searches": len(search_patterns(guess_pattern([rule]))),
                         "least_matches": found_least, "p50_ms": float(np.percentile(added, 50)),
                         "p95_ms": float(np.percentile(added, 95)), "max_ms": max(added)})
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m brain.memory_bench", description=__doc__.split("\n")[1])
    parser.add_argument("--counts", type=int, nargs="+", default=[1000, 10000])
    parser.add_argument("--repeats", type=int, default=100)
    args = parser.parse_args()
    if args.repeats < 1 or min(args.counts) < len(NAMES):
        parser.error(f"--repeats must be positive and every count at least {len(NAMES)}")
    print(f"| Memory docs | Case | Searches | Fewest matches | p50 | p95 | max | p95 ≤ {LIMIT_MS:.0f} ms |")
    print("|---|---|---|---|---|---|---|---|", flush=True)
    with tempfile.TemporaryDirectory() as folder:
        for count in args.counts:
            for r in benchmark(count, args.repeats, Path(folder)):
                print(f"| {r['docs']:,} | {r['case']} | {r['searches']} | {r['least_matches']} | "
                      f"{r['p50_ms']:.1f} ms | {r['p95_ms']:.1f} ms | {r['max_ms']:.1f} ms | "
                      f"{'yes' if r['p95_ms'] <= LIMIT_MS else 'NO'} |", flush=True)


if __name__ == "__main__":
    main()
