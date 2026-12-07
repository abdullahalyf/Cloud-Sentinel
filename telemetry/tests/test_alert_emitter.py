import hashlib
import hmac
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import httpx
import pytest

from integrations.alerts import emitter


EVENT = {"event": "agent.paused", "agent_id": "beta", "severity": "warn",
         "reason": "বারবার চেষ্টা", "dollars_saved": 1.23,
         "dashboard_url": "https://example.invalid/agents/beta", "ts": "2026-12-01T03:00:00Z"}


@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setattr(emitter, "settings", SimpleNamespace(
        alerts_enabled=True, webhook_url="https://example.invalid/hook",
        webhook_secret="synthetic-secret", alert_min_severity="warn"))
    yield
    assert emitter.flush(10)


def test_signature_matches_transmitted_utf8_bytes(configured, monkeypatch):
    calls = []
    def post(url, *, content, headers, timeout):
        calls.append((url, content, headers, timeout))
        return httpx.Response(200)
    monkeypatch.setattr(httpx, "post", post)
    emitter.emit({**EVENT, "ignored": "extra"})
    assert emitter.flush()
    assert len(calls) == 1
    url, body, headers, timeout = calls[0]
    assert url == "https://example.invalid/hook" and timeout == 3
    assert json.loads(body) == EVENT
    assert headers["X-CS-Signature"] == hmac.new(b"synthetic-secret", body, hashlib.sha256).hexdigest()


@pytest.mark.parametrize("first", ["timeout", 500, 503])
def test_retry_once_for_timeout_or_server_error(configured, monkeypatch, first):
    calls = []
    def post(url, **kwargs):
        calls.append(kwargs["content"])
        if len(calls) == 1:
            if first == "timeout":
                raise httpx.ReadTimeout("timed out")
            return httpx.Response(first)
        return httpx.Response(200)
    monkeypatch.setattr(httpx, "post", post)
    emitter.emit(EVENT)
    assert emitter.flush()
    assert len(calls) == 2 and calls[0] == calls[1]


def test_slow_receiver_never_blocks_caller(configured, monkeypatch):
    started = threading.Event()
    release = threading.Event()
    def post(url, **kwargs):
        started.set()
        assert release.wait(5)
        return httpx.Response(200)
    monkeypatch.setattr(httpx, "post", post)
    try:
        emitter.emit(EVENT)
        assert started.wait(2)
        assert not emitter.flush(0.01)
    finally:
        release.set()
    assert emitter.flush()


def test_disabled_filtered_invalid_and_missing_config_send_nothing(monkeypatch):
    calls = []
    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: calls.append(args))
    for enabled, secret, threshold, event in [
        (False, "secret", "warn", EVENT),
        (True, "", "warn", EVENT),
        (True, "secret", "critical", EVENT),
        (True, "secret", "warn", {**EVENT, "event": "unknown"}),
        (True, "secret", "warn", {**EVENT, "ts": None, "dollars_saved": float("nan")}),
    ]:
        monkeypatch.setattr(emitter, "settings", SimpleNamespace(
            alerts_enabled=enabled, webhook_url="https://example.invalid/hook",
            webhook_secret=secret, alert_min_severity=threshold))
        emitter.emit(event)
    assert emitter.flush()
    assert calls == []


def test_http_400_is_not_retried(configured, monkeypatch):
    calls = []
    def post(url, **kwargs):
        calls.append(url)
        return httpx.Response(400)
    monkeypatch.setattr(httpx, "post", post)
    emitter.emit(EVENT)
    assert emitter.flush()
    assert len(calls) == 1


def test_local_http_server_receives_signed_payload(monkeypatch):
    received = []
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"]))
            received.append((body, self.headers.get("X-CS-Signature")))
            self.send_response(200)
            self.end_headers()
        def log_message(self, *args):
            pass
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setattr(emitter, "settings", SimpleNamespace(
        alerts_enabled=True, webhook_url=f"http://127.0.0.1:{server.server_port}/hook",
        webhook_secret="synthetic-secret", alert_min_severity="warn"))
    try:
        emitter.emit(EVENT)
        assert emitter.flush(10)
        assert len(received) == 1
        body, signature = received[0]
        assert json.loads(body) == EVENT
        assert signature == hmac.new(b"synthetic-secret", body, hashlib.sha256).hexdigest()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
