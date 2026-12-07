"""Configuration tests for signed alert delivery."""
import pytest

from shared.config import load_settings


@pytest.mark.parametrize("variable,attribute,expected", [
    ("CS_ALERTS_ENABLED", "alerts_enabled", False),
    ("CS_WEBHOOK_URL", "webhook_url", ""),
    ("CS_WEBHOOK_SECRET", "webhook_secret", ""),
    ("CS_ALERT_MIN_SEVERITY", "alert_min_severity", "warn"),
    ("CS_DASHBOARD_URL", "dashboard_url", ""),
])
def test_alert_defaults(monkeypatch, variable, attribute, expected):
    monkeypatch.delenv(variable, raising=False)
    assert getattr(load_settings(), attribute) == expected


@pytest.mark.parametrize("variable,attribute,value,expected", [
    ("CS_ALERTS_ENABLED", "alerts_enabled", "true", True),
    ("CS_WEBHOOK_URL", "webhook_url", "https://example.invalid/test", "https://example.invalid/test"),
    ("CS_WEBHOOK_SECRET", "webhook_secret", "synthetic-test-secret", "synthetic-test-secret"),
    ("CS_ALERT_MIN_SEVERITY", "alert_min_severity", "CRITICAL", "critical"),
])
def test_alert_overrides(monkeypatch, variable, attribute, value, expected):
    monkeypatch.setenv(variable, value)
    assert getattr(load_settings(), attribute) == expected


def test_configured_dashboard_reaches_engine_alert(monkeypatch):
    from brain import alert_hooks

    monkeypatch.setenv("CS_DASHBOARD_URL", "https://example.invalid/fleet")
    events = []
    monkeypatch.setattr(alert_hooks, "emit", events.append)
    alert_hooks.notify("agent.paused", "beta", "critical", "synthetic", config=load_settings())
    assert events[0]["dashboard_url"] == "https://example.invalid/fleet"
