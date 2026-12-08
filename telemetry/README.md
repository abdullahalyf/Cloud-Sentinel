# Run CloudSentinel on Supabase

Run the following commands from the repository root. Use a disposable project for
your first demo. Fake mode writes simulated agent data to the configured database.

1. Create a Supabase project and wait until it is ready, or select an existing
   staging project. Copy its Project URL and its server-side secret key from the
   dashboard. Keep them in your local, git-ignored `.env`. Use the same project
   for both values. Set the following entries, substituting your own values.

   ```dotenv
   SUPABASE_URL=<project URL>
   SUPABASE_KEY=<server-side secret key>
   CS_API_HOST=127.0.0.1
   CS_ALERTS_ENABLED=false
   ```

2. In an activated Python 3.12 environment run
   `python -m pip install -r requirements.txt`. On a **fresh project**, run
   [schema.sql](db/schema.sql) in the Supabase SQL Editor, then record the base
   with `python telemetry/db/migrate.py --mark-applied 0001_init`. On an existing
   installation, start with `python telemetry/db/migrate.py --status`.

3. Enable pgvector for the new database by running
   `CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA extensions;`.
   Run `python telemetry/db/migrate.py --status`. For each pending version in
   filename order, print its SQL with `python telemetry/db/migrate.py --print VERSION`.
   In the SQL Editor, prepend `SET search_path TO public, extensions;` to that
   SQL and run it in the same submission. After it succeeds, run
   `python telemetry/db/migrate.py --mark-applied VERSION`. Repeat until every
   entry shows `applied`. The Python script tracks migrations. The SQL Editor
   actually installs the tables and functions.

4. Start the API and simulated agents with `python -m brain --fake --no-auto-rogue`.
   Look for `store: Supabase` in the startup output. From a second terminal run
   `curl http://127.0.0.1:8000/v1/health`. The health endpoint is public. For protected API routes,
   send your API token in the `X-CS-Token` header. In the SQL Editor run
   `select agent_id, state from public.agents order by agent_id;` and check that
   the simulated agents appear. Stop the brain with Ctrl+C.

**Troubleshooting.** If the brain reports SQLite, check both entries in the
repository-root `.env`, check for environment variables overriding them, and restart.
For an unauthorized or permission-denied response, verify that the backend is using
the secret key from the same project and that its service role has Data API access.
If a table, RPC or vector type is missing, check the migration SQL, extension schema
and search path. A ledger entry alone does not prove the SQL succeeded.

**Cleanup.** Stop the brain first. On a disposable database,
`python telemetry/db/reset.py` previews counts and prompts before clearing the
operational tables (including audit history). Its scope is the `TABLES` list in
`shared/store.py`; it is not a full schema reset. To retain demo history but
expire old metrics and spans, review [cleanup.sql](db/cleanup.sql) and run it in
the SQL Editor only if you want the included hourly pg_cron jobs. The file includes
the inspection and unscheduling commands.

The migrations protect `commands` and `agent_memory` with row-level security and
restrict table access to the backend service role. Check that the final protection
migration is marked applied, and keep the secret key on the backend.
