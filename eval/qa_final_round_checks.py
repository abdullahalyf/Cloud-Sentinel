"""Reproducible local final-round checks; emit actual results and temporary evidence."""
from __future__ import annotations

import csv
import hashlib
import hmac
import io
import json
import math
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
ROWS: list[dict] = []
COMMANDS: list[str] = []
PROCESSES: list[subprocess.Popen] = []


def check(name, expected, owner, fn):
    try:
        passed, actual = fn()
        status = 'PASS' if passed else 'FAIL'
    except Exception as exc:
        status, actual = 'FAIL', f'{type(exc).__name__}: {exc}'
    ROWS.append(dict(name=name, expected=expected, actual=actual, status=status,
                     owner='None' if status == 'PASS' else owner))
    print(name, status, actual, flush=True)


def http(base, path, method='GET', payload=None, headers=None, raw=None):
    body = raw if raw is not None else (None if payload is None else json.dumps(payload).encode())
    hdr = dict(headers or {})
    if payload is not None:
        hdr['Content-Type'] = 'application/json'
    req = Request(base + path, data=body, headers=hdr, method=method)
    try:
        with urlopen(req, timeout=8) as res:
            code, text, response_headers = res.status, res.read().decode(), dict(res.headers)
    except HTTPError as exc:
        code, text, response_headers = exc.code, exc.read().decode(), dict(exc.headers)
    try:
        result = json.loads(text)
    except ValueError:
        result = text
    return code, result, response_headers


def port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


def launch(args, env, log):
    COMMANDS.append('python -B ' + ' '.join(args))
    with log.open('w', encoding='utf-8') as output:
        proc = subprocess.Popen([sys.executable, '-B', *args], cwd=ROOT, env=env,
                                stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
                                creationflags=subprocess.CREATE_NO_WINDOW)
    PROCESSES.append(proc)
    return proc


def wait_api(base, proc, log):
    for _ in range(40):
        if proc.poll() is not None:
            raise RuntimeError(log.read_text(encoding='utf-8')[-1500:])
        try:
            code, data, _ = http(base, '/v1/health')
            if code == 200 and data.get('agents_total') == 4:
                return
        except OSError:
            pass
        time.sleep(0.5)
    raise RuntimeError('Brain startup timeout')


def upload(base, content):
    boundary = 'qa-' + secrets.token_hex(12)
    raw = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="incidents.csv"\r\n'
           'Content-Type: text/csv\r\n\r\n').encode() + content + f'\r\n--{boundary}--\r\n'.encode()
    return http(base, '/v1/memory/import', 'POST', raw=raw,
                headers={'Content-Type': 'multipart/form-data; boundary=' + boundary})[:2]


def run():
    assert not (ROOT / '.env').exists(), 'Repository .env must be absent'
    sha = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    branch = subprocess.check_output(['git', 'branch', '--show-current'], cwd=ROOT, text=True).strip()
    assert branch == 'orin/final-round-qa', 'Wrong branch'
    runtime = Path(tempfile.mkdtemp(prefix='cloudsentinel-final-qa-'))
    env = os.environ.copy()
    for key in list(env):
        if key.startswith(('CS_', 'SUPABASE_', 'ANTHROPIC_', 'GEMINI_', 'OPENAI_COMPAT_', 'PHOENIX_', 'OTEL_')):
            env.pop(key)
    env.update(CS_MEMORY_ENABLED='true', CS_EMBED_PROVIDER='hash', JUDGE_PROVIDER='fallback',
               CS_API_HOST='127.0.0.1', LOCAL_DB_PATH=str(runtime / 'qa.db'),
               PYTHONDONTWRITEBYTECODE='1', PYTHON_DOTENV_DISABLED='1', PYTHONIOENCODING='utf-8')
    secret, token = secrets.token_hex(32), secrets.token_hex(32)
    received = []

    class Receiver(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            raw = self.rfile.read(int(self.headers.get('Content-Length', '0')))
            valid = hmac.compare_digest(self.headers.get('X-CS-Signature', ''),
                                        hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest())
            received.append({'path': self.path, 'valid': valid, 'event': json.loads(raw)})
            self.send_response(401 if not valid else (503 if self.path == '/fail' else 202))
            self.end_headers()
            self.wfile.write(b'{}')

    receiver = ThreadingHTTPServer(('127.0.0.1', 0), Receiver)
    thread = threading.Thread(target=receiver.serve_forever, daemon=True)
    thread.start()
    receiver_url = f'http://127.0.0.1:{receiver.server_port}'
    env.update(CS_API_PORT=str(port()), CS_ALERTS_ENABLED='true',
               CS_WEBHOOK_URL=receiver_url + '/ok', CS_WEBHOOK_SECRET=secret)
    base = 'http://127.0.0.1:' + env['CS_API_PORT']
    log = runtime / 'brain.log'
    try:
        brain = launch(['-m', 'brain', '--fake', '--no-auto-rogue'], env, log)
        wait_api(base, brain, log)
        time.sleep(2)
        print('Runtime:', runtime, 'API:', base, flush=True)

        def seed():
            code, data, _ = http(base, '/v1/memory/recent?limit=100')
            items = data.get('items', [])
            records = [json.loads(line) for line in (ROOT / 'telemetry/memory/seed_data/demo_incidents.jsonl').read_text(encoding='utf-8').splitlines() if line.strip()]
            expected = {'demo:shopbd:' + item['id'] for item in records}
            actual = {item.get('doc_id') for item in items}
            command = [sys.executable, '-B', '-m', 'telemetry.memory.seed', '--demo']
            COMMANDS.append('python -B -m telemetry.memory.seed --demo (same temporary DB/environment)')
            proc = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, timeout=20)
            _, again, _ = http(base, '/v1/memory/recent?limit=100')
            count = len(again.get('items', []))
            ok = code == 200 and len(records) == 20 and actual == expected and count == 20 and proc.returncode == 0 and all(x['source'] == 'synthetic' and x['company'] == 'ShopBD' for x in records)
            return ok, f'HTTP {code}; {len(items)} exact demo IDs, all fixture records synthetic/ShopBD={all(x["source"] == "synthetic" and x["company"] == "ShopBD" for x in records)}; reseed exit {proc.returncode}, count {count}; {proc.stdout.strip()}'
        check('FQA-01 Demo seed and idempotence', '20 bundled synthetic ShopBD IDs; reseed adds none', 'Fojle (telemetry/memory)', seed)

        def roi():
            code, data, _ = http(base, '/v1/roi')
            fields = {'total_spend_usd', 'spend_by_agent', 'saved_usd', 'saved_by_action', 'interventions', 'tasks_total', 'tasks_succeeded', 'tasks_by_agent', 'formula'}
            total = data.get('total_spend_usd', -1)
            summed = sum(data.get('spend_by_agent', {}).values())
            ok = code == 200 and fields <= data.keys() and math.isfinite(total) and total > 0 and abs(total - summed) <= (len(data.get('spend_by_agent', {})) + 1) * 0.00005 + 1e-12
            return ok, f'HTTP {code}; required fields={fields <= data.keys()}; total_spend_usd={total}, agent sum={summed} (4-decimal per-agent rounding allowance), saved_usd={data.get("saved_usd")}, interventions={data.get("interventions")}, tasks_total={data.get("tasks_total")}'
        check('FQA-02 ROI endpoint', 'HTTP 200, finite nonnegative spend, required fields and consistent agent totals', 'Orin (eval/roi.py); Tamjid (brain API)', roi)

        fixture = (ROOT / 'telemetry/memory/examples/incident-history.sample.csv').read_bytes()
        check('FQA-03 CSV initial import', 'HTTP 200; imported=20, skipped=0, errors=[]', 'Fojle (telemetry/memory importer); Tamjid (API)',
              lambda: (lambda c, d: (c == 200 and d == {'imported': 20, 'skipped': 0, 'errors': []}, f'HTTP {c}; {json.dumps(d)}'))(*upload(base, fixture)))
        check('FQA-04 CSV duplicate import', 'HTTP 200; imported=0, skipped=20, errors=[]', 'Fojle (telemetry/memory importer)',
              lambda: (lambda c, d: (c == 200 and d == {'imported': 0, 'skipped': 20, 'errors': []}, f'HTTP {c}; {json.dumps(d)}'))(*upload(base, fixture)))

        def bangla():
            query = 'অর্ডার API ব্যর্থ হলে agent বারবার চেষ্টা করে।'
            code, data, _ = http(base, '/v1/memory/search?' + urlencode({'q': query, 'k': 3}))
            items = data.get('items', [])
            relevant = [x for x in items if 'অর্ডার API ব্যর্থ' in x.get('doc', {}).get('text', '')]
            return code == 200 and data.get('enabled') is True and bool(relevant), f'HTTP {code}; query={query}; {len(items)} matches; exact Bangla fixture hits={len(relevant)}; IDs={[x.get("doc", {}).get("doc_id") for x in items]}'
        check('FQA-05 Bangla search after import', 'UTF-8 query returns imported Bangla incident among top 3; no cross-language claim', 'Fojle (telemetry/memory); Tamjid (search API)', bangla)

        def broken():
            header = fixture.decode('utf-8-sig').splitlines()[0]
            cases = {'header': b'wrong,columns\nx,y\n',
                     'fields': (header + '\nbeta,infinite_loop,synthetic,synthetic,synthetic,invalid,not-a-date\n').encode(),
                     'syntax': (header + '\n"unterminated\n').encode()}
            details, passed = {}, True
            for name, content in cases.items():
                code, data = upload(base, content)
                passed &= code == 200 and data.get('imported') == 0 and data.get('skipped') == 0 and bool(data.get('errors')) and all(x.get('line', 0) >= 1 and x.get('message') for x in data.get('errors', []))
                details[name] = {'http': code, **data}
            return passed, json.dumps(details)
        check('FQA-06 Broken CSV errors', 'Bad header, invalid fields, malformed quote produce line-numbered errors and import nothing', 'Fojle (telemetry/memory importer)', broken)

        def alert_success():
            start = len(received)
            code, data, _ = http(base, '/v1/alerts/test', 'POST')
            deliveries = received[start:]
            ok = code == 200 and data.get('ok') is True and data.get('status') == 202 and len(deliveries) == 1 and deliveries[0]['valid']
            return ok, f'HTTP {code}; {json.dumps(data)}; receiver count={len(deliveries)}, valid HMAC-SHA256 over raw UTF-8 bytes={bool(deliveries) and all(x["valid"] for x in deliveries)}'
        check('FQA-07 Signed alert success', 'Receiver validates exact raw-body signature; test API reports ok=true, status=202', 'Fojle (integrations/alerts); Tamjid (alerts API)', alert_success)

        def engine_alert():
            start = len(received)
            code, command, _ = http(base, '/v1/agents/beta/commands', 'POST', {'command': 'GO_ROGUE', 'params': {'kind': 'paraphrase_loop'}, 'requested_by': 'terminal', 'reason': 'Synthetic final-round QA'})
            for _ in range(24):
                events = [x for x in received[start:] if x['event'].get('agent_id') == 'beta']
                if any(x['event'].get('event') == 'agent.paused' for x in events): break
                time.sleep(0.5)
            _, roi_data, _ = http(base, '/v1/roi')
            names = [x['event'].get('event') for x in events]
            return code == 200 and 'agent.paused' in names and all(x['valid'] for x in events) and roi_data.get('saved_usd', 0) > 0, f'Command HTTP {code}; events={names}; all signatures valid={all(x["valid"] for x in events)}; ROI saved_usd={roi_data.get("saved_usd")}, interventions={roi_data.get("interventions")}'
        check('FQA-08 Engine signed alert and ROI after pause', 'Real fake-fleet loop emits signed agent.paused; ROI savings become positive', 'Tamjid (engine/hooks); Fojle (emitter); Orin (ROI)', engine_alert)

        def alert_failure():
            config_code, _, _ = http(base, '/v1/alerts/config', 'PUT', {'webhook_url': receiver_url + '/fail'})
            start = len(received)
            code, data, _ = http(base, '/v1/alerts/test', 'POST')
            deliveries = received[start:]
            health_code, _, _ = http(base, '/v1/health')
            return config_code == code == health_code == 200 and data.get('ok') is False and data.get('status') == 503 and bool(data.get('error')) and bool(deliveries) and all(x['valid'] for x in deliveries), f'Config HTTP {config_code}; test HTTP {code}, {json.dumps(data)}; signed receiver requests={len(deliveries)}; health HTTP {health_code}'
        check('FQA-09 Alert failure response', 'Fake receiver 503 is reported as ok=false/status=503; API stays healthy', 'Fojle (emitter); Tamjid (alerts API)', alert_failure)

        def no_secret():
            safe_env = dict(env)
            safe_env.pop('CS_WEBHOOK_SECRET', None)
            proc = subprocess.run([sys.executable, '-B', '-c', 'from integrations.alerts.emitter import send_test; import json; print(json.dumps(send_test()))'], cwd=ROOT, env=safe_env, text=True, capture_output=True, timeout=10)
            data = json.loads(proc.stdout.strip())
            return proc.returncode == 0 and data.get('ok') is False and data.get('status') is None and bool(data.get('error')), f'Emitter without signing secret: {json.dumps(data)}'
        check('FQA-10 Alert missing-secret rejection', 'No unsigned delivery; explicit configuration error', 'Fojle (integrations/alerts)', no_secret)

        def public_without_token():
            args = ['-m', 'brain.mcp_server', '--http', '--host', '0.0.0.0', '--port', str(port())]
            COMMANDS.append('python -B ' + ' '.join(args) + ' (CS_API_TOKEN unset)')
            proc = subprocess.run([sys.executable, '-B', *args], cwd=ROOT, env=env, text=True, capture_output=True, timeout=15)
            text = proc.stdout + proc.stderr
            return proc.returncode != 0 and 'refusing to serve MCP' in text, f'Exit {proc.returncode}; refusal message present={"refusing to serve MCP" in text}; public socket never served'
        check('FQA-11 MCP public bind without token', 'Nonzero exit and explicit refusal before binding', 'Tamjid (brain/mcp_pkg)', public_without_token)

        mcp_env = dict(env, CS_API_TOKEN=token)
        mcp_port = port()
        mcp_base = f'http://127.0.0.1:{mcp_port}'
        mcp_log = runtime / 'mcp.log'
        mcp = launch(['-m', 'brain.mcp_server', '--http', '--readonly', '--host', '127.0.0.1', '--port', str(mcp_port), '--api-url', base], mcp_env, mcp_log)
        for _ in range(30):
            if mcp.poll() is not None: raise RuntimeError(mcp_log.read_text(encoding='utf-8')[-1500:])
            try:
                with socket.create_connection(('127.0.0.1', mcp_port), timeout=0.5): break
            except OSError: time.sleep(0.3)
        initialize = {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2025-06-18', 'capabilities': {}, 'clientInfo': {'name': 'orin-local-qa', 'version': '1'}}}
        for label, authorization in [('missing', None), ('wrong', 'Bearer intentionally-wrong-qa-token'), ('correct', 'Bearer ' + token)]:
            def probe(label=label, authorization=authorization):
                headers = {'Accept': 'application/json, text/event-stream'}
                if authorization: headers['Authorization'] = authorization
                code, data, rh = http(mcp_base, '/mcp', 'POST', initialize, headers)
                if label == 'correct':
                    ok = code == 200 and 'serverInfo' in str(data)
                    return ok, f'Initialize HTTP {code}; serverInfo present={"serverInfo" in str(data)}'
                ok = code == 401 and data.get('detail') == 'missing or wrong bearer token' and rh.get('www-authenticate', rh.get('WWW-Authenticate')) == 'Bearer'
                return ok, f'HTTP {code}; {json.dumps(data)}; WWW-Authenticate={rh.get("www-authenticate", rh.get("WWW-Authenticate"))}'
            check({'missing': 'FQA-12', 'wrong': 'FQA-13', 'correct': 'FQA-14'}[label] + ' MCP ' + label + ' bearer token', 'HTTP 200 and initialized server' if label == 'correct' else 'HTTP 401, Bearer challenge, generic rejection', 'Tamjid (brain/mcp_pkg)', probe)
    finally:
        for proc in reversed(PROCESSES):
            if proc.poll() is None:
                subprocess.run(['taskkill', '/PID', str(proc.pid), '/T', '/F'], capture_output=True)
        receiver.shutdown()
        receiver.server_close()
        date = datetime.now(ZoneInfo('Asia/Dhaka')).isoformat(timespec='seconds')
        report = {'date': date, 'sha': sha, 'branch': branch, 'runtime': str(runtime), 'api': base, 'rows': ROWS, 'commands': COMMANDS}
        (runtime / 'results.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print('EVIDENCE', runtime / 'results.json', flush=True)
    return report


if __name__ == '__main__':
    report = run()
    print('SUMMARY', json.dumps({'passed': sum(x['status'] == 'PASS' for x in ROWS), 'failed': sum(x['status'] == 'FAIL' for x in ROWS)}))
    raise SystemExit(any(x['status'] == 'FAIL' for x in ROWS))
