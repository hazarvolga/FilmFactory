"""Tarif Motoru v2 belirlenimci oz-denetim modulu (sifir LLM, %100 deterministik).

Karakter Kimlik Kilidi (tur + 12 gorsel alan) ciktilarini su yedi kurala gore denetler:
  a. Bos alan (insan: yalniz `tasinan` 'none' olabilir; hayvan/yaratik: kiyafet, ayakkabi, eller, tasinan 'none' olabilir)
  b. Kelime esigi (insan 45-90 kelime; hayvan/yaratik 20-90 kelime)
  c. Mekan / eylem / hava sizintisi (sabit sozluk + filmin mekan kartlari)
  d. Benzetme / tur hijyeni (-like, gibi, ghostly, monstrous, beastly)
  e. Donemle celisen modern sozcukler + Look DNA `yasakli_terimler`
  f. Sayi korunumu (kaynak tarifteki adet sayilari)
  g. Kardes kart benzerligi ve kardes ad sizintisi

Donus: {"gecti": bool, "sorunlar": [...], "geri_bildirim_en": str, "neden_tr": str}.
"""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

import _karakter
import _kart_profil as profil
import _sureklilik

INSAN_MIN_KELIME = 45
DIGER_MIN_KELIME = 20
MAKS_KELIME = 90

_TR_KATLA = str.maketrans("çğıöşüâîÇĞİÖŞÜ", "cgiosuaicgiosu")
_DURAK = frozenset({
    "the", "and", "with", "from", "into", "that", "this", "over", "under", "wearing", "worn", "dark", "light",
    "deep", "pale", "soft", "hard", "thick", "thin", "long", "short", "high", "low", "fine", "heavy", "small",
    "large", "wide", "narrow", "rough", "smooth", "clean", "dirty", "weathered", "aged", "natural", "muted",
    "faint", "subtle", "slightly", "very", "around", "near", "their", "his", "her", "its", "bir", "ile", "icin",
    "olan", "ama", "daha", "cok", "gibi",
})

# Mekan sozcukleri: kiyafet/doku tamlamalarinda yanlis pozitif uretmeyen dikkatli desenler.
_MEKAN_RE = re.compile(
    r"\b(?:"
    r"cobblestones?|streets?|alleys?(?!\s+(?:cat|cats|tomcat|tomcats|kitten|kittens))|alleyways?|sidewalks?|pavements?|roads?|highways?|boulevards?|avenues?|"
    r"decks?(?!\s+shoes?)|gangplanks?|rooms?|cabins?|corridors?|hallways?|piers?|quays?|wharfs?|wharves|docks?|harbou?rs?|"
    r"shipyards?|boatyards?|taverns?|castles?|palaces?|towers?|churches?|mosques?|cathedrals?|markets?|"
    r"courtyards?|town\s+squares?|market\s+squares?|city\s+squares?|public\s+squares?|"
    r"forests?(?![-\s]+green)|woods|woodlands?|jungles?|deserts?(?![-\s]+(?:tan|sand|beige|ochre|brown))|beaches?|cliffs?|mountains?|villages?|towns?|cities|"
    r"buildings?|ceilings?|floors?(?!-length)|walls?|windows?|doors?|staircases?|stairs|bridges?|"
    r"backgrounds?|backdrops?|landscapes?|skylines?|horizons?|albanian"
    r")\b",
    re.IGNORECASE,
)

# Sahne eylemi desenleri: duragan kiyafet/aksesuar ifadelerini ("carrying a satchel", "walking cane",
# "riding boots", "scar running down cheek") korur, gercek sahne eylemini yakalar.
_EYLEM_RE = re.compile(
    r"\b(?:"
    r"walking(?!\s+(?:stick|cane|staff|boots?|shoes?))|"
    r"(?<!scar\s)(?<!line\s)(?<!seam\s)(?<!stripe\s)(?<!crease\s)(?<!vein\s)"
    r"running(?!\s+(?:down|along|across|from|through)\s+(?:his|her|its|the)\s+"
    r"(?:cheek|face|jaw|brow|forehead|arm|hand|back|leg|coat|cloak|sleeve|jacket|boot|nose|chin|neck))|"
    r"sprinting|jogging|striding|marching|crawling|climbing|jumping|leaping|fleeing|chasing|pursuing|"
    r"escaping|emerging|entering|exiting|approaching|advancing|retreating|wandering|strolling|pacing|"
    r"emerges?(?:\s+(?:from|out\s+of|through|into)\s+(?:(?:the|a|an)\s+)?[\w-]+(?:\s+[\w-]+){0,3})?|"
    r"ascends?(?:\s+(?:the|a|an)\s+[\w-]+(?:\s+(?:to|toward|towards|onto|into)\s+(?:(?:the|a|an)\s+)?[\w-]+(?:\s+[\w-]+){0,2})?)?|"
    r"descends?(?:\s+(?:the|a|an)\s+[\w-]+(?:\s+(?:to|into|from)\s+(?:(?:the|a|an)\s+)?[\w-]+(?:\s+[\w-]+){0,2})?)?|"
    r"traces?\s+(?:a|an|the|his|her)\s+(?:course|route|path|line|map)(?:\s+(?:on|across|over)\s+(?:a|an|the)\s+[\w-]+(?:\s+[\w-]+){0,3})?|"
    r"boards?\s+(?:the|a|an)\s+(?:ship|galleon|boat|deck|vessel|train|bus|carriage)|"
    r"steps?\s+(?:onto|into|over|through|off)\s+(?:(?:the|a|an)\s+)?[\w-]+(?:\s+[\w-]+){0,2}|"
    r"stepping\s+(?:onto|into|over|through)|"
    r"struggling|fighting(?!\s+(?:knife|dagger|gloves?))|battling|attacking|striking|swinging\s+at|"
    r"shooting|firing|aiming\s+at|throwing|pushing|pulling|dragging|hauling|rowing|steering|sailing|"
    r"driving|riding\s+(?:a|an|the)|shouting|screaming|yelling|crying\s+out|whispering|speaking|talking|"
    r"laughing|weeping|sobbing|eating|drinking|smoking\s+a|reading\s+(?:a|an|the)|writing\s+(?:on|in|a)|"
    r"drawing\s+(?:on|a)|turning\s+(?:a|the)\s+page|"
    r"standing\s+(?:in|on|at|by|near|beside|under|before|inside|outside)|"
    r"sitting\s+(?:in|on|at|by|beside)|kneeling\s+(?:in|on|at|before)|lying\s+(?:in|on)|"
    r"leaning\s+against|hiding\s+(?:in|behind|under)|waiting\s+(?:in|at|by|for)|"
    r"(?:looking|staring)\s+(?:out|across|toward|towards|at\s+the\s+(?:sea|sky|horizon|street|window|door))"
    r")\b",
    re.IGNORECASE,
)

# Hava, zaman ve ortam isigi sizintisi ("storm-grey", "midnight-blue", "sun-weathered" masumdur).
_HAVA_RE = re.compile(
    r"\b(?:"
    r"raining|rainstorm|downpour|drizzle|drizzling|snowing|snowstorm|blizzard|hailing|thunderstorm|lightning|"
    r"foggy|misty|overcast|stormy\s+(?:sky|night|sea|weather|clouds?)|"
    r"heavy\s+(?:rain|fog|mist|snow|clouds?)|thick\s+(?:fog|mist)|sea\s+(?:fog|mist|spray)|"
    r"(?:in|from|through|out\s+of)\s+(?:the\s+)?(?:rain|fog|mist|snow|storm|darkness|shadows)|"
    r"moonlit|moonlight|sunlit|sunlight|starlit|starlight|candlelit|lantern[- ]lit|torchlit|backlit|rim[- ]lit|"
    r"at\s+(?:night|midnight|dawn|dusk|sunset|sunrise|noon|twilight)|"
    r"under\s+(?:the\s+)?(?:moon|full\s+moon|stars|storm\s+clouds|rain|lantern|streetlights?)|"
    r"during\s+(?:a\s+)?(?:storm|night)|nighttime|daytime|golden\s+hour|blue\s+hour|chiaroscuro"
    r")\b",
    re.IGNORECASE,
)

# Benzetme / tur hijyeni
_BENZETME_EN_RE = re.compile(
    r"\b(?:[a-zA-Z]+-like|ghostly|monstrous|beastly|gibi|"
    r"like\s+(?:a|an)\s+(?:ghost|monster|beast|demon|shadow|phantom|spirit|wolf|cat|rat|corpse|statue|doll|skeleton|wraith|specter|spectre))\b",
    re.IGNORECASE,
)
_BENZETME_TR_RE = re.compile(r"\bgibi\b", re.IGNORECASE)

# Tarihsel donem belirtecleri
_TARIHSEL_DONEM_RE = re.compile(
    r"\b(?:"
    r"(?:1[0-9]|[1-9])(?:st|nd|rd|th)[- ]century|"
    r"(?:1[0-9]|[1-9])\.\s*(?:yy|y[uü]zy[iı]l)|"
    r"1[0-8]\d\d|19[01]\d|\d{3,4}\s*(?:bc|bce|ad|m[oö])|"
    r"ottoman|osmanl[iı]|medieval|middle\s+ages|orta\s*[cç]a[gğ]|victorian|edwardian|georgian|tudor|"
    r"elizabethan|renaissance|r[oö]nesans|baroque|barok|ancient|antik|antiquity|classical|roman|greek|"
    r"byzantine|bizans|seljuk|sel[cç]uklu|viking|feudal|samurai|edo|ming|qing|"
    r"bronze\s+age|iron\s+age|stone\s+age|prehistoric|tarih\s*[oö]ncesi|age\s+of\s+sail|colonial|"
    r"napoleonic|regency|frontier|wild\s+west"
    r")\b",
    re.IGNORECASE,
)

MODERN_SOZCUKLER: tuple[str, ...] = (
    "jeans", "denim", "zipper", "zippers", "zipped", "sneakers", "sneaker",
    "t-shirt", "tshirt", "tee shirt", "hoodie", "hoodies", "plastic", "nylon",
    "polyester", "velcro", "sunglasses", "wristwatch", "smartwatch", "smartphone",
    "cellphone", "mobile phone", "neon", "acrylic", "vinyl", "cargo", "tactical",
    "kevlar", "spandex", "tracksuit", "windbreaker", "baseball cap", "headphones",
    "earbuds", "gore-tex",
    "overcoat", "overcoats", "trench coat", "trenchcoat", "business coat", "modern coat",
    "suit jacket", "blazer", "blazers", "business suit", "tuxedo", "necktie",
    "polo shirt", "sweatshirt", "sweatpants", "leggings", "parka", "puffer jacket",
    "bomber jacket", "cowboy hat", "fedora", "wide-brimmed western hat", "western hat",
    "stetson", "trilby", "beanie", "camera", "cameras", "digital camera", "dslr",
    "camcorder", "laptop", "tablet", "ipad", "flashlight", "microphone",
)
_OSMANLI_ANAKRONIZM_SOZCUKLER: tuple[str, ...] = (
    "top hat", "bowler hat", "tricorne", "tricorn", "frock coat", "tailcoat",
    "peacoat", "pea coat", "raincoat", "mackintosh", "cowboy boots",
    "double-breasted coat", "wide lapels",
)
_OSMANLI_DONEM_RE = re.compile(r"\b(?:ottoman|osmanl[iı]|seljuk|sel[cç]uklu|byzantine|bizans)\b", re.IGNORECASE)
_MODERN_RE = re.compile(
    r"(?<!\w)(?:" + "|".join(re.escape(w) for w in MODERN_SOZCUKLER) + r")(?!\w)",
    re.IGNORECASE,
)
_OSMANLI_ANAKRONIZM_RE = re.compile(
    r"(?<!\w)(?:" + "|".join(re.escape(w) for w in _OSMANLI_ANAKRONIZM_SOZCUKLER) + r")(?!\w)",
    re.IGNORECASE,
)

# Mekan kartlarindan cikarilirken genel sifat/rol/zaman sozcukleri karakter alaninda yanlis pozitif uretmesin.
_MEKAN_GENEL_ATLA = frozenset({
    "setting", "place", "area", "scene", "location", "space", "zone", "part", "section", "side", "main",
    "lower", "upper", "inner", "outer", "open", "closed", "dark", "light", "wet", "dry", "old", "new",
    "big", "small", "night", "midnight", "dawn", "dusk", "day", "storm", "fog", "rain", "sea", "water",
    "stone", "wood", "wooden", "oak", "iron", "brass", "gold", "silver", "black", "white", "red", "blue",
    "captain", "sailor", "king", "queen", "man", "woman", "child", "ottoman", "turkish", "century",
    "gece", "gunduz", "sabah", "aksam", "firtina", "sis", "yagmur", "deniz", "tas", "ahsap", "siyah",
    "kara", "beyaz", "kirmizi", "mavi", "ic", "dis", "alt", "ust", "ana", "top", "eski", "yeni", "buyuk",
    "kucuk", "kaptan", "gemi", "kalyon",
})

_SAYI_SOZCUKLERI: dict[str, tuple[str, ...]] = {
    "1": ("one", "single"), "2": ("two", "twin", "pair", "double"), "3": ("three", "triple"),
    "4": ("four",), "5": ("five",), "6": ("six",), "7": ("seven",), "8": ("eight",),
    "9": ("nine",), "10": ("ten",), "11": ("eleven",), "12": ("twelve", "dozen"),
    "13": ("thirteen",), "14": ("fourteen",), "15": ("fifteen",), "16": ("sixteen",),
    "17": ("seventeen",), "18": ("eighteen",), "19": ("nineteen",), "20": ("twenty",),
}
_YAS_VE_SIRA_RE = re.compile(
    r"\b(?:\d+\s*\.\s*(?:yy|y[uü]zy[iı]l)\w*|"
    r"\d0['’]?(?:lar[ıi]?\w*|ler[i]?\w*|l[ıiuü]\w*)|"
    r"\d0['’]?s|"
    r"\d{1,2}\s*['’]?ya[sş]\w*|"
    r"\d{1,2}\s+ya[sş]\w*|"
    r"age\s+\d{1,2}|"
    r"\d{1,2}[- ]year[- ]old|"
    r"(?:1\d{3}|20\d{2}))\b",
    re.IGNORECASE,
)


def tarihsel_donem_mi(donem: str) -> bool:
    """Donem tarih oncesi / tarihsel (19. yy ve oncesi, Ottoman/Osmanli, medieval, Victorian vb.) mi?"""
    return bool(_TARIHSEL_DONEM_RE.search(str(donem or "")))


def _sozcuk_kumesi(*metinler: str) -> set[str]:
    sade = " ".join(str(m or "") for m in metinler).translate(_TR_KATLA).lower()
    return {w for w in re.findall(r"[a-z0-9]{4,}", sade) if w not in _DURAK}


def _govdeler(kelimeler: set[str]) -> set[str]:
    return {w[:5] for w in kelimeler}


def _mekan_anahtarlari(
    mekan_kartlari: Mapping[str, Any] | Sequence[str] | None,
    kendi_kelimeler: set[str],
) -> list[str]:
    """Filmin mekan kartlarindan ayirt edici mekan kimlik sozcuklerini (yanlis pozitif uretmeyecek sekilde) toplar."""
    if not mekan_kartlari:
        return []
    anahtarlar: list[str] = []
    if isinstance(mekan_kartlari, Mapping):
        ogeler = list(mekan_kartlari.items())
    else:
        ogeler = [(str(m), {}) for m in mekan_kartlari]
    for mid, kayit in ogeler:
        id_parcalari = [p for p in str(mid).translate(_TR_KATLA).lower().split("_") if len(p) >= 4]
        for p in id_parcalari:
            if p not in _MEKAN_GENEL_ATLA and p not in kendi_kelimeler:
                anahtarlar.append(p)
        if isinstance(kayit, dict):
            etiket = str(kayit.get("tr") or "").split(",")[0].strip()
            for w in re.findall(r"[A-Za-zçğıöşüÇĞİÖŞÜ]{4,}", etiket):
                sade = w.translate(_TR_KATLA).lower()
                if w[:1].isupper() and sade not in _MEKAN_GENEL_ATLA and sade not in kendi_kelimeler:
                    anahtarlar.append(sade)
    return list(dict.fromkeys(anahtarlar))


def _adet_sayilari(kaynak: str, donem: str) -> set[str]:
    """Kaynak tarifteki adet sayilari (donem sayilari, yuzyil siralari, 4 haneli yillar ve yaslar haric)."""
    temiz = _YAS_VE_SIRA_RE.sub(" ", str(kaynak or ""))
    donem_sayilari = set(re.findall(r"\d+", str(donem or "")))
    return set(re.findall(r"\b\d+\b", temiz)) - donem_sayilari


def _sayi_var_mi(sayi: str, desc_en: str) -> bool:
    if re.search(rf"\b{re.escape(sayi)}\b", desc_en):
        return True
    esler = _SAYI_SOZCUKLERI.get(sayi, ())
    return any(re.search(rf"\b{re.escape(w)}\b", desc_en, re.IGNORECASE) for w in esler)


def _cumlecikler(metin: str) -> list[str]:
    return [re.sub(r"\s+", " ", p).strip().lower() for p in re.split(r"[.,;]+", str(metin or "")) if len(p.split()) >= 6]


def _kardes_tarif(kayit: Any) -> tuple[str, str]:
    if isinstance(kayit, dict):
        return (
            str(kayit.get("description") or kayit.get("lock_tokens") or kayit.get("tarif") or "").strip(),
            str(kayit.get("tr") or "").split(",")[0].strip(),
        )
    return str(kayit or "").strip(), ""


def denetle(
    hedef: str | Mapping[str, Any],
    *,
    tur: str = "",
    alanlar: Mapping[str, Any] | None = None,
    donem: str = "",
    yasakli_terimler: Sequence[str] = (),
    mekan_kartlari: Mapping[str, Any] | Sequence[str] | None = None,
    kardes_kartlar: Mapping[str, Any] | None = None,
    kaynak_tarif: str = "",
    item_id: str = "",
    etiket_tr: str = "",
    desc_tr: str = "",
) -> dict[str, Any]:
    """Karakter tarifini ve (varsa) 12 gorsel alanini 7 kurala gore belirlenimci olarak denetler.
    Donus: {"gecti": bool, "sorunlar": list[dict], "geri_bildirim_en": str, "neden_tr": str}."""
    if isinstance(hedef, Mapping):
        desc_en = str(hedef.get("desc_en") or hedef.get("description") or "").strip()
        tur = str(tur or hedef.get("tur") or "").strip() or _karakter.karakter_turu(hedef)
        if alanlar is None and isinstance(hedef.get("alanlar"), Mapping):
            alanlar = hedef["alanlar"]
        if not desc_tr:
            desc_tr = str(hedef.get("desc_tr") or hedef.get("tr") or "").strip()
    else:
        desc_en = str(hedef or "").strip()
        tur = str(tur or "").strip() or _karakter.karakter_turu(desc_en)

    sorunlar: list[dict[str, str]] = []

    def ekle(kural: str, mesaj_en: str, mesaj_tr: str) -> None:
        sorunlar.append({"kural": kural, "mesaj_en": mesaj_en, "mesaj_tr": mesaj_tr})

    # a. Tur ve bos alan kontrolu
    if tur not in profil.KARAKTER_TURLERI:
        ekle(
            "gecersiz_tur",
            f"Invalid character tur {tur!r}; must be one of insan, hayvan, yaratik.",
            f"Geçersiz karakter türü: {tur!r}",
        )
        etkin_tur = "insan"
    else:
        etkin_tur = tur

    serbest = profil.INSAN_SERBEST_BOS if etkin_tur == "insan" else profil.HAYVAN_SERBEST_BOS
    en_parcalar: list[str] = [desc_en] if desc_en else []

    if alanlar is not None:
        eksik: list[str] = []
        tr_sizinti: list[str] = []
        for a in profil.KARAKTER_GORSEL_ALANLARI:
            val = str(alanlar.get(a) or "").strip()
            if val.lower() in profil.BOS_DEGERLER:
                if a not in serbest:
                    eksik.append(a)
            else:
                en_parcalar.append(val)
                if profil.TURKCE_HARF.search(val):
                    tr_sizinti.append(a)
        if eksik:
            ekle(
                "bos_alan",
                f"Missing required visual fields for {etkin_tur}: {', '.join(eksik)}. Fill every required field with a concrete English visual phrase.",
                f"Eksik görsel alanlar: {', '.join(eksik)}",
            )
        if tr_sizinti:
            ekle(
                "turkce_sizinti",
                f"Turkish characters found in English fields: {', '.join(tr_sizinti)}. Write plain fields in ENGLISH ONLY.",
                f"İngilizce alanda Türkçe harf kaldı: {', '.join(tr_sizinti)}",
            )
    elif not desc_en:
        ekle("bos_alan", "English description is empty.", "İngilizce karakter tarifi boş")

    if desc_en and profil.TURKCE_HARF.search(desc_en) and not any(s["kural"] == "turkce_sizinti" for s in sorunlar):
        ekle(
            "turkce_sizinti",
            "Turkish characters found in the English description. Write English fields in ENGLISH ONLY.",
            "İngilizce tarifte Türkçe harf kaldı",
        )

    tam_en = " ".join(en_parcalar)

    if etkin_tur == "hayvan" and _sureklilik.HAYVANA_YASAK.search(tam_en):
        eslesen = sorted({m.group(0).lower() for m in _sureklilik.HAYVANA_YASAK.finditer(tam_en)})
        ekle(
            "hayvan_hijyeni",
            f"Animal character contains human features or clothing ({', '.join(eslesen[:5])}). Describe natural animal anatomy and coat only; set kiyafet, ayakkabi, eller, tasinan to 'none'.",
            f"Hayvan karakterde giysi veya insan özelliği geçti: {', '.join(eslesen[:5])}",
        )

    # b. Kelime esigi
    kelime = len(desc_en.split())
    min_kelime = INSAN_MIN_KELIME if etkin_tur == "insan" else DIGER_MIN_KELIME
    if kelime < min_kelime:
        ekle(
            "kelime_sayisi",
            f"Compiled English description is too short ({kelime} words; must be {min_kelime}-{MAKS_KELIME} words for {etkin_tur}). Add concrete visual details to the fields.",
            f"İngilizce tarif çok kısa ({kelime} kelime; en az {min_kelime} kelime olmalı)",
        )
    elif kelime > MAKS_KELIME:
        ekle(
            "kelime_sayisi",
            f"Compiled English description is too long ({kelime} words; max {MAKS_KELIME} words). Tighten each field to 3-7 concrete words.",
            f"İngilizce tarif çok uzun ({kelime} kelime; en fazla {MAKS_KELIME} kelime olmalı)",
        )

    # c. Mekan / eylem / hava sizintisi (sabit sozluk + mekan kartlari)
    sizinti: list[str] = []
    for regex in (_MEKAN_RE, _EYLEM_RE, _HAVA_RE):
        for m in regex.finditer(tam_en):
            tok = m.group(0).strip().lower()
            if tok not in sizinti:
                sizinti.append(tok)

    kendi_kelimeler = _sozcuk_kumesi(item_id.replace("_", " "), etiket_tr, donem)
    mekan_sozcukleri = _mekan_anahtarlari(mekan_kartlari, kendi_kelimeler)
    sade_en = tam_en.translate(_TR_KATLA).lower()
    for mk in mekan_sozcukleri:
        if re.search(rf"\b{re.escape(mk)}\b", sade_en) and mk not in sizinti:
            sizinti.append(mk)

    if sizinti:
        ornek_sizinti = ", ".join(sizinti[:6])
        ekle(
            "mekan_eylem_hava",
            f"Location, scene action or weather leaked into character fields ({ornek_sizinti}). Remove all places, actions and weather from character fields; put stripped phrases in ayiklanan.",
            f"Karakter tarifine mekân, eylem veya hava sözcüğü sızdı: {ornek_sizinti}",
        )

    # d. Benzetme / tur hijyeni
    benzetmeler: list[str] = []
    for m in _BENZETME_EN_RE.finditer(tam_en):
        tok = m.group(0).strip().lower()
        if tok not in benzetmeler:
            benzetmeler.append(tok)
    if desc_tr and _BENZETME_TR_RE.search(desc_tr):
        if "gibi" not in benzetmeler:
            benzetmeler.append("gibi")
    if benzetmeler:
        ornek_b = ", ".join(benzetmeler[:5])
        ekle(
            "benzetme_hijyeni",
            f"Vague simile or species-confusing adjective found ({ornek_b}). Replace similes with concrete physical traits (e.g. 'gaunt, pale, hollow-cheeked' instead of 'ghost-like' or 'hayalet gibi').",
            f"Belirsiz benzetme kullanıldı (somut fiziksel özellik yazılmalı): {ornek_b}",
        )

    # e. Donemle celisen modern sozcukler + Look DNA yasakli_terimler
    if tarihsel_donem_mi(donem):
        modern_set = {m.group(0).lower() for m in _MODERN_RE.finditer(tam_en)}
        if _OSMANLI_DONEM_RE.search(str(donem or "")):
            modern_set |= {m.group(0).lower() for m in _OSMANLI_ANAKRONIZM_RE.finditer(tam_en)}
        modern = sorted(modern_set)
        if modern:
            ekle(
                "donem_celiskisi",
                f"Anachronistic or modern terms contradict the historical era '{donem}': {', '.join(modern[:6])}. Replace with authentic period materials, headgear and garments.",
                f"Dönemle çelişen anakronik/modern sözcük bulundu: {', '.join(modern[:6])}",
            )

    yasak_bulunan: list[str] = []
    for terim in yasakli_terimler or ():
        t = str(terim or "").strip()
        if t and re.search(rf"(?<!\w){re.escape(t)}(?!\w)", tam_en, re.IGNORECASE):
            if t not in yasak_bulunan:
                yasak_bulunan.append(t)
    if yasak_bulunan:
        ekle(
            "yasakli_terim",
            f"Forbidden Look DNA terms found: {', '.join(yasak_bulunan[:6])}. Remove these terms completely.",
            f"Look DNA yasaklı terimi bulundu: {', '.join(yasak_bulunan[:6])}",
        )

    # f. Sayi korunumu
    if kaynak_tarif:
        sayilar = _adet_sayilari(kaynak_tarif, donem)
        eksik_sayi = sorted(s for s in sayilar if not _sayi_var_mi(s, desc_en))
        if eksik_sayi:
            ekle(
                "sayi_korunumu",
                f"Exact count(s) from the source description were dropped or changed: {', '.join(eksik_sayi)}. Keep every original count.",
                f"Kaynak tarifteki sayı korunmadı: {', '.join(eksik_sayi)}",
            )

    # g. Kardes kart benzerligi ve kardes ad sizintisi
    if kardes_kartlar:
        donem_kelimeler = _sozcuk_kumesi(donem)
        aday_govdeler = _govdeler(_sozcuk_kumesi(tam_en, desc_tr))
        aday_icerik = _sozcuk_kumesi(desc_en) - donem_kelimeler
        aday_cumleler = set(_cumlecikler(desc_en))
        kardes_adi_hit: list[str] = []
        kardes_benzer_hit: list[str] = []

        for sid, sentry in kardes_kartlar.items():
            if item_id and sid == item_id:
                continue
            s_desc, s_etiket = _kardes_tarif(sentry)
            kisa_etiket = s_etiket if 0 < len(s_etiket.split()) <= 4 else ""

            def _ayri_govde(metin: str) -> set[str]:
                return _govdeler({w for w in _sozcuk_kumesi(metin) if not any(w in o or o in w for o in kendi_kelimeler)})

            id_g = _ayri_govde(str(sid).replace("_", " "))
            et_g = _ayri_govde(kisa_etiket)
            if (id_g and id_g <= aday_govdeler) or (et_g and et_g <= aday_govdeler):
                kardes_adi_hit.append(str(sid))

            if len(s_desc.split()) >= 10:
                s_icerik = _sozcuk_kumesi(s_desc) - donem_kelimeler
                s_cumleler = set(_cumlecikler(s_desc))
                ortak_cumle = aday_cumleler & s_cumleler
                benzer_oran = (len(aday_icerik & s_icerik) / len(aday_icerik | s_icerik)) if (aday_icerik and s_icerik) else 0.0
                kapsama = (len(aday_icerik & s_icerik) / min(len(aday_icerik), len(s_icerik))) if (len(aday_icerik) >= 12 and len(s_icerik) >= 12) else 0.0
                if ortak_cumle or benzer_oran >= 0.65 or kapsama >= 0.80:
                    kardes_benzer_hit.append(str(sid))

        if kardes_adi_hit:
            ekle(
                "kardes_adi",
                f"Do not name other characters in this card: {', '.join(kardes_adi_hit[:4])}. Describe ONLY this character.",
                f"Başka bir karakterin adı geçti: {', '.join(kardes_adi_hit[:4])}",
            )
        if kardes_benzer_hit:
            ekle(
                "kardes_benzerligi",
                f"Description overlaps too heavily with sibling character(s): {', '.join(kardes_benzer_hit[:4])}. Make this character visually distinct.",
                f"Tarif başka bir karakter kartıyla aşırı örtüşüyor: {', '.join(kardes_benzer_hit[:4])}",
            )

    if not sorunlar:
        return {"gecti": True, "sorunlar": [], "geri_bildirim_en": "", "neden_tr": ""}

    geri_bildirim_en = (
        "Self-check failed. Fix every issue below and return the complete valid JSON again:\n"
        + "\n".join(f"- {s['mesaj_en']}" for s in sorunlar)
    )
    neden_tr = "; ".join(dict.fromkeys(s["mesaj_tr"] for s in sorunlar))
    return {
        "gecti": False,
        "sorunlar": sorunlar,
        "geri_bildirim_en": geri_bildirim_en,
        "neden_tr": neden_tr,
    }


# ------------------------------------------------------------------ belirlenimci tarif temizligi (sayfa paneli oncesi)
# Mevcut _MEKAN_RE, _EYLEM_RE, _HAVA_RE ve _BENZETME_EN_RE desenlerini tek kaynak olarak yeniden kullanir.
_HAVA_ZEMIN_SIFAT_RE = re.compile(
    r"\b(?:"
    r"(?:rain|water|seawater|storm|mud|snow|frost)[-\s]+"
    r"(?:soaked|drenched|slicked|streaked|covered|caked|splattered|stained|dusted|wet)|"
    r"salt[-\s]+(?:soaked|drenched|wet)|"
    r"dripping[-\s]+wet|waterlogged|drenched|soaked|muddy|soggy|dripping|rainy|wet"
    r")\b",
    re.IGNORECASE,
)
_GOZ_SONRA_RE = re.compile(r"^\s*(?:eyes?|iris(?:es)?|gaze|stare|pupils?)\b", re.IGNORECASE)
_MEKAN_ON_EDAT = (
    r"(?:(?:while|amidst?|through|along|across|against|beside|behind|near|under|over|into|onto|from|in|on|at|by)\s+)?"
    r"(?:(?:the|a|an|this|that)\s+)?"
    r"(?:(?:narrow|wide|dark|dim|cold|damp|stone|cobbled|foggy|misty|muddy|rainy|wet|empty|crowded|old|ancient|"
    r"cramped|wooden|albanian)\s+)*"
)
_MEKAN_TEMIZ_RE = re.compile(f"{_MEKAN_ON_EDAT}(?:{_MEKAN_RE.pattern})", re.IGNORECASE)
_HAVA_TEMIZ_RE = re.compile(
    r"(?:(?:while|in|on|at|under|during|amidst?)\s+)?(?:(?:the|a|an)\s+)?" + f"(?:{_HAVA_RE.pattern})",
    re.IGNORECASE,
)
_EYLEM_TEMIZ_RE = re.compile(r"(?:(?:while|and)\s+)?" + f"(?:{_EYLEM_RE.pattern})", re.IGNORECASE)
_OKSUZ_KENAR_RE = re.compile(
    r"^(?:and|or|while|amidst?|through|along|across|against|beside|behind|near|under|over|into|onto|from|with|in|on|at|by|of|the|a|an)\b\s*|"
    r"\s*\b(?:and|or|while|amidst?|through|along|across|against|beside|behind|near|under|over|into|onto|from|with|in|on|at|by|of|the|a|an)$",
    re.IGNORECASE,
)
_TEMIZ_DURAK = frozenset({
    "and", "or", "while", "amid", "amidst", "through", "along", "across", "against", "beside", "behind",
    "near", "under", "over", "into", "onto", "from", "with", "in", "on", "at", "by", "of", "the", "a", "an",
    "this", "that", "these", "those", "very", "dark", "light", "heavy", "thick", "cold", "damp", "narrow", "wide",
})


def _ekle_tekil(hedef: list[str], gorulen: set[str], metin: str) -> None:
    s = re.sub(r"\s+", " ", str(metin or "")).strip(" ,;.-")
    if s and s.lower() not in gorulen:
        hedef.append(s)
        gorulen.add(s.lower())


def _parca_temizle(
    parca: str,
    zaten_gaunt: bool,
    ek_mekan_re: re.Pattern | None = None,
) -> tuple[str, list[str], bool, bool]:
    """Tek bir virgul/noktali virgul parcasindan mekan/eylem/hava ve benzetmeleri ayiklar.
    Donus: (temiz_parca, ayiklananlar, degisti, gaunt_kullanildi)."""
    ham = parca.strip()
    if not ham:
        return "", [], False, zaten_gaunt
    metin = ham
    eklenen: list[str] = []
    gorulen: set[str] = set()
    degisti = False
    gaunt_var = zaten_gaunt or bool(re.search(r"\bgaunt\b", metin, re.IGNORECASE))

    def _benzetme_degistir(m: re.Match) -> str:
        nonlocal degisti, gaunt_var
        tok = m.group(0).strip()
        _ekle_tekil(eklenen, gorulen, tok)
        degisti = True
        if "ghost" in tok.lower():
            if _GOZ_SONRA_RE.match(metin[m.end():]):
                return " " if re.search(r"\bpale\b", metin, re.IGNORECASE) else "pale"
            if not gaunt_var:
                gaunt_var = True
                return "gaunt"
        return " "

    if _BENZETME_EN_RE.search(metin):
        metin = _BENZETME_EN_RE.sub(_benzetme_degistir, metin)

    def _cikar(m: re.Match) -> str:
        nonlocal degisti
        _ekle_tekil(eklenen, gorulen, m.group(0))
        degisti = True
        return " "

    for kontrol_re, temiz_re in (
        (_HAVA_RE, _HAVA_TEMIZ_RE),
        (_EYLEM_RE, _EYLEM_TEMIZ_RE),
        (_MEKAN_RE, _MEKAN_TEMIZ_RE),
        (_HAVA_ZEMIN_SIFAT_RE, _HAVA_ZEMIN_SIFAT_RE),
    ):
        if kontrol_re.search(metin):
            metin = temiz_re.sub(_cikar, metin)

    if ek_mekan_re is not None and ek_mekan_re.search(metin):
        metin = ek_mekan_re.sub(_cikar, metin)

    if not degisti:
        return ham, [], False, gaunt_var

    metin = re.sub(r"\s+", " ", metin).strip(" ,;.-")
    while True:
        yeni = _OKSUZ_KENAR_RE.sub("", metin).strip(" ,;.-")
        if yeni == metin:
            break
        metin = yeni
    kelimeler = [w.lower() for w in re.findall(r"[A-Za-z0-9']+", metin)]
    if not kelimeler or all(w in _TEMIZ_DURAK for w in kelimeler):
        return "", [ham], True, gaunt_var
    return metin, eklenen, True, gaunt_var


def tarif_temizle(
    metin: str,
    *,
    mekan_kartlari: Mapping[str, Any] | Sequence[str] | None = None,
) -> tuple[str, list[str]]:
    """Karakter tarifinden mekan/eylem/hava/zemin ve benzetmeleri belirlenimci olarak ayiklar.
    Temiz tarif degismediyse noktalama bozulmadan aynen doner. Donus: (temiz_metin, ayiklanan)."""
    ham = str(metin or "").strip().rstrip(".")
    if not ham:
        return "", []
    ek_mekan_re: re.Pattern | None = None
    if mekan_kartlari:
        anahtarlar = _mekan_anahtarlari(mekan_kartlari, set())
        if anahtarlar:
            ek_mekan_re = re.compile(
                f"{_MEKAN_ON_EDAT}\\b(?:" + "|".join(re.escape(k) for k in anahtarlar) + r")\b",
                re.IGNORECASE,
            )

    parcalar = [p.strip() for p in re.split(r"\s*[,;]\s*|\.\s+", ham) if p.strip()]
    temiz_parcalar: list[str] = []
    ayiklanan: list[str] = []
    gorulen: set[str] = set()
    herhangi_degisti = False
    gaunt_var = bool(re.search(r"\bgaunt\b", ham, re.IGNORECASE))

    for p in parcalar:
        temiz_p, ayik_p, degisti, gaunt_var = _parca_temizle(p, gaunt_var, ek_mekan_re=ek_mekan_re)
        if degisti:
            herhangi_degisti = True
        for a in ayik_p:
            _ekle_tekil(ayiklanan, gorulen, a)
        if temiz_p:
            temiz_parcalar.append(temiz_p)

    if not herhangi_degisti:
        return ham, []
    return ", ".join(temiz_parcalar), ayiklanan


def alanlari_temizle(
    alanlar: Mapping[str, Any] | None,
    *,
    mekan_kartlari: Mapping[str, Any] | Sequence[str] | None = None,
) -> tuple[dict[str, str], list[str]]:
    """Karakter gorsel alanlari sozlugundeki her alani `tarif_temizle` ile temizler (girdiyi degistirmez)."""
    if not isinstance(alanlar, Mapping):
        return {}, []
    sonuc: dict[str, str] = {}
    ayiklanan: list[str] = []
    gorulen: set[str] = set()
    for anahtar, deger in alanlar.items():
        ham = str(deger or "").strip()
        if ham.lower() in profil.BOS_DEGERLER:
            sonuc[str(anahtar)] = ham
            continue
        temiz, ayik = tarif_temizle(ham, mekan_kartlari=mekan_kartlari)
        sonuc[str(anahtar)] = temiz
        for a in ayik:
            _ekle_tekil(ayiklanan, gorulen, a)
    return sonuc, ayiklanan
