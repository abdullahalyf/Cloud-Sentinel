"""Environment configuration for the C1 incident-memory contract."""
import pytest

from shared.config import load_settings


MEMORY_DEFAULTS = [
    ("CS_MEMORY_ENABLED", "memory_enabled", False),
    ("CS_EMBED_PROVIDER", "embed_provider", "hash"),
    ("CS_EMBED_MODEL", "embed_model", ""),
    ("CS_MEMORY_K", "memory_k", 3),
    ("CS_MEMORY_MIN_SCORE", "memory_min_score", 0.15),
    ("CS_MEMORY_MIN_VECTOR_SCORE", "memory_min_vector_score", 0.15),
    ("OLLAMA_URL", "ollama_url", "http://127.0.0.1:11434"),
    ("OLLAMA_MODEL", "ollama_model", "qwen2.5:3b"),
    ("CS_EMBED_TIMEOUT_SECONDS", "embed_timeout_seconds", 5.0),
]


@pytest.mark.parametrize("variable,attribute,expected", MEMORY_DEFAULTS)
def test_memory_defaults(monkeypatch, variable, attribute, expected):
    monkeypatch.delenv(variable, raising=False)
    assert getattr(load_settings(), attribute) == expected


@pytest.mark.parametrize("variable,attribute,value,expected", [
    ("CS_MEMORY_ENABLED", "memory_enabled", "true", True),
    ("CS_EMBED_PROVIDER", "embed_provider", "OLLAMA", "ollama"),
    ("CS_EMBED_MODEL", "embed_model", "nomic-embed-text", "nomic-embed-text"),
    ("CS_MEMORY_K", "memory_k", "7 # results", 7),
    ("CS_MEMORY_MIN_SCORE", "memory_min_score", "0.3", 0.3),
    ("CS_MEMORY_MIN_VECTOR_SCORE", "memory_min_vector_score", "0.4", 0.4),
    ("CS_MEMORY_MIN_VECTOR_SCORE", "memory_min_vector_score", "-1", 0.0),
    ("CS_MEMORY_MIN_VECTOR_SCORE", "memory_min_vector_score", "2", 1.0),
    ("OLLAMA_URL", "ollama_url", "http://localhost:11435/", "http://localhost:11435"),
    ("OLLAMA_MODEL", "ollama_model", "qwen2.5:7b", "qwen2.5:7b"),
    ("CS_EMBED_TIMEOUT_SECONDS", "embed_timeout_seconds", "2.5", 2.5),
    ("CS_MEMORY_K", "memory_k", "-1", 0),
    ("CS_MEMORY_K", "memory_k", "invalid", 3),
    ("CS_MEMORY_MIN_SCORE", "memory_min_score", "-1", 0.0),
    ("CS_MEMORY_MIN_SCORE", "memory_min_score", "2", 1.0),
    ("CS_EMBED_TIMEOUT_SECONDS", "embed_timeout_seconds", "0", 0.1),
])
def test_memory_overrides(monkeypatch, variable, attribute, value, expected):
    monkeypatch.setenv(variable, value)
    assert getattr(load_settings(), attribute) == expected
