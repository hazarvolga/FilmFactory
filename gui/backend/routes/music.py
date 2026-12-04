"""Music-First Besteci routes: cue sheet, RMS/beat waveform, dry-run, fsq guard, QC & merge."""

from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from ..approvals import closed_for, read_approvals
from ..editors import auto_plan_music, update_music_cue
from ..guards import (
    dry_run_store,
    film_arg,
    get_project_dir,
    resolve_project_path,
    validate_slug,
)
from ..readers import _find_cue_sheet, compute_waveform, read_music
from ..runner import runner
from ..telemetry import is_fsq_available

router = APIRouter(tags=["music"])
CUE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")


def _validate_cue_id(cue_id: str) -> str:
    clean = (cue_id or "").strip()
    if not clean or ".." in clean or not CUE_ID_RE.fullmatch(clean):
        raise HTTPException(status_code=422, detail=f"Gecersiz cue kimligi: {cue_id!r}")
    return clean


class MusicGenerateRequest(BaseModel):
    mod: str = "metin"
    aday: int = 1
    seed: int | None = None
    yapi: bool = True
    dry_run: bool = True
    confirm_token: str | None = None


class MusicRepaintRequest(BaseModel):
    dosya: str
    bas: float
    son: float
    prompt: str = ""
    dry_run: bool = True   # varsayilan yalniz onizleme; gercek is belirtecle ikinci istekte
    confirm_token: str | None = None


class MusicSelectRequest(BaseModel):
    dosya: str


class MusicCueUpdateRequest(BaseModel):
    prompt: str | None = None
    bpm: float | None = None
    keyscale: str | None = None
    giris: float | None = None
    cikis: float | None = None
    palet: str | None = None
    gorev: str | None = None


@router.get("/projects/{slug}/music")
async def get_music(slug: str) -> dict[str, Any]:
    return read_music(slug)


@router.post("/projects/{slug}/music/auto-plan")
async def post_music_auto_plan(slug: str) -> dict[str, Any]:
    """Creates initial 06_ses/score_plan.json and 06_ses/cue_sheet.json from Brief & shotlist if missing."""
    validate_slug(slug)
    res = auto_plan_music(slug)
    return {**res, "music": read_music(slug)}


@router.put("/projects/{slug}/music/cues/{cue_id}")
async def put_music_cue(slug: str, cue_id: str, body: MusicCueUpdateRequest) -> dict[str, Any]:
    """Updates prompt, bpm, keyscale, timing, or palet for a cue in cue_sheet.json."""
    validate_slug(slug)
    cue_id = _validate_cue_id(cue_id)
    res = update_music_cue(slug, cue_id, body.model_dump(exclude_none=True))
    return {**res, "music": read_music(slug)}


@router.get("/projects/{slug}/music/cues/{cue_id}/waveform")
async def get_cue_waveform(
    slug: str,
    cue_id: str,
    file: str | None = Query(default=None),
    points: int = Query(default=240, ge=60, le=600),
) -> dict[str, Any]:
    cue_id = _validate_cue_id(cue_id)
    return compute_waveform(slug, cue_id, rel_file=file, points=points)


@router.post("/projects/{slug}/music/cues/{cue_id}/tempo")
async def run_tempo(slug: str, cue_id: str) -> dict[str, Any]:
    validate_slug(slug)
    cue_id = _validate_cue_id(cue_id)
    code, out, err = await runner.run_capture(
        "besteci",
        ["tempo", film_arg(slug), "--cue", cue_id],
        timeout=30.0,
    )
    if code != 0:
        raise HTTPException(status_code=400, detail=err.strip() or out.strip())
    return {"ok": True, "output": out.strip(), "music": read_music(slug)}


@router.post("/projects/{slug}/music/cues/{cue_id}/maket")
async def run_maket(slug: str, cue_id: str) -> dict[str, Any]:
    validate_slug(slug)
    cue_id = _validate_cue_id(cue_id)
    code, out, err = await runner.run_capture(
        "besteci",
        ["maket", film_arg(slug), "--cue", cue_id],
        timeout=45.0,
    )
    if code != 0:
        raise HTTPException(status_code=400, detail=err.strip() or out.strip())
    return {"ok": True, "output": out.strip(), "music": read_music(slug)}


async def _theme_gate_error(slug: str, cue_id: str) -> str:
    """Theme approval gate for this cue's theme on films where approvals are enforced; '' when open."""
    cues = _find_cue_sheet(get_project_dir(slug)).get("cues", [])
    tema = next((c.get("tema") for c in cues if c.get("id") == cue_id), None) or "A"
    closed = closed_for(await read_approvals(slug), (f"tema {tema}",))
    return closed[0]["sorun"] if closed else ""


@router.post("/projects/{slug}/music/cues/{cue_id}/generate")
async def generate_music(slug: str, cue_id: str, body: MusicGenerateRequest) -> dict[str, Any]:
    validate_slug(slug)
    cue_id = _validate_cue_id(cue_id)
    if body.mod not in ("metin", "cover"):
        raise HTTPException(status_code=400, detail="mod yalniz 'metin' veya 'cover' olabilir.")
    if body.mod == "cover" and not is_fsq_available():
        raise HTTPException(
            status_code=409,
            detail="MLX-Serve ACE-Step fsq.safetensors eksik: cover modu devre disi, --mod metin kullanin.",
        )

    argv = ["uret", film_arg(slug), "--cue", cue_id, "--mod", body.mod, "--aday", str(body.aday)]
    if body.yapi:
        argv.append("--yapi")
    if body.seed is not None:
        argv.extend(["--seed", str(body.seed)])

    gate_error = await _theme_gate_error(slug, cue_id)
    if body.dry_run:
        code, out, err = await runner.run_capture("besteci", [*argv, "--dry-run"], timeout=30.0)
        token = dry_run_store.issue(["besteci", *argv]) if code == 0 and not gate_error else None
        return {
            "dry_run": True,
            "ok": code == 0,
            "stdout": out,
            "stderr": err,
            "gate_error": gate_error,
            "confirm_token": token,
        }
    if gate_error:
        raise HTTPException(status_code=409, detail=gate_error)

    dry_run_store.verify(body.confirm_token, ["besteci", *argv])
    job = await runner.start_job(
        "besteci",
        argv,
        label=f"ACE-Step uretim: {slug} {cue_id} ({body.mod})",
        slug=slug,
        is_gpu=True,
    )
    dry_run_store.consume(body.confirm_token)  # yalniz is baslayinca harcanir
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream"}


@router.post("/projects/{slug}/music/cues/{cue_id}/repaint")
async def repaint_music(slug: str, cue_id: str, body: MusicRepaintRequest) -> dict[str, Any]:
    validate_slug(slug)
    cue_id = _validate_cue_id(cue_id)
    resolve_project_path(slug, body.dosya, must_exist=False)
    if not is_fsq_available():
        raise HTTPException(
            status_code=409,
            detail="MLX-Serve ACE-Step fsq.safetensors eksik: repaint modu devre disi. Yeni --mod metin adayi uretebilirsiniz.",
        )
    argv = [
        "duzelt",
        film_arg(slug),
        "--cue",
        cue_id,
        "--dosya",
        body.dosya,
        "--bas",
        str(body.bas),
        "--son",
        str(body.son),
    ]
    if body.prompt.strip():
        argv.extend(["--prompt", body.prompt.strip()])

    if body.dry_run:
        code, out, err = await runner.run_capture("besteci", [*argv, "--dry-run"], timeout=30.0)
        return {
            "dry_run": True,
            "ok": code == 0,
            "stdout": out,
            "stderr": err,
            "tahmin": f"ACE-Step repaint · {body.bas:g}-{body.son:g} sn arasi yeniden yazilir · GPU kullanir",
            "confirm_token": dry_run_store.issue(["besteci", *argv]) if code == 0 else None,   # Paket1 fix 4
        }

    dry_run_store.verify(body.confirm_token, ["besteci", *argv])
    job = await runner.start_job(
        "besteci",
        argv,
        label=f"ACE-Step repaint: {slug} {cue_id}",
        slug=slug,
        is_gpu=True,
    )
    dry_run_store.consume(body.confirm_token)  # yalniz is baslayinca harcanir
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream"}


@router.post("/projects/{slug}/music/cues/{cue_id}/qc")
async def qc_music(slug: str, cue_id: str) -> dict[str, Any]:
    validate_slug(slug)
    cue_id = _validate_cue_id(cue_id)
    code, out, err = await runner.run_capture(
        "besteci",
        ["qc", film_arg(slug), "--cue", cue_id],
        timeout=90.0,
    )
    if code != 0:
        raise HTTPException(status_code=400, detail=err.strip() or out.strip())
    return {"ok": True, "output": out.strip(), "music": read_music(slug)}


@router.post("/projects/{slug}/music/cues/{cue_id}/select")
async def select_music(slug: str, cue_id: str, body: MusicSelectRequest) -> dict[str, Any]:
    validate_slug(slug)
    cue_id = _validate_cue_id(cue_id)
    resolve_project_path(slug, body.dosya, must_exist=False)
    code, out, err = await runner.run_capture(
        "besteci",
        ["sec", film_arg(slug), "--cue", cue_id, "--dosya", body.dosya],
        timeout=20.0,
    )
    if code != 0:
        raise HTTPException(status_code=400, detail=err.strip() or out.strip())
    return {"ok": True, "output": out.strip(), "music": read_music(slug)}


@router.post("/projects/{slug}/music/merge")
async def merge_music(slug: str) -> dict[str, Any]:
    validate_slug(slug)
    code, out, err = await runner.run_capture(
        "besteci",
        ["birlestir", film_arg(slug)],
        timeout=45.0,
    )
    if code != 0:
        raise HTTPException(status_code=400, detail=err.strip() or out.strip())
    await runner.run_capture("durum", [film_arg(slug)], timeout=15.0)
    return {"ok": True, "output": out.strip(), "music": read_music(slug)}
