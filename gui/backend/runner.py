"""Allowlisted sinema.py subprocess runner with SSE log streaming and job history."""

from __future__ import annotations

import asyncio
import datetime as dt
import logging
import os
import signal
import subprocess
import uuid
from collections import deque
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, Literal

from fastapi import HTTPException

from .config import (
    ALLOWED_SUBCOMMANDS,
    FILMFACTORY_ROOT,
    HOMEBREW_BIN,
    SINEMA_PY,
    VENV_PYTHON,
)
from .guards import gpu_coordinator

logger = logging.getLogger(__name__)


def _descendant_pids(root_pid: int) -> list[int]:
    """Returns all descendant PIDs of root_pid across session/process-group boundaries."""
    if root_pid <= 1:
        return []
    try:
        r = subprocess.run(["ps", "-A", "-o", "pid=,ppid="], capture_output=True, text=True, timeout=3.0, check=False)
    except (OSError, subprocess.SubprocessError):
        return []
    if r.returncode != 0:
        return []
    parent_map: dict[int, int] = {}
    children: dict[int, list[int]] = {}
    for line in r.stdout.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
            pid, ppid = int(parts[0]), int(parts[1])
            parent_map[pid] = ppid
            children.setdefault(ppid, []).append(pid)
    protected = {0, 1}
    cur = os.getpid()
    while cur and cur not in protected:
        protected.add(cur)
        cur = parent_map.get(cur, 0)
    out: list[int] = []
    queue = list(children.get(root_pid, []))
    while queue:
        c = queue.pop(0)
        if c in out or c == root_pid or c in protected:
            continue
        out.append(c)
        queue.extend(children.get(c, []))
    return out


def _signal_pid_and_group(pid: int, sig: int) -> None:
    """Signals a PID and, if it leads its own non-self process group, that entire group."""
    if pid <= 1 or pid == os.getpid():
        return
    try:
        pgid = os.getpgid(pid)
        if pgid == pid and pgid != os.getpgid(0):
            os.killpg(pgid, sig)
    except (ProcessLookupError, PermissionError):
        pass
    try:
        os.kill(pid, sig)
    except (ProcessLookupError, PermissionError):
        pass


def _signal_process_group(proc: asyncio.subprocess.Process, sig: int) -> None:
    """Sends a signal to the child's process group (created with start_new_session=True)."""
    if proc.returncode is not None:
        return
    try:
        os.killpg(proc.pid, sig)
    except ProcessLookupError:
        return
    except PermissionError:
        try:
            proc.send_signal(sig)
        except ProcessLookupError:
            pass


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
    proc: asyncio.subprocess.Process | None = field(default=None, repr=False)
    stop_requested: bool = False  # yalniz runner'in kendi durdurmasi (iptal / kapanis) "stopped" sayilir
    hata: str | None = None  # son "HATA:" satiri; bitis olayinda neden olarak tasinir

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
            "hata": self.hata,
        }

    def emit(self, event: dict[str, Any]) -> None:
        if "line" in event:
            self.logs.append(str(event["line"]))
            if event.get("type") == "log" and str(event["line"]).startswith("HATA:"):
                self.hata = str(event["line"]).removeprefix("HATA:").strip()
            if len(self.logs) > 2000:
                self.logs = self.logs[-1500:]
        son_olay = event.get("type") in ("done", "error") and "status" in event
        for q in list(self.subscribers):
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                if not son_olay:
                    continue  # yavas istemci: ara log satiri dusebilir (tam log `job.logs`ta)
                # Bitis olayi asla dusmez: en eski satiri at, yerine bitisi koy (istemci asili kalmasin).
                try:
                    q.get_nowait()
                except asyncio.QueueEmpty:
                    pass
                try:
                    q.put_nowait(event)
                except asyncio.QueueFull:
                    pass


def bitis_olayi(job: JobRecord) -> dict[str, Any]:
    """Tek bitis sozlesmesi: `done` yalniz basarili cikis; durdurma ve hata `error` + status ile ayrilir."""
    olay: dict[str, Any] = {"type": "done" if job.status == "done" else "error",
                            "status": job.status, "exit_code": job.exit_code}
    if job.hata and job.status != "done":
        olay["hata"] = job.hata
    return olay


GECMIS_SINIRI = 50  # listede tutulan biten is sayisi; calisan isler bu sinira takilmaz


class SinemaRunner:
    """Executes allowlisted sinema.py subcommands inside vendor/videoturko/.venv."""

    def __init__(self) -> None:
        self._jobs: dict[str, JobRecord] = {}
        self._recent_ids: deque[str] = deque()
        self._gecmis_siniri = GECMIS_SINIRI

    @staticmethod
    def _build_env(slug: str | None = None) -> dict[str, str]:
        env = os.environ.copy()
        path = env.get("PATH", "")
        if HOMEBREW_BIN not in path.split(os.pathsep):
            env["PATH"] = f"{HOMEBREW_BIN}{os.pathsep}{path}"
        env["FILMFACTORY_ROOT"] = str(FILMFACTORY_ROOT)
        env["PYTHONUNBUFFERED"] = "1"
        if slug and str(slug).strip():
            env["FF_AKTIF_FILM"] = str(slug).strip()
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
        *,
        slug: str | None = None,
        gpu_label: str | None = None,
        gpu_kind: Literal["mlx", "gpu"] = "mlx",
        wait_timeout_s: float = 0.0,
    ) -> tuple[int, str, str]:
        """Runs a fast or dry-run sinema.py command and captures stdout/stderr."""
        self._validate_subcommand(subcommand)
        cmd = [str(VENV_PYTHON), str(SINEMA_PY), subcommand, *[str(a) for a in args]]

        async def _exec() -> tuple[int, str, str]:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                cwd=str(FILMFACTORY_ROOT),
                env=self._build_env(slug),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                start_new_session=True,
            )
            try:
                stdout_b, stderr_b = await asyncio.wait_for(proc.communicate(), timeout=timeout)
            except TimeoutError:
                _signal_process_group(proc, signal.SIGKILL)
                await proc.wait()
                raise HTTPException(status_code=504, detail=f"Komut zaman asimina ugradi: {subcommand}")
            except asyncio.CancelledError:
                # Istek iptal edildi (istemci koptu / sunucu kapaniyor): GPU kilidi birakilmadan once alt sureci
                # durdur; yoksa kilit serbest kalirken sinema.py arka planda calismaya devam eder.
                _signal_process_group(proc, signal.SIGKILL)
                raise
            return (
                proc.returncode or 0,
                stdout_b.decode("utf-8", errors="replace"),
                stderr_b.decode("utf-8", errors="replace"),
            )

        if gpu_label is not None:
            async with gpu_coordinator.lease(gpu_label, kind=gpu_kind, wait_timeout_s=wait_timeout_s):
                return await _exec()
        return await _exec()

    async def start_job(
        self,
        subcommand: str,
        args: list[str],
        label: str,
        slug: str | None = None,
        is_gpu: bool = False,
        on_finish: Callable[[int], Any] | None = None,
        pre_start: Callable[[], Awaitable[None]] | None = None,
        wait_timeout_s: float = 0.0,
    ) -> JobRecord:
        """Starts an asynchronous sinema.py subprocess and streams logs over SSE."""
        self._validate_subcommand(subcommand)
        job_id = uuid.uuid4().hex[:12]
        full_args = [subcommand, *[str(a) for a in args]]

        if is_gpu:
            await gpu_coordinator.acquire(job_id, label, kind="gpu", wait_timeout_s=wait_timeout_s)

        try:
            if pre_start is not None:
                await pre_start()

            job = JobRecord(
                job_id=job_id,
                subcommand=subcommand,
                command_label=label,
                argv=full_args,
                is_gpu=is_gpu,
                slug=slug,
            )
            self._register(job)

            async def _runner() -> None:
                cmd = [str(VENV_PYTHON), str(SINEMA_PY), *full_args]
                code = 1
                try:
                    proc = await asyncio.create_subprocess_exec(
                        *cmd,
                        cwd=str(FILMFACTORY_ROOT),
                        env=self._build_env(slug),
                        stdout=asyncio.subprocess.PIPE,
                        stderr=asyncio.subprocess.STDOUT,
                        start_new_session=True,
                    )
                    job.proc = proc
                    assert proc.stdout is not None
                    while True:
                        raw = await proc.stdout.readline()
                        if not raw:
                            break
                        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
                        job.emit({"type": "log", "line": line})
                    code = await proc.wait()
                    job.exit_code = code
                    if job.stop_requested:
                        job.status = "stopped"
                    elif code == 0:
                        job.status = "done"
                    else:
                        job.status = "error"  # cikis 2 dahil: gecersiz plan, eksik arac vb.
                except asyncio.CancelledError:
                    # Gorev iptali (sunucu kapanisi): GPU kilidi finally'de birakilmadan once alt sureci durdur.
                    job.stop_requested = True
                    if job.proc is not None:
                        _signal_process_group(job.proc, signal.SIGKILL)
                    job.status = "stopped"
                    job.exit_code = 2
                    raise
                except Exception as exc:  # noqa: BLE001
                    job.status = "error"
                    job.exit_code = 1
                    job.emit({"type": "error", "line": f"Alt surec hatasi: {exc}"})
                finally:
                    job.proc = None
                    job.ended_at = dt.datetime.now().astimezone().isoformat(timespec="seconds")
                    if is_gpu:
                        gpu_coordinator.release(job_id)
                    if on_finish is not None:
                        try:
                            res = on_finish(code)
                            if asyncio.iscoroutine(res):
                                await res
                        except Exception:
                            logger.exception("on_finish callback failed for job %s (%s)", job_id, subcommand)
                    job.emit({**bitis_olayi(job), "line": f"[bitti · cikis={job.exit_code}]"})

            asyncio.create_task(_runner())
        except BaseException:
            if is_gpu:
                gpu_coordinator.release(job_id)
            raise
        return job

    async def stop_job(self, job_id: str, grace_seconds: float = 10.0) -> bool:
        """Calisan isin surec grubunu ve tum alt sureclerini SIGTERM -> SIGKILL ile kapatir.
        Is yoksa ya da bitmisse False."""
        job = self._jobs.get(job_id)
        if job is None or job.proc is None or job.proc.returncode is not None:
            return False
        job.stop_requested = True
        root_pid = job.proc.pid
        descendants = await asyncio.to_thread(_descendant_pids, root_pid)
        _signal_process_group(job.proc, signal.SIGTERM)
        for pid in descendants:
            _signal_pid_and_group(pid, signal.SIGTERM)
        try:
            await asyncio.wait_for(job.proc.wait(), timeout=grace_seconds)
        except TimeoutError:
            pass
        # Lider cikmis olsa da grupta ya da ayri oturumda kalan tum torunlar (kuyruk, cekim, sd-cli) SIGKILL alir.
        more = await asyncio.to_thread(_descendant_pids, root_pid)
        try:
            os.killpg(root_pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        for pid in dict.fromkeys([*descendants, *more]):
            _signal_pid_and_group(pid, signal.SIGKILL)
        return True

    async def shutdown(self, grace_seconds: float = 3.0) -> None:
        """Terminates all active child process groups on FastAPI shutdown."""
        active = [j for j in list(self._jobs.values()) if j.proc is not None and j.proc.returncode is None]
        if not active:
            return
        for job in active:
            job.stop_requested = True
            if job.proc is not None:
                _signal_process_group(job.proc, signal.SIGTERM)
        waiters = [asyncio.create_task(job.proc.wait()) for job in active if job.proc is not None]
        if waiters:
            _done, pending = await asyncio.wait(waiters, timeout=grace_seconds)
            for task in pending:
                task.cancel()
        for job in active:
            if job.proc is not None and job.proc.returncode is None:
                _signal_process_group(job.proc, signal.SIGKILL)
                try:
                    await asyncio.wait_for(job.proc.wait(), timeout=1.0)
                except TimeoutError:
                    pass
            if job.is_gpu:
                gpu_coordinator.release(job.job_id)

    def _register(self, job: JobRecord) -> None:
        # Sinir dolunca calismayan en eski kayit cikar; calisan is listeden ve mesguliyet denetiminden dusmez.
        if len(self._recent_ids) >= self._gecmis_siniri:
            evicted = next((jid for jid in reversed(self._recent_ids)
                            if getattr(self._jobs.get(jid), "status", None) != "running"), None)
            if evicted is not None:
                self._recent_ids.remove(evicted)
                self._jobs.pop(evicted, None)
        self._jobs[job.job_id] = job
        self._recent_ids.appendleft(job.job_id)

    def list_jobs(self) -> list[dict[str, Any]]:
        return [self._jobs[jid].summary() for jid in self._recent_ids if jid in self._jobs]

    def get_job(self, job_id: str) -> JobRecord:
        job = self._jobs.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail=f"Is bulunamadi: {job_id}")
        return job


runner = SinemaRunner()
