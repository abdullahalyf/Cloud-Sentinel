"""Run targeted final QA locally; preserve only synthetic browser evidence."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone, timedelta
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading

from demo_rehearsal import ROOT, free_port, ready, stop


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-local-retest", action="store_true", required=True)
    parser.add_argument("--output", default="eval/evidence/final-local")
    args = parser.parse_args()
    out = (ROOT / args.output).resolve()
    if not out.is_relative_to(ROOT / "eval") or out.exists():
        parser.error("Choose a new evidence directory under eval/")
    branch = subprocess.check_output(["git", "branch", "--show-current"], cwd=ROOT, text=True).strip()
    if branch != "orin/final-retest" or (ROOT / ".env").exists():
        parser.error("Use the isolated orin/final-retest worktree without .env")
    runtime = Path(tempfile.mkdtemp(prefix="cloudsentinel-final-retest-"))
    out.mkdir(parents=True)
    env = os.environ.copy()
    for key in list(env):
        if key.startswith(("CS_", "SUPABASE_", "ANTHROPIC_", "GEMINI_", "OPENAI_", "PHOENIX_", "OTEL_", "VITE_")) or key in {"LOCAL_DB_PATH", "JUDGE_PROVIDER", "EXECUTOR"}:
            env.pop(key)
    api_port, web_port = free_port(), free_port()
    while web_port == api_port:
        web_port = free_port()
    api, web = f"http://127.0.0.1:{api_port}", f"http://127.0.0.1:{web_port}"
    env.update(CS_MEMORY_ENABLED="true", CS_EMBED_PROVIDER="hash", JUDGE_PROVIDER="fallback",
               CS_API_HOST="127.0.0.1", CS_API_PORT=str(api_port), CS_API_URL=api,
               PYTHONDONTWRITEBYTECODE="1", PYTHON_DOTENV_DISABLED="1", PYTHONIOENCODING="utf-8")
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    summary = {"sourceSha": sha, "startedAt": datetime.now(timezone(timedelta(hours=6))).isoformat(),
               "scope": "Local real API/FakeFleet; fallback parity, original structured-fix CSV with unchanged synthetic C3 provider fixture, actual backend refusal",
               "api": api, "web": web, "commands": [], "phases": [], "cleanup": [],
               "runnerSha256": {name: hashlib.sha256((ROOT / "eval" / name).read_bytes()).hexdigest()
                                for name in ["final_retest_session.py", "final_retest_local.cjs"]}}
    config = runtime / "config.json"
    config.write_text(json.dumps({"root": str(ROOT), "runtime": str(runtime), "api": api, "web": web, "sourceSha": sha}), encoding="utf-8")
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    processes = []
    fixture = runpy.run_path(str(ROOT / "dashboard/design/fixtures/local-judge.py"))
    judge = ThreadingHTTPServer(("127.0.0.1", 0), fixture["LocalJudge"])
    threading.Thread(target=judge.serve_forever, daemon=True).start()
    exit_code = 0

    def launch(name: str, command: list[str], child_env: dict[str, str], cwd: Path = ROOT):
        summary["commands"].append({"name": name, "command": command, "cwd": str(cwd), "settings": {key: child_env[key] for key in ["CS_MEMORY_ENABLED", "CS_EMBED_PROVIDER", "JUDGE_PROVIDER", "CS_BASELINE_ENABLED", "OPENAI_COMPAT_BASE_URL", "OPENAI_COMPAT_MODEL"] if key in child_env}})
        with (runtime / (name + ".log")).open("w", encoding="utf-8") as log:
            process = subprocess.Popen(command, cwd=cwd, env=child_env, stdout=log,
                                       stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, creationflags=flags)
        processes.append((name, process))
        return process

    def brain(name: str, overrides: dict[str, str]):
        child_env = dict(env, LOCAL_DB_PATH=str(runtime / (name + ".db")))
        child_env.update(overrides)
        process = launch(name, [sys.executable, "-B", "-m", "brain", "--fake", "--no-auto-rogue"], child_env)
        ready(api + "/v1/health", process)
        return process

    def phase(name: str) -> None:
        nonlocal exit_code
        command = ["node", str(ROOT / "eval/final_retest_local.cjs"), str(config), name]
        summary["commands"].append({"name": name, "command": command, "cwd": str(ROOT)})
        result = subprocess.run(command, cwd=ROOT, env=env, timeout=250, check=False)
        summary["phases"].append({"name": name, "exitCode": result.returncode})
        if result.returncode:
            exit_code = 1

    try:
        running = brain("fallback", {})
        vite = launch("vite", ["node", str(ROOT / "dashboard/web/node_modules/vite/bin/vite.js"),
                               "--host", "127.0.0.1", "--port", str(web_port), "--strictPort"], env, ROOT / "dashboard/web")
        ready(web, vite)
        phase("fallback")
        stop(running)
        phase("waking")
        running = brain("c3", {"CS_BASELINE_ENABLED": "false", "JUDGE_PROVIDER": "openai_compat",
                                "OPENAI_COMPAT_BASE_URL": f"http://127.0.0.1:{judge.server_port}/v1",
                                "OPENAI_COMPAT_API_KEY": secrets.token_hex(24), "OPENAI_COMPAT_MODEL": "local-rehearsal"})
        phase("c3")
    except Exception as error:
        summary["error"] = str(error)
        exit_code = 1
    finally:
        for name, process in reversed(processes):
            try:
                stop(process)
                summary["cleanup"].append({"name": name, "stopped": process.poll() is not None})
            except Exception as error:
                summary["cleanup"].append({"name": name, "stopped": False, "error": str(error)})
                exit_code = 1
        judge.shutdown()
        judge.server_close()
        for pattern in ["*.png", "*-results.json", "parity-samples.json"]:
            for item in runtime.glob(pattern):
                shutil.copyfile(item, out / item.name)
        summary["completedAt"] = datetime.now(timezone(timedelta(hours=6))).isoformat()
        summary["exitCode"] = exit_code
        (out / "session.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print("FINAL_LOCAL_SESSION", out / "session.json", flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
