"""Brief'teki 'Kurgu / yonetmen tarzi' alani: okuma, 'otomatik' oneri ve take puani icin hareket yonu.

Alan bos ya da yalniz ipucu "(...)" ise stil yok (eski davranis). 'otomatik' ton ve sureden stil onerir.
Stil adlari dinamik.STIL ile ayni kalir (test_stil.py denetler); burada agir bagimlilik cekilmez.
"""
import re
import unicodedata
from pathlib import Path

# dinamik.STIL'deki kesme uzunlugu carpani (ayni degerler; test denetler)
KESME_CARPANI = {
    "fragman-evi": 1.0, "murch": 1.3, "schoonmaker": 0.9, "kahn": 1.4, "menke": 1.2, "lee-smith": 0.9, "sixel": 0.6,
    "walker": 2.0, "machliss": 1.0, "allen": 0.8, "eisenstein": 0.8, "godard": 0.7, "tarkovsky": 2.5, "kurosawa": 0.85,
}
STIL_ADLARI = tuple(KESME_CARPANI)
OTOMATIK = "otomatik"
STIL_SATIR = re.compile(r"(?i)^\s*-\s*\**\s*kurgu\b[^:]*:\**\s*(.*)$")
SATIR = re.compile(r"^\s*-\s*\**\s*([^:*]+?)\s*:\**\s*(.*)$")

# ton anahtar kelimesi -> stil (ilk eslesen kazanir; sade, kucuk harf, Turkce harfsiz)
TON_STIL = (
    (("aksiyon", "enerji", "hizli", "dinamik", "heyecan", "coskulu"), "sixel"),
    (("gerilim", "korku", "tekinsiz", "gizem", "karanlik"), "lee-smith"),
    (("sakin", "huzur", "siir", "meditatif", "yavas"), "walker"),
    (("duygusal", "dram", "insan", "huzun", "umut"), "murch"),
    (("kurumsal", "teknik", "guven", "belgesel", "ciddi", "egitim"), "kahn"),
)


def _sade(metin):
    t = unicodedata.normalize("NFKD", str(metin or "").lower().replace("ı", "i"))
    return "".join(c for c in t if not unicodedata.combining(c))


def _deger(satirlar, anahtar):
    for satir in satirlar:
        m = SATIR.match(satir)
        if m and anahtar in _sade(m.group(1).split("(")[0]):
            v = m.group(2).strip().strip("*").strip()
            return "" if (not v or (v.startswith("(") and v.endswith(")"))) else v
    return ""


def _sure_sn(metin):
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(dk|dakika|min|sn|saniye|sec|s)\b", _sade(metin))
    if not m:
        return None
    n = float(m.group(1).replace(",", "."))
    return n * 60 if m.group(2) in ("dk", "dakika", "min") else n


def stil_oner(ton, sure_metni):
    """Ton kelimesi eslesirse o stil; yoksa kisa sureye (<= 60 sn) fragman-evi, uzuna kahn."""
    sade = _sade(ton)
    for kelimeler, stil in TON_STIL:
        if any(k in sade for k in kelimeler):
            return stil
    sure = _sure_sn(sure_metni)
    return "fragman-evi" if sure is not None and sure <= 60 else "kahn"


def brief_stil(film):
    """Brief'te secili kurgu stili: ad, 'otomatik' ise onerilen ad; alan bos/gecersizse None."""
    p = Path(film) / "00_brief" / "brief.md"
    if not p.exists():
        return None
    satirlar = p.read_text(encoding="utf-8").splitlines()
    ham = ""
    for satir in satirlar:
        m = STIL_SATIR.match(satir)
        if m:
            v = m.group(1).strip().strip("*").strip()
            ham = "" if (not v or (v.startswith("(") and v.endswith(")"))) else v
            break
    deger = _sade(ham).strip()
    if deger == OTOMATIK:
        return stil_oner(_deger(satirlar, "ton"), _deger(satirlar, "sure"))
    return deger if deger in STIL_ADLARI else None


def hareket_yonu(stil):
    """+1 hizli kesen stil (hareketli take), -1 uzun/sakin stil (kararli take), 0 notr ya da stil yok."""
    carpan = KESME_CARPANI.get(stil)
    if carpan is None:
        return 0
    return 1 if carpan <= 0.9 else -1 if carpan >= 1.3 else 0
