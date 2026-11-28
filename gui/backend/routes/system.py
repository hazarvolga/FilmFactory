"""System health, doctor, hardware telemetry SSE, Finder reveal, and job logs."""

from __future__ import annotations

import asyncio
import json
import subprocess
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from ..config import FILMFACTORY_ROOT, FILMLER_DIR, SINEMA_PY, VENV_PYTHON, sinema_version
from ..guards import resolve_project_path, unload_mlx_and_wait
from ..runner import runner
from ..telemetry import collect_telemetry, is_fsq_available

router = APIRouter(tags=["system"])


class RevealRequest(BaseModel):
    slug: str
    rel_path: str = "."


@router.get("/health")
async def health() -> dict[str, Any]:
    code, out, _ = await runner.run_capture("doctor", ["--json"], timeout=10.0)
    ffmpeg_ver = "9.0.2"
    try:
        ff = subprocess.run(
            ["/opt/homebrew/bin/ffmpeg", "-version"],
            capture_output=True,
            text=True,
            timeout=1.5,
        )
        if ff.returncode == 0 and ff.stdout:
            ffmpeg_ver = ff.stdout.splitlines()[0].split()[2]
    except Exception:
        pass
    return {
        "status": "ok",
        "sinema_version": sinema_version(),
        "doctor_ok": code == 0,
        "python": str(VENV_PYTHON),
        "sinema_py": str(SINEMA_PY),
        "ffmpeg": ffmpeg_ver,
        "film_root": str(FILMLER_DIR),
        "workspace": str(FILMFACTORY_ROOT),
    }


@router.get("/system/doctor")
async def system_doctor() -> dict[str, Any]:
    code, out, err = await runner.run_capture("doctor", ["--json"], timeout=15.0)
    try:
        items = json.loads(out)
    except Exception:
        items = []
    fsq_ok = is_fsq_available()
    return {
        "ok": code == 0,
        "items": items,
        "raw_error": err.strip() if code != 0 else "",
        "ace_step_capabilities": {
            "metin": True,
            "cover": fsq_ok,
            "repaint": fsq_ok,
            "missing_fsq_reason": None if fsq_ok else "fsq.safetensors eksik — yalniz --mod metin kullanilabilir",
        },
    }


@router.get("/system/telemetry")
async def telemetry_snapshot() -> dict[str, Any]:
    return await collect_telemetry()


@router.post("/system/mlx/unload")
async def unload_mlx_models() -> dict[str, Any]:
    """Unloads loaded MLX-Serve models and returns refreshed RAM/MLX telemetry."""
    res = await asyncio.to_thread(unload_mlx_and_wait)
    return {"ok": True, **res, "telemetry": await collect_telemetry()}


@router.get("/system/telemetry/stream")
async def telemetry_stream() -> StreamingResponse:
    async def event_gen():
        while True:
            try:
                payload = await collect_telemetry()
                yield f"event: telemetry\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
            except Exception as exc:
                yield f"event: telemetry\ndata: {json.dumps({'error': str(exc)})}\n\n"
            await asyncio.sleep(2.0)

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/system/reveal")
async def reveal_in_finder(body: RevealRequest) -> dict[str, Any]:
    target = (
        resolve_project_path(body.slug, body.rel_path, must_exist=True)
        if body.rel_path not in (".", "")
        else resolve_project_path(body.slug, "STATE.md", must_exist=False).parent
    )
    proc = subprocess.run(["open", "-R", str(target)], capture_output=True, text=True)
    if proc.returncode != 0:
        raise HTTPException(status_code=500, detail=proc.stderr.strip() or "Finder acilamadi.")
    return {"ok": True, "path": str(target)}


@router.get("/jobs")
async def list_jobs() -> dict[str, Any]:
    return {"jobs": runner.list_jobs()}


@router.get("/jobs/{job_id}/stream")
async def stream_job(job_id: str) -> StreamingResponse:
    job = runner.get_job(job_id)

    async def event_gen():
        for line in list(job.logs):
            yield f"data: {json.dumps({'type': 'log', 'line': line}, ensure_ascii=False)}\n\n"
        if job.status != "running":
            yield f"data: {json.dumps({'type': 'done' if job.status in ('done', 'stopped') else 'error', 'status': job.status, 'exit_code': job.exit_code}, ensure_ascii=False)}\n\n"
            return

        q: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=256)
        job.subscribers.add(q)
        try:
            while True:
                ev = await q.get()
                yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"
                if ev.get("type") in ("done", "error"):
                    break
        finally:
            job.subscribers.discard(q)

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
