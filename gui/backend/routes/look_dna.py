"""Look DNA (01_bible/look_dna.json): read, validate+save, suggest from brief/rules, and director lock. Wraps skill `_look_dna`."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import models_scan  # noqa: F401  (puts the skill scripts on sys.path)
from ..brief_draft import unload_model
from ..guards import get_project_dir, gpu_coordinator

import _look_dna  # skill module, on sys.path via models_scan  # isort: skip
import _look_oneri  # skill module, on sys.path via models_scan  # isort: skip

router = APIRouter(tags=["look-dna"])

def suggest_look_dna(
    film: Path,
    gonder: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Brief, anlatim ve continuity kurallarindan Look DNA taslagi onerir; diske HICBIR SEY yazmaz.
    Oneri mantigi skill'de (`_look_oneri`): pilot ayni fonksiyonu `sinema.py dna oner --yaz` ile kullanir."""
    try:
        dna = _look_oneri.oner(film, gonder=gonder)
    except _look_oneri.LookOneriHatasi as exc:
        durum = {"kaynak_yok": 422, "model_yok": 503, "kilitli": 409}.get(exc.kod, 502)
        raise HTTPException(status_code=durum, detail=str(exc)) from exc
    return {"dna": dna, "uyarilar": _look_dna.dogrula(dna)}


class LookDnaSaveRequest(BaseModel):
    dna: dict[str, Any]


class LookDnaLockRequest(BaseModel):
    not_: str = ""


class LookDnaUnlockRequest(BaseModel):
    neden: str


def _state(film, dna: dict[str, Any]) -> dict[str, Any]:
    return {
        "dna": dna,
        "var": bool(dna),
        "kilitli": bool(dna.get("kilitli")) if isinstance(dna, dict) else False,
        "uyarilar": _look_dna.dogrula(dna),
        "sablon": _look_dna.sablon(),
    }


def _load(film) -> dict[str, Any]:
    try:
        return _look_dna.yukle(film)
    except SystemExit as exc:  # skill helpers exit on a corrupt JSON file
        raise HTTPException(status_code=422, detail="look_dna.json okunamadi (bozuk JSON).") from exc


@router.get("/projects/{slug}/look-dna")
async def get_look_dna(slug: str) -> dict[str, Any]:
    film = get_project_dir(slug)
    return _state(film, _load(film))


@router.put("/projects/{slug}/look-dna")
async def save_look_dna(slug: str, req: LookDnaSaveRequest) -> dict[str, Any]:
    film = get_project_dir(slug)
    current = _load(film)
    if current.get("kilitli"):
        raise HTTPException(status_code=409, detail="Look DNA kilitli; once yonetmen kilidi acilmali.")
    try:
        _look_dna.kaydet(film, req.dna)
    except SystemExit as exc:
        raise HTTPException(status_code=422, detail="look_dna.json yazilamadi.") from exc
    return _state(film, _load(film))


@router.post("/projects/{slug}/look-dna/suggest")
async def suggest_look_dna_route(slug: str) -> dict[str, Any]:
    """Brief, anlatim ve continuity kurallarindan Look DNA taslagi onerir; kaydetmez."""
    film = get_project_dir(slug)
    current = _load(film)
    if current.get("kilitli"):
        raise HTTPException(status_code=409, detail="Look DNA kilitli; once yonetmen kilidi acilmali.")
    # Paket1 G6: yerel dil modeli GPU/MLX kilidiyle calisir (H3 surerken 409 mesgul); bitince model bosaltilir
    async with gpu_coordinator.lease(f"Look DNA onerisi: {slug}", kind="mlx", wait_timeout_s=15.0):
        try:
            return await asyncio.to_thread(suggest_look_dna, film)
        finally:
            await asyncio.to_thread(unload_model)


@router.post("/projects/{slug}/look-dna/lock")
async def lock_look_dna(slug: str, req: LookDnaLockRequest) -> dict[str, Any]:
    film = get_project_dir(slug)
    try:
        dna = _look_dna.kilitle(film, req.not_)
    except SystemExit as exc:
        raise HTTPException(status_code=422, detail="Look DNA kilitlenemedi.") from exc
    return _state(film, dna)


@router.post("/projects/{slug}/look-dna/unlock")
async def unlock_look_dna(slug: str, req: LookDnaUnlockRequest) -> dict[str, Any]:
    """Yonetmen kilidini gerekceyle acar (gerekce zorunlu; kilit gecmisi look_dna.json'da tutulur)."""
    film = get_project_dir(slug)
    try:
        dna = _look_dna.kilit_ac(film, req.neden)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except SystemExit as exc:
        raise HTTPException(status_code=422, detail="Look DNA kilidi acilamadi.") from exc
    return _state(film, dna)
