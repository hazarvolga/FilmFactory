"""Ortak TR/EN kimlik eslestirici ve oneri tekillestirici (SK-7b).

Hem `continuity/draft` / `continuity/suggest` (`_sureklilik.py`, `continuity_draft.py`, `routes/cast.py`)
hem de SK-4 (`_plan_bagla.eksik_kimlik_onerileri`) bu modulu tek kaynak olarak kullanir.
Mevcut `continuity.json` kimliklerinin TR/EN ceviri ve es anlamli kopyalarini
(`pirinc_boru` ~ `ringing_trumpet`/`brass_horn`, `bronz_toplar` ~ `cannon_barrels`/`bronze_cannons`,
`kara_sancak` ~ `black_banner`, `hayalet_kalyon` ~ `ghost_galleon`, `demir_civi` ~ `iron_nail` vb.)
yakalar; farkli varliklari (`amat_kalyonu` vs `hayalet_kalyon`, `pirinc_boru` vs `brass_hourglass`,
`suleyman_reis` vs `diyavol_pasa`) yanlis eslemez.
"""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

import _kimlik
import _kimlik_ad
import _ortak

GRUPLAR: tuple[str, ...] = ("characters", "locations", "objects", "time_of_day")
TUR_GRUP: dict[str, str] = {
    "karakter": "characters",
    "karakterler": "characters",
    "characters": "characters",
    "mekan": "locations",
    "locations": "locations",
    "nesne": "objects",
    "nesneler": "objects",
    "objects": "objects",
    "saat": "time_of_day",
    "time_of_day": "time_of_day",
}

# Cok sozcuklu birlesik ifadeler -> kanonik kavram (katlanmis ASCII metinde aranir).
COKLU_KAVRAMLAR: tuple[tuple[str, str], ...] = (
    ("kum saati", "hourglass"),
    ("kum saat", "hourglass"),
    ("sand clock", "hourglass"),
    ("sand glass", "hourglass"),
    ("pirinc boru", "horn_trumpet"),
    ("kiyamet boru", "horn_trumpet"),
    ("haberlesme boru", "horn_trumpet"),
    ("speaking tube", "horn_trumpet"),
    ("brass horn", "horn_trumpet"),
    ("brass trumpet", "horn_trumpet"),
    ("brass tube", "horn_trumpet"),
    ("naval horn", "horn_trumpet"),
    ("naval trumpet", "horn_trumpet"),
    ("bronz top", "cannon"),
    ("top namlu", "cannon"),
    ("cannon barrel", "cannon"),
    ("bronze cannon", "cannon"),
    ("naval cannon", "cannon"),
    ("ship cannon", "cannon"),
    ("kara sancak", "banner"),
    ("siyah sancak", "banner"),
    ("black flag", "banner"),
    ("black banner", "banner"),
    ("war banner", "banner"),
    ("black standard", "banner"),
    ("demir civi", "iron_spike"),
    ("iron spike", "iron_spike"),
    ("iron nail", "iron_spike"),
    ("iron bolt", "iron_spike"),
    ("shipwright spike", "iron_spike"),
    ("top fitil", "fuse"),
    ("yanan fitil", "fuse"),
    ("burning fuse", "fuse"),
    ("cannon fuse", "fuse"),
    ("slow match", "fuse"),
    ("hayalet kalyon", "ghost_ship"),
    ("hayalet gemi", "ghost_ship"),
    ("ghost galleon", "ghost_ship"),
    ("ghost ship", "ghost_ship"),
    ("phantom galleon", "ghost_ship"),
    ("phantom ship", "ghost_ship"),
    ("acik deniz", "open_sea"),
    ("firtina denizi", "open_sea"),
    ("open sea", "open_sea"),
    ("stormy sea", "open_sea"),
    ("open ocean", "open_sea"),
    ("high seas", "open_sea"),
    ("top guverte", "gun_deck"),
    ("alt guverte", "gun_deck"),
    ("gun deck", "gun_deck"),
    ("lower deck", "gun_deck"),
    ("lower gun deck", "gun_deck"),
    ("ana guverte", "main_deck"),
    ("main deck", "main_deck"),
    ("kaptan kamara", "captain_cabin"),
    ("kaptan kabin", "captain_cabin"),
    ("captain cabin", "captain_cabin"),
    ("firtina gece", "storm_night"),
    ("firtinali gece", "storm_night"),
    ("storm night", "storm_night"),
    ("stormy night", "storm_night"),
    ("tempest night", "storm_night"),
    ("lightning storm", "storm_night"),
    ("dolunay gece", "full_moon"),
    ("full moon", "full_moon"),
    ("cabin boy", "cabin_boy"),
    ("kara fare", "rat"),
    ("black rat", "rat"),
    ("ship rat", "rat"),
    ("shadow figure", "shadow_figure"),
    ("shadowed figure", "shadow_figure"),
    ("eerie figure", "shadow_figure"),
    ("mysterious figure", "shadow_figure"),
    ("golgeli figur", "shadow_figure"),
    ("tekinsiz gozlu figur", "shadow_figure"),
    ("yasakli kitap", "book"),
    ("yasak kitap", "book"),
    ("forbidden book", "book"),
    ("forbidden manuscript", "book"),
    ("ancient tome", "book"),
    ("akilli telefon", "phone"),
    ("cep telefonu", "phone"),
    ("dijital kamera", "camera"),
    ("fotograf makine", "camera"),
)

# Tekil cekirdek sozcuk -> kanonik kavram.
_CEKIRDEK_GRUPLAR: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("horn_trumpet", ("boru", "horn", "trumpet", "bugle")),
    ("cannon", ("top", "cannon", "artillery")),
    ("banner", ("sancak", "bayrak", "flag", "banner", "standard", "pennant")),
    ("iron_spike", ("civi", "spike", "nail")),
    ("hammer", ("cekic", "hammer", "mallet")),
    ("fuse", ("fitil", "fuse", "linstock", "slowmatch")),
    ("candle", ("mum", "candle", "taper", "candlestick")),
    ("hourglass", ("hourglass", "sandglass")),
    ("clock", ("saat", "clock", "watch", "timepiece")),
    ("book", ("kitap", "book", "tome", "manuscript", "codex", "grimoire")),
    ("map", ("harita", "map", "chart")),
    ("lantern", ("fener", "lamba", "lantern", "lamp")),
    ("ship", ("kalyon", "galleon", "gemi", "ship", "vessel", "warship")),
    ("boat", ("tekne", "sandal", "boat")),
    ("sword", ("kilic", "sword", "saber", "sabre")),
    ("knife", ("bicak", "hancer", "knife", "dagger")),
    ("key", ("anahtar", "key")),
    ("compass", ("pusula", "compass")),
    ("chest", ("sandik", "chest", "trunk")),
    ("mirror", ("ayna", "mirror")),
    ("table", ("masa", "table", "desk")),
    ("sphere", ("kure", "sphere", "orb", "ball")),
    ("cube", ("kup", "cube")),
    ("box", ("kutu", "box")),
    ("door", ("kapi", "door")),
    ("window", ("pencere", "window")),
    ("car", ("araba", "otomobil", "car", "vehicle", "sedan", "automobile")),
    ("truck", ("kamyon", "truck", "lorry")),
    ("train", ("tren", "train", "locomotive")),
    ("plane", ("ucak", "airplane", "aircraft", "plane")),
    ("tablet", ("tablet", "ipad")),
    ("phone", ("telefon", "smartphone", "phone", "cellphone")),
    ("computer", ("bilgisayar", "laptop", "computer")),
    ("camera", ("kamera", "camera")),
    ("cat", ("kedi", "cat", "kitten", "tomcat")),
    ("dog", ("kopek", "dog", "puppy")),
    ("rat", ("fare", "sican", "rat", "mouse", "rodent")),
    ("crow", ("karga", "kuzgun", "crow", "raven")),
    ("werewolf", ("kurtadam", "werewolf")),
    ("vampire", ("vampir", "vampire")),
    ("monster", ("canavar", "monster")),
    ("dragon", ("ejderha", "dragon")),
    ("demon", ("iblis", "seytan", "demon")),
    ("wolf", ("kurt", "wolf")),
    ("horse", ("at", "horse")),
    ("bird", ("kus", "bird")),
    ("cabin_boy", ("mico", "cabinboy")),
    ("carpenter", ("marangoz", "carpenter", "woodworker")),
    ("captain", ("kaptan", "captain")),
    ("sailor", ("tayfa", "murettebat", "crew", "sailor")),
    ("street", ("sokak", "cadde", "street", "alley", "alleyway", "lane", "avenue", "boulevard")),
    ("shipyard", ("tersane", "shipyard", "dockyard")),
    ("wharf", ("rihtim", "iskele", "wharf", "pier", "dock", "quay")),
    ("gun_deck", ("tavlon", "gundeck")),
    ("deck", ("guverte", "deck")),
    ("cabin", ("kamara", "kabin", "cabin")),
    ("hold", ("ambar", "hold")),
    ("tower", ("kule", "tower")),
    ("forest", ("orman", "forest", "woods", "woodland")),
    ("sea", ("deniz", "okyanus", "sea", "ocean")),
    ("kitchen", ("mutfak", "kitchen")),
    ("shop", ("dukkan", "magaza", "shop", "store")),
    ("room", ("oda", "room")),
    ("castle", ("kale", "castle", "fortress")),
    ("palace", ("saray", "palace")),
    ("bridge", ("kopru", "bridge")),
    ("harbor", ("liman", "harbor", "harbour", "port")),
    ("site", ("santiye", "construction", "site")),
    ("house", ("ev", "house", "home")),
    ("office", ("ofis", "office")),
    ("city", ("sehir", "kent", "city", "town")),
    ("village", ("koy", "village")),
    ("garden", ("bahce", "garden", "courtyard")),
    ("night", ("gece", "night", "midnight", "nighttime", "nocturnal")),
    ("moonlight", ("dolunay", "moonlight", "moonlit", "moon", "mehtap")),
    ("evening", ("aksam", "evening")),
    ("morning", ("sabah", "morning")),
    ("twilight", ("alacakaranlik", "twilight", "dusk", "sunset")),
    ("dawn", ("safak", "dawn", "sunrise")),
    ("daytime", ("gunduz", "day", "daytime", "daylight", "ogle", "noon", "midday", "afternoon")),
    ("storm", ("firtina", "storm", "stormy", "tempest")),
    ("fog", ("sis", "sisli", "fog", "foggy", "mist", "misty")),
    ("rain", ("yagmur", "yagmurlu", "rain", "rainy")),
)

SOZCUK_KAVRAM: dict[str, str] = {}
for _kavram, _sozcukler in _CEKIRDEK_GRUPLAR:
    for _w in _sozcukler:
        SOZCUK_KAVRAM[_w] = _kavram

# Malzeme ve renk gruplari: tek basina cekirdek nesne sayilmaz; yalniz acik celiski kontrolunde kullanilir.
_MALZEME_GRUPLARI: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("brass", ("pirinc", "brass")),
    ("bronze", ("bronz", "bronze")),
    ("iron", ("demir", "iron")),
    ("gold", ("altin", "gold", "golden")),
    ("silver", ("gumus", "silver")),
    ("wood", ("ahsap", "wood", "wooden", "oak", "timber", "mese")),
    ("stone", ("tas", "stone")),
    ("leather", ("deri", "leather")),
    ("glass", ("cam", "glass")),
    ("wool", ("yun", "wool", "woolen", "woollen")),
    ("linen", ("keten", "linen")),
    ("silk", ("ipek", "silk")),
    ("parchment", ("parsomen", "parchment")),
    ("copper", ("bakir", "copper")),
    ("steel", ("celik", "steel")),
)
_RENK_GRUPLARI: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("black", ("kara", "siyah", "black", "pitch")),
    ("white", ("beyaz", "white")),
    ("red", ("kirmizi", "kizil", "red", "crimson")),
    ("blue", ("mavi", "blue")),
    ("green", ("yesil", "green")),
    ("yellow", ("sari", "yellow")),
    ("orange", ("turuncu", "orange")),
    ("purple", ("mor", "purple")),
    ("brown", ("kahverengi", "brown")),
    ("grey", ("gri", "grey", "gray")),
)
_MALZEME_HARITA: dict[str, str] = {w: k for k, ws in _MALZEME_GRUPLARI for w in ws}
_RENK_HARITA: dict[str, str] = {w: k for k, ws in _RENK_GRUPLARI for w in ws}

_HAYALET_SOZCUKLER = frozenset({"hayalet", "ghost", "phantom"})
_UNVAN_SOZCUKLER = frozenset({
    "kaptan", "captain", "reis", "pasa", "pasha", "usta", "master", "efendi", "bey", "hanim",
    "deli", "kirbac", "genc", "yasli", "kucuk", "buyuk", "solgun",
})
_NITELEYICI_SOZCUKLER = frozenset({
    "a", "an", "the", "and", "or", "of", "in", "on", "at", "to", "for", "from", "by", "with", "into", "onto",
    "over", "under", "through", "bir", "ve", "ile", "icin", "olan", "bu", "su", "o",
    "ringing", "sounding", "calan", "burning", "glowing", "yanan", "flickering", "parlayan", "blazing",
    "barrel", "namlu", "row", "set", "pair", "single", "hand", "held", "handheld", "valveless", "conical",
    "flared", "bell", "hammered", "forged", "dovme", "cast", "heavy", "coarse", "woven", "thick", "thin",
    "long", "short", "tall", "small", "large", "big", "colossal", "massive", "giant", "dev", "devasa",
    "old", "ancient", "aged", "antique", "eski", "yeni", "new", "weathered", "worn", "tattered", "frayed",
    "torn", "yirtik", "wet", "islak", "damp", "dry", "dark", "koyu", "pale", "solgun", "dim", "bright",
    "naval", "war", "savas", "ottoman", "osmanli", "turkish", "century", "period", "three", "masted",
    "gun", "mounted", "shipwright", "kiyamet", "haberlesme", "speaking", "signal", "tarred", "ziftli",
    "wide", "narrow", "open", "closed", "empty", "full", "deep", "high", "low", "fine", "rough",
    "16th", "17th", "18th", "19th", "1670", "58", "man", "woman", "person", "figure", "figur", "adam", "kadin",
    "tube", "pipe", "bolt", "sand", "kum", "alt", "ana", "main", "lower", "upper",
})
_S_KORU = frozenset({"brass", "glass", "moss", "dress", "compass", "pass", "class", "cross", "lens", "gas", "canvas", "seas"})
_TR_EKLER = (
    "larinin", "lerinin", "larindan", "lerinden", "larinda", "lerinde", "lariyla", "leriyle",
    "larini", "lerini", "larin", "lerin", "lari", "leri", "lara", "lere", "larda", "lerde",
    "lardan", "lerden", "lar", "ler",
    "sindan", "sinden", "sundan", "sunden", "sinda", "sinde", "sunda", "sunde",
    "sinin", "sunun", "sini", "sunu", "sina", "sine", "suna", "sune",
    "ndan", "nden", "nda", "nde", "nin", "nun", "ni", "nu", "si", "su",
    "dan", "den", "tan", "ten", "da", "de", "ta", "te", "la", "le", "in", "un",
    "i", "u", "a", "e",
)
_EN_BAS_KES_RE = re.compile(
    r"\b(?:with|under|in|on|by|from|over|into|through|along|against|near|beside|driven\s+by|lit\s+by|mounted\s+on|wearing|holding|featuring)\b",
    re.IGNORECASE,
)


def _tekil_kok(tok: str) -> str:
    """TR ekleri, unsuz yumusamasi ve EN cogul eklerini bilinen sozluk kokune indirger."""
    if not tok:
        return ""
    if tok in SOZCUK_KAVRAM or tok in _MALZEME_HARITA or tok in _RENK_HARITA or tok in _HAYALET_SOZCUKLER:
        return tok
    if len(tok) > 4 and tok.endswith("ies"):
        aday = tok[:-3] + "y"
        if aday in SOZCUK_KAVRAM or aday in _NITELEYICI_SOZCUKLER:
            return aday
    if len(tok) > 4 and tok.endswith("ves"):
        aday = tok[:-3] + "f"
        if aday in SOZCUK_KAVRAM:
            return aday
    if len(tok) > 3 and tok.endswith("es") and tok not in _S_KORU:
        aday = tok[:-2]
        if aday in SOZCUK_KAVRAM or aday in _MALZEME_HARITA or aday in _RENK_HARITA or aday in _NITELEYICI_SOZCUKLER:
            return aday
    if len(tok) > 3 and tok.endswith("s") and tok not in _S_KORU:
        aday = tok[:-1]
        if aday in SOZCUK_KAVRAM or aday in _MALZEME_HARITA or aday in _RENK_HARITA or aday in _NITELEYICI_SOZCUKLER:
            return aday
    # Turkce bilinen ekler + yumusama (p->b, k->g, t->d, c->c)
    for ek in _TR_EKLER:
        if len(tok) > len(ek) + 2 and tok.endswith(ek):
            kok = tok[:-len(ek)]
            if len(kok) < 3 or (len(kok) == 3 and len(ek) == 1):
                continue
            if kok in SOZCUK_KAVRAM or kok in _MALZEME_HARITA or kok in _RENK_HARITA or kok in _NITELEYICI_SOZCUKLER:
                return kok
            if kok[-1] in ("b", "g", "d"):
                sert = kok[:-1] + {"b": "p", "g": "k", "d": "t"}[kok[-1]]
                if sert in SOZCUK_KAVRAM or sert in _MALZEME_HARITA or sert in _RENK_HARITA:
                    return sert
    if len(tok) > 3 and tok.endswith("s") and tok not in _S_KORU:
        return tok[:-1]
    return tok


def _kayit_metinleri(kayit: Any) -> tuple[str, str, str]:
    if isinstance(kayit, dict):
        tr = str(kayit.get("tr") or "").strip()
        desc = _ortak.sureklilik_tarifi(kayit).strip()
        tur = str(kayit.get("tur") or "").strip().lower()
        return tr, desc, tur
    return "", str(kayit or "").strip(), ""


def _oz_metin(oid: str, tr: str, desc: str) -> str:
    """Kimlik ID + kisa TR etiketi + EN tarifin edat oncesi ozne obegi (yan baglam sozcuklerini dislar)."""
    tr_kel = tr.strip().rstrip(".").split()
    tr_oz = tr if len(tr_kel) <= 6 else " ".join(tr_kel[:4])
    en_oz = _EN_BAS_KES_RE.split(desc, maxsplit=1)[0].strip() if desc else ""
    return f"{str(oid).replace('_', ' ')} {tr_oz} {en_oz}".strip()


def _profil_cikar(grup: str, oid: str, tr: str = "", desc: str = "", tur: str = "") -> dict[str, Any]:
    id_tok = [_tekil_kok(w) for w in _kimlik_ad.katla(oid)]
    oz = _oz_metin(oid, tr, desc)
    kat_metin = " ".join(_kimlik_ad.katla(oz))
    tum_tok = [_tekil_kok(w) for w in _kimlik_ad.katla(oz)]

    kavramlar: set[str] = set()
    for ifade, etiket in COKLU_KAVRAMLAR:
        if ifade in kat_metin:
            kavramlar.add(etiket)

    malzemeler: set[str] = set()
    renkler: set[str] = set()
    ozel_adlar: set[str] = set()
    id_ayirici: set[str] = set()

    for w in id_tok:
        if len(w) == 1 or w.isdigit():
            id_ayirici.add(w)

    # Coklu kavramlarda bilesik kavram tekil alt sozcukle yanlis eslesmesin
    top_atla = "gun_deck" in kavramlar or "fuse" in kavramlar or grup == "locations"
    saat_atla = "hourglass" in kavramlar

    for w in tum_tok:
        if w in _MALZEME_HARITA:
            malzemeler.add(_MALZEME_HARITA[w])
        if w in _RENK_HARITA:
            renkler.add(_RENK_HARITA[w])
        if w in SOZCUK_KAVRAM:
            if w == "top" and top_atla:
                continue
            if w == "saat" and saat_atla:
                continue
            kavramlar.add(SOZCUK_KAVRAM[w])

    # ID'deki ozel adlar (sozluk, malzeme, renk, niteleyici, unvan disinda kalan 3+ harfli sozcukler)
    for w in id_tok:
        if (
            len(w) >= 3
            and w not in SOZCUK_KAVRAM
            and w not in _MALZEME_HARITA
            and w not in _RENK_HARITA
            and w not in _NITELEYICI_SOZCUKLER
            and w not in _UNVAN_SOZCUKLER
            and w not in _HAYALET_SOZCUKLER
        ):
            ozel_adlar.add(w)

    # Kisa TR adindaki ozel adlar da karakter/mekan ayiriminda korunur
    tr_tok = [_tekil_kok(w) for w in _kimlik_ad.katla(tr)] if tr and len(tr.split()) <= 5 else []
    if grup in ("characters", "locations"):
        for w in tr_tok:
            if (
                len(w) >= 3
                and w not in SOZCUK_KAVRAM
                and w not in _MALZEME_HARITA
                and w not in _RENK_HARITA
                and w not in _NITELEYICI_SOZCUKLER
                and w not in _UNVAN_SOZCUKLER
                and w not in _HAYALET_SOZCUKLER
            ):
                ozel_adlar.add(w)

    hayalet = bool(_HAYALET_SOZCUKLER & set(tum_tok)) or "ghost_ship" in kavramlar
    if hayalet and "ship" in kavramlar:
        kavramlar.add("ghost_ship")
    # Bilesik / bas isim onceligi: "top fitili" top degil fitildir, "masa saati" masa degil saattir
    if "fuse" in kavramlar:
        kavramlar.discard("cannon")
    if "captain_cabin" in kavramlar:
        kavramlar.discard("captain")
        kavramlar.discard("cabin")
    if "cabin_boy" in kavramlar:
        kavramlar.discard("cabin")
    if "rat" in kavramlar:
        kavramlar.discard("ship")
    if {"clock", "hourglass", "lantern", "candle", "book", "map"} & kavramlar:
        kavramlar.discard("table")
    if {"banner", "horn_trumpet", "cannon", "iron_spike", "hammer", "fuse"} & kavramlar:
        kavramlar.discard("ship")
    # "gun_deck" varsa genel "deck" ile ana guverte karismasin
    if "gun_deck" in kavramlar:
        kavramlar.discard("deck")
    if "main_deck" in kavramlar:
        kavramlar.discard("deck")
    if "open_sea" in kavramlar:
        kavramlar.discard("sea")
    if "storm_night" in kavramlar:
        kavramlar.discard("night")
    if "full_moon" in kavramlar:
        kavramlar.discard("night")
    if "hourglass" in kavramlar:
        kavramlar.discard("clock")

    return {
        "oid": oid,
        "tur": tur,
        "kavramlar": kavramlar,
        "malzemeler": malzemeler,
        "renkler": renkler,
        "ozel_adlar": ozel_adlar,
        "id_ayirici": id_ayirici,
        "hayalet": hayalet,
        "id_tok": set(id_tok),
        "tum_tok": set(tum_tok),
    }


def _tur_catisir(tur_a: str, tur_b: str) -> bool:
    if not tur_a or not tur_b or tur_a == tur_b:
        return False
    if "diger" in (tur_a, tur_b):
        return False
    # donem_esya / silah / arac_gerec arasi eslesmeler (or. cannon_barrels diger/silah vs bronz_toplar silah)
    nesne_uyumlu = {"donem_esya", "arac_gerec", "silah", "urun"}
    if tur_a in nesne_uyumlu and tur_b in nesne_uyumlu:
        return False
    return True


def _kapsama_eslesir_mi(kid: str, kayit: Any, kapsama: Sequence[str]) -> bool:
    if not kapsama:
        return False
    tr_m, en_m, _ = _kayit_metinleri(kayit)
    tr_kel = tr_m.strip().rstrip(".").split()
    tr_oz = tr_m if len(tr_kel) <= 5 else " ".join(tr_kel[-3:])
    en_oz = _EN_BAS_KES_RE.split(en_m, maxsplit=1)[0] if en_m else ""
    birlesik = f"{kid} {str(kid).replace('_', ' ')} {tr_oz} {en_oz}".lower()
    birlesik_kat = " ".join(_kimlik_ad.katla(birlesik))
    for k in kapsama:
        kl = str(k or "").strip().lower()
        if not kl:
            continue
        k_kat = " ".join(_kimlik_ad.katla(kl))
        if " " in kl or "_" in kl:
            if kl in birlesik or (k_kat and k_kat in birlesik_kat):
                return True
        else:
            if re.search(r"\b" + re.escape(kl) + r"(?:s|es|lar|ler)?\b", birlesik) or (
                k_kat and re.search(r"\b" + re.escape(k_kat) + r"(?:s|es|lar|ler)?\b", birlesik_kat)
            ):
                return True
    return False


def _profiller_ayni_varlik_mi(grup: str, a: dict[str, Any], b: dict[str, Any]) -> str:
    """Iki profil ayni varliksa neden metni, degilse ''."""
    if _tur_catisir(a["tur"], b["tur"]):
        return ""
    if a["id_ayirici"] and b["id_ayirici"] and a["id_ayirici"] != b["id_ayirici"]:
        return ""
    if a["hayalet"] != b["hayalet"] and ({"ship", "ghost_ship"} & (a["kavramlar"] | b["kavramlar"])):
        return ""
    # Her iki tarafin da ozel adi varsa ve ortusmuyorsa ayri varliktir (suleyman vs diyavol, galata vs kasimpasa)
    if a["ozel_adlar"] and b["ozel_adlar"] and not (a["ozel_adlar"] & b["ozel_adlar"]):
        return ""
    # Karakterlerde biri benzersiz ozel ada sahipken digerinde o ad yoksa (or. suleyman_reis vs captain) birlestirme
    if grup == "characters" and (a["ozel_adlar"] or b["ozel_adlar"]):
        if not (a["ozel_adlar"] & b["ozel_adlar"]):
            return ""
    # Saat grubunda farkli hava/gok olayi celisiyorsa (dolunay vs firtina) birlestirme
    if grup == "time_of_day":
        celisen_saat = (
            ("storm_night" in a["kavramlar"] and "full_moon" in b["kavramlar"])
            or ("full_moon" in a["kavramlar"] and "storm_night" in b["kavramlar"])
            or ("storm" in a["kavramlar"] and "moonlight" in b["kavramlar"] and "storm" not in b["kavramlar"])
            or ("moonlight" in a["kavramlar"] and "storm" in b["kavramlar"] and "moonlight" not in b["kavramlar"])
        )
        if celisen_saat:
            return ""
    # Mekan grubunda ana guverte vs alt/top guverte ayrimi
    if grup == "locations":
        if ("gun_deck" in a["kavramlar"] and "main_deck" in b["kavramlar"]) or (
            "main_deck" in a["kavramlar"] and "gun_deck" in b["kavramlar"]
        ):
            return ""
    # Ayni malzeme veya renk kategorisinde acik celiski (or. kirmizi sancak vs kara sancak, altin anahtar vs demir anahtar)
    if a["renkler"] and b["renkler"] and not (a["renkler"] & b["renkler"]):
        return ""
    if a["malzemeler"] and b["malzemeler"] and not (a["malzemeler"] & b["malzemeler"]):
        return ""

    # 1) Kanonik kavram eslesmesi (pirinc_boru ~ ringing_trumpet, bronz_toplar ~ cannon_barrels, vb.)
    ortak_kavram = a["kavramlar"] & b["kavramlar"]
    if ortak_kavram:
        # Gemi/kalyon gibi ozel adli nesnelerde (amat_kalyonu) ozel adi olmayan jenerik gemi eslesmesi icin dikkat:
        if "ship" in ortak_kavram and "ghost_ship" not in ortak_kavram:
            if (a["ozel_adlar"] and not b["ozel_adlar"]) or (b["ozel_adlar"] and not a["ozel_adlar"]):
                return ""
        # Mekanlarda ozel yer adi varsa (galata_streets vs stone_street) yalniz yer adi ortusuyorsa esle
        if grup == "locations" and (a["ozel_adlar"] or b["ozel_adlar"]) and not (a["ozel_adlar"] & b["ozel_adlar"]):
            return ""
        # Karakterlerde yalniz unvan ('captain') tek basina eslesmez
        if grup == "characters" and ortak_kavram <= {"captain", "sailor"}:
            return ""
        # Saat grubunda en az saat ailesi veya birlesik kavram tutmali
        if grup == "time_of_day" and ortak_kavram <= {"fog", "rain", "storm"}:
            return ""
        return f"TR/EN kavram eslesmesi ({', '.join(sorted(ortak_kavram))})"

    # 2) Ozel ad tam ortusmesi (karakter/mekan: or. suleyman_reis ~ suleyman_reisin)
    if a["ozel_adlar"] and a["ozel_adlar"] == b["ozel_adlar"]:
        if grup in ("characters", "locations") or (a["id_tok"] & b["id_tok"]):
            return f"ozel ad ortusmesi ({', '.join(sorted(a['ozel_adlar']))})"

    return ""


def eslesen_kimlik(
    grup: str,
    aday_id: str,
    kayitlar: Mapping[str, Any] | None,
    *,
    tr: str = "",
    description: str = "",
    tur: str = "",
    kapsama: Sequence[str] = (),
) -> tuple[str | None, str]:
    """Aday oge ayni gruptaki mevcut bir continuity kimligiyle ayni varliksa (kimlik_id, neden) doner."""
    if not isinstance(kayitlar, Mapping) or not kayitlar:
        return None, ""
    aday_id_s = str(aday_id or "").strip()
    if aday_id_s and aday_id_s in kayitlar:
        return aday_id_s, "birebir kimlik"

    # 0) Mevcut ad/ek/saat normallestirmesi (_kimlik_ad) ve F13 sozlugu (_kimlik)
    es = _kimlik_ad.kayitli_esini_bul(grup, aday_id_s, kayitlar)
    if not es and tr and len(_kimlik_ad.ad_sozcukleri(tr)) <= _kimlik_ad.KISA_AD_SOZCUK:
        es = _kimlik_ad.kayitli_esini_bul(grup, tr, kayitlar)
    if es:
        return es, "ayni ad veya saat dilimi"

    aday_kayit = {"tr": tr, "description": description, **({"tur": tur} if tur else {})}
    for kid, kayit in kayitlar.items():
        if isinstance(kayit, dict) and _kimlik.esles(kid, kayit, aday_id_s, aday_kayit)[0] == "kesin":
            return kid, "TR-EN sozluk eslesmesi"

    # 1) Ortak kanonik kavram + normalize token ortusmesi (SK-7b)
    aday_p = _profil_cikar(grup, aday_id_s, tr=tr, desc=description, tur=str(tur or "").strip().lower())
    for kid, kayit in kayitlar.items():
        k_tr, k_desc, k_tur = _kayit_metinleri(kayit)
        mevcut_p = _profil_cikar(grup, str(kid), tr=k_tr, desc=k_desc, tur=k_tur)
        neden = _profiller_ayni_varlik_mi(grup, aday_p, mevcut_p)
        if neden:
            return str(kid), neden

    # 2) Katalog kapsama anahtarlari (SK-4 _plan_bagla ortak yolu)
    if kapsama:
        for kid, kayit in kayitlar.items():
            if _kapsama_eslesir_mi(str(kid), kayit, kapsama):
                return str(kid), "katalog kapsama eslesmesi"

    return None, ""


def zaten_kayitli_mi(
    grup: str,
    aday_id: str,
    cont: Mapping[str, Any] | None,
    *,
    tr: str = "",
    description: str = "",
    tur: str = "",
    kapsama: Sequence[str] = (),
) -> tuple[str | None, str]:
    """cont[grup] icinde adayin eslendigi mevcut kimligi dondurur."""
    grup_map = (cont or {}).get(grup) if isinstance(cont, Mapping) else None
    if not isinstance(grup_map, Mapping):
        return None, ""
    return eslesen_kimlik(
        grup, aday_id, grup_map, tr=tr, description=description, tur=tur, kapsama=kapsama
    )


def adaylari_tekillestir(
    oneri: Mapping[str, Any] | None,
    cont: Mapping[str, Any] | None,
) -> tuple[dict[str, Any], list[dict[str, str]], list[str]]:
    """Taslak onerisindeki kayitli kimlik kopyalarini (farkli yazim veya TR/EN ceviri) cikarir.
    Birebir ayni kimlik kalir (on yuz zaten mevcut karti ezmez).
    Donus: (yeni_oneri, zaten_kayitli_listesi, uyarilar)."""
    yeni = dict(oneri or {})
    zaten_kayitli: list[dict[str, str]] = []
    uyarilar: list[str] = []
    tr_etiketler = yeni.get("tr_etiketler") if isinstance(yeni.get("tr_etiketler"), dict) else {}
    yeni_tr = {g: dict(v) for g, v in tr_etiketler.items() if isinstance(v, dict)}
    kt = dict(yeni.get("karakter_turleri") or {}) if isinstance(yeni.get("karakter_turleri"), dict) else {}
    nt = dict(yeni.get("nesne_turleri") or {}) if isinstance(yeni.get("nesne_turleri"), dict) else {}
    esleme_haritasi: dict[str, dict[str, str]] = {g: {} for g in GRUPLAR}

    for g in GRUPLAR:
        mevcut_grup = (cont or {}).get(g) if isinstance(cont, Mapping) else {}
        mevcut_grup = dict(mevcut_grup) if isinstance(mevcut_grup, Mapping) else {}
        grup_tr = yeni_tr.get(g) or {}
        kalan: dict[str, Any] = {}
        for oid, tarif in (yeni.get(g) or {}).items():
            if oid in mevcut_grup:
                kalan[oid] = tarif
                continue
            tr_val = str(grup_tr.get(oid) or "").strip()
            tur_val = str((kt if g == "characters" else nt if g == "objects" else {}).get(oid) or "")
            es, neden = eslesen_kimlik(g, oid, mevcut_grup, tr=tr_val, description=str(tarif or ""), tur=tur_val)
            if es:
                esleme_haritasi[g][oid] = es
                zaten_kayitli.append({"grup": g, "aday": oid, "kimlik": es, "neden": neden})
                uyarilar.append(f"{oid}: zaten kayıtlı '{es}' kimliği ile aynı varlık, öneriden çıkarıldı")
                grup_tr.pop(oid, None)
                if g == "characters":
                    kt.pop(oid, None)
                elif g == "objects":
                    nt.pop(oid, None)
            else:
                kalan[oid] = tarif
        yeni[g] = kalan
        if g in yeni_tr:
            if grup_tr:
                yeni_tr[g] = grup_tr
            else:
                yeni_tr.pop(g, None)

    if "tr_etiketler" in yeni:
        if yeni_tr:
            yeni["tr_etiketler"] = yeni_tr
        else:
            yeni.pop("tr_etiketler", None)
    if "karakter_turleri" in yeni:
        yeni["karakter_turleri"] = kt
    if "nesne_turleri" in yeni:
        yeni["nesne_turleri"] = nt

    if isinstance(yeni.get("plan_baglari"), list) and any(esleme_haritasi.values()):
        yeni_baglar = []
        for b in yeni["plan_baglari"]:
            if not isinstance(b, dict):
                continue
            loc = esleme_haritasi["locations"].get(b.get("location", ""), b.get("location", ""))
            zaman = esleme_haritasi["time_of_day"].get(b.get("time", ""), b.get("time", ""))
            kars = list(dict.fromkeys(esleme_haritasi["characters"].get(c, c) for c in (b.get("characters") or [])))
            yeni_baglar.append({**b, "location": loc, "time": zaman, "characters": kars})
        yeni["plan_baglari"] = yeni_baglar

    return yeni, zaten_kayitli, uyarilar


def yeni_onerileri_suz(
    oneriler: Sequence[Mapping[str, Any]] | None,
    cont: Mapping[str, Any] | None,
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """yeni_oneriler listesinden continuity.json'da zaten kayitli olan (TR/EN es anlamlisi dahil) ogeleri cikarir."""
    kalan: list[dict[str, Any]] = []
    zaten_kayitli: list[dict[str, str]] = []
    for o in oneriler or ():
        if not isinstance(o, Mapping):
            continue
        ad = str(o.get("ad") or "").strip()
        tur = str(o.get("tur") or "").strip().lower()
        grup = TUR_GRUP.get(tur)
        aday_id = str(o.get("id_en") or "").strip() or "_".join(_kimlik_ad.katla(ad))
        if grup and aday_id:
            es, neden = zaten_kayitli_mi(
                grup,
                aday_id,
                cont,
                tr=ad,
                description=str(o.get("tarif") or ad),
                tur=str(o.get("alt_tur") or ""),
            )
            if es:
                zaten_kayitli.append({"grup": grup, "aday": ad, "kimlik": es, "neden": neden})
                continue
        kalan.append(dict(o))
    return kalan, zaten_kayitli
