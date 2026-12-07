"""Plan -> continuity.json kimlik baglama (4 grup: characters, location, time, props).

Sifir LLM, %100 belirlenimci esleme. Ozellikle `plan_listesi` kaynakli veya henuz kimliklere
baglanmamis planlarda `kaynak_satir`, `purpose`, `notes_tr`, `action`, `start_state`, `end_state`
ve `niyet` (`soz`, `asil_an`, `baslangic`, `bitis`, `en`) metinlerinden `continuity.json`
kimliklerine esleme yapar.

Kurallar:
- Zaten elle baglanmis dolu alanlar (`location`, `time`, mevcut `characters`/`props`) ezilmez.
- Model basarisiz oldugunda uretilen `taslak` niyet kartlarindaki film-geneli kopya `en` metinleri
  taranmaz (yanlis baglamayi engeller).
- Sinematografi kamera ifadeleri ("kamera yaklasimi", "kameraya hucum", "camera move") fiziksel
  kamera nesnesine baglanmaz; "... yerine" / "instead of ..." ile dislanan yerler baglanmaz.
- Yalniz malzeme/renk sifati ("pirinc", "parsomen", "ahsap") tek basina nesne eslesmesi sayilmaz.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

import _karakter
import _kimlik_ad
import _ortak
import _sahne_bagla
import _sureklilik_kalite

# Genel TR <-> EN film/sinema es anlamli sozcuk gruplari (katlanmis ASCII bicimde).
TR_EN_GRUPLAR: tuple[tuple[str, ...], ...] = (
    # Mekan ve mimari
    ("kule", "tower"),
    ("sokak", "cadde", "street", "alley", "alleyway", "lane", "avenue", "boulevard"),
    ("sehir", "kent", "city", "cityscape", "skyline", "town", "urban"),
    ("tersane", "shipyard", "dockyard", "drydock", "havuz"),
    ("rihtim", "iskele", "wharf", "pier", "dock", "quay"),
    ("guverte", "deck"),
    ("kamara", "kabin", "cabin"),
    ("ambar", "hold"),
    ("orman", "forest", "woods", "woodland"),
    ("deniz", "okyanus", "sea", "ocean"),
    ("mutfak", "kitchen"),
    ("dukkan", "magaza", "shop", "store"),
    ("oda", "room"),
    ("kale", "castle", "fortress"),
    ("saray", "palace"),
    ("kopru", "bridge"),
    ("liman", "harbor", "harbour", "port"),
    ("santiye", "construction", "site"),
    ("ev", "house", "home"),
    ("hastane", "hospital"),
    ("okul", "school"),
    ("koy", "village"),
    ("meydan", "square", "plaza"),
    ("bahce", "garden", "courtyard"),
    ("dag", "mountain"),
    ("magara", "cave"),
    ("ofis", "office"),
    ("koridor", "corridor", "hallway"),
    ("palamar", "halat", "mooring", "rope"),
    ("top", "cannon", "gunport"),
    ("navigasyon", "navigational"),
    # Zaman, isik ve hava
    ("dolunay", "moonlight", "moonlit", "moon", "mehtap"),
    ("gece", "night", "midnight", "nighttime", "nocturnal"),
    ("sabah", "morning"),
    ("aksam", "evening", "aksamustu"),
    ("alacakaranlik", "twilight", "dusk", "sunset", "sundown", "gurup"),
    ("safak", "dawn", "sunrise", "seher", "daybreak", "sunup"),
    ("gunduz", "day", "daytime", "daylight"),
    ("ogle", "oglen", "ogleyin", "noon", "midday", "afternoon", "ikindi"),
    ("sis", "fog", "mist", "haze"),
    ("firtina", "storm", "stormy", "tempest"),
    ("yagmur", "rain", "rainy"),
    ("kar", "snow", "snowy"),
    ("simsek", "lightning"),
    ("bulut", "cloud"),
    ("gunes", "sun", "sunny", "sunlight"),
    # Nesne, tasit ve esya
    ("kalyon", "galleon"),
    ("gemi", "ship", "vessel", "warship"),
    ("tekne", "sandal", "boat"),
    ("kum", "sand"),
    ("saat", "hourglass", "clock", "watch", "timepiece"),
    ("kitap", "book", "tome", "manuscript"),
    ("yasak", "yasakli", "forbidden"),
    ("civi", "spike", "nail"),
    ("cekic", "hammer"),
    ("direk", "mast"),
    ("sancak", "bayrak", "flag", "banner"),
    ("harita", "map", "chart"),
    ("fener", "lamba", "lantern", "lamp"),
    ("mum", "candle"),
    ("boru", "horn", "trumpet"),
    ("fitil", "fuse", "linstock", "slowmatch"),
    ("tavlon", "gundeck"),
    ("mico", "cabinboy"),
    ("araba", "otomobil", "car", "vehicle", "sedan", "automobile"),
    ("kamyon", "truck", "lorry"),
    ("tren", "train", "locomotive"),
    ("ucak", "airplane", "aircraft"),
    ("motosiklet", "motorcycle", "motorbike"),
    ("bisiklet", "bicycle", "bike"),
    ("kilic", "sword"),
    ("bicak", "knife", "dagger"),
    ("silah", "tabanca", "tufek", "gun", "pistol", "rifle", "weapon"),
    ("mektup", "letter"),
    ("anahtar", "key"),
    ("sandik", "chest", "trunk"),
    ("bavul", "valiz", "suitcase", "luggage"),
    ("tablet", "ipad"),
    ("telefon", "smartphone", "phone", "cellphone"),
    ("bilgisayar", "laptop", "computer"),
    ("kamera", "camera"),
    ("fincan", "bardak", "cup", "mug"),
    ("masa", "table", "desk"),
    ("ayna", "mirror"),
    ("pruva", "prow", "bow"),
    # Canlilar ve roller
    ("kedi", "cat", "kitten", "tomcat"),
    ("kopek", "dog", "puppy"),
    ("fare", "sican", "rat", "mouse", "rodent"),
    ("kurtadam", "werewolf"),
    ("kurt", "wolf"),
    ("at", "horse"),
    ("kus", "bird", "crow", "raven"),
    ("marangoz", "carpenter"),
    ("kaptan", "captain"),
    ("mimar", "architect"),
    ("doktor", "doctor"),
    ("polis", "police", "officer"),
    ("cocuk", "boy", "girl", "child"),
    ("cift", "couple"),
    ("aile", "family"),
    ("tayfa", "murettebat", "crew", "sailor"),
)

# Cok sozcuklu birlesik ifadeler -> tekil cekirdek kavram.
COKLU_TERIMLER: tuple[tuple[str, str], ...] = (
    ("kum saati", "hourglass"),
    ("kum saat", "hourglass"),
    ("full moon", "dolunay"),
    ("ay isigi", "moonlight"),
    ("ay isiginda", "moonlight"),
    ("ay isiginin", "moonlight"),
    ("gece yarisi", "midnight"),
    ("gece yarisinda", "midnight"),
    ("zifiri karanlik", "night_darkness"),
    ("gece karanligi", "night_darkness"),
    ("pitch black", "night_darkness"),
    ("pitch dark", "night_darkness"),
    ("total darkness", "night_darkness"),
    ("deep darkness", "night_darkness"),
    ("in the darkness", "night_darkness"),
    ("alaca karanlik", "twilight"),
    ("gun batimi", "sunset"),
    ("gun batiminda", "sunset"),
    ("gun dogumu", "sunrise"),
    ("gun dogumunda", "sunrise"),
    ("tan yeri", "dawn"),
    ("tan vakt", "dawn"),
    ("tan isigi", "dawn"),
    ("gun agarmasi", "dawn"),
    ("ogle vakti", "noon"),
    ("oglen vakti", "noon"),
    ("ogle uzeri", "noon"),
    ("gunduz vakti", "daytime"),
    ("kuru havuz", "drydock"),
    ("alt guverte", "lower_deck"),
    ("lower deck", "lower_deck"),
    ("alt kismi", "lower_deck"),
    ("alt kisim", "lower_deck"),
    ("ana guverte", "main_deck"),
    ("main deck", "main_deck"),
    ("ana direk", "main_mast"),
    ("ana direg", "main_mast"),
    ("main mast", "main_mast"),
    ("tas sokak", "stone_street"),
    ("stone street", "stone_street"),
    ("demir civi", "iron_spike"),
    ("iron spike", "iron_spike"),
    ("bronz top", "bronze_cannon"),
    ("bronze cannon", "bronze_cannon"),
    ("top guverte", "gun_deck"),
    ("gun deck", "gun_deck"),
    ("tavlon top", "gun_deck"),
    ("acik deniz", "open_sea"),
    ("open sea", "open_sea"),
    ("firtina denizi", "open_sea"),
    ("stormy sea", "open_sea"),
    ("akdeniz dalga", "open_sea"),
    ("kara dalga", "open_sea"),
    ("deniz sisi", "open_sea"),
    ("denizde yanan", "open_sea"),
    ("dalgalar arasindan", "open_sea"),
    ("dalgalar uzerinde", "open_sea"),
    ("firtina gece", "storm_night"),
    ("firtinali gece", "storm_night"),
    ("stormy night", "storm_night"),
    ("mavi simsek", "storm_night"),
    ("kiyamet firtina", "storm_night"),
    ("kara sancak", "black_flag"),
    ("siyah sancak", "black_flag"),
    ("black banner", "black_flag"),
    ("black flag", "black_flag"),
    ("pirinc boru", "brass_horn"),
    ("kiyamet boru", "brass_horn"),
    ("brass horn", "brass_horn"),
    ("top fitil", "cannon_fuse"),
    ("yanan fitil", "cannon_fuse"),
    ("burning fuse", "cannon_fuse"),
    ("kaptan kamara", "captain_cabin"),
    ("kaptan kabin", "captain_cabin"),
    ("captain cabin", "captain_cabin"),
    ("akilli telefon", "smartphone"),
    ("cep telefonu", "smartphone"),
    ("dijital kamera", "digital_camera"),
    ("digital camera", "digital_camera"),
    ("fotograf makine", "digital_camera"),
)

_ES_ANLAM: dict[str, frozenset[str]] = {}
for _g in TR_EN_GRUPLAR:
    _kum = frozenset(_g)
    for _w in _g:
        _ES_ANLAM[_w] = _ES_ANLAM.get(_w, frozenset()) | _kum

# Sifat, renk, malzeme, genel dolgu sozcukleri: tek basina kimlik/nesne/mekan kaniti sayilmaz.
GENEL_SOZCUKLER = frozenset({
    "a", "an", "the", "and", "or", "of", "in", "on", "at", "to", "for", "from", "by", "with", "into", "onto",
    "over", "under", "through", "along", "across", "near", "around", "about", "as", "is", "are", "was", "were",
    "be", "been", "being", "has", "have", "had", "that", "this", "these", "those", "its", "his", "her", "their",
    "no", "not", "without", "only", "very", "more", "most", "all", "some", "one", "two", "three", "used",
    "featuring", "showing", "visible", "setting", "scene", "environment", "place", "area", "interior", "exterior",
    "people", "person", "man", "woman", "figure", "old", "young", "aging", "middle", "aged", "lean", "tall",
    "short", "small", "large", "big", "giant", "massive", "colossal", "heavy", "thick", "thin", "fine", "high",
    "low", "deep", "dark", "dim", "dimly", "lit", "light", "bright", "pale", "black", "pitch", "white", "grey",
    "gray", "red", "blue", "green", "gold", "golden", "silver", "bronze", "brass", "iron", "wooden", "wood",
    "oak", "stone", "leather", "parchment", "cloth", "wool", "metal", "forged", "tarred", "wet", "damp", "dry",
    "open", "opened", "closed", "enclosed", "empty", "full", "broken", "torn", "worn", "weathered",
    "modern", "hand", "held", "handheld", "period", "century", "ottoman", "osmanli", "turkish", "war", "savas",
    "bir", "ve", "ile", "icin", "gibi", "olan", "bu", "su", "o", "cok", "az", "daha", "en",
    "iceren", "gosteriyor", "bulunan", "dolu", "birlikte", "kismi", "ortam", "ortami", "sahne", "sahneyi",
    "kullanilan", "tutulan", "elde", "gecen", "olcen", "zaman", "zamani", "ince", "kalin", "agir", "buyuk",
    "kucuk", "dev", "devasa", "uzun", "kisa", "yuksek", "eski", "yeni", "kara", "siyah", "beyaz", "altin",
    "gumus", "pirinc", "demir", "bronz", "ahsap", "tas", "deri", "parsomen", "koyu", "acik", "los", "karanlik",
    "islak", "nemli", "kuru", "solgun", "yasli", "genc", "orta", "kararli", "adam", "kadin", "kisi", "insan",
    "yok", "var", "altinda", "icinde", "ustunde", "boyunca", "dogru", "yavasca", "hizla", "sizan", "gomulu",
    "kapli", "yirtik", "dovme", "varakli", "ciltlenmis", "acir", "acilmis", "sayfa", "sayfasini", "yuzyil",
    "siluet", "silueti", "silhouette", "toplu", "holding", "holds", "17th", "16th", "18th", "19th", "1670", "58",
})

UNVAN_SOZCUKLER = frozenset({
    "kaptan", "captain", "reis", "pasa", "pasha", "usta", "master", "efendi", "bey", "hanim", "bay", "bayan",
    "doktor", "doctor", "profesor", "mimar", "deli", "kirbac", "kara", "genc", "yasli", "kucuk", "buyuk", "solgun",
})

# Sinematografi kamera ifadeleri (_sureklilik_kalite tek kaynagi).
_SINEMATOGRAFI_KAMERA_RE = _sureklilik_kalite._SINEMATOGRAFI_KAMERA_RE

# "... yerine" / "instead of ..." ile acikca dislanan karsilastirma parcalari.
_YERINE_TR_RE = re.compile(r"(?:^|[.,;:]\s*)[^.,;:]{1,45}\byerine\b", re.IGNORECASE)
_YERINE_EN_RE = re.compile(r"\b(?:instead\s+of|rather\s+than)\s+[^.,;:]{1,45}", re.IGNORECASE)

# Karakter ozel adi tespiti: buyuk harfli 2-3 sozcuklu diziler (or. "Suleyman Reis", "Diyavol Pasa").
_OZEL_AD_DIZI_RE = re.compile(r"\b([A-ZÇĞİÖŞÜ][a-zçğıöşüA-ZÇĞİÖŞÜ]+(?:\s+[A-ZÇĞİÖŞÜ][a-zçğıöşüA-ZÇĞİÖŞÜ]+){1,2})\b")
_BUYUK_SOZCUK_RE = re.compile(r"\b([A-ZÇĞİÖŞÜ][a-zçğıöşü]{2,})\b")

# Turkce bilinen ekler (iyelik + hal + cogul birlesimleri dahil, katlanmis ASCII).
_TR_DERIV_EKLER = frozenset({"li", "lu", "siz", "suz", "lik", "luk", "ci", "cu", "in", "un"})
_TR_EKLER = frozenset({
    "", "i", "u", "a", "e", "o", "s", "es", "ed", "ing",
    "in", "un", "nin", "nun", "ni", "nu", "si", "su", "yi", "yu", "ya", "ye",
    "de", "da", "te", "ta", "den", "dan", "ten", "tan",
    "deki", "daki", "teki", "taki", "nde", "nda", "nden", "ndan", "ndeki", "ndaki",
    "inda", "inde", "unda", "unde", "sinda", "sinde", "sunda", "sunde",
    "inin", "unun", "sinin", "sunun", "ini", "unu", "sini", "sunu", "ina", "ine", "una", "une",
    "sina", "sine", "suna", "sune", "indan", "inden", "undan", "unden", "sindan", "sinden",
    "la", "le", "yla", "yle", "li", "lu", "siz", "suz", "lik", "luk", "ci", "cu",
    "ler", "lar", "leri", "lari", "lerin", "larin", "lerini", "larini", "lerde", "larda",
    "lerden", "lardan", "lere", "lara", "leriyle", "lariyla", "lerindeki", "larindaki",
    "lerinde", "larinda", "lerinden", "larindan", "lenen", "lanan", "lenmis", "lanmis",
})

# Hayalet/phantom ayirimi: hayalet gemi normal gemi kimligiyle karismasin.
_HAYALET_RE = re.compile(r"\b(hayalet|ghost|phantom)\b", re.IGNORECASE)

# Acik deniz plani tespiti ve rihtim/guverte/kapali mekan yalitimi (SK-4 / SK-5).
_ACIK_DENIZ_PLAN_RE = re.compile(
    r"\b(?:"
    r"a[cç][iı]k\s+deniz\w*|f[iı]rt[iı]na\s+denizi\w*|open\s+(?:stormy\s+)?sea\b|stormy\s+sea\b|open\s+ocean\b|"
    r"sis\s+duvar[iı]ndan\s+[cç][iı]kan|deniz\s+sisi\s+duvar\w*|denizde\s+yanan\w*|"
    r"(?:kara|dev|akdeniz)\s+dalga\w*|dalgalar\s+(?:[uü]zerinde|aras[iı]ndan)|"
    r"pruva(?:s[iı]n[iı]n)?\s+(?:kameraya\s+)?h[uü]cum\w*|kameray[iı]\s+yutan\s+(?:kara\s+)?pruva\w*"
    r")\b",
    re.IGNORECASE,
)
_YERLESIK_MEKAN_PLAN_RE = re.compile(
    r"\b(?:"
    r"g[uü]verte(?:de|ye|sine|sinde)|ana\s+g[uü]verte\w*|alt\s+g[uü]verte\w*|top\s+g[uü]verte\w*|tavlon\w*|"
    r"on\s+the\s+deck|main\s+deck|lower\s+deck|gun\s+deck|"
    r"kamara(?:da|s[iı]nda)|in\s+the\s+cabin|captain'?s?\s+cabin|"
    r"ambar(?:da|a|d[aı])|in\s+the\s+hold|"
    r"r[iı]ht[iı]m(?:da|a|d[aı])|tersane\s+r[iı]ht[iı]m\w*|iskele(?:de|\s+tahtas\w*)|"
    r"on\s+the\s+(?:wharf|quay|pier)|at\s+the\s+(?:wharf|quay|shipyard)|"
    r"galata\s+(?:ta[sş]\s+)?sokak\w*|ta[sş]\s+sokak\w*"
    r")\b",
    re.IGNORECASE,
)
_ACIK_DENIZ_MEKAN_RE = re.compile(
    r"\b(?:acik\s+deniz|a[cç][iı]k\s+deniz|firtina\s+denizi|f[iı]rt[iı]na\s+denizi|"
    r"open\s+(?:stormy\s+)?sea|stormy\s+sea|open\s+ocean|high\s+seas|mediterranean\s+sea)\b",
    re.IGNORECASE,
)
_RIHTIM_GUV_KAPALI_RE = re.compile(
    r"\b(?:"
    r"shipyard|wharf|quay|pier|dock|r[iı]ht[iı]m\w*|tersane\w*|iskele\w*|"
    r"deck|g[uü]verte\w*|cabin|kamara\w*|hold|ambar\w*|"
    r"street|sokak\w*|alley|galata|tower|kule\w*|room|oda\w*|interior|office|kitchen"
    r")\b",
    re.IGNORECASE,
)


def acik_deniz_plani_mi(metin: str) -> bool:
    """Plan metni acik deniz/firtina denizi dis cekimi mi? (Guverte/rihtim/kamara/ambar planlarini dislar.)"""
    temiz = yerine_temizle(str(metin or ""))
    if not temiz.strip():
        return False
    if _YERLESIK_MEKAN_PLAN_RE.search(temiz):
        return False
    return bool(_ACIK_DENIZ_PLAN_RE.search(temiz))


def rihtim_veya_guverte_mekani_mi(lid: str, kayit: Any) -> bool:
    """Mekan kaydi acik deniz degil de rihtim, tersane, guverte, kamara, ambar veya sehir mekaniysa True."""
    tr_m, en_m = _kayit_metni(kayit)
    birlesik = f"{str(lid or '').replace('_', ' ')} {tr_m} {en_m}"
    if _ACIK_DENIZ_MEKAN_RE.search(birlesik):
        return False
    return bool(_RIHTIM_GUV_KAPALI_RE.search(birlesik))

# Birbiriyle celisen saat dilimleri (or. alacakaranlik/gunduz planina derin gece baglanmasin).
_SAAT_CELISKI: dict[str, tuple[str, ...]] = {
    "gece": ("alacakaranlik", "twilight", "dusk", "sunset", "gunduz", "daytime", "sabah", "morning", "ogle", "oglen", "noon", "safak", "dawn", "sunrise"),
    "gunduz": ("gece", "night", "midnight", "dolunay", "moonlight", "mehtap", "alacakaranlik", "twilight", "dusk", "sunset"),
    "sabah": ("gece", "night", "midnight", "dolunay", "moonlight", "aksam", "evening", "alacakaranlik", "dusk", "sunset"),
    "safak": ("gece", "night", "midnight", "gunduz", "daytime", "ogle", "oglen", "noon", "aksam", "evening", "sunset"),
    "aksam": ("sabah", "morning", "safak", "dawn", "sunrise", "gunduz", "daytime", "ogle", "oglen", "noon"),
    "alacakaranlik": ("gunduz", "daytime", "ogle", "oglen", "noon", "sabah", "morning", "safak", "dawn", "sunrise"),
}

_SAAT_AILELERI: dict[str, tuple[str, ...]] = {
    "gece": ("gece", "night", "midnight", "nighttime", "nocturnal", "dolunay", "moonlight", "moonlit", "moon", "mehtap", "night_darkness"),
    "safak": ("safak", "dawn", "sunrise", "seher", "daybreak", "sunup"),
    "alacakaranlik": ("alacakaranlik", "twilight", "dusk", "sunset", "sundown", "gurup"),
    "aksam": ("aksam", "evening", "aksamustu"),
    "sabah": ("sabah", "morning"),
    "gunduz": ("gunduz", "day", "daytime", "daylight", "ogle", "oglen", "ogleyin", "noon", "midday", "afternoon", "ikindi"),
}
_SAAT_SOZCUK_KUMESI = frozenset(w for grup in _SAAT_AILELERI.values() for w in grup)

_KARANLIK_SAAT_ACIK_RE = re.compile(
    r"\b(?:"
    r"karanl[iı]kta|karanl[iı][gğ][iı]n\w*|karanl[iı][gğ]a|"
    r"(?:zifiri|gece|tam|derin|koyu)\s+karanl[iı][kğ]\w*|"
    r"(?:hava|ortam|etraf|d[iı][sş]ar[iı]s[iı]|g[oö]k(?:y[uü]z[uü])?)\s+karanl[iı]k|"
    r"karanl[iı]k\s+(?:gece\w*|g[oö]k\w*|[cç][oö]k\w*|bast[iı]r\w*|basar\w*|kapla\w*|sar\w*)|"
    r"in\s+(?:the\s+)?(?:total\s+|deep\s+|pitch\s+)?darkness|total\s+darkness|"
    r"pitch[- ]?(?:black|dark)|darkness"
    r")\b",
    re.IGNORECASE,
)
_TAN_TURKCE_RE = re.compile(
    r"\b(?:tan\s+(?:yer\w*|vakt\w*|[iıİI][sş][iıİI][gğ]\w*|s[oö]k\w*|a[gğ]ar\w*|alaca\w*)|tanda)\b",
    re.IGNORECASE,
)


def _karanlik_saat_kaniti(metin: str) -> bool:
    """'karanlikta', 'zifiri karanlik', 'darkness' gibi acik saat kanitlarini yakalar;
    'karanlik suya', 'karanlik sessiz dalga' gibi fiziksel sifat kullanimlarini dislar (PV-5)."""
    s = str(metin or "")
    return bool(s) and bool(_KARANLIK_SAAT_ACIK_RE.search(s))


def _saat_dilimi_coz(tid: str, tr_metin: str, en_metin: str, id_soz: list[str], tum_soz: list[str], t_kavram: set[str]) -> str:
    dilim = _kimlik_ad.saat_dilimi(tid) or _kimlik_ad.saat_dilimi(tr_metin) or _kimlik_ad.saat_dilimi(en_metin)
    if dilim:
        return dilim
    for ana, uyeler in _SAAT_AILELERI.items():
        if any(k in t_kavram for k in uyeler) or any(_token_var(u, id_soz) for u in uyeler):
            return ana
    for ana, uyeler in _SAAT_AILELERI.items():
        if any(_token_var(u, tum_soz) for u in uyeler):
            return ana
    return ""


def _aile_kaniti(dilim: str, tokenler: list[str], kavramlar: set[str], tam: str) -> bool:
    uyeler = _SAAT_AILELERI.get(dilim, ())
    if any(u in kavramlar for u in uyeler):
        return True
    if any(_token_var(u, tokenler) for u in uyeler):
        return True
    if dilim == "gece" and _karanlik_saat_kaniti(tam):
        return True
    if dilim == "safak" and _TAN_TURKCE_RE.search(tam or ""):
        return True
    return False


def sinematografi_kamera_temizle(metin: str) -> str:
    """Sinematografi kamera ifadelerini ('kamera yaklasimi', 'kameraya hucum' vb.) metinden cikarir."""
    return _sureklilik_kalite.sinematografi_kamera_temizle(metin)


def yerine_temizle(metin: str) -> str:
    """'... yerine' / 'instead of ...' ile acikca dislanan parcalari metinden cikarir."""
    s = _YERINE_TR_RE.sub(" ", str(metin or ""))
    return _YERINE_EN_RE.sub(" ", s)


def _taslak_niyet_mi(kart: Any) -> bool:
    """oto._taslak_niyet_mi ile ayni kural: fallback taslak kartiysa True."""
    if not isinstance(kart, dict):
        return False
    if kart.get("durum") == "taslak":
        return True
    kaynak = kart.get("kaynak")
    if isinstance(kaynak, dict) and kaynak:
        if kaynak.get("plan_turu") == "taslak":
            return True
        degerler = [v for v in kaynak.values() if v]
        return bool(degerler) and all(v == "taslak" for v in degerler)
    return False


def _tr_sozcuk_es(kok: str, tok: str) -> bool:
    """Katlanmis iki sozcuk eslesir mi? Turkce ek, unsuz yumusamasi (p->b, k->g, t->d) ve Ingilizce cogul."""
    if not kok or not tok:
        return False
    if kok == tok or _kimlik_ad.sozcuk_es(kok, tok):
        return True
    if kok in _ES_ANLAM and tok in _ES_ANLAM[kok]:
        return True
    # Kok -> tok (ekli bicim); 3 harfli koklerde turetim/iyelik cakismasini ('alt'~'altin', 'top'~'toplu') onle
    if len(kok) >= 3 and tok.startswith(kok):
        ek = tok[len(kok):]
        if ek in _TR_EKLER and (len(kok) >= 4 or (len(ek) >= 2 and ek not in _TR_DERIV_EKLER)):
            return True
    if len(tok) >= 3 and kok.startswith(tok):
        ek = kok[len(tok):]
        if ek in _TR_EKLER and (len(tok) >= 4 or (len(ek) >= 2 and ek not in _TR_DERIV_EKLER)):
            return True
    # Turkce unsuz yumusamasi: kitap -> kitabin/kitabi, direk -> direge, kopek -> kopegi
    for k, t in ((kok, tok), (tok, kok)):
        if len(k) >= 4 and k[-1] in ("p", "k", "t"):
            yumusak = k[:-1] + {"p": "b", "k": "g", "t": "d"}[k[-1]]
            if t.startswith(yumusak) and t[len(yumusak):] in _TR_EKLER:
                return True
    # Ingilizce -ies/-ves cogul
    for k, t in ((kok, tok), (tok, kok)):
        if len(k) >= 4 and k.endswith("y") and t == k[:-1] + "ies":
            return True
        if len(k) >= 4 and k.endswith("f") and t == k[:-1] + "ves":
            return True
    return False


def _genislet_kavramlar(metin: str) -> set[str]:
    """Metindeki cok sozcuklu birlesik terimlerden cikan cekirdek kavramlar."""
    kat = " ".join(_kimlik_ad.katla(metin))
    kavramlar: set[str] = set()
    for ifade, etiket in COKLU_TERIMLER:
        if ifade in kat:
            kavramlar.add(etiket)
    return kavramlar


def _token_listesi(metin: str) -> list[str]:
    return _kimlik_ad.katla(metin)


def _token_var(kok: str, tokenler: list[str]) -> bool:
    """Kok (veya onun TR-EN es anlamlilarindan biri) token listesinde geciyor mu?"""
    adaylar = {kok} | set(_ES_ANLAM.get(kok, ()))
    return any(_tr_sozcuk_es(a, t) for a in adaylar for t in tokenler)


def _ifade_geciyor(ifade_sozcukleri: list[str], tokenler: list[str]) -> bool:
    """Cok sozcuklu adin tum sozcukleri metinde sirayla (en fazla 1 ara sozcukle) geciyor mu?"""
    if not ifade_sozcukleri:
        return False
    if len(ifade_sozcukleri) == 1:
        return any(_tr_sozcuk_es(ifade_sozcukleri[0], t) for t in tokenler)
    for i in range(len(tokenler)):
        if not _tr_sozcuk_es(ifade_sozcukleri[0], tokenler[i]):
            continue
        pos = i + 1
        ok = True
        for hedef in ifade_sozcukleri[1:]:
            bulundu = False
            for j in range(pos, min(len(tokenler), pos + 2)):
                if _tr_sozcuk_es(hedef, tokenler[j]):
                    pos = j + 1
                    bulundu = True
                    break
            if not bulundu:
                ok = False
                break
        if ok:
            return True
    return False


def _ozel_ad_adaylari(metin: str) -> list[str]:
    """Bir TR/EN aciklama metninden buyuk harfli ozel ad obeklerini cikarir."""
    out: list[str] = []
    for m in _OZEL_AD_DIZI_RE.finditer(str(metin or "")):
        parca = m.group(1).strip()
        soz = _kimlik_ad.ad_sozcukleri(parca)
        if len(soz) >= 2 and not all(w in GENEL_SOZCUKLER for w in soz):
            out.append(parca)
    return list(dict.fromkeys(out))


def _tekil_ozel_yer_adlari(metin: str) -> set[str]:
    """Cumle ortasinda buyuk harfle gecen ozel yer/varlik adlari (or. Galata, Kasimpasa, Marmara)."""
    out: set[str] = set()
    s = str(metin or "")
    for m in _BUYUK_SOZCUK_RE.finditer(s):
        onceki = s[:m.start()].rstrip()
        cumle_basi = not onceki or onceki[-1] in ".!?:"
        kat = _kimlik_ad.katla(m.group(1))
        if not kat:
            continue
        w = kat[0]
        if w in GENEL_SOZCUKLER or w in UNVAN_SOZCUKLER:
            continue
        if any(_tr_sozcuk_es(k, w) for k in _ES_ANLAM):
            continue
        if not cumle_basi:
            out.add(w)
    return out


def plan_metinleri(shot: dict[str, Any]) -> dict[str, Any]:
    """Planin guvenilir metin alanlarini (taslak dump haric) toplar."""
    s = shot if isinstance(shot, dict) else {}
    niyet = s.get("niyet") if isinstance(s.get("niyet"), dict) else {}
    taslak = _taslak_niyet_mi(niyet)
    urettigi = set(s.get("niyet_urettigi") or [])

    kaynak_satir = str(s.get("kaynak_satir") or "").strip()
    # Satir basindaki "1. sc01_sh01 (Revize) · " onekini sade metin icin temizle
    kaynak_temiz = re.sub(r"^\s*\d+\.\s*`?sc\d+_sh\w+`?\s*(?:\([^)]*\))?\s*[·\-]\s*", "", kaynak_satir)
    purpose = re.sub(r"^\s*\d+\.\s*", "", str(s.get("purpose") or "")).strip()
    notes_tr = str(s.get("notes_tr") or "").strip()
    action = str(s.get("action") or "").strip()

    tr_parcalar = [
        kaynak_temiz,
        purpose,
        notes_tr,
        action,
        str(niyet.get("soz") or "").strip(),
        str(niyet.get("asil_an") or "").strip(),
        str(niyet.get("baslangic") or "").strip(),
        str(niyet.get("bitis") or "").strip(),
    ]

    en_parcalar: list[str] = []
    if not taslak or "start_state" not in urettigi:
        en_parcalar.append(str(s.get("start_state") or "").strip())
    if not taslak or "end_state" not in urettigi:
        en_parcalar.append(str(s.get("end_state") or "").strip())
    if not taslak or "end_prompt" not in urettigi:
        en_parcalar.append(str(s.get("end_prompt") or "").strip())
    if not taslak and isinstance(niyet.get("en"), dict):
        for k, v in niyet["en"].items():
            if k not in ("camera_size", "camera_angle", "camera_move", "ses") and isinstance(v, str) and v.strip():
                en_parcalar.append(v.strip())

    tr_ham = " . ".join(dict.fromkeys(p for p in tr_parcalar if p))
    en_ham = " . ".join(dict.fromkeys(p for p in en_parcalar if p))
    tam_ham = " . ".join(p for p in (tr_ham, en_ham) if p)
    tam_temiz = yerine_temizle(tam_ham)
    tam_kamera_temiz = sinematografi_kamera_temizle(tam_temiz)
    return {
        "tr": tr_ham,
        "en": en_ham,
        "tam": tam_temiz,
        "tam_kamera_temiz": tam_kamera_temiz,
        "tokenler": _token_listesi(tam_temiz),
        "tokenler_kamera_temiz": _token_listesi(tam_kamera_temiz),
        "kavramlar": _genislet_kavramlar(tam_temiz),
        "kavramlar_kamera_temiz": _genislet_kavramlar(tam_kamera_temiz),
    }


def _kayit_metni(kayit: Any) -> tuple[str, str]:
    if isinstance(kayit, dict):
        return str(kayit.get("tr") or "").strip(), _ortak.sureklilik_tarifi(kayit).strip()
    return "", str(kayit or "").strip()


def _karakter_esles(metin_bilgi: dict[str, Any], characters: dict[str, Any]) -> list[str]:
    """Plan metninden kayitli karakter kimliklerini esler."""
    if not characters:
        return []
    tokenler = metin_bilgi["tokenler"]
    tam = metin_bilgi["tam"]
    if not tokenler:
        return []

    # Tum karakterler arasinda benzersiz ozel ad sozcuklerini cikar
    kar_id_sozcuk: dict[str, list[str]] = {
        cid: [w for w in _kimlik_ad.ad_sozcukleri(cid) if w not in GENEL_SOZCUKLER]
        for cid in characters
    }
    sozcuk_sayaci: dict[str, int] = {}
    for ws in kar_id_sozcuk.values():
        for w in set(ws):
            sozcuk_sayaci[w] = sozcuk_sayaci.get(w, 0) + 1

    # _sahne_bagla yardimcisini da sahne benzeri yapida yeniden kullan
    sahne_benzeri = {"baslik": "", "ozet": metin_bilgi["tr"], "olay": metin_bilgi["en"], "replik": []}
    sahne_bagli = set(_sahne_bagla.metinde_gecen_karakterler(sahne_benzeri, characters))

    eslesen: list[str] = []
    for cid, kayit in characters.items():
        if cid in sahne_bagli:
            eslesen.append(cid)
            continue
        tr_metin, en_metin = _kayit_metni(kayit)
        tur = str(kayit.get("tur") or "") if isinstance(kayit, dict) else ""

        # 1) Cok sozcuklu kimlik adi (or. deli_marangoz -> "Deli Marangoz", suleyman_reis -> "Suleyman Reis")
        id_soz = _kimlik_ad.ad_sozcukleri(cid)
        if len(id_soz) >= 2 and _ifade_geciyor(id_soz, tokenler):
            eslesen.append(cid)
            continue

        # 2) TR etiketinden cikarilan ozel ad obekleri (or. "... Suleyman Reis.", "... Diyavol Pasa.")
        ad_adaylari = _ozel_ad_adaylari(tr_metin) + _ozel_ad_adaylari(en_metin)
        if tr_metin and len(_kimlik_ad.ad_sozcukleri(tr_metin)) <= _kimlik_ad.KISA_AD_SOZCUK:
            ad_adaylari.insert(0, tr_metin)
        if any(len(ws := _kimlik_ad.ad_sozcukleri(ad)) >= 2 and _ifade_geciyor(ws, tokenler) for ad in ad_adaylari):
            eslesen.append(cid)
            continue

        # 3) Benzersiz ozel ad parcasi (unvan olmayan, baska karakterde gecmeyen, en az 4 harf)
        ozel_parcalar = [
            w for w in kar_id_sozcuk[cid]
            if len(w) >= 4 and w not in UNVAN_SOZCUKLER and w not in _ES_ANLAM and sozcuk_sayaci.get(w, 0) == 1
        ]
        if ozel_parcalar and any(_tr_sozcuk_es(w, t) for w in ozel_parcalar for t in tokenler):
            eslesen.append(cid)
            continue

        # 3b) Betimleyici figur kimligi (or. tekinsiz_gozlu_figur -> "... golgeli figurun gozlerine ... tekinsiz")
        if "figur" in id_soz or "figure" in id_soz:
            if any(_tr_sozcuk_es("figur", t) or _tr_sozcuk_es("figure", t) for t in tokenler):
                diger = [w for w in id_soz if w not in ("figur", "figure") and w not in GENEL_SOZCUKLER]
                if not diger or any(_tr_sozcuk_es(w, t) for w in diger for t in tokenler):
                    eslesen.append(cid)
                    continue

        # 4) Hayvan veya yaratik karakterde tur adi (or. small_dog / kedi / kurtadam / kara_fareler)
        if tur in ("hayvan", "yaratik"):
            hayvan_kokleri = [w for w in id_soz if w not in GENEL_SOZCUKLER and w not in UNVAN_SOZCUKLER]
            if hayvan_kokleri and all(_token_var(w, tokenler) for w in hayvan_kokleri):
                if not (_HAYALET_RE.search(tam) and "hayalet" in hayvan_kokleri):
                    eslesen.append(cid)
                    continue
    return eslesen


def _mekan_esles(metin_bilgi: dict[str, Any], locations: dict[str, Any]) -> str:
    """Plan metninden en guclu tekil mekan kimligini secer; esik altindaysa ''."""
    if not locations:
        return ""
    tokenler = metin_bilgi["tokenler"]
    kavramlar = metin_bilgi["kavramlar"]
    tam = str(metin_bilgi.get("tam") or "")
    if not tokenler:
        return ""

    acik_deniz_mi = acik_deniz_plani_mi(tam)
    en_iyi_id, en_iyi_puan = "", 0.0
    for lid, kayit in locations.items():
        if acik_deniz_mi and rihtim_veya_guverte_mekani_mi(lid, kayit):
            continue
        tr_metin, en_metin = _kayit_metni(kayit)
        kaynak = f"{lid.replace('_', ' ')} {tr_metin} {en_metin}"
        loc_kavram = _genislet_kavramlar(kaynak)
        id_soz = [w for w in _kimlik_ad.ad_sozcukleri(lid) if w not in GENEL_SOZCUKLER]
        ozel_yer = _tekil_ozel_yer_adlari(tr_metin) | _tekil_ozel_yer_adlari(en_metin)
        # Kimlik icindeki ozel yer adlari (or. galata, kasimpasa)
        for w in id_soz:
            if w not in _ES_ANLAM and len(w) >= 4:
                ozel_yer.add(w)

        puan = 0.0

        # 0) Acik deniz plani -> acik_deniz / open_sea mekanina guclu eslesme
        if acik_deniz_mi and ("open_sea" in loc_kavram or _ACIK_DENIZ_MEKAN_RE.search(kaynak)):
            puan += 6.5

        # 1) Ozel yer adi eslesmesi (or. Galata, Kasimpasa, Marmara)
        for y in ozel_yer:
            if any(_tr_sozcuk_es(y, t) for t in tokenler):
                puan += 6.0

        # 2) Birlesik mekan kavramlari (or. captain_cabin, lower_deck, gun_deck, open_sea, main_deck, stone_street, drydock)
        ortak_kavram = kavramlar & loc_kavram
        for k in ortak_kavram:
            puan += 6.0 if k in ("gun_deck", "open_sea") else (
                5.0 if k in ("captain_cabin", "lower_deck", "main_deck", "stone_street", "drydock") else 3.5
            )

        # 3) Kimlik sozcukleri (or. shipyard + wharf, galleon + deck, captain + cabin, ship + hold)
        # "ship" / "galleon" tek basina mekani ayirt etmez (hem galleon_deck hem ship_hold'da gecer)
        ayirt_edici_id = [w for w in id_soz if w not in ("ship", "galleon", "gemi", "kalyon")]
        id_hit = 0
        for w in ayirt_edici_id:
            # "hold" fiil haliyle ("holding", "holds") karismasin; yalniz isim ("hold", "ambar")
            if w == "hold":
                if any(t == "hold" or _tr_sozcuk_es("ambar", t) for t in tokenler):
                    puan += 4.0
                    id_hit += 1
                continue
            if _token_var(w, tokenler):
                # "captain" tek basina kaptan karakteri olabilir; cabin/kamara/kabin/harita/masa/lamba varsa mekan guclenir
                if w in ("captain", "kaptan"):
                    if any(_token_var(x, tokenler) for x in ("cabin", "kamara", "kabin", "harita", "masa", "navigasyon", "lamba")):
                        puan += 3.2
                        id_hit += 1
                else:
                    puan += 3.5
                    id_hit += 1
        if len(ayirt_edici_id) >= 2 and id_hit == len(ayirt_edici_id):
            puan += 2.0

        # 4) TR + EN aciklamadaki somut mekan sozcukleri (gemi/deniz gibi genel cevre kelimeleri tek basina eslesmez)
        acik_soz = {
            w for w in _kimlik_ad.ad_sozcukleri(f"{tr_metin} {en_metin}")
            if w not in GENEL_SOZCUKLER
            and w not in ("ship", "galleon", "gemi", "kalyon", "captain", "kaptan", "sea", "deniz", "water", "su")
            and len(w) >= 3
        }
        ek_hit = 0
        for w in acik_soz:
            if _token_var(w, tokenler):
                ek_hit += 1
        puan += min(4.5, ek_hit * 1.1)

        # 5) Alt guverte / top guvertesi vs ana guverte ayirimi:
        if "gun_deck" in kavramlar:
            if "gun_deck" in loc_kavram or any(w in id_soz for w in ("tavlon", "gundeck")):
                puan += 5.5
        if "lower_deck" in kavramlar or any(_tr_sozcuk_es("ambar", t) for t in tokenler):
            if "gun_deck" in kavramlar and ("gun_deck" in loc_kavram or "top" in id_soz):
                puan += 5.5
            elif "hold" in id_soz or "lower_deck" in loc_kavram:
                puan += 4.5
            elif "deck" in id_soz and "lower" not in id_soz and "lower_deck" not in loc_kavram and "gun_deck" not in loc_kavram:
                puan -= 4.0

        if puan > en_iyi_puan:
            en_iyi_puan = puan
            en_iyi_id = lid

    return en_iyi_id if en_iyi_puan >= 3.0 else ""


def _saat_esles(metin_bilgi: dict[str, Any], time_of_day: dict[str, Any]) -> str:
    """Plan veya sahne metninden en guclu tekil isik/saat kimligini secer; esik altindaysa ''."""
    if not time_of_day:
        return ""
    tokenler = metin_bilgi["tokenler"]
    kavramlar = metin_bilgi["kavramlar"]
    tam = str(metin_bilgi.get("tam") or "")
    if not tokenler:
        return ""

    en_iyi_id, en_iyi_puan = "", 0.0
    for tid, kayit in time_of_day.items():
        tr_metin, en_metin = _kayit_metni(kayit)
        kaynak = f"{tid.replace('_', ' ')} {tr_metin} {en_metin}"
        t_kavram = _genislet_kavramlar(kaynak)
        id_soz = [w for w in _kimlik_ad.ad_sozcukleri(tid) if w not in GENEL_SOZCUKLER]
        tum_soz = [w for w in _kimlik_ad.ad_sozcukleri(kaynak) if w not in GENEL_SOZCUKLER and len(w) >= 3]

        # Saat dilimi celiskisi kontrolu (or. alacakaranlik planina gece baglama)
        dilim = _saat_dilimi_coz(tid, tr_metin, en_metin, id_soz, tum_soz, t_kavram)
        if dilim:
            celiski_var = any(_token_var(c, tokenler) or c in kavramlar for c in _SAAT_CELISKI.get(dilim, ()))
            if celiski_var and not _aile_kaniti(dilim, tokenler, kavramlar, tam):
                continue

        puan = 0.0
        # 1) Birlesik saat/isik kavramlari (dolunay/full moon, ay isigi/moonlight, gece yarisi/midnight, gun batimi vb.)
        for k in (kavramlar & t_kavram):
            puan += 5.5

        # 2) Kimlik adi sozcukleri (or. moonlight, dolunay, night, dawn, evening)
        for w in id_soz:
            if _token_var(w, tokenler) or w in kavramlar:
                puan += 4.0

        # 3) Belirgin isik/hava sozcukleri (dolunay, ay isigi, mehtap, gece, sabah, aksam, alacakaranlik, safak, gunduz, oglen)
        for w in set(tum_soz):
            if w in id_soz:
                continue
            if w in _SAAT_SOZCUK_KUMESI:
                if _token_var(w, tokenler) or w in kavramlar:
                    puan += 3.5
            elif w in ("sis", "fog", "mist", "firtina", "storm", "yagmur", "rain", "kar", "snow", "bulut", "cloud"):
                if _token_var(w, tokenler):
                    puan += 1.2

        # 4) Ayni saat ailesi esanlamlilari (or. tekil gece kartina dolunay/ay isigi/mehtap/karanlikta; gunduz kartina oglen)
        if puan < 3.0 and dilim and _aile_kaniti(dilim, tokenler, kavramlar, tam):
            puan += 3.2

        if puan > en_iyi_puan:
            en_iyi_puan = puan
            en_iyi_id = tid

    # Tek basina "sis" (1.2) yetmez; en az gece/dolunay/saat dilimi (>= 3.0) gerekir.
    return en_iyi_id if en_iyi_puan >= 3.0 else ""


def _nesne_esles(metin_bilgi: dict[str, Any], objects: dict[str, Any], *, tarihsel: bool = False) -> list[str]:
    """Plan metninden kayitli nesne kimliklerini esler. Malzeme sifati tek basina yetmez."""
    if not objects:
        return []
    tokenler = metin_bilgi["tokenler_kamera_temiz"]
    kavramlar = metin_bilgi["kavramlar_kamera_temiz"]
    tam = metin_bilgi["tam_kamera_temiz"]
    if not tokenler:
        return []

    plan_hayalet = bool(_HAYALET_RE.search(tam))
    acik_modern = _sureklilik_kalite.acik_modern_cihaz_geciyor_mu(tam) if tarihsel else False
    eslesen: list[str] = []
    for oid, kayit in objects.items():
        tr_metin, en_metin = _kayit_metni(kayit)
        if tarihsel and _sureklilik_kalite.modern_nesne_mi(oid, en_metin, tr_metin) and not acik_modern:
            continue
        kaynak = f"{oid.replace('_', ' ')} {tr_metin} {en_metin}"
        obj_kavram = _genislet_kavramlar(kaynak)
        id_soz = [w for w in _kimlik_ad.ad_sozcukleri(oid) if w not in GENEL_SOZCUKLER]
        obj_hayalet = bool(_HAYALET_RE.search(kaynak))

        # Hayalet gemi plani, hayalet olmayan kara kalyona (AMAT) baglanmaz.
        gemi_nesnesi = any(_token_var(g, id_soz) for g in ("galleon", "kalyon", "ship", "gemi"))
        if gemi_nesnesi and plan_hayalet and not obj_hayalet:
            # Planda acikca nesnenin ozel adi (or. AMAT) gecmiyorsa atla
            ozel_gemi_adi = [w for w in id_soz if w not in _ES_ANLAM and len(w) >= 3]
            if not (ozel_gemi_adi and any(_tr_sozcuk_es(w, t) for w in ozel_gemi_adi for t in tokenler)):
                continue

        # 1) Birlesik nesne kavrami (or. hourglass / kum saati, iron_spike / demir civi, bronze_cannon / bronz toplar vb.)
        cekirdek_kavram = {
            k for k in obj_kavram
            if k in ("hourglass", "iron_spike", "digital_camera", "smartphone", "bronze_cannon", "black_flag", "brass_horn", "cannon_fuse")
        }
        if cekirdek_kavram:
            if kavramlar & cekirdek_kavram:
                eslesen.append(oid)
                continue
            # smartphone_or_camera icin yalniz gercek cihaz sozcukleri (sinematografi kamerasi haric)
            if cekirdek_kavram & {"digital_camera", "smartphone"}:
                if any(_token_var(c, tokenler) for c in ("smartphone", "telefon", "phone", "cellphone", "ipad")):
                    eslesen.append(oid)
                continue

        # 1b) Hayalet kalyon / hayalet gemi: hem plan hem nesne hayaletse ve gemi/kalyon geciyorsa esle
        if obj_hayalet and gemi_nesnesi:
            if plan_hayalet and any(_token_var(g, tokenler) for g in ("kalyon", "galleon", "gemi", "ship")):
                eslesen.append(oid)
            continue

        # 2) Nesnenin ozel adi (or. AMAT -> galleon_amat)
        ozel_id = [w for w in id_soz if w not in _ES_ANLAM and len(w) >= 3]
        if ozel_id and any(_tr_sozcuk_es(w, t) for w in ozel_id for t in tokenler):
            eslesen.append(oid)
            continue

        # 3) Nesne cekirdek isimleri (malzeme/sifat disi ana isim: kitap/book, civi/spike, saat/hourglass, kalyon/galleon vb.)
        # Kimligin son anlamli sozcugu genelde ana nesne ismidir (brass_hourglass -> hourglass, forbidden_book -> book, iron_spike -> spike)
        ana_isimler = [w for w in id_soz if w not in GENEL_SOZCUKLER]
        if not ana_isimler:
            continue
        bas_isim = ana_isimler[-1]
        # Kamera nesnesi sinematografi kamerasi temizlendikten sonra bile yalniz 'camera' geciyorsa (ve donem esyasi degilse) dikkatli ol
        if bas_isim in ("camera", "kamera"):
            if any(_token_var(c, tokenler) for c in ("smartphone", "telefon", "cellphone")):
                eslesen.append(oid)
            continue

        if _token_var(bas_isim, tokenler):
            # "saat" tek basina "hourglass" ile karismasin; kum saati zaten yukarida yakalandi
            if bas_isim == "hourglass" and not ("hourglass" in kavramlar or any(_tr_sozcuk_es("hourglass", t) for t in tokenler)):
                continue
            eslesen.append(oid)
            continue

        # 4) Cok sozcuklu tam kimlik/TR eslesmesi (or. "58 toplu", "kara pruva" + gemi nesnesi)
        if gemi_nesnesi and any(_token_var(w, tokenler) for w in ("kalyon", "galleon")):
            eslesen.append(oid)
            continue
        if len(ana_isimler) >= 2 and all(_token_var(w, tokenler) for w in ana_isimler):
            eslesen.append(oid)
            continue

    return eslesen


def kimlik_metinde_geciyor_mu(grup: str, oid: str, kayit: Any, kaynak_metin: str) -> bool:
    """Bir continuity kimligi anlatim/brief/plan metninde gercekten geciyor mu? (Uydurma suzgeci icin.)"""
    temiz = sinematografi_kamera_temizle(yerine_temizle(kaynak_metin))
    bilgi = {
        "tr": temiz,
        "en": temiz,
        "tam": temiz,
        "tam_kamera_temiz": temiz,
        "tokenler": _token_listesi(temiz),
        "tokenler_kamera_temiz": _token_listesi(temiz),
        "kavramlar": _genislet_kavramlar(temiz),
        "kavramlar_kamera_temiz": _genislet_kavramlar(temiz),
    }
    tek = {oid: kayit}
    if grup == "characters":
        if _karakter_esles(bilgi, tek):
            return True
    elif grup == "locations":
        if _mekan_esles(bilgi, tek):
            return True
    elif grup == "time_of_day":
        if _saat_esles(bilgi, tek):
            return True
    elif grup == "objects":
        if _nesne_esles(bilgi, tek):
            return True

    # Ek esnek kanit: kimlik id'sinin veya kisa TR adinin anlamli sozcuklerinden biri metinde geciyor mu?
    tr_metin, en_metin = _kayit_metni(kayit)
    id_soz = [w for w in _kimlik_ad.ad_sozcukleri(oid) if w not in GENEL_SOZCUKLER and len(w) >= 3]
    # Kamera/telefon kimliklerinde yalniz acik fiziksel cihaz ifadeleri kanittir ("fotograf gercekciligi" veya sinematografi kamerasi degil)
    if any(w in ("smartphone", "camera", "kamera", "telefon", "phone") for w in id_soz):
        return (
            _sureklilik_kalite.acik_modern_cihaz_geciyor_mu(kaynak_metin)
            or any(_token_var(w, bilgi["tokenler_kamera_temiz"]) for w in ("smartphone", "telefon", "phone", "cellphone"))
        )
    if id_soz and any(_token_var(w, bilgi["tokenler_kamera_temiz"]) for w in id_soz):
        return True
    tr_soz = [w for w in _kimlik_ad.ad_sozcukleri(tr_metin) if w not in GENEL_SOZCUKLER and len(w) >= 4]
    if len(tr_soz) <= 4 and tr_soz and any(_token_var(w, bilgi["tokenler_kamera_temiz"]) for w in tr_soz):
        return True
    en_soz = [w for w in _kimlik_ad.ad_sozcukleri(en_metin) if w not in GENEL_SOZCUKLER and len(w) >= 4]
    return bool(en_soz) and sum(1 for w in set(en_soz) if _token_var(w, bilgi["tokenler_kamera_temiz"])) >= 2


def plani_bagla(shot: dict[str, Any], cont: dict[str, Any], ipucu: dict[str, Any] | None = None) -> dict[str, Any]:
    """Tek bir plan icin 4 gruplu kimlik eslesmesi hesaplar; mevcut elle baglanmis alanlari korur."""
    cont = cont if isinstance(cont, dict) else {}
    characters = cont.get("characters") if isinstance(cont.get("characters"), dict) else {}
    locations = cont.get("locations") if isinstance(cont.get("locations"), dict) else {}
    time_of_day = cont.get("time_of_day") if isinstance(cont.get("time_of_day"), dict) else {}
    objects = cont.get("objects") if isinstance(cont.get("objects"), dict) else {}

    bilgi = plan_metinleri(shot)

    mevcut_kar = [c for c in (shot.get("characters") or []) if str(c).strip()]
    mevcut_loc = str(shot.get("location") or "").strip()
    mevcut_time = str(shot.get("time") or "").strip()
    mevcut_props = [p for p in (shot.get("props") or []) if str(p).strip()]

    # LLM ipucu (varsa, yalniz kayitli kimlikler ve bos alanlar icin)
    ipucu = ipucu if isinstance(ipucu, dict) else {}
    ipucu_kar = [c for c in (ipucu.get("characters") or []) if c in characters]
    ipucu_loc = str(ipucu.get("location") or "").strip()
    ipucu_loc = ipucu_loc if ipucu_loc in locations else ""
    if ipucu_loc and acik_deniz_plani_mi(bilgi["tam"]) and rihtim_veya_guverte_mekani_mi(ipucu_loc, locations.get(ipucu_loc)):
        ipucu_loc = ""
    ipucu_time = str(ipucu.get("time") or "").strip()
    ipucu_time = ipucu_time if ipucu_time in time_of_day else ""
    tarihsel = _sureklilik_kalite.tarihsel_donem_mi(_ortak.donem(cont))
    acik_modern_shot = _sureklilik_kalite.acik_modern_cihaz_geciyor_mu(bilgi["tam_kamera_temiz"]) if tarihsel else True
    ipucu_props = [
        p for p in (ipucu.get("props") or [])
        if p in objects and not (
            tarihsel and not acik_modern_shot
            and _sureklilik_kalite.modern_nesne_mi(p, *_kayit_metni(objects[p])[::-1])
        )
    ]

    plan_insansiz = bool(
        shot.get("insan_yok")
        or ipucu.get("insan_yok")
        or "no people" in str(shot.get("kacinilacaklar_en") or "").lower()
        or "no people" in str(ipucu.get("kacinilacaklar_en") or "").lower()
        or _sureklilik_kalite._INSAN_YOK_RE.search(bilgi["tam"])
    )

    bulunan_kar = _karakter_esles(bilgi, characters)
    bulunan_loc = _mekan_esles(bilgi, locations)
    bulunan_time = _saat_esles(bilgi, time_of_day)
    bulunan_props = _nesne_esles(bilgi, objects, tarihsel=tarihsel)

    if plan_insansiz:
        def _insan_mi(cid: str) -> bool:
            kayit = characters.get(cid)
            tur = kayit.get("tur") if isinstance(kayit, dict) else ""
            if tur in _karakter.TURLER:
                return tur == "insan"
            return _karakter.karakter_turu(_ortak.sureklilik_tarifi(kayit)) == "insan"

        ipucu_kar = [c for c in ipucu_kar if not _insan_mi(c)]
        bulunan_kar = [c for c in bulunan_kar if not _insan_mi(c)]

    yeni_kar = list(dict.fromkeys([*mevcut_kar, *ipucu_kar, *bulunan_kar]))
    yeni_loc = mevcut_loc or ipucu_loc or bulunan_loc
    yeni_time = mevcut_time or ipucu_time or bulunan_time
    yeni_props = list(dict.fromkeys([*mevcut_props, *ipucu_props, *bulunan_props]))

    eklenen: dict[str, Any] = {}
    if yeni_kar != mevcut_kar:
        eklenen["characters"] = [c for c in yeni_kar if c not in mevcut_kar]
    if yeni_loc != mevcut_loc:
        eklenen["location"] = yeni_loc
    if yeni_time != mevcut_time:
        eklenen["time"] = yeni_time
    if yeni_props != mevcut_props:
        eklenen["props"] = [p for p in yeni_props if p not in mevcut_props]

    yeni_neg = ""
    if plan_insansiz:
        mevcut_neg = str(shot.get("kacinilacaklar_en") or "").strip()
        ipucu_neg = str(ipucu.get("kacinilacaklar_en") or "").strip()
        yeni_neg = mevcut_neg or ipucu_neg or _sureklilik_kalite.INSAN_YOK_NEGATIF_EN
        if not shot.get("insan_yok"):
            eklenen["insan_yok"] = True
        if yeni_neg != mevcut_neg:
            eklenen["kacinilacaklar_en"] = yeni_neg

    eslesmeyen_alanlar: list[str] = []
    if locations and not yeni_loc:
        eslesmeyen_alanlar.append("location")
    if time_of_day and not yeni_time:
        eslesmeyen_alanlar.append("time")

    bagsiz = not yeni_kar and not yeni_loc and not yeni_time and not yeni_props
    sonuc: dict[str, Any] = {
        "shot": str(shot.get("id") or ""),
        "characters": yeni_kar,
        "location": yeni_loc,
        "time": yeni_time,
        "props": yeni_props,
        "eklenen": eklenen,
        "degisti": bool(eklenen),
        "eslesmeyen_alanlar": eslesmeyen_alanlar,
        "bagsiz": bagsiz,
    }
    if plan_insansiz:
        sonuc["insan_yok"] = True
        sonuc["kacinilacaklar_en"] = yeni_neg
    return sonuc


def plan_bagsiz_mi(shot: dict[str, Any]) -> bool:
    """Planda hicbir kimlik bagi yoksa (karakter, mekan, saat, nesne bos) True."""
    if not isinstance(shot, dict):
        return True
    return (
        not (shot.get("characters") or [])
        and not (shot.get("props") or [])
        and not str(shot.get("location") or "").strip()
        and not str(shot.get("time") or "").strip()
    )


def keyframe_girdi_imzasi(shot: dict[str, Any], cont: dict[str, Any] | None = None) -> str:
    """Planin keyframe uretim girdilerinin (baglar, kimlik tarif/ref, action, start_state, end_characters, donem)
    deterministik 16 karakterlik sha256 imzasi."""
    s = shot if isinstance(shot, dict) else {}
    c = cont if isinstance(cont, dict) else {}
    chars = [str(x).strip() for x in (s.get("start_characters") or s.get("characters") or []) if str(x).strip()]
    end_chars = [str(x).strip() for x in (s.get("end_characters") or []) if str(x).strip()]
    extra_chars = (
        [str(x).strip() for x in (s.get("characters") or []) if str(x).strip()]
        if (s.get("end_keyframe") and not end_chars)
        else []
    )
    all_chars = sorted(set(chars) | set(end_chars) | set(extra_chars))
    props = [str(x).strip() for x in (s.get("props") or []) if str(x).strip()]
    loc = str(s.get("location") or "").strip()
    zaman = str(s.get("time") or "").strip()

    def _kimlik_bilgi(grup: str, kid: str) -> dict[str, str]:
        kayit = (c.get(grup) or {}).get(kid) if isinstance(c.get(grup), dict) else None
        return {
            "desc": _ortak.sureklilik_tarifi(kayit).strip(),
            "ref": str(_ortak.sureklilik_ref(kayit) or "").strip(),
        }

    end_state = str(s.get("end_state") or "").strip()
    shot_kacin = str(s.get("kacinilacaklar_en") or "").strip()
    payload = {
        "characters": chars,
        **({"end_characters": end_chars} if end_chars else {}),
        "location": loc,
        "time": zaman,
        "props": props,
        "action": str(s.get("action") or "").strip(),
        "start_state": str(s.get("start_state") or "").strip(),
        **({"end_state": end_state} if end_state else {}),
        **({"insan_yok": True} if s.get("insan_yok") else {}),
        **({"kacinilacaklar_en": shot_kacin} if shot_kacin else {}),
        "size": str(s.get("size") or "").strip(),
        "angle": str(s.get("angle") or "").strip(),
        "donem": str(_ortak.donem(c) or "").strip(),
        "kimlikler": {
            "characters": {k: _kimlik_bilgi("characters", k) for k in all_chars},
            "locations": ({loc: _kimlik_bilgi("locations", loc)} if loc else {}),
            "time_of_day": ({zaman: _kimlik_bilgi("time_of_day", zaman)} if zaman else {}),
            "objects": {k: _kimlik_bilgi("objects", k) for k in sorted(set(props))},
        },
    }
    ham = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(ham.encode("utf-8")).hexdigest()[:16]


PROMPT_BAYAT_MESAJ = "Prompt bayat: önce zengin promptu yenile"
REF_BAYAT_MESAJ = "Karakter sayfası bayat: önce kadro sayfasını yeniden üret ve kilitle"


def prompt_zengin_girdi_imzasi(shot: dict[str, Any], cont: dict[str, Any] | None = None) -> str:
    """SK-9 EK: Planin `prompt_zengin` girdilerinin (bagli kimliklerin description/tr/alanlar/alanlar_tr,
    donem, plan baglari ve plan sahne metinleri) deterministik 64 karakterlik sha256 imzasi."""
    s = shot if isinstance(shot, dict) else {}
    c = cont if isinstance(cont, dict) else {}
    chars = [str(x).strip() for x in (s.get("characters") or []) if str(x).strip()]
    start_chars = [str(x).strip() for x in (s.get("start_characters") or []) if str(x).strip()]
    end_chars = [str(x).strip() for x in (s.get("end_characters") or []) if str(x).strip()]
    all_chars = sorted(set(chars) | set(start_chars) | set(end_chars))
    props = [str(x).strip() for x in (s.get("props") or []) if str(x).strip()]
    loc = str(s.get("location") or "").strip()
    zaman = str(s.get("time") or "").strip()

    def _kimlik_tarif_alanlari(grup: str, kid: str) -> dict[str, Any]:
        kayit = (c.get(grup) or {}).get(kid) if isinstance(c.get(grup), dict) else None
        if isinstance(kayit, dict):
            return {
                "description": _ortak.sureklilik_tarifi(kayit).strip(),
                "tr": str(kayit.get("tr") or "").strip(),
                "alanlar": dict(kayit.get("alanlar") or {}) if isinstance(kayit.get("alanlar"), dict) else {},
                "alanlar_tr": dict(kayit.get("alanlar_tr") or {}) if isinstance(kayit.get("alanlar_tr"), dict) else {},
                "tur": str(kayit.get("tur") or "").strip(),
            }
        return {
            "description": _ortak.sureklilik_tarifi(kayit).strip(),
            "tr": "",
            "alanlar": {},
            "alanlar_tr": {},
            "tur": "",
        }

    shot_kacin_pz = str(s.get("kacinilacaklar_en") or "").strip()
    payload = {
        "characters": chars,
        "start_characters": start_chars,
        "end_characters": end_chars,
        "location": loc,
        "time": zaman,
        "props": props,
        **({"insan_yok": True} if s.get("insan_yok") else {}),
        **({"kacinilacaklar_en": shot_kacin_pz} if shot_kacin_pz else {}),
        "action": str(s.get("action") or "").strip(),
        "start_state": str(s.get("start_state") or "").strip(),
        "end_state": str(s.get("end_state") or "").strip(),
        "purpose": str(s.get("purpose") or "").strip(),
        "notes_tr": str(s.get("notes_tr") or "").strip(),
        "emotion": str(s.get("emotion") or "").strip(),
        "lighting": str(s.get("lighting") or "").strip(),
        "size": str(s.get("size") or "").strip(),
        "angle": str(s.get("angle") or "").strip(),
        "move": str(s.get("move") or "").strip(),
        "duration_s": s.get("duration_s"),
        "slices": s.get("slices") if isinstance(s.get("slices"), list) else [],
        "asset_state": s.get("asset_state") if s.get("asset_state") is not None else "",
        "donem": str(_ortak.donem(c) or "").strip(),
        "kimlikler": {
            "characters": {k: _kimlik_tarif_alanlari("characters", k) for k in all_chars},
            "locations": ({loc: _kimlik_tarif_alanlari("locations", loc)} if loc else {}),
            "time_of_day": ({zaman: _kimlik_tarif_alanlari("time_of_day", zaman)} if zaman else {}),
            "objects": {k: _kimlik_tarif_alanlari("objects", k) for k in sorted(set(props))},
        },
    }
    ham = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(ham.encode("utf-8")).hexdigest()


def prompt_zengin_bayat_isaretle(
    shot: dict[str, Any],
    *,
    eski_imza: str,
    yeni_imza: str,
    neden: str,
) -> tuple[dict[str, Any], bool]:
    """Imza degistiyse plandaki mevcut `prompt_zengin` kaydini `bayat=True` isaretler; esitse dokunmaz."""
    if eski_imza == yeni_imza:
        return shot, False
    pz = shot.get("prompt_zengin")
    if not isinstance(pz, dict) or not str(pz.get("metin") or "").strip():
        return shot, False
    yeni_pz = {
        **pz,
        "bayat": True,
        "bayat_neden": str(neden or "girdi degisti").strip(),
    }
    return {**shot, "prompt_zengin": yeni_pz}, True


def plan_bayatlik_durumu(
    film: Path | str | None,
    shot: dict[str, Any],
    cont: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """SK-9 EK: Tek bir plan icin ortak prompt + kilitli referans bayatlik durumu.
    Donus: {prompt_bayat, prompt_bayat_neden, ref_bayat, ref_bayat_neden, bayat_refler}."""
    s = shot if isinstance(shot, dict) else {}
    c = cont if isinstance(cont, dict) else {}
    if not c and film is not None:
        c = _ortak.json_oku(Path(film) / "continuity.json", {}) or {}

    prompt_bayat = False
    prompt_bayat_neden = ""
    pz = s.get("prompt_zengin")
    if isinstance(pz, dict) and str(pz.get("metin") or "").strip():
        plan_imza = prompt_zengin_girdi_imzasi(s, c)
        kayitli_plan_imza = str(pz.get("plan_girdi_imzasi") or "").strip()
        kayitli_imza = str(pz.get("girdi_imzasi") or "").strip()
        if pz.get("bayat") is True:
            prompt_bayat = True
            prompt_bayat_neden = str(pz.get("bayat_neden") or "").strip() or "Bağlı kimlik tarifi veya plan bağları değişti."
        elif kayitli_plan_imza:
            if kayitli_plan_imza != plan_imza:
                prompt_bayat = True
                prompt_bayat_neden = "Bağlı kimlik tarifi veya plan bağları değişti."
        elif kayitli_imza and kayitli_imza != plan_imza:
            if film is not None:
                try:
                    import _prompt_zengin

                    if _prompt_zengin.tazelik(Path(film), s, c) == "bayat":
                        prompt_bayat = True
                        prompt_bayat_neden = "Zengin prompt girdi imzası güncel değil."
                except Exception:  # noqa: BLE001
                    prompt_bayat = True
                    prompt_bayat_neden = "Zengin prompt girdi imzası güncel değil."
            else:
                prompt_bayat = True
                prompt_bayat_neden = "Zengin prompt girdi imzası güncel değil."

    bayat_refler: list[dict[str, str]] = []
    gorulen_ref: set[tuple[str, str]] = set()
    kontroller = (
        (
            "characters",
            list(
                dict.fromkeys(
                    str(x).strip()
                    for alan in ("characters", "start_characters", "end_characters")
                    for x in (s.get(alan) or [])
                    if str(x).strip()
                )
            ),
        ),
        ("locations", [str(s.get("location")).strip()] if str(s.get("location") or "").strip() else []),
        ("objects", list(dict.fromkeys(str(x).strip() for x in (s.get("props") or []) if str(x).strip()))),
        ("time_of_day", [str(s.get("time")).strip()] if str(s.get("time") or "").strip() else []),
    )
    for grup, ids in kontroller:
        tablo = c.get(grup) if isinstance(c.get(grup), dict) else {}
        for kid in ids:
            kayit = tablo.get(kid)
            if isinstance(kayit, dict) and kayit.get("ref_bayat") is True:
                anahtar = (grup, kid)
                if anahtar not in gorulen_ref:
                    gorulen_ref.add(anahtar)
                    neden = str(kayit.get("ref_bayat_neden") or "").strip() or "tarif duzeltildi"
                    bayat_refler.append({"grup": grup, "kimlik": kid, "neden": neden})

    ref_bayat = bool(bayat_refler)
    ref_bayat_neden = ", ".join(f"{r['kimlik']} ({r['neden']})" for r in bayat_refler) if bayat_refler else ""
    return {
        "prompt_bayat": prompt_bayat,
        "prompt_bayat_neden": prompt_bayat_neden,
        "ref_bayat": ref_bayat,
        "ref_bayat_neden": ref_bayat_neden,
        "bayat_refler": bayat_refler,
    }


def bayat_uyari_listesi(bayat: dict[str, Any]) -> list[str]:
    """Bayat durum sozlugunden standart Turkce uyari listesini dondurur."""
    out: list[str] = []
    if bayat.get("prompt_bayat"):
        out.append(PROMPT_BAYAT_MESAJ)
    if bayat.get("ref_bayat"):
        out.append(REF_BAYAT_MESAJ)
    return out


def bayat_engel_mesaji(bayat: dict[str, Any]) -> str:
    """Keyframe uretim engeli icin tek satir standart Turkce mesaj."""
    return "; ".join(bayat_uyari_listesi(bayat))


# Plan/senaryo metninde gecip continuity.json'da kaydi olmayan ozne/yaratik/nesne katalogu (PV-3).
# (id_en, tr_ad, tur, alt_tur, metin_desenleri, kapsama_anahtarlari)
_EKSIK_OZNE_KATALOG: tuple[tuple[str, str, str, str, tuple[str, ...], tuple[str, ...]], ...] = (
    (
        "mico",
        "Miço",
        "karakter",
        "insan",
        (r"\bmi[cç]o\w*\b", r"\bcabin\s+boy\b"),
        ("mico", "miço", "cabin boy", "cabin_boy"),
    ),
    (
        "tekinsiz_gozlu_figur",
        "tekinsiz gözlü figür",
        "karakter",
        "insan",
        (
            r"\btekinsiz\s+g[oö]zl[uü]\s+(?:g[oö]lgeli\s+)?(?:bir\s+)?(?:fig[uü]r\w*|g[oö]lge\w*|adam\w*|ki[sş]i\w*)\b",
            r"\b(?:g[oö]lgeli|karanl[iı]k|gizemli|me[cç]hul)\s+(?:bir\s+)?fig[uü]r\w*\b",
            r"\bfig[uü]r[uü]n\s+(?:tekinsiz\s+)?g[oö]z\w*\b",
            r"\b(?:shadowy|shadowed|eerie|mysterious|sinister|hooded)\s+(?:eyed\s+)?figure\b",
        ),
        ("shadow_figure", "shadowed_figure", "eerie_figure", "mysterious_figure", "tekinsiz", "figur", "figure"),
    ),
    (
        "kara_fareler",
        "kara fareler",
        "karakter",
        "hayvan",
        (r"\b(?:kara|siyah|iri|dev)?\s*(?:fare\w*|s[iı][cç]an\w*)\b", r"\b(?:black|dark|giant)?\s*(?:rats?|mice|rodents?)\b"),
        ("rat", "rats", "mouse", "mice", "rodent", "fare", "sican", "sıçan"),
    ),
    (
        "karga",
        "karga / kuzgun",
        "karakter",
        "hayvan",
        (r"\bkarga\w*\b", r"\bkuzgun\w*\b", r"\bcrows?\b", r"\bravens?\b"),
        ("crow", "raven", "karga", "kuzgun"),
    ),
    (
        "kurtadam",
        "kurtadam",
        "karakter",
        "yaratik",
        (r"\bkurt\s*adam\w*\b", r"\bwerewol(?:f|ves)\b"),
        ("werewolf", "kurtadam"),
    ),
    (
        "vampir",
        "vampir",
        "karakter",
        "yaratik",
        (r"\bvampir\w*\b", r"\bvampires?\b"),
        ("vampire", "vampir"),
    ),
    (
        "canavar",
        "canavar",
        "karakter",
        "yaratik",
        (r"\bcanavar\w*\b", r"\bmonsters?\b"),
        ("monster", "canavar"),
    ),
    (
        "ejderha",
        "ejderha",
        "karakter",
        "yaratik",
        (r"\bejderha\w*\b", r"\bdragons?\b"),
        ("dragon", "ejderha"),
    ),
    (
        "iblis",
        "iblis",
        "karakter",
        "yaratik",
        (r"\biblis\w*\b", r"\b[sş]eytan\w*\b", r"\bdemons?\b"),
        ("demon", "iblis", "seytan", "şeytan"),
    ),
    (
        "hayalet_kalyon",
        "hayalet kalyon",
        "nesne",
        "tasit",
        (r"\bhayalet\s+(?:kalyon\w*|gemi\w*)\b", r"\b(?:ghost|phantom)\s+(?:galleon|ship|vessel)\b"),
        (
            "ghost_galleon", "ghost_ship", "phantom_galleon", "phantom_ship",
            "hayalet_kalyon", "hayalet_gemi", "ghost galleon", "ghost ship",
            "phantom galleon", "phantom ship", "hayalet kalyon", "hayalet gemi",
        ),
    ),
    (
        "pirinc_boru",
        "pirinç boru",
        "nesne",
        "donem_esya",
        (
            r"\bpirin[cç]\s+(?:haberle[sş]me\s+)?boru\w*\b",
            r"\bhaberle[sş]me\s+boru\w*\b",
            r"\bk[iı]yamet\s+boru\w*\b",
            r"\bbrass\s+(?:speaking\s+)?(?:tube|horn|pipe|trumpet)\b",
            r"\bspeaking\s+tube\b",
        ),
        ("brass_horn", "brass_tube", "speaking_tube", "pirinc_boru", "speaking tube", "brass horn", "brass tube", "boru"),
    ),
    (
        "kara_sancak",
        "kara sancak",
        "nesne",
        "donem_esya",
        (
            r"\b(?:kara|siyah)\s+sanca[kğ]\w*\b",
            r"\bsanca[kğ](?:[iı]|a|ta|tan|la|lar\w*)?\b",
            r"\bblack\s+(?:flag|banner|standard)\b",
        ),
        ("kara_sancak", "black_flag", "black_banner", "sancak", "flag", "banner", "standard"),
    ),
    (
        "demir_civi",
        "demir çivi",
        "nesne",
        "donem_esya",
        (
            r"\b(?:d[oö]vme\s+)?demir\s+[cç]ivi\w*\b",
            r"\biron\s+(?:spike|nail|bolt)s?\b",
        ),
        ("demir_civi", "iron_spike", "iron_nail", "iron_anchor_bolt", "civi", "çivi", "spike", "nail"),
    ),
    (
        "cekic",
        "çekiç",
        "nesne",
        "arac_gerec",
        (
            r"\b[cç]eki[cç]\w*\b",
            r"\b[cç]ekic\w*\b",
            r"\bhammers?\b",
        ),
        ("cekic", "çekiç", "hammer", "mallet"),
    ),
    (
        "bronz_toplar",
        "bronz toplar",
        "nesne",
        "silah",
        (
            r"\bbronz\s+top(?:lar\w*|u|a|tan|un|la)?\b",
            r"\bbronze\s+(?:naval\s+)?cannons?\b",
            r"\bnaval\s+cannons?\b",
        ),
        ("bronz_toplar", "bronze_cannon", "bronze_cannons", "cannon", "cannons", "bronz toplar"),
    ),
    (
        "top_fitili",
        "fitil",
        "nesne",
        "donem_esya",
        (
            r"\b(?:top\s+|yanan\s+|parlayan\s+)?fitil(?:i|leri|ler|in|e|le)?\b",
            r"\b(?:burning\s+|glowing\s+|lit\s+)?(?:cannon\s+)?(?:fuse|linstock|slow[- ]match)s?\b",
        ),
        ("top_fitili", "fitil", "cannon_fuse", "fuse", "linstock", "slow_match"),
    ),
    (
        "mum",
        "mum",
        "nesne",
        "donem_esya",
        (
            r"\bmum(?:u|un|a|da|dan|la|lu|lar\w*)?\b",
            r"\bcandles?\b",
            r"\bcandlelight\b",
        ),
        ("mum", "candle", "taper", "candlestick"),
    ),
    (
        "acik_deniz",
        "açık deniz",
        "mekan",
        "mekan",
        (
            r"\ba[cç][iı]k\s+deniz\w*\b",
            r"\bf[iı]rt[iı]na\s+denizi\w*\b",
            r"\bopen\s+(?:stormy\s+)?sea\b",
            r"\bstormy\s+sea\b",
            r"\b(?:dev\s+)?(?:akdeniz|kara)\s+dalga\w*\b",
            r"\bdeniz\s+sisi\s+duvar\w*\b",
            r"\bdenizde\s+yanan\w*\b",
            r"\bdalgalar\s+(?:[uü]zerinde|aras[iı]ndan)\b",
        ),
        ("acik_deniz", "firtina_denizi", "open_sea", "stormy_sea", "open_ocean", "high_seas", "acik deniz", "firtina denizi"),
    ),
    (
        "top_guvertesi",
        "top güvertesi",
        "mekan",
        "mekan",
        (
            r"\b(?:tavlon\s+)?top\s+g[uü]verte\w*\b",
            r"\balt\s+g[uü]verte\w*\b",
            r"\bgun\s+deck\b",
            r"\blower\s+(?:gun\s+)?deck\b",
        ),
        ("top_guvertesi", "alt_guverte", "gun_deck", "lower_deck", "tavlon", "top guvertesi", "alt guverte"),
    ),
    (
        "firtina_gecesi",
        "fırtına gecesi",
        "saat",
        "saat",
        (
            r"\bf[iı]rt[iı]na(?:l[iı])?\s+gece\w*\b",
            r"\bstormy\s+night\b",
            r"\bk[iı]yamet\s+f[iı]rt[iı]nas[iı]\b",
            r"\b(?:mavi\s+)?[sş]im[sş]ek\w*\b",
            r"\bf[iı]rt[iı]nadaki\b",
        ),
        (
            "firtina_gecesi", "storm_night", "stormy_night", "lightning_storm", "tempest_night",
            "firtina gecesi", "fırtına gecesi", "stormy night", "lightning", "simsek", "şimşek",
        ),
    ),
)

# Pilot otomatik terfi (SK-4) icin doneme uygun Ingilizce gorsel tarif sablonlari.
_TERFI_SABLON: dict[tuple[str, str], dict[str, Any]] = {
    ("characters", "mico"): {
        "description": "Young cabin boy wearing coarse dark linen entari tunic, woven woolen waist sash, loose dark salvar, weathered bare feet or worn leather yemeni",
        "tur": "insan",
    },
    ("characters", "tekinsiz_gozlu_figur"): {
        "description": "Shadowed hooded human figure with pale unsettling deep-set eyes, draped in heavy dark woven wool cloak",
        "tur": "insan",
    },
    ("characters", "kara_fareler"): {
        "description": "Wet sleek black ship rats with coarse dark fur, sharp snouts, pink paws and long scaly tails",
        "tur": "hayvan",
    },
    ("objects", "hayalet_kalyon"): {
        "description": "Colossal weathered pale-timber three-masted 17th-century ghost war galleon with a towering carved gilded lion prow, ragged tattered dark sails and frayed rigging",
        "tur": "tasit",
    },
    ("objects", "pirinc_boru"): {
        "description": "Hand-held hammered 17th-century valveless conical brass naval horn with flared bell, aged patina and no modern piston valves",
        "tur": "donem_esya",
    },
    ("objects", "kara_sancak"): {
        "description": "Heavy coarse pitch-black woven wool naval war banner with weathered frayed hem and stitched rope edge",
        "tur": "donem_esya",
    },
    ("objects", "demir_civi"): {
        "description": "Thick hand-forged square-shafted black iron shipwright spike with hammered flat head and dark scale patina",
        "tur": "donem_esya",
    },
    ("objects", "cekic"): {
        "description": "Heavy 17th-century hand-forged iron shipwright hammer with worn dark ash wood handle",
        "tur": "arac_gerec",
    },
    ("objects", "bronz_toplar"): {
        "description": "Row of heavy cast-bronze 17th-century Ottoman naval cannons mounted on tarred oak wooden truck carriages aimed outward through timber gunports",
        "tur": "silah",
    },
    ("objects", "top_fitili"): {
        "description": "Twisted hemp artillery slow-match cannon fuse wound on a wooden linstock with glowing orange embers and thin grey smoke",
        "tur": "donem_esya",
    },
    ("objects", "mum"): {
        "description": "Single hand-dipped dripping tallow beeswax candle with warm flickering flame in a tarnished brass saucer holder",
        "tur": "donem_esya",
    },
    ("locations", "acik_deniz"): {
        "description": "Exterior, vast open stormy sea with towering dark churning waves, dense swirling sea mist, open dark horizon, no shoreline, no wharf, no people",
    },
    ("locations", "top_guvertesi"): {
        "description": "Interior, low-ceilinged dark tarred-oak lower gun deck of a 17th-century Ottoman war galleon, heavy timber ribs, open side gunports, smoky air, no people",
    },
    ("time_of_day", "firtina_gecesi"): {
        "description": "Violent storm night with pitch-black tempest clouds, sudden cold blue lightning flashes illuminating rain-lashed air and high-contrast shadows",
    },
}


def terfi_sablonu(grup: str, oid: str, *, ham_ad: str = "") -> dict[str, Any] | None:
    """Bilinen katalog kimligi icin Ingilizce gorsel tarif + tur sablonu dondurur (yoksa None)."""
    eslesme = _TERFI_SABLON.get((grup, oid))
    if eslesme is None and grup == "objects" and oid == "fitil":
        eslesme = _TERFI_SABLON.get(("objects", "top_fitili"))
    if eslesme is None and grup == "characters" and oid == "fareler":
        eslesme = _TERFI_SABLON.get(("characters", "kara_fareler"))
    return dict(eslesme) if eslesme is not None else None


def _desen_olumlu_geciyor(desen: str, metin: str) -> bool:
    for m in re.finditer(desen, metin, flags=re.IGNORECASE):
        once = metin[max(0, m.start() - 36):m.start()]
        sonra = metin[m.end():m.end() + 36]
        if not _sureklilik_kalite._OLUMSUZ_ONCE.search(once) and not _sureklilik_kalite._OLUMSUZ_SONRA.search(sonra):
            return True
    return False


def _kapsama_var_mi(grup_sozluk: dict[str, Any], kapsama: tuple[str, ...]) -> bool:
    for oid, kayit in (grup_sozluk or {}).items():
        tr_m, en_m = _kayit_metni(kayit)
        # Uzun aciklama cumlelerindeki yan ifadeler ("Mum isiginda ... kitap", "cekic darbeleriyle ... demir civi")
        # baska bir nesneyi kapsiyor sanilmasin: kimlik ID'si + kisa TR baslik (veya son 3 sozcuk) + ilk EN oge bakilir.
        tr_kel = tr_m.strip().rstrip(".").split()
        tr_oz = tr_m if len(tr_kel) <= 5 else " ".join(tr_kel[-3:])
        en_oz = re.split(r"\b(?:under|in|on|with|driven\s+by|lit\s+by)\b", en_m, maxsplit=1, flags=re.IGNORECASE)[0]
        birlesik = f"{oid} {str(oid).replace('_', ' ')} {tr_oz} {en_oz}".lower()
        birlesik_kat = " ".join(_kimlik_ad.katla(birlesik))
        for k in kapsama:
            kl = k.lower()
            k_kat = " ".join(_kimlik_ad.katla(kl))
            if " " in kl or "_" in kl:
                if kl in birlesik or (k_kat and k_kat in birlesik_kat):
                    return True
            else:
                # Tam sozcuk eslesmesi (ornegin "candlelight" icinden "candle" yanlis eslesmesin)
                if re.search(r"\b" + re.escape(kl) + r"(?:s|es|lar|ler)?\b", birlesik) or (
                    k_kat and re.search(r"\b" + re.escape(k_kat) + r"(?:s|es|lar|ler)?\b", birlesik_kat)
                ):
                    return True
    return False


def eksik_kimlik_onerileri(
    shots: list[dict[str, Any]],
    cont: dict[str, Any] | None = None,
    *,
    senaryo: dict[str, Any] | None = None,
    anlatim: str = "",
    brief_md: str = "",
) -> list[dict[str, Any]]:
    """Plan ve senaryo metninde olumlu gecen ama continuity.json kaydi olmayan ozne/yaratik/nesneleri
    yeni_oneriler listesi olarak dondurur. continuity.json'a ASLA yazmaz."""
    c = cont if isinstance(cont, dict) else {}
    chars = c.get("characters") if isinstance(c.get("characters"), dict) else {}
    objs = c.get("objects") if isinstance(c.get("objects"), dict) else {}
    locs = c.get("locations") if isinstance(c.get("locations"), dict) else {}
    times = c.get("time_of_day") if isinstance(c.get("time_of_day"), dict) else {}
    grup_harita = {
        "karakter": chars,
        "nesne": objs,
        "mekan": locs,
        "saat": times,
    }
    insansiz = bool(
        _sureklilik_kalite.film_insansiz_mi(brief_md=brief_md, anlatim=anlatim, shots=shots)
        or "no people" in str(c.get("kacinilacaklar_en") or "").lower()
    )

    plan_metin_map: list[tuple[str, str]] = []
    plan_metin_by_id: dict[str, str] = {}
    for s in shots or []:
        if not isinstance(s, dict) or not s.get("id") or _sureklilik_kalite.sablon_plan_mi(s):
            continue
        pm = plan_metinleri(s)["tam"]
        sid = str(s["id"])
        plan_metin_map.append((sid, pm))
        plan_metin_by_id[sid] = pm

    sahne_metin_map: list[tuple[str, str]] = []
    if isinstance(senaryo, dict):
        for sc in senaryo.get("sahneler") or []:
            if not isinstance(sc, dict):
                continue
            sc_id = str(sc.get("id") or "").strip()
            metin_s = " ".join(
                str(sc.get(k) or "").strip()
                for k in ("baslik", "olay", "aksiyon", "gorsel", "metin", "ozet", "kaynak_satir")
                if str(sc.get(k) or "").strip()
            )
            bagli_plan_m = " ".join(plan_metin_by_id.get(str(pid), "") for pid in (sc.get("planlar") or []))
            birlesik_s = yerine_temizle(f"{metin_s} {bagli_plan_m}".strip())
            if birlesik_s:
                sahne_metin_map.append((sc_id, birlesik_s))

    sahne_parcalari = [m for _, m in sahne_metin_map]
    tum_metin = "\n".join(x for x in [anlatim or "", *sahne_parcalari, *(m for _, m in plan_metin_map)] if str(x).strip())
    if not tum_metin.strip():
        return []

    import _kimlik_eslestir

    grup_en_harita = {
        "karakter": "characters",
        "nesne": "objects",
        "mekan": "locations",
        "saat": "time_of_day",
    }
    oneriler: list[dict[str, Any]] = []
    gorulen: set[tuple[str, str]] = set()
    for id_en, tr_ad, tur, alt_tur, desenler, kapsama in _EKSIK_OZNE_KATALOG:
        if insansiz and tur == "karakter" and alt_tur == "insan":
            continue
        if not any(_desen_olumlu_geciyor(d, tum_metin) for d in desenler):
            continue
        hedef_grup = grup_harita.get(tur, objs)
        hedef_grup_en = grup_en_harita.get(tur, "objects")
        es_id, _ = _kimlik_eslestir.eslesen_kimlik(
            hedef_grup_en,
            id_en,
            hedef_grup,
            tr=tr_ad,
            description=tr_ad,
            tur=alt_tur if hedef_grup_en in ("characters", "objects") else "",
            kapsama=kapsama,
        )
        if es_id or _kapsama_var_mi(hedef_grup, kapsama):
            continue
        ad = tr_ad
        if id_en == "kara_fareler" and not re.search(r"\b(?:kara|siyah|black|dark)\s+(?:fare\w*|s[iı][cç]an\w*|rats?)\b", tum_metin, re.IGNORECASE):
            ad = "fareler"
        anahtar = (tur, id_en)
        if anahtar in gorulen:
            continue
        gorulen.add(anahtar)
        eslesen_planlar = [sid for sid, pm in plan_metin_map if any(_desen_olumlu_geciyor(d, pm) for d in desenler)]
        eslesen_sahneler = [sc_id for sc_id, sm in sahne_metin_map if sc_id and any(_desen_olumlu_geciyor(d, sm) for d in desenler)]
        oneriler.append({
            "id_en": id_en,
            "tur": tur,
            "alt_tur": alt_tur,
            "ad": ad,
            "neden": f"Senaryo/plan metninde gecen '{ad}' icin continuity.json kaydi yok.",
            **({"planlar": eslesen_planlar} if eslesen_planlar else {}),
            **({"sahneler": eslesen_sahneler, "sahne_id": eslesen_sahneler[0]} if eslesen_sahneler else {}),
        })

    if not insansiz:
        plan_unvan_map = [(sid, [tuple(_kimlik_ad.katla(x)) for x in _sureklilik_kalite.unvanli_kisi_adlari(pm)]) for sid, pm in plan_metin_map]
        sahne_unvan_map = [(sc_id, [tuple(_kimlik_ad.katla(x)) for x in _sureklilik_kalite.unvanli_kisi_adlari(sm)]) for sc_id, sm in sahne_metin_map if sc_id]
        for ad in _sureklilik_kalite.unvanli_kisi_adlari(tum_metin):
            kat = tuple(_kimlik_ad.katla(ad))
            if not kat:
                continue
            id_en = _kimlik_ad.kimlik_kes("_".join(kat), 40)
            if not id_en or _kimlik_ad.plan_kimligi_mi(id_en):
                continue
            if id_en in chars or _kimlik_ad.kayitli_esini_bul("characters", ad, chars):
                continue
            es_id, _ = _kimlik_eslestir.eslesen_kimlik(
                "characters",
                id_en,
                chars,
                tr=ad,
                description=ad,
                tur="insan",
            )
            if es_id:
                continue
            anahtar = ("karakter", id_en)
            if anahtar in gorulen:
                continue
            gorulen.add(anahtar)
            eslesen_planlar = [
                sid for sid, ad_katlari in plan_unvan_map
                if any(k == kat or _sureklilik_kalite._alt_dizi_mi(k, kat) for k in ad_katlari)
            ]
            eslesen_sahneler = [
                sc_id for sc_id, ad_katlari in sahne_unvan_map
                if any(k == kat or _sureklilik_kalite._alt_dizi_mi(k, kat) for k in ad_katlari)
            ]
            oneriler.append({
                "id_en": id_en,
                "tur": "karakter",
                "alt_tur": "insan",
                "ad": ad,
                "neden": f"Anlatım/plan metninde geçen '{ad}' karakteri için continuity.json kaydı yok.",
                **({"planlar": eslesen_planlar} if eslesen_planlar else {}),
                **({"sahneler": eslesen_sahneler, "sahne_id": eslesen_sahneler[0]} if eslesen_sahneler else {}),
            })
    return oneriler


def planda_kayitsiz_insan_var_mi(shot: dict[str, Any], cont: dict[str, Any] | None = None) -> bool:
    """Planda metin olarak kayitsiz bir insan/figur geciyorsa True (sahte 0-kisi alarmi onlemi)."""
    if not isinstance(shot, dict):
        return False
    if (
        shot.get("insan_yok")
        or "no people" in str(shot.get("kacinilacaklar_en") or "").lower()
        or _sureklilik_kalite._INSAN_YOK_RE.search(plan_metinleri(shot)["tam"])
    ):
        return False
    s_test = {**shot, "id": shot.get("id") or "sh"}
    oneriler = eksik_kimlik_onerileri([s_test], cont)
    return any(o.get("tur") == "karakter" and o.get("alt_tur") == "insan" for o in oneriler)


def yeni_onerileri_senaryoya_ekle(film: Path | str, oneriler: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Eksik kimlik onerilerini 02_senaryo/senaryo.json hem ust duzey `yeni_oneriler` hem de ilgili
    `sahneler[*].yeni_oneriler` listelerine ekler; continuity.json'a ASLA yazmaz."""
    if not oneriler:
        return []
    sen_yol = Path(film) / "02_senaryo" / "senaryo.json"
    if not sen_yol.is_file():
        return []
    eklenen: list[dict[str, Any]] = []

    def _guncelle(veri: dict[str, Any]) -> dict[str, Any]:
        mevcut = list(veri.get("yeni_oneriler") or []) if isinstance(veri.get("yeni_oneriler"), list) else []
        var_anahtar = {
            (str(y.get("tur") or "").strip().lower(), " ".join(_kimlik_ad.katla(str(y.get("ad") or ""))))
            for y in mevcut
            if isinstance(y, dict)
        }
        norm_oneriler: list[dict[str, Any]] = []
        for o in oneriler:
            tur = str(o.get("tur") or "").strip().lower()
            ad = str(o.get("ad") or "").strip()
            if not tur or not ad:
                continue
            kayit: dict[str, Any] = {"tur": tur, "ad": ad, "neden": str(o.get("neden") or "").strip()}
            if o.get("alt_tur"):
                kayit["alt_tur"] = o["alt_tur"]
            if o.get("planlar"):
                kayit["planlar"] = list(o["planlar"])
            if o.get("sahneler"):
                kayit["sahneler"] = list(o["sahneler"])
            if o.get("sahne_id"):
                kayit["sahne_id"] = str(o["sahne_id"])
            norm_oneriler.append(kayit)
            anahtar = (tur, " ".join(_kimlik_ad.katla(ad)))
            if anahtar not in var_anahtar:
                var_anahtar.add(anahtar)
                mevcut.append(kayit)
                eklenen.append(kayit)

        sahneler = veri.get("sahneler") if isinstance(veri.get("sahneler"), list) else []
        yeni_sahneler = []
        for sc in sahneler:
            if not isinstance(sc, dict):
                yeni_sahneler.append(sc)
                continue
            sc_id = str(sc.get("id") or "").strip()
            sc_planlar = {str(pid) for pid in (sc.get("planlar") or []) if str(pid).strip()}
            sc_mevcut = list(sc.get("yeni_oneriler") or []) if isinstance(sc.get("yeni_oneriler"), list) else []
            sc_var = {
                (str(y.get("tur") or "").strip().lower(), " ".join(_kimlik_ad.katla(str(y.get("ad") or ""))))
                for y in sc_mevcut
                if isinstance(y, dict)
            }
            for o in norm_oneriler:
                o_sahneler = set(o.get("sahneler") or [])
                o_planlar = set(o.get("planlar") or [])
                eslesir = (sc_id and sc_id in o_sahneler) or bool(sc_planlar and o_planlar and (sc_planlar & o_planlar))
                if not eslesir:
                    continue
                anahtar = (o["tur"], " ".join(_kimlik_ad.katla(o["ad"])))
                if anahtar in sc_var:
                    continue
                sc_var.add(anahtar)
                sc_mevcut.append({"tur": o["tur"], "ad": o["ad"], "neden": o["neden"]})
            yeni_sahneler.append({**sc, "yeni_oneriler": sc_mevcut})
        return {**veri, "sahneler": yeni_sahneler, "yeni_oneriler": mevcut}

    _ortak.json_guncelle(sen_yol, _guncelle, varsayilan={"sahneler": [], "yeni_oneriler": []})
    return eklenen


def planlari_bagla(
    film: Path | str,
    *,
    yaz: bool = False,
    plan_baglari_ipucu: list[dict[str, Any]] | None = None,
    kaynak: str | None = None,
) -> dict[str, Any]:
    """Filmdeki tum gercek planlari continuity.json kimliklerine (4 grup) baglar.
    `yaz=True` iken 03_previz/shotlist.json kilit altinda guncellenir; mevcut dolu alanlar ezilmez.
    Mevcut keyframe'i olan bir planin baglari degisirse keyframe 'bayat' isaretlenir (kare ezilmez)."""
    film = Path(film)
    cont = _ortak.json_oku(film / "continuity.json", {}) or {}
    sl_yol = film / "03_previz" / "shotlist.json"
    sl = _ortak.json_oku(sl_yol, {}) or {}
    shots = sl.get("shots") if isinstance(sl.get("shots"), list) else []
    ipucu_map = {
        str(b.get("shot")): b
        for b in (plan_baglari_ipucu or [])
        if isinstance(b, dict) and b.get("shot")
    }

    plan_sonuclari: list[dict[str, Any]] = []
    guncellenen: list[str] = []
    bayatlanan: list[str] = []
    eslesmeyen: list[dict[str, Any]] = []
    bagsiz_planlar: list[str] = []
    uyarilar: list[str] = []

    kimlik_var = any(
        isinstance(cont.get(g), dict) and bool(cont.get(g))
        for g in ("characters", "locations", "objects", "time_of_day")
    )
    sen = _ortak.json_oku(film / "02_senaryo" / "senaryo.json", {}) or {}
    anlatim_p = film / "00_brief" / "anlatim.md"
    brief_p = film / "00_brief" / "brief.md"
    anlatim_m = anlatim_p.read_text(encoding="utf-8") if anlatim_p.is_file() else ""
    brief_m = brief_p.read_text(encoding="utf-8") if brief_p.is_file() else ""
    yeni_oneriler = eksik_kimlik_onerileri(shots, cont, senaryo=sen, anlatim=anlatim_m, brief_md=brief_m)
    if not shots or not kimlik_var:
        if yaz and yeni_oneriler:
            yeni_onerileri_senaryoya_ekle(film, yeni_oneriler)
        for o in yeni_oneriler:
            uyarilar.append(f"{o['ad']}: continuity.json kaydi yok ({o['tur']}); yeni_oneriler listesine eklendi.")
        return {
            "planlar": [],
            "guncellenen": [],
            "bayatlanan": [],
            "eslesmeyen": [],
            "bagsiz_planlar": [],
            "yeni_oneriler": yeni_oneriler,
            "uyarilar": uyarilar,
            "yazildi": False,
        }

    insansiz_planlar = (
        set()
        if _sureklilik_kalite.film_insansiz_mi(brief_md=brief_m, anlatim=anlatim_m, shots=shots)
        else _sureklilik_kalite.insansiz_plan_kimlikleri(anlatim=anlatim_m, shots=shots)
    )
    sonuc_map: dict[str, dict[str, Any]] = {}
    for s in shots:
        if not isinstance(s, dict) or not s.get("id") or _sureklilik_kalite.sablon_plan_mi(s):
            continue
        ipucu_s = dict(ipucu_map.get(s["id"]) or {})
        if s["id"] in insansiz_planlar:
            ipucu_s.setdefault("insan_yok", True)
            ipucu_s.setdefault("kacinilacaklar_en", _sureklilik_kalite.INSAN_YOK_NEGATIF_EN)
        r = plani_bagla(s, cont, ipucu=ipucu_s or None)
        plan_sonuclari.append(r)
        sonuc_map[s["id"]] = r
        if r["degisti"]:
            guncellenen.append(s["id"])
            if str(s.get("keyframe") or "").strip():
                bayatlanan.append(s["id"])
        if r["bagsiz"]:
            bagsiz_planlar.append(s["id"])
            eslesmeyen.append({"shot": s["id"], "alanlar": ["characters", "location", "time", "props"], "bagsiz": True})
            uyarilar.append(f"{s['id']}: plan kimliklere bagli degil (karakter, mekan, saat, nesne eslesmedi).")
        elif r["eslesmeyen_alanlar"]:
            eslesmeyen.append({"shot": s["id"], "alanlar": r["eslesmeyen_alanlar"], "bagsiz": False})
            uyarilar.append(f"{s['id']}: eslesmeyen alanlar ({', '.join(r['eslesmeyen_alanlar'])}).")

    yazildi = False
    if yaz and guncellenen:
        def _guncelle(veri: dict[str, Any]) -> dict[str, Any]:
            yeni_shots = []
            for x in veri.get("shots") or []:
                sid = x.get("id") if isinstance(x, dict) else None
                r = sonuc_map.get(sid) if sid else None
                if r and r["degisti"]:
                    ek: dict[str, Any] = {
                        "characters": r["characters"],
                        "location": r["location"],
                        "time": r["time"],
                        "props": r["props"],
                    }
                    if r.get("insan_yok"):
                        ek["insan_yok"] = True
                    if r.get("kacinilacaklar_en"):
                        ek["kacinilacaklar_en"] = r["kacinilacaklar_en"]
                    if kaynak:
                        ek["bag_kaynak"] = kaynak
                    if str(x.get("keyframe") or "").strip():
                        ek["keyframe_bayat"] = True
                        ek["keyframe_durum"] = "bayat"
                        ek["keyframe_bayat_neden"] = "kimlik baglari degisti"
                    x = {**x, **ek}
                yeni_shots.append(x)
            return {**veri, "shots": yeni_shots}

        _ortak.json_guncelle(sl_yol, _guncelle, varsayilan={"shots": []})
        yazildi = True

    if yaz and yeni_oneriler:
        yeni_onerileri_senaryoya_ekle(film, yeni_oneriler)
    for o in yeni_oneriler:
        uyarilar.append(f"{o['ad']}: continuity.json kaydi yok ({o['tur']}); yeni_oneriler listesine eklendi.")

    return {
        "planlar": plan_sonuclari,
        "guncellenen": guncellenen,
        "bayatlanan": bayatlanan,
        "eslesmeyen": eslesmeyen,
        "bagsiz_planlar": bagsiz_planlar,
        "yeni_oneriler": yeni_oneriler,
        "uyarilar": uyarilar,
        "yazildi": yazildi,
    }


def sahne_metinleri(sahne: dict[str, Any]) -> dict[str, Any]:
    """Senaryo sahnesinin tum metin alanlarini (baslik, slugline, ozet, olay, replik, ses, serbest_beyan) toplar."""
    s = sahne if isinstance(sahne, dict) else {}
    parcalar: list[str] = [
        str(s.get(k) or "").strip()
        for k in ("baslik", "slugline", "ozet", "olay", "aksiyon", "gorsel", "metin", "kaynak_satir")
    ]
    for r in s.get("replik") or []:
        if isinstance(r, dict):
            parcalar.append(str(r.get("kim") or "").strip())
            parcalar.append(str(r.get("soz") or "").strip())
        elif isinstance(r, str):
            parcalar.append(r.strip())
    ses = s.get("ses") if isinstance(s.get("ses"), dict) else {}
    for k in ("ortam", "efekt"):
        if str(ses.get(k) or "").strip():
            parcalar.append(str(ses[k]).strip())
    sb = s.get("serbest_beyan") if isinstance(s.get("serbest_beyan"), dict) else {}
    for val in sb.values():
        if isinstance(val, str) and val.strip():
            parcalar.append(val.strip())
        elif isinstance(val, list):
            parcalar.extend(str(x).strip() for x in val if str(x or "").strip())

    tr_ham = " . ".join(dict.fromkeys(p for p in parcalar if p))
    tam_temiz = yerine_temizle(tr_ham)
    tam_kamera_temiz = sinematografi_kamera_temizle(tam_temiz)
    return {
        "tr": tr_ham,
        "en": "",
        "tam": tam_temiz,
        "tam_kamera_temiz": tam_kamera_temiz,
        "tokenler": _token_listesi(tam_temiz),
        "tokenler_kamera_temiz": _token_listesi(tam_kamera_temiz),
        "kavramlar": _genislet_kavramlar(tam_temiz),
        "kavramlar_kamera_temiz": _genislet_kavramlar(tam_kamera_temiz),
    }


def sahneyi_bagla(
    sahne: dict[str, Any],
    cont: dict[str, Any],
    plan_baglari: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Tek bir senaryo sahnesi icin 4 gruplu (karakterler, mekan, saat, nesneler) deterministik kimlik eslesmesi."""
    cont = cont if isinstance(cont, dict) else {}
    characters = cont.get("characters") if isinstance(cont.get("characters"), dict) else {}
    locations = cont.get("locations") if isinstance(cont.get("locations"), dict) else {}
    time_of_day = cont.get("time_of_day") if isinstance(cont.get("time_of_day"), dict) else {}
    objects = cont.get("objects") if isinstance(cont.get("objects"), dict) else {}

    bilgi = sahne_metinleri(sahne)

    mevcut_kar = [c for c in (sahne.get("karakterler") or []) if str(c).strip()]
    mevcut_loc = str(sahne.get("mekan") or "").strip()
    mevcut_time = str(sahne.get("saat") or "").strip()
    mevcut_obj = [n for n in (sahne.get("nesneler") or []) if str(n).strip()]

    # Sahneye bagli planlardan gelen (varsa) kimlik baglari
    bag_map = {
        str(b.get("shot")): b
        for b in (plan_baglari or [])
        if isinstance(b, dict) and b.get("shot")
    }
    bagli_planlar = [bag_map[pid] for pid in (sahne.get("planlar") or []) if pid in bag_map]
    plan_kar = [c for b in bagli_planlar for c in (b.get("characters") or []) if c in characters]
    plan_loc = next((str(b.get("location") or "") for b in bagli_planlar if str(b.get("location") or "") in locations), "")
    if plan_loc and acik_deniz_plani_mi(bilgi["tam"]) and rihtim_veya_guverte_mekani_mi(plan_loc, locations.get(plan_loc)):
        plan_loc = ""
    plan_time = next((str(b.get("time") or "") for b in bagli_planlar if str(b.get("time") or "") in time_of_day), "")
    plan_obj = [n for b in bagli_planlar for n in (b.get("props") or []) if n in objects]

    tarihsel = _sureklilik_kalite.tarihsel_donem_mi(_ortak.donem(cont))
    bulunan_kar = _karakter_esles(bilgi, characters)
    bulunan_loc = _mekan_esles(bilgi, locations)
    bulunan_time = _saat_esles(bilgi, time_of_day)
    bulunan_obj = _nesne_esles(bilgi, objects, tarihsel=tarihsel)

    yeni_kar = list(dict.fromkeys([*mevcut_kar, *plan_kar, *bulunan_kar]))
    yeni_loc = mevcut_loc or plan_loc or bulunan_loc
    yeni_time = mevcut_time or plan_time or bulunan_time
    yeni_obj = list(dict.fromkeys([*mevcut_obj, *plan_obj, *bulunan_obj]))

    eklenen: dict[str, Any] = {}
    if yeni_kar != mevcut_kar:
        eklenen["karakterler"] = [c for c in yeni_kar if c not in mevcut_kar]
    if yeni_loc != mevcut_loc:
        eklenen["mekan"] = yeni_loc
    if yeni_time != mevcut_time:
        eklenen["saat"] = yeni_time
    if yeni_obj != mevcut_obj:
        eklenen["nesneler"] = [n for n in yeni_obj if n not in mevcut_obj]

    eslesmeyen_alanlar: list[str] = []
    if locations and not yeni_loc:
        eslesmeyen_alanlar.append("mekan")
    if time_of_day and not yeni_time:
        eslesmeyen_alanlar.append("saat")

    bagsiz = not yeni_kar and not yeni_loc and not yeni_time and not yeni_obj
    return {
        "sahne": str(sahne.get("id") or ""),
        "karakterler": yeni_kar,
        "mekan": yeni_loc,
        "saat": yeni_time,
        "nesneler": yeni_obj,
        "eklenen": eklenen,
        "degisti": bool(eklenen),
        "eslesmeyen_alanlar": eslesmeyen_alanlar,
        "bagsiz": bagsiz,
    }


def sahneleri_bagla(
    film: Path | str,
    *,
    yaz: bool = False,
    kaynak: str | None = None,
    plan_baglari: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """02_senaryo/senaryo.json sahnelerini continuity.json kimliklerine (karakterler, mekan, saat, nesneler) baglar.
    Mevcut dolu alanlari ezmez; onayli senaryoda kaynak='otomatik' iken dosyaya yazmaz."""
    film = Path(film)
    cont = _ortak.json_oku(film / "continuity.json", {}) or {}
    sen_yol = film / "02_senaryo" / "senaryo.json"
    sen = _ortak.json_oku(sen_yol, {}) or {}
    sahneler = sen.get("sahneler") if isinstance(sen.get("sahneler"), list) else []

    kimlik_var = any(
        isinstance(cont.get(g), dict) and bool(cont.get(g))
        for g in ("characters", "locations", "objects", "time_of_day")
    )
    if not sahneler or not kimlik_var:
        return {
            "sahneler": [],
            "guncellenen": [],
            "eslesmeyen": [],
            "bagsiz_sahneler": [],
            "uyarilar": [],
            "yazildi": False,
        }

    if plan_baglari is None:
        sl = _ortak.json_oku(film / "03_previz" / "shotlist.json", {}) or {}
        plan_baglari = [
            {
                "shot": s.get("id"),
                "characters": s.get("characters") or [],
                "location": s.get("location") or "",
                "time": s.get("time") or "",
                "props": s.get("props") or [],
            }
            for s in (sl.get("shots") or [])
            if isinstance(s, dict) and s.get("id")
        ]

    sonuclar: list[dict[str, Any]] = []
    sonuc_map: dict[str, dict[str, Any]] = {}
    guncellenen: list[str] = []
    eslesmeyen: list[dict[str, Any]] = []
    bagsiz_sahneler: list[str] = []
    uyarilar: list[str] = []

    for s in sahneler:
        if not isinstance(s, dict) or not s.get("id"):
            continue
        r = sahneyi_bagla(s, cont, plan_baglari=plan_baglari)
        sonuclar.append(r)
        sonuc_map[s["id"]] = r
        if r["degisti"]:
            guncellenen.append(s["id"])
        if r["bagsiz"]:
            bagsiz_sahneler.append(s["id"])
            eslesmeyen.append({"sahne": s["id"], "alanlar": ["karakterler", "mekan", "saat", "nesneler"], "bagsiz": True})
        elif r["eslesmeyen_alanlar"]:
            eslesmeyen.append({"sahne": s["id"], "alanlar": r["eslesmeyen_alanlar"], "bagsiz": False})

    yazildi = False
    neden = ""
    if yaz and guncellenen:
        hikaye_j = _ortak.json_oku(film / "02_senaryo" / "hikaye.json", {}) or {}
        sen_meta = hikaye_j.get("senaryo") if isinstance(hikaye_j.get("senaryo"), dict) else {}
        onayli = bool(sen_meta.get("durum") == "onayli" or sen_meta.get("onay"))
        if onayli and kaynak == "otomatik":
            neden = "senaryo onayli: pilot onayli senaryoya yazmaz; yonetmen uygulayip yeniden onaylar"
        else:
            import _senaryo
            if sen_yol.exists():
                _senaryo.yedekle_v1(sen_yol)
            yeni_sahneler = []
            for s in sahneler:
                sid = s.get("id") if isinstance(s, dict) else None
                r = sonuc_map.get(sid) if sid else None
                if r and r["degisti"]:
                    s = {
                        **s,
                        "karakterler": r["karakterler"],
                        "mekan": r["mekan"],
                        "saat": r["saat"],
                        "nesneler": r["nesneler"],
                    }
                yeni_sahneler.append(s)
            _senaryo.kaydet(film, {**sen, "sahneler": yeni_sahneler})
            yazildi = True

    out: dict[str, Any] = {
        "sahneler": sonuclar,
        "guncellenen": guncellenen,
        "eslesmeyen": eslesmeyen,
        "bagsiz_sahneler": bagsiz_sahneler,
        "uyarilar": uyarilar,
        "yazildi": yazildi,
    }
    if neden:
        out["neden"] = neden
    return out
