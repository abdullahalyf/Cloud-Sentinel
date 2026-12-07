"""Embedding providers used by incident memory."""
from dataclasses import dataclass
from hashlib import blake2b
import unicodedata
import re

import numpy as np
import httpx

from shared.config import settings


def tokens(text: str) -> list[str]:
    """Split words while preserving Unicode vowel signs and combining marks."""
    words = []
    word = []
    for char in text.casefold():
        category = unicodedata.category(char)[0]
        if category in {"L", "N"} or (category == "M" and word):
            word.append(char)
        elif word:
            words.append("".join(word))
            word = []
    if word:
        words.append("".join(word))
    return words


class MemoryUnavailable(RuntimeError):
    """The configured embedding provider could not produce a usable vector."""


@dataclass(frozen=True)
class Embedder:
    """Produce normalized float32 vectors with a stable provider/model identity."""
    provider: str = "hash"
    model: str = "hash-ngram-v2"

    @classmethod
    def configured(cls) -> "Embedder":
        """Select the embedding provider and model from shared settings."""
        provider = getattr(settings, "embed_provider", "hash")
        defaults = {"hash": "hash-ngram-v2", "ollama": "nomic-embed-text",
                    "gemini": "gemini-embedding-001"}
        if provider not in defaults:
            raise ValueError("Unknown embedding provider")
        return cls(provider, getattr(settings, "embed_model", "") or defaults[provider])

    def vector(self, text: str) -> np.ndarray:
        """Embed text, wrapping provider failures without exposing credentials."""
        try:
            return self._vector(text)
        except (httpx.HTTPError, ValueError, KeyError, TypeError, OverflowError) as error:
            raise MemoryUnavailable(f"Embedding provider {self.provider} is unavailable") from error

    def _vector(self, text: str) -> np.ndarray:
        if self.provider == "hash":
            words = re.findall(r"[^\W_]+", text.casefold()) if self.model == "hash-ngram-v1" else tokens(text)
            values = np.zeros(384, dtype="<f4")
            for term in words + [" ".join(pair) for pair in zip(words, words[1:])]:
                digest = blake2b(term.encode(), digest_size=8).digest()
                values[int.from_bytes(digest, "little") % len(values)] += 1
        else:
            timeout = getattr(settings, "embed_timeout_seconds", 5.0)
            if self.provider == "ollama":
                base = getattr(settings, "ollama_url", "http://localhost:11434")
                response = httpx.post(base.rstrip("/") + "/api/embeddings", timeout=timeout,
                                      json={"model": self.model, "prompt": text})
                response.raise_for_status()
                values = response.json()["embedding"]
            elif self.provider == "gemini":
                if not settings.gemini_api_key.strip():
                    raise MemoryUnavailable("Set GEMINI_API_KEY to use Gemini embeddings")
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:embedContent"
                response = httpx.post(url, headers={"x-goog-api-key": settings.gemini_api_key},
                                      json={"content": {"parts": [{"text": text}]},
                                            "outputDimensionality": 384}, timeout=timeout)
                response.raise_for_status()
                values = response.json()["embedding"]["values"]
            else:
                raise ValueError("Unknown embedding provider")
        vector = np.asarray(values, dtype="<f4")
        if vector.ndim != 1 or not vector.size or not np.isfinite(vector).all():
            raise ValueError("Invalid embedding vector")
        length = np.linalg.norm(vector)
        return vector / length if length else vector
