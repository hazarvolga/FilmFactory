"""Live macOS hardware telemetry: 48 GB RAM, MLX-Serve RSS + models, and GPU status."""

from __future__ import annotations

import datetime as dt
import logging
import re
import subprocess
from pathlib import Path
from typing import Any

import httpx

from .config import MLX_SERVE_URL, mlx_rss_limit_gb
from .guards import (
    H3_MIN_FREE_GB,
    LIGHT_MIN_FREE_GB,
    MLX_HOLD_HINT,
    gpu_coordinator,
    memory_pressure_issue,
)

logger = logging.getLogger(__name__)

PAGE_SIZE_RE = re.compile(r"page size of (\d+) bytes")
VM_LINE_RE = re.compile(r"^(.+?):\s+(\d+)\.$")
SWAP_PAIR_RE = re.compile(r"(total|used)\s*=\s*([\d.]+)\s*([KMGT])", re.IGNORECASE)


def _swap_unit_gb(value: str, unit: str) -> float:
    scale = {"K": 1 / (1024 * 1024), "M": 1 / 1024, "G": 1.0, "T": 1024.0}
    return float(value) * scale.get(unit.upper(), 0.0)


def detect_fsq_safetensors() -> bool:
    """Checks known local HuggingFace/MLX-Serve caches for ACE-Step fsq.safetensors."""
    roots = [
        Path.home() / ".cache" / "huggingface",
        Path.home() / ".cache" / "mlx-serve",
        Path.home() / "Library" / "Application Support" / "MLX-Serve",
    ]
    for root in roots:
        if not root.exists():
            continue
        try:
            for match in root.rglob("fsq.safetensors"):
                if match.is_file():
                    return True
        except OSError as exc:
            logger.debug("fsq.safetensors scan failed under %s: %s", root, exc)
            continue
    return False


_FSQ_AVAILABLE_CACHE: bool | None = None


def is_fsq_available() -> bool:
    global _FSQ_AVAILABLE_CACHE
    if _FSQ_AVAILABLE_CACHE is None:
        _FSQ_AVAILABLE_CACHE = detect_fsq_safetensors()
    return _FSQ_AVAILABLE_CACHE


def read_macos_ram() -> dict[str, Any]:
    """Reads total, available (free + inactive + speculative) RAM and MLX-Serve RSS.

    `purgeable` is not added: those pages are already counted inside active/inactive (double count).
    Same formula as the skill BELLEK gate (`_kapi.bos_ram_gb`). If vm_stat cannot be read, available RAM
    is unknown: `available_measured` False, `available_gb` 0.0, so H3 never looks safe (fail closed).
    """
    total_gb = 48.0
    used_gb = 0.0
    available_gb = 0.0
    wired_gb = 0.0
    compressed_gb = 0.0
    swap_used_gb = 0.0
    swap_total_gb = 0.0
    available_measured = False

    try:
        raw_total = subprocess.run(
            ["sysctl", "-n", "hw.memsize"],
            capture_output=True,
            text=True,
            timeout=1.5,
            check=False,
        ).stdout.strip()
        if raw_total.isdigit():
            total_gb = round(int(raw_total) / (1024 ** 3), 1)
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        logger.debug("sysctl hw.memsize failed: %s", exc)

    try:
        vm_raw = subprocess.run(
            ["vm_stat"],
            capture_output=True,
            text=True,
            timeout=1.5,
            check=False,
        ).stdout
        page_size = 16384
        stats: dict[str, int] = {}
        for line in vm_raw.splitlines():
            pm = PAGE_SIZE_RE.search(line)
            if pm:
                page_size = int(pm.group(1))
                continue
            lm = VM_LINE_RE.match(line.strip())
            if lm:
                stats[lm.group(1).strip()] = int(lm.group(2))
        avail_keys = ("Pages free", "Pages inactive", "Pages speculative")
        if any(k in stats for k in avail_keys):
            gb = page_size / (1024 ** 3)
            avail_pages = sum(stats.get(k, 0) for k in avail_keys)
            available_gb = round(avail_pages * gb, 1)
            available_gb = min(available_gb, total_gb)
            wired_gb = round(stats.get("Pages wired down", 0) * gb, 1)
            compressed_gb = round(stats.get("Pages occupied by compressor", 0) * gb, 1)
            used_gb = round(max(0.0, total_gb - available_gb), 1)
            available_measured = True
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        logger.debug("vm_stat failed: %s", exc)

    try:
        swap_raw = subprocess.run(
            ["sysctl", "vm.swapusage"],
            capture_output=True,
            text=True,
            timeout=1.5,
            check=False,
        ).stdout
        for sm in SWAP_PAIR_RE.finditer(swap_raw or ""):
            key = sm.group(1).lower()
            val_gb = round(_swap_unit_gb(sm.group(2), sm.group(3)), 1)
            if key == "total":
                swap_total_gb = val_gb
            elif key == "used":
                swap_used_gb = val_gb
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        logger.debug("sysctl vm.swapusage failed: %s", exc)

    mlx_rss_gb = 0.0
    mlx_pid: int | None = None
    try:
        ps_raw = subprocess.run(
            ["ps", "-ax", "-o", "pid=,rss=,comm="],
            capture_output=True,
            text=True,
            timeout=1.5,
            check=False,
        ).stdout
        max_kb = 0
        for line in ps_raw.splitlines():
            parts = line.strip().split(None, 2)
            if len(parts) < 3:
                continue
            pid_s, rss_s, comm = parts
            lower = comm.lower()
            if "mlx-serve" in lower or "mlx_serve" in lower:
                kb = int(rss_s) if rss_s.isdigit() else 0
                if kb >= max_kb:
                    max_kb = kb
                    mlx_pid = int(pid_s) if pid_s.isdigit() else None
        mlx_rss_gb = round(max_kb / (1024 * 1024), 1)
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        logger.debug("ps mlx-serve scan failed: %s", exc)

    mlx_limit = mlx_rss_limit_gb()
    ram_metrics = {
        "wired_gb": wired_gb,
        "compressed_gb": compressed_gb,
        "swap_used_gb": swap_used_gb,
        "swap_total_gb": swap_total_gb,
    }
    pressure_issue = memory_pressure_issue(ram_metrics) if available_measured else ""
    preflight_ok = (
        available_measured
        and available_gb >= H3_MIN_FREE_GB
        and mlx_rss_gb <= mlx_limit
        and not pressure_issue
    )
    light_ok = available_measured and available_gb >= LIGHT_MIN_FREE_GB
    warning = None
    if not available_measured:
        warning = "H3 kurali: Boş RAM ölçülemedi; güvenlik için H3 ve bellek ön kontrolü geçmez."
    elif not preflight_ok:
        parcalar = []
        if available_gb < H3_MIN_FREE_GB or mlx_rss_gb > mlx_limit:
            parcalar.append(
                f"H3 kurali: Bos RAM {available_gb:.1f} GB (min {H3_MIN_FREE_GB:g} GB) · "
                f"MLX-Serve {mlx_rss_gb:.1f} GB (maks {mlx_limit:g} GB)"
            )
            if mlx_rss_gb > mlx_limit:
                parcalar.append(MLX_HOLD_HINT)
        if pressure_issue:
            parcalar.append(pressure_issue)
        if light_ok:
            parcalar.append(
                f"H3 disi isler (muzik, kod, gorsel) icin hafif kural (min {LIGHT_MIN_FREE_GB:g} GB) gecerli ve saglanıyor."
            )
        warning = " ".join(parcalar)

    return {
        "total_gb": total_gb,
        "used_gb": used_gb,
        "available_gb": available_gb,
        "wired_gb": wired_gb,
        "compressed_gb": compressed_gb,
        "swap_used_gb": swap_used_gb,
        "swap_total_gb": swap_total_gb,
        "available_measured": available_measured,
        "mlx_serve_rss_gb": mlx_rss_gb,
        "mlx_serve_pid": mlx_pid,
        "h3_preflight_ok": preflight_ok,
        "light_preflight_ok": light_ok,
        "h3_warning": warning,
    }


_MLX_PROBE_TIMEOUT = httpx.Timeout(3.5, connect=1.5)
_MLX_TIMEOUT_RETRIES = 1


async def query_mlx_serve() -> dict[str, Any]:
    """Queries local MLX-Serve /v1/models live (never cached, no proxy env interference).

    On transient read timeout (e.g. first probe while a model is loading), retries once so the UI
    does not falsely flash offline; on ConnectError (server closed), returns offline immediately.
    """
    online = False
    models: list[dict[str, Any]] = []
    for attempt in range(_MLX_TIMEOUT_RETRIES + 1):
        try:
            async with httpx.AsyncClient(timeout=_MLX_PROBE_TIMEOUT, trust_env=False) as client:
                resp = await client.get(
                    f"{MLX_SERVE_URL}/v1/models",
                    headers={"Cache-Control": "no-store"},
                )
            if resp.status_code == 200:
                payload = resp.json()
                if isinstance(payload, dict):
                    raw_data = payload.get("data", [])
                    data = raw_data if isinstance(raw_data, list) else []
                    parsed: list[dict[str, Any]] = []
                    for m in data:
                        if not isinstance(m, dict):
                            continue
                        parsed.append({
                            "id": m.get("id", "unknown"),
                            "state": m.get("state", "ready"),
                            "capabilities": m.get("capabilities") or [],
                        })
                    online = True
                    models = parsed
            break
        except httpx.TimeoutException as exc:
            logger.debug("MLX-Serve query timeout (attempt %d): %s", attempt + 1, exc)
            online = False
            models = []
            continue
        except (httpx.HTTPError, OSError, ValueError, TypeError) as exc:
            logger.debug("MLX-Serve query failed: %s", exc)
            online = False
            models = []
            break

    if not online:
        models = []

    return {
        "url": MLX_SERVE_URL,
        "online": online,
        "model_count": len(models),
        "models": models,
        "ace_step_fsq_available": is_fsq_available(),
    }


async def collect_telemetry() -> dict[str, Any]:
    """Returns full top-bar telemetry snapshot."""
    ram = read_macos_ram()
    mlx = await query_mlx_serve()
    gpu = gpu_coordinator.current_status()
    return {
        "ts": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "ram": ram,
        "mlx_serve": mlx,
        "gpu": gpu,
    }
