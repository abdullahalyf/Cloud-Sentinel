"""Start isolated local services and execute the real dashboard audit checks."""
from __future__ import annotations

import csv
import hashlib
import hmac
import json
import os
from pathlib import Path
import runpy
import secrets
import socket
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.request import urlopen
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / 'dashboard/web'
RUNTIME = Path(tempfile.mkdtemp(prefix='cloudsentinel-dashboard-qa-'))
PROCESSES = []
COMMANDS = []


def port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def stop(proc):
    if proc is not None and proc.poll() is None:
        subprocess.run(['taskkill', '/PID', str(proc.pid), '/T', '/F'], capture_output=True)
        proc.wait(timeout=10)


def launch(command, env, name, cwd=ROOT):
    COMMANDS.append({'name': name, 'command': command, 'cwd': str(cwd)})
    with (RUNTIME / (name + '.log')).open('w', encoding='utf-8') as out:
        proc = subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                stdout=out, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
    PROCESSES.append(proc)
    return proc


def ready(url, proc):
    for _ in range(80):
        if proc.poll() is not None:
            raise RuntimeError(f'Process {proc.pid} exited {proc.returncode} before {url}')
        try:
            with urlopen(url, timeout=1) as r:
                if r.status == 200:
                    return
        except OSError:
            pass
        time.sleep(0.3)
    raise RuntimeError('Startup timeout: ' + url)


def main():
    assert not (ROOT / '.env').exists()
    assert subprocess.check_output(['git', 'branch', '--show-current'], cwd=ROOT, text=True).strip() == 'orin/final-round-qa'
    sha = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    env = os.environ.copy()
    for key in list(env):
        if key.startswith(('CS_', 'SUPABASE_', 'ANTHROPIC_', 'GEMINI_', 'OPENAI_COMPAT_', 'PHOENIX_', 'OTEL_', 'VITE_')):
            env.pop(key)
    api_port, web_port = port(), port()
    env.update(CS_MEMORY_ENABLED='true', CS_EMBED_PROVIDER='hash', JUDGE_PROVIDER='fallback',
               CS_API_HOST='127.0.0.1', CS_API_PORT=str(api_port),
               PYTHONDONTWRITEBYTECODE='1', PYTHON_DOTENV_DISABLED='1', PYTHONIOENCODING='utf-8')
    secret = secrets.token_hex(32)
    state = {'fail': False, 'events': []}

    class Receiver(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.path.startswith('/cold/'):
                self.send_response(503)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(b'{"detail":"Synthetic cold-start service unavailable"}')
                return
            if self.path == '/control/fail':
                state['fail'] = True
            if self.path == '/control/success':
                state['fail'] = False
            body = json.dumps(state).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(body)
            if self.path == '/control/shutdown':
                def close_receiver():
                    self.server.shutdown()
                    self.server.server_close()
                threading.Thread(target=close_receiver, daemon=True).start()

        def do_POST(self):
            raw = self.rfile.read(int(self.headers.get('Content-Length', '0')))
            valid = hmac.compare_digest(self.headers.get('X-CS-Signature', ''),
                                        hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest())
            state['events'].append({'valid': valid, 'event': json.loads(raw).get('event')})
            self.send_response(401 if not valid else (503 if state['fail'] else 202))
            self.end_headers()
            self.wfile.write(b'{}')

    receiver = ThreadingHTTPServer(('127.0.0.1', 0), Receiver)
    threading.Thread(target=receiver.serve_forever, daemon=True).start()
    fixture = runpy.run_path(str(ROOT / 'dashboard/design/fixtures/local-judge.py'))
    judge = ThreadingHTTPServer(('127.0.0.1', 0), fixture['LocalJudge'])
    threading.Thread(target=judge.serve_forever, daemon=True).start()
    api = f'http://127.0.0.1:{api_port}'
    web = f'http://127.0.0.1:{web_port}'
    config = {'root': str(ROOT), 'runtime': str(RUNTIME), 'api': api, 'web': web,
              'receiver': f'http://127.0.0.1:{receiver.server_port}'}
    sample = list(csv.DictReader((ROOT / 'dashboard/design/fixtures/structured-fix.csv').open(encoding='utf-8')))
    sample[0]['pattern'] = 'semantic_loop'
    supported = RUNTIME / 'structured-fix-semantic.csv'
    with supported.open('w', encoding='utf-8', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=list(sample[0]))
        writer.writeheader()
        writer.writerows(sample)
    config['supportedFixture'] = str(supported)
    config_file = RUNTIME / 'config.json'
    config_file.write_text(json.dumps(config), encoding='utf-8')
    start = datetime.now(ZoneInfo('Asia/Dhaka')).isoformat(timespec='seconds')
    phase_results = []
    brain = vite = None

    def brain_start(name, overrides=None):
        child_env = dict(env, LOCAL_DB_PATH=str(RUNTIME / (name + '.db')), CS_WEBHOOK_SECRET=secret)
        child_env.update(overrides or {})
        proc = launch([sys.executable, '-B', '-m', 'brain', '--fake', '--no-auto-rogue'], child_env, name)
        ready(api + '/v1/health', proc)
        return proc

    def vite_start(name, token=None, target=None):
        child_env = dict(env, CS_API_URL=target or api)
        if token is not None:
            child_env['CS_API_TOKEN'] = token
        proc = launch(['node', str(WEB / 'node_modules/vite/bin/vite.js'), '--host', '127.0.0.1', '--port', str(web_port), '--strictPort'], child_env, name, WEB)
        ready(web + '/', proc)
        return proc

    def phase(name):
        command = ['node', str(ROOT / 'eval/qa_dashboard_checks.cjs'), str(config_file), name]
        COMMANDS.append({'name': name, 'command': command, 'cwd': str(ROOT)})
        result = subprocess.run(command, env=env, cwd=ROOT, timeout=220, capture_output=True, text=True, encoding='utf-8')
        print(result.stdout, flush=True)
        if result.stderr:
            print('PROBE STDERR', result.stderr[-2000:], flush=True)
        output = RUNTIME / (name + '-results.json')
        if output.exists():
            phase_results.append(json.loads(output.read_text(encoding='utf-8')))
        else:
            phase_results.append({'phase': name, 'rows': [{'id': 'DQA-' + name, 'area': 'Phase infrastructure', 'status': 'FAIL', 'expected': 'Browser checks execute', 'actual': f'Process exit {result.returncode}: {result.stderr[-1000:]}', 'owner': 'QA environment / Orin'}]})

    try:
        print('RUNTIME', RUNTIME, 'API', api, 'WEB', web, flush=True)
        if '--alerts-only' in sys.argv:
            brain = brain_start('alerts-only-brain')
            vite = vite_start('vite-alerts-only')
            phase('alerts-disconnected')
        else:
            brain = brain_start('fallback-brain')
            vite = vite_start('vite-no-token')
            phase('fallback')
            stop(brain)
            brain = brain_start('c3-brain', {'CS_BASELINE_ENABLED': 'false', 'JUDGE_PROVIDER': 'openai_compat',
                                'OPENAI_COMPAT_BASE_URL': f'http://127.0.0.1:{judge.server_port}/v1',
                                'OPENAI_COMPAT_API_KEY': secrets.token_hex(24), 'OPENAI_COMPAT_MODEL': 'local-rehearsal'})
            phase('c3')
            stop(brain)
            brain = brain_start('c3-supported-brain', {'CS_BASELINE_ENABLED': 'false', 'JUDGE_PROVIDER': 'openai_compat',
                                'OPENAI_COMPAT_BASE_URL': f'http://127.0.0.1:{judge.server_port}/v1',
                                'OPENAI_COMPAT_API_KEY': secrets.token_hex(24), 'OPENAI_COMPAT_MODEL': 'local-rehearsal'})
            phase('c3-supported')
            stop(brain)
            phase('waking')
            stop(vite)
            vite = vite_start('vite-cold-503', target=config['receiver'] + '/cold')
            phase('waking-503')
            stop(vite)
            vite = vite_start('vite-no-token-auth')
            token = secrets.token_hex(32)
            brain = brain_start('auth-brain', {'CS_API_TOKEN': token})
            phase('auth-missing')
            stop(vite)
            vite = vite_start('vite-wrong-token', 'intentionally-wrong-local-qa-token')
            phase('auth-wrong')
            stop(vite)
            vite = vite_start('vite-matching-token', token)
            phase('auth-correct')
            phase('alerts-disconnected')
    finally:
        for proc in reversed(PROCESSES):
            stop(proc)
        receiver.shutdown()
        receiver.server_close()
        judge.shutdown()
        judge.server_close()
        result = {'date': start, 'finished': datetime.now(ZoneInfo('Asia/Dhaka')).isoformat(timespec='seconds'),
                  'sha': sha, 'runtime': str(RUNTIME), 'config': config, 'commands': COMMANDS, 'phases': phase_results}
        (RUNTIME / 'dashboard-results.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
        print('RESULTS', RUNTIME / 'dashboard-results.json', flush=True)
    rows = [r for p in phase_results for r in p['rows']]
    print('SUMMARY', json.dumps({'passed': sum(r['status'] == 'PASS' for r in rows), 'failed': sum(r['status'] == 'FAIL' for r in rows)}), flush=True)
    return int(any(r['status'] == 'FAIL' for r in rows))


if __name__ == '__main__':
    raise SystemExit(main())
