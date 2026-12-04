"""Code ile Uret motor yonlendirici (salt okunur): plan metninden katman onerisi.

Katmanlar: 2B sablon, 2B serbest, 3B sablon (tarif), 3B serbest, Blender. Kurallar sirali uygulanir:
mevcut kod sablon onerisi, fotogercekci ve duragan sahne, katalog atmosfer/donusum eslesmesi,
stilize/efekt sozcukleri, yazi ve grafik agirligi. Yonetmen karari atlanmaz; hicbir dosya yazilmaz.
"""

from __future__ import annotations

import re
from typing import Any

import _kod_oneri
import _kod_tarif

KATMANLAR = ("2b_sablon", "2b_serbest", "3b_sablon", "3b_serbest", "blender")
_TR = str.maketrans({"ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u", "â": "a", "î": "i", "û": "u",
                     "Ç": "c", "Ğ": "g", "İ": "i", "Ö": "o", "Ş": "s", "Ü": "u", "Â": "a"})
_METIN_ALANLARI = ("purpose", "notes_tr", "action", "slugline", "mood", "lighting", "style")

_ATMOSFER = (
    ("sis", (r"\bsis(li|te|in|e|i)?\b", r"\bfog")),
    ("kar_firtinasi", (r"\bkar\b", r"\bkarl[i]", r"\bkar f[i]rt", r"\bsnow", r"\btipi\b")),
    ("orman_isigi", (r"\borman", r"god ?rays?", r"\bforest")),
    ("sualti", (r"\bsu ?alt", r"underwater")),
    ("gece_okyanus", (r"okyanus", r"\bocean", r"\bdeniz")),
    ("bulut_ustu", (r"bulut\w* ust", r"above (the )?clouds")),
    ("col_tozu", (r"\bcol(de|un|e)?\b", r"kum f[i]rt", r"\bdesert")),
    ("gece_sehir", (r"\bsehir", r"\bcity\b")),
    ("uzay", (r"\buzay", r"\byildiz", r"\bspace\b", r"galaksi")),
)
_DONUSUM = (
    ("nokta_bulutu", (r"nokta bulut", r"point cloud")),
    ("akan_malzeme", (r"akan (altin|malzeme|metal|sivi|lav)", r"\beriy", r"\berime", r"liquid (gold|metal)")),
    ("parcaciga_dagilma", (r"dag[i]l", r"parcac[i]ga", r"disintegrat")),
    ("patlama_toplanma", (r"patla", r"\bexplo")),
)
_STIL = (("manga", (r"\bmanga", r"cizgi roman", r"\bcomic")), ("hologram", (r"hologram",)))
_OZNE = (
    ("heykel", (r"heykel", r"statue")),
    ("kup_izgara", (r"\bkup", r"\bcube")),
    ("karahindiba", (r"karahindiba", r"dandelion")),
    ("kedi_siluet", (r"\bkedi", r"\bcat\b")),
    ("arazi", (r"\bvadi", r"\barazi", r"\bvalley", r"terrain")),
)
_FOTOGERCEK = (r"fotogercek", r"\bgercekci", r"photoreal", r"\brealistic", r"\bic mekan", r"urun cekim",
               r"hareket yok", r"duragan")
_EFEKT = (r"stilize", r"\befekt", r"parcacik", r"hologram", r"\bmanga", r"dag[i]l", r"patla", r"glitch",
          r"\bhiz cizgi")
_YAZI = (r"\byazi", r"tipografi", r"\bgrafik", r"\blogo", r"\bmetin", r"infografik", r"kinetik", r"\bdize")


def _norm(metin: str) -> str:
    return str(metin or "").translate(_TR).lower()


def _plan_metni(shot: dict[str, Any], cont: dict[str, Any] | None = None) -> str:
    parcalar = [str(shot.get(k) or "") for k in _METIN_ALANLARI]
    niyet = shot.get("niyet") if isinstance(shot.get("niyet"), dict) else {}
    parcalar += [str(niyet.get("soz") or ""), str(niyet.get("asil_an") or "")]
    if isinstance(cont, dict):
        kural = cont.get("gorsel_kurallar")
        parcalar.append(" ".join(map(str, kural.values())) if isinstance(kural, dict) else str(kural or ""))
    return _norm(" ".join(parcalar))


def _var(metin: str, desenler: tuple[str, ...]) -> bool:
    return any(re.search(d, metin) for d in desenler)


def _ilk(metin: str, tablo: tuple[tuple[str, tuple[str, ...]], ...], izinli: list[str]) -> str | None:
    return next((k for k, desenler in tablo if k in izinli and _var(metin, desenler)), None)


def _kimlikler(katalog: dict[str, Any], grup: str) -> list[str]:
    g = katalog.get(grup) if isinstance(katalog, dict) else None
    return list(g) if isinstance(g, dict) else []


def _oneri_tarif(shot: dict[str, Any], metin: str, katalog: dict[str, Any]) -> dict[str, Any] | None:
    atm = _ilk(metin, _ATMOSFER, _kimlikler(katalog, "atmosfer"))
    don = _ilk(metin, _DONUSUM, _kimlikler(katalog, "donusum"))
    if not atm and not don:
        return None
    ozne = _ilk(metin, _OZNE, _kimlikler(katalog, "ozne"))
    tarif: dict[str, Any] = {
        "surum": _kod_tarif.TARIF_SURUM, "katman": "3b",
        "sure_s": max(0.5, min(60.0, float(shot.get("duration_s") or 4.0))),
        "atmosfer": {"ad": atm or "yok"}, "donusum": {"ad": don or "yok"},
        "stil": _ilk(metin, _STIL, _kimlikler(katalog, "stil")),
    }
    if ozne:
        tarif = {**tarif, "ozne": {"tur": "prosedurel", "ad": ozne}}
    _, hatalar = _kod_tarif.tarif_dogrula(tarif, katalog)
    return None if hatalar else tarif


def _sonuc(shot: dict[str, Any], katman: str, gerekce: str, guven: float,
           tarif: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"shot_id": str(shot.get("id") or ""), "katman": katman, "gerekce": gerekce, "guven": guven,
            "oneri_tarif": tarif}


def yonlendir(shot: dict[str, Any], cont: dict[str, Any], tarif_katalog: dict[str, Any]) -> dict[str, Any]:
    """Plan icin katman onerisi: {shot_id, katman, gerekce, guven, oneri_tarif}."""
    metin = _plan_metni(shot, cont)
    norm_shot = {**{k: _norm(shot.get(k) or "") for k in ("purpose", "notes_tr", "action", "slugline")},
                 "id": shot.get("id") or "plan"}
    oneri = _kod_oneri.plan_kod_onerileri({"shots": [norm_shot]})
    if oneri:
        o = oneri[0]
        return _sonuc(shot, "2b_sablon", f"{o['gerekce']}: hazır '{o['onerilen_sablon']}' şablonu karşılar.", o["guven"])
    efekt = _var(metin, _EFEKT)
    if _var(metin, _FOTOGERCEK) and not efekt:
        return _sonuc(shot, "blender", "Fotogerçekçi ya da durağan sahne; Blender ışık ve malzemeyle daha inandırıcı.", 0.8)
    tarif = _oneri_tarif(shot, metin, tarif_katalog)
    if tarif:
        parca = ", ".join(x for x in (tarif["atmosfer"]["ad"], tarif["donusum"]["ad"]) if x != "yok")
        return _sonuc(shot, "3b_sablon", f"Hazır parçalar karşılar ({parca}); tarif doldurulur, kod yazılmaz.",
                      0.78, tarif)
    if efekt:
        return _sonuc(shot, "3b_serbest", "Stilize ya da efekt ağırlıklı sahne; hazır tarif karşılamıyor.", 0.7)
    if _var(metin, _YAZI):
        return _sonuc(shot, "2b_serbest", "Yazı ya da grafik ağırlıklı ama hazır şablon dışında.", 0.65)
    return _sonuc(shot, "3b_serbest", "Belirgin ipucu yok; serbest sahne önerilir, karar yönetmenin.", 0.3)
