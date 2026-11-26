"""Safety locks and guardrails: path sandbox, single-GPU lock, 48GB RAM gate, dry-run tokens."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import subprocess
import time
from pathlib import Path
from typing import Any

from fastapi import HTTPException

from .config import CONFIG_DIR, FILMLER_DIR, GPU_LOCK_FILE

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,60}$")

GPU_PROCESS_PATTERNS = (
    ("sd-cli (MiniMax H3)", "sd-cli -M vid_gen"),
    ("sd-cli", "sd-cli"),
    ("mflux-generate", "mflux-generate"),
    ("realesrgan", "realesrgan-ncnn-vulkan"),
)


def film_arg(slug: str) -> str:
    """Absolute film path for sinema.py argv: works for any film root, not only <repo>/Filmler."""
    return str(get_project_dir(slug))


def validate_slug(slug: str) -> str:
    """Validates project slug against safe folder regex."""
    if not slug or not SLUG_RE.match(slug):
        raise HTTPException(
            status_code=400,
            detail=f"Gecersiz film kodu: '{slug}'. Yalniz kucuk harf, rakam, '-' ve '_' kullanin.",
        )
    return slug


def get_project_dir(slug: str, must_exist: bool = True) -> Path:
    """Returns sandboxed Filmler/<slug> directory."""
    validate_slug(slug)
    film_dir = (FILMLER_DIR / slug).resolve()
    if not film_dir.is_relative_to(FILMLER_DIR):
        raise HTTPException(status_code=403, detail="Proje yolu sandbox disina cikamaz.")
    if must_exist and not film_dir.is_dir():
        raise HTTPException(status_code=404, detail=f"Film klasoru bulunamadi: Filmler/{slug}")
    return film_dir


def resolve_project_path(slug: str, rel_path: str, must_exist: bool = False) -> Path:
    """Resolves a relative path strictly inside Filmler/<slug>/."""
    film_dir = get_project_dir(slug, must_exist=True)
    if not rel_path or rel_path.startswith("/") or "\x00" in rel_path:
        raise HTTPException(status_code=403, detail="Gecersiz goreli dosya yolu.")
    candidate = (film_dir / rel_path).resolve()
    if not candidate.is_relative_to(film_dir):
        raise HTTPException(status_code=403, detail="Dosya yolu proje sinirlari disinda.")
    if must_exist and not candidate.exists():
        raise HTTPException(status_code=404, detail=f"Dosya bulunamadi: {rel_path}")
    return candidate


def detect_external_gpu_process() -> str | None:
    """Scans macOS process list for active GPU heavy binaries outside our lock."""
    for label, pattern in GPU_PROCESS_PATTERNS:
        try:
            proc = subprocess.run(
                ["pgrep", "-f", pattern],
                capture_output=True,
                text=True,
                timeout=1.5,
            )
            pids = [p.strip() for p in proc.stdout.splitlines() if p.strip()]
            if pids:
                return f"{label} (PID {', '.join(pids[:3])})"
        except Exception:
            continue
    return None


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


class GPUJobCoordinator:
    """Enforces single-GPU job execution across in-process lock, gpu.lock, and OS pgrep."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self.active_job_id: str | None = None
        self.active_job_label: str | None = None
        self.started_at: float | None = None

    def current_status(self) -> dict[str, Any]:
        ext = detect_external_gpu_process()
        lock_info = self._read_lockfile()
        busy = self._lock.locked() or ext is not None or lock_info is not None
        elapsed_s = int(time.time() - self.started_at) if self.started_at else 0
        return {
            "busy": busy,
            "external_sd_cli_running": ext is not None,
            "external_process": ext,
            "active_job_id": self.active_job_id or (lock_info or {}).get("job_id"),
            "active_job_label": self.active_job_label or ext or (lock_info or {}).get("label"),
            "elapsed_s": elapsed_s,
        }

    def _read_lockfile(self) -> dict[str, Any] | None:
        if not GPU_LOCK_FILE.exists():
            return None
        try:
            data = json.loads(GPU_LOCK_FILE.read_text(encoding="utf-8"))
            pid = int(data.get("pid", 0))
            if _pid_alive(pid):
                return data
            GPU_LOCK_FILE.unlink(missing_ok=True)
        except Exception:
            pass
        return None

    async def acquire(self, job_id: str, label: str) -> None:
        if self._lock.locked():
            raise HTTPException(
                status_code=409,
                detail=f"GPU su anda mesgul: {self.active_job_label or self.active_job_id}. Ayni anda tek GPU isi calisabilir.",
            )
        ext = detect_external_gpu_process()
        if ext:
            raise HTTPException(
                status_code=409,
                detail=f"Baska bir GPU islemi aktif ({ext}). Tamamlanana kadar yeni GPU isi baslatilmaz.",
            )
        lock_info = self._read_lockfile()
        if lock_info:
            raise HTTPException(
                status_code=409,
                detail=f"GPU kilit dosyasi aktif ({lock_info.get('label', 'bilinmeyen is')}).",
            )
        await self._lock.acquire()
        self.active_job_id = job_id
        self.active_job_label = label
        self.started_at = time.time()
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            GPU_LOCK_FILE.write_text(
                json.dumps({
                    "pid": os.getpid(),
                    "job_id": job_id,
                    "label": label,
                    "started_at": self.started_at,
                }),
                encoding="utf-8",
            )
        except Exception:
            pass

    def release(self, job_id: str) -> None:
        if self.active_job_id == job_id:
            self.active_job_id = None
            self.active_job_label = None
            self.started_at = None
            try:
                if GPU_LOCK_FILE.exists():
                    data = json.loads(GPU_LOCK_FILE.read_text(encoding="utf-8"))
                    if data.get("job_id") == job_id:
                        GPU_LOCK_FILE.unlink(missing_ok=True)
            except Exception:
                pass
        if self._lock.locked():
            try:
                self._lock.release()
            except RuntimeError:
                pass


class DryRunTokenStore:
    """Issues and consumes 5-minute TTL tokens hashed over canonical sinema.py argv."""

    def __init__(self, ttl_seconds: int = 300) -> None:
        self._ttl = ttl_seconds
        self._tokens: dict[str, tuple[str, float]] = {}

    @staticmethod
    def _hash_argv(argv: list[str]) -> str:
        raw = json.dumps(argv, ensure_ascii=False).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()

    def _prune(self) -> None:
        now = time.time()
        expired = [k for k, (_, exp) in self._tokens.items() if exp < now]
        for k in expired:
            self._tokens.pop(k, None)

    def issue(self, argv: list[str]) -> str:
        self._prune()
        token = hashlib.sha256(
            f"{time.time_ns()}:{self._hash_argv(argv)}".encode("utf-8")
        ).hexdigest()[:24]
        self._tokens[token] = (self._hash_argv(argv), time.time() + self._ttl)
        return token

    def verify_and_consume(self, token: str | None, argv: list[str]) -> None:
        self._prune()
        if not token:
            raise HTTPException(
                status_code=428,
                detail="Onay belirteci (confirm_token) eksik. GPU isleminden once dry-run onizlemesi alin.",
            )
        entry = self._tokens.get(token)
        if not entry:
            raise HTTPException(
                status_code=428,
                detail="Onay belirteci gecersiz veya suresi dolmus (5 dk). Lutfen plani yeniden hesaplayin.",
            )
        expected_hash, expires_at = entry
        if expires_at < time.time():
            self._tokens.pop(token, None)
            raise HTTPException(
                status_code=428,
                detail="Onay belirtecinin suresi doldu. Plani yeniden hesaplayin.",
            )
        actual_hash = self._hash_argv(argv)
        if expected_hash != actual_hash:
            raise HTTPException(
                status_code=428,
                detail="Secilen parametreler onizleme plani ile uyusmuyor. Plani yeniden hesaplayin.",
            )
        self._tokens.pop(token, None)


def check_ram_preflight(telemetry: dict[str, Any]) -> None:
    """Enforces 48 GB Unified Memory safety before MiniMax H3 shoots."""
    ram = telemetry.get("ram", {})
    avail = float(ram.get("available_gb", 0.0))
    mlx_rss = float(ram.get("mlx_serve_rss_gb", 0.0))
    if avail < 24.0 or mlx_rss > 4.0:
        raise HTTPException(
            status_code=412,
            detail=(
                f"48 GB Bellek On Kontrolu basarisiz: Kullanilabilir RAM {avail:.1f} GB "
                f"(en az 24.0 GB gerekir), MLX-Serve bellegi {mlx_rss:.1f} GB (en fazla 4.0 GB). "
                "MiniMax H3 cekimi oncesi MLX-Serve.app penceresinden yuklu modelleri bosaltip 'Tekrar Kontrol Et' butonuna basin."
            ),
        )


gpu_coordinator = GPUJobCoordinator()
dry_run_store = DryRunTokenStore()
