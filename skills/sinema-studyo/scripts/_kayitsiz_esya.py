"""Kayit disi esya yasagi (Faz 1.5f): brief ve sureklilikte olmayan esyalar (cadir, tente, tabela, pano, eldeki esya)
keyframe'e ve H3 cekimine sizmasin.

Yasak keyframe istemine (FLUX, olumlu cumle olarak) ve H3 Avoid listesine eklenir. continuity.json'da kayitli nesne ya da
mekan (kimlik ya da tarif) bir esyayi aniyorsa o esya yasaktan cikar.
"""
from __future__ import annotations

import re
from typing import Any

import _ortak

EL_YASAGI = "no props in hands unless listed"
# (Avoid maddesi, kayitta aranan kokler)
ESYA_YASAKLARI = (
    ("no tents", ("tent",)),
    ("no canopies", ("canopy", "canopies", "awning")),
    ("no signs", ("sign", "signboard", "signage")),
    ("no boards", ("board", "billboard", "placard")),
)
_KAYIT_GRUPLARI = ("objects", "locations")


def _kayit_metni(cont: dict[str, Any] | None) -> str:
    parca: list[str] = []
    for grup in _KAYIT_GRUPLARI:
        for kid, kayit in ((cont or {}).get(grup) or {}).items():
            parca.append(str(kid).replace("_", " "))
            parca.append(_ortak.sureklilik_tarifi(kayit) if isinstance(kayit, dict) else str(kayit or ""))
    return " ".join(parca).lower()


def _kayitli_mi(metin: str, kokler: tuple[str, ...]) -> bool:
    return any(re.search(rf"\b{re.escape(k)}s?\b", metin) for k in kokler)


def yasak_maddeleri(cont: dict[str, Any] | None) -> list[str]:
    """H3 Avoid maddeleri: eldeki esya yasagi + kayitli olmayan esya turleri."""
    metin = _kayit_metni(cont)
    return [EL_YASAGI, *(madde for madde, kokler in ESYA_YASAKLARI if not _kayitli_mi(metin, kokler))]


def kimlik_yasaklari(kimlikler: dict[str, Any] | None) -> list[str]:
    """Zengin prompt girdisindeki plan kimliklerinden (mekan + nesneler, {id, tarif}) Avoid maddeleri.

    Girdiye yeni alan eklenmez: girdi imzasi degisirse var olan zengin kayitlarin hepsi bayat olurdu."""
    k = kimlikler or {}
    kayitlar = [x for x in [k.get("location"), *(k.get("objects") or [])] if isinstance(x, dict)]
    cont = {"objects": {str(x.get("id") or ""): {"description": str(x.get("tarif") or "")} for x in kayitlar}}
    el, *esyalar = yasak_maddeleri(cont)
    # Avoid madde butcesi dar (kurtarma yolunda en fazla AVOID_EN_FAZLA_MADDE): esyalar tek maddede birlesir
    adlar = [m.removeprefix("no ") for m in esyalar]
    return [el, *([f"no {' or '.join(adlar)}"] if adlar else [])]


def yasak_cumlesi(cont: dict[str, Any] | None) -> str:
    """Keyframe istemi icin tek cumle (sonda nokta yok)."""
    el, *esyalar = yasak_maddeleri(cont)
    return el[0].upper() + el[1:] + (f"; {', '.join(esyalar)}" if esyalar else "")
