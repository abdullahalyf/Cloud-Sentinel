# Incident memory

Enable `CS_MEMORY_ENABLED=true` through the shared settings contract before
using the public API. When disabled, indexing does nothing and search returns
an empty list without opening a store or contacting an embedding provider.
Explicit backend instances remain usable for isolated tests and benchmarks.

Call `telemetry.memory.index_doc(doc)` to upsert a C1 document. Call
`search_similar(query, k=3, pattern=None, exclude_doc_ids=None)` for ranked
matches. Both functions reuse the application's shared store. Indexing and
retrieval run only when called. Re-index a document with the same ID to replace
its content and keyword entry.

### Import incident history

Run `python -m telemetry.memory.importer telemetry/memory/examples/incident-history.sample.csv`
with `CS_MEMORY_ENABLED=true` to import the 20 fictional ShopBD examples. CSV
and JSONL files must be UTF-8 and include `agent_id`, `pattern`, `symptoms`,
`root_cause`, `fix`, `outcome`, and timezone-aware ISO 8601 `created_at`.
Outcomes are healed, killed, approved, denied, failed, unresolved, unknown, or
mitigated. Imports are limited to 5 MiB and 10,000 rows. Results contain
`imported`, `skipped`, and line-numbered `errors`; normalized identical rows use
a stable content hash so repeated imports do not duplicate documents. Failures
can be retried without reimporting already indexed records.
An unavailable embedding provider stops the import at the first affected record.
Oversized CSV fields are reported at the record's starting physical line and later
records are processed.

### Background event indexing

Apply `20261202175951_memory_dead_letters.sql` before starting the updated
Supabase worker. SQLite creates the dead-letter table on worker startup.
After eight failed attempts (including expired leases), the worker retains the
event ID, payload, attempts and failure time in `memory_event_dead_letters`
and releases the next event for the same document. Inspect the table privately.
After fixing the cause, requeue a chosen payload in a transaction and remove
its dead letter in that same transaction. Check newer events for the same
document before replaying an older fix. An unresolved dead letter makes
`flush()` return false for the affected queue or scope.

`telemetry.memory.on_event(event)` queues completed events when memory is
enabled. Pass a full `MemoryDoc` snapshot for a PAUSE/KILL verdict or a
postmortem; use stable IDs `verdict:<id>` and `postmortem:<id>`. Verdict docs
must have `fix=None` and `outcome=None`: a proposed fix is not an applied fix.
Pass the applied fix separately after a successful heal:

```python
on_event({"event": "verdict", "action": "PAUSE", "doc": verdict_doc})
on_event({"event": "heal.applied", "doc_id": "verdict:42", "fix": "bounded retries"})
on_event({"event": "postmortem", "doc": postmortem_doc})
```

The worker embeds and indexes off the caller's thread. The brain's SQLite and
Supabase verdict and applied memory-heal paths write the source row and event
in one database transaction. The SQLite worker reads `LOCAL_DB_PATH`; the
Supabase worker reads the shared server-side outbox. Both retry provider failures
and heals whose verdict is not yet indexed. Indexing and acknowledgement are
fenced by the lease token, and a late duplicate verdict cannot erase a heal.
An interrupted claim can take up to five minutes to become available again.
`events.flush()` waits for pending retries and can time out.

With memory enabled, postmortem generation first durably records its intent,
before building the report. After a crash, the worker rebuilds an accepted intent
from the source alert. The completed report and its indexing event commit in one
transaction; lease fencing prevents an expired worker from replacing a newer
event. The API does not claim success if the outbox rejects the request. Retries
can produce duplicate events, which are indexed using the same document IDs.
Direct `on_event` submissions remain separate writes; callers must check their
acceptance and must not use them on the engine tick. The crash recovery above
requires the source alert and a persistent database to remain available.
Apply `20261201152025_fj3_postmortem_outbox.sql` on Supabase before deploying
this version. SQLite files on ephemeral storage cannot provide restart durability.

With the migration applied to a designated staging database, set
`CS_TEST_SUPABASE_URL`, `CS_TEST_SUPABASE_REF`, and `CS_TEST_SUPABASE_KEY` in a
private environment, then run:

```sh
python -m pytest -q telemetry/tests/test_memory_events_http_staging.py -k transactional_events
```

This opt-in test inserts UUID-namespaced synthetic rows, starts the shared worker,
checks the healed document, and removes only its own rows. A cleanup failure
reports the synthetic namespace. Never commit or share the service key.

Run `python -m pytest -q -s telemetry/tests/test_memory_events.py -k slow_indexer`
to print enqueue time while a deliberately blocked indexer remains busy.

The default embedder hashes words and adjacent word pairs to 384 float32
dimensions. Search selects the current provider and model and rejects eligible
rows with a different dimension. Search ranks the top 50 positive cosine and
top 50 keyword candidates and combines their ranks with RRF (offset 60), scaled
by the maximum two-list score. SQLite uses FTS5 BM25 and Supabase uses Postgres
ts_rank_cd. Keyword scores are normalized to the maximum in the eligible corpus.
Common English stopwords are dropped. Equal fused scores sort by document ID. Results below
`settings.memory_min_score` (default 0.15) are omitted. Search also filters raw
cosine similarity below `settings.memory_min_vector_score`
(environment `CS_MEMORY_MIN_VECTOR_SCORE`, default 0.15, clamped to 0..1).
This initial floor is model-dependent and is not a calibrated confidence or a
guarantee that a fix is applicable. A value of zero permits zero-similarity
keyword results, but excludes negative similarities. Both filters run before
the requested result limit. RRF remains a relative ranking, not an absolute
relevance score. An omitted public search
limit uses `settings.memory_k` (default 3). An explicit zero returns no results.

On Supabase, migration `20261202162958_memory_candidate_search.sql` makes the
384- and 768-dimensional cosine candidate queries eligible for the partial
HNSW indexes. The search checks all eligible distances against the bound
before ranking, including ties. If the index supplies fewer than 50 eligible
neighbours, the exact search has no distance bound. Other dimensions take the
exact path directly. PostgreSQL may prefer a sequential scan for small tables.
The keyword query can use the GIN index. This change has no measured hosted
latency claim. On staging, run `telemetry/tests/staging_memory_index.sql` and
`telemetry/tests/staging_memory_parity.sql` for rollback-only ranking checks.

On the bundled 70-incident family-labelled evaluation with `hash-ngram-v2`,
`python -m telemetry.memory.eval_retrieval --provider hash` yielded hybrid
hit@1 0.5000, hit@3 0.7714 and MRR 0.6357 with the 0.15 floor. Setting
`CS_MEMORY_MIN_VECTOR_SCORE=0` yielded 0.5000, 0.7571 and 0.6349 respectively.
These family-level retrieval measurements do not validate fix safety or tune
the floor for other embedding providers.

SQLite copies eligible rows under the store lock, then releases it before
stacking and scoring the embedding matrix. An incompatible eligible row rejects
the search with a `ValueError` naming its ID, stored dimension, declared dimension
and query dimension. Pattern filters and exclusions are applied before this check.
The adapter refreshes when the shared store or its connection is replaced. The
shared store owns connection lifecycle and must supply an open connection.

Provider timeouts, HTTP failures and invalid vectors raise `MemoryUnavailable`.
The original exception is retained as the cause. Embedding happens before writes,
so these failures preserve the prior stored document. Ollama reads `ollama_url`;
both HTTP providers read `embed_timeout_seconds` (default 5 seconds).

The default hash model is now `hash-ngram-v2`. Its tokenization preserves Unicode
combining marks, including Bangla vowel signs. Existing `hash-ngram-v1` rows stay
isolated by the model filter. Reindex source documents to use v2, or explicitly
select v1 to retain the original hash algorithm. SQLite/Postgres keyword tokenization parity remains a separate staging
verification item.

`telemetry.memory.chunking.chunk_doc` builds stable contextual postmortem chunks
with headers and an 800-character total limit. Use `index_postmortem(doc)` to
replace the complete chunk set atomically, including removal of obsolete chunks.
Embeddings are prepared before the replacement, so a provider failure preserves
the previous set. Empty text removes all generated chunks. Concurrent complete
replacements of the same parent are serialized. Do not mix individual `index_doc`
writes for generated chunk IDs with a simultaneous complete replacement.
Run `python -m telemetry.memory.eval_retrieval` for the labelled-data comparison;
the measured results and limitations are in EVAL.md.

## Synthetic demo incidents

The bundled ShopBD incidents are fictional. With `CS_MEMORY_ENABLED=true`, run
`python -m telemetry.memory.seed --demo` to seed an empty store. Rerunning the
command leaves a nonempty store alone. Use `--force` to upsert the same 20 stable
demo IDs, including recovery after a partial failure. Other document IDs are not
deleted. `ensure_demo_seed()` provides the same empty-store behavior for the
future fake-brain startup integration. The hosted store checks emptiness and
then writes separate documents, so concurrent first-time seeding and other writes
are not an atomic operation. `--force` can overwrite documents using demo IDs.

## Offline verification

From the repository root with the project dependencies installed, run:

```sh
python -m pytest -q -s telemetry/tests/test_memory_search.py::test_offline_orders_demo
```

This seeds two synthetic incidents in a temporary SQLite database, calls the
public search function and prints the top result. The expected ID is
`incident:42` with pattern `infinite_loop`.

## Providers and staging

The factory reads `embed_provider` and `embed_model` from shared settings when
present and otherwise uses hash. An explicit `Embedder("ollama", "nomic-embed-text")`
or `Embedder("gemini", "gemini-embedding-001")` can also be injected into either
backend. Ollama needs the selected model installed locally. Gemini uses the
existing Gemini API key. See the [Gemini embeddings API](https://ai.google.dev/api/embeddings).

For staging, enable pgvector, apply `telemetry/db/migrations/0004_memory_docs.sql`,
`0005_memory_hybrid.sql` and `0006_memory_search_path.sql` in order,
and configure the existing server-side Supabase store. The migration enables
row-level security and restricts the search RPC to the service role. Run the
same index/search calls on staging to verify the migration, extension search
path and service-role permissions. The offline fake-client tests exercise the
RPC contract. They do not execute PostgreSQL.

### Staging parity check

Run `telemetry/tests/staging_memory_parity.sql` in the staging SQL editor after
the migrations. It inserts isolated synthetic rows inside a transaction, checks
the actual hybrid RPC as `service_role`, tests pattern/exclusion and the
similarity gate, and rolls back. A collision with an existing fixture ID fails
instead of replacing data. Confirm no `staging-parity-dc468` provider rows
remain afterward. From the repository root run
`python -m pytest -q telemetry/tests/test_memory_search.py -k staging_parity_fixture`
to check the same ranking and threshold outcomes in SQLite and the fake client.
The SQL exercises PostgreSQL privileges and the RPC directly; it does not test
the HTTP Data API or claim keyword-score parity across different search engines.
RLS has no public policies on `memory_docs`: server-side service-role access is
intentional, while anonymous and authenticated callers cannot execute the RPC.

### HTTP Data API check

To test the actual Python Supabase client against a designated staging project,
set `CS_TEST_SUPABASE_URL`, `CS_TEST_SUPABASE_REF` (the project reference) and
`CS_TEST_SUPABASE_KEY` (a server-side service-role or secret key) in a private
process environment, then run:

```bash
python -m pytest -q telemetry/tests/test_memory_http_staging.py
```

The test skips when any setting is missing and rejects a URL that does not match
the supplied project reference. It indexes two isolated UUID-namespaced synthetic
documents, calls the real hybrid RPC through the Data API, checks filtering and
scores, and deletes its own rows in a `finally` block. A failed cleanup fails the
test; check the reported IDs on staging if cleanup fails. Never commit or send the
service key in chat. The test performs real writes, so use a staging project.
# Recent memory

`telemetry.memory.list_recent(limit=20)` returns `MemoryDoc` records newest first,
with `doc_id` as the tie-breaker. It returns an empty list when memory is disabled
or the limit is not positive. It does not create embeddings or contact an embedding
provider. Use the existing shared store configuration for SQLite or Supabase.
Timestamps are ordered by UTC instant (including offsets and microseconds), with
naive ISO timestamps interpreted as UTC and invalid or unsupported timestamps
last. Supabase deployments must apply
`telemetry/db/migrations/20261201142606_recent_memory_utc.sql` before deploying
this version; its RPC is available only to the server-side service role.
