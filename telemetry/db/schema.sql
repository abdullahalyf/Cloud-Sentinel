-- CloudSentinel database schema v2 (Supabase / PostgreSQL).   Owner: Fojle.
-- Must stay in sync with shared/contracts.py rows and LocalStore._SCHEMA in shared/store.py.
-- This is the base schema (0001_init). On a fresh Supabase database, run this file,
-- enable pgvector (extension "vector" in schema "extensions"), include public and
-- extensions on the migration session's search_path, then apply every
-- subsequent telemetry/db/migrations/*.sql in filename order, starting at 0002.
-- These migrations install incident memory, the transactional outbox, postmortem
-- storage and their service-role RPCs. For an existing database apply only pending
-- migrations. After each successful step (including the 0001_init base), run
-- python telemetry/db/migrate.py --mark-applied <version> with the filename stem.
-- Running that tool without arguments lists pending versions.
-- JSON columns are TEXT holding JSON (same as SQLite) so both stores behave identically.

create table if not exists agents (
    agent_id      text primary key,
    display_name  text        not null default '',
    runtime       text        not null default 'fake',
    runtime_id    text        not null default '',
    state         text        not null default 'healthy',  -- healthy|suspicious|paused|probation|killed
    budget_usd    real        not null default 0.5,
    spend_usd     real        not null default 0,
    total_tokens  integer     not null default 0,
    last_seen_ts  double precision not null default 0,
    baseline      json        not null default '{}'::json,   -- adaptive per-agent limits (A4)
    updated_at    timestamptz not null default now()
);

create table if not exists spans (
    id             bigint generated always as identity primary key,
    trace_id       text not null default '',
    span_id        text not null default '',
    parent_span_id text not null default '',
    agent_id       text not null,
    operation      text not null,                 -- invoke_agent | chat | execute_tool | graph_node | cs_verdict
    name           text not null default '',
    provider       text not null default '',
    model          text not null default '',
    input_tokens   integer not null default 0,
    output_tokens  integer not null default 0,
    cost_usd       double precision not null default 0,
    tool_name      text not null default '',
    tool_args      text not null default '{}',    -- JSON
    prompt_preview text not null default '',
    prompt_hash    text not null default '',
    task_id        text not null default '',
    task_status    text not null default '',
    status         text not null default 'ok',    -- ok | error
    error_type     text not null default '',
    start_ts       double precision not null default 0,
    end_ts         double precision not null default 0,
    duration_ms    double precision not null default 0,
    detail         text not null default '{}',    -- JSON; graph_node: {node, step, framework, changed}
    created_at     timestamptz not null default now()
);
create index if not exists spans_agent_ts on spans (agent_id, start_ts);
alter table spans add column if not exists detail text not null default '{}';  -- for databases made before 4 Nov

create table if not exists agent_metrics (
    id             bigint generated always as identity primary key,
    agent_id       text not null,
    state          text not null,
    tokens_per_min integer not null default 0,
    usd_per_min    double precision not null default 0,
    calls_per_sec  real not null default 0,
    total_tokens   integer not null default 0,
    spend_usd      double precision not null default 0,
    budget_usd     double precision not null default 0,
    exact_repeats  integer not null default 0,
    loop_score     real not null default 0,
    tool_cycle     integer not null default 0,
    memory_mb      real not null default 0,
    memory_pct     real not null default 0,
    created_at     timestamptz not null default now()
);
create index if not exists metrics_created on agent_metrics (created_at desc);

create table if not exists alerts (
    id         bigint generated always as identity primary key,
    agent_id   text not null,
    severity   text not null,          -- info | warning | critical
    rule       text not null,
    message    text not null,
    created_at timestamptz not null default now()
);

create table if not exists verdicts (
    id            bigint generated always as identity primary key,
    agent_id      text not null,
    source        text not null,       -- claude | gemini | ollama | openai_compat | fallback
    action        text not null,       -- KILL | PAUSE | WARN | IGNORE
    confidence    real not null,
    pattern       text not null,
    reason        text not null,
    suggested_fix text not null default '',
    latency_ms    real not null default 0,
    created_at    timestamptz not null default now(),
    -- Contract v3 (C3), applied to existing databases by 20261201145003_verdict_context.sql.
    provider          text not null default '',      -- the judge provider that was asked
    similar_incidents text not null default '[]'     -- JSON: [{doc_id, score, fix}]
);

create table if not exists actions (
    id                    bigint generated always as identity primary key,
    agent_id              text not null,
    action                text not null,   -- KILL|PAUSE|RESUME|RESTART|WARN|SET_BUDGET|MEMORY_EDIT|TOOL_*
    actor                 text not null,   -- rules|claude|gemini|fallback|human|policy|mcp
    reason                text not null,
    usd_saved_estimate    double precision not null default 0,
    tokens_saved_estimate integer not null default 0,
    created_at            timestamptz not null default now()
);

create table if not exists commands (
    id           bigint generated always as identity primary key,
    agent_id     text not null,
    command      text not null,            -- KILL|PAUSE|RESUME|RESTART|GO_ROGUE|SET_BUDGET
    params       text not null default '{}',
    requested_by text not null default 'dashboard',
    reason       text not null default '',
    status       text not null default 'pending',   -- pending | done | failed
    result       text not null default '',
    created_at   timestamptz not null default now()
);
create index if not exists commands_status_idx on commands (status, id);

create table if not exists agent_memory (
    id         bigint generated always as identity primary key,
    agent_id   text not null,
    version    integer not null,
    content    text not null default '{}',   -- JSON object
    edited_by  text not null default 'agent', -- agent | human | mcp
    reason     text not null default '',
    created_at timestamptz not null default now()
);
create index if not exists memory_agent_version on agent_memory (agent_id, version desc);

create table if not exists tool_calls (
    id         bigint generated always as identity primary key,
    agent_id   text not null,
    tool_name  text not null,
    args       text not null default '{}',
    decision   text not null default 'pending',  -- pending|allow|deny|rewrite|timeout
    final_args text not null default '{}',
    decided_by text not null default '',
    reason     text not null default '',
    value_usd  double precision not null default 0,
    created_at timestamptz not null default now(),
    decided_at text not null default ''
);
create index if not exists tool_calls_decision on tool_calls (decision, id);

-- Auto-heal (A3): the judge proposes a patch, a confident one is applied, the rest waits for a human.
create table if not exists heal_proposals (
    id           bigint generated always as identity primary key,
    agent_id     text not null,
    kind         text not null default 'memory_patch',  -- memory_patch|tool_policy
    patch        text not null default '{}',
    confidence   double precision not null default 0,
    status       text not null default 'pending',       -- pending|applied|rejected|expired
    verdict_id   bigint not null default 0,
    base_version integer not null default 0,             -- the agent_memory version the judge saw
    reason       text not null default '',
    decided_by   text not null default '',
    created_at   timestamptz not null default now(),
    decided_at   text not null default ''
);
create index if not exists heal_proposals_status on heal_proposals (status, id desc);

-- Added 5 Nov (Fojle F9): which telemetry/db/migrations/*.sql files were applied (telemetry/db/migrate.py)
create table if not exists schema_migrations (
    version    text primary key,
    applied_at timestamptz not null default now()
);

-- Brain workers (added 8 Nov, A8): every brain worker process heartbeats here every 2 s.
-- A worker that stops heartbeating is dead — the others take its agents within 15 s.
create table if not exists workers (
    worker_id    text primary key,
    started_at   double precision not null default 0,   -- when the worker came up (not the last beat)
    last_seen    double precision not null default 0,   -- unix seconds of the last heartbeat
    agents_owned integer not null default 0,             -- how many agents it currently owns
    pid          integer not null default 0
);
create index if not exists workers_last_seen on workers (last_seen);

-- The tamper-evident audit log (added 8 Nov, B7). Every decision and every human
-- action is appended here, and each row links to the one before it by hash — so
-- an edit in the middle breaks every link after it, and so does a deletion.
-- Append-only: nothing in this table is ever updated.
create table if not exists audit_log (
    id         bigint generated always as identity primary key,
    seq        integer not null,                       -- position in the chain, starting at 1
    agent_id   text not null default '',
    kind       text not null default 'decision',       -- decision | human | policy
    actor      text not null default '',
    action     text not null default '',
    reason     text not null default '',
    prev_hash  text not null,                          -- the hash of the entry before this one
    hash       text not null,                          -- this entry's own hash
    created_at timestamptz not null default now()
);
create index if not exists audit_log_seq on audit_log (seq);

-- The tool registry (added 8 Nov, B8). A registry (an MCP server, a tool hub)
-- reports the tools it serves and the descriptions it serves them with. The brain
-- checks the descriptions for steering — a description is what the agent reads
-- before it decides, so a poisoned one is an attack on the agent's instructions.
-- The description is kept as it was served, so a human can see what the registry
-- actually said.
create table if not exists tool_registry (
    id           bigint generated always as identity primary key,
    registry     text not null default '',              -- which registry reported the tool
    tool_name    text not null,                         -- the tool's name, as the agent calls it
    description  text not null default '',              -- the description, as the registry served it
    reported_by  text not null default 'mcp',           -- who reported it
    status       text not null default 'clean',         -- clean | poisoned
    reasons      text not null default '',              -- why the detector said what it said
    score        double precision not null default 0,    -- how sure the detector was
    created_at   timestamptz not null default now(),
    updated_at   timestamptz not null default now(),
    unique (registry, tool_name)
);
create index if not exists tool_registry_status on tool_registry (status);

-- Hackathon note: the service-role key is used from trusted laptops only.
-- Never put it in a publicly deployed dashboard (the dashboard talks to the API, not the DB).
