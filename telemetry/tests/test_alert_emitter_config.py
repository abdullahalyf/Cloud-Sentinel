import hashlib
import hmac
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from types import SimpleNamespace

import httpx
import pytest

from integrations.alerts import emitter


@pytest.fixture(autouse=True)
def config(monkeypatch):
    monkeypatch.setattr(emitter, "settings", SimpleNamespace(
        alerts_enabled=False, webhook_url="https://example.test/hook", webhook_secret="test-secret",
        alert_min_severity="warn"))
    monkeypatch.setattr(emitter, "_overrides", {})
    yield
    assert emitter.flush(5)


def test_runtime_updates_real_delivery_and_filter(monkeypatch):
    sent = []
    monkeypatch.setattr(emitter.httpx, "post", lambda url, **kw: sent.append((url, kw)) or SimpleNamespace(status_code=200))
    event = dict(event="agent.paused", agent_id="a", severity="warn", reason="test",
                 dollars_saved=0, dashboard_url="", ts="2026-12-01T00:00:00Z")
    emitter.emit(event)
    emitter.configure(enabled=True, webhook_url="https://new.example/hook", min_severity="critical")
    emitter.emit(event)
    emitter.configure(min_severity="warn")
    emitter.emit(event)
    assert emitter.flush(5)
    assert len(sent) == 1 and sent[0][0] == "https://new.example/hook"
    assert json.loads(sent[0][1]["content"]) == event
    assert sent[0][1]["headers"]["X-CS-Signature"] == hmac.new(
        b"test-secret", sent[0][1]["content"], hashlib.sha256).hexdigest()
    emitter.configure(webhook_url="")
    emitter.emit(event)
    assert emitter.flush(5) and len(sent) == 1


def test_invalid_updates_are_atomic():
    with pytest.raises(ValueError):
        emitter.configure(enabled=True, webhook_url="http://public.example/path")
    assert emitter._configuration()[0] is False
    with pytest.raises(ValueError):
        emitter.configure(min_severity="oops")


def test_test_event_is_signed_even_when_disabled(monkeypatch):
    calls = []
    monkeypatch.setattr(emitter.httpx, "post", lambda url, **kw: calls.append((url, kw)) or SimpleNamespace(status_code=204))
    assert emitter.send_test(timeout=1.5) == {"ok": True, "status": 204, "error": ""}
    assert len(calls) == 1 and calls[0][1]["timeout"] == 1.5
    body = calls[0][1]["content"]
    assert json.loads(body)["reason"] == "Synthetic alert delivery test"
    assert calls[0][1]["headers"]["X-CS-Signature"] == hmac.new(b"test-secret", body, hashlib.sha256).hexdigest()


@pytest.mark.parametrize("outcome, expected", [(503, "Webhook returned an unsuccessful HTTP status"),
                                                 (httpx.ConnectError("url and test-secret"), "Webhook request failed"),
                                                 (httpx.ReadTimeout("url and test-secret"), "Webhook request timed out")])
def test_test_event_sanitizes_failures(monkeypatch, outcome, expected):
    def post(*args, **kwargs):
        if isinstance(outcome, Exception):
            raise outcome
        return SimpleNamespace(status_code=outcome)
    monkeypatch.setattr(emitter.httpx, "post", post)
    result = emitter.send_test()
    assert result == {"ok": False, "status": outcome if isinstance(outcome, int) else None, "error": expected}


def test_test_event_reports_missing_configuration(monkeypatch):
    emitter.configure(webhook_url="")
    monkeypatch.setattr(emitter.httpx, "post", lambda *a, **k: pytest.fail("unexpected delivery"))
    assert emitter.send_test() == {"ok": False, "status": None, "error": "Webhook URL or signing secret is not configured"}


def test_signed_event_through_real_local_http():
    received = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"]))
            received.append((body, self.headers["X-CS-Signature"]))
            self.send_response(204)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        emitter.configure(webhook_url=f"http://127.0.0.1:{server.server_port}/hook")
        assert emitter.send_test() == {"ok": True, "status": 204, "error": ""}
        assert len(received) == 1
        assert received[0][1] == hmac.new(b"test-secret", received[0][0], hashlib.sha256).hexdigest()
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
