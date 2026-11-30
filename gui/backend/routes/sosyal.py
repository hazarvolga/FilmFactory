"""Sosyal Merkez (F8 Faz 1): yalniz TASLAK. Yayin, zamanlama ve onay Sosyal Merkez'de, yonetmende kalir.
Dis sisteme yazan her gercek cagri acik `onay: true` ister (arayuz bunu yalniz yonetmenin tiklamasindan sonra yollar)."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import models_scan  # noqa: F401  (puts the skill scripts on sys.path)
from ..guards import get_project_dir, validate_slug

import _sosyal_merkez as sm  # skill module, on sys.path via models_scan  # isort: skip

router = APIRouter(tags=["sosyal"])
HATA_DURUM = {"kurulu_degil": 503, "zaman_asimi": 504, "protokol": 502, "arac_hatasi": 502, "izinsiz": 403, "gecersiz": 422}


class DraftRequest(BaseModel):
    hesap_id: int
    kind: str
    govde: str
    planli_zaman: str | None = None
    dry_run: bool = True
    onay: bool = False


def _hata(exc: sm.SosyalMerkezHata) -> HTTPException:
    return HTTPException(status_code=HATA_DURUM.get(exc.kod, 502), detail=str(exc))


def _goreli(film: Path, p: Path | None) -> str | None:
    return str(p.relative_to(film)) if p else None


@router.get("/sosyal/durum")
async def sosyal_durum() -> dict[str, Any]:
    return await asyncio.to_thread(sm.durum)


@router.get("/sosyal/hesaplar")
async def sosyal_hesaplar() -> dict[str, Any]:
    try:
        return {"hesaplar": await asyncio.to_thread(sm.hesaplar)}
    except sm.SosyalMerkezHata as exc:
        raise _hata(exc) from exc


@router.get("/projects/{slug}/sosyal/hazirlik")
async def sosyal_hazirlik(slug: str) -> dict[str, Any]:
    film = get_project_dir(validate_slug(slug))
    master = sm.master_bul(film)
    kind = sm.onerilen_kind(film)
    return {"on_kosullar": sm.on_kosullar(film, kind, _goreli(film, sm.medya_sec(film, kind)) or None),
            "govde": sm.varsayilan_govde(film), "master": _goreli(film, master), "onerilen_kind": kind}


@router.post("/projects/{slug}/sosyal/taslak")
async def sosyal_taslak(slug: str, body: DraftRequest) -> dict[str, Any]:
    film = get_project_dir(validate_slug(slug))
    if not body.dry_run and body.onay is not True:
        raise HTTPException(status_code=400, detail="Gercek taslak icin yonetmenin acik onayi (onay: true) gerekir.")
    medya = sm.medya_sec(film, body.kind)
    rel = _goreli(film, medya)
    engel = sm.on_kosullar(film, body.kind, rel)
    if engel:
        raise HTTPException(status_code=412, detail={"mesaj": "On kosullar saglanmadi.", "on_kosullar": engel})
    try:
        sonuc = await asyncio.to_thread(sm.taslak, film, body.hesap_id, body.kind, body.govde, rel, body.planli_zaman,
                                        body.dry_run, body.onay)
    except sm.SosyalMerkezHata as exc:
        raise _hata(exc) from exc
    return {"ok": True, "dry_run": body.dry_run, ("plan" if body.dry_run else "taslak"): sonuc}
