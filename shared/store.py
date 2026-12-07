"""
Storage layer (CONTRACTS §5). Everyone except the dashboard uses `get_store()`.

  • SUPABASE_URL + SUPABASE_KEY set → SupabaseStore (cloud, shared by the team)   — Fojle
  • not set                         → LocalStore   (SQLite file, works offline)  — reference implementation

Both MUST behave identically (shared/tests/test_store_contract.py checks this).
Read methods return plain dicts; JSON columns (tool_args, params, content, args, final_args) are
decoded to Python objects.
"""
from __future__ import annotations

import sqlite3
import json
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional, Protocol

from shared.config import settings
from shared.contracts import (ActionRow, AgentRow, AlertRow, AuditRow, CommandRow, HealProposalRow,
                              MemoryConflict, MemoryRow, MetricRow, SpanRow, ToolCallRow,
                              ToolRegistryRow, VerdictRow, load_json, utc_now_iso)

TABLES = ("agents", "spans", "agent_metrics", "alerts", "verdicts", "actions", "commands",
          "agent_memory", "tool_calls", "heal_proposals", "audit_log", "tool_registry")
JSON_COLUMNS = ("tool_args", "params", "content", "args", "final_args", "detail", "patch", "baseline",
                "similar_incidents")

# Narrow analytics projection: prompts, tool arguments and free-text reasons stay out.
WAREHOUSE_COLUMNS = {
    "spans": ("id", "agent_id", "created_at", "cost_usd"),
    "verdicts": ("id", "agent_id", "created_at", "action", "pattern"),
    "actions": ("id", "agent_id", "created_at", "action", "usd_saved_estimate"),
    "alerts": ("id", "agent_id", "created_at", "rule"),
    "tool_calls": ("id", "agent_id", "created_at", "tool_name", "decision", "decided_by"),
}


def _since_iso(minutes: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(minutes=minutes)).isoformat()


def decode(row: dict) -> dict:
    """Turn JSON text columns into Python objects."""
    for col in JSON_COLUMNS:
        if col in row:
            row[col] = load_json(row[col])
    return row



def _without_empty_c3(rows: list[dict]) -> list[dict]:
    """Contract v3 (C3): an empty `provider` or `similar_incidents` is left out of a verdict, as on
    the way in (`VerdictRow.to_row`), so both stores answer the same before and after the columns exist."""
    for row in rows:
        if not row.get("provider"):
            row.pop("provider", None)
        if not row.get("similar_incidents"):
            row.pop("similar_incidents", None)
    return rows

class Store(Protocol):
    # writes
    def upsert_agent(self, row: AgentRow) -> None: ...
    def insert_spans(self, rows: list[SpanRow]) -> None: ...
    def insert_metric(self, row: MetricRow) -> None: ...
    def insert_alert(self, row: AlertRow) -> None: ...
    def insert_verdict(self, row: VerdictRow) -> int: ...
    def request_postmortem_memory(self, incident_id: int) -> None: ...
    def write_postmortem_with_memory_event(self, report: dict, doc: dict) -> None: ...
    def complete_postmortem_request(self, item_id: int, token: str, report: dict, doc: dict) -> None: ...
    def insert_action(self, row: ActionRow) -> None: ...
    def insert_command(self, row: CommandRow) -> int: ...
    def finish_command(self, command_id: int, status: str, result: str) -> None: ...
    def write_memory(self, agent_id: str, content: dict, edited_by: str, reason: str = "",
                     base_version: Optional[int] = None) -> dict: ...
    def insert_tool_call(self, row: ToolCallRow) -> int: ...
    def decide_tool_call(self, call_id: int, decision: str, final_args: Optional[dict],
                         decided_by: str, reason: str) -> None: ...
    def insert_heal_proposal(self, row: HealProposalRow) -> int: ...
    def decide_heal_proposal(self, proposal_id: int, status: str, decided_by: str,
                             reason: str = "") -> None: ...
    # the tamper-evident audit chain (B7)
    def insert_audit(self, row: AuditRow) -> None: ...
    def audit_entries(self, limit: int = 200, after_seq: int = 0) -> list[dict]: ...
    def audit_head(self) -> Optional[dict]: ...
    # brain workers (A8): the heartbeat that says "I am alive and here is what I own"
    def heartbeat_worker(self, worker_id: str, started_at: float, last_seen: float,
                         agents_owned: int, pid: int = 0) -> None: ...
    def list_workers(self, seen_within_seconds: Optional[float] = None) -> list[dict]: ...
    def remove_worker(self, worker_id: str) -> None: ...
    # the tool registry (B8): the tools a registry serves, and what the brain found
    def upsert_tool(self, row: ToolRegistryRow) -> None: ...
    def list_tools(self, registry: Optional[str] = None, status: Optional[str] = None,
                   limit: int = 200) -> list[dict]: ...
    def get_tool(self, registry: str, tool_name: str) -> Optional[dict]: ...
    # reads
    def list_agents(self) -> list[dict]: ...
    def get_agent(self, agent_id: str) -> Optional[dict]: ...
    def spans_after(self, last_id: int, limit: int = 2000) -> list[dict]: ...
    def warehouse_page(self, table: str, after_id: int, limit: int = 1000) -> list[dict]: ...
    def warehouse_highwater(self, table: str) -> int: ...
    def recent_spans(self, minutes: float = 5, agent_id: Optional[str] = None) -> list[dict]: ...
    def recent_metrics(self, minutes: float = 5, agent_id: Optional[str] = None) -> list[dict]: ...
    def recent_alerts(self, limit: int = 50) -> list[dict]: ...
    def recent_verdicts(self, limit: int = 20, agent_id: Optional[str] = None) -> list[dict]: ...
    def recent_actions(self, limit: int = 50) -> list[dict]: ...
    def pending_commands(self) -> list[dict]: ...
    def get_memory(self, agent_id: str) -> Optional[dict]: ...
    def memory_history(self, agent_id: str, limit: int = 10) -> list[dict]: ...
    def get_tool_call(self, call_id: int) -> Optional[dict]: ...
    def list_tool_calls(self, status: Optional[str] = None, limit: int = 50) -> list[dict]: ...
    def get_heal_proposal(self, proposal_id: int) -> Optional[dict]: ...
    def list_heal_proposals(self, status: Optional[str] = None, agent_id: Optional[str] = None,
                            limit: int = 50) -> list[dict]: ...
    # admin
    def reset(self) -> None: ...


def _conflicts(history: list[dict], base_version: Optional[int], edited_by: str) -> bool:
    """An agent may not overwrite a human/MCP edit it has not seen yet."""
    if edited_by != "agent" or base_version is None:
        return False
    return any(h["version"] > base_version and h["edited_by"] in ("human", "mcp") for h in history)


# ─────────────────────────────────────────────────────────────────────────────
class LocalStore:
    """SQLite version. Same tables as telemetry/db/schema.sql."""

    _SCHEMA = """
    create table if not exists agents (
        agent_id text primary key, display_name text, runtime text, runtime_id text, state text,
        budget_usd real, spend_usd real, total_tokens integer, last_seen_ts real, baseline text,
        updated_at text);
    create table if not exists spans (
        id integer primary key autoincrement, trace_id text, span_id text, parent_span_id text,
        agent_id text, operation text, name text, provider text, model text, input_tokens integer,
        output_tokens integer, cost_usd real, tool_name text, tool_args text, prompt_preview text,
        prompt_hash text, task_id text, task_status text, status text, error_type text,
        start_ts real, end_ts real, duration_ms real, detail text, created_at text);
    create index if not exists spans_agent_ts on spans (agent_id, start_ts);
    create table if not exists agent_metrics (
        id integer primary key autoincrement, agent_id text, state text, tokens_per_min integer,
        usd_per_min real, calls_per_sec real, total_tokens integer, spend_usd real, budget_usd real,
        exact_repeats integer, loop_score real, tool_cycle integer, memory_mb real, memory_pct real,
        created_at text);
    create index if not exists metrics_created on agent_metrics (created_at);
    create table if not exists alerts (
        id integer primary key autoincrement, agent_id text, severity text, rule text, message text,
        created_at text);
    create table if not exists verdicts (
        id integer primary key autoincrement, agent_id text, source text, action text,
        confidence real, pattern text, reason text, suggested_fix text, latency_ms real, created_at text,
        provider text not null default '', similar_incidents text not null default '[]');
    create table if not exists memory_event_outbox (
        id integer primary key autoincrement, doc_id text not null,
        payload text not null, attempts integer not null default 0,
        next_attempt real not null default 0, lease_until real not null default 0,
        lease_token text);
    create table if not exists postmortem_reports (
        incident_id integer primary key, report text not null, created_at text not null);
    create index if not exists memory_event_outbox_doc_id on memory_event_outbox(doc_id, id);
    create index if not exists memory_event_outbox_ready on memory_event_outbox(next_attempt, lease_until, id);
    create table if not exists actions (
        id integer primary key autoincrement, agent_id text, action text, actor text, reason text,
        usd_saved_estimate real, tokens_saved_estimate integer, created_at text);
    create table if not exists commands (
        id integer primary key autoincrement, agent_id text, command text, params text,
        requested_by text, reason text, status text, result text, created_at text);
    create table if not exists agent_memory (
        id integer primary key autoincrement, agent_id text, version integer, content text,
        edited_by text, reason text, created_at text);
    create table if not exists tool_calls (
        id integer primary key autoincrement, agent_id text, tool_name text, args text,
        decision text, final_args text, decided_by text, reason text, value_usd real,
        created_at text, decided_at text);
    create table if not exists heal_proposals (
        id integer primary key autoincrement, agent_id text, kind text, patch text,
        confidence real, status text, verdict_id integer, base_version integer, reason text,
        decided_by text, decided_at text, created_at text);
    create table if not exists schema_migrations (
        version text primary key, applied_at text);
    -- Brain workers (A8): every worker process heartbeats here. A worker that stops
    -- heartbeating is dead, and the others take its agents.
    create table if not exists workers (
        worker_id text primary key, started_at real, last_seen real,
        agents_owned integer not null default 0, pid integer not null default 0);
    -- The tamper-evident audit log (B7). `seq` is the position in the chain and
    -- `prev_hash` links each entry to the one before it, so an edit in the middle
    -- breaks every link after it. Append-only: nothing here is ever updated.
    create table if not exists audit_log (
        id integer primary key autoincrement, seq integer, agent_id text, kind text,
        actor text, action text, reason text, prev_hash text, hash text, created_at text);
    -- The tool registry (B8): the tools a registry serves, with the descriptions the
    -- brain checked. A poisoned description is one that tried to steer the agent.
    create table if not exists tool_registry (
        id integer primary key autoincrement, registry text, tool_name text, description text,
        reported_by text, status text, reasons text, score real, created_at text, updated_at text,
        unique (registry, tool_name));
    """

    def __init__(self, path: str):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(path, check_same_thread=False, timeout=10)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("pragma journal_mode=wal")  # brain + dashboard + collector at once
        # A8: several brain worker processes share this one file, so a write can collide
        # with another's. The busy timeout makes the loser wait instead of failing —
        # without it, "database is locked" is a normal error and the tick dies.
        self._conn.execute("pragma busy_timeout=5000")
        self._conn.executescript(self._SCHEMA)
        self._migrate()
        self._lock = threading.RLock()

    # ── helpers ──
    def _insert(self, table: str, row: dict) -> int:
        cols = ", ".join(row)
        marks = ", ".join("?" for _ in row)
        with self._lock:
            cur = self._conn.execute(f"insert into {table} ({cols}) values ({marks})", list(row.values()))
            self._conn.commit()
            return int(cur.lastrowid or 0)

    def _select(self, sql: str, params: tuple = ()) -> list[dict]:
        with self._lock:
            return [decode(dict(r)) for r in self._conn.execute(sql, params).fetchall()]

    def _exec(self, sql: str, params: tuple = ()) -> None:
        with self._lock:
            self._conn.execute(sql, params)
            self._conn.commit()

    # ── writes ──
    def upsert_agent(self, row: AgentRow) -> None:
        d = row.to_row()
        cols = ", ".join(d)
        marks = ", ".join("?" for _ in d)
        update_cols = [c for c in d if c != "agent_id"]
        # An empty baseline means "the caller has no new baseline" (the brain writes the agent row every
        # tick), so the learned baseline already in the row must survive. Writing "{}" would wipe it.
        if not (d.get("baseline") or "{}").strip("{}").strip():
            update_cols = [c for c in update_cols if c != "baseline"]
        updates = ", ".join(f"{c}=excluded.{c}" for c in update_cols)
        self._exec(f"insert into agents ({cols}) values ({marks}) "
                   f"on conflict(agent_id) do update set {updates}", tuple(d.values()))

    def _migrate(self) -> None:
        """Add columns that newer contracts introduced to an older data/*.db file (additive only)."""
        cols = {r[1] for r in self._conn.execute("pragma table_info(spans)")}
        if "detail" not in cols:
            self._conn.execute("alter table spans add column detail text")
            self._conn.commit()
        agent_cols = {r[1] for r in self._conn.execute("pragma table_info(agents)")}
        if "baseline" not in agent_cols:
            self._conn.execute("alter table agents add column baseline text not null default '{}'")
            self._conn.commit()
        # contract v3 (C3): the verdict's judge provider and the similar incidents it read
        verdict_cols = {r[1] for r in self._conn.execute("pragma table_info(verdicts)")}
        if "provider" not in verdict_cols:
            self._conn.execute("alter table verdicts add column provider text not null default ''")
        if "similar_incidents" not in verdict_cols:
            self._conn.execute("alter table verdicts add column similar_incidents text not null default '[]'")
        self._conn.commit()

    def insert_spans(self, rows: list[SpanRow]) -> None:
        if not rows:
            return
        dicts = [r.to_row() for r in rows]
        cols = ", ".join(dicts[0])
        marks = ", ".join("?" for _ in dicts[0])
        with self._lock:
            self._conn.executemany(f"insert into spans ({cols}) values ({marks})",
                                   [list(d.values()) for d in dicts])
            self._conn.commit()

    def insert_metric(self, row: MetricRow) -> None:
        self._insert("agent_metrics", row.to_row())

    def insert_alert(self, row: AlertRow) -> None:
        self._insert("alerts", row.to_row())

    def insert_verdict(self, row: VerdictRow) -> int:
        return self._insert("verdicts", row.to_row())

    def insert_verdict_with_memory_event(self, row: VerdictRow, symptoms: str) -> int:
        """Commit a verdict and its indexing event together in the source database."""
        if row.action not in ("PAUSE", "KILL"):
            raise ValueError("memory events are only generated for PAUSE or KILL verdicts")
        values = row.to_row()
        columns = ", ".join(values)
        placeholders = ", ".join("?" for _ in values)
        with self._lock, self._conn:
            result = self._conn.execute(f"INSERT INTO verdicts ({columns}) VALUES ({placeholders})",
                                        tuple(values.values()))
            verdict_id = int(result.lastrowid)
            text = f"Symptoms: {symptoms}\nReason: {row.reason}"
            if row.suggested_fix:
                text += f"\nSuggested fix (not yet applied): {row.suggested_fix}"
            doc_id = f"verdict:{verdict_id}"
            payload = {"event": "verdict", "doc": {
                "doc_id": doc_id, "kind": "verdict", "agent_id": row.agent_id,
                "pattern": row.pattern, "text": text, "fix": None, "outcome": None,
                "created_at": row.created_at}}
            self._conn.execute("INSERT INTO memory_event_outbox (doc_id, payload) VALUES (?, ?)",
                               (doc_id, json.dumps(payload, ensure_ascii=False)))
            return verdict_id

    def write_postmortem_with_memory_event(self, report: dict, doc: dict) -> None:
        """Commit the report and its indexing event together."""
        incident_id = int(report["incident_id"])
        doc_id = f"postmortem:{incident_id}"
        if incident_id <= 0 or doc.get("doc_id") != doc_id or doc.get("kind") != "postmortem" or not doc.get("text") or not doc.get("created_at"):
            raise ValueError("invalid postmortem document")
        payload = {"event": "postmortem", "doc": doc}
        with self._lock, self._conn:
            self._conn.execute("INSERT INTO postmortem_reports (incident_id, report, created_at) VALUES (?, ?, ?) "
                               "ON CONFLICT(incident_id) DO UPDATE SET report=excluded.report, created_at=excluded.created_at",
                               (incident_id, json.dumps(report, ensure_ascii=False), doc["created_at"]))
            self._conn.execute("INSERT INTO memory_event_outbox (doc_id, payload) VALUES (?, ?)",
                               (doc_id, json.dumps(payload, ensure_ascii=False)))

    def request_postmortem_memory(self, incident_id: int) -> None:
        """Record an intent before report generation so a restart can resume it."""
        with self._lock, self._conn:
            if not self._conn.execute("SELECT 1 FROM alerts WHERE id=?", (incident_id,)).fetchone():
                raise ValueError("incident not found")
            payload = {"event": "postmortem.requested", "incident_id": incident_id}
            self._conn.execute("INSERT INTO memory_event_outbox (doc_id, payload) VALUES (?, ?)",
                               (f"postmortem:{incident_id}", json.dumps(payload)))

    def complete_postmortem_request(self, item_id: int, token: str, report: dict, doc: dict) -> None:
        """Replace a leased intent with its report event in the same transaction."""
        incident_id = int(report["incident_id"])
        if doc.get("doc_id") != f"postmortem:{incident_id}" or doc.get("kind") != "postmortem" or not doc.get("text") or not doc.get("created_at"):
            raise ValueError("invalid postmortem document")
        with self._lock, self._conn:
            cur = self._conn.execute("UPDATE memory_event_outbox SET payload=?, lease_until=0, lease_token=NULL, next_attempt=0 "
                                     "WHERE id=? AND doc_id=? AND lease_token=? AND lease_until>? "
                                     "AND json_extract(payload, '$.event')='postmortem.requested'",
                                     (json.dumps({"event": "postmortem", "doc": doc}, ensure_ascii=False),
                                      item_id, doc["doc_id"], token, time.time()))
            if cur.rowcount != 1:
                raise RuntimeError("Postmortem request lease expired")
            self._conn.execute("INSERT INTO postmortem_reports (incident_id, report, created_at) VALUES (?, ?, ?) "
                               "ON CONFLICT(incident_id) DO UPDATE SET report=excluded.report, created_at=excluded.created_at",
                               (incident_id, json.dumps(report, ensure_ascii=False), doc["created_at"]))

    def insert_action(self, row: ActionRow) -> None:
        self._insert("actions", row.to_row())

    def insert_command(self, row: CommandRow) -> int:
        return self._insert("commands", row.to_row())

    def finish_command(self, command_id: int, status: str, result: str) -> None:
        self._exec("update commands set status=?, result=? where id=?", (status, result, command_id))

    def write_memory(self, agent_id: str, content: dict, edited_by: str, reason: str = "",
                     base_version: Optional[int] = None) -> dict:
        with self._lock:
            with self._conn:
                self._conn.execute("BEGIN IMMEDIATE")
                history = self.memory_history(agent_id, limit=50)
                if _conflicts(history, base_version, edited_by):
                    raise MemoryConflict(f"memory of {agent_id} was changed by a human; reload it first")
                version = (history[0]["version"] if history else 0) + 1
                values = MemoryRow(agent_id, version, content, edited_by, reason).to_row()
                columns = ", ".join(values)
                placeholders = ", ".join("?" for _ in values)
                self._conn.execute(f"INSERT INTO agent_memory ({columns}) VALUES ({placeholders})",
                                   tuple(values.values()))
            return self.get_memory(agent_id)  # type: ignore[return-value]

    def write_memory_with_heal_event(self, agent_id: str, content: dict, edited_by: str,
                                     verdict_id: int, patch: dict, reason: str = "",
                                     base_version: Optional[int] = None) -> dict:
        """Commit an applied memory patch and its indexing event together."""
        if not verdict_id or not patch:
            raise ValueError("a verdict ID and an applied patch are required")
        with self._lock:
            with self._conn:
                # Serialize version selection with other SQLite writers, including
                # writers in another process using a different Python lock.
                self._conn.execute("BEGIN IMMEDIATE")
                history = self.memory_history(agent_id, limit=50)
                current_version = history[0]["version"] if history else 0
                if base_version is not None and current_version != base_version:
                    raise MemoryConflict(f"memory of {agent_id} was changed by a human; reload it first")
                version = current_version + 1
                values = MemoryRow(agent_id, version, content, edited_by, reason).to_row()
                columns = ", ".join(values)
                placeholders = ", ".join("?" for _ in values)
                doc_id = f"verdict:{verdict_id}"
                fix = json.dumps(patch, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
                payload = {"event": "heal.applied", "doc_id": doc_id, "fix": fix}
                self._conn.execute(f"INSERT INTO agent_memory ({columns}) VALUES ({placeholders})",
                                   tuple(values.values()))
                self._conn.execute("INSERT INTO memory_event_outbox (doc_id, payload) VALUES (?, ?)",
                                   (doc_id, json.dumps(payload, ensure_ascii=False)))
            return self.get_memory(agent_id)  # type: ignore[return-value]

    def apply_heal_proposal_with_memory_event(self, proposal_id: int, agent_id: str, content: dict,
                                              edited_by: str, verdict_id: int, patch: dict,
                                              reason: str, base_version: int) -> None:
        """Atomically apply a pending proposal, memory update, and indexing event."""
        if not verdict_id or not patch:
            raise ValueError("a verdict ID and an applied patch are required")
        with self._lock, self._conn:
            self._conn.execute("BEGIN IMMEDIATE")
            proposal = self._conn.execute("SELECT * FROM heal_proposals WHERE id=?", (proposal_id,)).fetchone()
            if proposal is None:
                raise LookupError(f"heal proposal {proposal_id} not found")
            if (proposal["status"] != "pending" or proposal["kind"] != "memory_patch"
                    or proposal["agent_id"] != agent_id or proposal["verdict_id"] != verdict_id
                    or load_json(proposal["patch"]) != patch):
                raise ValueError("heal proposal changed before it could be applied")
            history = self.memory_history(agent_id, limit=50)
            current_version = history[0]["version"] if history else 0
            if current_version != base_version:
                raise MemoryConflict(f"memory of {agent_id} changed; reload it first")
            values = MemoryRow(agent_id, current_version + 1, content, edited_by, reason).to_row()
            columns = ", ".join(values)
            placeholders = ", ".join("?" for _ in values)
            self._conn.execute(f"INSERT INTO agent_memory ({columns}) VALUES ({placeholders})", tuple(values.values()))
            doc_id = f"verdict:{verdict_id}"
            fix = json.dumps(patch, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
            payload = {"event": "heal.applied", "doc_id": doc_id, "fix": fix}
            self._conn.execute("INSERT INTO memory_event_outbox (doc_id, payload) VALUES (?, ?)",
                               (doc_id, json.dumps(payload, ensure_ascii=False)))
            self._conn.execute("UPDATE heal_proposals SET status=?, decided_by=?, reason=?, decided_at=? WHERE id=?",
                               ("applied", edited_by, reason, utc_now_iso(), proposal_id))

    def insert_tool_call(self, row: ToolCallRow) -> int:
        return self._insert("tool_calls", row.to_row())

    def decide_tool_call(self, call_id: int, decision: str, final_args: Optional[dict],
                         decided_by: str, reason: str) -> None:
        from shared.contracts import _dump
        self._exec("update tool_calls set decision=?, final_args=?, decided_by=?, reason=?, decided_at=? "
                   "where id=?", (decision, _dump(final_args or {}), decided_by, reason, utc_now_iso(), call_id))

    def insert_heal_proposal(self, row: HealProposalRow) -> int:
        return self._insert("heal_proposals", row.to_row())

    def decide_heal_proposal(self, proposal_id: int, status: str, decided_by: str,
                             reason: str = "") -> None:
        with self._lock, self._conn:
            result = self._conn.execute(
                "update heal_proposals set status=?, decided_by=?, reason=?, decided_at=? "
                "where id=? and status='pending'", (status, decided_by, reason, utc_now_iso(), proposal_id))
            if result.rowcount != 1:
                raise ValueError("heal proposal is no longer pending")

    # ── the tamper-evident audit chain (B7) ──────────────────────────────────
    def insert_audit(self, row: AuditRow) -> None:
        """Append one link to the chain. Nothing here is ever updated."""
        self._insert("audit_log", row.to_row())

    def audit_entries(self, limit: int = 200, after_seq: int = 0) -> list[dict]:
        """The chain, oldest first. `after_seq` reads only what comes after a position."""
        return self._select("select * from audit_log where seq > ? order by seq limit ?",
                            (int(after_seq or 0), int(limit)))

    def audit_head(self) -> Optional[dict]:
        """The last link in the chain — the one whose hash everything else points at."""
        rows = self._select("select * from audit_log order by seq desc limit 1")
        return rows[0] if rows else None

    # ── brain workers (A8) ───────────────────────────────────────────────────
    def heartbeat_worker(self, worker_id: str, started_at: float, last_seen: float,
                         agents_owned: int, pid: int = 0) -> None:
        """Say "I am alive and here is what I own".

        `started_at` is kept across heartbeats (it is when the worker came up, not now), so a
        heartbeat must not overwrite it with the current time — a worker's uptime would reset
        every two seconds and nobody could tell a fresh worker from a long-running one.
        """
        self._exec("insert into workers (worker_id, started_at, last_seen, agents_owned, pid) "
                   "values (?, ?, ?, ?, ?) "
                   "on conflict(worker_id) do update set last_seen=excluded.last_seen, "
                   "agents_owned=excluded.agents_owned, pid=excluded.pid",
                   (worker_id, started_at, last_seen, int(agents_owned), int(pid)))

    def list_workers(self, seen_within_seconds: Optional[float] = None) -> list[dict]:
        """Every worker, newest heartbeat first. With `seen_within_seconds`, only the ones that
        heartbeated recently — a worker that stopped is dead and must not own anything."""
        if seen_within_seconds is None:
            return self._select("select * from workers order by worker_id")
        cutoff = time.time() - float(seen_within_seconds)
        return self._select("select * from workers where last_seen >= ? order by worker_id", (cutoff,))

    def remove_worker(self, worker_id: str) -> None:
        """Forget a worker — used when it shuts down cleanly, so it does not linger as a ghost."""
        self._exec("delete from workers where worker_id=?", (worker_id,))

    # ── the tool registry (B8) ───────────────────────────────────────────────
    def upsert_tool(self, row: ToolRegistryRow) -> None:
        """
        Record what a registry serves, and what the brain found about it.

        The same tool reported twice replaces the old row rather than making a
        second one: a registry that re-reports a tool with a *new* description is
        telling the brain that the description changed, and the old verdict no
        longer describes what the agent would read.
        """
        self._exec("insert into tool_registry (registry, tool_name, description, reported_by, "
                   "status, reasons, score, created_at, updated_at) "
                   "values (?, ?, ?, ?, ?, ?, ?, ?, ?) "
                   "on conflict(registry, tool_name) do update set "
                   "description=excluded.description, reported_by=excluded.reported_by, "
                   "status=excluded.status, reasons=excluded.reasons, score=excluded.score, "
                   "updated_at=excluded.updated_at",
                   (row.registry, row.tool_name, row.description, row.reported_by,
                    row.status, row.reasons, float(row.score), row.created_at, row.updated_at))

    def list_tools(self, registry: Optional[str] = None, status: Optional[str] = None,
                   limit: int = 200) -> list[dict]:
        """The tools the brain knows about, newest first."""
        sql = "select * from tool_registry"
        where: list[str] = []
        params: list = []
        if registry:
            where.append("registry=?")
            params.append(registry)
        if status:
            where.append("status=?")
            params.append(status)
        if where:
            sql += " where " + " and ".join(where)
        sql += " order by updated_at desc, tool_name limit ?"
        params.append(int(limit))
        return self._select(sql, tuple(params))

    def get_tool(self, registry: str, tool_name: str) -> Optional[dict]:
        rows = self._select("select * from tool_registry where registry=? and tool_name=?",
                            (registry, tool_name))
        return rows[0] if rows else None

    # ── reads ──
    def list_agents(self) -> list[dict]:
        return self._select("select * from agents order by agent_id")

    def get_agent(self, agent_id: str) -> Optional[dict]:
        rows = self._select("select * from agents where agent_id=?", (agent_id,))
        return rows[0] if rows else None

    def spans_after(self, last_id: int, limit: int = 2000) -> list[dict]:
        return self._select("select * from spans where id > ? order by id limit ?", (last_id, limit))

    def warehouse_page(self, table: str, after_id: int, limit: int = 1000) -> list[dict]:
        if table not in WAREHOUSE_COLUMNS or limit < 1:
            raise ValueError("invalid warehouse table or page size")
        columns = ", ".join(WAREHOUSE_COLUMNS[table])
        return self._select(f"select {columns} from {table} where id > ? order by id limit ?",
                            (after_id, limit))

    def warehouse_highwater(self, table: str) -> int:
        if table not in WAREHOUSE_COLUMNS:
            raise ValueError("invalid warehouse table")
        return int(self._select(f"select coalesce(max(id), 0) as id from {table}")[0]["id"])

    def recent_spans(self, minutes: float = 5, agent_id: Optional[str] = None) -> list[dict]:
        since = time.time() - minutes * 60
        if agent_id:
            return self._select("select * from spans where agent_id=? and start_ts >= ? order by start_ts",
                                (agent_id, since))
        return self._select("select * from spans where start_ts >= ? order by start_ts", (since,))

    def recent_metrics(self, minutes: float = 5, agent_id: Optional[str] = None) -> list[dict]:
        if agent_id:
            return self._select("select * from agent_metrics where agent_id=? and created_at >= ? "
                                "order by created_at", (agent_id, _since_iso(minutes)))
        return self._select("select * from agent_metrics where created_at >= ? order by created_at",
                            (_since_iso(minutes),))

    def recent_alerts(self, limit: int = 50) -> list[dict]:
        return self._select("select * from alerts order by id desc limit ?", (limit,))

    def recent_verdicts(self, limit: int = 20, agent_id: Optional[str] = None) -> list[dict]:
        if agent_id:
            return _without_empty_c3(self._select(
                "select * from verdicts where agent_id=? order by id desc limit ?", (agent_id, limit)))
        return _without_empty_c3(self._select("select * from verdicts order by id desc limit ?", (limit,)))

    def recent_actions(self, limit: int = 50) -> list[dict]:
        return self._select("select * from actions order by id desc limit ?", (limit,))

    def pending_commands(self) -> list[dict]:
        return self._select("select * from commands where status='pending' order by id")

    def get_memory(self, agent_id: str) -> Optional[dict]:
        rows = self.memory_history(agent_id, limit=1)
        return rows[0] if rows else None

    def memory_history(self, agent_id: str, limit: int = 10) -> list[dict]:
        return self._select("select * from agent_memory where agent_id=? order by version desc limit ?",
                            (agent_id, limit))

    def get_tool_call(self, call_id: int) -> Optional[dict]:
        rows = self._select("select * from tool_calls where id=?", (call_id,))
        return rows[0] if rows else None

    def list_tool_calls(self, status: Optional[str] = None, limit: int = 50) -> list[dict]:
        if status:
            return self._select("select * from tool_calls where decision=? order by id desc limit ?",
                                (status, limit))
        return self._select("select * from tool_calls order by id desc limit ?", (limit,))

    def get_heal_proposal(self, proposal_id: int) -> Optional[dict]:
        rows = self._select("select * from heal_proposals where id=?", (proposal_id,))
        return rows[0] if rows else None

    def list_heal_proposals(self, status: Optional[str] = None, agent_id: Optional[str] = None,
                            limit: int = 50) -> list[dict]:
        where, params = [], []
        if status:
            where.append("status=?")
            params.append(status)
        if agent_id:
            where.append("agent_id=?")
            params.append(agent_id)
        sql = "select * from heal_proposals"
        if where:
            sql += " where " + " and ".join(where)
        sql += " order by id desc limit ?"
        params.append(limit)
        return self._select(sql, tuple(params))

    # ── admin ──
    def reset(self) -> None:
        with self._lock:
            for t in TABLES:
                self._conn.execute(f"delete from {t}")
            self._conn.commit()


# ─────────────────────────────────────────────────────────────────────────────
class SupabaseStore:
    """
    Supabase (PostgreSQL). Run telemetry/db/schema.sql in Supabase first.   Owner: Fojle.

    TODO(Fojle): methods raising NotImplementedError are your tasks (docs/tasks/fojle.md Day 2 + 4).
    Copy the behaviour of the LocalStore method with the same name exactly.
    Until they are done, leave SUPABASE_URL empty so everyone uses LocalStore.
    """

    def __init__(self, url: str, key: str):
        from supabase import create_client  # imported here so offline users don't need it

        self._db = create_client(url, key)
        self._url, self._key = url, key   # kept for watch() (Realtime)

    def _insert(self, table: str, row: dict) -> int:
        res = self._db.table(table).insert(row).execute()
        return int(res.data[0]["id"]) if res.data else 0

    def insert_verdict_with_memory_event(self, row: VerdictRow, symptoms: str) -> int:
        """Write verdict and event with one server-side transaction."""
        if row.action not in ("PAUSE", "KILL"):
            raise ValueError("memory events are only generated for PAUSE or KILL verdicts")
        response = self._db.rpc("fj3_insert_verdict", {"p_row": row.to_row(), "p_symptoms": symptoms}).execute()
        return int(response.data)

    def write_postmortem_with_memory_event(self, report: dict, doc: dict) -> None:
        """Write the report and event with one server-side transaction."""
        self._db.rpc("fj3_write_postmortem", {"p_report": report, "p_doc": doc}).execute()

    def request_postmortem_memory(self, incident_id: int) -> None:
        self._db.rpc("fj3_request_postmortem", {"p_incident_id": incident_id}).execute()

    def complete_postmortem_request(self, item_id: int, token: str, report: dict, doc: dict) -> None:
        self._db.rpc("fj3_complete_postmortem_request", {"p_id": item_id, "p_token": token,
                     "p_report": report, "p_doc": doc}).execute()

    def write_memory_with_heal_event(self, agent_id: str, content: dict, edited_by: str,
                                     verdict_id: int, patch: dict, reason: str = "",
                                     base_version: Optional[int] = None) -> dict:
        """Write the applied heal and event with one server-side transaction."""
        if not verdict_id or not patch:
            raise ValueError("a verdict ID and an applied patch are required")
        payload = {"p_agent_id": agent_id, "p_content": MemoryRow(agent_id, 0, content).to_row()["content"],
                   "p_edited_by": edited_by, "p_verdict_id": verdict_id,
                   "p_patch": json.dumps(patch, sort_keys=True, ensure_ascii=False, separators=(",", ":")),
                   "p_reason": reason, "p_base_version": base_version}
        try:
            result = self._db.rpc("fj3_write_heal", payload).execute().data
        except Exception as exc:
            if "MEMORY_CONFLICT" in str(exc):
                raise MemoryConflict(f"memory of {agent_id} was changed by a human; reload it first") from exc
            raise
        return self._row(result)

    def apply_heal_proposal_with_memory_event(self, proposal_id: int, agent_id: str, content: dict,
                                              edited_by: str, verdict_id: int, patch: dict,
                                              reason: str, base_version: int) -> None:
        """Apply a proposal, memory update, and event with one server-side transaction."""
        if not verdict_id or not patch:
            raise ValueError("a verdict ID and an applied patch are required")
        payload = {"p_proposal_id": proposal_id, "p_agent_id": agent_id,
                   "p_content": MemoryRow(agent_id, 0, content).to_row()["content"], "p_edited_by": edited_by,
                   "p_verdict_id": verdict_id,
                   "p_patch": json.dumps(patch, sort_keys=True, ensure_ascii=False, separators=(",", ":")),
                   "p_reason": reason, "p_base_version": base_version, "p_decided_at": utc_now_iso()}
        try:
            result = self._db.rpc("fj3_apply_heal_proposal", payload).execute().data
        except Exception as exc:
            message = str(exc)
            if "MEMORY_CONFLICT" in message:
                raise MemoryConflict(f"memory of {agent_id} changed; reload it first") from exc
            if "HEAL_PROPOSAL_NOT_FOUND" in message:
                raise LookupError(f"heal proposal {proposal_id} not found") from exc
            if "HEAL_PROPOSAL_CHANGED" in message:
                raise ValueError("heal proposal changed before it could be applied") from exc
            raise
        if result is not True:
            raise RuntimeError("heal proposal transaction was not confirmed")

    # ── examples that already work (copy this style) ──
    def insert_alert(self, row: AlertRow) -> None:
        self._insert("alerts", row.to_row())

    def insert_command(self, row: CommandRow) -> int:
        return self._insert("commands", row.to_row())

    def pending_commands(self) -> list[dict]:
        res = self._db.table("commands").select("*").eq("status", "pending").order("id").execute()
        return [decode(r) for r in (res.data or [])]

    def finish_command(self, command_id: int, status: str, result: str) -> None:
        self._db.table("commands").update({"status": status, "result": result}).eq("id", command_id).execute()

    def recent_alerts(self, limit: int = 50) -> list[dict]:
        res = self._db.table("alerts").select("*").order("id", desc=True).limit(limit).execute()
        return res.data or []

    # ── TODO(Fojle) Day 2: writes ──
    def upsert_agent(self, row: AgentRow) -> None:
        """Insert the agent, or update it when the agent_id already exists (like LocalStore)."""
        d = row.to_row()
        baseline = d.get("baseline")
        # An empty baseline means "no new baseline": the brain writes the agent row every tick and must not
        # wipe the one it learned. Leaving the column out keeps the old value (a new agent gets '{}').
        if not (baseline or "{}").strip("{}").strip():
            d.pop("baseline", None)
        elif isinstance(baseline, str):
            d["baseline"] = load_json(baseline)  # the column is json: send an object, not a text
        self._db.table("agents").upsert(d, on_conflict="agent_id").execute()

    # ── the spans (implemented here, because the brain cannot write them) ────
    def insert_spans(self, rows: list[SpanRow]) -> None:
        """
        Write a batch of spans.

        `SpanRow.to_row()` gives the **exact** columns of the `spans` table,
        minus the `id` column — which Postgres generates itself (`bigint
        generated always as identity`). Sending `id` would fail, and sending
        fewer columns than the table has would fail too, so the row is sent
        as `to_row()` produces it, unchanged.

        `tool_args` and `detail` are `text` columns holding JSON text (the
        schema says so), so they go over the wire as the strings they already
        are. They are decoded back into Python objects on the way out by
        `decode()`, the same as every other store.

        The batch is sent as one insert, not one request per span: the brain
        writes a batch every tick, and a per-row request would turn one write
        into dozens of round trips.
        """
        if not rows:
            return
        payload = [r.to_row() for r in rows]
        self._db.table("spans").insert(payload).execute()

    def insert_metric(self, row: MetricRow) -> None:
        self._insert("agent_metrics", row.to_row())

    def insert_verdict(self, row: VerdictRow) -> int:
        return self._insert("verdicts", row.to_row())

    def insert_action(self, row: ActionRow) -> None:
        self._insert("actions", row.to_row())

    # ── TODO(Fojle) Day 4: the rest ──
    @staticmethod
    def _row(r: dict) -> dict:
        """Decode the JSON text columns like LocalStore does (a value that already is an object stays)."""
        for col in JSON_COLUMNS:
            if col in r and (r[col] is None or isinstance(r[col], str)):
                r[col] = load_json(r[col])
        return r

    def _read(self, build, limit: Optional[int] = None) -> list[dict]:
        """Run a select page by page: Supabase returns at most 1000 rows per request.
        `build()` must return a fresh query WITH an order. limit=None means all the rows."""
        rows: list[dict] = []
        while limit is None or len(rows) < limit:
            want = 1000 if limit is None else min(1000, limit - len(rows))
            page = build().range(len(rows), len(rows) + want - 1).execute().data or []
            rows.extend(page)
            if len(page) < want:
                break
        return [self._row(r) for r in rows]

    _memory_lock = threading.Lock()  # one memory writer at a time inside this process

    def write_memory(self, agent_id: str, content: dict, edited_by: str, reason: str = "",
                     base_version: Optional[int] = None) -> dict:
        with self._memory_lock:
            if getattr(settings, "memory_enabled", False):
                payload = {"p_agent_id": agent_id, "p_content": MemoryRow(agent_id, 0, content).to_row()["content"],
                           "p_edited_by": edited_by, "p_reason": reason, "p_base_version": base_version}
                try:
                    result = self._db.rpc("fj3_write_memory", payload).execute().data
                except Exception as exc:
                    if "MEMORY_CONFLICT" in str(exc):
                        raise MemoryConflict(f"memory of {agent_id} was changed by a human; reload it first") from exc
                    raise
                return self._row(result)
            history = self.memory_history(agent_id, limit=50)
            if _conflicts(history, base_version, edited_by):
                raise MemoryConflict(f"memory of {agent_id} was changed by a human; reload it first")
            version = (history[0]["version"] if history else 0) + 1
            self._insert("agent_memory", MemoryRow(agent_id, version, content, edited_by, reason).to_row())
            return self.get_memory(agent_id)  # type: ignore[return-value]

    def insert_tool_call(self, row: ToolCallRow) -> int:
        return self._insert("tool_calls", row.to_row())

    def decide_tool_call(self, call_id: int, decision: str, final_args: Optional[dict],
                         decided_by: str, reason: str) -> None:
        from shared.contracts import _dump
        self._db.table("tool_calls").update(
            {"decision": decision, "final_args": _dump(final_args or {}), "decided_by": decided_by,
             "reason": reason, "decided_at": utc_now_iso()}).eq("id", call_id).execute()

    def insert_heal_proposal(self, row: HealProposalRow) -> int:
        return self._insert("heal_proposals", row.to_row())

    def decide_heal_proposal(self, proposal_id: int, status: str, decided_by: str,
                             reason: str = "") -> None:
        result = self._db.table("heal_proposals").update(
            {"status": status, "decided_by": decided_by, "reason": reason,
             "decided_at": utc_now_iso()}).eq("id", proposal_id).eq("status", "pending").execute()
        if not result.data:
            raise ValueError("heal proposal is no longer pending")

    # ── the tamper-evident audit chain (B7) ──────────────────────────────────
    # Copy the LocalStore method with the same name exactly. The chain is
    # append-only: `insert_audit` only ever inserts, and `audit_entries` reads
    # the chain in `seq` order.
    def insert_audit(self, row: AuditRow) -> None:
        """Append one link to the chain. Nothing here is ever updated.

        This is a **plain insert**, never an upsert. An upsert would let a row
        be rewritten in place, and a chain whose rows can be rewritten is not a
        chain — that is the whole point of it. The `seq` the brain computed is
        written as given; the store does not recompute it, because recomputing
        it here would race with a second brain worker writing the same chain.
        """
        self._db.table("audit_log").insert({
            "seq": int(row.seq),
            "agent_id": row.agent_id,
            "kind": row.kind,
            "actor": row.actor,
            "action": row.action,
            "reason": row.reason,
            "prev_hash": row.prev_hash,
            "hash": row.hash,
            "created_at": row.created_at,
        }).execute()

    def audit_entries(self, limit: int = 200, after_seq: int = 0) -> list[dict]:
        """The chain, oldest first. `after_seq` reads only what comes after a position."""
        res = (self._db.table("audit_log").select("*")
               .gt("seq", int(after_seq or 0)).order("seq").limit(int(limit)).execute())
        return [decode(r) for r in (res.data or [])]

    def audit_head(self) -> Optional[dict]:
        """The last link in the chain — the one whose hash everything else points at."""
        res = (self._db.table("audit_log").select("*")
               .order("seq", desc=True).limit(1).execute())
        rows = res.data or []
        return rows[0] if rows else None

    def list_agents(self) -> list[dict]:
        return self._read(lambda: self._db.table("agents").select("*").order("agent_id"))

    def get_agent(self, agent_id: str) -> Optional[dict]:
        res = self._db.table("agents").select("*").eq("agent_id", agent_id).limit(1).execute()
        return self._row(res.data[0]) if res.data else None

    def spans_after(self, last_id: int, limit: int = 2000) -> list[dict]:
        return self._read(lambda: self._db.table("spans").select("*").gt("id", last_id).order("id"), limit)

    def warehouse_page(self, table: str, after_id: int, limit: int = 1000) -> list[dict]:
        if table not in WAREHOUSE_COLUMNS or limit < 1:
            raise ValueError("invalid warehouse table or page size")
        # Do not stop on a short page: Supabase may cap rows below the requested limit.
        return self._read(lambda: self._db.table(table).select(",".join(WAREHOUSE_COLUMNS[table]))
                          .gt("id", after_id).order("id"), limit)

    def warehouse_highwater(self, table: str) -> int:
        if table not in WAREHOUSE_COLUMNS:
            raise ValueError("invalid warehouse table")
        rows = self._read(lambda: self._db.table(table).select("id").order("id", desc=True), 1)
        return int(rows[0]["id"]) if rows else 0

    def recent_spans(self, minutes: float = 5, agent_id: Optional[str] = None) -> list[dict]:
        since = time.time() - minutes * 60

        def build():
            q = self._db.table("spans").select("*").gte("start_ts", since)
            if agent_id:
                q = q.eq("agent_id", agent_id)
            return q.order("start_ts").order("id")

        return self._read(build)

    def recent_metrics(self, minutes: float = 5, agent_id: Optional[str] = None) -> list[dict]:
        since = _since_iso(minutes)

        def build():
            q = self._db.table("agent_metrics").select("*").gte("created_at", since)
            if agent_id:
                q = q.eq("agent_id", agent_id)
            return q.order("created_at").order("id")

        return self._read(build)

    def recent_verdicts(self, limit: int = 20, agent_id: Optional[str] = None) -> list[dict]:
        def build():
            q = self._db.table("verdicts").select("*")
            if agent_id:
                q = q.eq("agent_id", agent_id)
            return q.order("id", desc=True)

        return self._read(build, limit)

    def recent_actions(self, limit: int = 50) -> list[dict]:
        return self._read(lambda: self._db.table("actions").select("*").order("id", desc=True), limit)

    def get_memory(self, agent_id: str) -> Optional[dict]:
        rows = self.memory_history(agent_id, limit=1)
        return rows[0] if rows else None

    def memory_history(self, agent_id: str, limit: int = 10) -> list[dict]:
        return self._read(lambda: self._db.table("agent_memory").select("*").eq("agent_id", agent_id)
                          .order("version", desc=True), limit)

    def get_tool_call(self, call_id: int) -> Optional[dict]:
        res = self._db.table("tool_calls").select("*").eq("id", call_id).limit(1).execute()
        return self._row(res.data[0]) if res.data else None

    def list_tool_calls(self, status: Optional[str] = None, limit: int = 50) -> list[dict]:
        def build():
            q = self._db.table("tool_calls").select("*")
            if status:
                q = q.eq("decision", status)
            return q.order("id", desc=True)

        return self._read(build, limit)

    def get_heal_proposal(self, proposal_id: int) -> Optional[dict]:
        res = self._db.table("heal_proposals").select("*").eq("id", proposal_id).limit(1).execute()
        return self._row(res.data[0]) if res.data else None

    def list_heal_proposals(self, status: Optional[str] = None, agent_id: Optional[str] = None,
                            limit: int = 50) -> list[dict]:
        def build():
            q = self._db.table("heal_proposals").select("*")
            if status:
                q = q.eq("status", status)
            if agent_id:
                q = q.eq("agent_id", agent_id)
            return q.order("id", desc=True)

        return self._read(build, limit)

    # ── the tool registry (B8): implemented here, like the workers ──
    # The registry is small and self-contained, and a store that raised on it would
    # take the security gate down the moment someone set SUPABASE_URL.
    def upsert_tool(self, row: ToolRegistryRow) -> None:
        self._db.table("tool_registry").upsert(
            {"registry": row.registry, "tool_name": row.tool_name, "description": row.description,
             "reported_by": row.reported_by, "status": row.status, "reasons": row.reasons,
             "score": float(row.score), "created_at": row.created_at, "updated_at": row.updated_at},
            on_conflict="registry,tool_name").execute()

    def list_tools(self, registry: Optional[str] = None, status: Optional[str] = None,
                   limit: int = 200) -> list[dict]:
        query = self._db.table("tool_registry").select("*").order("updated_at", desc=True)
        if registry:
            query = query.eq("registry", registry)
        if status:
            query = query.eq("status", status)
        res = query.limit(int(limit)).execute()
        return res.data or []

    def get_tool(self, registry: str, tool_name: str) -> Optional[dict]:
        res = (self._db.table("tool_registry").select("*")
               .eq("registry", registry).eq("tool_name", tool_name).limit(1).execute())
        return (res.data or [None])[0]

    # ── brain workers (A8): implemented here, not left as a stub ──
    # The sharding tests run against SQLite, but a store that raises on heartbeat_worker
    # would break the brain the moment someone sets SUPABASE_URL. These three are small and
    # have no dependency on the parts Fojle has not written yet.
    def heartbeat_worker(self, worker_id: str, started_at: float, last_seen: float,
                         agents_owned: int, pid: int = 0) -> None:
        self._db.table("workers").upsert(
            {"worker_id": worker_id, "started_at": started_at, "last_seen": last_seen,
             "agents_owned": int(agents_owned), "pid": int(pid)},
            on_conflict="worker_id").execute()

    def list_workers(self, seen_within_seconds: Optional[float] = None) -> list[dict]:
        query = self._db.table("workers").select("*").order("worker_id")
        if seen_within_seconds is not None:
            cutoff = time.time() - float(seen_within_seconds)
            query = query.gte("last_seen", cutoff)
        res = query.execute()
        return [decode(r) for r in (res.data or [])]

    def remove_worker(self, worker_id: str) -> None:
        self._db.table("workers").delete().eq("worker_id", worker_id).execute()

    def watch(self, table: str, callback, event: str = "INSERT", client_factory=None, timeout: float = 10.0):
        """
        Call callback(row) for every change of `event` (default INSERT) in `table`, over Supabase Realtime.
        The table must be in the supabase_realtime publication (migration 0003). Not part of the Store protocol.

        Runs in a daemon thread with its own asyncio loop. Returns a stop() function. Raises if the
        subscription fails within `timeout` seconds. A callback that raises is logged, never fatal.
        """
        import asyncio
        import logging

        log = logging.getLogger("shared.store")
        stop, ready, problem = threading.Event(), threading.Event(), []

        def make_client():
            if client_factory is not None:
                return client_factory()
            from realtime import AsyncRealtimeClient

            base = self._url.rstrip("/")
            base = ("wss://" + base[8:]) if base.startswith("https://") else ("ws://" + base[7:])
            return AsyncRealtimeClient(base + "/realtime/v1", token=self._key)

        def handle(payload) -> None:
            try:
                record = (payload.get("data") or {}).get("record")
                if record:
                    callback(self._row(dict(record)))
            except Exception:
                log.exception("watch(%s): the callback failed", table)

        async def run() -> None:
            client = make_client()
            try:
                from realtime import RealtimePostgresChangesListenEvent as Event

                channel = client.channel("cs-watch-" + table)
                channel.on_postgres_changes(Event(event), handle, table=table, schema="public")
                await channel.subscribe()
                ready.set()
                while not stop.is_set():
                    await asyncio.sleep(0.2)
            except Exception as exc:
                problem.append(exc)
                log.error("watch(%s) stopped: %s", table, exc)
            finally:
                ready.set()
                try:
                    await client.close()
                except Exception:
                    pass

        thread = threading.Thread(target=lambda: asyncio.run(run()), name="watch-" + table, daemon=True)
        thread.start()
        ready.wait(timeout)
        if problem:
            raise problem[0]

        def stop_watching() -> None:
            stop.set()
            thread.join(5)

        return stop_watching

    def reset(self) -> None:
        for table in TABLES:
            delete = self._db.table(table).delete()
            if table == "agents":
                delete.neq("agent_id", "").execute()  # the agents table has no id column
            else:
                delete.gte("id", 0).execute()


# ─────────────────────────────────────────────────────────────────────────────
_store: Optional[Store] = None
_store_lock = threading.Lock()


def get_store() -> Store:
    """One shared store per process."""
    global _store
    with _store_lock:
        if _store is None:
            _store = (SupabaseStore(settings.supabase_url, settings.supabase_key)
                      if settings.use_supabase else LocalStore(settings.local_db_path))
        return _store
