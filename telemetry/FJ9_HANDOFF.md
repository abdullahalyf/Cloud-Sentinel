# FJ-9 data lifecycle handoff

Prepared for Taseen and Alif on 2026-12-02 from features merged into the fork's
`final-dev`. This is proposed submission text, not a claim of deployment to the
official repository or a message already sent to anyone. Confirm the final portal
wording and environment before publication.

## Proposed portal answers

- **Sources:** OpenTelemetry agent spans and detected incidents; explicitly
  uploaded incident histories in UTF-8 CSV or JSONL; fictional ShopBD demo seed
  data. User uploads are supported, not a claim that real customer files were
  used in the demo. The seed contains 20 synthetic incidents.
- **Storage:** SQLite for the offline local database, or Supabase Postgres for
  the configured shared database. Incident-memory embeddings use SQLite blobs or
  Supabase pgvector. The on-demand postmortem archive writes local JSON/Markdown
  and can upload both to a private Supabase Storage bucket. The Parquet warehouse
  is a local export, not a hosted lakehouse.
- **Formats and analysis:** JSON/JSONL and CSV for import; JSON and Markdown for
  archived postmortems; UTC-day-partitioned Parquet for warehouse projections;
  DuckDB generates Markdown and CSV reports. The export excludes prompt previews,
  tool arguments and free-text reasons. Source tables are bounded independently,
  so exports are not a transactionally consistent cross-table snapshot.
- **RAG sources and preparation:** imported incidents, the bundled synthetic
  examples, and enabled automatic verdict/heal/postmortem indexing. Postmortems
  split at headings and wrap to at most 800 characters including a contextual
  `[agent=... pattern=... outcome=...]` header. A new index replaces the prior
  postmortem chunk set. Application retrieval defaults to k=3.
- **Embedding and search:** default offline `hash-ngram-v2`, 384-dimensional
  normalized float32 word and adjacent-word hashing. Optional Gemini and Ollama
  providers exist; the reported retrieval measurement uses hash. SQLite uses
  FTS5 and cosine scoring; Supabase uses pgvector, Postgres full-text search,
  and a hybrid RPC. Schema migrations create GIN keyword and 384/768-dimensional
  HNSW vector indexes; this is not a claim that every query uses an index. Fusion
  uses reciprocal-rank fusion with offset 60; default minimum fused and cosine
  scores are each 0.15. Thresholds are not calibrated confidence estimates.
- **Measured retrieval:** with current defaults, SQLite and 70 family-labelled
  incidents, hash hybrid hit@1 **0.5000**, hit@3 **0.7714**, MRR **0.6357**.
  `python -m telemetry.memory.eval_retrieval --provider hash` reproduces the
  comparison; see [memory/EVAL.md](memory/EVAL.md) for all variants and the
  contextual label leakage caveat. No 70-incident Supabase accuracy run is claimed.
- **Measured warehouse:** a synthetic 1,000,000-span local SQLite run measured
  initial export **10.67 s**, query/report **0.15 s**, total **10.82 s** on 2026-12-02.
  `python -m integrations.warehouse.benchmark --spans 1000000` regenerates the
  synthetic span shape; seed generation is excluded. This single local result
  is not a hosted Supabase performance claim. See [the benchmark record](../integrations/warehouse/BENCHMARK.md).
- **Tunnel and alerts:** one local 3 AM demo used Cloudflare Quick Tunnel through
  a webhook-only filter to n8n; warning and critical events were observed in a
  Slack test channel. The filter blocks other paths and n8n verifies HMAC. The
  temporary tunnel was stopped; the test did not verify a hosted backend.
  See `integrations/n8n/README.md` for the test and its limitations.

## Proposed README and architecture notes

Add a short link to `telemetry/memory/README.md`, `integrations/warehouse/README.md`
and `integrations/storage/README.md`. Describe memory as opt-in and offline by
default; describe warehouse and postmortem archiving as explicit CLI actions.
Document that archive URLs are temporary bearer links and that a private bucket
and server-side permissions are required. Do not publish secrets or tunnel URLs.
The authenticated JSON postmortem endpoint can return a temporary `archive_url`
for the latest published archive. Local and anonymous demo reports return null.
See [the archive instructions](../integrations/storage/README.md).

Suggested commands:

```sh
python -m telemetry.memory.eval_retrieval --provider hash
python -m integrations.warehouse.benchmark --spans 1000000
python -m integrations.warehouse report --days 7
python -m integrations.storage archive --incident-id 42
```

The last command requires an existing incident; remote archive requires a private
`postmortems` bucket. Upload/sign failures retain the local copy and return a
non-zero exit status. No storage key or generated report belongs in version control.
