#!/usr/bin/env python3
"""sinema-studyo niyet karti modeli (2.6.0): bir planin ne anlattigini tek kartta tutar.

Kart <film>/03_previz/shotlist.json icinde ilgili planin `niyet` alanidir. Saf model katmani:
sema denetimi, okuma/yazma, ozet ve duzeltme. `soz` (yonetmenin sozu) harfi harfine saklanir,
hicbir kod yolu onu degistirmez. `*_sorunu` fonksiyonu sorun yoksa '' doner.
"""
import copy
import hashlib
import json
from pathlib import Path

import _ortak

PLAN_TURLERI = ("duragan", "takip", "yaklasma", "acilis", "darbe", "zirve", "kalabalik")
KART_ALANLARI = ("plan_turu", "asil_an", "baslangic", "bitis", "ses_olayi", "kesilemez")
KAYNAKLAR = ("yonetmen", "model", "tarif")
METIN_ALANLARI = ("asil_an", "baslangic", "bitis", "ses_olayi")


def shotlist_yolu(film):
    return Path(film) / "03_previz" / "shotlist.json"


def kart_sorunu(kart):
    """Kartin sema denetimi. Sorun yoksa '', varsa sorunlu alani adiyla anan Turkce gerekce."""
    if not isinstance(kart, dict):
        return "kart bir sozluk degil"
    soz = kart.get("soz")
    if not isinstance(soz, str) or not soz.strip():
        return "soz alani bos: yonetmenin sozu zorunlu"
    if kart.get("plan_turu") not in PLAN_TURLERI:
        return f"plan_turu gecersiz ({kart.get('plan_turu')!r}); beklenen: {', '.join(PLAN_TURLERI)}"
    for alan in METIN_ALANLARI:
        if not isinstance(kart.get(alan, ""), str):
            return f"{alan} metin olmali"
    if not isinstance(kart.get("kesilemez"), bool):
        return "kesilemez alani true/false olmali"
    if not isinstance(kart.get("en", {}), dict):
        return "en alani sozluk olmali"
    return ""


def _planlar(film):
    yol = shotlist_yolu(film)
    veri = _ortak.json_oku(yol)
    return yol, veri, veri.get("shots", [])


def kart_oku(film, shot_id):
    """Planin niyet kartini doner; plan yoksa veya karti yoksa None."""
    for plan in _planlar(film)[2]:
        if plan.get("id") == shot_id:
            return plan.get("niyet")
    return None


def kart_yaz(film, shot_id, kart):
    """shotlist.json'da yalniz o planin `niyet` alanini degistirir; plan yoksa fatal hata."""
    yol, veri, planlar = _planlar(film)
    for plan in planlar:
        if plan.get("id") == shot_id:
            plan["niyet"] = kart
            _ortak.json_yaz(yol, veri)
            return
    _ortak.hata(f"plan yok: {shot_id} ({yol})")


def yeni_kart(soz, alanlar, kaynak):
    """Yeni kart: soz, alanlar, en, alan basina kaynak haritasi ve bos duzeltmeler."""
    kart = {"soz": soz}
    for alan in KART_ALANLARI:
        if alan in alanlar:
            kart[alan] = alanlar[alan]
    kart["en"] = copy.deepcopy(alanlar.get("en", {}))
    kart["kaynak"] = {alan: kaynak for alan in alanlar if alan in KART_ALANLARI}
    kart["duzeltmeler"] = []
    return kart


def icerik_ozeti(kart):
    """KART_ALANLARI + soz + en uzerinden 16 haneli ozet; kaynak, duzeltmeler ve an etkilemez."""
    en = kart.get("en") if isinstance(kart.get("en"), dict) else {}
    parcalar = [kart.get("soz", "")] + [kart.get(alan, "") for alan in KART_ALANLARI] + [
        json.dumps(en, ensure_ascii=False, sort_keys=True)
    ]
    ham = "\x1f".join(str(p) for p in parcalar)
    return hashlib.sha256(ham.encode("utf-8")).hexdigest()[:16]


def duzeltme_ekle(kart, soz, degisen, kaynak):
    """Duzeltmeyi uygulanmis YENI kart olarak doner. Yalniz KART_ALANLARI ve `en` uygulanir, digerleri
    (soz, kaynak, duzeltmeler dahil) yok sayilir; girdi ve `soz` degismez."""
    yeni = copy.deepcopy(kart)
    kaynaklar = dict(yeni.get("kaynak", {}))
    izinli = {a: d for a, d in degisen.items() if a in KART_ALANLARI or a == "en"}
    for alan, deger in izinli.items():
        yeni[alan] = copy.deepcopy(deger)
        if alan in KART_ALANLARI:
            kaynaklar[alan] = kaynak
    yeni["kaynak"] = kaynaklar
    yeni["duzeltmeler"] = [*yeni.get("duzeltmeler", []),
                           {"soz": soz, "degisen": copy.deepcopy(izinli), "kaynak": kaynak}]
    return yeni
