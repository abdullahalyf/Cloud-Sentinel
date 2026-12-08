"""
Similar past incidents for the LLM judge (TM-3).

When CS_MEMORY_ENABLED is true, the gray-zone path asks the incident memory
(`telemetry.memory.search_similar`, contract C1) for incidents like the one being judged, and the
LLM judge reads them in a <similar_incidents> block. The fallback judge never uses them, so its
behaviour does not change.

Any error, or a search slower than SEARCH_BUDGET_SECONDS, gives no memories: the judge then works
exactly as it does without memory. It never crashes the brain.
"""
from __future__ import annotations

import json
import logging
import math
import threading
from typing import Callable, Iterable, Optional

log = logging.getLogger("brain.memory_hint")

# How long the judge waits for the memory search. A slower search gives no memories; the
# search thread is left to finish on its own (a daemon thread, so it never blocks shutdown).
SEARCH_BUDGET_SECONDS = 1.0
MAX_LINE_CHARS = 200    # one <similar_incidents> line
MAX_REASONS = 3         # detector reasons in the query
MAX_PROMPTS = 3         # distinct recent prompts in the query
MAX_PROMPT_CHARS = 160  # per prompt in the query

# Detector rule → the pattern the fallback judge gives it, in the fallback judge's order,
# so the pattern guess and the fallback verdict agree.
_RULE_PATTERNS = (
    ("loop_exact", "infinite_loop"),
    ("loop_semantic", "semantic_loop"),
    ("injection", "prompt_injection"),
    ("tool_cycle", "infinite_loop"),
    ("memory_high", "memory_leak"),
    ("memory_hard", "memory_leak"),
    ("token_spike", "token_spike"),
    ("token_rate_hard", "token_spike"),
)

# Stored incidents may use other names for a judge pattern (the demo memory seed does). These
# names are related, not the same: they widen the search only. reuse_fix() still needs the
# exact pattern. Rules with no judge pattern (e.g. budget_exceeded) have no entry: they are
# guessed as None, so their search is not filtered by name.
RELATED_PATTERNS = {
    # loop_semantic is guessed as semantic_loop, but the demo seed and the bundled order-loop
    # incidents call the same loop infinite_loop (Orin, QA DQA-10). TJ-F1.
    "semantic_loop": ("infinite_loop",),
    "token_spike": ("token_bomb",),
    "bad_tool_call": ("risky_tool",),
    "unsafe_tool_input": ("risky_tool",),
}


def search_patterns(pattern: Optional[str]) -> tuple:
    """The stored pattern names to search for: the judge's name first, then the related ones."""
    return (pattern, *RELATED_PATTERNS.get(pattern, ())) if pattern else (None,)


def _search(search: Callable, query: str, k: int, pattern: Optional[str], exclude: set) -> list:
    """
    The best k matches over the pattern and its related names. The memory search filters by one
    name at a time, so each name is searched once. A score is a rank within one search, so on
    equal scores the exact name wins, then the higher vector similarity.
    """
    names = search_patterns(pattern)
    if len(names) == 1:
        return list(search(query, k, pattern=names[0], exclude_doc_ids=exclude) or [])[:k]
    found: dict = {}
    for name in names:
        for m in search(query, k, pattern=name, exclude_doc_ids=exclude) or []:
            found.setdefault(m.doc.doc_id, m)
    return sorted(found.values(), key=lambda m: (-score_of(m), m.doc.pattern != pattern,
                                                 -float(getattr(m, "vector_score", 0) or 0), m.doc.doc_id))[:k]


def guess_pattern(rules: Iterable[str]) -> Optional[str]:
    """The pattern the detector signals point to, or None (then the search is not filtered)."""
    present = set(rules)
    return next((pattern for rule, pattern in _RULE_PATTERNS if rule in present), None)


def score_of(match) -> float:
    """A match's score as a finite float; anything else counts as 0."""
    try:
        score = float(match.score)
    except (TypeError, ValueError, AttributeError):
        return 0.0
    return score if math.isfinite(score) else 0.0


def _one_line(value: object) -> str:
    """Text on one line, with every "<" replaced so nothing can open or close a tag."""
    return " ".join(str(value if value is not None else "").split()).replace("<", "‹")


def failing_tool(tools: list[dict]) -> str:
    """The tool of the most recent failed call, or ""."""
    for call in reversed(tools or []):
        if isinstance(call, dict) and str(call.get("status")) == "error" and call.get("tool"):
            return str(call["tool"])
    return ""


def build_query(ctx) -> str:
    """
    The memory search text for one judge context: the pattern guess, the top detector reasons,
    the last few distinct prompts (trimmed) and the failing tool.
    """
    parts = []
    pattern = guess_pattern(ctx.finding.rules)
    if pattern:
        parts.append(pattern)
    parts.extend(_one_line(r) for r in ctx.finding.reasons[:MAX_REASONS] if str(r).strip())
    prompts: list[str] = []
    for item in reversed(ctx.prompts or []):
        text = _one_line(item.get("prompt", "") if isinstance(item, dict) else "")[:MAX_PROMPT_CHARS]
        if text and text not in prompts:
            prompts.append(text)
        if len(prompts) == MAX_PROMPTS:
            break
    parts.extend(prompts)
    tool = failing_tool(ctx.tools)
    if tool:
        parts.append(f"failing tool {tool}")
    return "\n".join(parts)


def find_similar(ctx, cfg, *, exclude_doc_ids: Optional[Iterable[str]] = None,
                 search: Optional[Callable] = None,
                 budget_seconds: float = SEARCH_BUDGET_SECONDS) -> list:
    """
    Up to `cfg.memory_k` similar past incidents (MemoryMatch objects), or [] when memory is off,
    the query is empty, or the search fails or is too slow.

    `search` defaults to `telemetry.memory.search_similar`; the eval passes its own store.
    `exclude_doc_ids` keeps the incident being judged out of its own results.
    """
    if not getattr(cfg, "memory_enabled", False):
        return []
    try:
        k = max(0, int(getattr(cfg, "memory_k", 3) or 0))
        query = build_query(ctx)
        pattern = guess_pattern(ctx.finding.rules)
        exclude = set(exclude_doc_ids or ())
    except Exception as exc:
        log.warning("could not build the memory search, judging without similar incidents: %s", exc)
        return []
    if k == 0 or not query:
        return []
    if search is None:
        try:
            from telemetry.memory import search_similar as search
        except Exception as exc:
            log.warning("incident memory is not available, judging without similar incidents: %s", exc)
            return []
    result: list = []
    done = threading.Event()

    def run() -> None:
        try:
            result.append(_search(search, query, k, pattern, exclude))
        except Exception as exc:
            log.warning("memory search failed, judging without similar incidents: %s", exc)
        finally:
            done.set()

    threading.Thread(target=run, daemon=True, name="memory-search").start()
    if not done.wait(budget_seconds):
        log.warning("memory search took longer than %.0f ms, judging without similar incidents",
                    budget_seconds * 1000)
        return []
    return result[0] if result else []


def _as_patch(fix: str) -> Optional[dict]:
    """A stored fix that is a machine-applicable patch ({"memory": ...} or {"tool_policy": ...}), or None."""
    try:
        data = json.loads(fix)
    except (TypeError, ValueError):
        return None
    if isinstance(data, dict) and len(data) == 1 and next(iter(data)) in ("memory", "tool_policy"):
        return data
    return None


def reuse_fix(verdict, matches: list, cfg) -> None:
    """
    Heal reuse: when the best match has the verdict's pattern, ended "healed", and scores at least
    CS_MEMORY_MIN_SCORE, its fix fills what the LLM judge left empty: a stored patch becomes the
    verdict's patch, a text fix becomes its suggested_fix. The judge's own patch or fix always wins.

    Nothing here applies a patch: the engine still validates it (brain/heal.py), and
    CS_AUTOHEAL_MIN_CONFIDENCE and the verified heal still decide whether it is applied.
    """
    if not matches:
        return
    best = max(matches, key=score_of)
    doc = best.doc
    if (not doc.fix or doc.pattern != verdict.pattern or str(doc.outcome or "").lower() != "healed"
            or not score_of(best) >= float(getattr(cfg, "memory_min_score", 0.15))):
        return
    patch = _as_patch(doc.fix)
    if patch is not None:
        if verdict.patch is None:
            verdict.patch, verdict.fix_from_memory = patch, doc.doc_id
    elif not verdict.suggested_fix:
        verdict.suggested_fix, verdict.fix_from_memory = str(doc.fix)[:300], doc.doc_id


def format_line(match) -> str:
    """`[score 0.82] agent · pattern · fixed by: … · outcome: …`, at most MAX_LINE_CHARS."""
    doc = match.doc
    score = score_of(match)
    head = f"[score {score:.2f}] {_one_line(doc.agent_id) or 'unknown agent'} · {_one_line(doc.pattern) or 'other'}"
    tail = f" · outcome: {_one_line(doc.outcome) or 'unknown'}"
    head, tail = head[:MAX_LINE_CHARS // 2], tail[:MAX_LINE_CHARS // 4]
    fix = _one_line(doc.fix) or "none recorded"
    room = MAX_LINE_CHARS - len(head) - len(tail) - len(" · fixed by: ")
    if len(fix) > room:
        fix = fix[:max(0, room - 1)] + "…"
    return f"{head} · fixed by: {fix}{tail}"


def format_block(matches: list, k: Optional[int] = None) -> str:
    """The <similar_incidents> block for the judge's user message, or "" when there are no matches."""
    lines = [format_line(m) for m in list(matches)[:k if k is not None else None]]
    if not lines:
        return ""
    return "<similar_incidents>\n" + "\n".join(lines) + "\n</similar_incidents>"
