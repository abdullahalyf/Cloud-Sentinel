"""Contract v3 (CONTRACTS §12): the final-round C2 shapes, the C3 verdict fields, and the mock API."""
import json
import re
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from shared.contracts import (CONTRACT_VERSION, JUDGE_PROVIDERS, MEMORY_TEXT_MAX_CHARS, VerdictRow,
                              alerts_config_view, clamp_k, judge_provider, judge_providers_view, memory_doc_view,
                              postmortem_link, similar_item, validate_webhook_url, webhook_host)
from shared.mocks import mock_api
from shared.mocks.mock_api import app as mock_app
from shared.store import LocalStore

REPO = Path(__file__).resolve().parents[2]
SECRET_URL = "https://hooks.example.invalid/services/T000/B000/SECRET-PATH?token=abc"


@pytest.fixture(autouse=True)
def fresh_mock():
    mock_api.seed()
    yield
    mock_api.seed()


@pytest.fixture
def mock():
    return TestClient(mock_app)


def test_the_contract_is_version_3(mock):
    assert CONTRACT_VERSION == 3
    assert mock.get("/v1/health").json()["contract"] == 3


# ── C3: verdict fields ──────────────────────────────────────────────────────
def test_a_verdict_with_c3_fields_round_trips_through_the_local_store():
    store = LocalStore(":memory:")
    store.insert_verdict(VerdictRow("beta", "ollama", "PAUSE", 0.9, "semantic_loop", "loop", provider="ollama",
                                    similar_incidents=[{"doc_id": "postmortem:1", "score": 0.82, "fix": "f"}]))
    store.insert_verdict(VerdictRow("beta", "fallback", "WARN", 0.5, "other", "plain"))
    plain, full = store.recent_verdicts(limit=2)
    assert (full["provider"], full["similar_incidents"]) == ("ollama", [{"doc_id": "postmortem:1", "score": 0.82,
                                                                          "fix": "f"}])
    assert "provider" not in plain and "similar_incidents" not in plain   # empty: left out, like on the way in


def test_an_older_local_database_gets_the_c3_columns(tmp_path):
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as conn:   # a verdicts table from contract v2
        conn.execute("create table verdicts (id integer primary key autoincrement, agent_id text, source text, "
                     "action text, confidence real, pattern text, reason text, suggested_fix text, "
                     "latency_ms real, created_at text)")
        conn.execute("insert into verdicts (agent_id, source, action, confidence, pattern, reason) "
                     "values ('beta', 'claude', 'PAUSE', 0.9, 'semantic_loop', 'old')")
    store = LocalStore(str(path))
    old = store.recent_verdicts(limit=1)[0]
    assert old["reason"] == "old" and "provider" not in old and "similar_incidents" not in old
    cols = {r[1] for r in store._conn.execute("pragma table_info(verdicts)")}
    assert {"provider", "similar_incidents"} <= cols


def test_an_empty_c3_field_is_not_written():
    """A store whose table lacks the columns (Supabase before its migration) still takes the row."""
    row = VerdictRow("beta", "claude", "PAUSE", 0.9, "semantic_loop", "loop").to_row()
    assert "provider" not in row and "similar_incidents" not in row


# ── helpers ─────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("k, expected", [(0, 1), (-5, 1), (1, 1), (3, 3), (10, 10), (11, 10), ("x", 3), (None, 3)])
def test_clamp_k(k, expected):
    assert clamp_k(k) == expected


@pytest.mark.parametrize("doc_id, url", [
    ("postmortem:42", "/v1/incidents/42/postmortem"), ("postmortem:42#3", "/v1/incidents/42/postmortem"),
    ("incident:7", "/v1/incidents/7/postmortem"), ("verdict:7", None), ("demo:shopbd:orders-loop-01", None),
    ("postmortem:abc", None), ("", None)])
def test_postmortem_link(doc_id, url):
    assert postmortem_link(doc_id) == url


def test_a_memory_doc_view_never_carries_the_embedding_and_cuts_long_text():
    view = memory_doc_view({"doc_id": "a", "kind": "incident", "text": "x" * 5000, "embedding": b"\x00" * 16})
    assert "embedding" not in view and len(view["text"]) == MEMORY_TEXT_MAX_CHARS
    assert set(similar_item(view, 0.5)) == {"doc", "score", "vector_score", "keyword_score", "postmortem_url"}


@pytest.mark.parametrize("url, ok", [
    ("", True), ("https://hooks.example.invalid/x", True), ("https://h.test:8443/x?y=1", True),
    ("http://localhost:5678/webhook", True), ("http://127.0.0.1/x", True), ("http://[::1]:9000/x", True),
    ("http://example.com/x", False), ("ftp://h.test/x", False), ("https://user:pw@h.test/x", False),
    ("https://h.test:99999/", False), ("not a url", False), ("https://" + "a" * 3000 + ".test", False)])
def test_validate_webhook_url(url, ok):
    assert (validate_webhook_url(url) == "") is ok


def test_the_alerts_view_shows_the_host_only():
    view = alerts_config_view(True, "warn", "https://user:pw@hooks.example.invalid:8443/a/SECRET?t=1", True)
    assert view == {"enabled": True, "min_severity": "warn", "webhook_host": "hooks.example.invalid:8443",
                    "secret_set": True}
    assert webhook_host("") is None


def test_judge_providers_are_in_the_contract_order():
    view = judge_providers_view("fallback", [judge_provider(n, True, "", n == "fallback")
                                             for n in reversed(JUDGE_PROVIDERS)])
    assert [p["name"] for p in view["providers"]] == list(JUDGE_PROVIDERS)
    assert set(view["providers"][0]) == {"name", "configured", "model", "active"}


# ── the mock serves every C2 endpoint ───────────────────────────────────────
SIMILAR_KEYS = {"enabled", "k", "items"}


def test_similar_incidents_for_an_agent(mock):
    body = mock.get("/v1/agents/beta/similar-incidents?k=2").json()
    assert set(body) == SIMILAR_KEYS | {"agent_id"} and body["agent_id"] == "beta" and len(body["items"]) == 2
    item = body["items"][0]
    assert set(item) == {"doc", "score", "vector_score", "keyword_score", "postmortem_url"}
    assert item["postmortem_url"] == "/v1/incidents/1/postmortem"
    assert mock.get("/v1/agents/nobody/similar-incidents").status_code == 404
    assert mock.get("/v1/agents/beta/similar-incidents?k=99").json()["k"] == 10
    assert mock.get("/v1/agents/beta/similar-incidents?k=0").json()["k"] == 1


def test_similar_incidents_for_an_incident_leave_the_incident_out(mock):
    body = mock.get("/v1/incidents/1/similar").json()
    assert set(body) == SIMILAR_KEYS | {"incident_id"} and body["incident_id"] == 1
    assert body["items"] and all(not i["doc"]["doc_id"].startswith(("postmortem:1", "incident:1"))
                                 for i in body["items"])
    assert mock.get("/v1/incidents/999/similar").status_code == 404


def test_memory_off_gives_empty_items(mock):
    mock_api.MEMORY_ON["enabled"] = False
    for path in ("/v1/agents/beta/similar-incidents", "/v1/incidents/1/similar", "/v1/memory/search?q=orders",
                 "/v1/memory/recent"):
        body = mock.get(path).json()
        assert body["enabled"] is False and body["items"] == [], path


def test_judge_providers(mock):
    body = mock.get("/v1/judge/providers").json()
    assert set(body) == {"active", "providers"}
    assert [p["name"] for p in body["providers"]] == list(JUDGE_PROVIDERS)
    assert sum(p["active"] for p in body["providers"]) == 1
    assert next(p for p in body["providers"] if p["active"])["name"] == body["active"]
    assert not re.search(r"key|token|url", json.dumps(body), re.IGNORECASE)


def test_the_alert_config_never_shows_the_url_path_or_the_secret(mock):
    mock_api.ALERT_CONFIG["webhook_url"] = SECRET_URL
    for response in (mock.get("/v1/alerts/config"),
                     mock.put("/v1/alerts/config", json={"enabled": True}),
                     mock.put("/v1/alerts/config", json={"webhook_url": SECRET_URL, "min_severity": "critical"})):
        text = response.text
        assert response.status_code == 200
        assert "SECRET-PATH" not in text and "token=abc" not in text and "services" not in text
        assert set(response.json()) == {"enabled", "min_severity", "webhook_host", "secret_set"}
    assert mock.get("/v1/alerts/config").json() == {"enabled": True, "min_severity": "critical",
                                                    "webhook_host": "hooks.example.invalid", "secret_set": True}


@pytest.mark.parametrize("body", [
    {"webhook_url": "http://example.com/hook"}, {"webhook_url": "https://u:p@h.test/x"}, {"webhook_url": 5},
    {"enabled": "yes"}, {"min_severity": "info"}])
def test_a_bad_alert_config_is_refused_and_changes_nothing(mock, body):
    before = mock.get("/v1/alerts/config").json()
    response = mock.put("/v1/alerts/config", json=body)
    assert response.status_code == 400 and "detail" in response.json()
    assert mock.get("/v1/alerts/config").json() == before


def test_the_test_alert(mock):
    assert mock.post("/v1/alerts/test").json() == {"ok": True, "status": 200, "error": ""}
    mock.put("/v1/alerts/config", json={"webhook_url": ""})
    result = mock.post("/v1/alerts/test").json()
    assert result["ok"] is False and result["status"] is None and "not set up" in result["error"]


def test_memory_search(mock):
    body = mock.get("/v1/memory/search?q=orders api&k=1").json()
    assert set(body) == {"q", "k", "enabled", "items"} and body["k"] == 1 and len(body["items"]) == 1
    assert mock.get("/v1/memory/search?q=").status_code == 400
    assert mock.get("/v1/memory/search?q=" + "x" * 501).status_code == 400
    assert mock.get("/v1/memory/search?q=zzzz-nothing").json()["items"] == []


def test_memory_recent(mock):
    body = mock.get("/v1/memory/recent?limit=2").json()
    assert set(body) == {"limit", "enabled", "items"} and body["limit"] == 2 and len(body["items"]) == 2
    dates = [d["created_at"] for d in mock.get("/v1/memory/recent").json()["items"]]
    assert dates == sorted(dates, reverse=True)
    assert mock.get("/v1/memory/recent?limit=1000").json()["limit"] == 100


def test_mock_verdicts_carry_the_c3_fields(mock):
    verdict = mock.get("/v1/verdicts").json()["items"][0]
    assert verdict["provider"] == "claude"
    assert verdict["similar_incidents"] and set(verdict["similar_incidents"][0]) == {"doc_id", "score", "fix"}


# ── §7: the MCP tool count ──────────────────────────────────────────────────
def test_the_mcp_contract_lists_18_tools():
    doc = (REPO / "docs" / "CONTRACTS.md").read_text(encoding="utf-8")
    section = doc[doc.index("## 7. MCP server"):doc.index("## 8.")]
    table = [line for line in section.splitlines() if line.startswith("| `")]
    names = [name for line in table for name in re.findall(r"`([a-z_]+)`", line.split("|")[1])]
    assert len(names) == len(set(names)) == 18, names
    assert "find_similar_incidents" in names and "**18 tools**" in section
