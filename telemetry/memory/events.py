"""Durable local outbox for asynchronous memory indexing."""
from dataclasses import asdict, replace
import json
import logging
from pathlib import Path
import sqlite3
import threading
import time
from uuid import uuid4

from . import MemoryDoc

log = logging.getLogger(__name__)
_lock = threading.Lock()
_worker = None
MAX_ATTEMPTS = 8  # Keep in sync with fj3_claim_memory_event and fj3_finish_memory_event.


class _MissingVerdict(Exception):
    pass


class Worker:
    """Persist events until indexed; one SQLite file may be shared by local processes."""

    def __init__(self, path: str):
        self.path = str(path)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("""CREATE TABLE IF NOT EXISTS memory_event_outbox (
                id INTEGER PRIMARY KEY AUTOINCREMENT, doc_id TEXT NOT NULL,
                payload TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
                next_attempt REAL NOT NULL DEFAULT 0, lease_until REAL NOT NULL DEFAULT 0,
                lease_token TEXT)""")
            db.execute("CREATE INDEX IF NOT EXISTS memory_event_outbox_doc_id ON memory_event_outbox(doc_id, id)")
            db.execute("CREATE INDEX IF NOT EXISTS memory_event_outbox_ready ON memory_event_outbox(next_attempt, lease_until, id)")
            db.execute("""CREATE TABLE IF NOT EXISTS memory_event_dead_letters (
                id INTEGER PRIMARY KEY, doc_id TEXT NOT NULL, payload TEXT NOT NULL,
                attempts INTEGER NOT NULL, failed_at REAL NOT NULL)""")
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._thread = threading.Thread(target=self._run, name="memory-indexer", daemon=True)
        self._thread.start()

    def _connect(self):
        db = sqlite3.connect(self.path, timeout=1)
        db.execute("PRAGMA synchronous=NORMAL")
        return db

    def submit(self, doc_id: str, payload: dict) -> None:
        # The commit happens before returning, so accepted events survive a restart.
        with self._connect() as db:
            db.execute("INSERT INTO memory_event_outbox (doc_id, payload) VALUES (?, ?)",
                       (doc_id, json.dumps(payload, ensure_ascii=False)))
        self._wake.set()

    def _claim(self):
        now = time.time()
        token = uuid4().hex
        with self._connect() as db:
            if not db.execute("SELECT 1 FROM memory_event_outbox WHERE next_attempt <= ? AND lease_until <= ? LIMIT 1",
                              (now, now)).fetchone():
                return None
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("""SELECT e.id, e.payload, e.attempts, e.lease_token FROM memory_event_outbox e
                WHERE e.next_attempt <= ? AND e.lease_until <= ?
                AND NOT EXISTS (SELECT 1 FROM memory_event_outbox active
                    WHERE active.doc_id=e.doc_id AND active.id != e.id AND active.lease_until > ?)
                AND NOT EXISTS (SELECT 1 FROM memory_event_outbox earlier
                    WHERE earlier.doc_id=e.doc_id AND earlier.id < e.id
                    AND NOT CASE WHEN json_valid(e.payload) AND json_valid(earlier.payload)
                        THEN coalesce(json_extract(e.payload, '$.event')='verdict'
                            AND json_extract(earlier.payload, '$.event')='heal.applied', 0)
                        ELSE 0 END)
                ORDER BY e.id LIMIT 1""", (now, now, now)).fetchone()
            if not row:
                return None
            item_id, payload, attempts, previous_token = row
            attempts += int(previous_token is not None)  # An expired claim used one attempt.
            if attempts >= MAX_ATTEMPTS:
                self._dead_letter(db, item_id, attempts, now)
                return None
            db.execute("UPDATE memory_event_outbox SET lease_until=?, lease_token=?, attempts=? WHERE id=?",
                       (now + 300, token, attempts, item_id))
        return item_id, payload, attempts, token

    @staticmethod
    def _dead_letter(db, item_id: int, attempts: int, now: float) -> None:
        # Caller holds the SQLite write transaction and has checked the lease.
        db.execute("""INSERT INTO memory_event_dead_letters (id, doc_id, payload, attempts, failed_at)
                      SELECT id, doc_id, payload, ?, ? FROM memory_event_outbox WHERE id=?""",
                   (attempts, now, item_id))
        db.execute("DELETE FROM memory_event_outbox WHERE id=?", (item_id,))

    def _finish(self, item_id: int, token: str, attempts: int, error: bool) -> None:
        with self._connect() as db:
            if error:
                delay = min(30.0, 0.25 * (2 ** min(attempts, 7)))
                updated = db.execute("""UPDATE memory_event_outbox SET attempts=attempts+1,
                    next_attempt=?, lease_until=0, lease_token=NULL
                    WHERE id=? AND lease_token=? AND lease_until>?""",
                           (time.time() + delay, item_id, token, time.time()))
                if updated.rowcount and attempts + 1 >= MAX_ATTEMPTS:
                    self._dead_letter(db, item_id, attempts + 1, time.time())
            else:
                db.execute("DELETE FROM memory_event_outbox WHERE id=? AND lease_token=? AND lease_until>?",
                           (item_id, token, time.time()))

    def _run(self):
        while not self._stop.is_set():
            try:
                claimed = self._claim()
                if not claimed:
                    self._wake.wait(0.2)
                    self._wake.clear()
                    continue
                item_id, payload, attempts, token = claimed
                try:
                    acknowledged = self._process(item_id, token, json.loads(payload))
                except Exception:
                    log.warning("Memory event %s failed on attempt %s", item_id, attempts + 1)
                    self._finish(item_id, token, attempts, True)
                else:
                    if not acknowledged:
                        self._finish(item_id, token, attempts, False)
            except Exception:
                log.exception("Memory outbox worker failed; will retry")
                self._stop.wait(0.5)

    def _process(self, item_id: int, token: str, payload: dict) -> bool:
        from telemetry import memory
        from telemetry.memory import SqliteMemoryStore

        adapter = memory.get_store()
        if not isinstance(adapter, SqliteMemoryStore):
            raise RuntimeError("SQLite outbox worker requires a SQLite memory store")
        with adapter.lock:
            db_path = adapter.db.execute("PRAGMA database_list").fetchone()[2]
        if not db_path or Path(db_path).resolve() != Path(self.path).resolve():
            raise RuntimeError("SQLite outbox and memory store must share one persistent database")
        if payload["event"] == "postmortem.requested":
            from shared.store import LocalStore
            source = LocalStore(self.path)
            try:
                _resume_postmortem(source, payload, item_id, token)
            finally:
                source._conn.close()
            return True
        doc = _event_doc(payload, adapter)
        if doc is None:
            return False
        if payload["event"] == "postmortem":
            committed = adapter.commit_event_chunks(doc, item_id, token)
        else:
            committed = adapter.commit_event_document(doc, item_id, token)
        if not committed:
            raise RuntimeError("Memory event lease expired before indexing")
        return True

    def flush(self, timeout: float) -> bool:
        """Wait for all events already submitted, including deferred retries."""
        with self._connect() as db:
            high = db.execute("""SELECT max(coalesce((SELECT max(id) FROM memory_event_outbox),0),
                                            coalesce((SELECT max(id) FROM memory_event_dead_letters),0))""").fetchone()[0]
        deadline = time.monotonic() + timeout
        while True:
            with self._connect() as db:
                pending = db.execute("SELECT 1 FROM memory_event_outbox WHERE id <= ? LIMIT 1", (high,)).fetchone()
                if not pending:
                    return not db.execute("SELECT 1 FROM memory_event_dead_letters WHERE id<=? LIMIT 1",
                                          (high,)).fetchone()
            if time.monotonic() >= deadline:
                return False
            time.sleep(0.02)

    def close(self, timeout: float = 5) -> bool:
        self._stop.set()
        self._wake.set()
        self._thread.join(timeout)
        return not self._thread.is_alive()


class SupabaseWorker(Worker):
    """Poll the shared server-side outbox rather than a local file."""

    def __init__(self, client, doc_ids: set[str] | None = None):
        self.client = client
        self.doc_ids = None if doc_ids is None else frozenset(doc_ids)
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._thread = threading.Thread(target=self._run, name="memory-indexer", daemon=True)
        self._thread.start()

    def submit(self, doc_id: str, payload: dict) -> None:
        self.client.table("memory_event_outbox").insert({"doc_id": doc_id, "payload": payload}).execute()
        self._wake.set()

    def _claim(self):
        token = uuid4().hex
        params = {"p_token": token}
        if getattr(self, "doc_ids", None) is not None:
            params["p_doc_ids"] = sorted(self.doc_ids)
        row = self.client.rpc("fj3_claim_memory_event", params).execute().data
        if not row:
            return None
        return row["id"], json.dumps(row["payload"], ensure_ascii=False), row["attempts"], token

    def _finish(self, item_id: int, token: str, attempts: int, error: bool) -> None:
        result = self.client.rpc("fj3_finish_memory_event", {
            "p_id": item_id, "p_token": token, "p_retry": error}).execute().data
        if not result:
            log.warning("Memory event lease expired before acknowledgement")

    def _process(self, item_id: int, token: str, payload: dict) -> bool:
        from telemetry import memory
        from .chunking import chunk_doc

        adapter = memory.get_store()
        if payload["event"] == "postmortem.requested":
            from shared.store import SupabaseStore
            source = SupabaseStore.__new__(SupabaseStore)
            source._db = adapter.client
            _resume_postmortem(source, payload, item_id, token)
            return True
        doc = _event_doc(payload, adapter)
        if doc is None:
            return False

        def row_for(document):
            vector = adapter.embedder.vector(document.text)
            return {**asdict(document), "embed_provider": adapter.embedder.provider,
                    "embed_model": adapter.embedder.model, "dim": len(vector), "embedding": vector.tolist()}

        if payload["event"] == "postmortem":
            name, params = "fj3_commit_memory_chunks", {"p_rows": [row_for(chunk) for chunk in chunk_doc(doc)]}
        else:
            name, params = "fj3_commit_memory_document", {"p_row": row_for(doc)}
        params.update({"p_id": item_id, "p_token": token})
        if not self.client.rpc(name, params).execute().data:
            raise RuntimeError("Memory event lease expired before indexing")
        return True

    def flush(self, timeout: float) -> bool:
        if self.doc_ids is not None and not self.doc_ids:
            return True

        def query(table="memory_event_outbox"):
            result = self.client.table(table).select("id")
            if self.doc_ids is not None:
                result = result.in_("doc_id", sorted(self.doc_ids))
            return result

        rows = query().order("id", desc=True).limit(1).execute().data
        failed = query("memory_event_dead_letters").order("id", desc=True).limit(1).execute().data
        if not rows:
            return not failed
        high = max(rows[0]["id"], failed[0]["id"] if failed else 0)
        deadline = time.monotonic() + timeout
        while True:
            pending = query().lte("id", high).limit(1).execute().data
            if not pending:
                return not query("memory_event_dead_letters").lte("id", high).limit(1).execute().data
            if time.monotonic() >= deadline:
                return False
            time.sleep(0.05)


def _resume_postmortem(source, payload: dict, item_id: int, token: str) -> None:
    """Rebuild an interrupted request and atomically persist its report and event."""
    from brain import memory_hooks, postmortem
    from telemetry import memory
    if not getattr(memory.settings, "memory_enabled", False):
        raise RuntimeError("Memory indexing is disabled")
    report = postmortem.build_postmortem(source, int(payload["incident_id"]), _index_memory=False)
    if report is None:
        raise RuntimeError("Postmortem source incident is unavailable")
    source.complete_postmortem_request(item_id, token, report, asdict(memory_hooks.postmortem_doc(report)))


def _event_doc(payload: dict, adapter) -> MemoryDoc | None:
    from telemetry import memory
    if not getattr(memory.settings, "memory_enabled", False):
        raise RuntimeError("Memory indexing is disabled")
    if payload["event"] == "heal.applied":
        doc = adapter.get_doc(payload["doc_id"])
        if doc is None:
            raise _MissingVerdict()
        fix = payload["fix"]
        old = "\nApplied fix: " + doc.fix if doc.outcome == "healed" and doc.fix else ""
        text = doc.text[:-len(old)] if old and doc.text.endswith(old) else doc.text
        return replace(doc, text=text + "\nApplied fix: " + fix, fix=fix, outcome="healed")
    doc = MemoryDoc(**payload["doc"])
    if payload["event"] == "verdict":
        previous = adapter.get_doc(doc.doc_id)
        if previous is not None and previous.outcome == "healed":
            return None
    return doc


def start() -> Worker:
    """Start recovery using the source database for SQLite deployments."""
    from . import settings
    global _worker
    with _lock:
        if _worker is None or not _worker._thread.is_alive():
            if getattr(settings, "use_supabase", False):
                from shared.store import get_store
                _worker = SupabaseWorker(get_store()._db)
            else:
                _worker = Worker(getattr(settings, "local_db_path", "data/cloudsentinel.db"))
        return _worker


def on_event(event: dict) -> bool:
    """Durably accept a completed event; false means it was not accepted."""
    from . import settings
    if not getattr(settings, "memory_enabled", False):
        return False
    try:
        kind = event.get("event")
        if kind == "heal.applied":
            doc_id, fix = event.get("doc_id"), event.get("fix")
            if not isinstance(doc_id, str) or not doc_id.startswith("verdict:") or not isinstance(fix, str) or not fix:
                return False
            payload = {"event": kind, "doc_id": doc_id, "fix": fix}
        else:
            doc = event.get("doc")
            if not isinstance(doc, MemoryDoc) or not doc.doc_id or not doc.text:
                return False
            if kind == "verdict":
                if (doc.kind != "verdict" or not doc.doc_id.startswith("verdict:")
                        or event.get("action") not in {"PAUSE", "KILL"} or doc.fix or doc.outcome):
                    return False
            elif kind == "postmortem":
                if doc.kind != "postmortem" or not doc.doc_id.startswith("postmortem:"):
                    return False
            else:
                return False
            doc_id, payload = doc.doc_id, {"event": kind, "doc": asdict(doc)}
        start().submit(doc_id, payload)
        return True
    except Exception:
        log.exception("Memory event was not accepted by the local outbox")
        return False


def flush(timeout: float = 5.0) -> bool:
    with _lock:
        worker = _worker
    return True if worker is None else worker.flush(timeout)
