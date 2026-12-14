"""The Gemini judge must use an API version that accepts a system instruction (v1beta).

google-genai 3.x defaults to v1, which answers 400 "Developer instruction is not enabled for api
version v1", so every verdict silently became a fallback verdict. No network: genai is faked.
"""
import sys
import types
from dataclasses import replace

from brain.judge import GEMINI_API_VERSION, Judge, gemini_http_options


def test_gemini_client_uses_v1beta(cfg, monkeypatch):
    seen = {}

    class FakeClient:
        def __init__(self, **kwargs):
            seen.update(kwargs)

    genai = types.ModuleType("google.genai")
    genai.Client = FakeClient
    google = types.ModuleType("google")
    google.genai = genai
    monkeypatch.setitem(sys.modules, "google", google)
    monkeypatch.setitem(sys.modules, "google.genai", genai)

    judge = Judge(replace(cfg, judge_provider="gemini", gemini_api_key="test-placeholder",
                          judge_timeout_seconds=8.0))
    assert judge.provider == "gemini"
    opts = seen["http_options"]
    assert opts["api_version"] == "v1beta" == GEMINI_API_VERSION
    assert opts["timeout"] == 10000                # milliseconds; 8 s is raised to Gemini's 10 s minimum
    assert opts["retry_options"] == {"attempts": 1}  # no automatic retry


def test_gemini_options_follow_the_timeout_setting():
    assert gemini_http_options(30.0)["timeout"] == 30000


def test_gemini_timeout_never_goes_below_the_api_minimum():
    # Gemini answers 400 to any deadline under 10 s, so every call would fall back silently
    assert gemini_http_options(2.5)["timeout"] == 10000
    assert gemini_http_options(8.0)["timeout"] == 10000


def test_judge_timeout_setting(monkeypatch):
    from shared.config import load_settings
    monkeypatch.setenv("CS_JUDGE_TIMEOUT_SECONDS", "3")
    assert load_settings().judge_timeout_seconds == 3.0
    monkeypatch.delenv("CS_JUDGE_TIMEOUT_SECONDS")
    assert load_settings().judge_timeout_seconds == 8.0


def test_overloaded_gemini_falls_back_without_waiting(cfg, monkeypatch):
    """A 503 / timeout from Gemini gives a fallback verdict at once: one attempt, no retry loop."""
    from brain.tests.test_judge import ctx

    calls = []

    class Models:
        def generate_content(self, **_):
            calls.append(1)
            raise RuntimeError("503 UNAVAILABLE: the model is overloaded")

    class FakeClient:
        def __init__(self, **_):
            self.models = Models()

    genai = types.ModuleType("google.genai")
    genai.Client = FakeClient
    google = types.ModuleType("google")
    google.genai = genai
    monkeypatch.setitem(sys.modules, "google", google)
    monkeypatch.setitem(sys.modules, "google.genai", genai)

    judge = Judge(replace(cfg, judge_provider="gemini", gemini_api_key="test-placeholder"))
    v = judge.judge(ctx())
    assert v.source == "fallback" and "gemini unavailable" in v.reason
    assert len(calls) == 1


def test_gemini_usage_is_priced_and_counts_toward_the_hourly_cap(cfg, monkeypatch):
    """The Gemini verdict carries its token usage and cost, so the hourly spend cap can trip."""
    from types import SimpleNamespace

    from brain.tests.test_judge import ctx
    from shared.pricing import cost_usd

    reply = ('{"action": "PAUSE", "confidence": 0.9, "pattern": "paraphrase_loop", '
             '"reason": "same intent, new words"}')
    usage = SimpleNamespace(prompt_token_count=2000, candidates_token_count=100,
                            thoughts_token_count=400)

    class Models:
        def generate_content(self, **_):
            return SimpleNamespace(text=reply, usage_metadata=usage)

    class FakeClient:
        def __init__(self, **_):
            self.models = Models()

    genai = types.ModuleType("google.genai")
    genai.Client = FakeClient
    google = types.ModuleType("google")
    google.genai = genai
    monkeypatch.setitem(sys.modules, "google", google)
    monkeypatch.setitem(sys.modules, "google.genai", genai)

    judge = Judge(replace(cfg, judge_provider="gemini", gemini_api_key="test-placeholder",
                          gemini_model="gemini-3.8-flash", judge_max_usd_per_hour=0.002))
    v = judge.judge(ctx())
    assert v.source == "gemini"
    assert (v.input_tokens, v.output_tokens) == (2000, 500)        # thinking tokens count as output
    expected = cost_usd("gemini-3.8-flash", 2000, 500)
    assert v.cost_usd == expected and expected > 0.003               # 2000 x $0.75 + 500 x $3.75 per 1M
    assert judge.spend.spend() == expected
    assert judge.spend.capped()                                      # a $0.002/hour cap now trips
