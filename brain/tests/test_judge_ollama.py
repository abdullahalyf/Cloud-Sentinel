"""The opt-in Ollama judge. No network: a fake httpx transport plays the Ollama server."""
import json
import threading
import time
from dataclasses import replace

import httpx
import pytest

from brain import judge_eval
from brain.judge import (OLLAMA_CONTEXT_TOKENS, OLLAMA_KEEP_ALIVE, OLLAMA_LOAD_TIMEOUT_SECONDS,
                         SYSTEM_PROMPT, VERDICT_SCHEMA, Judge, build_user_message)
from brain.judge_eval import JudgeNotReady, markdown, run_eval
from shared.contracts import JUDGE_ACTIONS, PATTERNS
from brain.tests.test_judge import ctx

GOOD = {"action": "PAUSE", "confidence": 0.9, "pattern": "semantic_loop", "reason": "stuck retrying",
        "suggested_fix": "stop retrying order 4471"}


def reply(content: str) -> httpx.Response:
    return httpx.Response(200, json={"message": {"role": "assistant", "content": content},
                                     "prompt_eval_count": 900, "eval_count": 80})


def make_judge(cfg, handler) -> Judge:
    return Judge(replace(cfg, judge_provider="ollama", judge_timeout_seconds=3.0),
                 transport=httpx.MockTransport(handler))


def test_request_shape(cfg):
    seen = []

    def handler(request):
        seen.append(request)
        return reply(json.dumps(GOOD))

    judge_ctx = ctx()
    judge = make_judge(cfg, handler)
    judge.judge(judge_ctx)

    assert len(seen) == 1
    assert seen[0].method == "POST" and str(seen[0].url) == f"{cfg.ollama_url}/api/chat"
    assert seen[0].extensions["timeout"]["read"] == 3.0      # CS_JUDGE_TIMEOUT_SECONDS
    body = json.loads(seen[0].content)
    assert body["model"] == cfg.ollama_model
    assert body["format"] == VERDICT_SCHEMA and body["stream"] is False
    assert "action" in body["format"]["required"] and "pattern" in body["format"]["required"]
    assert body["format"]["properties"]["action"]["enum"] == list(JUDGE_ACTIONS)
    assert body["format"]["properties"]["pattern"]["enum"] == list(PATTERNS)
    assert body["options"] == {"temperature": 0, "num_ctx": OLLAMA_CONTEXT_TOKENS}
    assert body["keep_alive"] == OLLAMA_KEEP_ALIVE == "30m"
    assert body["messages"] == [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": build_user_message(judge_ctx, judge.cfg)},
    ]


def test_reply_is_parsed_and_costs_nothing(cfg):
    v = make_judge(cfg, lambda _: reply(json.dumps(GOOD))).judge(ctx())
    assert (v.source, v.action, v.pattern, v.confidence) == ("ollama", "PAUSE", "semantic_loop", 0.9)
    assert v.reason == "stuck retrying" and v.suggested_fix == "stop retrying order 4471"
    assert (v.input_tokens, v.output_tokens, v.cost_usd) == (900, 80, 0.0)


def test_default_url_is_the_ipv4_address(monkeypatch):
    from shared.config import load_settings

    monkeypatch.delenv("OLLAMA_URL", raising=False)
    cfg = load_settings()
    assert make_judge(cfg, lambda _: reply(json.dumps(GOOD))).ollama_url == "http://127.0.0.1:11434"
    assert Judge(replace(cfg, judge_provider="fallback")).ollama_url == ""


def test_ollama_settings_come_from_the_environment(monkeypatch):
    """T1-8: OLLAMA_URL and OLLAMA_MODEL change the server and the model the judge uses."""
    from shared.config import load_settings

    monkeypatch.setenv("OLLAMA_URL", "http://ollama.test:1234/")
    monkeypatch.setenv("OLLAMA_MODEL", "some-other-model:7b")
    seen = []

    def handler(request):
        seen.append(request)
        return reply(json.dumps(GOOD))

    judge = make_judge(load_settings(), handler)
    assert judge.judge(ctx()).source == "ollama"
    assert str(seen[0].url) == "http://ollama.test:1234/api/chat"
    assert json.loads(seen[0].content)["model"] == judge.ollama_model == "some-other-model:7b"


@pytest.mark.parametrize("count", ["abc", "900", None, True, [900], {"n": 900}, float("inf"), float("nan")])
def test_bad_token_counts_keep_the_verdict(cfg, count):
    body = {"message": {"content": json.dumps(GOOD)}, "prompt_eval_count": count, "eval_count": count}
    response = httpx.Response(200, content=json.dumps(body).encode())   # allows inf and nan
    v = make_judge(cfg, lambda _: response).judge(ctx())
    assert (v.source, v.action, v.input_tokens, v.output_tokens) == ("ollama", "PAUSE", 0, 0)


def test_timeout_falls_back_after_one_attempt(cfg):
    calls = []

    def handler(request):
        calls.append(1)
        raise httpx.ReadTimeout("too slow", request=request)

    v = make_judge(cfg, handler).judge(ctx())
    assert v.source == "fallback" and v.reason.startswith("[ollama unavailable] ")
    assert len(calls) == 1


@pytest.mark.parametrize("response", [
    httpx.Response(404, json={"error": "model not found"}),
    reply("not json"),
    reply("[1, 2]"),
    reply("{}"),
    reply('{"action": "DESTROY"}'),
    httpx.Response(200, json={}),
])
def test_bad_replies_fall_back(cfg, response):
    v = make_judge(cfg, lambda _: response).judge(ctx())
    assert v.source == "fallback" and v.reason.startswith("[ollama unavailable] ")


def test_fallback_decision_is_unchanged(cfg):
    def handler(request):
        raise httpx.ConnectError("Ollama is not running", request=request)

    broken = make_judge(cfg, handler).judge(ctx())
    plain = Judge(replace(cfg, judge_provider="fallback")).judge(ctx())
    assert (broken.action, broken.confidence, broken.pattern, broken.patch) == \
        (plain.action, plain.confidence, plain.pattern, plain.patch)


def test_auto_never_calls_ollama(monkeypatch):
    """With no keys, `auto` is the fallback, even when Ollama settings are present: no HTTP client at all."""
    from shared.config import load_settings

    monkeypatch.setenv("JUDGE_PROVIDER", "auto")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("OLLAMA_URL", "http://localhost:11434")
    monkeypatch.setenv("OLLAMA_MODEL", "qwen2.5:3b")

    def no_client(**_):
        raise AssertionError("auto must never open a connection to Ollama")

    monkeypatch.setattr(httpx, "Client", no_client)
    judge = Judge(load_settings())
    assert judge.provider == "fallback"
    assert judge.judge(ctx()).source == "fallback"


def test_warm_up_loads_the_model_with_the_judging_options(cfg):
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, json={"done": True})

    assert make_judge(cfg, handler).warm_up() == ""
    body = json.loads(seen[0].content)
    assert body == {"model": cfg.ollama_model, "messages": [],
                    "options": {"temperature": 0, "num_ctx": OLLAMA_CONTEXT_TOKENS},
                    "keep_alive": OLLAMA_KEEP_ALIVE}
    assert seen[0].extensions["timeout"]["read"] == OLLAMA_LOAD_TIMEOUT_SECONDS


def test_warm_up_reports_a_missing_model(cfg):
    problem = make_judge(cfg, lambda _: httpx.Response(404, json={"error": "model not found"})).warm_up()
    assert "404" in problem


def test_warm_up_is_a_no_op_for_other_judges(cfg):
    assert Judge(replace(cfg, judge_provider="fallback")).warm_up() == ""


def fake_ollama(monkeypatch, handler):
    """Every httpx.Client the judge makes talks to `handler` instead of the network."""
    real_client = httpx.Client
    monkeypatch.setattr(httpx, "Client",
                        lambda **kw: real_client(**{**kw, "transport": httpx.MockTransport(handler)}))


def test_eval_stops_when_the_model_cannot_load(cfg, monkeypatch):
    def handler(request):
        raise httpx.ConnectError("Ollama is not running", request=request)

    fake_ollama(monkeypatch, handler)
    with pytest.raises(JudgeNotReady, match="ollama pull some-model:1b"):
        run_eval(cfg, judge="ollama", model="some-model:1b", only="exact_loop")


def test_eval_report_names_the_model_and_who_answered(cfg, monkeypatch):
    def handler(request):
        if json.loads(request.content)["messages"] == []:
            return httpx.Response(200, json={"done": True})        # the model loads ...
        raise httpx.ReadTimeout("too slow", request=request)       # ... but every answer is late

    fake_ollama(monkeypatch, handler)
    out = run_eval(cfg, judge="ollama", model="some-model:1b", only="exact_loop")
    assert out["model"] == "some-model:1b"
    assert out["sources"] == {"fallback": out["n_incidents"]}
    assert f"`fallback` {out['n_incidents']}" in markdown(out)


def test_model_flag_needs_the_ollama_judge(monkeypatch):
    monkeypatch.setattr("sys.argv", ["judge_eval", "--judge", "fallback", "--model", "x"])
    with pytest.raises(SystemExit) as exit_info:
        judge_eval.main()
    assert exit_info.value.code == 2


@pytest.mark.parametrize("judge", ["ollama", "claude", "gemini", "auto"])
def test_write_is_refused_unless_the_judge_is_the_fallback(monkeypatch, capsys, judge):
    def must_not_run(*_, **__):
        raise AssertionError("the eval must not run when --write is refused")

    monkeypatch.setattr(judge_eval, "run_eval", must_not_run)
    monkeypatch.setattr("sys.argv", ["judge_eval", "--judge", judge, "--write"])
    with pytest.raises(SystemExit) as exit_info:
        judge_eval.main()
    assert exit_info.value.code == 2
    assert "--write only works with --judge fallback" in capsys.readouterr().err


def test_write_still_works_for_the_fallback(monkeypatch, tmp_path):
    out_file = tmp_path / "judge-eval.md"
    out_file.write_text("top\n<!-- eval:start -->\nold\n<!-- eval:end -->\nbottom\n", encoding="utf-8")
    monkeypatch.setattr(judge_eval, "OUT", out_file)
    monkeypatch.setattr("sys.argv", ["judge_eval", "--judge", "fallback", "--write"])
    judge_eval.main()
    text = out_file.read_text(encoding="utf-8")
    assert "judge `fallback`" in text and "old" not in text and text.endswith("<!-- eval:end -->\nbottom\n")


def slow_server():
    """A fake Ollama that holds every request until `release` is set."""
    release, started = threading.Event(), threading.Event()

    def handler(request):
        started.set()
        assert release.wait(10), "the test never released the slow server"
        return httpx.Response(200, json={"done": True})

    return handler, release, started


def test_background_warm_up_does_not_wait_for_a_slow_server(cfg):
    handler, release, started = slow_server()
    judge = make_judge(cfg, handler)
    begin = time.perf_counter()
    thread = judge.warm_up_in_background()
    assert time.perf_counter() - begin < 0.5
    assert started.wait(5) and thread.is_alive() and thread.daemon
    release.set()
    thread.join(5)
    assert not thread.is_alive()


def test_background_warm_up_is_skipped_for_other_judges(cfg):
    assert Judge(replace(cfg, judge_provider="fallback")).warm_up_in_background() is None


def test_brain_start_does_not_wait_for_ollama(cfg, monkeypatch):
    """`python -m brain` with the Ollama judge: start-up goes on while the model loads."""
    import brain.__main__ as brain_main

    handler, release, started = slow_server()
    made = []

    def ollama_judge(settings_):
        made.append(Judge(replace(cfg, judge_provider="ollama"), transport=httpx.MockTransport(handler)))
        return made[-1]

    class FakeEngine:
        def __init__(self, *args, **kwargs):
            self.policy_manager = None

        def run_forever(self, before_tick=None):
            self.ran = True   # returns at once, so main() returns

    monkeypatch.setattr(brain_main, "Judge", ollama_judge)
    monkeypatch.setattr(brain_main, "Engine", FakeEngine)
    monkeypatch.setattr(brain_main, "get_store", lambda: object())
    monkeypatch.setattr(brain_main, "build_executor", lambda kind, store, args: object())
    monkeypatch.setattr("sys.argv", ["brain", "--no-api"])
    begin = time.perf_counter()
    brain_main.main()
    assert time.perf_counter() - begin < 2.0, "start-up waited for the model to load"
    assert started.wait(5), "the brain never started loading the Ollama model"
    release.set()
