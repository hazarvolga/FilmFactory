#!/usr/bin/env python3
"""sinema-studyo kamera hareketi katalogu (2.8.0): 92 hareket, 8 kategori, salt okunur.

Icerik references/kamera-hareketleri.json'dadir. Her hareket: Turkce ad, kisa Ingilizce istem, ne zaman
kullanilir, modelin bozdugu yer ve duzeltmesi, H3 uyumu. Fonksiyonlar kopya doner; katalog degismez.
`kok_gruplari` ve `bilesik` cift kamera hareketi uyarisinin (_gramer) saydigi koklerdir.
"""
import copy
import functools
import unicodedata
from pathlib import Path

import _ortak

KATALOG_YOLU = Path(__file__).resolve().parent.parent / "references" / "kamera-hareketleri.json"
ARANAN_ALANLAR = ("id", "ad_tr", "ad_en", "kok", "istem", "ne_zaman")


@functools.lru_cache(maxsize=1)
def _katalog() -> dict:
    return _ortak.json_oku(KATALOG_YOLU)


def _sade(metin: str) -> str:
    """Kucuk harf ve aksansiz: 'Yörünge' ile 'yorunge' ayni aranir."""
    metin = str(metin or "").replace("ı", "i").replace("İ", "i").casefold()
    return "".join(c for c in unicodedata.normalize("NFKD", metin) if not unicodedata.combining(c))


def hareketler() -> list:
    return copy.deepcopy(_katalog()["hareketler"])


def kategoriler() -> dict:
    """{kategori kimligi: Turkce baslik}, katalog sirasiyla."""
    return dict(_katalog()["kategoriler"])


def kok_gruplari() -> tuple:
    return tuple(tuple(g) for g in _katalog()["kok_gruplari"])


def bilesik() -> tuple:
    """Adinda iki kok gecen ama tek hareket sayilan terimler (dolly zoom)."""
    return tuple(_katalog()["bilesik"])


def bul(kimlik: str):
    """Kimligi verilen hareket (kopya); yoksa None."""
    return next((h for h in hareketler() if h["id"] == kimlik), None)


def ara(metin: str, kategori: str = "") -> list:
    """Sorgunun her sozcugu ad, kok, istem ya da kullanim alaninda gecen hareketler. Bos sorgu hepsini doner."""
    sozcukler = _sade(metin).split()
    sonuc = []
    for h in hareketler():
        if kategori and h["kategori"] != kategori:
            continue
        yigin = _sade(" ".join(str(h.get(a, "")) for a in ARANAN_ALANLAR))
        if all(s in yigin for s in sozcukler):
            sonuc.append(h)
    return sonuc
