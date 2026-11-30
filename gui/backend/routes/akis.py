"""Yonlendirici akis: filmin 8 adimlik durumu (yapildi / simdi / kilitli). Salt okunur; durum gercek dosyalardan hesaplanir."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import models_scan  # noqa: F401  (puts the skill scripts on sys.path)
from ..guards import get_project_dir, validate_slug

import _akis  # skill module, on sys.path via models_scan  # isort: skip

router = APIRouter(tags=["akis"])


@router.get("/projects/{slug}/akis")
async def get_akis(slug: str) -> dict[str, Any]:
    validate_slug(slug)
    film = get_project_dir(slug)
    return await asyncio.to_thread(_akis.hesapla, film)


class OnayRequest(BaseModel):
    adim: str
    not_: str = ""


@router.post("/projects/{slug}/akis/onay")
async def post_akis_onay(slug: str, body: OnayRequest) -> dict[str, Any]:
    """Yonetmenin acik onayi (yalniz `onay: true` adimlar). Onay anindaki kural ozetini saklar; kilitler ya da ton degisirse bayatlar."""
    validate_slug(slug)
    film = get_project_dir(slug)
    try:
        kayit = await asyncio.to_thread(_akis.onay_ver, film, body.adim, body.not_)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"onay": {body.adim: kayit}, "akis": await asyncio.to_thread(_akis.hesapla, film)}


@router.delete("/projects/{slug}/akis/onay/{adim}")
async def delete_akis_onay(slug: str, adim: str) -> dict[str, Any]:
    """Onayi geri alir (adim yeniden "simdi" olur)."""
    validate_slug(slug)
    film = get_project_dir(slug)
    await asyncio.to_thread(_akis.onay_geri_al, film, adim)
    return await asyncio.to_thread(_akis.hesapla, film)
