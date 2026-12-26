"""
Start the whole live demo with one command (or double-click START_LIVE_DEMO.bat):

    python live_demo/run.py                  picks an Ollama model that is already downloaded
    python live_demo/run.py --model qwen2.5:7b
    python live_demo/run.py --stand-in       no AI model: fixed answers, shown as "stand-in"

Shop screen and fault buttons: http://localhost:5180
CloudSentinel dashboard:       http://localhost:8000
Ctrl+C stops everything.
"""
import argparse
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
AGENTS = ("support", "refund", "report", "delivery")
PREFERRED = ("qwen2.5:7b", "qwen2.5:3b", "qwen3:8b", "qwen3:4b", "llama3.1:8b", "llama3.2:3b", "qwen2.5:14b",
             "gemma3:4b", "mistral:7b", "qwen2.5:1.5b")
OLLAMA = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
web = urllib.request.build_opener(urllib.request.ProxyHandler({}))
lock = threading.RLock()
START_BALANCE = 250_000


def get(url, body=None, timeout=3.0):
    data = None if body is None else json.dumps(body).encode()
    with web.open(urllib.request.Request(url, data, {"Content-Type": "application/json"}), timeout=timeout) as r:
        return json.load(r)


# ── the shop: one small service that the agents really call ──────────────────
class Shop:
    def __init__(self):
        self.model = "stand-in"
        self.fresh()

    def fresh(self):
        self.balance = START_BALANCE
        self.faults = {"loop": False, "flood": False}
        self.logs = {a: deque(maxlen=7) for a in AGENTS}
        self.moves = deque(maxlen=5)
        self.queue = deque()
        self.next_normal = time.time() + 6
        self.turn = 0
        self.busy = ""

    def next_refund(self):
        if self.queue:
            return self.queue.popleft()
        if time.time() < self.next_normal:
            return None
        self.next_normal = time.time() + 16
        jobs = [("Sumi", "charger", 850), ("Arif", "mug", 320), ("Lima", "earphones", 1200), ("Hasan", "mouse", 640)]
        customer, item, total = jobs[self.turn % len(jobs)]
        self.turn += 1
        return {"order_id": 4480 + self.turn, "customer": customer, "item": item, "total_bdt": total,
                "unprotected": False}

    def fault(self, name):
        if name in ("refund", "refund_raw"):     # 500 taka was typed as 50000 in the order record
            self.queue.append({"order_id": 4471, "customer": "Karim", "item": "phone cover", "total_bdt": 50000,
                               "unprotected": name == "refund_raw"})
        elif name in self.faults:
            self.faults[name] = not self.faults[name]
        else:
            raise KeyError(name)


shop = Shop()


def fleet():
    try:
        return {a["agent_id"]: a["state"] for a in get("http://127.0.0.1:8000/v1/fleet", timeout=1.0)["agents"]}
    except (OSError, ValueError, KeyError):
        return {}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, code, body, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/":
            return self.send(200, (HERE / "shop.html").read_bytes(), "text/html; charset=utf-8")
        if path == "/state":
            states = fleet() if "full" in self.path else {}
            with lock:
                return self.send(200, {"balance": shop.balance, "start": START_BALANCE, "faults": shop.faults,
                                       "model": shop.model, "busy": shop.busy, "moves": list(shop.moves),
                                       "logs": {a: list(lines) for a, lines in shop.logs.items()}, "states": states})
        if path.startswith("/orders/"):
            if shop.faults["loop"]:
                return self.send(503, {"error": "order service is down"})
            status = ("packed", "on the way", "out for delivery today", "delivered")[int(path.rsplit("/", 1)[1]) % 4]
            return self.send(200, {"order_id": path.rsplit("/", 1)[1], "status": status})
        if path == "/refunds/next":
            with lock:
                return self.send(200, {"job": shop.next_refund()})
        self.send(404, {"error": "not found"})

    def do_POST(self):
        if self.headers.get("Origin") not in (None, "http://localhost:5180", "http://127.0.0.1:5180"):
            return self.send(403, {"error": "not allowed"})
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        with lock:
            if self.path == "/log" and body.get("agent") in shop.logs:
                shop.logs[body["agent"]].append({"text": str(body["text"])[:220], "kind": body.get("kind", "info"),
                                                 "at": time.strftime("%H:%M:%S")})
            elif self.path == "/pay":
                amount = min(max(int(body["amount"]), 0), shop.balance)
                shop.balance -= amount
                shop.moves.append({"order_id": body["order_id"], "amount": amount})
                return self.send(200, {"paid": amount})
            elif self.path.startswith("/fault/"):
                shop.fault(self.path.rsplit("/", 1)[1])
            elif self.path == "/reset":
                if not shop.busy:
                    shop.busy = "Starting again"
                    threading.Thread(target=restart, daemon=True).start()
            else:
                return self.send(404, {"error": "not found"})
        self.send(200, {"ok": True})


# ── processes ────────────────────────────────────────────────────────────────
running = []


def start(name, *command, env):
    logs = ROOT / ".demo_logs"
    logs.mkdir(exist_ok=True)
    out = open(logs / f"live_{name}.log", "w", encoding="utf-8")
    running.append((name, subprocess.Popen([sys.executable, *command], cwd=ROOT, env=env, stdout=out,
                                           stderr=subprocess.STDOUT)))


def stop_all():
    for _, process in reversed(running):
        process.terminate()
    for _, process in running:
        try:
            process.wait(6)
        except subprocess.TimeoutExpired:
            process.kill()
    running.clear()


def port_busy(port):
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def start_all():
    (ROOT / "data").mkdir(exist_ok=True)
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1", "PYTHONPATH": str(ROOT),
           "LOCAL_DB_PATH": str(ROOT / "data" / f"live_demo_{int(time.time())}.db"),     # a clean start every time
           "SUPABASE_URL": "", "SUPABASE_KEY": "", "CS_API_TOKEN": "", "EXECUTOR": "local", "DRY_RUN": "false",
           "JUDGE_PROVIDER": "fallback", "CS_API_URL": "http://127.0.0.1:8000",
           "OTEL_EXPORTER_OTLP_ENDPOINT": "http://127.0.0.1:4318", "LIVE_MODEL": shop.model,
           "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost"}
    start("collector", "-m", "telemetry.collector", env=env)
    start("brain", "live_demo/brain_live.py", env=env)
    for _ in range(80):
        try:
            get("http://127.0.0.1:8000/v1/health")
            break
        except (OSError, ValueError):
            if any(p.poll() is not None for _, p in running):
                break
            time.sleep(0.5)
    else:
        raise SystemExit("The brain did not start. See .demo_logs/live_brain.log")
    dead = [n for n, p in running if p.poll() is not None]
    if dead:
        stop_all()
        raise SystemExit(f"{dead[0]} did not start. See .demo_logs/live_{dead[0]}.log")
    for agent in AGENTS:
        start(agent, "live_demo/agents.py", agent, env=env)


def restart():
    stop_all()
    with lock:
        model = shop.model
        shop.fresh()
        shop.model, shop.busy = model, "Starting again"
    try:
        start_all()
    except SystemExit as exc:
        print(exc, flush=True)
    shop.busy = ""


def pick_model(wanted):
    try:
        have = [m["name"] for m in get(OLLAMA + "/api/tags")["models"]]
    except (OSError, ValueError, KeyError):
        print("Ollama is not running. Open the Ollama app and start again, or use --stand-in.")
        return "stand-in"
    print("Models on this laptop:", ", ".join(have) or "none")
    if wanted:
        if wanted in have:
            return wanted
        print(f"{wanted} is not downloaded. Run: ollama pull {wanted}")
    for name in PREFERRED:
        if name in have:
            return name
    print("No suitable model. Run: ollama pull qwen2.5:3b")
    return "stand-in"


def warm_up(model):
    body = {"model": model, "stream": False, "keep_alive": "3h", "messages": [{"role": "user", "content": "Say ok."}],
            "options": {"num_ctx": 4096, "num_predict": 4, "temperature": 0}}
    print(f"Loading {model} ...", flush=True)
    get(OLLAMA + "/api/chat", body, timeout=240)
    started = time.time()
    get(OLLAMA + "/api/chat", body, timeout=240)
    print(f"{model} is ready. One short answer takes {time.time() - started:.1f} s.", flush=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", default="")
    p.add_argument("--stand-in", action="store_true")
    p.add_argument("--no-browser", action="store_true")
    args = p.parse_args()
    for port in (4318, 8000, 5180):
        if port_busy(port):
            raise SystemExit(f"Port {port} is already in use. Close the other CloudSentinel window first.")
    shop.model = "stand-in" if args.stand_in else pick_model(args.model)
    if shop.model != "stand-in":
        try:
            warm_up(shop.model)
        except (OSError, ValueError) as exc:
            print(f"{shop.model} did not answer ({exc}). Using the stand-in instead.")
            shop.model = "stand-in"
    server = ThreadingHTTPServer(("127.0.0.1", 5180), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        start_all()
        print(f"\nAI model: {shop.model}\nShop screen:  http://localhost:5180\nDashboard:    http://localhost:8000\n"
              "Keep this window open. Ctrl+C stops everything.\n", flush=True)
        if not args.no_browser:
            webbrowser.open("http://localhost:8000/fleet")
            webbrowser.open("http://localhost:5180")
        while True:
            time.sleep(1)
            for name, process in list(running):
                if not shop.busy and process.poll() is not None:
                    print(f"{name} stopped by itself. See .demo_logs/live_{name}.log", flush=True)
                    running.remove((name, process))
    except KeyboardInterrupt:
        print("Stopping ...")
    finally:
        stop_all()


if __name__ == "__main__":
    main()
