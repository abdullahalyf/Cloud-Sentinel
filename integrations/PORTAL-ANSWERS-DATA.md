# Data Lifecycle submission handoff

Taseen and Alif can use the [portal answers and architecture notes](../telemetry/FJ9_HANDOFF.md)
for storage, uploads, the dev tunnel, retrieval and the warehouse.

The local SQLite search benchmark measured p95 **48.116 ms at 5,000 documents**
and **106.345 ms at 10,000 documents**. Reproduce with
`python -m telemetry.memory.benchmark --counts 5000 10000 --repeats 30`.
The [evaluation record](../telemetry/memory/EVAL.md) gives the corpus, machine
and separate retrieval-quality measurements.

For the tooling disclosure, Fojle used the Codex desktop app with the repository's
`AGENTS.md`, the GitHub connector to inspect PRs and issues, and Supabase MCP to
inspect staging SQL and verify pgvector 0.8.2. Live HTTP checks exercised
Supabase Storage and the Data API separately.
