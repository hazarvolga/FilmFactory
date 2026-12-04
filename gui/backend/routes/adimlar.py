"""Omurga: filmin tek adim kaydina gore durust durumu (gecti / kaldi / onay_bekliyor / tanimsiz ...).

GET uclari salt okunur. Yazan iki uc yonetmenin kendi tiklamasidir: Karar A (kendi sozuyle; pilot yazmaz) ve
kayitsiz bir oneriyi "yok say" (K25/K27). Ikisi de sinema.py tek hattindan gecer.
"""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import models_scan  # noqa: F401  (puts the skill scripts on sys.path)
from ..approvals import approve, skill_error
from ..guards import film_arg, get_project_dir, validate_slug
from ..runner import runner

import _adim_durumu  # skill module, on sys.path via models_scan  # isort: skip
import _senaryo  # skill module, on sys.path via models_scan  # isort: skip

router = APIRouter(tags=["adimlar"])

# Arayuzden yazilabilen kararlar. K1/K2 mevcut onay uclarindan (storyboard, picture_lock) verilir.
YAZILABILIR_KARARLAR = frozenset({"karar_a"})
ONERI_TURLERI = frozenset(_senaryo.TUR_KIMLIK_GRUBU)


class KararRequest(BaseModel):
    note: str = ""


class KipRequest(BaseModel):
    kip: str = ""


class YokSayRequest(BaseModel):
    ad: str = ""
    tur: str | None = None


@router.get("/projects/{slug}/adimlar")
async def get_adimlar(slug: str) -> dict[str, Any]:
    validate_slug(slug)
    film = get_project_dir(slug)
    return await asyncio.to_thread(_hesapla, film)


@router.post("/projects/{slug}/kararlar/{karar}")
async def post_karar(slug: str, karar: str, body: KararRequest) -> dict[str, Any]:
    """Yonetmenin karari, kendi sozuyle (bos soz: ekran notu). Kaydi `onay ver --kapi <karar>` yazar."""
    validate_slug(slug)
    get_project_dir(slug)
    if karar not in YAZILABILIR_KARARLAR:
        raise HTTPException(status_code=404, detail=f"Bu karar arayüzden verilemez: {karar}")
    await approve(slug, karar, body.note)
    return await asyncio.to_thread(_hesapla, get_project_dir(slug))


@router.post("/projects/{slug}/kip")
async def post_kip(slug: str, body: KipRequest) -> dict[str, Any]:
    """Karar kipi: otomatik (kararlar uyari) | yonetmen (kararlar durak). `onay kip` tek hattan yazar."""
    validate_slug(slug)
    film = get_project_dir(slug)
    if body.kip not in _adim_durumu.KARAR_KIPLERI:
        raise HTTPException(status_code=422, detail=f"Bilinmeyen kip: {body.kip}")
    code, out, err = await runner.run_capture("onay", ["kip", film_arg(slug), "--kip", body.kip], timeout=30.0)
    if code != 0:
        raise HTTPException(status_code=409, detail=skill_error(out, err))
    return await asyncio.to_thread(_hesapla, film)


def _hesapla(film) -> dict[str, Any]:
    try:
        return _adim_durumu.hesapla(film)
    except SystemExit as exc:  # skill helpers exit on a corrupt JSON file; hesapla normally guards itself
        raise HTTPException(status_code=409, detail="Adım durumu okunamadı (bozuk dosya).") from exc


def _kayitsiz(film) -> list[dict[str, Any]]:
    try:
        return _senaryo.baglanti(film).get("eksik_kayit") or []
    except SystemExit as exc:  # bozuk continuity/senaryo JSON: sunucu dusmez, yonetmene soylenir
        raise HTTPException(status_code=409,
                            detail="Kayıtsız öneriler okunamadı: continuity.json ya da senaryo.json bozuk.") from exc


@router.get("/projects/{slug}/kayitsiz-oneriler")
async def get_kayitsiz_oneriler(slug: str) -> dict[str, Any]:
    """Senaryoda continuity'de kayitli olmayan ve yok sayilmamis oneriler. Salt okunur."""
    validate_slug(slug)
    film = get_project_dir(slug)
    return {"oneriler": await asyncio.to_thread(_kayitsiz, film)}


@router.post("/projects/{slug}/kayitsiz-oneriler/yok-say")
async def post_yok_say(slug: str, body: YokSayRequest) -> dict[str, Any]:
    validate_slug(slug)
    film = get_project_dir(slug)
    ad = body.ad.strip()
    if not ad:
        raise HTTPException(status_code=422, detail="Yok sayılacak önerinin adı boş olamaz.")
    if body.tur is not None and body.tur not in ONERI_TURLERI:
        raise HTTPException(status_code=422, detail=f"Bilinmeyen öneri türü: {body.tur}")
    args = ["oneri-yoksay", film_arg(slug), *(["--tur", body.tur] if body.tur else []), "--", ad]  # "--": "-" ile baslayan ad
    code, out, err = await runner.run_capture("hikaye", args, timeout=30.0)
    if code != 0:
        raise HTTPException(status_code=409, detail=skill_error(out, err))
    return {"oneriler": await asyncio.to_thread(_kayitsiz, film)}
