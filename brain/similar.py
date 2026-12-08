"""
The similar-incident and judge-provider answers of the final-round API (CONTRACTS §12 C2, TM-4).

The search is the judge's own (brain/memory_hint.py), so the dashboard shows what the judge would
find. The API has no access to the engine's windows (it may run next to several workers), so an
agent's current state is rebuilt from the store. Memory off, a failed search or a slow one give no
items.
"""
from __future__ import annotations

import logging
import threading
import time
from dataclasses import replace
from typing import Optional

import httpx

from brain import postmortem as brain_postmortem
from brain.detectors import Finding, Level, evaluate
from brain.judge import JudgeContext
from brain.memory_hint import find_similar
from brain.policy import Policy
from brain.state import LOOP_WINDOW, AgentWindow
from shared.config import Settings
from shared.contracts import (JUDGE_PROVIDERS, judge_provider, judge_providers_view, memory_doc_view,
                              memory_recent_view, memory_search_view, similar_item, similar_view)

log = logging.getLogger("brain.similar")

_SPAN_FETCH_LIMIT = 20_000
# an incident can be stored as several post-mortem chunks: "postmortem:42#0", "#1", ...
_MAX_CHUNKS = 100
# An agent's alerts closer together than this are one incident. The dashboard's Replay groups them
# the same way (dashboard/web/src/utils/incidents.ts, INCIDENT_GAP_MS).
_INCIDENT_GAP_SECONDS = 60.0
# In these states the agent sends no new work: what is wrong with it is the recorded incident.
_STOPPED_STATES = ("paused", "killed")


def _latest_alert(store, agent_id: str) -> Optional[dict]:
    return next((a for a in store.recent_alerts(limit=200) if a.get("agent_id") == agent_id), None)


def _current_incident_alert(store, agent_id: str) -> Optional[dict]:
    """The FIRST alert of the agent's newest incident: the one Replay asks about."""
    alerts = [a for a in store.recent_alerts(limit=200) if a.get("agent_id") == agent_id]   # newest first
    if not alerts:
        return None
    first = alerts[0]
    for older in alerts[1:]:
        gap = brain_postmortem._parse_ts(first.get("created_at")) - brain_postmortem._parse_ts(older.get("created_at"))
        if gap > _INCIDENT_GAP_SECONDS:
            break
        first = older
    return first


def _finding(rules: str, reason: str) -> Finding:
    """A Finding from an alert row: its comma-separated rules and its message."""
    finding = Finding()
    for rule in [r.strip() for r in str(rules or "").split(",") if r.strip()]:
        finding.add(Level.SUSPICIOUS, rule, str(reason or rule))
    return finding


def agent_context(store, policy: Policy, cfg: Settings, view: dict, now: Optional[float] = None) -> JudgeContext:
    """
    What the judge would be asked about this agent now: its recent spans in the same window and the
    detectors on them. A stopped agent sends no more spans, so when the detectors see nothing and
    the agent is not healthy, its latest alert says what was wrong.
    """
    agent_id = view["agent_id"]
    now = time.time() if now is None else now
    window = AgentWindow(agent_id)
    spans = store.recent_spans(minutes=LOOP_WINDOW / 60, agent_id=agent_id)
    for span in sorted(spans, key=lambda s: float(s.get("start_ts") or 0)):
        window.add(span)
    window.set_memory(0.0, float(view.get("memory_pct") or 0))
    snapshot = window.snapshot(now, float(view.get("budget_usd") or policy.budget_for(agent_id, cfg.demo_budget_usd)))
    finding = evaluate(snapshot, cfg)
    if not finding.rules and view.get("state") != "healthy":
        alert = _latest_alert(store, agent_id)
        if alert:
            finding = _finding(alert.get("rule", ""), alert.get("message", ""))
    return JudgeContext(snapshot, finding, window.recent_prompts(), window.recent_tools())


def incident_context(store, report: dict) -> JudgeContext:
    """The incident as its post-mortem tells it: the rules, the reasons and the evidence spans."""
    timeline = report.get("timeline") or []
    alert = next((e for e in timeline if e.get("kind") == "alert"), {})
    finding = _finding(alert.get("title", ""), alert.get("detail", ""))
    finding.reasons.extend(str(e["detail"]) for e in timeline if e.get("kind") == "verdict" and e.get("detail"))
    wanted = {s.get("span_id") for s in report.get("evidence") or [] if s.get("span_id")}
    window = AgentWindow(str(report.get("agent_id") or ""))
    if wanted:   # the post-mortem's evidence has span ids only: read those spans for prompts and tools
        for span in store.spans_after(0, limit=_SPAN_FETCH_LIMIT):
            if span.get("span_id") in wanted and span.get("agent_id") == window.agent_id:
                window.add(span)
    prompts, tools = window.recent_prompts(), window.recent_tools()
    # only the rules, reasons, prompts and tools reach the search: the numbers are not used
    empty = window.snapshot(window.last_seen, 0.0)
    return JudgeContext(empty, finding, prompts, tools)


def _alert_doc_ids(incident: int) -> set[str]:
    ids = {f"postmortem:{incident}", f"incident:{incident}"}
    ids.update(f"postmortem:{incident}#{n}" for n in range(_MAX_CHUNKS))
    return ids


def current_doc_ids(store, view: dict) -> set[str]:
    """
    The memory docs of what is happening to an unhealthy agent right now: its latest alert's
    incident, and its latest verdict (the brain saves a PAUSE or KILL verdict to memory at once).
    The agent's older incidents stay: they are real past cases. A healthy agent has none.
    """
    if view.get("state") == "healthy":
        return set()
    agent_id = view["agent_id"]
    alert = _latest_alert(store, agent_id)
    ids = _alert_doc_ids(int(alert["id"])) if alert and alert.get("id") else set()
    verdicts = store.recent_verdicts(limit=1, agent_id=agent_id)
    ids.update(f"verdict:{v['id']}" for v in verdicts if v.get("id"))
    return ids


def own_doc_ids(report: dict) -> set[str]:
    """Every memory doc that is this incident: its post-mortem (and chunks), itself, and its verdict."""
    ids = _alert_doc_ids(int(report.get("incident_id") or 0))
    ids.update(f"verdict:{e['ref']}" for e in report.get("timeline") or []
               if e.get("kind") == "verdict" and e.get("ref"))
    return ids


def _items(ctx: JudgeContext, cfg: Settings, k: int, exclude: set, search=None) -> list[dict]:
    matches = find_similar(ctx, replace(cfg, memory_k=k), exclude_doc_ids=exclude, search=search)
    return [similar_item(m.doc, m.score, m.vector_score, m.keyword_score)
            for m in matches if m.doc.doc_id not in exclude]


def for_agent(store, policy: Policy, cfg: Settings, view: dict, k: int, search=None) -> dict:
    """
    GET /v1/agents/{id}/similar-incidents.

    A paused or killed agent is asked about the same way as Replay (its recorded incident), so the
    two pages agree and the answer does not change as its last spans age out (QA DQA-06). Any other
    agent, or a stopped one with no alert, is judged from its live window.
    """
    items = []
    if cfg.memory_enabled:
        context, exclude = None, current_doc_ids(store, view)
        if view.get("state") in _STOPPED_STATES:
            alert = _current_incident_alert(store, view["agent_id"])
            # _index_memory=False: reading an agent's page must not write to memory
            report = brain_postmortem.build_postmortem(store, int(alert["id"]), _index_memory=False) if alert else None
            if report is not None:
                context, exclude = incident_context(store, report), exclude | own_doc_ids(report)
        if context is None:
            context = agent_context(store, policy, cfg, view)
        items = _items(context, cfg, k, exclude, search)
    return similar_view(items, k, cfg.memory_enabled, agent_id=view["agent_id"])


def for_incident(store, cfg: Settings, incident_id: int, k: int, search=None) -> Optional[dict]:
    """GET /v1/incidents/{id}/similar, or None when there is no such incident."""
    report = brain_postmortem.build_postmortem(store, incident_id)
    if report is None:
        return None
    items = []
    if cfg.memory_enabled:
        items = _items(incident_context(store, report), cfg, k, own_doc_ids(report), search)
    return similar_view(items, k, cfg.memory_enabled, incident_id=incident_id)


def search_text(cfg: Settings, q: str, k: int, search=None) -> dict:
    """GET /v1/memory/search: free text, no pattern filter. A failed search gives no items."""
    items = []
    if cfg.memory_enabled:
        try:
            if search is None:
                from telemetry.memory import search_similar as search
            items = [similar_item(m.doc, m.score, m.vector_score, m.keyword_score) for m in search(q, k)]
        except Exception as exc:   # the type only: a store error can quote its URL or the query
            log.warning("memory search failed: %s", type(exc).__name__)
    return memory_search_view(q, k, cfg.memory_enabled, items)


def recent(cfg: Settings, limit: int, lister=None) -> dict:
    """GET /v1/memory/recent: the newest memory docs, newest first (the store orders them)."""
    docs = []
    if cfg.memory_enabled:
        try:
            if lister is None:
                from telemetry.memory import list_recent as lister
            docs = [memory_doc_view(d) for d in lister(limit)]
        except Exception as exc:
            log.warning("listing memory docs failed: %s", type(exc).__name__)
    return memory_recent_view(limit, cfg.memory_enabled, docs)


# Is the Ollama server up? OLLAMA_URL always has a default, so having it says nothing. The answer is
# kept for a few seconds, so a dashboard that polls /v1/judge/providers cannot hammer the server.
OLLAMA_CHECK_TIMEOUT_SECONDS = 0.5
OLLAMA_CHECK_CACHE_SECONDS = 10.0
_ollama_seen: dict[str, tuple[float, bool]] = {}   # url -> (when checked, did it answer)
_ollama_lock = threading.Lock()


def _probe_ollama(url: str) -> bool:
    """True if the Ollama server at `url` answers GET /api/tags within the timeout. Never raises."""
    try:
        # trust_env=False: a system proxy must not be asked about the local model server
        with httpx.Client(base_url=url, timeout=OLLAMA_CHECK_TIMEOUT_SECONDS, trust_env=False) as client:
            return client.get("/api/tags").status_code == 200
    except Exception:   # not running, a wrong URL, too slow: all of them mean "cannot be asked now"
        return False


def ollama_answers(url: str) -> bool:
    """`_probe_ollama`, remembered for OLLAMA_CHECK_CACHE_SECONDS (a failure is remembered too)."""
    now = time.monotonic()
    with _ollama_lock:
        seen = _ollama_seen.get(url)
        if seen and now - seen[0] < OLLAMA_CHECK_CACHE_SECONDS:
            return seen[1]
    answered = _probe_ollama(url)   # outside the lock: a slow check must not block other requests
    with _ollama_lock:
        _ollama_seen[url] = (time.monotonic(), answered)
    return answered


def providers(cfg: Settings, active: str) -> dict:
    """
    GET /v1/judge/providers. `active` is the judge the brain really uses. Never a key or a URL.

    `configured` means the provider can be asked now: a key (claude, gemini), all three settings
    (openai_compat) or a server that answers within half a second (ollama).
    """
    active = active if active in JUDGE_PROVIDERS else "fallback"
    setup = {
        "claude": (bool(cfg.anthropic_api_key), cfg.claude_model),
        "gemini": (bool(cfg.gemini_api_key), cfg.gemini_model),
        "ollama": (bool(cfg.ollama_url) and ollama_answers(cfg.ollama_url), cfg.ollama_model),
        "openai_compat": (bool(cfg.openai_compat_base_url and cfg.openai_compat_api_key
                               and cfg.openai_compat_model), cfg.openai_compat_model),
        "fallback": (True, ""),
    }
    return judge_providers_view(active, [judge_provider(name, ok, model, name == active)
                                         for name, (ok, model) in setup.items()])
