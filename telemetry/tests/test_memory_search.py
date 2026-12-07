from contextlib import closing
from dataclasses import replace
from types import SimpleNamespace
from concurrent.futures import ThreadPoolExecutor

import httpx
import numpy as np
import pytest

from shared.store import LocalStore
from telemetry import memory
from telemetry.memory import MemoryDoc, MemoryUnavailable, SqliteMemoryStore, SupabaseMemoryStore
from telemetry.memory.embed import Embedder, tokens


QUERY = "agent retries a failing orders API with reworded prompts"
LOOP = MemoryDoc("incident:42", "incident", "beta", "infinite_loop",
                 "Orders API keeps failing. Agent retries with paraphrased requests.",
                 "Bound retries", "healed", "2026-11-29T00:00:00Z")
COST = replace(LOOP, doc_id="incident:17", pattern="token_bomb", text="High token spend in a single response")


class FakeSupabase:
    def __init__(self):
        self.rows = {}
        self.selected_id = None

    def table(self, name):
        assert name == "memory_docs"
        return self

    def upsert(self, row, on_conflict):
        assert on_conflict == "doc_id"
        self.rows[row["doc_id"]] = row
        return SimpleNamespace(execute=lambda: None)

    def select(self, columns):
        return self

    def eq(self, name, value):
        assert name == "doc_id"
        self.selected_id = value
        return self

    def limit(self, count):
        assert count == 1
        return self

    def execute(self):
        row = self.rows.get(self.selected_id)
        data = [{name: row[name] for name in MemoryDoc.__dataclass_fields__}] if row else []
        return SimpleNamespace(data=data)

    def rpc(self, name, args):
        assert name == "search_memory_docs_hybrid"
        rows = []
        for row in self.rows.values():
            if row["embed_provider"] != args["q_provider"] or row["embed_model"] != args["q_model"]:
                continue
            if row["doc_id"] in args["q_exclude"] or args["q_pattern"] not in (None, row["pattern"]):
                continue
            if row["dim"] != len(args["q_vec"]):
                raise ValueError("Embedding dimension mismatch")
            sim = float(np.dot(row["embedding"], args["q_vec"]))
            hit = float(len(set(args["q_terms"]).intersection(tokens(row["text"]))))
            rows.append(dict(row, vector_score=sim, keyword_score=hit))
        vector_rows = sorted((r for r in rows if r["vector_score"] > 0),
                             key=lambda r: (-r["vector_score"], r["doc_id"]))[:50]
        keyword_rows = sorted((r for r in rows if r["keyword_score"] > 0),
                              key=lambda r: (-r["keyword_score"], r["doc_id"]))[:50]
        scores = {}
        for ordered in (vector_rows, keyword_rows):
            for rank, row in enumerate(ordered, 1):
                scores[row["doc_id"]] = scores.get(row["doc_id"], 0) + 30.5 / (60 + rank)
        maximum = max((row["keyword_score"] for row in rows), default=0)
        candidates = [dict(row, score=scores[row["doc_id"]],
                           keyword_score=row["keyword_score"] / maximum if maximum else 0)
                      for row in rows if row["doc_id"] in scores]
        candidates.sort(key=lambda r: (-r["score"], r["doc_id"]))
        return SimpleNamespace(execute=lambda: SimpleNamespace(data=candidates[:args["q_k"]]))


@pytest.fixture(params=["sqlite", "supabase"])
def store(request, tmp_path):
    if request.param == "supabase":
        return SupabaseMemoryStore(FakeSupabase(), Embedder())
    backend = LocalStore(str(tmp_path / "memory.db"))
    request.addfinalizer(backend._conn.close)
    return SqliteMemoryStore(backend, Embedder())


def test_search_contract(store):
    store.index_doc(COST)
    store.index_doc(LOOP)
    assert store.search_similar(LOOP.text)[0].doc == LOOP
    assert store.search_similar(QUERY, 1)[0].doc == LOOP
    assert [m.doc for m in store.search_similar(COST.text, pattern="token_bomb")] == [COST]
    assert store.search_similar(QUERY, exclude_doc_ids={LOOP.doc_id}) == []
    assert store.search_similar("", 0) == []
    store.index_doc(replace(LOOP, text="storage quota"))
    assert store.search_similar("storage quota")[0].doc.text == "storage quota"


def test_get_document_for_heal_update(store):
    assert store.get_doc(LOOP.doc_id) is None
    store.index_doc(LOOP)
    assert store.get_doc(LOOP.doc_id) == LOOP


def test_dimension_mismatch(store, monkeypatch):
    store.index_doc(LOOP)
    monkeypatch.setattr(Embedder, "vector", lambda self, text: np.ones(12, dtype="<f4"))
    with pytest.raises(ValueError, match="dimension"):
        store.search_similar(QUERY)


def test_incident_survives_sqlite_reopen(tmp_path, monkeypatch):
    monkeypatch.setattr(memory, "settings", SimpleNamespace(memory_enabled=True))
    path = str(tmp_path / "persistent-memory.db")
    monkeypatch.setattr(Embedder, "configured", classmethod(lambda cls: cls()))
    try:
        writer = LocalStore(path)
        with closing(writer._conn):
            monkeypatch.setattr(memory.shared_store, "get_store", lambda: writer)
            memory.index_doc(LOOP)

        reader = LocalStore(path)
        with closing(reader._conn):
            monkeypatch.setattr(memory.shared_store, "get_store", lambda: reader)
            matches = memory.search_similar(LOOP.text)
            assert [match.doc for match in matches] == [LOOP]
            match = matches[0]
            assert (match.score, match.vector_score, match.keyword_score) == pytest.approx((1.0, 1.0, 1.0))
    finally:
        memory._adapter.cache_clear()


def test_same_id_replaces_document_embedding_and_keywords(store, monkeypatch):
    updated = replace(LOOP, text="Circuit breaker", fix="Cap attempts", outcome="approved")
    vectors = {LOOP.text: [1, 0], updated.text: [0, 1]}
    monkeypatch.setattr(Embedder, "vector", lambda self, text: np.array(vectors[text], dtype="<f4"))

    store.index_doc(LOOP)
    store.index_doc(LOOP)
    assert [match.doc for match in store.search_similar(LOOP.text)] == [LOOP]

    store.index_doc(updated)
    assert store.search_similar(updated.text) == [memory.MemoryMatch(updated, 1.0, 1.0, 1.0)]
    assert store.search_similar(LOOP.text) == []


def test_mock_embeddings_rank_vector_and_keyword_matches(store, monkeypatch):
    query = "retry"
    loop = replace(LOOP, text="Repeated attempts")
    keyword_match = replace(COST, text="Retry budget")
    opposite = replace(COST, doc_id="incident:99", text="Storage quota")
    vectors = {
        query: [1, 0],
        loop.text: [1, 0],
        keyword_match.text: [0.6, 0.8],
        opposite.text: [-1, 0],
    }
    monkeypatch.setattr(Embedder, "vector", lambda self, text: np.array(vectors[text], dtype="<f4"))

    for doc in (opposite, loop, keyword_match):
        store.index_doc(doc)

    matches = store.search_similar(query)
    assert [match.doc for match in matches] == [keyword_match, loop]
    for match, scores in zip(matches, [(0.5 + 30.5 / 62, 0.6, 1.0), (0.5, 1.0, 0.0)]):
        assert (match.score, match.vector_score, match.keyword_score) == pytest.approx(scores)
    assert store.search_similar(query, k=2) == matches[:2]
    assert store.search_similar(query, k=1, exclude_doc_ids={keyword_match.doc_id}) == [matches[1]]
    assert store.search_similar(query, pattern="infinite_loop") == [matches[1]]


def test_nonblank_query_on_empty_memory(store):
    assert store.search_similar(QUERY) == []


def test_disabled_public_api_never_opens_storage(monkeypatch):
    monkeypatch.setattr(memory, "settings", SimpleNamespace(memory_enabled=False))

    def unexpected_store():
        pytest.fail("Disabled memory accessed storage")

    monkeypatch.setattr(memory, "get_store", unexpected_store)
    assert memory.index_doc(LOOP) is None
    assert memory.search_similar(QUERY) == []


def test_configured_minimum_score(store, monkeypatch):
    monkeypatch.setattr(memory, "settings", SimpleNamespace(memory_min_score=0.9))
    monkeypatch.setattr(Embedder, "vector", lambda self, text: np.array([1, 0], dtype="<f4"))
    store.index_doc(LOOP)
    assert store.search_similar("unrelated") == []
    assert store.search_similar(LOOP.text)[0].score == 1.0


def test_similarity_gate_filters_before_limit_and_preserves_rrf(store, monkeypatch):
    query = "retry"
    weak = replace(LOOP, text="retry weak")
    strong = replace(COST, text="separate relevant")
    vectors = {query: [1, 0], weak.text: [0.1, 0.9949874], strong.text: [0.8, 0.6]}
    monkeypatch.setattr(Embedder, "vector", lambda self, text: np.array(vectors[text], dtype="<f4"))
    store.index_doc(weak)
    store.index_doc(strong)

    # The weak keyword+vector hit ranks above the stronger vector-only hit.
    # It must not consume k before the similarity gate is applied.
    matches = store.search_similar(query, k=1)
    assert [m.doc for m in matches] == [strong]
    assert matches[0].vector_score == pytest.approx(0.8)
    assert matches[0].score == pytest.approx(0.5)

    monkeypatch.setattr(memory, "settings", SimpleNamespace(memory_min_vector_score=0.0))
    assert store.search_similar(query, k=1)[0].doc == weak


def test_similarity_gate_rejects_unrelated_and_handles_boundary(store, monkeypatch):
    query = "retry"
    weak = replace(LOOP, text="retry low")
    boundary = replace(COST, text="retry boundary")
    vectors = {query: [1, 0], weak.text: [0.0, 1], boundary.text: [0.5, 0.8660254]}
    monkeypatch.setattr(Embedder, "vector", lambda self, text: np.array(vectors[text], dtype="<f4"))
    store.index_doc(weak)
    assert store.search_similar(query) == []
    store.index_doc(boundary)
    monkeypatch.setattr(memory, "settings", SimpleNamespace(memory_min_vector_score=0.5))
    assert [m.doc for m in store.search_similar(query)] == [boundary]
    monkeypatch.setattr(memory, "settings", SimpleNamespace(memory_min_vector_score=0.0))
    assert {m.doc.doc_id for m in store.search_similar(query)} == {weak.doc_id, boundary.doc_id}


def test_staging_parity_fixture(store, monkeypatch):
    """Use the same data and expected results as staging_memory_parity.sql."""
    weak = replace(LOOP, doc_id="staging-parity:weak:dc468", pattern="parity", text="retry weak")
    strong = replace(LOOP, doc_id="staging-parity:strong:dc468", pattern="parity", text="separate relevant")
    vectors = {"retry": [1, 0], weak.text: [0.1, 0.9949874], strong.text: [0.8, 0.6]}
    monkeypatch.setattr(Embedder, "vector", lambda self, text: np.array(vectors[text], dtype="<f4"))
    for doc in (weak, strong):
        store.index_doc(doc)
    monkeypatch.setattr(memory, "settings", SimpleNamespace(memory_min_vector_score=0.0))
    assert store.search_similar("retry", k=1, pattern="parity")[0].doc == weak
    monkeypatch.setattr(memory, "settings", SimpleNamespace(memory_min_vector_score=0.15))
    result = store.search_similar("retry", k=1, pattern="parity")
    assert [item.doc for item in result] == [strong]
    assert (result[0].score, result[0].vector_score) == pytest.approx((0.5, 0.8))
    assert store.search_similar("retry", pattern="different-pattern") == []
    assert store.search_similar("retry", pattern="parity", exclude_doc_ids={weak.doc_id, strong.doc_id}) == []


def test_sqlite_scoring_releases_store_lock(tmp_path, monkeypatch):
    backend = LocalStore(str(tmp_path / "lock.db"))
    original_stack = np.stack
    try:
        adapter = SqliteMemoryStore(backend, Embedder())
        adapter.index_doc(LOOP)

        def acquire_from_another_thread():
            acquired = backend._lock.acquire(timeout=1)
            if acquired:
                backend._lock.release()
            return acquired

        def stack(vectors):
            with ThreadPoolExecutor(max_workers=1) as executor:
                assert executor.submit(acquire_from_another_thread).result(timeout=2)
            return original_stack(vectors)

        monkeypatch.setattr(np, "stack", stack)
        assert adapter.search_similar(LOOP.text)[0].doc == LOOP
    finally:
        backend._conn.close()


def test_adapter_refreshes_after_shared_connection_replacement(tmp_path, monkeypatch):
    backend = LocalStore(str(tmp_path / "reconnect.db"))
    replacement = LocalStore(str(tmp_path / "reconnect.db"))
    monkeypatch.setattr(memory.shared_store, "get_store", lambda: backend)
    monkeypatch.setattr(Embedder, "configured", classmethod(lambda cls: cls()))
    try:
        original = memory.get_store()
        original.index_doc(LOOP)
        backend._conn.close()
        backend._conn = replacement._conn
        refreshed = memory.get_store()
        assert refreshed is not original
        assert refreshed.search_similar(LOOP.text)[0].doc == LOOP
    finally:
        memory._adapter.cache_clear()
        replacement._conn.close()


def test_dimension_error_identifies_document(tmp_path, monkeypatch):
    backend = LocalStore(str(tmp_path / "dimensions.db"))
    try:
        adapter = SqliteMemoryStore(backend, Embedder())
        adapter.index_doc(LOOP)
        monkeypatch.setattr(Embedder, "vector", lambda self, text: np.ones(12, dtype="<f4"))
        with pytest.raises(ValueError, match="incident:42.*stored=384.*declared=384.*query=12"):
            adapter.search_similar(QUERY)
    finally:
        backend._conn.close()


def test_public_search_uses_configured_limit_and_explicit_override(store, monkeypatch):
    monkeypatch.setattr(memory, "settings", SimpleNamespace(memory_enabled=True, memory_k=1,
                                                           memory_min_vector_score=0.0))
    monkeypatch.setattr(memory, "get_store", lambda: store)
    for doc in (COST, LOOP):
        memory.index_doc(doc)
    assert len(memory.search_similar(QUERY)) == 1
    assert len(memory.search_similar(QUERY, k=2)) == 2
    assert memory.search_similar(QUERY, k=0) == []


@pytest.mark.parametrize("provider", ["ollama", "gemini"])
@pytest.mark.parametrize(("failure", "error_type"), [
    ("timeout", httpx.ReadTimeout),
    ("unavailable", httpx.HTTPStatusError),
    ("invalid-vector", ValueError),
])
def test_provider_failure_preserves_incident_memory(store, monkeypatch, provider, failure, error_type):
    monkeypatch.setattr("telemetry.memory.embed.settings", SimpleNamespace(gemini_api_key="synthetic"))
    store.embedder = Embedder(provider, "test-model")

    def respond(url, **kwargs):
        embedding = {"values": [3, 4]} if provider == "gemini" else [3, 4]
        return httpx.Response(200, json={"embedding": embedding}, request=httpx.Request("POST", url))

    def fail(url, **kwargs):
        request = httpx.Request("POST", url)
        if failure == "timeout":
            raise httpx.ReadTimeout("embedding request timed out", request=request)
        if failure == "unavailable":
            return httpx.Response(503, request=request)
        embedding = {"values": []} if provider == "gemini" else []
        return httpx.Response(200, json={"embedding": embedding}, request=request)

    monkeypatch.setattr(httpx, "post", respond)
    store.index_doc(LOOP)

    monkeypatch.setattr(httpx, "post", fail)
    with pytest.raises(MemoryUnavailable) as inserted:
        store.index_doc(COST)
    assert isinstance(inserted.value.__cause__, error_type)
    with pytest.raises(MemoryUnavailable) as updated:
        store.index_doc(replace(LOOP, text="Changed incident", outcome="approved"))
    assert isinstance(updated.value.__cause__, error_type)
    with pytest.raises(MemoryUnavailable) as searched:
        store.search_similar(QUERY)
    assert isinstance(searched.value.__cause__, error_type)

    monkeypatch.setattr(httpx, "post", respond)
    matches = store.search_similar(LOOP.text)
    assert [match.doc for match in matches] == [LOOP]
    assert matches[0].score == pytest.approx(1.0)


def test_offline_orders_demo(tmp_path, monkeypatch):
    monkeypatch.setattr(memory, "settings", SimpleNamespace(memory_enabled=True))
    backend = LocalStore(str(tmp_path / "offline.db"))
    monkeypatch.setattr(memory.shared_store, "get_store", lambda: backend)
    try:
        for doc in (COST, LOOP):
            memory.index_doc(doc)
        result = memory.search_similar(QUERY)
        assert result[0].doc == LOOP
        print(f"{QUERY} -> {result[0].doc.doc_id} ({result[0].doc.pattern})")
    finally:
        memory._adapter.cache_clear()
        backend._conn.close()
