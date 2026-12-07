"""The opt-in OpenAI-compatible judge (TM-2). No network: a fake httpx transport plays the service."""
import json
import logging
from dataclasses import replace

import httpx
import pytest

from brain import judge_eval
from brain.judge import OPENAI_COMPAT_REPLY_FORMAT, SYSTEM_PROMPT, VERDICT_SCHEMA, Judge, build_user_message
from brain.judge_eval import JudgeNotReady, markdown, run_eval
from brain.tests.test_judge import ctx
from shared.pricing import cost_usd

KEY = "FAKEKEY-FAKEKEY-FAKEKEY"   # fake, and plain enough that the gitleaks scan does not take it for a key
URL = "https://llm.test/v1"
PRICED = "gemini-2.5-flash"           # has a price in shared/pricing.py
UNPRICED = "some-vendor/unknown-model"  # has none
FENCE = "`" * 3
GOOD = {"action": "PAUSE", "confidence": 0.9, "pattern": "semantic_loop", "reason": "stuck retrying",
        "suggested_fix": "stop retrying order 4471"}


def reply(content, prompt_tokens=1000, completion_tokens=100, finish_reason="stop") -> httpx.Response:
    return httpx.Response(200, json={
        "choices": [{"index": 0, "message": {"role": "assistant", "content": content},
                     "finish_reason": finish_reason}],
        "usage": {"prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens}})


def setup(cfg, model=PRICED, **changes):
    return replace(cfg, judge_provider="openai_compat", judge_timeout_seconds=3.0,
                   openai_compat_base_url=URL, openai_compat_api_key=KEY, openai_compat_model=model, **changes)


def make_judge(cfg, handler, **changes) -> Judge:
    return Judge(setup(cfg, **changes), transport=httpx.MockTransport(handler))


def recorder(*responses):
    """A fake service that answers with `responses` in turn (the last one repeats) and keeps every request."""
    seen = []

    def handler(request):
        seen.append(request)
        answer = responses[min(len(seen), len(responses)) - 1]
        if isinstance(answer, Exception):
            raise answer
        return answer

    return handler, seen


def test_request_shape(cfg):
    handler, seen = recorder(reply(json.dumps(GOOD)))
    judge_ctx = ctx()
    judge = make_judge(cfg, handler)
    judge.judge(judge_ctx)

    assert len(seen) == 1
    request = seen[0]
    assert request.method == "POST" and str(request.url) == f"{URL}/chat/completions"
    assert request.headers["authorization"] == f"Bearer {KEY}"
    assert request.extensions["timeout"]["read"] == 3.0      # CS_JUDGE_TIMEOUT_SECONDS
    body = json.loads(request.content)
    assert body["model"] == PRICED and body["temperature"] == 0
    assert body["response_format"] == {"type": "json_object"}
    assert body["messages"] == [
        {"role": "system", "content": SYSTEM_PROMPT + "\n\n" + OPENAI_COMPAT_REPLY_FORMAT},
        {"role": "user", "content": build_user_message(judge_ctx, judge.cfg)},
    ]


def test_the_prompt_names_the_reply_format():
    """The API gives the model no schema, and OpenAI's JSON mode needs the word JSON in a message."""
    assert "JSON" in OPENAI_COMPAT_REPLY_FORMAT
    assert json.dumps(VERDICT_SCHEMA) in OPENAI_COMPAT_REPLY_FORMAT


def test_reply_is_parsed_and_priced(cfg):
    v = make_judge(cfg, recorder(reply(json.dumps(GOOD)))[0]).judge(ctx())
    assert (v.source, v.action, v.pattern, v.confidence) == ("openai_compat", "PAUSE", "semantic_loop", 0.9)
    assert v.reason == "stuck retrying" and v.suggested_fix == "stop retrying order 4471"
    assert (v.input_tokens, v.output_tokens) == (1000, 100)
    assert v.cost_usd == cost_usd(PRICED, 1000, 100) > 0


def test_unknown_price_costs_nothing_and_says_so(cfg, caplog):
    with caplog.at_level(logging.WARNING, logger="brain.judge"):
        judge = make_judge(cfg, recorder(reply(json.dumps(GOOD)))[0], model=UNPRICED)
    v = judge.judge(ctx())
    assert judge.cost_known is False
    assert (v.source, v.input_tokens, v.cost_usd) == ("openai_compat", 1000, 0.0)
    assert "no price for some-vendor/unknown-model" in caplog.text


@pytest.mark.parametrize("content", [
    FENCE + "json\n" + json.dumps(GOOD) + "\n" + FENCE,
    FENCE + "\n" + json.dumps(GOOD) + FENCE,
    "\n  " + json.dumps(GOOD) + "  \n",
])
def test_fenced_json_is_parsed(cfg, content):
    v = make_judge(cfg, recorder(reply(content))[0]).judge(ctx())
    assert (v.source, v.action) == ("openai_compat", "PAUSE")


@pytest.mark.parametrize("response", [
    httpx.Response(401, json={"error": {"message": "invalid api key"}}),
    httpx.Response(429, json={"error": {"message": "rate limit reached"}}),
    httpx.Response(500, text="internal error"),
    httpx.ReadTimeout("too slow"),
    httpx.ConnectError("no route to host"),
    reply("not json"),
    reply("[1, 2]"),
    reply("{}"),
    reply('{"action": "DESTROY"}'),
    reply(None),
    reply(json.dumps(GOOD), finish_reason="length"),
    httpx.Response(200, json={"choices": []}),
    httpx.Response(200, json={}),
])
def test_failures_fall_back_after_one_call(cfg, response):
    handler, seen = recorder(response)
    v = make_judge(cfg, handler).judge(ctx())
    assert v.source == "fallback" and v.reason.startswith("[openai_compat unavailable] ")
    assert len(seen) == 1


def test_fallback_decision_is_unchanged(cfg):
    broken = make_judge(cfg, recorder(httpx.Response(500, text="down"))[0]).judge(ctx())
    plain = Judge(replace(cfg, judge_provider="fallback")).judge(ctx())
    assert (broken.action, broken.confidence, broken.pattern, broken.patch) == \
        (plain.action, plain.confidence, plain.pattern, plain.patch)


NO_JSON_MODE = httpx.Response(400, json={"error": {"message": "response_format json_object is not supported "
                                                              "by this model"}})


def test_no_json_mode_retries_once_without_it_and_remembers(cfg, caplog):
    handler, seen = recorder(NO_JSON_MODE, reply(json.dumps(GOOD)))
    judge = make_judge(cfg, handler)
    with caplog.at_level(logging.WARNING, logger="brain.judge"):
        first = judge.judge(ctx())
    assert first.source == "openai_compat"
    assert [("response_format" in json.loads(r.content)) for r in seen] == [True, False]
    assert "does not support JSON mode" in caplog.text

    second = judge.judge(ctx())   # remembered: one call, without response_format
    assert second.source == "openai_compat"
    assert len(seen) == 3 and "response_format" not in json.loads(seen[2].content)


def test_other_400_errors_are_not_retried(cfg):
    handler, seen = recorder(httpx.Response(400, json={"error": {"message": "model 'x' does not exist"}}))
    judge = make_judge(cfg, handler)
    assert judge.judge(ctx()).source == "fallback"
    assert len(seen) == 1 and judge._json_mode is True


def test_json_mode_is_kept_when_the_retry_fails_too(cfg):
    handler, seen = recorder(NO_JSON_MODE, httpx.Response(500, text="down"), reply(json.dumps(GOOD)))
    judge = make_judge(cfg, handler)
    assert judge.judge(ctx()).source == "fallback"
    assert judge._json_mode is True
    judge.judge(ctx())
    assert "response_format" in json.loads(seen[2].content)


@pytest.mark.parametrize("empty", ["openai_compat_base_url", "openai_compat_api_key", "openai_compat_model"])
def test_missing_settings_warn_once_and_use_the_fallback(cfg, caplog, monkeypatch, empty):
    def no_client(**_):
        raise AssertionError("no HTTP client without the settings")

    monkeypatch.setattr(httpx, "Client", no_client)
    with caplog.at_level(logging.WARNING, logger="brain.judge"):
        judge = Judge(replace(setup(cfg), **{empty: ""}))
    assert judge.provider == "fallback"
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1 and empty.upper() in warnings[0].getMessage()
    assert judge.judge(ctx()).source == "fallback"
    assert KEY not in caplog.text


def test_a_base_url_without_https_is_refused_at_start(cfg, caplog):
    with caplog.at_level(logging.WARNING, logger="brain.judge"):
        judge = Judge(replace(setup(cfg), openai_compat_base_url="api.groq.com/openai/v1"))
    assert judge.provider == "fallback"
    assert "OPENAI_COMPAT_BASE_URL must start with https://" in caplog.text


def test_auto_never_picks_it(monkeypatch):
    from shared.config import load_settings

    monkeypatch.setenv("JUDGE_PROVIDER", "auto")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("OPENAI_COMPAT_BASE_URL", URL)
    monkeypatch.setenv("OPENAI_COMPAT_API_KEY", KEY)
    monkeypatch.setenv("OPENAI_COMPAT_MODEL", PRICED)

    def no_client(**_):
        raise AssertionError("auto must never call the OpenAI-compatible service")

    monkeypatch.setattr(httpx, "Client", no_client)
    judge = Judge(load_settings())
    assert judge.provider == "fallback" and judge.judge(ctx()).source == "fallback"


def test_settings_from_the_environment(monkeypatch):
    from shared.config import load_settings

    monkeypatch.setenv("JUDGE_PROVIDER", "openai_compat")
    monkeypatch.setenv("OPENAI_COMPAT_BASE_URL", URL + "/")
    monkeypatch.setenv("OPENAI_COMPAT_API_KEY", KEY)
    monkeypatch.setenv("OPENAI_COMPAT_MODEL", "env-model")
    handler, seen = recorder(reply(json.dumps(GOOD)))
    judge = Judge(load_settings(), transport=httpx.MockTransport(handler))
    assert judge.judge(ctx()).source == "openai_compat"
    assert str(seen[0].url) == f"{URL}/chat/completions"
    assert json.loads(seen[0].content)["model"] == "env-model"


def test_the_hourly_spend_cap_applies(cfg):
    """A12: once the paid calls reach CS_JUDGE_MAX_USD_PER_HOUR, the service is not called."""
    handler, seen = recorder(reply(json.dumps(GOOD)))
    judge = make_judge(cfg, handler, judge_max_usd_per_hour=cost_usd(PRICED, 1000, 100))
    assert judge.judge(ctx()).source == "openai_compat"
    capped = judge.judge(ctx())
    assert capped.source == "fallback" and "capped" in capped.reason
    assert len(seen) == 1


def test_the_key_never_appears_in_logs_or_verdicts(cfg, caplog):
    echo = httpx.Response(401, json={"error": {"message": f"Incorrect API key provided: {KEY}"}})
    reasons = []
    with caplog.at_level(logging.DEBUG):
        for handler in (recorder(reply(json.dumps(GOOD)))[0], recorder(echo)[0],
                        recorder(NO_JSON_MODE, reply(json.dumps(GOOD)))[0],
                        recorder(httpx.ConnectError("down"))[0]):
            reasons.append(make_judge(cfg, handler, model=UNPRICED).judge(ctx()).reason)
        Judge(replace(setup(cfg), openai_compat_model=""))
    assert "Incorrect API key provided: [key]" in caplog.text   # the echoed error is logged, without the key
    assert KEY not in caplog.text
    assert not any(KEY in r for r in reasons)


# ── the eval ──────────────────────────────────────────────────────────────
def fake_service(monkeypatch, handler):
    """Every httpx.Client the judge makes talks to `handler` instead of the network."""
    real_client = httpx.Client
    monkeypatch.setattr(httpx, "Client",
                        lambda **kw: real_client(**{**kw, "transport": httpx.MockTransport(handler)}))


def test_eval_uses_the_model_flag_and_reports_the_cost(cfg, monkeypatch):
    handler, seen = recorder(reply(json.dumps(GOOD)))
    fake_service(monkeypatch, handler)
    out = run_eval(setup(cfg, model="from-env"), judge="openai_compat", model=PRICED, only="exact_loop")
    assert out["model"] == PRICED and out["cost_known"] is True
    assert {json.loads(r.content)["model"] for r in seen} == {PRICED}
    assert out["sources"] == {"openai_compat": out["n_incidents"]}
    assert out["cost_per_verdict_usd"] == pytest.approx(cost_usd(PRICED, 1000, 100))


def test_eval_says_cost_unknown(cfg, monkeypatch):
    fake_service(monkeypatch, recorder(reply(json.dumps(GOOD)))[0])
    out = run_eval(setup(cfg), judge="openai_compat", model=UNPRICED, only="exact_loop")
    assert out["cost_known"] is False and out["cost_per_verdict_usd"] == 0
    assert "| $ per verdict | cost unknown" in markdown(out)


def test_eval_stops_when_it_is_not_set_up(cfg):
    with pytest.raises(JudgeNotReady, match="OPENAI_COMPAT_BASE_URL"):
        run_eval(replace(setup(cfg), openai_compat_api_key=""), judge="openai_compat", only="exact_loop")


def test_model_flag_works_with_openai_compat(monkeypatch):
    calls = []
    monkeypatch.setattr(judge_eval, "run_eval", lambda *a, **kw: calls.append(kw) or (_ for _ in ()).throw(
        JudgeNotReady("stop here")))
    monkeypatch.setattr("sys.argv", ["judge_eval", "--judge", "openai_compat", "--model", "m"])
    with pytest.raises(SystemExit) as exit_info:
        judge_eval.main()
    assert exit_info.value.code == 1 and calls[0]["model"] == "m" and calls[0]["judge"] == "openai_compat"
