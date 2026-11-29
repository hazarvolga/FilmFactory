"""Kart tarifi profilleri ('AI ile Oner', 'Brief'ten oner' ve pilot ayni cekirdegi kullanir): her sureklilik grubu (karakter, mekan, nesne, gunun saati) kendi alan semasini,
kendi talimatini ve Ingilizce tarifin alanlardan nasil birlestirilecegini tasir.

Kucuk yerel model uzun serbest cumlede hikaye anlarina kayiyordu; simdi yalniz kisa alanlari doldurur, FLUX tarifi kodla
birlesir: hicbir yon eksik kalmaz (amat-v2, 29.11.2026)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

TURKCE_HARF = re.compile(r"[çğıöşüÇĞİÖŞÜ]")      # Ingilizce alanda gorulurse model dili karistirmistir
BOS_DEGERLER = frozenset({"none", "n/a", "na", "no clothing", "nothing", "-", "yok"})

ORTAK = (
    "You are a film production designer writing continuity specs for FLUX image generation. "
    "Work ONLY from the evidence in the request: the item's current description, the screenplay scenes linked to it, "
    "the plan lines and story sentences about it, and the film era. Describe the ONE item named in the request and nothing else: "
    "never describe other items of the same group and never write a scene summary or an action. Never add modern elements. "
    "Return EXACTLY 3 suggestions. They are three ALTERNATIVE DESIGNS of the same item: its role and the screenplay facts stay "
    "fixed, the visual choices differ clearly between the three. "
    "title_tr: short Turkish title, 2-5 words. Every other field comes as a pair: the plain field is a short ENGLISH noun phrase "
    "of 3-14 words, concrete and visual, no camera jargon (ENGLISH ONLY, even when the evidence is Turkish: translate it); "
    "its `_tr` twin is the SAME phrase in natural Turkish. Never leave a "
    "field empty and never write what the item does in a scene. "
)


@dataclass(frozen=True)
class Profil:
    rol: str
    analiz: str                              # senaryodan neyin okunacagi (talimat)
    alanlar: tuple[tuple[str, str], ...]     # (anahtar, model icin Ingilizce aciklama)
    onek: tuple[tuple[str, str], ...] = ()   # (anahtar, birlestirirken one eklenecek sozcuk)
    son_ek: str = ""                         # birlesik Ingilizce tarifin sonuna eklenen sabit kural
    son_ek_tr: str = ""                      # ayni kuralin Turkcesi


PROFILLER: dict[str, Profil] = {
    "characters": Profil(
        rol="character",
        analiz=("Read the scenes for what this character does, their rank or trade and their state of mind, then design the person "
                "who fits. Name the clothing piece by piece with material and colour exactly as the film era requires, never plain "
                "modern clothes. If the item is an animal: natural animal anatomy, coat and markings only, kiyafet is 'none', never human "
                "features. If the item is a creature: yas is its apparent maturity, sac is its fur, skin or surface, and "
                "kiyafet is 'none' when it wears nothing."),
        alanlar=(("yas", "apparent age and sex, e.g. 'man in his late fifties'"),
                 ("yapi", "height and body build"),
                 ("yuz", "face: shape, skin, lines, scars, eyes"),
                 ("sac", "hair and beard"),
                 ("kiyafet", "clothing piece by piece with material and colour"),
                 ("ifade", "habitual expression and posture"),
                 ("ayirt", "one distinguishing mark or small personal item")),
        onek=(("kiyafet", "wearing"),),
    ),
    "locations": Profil(
        rol="location",
        analiz=("Read the scenes for what happens in this place, which objects and how many characters it must hold and at which "
                "times of day it is used, then design an EMPTY plate of the place with enough room for that action. "
                "The plate shows no people and no hero objects: describe the place only, and do not describe the light direction. "
                "Describe the open space by its size (width, depth, height) and never name what will occupy it."),
        alanlar=(("ortam", "interior or exterior and the kind of place"),
                 ("mimari", "architecture or landforms and their layout"),
                 ("malzeme", "ground and wall materials and textures"),
                 ("olcek", "scale and the open space the action needs"),
                 ("atmosfer", "weather, air and mood"),
                 ("ayirt", "one landmark detail that makes the place recognisable")),
        son_ek="no people", son_ek_tr="insan yok",
    ),
    "objects": Profil(
        rol="hero object",
        analiz=("Read the scenes for who uses this object, how it is used and how close the camera gets, then design the object "
                "alone on a plain background. Keep every number stated in the current description exactly (guns, masts, wheels, "
                "lamps): never change or drop a number, and state countable parts with their number. Name the object and its real parts; "
                "if the count is unknown describe ONE unit. Never use filler words such as shapes, units, items or objects."),
        alanlar=(("bicim", "overall form and proportions"),
                 ("malzeme", "materials and construction"),
                 ("renk", "colours and surface finish"),
                 ("parcalar", "countable parts with their exact numbers"),
                 ("durum", "condition, wear and age"),
                 ("olcek", "real-world size")),
    ),
    "time_of_day": Profil(
        rol="time of day and lighting",
        analiz=("Read the scenes that happen at this time for their places (interior or exterior), weather and ambience, then design "
                "the LIGHT only: where it comes from, its colour and how shadows fall. Do not describe people, costumes, objects or "
                "buildings."),
        alanlar=(("kaynak", "main light source"),
                 ("yon", "light direction and height"),
                 ("renk", "light colour temperature and contrast"),
                 ("gokyuzu", "sky and weather"),
                 ("golge", "shadow quality and depth"),
                 ("atmosfer", "air: fog, haze, rain or dust")),
    ),
}


def profil(group: str) -> Profil:
    return PROFILLER.get(group) or PROFILLER["objects"]


def sema(group: str) -> dict[str, Any]:
    """Grubun kati JSON semasi: baslik ve grubun kendi alanlari, her biri Ingilizce + Turkce (`<alan>_tr`) cift olarak."""
    anahtarlar = ["title_tr", *(k for a, _ in profil(group).alanlar for k in (a, f"{a}_tr"))]
    return {
        "type": "object", "additionalProperties": False, "required": ["suggestions"],
        "properties": {"suggestions": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": anahtarlar,
            "properties": {a: {"type": "string"} for a in anahtarlar}}}},
    }


def sistem(group: str) -> str:
    p = profil(group)
    alanlar = "; ".join(f"{a} = {aciklama}" for a, aciklama in p.alanlar)
    return f"{ORTAK}THIS ITEM IS A {p.rol.upper()}. {p.analiz} FIELDS: {alanlar}. Return only the JSON matching the schema."


def _deger(ham: Any) -> str:
    return str(ham or "").strip().rstrip(".,; ").strip()


def _kucuk_bas(metin: str, turkce: bool = False) -> str:
    """Virgulle birlesen parca cumle ortasinda kalir: ilk harf kucuk (yalniz Turkce metinde I -> ı, İ -> i)."""
    ilk = {"I": "ı", "İ": "i"}.get(metin[:1]) if turkce else None
    return (ilk or metin[:1].lower()) + metin[1:]


def derle(group: str, ham: Any, atla: frozenset[str] = frozenset()) -> dict[str, str] | None:
    """Modelin doldurdugu alanlardan {title_tr, desc_tr, desc_en} kurar; bir alan bile bossa None. `atla`daki alanlar
    doldurulmus olsa da tarife girmez (yaratikta uydurma giysi gibi).
    Iki tarif de alanlardan kodla birlesir: karta uygulanan Turkce metin sahne cumlesi degil, gorsel alanlardir."""
    if not isinstance(ham, dict):
        return None
    p = profil(group)
    adlar = [a for a, _ in p.alanlar]
    en = {a: _deger(ham.get(a)) for a in adlar}
    tr = {a: _deger(ham.get(f"{a}_tr")) for a in adlar}
    baslik = _deger(ham.get("title_tr"))
    if not (baslik and all(en.values()) and all(tr.values())) or any(TURKCE_HARF.search(v) for v in en.values()):
        return None
    dolu = [a for a in adlar if a not in atla and en[a].lower() not in BOS_DEGERLER]
    if not dolu:
        return None
    onek = dict(p.onek)
    en_parca = [f"{onek[a]} {_kucuk_bas(en[a])}" if a in onek else _kucuk_bas(en[a]) for a in dolu]
    tr_parca = [_kucuk_bas(tr[a], turkce=True) for a in dolu]
    desc_en = ", ".join(en_parca + ([p.son_ek] if p.son_ek else []))
    return {"title_tr": baslik, "desc_tr": ", ".join(tr_parca + ([p.son_ek_tr] if p.son_ek_tr else [])),
            "desc_en": desc_en[:1].upper() + desc_en[1:]}
