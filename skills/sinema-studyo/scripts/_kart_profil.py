"""Kart tarifi profilleri ('AI ile Oner', 'Brief'ten oner', 'Tarifi yapilandir' ve pilot ayni cekirdegi kullanir):
her sureklilik grubu (karakter, mekan, nesne, gunun saati) kendi alan semasini, kendi talimatini ve Ingilizce tarifin
alanlardan nasil birlestirilecegini tasir.

Tarif Motoru v2 (06.12.2026): karakter profili 13 alanli Karakter Kimlik Kilidine (tur + 12 gorsel alan) yukseltildi.
Eski 7 alanli veya yalniz description/string kayitlar `karakter_alanlari()` ile geriye uyumlu okunur."""

from __future__ import annotations

import functools
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import _karakter

TURKCE_HARF = re.compile(r"[çğıöşüÇĞİÖŞÜ]")      # Ingilizce alanda gorulurse model dili karistirmistir
BOS_DEGERLER = frozenset({
    "", "none", "n/a", "na", "no clothing", "nothing", "-", "--", "yok", "(yok)", "null", "nil",
    "not specified", "not visible", "not shown", "not mentioned", "not described", "not applicable",
    "none specified", "none visible", "unspecified", "unknown", "undefined", "no data", "empty",
    "(boş)", "(bos)", "boş", "bos", "belirtilmemiş", "belirtilmemis", "belirtilmedi",
    "görünmüyor", "gorunmuyor", "görünmez", "gorunmez", "bilinmiyor", "tanımlanmamış", "tanimlanmamis",
})

KARAKTER_TURLERI: tuple[str, ...] = _karakter.TURLER
KARAKTER_GORSEL_ALANLARI: tuple[str, ...] = (
    "yas", "yapi", "yuz", "goz", "sac", "ten",
    "kiyafet", "ayakkabi", "eller", "tasinan", "palet", "ayirt",
)
INSAN_SERBEST_BOS = frozenset({"tasinan"})
HAYVAN_SERBEST_BOS = frozenset({"kiyafet", "ayakkabi", "eller", "tasinan"})

KARAKTER_ORNEK_YOL = Path(__file__).resolve().parent.parent / "references" / "tarif-ornek-karakter.json"
ORNEK_UYARISI = (
    "LEVEL-OF-DETAIL EXAMPLE ONLY. Do NOT copy any content (person, clothes, props, colours or title) from this example; "
    "match only its level of concrete visual detail, conciseness and structure."
)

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
        analiz=(
            "Read the scenes for what this character does, their rank or trade and their state of mind, then design the "
            "character's permanent visual identity on a neutral studio turnaround sheet. Set `tur` to 'insan', 'hayvan' or "
            "'yaratik'. Similes such as 'hayalet gibi' or 'canavar gibi' describe a human's gaunt or fierce appearance, "
            "never turn a human into 'yaratik'; translate idioms and similes into concrete physical traits (never write "
            "'-like', 'ghostly', 'monstrous' or literal errors like 'Albanian cobblestones'). NEVER include locations, "
            "streets, cobblestones, rooms, decks, weather, time of day, scene actions (walking, running, emerging, tracing, struggling) "
            "or non-neutral poses (seated, sitting, kneeling, crouching) in any field. Never write metaphors (such as 'map of command') "
            "or unrequested ink, tattoos or objects in skin/face fields. Preserve every concrete detail stated in the evidence "
            "(barefoot, tattered cloak, scars, beard, garment colours/fabrics) and never invent stock labels like "
            "'lean, middle-aged', 'in his middle years', 'lean frame' or role-based ages like 'captain's age'. "
            "Keep each English visual field concise (3-8 words) so the combined human description stays between "
            "45 and 90 words. Name clothing, footwear and carried items piece by piece with material, wear and colour "
            "matching the film era and region (in Ottoman/Eastern historical eras use kaftan, entari, loose shalwar/salvar, "
            "woven waist sash/kusak, wool aba, turban/kavuk/sarik, yemeni or curved-toe leather boots; NEVER Western European "
            "or modern garments like heavy dark wool coat, buttoned coat, fitted breeches, ornate brass buttons, tailored suit, "
            "modern shirt, suit, jacket or trousers). For 'insan', fill every visual field (only "
            "`tasinan` may be 'none' when carrying nothing). For 'hayvan': natural animal anatomy, coat and markings only, "
            "`kiyafet`, `ayakkabi`, `eller` and `tasinan` are 'none', never human features. For 'yaratik': `yas` is apparent "
            "maturity and form, `sac` is fur, skin or surface, and `kiyafet`, `ayakkabi`, `eller`, `tasinan` may be 'none' "
            "when not worn."
        ),
        alanlar=(
            ("yas", "apparent age and sex (or animal/creature maturity and species), e.g. 'man in his late fifties'"),
            ("yapi", "height, proportions and body build, e.g. 'tall gaunt frame, stooped shoulders'"),
            ("yuz", "face shape, bone structure, lines, scars and habitual expression"),
            ("goz", "eyes for macro close-up: iris colour, shape, lashes, brows and surrounding creases"),
            ("sac", "hair, beard and mustache (or fur/coat/surface for animal/creature): length, colour, texture"),
            ("ten", "skin tone, weathering, pores, freckles, grime or surface markings"),
            ("kiyafet", "clothing piece by piece with fabric, material, colour and wear matching the film era ('none' for bare animal/creature)"),
            ("ayakkabi", "footwear or bare feet with material, soles and wear matching the era ('none' for animal/creature)"),
            ("eller", "hands, fingers, nails, calluses, scars, rings or gloves ('none' for animal/creature)"),
            ("tasinan", "carried item, tool, bag or weapon held or worn on body ('none' if carrying nothing)"),
            ("palet", "character colour palette: 2-4 concrete material or garment colours"),
            ("ayirt", "one unmistakable distinguishing mark, accessory or silhouette detail"),
        ),
        onek=(("kiyafet", "wearing"),),
    ),
    "locations": Profil(
        rol="location",
        analiz=("Read the scenes for what happens in this place, which objects and how many characters it must hold and at which "
                "times of day it is used, then design an EMPTY plate of the place with enough room for that action. "
                "The plate shows no people and no hero objects: describe the place only, and match the film's time-of-day, brief and "
                "look atmosphere (in night, fog or chiaroscuro stories NEVER describe sunny daylight or bright blue skies; in genuine "
                "daytime scenes keep natural daylight). "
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
        analiz=("Read the scenes that happen at this time for their lighting mood, weather and ambience, then design "
                "a PURE LIGHT COLOR AND MOOD SWATCH only: where illumination comes from, its colour temperature, contrast, "
                "mist/air density and how shadows fall. NEVER describe people, costumes, objects, buildings, architecture, "
                "towns, landscapes, horizon silhouettes, ships or a visible moon disc."),
        alanlar=(("kaynak", "main light source quality and colour (never a visible moon disc or buildings)"),
                 ("yon", "light direction, height and falloff"),
                 ("renk", "light colour temperature and contrast"),
                 ("gokyuzu", "ambient sky tone and weather light mood (colour/haze only, no landscape or skyline)"),
                 ("golge", "shadow quality and depth"),
                 ("atmosfer", "air: fog, haze, rain or dust density")),
    ),
}


def profil(group: str) -> Profil:
    return PROFILLER.get(group) or PROFILLER["objects"]


@functools.lru_cache(maxsize=1)
def karakter_ornegi() -> dict[str, Any] | None:
    """references/tarif-ornek-karakter.json altin ornegini okur (dosya yoksa None)."""
    if not KARAKTER_ORNEK_YOL.is_file():
        return None
    try:
        veri = json.loads(KARAKTER_ORNEK_YOL.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return veri if isinstance(veri, dict) and isinstance(veri.get("cikti"), dict) else None


def karakter_ornek_blogu() -> str:
    """Karakter kart onerisi istemine eklenecek duzey ornegi blogu (icerik kopyalanmaz)."""
    ornek = karakter_ornegi()
    if not ornek:
        return ""
    cikti = ornek["cikti"]
    ornek_oneri = {"title_tr": cikti.get("title_tr", ""), "tur": cikti.get("tur", "insan")}
    for a in KARAKTER_GORSEL_ALANLARI:
        ornek_oneri[a] = cikti.get(a, "")
        ornek_oneri[f"{a}_tr"] = cikti.get(f"{a}_tr", "")
    return (
        f"\n\n{ORNEK_UYARISI}\n"
        f"EXAMPLE OUTPUT SHAPE (one suggestion):\n"
        f"{json.dumps(ornek_oneri, ensure_ascii=False)}"
    )


def sema(group: str) -> dict[str, Any]:
    """Grubun kati JSON semasi: baslik, karakterde `tur`, ve grubun kendi alanlari (Ingilizce + `_tr` cift olarak)."""
    p = profil(group)
    extra = ["tur"] if group == "characters" else []
    anahtarlar = ["title_tr", *extra, *(k for a, _ in p.alanlar for k in (a, f"{a}_tr"))]
    ozellikler: dict[str, Any] = {a: {"type": "string"} for a in anahtarlar}
    if group == "characters":
        ozellikler["tur"] = {"type": "string", "enum": list(KARAKTER_TURLERI)}
    return {
        "type": "object", "additionalProperties": False, "required": ["suggestions"],
        "properties": {"suggestions": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": anahtarlar,
            "properties": ozellikler}}},
    }


def sistem(group: str) -> str:
    p = profil(group)
    alanlar = "; ".join(f"{a} = {aciklama}" for a, aciklama in p.alanlar)
    tur_notu = " tur = 'insan' | 'hayvan' | 'yaratik';" if group == "characters" else ""
    ornek = karakter_ornek_blogu() if group == "characters" else ""
    return f"{ORTAK}THIS ITEM IS A {p.rol.upper()}. {p.analiz} FIELDS:{tur_notu} {alanlar}. Return only the JSON matching the schema.{ornek}"


def _deger(ham: Any) -> str:
    return str(ham or "").strip().rstrip(".,; ").strip()


def _kucuk_bas(metin: str, turkce: bool = False) -> str:
    """Virgulle birlesen parca cumle ortasinda kalir: ilk harf kucuk (yalniz Turkce metinde I -> ı, İ -> i)."""
    ilk = {"I": "ı", "İ": "i"}.get(metin[:1]) if turkce else None
    return (ilk or metin[:1].lower()) + metin[1:]


def karakter_alanlari(kayit: Any) -> dict[str, str]:
    """continuity.json karakter kaydindan (yeni 12 alanli, eski 7 alanli veya yalniz description/string) guvenli alan sozlugu okur."""
    if not isinstance(kayit, dict):
        return {}
    ham = kayit.get("alanlar") if isinstance(kayit.get("alanlar"), dict) else None
    if ham is None:
        eski_anahtarlar = ("yas", "yapi", "yuz", "sac", "kiyafet", "ifade", "ayirt")
        if any(isinstance(kayit.get(k), str) and kayit.get(k, "").strip() for k in eski_anahtarlar):
            ham = kayit
        else:
            return {}
    sonuc: dict[str, str] = {}
    for a in KARAKTER_GORSEL_ALANLARI:
        val = _deger(ham.get(a))
        if val:
            sonuc[a] = val
    eski_ifade = _deger(ham.get("ifade"))
    if eski_ifade:
        if "yuz" not in sonuc:
            sonuc["yuz"] = eski_ifade
        elif eski_ifade.lower() not in sonuc["yuz"].lower():
            sonuc["yuz"] = f"{sonuc['yuz']}, {_kucuk_bas(eski_ifade)}"
    return sonuc


def derle_karakter(
    ham: Any,
    atla: frozenset[str] = frozenset(),
    *,
    varsayilan_tur: str = "",
    baslik_gerekli: bool = True,
    esnek: bool = False,
) -> dict[str, Any] | None:
    """13 alanli karakter girdisini (tur + 12 gorsel alan) derler:
    {title_tr?, desc_tr, desc_en, tur, alanlar, alanlar_tr}.
    `esnek=True` (yapilandirma yolu) eksik/hatali alanlari None yerine derleyip oz-denetime birakir."""
    if not isinstance(ham, dict):
        return None
    en = {a: _deger(ham.get(a)) for a in KARAKTER_GORSEL_ALANLARI}
    tr = {a: _deger(ham.get(f"{a}_tr")) for a in KARAKTER_GORSEL_ALANLARI}
    baslik = _deger(ham.get("title_tr"))

    ham_tur = _deger(ham.get("tur")).lower()
    if ham_tur in KARAKTER_TURLERI:
        tur = ham_tur
    elif varsayilan_tur in KARAKTER_TURLERI:
        tur = varsayilan_tur
    else:
        tur = _karakter.karakter_turu(" ".join(v for v in en.values() if v and v.lower() not in BOS_DEGERLER))

    serbest = INSAN_SERBEST_BOS if tur == "insan" else HAYVAN_SERBEST_BOS

    if not esnek:
        if baslik_gerekli and not baslik:
            return None
        for a in KARAKTER_GORSEL_ALANLARI:
            if a in atla:
                continue
            bos = en[a].lower() in BOS_DEGERLER
            if bos:
                if a not in serbest:
                    return None
            else:
                if not tr[a] or TURKCE_HARF.search(en[a]):
                    return None

    dolu = [a for a in KARAKTER_GORSEL_ALANLARI if a not in atla and en[a] and en[a].lower() not in BOS_DEGERLER]
    if not dolu and not esnek:
        return None

    alanlar_en: dict[str, str] = {}
    alanlar_tr: dict[str, str] = {}
    for a in KARAKTER_GORSEL_ALANLARI:
        if a in dolu:
            alanlar_en[a] = en[a]
            alanlar_tr[a] = "" if tr[a].lower() in BOS_DEGERLER else tr[a]
        elif a in atla or (a in serbest and en[a].lower() == "none"):
            alanlar_en[a] = "none"
            alanlar_tr[a] = ""
        else:
            alanlar_en[a] = ""
            alanlar_tr[a] = ""

    en_parca: list[str] = []
    for a in dolu:
        parca = _kucuk_bas(en[a])
        if a == "kiyafet" and not parca.lower().startswith("wearing "):
            parca = f"wearing {parca}"
        en_parca.append(parca)
    tr_parca = [_kucuk_bas(tr[a], turkce=True) for a in dolu if tr[a] and tr[a].lower() not in BOS_DEGERLER]

    desc_en = ", ".join(en_parca)
    desc_en = (desc_en[:1].upper() + desc_en[1:]) if desc_en else ""
    desc_tr = ", ".join(tr_parca)
    sonuc: dict[str, Any] = {
        "desc_tr": desc_tr,
        "desc_en": desc_en,
        "tur": tur,
        "alanlar": alanlar_en,
        "alanlar_tr": alanlar_tr,
    }
    if baslik or baslik_gerekli:
        sonuc["title_tr"] = baslik
    return sonuc


def derle(group: str, ham: Any, atla: frozenset[str] = frozenset()) -> dict[str, Any] | None:
    """Modelin doldurdugu alanlardan tarif sozlugu kurar; bir zorunlu alan bile bossa None.
    `characters` icin {title_tr, desc_tr, desc_en, tur, alanlar, alanlar_tr};
    diger gruplar icin {title_tr, desc_tr, desc_en}."""
    if group == "characters":
        return derle_karakter(ham, atla=atla, baslik_gerekli=True, esnek=False)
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
