"""Brief'teki H3 plan siniri (Faz 1.5b): "2 H3", "iki H3 planı", "H3 ile 2 plan" -> en fazla o kadar plan engine=h3.

Kalan H3 planlari kod motoruna verilir. Yonetmenin sectigi motor (`engine_kaynak: yonetmen`) degismez ve sinira
sayilir. H3'te kalacak planlar: once karakterli planlar, sonra sira. Girdi degistirilmez.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import _ortak

YEDEK_MOTOR = "kod"
_SAYILAR = {"bir": 1, "iki": 2, "uc": 3, "dort": 4, "bes": 5, "alti": 6, "yedi": 7, "sekiz": 8, "dokuz": 9, "on": 10}
_SAYI = r"(\d{1,2}|" + "|".join(_SAYILAR) + r")"
_DESENLER = (
    re.compile(rf"\b{_SAYI}\s+(?:adet\s+)?h3\b"),                       # "2 H3", "iki H3 planı", "3 adet H3"
    re.compile(rf"\bh3\s+(?:ile|icin)\s+{_SAYI}\s+(?:adet\s+)?plan"),  # "H3 ile 2 plan"
)


def _sade(metin: str) -> str:
    return str(metin or "").translate(_ortak._TR_ASCII).lower()


def _sayi(deger: str) -> int | None:
    n = int(deger) if deger.isdigit() else _SAYILAR.get(deger)
    return n if n and n > 0 else None


def h3_siniri(metin: str) -> int | None:
    """Metindeki H3 plan siniri; yoksa None."""
    sade = _sade(metin)
    for desen in _DESENLER:
        m = desen.search(sade)
        if m:
            return _sayi(m.group(1))
    return None


def brief_h3_siniri(film) -> int | None:
    p = Path(film) / "00_brief" / "brief.md"
    return h3_siniri(p.read_text(encoding="utf-8")) if p.exists() else None


def _h3_mu(shot: dict[str, Any]) -> bool:
    return str(shot.get("engine") or _ortak.varsayilan_motor()).lower() == "h3"


def motor_dagit(shots: list[dict[str, Any]], sinir: int | None) -> tuple[list[dict[str, Any]], list[str]]:
    """(yeni planlar, kod motoruna gecen plan kimlikleri). Sinir yoksa ya da asilmiyorsa degisiklik yok."""
    h3 = [s for s in shots if isinstance(s, dict) and _h3_mu(s)]
    if not sinir or len(h3) <= sinir:
        return [dict(s) for s in shots], []
    yonetmen = [s for s in h3 if s.get("engine_kaynak") == "yonetmen"]
    serbest = [s for s in h3 if s.get("engine_kaynak") != "yonetmen"]
    sirali = sorted(serbest, key=lambda s: (not s.get("characters"), shots.index(s)))
    kalan = max(0, sinir - len(yonetmen))
    tasinan = {id(s) for s in sirali[kalan:]}
    yeni = [{**s, "engine": YEDEK_MOTOR, "engine_kaynak": "pilot"} if id(s) in tasinan else dict(s) for s in shots]
    return yeni, [s.get("id") for s in shots if id(s) in tasinan]


def uygula(film) -> list[str]:
    """Brief siniri varsa shotlist'e uygular; Turkce uyari satirlari doner (degisiklik yoksa bos liste)."""
    sinir = brief_h3_siniri(film)
    if not sinir:
        return []
    yol = Path(film) / "03_previz" / "shotlist.json"
    degisen: list[str] = []

    def guncelle(sl):
        nonlocal degisen
        yeni, degisen = motor_dagit(list(sl.get("shots") or []), sinir)
        return {**sl, "shots": yeni} if degisen else sl

    _ortak.json_guncelle(yol, guncelle, varsayilan={"shots": []})
    if not degisen:
        return []
    return [f"Brief en fazla {sinir} H3 planı istiyor; {', '.join(degisen)} kod motoruna verildi "
            "(yönetmen Motor seçimi ekranında değiştirebilir)."]
