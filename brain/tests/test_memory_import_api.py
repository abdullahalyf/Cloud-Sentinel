from dataclasses import replace
from types import SimpleNamespace

from fastapi.testclient import TestClient

from brain.api import create_app
from telemetry import memory
from telemetry.memory import Embedder, SqliteMemoryStore


def test_upload_imports_and_deduplicates(sim, cfg, monkeypatch):
    adapter = SqliteMemoryStore(sim.store, Embedder())
    monkeypatch.setattr(memory, "get_store", lambda: adapter)
    monkeypatch.setattr(memory, "settings", SimpleNamespace(memory_enabled=True))
    client = TestClient(create_app(sim.store, sim.policy, replace(cfg, memory_enabled=True, api_token="test-token"),
                                   "fake", "fallback"))
    csv_data = ("agent_id,pattern,symptoms,root_cause,fix,outcome,created_at\n"
                "beta,infinite_loop,synthetic loop,timeout,limit retries,healed,2026-11-01T00:00:00Z\n")
    files = {"file": ("incidents.csv", csv_data.encode(), "text/csv")}
    assert client.post("/v1/memory/import", files=files).status_code == 401
    headers = {"X-CS-Token": "test-token"}
    response = client.post("/v1/memory/import", files=files, headers=headers)
    assert response.status_code == 200
    assert response.json() == {"imported": 1, "skipped": 0, "errors": []}
    assert client.post("/v1/memory/import", files=files, headers=headers).json()["skipped"] == 1


def test_upload_disabled_invalid_extension_and_oversized(sim, cfg, monkeypatch):
    monkeypatch.setattr(memory, "settings", SimpleNamespace(memory_enabled=True))
    client = TestClient(create_app(sim.store, sim.policy, replace(cfg, memory_enabled=False), "fake", "fallback"))
    assert client.post("/v1/memory/import", files={"file": ("x.csv", b"a", "text/csv")}).status_code == 503
    client = TestClient(create_app(sim.store, sim.policy, replace(cfg, memory_enabled=True), "fake", "fallback"))
    assert client.post("/v1/memory/import", files={"file": ("x.exe", b"a", "text/plain")}).status_code == 400
    assert client.post("/v1/memory/import", files={"file": ("x.csv", b"x" * (5 * 1024 * 1024 + 1), "text/csv")}).status_code == 413
