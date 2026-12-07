"""Deterministic reciprocal-rank fusion for incident retrieval."""
from .embed import tokens


STOPWORDS = frozenset("""a an and are as at be been being by for from had has have
he her hers him his i in into is it its me my of on or our ours she that the their
them these they this those to was we were what when where which who will with you
your over under""".split())
CANDIDATES = 50
RRF_OFFSET = 60


def keyword_terms(query: str) -> list[str]:
    """Return sorted unique search terms, excluding common English stopwords."""
    return sorted(set(tokens(query)) - STOPWORDS)


def rank_scores(doc_ids: list[str], vectors: list[float], keywords: list[float],
                mode: str = "hybrid") -> list[tuple[int, float, float]]:
    """Return (row index, score, normalized keyword score) in deterministic order.

    Each positive-score list contributes at most 50 candidates. Hybrid scores
    divide RRF by its theoretical two-list maximum, 2/61. Single-list evaluation
    modes return their native cosine or normalized keyword score.
    """
    if mode not in {"vector", "keyword", "hybrid"}:
        raise ValueError("Unknown retrieval mode")
    keyword_max = max(keywords, default=0.0)
    normalized = [value / keyword_max if keyword_max else 0.0 for value in keywords]
    vector_order = sorted((i for i, value in enumerate(vectors) if value > 0),
                          key=lambda i: (-vectors[i], doc_ids[i]))[:CANDIDATES]
    keyword_order = sorted((i for i, value in enumerate(keywords) if value > 0),
                           key=lambda i: (-keywords[i], doc_ids[i]))[:CANDIDATES]
    if mode == "vector":
        return [(i, vectors[i], normalized[i]) for i in vector_order]
    if mode == "keyword":
        return [(i, normalized[i], normalized[i]) for i in keyword_order]
    scores: dict[int, float] = {}
    for order in (vector_order, keyword_order):
        for rank, index in enumerate(order, start=1):
            scores[index] = scores.get(index, 0.0) + (RRF_OFFSET + 1) / (2 * (RRF_OFFSET + rank))
    return [(i, scores[i], normalized[i])
            for i in sorted(scores, key=lambda i: (-scores[i], doc_ids[i]))]
