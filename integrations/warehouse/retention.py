"""Coordinate snapshot users and prune obsolete warehouse runs."""
from __future__ import annotations

import json
import re
import shutil
import sqlite3
import stat
from contextlib import closing, contextmanager
from pathlib import Path


@contextmanager
def snapshot_lock(root: Path, *, exclusive: bool = False):
    # A separate local SQLite file supplies OS-released, cross-process locks.
    with closing(sqlite3.connect(root / ".snapshot-lock.sqlite", timeout=30)) as lock:
        lock.execute("BEGIN EXCLUSIVE" if exclusive else "BEGIN")
        lock.execute("SELECT count(*) FROM sqlite_master").fetchone()
        yield


def plain_directory(path: Path) -> bool:
    mode = path.lstat()
    return stat.S_ISDIR(mode.st_mode) and not (
        getattr(mode, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def prune(root: Path, keep: int = 3, *, apply: bool = False) -> list[str]:
    """Keep the published run and the newest remaining run directories by mtime."""
    if keep < 1:
        raise ValueError("keep must be positive")
    root = Path(root)
    with snapshot_lock(root, exclusive=True):
        runs = root / "runs"
        current = json.loads((root / "latest.json").read_text(encoding="utf-8"))["run"]
        if not isinstance(current, str) or not re.fullmatch(r"[0-9a-f]{32}", current):
            raise ValueError("invalid warehouse manifest")
        if not plain_directory(runs) or not plain_directory(runs / current):
            raise ValueError("invalid warehouse runs directory or latest snapshot")
        older = sorted(
            (p for p in runs.iterdir() if p.name != current
             and re.fullmatch(r"[0-9a-f]{32}", p.name) and plain_directory(p)),
            key=lambda p: (p.stat().st_mtime_ns, p.name), reverse=True,
        )[keep - 1:]
        if apply:
            for path in older:
                shutil.rmtree(path)
        return [p.name for p in older]
