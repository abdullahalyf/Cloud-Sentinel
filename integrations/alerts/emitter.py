"""Send signed C4 webhook events without blocking the engine."""
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import hmac
import json
import logging
import queue
import threading

import httpx

from shared.config import settings
from shared.contracts import validate_webhook_url


log = logging.getLogger(__name__)
EVENTS = frozenset({"incident.opened", "agent.paused", "agent.killed", "tool.held", "agent.healed"})
SEVERITIES = {"warn": 1, "critical": 2}
FIELDS = ("event", "agent_id", "severity", "reason", "dollars_saved", "dashboard_url", "ts")
TIMEOUT_SECONDS = 3.0
MAX_PENDING = 1000


@dataclass(frozen=True)
class Delivery:
    url: str
    body: bytes
    signature: str


_queue: queue.Queue = queue.Queue(maxsize=MAX_PENDING)
_thread: threading.Thread | None = None
_lock = threading.Lock()
_config_lock = threading.Lock()
_overrides: dict = {}


def configure(enabled=None, webhook_url=None, min_severity=None) -> None:
    """Atomically update process-local delivery settings; the secret stays in settings."""
    changes = {}
    if enabled is not None:
        if not isinstance(enabled, bool):
            raise ValueError("enabled must be a boolean")
        changes["alerts_enabled"] = enabled
    if webhook_url is not None:
        if not isinstance(webhook_url, str):
            raise ValueError("webhook URL must be a string")
        error = validate_webhook_url(webhook_url)
        if error:
            raise ValueError(error)
        changes["webhook_url"] = webhook_url.strip()
    if min_severity is not None:
        if not isinstance(min_severity, str) or min_severity not in SEVERITIES:
            raise ValueError("min_severity must be warn or critical")
        changes["alert_min_severity"] = min_severity
    with _config_lock:
        _overrides.update(changes)


def _configuration():
    with _config_lock:
        return (_overrides.get("alerts_enabled", getattr(settings, "alerts_enabled", False)),
                _overrides.get("webhook_url", getattr(settings, "webhook_url", "")),
                _overrides.get("alert_min_severity", getattr(settings, "alert_min_severity", "warn")),
                getattr(settings, "webhook_secret", ""))


def _delivery(event: dict, url: str, secret: str) -> Delivery:
    body = json.dumps({field: event[field] for field in FIELDS}, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")
    signature = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return Delivery(url, body, signature)


def send_test(timeout: float = 3.0) -> dict:
    """Send one signed synthetic event immediately, even if delivery is disabled."""
    _, url, _, secret = _configuration()
    if not url or not secret:
        return {"ok": False, "status": None, "error": "Webhook URL or signing secret is not configured"}
    if validate_webhook_url(url):
        return {"ok": False, "status": None, "error": "Webhook URL is invalid"}
    event = {"event": "agent.paused", "agent_id": "test-alert", "severity": "warn",
             "reason": "Synthetic alert delivery test", "dollars_saved": 0,
             "dashboard_url": "", "ts": datetime.now(timezone.utc).isoformat()}
    try:
        delivery = _delivery(event, url, secret)
        response = httpx.post(delivery.url, content=delivery.body,
                              headers={"Content-Type": "application/json", "X-CS-Signature": delivery.signature},
                              timeout=timeout, follow_redirects=False)
        ok = 200 <= response.status_code < 300
        return {"ok": ok, "status": response.status_code,
                "error": "" if ok else "Webhook returned an unsuccessful HTTP status"}
    except httpx.TimeoutException:
        return {"ok": False, "status": None, "error": "Webhook request timed out"}
    except Exception:
        return {"ok": False, "status": None, "error": "Webhook request failed"}


def _deliver(delivery: Delivery) -> None:
    headers = {"Content-Type": "application/json", "X-CS-Signature": delivery.signature}
    for attempt in range(2):
        try:
            response = httpx.post(delivery.url, content=delivery.body, headers=headers, timeout=TIMEOUT_SECONDS)
            if response.status_code < 400:
                return
            if response.status_code < 500 or attempt == 1:
                log.warning("Alert webhook returned HTTP %d", response.status_code)
                return
        except httpx.TimeoutException:
            if attempt == 1:
                log.warning("Alert webhook timed out after retry")
        except httpx.HTTPError:
            log.warning("Alert webhook delivery failed")
            return


def _work() -> None:
    while True:
        item = _queue.get()
        try:
            if isinstance(item, threading.Event):
                item.set()
            else:
                _deliver(item)
        except Exception:
            log.warning("Alert delivery worker encountered an error")
        finally:
            _queue.task_done()


def emit(event: dict) -> None:
    """Queue a signed event, silently ignoring disabled or filtered alerts."""
    global _thread
    try:
        enabled, url, threshold, secret = _configuration()
        if not enabled:
            return
        if not url or not secret or threshold not in SEVERITIES:
            log.warning("Alert webhook is not configured")
            return
        if event.get("event") not in EVENTS or event.get("severity") not in SEVERITIES:
            log.warning("Invalid alert event or severity")
            return
        if SEVERITIES[event["severity"]] < SEVERITIES[threshold]:
            return
        delivery = _delivery(event, url, secret)
        with _lock:
            if _thread is None or not _thread.is_alive():
                _thread = threading.Thread(target=_work, name="alert-webhook", daemon=True)
                _thread.start()
            _queue.put_nowait(delivery)
    except queue.Full:
        log.warning("Alert queue is full; alert was dropped")
    except Exception:
        log.warning("Could not enqueue alert")


def flush(timeout: float = 5.0) -> bool:
    """Wait for queued alerts submitted before this call; intended for shutdown and tests."""
    barrier = threading.Event()
    with _lock:
        if _thread is None or not _thread.is_alive():
            return True
        try:
            _queue.put_nowait(barrier)
        except queue.Full:
            return False
    return barrier.wait(timeout)
