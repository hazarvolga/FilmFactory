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


# Plan olcegi ve kamera acisi secenekleri (GUI secim kutulari). `en` shotlist'e yazilan istem degeridir.
OLCEKLER = (
    {"en": "Extreme wide shot", "tr": "Çok geniş plan", "ne_zaman": "Mekânı ve ölçeği kurmak, kişiyi çevresinde küçük göstermek için."},
    {"en": "Wide shot", "tr": "Geniş plan", "ne_zaman": "Sahnenin açılışı: kim nerede, mekân nasıl, bir bakışta."},
    {"en": "Full shot", "tr": "Boy planı", "ne_zaman": "Kişi baştan ayağa görünsün; yürüyüş, duruş, beden dili."},
    {"en": "Medium wide shot", "tr": "Orta-geniş plan", "ne_zaman": "Dizden yukarı; hem hareket hem yüz okunsun istendiğinde."},
    {"en": "Medium shot", "tr": "Orta plan", "ne_zaman": "Belden yukarı; diyalog ve el hareketleri için temel plan."},
    {"en": "Medium close-up", "tr": "Orta-yakın plan", "ne_zaman": "Göğüsten yukarı; duygu öne çıksın ama ortam kaybolmasın."},
    {"en": "Close-up", "tr": "Yakın plan", "ne_zaman": "Yüz kadrajı doldurur; tepki, karar ve duygu anı."},
    {"en": "Extreme close-up", "tr": "Çok yakın plan", "ne_zaman": "Göz, dudak, el gibi tek ayrıntı; gerilimi yükseltir."},
    {"en": "Insert detail shot", "tr": "Detay planı", "ne_zaman": "Nesneye kesme: ekran, anahtar, ürün; hikâyeye bilgi taşır."},
)
ACILAR = (
    {"en": "Eye level", "tr": "Göz hizası", "ne_zaman": "Tarafsız bakış; seyirci kişiyle eşit konumda."},
    {"en": "High angle", "tr": "Üstten", "ne_zaman": "Kişiyi küçük, yalnız ya da savunmasız göstermek için."},
    {"en": "Low angle", "tr": "Alttan", "ne_zaman": "Kişiyi ya da yapıyı güçlü, baskın, büyük göstermek için."},
    {"en": "Bird's-eye view", "tr": "Kuşbakışı", "ne_zaman": "Tam tepeden; düzeni, deseni ya da yerleşimi göstermek için."},
    {"en": "Worm's-eye view", "tr": "Solucan bakışı", "ne_zaman": "Yerden yukarı; yükseklik ve ezici ölçek hissi için."},
    {"en": "Dutch angle", "tr": "Yatık kadraj", "ne_zaman": "Dengesizlik, tedirginlik, bozulan düzen anları için; az kullan."},
    {"en": "Over-the-shoulder", "tr": "Omuz üstü", "ne_zaman": "Diyalogda karşıdakini dinleyenin omzunun üstünden göstermek için."},
    {"en": "Point of view", "tr": "Öznel (POV)", "ne_zaman": "Seyirci kişinin gözünden görsün; keşif ve gerilim için."},
    {"en": "Three-quarter side view", "tr": "Üç çeyrek yan", "ne_zaman": "Yüz ve derinlik birlikte okunsun; portre için doğal açı."},
    {"en": "Rear three-quarter view", "tr": "Arkadan üç çeyrek", "ne_zaman": "Kişinin baktığı şeyi onunla birlikte görmek için."},
    {"en": "Profile view", "tr": "Profil", "ne_zaman": "Tam yandan; yüz hattı, yürüyüş ya da iki kişinin karşılaşması için."},
)
OZET_ALANLARI = ("id", "ad_tr", "ad_en", "kategori", "ne_zaman", "h3_uyum")


def katalog_ozeti() -> dict:
    """GUI secim kutulari icin olcek, aci ve hareketlerin kisa listesi (kopya)."""
    return {
        "olcekler": [dict(o) for o in OLCEKLER],
        "acilar": [dict(a) for a in ACILAR],
        "hareketler": [{a: h.get(a, "") for a in OZET_ALANLARI} for h in _katalog()["hareketler"]],
        "kategoriler": kategoriler(),
    }
