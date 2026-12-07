"""
Tests for shared/config.py — the env parsing.

The bug these cover: `.env.example` writes `CS_API_TOKEN=                    # set to
require header X-CS-Token on the C2 API`. python-dotenv keeps that comment as the
VALUE, so an unset setting silently becomes the comment text. `CS_API_TOKEN` then
demanded a header equal to "# set to require header X-CS-Token on the C2 API",
which locked out every legitimate client — the whole API returned 401.
"""
from __future__ import annotations

import pytest

from shared.config import _bool, _float, _int, _strip_comment


# ── the comment stripper ───────────────────────────────────────────────────
def test_an_empty_value_with_a_comment_becomes_empty():
    assert _strip_comment("# set to require header X-CS-Token on the C2 API") == ""


def test_a_value_with_a_trailing_comment_keeps_the_value():
    assert _strip_comment("auto              # auto | claude | gemini | fallback") == "auto"


def test_a_value_without_a_comment_is_untouched():
    assert _strip_comment("http://localhost:8000") == "http://localhost:8000"


def test_a_hash_inside_a_value_survives():
    """`abc#def` is a value, not a value plus a comment."""
    assert _strip_comment("abc#def") == "abc#def"


def test_a_hash_after_whitespace_is_a_comment():
    assert _strip_comment("abc # def") == "abc"


# ── the typed getters ──────────────────────────────────────────────────────
def test_str_drops_an_inline_comment(monkeypatch):
    monkeypatch.setenv("CS_TEST_STR", "value   # a comment")
    assert _str_value("CS_TEST_STR") == "value"


def test_int_drops_an_inline_comment(monkeypatch):
    monkeypatch.setenv("CS_TEST_INT", "42   # a comment")
    assert _int("CS_TEST_INT", 0) == 42


def test_int_falls_back_when_the_value_is_garbage(monkeypatch):
    monkeypatch.setenv("CS_TEST_INT", "not a number")
    assert _int("CS_TEST_INT", 7) == 7


def test_float_drops_an_inline_comment(monkeypatch):
    monkeypatch.setenv("CS_TEST_FLOAT", "0.6   # a comment")
    assert _float("CS_TEST_FLOAT", 0.0) == 0.6


def test_bool_drops_an_inline_comment(monkeypatch):
    monkeypatch.setenv("CS_TEST_BOOL", "true   # a comment")
    assert _bool("CS_TEST_BOOL", False) is True


def test_bool_reads_the_usual_spellings(monkeypatch):
    for raw, want in (("1", True), ("yes", True), ("on", True), ("true", True),
                      ("0", False), ("no", False), ("off", False), ("false", False)):
        monkeypatch.setenv("CS_TEST_BOOL", raw)
        assert _bool("CS_TEST_BOOL", not want) is want


def _str_value(name: str) -> str:
    from shared.config import _str

    return _str(name)


# ── the OpenAI-compatible judge settings (TM-2) ────────────────────────────
OPENAI_COMPAT_VARS = ("OPENAI_COMPAT_BASE_URL", "OPENAI_COMPAT_API_KEY", "OPENAI_COMPAT_MODEL")


def test_openai_compat_settings_are_empty_by_default(monkeypatch):
    from shared.config import load_settings

    for name in OPENAI_COMPAT_VARS:
        monkeypatch.delenv(name, raising=False)
    s = load_settings()
    assert (s.openai_compat_base_url, s.openai_compat_api_key, s.openai_compat_model) == ("", "", "")


def test_openai_compat_settings_come_from_the_environment(monkeypatch):
    from shared.config import load_settings

    monkeypatch.setenv("OPENAI_COMPAT_BASE_URL", "https://example.invalid/v1/")
    monkeypatch.setenv("OPENAI_COMPAT_API_KEY", "test-placeholder")
    monkeypatch.setenv("OPENAI_COMPAT_MODEL", "some-model")
    s = load_settings()
    assert s.openai_compat_base_url == "https://example.invalid/v1"     # no trailing slash
    assert (s.openai_compat_api_key, s.openai_compat_model) == ("test-placeholder", "some-model")


def test_the_openai_compat_key_is_not_in_the_printed_settings(monkeypatch):
    from shared.config import load_settings

    monkeypatch.setenv("OPENAI_COMPAT_API_KEY", "test-placeholder-must-not-show")
    s = load_settings()
    assert "test-placeholder-must-not-show" not in repr(s) and "test-placeholder-must-not-show" not in str(s)


@pytest.mark.parametrize("provider", ["ollama", "openai_compat"])
def test_the_new_judges_are_used_only_when_asked_for(monkeypatch, provider):
    from shared.config import load_settings

    monkeypatch.setenv("JUDGE_PROVIDER", provider)
    assert load_settings().judge == provider
    monkeypatch.setenv("JUDGE_PROVIDER", "auto")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("OPENAI_COMPAT_API_KEY", "test-placeholder")
    assert load_settings().judge == "fallback"


def test_env_example_leaves_the_openai_compat_values_empty():
    from pathlib import Path

    lines = Path(".env.example").read_text(encoding="utf-8").splitlines()
    for name in OPENAI_COMPAT_VARS:
        values = [line.split("=", 1)[1] for line in lines if line.startswith(name + "=")]
        assert len(values) == 1 and _strip_comment(values[0]) == "", name
