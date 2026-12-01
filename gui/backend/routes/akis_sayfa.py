"""Akis tek sayfa: 4 gorunur durum (yapildi, bekleniyor, eskimis, sirada) ve yumusak sira kilidi.
GET salt okunurdur; yalniz PUT akis-kilit ve POST akis-kilit/temizle 00_brief/akis_kilit.json yazar."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, StrictBool

from .. import models_scan  # noqa: F401  (puts the skill scripts on sys.path)
from ..guards import get_project_dir, validate_slug

import _akis_sayfa  # skill module, on sys.path via models_scan  # isort: skip

router = APIRouter(tags=["akis"])


class KilitRequest(BaseModel):
    adim: str | None = None
    acik: StrictBool
    neden: str = Field(max_length=500)


@router.get("/projects/{slug}/akis-sayfa")
async def get_akis_sayfa(slug: str) -> dict[str, Any]:
    validate_slug(slug)
    film = get_project_dir(slug)
    return await asyncio.to_thread(_akis_sayfa.hesapla_sayfa, film)


@router.put("/projects/{slug}/akis-kilit")
async def put_akis_kilit(slug: str, body: KilitRequest) -> dict[str, Any]:
    """Sira kilidini acar/kapatir (adim null = tum adimlar). Gerekce zorunlu; sert kapi acilamaz."""
    validate_slug(slug)
    film = get_project_dir(slug)
    try:
        await asyncio.to_thread(_akis_sayfa.kilit_yaz, film, body.adim, body.acik, body.neden)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await asyncio.to_thread(_akis_sayfa.hesapla_sayfa, film)


@router.post("/projects/{slug}/akis-kilit/temizle")
async def post_akis_kilit_temizle(slug: str) -> dict[str, Any]:
    """Yapilmis adimlarin acik kilidini siler (idempotent; kilit dosyasi yoksa olusturmaz)."""
    validate_slug(slug)
    film = get_project_dir(slug)
    await asyncio.to_thread(_akis_sayfa.kilit_temizle, film)
    return await asyncio.to_thread(_akis_sayfa.hesapla_sayfa, film)
