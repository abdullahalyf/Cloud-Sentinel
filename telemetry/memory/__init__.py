"""C1 incident memory. Connections and credentials belong to the shared store."""
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from functools import lru_cache
import re
import time

import numpy as np
from shared import store as shared_store
from shared.config import settings
from .embed import Embedder, MemoryUnavailable, tokens
from .ranking import CANDIDATES, keyword_terms, rank_scores


@dataclass
class MemoryDoc:
    """An incident, verdict, post-mortem or imported memory document."""
    doc_id: str
    kind: str
    agent_id: str | None
    pattern: str | None
    text: str
    fix: str | None
    outcome: str | None
    created_at: str


@dataclass
class MemoryMatch:
    """A retrieved document with fused, vector and keyword scores."""
    doc: MemoryDoc
    score: float
    vector_score: float
    keyword_score: float


def _match(row: dict, vector: float, keyword: float, score: float) -> MemoryMatch:
    doc = MemoryDoc(**{name: row[name] for name in MemoryDoc.__dataclass_fields__})
    return MemoryMatch(doc, score, vector, keyword)


_TIMESTAMP = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}[T ][0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-9]{2})?$")


def _timestamp_us(value: str | None) -> int | None:
    """Parse supported ISO timestamps; naive times are UTC, invalid times sort last."""
    if not isinstance(value, str) or not _TIMESTAMP.fullmatch(value):
        return None
    if value[-6:-5] in ("+", "-") and (int(value[-5:-3]) > 15 or int(value[-2:]) > 59):
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        delta = dt.astimezone(timezone.utc) - datetime(1970, 1, 1, tzinfo=timezone.utc)
        return (delta.days * 86400 + delta.seconds) * 1_000_000 + delta.microseconds
    except (ValueError, OverflowError):
        return None


class SqliteMemoryStore:
    """Persist memory through the application's SQLite connection."""
    def __init__(self, store: shared_store.LocalStore, embedder: Embedder):
        self.embedder = embedder
        self.db, self.lock = store._conn, store._lock
        with self.lock, self.db:
            self.db.create_function("memory_timestamp_us", 1, _timestamp_us, deterministic=True)
            self.db.execute("""CREATE TABLE IF NOT EXISTS memory_docs (
                doc_id TEXT PRIMARY KEY, kind TEXT, agent_id TEXT, pattern TEXT, text TEXT,
                fix TEXT, outcome TEXT, created_at TEXT, embed_provider TEXT,
                embed_model TEXT, dim INTEGER, embedding BLOB)""")
            self.db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS memory_fts USING fts5(doc_id UNINDEXED, text)")

    def index_doc(self, doc: MemoryDoc) -> None:
        """Atomically replace a document, its embedding and keyword entry."""
        vec = self.embedder.vector(doc.text)
        with self.lock, self.db:
            row = {**asdict(doc), "embed_provider": self.embedder.provider,
                   "embed_model": self.embedder.model, "dim": len(vec), "embedding": vec.tobytes()}
            columns = ", ".join(row)
            placeholders = ", ".join("?" for _ in row)
            self.db.execute(f"INSERT OR REPLACE INTO memory_docs ({columns}) VALUES ({placeholders})",
                            tuple(row.values()))
            self.db.execute("DELETE FROM memory_fts WHERE doc_id=?", (doc.doc_id,))
            self.db.execute("INSERT INTO memory_fts(doc_id,text) VALUES (?,?)", (doc.doc_id, doc.text))

    def get_doc(self, doc_id: str) -> MemoryDoc | None:
        """Read an existing document before updating a completed heal."""
        with self.lock:
            row = self.db.execute("SELECT * FROM memory_docs WHERE doc_id=?", (doc_id,)).fetchone()
        return None if row is None else MemoryDoc(**{name: row[name] for name in MemoryDoc.__dataclass_fields__})

    def list_recent(self, limit: int = 20) -> list[MemoryDoc]:
        """Read the newest documents, with a stable tie-breaker."""
        if limit <= 0:
            return []
        with self.lock:
            rows = self.db.execute(
                "SELECT doc_id, kind, agent_id, pattern, text, fix, outcome, created_at "
                "FROM memory_docs ORDER BY memory_timestamp_us(created_at) DESC, doc_id ASC LIMIT ?", (limit,)).fetchall()
        return [MemoryDoc(**dict(row)) for row in rows]

    def commit_event_document(self, doc: MemoryDoc, item_id: int, token: str) -> bool:
        """Fence the document write and event acknowledgement in one transaction."""
        vector = self.embedder.vector(doc.text)
        row = {**asdict(doc), "embed_provider": self.embedder.provider, "embed_model": self.embedder.model,
               "dim": len(vector), "embedding": vector.tobytes()}
        with self.lock, self.db:
            self.db.execute("BEGIN IMMEDIATE")
            claim = self.db.execute("SELECT doc_id FROM memory_event_outbox WHERE id=? AND lease_token=? AND lease_until>?",
                                    (item_id, token, time.time())).fetchone()
            if claim is None:
                return False
            if claim[0] != doc.doc_id:
                raise ValueError("document does not match event")
            previous = self.db.execute("SELECT outcome FROM memory_docs WHERE doc_id=?", (doc.doc_id,)).fetchone()
            if not (previous and previous[0] == "healed" and doc.kind == "verdict" and doc.outcome is None):
                columns = ", ".join(row)
                placeholders = ", ".join("?" for _ in row)
                self.db.execute(f"INSERT OR REPLACE INTO memory_docs ({columns}) VALUES ({placeholders})",
                                tuple(row.values()))
                self.db.execute("DELETE FROM memory_fts WHERE doc_id=?", (doc.doc_id,))
                self.db.execute("INSERT INTO memory_fts(doc_id,text) VALUES (?,?)", (doc.doc_id, doc.text))
            self.db.execute("DELETE FROM memory_event_outbox WHERE id=? AND lease_token=?", (item_id, token))
            return True

    def commit_event_chunks(self, doc: MemoryDoc, item_id: int, token: str) -> bool:
        """Fence replacement of all postmortem chunks with its acknowledgement."""
        from .chunking import chunk_doc

        rows = []
        for chunk in chunk_doc(doc):
            vector = self.embedder.vector(chunk.text)
            rows.append({**asdict(chunk), "embed_provider": self.embedder.provider,
                         "embed_model": self.embedder.model, "dim": len(vector), "embedding": vector.tobytes()})
        prefix = doc.doc_id + "#"
        with self.lock, self.db:
            self.db.execute("BEGIN IMMEDIATE")
            claim = self.db.execute("SELECT doc_id FROM memory_event_outbox WHERE id=? AND lease_token=? AND lease_until>?",
                                    (item_id, token, time.time())).fetchone()
            if claim is None:
                return False
            if claim[0] != doc.doc_id:
                raise ValueError("document does not match event")
            ids = [row[0] for row in self.db.execute(
                "SELECT doc_id FROM memory_docs WHERE substr(doc_id, 1, ?) = ?", (len(prefix), prefix))
                if row[0][len(prefix):].isascii() and row[0][len(prefix):].isdigit()]
            self.db.executemany("DELETE FROM memory_fts WHERE doc_id=?", [(doc_id,) for doc_id in ids])
            self.db.executemany("DELETE FROM memory_docs WHERE doc_id=?", [(doc_id,) for doc_id in ids])
            for row in rows:
                columns = ", ".join(row)
                placeholders = ", ".join("?" for _ in row)
                self.db.execute(f"INSERT INTO memory_docs ({columns}) VALUES ({placeholders})", tuple(row.values()))
                self.db.execute("INSERT INTO memory_fts(doc_id,text) VALUES (?,?)", (row["doc_id"], row["text"]))
            self.db.execute("DELETE FROM memory_event_outbox WHERE id=? AND lease_token=?", (item_id, token))
            return True

    def index_postmortem(self, doc: MemoryDoc) -> None:
        """Replace all generated chunks atomically after embedding succeeds."""
        from .chunking import chunk_doc

        chunks = chunk_doc(doc)
        rows = []
        for chunk in chunks:
            vector = self.embedder.vector(chunk.text)
            rows.append({**asdict(chunk), "embed_provider": self.embedder.provider,
                         "embed_model": self.embedder.model, "dim": len(vector),
                         "embedding": vector.tobytes()})
        prefix = doc.doc_id + "#"
        with self.lock, self.db:
            ids = [row[0] for row in self.db.execute(
                "SELECT doc_id FROM memory_docs WHERE substr(doc_id, 1, ?) = ?",
                (len(prefix), prefix)) if row[0][len(prefix):].isascii()
                and row[0][len(prefix):].isdigit()]
            self.db.executemany("DELETE FROM memory_fts WHERE doc_id=?", [(doc_id,) for doc_id in ids])
            self.db.executemany("DELETE FROM memory_docs WHERE doc_id=?", [(doc_id,) for doc_id in ids])
            for row in rows:
                columns = ", ".join(row)
                placeholders = ", ".join("?" for _ in row)
                self.db.execute(f"INSERT INTO memory_docs ({columns}) VALUES ({placeholders})", tuple(row.values()))
                self.db.execute("INSERT INTO memory_fts(doc_id,text) VALUES (?,?)", (row["doc_id"], row["text"]))

    def search_similar(self, query: str, k: int = 3, *, pattern: str | None = None,
                       exclude_doc_ids: set[str] | None = None,
                       mode: str = "hybrid") -> list[MemoryMatch]:
        """Rank a snapshot of compatible documents without holding the write lock."""
        terms = keyword_terms(query)
        if k <= 0 or not terms:
            return []
        vector = self.embedder.vector(query)
        expression = " OR ".join(f'"{word}"' for word in set(terms))
        with self.lock:
            rows = self.db.execute("""WITH hits AS MATERIALIZED (
                SELECT doc_id, -bm25(memory_fts) AS keyword_rank
                FROM memory_fts WHERE memory_fts MATCH ?)
                SELECT d.*, coalesce(h.keyword_rank, 0.0) AS keyword_rank
                FROM memory_docs d LEFT JOIN hits h ON d.doc_id=h.doc_id
                WHERE embed_provider=? AND embed_model=? AND (? IS NULL OR pattern=?)""",
                (expression, self.embedder.provider, self.embedder.model, pattern, pattern)).fetchall()
        rows = [row for row in rows if row["doc_id"] not in (exclude_doc_ids or ())]
        if not rows:
            return []
        vectors = []
        for row in rows:
            stored = np.frombuffer(row["embedding"], dtype="<f4")
            if len(vector) != row["dim"] or len(stored) != len(vector):
                raise ValueError(
                    f"Embedding dimension mismatch for {row['doc_id']}: "
                    f"stored={len(stored)}, declared={row['dim']}, query={len(vector)}")
            vectors.append(stored)
        similarities = np.clip(np.stack(vectors) @ vector, -1., 1.)
        minimum = getattr(settings, "memory_min_score", 0.15)
        min_vector = getattr(settings, "memory_min_vector_score", 0.15)
        ranked = rank_scores([row["doc_id"] for row in rows], similarities.tolist(),
                             [row["keyword_rank"] for row in rows], mode)
        return [_match(rows[index], float(similarities[index]), keyword, score)
                for index, score, keyword in ranked
                if score >= minimum and float(similarities[index]) >= min_vector][:k]


class SupabaseMemoryStore:
    """Use the application's server-side client for memory storage and search."""
    def __init__(self, client, embedder: Embedder):
        self.client, self.embedder = client, embedder

    def index_doc(self, doc: MemoryDoc) -> None:
        """Upsert a document only after embedding succeeds."""
        vector = self.embedder.vector(doc.text)
        row = {**asdict(doc), "embed_provider": self.embedder.provider, "embed_model": self.embedder.model,
               "dim": len(vector), "embedding": vector.tolist()}
        self.client.table("memory_docs").upsert(row, on_conflict="doc_id").execute()

    def get_doc(self, doc_id: str) -> MemoryDoc | None:
        """Read an existing document before updating a completed heal."""
        rows = self.client.table("memory_docs").select(
            ",".join(MemoryDoc.__dataclass_fields__)).eq("doc_id", doc_id).limit(1).execute().data
        return MemoryDoc(**rows[0]) if rows else None

    def list_recent(self, limit: int = 20) -> list[MemoryDoc]:
        """Read the newest documents without fetching embeddings."""
        if limit <= 0:
            return []
        rows = self.client.rpc("list_recent_memory", {"p_limit": limit}).execute().data or []
        return [MemoryDoc(**row) for row in rows]

    def index_postmortem(self, doc: MemoryDoc) -> None:
        """Embed all chunks, then replace them in one database transaction."""
        from .chunking import chunk_doc

        rows = []
        for chunk in chunk_doc(doc):
            vector = self.embedder.vector(chunk.text)
            rows.append({**asdict(chunk), "embed_provider": self.embedder.provider,
                         "embed_model": self.embedder.model, "dim": len(vector),
                         "embedding": vector.tolist()})
        self.client.rpc("replace_memory_chunks", {"p_doc_id": doc.doc_id, "p_rows": rows}).execute()

    def search_similar(self, query: str, k: int = 3, *, pattern: str | None = None,
                       exclude_doc_ids: set[str] | None = None) -> list[MemoryMatch]:
        """Retrieve compatible ranked documents through the memory RPC."""
        terms = keyword_terms(query)
        if k <= 0 or not terms:
            return []
        vector = self.embedder.vector(query)
        rows = self.client.rpc("search_memory_docs_hybrid", {
            "q_vec": vector.tolist(), "q_terms": sorted(set(terms)), "q_k": 2 * CANDIDATES,
            "q_pattern": pattern, "q_exclude": sorted(exclude_doc_ids or ()),
            "q_provider": self.embedder.provider, "q_model": self.embedder.model,
        }).execute().data
        matches = [_match(row, row["vector_score"], row["keyword_score"], row["score"]) for row in rows]
        minimum = getattr(settings, "memory_min_score", 0.15)
        min_vector = getattr(settings, "memory_min_vector_score", 0.15)
        return [match for match in matches
                if match.score >= minimum and match.vector_score >= min_vector][:k]


@lru_cache(maxsize=1)
def _adapter(store, embedder: Embedder) -> SqliteMemoryStore | SupabaseMemoryStore:
    if isinstance(store, shared_store.LocalStore):
        return SqliteMemoryStore(store, embedder)
    return SupabaseMemoryStore(store._db, embedder)


def get_store() -> SqliteMemoryStore | SupabaseMemoryStore:
    """Adapt the current shared store using the configured embedding provider."""
    store = shared_store.get_store()
    embedder = Embedder.configured()
    adapter = _adapter(store, embedder)
    if isinstance(adapter, SqliteMemoryStore) and adapter.db is not store._conn:
        _adapter.cache_clear()
        adapter = _adapter(store, embedder)
    return adapter


def index_doc(doc: MemoryDoc) -> None:
    """Index a document when incident memory is enabled."""
    if not getattr(settings, "memory_enabled", False):
        return
    get_store().index_doc(doc)


def index_postmortem(doc: MemoryDoc) -> None:
    """Atomically replace a postmortem's chunks when memory is enabled."""
    if not getattr(settings, "memory_enabled", False):
        return
    get_store().index_postmortem(doc)


def list_recent(limit: int = 20) -> list[MemoryDoc]:
    """Return the newest memory documents when incident memory is enabled."""
    if not getattr(settings, "memory_enabled", False) or limit <= 0:
        return []
    return get_store().list_recent(limit)


def on_event(event: dict) -> bool:
    """Persist a completed event for background indexing; report acceptance."""
    from .events import on_event as submit
    return submit(event)


def search_similar(query: str, k: int | None = None, *, pattern: str | None = None,
                   exclude_doc_ids: set[str] | None = None) -> list[MemoryMatch]:
    """Retrieve matches when enabled, using the configured default result limit."""
    if not getattr(settings, "memory_enabled", False):
        return []
    if k is None:
        k = getattr(settings, "memory_k", 3)
    return get_store().search_similar(query, k, pattern=pattern, exclude_doc_ids=exclude_doc_ids)
