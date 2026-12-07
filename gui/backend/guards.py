"""Safety locks and guardrails: path sandbox, single-GPU lock, 48GB RAM gate, dry-run tokens."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import re
import subprocess
import time
import urllib.error
import urllib.request
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

from fastapi import HTTPException

from .config import (
    CONFIG_DIR,
    FILMLER_DIR,
    GPU_LOCK_FILE,
    MLX_SERVE_URL,
    mlx_rss_limit_gb,
)

logger = logging.getLogger(__name__)

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,60}$")

# `pgrep -f` komut satirinin TAMAMINA bakar ve yalniz kendisini dislar: ayni anda calisan baska bir `pgrep` (birden fazla sekme/istemci
# sagligi ayni anda sorgulayinca) desendeki kelimeyi kendi komut satirinda tasir ve "dis GPU sureci" sanilirdi (sahte "GPU mesgul").
# Bu yuzden her desen (1) koptions-bracket hilesiyle (`[s]d-cli`) yazilir: pgrep'in kendi komut satirindaki `[s]d-cli` metni desenle
# eslesmez, (2) ikili adina sabitlenir (`(^|/)...( |$)`): metninde bu kelime gecen bir kabuk/ajan sureci eslesmez.
GPU_PROCESS_PATTERNS = (
    ("sd-cli (MiniMax H3)", r"(^|/)[s]d-cli -M vid_gen"),
    ("sd-cli", r"(^|/)[s]d-cli( |$)"),
    ("sd-server", r"(^|/)[s]d-server( |$)"),
    ("mflux-generate", r"(^|/)[m]flux-generate( |$)"),
    ("realesrgan", r"(^|/)[r]ealesrgan-ncnn-vulkan( |$)"),
    ("rife-ncnn-vulkan", r"(^|/)[r]ife-ncnn-vulkan( |$)"),
    ("Blender", r"(^|/)[B]lender( |$)"),
    ("VoxCPM2 (audiocpp_cli)", r"(^|/)[a]udiocpp_cli( |$)"),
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
                check=False,
            )
            pids = [p.strip() for p in proc.stdout.splitlines() if p.strip()]
            if pids:
                return f"{label} (PID {', '.join(pids[:3])})"
        except (OSError, subprocess.SubprocessError) as exc:
            logger.debug("pgrep scan failed for %s: %s", pattern, exc)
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
    """Enforces single-GPU/MLX execution across in-process condition, gpu.lock, and OS pgrep."""

    def __init__(self) -> None:
        self._cond = asyncio.Condition()
        self._held: bool = False
        self.active_job_id: str | None = None
        self.active_job_label: str | None = None
        self.active_kind: Literal["mlx", "gpu"] | None = None
        self.started_at: float | None = None
        self.waiters: int = 0

    @property
    def is_locked(self) -> bool:
        return self._held

    def busy_error(self, label: str | None = None, elapsed_s: int | None = None) -> HTTPException:
        active_label = label or self.active_job_label or self.active_job_id or "aktif iş"
        elapsed = elapsed_s if elapsed_s is not None else (int(time.time() - self.started_at) if self.started_at else 0)
        return HTTPException(
            status_code=409,
            detail=(
                f"Yerel AI/GPU motoru meşgul: {active_label} ({elapsed} sn). "
                "Otomatik yeniden denenmez; iş bitince aynı düğmeye tekrar basın. "
                "Kimin başlattığını ve kuyruğu 'Arka plan işleri' penceresinde görebilirsiniz."
            ),
        )

    def current_status(self) -> dict[str, Any]:
        ext = detect_external_gpu_process()
        lock_info = self._read_lockfile()
        busy = self._held or ext is not None or lock_info is not None
        elapsed_s = int(time.time() - self.started_at) if self.started_at else 0
        active_kind: Literal["mlx", "gpu"] | None = self.active_kind
        if active_kind is None and (ext is not None or lock_info is not None):
            raw_kind = (lock_info or {}).get("kind")
            active_kind = raw_kind if raw_kind in ("mlx", "gpu") else "gpu"
        return {
            "busy": busy,
            "external_sd_cli_running": ext is not None,
            "external_process": ext,
            "active_job_id": self.active_job_id or (lock_info or {}).get("job_id"),
            "active_job_label": self.active_job_label or ext or (lock_info or {}).get("label"),
            "active_kind": active_kind,
            "waiters": self.waiters,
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
        except (OSError, ValueError, TypeError) as exc:
            logger.debug("GPU lockfile read failed: %s", exc)
        return None

    async def acquire(
        self,
        job_id: str,
        label: str,
        *,
        kind: Literal["mlx", "gpu"] = "gpu",
        wait_timeout_s: float = 0.0,
    ) -> None:
        async with self._cond:
            if self._held:
                if self.active_kind == "mlx" and wait_timeout_s > 0:
                    self.waiters += 1
                    deadline = time.monotonic() + wait_timeout_s
                    try:
                        while self._held and self.active_kind == "mlx":
                            remaining = deadline - time.monotonic()
                            if remaining <= 0:
                                break
                            try:
                                await asyncio.wait_for(self._cond.wait(), timeout=remaining)
                            except TimeoutError:
                                break
                    finally:
                        self.waiters -= 1
                if self._held:
                    raise self.busy_error()
            # Reserve slot atomically before releasing condition lock (prevents TOCTOU race).
            self._held = True
            self.active_job_id = job_id
            self.active_job_label = label
            self.active_kind = kind
            self.started_at = time.time()

        try:
            ext = await asyncio.to_thread(detect_external_gpu_process)
            if ext:
                raise self.busy_error(label=ext, elapsed_s=0)
            lock_info = self._read_lockfile()
            if lock_info:
                started = lock_info.get("started_at")
                elapsed = int(time.time() - started) if isinstance(started, (int, float)) else 0
                raise self.busy_error(label=str(lock_info.get("label") or "bilinmeyen iş"), elapsed_s=elapsed)
            try:
                CONFIG_DIR.mkdir(parents=True, exist_ok=True)
                GPU_LOCK_FILE.write_text(
                    json.dumps({
                        "pid": os.getpid(),
                        "job_id": job_id,
                        "label": label,
                        "kind": kind,
                        "started_at": self.started_at,
                    }),
                    encoding="utf-8",
                )
            except (OSError, TypeError, ValueError) as exc:
                logger.debug("GPU lockfile write failed: %s", exc)
        except BaseException:
            self.release(job_id)
            raise

    @asynccontextmanager
    async def lease(
        self,
        label: str,
        *,
        kind: Literal["mlx", "gpu"] = "mlx",
        wait_timeout_s: float = 0.0,
    ) -> AsyncIterator[str]:
        job_id = f"{kind}-{uuid.uuid4().hex[:8]}"
        await self.acquire(job_id, label, kind=kind, wait_timeout_s=wait_timeout_s)
        try:
            yield job_id
        finally:
            self.release(job_id)

    async def _notify_all(self) -> None:
        async with self._cond:
            self._cond.notify_all()

    def release(self, job_id: str) -> None:
        changed = False
        if self.active_job_id == job_id:
            self.active_job_id = None
            self.active_job_label = None
            self.active_kind = None
            self.started_at = None
            self._held = False
            changed = True
            try:
                if GPU_LOCK_FILE.exists():
                    data = json.loads(GPU_LOCK_FILE.read_text(encoding="utf-8"))
                    if data.get("job_id") == job_id:
                        GPU_LOCK_FILE.unlink(missing_ok=True)
            except (OSError, ValueError) as exc:
                logger.debug("GPU lockfile cleanup failed: %s", exc)
        if changed:
            try:
                loop = asyncio.get_running_loop()
                loop.create_task(self._notify_all())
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
            f"{time.time_ns()}:{self._hash_argv(argv)}".encode()
        ).hexdigest()[:24]
        self._tokens[token] = (self._hash_argv(argv), time.time() + self._ttl)
        return token

    def verify_and_consume(self, token: str | None, argv: list[str]) -> None:
        self.verify(token, argv)
        self.consume(token)

    def consume(self, token: str | None) -> None:
        """Belirteci harcar (is basariyla baslatildiktan sonra cagrilir)."""
        if token:
            self._tokens.pop(token, None)

    def verify(self, token: str | None, argv: list[str]) -> None:
        """Belirteci dogrular ama HARCAMAZ: GPU/RAM kapisi ya da onay kapisi reddederse yeniden deneme 428 almaz."""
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


def _current_mlx_rss_gb() -> float:
    try:
        ps_raw = subprocess.run(
            ["ps", "-ax", "-o", "rss=,comm="],
            capture_output=True,
            text=True,
            timeout=1.5,
            check=False,
        ).stdout
        max_kb = 0
        for line in ps_raw.splitlines():
            parts = line.strip().split(None, 1)
            if len(parts) < 2:
                continue
            rss_s, comm = parts
            lower = comm.lower()
            if ("mlx-serve" in lower or "mlx_serve" in lower) and rss_s.isdigit():
                max_kb = max(max_kb, int(rss_s))
        return round(max_kb / (1024 * 1024), 1)
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        logger.debug("MLX RSS scan failed: %s", exc)
        return 0.0


def _yalniz_bulut() -> bool:
    import sys

    from .config import SINEMA_PY

    if str(SINEMA_PY.parent) not in sys.path:
        sys.path.insert(0, str(SINEMA_PY.parent))
    import _bulut_kip

    return _bulut_kip.zorunlu_mu()


def unload_mlx_and_wait(max_wait_s: float = 5.0) -> dict[str, Any]:
    """Unloads every loaded/resident MLX-Serve model and waits up to max_wait_s for RSS to drop.
    `bulut_kip=zorunlu`: yerel durum degistirilmez (bos sonuc)."""
    unloaded: list[str] = []
    if _yalniz_bulut():
        return {"unloaded": unloaded, "count": 0}
    try:
        with urllib.request.urlopen(f"{MLX_SERVE_URL}/v1/models", timeout=2.5) as resp:
            payload = json.loads(resp.read().decode("utf-8", errors="replace"))
    except (urllib.error.URLError, OSError, ValueError):
        return {"unloaded": unloaded, "count": 0}

    for item in payload.get("data") or []:
        if not isinstance(item, dict):
            continue
        mid = item.get("id")
        if not mid:
            continue
        state = str(item.get("state") or "").lower()
        loaded = item.get("loaded") is True
        resident = int(item.get("bytes_resident") or 0) > 0
        if not (loaded or resident or state in ("loaded", "ready", "active")):
            continue
        req = urllib.request.Request(
            f"{MLX_SERVE_URL}/v1/unload-model",
            data=json.dumps({"model": mid}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=3.0):
                unloaded.append(str(mid))
        except (urllib.error.URLError, OSError):
            continue

    if unloaded and max_wait_s > 0:
        limit = mlx_rss_limit_gb()
        deadline = time.monotonic() + max_wait_s
        while time.monotonic() < deadline:
            if _current_mlx_rss_gb() <= limit:
                break
            time.sleep(0.3)

    return {"unloaded": unloaded, "count": len(unloaded)}


H3_MIN_FREE_GB = 24.0       # MiniMax H3 cekimi: en az bu kadar bos RAM
LIGHT_MIN_FREE_GB = 8.0     # H3 disi GPU/MLX isleri (muzik, gorsel model, kod render): daha hafif esik
H3_MAX_WIRED_COMPRESSED_GB = 22.0  # 48 GB Unified Memory: sabit (wired) + sikistirici ust siniri
H3_MAX_SWAP_USED_GB = 8.0          # Yuksek takas baskisinda H3 OOM/takilma riski
MLX_HOLD_HINT = (
    "MLX-Serve sureci modeller bosaltilsa bile tampon bellek tutar; "
    "serbest birakmak icin MLX-Serve uygulamasindan yeniden baslatin."
)


def memory_pressure_issue(ram: dict[str, Any]) -> str:
    """wired + sikistirici veya takas baskisi esigi asiyorsa Turkce acik neden dondurur."""
    wired = float(ram.get("wired_gb") or 0.0)
    compressed = float(ram.get("compressed_gb") or 0.0)
    swap_used = float(ram.get("swap_used_gb") or 0.0)
    swap_total = float(ram.get("swap_total_gb") or 0.0)
    wired_comp = round(wired + compressed, 1)
    nedenler: list[str] = []
    if wired_comp > H3_MAX_WIRED_COMPRESSED_GB:
        nedenler.append(
            f"sabit (wired) {wired:.1f} GB + sıkıştırıcı {compressed:.1f} GB = {wired_comp:.1f} GB "
            f"(en fazla {H3_MAX_WIRED_COMPRESSED_GB:g} GB)"
        )
    if swap_used > H3_MAX_SWAP_USED_GB:
        nedenler.append(
            f"takas (swap) {swap_used:.1f} GB / {swap_total:.1f} GB (en fazla {H3_MAX_SWAP_USED_GB:g} GB)"
        )
    if not nedenler:
        return ""
    ozet = (
        f"Bellek baskısı yüksek: {'; '.join(nedenler)} "
        f"[wired {wired:.1f} GB, sıkıştırıcı {compressed:.1f} GB, takas {swap_used:.1f} GB]. "
        "MLX-Serve'i yeniden başlatın veya ağır uygulamaları kapatın."
    )
    return ozet


def h3_license_accepted(film_dir: Path) -> bool:
    """True only when the director accepted the MiniMax H3 license (shotlist `h3_lisans_kabul` is True). Read-only."""
    try:
        data = json.loads((Path(film_dir) / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(data, dict) and data.get("h3_lisans_kabul") is True


def film_has_h3_shots(film_dir: Path) -> bool:
    """True when the film plans H3 shots (engine missing = h3). No readable/empty shot list counts as H3, as in the skill. Read-only."""
    try:
        data = json.loads((Path(film_dir) / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return True
    shots = data.get("shots") if isinstance(data, dict) else None
    if not isinstance(shots, list) or not shots:
        return True
    return any(isinstance(s, dict) and str(s.get("engine") or "h3").lower() == "h3" for s in shots)


def check_ram_preflight(telemetry: dict[str, Any], *, h3: bool = True) -> None:
    """48 GB Unified Memory safety. h3=True keeps the strict MiniMax H3 rule; h3=False uses the light rule."""
    ram = telemetry.get("ram", {})
    avail = float(ram.get("available_gb", 0.0))
    mlx_rss = float(ram.get("mlx_serve_rss_gb", 0.0))
    if not h3:
        if avail < LIGHT_MIN_FREE_GB:
            raise HTTPException(
                status_code=412,
                detail=(
                    f"Bellek On Kontrolu (hafif kural, H3 disi is) basarisiz: Kullanilabilir RAM {avail:.1f} GB "
                    f"(en az {LIGHT_MIN_FREE_GB:g} GB gerekir), MLX-Serve bellegi {mlx_rss:.1f} GB. "
                    "Bu is H3 cekimi icermedigi icin 24 GB esigi uygulanmadi. " + MLX_HOLD_HINT
                ),
            )
        return
    mlx_limit = mlx_rss_limit_gb()
    pressure_issue = memory_pressure_issue(ram)
    if avail < H3_MIN_FREE_GB or mlx_rss > mlx_limit or pressure_issue:
        parcalar = []
        if avail < H3_MIN_FREE_GB or mlx_rss > mlx_limit:
            parcalar.append(
                f"48 GB Bellek On Kontrolu basarisiz (H3 kurali): Kullanilabilir RAM {avail:.1f} GB "
                f"(en az {H3_MIN_FREE_GB:.1f} GB gerekir), MLX-Serve bellegi {mlx_rss:.1f} GB (en fazla {mlx_limit:g} GB)."
            )
        if pressure_issue:
            parcalar.append(pressure_issue)
        parcalar.append(
            "MiniMax H3 cekimi oncesi 'MLX Modellerini Bosalt ve Tekrar Kontrol Et' veya "
            "'MLX-Serve'i yeniden başlat' kullanın. " + MLX_HOLD_HINT
        )
        raise HTTPException(status_code=412, detail=" ".join(parcalar))


gpu_coordinator = GPUJobCoordinator()
dry_run_store = DryRunTokenStore()
