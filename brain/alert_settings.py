"""
The alert settings of the final-round API (CONTRACTS §12 C2, TM-4):
GET/PUT /v1/alerts/config and POST /v1/alerts/test.

Delivery is Fojle's (integrations/alerts/emitter.py). The API only changes it through the
emitter's configure() and tests it through its send_test(). A change lives in this process only
(the emitter's runtime override): a restart goes back to .env. The secret is never set or shown
here, and only the webhook's host is ever answered, never its path or query.

An emitter without configure() or send_test() is a 501 with a clear message.
"""
from __future__ import annotations

import logging
import threading
from typing import Any, Optional

from shared.contracts import ALERT_SEVERITIES, alert_test_result, alerts_config_view, validate_webhook_url

log = logging.getLogger("brain.alerts")

TEST_TIMEOUT_S = 3.0
FIELDS = ("enabled", "min_severity", "webhook_url")
_GENERIC_ERROR = "the test alert could not be sent"


class AlertsUnavailable(Exception):
    """The alerts module is missing, or it cannot do what was asked (the API answers 501)."""


class BadAlertConfig(ValueError):
    """A PUT body that cannot be used (the API answers 400). Nothing was changed."""


def _load_emitter() -> Optional[Any]:
    try:
        from integrations.alerts import emitter
    except Exception as exc:   # not installed, or it fails to import: the rest of the API still works
        log.warning("alerts module not available: %s", type(exc).__name__)
        return None
    return emitter


def parse_changes(body: Any) -> dict:
    """The fields of a PUT body, checked like the mock checks them. Other keys are ignored."""
    if not isinstance(body, dict):
        raise BadAlertConfig("the body must be a JSON object")
    if "enabled" in body and not isinstance(body["enabled"], bool):
        raise BadAlertConfig("enabled must be true or false")
    if "min_severity" in body and (not isinstance(body["min_severity"], str)
                                   or body["min_severity"] not in ALERT_SEVERITIES):
        raise BadAlertConfig(f"min_severity must be one of {', '.join(ALERT_SEVERITIES)}")
    if "webhook_url" in body:
        if not isinstance(body["webhook_url"], str):
            raise BadAlertConfig("webhook_url must be a string")
        problem = validate_webhook_url(body["webhook_url"])
        if problem:
            raise BadAlertConfig(problem)
    changes = {name: body[name] for name in FIELDS if name in body}
    if "webhook_url" in changes:
        changes["webhook_url"] = changes["webhook_url"].strip()
    return changes


class AlertSettings:
    """What the emitter delivers with: the .env values plus the changes made through the API."""

    def __init__(self, cfg, emitter: Optional[Any] = None):
        self._emitter = emitter if emitter is not None else _load_emitter()
        self._lock = threading.Lock()
        self._state = {
            "enabled": bool(getattr(cfg, "alerts_enabled", False)),
            "min_severity": str(getattr(cfg, "alert_min_severity", "warn") or "warn"),
            "webhook_url": str(getattr(cfg, "webhook_url", "") or "").strip(),
        }
        self._secret = str(getattr(cfg, "webhook_secret", "") or "")

    def _function(self, name: str):
        fn = getattr(self._emitter, name, None)
        if not callable(fn):
            raise AlertsUnavailable(f"alerts module not installed: the alert emitter has no {name}()")
        return fn

    def view(self) -> dict:
        with self._lock:
            state = dict(self._state)
        severity = state["min_severity"] if state["min_severity"] in ALERT_SEVERITIES else "warn"
        return alerts_config_view(state["enabled"], severity, state["webhook_url"], bool(self._secret))

    def update(self, body: Any) -> dict:
        """PUT: check every field first, then change all of them or none."""
        changes = parse_changes(body)
        if changes:
            configure = self._function("configure")
            with self._lock:
                try:
                    configure(**changes)
                except ValueError as exc:   # the emitter checks again; its messages never echo the URL
                    raise BadAlertConfig(str(exc) or "invalid alert settings") from None
                self._state.update(changes)
        return self.view()

    def send_test(self) -> dict:
        """POST: one signed test event through the emitter, with a short timeout."""
        send = self._function("send_test")
        try:
            result = send(timeout=TEST_TIMEOUT_S)
        except Exception as exc:
            log.warning("test alert failed: %s", type(exc).__name__)
            return alert_test_result(False, None, _GENERIC_ERROR)
        result = result if isinstance(result, dict) else {}
        status = result.get("status")
        status = status if isinstance(status, int) and not isinstance(status, bool) else None
        return alert_test_result(bool(result.get("ok")), status, self._safe(result.get("error")))

    def _safe(self, error: Any) -> str:
        """The emitter's error, unless it would show the webhook URL or the secret."""
        text = str(error or "")
        with self._lock:
            url = self._state["webhook_url"]
        secrets = [s for s in (url, self._secret) if s]
        if url:
            from urllib.parse import urlsplit

            parts = urlsplit(url)
            secrets += [p for p in (parts.path, parts.query) if len(p) > 1]
        return _GENERIC_ERROR if any(s in text for s in secrets) else text[:300]
