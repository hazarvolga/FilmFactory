"""Autopilot (`sinema.py oto`) routes: status, start (Durak 1/2/3), single-step approve+next, and clean stop."""

from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..approvals import skill_error
from ..brief_autofill import autofill as brief_autofill
from ..brief_draft import unload_model
from ..guards import (
    check_ram_preflight,
    film_arg,
    get_project_dir,
    unload_mlx_and_wait,
    validate_slug,
)
from ..runner import runner
from ..telemetry import collect_telemetry

import _ortak  # skill module (on sys.path via brief_draft)  # isort: skip

logger = logging.getLogger(__name__)

router = APIRouter(tags=["oto"])
SIZE_RE = re.compile(r"^\d{3,4}x\d{3,4}$")
_GPU_STEP_IDS = frozenset({"referanslar", "keyframes", "muzik", "cekim", "ses", "kod", "master"})


class OtoStartRequest(BaseModel):
    durak: int = 1
    dry_run: bool = False
    katman: Literal["taslak", "orta", "kilit"] = "taslak"
    adim: int | None = None
    boyut: str = "1920x1080"


class OtoStepRequest(BaseModel):
    onayla: bool = True
    not_: str = ""


def _parse_oto_json(out: str) -> dict[str, Any]:
    text = out.strip()
    if text.startswith("{"):
        try:
            obj = json.loads(text)
            if isinstance(obj, dict):
                return obj
        except ValueError:
            pass
    for line in reversed(text.splitlines()):
        s = line.strip()
        if s.startswith("{"):
            try:
                obj = json.loads(s)
                if isinstance(obj, dict):
                    return obj
            except ValueError:
                pass
    raise HTTPException(status_code=502, detail="Otomatik pilot JSON ciktisi okunamadi.")


@router.get("/projects/{slug}/oto")
async def get_oto_status(slug: str) -> dict[str, Any]:
    validate_slug(slug)
    get_project_dir(slug)
    code, out, err = await runner.run_capture("oto", ["durum", film_arg(slug), "--json"], timeout=30.0)
    if code != 0:
        raise HTTPException(status_code=422 if code == 2 else 500, detail=skill_error(out, err))
    obj = _parse_oto_json(out)
    hata = str(obj.get("son_hata") or "")
    if hata.startswith("brief") and "zorunlu alanlari eksik" in hata and \
            _ortak.brief_dolu_satir(get_project_dir(slug) / "00_brief" / "brief.md") >= _ortak.BRIEF_MIN_ALAN:
        obj["son_hata"] = None      # brief sonradan dolduruldu: eski hata basligi kalmasin
        if obj.get("durum") == "hata":
            obj["durum"] = "hazir"
    return obj


@router.post("/projects/{slug}/oto/start")
async def start_oto(slug: str, body: OtoStartRequest) -> dict[str, Any]:
    validate_slug(slug)
    get_project_dir(slug)
    if body.durak not in (1, 2, 3):
        raise HTTPException(status_code=422, detail="durak 1, 2 veya 3 olmalidir.")
    if body.adim is not None and body.adim not in (4, 6, 8):
        raise HTTPException(status_code=422, detail="adim 4, 6 veya 8 olmalidir.")
    if body.boyut and not SIZE_RE.fullmatch(body.boyut.strip()):
        raise HTTPException(status_code=422, detail=f"Gecersiz boyut: {body.boyut!r}")

    doldurulan: list[str] = []
    if body.durak == 1 and not body.dry_run:       # bos brief anlatimdan doldurulur (tek tus hedefi); bolge ve H3 lisansina dokunulmaz
        doldurulan = await asyncio.to_thread(brief_autofill, slug)
        if doldurulan:
            await asyncio.to_thread(unload_model)
    argv = ["baslat", film_arg(slug), "--durak", str(body.durak), "--json"]
    if body.durak == 2:
        argv.extend(["--katman", body.katman])
        if body.adim is not None:
            argv.extend(["--adim", str(body.adim)])
    elif body.durak == 3:
        argv.extend(["--boyut", body.boyut.strip()])

    if body.dry_run:
        code, out, err = await runner.run_capture("oto", [*argv, "--dry-run"], timeout=30.0)
        if code != 0:
            raise HTTPException(status_code=422 if code == 2 else 500, detail=skill_error(out, err))
        return {"dry_run": True, "brief_doldurulan": doldurulan, **_parse_oto_json(out)}

    if body.durak in (2, 3):
        await asyncio.to_thread(unload_mlx_and_wait)
        telemetry = await collect_telemetry()
        check_ram_preflight(telemetry)

    async def _on_done(_code: int) -> None:
        await runner.run_capture("durum", [film_arg(slug)], timeout=15.0)

    job = await runner.start_job(
        "oto",
        argv,
        label=f"Otomatik Pilot (Durak {body.durak}): {slug}",
        slug=slug,
        is_gpu=True,
        on_finish=_on_done,
    )
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream", "brief_doldurulan": doldurulan}


@router.post("/projects/{slug}/oto/step")
async def step_oto(slug: str, body: OtoStepRequest) -> dict[str, Any]:
    validate_slug(slug)
    get_project_dir(slug)
    # "Siradaki: Brief ->" tek tikla calissin: bos brief anlatimdan doldurulur (metin modeli bosaltilmaz)
    doldurulan = await asyncio.to_thread(brief_autofill, slug)
    argv = ["adim", film_arg(slug), "--json"]
    if body.onayla:
        argv.append("--onayla")
    if body.not_.strip():
        argv.extend(["--not", body.not_.strip()])

    is_gpu = False
    try:
        d_code, d_out, _ = await runner.run_capture("oto", ["durum", film_arg(slug), "--json"], timeout=15.0)
        if d_code == 0 and d_out.strip():
            st = _parse_oto_json(d_out)
            nxt = str(st.get("sonraki_adim") or "").strip().lower()
            aktif_durak = int(st.get("aktif_durak") or 1)
            if nxt in _GPU_STEP_IDS or aktif_durak in (2, 3):
                is_gpu = True
    except (HTTPException, OSError, ValueError, TypeError) as exc:
        logger.debug("oto status probe failed, defaulting to is_gpu=True: %s", exc)
        is_gpu = True

    async def _on_done(_code: int) -> None:
        await runner.run_capture("durum", [film_arg(slug)], timeout=15.0)

    job = await runner.start_job(
        "oto",
        argv,
        label=f"Otomatik Pilot Adim: {slug}",
        slug=slug,
        is_gpu=is_gpu,
        on_finish=_on_done,
    )
    return {
        "ok": True,
        "job_id": job.job_id,
        "stream_url": f"/api/jobs/{job.job_id}/stream",
        "brief_doldurulan": doldurulan,
    }


@router.post("/projects/{slug}/oto/stop")
async def stop_oto(slug: str) -> dict[str, Any]:
    validate_slug(slug)
    get_project_dir(slug)
    code, out, err = await runner.run_capture("oto", ["durdur", film_arg(slug), "--json"], timeout=15.0)
    if code != 0:
        raise HTTPException(status_code=422 if code == 2 else 500, detail=skill_error(out, err))
    return _parse_oto_json(out)
