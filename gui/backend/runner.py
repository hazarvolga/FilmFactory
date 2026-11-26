"""Allowlisted sinema.py subprocess runner with SSE log streaming and job history."""

from __future__ import annotations

import asyncio
import datetime as dt
import os
import uuid
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Callable

from fastapi import HTTPException

from .config import (
    ALLOWED_SUBCOMMANDS,
    FILMFACTORY_ROOT,
    HOMEBREW_BIN,
    SINEMA_PY,
    VENV_PYTHON,
)
from .guards import gpu_coordinator


@dataclass
class JobRecord:
    job_id: str
    subcommand: str
    command_label: str
    argv: list[str]
    is_gpu: bool
    slug: str | None = None
    status: str = "running"  # running | done | error | stopped
    exit_code: int | None = None
    started_at: str = field(
        default_factory=lambda: dt.datetime.now().astimezone().isoformat(timespec="seconds")
    )
    ended_at: str | None = None
    logs: list[str] = field(default_factory=list)
    subscribers: set[asyncio.Queue[dict[str, Any]]] = field(default_factory=set)

    def summary(self) -> dict[str, Any]:
        return {
            "job_id": self.job_id,
            "subcommand": self.subcommand,
            "command_label": self.command_label,
            "slug": self.slug,
            "is_gpu": self.is_gpu,
            "status": self.status,
            "exit_code": self.exit_code,
            "started_at": self.started_at,
            "ended_at": self.ended_at,
            "line_count": len(self.logs),
        }

    def emit(self, event: dict[str, Any]) -> None:
        if "line" in event:
            self.logs.append(str(event["line"]))
            if len(self.logs) > 2000:
                self.logs = self.logs[-1500:]
        for q in list(self.subscribers):
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                pass


class SinemaRunner:
    """Executes allowlisted sinema.py subcommands inside vendor/videoturko/.venv."""

    def __init__(self) -> None:
        self._jobs: dict[str, JobRecord] = {}
        self._recent_ids: deque[str] = deque(maxlen=50)

    @staticmethod
    def _build_env() -> dict[str, str]:
        env = os.environ.copy()
        path = env.get("PATH", "")
        if HOMEBREW_BIN not in path.split(os.pathsep):
            env["PATH"] = f"{HOMEBREW_BIN}{os.pathsep}{path}"
        env["FILMFACTORY_ROOT"] = str(FILMFACTORY_ROOT)
        env["PYTHONUNBUFFERED"] = "1"
        return env

    @staticmethod
    def _validate_subcommand(subcommand: str) -> None:
        if subcommand not in ALLOWED_SUBCOMMANDS:
            raise HTTPException(
                status_code=400,
                detail=f"Izin verilmeyen sinema.py alt komutu: {subcommand}",
            )
        if not VENV_PYTHON.exists():
            raise HTTPException(
                status_code=500,
                detail=f"Python ortami bulunamadi: {VENV_PYTHON}",
            )
        if not SINEMA_PY.exists():
            raise HTTPException(
                status_code=500,
                detail=f"sinema.py bulunamadi: {SINEMA_PY}",
            )

    async def run_capture(
        self,
        subcommand: str,
        args: list[str],
        timeout: float = 120.0,
    ) -> tuple[int, str, str]:
        """Runs a fast or dry-run sinema.py command and captures stdout/stderr."""
        self._validate_subcommand(subcommand)
        cmd = [str(VENV_PYTHON), str(SINEMA_PY), subcommand, *[str(a) for a in args]]
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            cwd=str(FILMFACTORY_ROOT),
            env=self._build_env(),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            stdout_b, stderr_b = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
            raise HTTPException(status_code=504, detail=f"Komut zaman asimina ugradi: {subcommand}")
        return (
            proc.returncode or 0,
            stdout_b.decode("utf-8", errors="replace"),
            stderr_b.decode("utf-8", errors="replace"),
        )

    async def start_job(
        self,
        subcommand: str,
        args: list[str],
        label: str,
        slug: str | None = None,
        is_gpu: bool = False,
        on_finish: Callable[[int], Any] | None = None,
    ) -> JobRecord:
        """Starts an asynchronous sinema.py subprocess and streams logs over SSE."""
        self._validate_subcommand(subcommand)
        job_id = uuid.uuid4().hex[:12]
        full_args = [subcommand, *[str(a) for a in args]]

        if is_gpu:
            await gpu_coordinator.acquire(job_id, label)

        job = JobRecord(
            job_id=job_id,
            subcommand=subcommand,
            command_label=label,
            argv=full_args,
            is_gpu=is_gpu,
            slug=slug,
        )
        self._jobs[job_id] = job
        self._recent_ids.appendleft(job_id)

        async def _runner() -> None:
            cmd = [str(VENV_PYTHON), str(SINEMA_PY), *full_args]
            code = 1
            try:
                proc = await asyncio.create_subprocess_exec(
                    *cmd,
                    cwd=str(FILMFACTORY_ROOT),
                    env=self._build_env(),
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.STDOUT,
                )
                assert proc.stdout is not None
                while True:
                    raw = await proc.stdout.readline()
                    if not raw:
                        break
                    line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
                    job.emit({"type": "log", "line": line})
                code = await proc.wait()
                job.exit_code = code
                if code == 0:
                    job.status = "done"
                elif code == 2:
                    job.status = "stopped"
                else:
                    job.status = "error"
            except Exception as exc:
                job.status = "error"
                job.exit_code = 1
                job.emit({"type": "error", "line": f"Alt surec hatasi: {exc}"})
            finally:
                job.ended_at = dt.datetime.now().astimezone().isoformat(timespec="seconds")
                if is_gpu:
                    gpu_coordinator.release(job_id)
                if on_finish is not None:
                    try:
                        res = on_finish(code)
                        if asyncio.iscoroutine(res):
                            await res
                    except Exception:
                        pass
                job.emit({
                    "type": "done" if job.status in ("done", "stopped") else "error",
                    "status": job.status,
                    "exit_code": job.exit_code,
                    "line": f"[bitti · cikis={job.exit_code}]",
                })

        asyncio.create_task(_runner())
        return job

    def list_jobs(self) -> list[dict[str, Any]]:
        return [self._jobs[jid].summary() for jid in self._recent_ids if jid in self._jobs]

    def get_job(self, job_id: str) -> JobRecord:
        job = self._jobs.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail=f"Is bulunamadi: {job_id}")
        return job


runner = SinemaRunner()
