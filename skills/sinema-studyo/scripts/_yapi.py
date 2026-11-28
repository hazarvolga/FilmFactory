"""Yapi karti: gerceklik kritik nesnenin dogrulanabilir, kisa, Ingilizce yapi maddeleri (direk sayisi, govde, donem isaretleri ...).

Kart secili kaynak gorselden ve kunyesinden uretilir (goru modeli yalniz GORUNENI yazar), yonetmen duzenleyebilir ve su yerlerde kullanilir:
  - `revize --foto` talimati (referans turetme), keyframe nesne adi (`structure: ...`), `gorsel denetle --kart` (kare denetimi).
Yerel kucuk modelle tarihsel dogruluk garanti edilmez: kart "kaynakta gorunenler"dir.
"""
import re
from pathlib import Path

import _ortak
import _referans
import _yorumcu

MIN_OGE, MAKS_OGE = 1, 8
MAKS_AD, MAKS_DEGER, MAKS_METIN = 30, 120, 420
KAYNAKLAR = ("kaynak", "model", "yonetmen")

KART_SEMA = {"type": "object", "additionalProperties": False, "required": ["ogeler"], "properties": {"ogeler": {
    "type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["ad", "deger"],
                               "properties": {"ad": {"type": "string"}, "deger": {"type": "string"}}}}}}


def kart_dogrula(ham):
    """Maddeleri temizler (kucuk harf ad, tekrar yok, Ingilizce, uzunluk sinirli); gecerli madde yoksa ValueError."""
    temiz, gorulen = [], set()
    for o in ham or []:
        ad = re.sub(r"[^a-z0-9_ ]+", "", str((o or {}).get("ad", "")).strip().lower())[:MAKS_AD].strip().replace(" ", "_")
        deger = re.sub(r"\s+", " ", str((o or {}).get("deger", ""))).strip()[:MAKS_DEGER]
        if not ad or not deger or ad in gorulen or _yorumcu._turkce_kalan(deger, set()):
            continue
        gorulen.add(ad)
        temiz.append({"ad": ad, "deger": deger})
    if len(temiz) < MIN_OGE:
        raise ValueError("yapi karti bos: en az bir Ingilizce madde gerekli")
    if len(temiz) > MAKS_OGE:
        raise ValueError(f"yapi karti en fazla {MAKS_OGE} madde olabilir")
    return temiz


def kart_uret(nesne, tarif, kunye, gorsel, gonder=None):
    """Kaynak gorselden (ve kunyesinden) 3-8 maddelik yapi karti; model yanitinin bozuk olmasi ValueError."""
    baglam = " ".join(x for x in (str((kunye or {}).get("baslik") or ""), str((kunye or {}).get("aciklama") or "")) if x)[:400]
    istem = (f"This is a real reference image of: {tarif}. Source title/description: {baglam or 'none'}. Write a structure card of "
             f"{MIN_OGE + 2} to {MAKS_OGE} items that describe ONLY what is clearly visible and distinctive for this kind of object "
             "(for a ship: masts and rig, hull shape and proportions, decks and gun ports, period details; for a building or vehicle: "
             "its structural elements). Each item: ad = one lowercase English word or snake_case name, deger = a short English phrase "
             "(max 15 words). Do not invent details that are not visible. Reply as JSON.")
    try:
        ham = _referans.goru_json(gorsel, istem, KART_SEMA, "yapi_karti", gonder=gonder, max_tokens=500)
    except (KeyError, IndexError, TypeError) as exc:
        raise ValueError(f"yapi karti yaniti okunamadi: {exc}") from exc
    return kart_dogrula(ham.get("ogeler"))


def kart_metni(ogeler):
    """Istemlere girecek tek satir: 'masts: three masts; hull: ...' (MAKS_METIN ile kisaltilir)."""
    metin = "; ".join(f"{o['ad']}: {o['deger']}" for o in ogeler)
    return metin if len(metin) <= MAKS_METIN else metin[:MAKS_METIN].rsplit(";", 1)[0]


def kart_oku(kayit):
    k = (kayit or {}).get("yapi_karti") if isinstance(kayit, dict) else None
    return list((k or {}).get("ogeler") or [])


def kart_yaz(film, nesne, ogeler, kaynak):
    """continuity.json objects.<nesne>.yapi_karti; nesne kayitli degilse ya da kaynak gecersizse ValueError."""
    if kaynak not in KAYNAKLAR:
        raise ValueError("yapi karti kaynagi kaynak, model ya da yonetmen olmali")
    ogeler = kart_dogrula(ogeler)
    yol = Path(film) / "continuity.json"
    cont = _ortak.json_oku(yol, {}) or {}
    kayit = (cont.get("objects") or {}).get(nesne)
    if kayit is None:
        raise ValueError(f"nesne kayitli degil: {nesne}")
    kayit = dict(kayit) if isinstance(kayit, dict) else {"description": str(kayit)}
    kayit["yapi_karti"] = {"ogeler": ogeler, "kaynak": kaynak}
    _ortak.json_yaz(yol, {**cont, "objects": {**cont["objects"], nesne: kayit}})
    return ogeler


