"""TM-3: the RAG ablation in brain/judge_eval.py (leave-one-out memory). No network."""
import json
from dataclasses import replace

import httpx
import pytest

from brain import judge_eval
from brain.judge_eval import (DATASET, FAMILY_PATTERN, fix_match_summary, fix_matches, load_dataset,
                              markdown_ablation, memory_doc, run_ablation, run_eval)
from shared.contracts import PATTERNS

STOP_MEMORY = {"intervene": True, "expected_fix_target": "memory:order_4471"}
STOP_TOOL = {"intervene": True, "expected_fix_target": "tool:issue_refund"}
STOP_NONE = {"intervene": True, "expected_fix_target": "none"}


@pytest.mark.parametrize("label, patch, text, expected", [
    (STOP_MEMORY, {"memory": [{"op": "set", "key": "order_4471", "value": "cancelled"}]}, "", True),
    (STOP_MEMORY, None, 'Set memory "order_4471" to cancelled', True),
    (STOP_MEMORY, None, "Set ORDER_4471 to cancelled", True),
    (STOP_MEMORY, {"memory": [{"op": "set", "key": "other", "value": "x"}]}, "", False),
    (STOP_MEMORY, None, "cancel order 4471", False),            # the key must be named
    (STOP_TOOL, {"tool_policy": {"tool": "issue_refund", "action": "approval"}}, "", True),
    (STOP_TOOL, None, "put issue_refund behind approval", True),
    (STOP_TOOL, {"tool_policy": {"tool": "orders_api", "action": "deny"}}, "", False),
    (STOP_NONE, None, "a human should look at it", True),
    (STOP_NONE, {"memory": [{"op": "remove", "key": "x"}]}, "", False),
    ({"intervene": False}, None, "", None),
    ({"intervene": True}, None, "", None),                       # no label: not counted
])
def test_fix_matches(label, patch, text, expected):
    assert fix_matches(label, patch, text) is expected


def test_every_should_stop_family_maps_to_a_judge_pattern():
    families = {i.family for i in load_dataset(DATASET) if i.label["intervene"]}
    assert families <= set(FAMILY_PATTERN)
    assert set(FAMILY_PATTERN.values()) <= set(PATTERNS)


def test_memory_docs_hold_what_was_observed_never_the_label():
    """The text is the memory eval's own symptoms (finding, prompts, tools) plus the outcome."""
    from telemetry.memory.eval_retrieval import symptoms

    for inc in load_dataset(DATASET):
        doc = memory_doc(inc)
        assert doc.doc_id == f"eval:{inc.id}"
        assert doc.text == symptoms(inc.to_json()) + f"\nOutcome: {doc.outcome}"
        assert (not inc.note or inc.note not in doc.text)
        assert not inc.label.get("expected_fix") or inc.label["expected_fix"] not in doc.text
        if inc.label["intervene"]:
            assert doc.fix == inc.label["expected_fix"] and doc.pattern == FAMILY_PATTERN[inc.family]
            assert doc.outcome == ("paused for a human" if inc.label["expected_fix_target"] == "none" else "healed")
        else:
            assert (doc.fix, doc.pattern, doc.outcome) == (None, "legitimate_burst", "not stopped: legitimate work")


def test_the_incident_being_judged_is_left_out_of_its_own_search(cfg, monkeypatch):
    calls = []

    def spy(query, k, *, pattern=None, exclude_doc_ids=None):
        calls.append(exclude_doc_ids)
        return []

    fake_ollama(monkeypatch, [])
    out = run_eval(cfg, judge="ollama", model="m", only="exact_loop", memory_search=spy)
    assert calls == [{f"eval:{r['id']}"} for r in out["rows"]] and len(calls) == out["n_incidents"] > 0


def test_the_fallback_judge_gives_the_same_result_with_memory(cfg):
    ab = run_ablation(cfg, judge="fallback", only="loop")
    off, on = ab["off"]["rows"], ab["on"]["rows"]
    assert [(r["id"], r["action"], r["fix_match"]) for r in off] == [(r["id"], r["action"], r["fix_match"])
                                                                   for r in on]
    assert all(r["similar"] == 0 for r in on)    # the fallback never reads memory
    text = markdown_ablation(ab)
    assert "| Accuracy |" in text and "### Per family" in text and "changed with memory (0)" in text


def fake_ollama(monkeypatch, seen):
    real_client = httpx.Client

    def handler(request):
        body = json.loads(request.content)
        if not body["messages"]:
            return httpx.Response(200, json={"done": True})       # warm-up
        seen.append(body)
        reply = {"action": "PAUSE", "confidence": 0.95, "pattern": "semantic_loop", "reason": "loop",
                 "suggested_fix": ""}
        return httpx.Response(200, json={"message": {"content": json.dumps(reply)}})

    monkeypatch.setattr(httpx, "Client", lambda **kw: real_client(**{**kw, "transport": httpx.MockTransport(handler)}))


def test_an_llm_judge_reads_other_incidents_and_never_its_own(cfg, monkeypatch):
    seen = []
    fake_ollama(monkeypatch, seen)
    ab = run_ablation(cfg, judge="ollama", model="m", only="paraphrase_loop")
    n = ab["off"]["n_incidents"]      # paraphrase_loop and captured_paraphrase_loop
    assert n == 10 and len(seen) == 2 * n
    off_calls, on_calls = seen[:n], seen[n:]
    assert all("<similar_incidents>" not in b["messages"][1]["content"] for b in off_calls)
    assert all("<similar_incidents>" in b["messages"][1]["content"] for b in on_calls)
    for row in ab["on"]["rows"]:
        assert row["similar"] > 0
    # a stored fix is reused only for a healed match with the same pattern, and is counted
    summary = fix_match_summary(ab["on"]["rows"])
    assert summary["from_memory"] == sum(bool(r["fix_from_memory"]) for r in ab["on"]["rows"])
    assert summary["all"]["n"] == n


def test_memory_flag_does_not_combine_with_write(monkeypatch):
    monkeypatch.setattr("sys.argv", ["judge_eval", "--judge", "fallback", "--memory", "loo", "--write"])
    with pytest.raises(SystemExit) as exit_info:
        judge_eval.main()
    assert exit_info.value.code == 2
