"""Exercise incident-memory seeding through the normal fake-brain entry point."""
import os
import sqlite3
import subprocess
import sys
import time

import pytest


@pytest.mark.parametrize("enabled,expected", [("true", 20), ("false", 0)])
def test_fake_brain_seeds_enabled_memory_only(tmp_path, enabled, expected):
    path = tmp_path / "brain.db"
    env = os.environ.copy()
    env.update({"CS_MEMORY_ENABLED": enabled, "CS_EMBED_PROVIDER": "hash", "CS_EMBED_MODEL": "",
                "LOCAL_DB_PATH": str(path), "SUPABASE_URL": "", "SUPABASE_KEY": "",
                "JUDGE_PROVIDER": "fallback", "CS_CAPTURE_PROMPTS": "false"})
    process = subprocess.Popen([sys.executable, "-m", "brain", "--fake", "--no-api", "--no-auto-rogue"],
                               env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        deadline = time.monotonic() + 30
        count = None
        while time.monotonic() < deadline:
            assert process.poll() is None, f"brain exited with status {process.returncode}"
            if path.exists():
                try:
                    with sqlite3.connect(path, timeout=1) as conn:
                        count = conn.execute("select count(*) from memory_docs").fetchone()[0]
                except sqlite3.OperationalError:
                    count = None
                if enabled == "true" and count == expected:
                    break
                if enabled == "false":
                    try:
                        with sqlite3.connect(path, timeout=1) as conn:
                            if conn.execute("select count(*) from agents").fetchone()[0] > 0:
                                break
                    except sqlite3.OperationalError:
                        continue  # The database file can exist before schema initialization finishes.
            time.sleep(0.1)
        if enabled == "true":
            assert count == expected
        else:
            assert count in (None, 0)
            assert time.monotonic() < deadline, "fake brain did not start"
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=10)
