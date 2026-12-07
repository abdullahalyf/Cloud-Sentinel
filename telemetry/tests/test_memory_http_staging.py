"""Opt-in end-to-end test against an explicitly selected Supabase project.

The test creates only UUID-namespaced synthetic rows and deletes them in a
finally block. It is skipped unless the staging URL, key and project ref are
provided through the environment.
"""
import os
from types import SimpleNamespace
from urllib.parse import urlsplit
from uuid import uuid4

import numpy as np
import pytest

from telemetry import memory
from telemetry.memory import MemoryDoc, SupabaseMemoryStore


def test_memory_http_staging(monkeypatch):
    url = os.environ.get("CS_TEST_SUPABASE_URL", "")
    key = os.environ.get("CS_TEST_SUPABASE_KEY", "")
    ref = os.environ.get("CS_TEST_SUPABASE_REF", "")
    if not (url and key and ref):
        pytest.skip("Supabase staging URL, service key and project ref are required")
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or parsed.hostname != f"{ref}.supabase.co"
            or parsed.username or parsed.password or parsed.port or parsed.path not in ("", "/")
            or parsed.query or parsed.fragment):
        pytest.fail("Staging URL does not match the explicitly selected project ref")

    from supabase import create_client

    tag = uuid4().hex
    ids = [f"http-parity:{tag}:weak", f"http-parity:{tag}:strong"]

    class FixtureEmbedder:
        provider = f"http-parity-{tag}"
        model = "fixture-v1"

        def vector(self, text):
            vectors = {"retry": [1, 0], "retry weak": [0.1, 0.9949874],
                       "separate relevant": [0.8, 0.6]}
            return np.asarray(vectors[text], dtype="<f4")

    client = create_client(url, key)
    store = SupabaseMemoryStore(client, FixtureEmbedder())
    docs = [MemoryDoc(ids[0], "incident", "test", "parity", "retry weak", None, None, "2026-01-01"),
            MemoryDoc(ids[1], "incident", "test", "parity", "separate relevant", None, None, "2026-01-01")]
    monkeypatch.setattr(memory, "settings", SimpleNamespace(memory_min_score=0.15, memory_min_vector_score=0.15))
    existing = client.table("memory_docs").select("doc_id").in_("doc_id", ids).execute().data
    assert not existing, "Synthetic test IDs already exist; refusing to replace them"
    try:
        for doc in docs:
            store.index_doc(doc)
        matches = store.search_similar("retry", k=1, pattern="parity")
        assert [item.doc.doc_id for item in matches] == [ids[1]]
        assert (matches[0].score, matches[0].vector_score) == pytest.approx((0.5, 0.8))
        assert store.search_similar("retry", pattern="other") == []
        assert store.search_similar("retry", pattern="parity", exclude_doc_ids=set(ids)) == []
    finally:
        client.table("memory_docs").delete().in_("doc_id", ids).execute()
        remaining = client.table("memory_docs").select("doc_id").in_("doc_id", ids).execute().data
        if remaining:
            pytest.fail(f"Synthetic test rows were not removed: {ids}")
