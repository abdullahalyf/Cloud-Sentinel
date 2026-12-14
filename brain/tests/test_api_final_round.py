"""TM-4: the final-round API endpoints (CONTRACTS §12 C2). No network."""
import json
import time
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

import httpx

from brain import similar as brain_similar
from brain.api import create_app
from shared.contracts import AlertRow, JUDGE_PROVIDERS
from shared.mocks import mock_api
from telemetry.memory import MemoryDoc, MemoryMatch

SECRETS = {"anthropic_api_key": "FAKEKEY-claude", "gemini_api_key": "FAKEKEY-gemini",
           "openai_compat_api_key": "FAKEKEY-compat", "openai_compat_base_url": "https://llm.test/v1/secret-path",
           "openai_compat_model": "some-model", "ollama_url": "http://ollama.test:1234"}


REAL_OLLAMA_PROBE = brain_similar._probe_ollama   # kept before the fixture below replaces it


@pytest.fixture(autouse=True)
def ollama_check(monkeypatch):
    """No test asks a real Ollama server. `state["up"]` is what the check answers; `state["calls"]` counts it."""
    state = {"up": True, "calls": []}

    def probe(url):
        state["calls"].append(url)
        return state["up"]

    brain_similar._ollama_seen.clear()
    monkeypatch.setattr(brain_similar, "_probe_ollama", probe)
    yield state
    brain_similar._ollama_seen.clear()


def match(doc_id, score=0.9, pattern="semantic_loop"):
    doc = MemoryDoc(doc_id, "incident", "beta", pattern, "symptoms", "cancel the order", "healed",
                    "2026-12-01T00:00:00Z")
    return MemoryMatch(doc, score, 0.5, 0.5)


@pytest.fixture
def memory(monkeypatch):
    """Replace the incident memory search; returns the calls and lets a test set the matches."""
    import telemetry.memory

    state = {"calls": [], "matches": [match("postmortem:77"), match("demo:shopbd:a", 0.8),
                                      match("demo:shopbd:b", 0.7), match("demo:shopbd:c", 0.6)]}

    def search(query, k, *, pattern=None, exclude_doc_ids=None):
        state["calls"].append({"query": query, "k": k, "pattern": pattern, "exclude": set(exclude_doc_ids or ())})
        return [m for m in state["matches"] if m.doc.doc_id not in (exclude_doc_ids or ())][:k]

    monkeypatch.setattr(telemetry.memory, "search_similar", search)
    return state


def client(sim, cfg, judge="fallback", **changes):
    return TestClient(create_app(sim.store, sim.policy, replace(cfg, **changes), "fake", judge))


@pytest.fixture
def looping(sim):
    """beta is looping; the brain has raised alerts and judged it. The API reads the last minute
    by the wall clock, like the real brain, so the virtual clock starts just before now."""
    sim.now = time.time() - 30
    sim.fleet.go_rogue("beta", "paraphrase_loop", sim.now)
    sim.run(30)
    return sim


def incident_of(sim, agent="beta") -> int:
    return int(next(a for a in reversed(sim.store.recent_alerts(100)) if a["agent_id"] == agent)["id"])


# ── similar incidents of an agent ───────────────────────────────────────────
def test_similar_incidents_for_an_agent_use_the_judges_search(looping, cfg, memory):
    body = client(looping, cfg, memory_enabled=True).get("/v1/agents/beta/similar-incidents").json()
    assert set(body) == {"agent_id", "enabled", "k", "items"}
    assert (body["agent_id"], body["enabled"], body["k"], len(body["items"])) == ("beta", True, 3, 3)
    assert body["items"][0]["postmortem_url"] == "/v1/incidents/77/postmortem"
    assert body["items"][1]["postmortem_url"] is None
    call = memory["calls"][0]
    assert call["pattern"] in ("infinite_loop", "semantic_loop") and "4471" in call["query"]


def test_a_stopped_agent_with_no_new_spans_uses_its_latest_alert(sim, cfg, memory):
    sim.run(3)
    sim.store.insert_alert(AlertRow("gamma", "critical", "token_rate_hard", "80,816 tokens/min"))
    row = next(a for a in sim.store.list_agents() if a["agent_id"] == "gamma")
    sim.store._exec("delete from spans where agent_id=?", ("gamma",))
    sim.store._exec("update agents set state='killed' where agent_id=?", (row["agent_id"],))
    client(sim, cfg, memory_enabled=True).get("/v1/agents/gamma/similar-incidents")
    assert memory["calls"][0]["pattern"] == "token_spike" and "80,816 tokens/min" in memory["calls"][0]["query"]


@pytest.mark.parametrize("asked, used", [(0, 1), (-3, 1), (1, 1), (10, 10), (500, 10)])
def test_k_is_limited_to_1_to_10(looping, cfg, memory, asked, used):
    c = client(looping, cfg, memory_enabled=True)
    for path in ("/v1/agents/beta/similar-incidents", f"/v1/incidents/{incident_of(looping)}/similar"):
        body = c.get(f"{path}?k={asked}").json()
        assert body["k"] == used and len(body["items"]) <= used, path


def test_k_that_is_not_a_number_is_a_400(looping, cfg, memory):
    assert client(looping, cfg).get("/v1/agents/beta/similar-incidents?k=abc").status_code == 400


def test_memory_off_gives_empty_items_and_never_searches(looping, cfg, memory):
    c = client(looping, cfg, memory_enabled=False)
    for path in ("/v1/agents/beta/similar-incidents", f"/v1/incidents/{incident_of(looping)}/similar"):
        body = c.get(path).json()
        assert body["enabled"] is False and body["items"] == [], path
    assert memory["calls"] == []


def test_no_match_and_a_failing_search_give_empty_items(looping, cfg, memory, monkeypatch):
    memory["matches"] = []
    c = client(looping, cfg, memory_enabled=True)
    assert c.get("/v1/agents/beta/similar-incidents").json()["items"] == []
    import telemetry.memory

    monkeypatch.setattr(telemetry.memory, "search_similar", lambda *a, **k: 1 / 0)
    response = c.get("/v1/agents/beta/similar-incidents")
    assert response.status_code == 200 and response.json()["items"] == []


def test_an_unhealthy_agent_does_not_match_its_own_current_incident(looping, cfg, memory):
    alert = next(a for a in looping.store.recent_alerts(100) if a["agent_id"] == "beta")
    verdict = looping.store.recent_verdicts(limit=1, agent_id="beta")[0]
    own = [f"verdict:{verdict['id']}", f"incident:{alert['id']}", f"postmortem:{alert['id']}#1"]
    memory["matches"] = [match(i) for i in own] + [match("verdict:99999"), match("demo:shopbd:a")]
    body = client(looping, cfg, memory_enabled=True).get("/v1/agents/beta/similar-incidents?k=10").json()
    # equal scores: since TJ-F1 a semantic loop also searches infinite_loop, and ties are then sorted by id
    assert sorted(i["doc"]["doc_id"] for i in body["items"]) == ["demo:shopbd:a", "verdict:99999"]


def test_a_healthy_agent_excludes_nothing(sim, cfg, memory):
    sim.now = time.time() - 5
    sim.run(3)
    client(sim, cfg, memory_enabled=True).get("/v1/agents/alpha/similar-incidents")
    assert memory["calls"][-1]["exclude"] == set()


# ── similar incidents of an incident ────────────────────────────────────────
def test_an_incident_never_matches_itself(looping, cfg, memory):
    incident = incident_of(looping)
    c = client(looping, cfg, memory_enabled=True)
    verdict_ref = next(e["ref"] for e in c.get(f"/v1/incidents/{incident}/postmortem").json()["timeline"]
                       if e["kind"] == "verdict")
    own = [f"postmortem:{incident}", f"postmortem:{incident}#0", f"postmortem:{incident}#7",
           f"incident:{incident}", f"verdict:{verdict_ref}"]
    memory["matches"] = [match(i) for i in own] + [match("demo:shopbd:a")]
    body = c.get(f"/v1/incidents/{incident}/similar?k=10").json()
    assert set(body) == {"incident_id", "enabled", "k", "items"} and body["incident_id"] == incident
    assert [i["doc"]["doc_id"] for i in body["items"]] == ["demo:shopbd:a"]
    assert set(own) <= memory["calls"][-1]["exclude"]
    assert "4471" in memory["calls"][-1]["query"]   # the prompts of the evidence spans


def test_an_unfiltered_store_answer_is_still_filtered(looping, cfg, monkeypatch):
    """Even a search that ignores the exclusions cannot put the incident in its own list."""
    import telemetry.memory

    incident = incident_of(looping)
    monkeypatch.setattr(telemetry.memory, "search_similar",
                        lambda *a, **k: [match(f"incident:{incident}"), match("demo:shopbd:a")])
    body = client(looping, cfg, memory_enabled=True).get(f"/v1/incidents/{incident}/similar").json()
    assert [i["doc"]["doc_id"] for i in body["items"]] == ["demo:shopbd:a"]


def test_unknown_ids_are_404(looping, cfg, memory):
    c = client(looping, cfg, memory_enabled=True)
    assert c.get("/v1/agents/nobody/similar-incidents").status_code == 404
    assert c.get("/v1/incidents/999999/similar").status_code == 404


# ── TJ-F4 (QA DQA-06): Agent Detail and Replay agree for a stopped agent ────
@pytest.fixture
def by_pattern(monkeypatch):
    """A memory whose answer depends on the searched pattern, so a different search shows at once."""
    import telemetry.memory

    def search(query, k, *, pattern=None, exclude_doc_ids=None):
        return [m for m in (match(f"demo:shopbd:{pattern}-{n}", 0.9 - n / 10, pattern) for n in range(3))
                if m.doc.doc_id not in (exclude_doc_ids or ())][:k]

    monkeypatch.setattr(telemetry.memory, "search_similar", search)


def ids(response) -> list[str]:
    return [i["doc"]["doc_id"] for i in response.json()["items"]]


def test_a_paused_agent_matches_what_replay_matches_now_and_later(looping, cfg, by_pattern, monkeypatch):
    c = client(looping, cfg, memory_enabled=True)
    assert next(a for a in c.get("/v1/fleet").json()["agents"] if a["agent_id"] == "beta")["state"] == "paused"
    alert = brain_similar._current_incident_alert(looping.store, "beta")
    replay = ids(c.get(f"/v1/incidents/{alert['id']}/similar?k=3"))
    assert replay
    real_time = time.time
    # right after the pause, while the last spans are still in the live window, and long after
    for later in (0, 30, 59, 61, 600):
        monkeypatch.setattr(brain_similar.time, "time", lambda: real_time() + later)
        for _ in range(5):
            assert ids(c.get("/v1/agents/beta/similar-incidents?k=3")) == replay, later


@pytest.mark.parametrize("live_rules", [["loop_semantic"], []],
                         ids=["right-after-the-pause", "after-the-spans-aged-out"])
@pytest.mark.parametrize("state", ["paused", "killed"])
def test_the_recorded_incident_wins_over_the_live_window(sim, cfg, by_pattern, monkeypatch, state, live_rules):
    """The measured DQA-06 case: the recorded alert is tool_cycle, but for about 60 s the live
    window still says loop_semantic, which searches another pattern than Replay does."""
    sim.store.insert_alert(AlertRow("beta", "warning", "tool_cycle", "orders_api in a cycle"))

    def live(_snapshot, _cfg):
        finding = brain_similar.Finding()
        for rule in live_rules:
            finding.add(brain_similar.Level.SUSPICIOUS, rule, rule)
        return finding

    monkeypatch.setattr(brain_similar, "evaluate", live)
    on = replace(cfg, memory_enabled=True)
    view = {"agent_id": "beta", "state": state, "budget_usd": 1.0, "memory_pct": 0}
    alert = brain_similar._current_incident_alert(sim.store, "beta")
    replay = brain_similar.for_incident(sim.store, on, int(alert["id"]), 3)["items"]
    detail = brain_similar.for_agent(sim.store, sim.policy, on, view, 3)["items"]
    assert [i["doc"]["doc_id"] for i in replay] == [f"demo:shopbd:infinite_loop-{n}" for n in range(3)]
    assert detail == replay


def test_reading_a_stopped_agents_page_writes_nothing_to_memory(looping, cfg, by_pattern, monkeypatch):
    from brain import postmortem

    asked = []
    monkeypatch.setattr(postmortem.memory_hooks, "request_postmortem", lambda *a, **k: asked.append(a))
    assert client(looping, cfg, memory_enabled=True).get("/v1/agents/beta/similar-incidents").status_code == 200
    assert asked == []


def test_a_running_agent_is_still_judged_from_its_live_window(looping, cfg, by_pattern, monkeypatch):
    def never(*_, **__):
        raise AssertionError("a running agent has no recorded incident to search")

    monkeypatch.setattr(brain_similar.brain_postmortem, "build_postmortem", never)
    view = {"agent_id": "beta", "state": "suspicious", "budget_usd": 1.0, "memory_pct": 0}
    body = brain_similar.for_agent(looping.store, looping.policy, replace(cfg, memory_enabled=True), view, 3)
    assert body["enabled"] and body["items"]


def test_a_stopped_agent_without_an_alert_falls_back_to_the_live_window(sim, cfg, by_pattern):
    view = {"agent_id": "alpha", "state": "paused", "budget_usd": 1.0, "memory_pct": 0}
    body = brain_similar.for_agent(sim.store, sim.policy, replace(cfg, memory_enabled=True), view, 3)
    assert body["enabled"] and body["agent_id"] == "alpha"


def test_the_current_incident_starts_at_its_first_alert():
    """The same grouping as Replay: alerts of one agent with no gap over 60 s are one incident."""
    class Store:
        def recent_alerts(self, limit=200):   # newest first, like the real store
            rows = [(5, "beta", 400), (4, "alpha", 399), (3, "beta", 360), (2, "beta", 300), (1, "beta", 100)]
            return [{"id": i, "agent_id": a, "created_at": float(t)} for i, a, t in rows]

    assert brain_similar._current_incident_alert(Store(), "beta")["id"] == 2   # 400, 360, 300; 100 is older
    assert brain_similar._current_incident_alert(Store(), "alpha")["id"] == 4
    assert brain_similar._current_incident_alert(Store(), "gamma") is None


# ── judge providers ─────────────────────────────────────────────────────────
def test_judge_providers_say_what_is_configured(sim, cfg):
    body = client(sim, cfg).get("/v1/judge/providers").json()
    assert [p["name"] for p in body["providers"]] == list(JUDGE_PROVIDERS) and body["active"] == "fallback"
    configured = {p["name"]: p["configured"] for p in body["providers"]}
    assert configured["fallback"] and not configured["claude"] and not configured["gemini"]


def test_judge_providers_never_show_a_key_or_url(sim, cfg):
    response = client(sim, cfg, judge="openai_compat", **SECRETS).get("/v1/judge/providers")
    text = response.text
    assert "FAKEKEY" not in text and "secret-path" not in text and "ollama.test" not in text
    body = response.json()
    assert all(p["configured"] for p in body["providers"])
    assert [p["name"] for p in body["providers"] if p["active"]] == ["openai_compat"] == [body["active"]]
    assert next(p for p in body["providers"] if p["name"] == "openai_compat")["model"] == "some-model"


def test_openai_compat_needs_all_three_settings(sim, cfg):
    body = client(sim, cfg, **{**SECRETS, "openai_compat_model": ""}).get("/v1/judge/providers").json()
    assert not next(p for p in body["providers"] if p["name"] == "openai_compat")["configured"]


def test_ollama_is_not_configured_when_the_server_does_not_answer(sim, cfg, ollama_check):
    ollama_check["up"] = False
    response = client(sim, cfg, judge="ollama", **SECRETS).get("/v1/judge/providers")
    assert response.status_code == 200
    by_name = {p["name"]: p for p in response.json()["providers"]}
    assert not by_name["ollama"]["configured"] and by_name["ollama"]["active"]   # still the chosen judge
    assert by_name["ollama"]["model"] == cfg.ollama_model
    assert by_name["claude"]["configured"] and by_name["openai_compat"]["configured"]   # others as before
    assert "ollama.test" not in response.text
    ollama_check["up"] = True
    brain_similar._ollama_seen.clear()
    again = client(sim, cfg, **SECRETS).get("/v1/judge/providers").json()["providers"]
    assert next(p for p in again if p["name"] == "ollama")["configured"]


def test_the_ollama_check_is_asked_once_in_a_few_seconds(monkeypatch, ollama_check):
    now = [1000.0]
    monkeypatch.setattr(brain_similar.time, "monotonic", lambda: now[0])
    ollama_check["up"] = False
    assert not brain_similar.ollama_answers("http://x.test") and not brain_similar.ollama_answers("http://x.test")
    assert ollama_check["calls"] == ["http://x.test"]            # a failure is remembered too
    ollama_check["up"] = True
    now[0] += brain_similar.OLLAMA_CHECK_CACHE_SECONDS - 0.1
    assert not brain_similar.ollama_answers("http://x.test")     # still the old answer
    now[0] += 0.2
    assert brain_similar.ollama_answers("http://x.test") and len(ollama_check["calls"]) == 2


@pytest.mark.parametrize("reply, answered", [
    (httpx.Response(200, json={"models": []}), True),
    (httpx.Response(500), False), (httpx.Response(404), False),
    (httpx.ConnectError("refused"), False), (httpx.ReadTimeout("slow"), False)])
def test_the_real_ollama_probe_reads_api_tags_with_a_short_timeout(monkeypatch, reply, answered):
    seen = []

    def handler(request):
        seen.append(request)
        if isinstance(reply, Exception):
            raise reply
        return reply

    real_client = httpx.Client
    monkeypatch.setattr(brain_similar.httpx, "Client",
                        lambda **kw: real_client(**kw, transport=httpx.MockTransport(handler)))
    assert REAL_OLLAMA_PROBE("http://ollama.test:1234") is answered
    assert seen[0].url.path == "/api/tags" and seen[0].method == "GET"
    assert seen[0].extensions["timeout"]["read"] == brain_similar.OLLAMA_CHECK_TIMEOUT_SECONDS <= 0.5


def test_a_bad_ollama_url_is_just_not_configured():
    assert REAL_OLLAMA_PROBE("not a url") is False and REAL_OLLAMA_PROBE("") is False


# ── auth and mock parity ────────────────────────────────────────────────────
PATHS = ["/v1/agents/beta/similar-incidents", "/v1/incidents/1/similar", "/v1/judge/providers"]


@pytest.mark.parametrize("path", PATHS)
def test_the_token_is_required(looping, cfg, memory, path):
    c = client(looping, cfg, api_token="right-token")
    assert c.get(path).status_code == 401
    assert c.get(path, headers={"X-CS-Token": "wrong"}).status_code == 401
    assert c.get(path, headers={"X-CS-Token": "right-token"}).status_code in (200, 404)


def test_the_real_and_mock_answers_have_the_same_shapes(looping, cfg, memory):
    mock_api.seed()
    real, mock = client(looping, cfg, memory_enabled=True), TestClient(mock_api.app)
    incident = incident_of(looping)
    for real_path, mock_path in [("/v1/agents/beta/similar-incidents", "/v1/agents/beta/similar-incidents"),
                                 (f"/v1/incidents/{incident}/similar", "/v1/incidents/1/similar"),
                                 ("/v1/judge/providers", "/v1/judge/providers")]:
        r, m = real.get(real_path).json(), mock.get(mock_path).json()
        assert set(r) == set(m), real_path
        for key in ("items", "providers"):
            if r.get(key):
                assert set(r[key][0]) == set(m[key][0]), (real_path, key)
        if r.get("items"):
            assert set(r["items"][0]["doc"]) == set(m["items"][0]["doc"])
    json.dumps(r)


# ── alert settings (Fojle's emitter does the delivery) ──────────────────────
HOOK = "https://hooks.example.invalid/services/T000/SECRET-PATH?token=abc"
ALERTS = {"alerts_enabled": False, "alert_min_severity": "warn", "webhook_url": HOOK,
          "webhook_secret": "FAKEKEY-webhook-secret"}


class FakeEmitter:
    """configure() and send_test() like integrations/alerts/emitter.py, without a network."""

    def __init__(self, result=None, error=None):
        self.configured, self.tests = [], []
        self.result = result if result is not None else {"ok": True, "status": 200, "error": ""}
        self.error = error

    def configure(self, enabled=None, webhook_url=None, min_severity=None):
        if self.error:
            raise self.error
        self.configured.append({k: v for k, v in (("enabled", enabled), ("webhook_url", webhook_url),
                                                  ("min_severity", min_severity)) if v is not None})

    def send_test(self, timeout=3.0):
        self.tests.append(timeout)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def alerts_client(sim, cfg, emitter, **changes):
    return TestClient(create_app(sim.store, sim.policy, replace(cfg, **{**ALERTS, **changes}), "fake", "fallback",
                                 alert_emitter=emitter))


def assert_masked(response):
    text = response.text
    assert "SECRET-PATH" not in text and "token=abc" not in text and "services" not in text, text
    assert "FAKEKEY" not in text, text


def test_the_alert_config_shows_the_host_only(sim, cfg):
    response = alerts_client(sim, cfg, FakeEmitter()).get("/v1/alerts/config")
    assert_masked(response)
    assert response.json() == {"enabled": False, "min_severity": "warn", "webhook_host": "hooks.example.invalid",
                               "secret_set": True}


def test_no_webhook_and_no_secret(sim, cfg):
    body = alerts_client(sim, cfg, FakeEmitter(), webhook_url="", webhook_secret="").get("/v1/alerts/config").json()
    assert (body["webhook_host"], body["secret_set"]) == (None, False)


def test_a_put_changes_the_emitter_and_answers_masked(sim, cfg):
    fake = FakeEmitter()
    c = alerts_client(sim, cfg, fake)
    new = "https://other.example.invalid:8443/hook/ANOTHER-SECRET"
    response = c.put("/v1/alerts/config", json={"enabled": True, "min_severity": "critical", "webhook_url": f" {new} "})
    assert response.status_code == 200 and "ANOTHER-SECRET" not in response.text
    assert fake.configured == [{"enabled": True, "min_severity": "critical", "webhook_url": new}]
    assert c.get("/v1/alerts/config").json() == {"enabled": True, "min_severity": "critical",
                                                 "webhook_host": "other.example.invalid:8443", "secret_set": True}


def test_a_put_of_one_field_keeps_the_others(sim, cfg):
    fake = FakeEmitter()
    c = alerts_client(sim, cfg, fake)
    assert c.put("/v1/alerts/config", json={"enabled": True}).json()["webhook_host"] == "hooks.example.invalid"
    assert fake.configured == [{"enabled": True}]
    assert c.put("/v1/alerts/config", json={"webhook_url": ""}).json()["webhook_host"] is None   # "" turns it off
    assert c.put("/v1/alerts/config", json={"secret": "x", "other": 1}).status_code == 200      # other keys: ignored
    assert len(fake.configured) == 2


@pytest.mark.parametrize("body", [
    {"webhook_url": "http://example.com/hook"}, {"webhook_url": "https://u:p@h.test/x"}, {"webhook_url": 5},
    {"webhook_url": "ftp://h.test/x"}, {"webhook_url": "https://" + "a" * 3000 + ".test"},
    {"enabled": "yes"}, {"enabled": 1}, {"min_severity": "info"}, {"min_severity": ["warn"]},
    {"enabled": True, "webhook_url": "http://example.com/hook"}, [1, 2], "text", None])
def test_a_bad_alert_config_is_a_400_and_changes_nothing(sim, cfg, body):
    fake = FakeEmitter()
    c = alerts_client(sim, cfg, fake)
    before = c.get("/v1/alerts/config").json()
    response = c.put("/v1/alerts/config", json=body)
    assert response.status_code == 400 and response.json()["detail"], response.text
    assert fake.configured == [] and c.get("/v1/alerts/config").json() == before
    assert_masked(response)


def test_a_body_that_is_not_json_is_a_400(sim, cfg):
    response = alerts_client(sim, cfg, FakeEmitter()).put(
        "/v1/alerts/config", content=b"{not json", headers={"Content-Type": "application/json"})
    assert response.status_code == 400


def test_an_emitter_that_refuses_is_a_400_and_changes_nothing(sim, cfg):
    c = alerts_client(sim, cfg, FakeEmitter(error=ValueError("min_severity must be warn or critical")))
    response = c.put("/v1/alerts/config", json={"enabled": True})
    assert response.status_code == 400 and "warn or critical" in response.json()["detail"]
    assert c.get("/v1/alerts/config").json()["enabled"] is False


def test_the_test_alert_goes_through_the_emitter_with_a_short_timeout(sim, cfg):
    fake = FakeEmitter()
    response = alerts_client(sim, cfg, fake).post("/v1/alerts/test")
    assert response.json() == {"ok": True, "status": 200, "error": ""} and fake.tests == [3.0]


@pytest.mark.parametrize("result, expected", [
    ({"ok": False, "status": 500, "error": "Webhook returned an unsuccessful HTTP status"},
     {"ok": False, "status": 500, "error": "Webhook returned an unsuccessful HTTP status"}),
    ({"ok": False, "status": None, "error": "Webhook request timed out"},
     {"ok": False, "status": None, "error": "Webhook request timed out"}),
    ({"ok": False, "status": None, "error": f"could not reach {HOOK}"},
     {"ok": False, "status": None, "error": "the test alert could not be sent"}),
    ({"ok": False, "status": None, "error": "bad /services/T000/SECRET-PATH"},
     {"ok": False, "status": None, "error": "the test alert could not be sent"}),
    ({"ok": False, "status": None, "error": "signed with FAKEKEY-webhook-secret"},
     {"ok": False, "status": None, "error": "the test alert could not be sent"}),
    ({"ok": True, "status": True}, {"ok": True, "status": None, "error": ""}),
    ("not a dict", {"ok": False, "status": None, "error": ""}),
    (RuntimeError(f"boom {HOOK}"), {"ok": False, "status": None, "error": "the test alert could not be sent"})])
def test_the_test_result_never_shows_the_url_or_the_secret(sim, cfg, result, expected):
    response = alerts_client(sim, cfg, FakeEmitter(result=result)).post("/v1/alerts/test")
    assert response.status_code == 200 and response.json() == expected
    assert_masked(response)


def test_without_the_emitter_functions_put_and_test_are_501(sim, cfg):
    c = alerts_client(sim, cfg, object())
    assert c.get("/v1/alerts/config").status_code == 200
    assert c.put("/v1/alerts/config", json={}).status_code == 200    # nothing to change
    for response in (c.put("/v1/alerts/config", json={"enabled": True}), c.post("/v1/alerts/test")):
        assert response.status_code == 501 and "not installed" in response.json()["detail"]
    assert c.get("/v1/alerts/config").json()["enabled"] is False


def test_a_missing_alerts_module_is_501(sim, cfg, monkeypatch):
    import brain.alert_settings as alert_settings

    monkeypatch.setattr(alert_settings, "_load_emitter", lambda: None)
    c = alerts_client(sim, cfg, None)
    assert c.post("/v1/alerts/test").status_code == 501


@pytest.mark.parametrize("method, path", [("get", "/v1/alerts/config"), ("put", "/v1/alerts/config"),
                                          ("post", "/v1/alerts/test")])
def test_the_alert_endpoints_need_the_token(sim, cfg, method, path):
    fake = FakeEmitter()
    c = alerts_client(sim, cfg, fake, api_token="right-token")
    kwargs = {"json": {"enabled": True}} if method == "put" else {}
    assert getattr(c, method)(path, **kwargs).status_code == 401
    assert getattr(c, method)(path, headers={"X-CS-Token": "wrong"}, **kwargs).status_code == 401
    assert fake.configured == [] and fake.tests == []
    assert getattr(c, method)(path, headers={"X-CS-Token": "right-token"}, **kwargs).status_code == 200


def test_the_real_and_mock_alert_answers_have_the_same_shapes(sim, cfg):
    mock_api.seed()
    real, mock = alerts_client(sim, cfg, FakeEmitter()), TestClient(mock_api.app)
    for method, path, body in [("get", "/v1/alerts/config", None), ("put", "/v1/alerts/config", {"enabled": True}),
                               ("post", "/v1/alerts/test", None)]:
        kwargs = {"json": body} if body is not None else {}
        r, m = getattr(real, method)(path, **kwargs), getattr(mock, method)(path, **kwargs)
        assert r.status_code == m.status_code == 200 and set(r.json()) == set(m.json()), path
    bad = {"webhook_url": "http://example.com/hook"}
    assert real.put("/v1/alerts/config", json=bad).status_code == mock.put("/v1/alerts/config", json=bad).status_code
    mock_api.seed()


def test_with_fojles_real_emitter_a_put_changes_delivery_and_the_test_is_signed(sim, cfg, monkeypatch):
    """The real integrations/alerts/emitter.py, with its HTTP call replaced (no network)."""
    import hashlib
    import hmac

    from integrations.alerts import emitter

    monkeypatch.setattr(emitter, "_overrides", {})   # a fresh override, put back after the test
    monkeypatch.setattr(emitter, "settings", replace(emitter.settings, **ALERTS))
    sent = []

    class Reply:
        status_code = 204

    def post(url, content, headers, timeout, follow_redirects):
        sent.append({"url": url, "body": content, "headers": headers, "timeout": timeout})
        return Reply()

    monkeypatch.setattr(emitter.httpx, "post", post)
    c = alerts_client(sim, cfg, emitter)
    new = "https://other.example.invalid/hook/ANOTHER-SECRET"
    assert c.put("/v1/alerts/config", json={"webhook_url": new, "min_severity": "critical"}).status_code == 200
    assert emitter._configuration()[1:3] == (new, "critical")
    result = c.post("/v1/alerts/test")
    assert result.json() == {"ok": True, "status": 204, "error": ""}   # sent although alerts are disabled
    assert_masked(result)
    assert len(sent) == 1 and sent[0]["url"] == new and sent[0]["timeout"] == 3.0
    signature = hmac.new(b"FAKEKEY-webhook-secret", sent[0]["body"], hashlib.sha256).hexdigest()
    assert sent[0]["headers"]["X-CS-Signature"] == signature
    assert c.put("/v1/alerts/config", json={"webhook_url": "http://example.com/x"}).status_code == 400
    assert emitter._configuration()[1] == new


# ── C3: verdict fields ──────────────────────────────────────────────────────
C3 = ("provider", "similar_incidents")


def test_the_engine_saves_the_provider_on_its_verdicts(looping):
    verdict = looping.store.recent_verdicts(limit=1, agent_id="beta")[0]
    assert verdict["provider"] == "fallback"
    assert "similar_incidents" not in verdict   # memory is off in this test


def test_with_memory_on_the_free_demo_verdict_shows_seen_before(cfg, memory):
    """TJ-F1: JUDGE_PROVIDER=fallback + CS_MEMORY_ENABLED=true (the Render demo). The saved PAUSE
    verdict and /v1/verdicts carry the matches; the decision is what the fallback decides anyway."""
    from brain.tests.conftest import Sim

    memory["matches"] = [match("demo:shopbd:orders-loop-02", 0.95, "infinite_loop"),
                         match("demo:shopbd:orders-loop-04", 0.9, "infinite_loop")]
    runs = {}
    for memory_on in (False, True):
        sim = Sim(replace(cfg, memory_enabled=memory_on))
        sim.now = time.time() - 30
        sim.fleet.go_rogue("beta", "paraphrase_loop", sim.now)
        sim.run(30)
        runs[memory_on] = sim
    off = runs[False].store.recent_verdicts(limit=1, agent_id="beta")[0]
    on = runs[True].store.recent_verdicts(limit=1, agent_id="beta")[0]
    assert "similar_incidents" not in off
    assert [m["doc_id"] for m in on["similar_incidents"]] == ["demo:shopbd:orders-loop-02",
                                                               "demo:shopbd:orders-loop-04"]
    assert all(call["exclude"] == set() for call in memory["calls"])
    same = ("source", "provider", "action", "confidence", "pattern", "reason", "suggested_fix")
    assert {k: on[k] for k in same} == {k: off[k] for k in same}
    shown = client(runs[True], cfg).get("/v1/verdicts").json()["items"]
    assert next(v for v in shown if v["agent_id"] == "beta")["similar_incidents"] == on["similar_incidents"]


def test_the_engine_saves_what_the_llm_judge_read(sim, cfg, monkeypatch):
    from brain.judge import Verdict

    read = [{"doc_id": "demo:shopbd:a", "score": 0.82, "fix": "cancel the order"}]
    answer = Verdict("PAUSE", 0.9, "semantic_loop", "loop", source="claude", provider="claude",
                     similar_incidents=read)
    monkeypatch.setattr(sim.engine.judge, "judge", lambda ctx, *a, **k: answer)
    sim.now = time.time() - 30
    sim.fleet.go_rogue("beta", "paraphrase_loop", sim.now)
    sim.run(30)
    c = client(sim, cfg)
    for body in (c.get("/v1/verdicts").json()["items"], c.get("/v1/agents/beta").json()["verdicts"],
                 [c.get("/v1/agents/beta").json()["agent"]["last_verdict"]]):
        verdict = next(v for v in body if v["agent_id"] == "beta")
        assert (verdict["provider"], verdict["similar_incidents"]) == ("claude", read)


class EmptyC3Store:
    """A store that answers like Supabase: the new columns hold "" and [] for older verdicts."""

    def __init__(self, store):
        self._store = store

    def __getattr__(self, name):
        return getattr(self._store, name)

    def recent_verdicts(self, limit=20, agent_id=None):
        rows = self._store.recent_verdicts(limit=limit, agent_id=agent_id)
        return [{**row, "provider": "", "similar_incidents": []} for row in rows]


def test_empty_c3_fields_are_left_out_of_every_answer(looping, cfg):
    c = TestClient(create_app(EmptyC3Store(looping.store), looping.policy, cfg, "fake", "fallback"))
    detail = c.get("/v1/agents/beta").json()
    fleet = c.get("/v1/fleet").json()
    agents = fleet["agents"] if "agents" in fleet else fleet["items"]
    rows = c.get("/v1/verdicts").json()["items"] + detail["verdicts"] + [detail["agent"]["last_verdict"]]
    rows += [a["last_verdict"] for a in agents if a["last_verdict"]]
    with c.websocket_connect("/v1/stream") as ws:
        while True:
            message = ws.receive_json()
            if message["type"] == "verdict":
                rows.append(message["data"])
            if message["type"] == "metric":
                rows += [a["last_verdict"] for a in message["data"] if a["last_verdict"]]
                break
    assert rows and all(not set(C3) & set(row) for row in rows)
    assert all(row["reason"] for row in rows)   # only the empty C3 fields were removed


# ── memory search and recent (read-only, for TM-5) ──────────────────────────
@pytest.fixture
def recent_docs(monkeypatch):
    import telemetry.memory

    calls = []

    def list_recent(limit=20):
        calls.append(limit)
        return [match(f"demo:shopbd:{n}").doc for n in range(150)][:limit]

    monkeypatch.setattr(telemetry.memory, "list_recent", list_recent)
    return calls


def test_memory_search_passes_the_text_and_k(sim, cfg, memory):
    body = client(sim, cfg, memory_enabled=True).get("/v1/memory/search", params={"q": "  orders loop ", "k": 2})
    body = body.json()
    assert set(body) == {"q", "k", "enabled", "items"} and (body["q"], body["k"], body["enabled"]) == \
        ("orders loop", 2, True)
    assert [i["doc"]["doc_id"] for i in body["items"]] == ["postmortem:77", "demo:shopbd:a"]
    assert body["items"][0]["postmortem_url"] == "/v1/incidents/77/postmortem"
    assert memory["calls"] == [{"query": "orders loop", "k": 2, "pattern": None, "exclude": set()}]


@pytest.mark.parametrize("q", [None, "", "   ", "x" * 501])
def test_memory_search_needs_a_short_non_empty_q(sim, cfg, memory, q):
    params = {} if q is None else {"q": q}
    response = client(sim, cfg, memory_enabled=True).get("/v1/memory/search", params=params)
    assert response.status_code == 400 and response.json()["detail"]
    assert memory["calls"] == []


def test_memory_search_limits_k(sim, cfg, memory):
    c = client(sim, cfg, memory_enabled=True)
    assert len(c.get("/v1/memory/search?q=" + "x" * 500 + "&k=99").json()["items"]) <= 10
    assert c.get("/v1/memory/search?q=a+b&k=0").json()["k"] == 1


@pytest.mark.parametrize("asked, used", [(None, 20), (0, 1), (-1, 1), (7, 7), (1000, 100)])
def test_memory_recent_limits_the_limit(sim, cfg, recent_docs, asked, used):
    path = "/v1/memory/recent" + ("" if asked is None else f"?limit={asked}")
    body = client(sim, cfg, memory_enabled=True).get(path).json()
    assert set(body) == {"limit", "enabled", "items"} and (body["limit"], len(body["items"])) == (used, used)
    assert recent_docs == [used] and "embedding" not in body["items"][0]


def test_memory_off_never_reads_the_store(sim, cfg, memory, recent_docs):
    c = client(sim, cfg, memory_enabled=False)
    for path in ("/v1/memory/search?q=orders", "/v1/memory/recent"):
        body = c.get(path).json()
        assert body["enabled"] is False and body["items"] == [], path
    assert memory["calls"] == [] and recent_docs == []


def test_a_failing_memory_store_gives_empty_items_and_hides_the_error(sim, cfg, monkeypatch, caplog):
    import telemetry.memory

    def broken(*args, **kwargs):
        raise RuntimeError("https://db.test/SECRET-PATH FAKEKEY")

    monkeypatch.setattr(telemetry.memory, "search_similar", broken)
    monkeypatch.setattr(telemetry.memory, "list_recent", broken)
    c = client(sim, cfg, memory_enabled=True)
    for path in ("/v1/memory/search?q=orders", "/v1/memory/recent"):
        response = c.get(path)
        assert response.status_code == 200 and response.json()["items"] == [], path
        assert "SECRET-PATH" not in response.text
    assert "SECRET-PATH" not in caplog.text and "FAKEKEY" not in caplog.text


def test_memory_endpoints_read_the_real_sqlite_memory(sim, cfg, monkeypatch):
    """Fojle's real SqliteMemoryStore with the offline hash embedder: no fakes."""
    import telemetry.memory as tm

    live = replace(tm.settings, memory_enabled=True, embed_provider="hash")
    monkeypatch.setattr(tm, "settings", live)
    store = tm.SqliteMemoryStore(sim.store, tm.Embedder())
    monkeypatch.setattr(tm, "get_store", lambda: store)
    for n, day in enumerate(("01", "03", "02")):
        store.index_doc(MemoryDoc(f"demo:{n}", "incident", "beta", "semantic_loop",
                                       "orders api returned 500 and the agent retried", "cancel the order",
                                       "healed", f"2026-12-{day}T00:00:00Z"))
    c = client(sim, cfg, memory_enabled=True)
    assert [d["doc_id"] for d in c.get("/v1/memory/recent").json()["items"]] == ["demo:1", "demo:2", "demo:0"]
    items = c.get("/v1/memory/search", params={"q": "orders api returned 500", "k": 2}).json()["items"]
    assert len(items) == 2 and items[0]["score"] > 0


@pytest.mark.parametrize("path", ["/v1/memory/search?q=orders", "/v1/memory/recent"])
def test_the_memory_endpoints_need_the_token(sim, cfg, memory, recent_docs, path):
    c = client(sim, cfg, memory_enabled=True, api_token="right-token")
    assert c.get(path).status_code == 401
    assert c.get(path, headers={"X-CS-Token": "wrong"}).status_code == 401
    assert memory["calls"] == [] and recent_docs == []
    assert c.get(path, headers={"X-CS-Token": "right-token"}).status_code == 200


def test_memory_and_verdict_shapes_match_the_mock(looping, cfg, memory, recent_docs):
    mock_api.seed()
    real, mock = client(looping, cfg, memory_enabled=True), TestClient(mock_api.app)
    for path in ("/v1/memory/search?q=orders+api", "/v1/memory/recent?limit=2"):
        r, m = real.get(path).json(), mock.get(path).json()
        assert set(r) == set(m) and r["items"] and m["items"], path
        assert set(r["items"][0]) == set(m["items"][0]), path
    real_row = real.get("/v1/verdicts").json()["items"][0]
    mock_row = mock.get("/v1/verdicts").json()["items"][0]
    assert set(real_row) | set(C3) == set(mock_row) | set(C3)


def test_the_public_demo_cannot_change_or_test_alerts(sim, cfg, monkeypatch):
    """CS_PUBLIC_DEMO=1: a visitor may read the alert settings but not point them at another URL."""
    monkeypatch.setenv("CS_PUBLIC_DEMO", "1")
    fake = FakeEmitter()
    c = alerts_client(sim, cfg, fake)
    before = c.get("/v1/alerts/config").json()
    assert c.put("/v1/alerts/config", json={"webhook_url": "http://localhost:8080/x"}).status_code == 403
    assert c.post("/v1/alerts/test").status_code == 403
    assert c.get("/v1/alerts/config").json() == before and fake.configured == []
