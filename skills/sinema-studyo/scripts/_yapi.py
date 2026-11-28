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

# Modelin urettigi karttan sahne/atmosfer maddeleri elenir (28.11 Kalyon: "battle_scene: sea spray and smoke", "crowning_flag").
# Guclu sozcukler ad VE degerde, zayiflar yalniz adda aranir ("light brown hull" gibi yapi tarifleri elenmesin).
# Yonetmenin elle yazdigi madde sessizce atilmaz: suzgec yalniz kart_uret'te.
SAHNE_GUCLU = {"smoke", "spray", "weather", "sky", "cloud", "clouds", "lightning", "rain", "fog", "storm", "atmosphere",
               "explosion", "background", "flag", "flags"}
SAHNE_ZAYIF = {"scene", "battle", "light", "lighting", "sea", "wave", "waves", "water", "fire", "ocean"}

KART_SEMA = {"type": "object", "additionalProperties": False, "required": ["ogeler"], "properties": {"ogeler": {
    "type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["ad", "deger"],
                               "properties": {"ad": {"type": "string"}, "deger": {"type": "string"}}}}}}


def kart_dogrula(ham, maks=MAKS_OGE):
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
    if maks is not None and len(temiz) > maks:
        raise ValueError(f"yapi karti en fazla {maks} madde olabilir")
    return temiz


def _sahne_maddesi(o):
    ad = set(re.split(r"[_\s]+", o["ad"]))
    deger = set(re.findall(r"[a-z]+", o["deger"].lower()))
    return bool(ad & (SAHNE_GUCLU | SAHNE_ZAYIF) or deger & SAHNE_GUCLU)


def kart_uret(nesne, tarif, kunye, gorsel, gonder=None, alanlar=None):
    """Kaynak gorselden (ve kunyesinden) 3-8 maddelik yapi karti; model yanitinin bozuk olmasi ValueError.
    alanlar: muhendislik tablosundan [{id, soru}]; gorunenler icin madde adi olarak bu kimlikler kullanilir."""
    baglam = " ".join(x for x in (str((kunye or {}).get("baslik") or ""), str((kunye or {}).get("aciklama") or "")) if x)[:400]
    alan_metni = ""
    if alanlar:
        alan_metni = (" Use exactly these item names (ad) for the items that are visible, and skip the ones you cannot see: "
                      + "; ".join(f"{a['id']} = {a['soru']}" for a in alanlar) + ".")
    istem = (f"This is a real reference image of: {tarif}. Source title/description: {baglam or 'none'}. Write a structure card of "
             f"{MIN_OGE + 2} to {MAKS_OGE} items that describe ONLY what is clearly visible and distinctive for this kind of object "
             "(for a ship: masts and rig, hull shape and proportions, decks and gun ports, period details; for a building or vehicle: "
             "its structural elements). Each item: ad = one lowercase English word or snake_case name, deger = a short English phrase "
             "(max 15 words). Do not invent details that are not visible. Use ONLY structure: never list weather, sea, waves, sky, clouds, "
             "smoke, spray, fire, flags, lighting, background or any scene or atmosphere element; those belong to the shot, not to the "
             "object, and the same object must pass in other scenes." + alan_metni + " Reply as JSON.")
    try:
        ham = _referans.goru_json(gorsel, istem, KART_SEMA, "yapi_karti", gonder=gonder, max_tokens=500)
    except (KeyError, IndexError, TypeError) as exc:
        raise ValueError(f"yapi karti yaniti okunamadi: {exc}") from exc
    kart = [o for o in kart_dogrula(ham.get("ogeler"), maks=None) if not _sahne_maddesi(o)]
    oncelik = {a["id"]: i for i, a in enumerate(alanlar or [])}
    kart = sorted(kart, key=lambda o: oncelik.get(o["ad"], len(oncelik)))[:MAKS_OGE]      # tablo alanlari once; sinir asilirsa kart atilmaz, kesilir
    if not kart:
        raise ValueError("yapi karti yalniz sahne maddeleri icerdi; kaynak gorselde yapi okunamadi")
    return kart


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


