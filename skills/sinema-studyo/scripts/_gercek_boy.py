"""Nesnelerin gercek boyu (metre): once tarifteki acik sayi, sonra tip tablosu (K33, kalyon denemesi 02.12.2026).

Boy = nesnenin en uzun boyutu (gemi/araba icin uzunluk, insan/kule icin yukseklik); Blender GLB'yi bu olcuye getirir.
Kaynak sirasi: kayitli (yonetmen ya da onceki oneri) > tarif_sayi > tip_tablosu > yok (None: kullanici girer).
"""
import re

_SAYI_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:metrelik|metre|meters?|metres?|m)(?![a-zçğıöşü])", re.I)

# (anahtar sozcukler, boy_m, tasit_mi). Sira onemli: ozel once (rowboat 'boat'tan, lighthouse 'tower'dan once).
_TIP_TABLOSU = (
    (("galleon", "kalyon", "kalyonu"), 50.0, True),
    (("frigate", "firkateyn", "fırkateyn"), 45.0, True),
    (("galley", "kadirga", "kadırga"), 40.0, True),
    (("caravel", "karavela"), 25.0, True),
    (("rowboat", "sandal", "kayik", "kayık", "canoe", "kano"), 4.0, True),
    (("warship", "ship", "gemi", "gemisi"), 40.0, True),
    (("boat", "tekne", "yacht", "yat"), 10.0, True),
    (("lighthouse", "deniz feneri", "fener kulesi"), 25.0, False),
    (("castle", "kale"), 30.0, False),
    (("tower", "kule", "kulesi"), 30.0, False),
    (("house", "ev", "evi", "cottage"), 8.0, False),
    (("tree", "ağaç", "agac"), 10.0, False),
    (("car", "araba", "otomobil", "sedan"), 4.5, False),
    (("horse", "atı"), 2.4, False),
    (("child", "çocuk", "cocuk", "girl"), 1.2, False),
    (("man", "woman", "person", "adam", "kadın", "kadin", "insan", "captain", "kaptan", "reis", "soldier", "asker"),
     1.75, False),
    (("wolf", "kurt"), 1.5, False),
    (("dog", "köpek", "kopek"), 0.8, False),
    (("cat", "kedi"), 0.5, False),
    (("sword", "kılıç", "kilic"), 1.0, False),
)
SU_CEKIMI_ORANI = 0.08  # tasit: boyun bu kadari su hattinin altinda (50 m kalyon ~4 m)


def _metin(kayit):
    if isinstance(kayit, str):
        return kayit
    kayit = kayit if isinstance(kayit, dict) else {}
    return " ".join(str(kayit.get(k) or "") for k in ("tr", "description", "not", "lock_tokens"))


def _tip(metin):
    m = metin.casefold()
    sozcukler = set(re.findall(r"[0-9a-zçğıöşü]+", m))
    for anahtarlar, boy, tasit in _TIP_TABLOSU:
        if any((a in m) if " " in a else (a in sozcukler) for a in anahtarlar):
            return boy, tasit
    return None


def oner(kayit):
    """{gercek_boy_m, boy_kaynagi, boy_guven} ya da None (tanimadigi nesne: kullanici girer)."""
    metin = _metin(kayit)
    sayi = _SAYI_RE.search(metin)
    if sayi:
        return {"gercek_boy_m": float(sayi.group(1).replace(",", ".")), "boy_kaynagi": "tarif_sayi", "boy_guven": "yuksek"}
    tip = _tip(metin)
    if tip:
        return {"gercek_boy_m": tip[0], "boy_kaynagi": "tip_tablosu", "boy_guven": "orta"}
    return None


def boy_coz(kayit):
    """Kayitli boy varsa onu (kaynagiyla), yoksa oneriyi doner; ikisi de yoksa None."""
    kayit = kayit if isinstance(kayit, dict) else {}
    boy = kayit.get("gercek_boy_m")
    if isinstance(boy, (int, float)) and not isinstance(boy, bool) and boy > 0:
        return {"gercek_boy_m": float(boy), "boy_kaynagi": kayit.get("boy_kaynagi") or "kayit",
                "boy_guven": kayit.get("boy_guven") or "yuksek"}
    return oner(kayit)


def tasit_mi(kayit):
    tip = _tip(_metin(kayit))
    return bool(tip and tip[1])


def su_cekimi_m(kayit, boy_m):
    """Tasitin su hattinin altinda kalan kismi (m); tasit degilse 0."""
    return round(float(boy_m) * SU_CEKIMI_ORANI, 2) if tasit_mi(kayit) else 0.0
