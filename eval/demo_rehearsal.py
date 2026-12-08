"""Run an isolated local 3 AM rehearsal; never operate a hosted service."""
from __future__ import annotations

import argparse
import hashlib
from datetime import datetime, timezone, timedelta
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]


def free_port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def ready(url: str, process: subprocess.Popen) -> None:
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("Local service exited before readiness")
        try:
            with urlopen(url, timeout=1) as response:
                if response.status == 200:
                    return
        except OSError:
            pass
        time.sleep(0.3)
    raise RuntimeError("Local service startup timed out")


def stop(process: subprocess.Popen) -> None:
    if process.poll() is None:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"],
                           capture_output=True, check=False)
        else:
            process.terminate()
        process.wait(timeout=15)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-local-demo", action="store_true", required=True)
    parser.add_argument("--runs", type=int, choices=range(1, 4), default=3)
    parser.add_argument("--output", default="eval/evidence/or6")
    parser.add_argument("--chrome", default="C:/Program Files/Google/Chrome/Application/chrome.exe")
    args = parser.parse_args()
    output = (ROOT / args.output).resolve()
    if not output.is_relative_to(ROOT / "eval"):
        parser.error("Evidence output must be inside eval/")
    if output.exists():
        parser.error("Choose a new output directory; existing evidence is never overwritten")
    branch = subprocess.check_output(["git", "branch", "--show-current"], cwd=ROOT, text=True).strip()
    if branch != "orin/demo-rehearsal":
        parser.error("Run only on orin/demo-rehearsal")
    if (ROOT / ".env").exists():
        parser.error("Use the isolated worktree without .env")
    web = ROOT / "dashboard/web"
    vite = web / "node_modules/vite/bin/vite.js"
    if not vite.exists():
        parser.error("Install or link the existing dashboard dependencies first")
    env = os.environ.copy()
    for key in list(env):
        if key.startswith(("CS_", "SUPABASE_", "ANTHROPIC_", "GEMINI_", "OPENAI_", "OPENAI_COMPAT_", "PHOENIX_", "OTEL_", "VITE_")) or key in {"LOCAL_DB_PATH", "JUDGE_PROVIDER", "EXECUTOR"}:
            env.pop(key)
    runtime = Path(tempfile.mkdtemp(prefix="cloudsentinel-or6-"))
    api_port, web_port = free_port(), free_port()
    while web_port == api_port:
        web_port = free_port()
    api, origin = f"http://127.0.0.1:{api_port}", f"http://127.0.0.1:{web_port}"
    env.update(LOCAL_DB_PATH=str(runtime / "rehearsal.db"), JUDGE_PROVIDER="fallback",
               CS_MEMORY_ENABLED="true", CS_EMBED_PROVIDER="hash", CS_API_HOST="127.0.0.1",
               CS_API_PORT=str(api_port), CS_API_URL=api, PYTHONDONTWRITEBYTECODE="1",
               PYTHON_DOTENV_DISABLED="1", PYTHONIOENCODING="utf-8")
    output.mkdir(parents=True)
    summary = {"startedAt": datetime.now(timezone(timedelta(hours=6))).isoformat(timespec="seconds"),
               "sourceSha": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
               "runnerSha256": {name: hashlib.sha256((ROOT / "eval" / name).read_bytes()).hexdigest() for name in ["demo_rehearsal.py", "demo_rehearsal.cjs"]},
               "branch": branch, "runtime": str(runtime), "api": api, "web": origin,
               "settings": {key: env[key] for key in ["JUDGE_PROVIDER", "CS_MEMORY_ENABLED", "CS_EMBED_PROVIDER", "CS_API_HOST", "CS_API_PORT", "CS_API_URL", "LOCAL_DB_PATH"]},
               "scope": "Local real brain/API and synthetic FakeFleet; no mocked routes or judge fixture; no deployment", "commands": [], "cleanup": []}
    processes = []
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    exit_code = 1
    try:
        for name, command, cwd, url in [
            ("brain", [sys.executable, "-B", "-m", "brain", "--fake", "--no-auto-rogue"], ROOT, api + "/v1/health"),
            ("vite", ["node", str(vite), "--host", "127.0.0.1", "--port", str(web_port), "--strictPort"], web, origin),
        ]:
            summary["commands"].append({"name": name, "command": command, "cwd": str(cwd)})
            with (runtime / (name + ".log")).open("w", encoding="utf-8") as log:
                process = subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                           stdout=log, stderr=subprocess.STDOUT, creationflags=flags)
            processes.append((name, process))
            ready(url, process)
        command = ["node", str(ROOT / "eval/demo_rehearsal.cjs"), "--run-local-demo", "--url", origin,
                   "--output", str(output), "--runs", str(args.runs), "--chrome", args.chrome]
        summary["commands"].append({"name": "browser", "command": command, "cwd": str(ROOT)})
        result = subprocess.run(command, cwd=ROOT, env=env, timeout=900, check=False)
        exit_code = result.returncode
    except Exception as error:
        summary["error"] = str(error)
        print(type(error).__name__ + ": " + str(error), flush=True)
    finally:
        for name, process in reversed(processes):
            try:
                stop(process)
                summary["cleanup"].append({"service": name, "stopped": process.poll() is not None})
            except Exception as error:
                summary["cleanup"].append({"service": name, "stopped": False, "error": str(error)})
                exit_code = 1
        summary["completedAt"] = datetime.now(timezone(timedelta(hours=6))).isoformat(timespec="seconds")
        summary["browserExitCode"] = exit_code
        (output / "session.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print("SESSION", output / "session.json", flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
