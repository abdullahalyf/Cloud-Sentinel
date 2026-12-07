"""Every MCP tool (CONTRACTS §7) works against the mock API and the real API."""
import asyncio
import json
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient
from mcp.server.mcpserver.exceptions import ResourceError

from brain import mcp_server as m
from brain.api import create_app
from shared.contracts import AlertRow
from shared.mocks import mock_api

WRITE_TOOLS = {"pause_agent", "resume_agent", "kill_agent", "set_budget", "edit_memory", "decide_tool_call",
               "decide_heal"}


def _route_to(monkeypatch, app):
    monkeypatch.setattr(m.httpx, "Client", lambda **kw: TestClient(app, headers=kw.get("headers")))


def test_eighteen_tools_with_contract_annotations():
    """CONTRACTS §7 — 18 tools after TM-5 added find_similar_incidents."""
    tools = {t.name: t for t in asyncio.run(m.mcp.list_tools())}
    assert len(tools) == 18
    for name, tool in tools.items():
        assert tool.annotations.destructive_hint == (name in WRITE_TOOLS), name
        assert tool.annotations.read_only_hint == (name not in WRITE_TOOLS), name


@pytest.fixture(params=["mock", "real"])
def api(request, monkeypatch, sim, cfg):
    mock_api.seed()
    if request.param == "mock":
        _route_to(monkeypatch, mock_api.app)
    else:
        sim.fleet.go_rogue("delta", "bad_tool_call", sim.now)
        sim.run(25)
        _route_to(monkeypatch, create_app(sim.store, sim.policy, cfg, "fake", "fallback"))
    yield request.param
    mock_api.seed()


def test_every_tool_round_trips(api):
    agents = m.list_agents()
    assert {a["agent_id"] for a in agents} >= {"alpha", "beta", "delta"}
    assert m.get_agent("beta")["agent"]["agent_id"] == "beta"
    assert "beta" in m.explain_agent("beta")
    for fn in (m.pause_agent, m.resume_agent, m.kill_agent):
        assert fn("alpha", "test")["status"] == "pending"
    assert m.set_budget("alpha", 2.0, "test")["status"] == "pending"
    mem = m.edit_memory("beta", {"order_4471": "cancelled - skip it"}, "test")
    assert mem["edited_by"] == "mcp" and m.get_memory("beta")["content"]["order_4471"].startswith("cancelled")
    pending = m.list_pending_tool_calls()
    assert pending, f"{api}: expected a held refund"
    done = m.decide_tool_call(pending[0]["id"], "deny", "test")
    assert done["decision"] == "deny" and done["decided_by"] == "mcp"
    assert "saved_usd" in m.get_roi_report()
    risk = m.get_tool_risk()
    assert "entries" in risk and "threshold" in risk


def test_the_policy_tools_work(api):
    """A5: get_policy reads the policy in force, validate_policy checks a file's text."""
    policy = m.get_policy()
    assert policy["defaults"]["budget_usd"] == 0.5
    assert policy["last_error"] == ""
    ok = m.validate_policy("defaults:\n  budget_usd: 0.5\ntools:\n  - { match: '*', action: allow }\n")
    assert ok["ok"] is True and ok["errors"] == []
    bad = m.validate_policy("tools:\n  - { match: '*', action: block }\n")
    assert bad["ok"] is False
    assert "tools[0].action: must be one of allow, deny, approval" in bad["errors"]


def test_api_errors_become_readable_tool_errors(api):
    """A bad argument is caught locally (A7) — the message says what is wrong, not a 400."""
    with pytest.raises(m.ToolError, match="budget_usd must be between"):
        m.set_budget("alpha", -1, "bad")


def test_an_api_error_still_becomes_a_readable_error(api):
    """An error from the API itself (the agent does not exist) is still readable."""
    with pytest.raises(m.ToolError, match="not found"):
        m.get_agent("no-such-agent")


# ── TM-5: find_similar_incidents ────────────────────────────────────────────
class FakeApi:
    """Stands in for the API client: remembers each call and answers with a fixed view."""

    def __init__(self):
        self.calls, self.text = [], ""

    def get_text(self, path):
        self.calls.append(path)
        return self.text

    def get(self, path):
        self.calls.append(path)
        return {"enabled": True, "k": 3, "items": []}


@pytest.fixture
def fake_api(monkeypatch):
    from cloudsentinel_mcp import server

    fake = FakeApi()
    monkeypatch.setattr(server, "client", fake)
    return fake


def test_find_similar_incidents_by_agent(fake_api):
    assert m.find_similar_incidents(agent_id="beta") == {"enabled": True, "k": 3, "items": []}
    m.find_similar_incidents(agent_id=" beta ", k=10)
    assert fake_api.calls == ["/v1/agents/beta/similar-incidents?k=3", "/v1/agents/beta/similar-incidents?k=10"]


def test_find_similar_incidents_by_text(fake_api):
    m.find_similar_incidents(text="  orders API 500 & retry?k=99#x ", k=2)
    path = fake_api.calls[0]
    assert path.startswith("/v1/memory/search?")
    # the text stays one value of q: it cannot add parameters or cut the URL short
    assert parse_qs(urlsplit(path).query) == {"q": ["orders API 500 & retry?k=99#x"], "k": ["2"]}


@pytest.mark.parametrize("args, message", [
    ({}, "exactly one"), ({"agent_id": "beta", "text": "loop"}, "exactly one"),
    ({"agent_id": "../fleet"}, "agent_id"), ({"agent_id": "beta/commands"}, "agent_id"),
    ({"text": "   "}, "text must not be empty"), ({"text": "x" * 501}, "at most 500"),
    ({"agent_id": "beta", "k": 0}, "k must be"), ({"text": "loop", "k": 11}, "k must be"),
    ({"text": "loop", "k": True}, "k must be"), ({"text": "loop", "k": 2.5}, "k must be")])
def test_find_similar_incidents_refuses_bad_arguments_before_calling_the_api(fake_api, args, message):
    with pytest.raises(m.ToolError, match=message):
        m.find_similar_incidents(**args)
    assert fake_api.calls == []


def test_find_similar_incidents_is_listed_and_works_in_read_only_mode(fake_api, monkeypatch):
    from cloudsentinel_mcp import server
    from cloudsentinel_mcp.hardening import RateLimiter

    monkeypatch.setattr(server.settings, "readonly", True)
    limiter = RateLimiter(limit=1)
    monkeypatch.setattr(server, "limiter", limiter)
    tools = {t.name: t for t in asyncio.run(m.mcp.list_tools())}
    tool = tools["find_similar_incidents"]
    assert tool.annotations.read_only_hint and not tool.annotations.destructive_hint
    assert set(tools) == m.READ_ONLY_TOOLS   # the write tools are not listed
    assert set(tool.input_schema["properties"]) == {"agent_id", "text", "k"}
    for _ in range(3):   # a read: it spends nothing of the destructive-call limit
        asyncio.run(m.mcp.call_tool("find_similar_incidents", {"text": "orders loop"}))
    assert len(fake_api.calls) == 3 and limiter.remaining() == 1


def test_find_similar_incidents_works_against_the_mock_and_the_real_api(api):
    by_agent = m.find_similar_incidents(agent_id="beta", k=2)
    assert {"agent_id", "enabled", "k", "items"} <= set(by_agent) and by_agent["k"] == 2
    by_text = m.find_similar_incidents(text="orders api loop")
    assert {"q", "enabled", "k", "items"} <= set(by_text) and by_text["q"] == "orders api loop"
    with pytest.raises(m.ToolError, match="not found"):
        m.find_similar_incidents(agent_id="no-such-agent")


# ── TM-5: the postmortem and memory resources ───────────────────────────────
def read(uri: str):
    """What an MCP client gets for this URI: (text, mime type)."""
    contents = list(asyncio.run(m.mcp.read_resource(uri)))
    assert len(contents) == 1
    return contents[0].content, contents[0].mime_type


def test_the_two_new_resources_are_listed():
    assert "memory://recent" in {str(r.uri) for r in asyncio.run(m.mcp.list_resources())}
    templates = {t.uri_template: t for t in asyncio.run(m.mcp.list_resource_templates())}
    assert templates["postmortem://{incident_id}"].mime_type == "text/markdown"


def test_the_resources_call_the_right_api_paths(fake_api):
    fake_api.text = "# Incident 7 - beta looped."
    assert read("postmortem://7") == ("# Incident 7 - beta looped.", "text/markdown")
    text, mime = read("memory://recent")
    assert mime == "application/json" and json.loads(text)["enabled"] is True
    assert fake_api.calls == ["/v1/incidents/7/postmortem.md", "/v1/memory/recent?limit=20"]


@pytest.mark.parametrize("bad", ["abc", "0", "-1", "1.5", "1%3Fx%3D1", "%D9%A1", "99999999999"])
def test_a_bad_incident_id_never_reaches_the_api(fake_api, bad):
    with pytest.raises(ResourceError):
        read(f"postmortem://{bad}")
    assert fake_api.calls == []


def test_the_resources_work_against_the_mock_and_the_real_api(api, sim):
    if api == "real":   # an incident is an alert: raise one to read about
        sim.store.insert_alert(AlertRow("beta", "critical", "exact_repeat", "the same prompt 6 times"))
    incident = 1 if api == "mock" else sim.store.recent_alerts(1)[0]["id"]
    text, _ = read(f"postmortem://{incident}")
    assert text.startswith("#") and str(incident) in text
    recent = json.loads(read("memory://recent")[0])
    assert {"limit", "enabled", "items"} <= set(recent) and recent["limit"] == 20
    with pytest.raises(ResourceError, match="not found"):   # the API's own reason reaches the client
        read("postmortem://999999")
