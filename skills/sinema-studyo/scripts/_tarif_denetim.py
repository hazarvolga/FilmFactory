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

_TR_KATLA = str.maketrans("çğıöşüâîûÇĞİÖŞÜÂÎÛ", "cgiosuaiucgiosuaiu")


def _tr_normalle(metin: str) -> str:
    """Turkce diakritik ve buyuk/kucuk harf farklarini mevcut _TR_KATLA ile tek bicime indirger."""
    return str(metin or "").replace("\u0307", "").translate(_TR_KATLA).lower()
_DURAK = frozenset({
    "the", "and", "with", "from", "into", "that", "this", "over", "under", "wearing", "worn", "dark", "light",
    "deep", "pale", "soft", "hard", "thick", "thin", "long", "short", "high", "low", "fine", "heavy", "small",
    "large", "wide", "narrow", "rough", "smooth", "clean", "dirty", "weathered", "aged", "natural", "muted",
    "faint", "subtle", "slightly", "very", "around", "near", "their", "his", "her", "its", "bir", "ile", "icin",
    "olan", "ama", "daha", "cok", "gibi",
})

# Mekan sozcukleri: kiyafet/doku ve rol tamlamalarinda ("cabin boy", "deck shoes", "alley cat") yanlis pozitif uretmez.
_MEKAN_RE = re.compile(
    r"\b(?:"
    r"cobblestones?|streets?|alleys?(?!\s+(?:cat|cats|tomcat|tomcats|kitten|kittens))|alleyways?|sidewalks?|pavements?|roads?|highways?|boulevards?|avenues?|"
    r"decks?(?!\s+shoes?)|gangplanks?|rooms?|cabins?(?!\s+(?:boys?|crew|mates?|servants?|attendants?))|corridors?|hallways?|piers?|quays?|wharfs?|wharves|docks?|harbou?rs?|"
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
    r"emerging(?:\s+(?:from|out\s+of|through|into)\s+(?:(?:the|a|an)\s+)?[\w-]+(?:\s+[\w-]+){0,3})?|"
    r"ascends?(?:\s+(?:the|a|an)\s+[\w-]+(?:\s+(?:to|toward|towards|onto|into)\s+(?:(?:the|a|an)\s+)?[\w-]+(?:\s+[\w-]+){0,2})?)?|"
    r"descends?(?:\s+(?:the|a|an)\s+[\w-]+(?:\s+(?:to|into|from)\s+(?:(?:the|a|an)\s+)?[\w-]+(?:\s+[\w-]+){0,2})?)?|"
    r"(?:traces?|tracing)\s+(?:a|an|the|his|her)\s+(?:course|route|path|line|map|chart)(?:\s+(?:on|across|over)\s+(?:a|an|the)\s+[\w-]+(?:\s+[\w-]+){0,3})?|"
    r"boards?\s+(?:the|a|an)\s+(?:ship|galleon|boat|deck|vessel|train|bus|carriage)|"
    r"steps?\s+(?:onto|into|over|through|off)\s+(?:(?:the|a|an)\s+)?[\w-]+(?:\s+[\w-]+){0,2}|"
    r"stepping\s+(?:onto|into|over|through)|"
    r"holding\s+(?:(?:the|a|an|his|her|their)\s+)?[\w-]+(?:\s+[\w-]+){0,4}\s+(?:to|up\s+to|against|toward|towards|over|near|above|in\s+front\s+of)\s+(?:his|her|their|the)\s+[\w-]+(?:\s+[\w-]+){0,2}|"
    r"bringing\s+(?:(?:the|a|an|his|her|their)\s+)?[\w-]+(?:\s+[\w-]+){0,4}\s+(?:to|up\s+to|against)\s+(?:his|her|their|the)\s+[\w-]+(?:\s+[\w-]+){0,2}|"
    r"(?:raising|lifting|blowing(?:\s+into)?|sounding|pressing|waving|brandishing|wielding)\s+(?:(?:the|a|an|his|her|their)\s+)?[\w-]+(?:\s+[\w-]+){0,4}|"
    r"(?:to|up\s+to)\s+(?:his|her|their)\s+(?:lips|mouth|ear|ears)|"
    r"struggling|fighting(?!\s+(?:knife|dagger|gloves?))|battling|attacking|striking|swinging\s+at|"
    r"shooting|firing|aiming\s+at|throwing|pushing|pulling|dragging|hauling|rowing|steering|sailing|"
    r"driving|riding\s+(?:a|an|the)|shouting|screaming|yelling|crying\s+out|whispering|speaking|talking|"
    r"laughing|weeping|sobbing|eating|drinking|smoking\s+a|reading\s+(?:a|an|the)|writing\s+(?:on|in|a)|"
    r"drawing\s+(?:on|a)|turning\s+(?:a|the)\s+page|"
    r"(?:gazing|peering|glancing|scanning|watching)\s+(?:out|across|into|through|over|toward|towards|at\s+(?:the|a|an)\s+[\w-]+)|"
    r"(?:points?|pointing|gestures?|gesturing|beckons?|beckoning)\s+(?:at|to|toward|towards)|"
    r"standing\s+(?:in|on|at|by|near|beside|under|before|inside|outside)|"
    r"sitting\s+(?:in|on|at|by|beside)|kneeling\s+(?:in|on|at|before)|lying\s+(?:in|on)|"
    r"leaning\s+against|hiding\s+(?:in|behind|under)|waiting\s+(?:in|at|by|for)|"
    r"(?:looking|staring)\s+(?:out|across|toward|towards|at\s+the\s+(?:sea|sky|horizon|street|window|door))"
    r")\b",
    re.IGNORECASE,
)

# SK-9 P1: Plan kompozisyonu, kamera, kadraj ve ortam isigi dili (kimlik tarifine ASLA girmez).
_PLAN_KOMPOZISYON_RE = re.compile(
    r"\b(?:"
    r"(?:side\s+|left\s+|right\s+|quarter\s+|three[- ]quarter\s+)?profile(?:\s+(?:view|shot|angle|silhouette|pose|against))?|"
    r"in\s+profile|"
    r"silhouette\s+against(?:\s+(?:(?:the|a|an)\s+)?[\w-]+(?:\s+[\w-]+){0,3})?|"
    r"silhouetted(?:\s+against(?:\s+(?:(?:the|a|an)\s+)?[\w-]+(?:\s+[\w-]+){0,3})?)?|"
    r"in\s+silhouette|"
    r"against\s+(?:(?:the|a|an)\s+)?(?:twilight|dusk|dawn|night|moonlit|mist|fog|haze|smoke|sky|horizon|storm|clouds?|darkness|shadows?|sea|backdrop|background|light|glow)(?:\s+(?:mist|fog|haze|sky|clouds?|backdrop|light|glow))?|"
    r"twilight\s+(?:mist|fog|haze|sky|light|glow|shadows?)|"
    r"framing|framed\s+(?:by|in|against|from|tightly|wide|low|high)|in\s+frame|off[- ]frame|center[- ]framed|"
    r"(?<!vintage\s)(?<!digital\s)(?<!compact\s)(?<!handheld\s)(?<!dslr\s)camera(?:\s+(?:angle|framing|moves?|movement|pan\w*|tilt\w*|zoom\w*|dolly\w*|tracks?|tracking|pushes?|pulls?|lens|shot|view|perspective))?|"
    r"(?:extreme\s+)?close[- ]?up|medium\s+shot|wide\s+shot|long\s+shot|full\s+shot|establishing\s+shot|tracking\s+shot|two[- ]shot|pov\s+shot|over[- ]the[- ]shoulder|"
    r"(?:low|high|dutch)[- ]angle(?:\s+shot)?|"
    r"dolly\s+(?:in|out|back|forward)|pan\s+(?:left|right|across)|tilt\s+(?:up|down)|zoom\s+(?:in|out)|"
    r"depth\s+of\s+field|bokeh|lens\s+flare|anamorphic|"
    r"(?:cinematic|dramatic|rim|key|back|moody|low[- ]key)\s+lighting"
    r")\b",
    re.IGNORECASE,
)

# SK-9 P1: Bos yer-tutucu / dolgu alan degerleri (alanlar / alanlar_tr / description / tr icine yazilmaz).
_DOLGU_DEGER_KUME = frozenset({
    "", "-", "--", "...", "none", "n/a", "na", "null", "nil", "nothing", "no clothing", "yok", "(yok)",
    "not specified", "not visible", "not shown", "not mentioned", "not described", "not applicable",
    "none specified", "none visible", "unspecified", "unknown", "undefined", "no data", "empty",
    "(bos)", "bos", "belirtilmemis", "belirtilmedi", "gorunmuyor", "gorunmez", "bilinmiyor", "tanimlanmamis",
})
_ACIK_DOLGU_KUME = _DOLGU_DEGER_KUME - frozenset({"", "none", "yok"})
_DOLGU_IC_RE = re.compile(
    r"\(\s*(?:bo[sş]|yok|n/?a|none)\s*\)|"
    r"\b(?:not\s+(?:specified|visible|shown|mentioned|described|applicable)|"
    r"none\s+(?:specified|visible)|unspecified|belirtilmemi[sş]|g[oö]r[uü]nm[uü]yor|tan[iı]mlanmam[iı][sş])\b",
    re.IGNORECASE,
)


def _dolgu_norm(deger: Any) -> str:
    return re.sub(r"\s+", " ", _tr_normalle(str(deger or "")).strip(" .,:;"))


def dolgu_deger_mi(deger: Any, *, serbest_none_izin: bool = False) -> bool:
    """'Not specified', 'Not visible', 'none', '(boş)', 'belirtilmemiş', 'görünmüyor' vb. dolgu degeri mi?"""
    norm = _dolgu_norm(deger)
    if not norm:
        return True
    if serbest_none_izin and norm in ("none", "yok"):
        return False
    return norm in _DOLGU_DEGER_KUME


def acik_dolgu_mu(deger: Any) -> bool:
    """Bos string veya gercek 'none'/'yok' disinda acik yer-tutucu ('Not specified', 'Not visible', '(boş)' vb.) mi?"""
    norm = _dolgu_norm(deger)
    return bool(norm and norm in _ACIK_DOLGU_KUME)

# Tam boy karakter sayfasini oturtan/egen sahne pozu sizintilari (DZ-B1).
_POZ_RE = re.compile(
    r"\b(?:"
    r"(?:seated|sitting|kneeling|crouching|crouched|squatting|reclining|reclined|sprawled|slumped|"
    r"sits?|kneels?|crouches?|squats?|reclines?|"
    r"lying\s+down|cross[- ]legged|on\s+(?:his|her|their|one'?s)?\s*knees|"
    r"hunched\s+over\s+(?:a|an|the)\s+[\w-]+(?:\s+[\w-]+){0,2})"
    r"(?:\s+(?:posture|pose|stance|position|attitude))?"
    r")\b",
    re.IGNORECASE,
)

# Karakter alanlarina sizan mecazi/edebi soyut tamlamalar (DZ-B1).
_MECAZ_RE = re.compile(
    r"\b(?:"
    r"(?:a\s+)?(?:living\s+)?(?:map|roadmap|tapestry|canvas|portrait|echo|mirror|testament|chronicle|ledger|story|weight|burden|aura|mask|veil)\s+"
    r"of\s+(?:command|authority|power|sorrow|grief|pain|experience|years|age|time|wisdom|hardship|battle|war|storms?|the\s+sea|suffering|regret|tragedy|life|fate|destiny)"
    r")\b",
    re.IGNORECASE,
)

# Ten / yuz alanlarinda kaynakta olmayan obje, murekkep, dovme veya parsomen sizintisi (DZ-B1).
_TEN_YUZ_OBJE_RE = re.compile(
    r"\b(?:"
    r"parchment(?:[- ]like)?|ink[- ]?stained|ink\s+stains?|inked|ink|tattoos?|tattooed|"
    r"scrolls?|maps?|charts?|compass(?:es)?|quills?|lanterns?|swords?|daggers?|weapons?|books?|ledgers?"
    r")\b",
    re.IGNORECASE,
)
_KAYNAK_MUREKKEP_DOVME_RE = re.compile(
    r"\b(?:m[uü]rekkep\w*|ink\w*|d[oö]vme\w*|tattoo\w*|par[sş][oö]men\w*|parchment\w*)\b",
    re.IGNORECASE,
)

# DZ-B2 / SK-2: Uydurma nitelik ve somut kaynak detayi koruma desenleri.
_MIDDLE_AGED_EN_RE = re.compile(
    r"\b(?:(?:lean|slim|slender)[,\s]+)?(?:middle[- ]aged|(?:in\s+(?:his|her|their)\s+)?middle\s+years|of\s+middle\s+years)\b",
    re.IGNORECASE,
)
_MIDDLE_AGED_KAYNAK_RE = re.compile(
    r"\b(?:orta\s+ya[sş]\w*|middle[- ]aged|middle\s+years|40['’]?l\w*|50['’]?l\w*|k[iı]rk\w*|elli\w*|forties|fifties)\b",
    re.IGNORECASE,
)
_SLIM_UYDURMA_RE = re.compile(
    r"\b(?:skinny|emaciated|lanky|frail|lean\s+frame|slender(?:,\s*[a-z-]+)?\s+frame|slim\s+frame)\b",
    re.IGNORECASE,
)
_SAHTE_MESLEK_YAS_RE = re.compile(
    r"\b(?:"
    r"(?:captain|sailor|carpenter|woodworker|pasha|officer|master|commander|mariner|merchant|"
    r"soldier|guard|doctor|worker|blacksmith|artisan|priest|king|queen|prince|leader|chief|"
    r"skipper|mate|pilot|driver|detective)(?:'s|’s)?\s+age|"
    r"age\s+of\s+(?:a|an|the)\s+(?:captain|sailor|carpenter|woodworker|pasha|officer|master|commander|mariner|soldier|worker)|"
    r"(?:kaptan[iı]n|denizcinin|marangozun|pa[sş]an[iı]n|ustan[iı]n)\s+ya[sş][iı]"
    r")\b",
    re.IGNORECASE,
)
_SLIM_IPUCU_RE = re.compile(
    r"\b(?:zay[iı]f\w*|s[iı]ska\w*|c[iı]l[iı]z\w*|ince\w*|[cç]elimsiz\w*|kurumu[sş]\w*|atletik\w*|"
    r"athletic|lean|wiry|gaunt|thin|slender|skinny|frail|emaciated|lanky|bony)\b",
    re.IGNORECASE,
)
_YASLI_KAYNAK_RE = re.compile(r"\b(?:ya[sş]l[iı]\w*|ihtiyar\w*|ak\s+sakall[iı]\w*|elderly|aged|old\s+(?:man|woman))\b", re.IGNORECASE)
_YASLI_CELISKI_RE = re.compile(r"\b(?:young|youth|twenties|teenage\w*|boy|girl|middle[- ]aged)\b", re.IGNORECASE)
_GENC_KAYNAK_RE = re.compile(r"\b(?:gen[cç]\w*|[cç]ocuk\w*|delikanl[iı]\w*|mi[cç]o\w*|young|youth|child|boy|girl|teen\w*)\b", re.IGNORECASE)
_GENC_CELISKI_RE = re.compile(r"\b(?:aged|elderly|old\s+(?:man|woman)|middle[- ]aged|fifties|sixties|seventies|eighties)\b", re.IGNORECASE)
_IRI_KAYNAK_RE = re.compile(
    r"\b(?:iri\s+yar[iı]\w*|yap[iı]l[iı]\w*|[sş]i[sş]man\w*|kilolu\w*|kasl[iı]\w*|heybetli\w*|burly|stocky|stout|heavyset|muscular)\b",
    re.IGNORECASE,
)
_INCE_YAPILI_ISTISNA_RE = re.compile(
    r"\b(?:ince|zay[iı]f|narin|ufak|k[uü][cç][uü]k|orta|s[iı]ska|c[iı]l[iı]z)\s+yap[iı]l[iı]\w*\b",
    re.IGNORECASE,
)
_IRI_CELISKI_RE = re.compile(r"\b(?:lean|gaunt|wiry|thin|slender|skinny|frail|emaciated)\b", re.IGNORECASE)
_ZAYIF_KAYNAK_RE = re.compile(r"\b(?:zay[iı]f\w*|s[iı]ska\w*|c[iı]l[iı]z\w*|[cç]elimsiz\w*|lean|gaunt|thin|skinny|frail)\b", re.IGNORECASE)
_ZAYIF_CELISKI_RE = re.compile(r"\b(?:stocky|burly|stout|heavyset|overweight|obese|broad[- ]shouldered)\b", re.IGNORECASE)


def _iri_kaynak_var_mi(metin: str) -> bool:
    """'ince yapili' / 'zayif yapili' / 'orta yapili' ifadelerini iri yari sanmadan iri/yapili kaynak ipucunu kontrol eder."""
    temiz = _INCE_YAPILI_ISTISNA_RE.sub(" ", str(metin or ""))
    return bool(_IRI_KAYNAK_RE.search(temiz))


# SK-8 P1-a: Karakterler arasi ozgun ozellik sizintisi kurallari (etiket_tr, etiket_en, kaynak_re, hedef_re).
# Tum desenler `_tr_normalle` (mevcut `_TR_KATLA`) cikti metni uzerinde EN + TR (aksanli/aksansiz/es anlam) eslesir.
# Yalniz ayirt edici karakter ozellikleri dahildir; genel sozcukler (garment, ragged, dark, coat) sizinti sayilmaz.
_KARAKTER_SIZINTI_KURALLARI: tuple[tuple[str, str, re.Pattern, re.Pattern], ...] = (
    (
        "yalınayak",
        "barefoot / bare feet",
        re.compile(r"\b(?:yalin\s*ayak\w*|ciplak\s+ayak\w*|barefoot|bare(?:\s+[a-z-]+){0,3}\s+feet|unshod)\b", re.IGNORECASE),
        re.compile(r"\b(?:yalin\s*ayak\w*|ciplak\s+ayak\w*|barefoot|bare(?:\s+[a-z-]+){0,3}\s+feet|unshod)\b", re.IGNORECASE),
    ),
    (
        "yırtık kara aba",
        "tattered/torn black aba",
        re.compile(
            r"\b(?:(?:yirtik|parcalanmis|pacavra|sokuk)\s+(?:kara|siyah|koyu)\s+(?:yun\s+)?(?:aba\w*|pelerin\w*)|"
            r"(?:kara|siyah)\s+(?:yirtik|parcalanmis|pacavra|sokuk)\s+(?:yun\s+)?(?:aba\w*|pelerin\w*)|"
            r"(?:tattered|torn|ragged|frayed)\s+(?:black|dark)\s+(?:wool\s+)?(?:aba|cloak))\b",
            re.IGNORECASE,
        ),
        re.compile(
            r"\b(?:(?:yirtik|parcalanmis|pacavra|sokuk)\s+(?:kara|siyah|koyu)\s+(?:yun\s+)?(?:aba\w*|pelerin\w*)|"
            r"(?:kara|siyah)\s+(?:yirtik|parcalanmis|pacavra|sokuk)\s+(?:yun\s+)?(?:aba\w*|pelerin\w*)|"
            r"(?:tattered|torn|ragged|frayed)\s+(?:black|dark)\s+(?:wool\s+)?(?:aba|cloak))\b",
            re.IGNORECASE,
        ),
    ),
    (
        "göz bandı",
        "eyepatch",
        re.compile(r"\b(?:goz\s+band\w*|goz\s+bant\w*|eye[- ]?patch)\b", re.IGNORECASE),
        re.compile(r"\b(?:goz\s+band\w*|goz\s+bant\w*|eye[- ]?patch)\b", re.IGNORECASE),
    ),
    (
        "kırbaç",
        "whip",
        re.compile(r"\b(?:kirbac\w*|whip)\b", re.IGNORECASE),
        re.compile(r"\b(?:kirbac\w*|whip)\b", re.IGNORECASE),
    ),
    (
        "kapüşonlu pelerin",
        "hooded cloak",
        re.compile(r"\b(?:kapuson\w*|kukuleta\w*|hooded\s+(?:cloak|robe|figure|mantle|cape|garment))\b", re.IGNORECASE),
        re.compile(r"\b(?:kapuson\w*|kukuleta\w*|hooded\s+(?:cloak|robe|mantle|cape|garment))\b", re.IGNORECASE),
    ),
)

_TR_SIZINTI_EK_RE = re.compile(r"^\s+(?:giymis|giyen|tasiyan|takmis|takan|ile)\b", re.IGNORECASE)

# SK-9 P2: Kimlik id / etiket / rol sozcukleri ve donem-rol bazli tarihsel kostum istisnalari.
_KIMLIK_ROL_ESANLAM: tuple[tuple[re.Pattern, str], ...] = (
    (re.compile(r"\b(?:mico|miço|cabin[\s_]+boy)\b", re.IGNORECASE), "miço cabin boy young boy"),
    (re.compile(r"\b(?:marangoz|carpenter|shipwright|woodworker)\b", re.IGNORECASE), "marangoz carpenter"),
    (re.compile(r"\b(?:kaptan|captain)\b", re.IGNORECASE), "kaptan captain"),
    (re.compile(r"\b(?:reis|skipper)\b", re.IGNORECASE), "reis captain skipper"),
    (re.compile(r"\b(?:pasa|paşa|pasha)\b", re.IGNORECASE), "paşa pasha"),
    (re.compile(r"\b(?:denizci|tayfa|gemici|sailor|seaman)\b", re.IGNORECASE), "denizci sailor"),
    (re.compile(r"\b(?:cocuk|çocuk|oglan|oğlan|boy|child)\b", re.IGNORECASE), "çocuk boy young"),
)
_YALINAYAK_MAKUL_ROL_RE = re.compile(
    r"\b(?:mico|cabin\s+boy|tayfa|deckhand|cirak|apprentice|hamal|dilenci|koylu|peasant)\b",
    re.IGNORECASE,
)
_UST_RUTBE_ROL_RE = re.compile(
    r"\b(?:kaptan|captain|pasa|pasha|reis|amiral|admiral|sultan|vezir|bey|efendi|officer|commander)\b",
    re.IGNORECASE,
)


def _kimlik_rol_metni(*parcalar: str) -> str:
    birlesik = " ".join(str(p or "").replace("_", " ").strip() for p in parcalar if str(p or "").strip())
    if not birlesik:
        return ""
    norm = _tr_normalle(birlesik)
    ekler: list[str] = []
    for desen, karsilik in _KIMLIK_ROL_ESANLAM:
        if desen.search(birlesik) or desen.search(norm):
            ekler.append(karsilik)
    return " ".join(dict.fromkeys(ekler))


def _terfi_sablon_metni(item_id: str) -> str:
    cid = str(item_id or "").strip()
    if not cid:
        return ""
    try:
        import _plan_bagla

        sablon = _plan_bagla.terfi_sablonu("characters", cid)
    except Exception:  # noqa: BLE001
        return ""
    return str(sablon.get("description") or "").strip() if isinstance(sablon, dict) else ""


def _donem_veya_sablon_izinli_mi(
    et_tr: str,
    k_re: re.Pattern,
    *,
    item_id: str = "",
    etiket_tr: str = "",
    kaynak_metin: str = "",
    donem: str = "",
) -> bool:
    """SK-9 P2: Hedefin kendi terfi sablonundan veya guvenilir rol+donem kostum katmanindan gelen makul ozellik
    kardes sizintisi sayilmaz (ornegin mico icin 'weathered bare feet or worn leather yemeni').
    rol_havuzu YALNIZ kimligin guvenilir kaynagindan (item_id, disk etiketi, kaynak_metin) kurulur;
    denetlenen guvenilmez aday ciktisi (desc_en / aday tr) bu havuza ASLA girmez."""
    sablon = _terfi_sablon_metni(item_id)
    if sablon and k_re.search(_tr_normalle(sablon)):
        return True
    if et_tr == "yalınayak":
        rol_havuzu = _tr_normalle(
            " ".join(
                p for p in (
                    str(item_id or "").replace("_", " "),
                    str(etiket_tr or ""),
                    str(kaynak_metin or ""),
                )
                if p
            )
        )
        if _YALINAYAK_MAKUL_ROL_RE.search(rol_havuzu) and not _UST_RUTBE_ROL_RE.search(rol_havuzu):
            if not donem or tarihsel_donem_mi(donem):
                return True
    return False


# SK-9 P3: EN <-> TR Osmanli kiyafet tutarliligi (EN 'entari' -> TR 'entari', asla 'kaftan' degil).
_OSMANLI_GIYIM_PARITE: tuple[tuple[str, str, re.Pattern, re.Pattern], ...] = (
    ("kaftan", "kaftan", re.compile(r"\b(?:kaftan|caftan)s?\b", re.IGNORECASE), re.compile(r"\bkaftan\w*\b", re.IGNORECASE)),
    ("entari", "entari", re.compile(r"\bentaris?\b", re.IGNORECASE), re.compile(r"\bentari\w*\b", re.IGNORECASE)),
    ("aba", "aba", re.compile(r"\baba\b", re.IGNORECASE), re.compile(r"\baba\w*\b", re.IGNORECASE)),
    ("yemeni", "yemeni", re.compile(r"\byemenis?\b", re.IGNORECASE), re.compile(r"\byemeni\w*\b", re.IGNORECASE)),
)
_EN_BOT_RE = re.compile(r"\bboots?\b", re.IGNORECASE)
_TR_BOT_RE = re.compile(r"\b(?:bot\w*|cizme\w*)\b", re.IGNORECASE)
_EN_UST_GIYIM_RE = re.compile(r"\b(?:kaftan|caftan|entari|aba|yelek|tunic|cloak|robe|yemeni|boots?)\b", re.IGNORECASE)


def en_tr_kiyafet_uyumsuzluklari(
    desc_en: str = "",
    alanlar: Mapping[str, Any] | None = None,
    desc_tr: str = "",
    alanlar_tr: Mapping[str, Any] | None = None,
) -> list[dict[str, str]]:
    """SK-9 P3: TR serbest metin veya alanlar_tr icinde EN kiyafetiyle celisen Osmanli giyim adini yakalar."""
    en_parcalar = [str(desc_en or "").strip()]
    if isinstance(alanlar, Mapping):
        for k in ("kiyafet", "ayakkabi"):
            v = str(alanlar.get(k) or "").strip()
            if v and not dolgu_deger_mi(v):
                en_parcalar.append(v)
    en_norm = _tr_normalle(" ".join(p for p in en_parcalar if p))
    if not en_norm or not _EN_UST_GIYIM_RE.search(en_norm):
        return []

    tr_parcalar = [str(desc_tr or "").strip()]
    if isinstance(alanlar_tr, Mapping):
        for k in ("kiyafet", "ayakkabi"):
            v = str(alanlar_tr.get(k) or "").strip()
            if v and not dolgu_deger_mi(v):
                tr_parcalar.append(v)
    tr_norm = _tr_normalle(" ".join(p for p in tr_parcalar if p))
    if not tr_norm:
        return []

    bulgular: list[dict[str, str]] = []
    gorulen: set[str] = set()
    en_mevcut = [ad for ad, _, en_re, _ in _OSMANLI_GIYIM_PARITE if en_re.search(en_norm)]

    for ad_en, ad_tr, en_re, tr_re in _OSMANLI_GIYIM_PARITE:
        if tr_re.search(tr_norm) and not en_re.search(en_norm):
            # Ornegin EN yalniz 'entari' (veya 'aba') diyor, TR 'kaftan' yazmis
            if ad_en in ("kaftan", "entari", "aba") and any(x in en_mevcut for x in ("kaftan", "entari", "aba")):
                if ad_en not in gorulen:
                    gorulen.add(ad_en)
                    beklenen = "/".join(x for x in en_mevcut if x in ("kaftan", "entari", "aba"))
                    bulgular.append({
                        "tr_hatali": ad_tr,
                        "en_beklenen": beklenen,
                    })
            elif ad_en == "yemeni" and _EN_BOT_RE.search(en_norm):
                if ad_en not in gorulen:
                    gorulen.add(ad_en)
                    bulgular.append({"tr_hatali": "yemeni", "en_beklenen": "leather boots"})

    if re.search(r"\byemenis?\b", en_norm) and not _EN_BOT_RE.search(en_norm) and _TR_BOT_RE.search(tr_norm):
        if "yemeni_bot" not in gorulen:
            gorulen.add("yemeni_bot")
            bulgular.append({"tr_hatali": "bot/çizme", "en_beklenen": "yemeni"})

    return bulgular


# SK-9 EK-2: Bozuk/uydurma Turkce sozcuk, EN-TR yas celiskisi, EN bare feet -> TR yalinayak ve TR plan eylemi denetimleri.
_TR_MOJIBAKE_RE = re.compile(
    r"(?:\u00c3[\u00a7\u00b6\u00bc\u2021\u2013\u0153]|\u00c4[\u00b1\u0178\u00b0\u017e]|\u00c5[\u0178\u017e]|\u00e2\u20ac[\u201d\u2014\u2122\u0153])"
)
_TR_YABANCI_ALFABE_RE = re.compile(
    r"[\u0400-\u04FF\u0600-\u06FF\u4E00-\u9FFF\u3040-\u30FF\u0370-\u03FF\u0590-\u05FF\u0900-\u097F\uFFFD]"
)
_TR_QWX_RE = re.compile(r"[qwxQWX]")
_TR_UC_AYNI_RE = re.compile(r"([a-zçğıöşüâîû])\1\1", re.IGNORECASE)
_TR_UC_UNLU_RE = re.compile(r"[aeiouıöüâîû]{3}", re.IGNORECASE)
_TR_YUMUSAK_G_HATA_RE = re.compile(r"(?:^ğ|[^aeiouıöüâîû]ğ|ğğ)", re.IGNORECASE)
_TR_INCE_SONRA_LAR_RE = re.compile(r"[eöü][^aeiouıöüâîû]*lar$", re.IGNORECASE)
_TR_YUMUSAK_UNSUZ_COGUL_RE = re.compile(r"[aeiouıöüâîû][bdcg](?:ler|lar)$", re.IGNORECASE)
_TR_SERT_SONRA_YUMUSAK_EK_RE = re.compile(r"[fstkçşhp](?:da|de|dan|den|dır|dir|dur|dür)$", re.IGNORECASE)
_TR_ING_KUME_RE = re.compile(r"(?:ch|ck|wh|igh|tion$|ness$)", re.IGNORECASE)
_TR_DORT_UNSUZ_RE = re.compile(r"[^aeiouıöüâîû]{4,}", re.IGNORECASE)
_TR_DORT_UNSUZ_IZIN_RE = re.compile(r"(?:str|ntr|ktr|spr|ndr|nstr|kspr|rpr|mpl|mpr|ngl)", re.IGNORECASE)

_TR_COGUL_IZIN = frozenset({
    "adlar", "yadlar", "kodlar", "modlar", "idler", "sedler", "hadler", "redler",
    "ligler", "lordlar", "standlar", "üstadlar", "mevlidler", "kardlar", "padlar", "ledler",
    "stadlar", "bandlar", "pedler", "madlar", "ablar",
})
_TR_COGUL_BILESIK_IZIN = (
    "loglar", "adlar", "kodlar", "modlar", "ligler", "standlar", "bandlar", "lordlar", "üstadlar", "mevlidler",
)
_TR_SERT_EK_IZIN = frozenset({"bağdat", "efde", "takdir", "tekdir", "tahdir"})
_TR_ING_KUME_IZIN = frozenset()

_TR_ING_KACAK_SOZCUKLER = frozenset({
    "wearing", "dark", "coarse", "linen", "wool", "woolen", "leather", "boots", "shoes",
    "barefoot", "feet", "hands", "face", "eyes", "hair", "skin", "build", "slender",
    "sturdy", "weathered", "faded", "deep", "browns", "blacks", "ochre", "grey", "gray",
    "brown", "black", "white", "charcoal", "loose", "woven", "waist", "sash", "tunic",
    "cloak", "coat", "shirt", "trousers", "sleeve", "collar", "cuff", "braided", "buttons",
    "brass", "silver", "scar", "beard", "mustache", "eyebrows", "shoulders",
    "stooped", "upright", "stance", "holding", "standing", "looking", "twilight",
    "mist", "horn", "lips", "adult", "young", "middle", "aged", "woman", "girl",
    "tall", "short", "wide", "narrow", "rough", "smooth", "pale", "tanned", "calloused",
    "knotted", "tattered", "torn", "ragged", "hooded", "robe", "vest", "belt",
    "sword", "dagger", "lantern", "ship", "deck", "cabin", "sea", "storm", "moonlight",
    "shadow", "shadows", "palette", "tones", "color", "colors", "colour", "colours",
    "heavy", "thick", "thin", "hard", "clean", "dirty", "muddy", "wet", "dry",
    "warm", "cold", "muted", "earthy", "natural", "simple", "plain", "worn", "ancient",
    "traditional", "ottoman", "century", "period", "historical", "male", "female",
    "figure", "person", "frame", "posture", "expression", "stare", "features",
    "complexion", "sunburned", "wrinkled", "furrowed", "gaunt", "lean", "muscular",
    "broad", "stocky", "frail", "youthful", "elderly", "fabric", "cloth", "textile",
    "cotton", "silk", "hemp", "velvet", "felt", "wood", "wooden", "iron", "steel",
    "copper", "bronze", "stone", "rope", "cord", "thread", "stitched", "sewn",
    "embroidered", "patterned", "striped", "checked", "neutral",
})


def _tr_kucuk(metin: str) -> str:
    return str(metin or "").replace("I", "ı").replace("İ", "i").lower()


def tr_bozuk_sozcukler(metin: str, *, izinli_adlar: Sequence[str] = ()) -> list[str]:
    """SK-9 EK-2: Turkce alanda bozuk/uydurma sozcuk ('kahilidler'), mojibake, yabanci alfabe
    veya cevrilmeden kalmis Ingilizce govde kelimelerini yakalar; gecerli Turkce/Osmanli terimlerinde 0 yanlis pozitif."""
    s = str(metin or "").strip()
    if not s:
        return []
    izinli: set[str] = set()
    for ad in izinli_adlar or ():
        ad_s = str(ad or "").strip()
        if not ad_s or "," in ad_s or len(ad_s.split()) > 3:
            continue
        for tok in re.findall(r"[A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ]+", ad_s):
            t_low = _tr_kucuk(tok)
            if t_low not in _TR_ING_KACAK_SOZCUKLER and not (len(t_low) >= 7 and _TR_YUMUSAK_UNSUZ_COGUL_RE.search(t_low)):
                izinli.add(t_low)

    bulgular: list[str] = []
    gorulen: set[str] = set()

    def _ekle(etiket: str) -> None:
        k = _tr_kucuk(etiket)
        if k not in gorulen:
            gorulen.add(k)
            bulgular.append(etiket)

    if _TR_MOJIBAKE_RE.search(s):
        _ekle("karakter kodlama bozukluğu")
    if _TR_YABANCI_ALFABE_RE.search(s):
        _ekle("yabancı alfabe karakteri")

    for m in re.finditer(r"[A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ]+", s):
        w = m.group(0)
        low = _tr_kucuk(w)
        if len(low) <= 1:
            continue
        # 16x9 / 2x gibi sayisal oran belirteclerini atla
        if low == "x" and (m.start() > 0 and s[m.start() - 1].isdigit()):
            continue
        if _TR_QWX_RE.search(low):
            if low not in izinli:
                _ekle(w)
        elif low in _TR_ING_KACAK_SOZCUKLER:
            _ekle(w)
        elif _TR_UC_AYNI_RE.search(low):
            _ekle(w)
        elif _TR_UC_UNLU_RE.search(low):
            _ekle(w)
        elif _TR_YUMUSAK_G_HATA_RE.search(low):
            _ekle(w)
        elif len(low) >= 5 and _TR_INCE_SONRA_LAR_RE.search(low):
            _ekle(w)
        elif (
            len(low) >= 7
            and _TR_YUMUSAK_UNSUZ_COGUL_RE.search(low)
            and low not in _TR_COGUL_IZIN
            and not low.endswith(_TR_COGUL_BILESIK_IZIN)
        ):
            _ekle(w)
        elif len(low) >= 5 and _TR_SERT_SONRA_YUMUSAK_EK_RE.search(low) and low not in _TR_SERT_EK_IZIN:
            _ekle(w)
        elif _TR_ING_KUME_RE.search(low) and low not in _TR_ING_KUME_IZIN and low not in izinli:
            _ekle(w)
        elif _TR_DORT_UNSUZ_RE.search(low) and not _TR_DORT_UNSUZ_IZIN_RE.search(low):
            _ekle(w)
    return bulgular


_EN_YAS_NOTR_YETISKIN_RE = re.compile(r"\badult\s+(?:man|woman|figure|male|female|person)\b", re.IGNORECASE)
_EN_YAS_GENC_RE = re.compile(
    r"\b(?:young\s+(?:boy|girl|cabin\s+boy|man|woman|sailor|youth)|cabin\s+boy|teen(?:age|ager)?|child|youthful|adolescent)\b",
    re.IGNORECASE,
)
_EN_YAS_ORTA_RE = re.compile(
    r"\b(?:middle[- ]aged|middle\s+years|in\s+(?:his|her|their)\s+(?:forties|fifties|40s|50s))\b",
    re.IGNORECASE,
)
_EN_YAS_YASLI_RE = re.compile(
    r"\b(?:elderly|old\s+(?:man|woman|sailor|figure)|aged\s+(?:man|woman)|in\s+(?:his|her|their)\s+(?:sixties|seventies|60s|70s))\b",
    re.IGNORECASE,
)
_TR_YAS_ORTA_RE = re.compile(r"\borta\s+ya[sş](?:l[iı]|lar[iı]nda)\b", re.IGNORECASE)
_TR_YAS_YASLI_RE = re.compile(r"(?<!orta\s)\bya[sş]l[iı]\b|\bihtiyar\b", re.IGNORECASE)
_TR_YAS_GENC_RE = re.compile(r"\b(?:gen[cç]|[cç]ocuk|delikanl[iı])\b", re.IGNORECASE)
_TR_YAS_YETISKIN_RE = re.compile(r"\byeti[sş]kin(?:\s+(?:erkek|adam|kad[iı]n|ki[sş]i|fig[uü]r))?\b", re.IGNORECASE)


def en_tr_yas_uyumsuzluklari(
    desc_en: str = "",
    alanlar: Mapping[str, Any] | None = None,
    desc_tr: str = "",
    alanlar_tr: Mapping[str, Any] | None = None,
    *,
    kaynak_tarif: str = "",
) -> list[dict[str, str]]:
    """SK-9 EK-2: EN yas grubu (veya alanlar_tr.yas) ile serbest TR metnindeki yas ifadesi arasindaki celiskiyi yakalar."""
    tr_s = str(desc_tr or "").strip()
    if not tr_s:
        return []
    alan_yas_en = str((alanlar or {}).get("yas") or "").strip() if isinstance(alanlar, Mapping) else ""
    alan_yas_tr = str((alanlar_tr or {}).get("yas") or "").strip() if isinstance(alanlar_tr, Mapping) else ""
    en_birlesik = " ".join(p for p in (alan_yas_en, str(desc_en or "").strip()) if p)

    en_genc = bool(_EN_YAS_GENC_RE.search(en_birlesik))
    en_orta = bool(_EN_YAS_ORTA_RE.search(en_birlesik))
    en_yasli = bool(_EN_YAS_YASLI_RE.search(en_birlesik))
    en_notr_yetiskin = bool(_EN_YAS_NOTR_YETISKIN_RE.search(en_birlesik)) and not (en_genc or en_orta or en_yasli)
    kaynakta_orta = bool(_MIDDLE_AGED_KAYNAK_RE.search(str(kaynak_tarif or "")))

    tr_orta = bool(_TR_YAS_ORTA_RE.search(tr_s))
    tr_yasli = bool(_TR_YAS_YASLI_RE.search(tr_s))
    tr_genc = bool(_TR_YAS_GENC_RE.search(tr_s))

    alan_tr_yetiskin = bool(_TR_YAS_YETISKIN_RE.search(alan_yas_tr)) and not _TR_YAS_ORTA_RE.search(alan_yas_tr)
    alan_tr_genc = bool(_TR_YAS_GENC_RE.search(alan_yas_tr))
    alan_tr_yasli = bool(_TR_YAS_YASLI_RE.search(alan_yas_tr))

    bulgular: list[dict[str, str]] = []
    if (en_notr_yetiskin and not kaynakta_orta) or alan_tr_yetiskin:
        beklenen = alan_yas_tr or "yetişkin erkek/kadın"
        if tr_orta:
            bulgular.append({"tr_hatali": "orta yaşlı", "en_beklenen": beklenen})
        elif tr_yasli:
            bulgular.append({"tr_hatali": "yaşlı", "en_beklenen": beklenen})
        elif tr_genc:
            bulgular.append({"tr_hatali": "genç", "en_beklenen": beklenen})
    elif en_genc or alan_tr_genc:
        beklenen = alan_yas_tr or "genç"
        if tr_orta:
            bulgular.append({"tr_hatali": "orta yaşlı", "en_beklenen": beklenen})
        elif tr_yasli:
            bulgular.append({"tr_hatali": "yaşlı", "en_beklenen": beklenen})
    elif en_yasli or alan_tr_yasli:
        beklenen = alan_yas_tr or "yaşlı"
        if tr_genc:
            bulgular.append({"tr_hatali": "genç", "en_beklenen": beklenen})
        elif tr_orta:
            bulgular.append({"tr_hatali": "orta yaşlı", "en_beklenen": beklenen})
    elif en_orta:
        if tr_genc:
            bulgular.append({"tr_hatali": "genç", "en_beklenen": "orta yaşlı"})
        elif tr_yasli and not tr_orta:
            bulgular.append({"tr_hatali": "yaşlı", "en_beklenen": "orta yaşlı"})
    return bulgular


_EN_YALINAYAK_POZITIF_RE = re.compile(
    r"(?<!no\s)(?<!not\s)(?<!without\s)\b(?:barefoot|bare(?:\s+[a-z-]+){0,2}\s+feet|unshod)\b",
    re.IGNORECASE,
)
_EN_YALINAYAK_VEYA_YEMENI_RE = re.compile(
    r"\bbare(?:\s+[a-z-]+){0,2}\s+f(?:ee|oo)t\s+or\s+[^,.;]*\byemeni\b",
    re.IGNORECASE,
)
_TR_YALINAYAK_VAR_RE = re.compile(
    r"\b(?:yal[iı]n\s*ayak\w*|[cç][iı]plak(?:\s*,?\s*[a-zçğıöşüâîû-]+){0,2}\s+ayak\w*)\b",
    re.IGNORECASE,
)


def en_tr_yalinayak_eksik_mi(
    desc_en: str = "",
    alanlar: Mapping[str, Any] | None = None,
    desc_tr: str = "",
    alanlar_tr: Mapping[str, Any] | None = None,
) -> bool:
    """SK-9 EK-2: EN tarif/ayakkabi alaninda 'bare feet'/'barefoot' varken aciklayici serbest `tr` metninde
    'yalınayak' / 'çıplak ayak' eksikse True doner (1-2 sozcukluk yalin ad etiketini isaretlemez)."""
    tr_s = str(desc_tr or "").strip()
    if not tr_s:
        return False
    # Sadece ad/rol etiketi ("Deli Marangoz", "Miço") ise serbest tarif degildir.
    if len(tr_s.split()) <= 2 and "," not in tr_s:
        return False
    en_parcalar = [str(desc_en or "").strip()]
    if isinstance(alanlar, Mapping):
        for k in ("ayakkabi", "kiyafet"):
            v = str(alanlar.get(k) or "").strip()
            if v and not dolgu_deger_mi(v):
                en_parcalar.append(v)
    en_metin = " ".join(p for p in en_parcalar if p)
    if not _EN_YALINAYAK_POZITIF_RE.search(en_metin):
        return False
    if _TR_YALINAYAK_VAR_RE.search(tr_s):
        return False
    # "weathered bare feet or worn leather yemeni" secenekli ifadesinde TR yemeni diyorsa celiski sayilmaz
    if _EN_YALINAYAK_VEYA_YEMENI_RE.search(en_metin) and re.search(r"\byemeni\w*\b", tr_s, re.IGNORECASE):
        return False
    return True


_TR_IYOR_FIIL_RE = re.compile(r"\b([A-Za-zÇĞİÖŞÜçğıöşü]+(?:ıyor|iyor|uyor|üyor))\b", re.IGNORECASE)
_TR_KALICI_IYOR_IZIN = frozenset({
    "taşıyor", "görünüyor", "gözüküyor", "parlıyor", "sarkıyor", "dökülüyor",
    "çevreliyor", "örtüyor", "kaplıyor", "yansıtıyor", "gösteriyor", "bulunuyor",
    "oluşturuyor", "veriyor", "andırıyor", "uzanıyor",
    "giyiyor", "takıyor", "kuşanıyor", "örtünüyor",
})
_TR_PLAN_EYLEM_OZEL_RE = re.compile(
    r"(?:harita(?:ya|da)\s+[^.,;]{0,40}\b[cç]iz(?:iyor|en)\b|"
    r"boruyu\s+(?:[uü]fl[uü]yor|[cç]al[iı]yor|dudaklar[iı]na\s+g[oö]t[uü]r(?:[uü]yor|en))|"
    r"d[uü]rb[uü]nle\s+bak(?:[iı]yor|an))",
    re.IGNORECASE,
)


def tr_plan_eylemleri(desc_tr: str) -> list[str]:
    """SK-9 EK-2: Serbest TR kimlik metnine sizan Turkce plan/sahne eylemlerini yakalar."""
    s = str(desc_tr or "").strip()
    if not s:
        return []
    bulgular: list[str] = []
    gorulen: set[str] = set()
    for m in _TR_PLAN_EYLEM_OZEL_RE.finditer(s):
        tok = m.group(0).strip()
        k = _tr_kucuk(tok)
        if k not in gorulen:
            gorulen.add(k)
            bulgular.append(tok)
    for m in _TR_IYOR_FIIL_RE.finditer(s):
        fiil = m.group(1).strip()
        low = _tr_kucuk(fiil)
        if low in _TR_KALICI_IYOR_IZIN:
            continue
        if low not in gorulen and not any(low in _tr_kucuk(x) for x in bulgular):
            gorulen.add(low)
            bulgular.append(fiil)
    return bulgular


def tr_tutarlilik_sorunlari(
    hedef: str | Mapping[str, Any] | None = None,
    *,
    desc_en: str = "",
    alanlar: Mapping[str, Any] | None = None,
    desc_tr: str = "",
    alanlar_tr: Mapping[str, Any] | None = None,
    kaynak_tarif: str = "",
    item_id: str = "",
    etiket_tr: str = "",
    tur: str = "insan",
) -> list[dict[str, str]]:
    """SK-9 EK-2: Tek bir karakter adayi icin TR bozuk sozcuk, yas celiskisi, yalinayak eksikligi,
    plan eylemi ve kiyafet uyumsuzlugu sorunlarini dondurur (onizleme + 409 savunma derinligi tek kaynagi)."""
    if tur and tur != "insan":
        return []
    h_en = str(desc_en or "").strip()
    h_tr = str(desc_tr or "").strip()
    h_al = alanlar
    h_al_tr = alanlar_tr
    if isinstance(hedef, Mapping):
        if not h_en:
            h_en = str(hedef.get("desc_en") or hedef.get("description") or "").strip()
        if not h_tr:
            h_tr = str(hedef.get("desc_tr") or hedef.get("tr") or "").strip()
        if h_al is None and isinstance(hedef.get("alanlar"), Mapping):
            h_al = hedef["alanlar"]
        if h_al_tr is None and isinstance(hedef.get("alanlar_tr"), Mapping):
            h_al_tr = hedef["alanlar_tr"]

    izinli = [item_id.replace("_", " "), etiket_tr]
    sorunlar: list[dict[str, str]] = []

    bozuk_hit: list[str] = []
    if h_tr:
        for b in tr_bozuk_sozcukler(h_tr, izinli_adlar=izinli):
            bozuk_hit.append(f"tr:{b}")
    if isinstance(h_al_tr, Mapping):
        for k_a, v_a in h_al_tr.items():
            if not v_a:
                continue
            for b in tr_bozuk_sozcukler(str(v_a), izinli_adlar=izinli):
                bozuk_hit.append(f"{k_a}:{b}")
    if bozuk_hit:
        ozet = ", ".join(dict.fromkeys(bozuk_hit[:6]))
        sorunlar.append({
            "kod": "tr_bozuk_sozcuk",
            "mesaj_en": f"Corrupt, fabricated or untranslated Turkish word(s) found ({ozet}). Use clean natural Turkish only.",
            "mesaj": f"Türkçe tarifte bozuk veya uydurma sözcük bulundu: {ozet}",
        })

    yas_uyumsuz = en_tr_yas_uyumsuzluklari(h_en, h_al, h_tr, h_al_tr, kaynak_tarif=kaynak_tarif)
    if yas_uyumsuz:
        ozet_en = ", ".join(f"TR '{u['tr_hatali']}' vs EN '{u['en_beklenen']}'" for u in yas_uyumsuz[:3])
        ozet_tr = ", ".join(f"{u['tr_hatali']} (beklenen: {u['en_beklenen']})" for u in yas_uyumsuz[:3])
        sorunlar.append({
            "kod": "tr_yas_uyumsuzlugu",
            "mesaj_en": f"Turkish age expression contradicts English age band ({ozet_en}). Align `tr` with `alanlar.yas`/`alanlar_tr.yas`.",
            "mesaj": f"Türkçe serbest tarifteki yaş ifadesi İngilizce tarifle çelişiyor: {ozet_tr}",
        })

    if en_tr_yalinayak_eksik_mi(h_en, h_al, h_tr, h_al_tr):
        sorunlar.append({
            "kod": "tr_yalinayak_eksik",
            "mesaj_en": "English description includes bare feet/barefoot but Turkish `tr` omits 'yalınayak' / 'çıplak ayak'. Include it in `tr`.",
            "mesaj": "İngilizce tarifte çıplak ayak (bare feet) geçtiği halde Türkçe serbest tarifte yalınayak bilgisi eksik.",
        })

    eylemler = tr_plan_eylemleri(h_tr)
    if eylemler:
        ozet_ey = ", ".join(eylemler[:4])
        sorunlar.append({
            "kod": "tr_plan_eylemi",
            "mesaj_en": f"Scene/shot action leaked into Turkish `tr` ({ozet_ey}). Describe ONLY permanent physical appearance and garments in `tr`.",
            "mesaj": f"Türkçe serbest kimlik tarifine plan/sahne eylemi sızdı: {ozet_ey}",
        })

    return sorunlar


def tarif_uyarilari(
    hedef: str | Mapping[str, Any],
    *,
    tur: str | None = None,
    alanlar: Mapping[str, Any] | None = None,
    alanlar_tr: Mapping[str, Any] | None = None,
    donem: str = "",
    yasakli_terimler: Sequence[str] = (),
    mekan_kartlari: Mapping[str, Any] | Sequence[str] | None = None,
    kardes_kartlar: Mapping[str, Any] | None = None,
    kardes_kaynaklar: Mapping[str, str] | None = None,
    kaynak_tarif: str = "",
    kaynak_baglam: str = "",
    item_id: str = "",
    etiket_tr: str = "",
    desc_tr: str = "",
) -> list[dict[str, str]]:
    """SK-9 EK-2: `denetle` ciktisini yapilandirilmis uyari listesi ([{kod, mesaj, mesaj_en}]) olarak dondurur."""
    sonuc = denetle(
        hedef,
        tur=tur,
        alanlar=alanlar,
        alanlar_tr=alanlar_tr,
        donem=donem,
        yasakli_terimler=yasakli_terimler,
        mekan_kartlari=mekan_kartlari,
        kardes_kartlar=kardes_kartlar,
        kardes_kaynaklar=kardes_kaynaklar,
        kaynak_tarif=kaynak_tarif,
        kaynak_baglam=kaynak_baglam,
        item_id=item_id,
        etiket_tr=etiket_tr,
        desc_tr=desc_tr,
    )
    return [
        {
            "kod": str(s.get("kural") or ""),
            "mesaj": str(s.get("mesaj_tr") or s.get("mesaj_en") or ""),
            "mesaj_en": str(s.get("mesaj_en") or ""),
        }
        for s in (sonuc.get("sorunlar") or [])
    ]


def karakter_uc_kanal_metin(
    hedef: str | Mapping[str, Any] | None = None,
    *,
    desc_en: str = "",
    alanlar: Mapping[str, Any] | None = None,
    desc_tr: str = "",
    alanlar_tr: Mapping[str, Any] | None = None,
) -> dict[str, str]:
    """Tek bir karakter adayinin 3 kanalini (`en`, `tr`, `alanlar_tr`) tek kaynak olarak toplar."""
    h_desc_en = str(desc_en or "").strip()
    h_desc_tr = str(desc_tr or "").strip()
    h_alanlar = alanlar
    h_alanlar_tr = alanlar_tr
    if isinstance(hedef, Mapping):
        if not h_desc_en:
            h_desc_en = str(hedef.get("desc_en") or hedef.get("description") or "").strip()
        if not h_desc_tr:
            h_desc_tr = str(hedef.get("desc_tr") or hedef.get("tr") or "").strip()
        if h_alanlar is None and isinstance(hedef.get("alanlar"), Mapping):
            h_alanlar = hedef["alanlar"]
        if h_alanlar_tr is None and isinstance(hedef.get("alanlar_tr"), Mapping):
            h_alanlar_tr = hedef["alanlar_tr"]
    elif isinstance(hedef, str) and not h_desc_en:
        h_desc_en = hedef.strip()

    en_parcalar: list[str] = [h_desc_en] if h_desc_en else []
    if isinstance(h_alanlar, Mapping):
        for v in h_alanlar.values():
            s = str(v or "").strip()
            if s and s.lower() not in profil.BOS_DEGERLER:
                en_parcalar.append(s)

    alanlar_tr_parcalar: list[str] = []
    if isinstance(h_alanlar_tr, Mapping):
        for v in h_alanlar_tr.values():
            s = str(v or "").strip()
            if s and s.lower() not in profil.BOS_DEGERLER:
                alanlar_tr_parcalar.append(s)

    return {
        "en": " ".join(en_parcalar),
        "tr": h_desc_tr,
        "alanlar_tr": " ".join(alanlar_tr_parcalar),
    }


def karakter_sizintilari(
    hedef: str | Mapping[str, Any] | None = None,
    *,
    desc_en: str = "",
    alanlar: Mapping[str, Any] | None = None,
    desc_tr: str = "",
    alanlar_tr: Mapping[str, Any] | None = None,
    kardes_kaynaklar: Mapping[str, str] | None = None,
    kaynak_tarif: str = "",
    kaynak_baglam: str = "",
    item_id: str = "",
    etiket_tr: str = "",
    donem: str = "",
    tur: str = "insan",
) -> list[dict[str, str]]:
    """SK-8 P1-a / SK-9 P2: 3 kanalda (EN description+alanlar, TR tr, TR alanlar_tr) kardes karakter ozellik sizintisini saptar.
    4 kosul birlikte aranir: (a) kardes kanitinda var, (b) hedefin kendi kanitinda yok,
    (c) hedefin kendi terfi sablonu / donem-rol katmanindan gelmiyor, (d) ayirt edici ozellik."""
    if not kardes_kaynaklar or (tur and tur != "insan"):
        return []
    kardes_norm_map: dict[str, str] = {
        str(sid): _tr_normalle(str(smetin))
        for sid, smetin in kardes_kaynaklar.items()
        if (not item_id or sid != item_id) and str(smetin or "").strip()
    }
    if not kardes_norm_map:
        return []

    kendi_kanit_norm = _tr_normalle(f"{kaynak_tarif or ''} {kaynak_baglam or ''}")
    kanallar = karakter_uc_kanal_metin(
        hedef,
        desc_en=desc_en,
        alanlar=alanlar,
        desc_tr=desc_tr,
        alanlar_tr=alanlar_tr,
    )
    kanal_norm = {k: _tr_normalle(v) for k, v in kanallar.items() if v}
    if not kanal_norm:
        return []

    kanal_etiket_en = {"en": "description/alanlar", "tr": "tr", "alanlar_tr": "alanlar_tr"}
    kanal_etiket_tr = {
        "en": "İngilizce tarif/alanlar",
        "tr": "Türkçe özet (tr)",
        "alanlar_tr": "Türkçe alanlar (alanlar_tr)",
    }

    bulgular: list[dict[str, str]] = []
    gorulen: set[str] = set()
    for et_tr, et_en, k_re, h_re in _KARAKTER_SIZINTI_KURALLARI:
        if kendi_kanit_norm and k_re.search(kendi_kanit_norm):
            continue
        if _donem_veya_sablon_izinli_mi(
            et_tr,
            k_re,
            item_id=item_id,
            etiket_tr=etiket_tr,
            kaynak_metin=kendi_kanit_norm,
            donem=donem,
        ):
            continue
        eslesen_kanallar = [k for k in ("en", "tr", "alanlar_tr") if k in kanal_norm and h_re.search(kanal_norm[k])]
        if not eslesen_kanallar:
            continue
        kaynak_kardes = [sid for sid, sm in kardes_norm_map.items() if sm and k_re.search(sm)]
        if kaynak_kardes and et_tr not in gorulen:
            gorulen.add(et_tr)
            bulgular.append({
                "etiket_tr": et_tr,
                "etiket_en": et_en,
                "kardes": kaynak_kardes[0],
                "kanallar": ",".join(eslesen_kanallar),
                "kanallar_en": ", ".join(kanal_etiket_en[k] for k in eslesen_kanallar),
                "kanallar_tr": ", ".join(kanal_etiket_tr[k] for k in eslesen_kanallar),
            })
    return bulgular


def karakter_tr_sizinti_temizle(
    metin: str,
    *,
    kardes_kaynaklar: Mapping[str, str] | None = None,
    kaynak_tarif: str = "",
    kaynak_baglam: str = "",
    item_id: str = "",
    etiket_tr: str = "",
    donem: str = "",
    tur: str = "insan",
) -> tuple[str, list[str]]:
    """Cevrimdisi/senkron sonrasi hijyen: ayni `_KARAKTER_SIZINTI_KURALLARI` ile TR metindeki kardes sizintisini temizler."""
    ham = str(metin or "").strip()
    if not ham or not kardes_kaynaklar or (tur and tur != "insan"):
        return ham, []
    kardes_norm_map: dict[str, str] = {
        str(sid): _tr_normalle(str(smetin))
        for sid, smetin in kardes_kaynaklar.items()
        if (not item_id or sid != item_id) and str(smetin or "").strip()
    }
    if not kardes_norm_map:
        return ham, []

    kendi_kanit_norm = _tr_normalle(f"{kaynak_tarif or ''} {kaynak_baglam or ''}")
    s = ham.replace("\u0307", "")
    norm = _tr_normalle(s)
    if len(norm) != len(s):
        return ham, []

    araliklar: list[tuple[int, int]] = []
    ayiklanan: list[str] = []
    for et_tr, _et_en, k_re, h_re in _KARAKTER_SIZINTI_KURALLARI:
        if kendi_kanit_norm and k_re.search(kendi_kanit_norm):
            continue
        if _donem_veya_sablon_izinli_mi(
            et_tr,
            k_re,
            item_id=item_id,
            etiket_tr=etiket_tr,
            kaynak_metin=kendi_kanit_norm,
            donem=donem,
        ):
            continue
        if not any(sm and k_re.search(sm) for sm in kardes_norm_map.values()):
            continue
        for m in h_re.finditer(norm):
            bit = m.end()
            ek_m = _TR_SIZINTI_EK_RE.match(norm[bit:])
            if ek_m:
                bit += ek_m.end()
            araliklar.append((m.start(), bit))
            if et_tr not in ayiklanan:
                ayiklanan.append(et_tr)

    if not araliklar:
        return ham, []

    # Cakisan araliklari birlestir ve sondan basa cikar
    araliklar.sort()
    birlestirilmis: list[list[int]] = []
    for bas, bit in araliklar:
        if birlestirilmis and bas <= birlestirilmis[-1][1]:
            birlestirilmis[-1][1] = max(birlestirilmis[-1][1], bit)
        else:
            birlestirilmis.append([bas, bit])

    nokta_var = s.endswith(".")
    buyuk_bas = bool(s[:1].isupper())
    parca = s
    for bas, bit in reversed(birlestirilmis):
        parca = parca[:bas] + " " + parca[bit:]
    parca = re.sub(r"\s*,\s*,+", ", ", parca)
    parca = re.sub(r"\s+", " ", parca).strip(" ,;.-")
    if parca:
        if buyuk_bas:
            parca = parca[0].upper() + parca[1:]
        if nokta_var and not parca.endswith("."):
            parca = f"{parca}."
    return parca, ayiklanan

# SK-8 P1-a: Anlamsiz tekil kategori adlari ve kaynakta gecmeyen ciplak ayirt kliseleri.
_AYIRT_ANLAMSIZ_TEKLER = frozenset({
    "build", "body", "frame", "posture", "stance", "age", "face", "eyes", "hair", "skin",
    "clothes", "clothing", "garment", "garments", "footwear", "hands", "palette", "colour",
    "colours", "color", "colors", "feature", "features", "detail", "details", "trait", "traits",
    "appearance", "style", "look", "expression", "mark", "marks", "distinguishing mark",
    "yapi", "yapı", "yas", "yaş", "yuz", "yüz", "goz", "göz", "sac", "saç", "ten",
    "kiyafet", "kıyafet", "ayakkabi", "ayakkabı", "eller", "palet", "ayirt", "ayırt",
})
_DESC_TEKIL_ANLAMSIZ = frozenset({"build", "features", "details", "traits", "colours", "colors"})
_AYIRT_CIPLAK_KLISE = frozenset({"scar", "scars", "beard", "mustache", "moustache", "tattoo", "tattoos"})
_AYIRT_KAYNAK_GEREKLI: tuple[tuple[str, str, re.Pattern, re.Pattern], ...] = (
    (
        "yara izi",
        "scars",
        re.compile(r"\b(?:yara\s+iz\w*|yara\s*izli|scar(?:red|s|ring)?|[cç]izik\w*|kesik\w*)\b", re.IGNORECASE),
        re.compile(r"\b(?:scars?|scarred|scarring)\b", re.IGNORECASE),
    ),
    (
        "sakal",
        "beard",
        re.compile(r"\b(?:sakal\w*|beard(?:ed)?|goatee)\b", re.IGNORECASE),
        re.compile(r"\b(?:beard(?:ed)?|goatee)\b", re.IGNORECASE),
    ),
    (
        "bıyık",
        "mustache",
        re.compile(r"\b(?:b[iı]y[iı][kğ]\w*|sakal\w*|moustach\w*|mustach\w*)\b", re.IGNORECASE),
        re.compile(r"\b(?:moustach\w*|mustach\w*)\b", re.IGNORECASE),
    ),
)
_DESC_KLISE_ECHO_RE = re.compile(
    r"\b(?:scars?\s*,\s*beard(?:\s*,\s*build)?|beard\s*,\s*build|scars?\s*,\s*build)\b",
    re.IGNORECASE,
)


def _ayirt_sorunlari(
    ayirt_val: str,
    *,
    desc_en: str = "",
    kaynak_metin: str = "",
) -> tuple[list[str], list[str]]:
    """Anlamsiz/bozuk veya kaynakta gecmeyen ayirt parcalarini (en_list, tr_list) olarak dondurur."""
    hit_en: list[str] = []
    hit_tr: list[str] = []
    gorulen: set[str] = set()

    def _kaydet(en_tok: str, tr_tok: str) -> None:
        k = en_tok.lower().strip()
        if k and k not in gorulen:
            gorulen.add(k)
            hit_en.append(en_tok.strip())
            hit_tr.append(tr_tok.strip())

    ayirt_s = str(ayirt_val or "").strip()
    if ayirt_s and ayirt_s.lower() not in profil.BOS_DEGERLER:
        parcalar = [p.strip(" .;-") for p in re.split(r"[,;]+", ayirt_s) if p.strip(" .;-")]
        for p in parcalar:
            norm = re.sub(r"\s+", " ", p).lower()
            if norm in _AYIRT_ANLAMSIZ_TEKLER:
                _kaydet(norm, f"anlamsız ayirt parçası ({norm})")
                continue
            eslesti_kaynak = False
            for et_tr, et_en, k_re, h_re in _AYIRT_KAYNAK_GEREKLI:
                if h_re.search(p):
                    if kaynak_metin:
                        if not k_re.search(kaynak_metin):
                            _kaydet(p, f"kaynakta olmayan {et_tr} ({p})")
                            eslesti_kaynak = True
                    elif norm in _AYIRT_CIPLAK_KLISE:
                        _kaydet(p, f"kaynakta olmayan {et_tr} ({p})")
                        eslesti_kaynak = True
            if not eslesti_kaynak and norm in _AYIRT_CIPLAK_KLISE and not kaynak_metin:
                _kaydet(p, f"çıplak ayirt klişesi ({p})")

    if desc_en:
        for p in re.split(r"[,;]+", str(desc_en)):
            norm = re.sub(r"\s+", " ", p).strip(" .;-").lower()
            if norm in _DESC_TEKIL_ANLAMSIZ:
                _kaydet(norm, f"anlamsız parça ({norm})")
        for m_ec in _DESC_KLISE_ECHO_RE.finditer(str(desc_en)):
            tok = m_ec.group(0).strip()
            if not kaynak_metin or not all(
                k_re.search(kaynak_metin) for _, _, k_re, h_re in _AYIRT_KAYNAK_GEREKLI if h_re.search(tok)
            ):
                _kaydet(tok, f"kaynakta olmayan ayirt klişesi ({tok})")

    return hit_en, hit_tr

# (etiket_tr, etiket_en, kaynak_re, kaynak_olumsuz_re, hedef_re, hedef_yasak_re)
_KAYNAK_DETAY_KURALLARI: tuple[
    tuple[str, str, re.Pattern, re.Pattern | None, re.Pattern, re.Pattern | None],
    ...,
] = (
    (
        "yalınayak",
        "barefoot (do not invent boots or shoes)",
        re.compile(r"\b(?:yal[iı]nayak\w*|[cç][iı]plak\s+ayak\w*|barefoot|bare\s+feet)\b", re.IGNORECASE),
        None,
        re.compile(r"\b(?:barefoot|bare(?:\s+[a-z-]+){0,3}\s+feet|unshod)\b", re.IGNORECASE),
        re.compile(r"\b(?:boots?|shoes?|sandals?|slippers?|clogs?|moccasins?)\b", re.IGNORECASE),
    ),
    (
        "yırtık giysi",
        "tattered/ragged garment wear",
        re.compile(r"\b(?:y[iı]rt[iı]k\w*|pa[cç]avra\w*|tattered|ragged|torn|frayed)\b", re.IGNORECASE),
        None,
        re.compile(r"\b(?:tattered|ragged|torn|frayed|threadbare|worn-through|ripped|shredded|patched)\b", re.IGNORECASE),
        None,
    ),
    (
        "aba / pelerin",
        "cloak / aba / coat",
        re.compile(r"\b(?:aba(?:s[iı]|y[iı]|l[iı]|n[iı]n)?|pelerin\w*|cloak)\b", re.IGNORECASE),
        None,
        re.compile(r"\b(?:cloak|aba|robe|mantle|cape|kaftan|caftan|coat)\b", re.IGNORECASE),
        None,
    ),
    (
        "kara / siyah renk",
        "black / dark garment colour",
        re.compile(r"\b(?:kara|siyah|black)\s+(?:aba\w*|pelerin\w*|kaftan\w*|ceket\w*|palto\w*|cloak|coat|robe|kaftan)\b", re.IGNORECASE),
        None,
        re.compile(r"\b(?:black|charcoal|jet|obsidian|pitch[- ]black|dark|soot)\b", re.IGNORECASE),
        None,
    ),
    (
        "yara izi",
        "scar",
        re.compile(r"\b(?:yara\s+iz\w*|yara\s*izli|scar(?:red|s)?)\b", re.IGNORECASE),
        re.compile(r"\byaras[iı]z\b", re.IGNORECASE),
        re.compile(r"\b(?:scar(?:red|s|ring)?)\b", re.IGNORECASE),
        None,
    ),
    (
        "sakal",
        "beard",
        re.compile(r"\b(?:sakal\w*|beard(?:ed)?)\b", re.IGNORECASE),
        re.compile(r"\b(?:sakals[iı]z|beardless|clean[- ]shaven)\b", re.IGNORECASE),
        re.compile(r"\b(?:beard(?:ed)?|whiskers|stubble|goatee)\b", re.IGNORECASE),
        re.compile(r"\b(?:clean[- ]shaven|beardless)\b", re.IGNORECASE),
    ),
    (
        "bıyık",
        "mustache",
        re.compile(r"\b(?:b[iı]y[iı][kğ]\w*|moustach\w*|mustach\w*)\b", re.IGNORECASE),
        re.compile(r"\bb[iı]y[iı]ks[iı]z\b", re.IGNORECASE),
        re.compile(r"\b(?:moustach\w*|mustach\w*|beard\w*)\b", re.IGNORECASE),
        None,
    ),
    (
        "yün kumaş",
        "wool fabric",
        re.compile(r"\b(?:y[uü]n(?:\s+aba|\s+pelerin|\s+kaftan|\s+ceket|\s+palto|\s+kuma[sş])?|wool(?:len|en)?)\b", re.IGNORECASE),
        None,
        re.compile(r"\b(?:wool(?:len|en)?|fleece)\b", re.IGNORECASE),
        None,
    ),
    (
        "keten kumaş",
        "linen fabric",
        re.compile(r"\b(?:keten\w*|linen)\b", re.IGNORECASE),
        None,
        re.compile(r"\b(?:linen)\b", re.IGNORECASE),
        None,
    ),
    (
        "ipek kumaş",
        "silk fabric",
        re.compile(r"\b(?:ipek\w*|silk(?:en)?)\b", re.IGNORECASE),
        None,
        re.compile(r"\b(?:silk(?:en)?|satin)\b", re.IGNORECASE),
        None,
    ),
    (
        "kadife kumaş",
        "velvet fabric",
        re.compile(r"\b(?:kadife\w*|velvet)\b", re.IGNORECASE),
        None,
        re.compile(r"\b(?:velvet)\b", re.IGNORECASE),
        None,
    ),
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
    "tailored suit", "suit jacket", "blazer", "blazers", "business suit", "tuxedo", "necktie",
    "modern shirt", "polo shirt", "sweatshirt", "sweatpants", "leggings", "parka", "puffer jacket",
    "bomber jacket", "jacket", "jackets", "trousers", "cowboy hat", "fedora", "wide-brimmed western hat", "western hat",
    "stetson", "trilby", "beanie", "camera", "cameras", "digital camera", "dslr",
    "camcorder", "laptop", "tablet", "ipad", "flashlight", "microphone",
)
_OSMANLI_ANAKRONIZM_SOZCUKLER: tuple[str, ...] = (
    "top hat", "bowler hat", "tricorne", "tricorn", "frock coat", "tailcoat",
    "peacoat", "pea coat", "raincoat", "mackintosh", "cowboy boots",
    "double-breasted coat", "wide lapels",
    "heavy dark wool coat", "dark, heavy wool coat", "heavy wool coat", "buttoned coat",
    "fitted breeches", "breeches", "ornate brass buttons", "brass buttons",
    "waistcoat", "cravat", "tailored coat",
)
_OSMANLI_DONEM_RE = re.compile(
    r"\b(?:ottoman|osmanl[iı]\w*|seljuk|sel[cç]uklu|byzantine|bizans|safavid|persian|mamluk|eastern|istanbul|galata|anatolia|anadolu)\b",
    re.IGNORECASE,
)
_MODERN_RE = re.compile(
    r"(?<!\w)(?:" + "|".join(re.escape(w) for w in MODERN_SOZCUKLER) + r"|suit(?!\s+of\s+armou?r))(?!\w)",
    re.IGNORECASE,
)
_OSMANLI_ANAKRONIZM_RE = re.compile(
    r"(?<!\w)(?:" + "|".join(re.escape(w) for w in _OSMANLI_ANAKRONIZM_SOZCUKLER) + r")(?!\w)",
    re.IGNORECASE,
)


def donem_kiyafet_yonergesi(donem: str) -> str:
    """Tarihsel donem + bolge/kultur icin zorunlu kostum katmani yonergesi (cagdas filmde '')."""
    d = str(donem or "").strip()
    if not tarihsel_donem_mi(d):
        return ""
    if _OSMANLI_DONEM_RE.search(d):
        return (
            "Authentic Ottoman/Eastern historical attire is MANDATORY for every human character "
            "(e.g. kaftan, entari, loose shalwar/salvar, woven waist sash/kusak, wool aba cloak, "
            "turban/kavuk/sarik or felt cap, yemeni shoes or curved-toe leather boots). "
            "STRICTLY FORBID Western European or modern garments: heavy dark wool coat, buttoned coat, "
            "fitted breeches, breeches, ornate brass buttons, tailored suit, modern shirt, suit, jacket, trousers."
        )
    return (
        "Authentic period attire matching the historical era and region is MANDATORY for every human character. "
        "STRICTLY FORBID modern garments: tailored suit, modern shirt, suit, jacket, trousers, jeans, zipper, sneakers."
    )

# Mekan kartlarindan cikarilirken genel sifat/rol/zaman sozcukleri karakter alaninda yanlis pozitif uretmesin.
_MEKAN_GENEL_ATLA = frozenset({
    "setting", "place", "area", "scene", "location", "space", "zone", "part", "section", "side", "main",
    "lower", "upper", "inner", "outer", "open", "closed", "dark", "light", "wet", "dry", "old", "new",
    "big", "small", "night", "midnight", "dawn", "dusk", "day", "storm", "fog", "rain", "sea", "water",
    "stone", "wood", "wooden", "oak", "iron", "brass", "gold", "silver", "black", "white", "red", "blue",
    "captain", "sailor", "king", "queen", "man", "woman", "child", "ottoman", "turkish", "century",
    "cabin", "cabins", "deck", "decks", "quarters",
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
    alanlar_tr: Mapping[str, Any] | None = None,
    donem: str = "",
    yasakli_terimler: Sequence[str] = (),
    mekan_kartlari: Mapping[str, Any] | Sequence[str] | None = None,
    kardes_kartlar: Mapping[str, Any] | None = None,
    kardes_kaynaklar: Mapping[str, str] | None = None,
    kaynak_tarif: str = "",
    kaynak_baglam: str = "",
    item_id: str = "",
    etiket_tr: str = "",
    desc_tr: str = "",
    tr_tutarlilik: bool = True,
) -> dict[str, Any]:
    """Karakter tarifini ve (varsa) 12 gorsel alanini 7 kurala gore belirlenimci olarak denetler.
    Donus: {"gecti": bool, "sorunlar": list[dict], "geri_bildirim_en": str, "neden_tr": str}."""
    if isinstance(hedef, Mapping):
        desc_en = str(hedef.get("desc_en") or hedef.get("description") or "").strip()
        tur = str(tur or hedef.get("tur") or "").strip() or _karakter.karakter_turu(hedef)
        if alanlar is None and isinstance(hedef.get("alanlar"), Mapping):
            alanlar = hedef["alanlar"]
        if alanlar_tr is None and isinstance(hedef.get("alanlar_tr"), Mapping):
            alanlar_tr = hedef["alanlar_tr"]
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
        dolgu_hit: list[str] = []
        for a in profil.KARAKTER_GORSEL_ALANLARI:
            val = str(alanlar.get(a) or "").strip()
            if acik_dolgu_mu(val):
                dolgu_hit.append(f"{a}={val!r}")
            if dolgu_deger_mi(val):
                if a not in serbest:
                    eksik.append(a)
            else:
                en_parcalar.append(val)
                if profil.TURKCE_HARF.search(val):
                    tr_sizinti.append(a)
        if isinstance(alanlar_tr, Mapping):
            for a, val_tr in alanlar_tr.items():
                vtr = str(val_tr or "").strip()
                if acik_dolgu_mu(vtr):
                    dolgu_hit.append(f"{a}_tr={vtr!r}")
        if eksik:
            ekle(
                "bos_alan",
                f"Missing required visual fields for {etkin_tur}: {', '.join(eksik)}. Fill every required field with a concrete English visual phrase.",
                f"Eksik görsel alanlar: {', '.join(eksik)}",
            )
        if dolgu_hit:
            ekle(
                "dolgu_alan",
                f"Placeholder filler values are forbidden in fields ({', '.join(dolgu_hit[:6])}). Leave unknown fields empty '' or describe concrete visible traits.",
                f"Alanlarda dolgu yer-tutucu değer kullanıldı: {', '.join(dolgu_hit[:6])}",
            )
        if tr_sizinti:
            ekle(
                "turkce_sizinti",
                f"Turkish characters found in English fields: {', '.join(tr_sizinti)}. Write plain fields in ENGLISH ONLY.",
                f"İngilizce alanda Türkçe harf kaldı: {', '.join(tr_sizinti)}",
            )
    elif not desc_en:
        ekle("bos_alan", "English description is empty.", "İngilizce karakter tarifi boş")

    dolgu_metin_hit: list[str] = []
    for metin_kontrol in (desc_en, desc_tr):
        if metin_kontrol:
            for m_dg in _DOLGU_IC_RE.finditer(metin_kontrol):
                tok = m_dg.group(0).strip()
                if tok.lower() not in {x.lower() for x in dolgu_metin_hit}:
                    dolgu_metin_hit.append(tok)
    if dolgu_metin_hit and not any(s["kural"] == "dolgu_alan" for s in sorunlar):
        ekle(
            "dolgu_alan",
            f"Placeholder filler text leaked into description ({', '.join(dolgu_metin_hit[:5])}). Remove placeholder values completely.",
            f"Tarife dolgu yer-tutucu ifade sızdı: {', '.join(dolgu_metin_hit[:5])}",
        )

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

    rol_soz = _kimlik_rol_metni(item_id, etiket_tr)
    kendi_kelimeler = _sozcuk_kumesi(item_id.replace("_", " "), etiket_tr, rol_soz, donem)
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

    # c1. Plan kompozisyonu / kamera / kadraj / isik sizintisi (SK-9 P1)
    plan_hit: list[str] = []
    for m in _PLAN_KOMPOZISYON_RE.finditer(tam_en):
        tok = m.group(0).strip().lower()
        if tok not in plan_hit:
            plan_hit.append(tok)
    if plan_hit:
        ornek_plan = ", ".join(plan_hit[:6])
        ekle(
            "plan_kompozisyon",
            f"Shot composition, framing, camera or lighting language leaked into character identity ({ornek_plan}). Describe ONLY permanent physical appearance and garments for a neutral turnaround sheet.",
            f"Karakter kimliğine plan, kadraj veya kamera dili sızdı: {ornek_plan}",
        )

    # c2. Poz sizintisi (seated posture, sitting, kneeling, crouching -> tum tam boy panelleri oturtuyor, DZ-B1)
    poz_hit: list[str] = []
    for m in _POZ_RE.finditer(tam_en):
        tok = m.group(0).strip().lower()
        if tok not in poz_hit:
            poz_hit.append(tok)
    if poz_hit:
        ornek_poz = ", ".join(poz_hit[:5])
        ekle(
            "poz_sizintisi",
            f"Non-neutral pose leaked into character fields ({ornek_poz}). Character turnaround sheets require neutral standing posture only; remove seated, sitting, kneeling or crouching phrases.",
            f"Karakter tarifine oturan veya eğilen poz sızdı: {ornek_poz}",
        )

    # c3. Ten/yuz alaninda mecaz veya kaynakta olmayan obje/murekkep/dovme/parsomen sizintisi (DZ-B1)
    mecaz_hit: list[str] = []
    for m in _MECAZ_RE.finditer(tam_en):
        tok = m.group(0).strip().lower()
        if tok not in mecaz_hit:
            mecaz_hit.append(tok)
    kaynak_tum = f"{kaynak_tarif or ''} {kaynak_baglam or ''}"
    kaynak_murekkep_var = bool(_KAYNAK_MUREKKEP_DOVME_RE.search(kaynak_tum))
    if alanlar is not None:
        for alan_adi in ("ten", "yuz"):
            alan_val = str(alanlar.get(alan_adi) or "").strip()
            if not alan_val or alan_val.lower() in profil.BOS_DEGERLER:
                continue
            for m in _TEN_YUZ_OBJE_RE.finditer(alan_val):
                tok = m.group(0).strip().lower()
                if kaynak_murekkep_var and re.search(r"ink|tattoo|parchment", tok):
                    continue
                if tok not in mecaz_hit:
                    mecaz_hit.append(tok)
    if mecaz_hit:
        ornek_m = ", ".join(mecaz_hit[:5])
        ekle(
            "mecaz_obje_sizintisi",
            f"Metaphor or unrequested object/ink/tattoo leaked into face/skin fields ({ornek_m}). Describe only literal observable skin and facial traits.",
            f"Yüz veya ten alanına mecaz ya da kaynakta olmayan nesne/mürekkep/dövme sızdı: {ornek_m}",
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

    # e. Donemle celisen modern / Avrupa giyim sozcukleri + Look DNA yasakli_terimler
    if tarihsel_donem_mi(donem):
        osmanli_mi = bool(_OSMANLI_DONEM_RE.search(str(donem or "")))
        modern_set = {m.group(0).lower() for m in _MODERN_RE.finditer(tam_en)}
        if osmanli_mi:
            modern_set |= {m.group(0).lower() for m in _OSMANLI_ANAKRONIZM_RE.finditer(tam_en)}
        modern = sorted(modern_set)
        if modern:
            donem_ornek = (
                " Use authentic Ottoman period garments instead (kaftan, entari, loose shalwar/salvar, "
                "woven waist sash/kusak, wool aba, turban/kavuk/sarik, yemeni or leather boots)."
                if osmanli_mi
                else " Replace with authentic period materials, headgear and garments."
            )
            ekle(
                "donem_celiskisi",
                f"Anachronistic, European or modern terms contradict the historical era '{donem}': {', '.join(modern[:6])}.{donem_ornek}",
                f"Dönemle çelişen anakronik/modern veya Avrupa giyim sözcüğü bulundu: {', '.join(modern[:6])}",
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

    # f1. Meslek/unvan tabanli sahte yas ("captain's age" vb.) kaynak bos olsa bile reddedilir (SK-2)
    if etkin_tur == "insan":
        sahte_yas_en: list[str] = []
        sahte_yas_tr: list[str] = []
        yas_kontrol = " ".join(p for p in (tam_en, desc_tr) if p)
        for m_sy in _SAHTE_MESLEK_YAS_RE.finditer(yas_kontrol):
            tok = m_sy.group(0).strip().lower()
            if tok not in sahte_yas_en:
                sahte_yas_en.append(tok)
                sahte_yas_tr.append(f"sahte meslek yaşı ({tok})")
        if sahte_yas_en and not kaynak_tarif:
            ekle(
                "uydurma_nitelik",
                f"Invalid role-based age label ({', '.join(sahte_yas_en[:4])}). Describe real apparent age/sex (e.g. 'adult man') instead of a trade or title.",
                f"Meslek veya unvan içeren geçersiz yaş değeri kullanıldı: {', '.join(sahte_yas_tr[:4])}",
            )
    else:
        sahte_yas_en, sahte_yas_tr = [], []

    # f2. Somut kaynak detay korunumu ve uydurma yas/vucut sifati denetimi (DZ-B2 / SK-2)
    if kaynak_tarif and etkin_tur == "insan":
        kayip_en: list[str] = []
        kayip_tr: list[str] = []
        ayak_metin = str(alanlar.get("ayakkabi") or "") if alanlar is not None else desc_en
        for etiket_tr_k, etiket_en_k, k_re, k_olumsuz, h_re, h_yasak in _KAYNAK_DETAY_KURALLARI:
            if not k_re.search(kaynak_tarif):
                continue
            if k_olumsuz is not None and k_olumsuz.search(kaynak_tarif):
                continue
            hedef_eksik = not h_re.search(tam_en)
            yasak_var = False
            if h_yasak is not None:
                kontrol_metni = ayak_metin if etiket_tr_k == "yalınayak" else tam_en
                yasak_var = bool(h_yasak.search(kontrol_metni))
            if hedef_eksik or yasak_var:
                kayip_en.append(etiket_en_k)
                kayip_tr.append(etiket_tr_k)
        if kayip_en:
            ekle(
                "kaynak_detay_kaybi",
                f"Concrete visual detail(s) from the source note were lost or contradicted: {', '.join(kayip_en[:6])}. Preserve every concrete physical and garment detail faithfully.",
                f"Kaynak metindeki somut görsel ayrıntı kayboldu veya çelişti: {', '.join(kayip_tr[:6])}",
            )

        kaynak_birlesik = f"{kaynak_tarif} {kaynak_baglam or ''}".strip()
        uydurma_en: list[str] = list(sahte_yas_en)
        uydurma_tr: list[str] = list(sahte_yas_tr)
        m_ma = _MIDDLE_AGED_EN_RE.search(tam_en)
        if m_ma and not _MIDDLE_AGED_KAYNAK_RE.search(kaynak_birlesik):
            uydurma_en.append(m_ma.group(0).lower())
            uydurma_tr.append(f"orta yaşlı ({m_ma.group(0).lower()})")
        # SK-9 P3: TR alanlar_tr.yas veya celisen/sahte-yasli desc_tr icindeki kaynaksiz 'orta yaşlı'
        if not _MIDDLE_AGED_KAYNAK_RE.search(kaynak_birlesik):
            tr_yas_val = str(alanlar_tr.get("yas") or "").strip() if isinstance(alanlar_tr, Mapping) else ""
            tr_orta_re = re.compile(r"\borta\s+ya[sş]l[iı]\b|\borta\s+ya[sş]lar[iı]nda\b", re.IGNORECASE)
            if tr_yas_val and tr_orta_re.search(tr_yas_val):
                uydurma_en.append("orta yaşlı (alanlar_tr.yas)")
                uydurma_tr.append("Türkçe yaş alanında kaynakta olmayan orta yaşlı")
            elif desc_tr and tr_orta_re.search(desc_tr) and (
                bool(sahte_yas_en)
                or bool(_GENC_KAYNAK_RE.search(kaynak_birlesik))
                or bool(re.search(r"\b(?:adult\s+(?:man|woman|figure)|young\s+(?:boy|girl|cabin\s+boy|man|woman))\b", desc_en, re.IGNORECASE))
            ):
                uydurma_en.append("orta yaşlı (tr)")
                uydurma_tr.append("Türkçe özette kaynakta olmayan orta yaşlı")
        slim_hit = [m.group(0).lower() for m in _SLIM_UYDURMA_RE.finditer(tam_en)]
        if slim_hit and not _SLIM_IPUCU_RE.search(kaynak_birlesik):
            tok = slim_hit[0]
            uydurma_en.append(tok)
            uydurma_tr.append(f"kaynakta olmayan yapı sıfatı ({tok})")
        if _YASLI_KAYNAK_RE.search(kaynak_tarif) and _YASLI_CELISKI_RE.search(tam_en):
            m_c = _YASLI_CELISKI_RE.search(tam_en)
            if m_c and m_c.group(0).lower() not in uydurma_en:
                uydurma_en.append(m_c.group(0).lower())
                uydurma_tr.append(f"yaş çelişkisi ({m_c.group(0).lower()})")
        if _GENC_KAYNAK_RE.search(kaynak_tarif) and _GENC_CELISKI_RE.search(tam_en):
            m_c = _GENC_CELISKI_RE.search(tam_en)
            if m_c and m_c.group(0).lower() not in uydurma_en:
                uydurma_en.append(m_c.group(0).lower())
                uydurma_tr.append(f"yaş çelişkisi ({m_c.group(0).lower()})")
        if _iri_kaynak_var_mi(kaynak_tarif) and _IRI_CELISKI_RE.search(tam_en):
            m_c = _IRI_CELISKI_RE.search(tam_en)
            if m_c and m_c.group(0).lower() not in uydurma_en:
                uydurma_en.append(m_c.group(0).lower())
                uydurma_tr.append(f"yapı çelişkisi ({m_c.group(0).lower()})")
        if _ZAYIF_KAYNAK_RE.search(kaynak_tarif) and _ZAYIF_CELISKI_RE.search(tam_en):
            m_c = _ZAYIF_CELISKI_RE.search(tam_en)
            if m_c and m_c.group(0).lower() not in uydurma_en:
                uydurma_en.append(m_c.group(0).lower())
                uydurma_tr.append(f"yapı çelişkisi ({m_c.group(0).lower()})")
        if uydurma_en:
            ekle(
                "uydurma_nitelik",
                f"Unrequested or contradicting age/build attributes were invented ({', '.join(uydurma_en[:5])}). Do not invent stock labels like 'lean' or 'middle-aged' unless supported by the source note.",
                f"Kaynak metinde olmayan veya çelişen nitelik uyduruldu: {', '.join(uydurma_tr[:5])}",
            )

    # f3. Anlamsiz/bozuk veya kaynakta gecmeyen ayirt parcalari (SK-8 P1-a)
    if etkin_tur == "insan":
        ayirt_ham = str(alanlar.get("ayirt") or "").strip() if alanlar is not None else ""
        kaynak_ayirt = f"{kaynak_tarif or ''} {kaynak_baglam or ''}".strip()
        ayirt_en, ayirt_tr = _ayirt_sorunlari(ayirt_ham, desc_en=desc_en, kaynak_metin=kaynak_ayirt)
        if ayirt_en:
            ekle(
                "uydurma_ayirt",
                f"Invalid, placeholder or ungrounded distinguishing mark(s) found ({', '.join(ayirt_en[:5])}). Remove meaningless single words like 'build' and unmentioned scars/beards from `ayirt` and `description`.",
                f"Anlamsız veya kaynakta olmayan ayırt edici özellik bulundu: {', '.join(ayirt_tr[:5])}",
            )

    # g. Kardes karakterlerin KENDI kanit metninden ayirt edici ozellik sizintisi (SK-8 P1-a / SK-9 P2, 3 kanal: EN + tr + alanlar_tr)
    if kardes_kaynaklar and etkin_tur == "insan":
        sizinti_bulgu = karakter_sizintilari(
            hedef,
            desc_en=desc_en,
            alanlar=alanlar,
            desc_tr=desc_tr,
            alanlar_tr=alanlar_tr,
            kardes_kaynaklar=kardes_kaynaklar,
            kaynak_tarif=kaynak_tarif,
            kaynak_baglam=kaynak_baglam,
            item_id=item_id,
            etiket_tr=etiket_tr,
            donem=donem,
            tur=etkin_tur,
        )
        if sizinti_bulgu:
            sizinti_en = [f"{b['etiket_en']} (from {b['kardes']}, in {b['kanallar_en']})" for b in sizinti_bulgu[:5]]
            sizinti_tr = [f"{b['etiket_tr']} ({b['kanallar_tr']})" for b in sizinti_bulgu[:5]]
            ekle(
                "karakter_sizintisi",
                f"Visual trait(s) belonging to another character leaked into this card: {', '.join(sizinti_en)}. Remove sibling traits from description, alanlar, tr and alanlar_tr and describe ONLY this character's own source evidence.",
                f"Başka karaktere ait özellik bu tarife sızdı: {', '.join(sizinti_tr)}",
            )

    # g2. SK-9 P3: EN <-> TR kiyafet tutarliligi (EN 'entari' -> TR 'entari', 'kaftan' degil)
    if etkin_tur == "insan" and (desc_tr or alanlar_tr):
        tr_uyumsuz = en_tr_kiyafet_uyumsuzluklari(desc_en, alanlar, desc_tr, alanlar_tr)
        if tr_uyumsuz:
            ozet_en = ", ".join(f"TR '{u['tr_hatali']}' vs EN '{u['en_beklenen']}'" for u in tr_uyumsuz[:4])
            ozet_tr = ", ".join(f"{u['tr_hatali']} (EN: {u['en_beklenen']})" for u in tr_uyumsuz[:4])
            ekle(
                "tr_kiyafet_uyumsuzlugu",
                f"Turkish garment terms contradict English description ({ozet_en}). Align Turkish `tr` and `alanlar_tr` to the exact garment types in English (entari->entari, kaftan->kaftan, aba->aba, salvar->şalvar, sash->kuşak, yemeni->yemeni).",
                f"Türkçe kıyafet ifadesi İngilizce tarifle çelişiyor: {ozet_tr}",
            )

        # g3. SK-9 EK-2: Bozuk/uydurma TR sozcuk, EN-TR yas celiskisi, EN bare feet -> TR yalinayak, TR plan eylemi
        if tr_tutarlilik:
            for ts in tr_tutarlilik_sorunlari(
                hedef,
                desc_en=desc_en,
                alanlar=alanlar,
                desc_tr=desc_tr,
                alanlar_tr=alanlar_tr,
                kaynak_tarif=kaynak_tarif,
                item_id=item_id,
                etiket_tr=etiket_tr,
                tur=etkin_tur,
            ):
                ekle(ts["kod"], ts["mesaj_en"], ts["mesaj"])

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
_PLAN_KOMPOZISYON_TEMIZ_RE = re.compile(r"(?:(?:while|and|in)\s+)?" + f"(?:{_PLAN_KOMPOZISYON_RE.pattern})", re.IGNORECASE)
_POZ_TEMIZ_RE = re.compile(r"(?:(?:while|and|in\s+a|with\s+a)\s+)?" + f"(?:{_POZ_RE.pattern})", re.IGNORECASE)
_MECAZ_TEMIZ_RE = re.compile(r"(?:(?:with|showing|bearing|carrying)\s+)?" + f"(?:{_MECAZ_RE.pattern})", re.IGNORECASE)
_TEN_YUZ_OBJE_TEMIZ_RE = re.compile(
    r"(?:(?:with|and|faint|faded|dark|old|weathered)\s+){0,2}(?:"
    + _TEN_YUZ_OBJE_RE.pattern
    + r")(?:\s+(?:marks?|stains?|lines?|skin|patterns?|details?))?",
    re.IGNORECASE,
)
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
    *,
    ten_yuz_obje_suz: bool = False,
) -> tuple[str, list[str], bool, bool]:
    """Tek bir virgul/noktali virgul parcasindan mekan/eylem/hava/poz/mecaz ve benzetmeleri ayiklar.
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

    kurallar = [
        (_PLAN_KOMPOZISYON_RE, _PLAN_KOMPOZISYON_TEMIZ_RE),
        (_HAVA_RE, _HAVA_TEMIZ_RE),
        (_EYLEM_RE, _EYLEM_TEMIZ_RE),
        (_POZ_RE, _POZ_TEMIZ_RE),
        (_MECAZ_RE, _MECAZ_TEMIZ_RE),
        (_MEKAN_RE, _MEKAN_TEMIZ_RE),
        (_HAVA_ZEMIN_SIFAT_RE, _HAVA_ZEMIN_SIFAT_RE),
        (_DOLGU_IC_RE, _DOLGU_IC_RE),
    ]
    if ten_yuz_obje_suz:
        kurallar.append((_TEN_YUZ_OBJE_RE, _TEN_YUZ_OBJE_TEMIZ_RE))
    for kontrol_re, temiz_re in kurallar:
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


_ERKEK_IPUCU_RE = re.compile(
    r"\b(?:kaptan\w*|pa[sş]a\w*|reis\w*|marangoz\w*|adam\w*|erkek\w*|bey\w*|usta\w*|mi[cç]o\w*|man|male|boy|captain|pasha|carpenter|sailor)\b",
    re.IGNORECASE,
)
_KADIN_IPUCU_RE = re.compile(
    r"\b(?:kad[iı]n\w*|han[iı]m\w*|k[iı]z\w*|woman|female|girl|lady)\b",
    re.IGNORECASE,
)


def _notr_yas_yedegi(kaynak: str) -> str:
    if _KADIN_IPUCU_RE.search(kaynak) and not _ERKEK_IPUCU_RE.search(kaynak):
        return "adult woman"
    if _ERKEK_IPUCU_RE.search(kaynak):
        return "adult man"
    return "adult figure"


def ayirt_temizle(
    metin: str,
    *,
    kaynak_tarif: str = "",
    alan_adi: str = "",
) -> tuple[str, list[str]]:
    """Anlamsiz tekil parcalari ('build' vb.) ve kaynakta olmayan ciplak ayirt kliselerini ('scars, beard, build') temizler."""
    ham = str(metin or "").strip()
    if not ham or ham.lower() in profil.BOS_DEGERLER:
        return ham, []
    kaynak = str(kaynak_tarif or "").strip()
    ayik: list[str] = []
    gorulen: set[str] = set()
    degisti = False
    islenen = ham

    if alan_adi != "ayirt" and _DESC_KLISE_ECHO_RE.search(islenen):
        def _echo_sil(m: re.Match) -> str:
            nonlocal degisti
            tok = m.group(0).strip()
            if not kaynak or not all(
                k_re.search(kaynak) for _, _, k_re, h_re in _AYIRT_KAYNAK_GEREKLI if h_re.search(tok)
            ):
                _ekle_tekil(ayik, gorulen, tok)
                degisti = True
                return " "
            return tok

        islenen = _DESC_KLISE_ECHO_RE.sub(_echo_sil, islenen)

    parcalar = [p.strip() for p in re.split(r"\s*[,;]\s*", islenen) if p.strip()]
    kalan: list[str] = []
    for p in parcalar:
        norm = re.sub(r"\s+", " ", p).strip(" .;-").lower()
        if alan_adi == "ayirt":
            if norm in _AYIRT_ANLAMSIZ_TEKLER:
                _ekle_tekil(ayik, gorulen, p)
                degisti = True
                continue
            elendi = False
            for _, _, k_re, h_re in _AYIRT_KAYNAK_GEREKLI:
                if h_re.search(p):
                    if (kaynak and not k_re.search(kaynak)) or (not kaynak and norm in _AYIRT_CIPLAK_KLISE):
                        _ekle_tekil(ayik, gorulen, p)
                        degisti = True
                        elendi = True
                        break
            if elendi:
                continue
            if norm in _AYIRT_CIPLAK_KLISE and not kaynak:
                _ekle_tekil(ayik, gorulen, p)
                degisti = True
                continue
        else:
            if norm in _DESC_TEKIL_ANLAMSIZ:
                _ekle_tekil(ayik, gorulen, p)
                degisti = True
                continue
        kalan.append(p)

    if not degisti:
        return ham, []
    son = ", ".join(kalan)
    son = re.sub(r"\s*,\s*,+", ", ", son)
    son = re.sub(r"\s+", " ", son).strip(" ,;.-")
    return son, ayik


def uydurma_temizle(
    metin: str,
    *,
    kaynak_tarif: str = "",
    alan_adi: str = "",
) -> tuple[str, list[str]]:
    """Sahte meslek yasini ('captain's age') ve kaynak metinde gecmeyen veya celisen yas/beden uydurmalarini
    ('in his middle years', 'middle-aged', 'lean frame', 'slender, worn frame') deterministik olarak ayiklar."""
    ham = str(metin or "").strip()
    if not ham:
        return "", []
    son = ham
    ayik: list[str] = []
    gorulen: set[str] = set()

    def _cikar(m: re.Match) -> str:
        _ekle_tekil(ayik, gorulen, m.group(0))
        return " "

    if _SAHTE_MESLEK_YAS_RE.search(son):
        son = _SAHTE_MESLEK_YAS_RE.sub(_cikar, son)

    kaynak = str(kaynak_tarif or "").strip()
    if kaynak:
        if not _MIDDLE_AGED_KAYNAK_RE.search(kaynak) and _MIDDLE_AGED_EN_RE.search(son):
            son = _MIDDLE_AGED_EN_RE.sub(_cikar, son)
        if not _SLIM_IPUCU_RE.search(kaynak) and _SLIM_UYDURMA_RE.search(son):
            son = _SLIM_UYDURMA_RE.sub(_cikar, son)
        if _YASLI_KAYNAK_RE.search(kaynak) and not _GENC_KAYNAK_RE.search(kaynak) and _YASLI_CELISKI_RE.search(son):
            son = _YASLI_CELISKI_RE.sub(_cikar, son)
        if _GENC_KAYNAK_RE.search(kaynak) and not _YASLI_KAYNAK_RE.search(kaynak) and _GENC_CELISKI_RE.search(son):
            son = _GENC_CELISKI_RE.sub(_cikar, son)
        if _iri_kaynak_var_mi(kaynak) and _IRI_CELISKI_RE.search(son):
            son = _IRI_CELISKI_RE.sub(_cikar, son)
        if _ZAYIF_KAYNAK_RE.search(kaynak) and _ZAYIF_CELISKI_RE.search(son):
            son = _ZAYIF_CELISKI_RE.sub(_cikar, son)

    if not ayik:
        return ham, []

    son = re.sub(r"\s*,\s*,+", ", ", son)
    son = re.sub(r"\s+", " ", son).strip(" ,;.-")
    while True:
        yeni = _OKSUZ_KENAR_RE.sub("", son).strip(" ,;.-")
        if yeni == son:
            break
        son = yeni
    if alan_adi == "yas" and not son:
        son = _notr_yas_yedegi(f"{kaynak} {ham}")
    elif alan_adi == "yapi" and not son:
        son = "average build"
    return son, ayik


def tarif_temizle(
    metin: str,
    *,
    mekan_kartlari: Mapping[str, Any] | Sequence[str] | None = None,
    ten_yuz_obje_suz: bool = False,
    kaynak_tarif: str = "",
    alan_adi: str = "",
) -> tuple[str, list[str]]:
    """Karakter tarifinden mekan/eylem/hava/poz/mecaz/zemin, benzetme ve uydurma yas/beden ifadelerini ayiklar.
    Temiz tarif degismediyse noktalama bozulmadan aynen doner. Donus: (temiz_metin, ayiklanan)."""
    ham = str(metin or "").strip().rstrip(".")
    if not ham:
        return "", []
    if dolgu_deger_mi(ham):
        return "", [ham]
    ek_mekan_re: re.Pattern | None = None
    if mekan_kartlari:
        anahtarlar = _mekan_anahtarlari(mekan_kartlari, set())
        if anahtarlar:
            ek_mekan_re = re.compile(
                f"{_MEKAN_ON_EDAT}\\b(?:" + "|".join(re.escape(k) for k in anahtarlar) + r")\b",
                re.IGNORECASE,
            )

    uydurma_son, uydurma_ayik = uydurma_temizle(ham, kaynak_tarif=kaynak_tarif, alan_adi=alan_adi)
    herhangi_degisti = bool(uydurma_ayik)
    islenen = uydurma_son if herhangi_degisti else ham

    ayirt_son, ayirt_ayik = ayirt_temizle(islenen, kaynak_tarif=kaynak_tarif, alan_adi=alan_adi)
    if ayirt_ayik:
        herhangi_degisti = True
        islenen = ayirt_son

    parcalar = [p.strip() for p in re.split(r"\s*[,;]\s*|\.\s+", islenen) if p.strip()]
    temiz_parcalar: list[str] = []
    ayiklanan: list[str] = []
    gorulen: set[str] = set()
    for a in (*uydurma_ayik, *ayirt_ayik):
        _ekle_tekil(ayiklanan, gorulen, a)
    gaunt_var = bool(re.search(r"\bgaunt\b", islenen, re.IGNORECASE))

    for p in parcalar:
        temiz_p, ayik_p, degisti, gaunt_var = _parca_temizle(
            p, gaunt_var, ek_mekan_re=ek_mekan_re, ten_yuz_obje_suz=ten_yuz_obje_suz,
        )
        if degisti:
            herhangi_degisti = True
        for a in ayik_p:
            _ekle_tekil(ayiklanan, gorulen, a)
        if temiz_p:
            temiz_parcalar.append(temiz_p)

    if not herhangi_degisti:
        return ham, []
    sonuc = ", ".join(temiz_parcalar)
    if alan_adi == "yas" and not sonuc:
        sonuc = _notr_yas_yedegi(f"{kaynak_tarif} {ham}")
    return sonuc, ayiklanan


def alanlari_temizle(
    alanlar: Mapping[str, Any] | None,
    *,
    mekan_kartlari: Mapping[str, Any] | Sequence[str] | None = None,
    kaynak_tarif: str = "",
    tasinan_none_koru: bool = True,
) -> tuple[dict[str, str], list[str]]:
    """Karakter gorsel alanlari sozlugundeki her alani `tarif_temizle` ile temizler (girdiyi degistirmez).
    `ten` ve `yuz` alanlarinda kaynakta olmayan obje/murekkep/dovme/parsomen sizintilarini,
    uydurma yas/beden ifadelerini ve dolgu yer-tutuculari ('Not specified', 'Not visible', '(boş)' vb.) ayiklar."""
    if not isinstance(alanlar, Mapping):
        return {}, []
    kaynak_murekkep_var = bool(_KAYNAK_MUREKKEP_DOVME_RE.search(str(kaynak_tarif or "")))
    sonuc: dict[str, str] = {}
    ayiklanan: list[str] = []
    gorulen: set[str] = set()
    for anahtar, deger in alanlar.items():
        k_str = str(anahtar)
        ham = str(deger or "").strip()
        if tasinan_none_koru and k_str == "tasinan" and ham.lower() == "none":
            sonuc[k_str] = "none"
            continue
        if dolgu_deger_mi(ham):
            sonuc[k_str] = ""
            if ham:
                _ekle_tekil(ayiklanan, gorulen, ham)
            continue
        obje_suz = k_str in ("ten", "yuz") and not kaynak_murekkep_var
        temiz, ayik = tarif_temizle(
            ham,
            mekan_kartlari=mekan_kartlari,
            ten_yuz_obje_suz=obje_suz,
            kaynak_tarif=kaynak_tarif,
            alan_adi=k_str,
        )
        sonuc[k_str] = temiz
        for a in ayik:
            _ekle_tekil(ayiklanan, gorulen, a)
    return sonuc, ayiklanan


_DONEM_UYARI_KURALLARI = frozenset({
    "donem_celiskisi",
    "uydurma_nitelik",
    "kaynak_detay_kaybi",
    "yasakli_terim",
    "karakter_sizintisi",
    "uydurma_ayirt",
    "plan_kompozisyon",
    "dolgu_alan",
    "tr_kiyafet_uyumsuzlugu",
    "tr_bozuk_sozcuk",
    "tr_yas_uyumsuzlugu",
    "tr_yalinayak_eksik",
    "tr_plan_eylemi",
})

_OTOMATIK_KAYNAK_TURLERI = frozenset({"otomatik", "senaryo_terfi", "duzeltme", "ai", "model"})
_ADAY_KOK_GENEL = frozenset({
    "orta", "yasli", "genc", "yetiskin", "adam", "kadin", "kisi", "figur", "ince", "yapili",
    "kararli", "uzun", "kisa", "eski", "yeni", "solgun", "yas", "yapi",
    "kaptan", "denizci", "marangoz", "usta", "pasa", "reis", "man", "woman", "adult",
    "yalinayak", "ciplak", "ayak", "ayakli", "yirtik", "parcalanmis", "pacavra",
    "kara", "siyah", "koyu", "acik", "beyaz", "kirmizi", "mavi", "yesil",
    "aba", "pelerin", "kaftan", "salvar", "entari", "kusak", "kambur",
    "goz", "bandi", "bantli", "kirbac", "kapusonlu", "kukuletali", "giymis", "giyen",
})


def _dosya_json_guvenli(yol: Any, varsayilan: Any) -> Any:
    import json
    from pathlib import Path

    p = Path(yol)
    if not p.is_file():
        return varsayilan
    try:
        veri = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return varsayilan
    return veri if isinstance(veri, type(varsayilan)) else varsayilan


def _dosya_metin_guvenli(yol: Any) -> str:
    from pathlib import Path

    p = Path(yol)
    if not p.is_file():
        return ""
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _karakter_aday_kokleri(cid: str, tr_val: str, *, guvenilir_tr: bool = True) -> list[list[str]]:
    import _kimlik_ad

    kokler: list[list[str]] = []
    id_kok = _kimlik_ad.katla(cid)
    if id_kok:
        kokler.append(id_kok)
    ilk_parca = str(tr_val or "").split(",")[0].strip()
    if ilk_parca and (guvenilir_tr or len(id_kok) < 2):
        ilk_norm = _tr_normalle(ilk_parca)
        sizinti_parca_mi = any(
            k_re.search(ilk_norm) or h_re.search(ilk_norm)
            for _, _, k_re, h_re in _KARAKTER_SIZINTI_KURALLARI
        )
        if not sizinti_parca_mi:
            tr_kok = _kimlik_ad.katla(ilk_parca)
            ozel = [t for t in tr_kok if t not in _ADAY_KOK_GENEL and len(t) >= 3]
            if tr_kok and len(tr_kok) <= 4 and ozel:
                kokler.append(tr_kok)
    return kokler


def _satir_kok_eslesir(metin: str, aday_kokler: Sequence[Sequence[str]]) -> bool:
    import _kimlik_ad

    if not metin or not aday_kokler:
        return False
    satir_toks = set(_kimlik_ad.katla(metin))
    if not satir_toks:
        return False
    for kok in aday_kokler:
        if len(kok) >= 2 and all(t in satir_toks for t in kok):
            return True
        if len(kok) == 1 and len(kok[0]) >= 4 and kok[0] in satir_toks:
            return True
    return False


def _kisa_temiz_kimlik_etiketi(metin: str) -> str:
    """Kisa, tekil kimlik etiketi (<=4 kelime, virgulsuz, uydurma yas/sizinti icermeyen) dondurur."""
    s = str(metin or "").strip()
    if not s or "," in s or len(s.split()) > 4:
        return ""
    norm = _tr_normalle(s)
    if re.search(r"\b(?:orta\s+yasl|ince\s+yapil|yirtik|pacavra|yalin\s*ayak|ciplak\s+ayak)\b", norm):
        return ""
    if any(k_re.search(norm) or h_re.search(norm) for _, _, k_re, h_re in _KARAKTER_SIZINTI_KURALLARI):
        return ""
    return s


def _oneri_kimlige_uyar_mi(oge: Mapping[str, Any], cid_s: str, id_kokler: Sequence[Sequence[str]]) -> bool:
    import _kimlik_ad

    tur_s = _tr_normalle(str(oge.get("tur") or "").strip())
    if tur_s and tur_s not in ("karakter", "karakterler", "characters", "character"):
        return False
    cid_norm = _tr_normalle(cid_s).replace("_", " ").strip()
    id_en = _tr_normalle(str(oge.get("id_en") or "").strip()).replace("_", " ").strip()
    if id_en and cid_norm and (id_en == cid_norm or id_en.replace(" ", "_") == cid_s.lower()):
        return True
    ad = str(oge.get("ad") or "").strip()
    if not ad:
        return False
    ad_norm = _tr_normalle(ad).replace("_", " ").strip()
    if cid_norm and ad_norm == cid_norm:
        return True
    ad_kok = _kimlik_ad.katla(ad)
    if ad_kok and any(list(kok) == list(ad_kok) for kok in id_kokler):
        return True
    return False


def karakter_kaynagi_topla(
    cid: str,
    kayit: Any = None,
    *,
    anlatim: str = "",
    senaryo: dict[str, Any] | None = None,
    shots: Sequence[dict[str, Any]] | None = None,
) -> str:
    """SK-8 / SK-9: Karakterin KENDI bagli sahne/plan/anlatim satirlarini, terfi kaydini (`yeni_oneriler`/`neden`/`terfi_neden`),
    kendi id/etiket/rol sozcuklerini ve (varsa) yonetmen onayli kaydini toplar.
    Otomatik/LLM uretimi uzun `tr` alani asla yonetmen kaynak kaniti sayilmaz; baska karakterin ozellikleri sizmaz."""
    cid_s = str(cid or "").strip()
    tr_val = str(kayit.get("tr") or "").strip() if isinstance(kayit, dict) else (str(kayit or "").strip() if kayit else "")
    kayitli_val = str(kayit.get("kayitli") or "").strip() if isinstance(kayit, dict) else ""
    kaynak_tur = str(kayit.get("kaynak") or "").strip().lower() if isinstance(kayit, dict) else ""
    tarif_kaynak_tur = str(kayit.get("tarif_kaynak") or "").strip().lower() if isinstance(kayit, dict) else ""
    ref_var = bool(isinstance(kayit, dict) and str(kayit.get("ref") or "").strip())
    otomatik_tarif = (
        tarif_kaynak_tur in _OTOMATIK_KAYNAK_TURLERI
        or (not tarif_kaynak_tur and (kaynak_tur in _OTOMATIK_KAYNAK_TURLERI or ref_var))
    )
    yonetmen_kaydi = (
        tarif_kaynak_tur == "yonetmen"
        or (kaynak_tur == "yonetmen" and not otomatik_tarif)
    )

    aday_kokler = _karakter_aday_kokleri(cid_s, tr_val, guvenilir_tr=not otomatik_tarif)
    id_kokler = _karakter_aday_kokleri(cid_s, "", guvenilir_tr=False)
    parcalar: list[str] = []

    if kayitli_val:
        parcalar.append(kayitli_val)
    if yonetmen_kaydi and tr_val:
        parcalar.append(tr_val)

    # SK-9 P2: Kimligin kendi id / etiket / ad / kisa temiz tr adi ve terfi kaydi (not / neden / terfi_neden)
    etiketler: list[str] = []
    if isinstance(kayit, dict):
        for alan_k in ("etiket", "ad"):
            val_k = str(kayit.get(alan_k) or "").strip()
            if val_k:
                etiketler.append(val_k)
        for neden_k in ("terfi_neden", "neden", "not"):
            neden_v = str(kayit.get(neden_k) or "").strip()
            if neden_v and neden_v.lower() != "gecis 1 serbest_beyan":
                parcalar.append(neden_v)
    kisa_tr = _kisa_temiz_kimlik_etiketi(tr_val)
    if kisa_tr:
        etiketler.append(kisa_tr)

    # SK-9 P2: senaryo.json ust duzey ve sahne duzeyi yeni_oneriler kayitlari
    if isinstance(senaryo, Mapping) and cid_s:
        tum_oneriler: list[Any] = [*(senaryo.get("yeni_oneriler") or [])]
        for sc in senaryo.get("sahneler") or []:
            if isinstance(sc, Mapping):
                tum_oneriler.extend(sc.get("yeni_oneriler") or [])
        for oge in tum_oneriler:
            if isinstance(oge, Mapping) and _oneri_kimlige_uyar_mi(oge, cid_s, id_kokler):
                ad_o = str(oge.get("ad") or "").strip()
                neden_o = str(oge.get("neden") or "").strip()
                if ad_o:
                    etiketler.append(ad_o)
                if ad_o and neden_o:
                    parcalar.append(f"{ad_o}: {neden_o}")
                elif neden_o:
                    parcalar.append(neden_o)

    rol_parcalar = [cid_s.replace("_", " ")] if cid_s else []
    rol_parcalar.extend(etiketler)
    rol_ek = _kimlik_rol_metni(*rol_parcalar)
    if rol_ek:
        rol_parcalar.append(rol_ek)
    if rol_parcalar:
        parcalar.append(" ".join(dict.fromkeys(p for p in rol_parcalar if p)))

    bagli_plan_idleri: set[str] = set()
    for sh in shots or ():
        if not isinstance(sh, dict):
            continue
        sid = str(sh.get("id") or "").strip()
        sh_kars = {
            str(x).strip()
            for alan in ("characters", "start_characters", "end_characters")
            for x in (sh.get(alan) or [])
            if x
        }
        if cid_s and cid_s in sh_kars:
            if sid:
                bagli_plan_idleri.add(sid)
            sh_metin = " ".join(
                str(sh.get(k) or "").strip()
                for k in ("purpose", "notes_tr", "kaynak_satir", "baslik", "action", "subject_action")
                if sh.get(k)
            )
            if sh_metin:
                parcalar.append(sh_metin)

    for satir in str(anlatim or "").splitlines():
        s = satir.strip()
        if s and _satir_kok_eslesir(s, aday_kokler):
            parcalar.append(s)

    for sc in (senaryo or {}).get("sahneler") or []:
        if not isinstance(sc, dict):
            continue
        sc_metin = " ".join(
            str(sc.get(k) or "").strip()
            for k in ("baslik", "ozet", "olay", "aksiyon", "gorsel_not", "kaynak_satir")
            if sc.get(k)
        )
        sc_kars = {str(x).strip() for x in (sc.get("karakterler") or sc.get("characters") or []) if x}
        sc_planlar = {str(p).strip() for p in (sc.get("planlar") or []) if p}
        bagli_mi = bool(cid_s and (cid_s in sc_kars or (sc_planlar & bagli_plan_idleri)))
        if not bagli_mi:
            if not sc_kars:
                bagli_mi = _satir_kok_eslesir(sc_metin, aday_kokler)
            elif id_kokler:
                bagli_mi = _satir_kok_eslesir(sc_metin, id_kokler)
        if bagli_mi and sc_metin:
            parcalar.append(sc_metin)

    # Hicbir sahne/plan/anlatim kaniti bulunamadiysa ve tarif otomatik/ref-kilitli degilse eski test/minimal kart uyumu icin tr kullan
    if not parcalar and tr_val and not otomatik_tarif:
        parcalar.append(tr_val)

    return "\n".join(dict.fromkeys(parcalar))


def diger_karakter_kaynaklari(
    cid: str,
    cont: Mapping[str, Any] | None = None,
    *,
    anlatim: str = "",
    senaryo: dict[str, Any] | None = None,
    shots: Sequence[dict[str, Any]] | None = None,
) -> dict[str, str]:
    """SK-8 P1-a: Hedef karakter disindaki kardes karakterlerin kendi sahne/plan/anlatim ve kart metinlerini toplar."""
    cid_s = str(cid or "").strip()
    sonuc: dict[str, str] = {}
    chars = (cont or {}).get("characters") if isinstance(cont, Mapping) else None
    if isinstance(chars, Mapping):
        for sid, skayit in chars.items():
            if not isinstance(sid, str) or sid == cid_s:
                continue
            s_kanit = karakter_kaynagi_topla(sid, skayit, anlatim=anlatim, senaryo=senaryo, shots=shots)
            if s_kanit:
                sonuc[sid] = s_kanit

    # Hedef karaktere bagli olmayan anlatim/sahne metinleri de kayitsiz kardes sizintilarini yakalar
    hedef_kayit = chars.get(cid_s) if isinstance(chars, Mapping) else None
    hedef_tr = str(hedef_kayit.get("tr") or "").strip() if isinstance(hedef_kayit, dict) else ""
    hedef_kaynak = str(hedef_kayit.get("kaynak") or "").strip().lower() if isinstance(hedef_kayit, dict) else ""
    hedef_tarif_kaynak = str(hedef_kayit.get("tarif_kaynak") or "").strip().lower() if isinstance(hedef_kayit, dict) else ""
    hedef_ref = bool(isinstance(hedef_kayit, dict) and str(hedef_kayit.get("ref") or "").strip())
    hedef_otomatik = (
        hedef_tarif_kaynak in _OTOMATIK_KAYNAK_TURLERI
        or (not hedef_tarif_kaynak and (hedef_kaynak in _OTOMATIK_KAYNAK_TURLERI or hedef_ref))
    )
    hedef_kokler = _karakter_aday_kokleri(cid_s, hedef_tr, guvenilir_tr=not hedef_otomatik)
    diger_satirlar: list[str] = []
    if hedef_kokler:
        for satir in str(anlatim or "").splitlines():
            s = satir.strip()
            if s and not _satir_kok_eslesir(s, hedef_kokler):
                diger_satirlar.append(s)
    for sc in (senaryo or {}).get("sahneler") or []:
        if not isinstance(sc, dict):
            continue
        sc_kars = {str(x).strip() for x in (sc.get("karakterler") or sc.get("characters") or []) if x}
        if sc_kars and cid_s not in sc_kars:
            sc_m = " ".join(
                str(sc.get(k) or "").strip()
                for k in ("baslik", "ozet", "olay", "aksiyon", "gorsel_not")
                if sc.get(k)
            )
            if sc_m:
                diger_satirlar.append(sc_m)
    if diger_satirlar:
        sonuc["_diger_sahneler"] = "\n".join(dict.fromkeys(diger_satirlar))
    return sonuc


def _karakter_kaynak_satirlari(
    cid: str,
    tr_val: str,
    anlatim: str,
    senaryo: dict[str, Any],
    *,
    kayit: Any = None,
    shots: Sequence[dict[str, Any]] | None = None,
) -> str:
    """Geriye uyumlu sarmalayici: tek kaynak `karakter_kaynagi_topla` uzerinden calisir."""
    etkin_kayit = kayit if kayit is not None else ({"tr": tr_val} if tr_val else None)
    return karakter_kaynagi_topla(cid, etkin_kayit, anlatim=anlatim, senaryo=senaryo, shots=shots)


def karakter_uyarilari(
    cid: str,
    kayit: Any,
    *,
    donem: str = "",
    anlatim: str = "",
    senaryo: dict[str, Any] | None = None,
    shots: Sequence[dict[str, Any]] | None = None,
    cont: Mapping[str, Any] | None = None,
    yasakli_terimler: Sequence[str] = (),
) -> list[dict[str, str]]:
    """Tek bir karakter kaydi icin salt-okunur uyarilari (`donem_uyarilari` ve `kimlik_tarif_duzelt` ortak tek kaynagi)."""
    import _ortak

    desc_en = _ortak.sureklilik_tarifi(kayit).strip()
    alanlar = kayit.get("alanlar") if isinstance(kayit, dict) and isinstance(kayit.get("alanlar"), dict) else None
    alanlar_tr = kayit.get("alanlar_tr") if isinstance(kayit, dict) and isinstance(kayit.get("alanlar_tr"), dict) else None
    tr_val = str(kayit.get("tr") or "").strip() if isinstance(kayit, dict) else ""
    if not desc_en and not alanlar and not tr_val and not alanlar_tr:
        return []
    tur = (str(kayit.get("tur") or "").strip() if isinstance(kayit, dict) else "") or _karakter.karakter_turu(kayit)
    kaynak_kar = karakter_kaynagi_topla(cid, kayit, anlatim=anlatim, senaryo=senaryo, shots=shots)
    chars = (cont or {}).get("characters") if isinstance(cont, Mapping) else None
    kardes_kartlar = {k: v for k, v in chars.items() if k != cid} if isinstance(chars, Mapping) else {}
    kardes_kaynaklar = diger_karakter_kaynaklari(cid, cont, anlatim=anlatim, senaryo=senaryo, shots=shots)
    sonuc = denetle(
        {"desc_en": desc_en, "alanlar": alanlar or {}, "alanlar_tr": alanlar_tr or {}, "tur": tur, "tr": tr_val},
        tur=tur,
        alanlar=alanlar,
        alanlar_tr=alanlar_tr,
        donem=donem,
        yasakli_terimler=yasakli_terimler,
        kardes_kartlar=kardes_kartlar,
        kardes_kaynaklar=kardes_kaynaklar,
        kaynak_tarif=kaynak_kar,
        item_id=cid,
        etiket_tr=tr_val,
        desc_tr=tr_val,
    )
    out: list[dict[str, str]] = []
    gorulen: set[tuple[str, str]] = set()
    sorun_list = sonuc.get("sorunlar") or []
    ham_uydurma_var = alanlar is None and any(str(s.get("kural") or "").strip() == "uydurma_nitelik" for s in sorun_list)
    for sorun in sorun_list:
        kural = str(sorun.get("kural") or "").strip()
        if kural not in _DONEM_UYARI_KURALLARI:
            continue
        if kural == "tr_yalinayak_eksik" and ham_uydurma_var:
            continue
        mesaj = str(sorun.get("mesaj_tr") or sorun.get("mesaj_en") or "").replace("\u2014", "-").strip()
        if mesaj and (kural, mesaj) not in gorulen:
            gorulen.add((kural, mesaj))
            out.append({"grup": "characters", "kimlik": str(cid), "kod": kural, "mesaj": mesaj})
    return out


def _look_dna_yasakli_oku(film_dir: Any) -> list[str]:
    from pathlib import Path

    dna = _dosya_json_guvenli(Path(film_dir) / "01_bible" / "look_dna.json", {})
    ham = dna.get("yasakli_terimler") if isinstance(dna, dict) else None
    return [str(x).strip() for x in ham if str(x).strip()] if isinstance(ham, list) else []


def kimlik_aktif_uyarilari(
    film_dir: Any,
    cont: Mapping[str, Any],
    grup: str,
    kimlik: str,
    kayit: Any,
    *,
    brief_md: str = "",
    anlatim: str = "",
    senaryo: dict[str, Any] | None = None,
    shots: Sequence[dict[str, Any]] | None = None,
) -> list[dict[str, str]]:
    """Tek bir kimlik icin `donem_uyarilari_hesapla` ile birebir ayni kural ve kanitla aktif uyarilari hesaplar."""
    import _mekan_denetim
    import _ortak
    import _sureklilik
    import _sureklilik_kalite

    donem = _ortak.donem(cont) or _sureklilik.donem_cikar(brief_md, anlatim)
    film_metni = "\n".join(p for p in (brief_md, anlatim) if p.strip())

    if grup == "characters":
        return karakter_uyarilari(
            kimlik,
            kayit,
            donem=donem,
            anlatim=anlatim,
            senaryo=senaryo,
            shots=shots,
            cont=cont,
            yasakli_terimler=_look_dna_yasakli_oku(film_dir),
        )
    if grup == "locations":
        _kimlik_l, bagli_l = _mekan_denetim.mekan_kaynagi_topla(
            kimlik, kayit, senaryo=senaryo, shots=list(shots or ()),
        )
        return _mekan_denetim.mekan_uyarilari(
            kimlik, kayit, bagli_metin=bagli_l, film_metni=film_metni, donem=donem,
        )
    if grup == "objects":
        if tarihsel_donem_mi(donem) and not _sureklilik_kalite.acik_modern_cihaz_geciyor_mu(film_metni):
            desc_en = _ortak.sureklilik_tarifi(kayit).strip()
            tr_val = str(kayit.get("tr") or "").strip() if isinstance(kayit, dict) else ""
            if _sureklilik_kalite.modern_nesne_mi(kimlik, desc_en, tr_val) or (desc_en and _MODERN_RE.search(desc_en)):
                return [{
                    "grup": "objects",
                    "kimlik": str(kimlik),
                    "kod": "donem_celiskisi",
                    "mesaj": "Tarihsel dönemle çelişen modern nesne veya malzeme ifadesi tespit edildi.",
                }]
    return []


def yeni_oneriler_birlestir(film_dir: Any) -> list[dict[str, Any]]:
    """SK-6: senaryo.json ust duzey ve sahne duzeyi yeni_oneriler listelerini salt-okunur tekillestirir.
    Sahne duzeyi kayitlar once alinarak sahne_id bilgisi korunur."""
    from pathlib import Path
    import _kimlik_ad

    film = Path(film_dir)
    sen = _dosya_json_guvenli(film / "02_senaryo" / "senaryo.json", {})
    sonuc: list[dict[str, Any]] = []
    gorulen: set[tuple[str, tuple[str, ...]]] = set()

    def _ekle(oge: Any, sahne_id: str = "") -> None:
        if not isinstance(oge, dict):
            return
        ad = str(oge.get("ad") or "").strip()
        if not ad:
            return
        tur = str(oge.get("tur") or "").strip()
        neden = str(oge.get("neden") or "").strip()
        sid = str(sahne_id or oge.get("sahne_id") or "").strip()
        kok = tuple(_kimlik_ad.katla(ad)) or (ad.casefold(),)
        anahtar = (tur.casefold(), kok)
        if anahtar in gorulen:
            return
        gorulen.add(anahtar)
        kayit: dict[str, Any] = {"tur": tur, "ad": ad, "neden": neden}
        if sid:
            kayit["sahne_id"] = sid
        sonuc.append(kayit)

    for sc in sen.get("sahneler") or []:
        if not isinstance(sc, dict):
            continue
        sid = str(sc.get("id") or "").strip()
        for oge in sc.get("yeni_oneriler") or []:
            _ekle(oge, sahne_id=sid)

    for oge in sen.get("yeni_oneriler") or []:
        _ekle(oge, sahne_id="")

    return sonuc


def donem_uyarilari_hesapla(film_dir: Any) -> list[dict[str, str]]:
    """SK-6: continuity.json + brief/anlatim/senaryo uzerinden salt-okunur donem, uydurma nitelik ve yer adi
    uyarilarini [{grup, kimlik, kod, mesaj}] biciminde hesaplar (LLM cagrisi yok, dosya yazmaz)."""
    from pathlib import Path
    import _mekan_denetim
    import _ortak
    import _sureklilik
    import _sureklilik_kalite

    film = Path(film_dir)
    cont = _dosya_json_guvenli(film / "continuity.json", {})
    if not cont:
        return []
    brief_md = _dosya_metin_guvenli(film / "00_brief" / "brief.md")
    anlatim = _dosya_metin_guvenli(film / "00_brief" / "anlatim.md")
    senaryo = _dosya_json_guvenli(film / "02_senaryo" / "senaryo.json", {})
    shotlist = _dosya_json_guvenli(film / "03_previz" / "shotlist.json", {})
    shots = shotlist.get("shots") if isinstance(shotlist.get("shots"), list) else []

    donem = _ortak.donem(cont) or _sureklilik.donem_cikar(brief_md, anlatim)
    film_metni = "\n".join(p for p in (brief_md, anlatim) if p.strip())

    uyarilar: list[dict[str, str]] = []
    gorulen: set[tuple[str, str, str, str]] = set()

    def _ekle(grup: str, kimlik: str, kod: str, mesaj: str) -> None:
        m = str(mesaj or "").replace("—", "-").strip()
        if not m:
            return
        anahtar = (grup, kimlik, kod, m)
        if anahtar not in gorulen:
            gorulen.add(anahtar)
            uyarilar.append({"grup": grup, "kimlik": kimlik, "kod": kod, "mesaj": m})

    # 1) Karakterler: donem kostum celiskisi, uydurma yas/beden/ayirt, karakterler arasi sizinti, somut detay kaybi
    yasakli_terimler = _look_dna_yasakli_oku(film)
    for cid, kayit in (cont.get("characters") or {}).items():
        if not isinstance(cid, str):
            continue
        for u in karakter_uyarilari(
            cid,
            kayit,
            donem=donem,
            anlatim=anlatim,
            senaryo=senaryo,
            shots=shots,
            cont=cont,
            yasakli_terimler=yasakli_terimler,
        ):
            _ekle(str(u["grup"]), str(u["kimlik"]), str(u["kod"]), str(u["mesaj"]))

    # 2) Mekanlar: kimlige/bagli sahneye ozgu yer adi celiskisi + tarihi siluet eksigi (SK-3 / SK-3 P2)
    for lid, kayit in (cont.get("locations") or {}).items():
        if not isinstance(lid, str):
            continue
        _kimlik_l, bagli_l = _mekan_denetim.mekan_kaynagi_topla(
            lid, kayit, senaryo=senaryo, shots=shots,
        )
        for u in _mekan_denetim.mekan_uyarilari(
            lid, kayit, bagli_metin=bagli_l, film_metni=film_metni, donem=donem,
        ):
            _ekle(str(u["grup"]), str(u["kimlik"]), str(u["kod"]), str(u["mesaj"]))

    # 3) Nesneler: tarihsel donemde modern nesne/malzeme sizintisi
    if tarihsel_donem_mi(donem) and not _sureklilik_kalite.acik_modern_cihaz_geciyor_mu(film_metni):
        for oid, kayit in (cont.get("objects") or {}).items():
            if not isinstance(oid, str):
                continue
            desc_en = _ortak.sureklilik_tarifi(kayit).strip()
            tr_val = str(kayit.get("tr") or "").strip() if isinstance(kayit, dict) else ""
            if _sureklilik_kalite.modern_nesne_mi(oid, desc_en, tr_val) or (desc_en and _MODERN_RE.search(desc_en)):
                _ekle(
                    "objects",
                    oid,
                    "donem_celiskisi",
                    "Tarihsel dönemle çelişen modern nesne veya malzeme ifadesi tespit edildi.",
                )

    return uyarilar
