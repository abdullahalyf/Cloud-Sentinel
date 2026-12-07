# Tasks: Fojle (≈50% of the final-round work)

> **Live demo freeze.** Work only in Taseen's fork. Open feature PRs into `irfanulhoquetaseen/Cloud-Sentinel:final-dev`. Contributors with write access may merge there once all five required CI checks pass. Zero teammate approvals are required. Until Taseen explicitly authorizes release, never push, sync or merge into either repository's `main`, use GitHub's Sync fork action, or deploy or promote a build to production on Render or Vercel.

> **Agent brief:** You are working on CloudSentinel (repo: fork `irfanulhoquetaseen/Cloud-Sentinel`, branch base `final-dev`). Read `docs/final-round/README.md` first (rules, contracts C1 and C4, timeline). You own `telemetry/` and the new `integrations/` folder. Do not edit `brain/` or `dashboard/` except where a task below says so. Every feature: offline-safe fallback, tests with no network, docs, and a measured number with the command that reproduces it. Feature flags default OFF.

Fojle owns the **data layer of the final product**: the incident memory that makes the judge smarter, how data gets in (bulk import), where it lives (vector DB, object storage, warehouse) and how humans get alerted (webhooks → n8n).

## Overview

| ID | Task | Week | Size | Portal value |
|---|---|---|---|---|
| FJ-1 | Incident memory store + embeddings (C1) | W1 | L | Vector DB, RAG |
| FJ-2 | Hybrid search (vector + keyword, RRF) + contextual chunks | W1–W2 | M | Hybrid search, Contextual RAG, chunking |
| FJ-3 | Auto-indexing of incidents, verdicts, post-mortems | W2 | M | RAG data pipeline |
| FJ-4 | Bulk import of past incidents (CSV / JSONL) | W2 | M | Source type: user uploads |
| FJ-5 | Demo + eval seed data for memory | W2 | S | live demo has content |
| FJ-6 | Alert emitter (C4) + n8n workflow + Cloudflare tunnel | W2 | M | n8n, workflow, tunneling, webhooks |
| FJ-7 | Analytics warehouse: spans → Parquet → DuckDB reports | W2–W3 | M | Data warehouse, Parquet |
| FJ-8 | Post-mortem archive in Supabase Storage | W3 | S | Object storage |
| FJ-9 | Data docs + measurements | W3 | S | Data Lifecycle answers |

---

## FJ-1 Incident memory store + embeddings (W1)

**Goal:** implement contract C1 in `telemetry/memory/`.

- `telemetry/memory/__init__.py` exposes `MemoryDoc`, `MemoryMatch`, `index_doc`, `search_similar`, `get_store()`.
- **Backends:**
  - `SupabaseMemoryStore`: table `memory_docs` with `embedding vector(<dim>)`, a `tsvector` column for keyword search, `ivfflat` or `hnsw` index. Migration in `telemetry/db/migrations/` (next number). Taseen enables the `vector` extension.
  - `SqliteMemoryStore`: same columns, embedding stored as a float32 blob, keyword search via SQLite **FTS5**, vector similarity via numpy cosine (fine up to ~10k docs). This is the default when Supabase env vars are missing.
- **Embeddings** `telemetry/memory/embed.py`, `CS_EMBED_PROVIDER`:
  - `gemini`: Gemini embedding API (check the current embedding model name in Google AI docs; put it in `CS_EMBED_MODEL`).
  - `ollama`: `nomic-embed-text` (or similar) via `http://localhost:11434/api/embeddings`.
  - `hash`: deterministic hashing-trick vector (e.g. 384-dim, token n-grams); the offline default for tests and `--fake`.
  - Store `embed_provider` + `embed_model` + `dim` per row; refuse to mix dimensions in one search.
- Settings in `shared/config.py` (coordinate the settings with Tamjid and request one contract PR from Alif and Taseen): `CS_MEMORY_ENABLED=false`, `CS_EMBED_PROVIDER=hash`, `CS_EMBED_MODEL=`, `CS_MEMORY_K=3`.
- **Tests** (`telemetry/tests/test_memory_*.py`): index → search returns itself first; filters by `pattern`; `exclude_doc_ids` works; SQLite and a fake Supabase client behave the same; dimension mismatch raises.

**Done when:** `search_similar("agent retries a failing orders API with reworded prompts")` returns the seeded loop incidents first, on SQLite, with no network.

## FJ-2 Hybrid search + contextual chunks (W1–W2)

- `search_similar` fuses vector rank and keyword rank with **Reciprocal Rank Fusion** (`1/(60+rank)`), returns `score`, `vector_score`, `keyword_score`.
- **Contextual chunking (Anthropic-style):** before embedding, prepend a short context header to each chunk: `"[agent=beta pattern=infinite_loop outcome=healed] "`. For long post-mortems, split by section (symptoms / root cause / fix / impact): variable, structure-aware chunks with max ~800 chars, each with the header.
- Optional, only if time: query rewriting (turn raw detector signals into a natural-language query) — coordinate with Tamjid.
- **Measure** retrieval quality on the 70 labelled incidents (`brain/eval_data/incidents.jsonl`): leave-one-out, does the top-3 contain an incident with the same `pattern`? Report **hit@1, hit@3, MRR** for: vector only, keyword only, hybrid, hybrid + contextual header. Script: `telemetry/memory/eval_retrieval.py`. Include the table and reproduction command in your PR for Taseen to publish in `docs/research/memory-eval.md`.

## FJ-3 Auto-indexing (W2)

- Index automatically when `CS_MEMORY_ENABLED=true`:
  - a verdict with action PAUSE/KILL → `kind="verdict"` doc (symptoms + reason + suggested_fix)
  - a heal proposal applied/approved → update `fix` + `outcome="healed"`
  - a post-mortem generated → `kind="postmortem"` chunks
- Do it **off the tick loop** (a background queue / thread); indexing must never add latency to a tick. Add a test that a slow embedder does not slow `engine.tick()` (fake embedder with sleep).
- The hook in `brain/engine.py` is Tamjid's file: provide a one-line function `telemetry.memory.on_event(event)` and send Tamjid the exact line to add (contract C1).

## FJ-4 Bulk import (W2)

- `telemetry/memory/importer.py`: accepts CSV or JSONL with columns `agent_id, pattern, symptoms, root_cause, fix, outcome, created_at`. Validate with pydantic; return `{"imported", "skipped", "errors":[{line, message}]}`; dedupe by content hash.
- Tamjid wires `POST /v1/memory/import` to it (contract C2); Alif builds the upload UI.
- Ship `examples/incident-history.sample.csv` (20 synthetic rows, clearly marked synthetic).
- Tests: good file, bad rows, duplicate rows, wrong encoding.

## FJ-5 Seed data (W2)

- `telemetry/memory/seed.py --demo`: loads ~20 synthetic past incidents (loops on order APIs, token bombs, risky refunds, prompt injection attempts) so the live demo's "Similar past incidents" panel is never empty. Runs automatically in `--fake` mode when memory is enabled and the store is empty.
- All seed text must say it is synthetic (ShopBD fictional company).

## FJ-6 Alerts: emitter + n8n + tunnel (W2)

- `integrations/alerts/emitter.py`: `emit(event: dict)` implementing contract C4: JSON payload, HMAC-SHA256 signature header `X-CS-Signature` with `CS_WEBHOOK_SECRET`, timeout 3 s, 1 retry, background thread, never raises into the caller. Settings: `CS_ALERTS_ENABLED=false`, `CS_WEBHOOK_URL`, `CS_WEBHOOK_SECRET`, `CS_ALERT_MIN_SEVERITY=warn`. Tests with a fake HTTP server.
- Tamjid adds the call sites in the engine (paused / killed / tool held / healed). Send him the event names.
- `integrations/n8n/`:
  - `docker-compose.n8n.yml` (self-hosted n8n),
  - `cloudsentinel-alerts.workflow.json`: Webhook node → verify HMAC (Code node) → IF severity → Slack message + email (Gmail/SMTP node) → respond 200. Message: agent, event, reason, dollars saved, dashboard link.
  - `README.md` with import steps and a screenshot.
- **Tunnel for development:** run `cloudflared tunnel --url http://localhost:5678` so the Render backend (or a teammate's machine) can reach your local n8n. Document it under "Publish local environment to internet": what was exposed (n8n webhook only), protection (HMAC signature, tunnel only while testing), lifecycle (dev-only).
- **Done when:** triggering the 3 AM demo produces a Slack (or email) message within 5 s, with a screenshot in `integrations/n8n/README.md`.

## FJ-7 Analytics warehouse: Parquet + DuckDB (W2–W3)

- `integrations/warehouse/export.py`: export spans, verdicts, actions and ROI rows to **Parquet** files partitioned by day (`data/warehouse/spans/date=YYYY-MM-DD/*.parquet`). Works from SQLite or Supabase.
- `integrations/warehouse/reports.py`: **DuckDB** queries over the Parquet files: daily spend per agent, incidents per pattern, mean time to pause, dollars saved per week, top tools by risk. Output a Markdown report + CSV.
- CLI: `python -m integrations.warehouse report --days 7`. Optional GitHub Actions nightly job.
- Measure: time to export + query 1M synthetic spans (use the existing simulator); include the command and results in the PR for Taseen to publish in `docs/research/warehouse.md`.

## FJ-8 Post-mortem archive in object storage (W3)

- When a post-mortem is generated (or via `python -m integrations.storage archive`), upload Markdown + JSON to a **Supabase Storage** bucket `postmortems/` (S3-compatible); keep a local folder fallback. Return a signed URL; Tamjid can expose it in `/v1/incidents/{id}/postmortem` as `archive_url`.
- Tests with a fake storage client.

## FJ-9 Docs + measurements (W3)

- Update `telemetry/PROVENANCE.md` with the embedding model and synthetic seed data. Send README edits to Taseen and proposed architecture and environment notes to Alif and Taseen for a contract PR.
- Give Taseen the exact Data Lifecycle portal answers to record in `docs/final-round/portal-answers-data.md` (only for merged features): storage targets, formats (Parquet), source types (user uploads), tunneling notes, RAG architecture details (sources, chunking, embedding model + dim, index type, fusion, k), retrieval numbers.

## Fojle's checklist
- [ ] FJ-1 store + embeddings, tests green (W1)
- [ ] FJ-2 hybrid + contextual, retrieval eval table (W2)
- [ ] FJ-3 auto-indexing, off the tick loop (W2)
- [ ] FJ-4 bulk import + sample CSV (W2)
- [ ] FJ-5 seed data (W2)
- [ ] FJ-6 emitter + n8n workflow + tunnel + screenshot (W2)
- [ ] FJ-7 Parquet + DuckDB report (W3)
- [ ] FJ-8 Supabase Storage archive (W3)
- [ ] FJ-9 docs + portal answers (W3)
- [ ] Send Taseen a note for `docs/TOOLING.md` recording which AI agent/IDE and which MCP servers you actually used (e.g. Supabase MCP, only if really used)
