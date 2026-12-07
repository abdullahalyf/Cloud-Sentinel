from dataclasses import replace
from types import SimpleNamespace

import pytest

from shared.store import LocalStore
from telemetry.memory import SqliteMemoryStore, Embedder
from telemetry import memory
from telemetry.memory.ranking import keyword_terms, rank_scores
from telemetry.tests.test_memory_search import LOOP


def test_rrf_hand_calculated_order_and_scores():
    # A is vector #1 and keyword #2. B is keyword #1 only. C is vector #2 only.
    ranked = rank_scores(["A", "B", "C"], [1.0, 0.0, 0.8], [2.0, 4.0, 0.0])
    assert [i for i, _, _ in ranked] == [0, 1, 2]
    assert [score for _, score, _ in ranked] == pytest.approx([0.5 + 30.5 / 62, 0.5, 30.5 / 62])
    assert [keyword for _, _, keyword in ranked] == [0.5, 1.0, 0.0]


def test_rrf_excludes_zero_scores_and_limits_each_candidate_list():
    ranked = rank_scores([f"doc:{i:03}" for i in range(100)], [1.0] * 100, [0.0] * 100)
    assert len(ranked) == 50
    assert ranked[0] == (0, 0.5, 0.0)
    assert rank_scores(["zero", "negative"], [0.0, -1.0], [0.0, 0.0]) == []


def test_keyword_terms_remove_stopwords_and_quote_operators():
    assert keyword_terms('the customer refunds over the cap OR "refunds"') == ["cap", "customer", "refunds"]
    assert keyword_terms("the and of") == []
    assert keyword_terms("অর্ডার ব্যর্থ") == ["অর্ডার", "ব্যর্থ"]


def test_single_channel_evaluation_scores():
    assert rank_scores(["A", "B"], [0.2, 0.8], [4.0, 2.0], "vector") == [
        (1, 0.8, 0.5), (0, 0.2, 1.0)]
    assert rank_scores(["A", "B"], [0.2, 0.8], [4.0, 2.0], "keyword") == [
        (0, 1.0, 1.0), (1, 0.5, 0.5)]


def test_refund_query_does_not_give_editor_stopword_credit(tmp_path):
    backend = LocalStore(str(tmp_path / "ranked.db"))
    try:
        store = SqliteMemoryStore(backend, Embedder())
        refund = replace(LOOP, doc_id="refund", text="customer refunds over the cap", pattern="risky_tool")
        editor = replace(LOOP, doc_id="editor", text="the memory editor changes the stored notes")
        for doc in (editor, refund):
            store.index_doc(doc)
        matches = store.search_similar("customer refunds over the cap")
        assert matches[0].doc == refund
        assert matches[0].keyword_score == 1.0
        assert all(match.keyword_score == 0 for match in matches if match.doc == editor)
        assert store.search_similar("the and of") == []
    finally:
        backend._conn.close()


def test_bm25_ranks_partial_matches_and_keeps_consistent_snapshot(tmp_path, monkeypatch):
    monkeypatch.setattr(memory, "settings", SimpleNamespace(memory_min_score=0.0))
    backend = LocalStore(str(tmp_path / "bm25.db"))
    try:
        store = SqliteMemoryStore(backend, Embedder())
        for doc_id, text in [("both", "refund customer"), ("one", "refund"), ("none", "storage")]:
            store.index_doc(replace(LOOP, doc_id=doc_id, text=text))
        matches = store.search_similar("refund customer", mode="keyword")
        assert [match.doc.doc_id for match in matches] == ["both", "one"]
        assert 0 < matches[1].keyword_score < matches[0].keyword_score == 1
    finally:
        backend._conn.close()
