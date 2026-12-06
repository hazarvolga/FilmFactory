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
    film_has_h3_shots,
    get_project_dir,
    gpu_coordinator,
    unload_mlx_and_wait,
    validate_slug,
)
from ..runner import runner
from ..telemetry import collect_telemetry

import _akis  # skill module (on sys.path via brief_draft)  # isort: skip
import _ortak  # skill module (on sys.path via brief_draft)  # isort: skip
import oto as _oto_skill  # skill module (on sys.path via brief_draft)  # isort: skip

logger = logging.getLogger(__name__)

router = APIRouter(tags=["oto"])
SIZE_RE = re.compile(r"^\d{3,4}x\d{3,4}$")


class OtoStartRequest(BaseModel):
    durak: int = 1
    dry_run: bool = False
    katman: Literal["taslak", "orta", "kilit"] = "taslak"
    adim: int | None = None
    boyut: str = "1920x1080"
    blender_onay: bool = False       # Durak 2: engine=blender planlarinin agir cekimi icin sure tahminli onay (GUI penceresi)
    guvenli_mod: bool = False        # Durak 2: H3 cekimi icin --guvenli-mod


class OtoStepRequest(BaseModel):
    # KORUMA: varsayilan onay YOK. `onayla` tek basina sinopsis/senaryoyu onaylamaz (yonetmen sozu `not_` ya da acik `otomatik_onay` gerekir).
    onayla: bool = False
    not_: str = ""
    otomatik_onay: bool = False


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
    film_dir = get_project_dir(slug)
    oto_temiz, temizlendi = _oto_skill._bayat_blender_bayragini_temizle(film_dir)
    code, out, err = await runner.run_capture("oto", ["durum", film_arg(slug), "--json"], timeout=30.0)
    if code != 0:
        raise HTTPException(status_code=422 if code == 2 else 500, detail=skill_error(out, err))
    obj = _parse_oto_json(out)
    if temizlendi:
        obj["uyarilar"] = [u for u in (obj.get("uyarilar") or []) if not str(u).startswith("Blender cekimi onay bekliyor")]
        if obj.get("durum") == "duraklatildi" and oto_temiz.get("durum") == "hazir":
            obj["durum"] = "hazir"
    hata = str(obj.get("son_hata") or "")
    if hata.startswith("brief") and "zorunlu alanlari eksik" in hata and \
            _ortak.brief_dolu_satir(get_project_dir(slug) / "00_brief" / "brief.md") >= _ortak.BRIEF_MIN_ALAN:
        obj["son_hata"] = None      # brief sonradan dolduruldu: eski hata basligi kalmasin
        if obj.get("durum") == "hata":
            obj["durum"] = "hazir"
    # Rehber ile pilot tek sirayi izler: rehberin "simdi" adimi yonetmen karari bekliyorsa pilot onun yerine ilerlemez.
    akis = await asyncio.to_thread(_akis.hesapla, get_project_dir(slug))
    simdi = next((a for a in akis.get("adimlar", []) if a.get("id") == akis.get("simdi")), None)
    if simdi and simdi.get("onay"):
        obj["rehber_karar"] = {"adim": simdi["id"], "ad": simdi["ad"], "ozet": simdi.get("ozet", ""),
                               "onay_eylem": simdi.get("onay_eylem", ""), "hedef": simdi.get("hedef", {})}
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
        async with gpu_coordinator.lease("Brief doldurma", kind="mlx", wait_timeout_s=20.0):
            try:
                doldurulan = await asyncio.to_thread(brief_autofill, slug)
            finally:
                if doldurulan:
                    await asyncio.to_thread(unload_model)
    argv = ["baslat", film_arg(slug), "--durak", str(body.durak), "--json"]
    if body.durak == 2:
        argv.extend(["--katman", body.katman])
        if body.adim is not None:
            argv.extend(["--adim", str(body.adim)])
        if body.blender_onay and not body.dry_run:
            argv.append("--blender-onay")
        if body.guvenli_mod:
            argv.append("--guvenli-mod")
    elif body.durak == 3:
        argv.extend(["--boyut", body.boyut.strip()])

    if body.dry_run:
        code, out, err = await runner.run_capture("oto", [*argv, "--dry-run"], timeout=30.0)
        if code != 0:
            raise HTTPException(status_code=422 if code == 2 else 500, detail=skill_error(out, err))
        return {"dry_run": True, "brief_doldurulan": doldurulan, **_parse_oto_json(out)}

    async def _pre_start() -> None:
        await asyncio.to_thread(unload_mlx_and_wait)
        telemetry = await collect_telemetry()
        # H3 esigi (24 GB) yalniz Durak 2 ve filmde H3 plani varsa; muzik/kod/Durak 3 icin hafif kural
        uses_h3 = body.durak == 2 and film_has_h3_shots(get_project_dir(slug))
        check_ram_preflight(telemetry, h3=uses_h3)

    async def _on_done(_code: int) -> None:
        await runner.run_capture("durum", [film_arg(slug)], timeout=15.0)

    job = await runner.start_job(
        "oto",
        argv,
        label=f"Otomatik Pilot (Durak {body.durak}): {slug}",
        slug=slug,
        is_gpu=True,
        on_finish=_on_done,
        pre_start=_pre_start if body.durak in (2, 3) else None,
        wait_timeout_s=35.0,
    )
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream", "brief_doldurulan": doldurulan}


@router.post("/projects/{slug}/oto/step")
async def step_oto(slug: str, body: OtoStepRequest) -> dict[str, Any]:
    validate_slug(slug)
    get_project_dir(slug)
    # "Siradaki: Brief ->" tek tikla calissin: bos brief anlatimdan doldurulur (metin modeli bosaltilmaz)
    async with gpu_coordinator.lease("Brief doldurma", kind="mlx", wait_timeout_s=20.0):
        doldurulan = await asyncio.to_thread(brief_autofill, slug)
    argv = ["adim", film_arg(slug), "--json"]
    if body.onayla:
        argv.append("--onayla")
    if body.onayla and body.otomatik_onay:
        argv.append("--otomatik-onay")
    if body.not_.strip():
        argv.extend(["--not", body.not_.strip()])

    async def _on_done(_code: int) -> None:
        await runner.run_capture("durum", [film_arg(slug)], timeout=15.0)

    job = await runner.start_job(
        "oto",
        argv,
        label=f"Otomatik Pilot Adim: {slug}",
        slug=slug,
        is_gpu=True,
        on_finish=_on_done,
        wait_timeout_s=35.0,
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
