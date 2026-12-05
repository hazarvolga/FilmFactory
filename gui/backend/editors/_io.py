"""Locked atomic file writers (.bak + NamedTemporaryFile + fsync + os.replace)."""

from __future__ import annotations

import contextlib
import csv
import fcntl
import json
import os
import shutil
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any


@contextlib.contextmanager
def _file_lock(path: Path) -> Iterator[None]:
    """Per-file advisory exclusive lock (<file>.lock) to serialize concurrent writes."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = path.with_name(f"{path.name}.lock")
    with lock_path.open("a+", encoding="utf-8") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


file_lock = _file_lock


def atomic_write_text_unlocked(path: Path, content: str) -> None:
    """`atomic_write_text` without taking the lock; caller must hold `_file_lock(path)` (read-modify-write)."""
    if path.exists():
        bak = path.with_name(path.name + ".bak")
        shutil.copy2(path, bak)
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as tmp:
            tmp_path = Path(tmp.name)
            tmp.write(content)
            tmp.flush()
            os.fsync(tmp.fileno())
        os.replace(tmp_path, path)
        tmp_path = None
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)


def atomic_write_text(path: Path, content: str) -> None:
    """Writes content atomically under a per-file flock via NamedTemporaryFile + .bak + os.replace."""
    with _file_lock(path):
        atomic_write_text_unlocked(path, content)


def atomic_write_json(path: Path, data: Any) -> None:
    atomic_write_text(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def _write_take_log_unlocked(csv_path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    """Atomically writes take-log.csv; caller must hold `_file_lock(csv_path)`."""
    if csv_path.exists():
        shutil.copy2(csv_path, csv_path.with_name(csv_path.name + ".bak"))
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            dir=csv_path.parent,
            prefix=f".{csv_path.name}.",
            suffix=".tmp",
            delete=False,
        ) as tmp:
            tmp_path = Path(tmp.name)
            writer = csv.DictWriter(tmp, fieldnames=fieldnames, extrasaction="ignore", restval="")
            writer.writeheader()
            writer.writerows(rows)
            tmp.flush()
            os.fsync(tmp.fileno())
        os.replace(tmp_path, csv_path)
        tmp_path = None
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)


def _write_take_log_atomic(csv_path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    with _file_lock(csv_path):
        _write_take_log_unlocked(csv_path, fieldnames, rows)
