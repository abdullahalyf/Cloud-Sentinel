import httpx
import numpy as np
import pytest
from types import SimpleNamespace

from telemetry.memory import embed
from telemetry.memory.embed import Embedder, MemoryUnavailable, tokens


@pytest.mark.parametrize("provider,model,result", [
    ("ollama", "nomic-embed-text", {"embedding": [3, 4]}),
    ("gemini", "gemini-embedding-001", {"embedding": {"values": [3, 4]}}),
])
def test_provider_request(monkeypatch, provider, model, result):
    monkeypatch.setattr(embed, "settings", SimpleNamespace(gemini_api_key="synthetic"))
    def post(url, *, json, timeout, **kwargs):
        assert timeout > 0
        if provider == "ollama":
            assert url.endswith("/api/embeddings")
            assert json == {"model": model, "prompt": "orders"}
        else:
            assert url.endswith(f"/{model}:embedContent")
            assert json["content"]["parts"] == [{"text": "orders"}]
            assert json["outputDimensionality"] == 384
        return httpx.Response(200, json=result, request=httpx.Request("POST", url))
    monkeypatch.setattr(httpx, "post", post)
    assert np.allclose(Embedder(provider, model).vector("orders"), [0.6, 0.8])


def test_hash_stable():
    assert Embedder().vector("Orders API").tobytes() == Embedder().vector("orders api").tobytes()


def test_missing_gemini_key_makes_no_request(monkeypatch):
    monkeypatch.setattr(embed, "settings", SimpleNamespace(gemini_api_key="  "))
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: pytest.fail("unexpected network request"))
    with pytest.raises(MemoryUnavailable, match="GEMINI_API_KEY"):
        Embedder("gemini", "test").vector("orders")


def test_hash_unicode_change_has_separate_model_identity():
    assert Embedder().model == "hash-ngram-v2"
    legacy = Embedder("hash", "hash-ngram-v1")
    assert not np.array_equal(legacy.vector("অর্ডার ব্যর্থ"), Embedder().vector("অর্ডার ব্যর্থ"))
    assert np.array_equal(legacy.vector("orders api"), Embedder().vector("orders api"))


@pytest.mark.parametrize("text,expected", [
    ("পুনরায় অর্ডার ব্যর্থ", ["পুনরায়", "অর্ডার", "ব্যর্থ"]),
    ("Orders_API (FAILED) 😀", ["orders", "api", "failed"]),
    ("\u0301hello", ["hello"]),
    ("cafe\u0301", ["cafe\u0301"]),
])
def test_unicode_words(text, expected):
    assert tokens(text) == expected


def test_ollama_shared_url_and_timeout(monkeypatch):
    monkeypatch.setattr(embed, "settings", SimpleNamespace(
        ollama_url="http://localhost:11435/", embed_timeout_seconds=2.5,
        embed_provider="ollama", embed_model="custom-embedding"))

    def post(url, *, json, timeout):
        assert url == "http://localhost:11435/api/embeddings"
        assert timeout == 2.5
        assert json == {"model": "custom-embedding", "prompt": "orders"}
        return httpx.Response(200, json={"embedding": [3, 4]}, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", post)
    assert Embedder.configured().vector("orders") == pytest.approx([0.6, 0.8])


@pytest.mark.parametrize("payload", [{}, {"embedding": None}, {"embedding": [[1, 2]]}])
def test_malformed_provider_response_is_memory_unavailable(monkeypatch, payload):
    def post(url, **kwargs):
        return httpx.Response(200, json=payload, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", post)
    with pytest.raises(MemoryUnavailable) as caught:
        Embedder("ollama", "test-model").vector("orders")
    assert caught.value.__cause__ is not None
