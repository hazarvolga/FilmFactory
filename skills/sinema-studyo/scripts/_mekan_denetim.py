"""Mekan kimlik dogrulugu denetimi ve duzeltmesi (DZ-4).

BG'deki `_yorumcu.ozel_ad_duzelt` mantigini yeniden kullanir ve ustune ozel yer adlari ile
mekanin fiziksel niteligini (ornegin 'Haliç' iken 'Sea of Marmara', 'rıhtım' iken 'Dry-docked'
uydurmasi) koruyan deterministik kurallari uygular.
"""
from __future__ import annotations

import re
from typing import Any

import _yorumcu

_TR_ASCII = _yorumcu._TR_ASCII

_GUNDUZ_TERIM_RE = re.compile(
    r"\b(?:"
    r"daytime|daylight|sunny|sunlit|morning|midday|noon|afternoon|bright\s+sun(?:light)?|sunlight|"
    r"g[uü]nd[uü]z\w*|sabah\w*|[oö][gğ]le\w*|g[uü]ne[sş]li\w*"
    r")\b",
    re.IGNORECASE,
)
_GUNDUZ_ON_OLUMSUZ_RE = re.compile(
    r"(?:^|[\s(/\-])(?:no|not|never|without|non|neither|nor|avoid(?:ing)?)(?:\s+|-)"
    r"(?:(?:a|an|the|any|in|under|of|very|bright|harsh|clear|direct|warm|vivid|strong|blue|open|full|broad|pure|golden|"
    r"daytime|daylight|sunny|sunlit|morning|midday|noon|afternoon|sunlight|or|and|nor)\s+){0,3}$",
    re.IGNORECASE,
)
_GUNDUZ_SON_OLUMSUZ_RE = re.compile(
    r"^\s*(?:(?:ve|veya|ya\s+da|bir|g[uü]n\w*|[iıİI][sş][iıİI][gğk]\w*|hava\w*|vakt\w*|saat\w*|g[oö]ky[uü]z\w*|"
    r"g[uü]ne[sş]\w*|renk\w*|reng\w*|ton\w*|parlak\w*|a[cç][iıİI]k\w*|g[uü]nd[uü]z\w*|sabah\w*|[oö][gğ]le\w*)\s+){0,3}"
    r"(?:de[gğ][iıİI]l\w*|yok\w*|olmadan|olmayan|olmas[iıİI]n|yasak\w*|hari[cç])\b",
    re.IGNORECASE,
)


def olumlu_gunduz_var_mi(metin: str) -> bool:
    """Olumsuzlanmamis ('not sunny', 'no bright daylight', 'gunduz degil/yok/olmadan' disi) gunduz gecisi var mi?"""
    s = str(metin or "")
    if not s:
        return False
    for m in _GUNDUZ_TERIM_RE.finditer(s):
        once = s[max(0, m.start() - 48):m.start()]
        sonra = s[m.end():m.end() + 48]
        once_parca = re.split(r"[,.;:!?\n]", once)[-1]
        sonra_parca = re.split(r"[,.;:!?\n]", sonra)[0]
        if _GUNDUZ_ON_OLUMSUZ_RE.search(once_parca):
            continue
        if _GUNDUZ_SON_OLUMSUZ_RE.search(sonra_parca):
            continue
        return True
    return False

# (kaynak tetikleyici regex, kaynakta acikca varsa istisna regex, yanlis cikti regex, duzeltme, aciklama)
_MEKAN_EN_KURALLARI = (
    (
        re.compile(r"\bhali[cç]\b|\bgolden\s+horn\b", re.IGNORECASE),
        re.compile(r"\bmarmara\b", re.IGNORECASE),
        re.compile(r"\b(?:the\s+)?(?:sea\s+of\s+marmara|marmara\s+sea)\b", re.IGNORECASE),
        "the Golden Horn (Halic)",
        "Haliç -> Sea of Marmara uydurmasi duzeltildi",
    ),
    (
        re.compile(r"\bbogaz(?:ici)?\b|\bbosphorus\b", re.IGNORECASE),
        re.compile(r"\bmarmara\b|\baegean\b|\bege\b", re.IGNORECASE),
        re.compile(r"\b(?:the\s+)?(?:sea\s+of\s+marmara|aegean\s+sea)\b", re.IGNORECASE),
        "the Bosphorus",
        "Bogaz -> yanlis deniz adi duzeltildi",
    ),
    (
        re.compile(r"\bakdeniz\b|\bmediterranean\b", re.IGNORECASE),
        re.compile(r"\batlantic\b|\bpacific\b|\bnorth\s+sea\b", re.IGNORECASE),
        re.compile(r"\b(?:the\s+)?(?:atlantic\s+ocean|pacific\s+ocean|north\s+sea)\b", re.IGNORECASE),
        "the Mediterranean Sea",
        "Akdeniz -> yanlis okyanus/deniz adi duzeltildi",
    ),
    (
        re.compile(r"\bkaradeniz\b|\bblack\s+sea\b", re.IGNORECASE),
        re.compile(r"\bmediterranean\b|\bakdeniz\b|\bmarmara\b", re.IGNORECASE),
        re.compile(r"\b(?:the\s+)?(?:mediterranean\s+sea|sea\s+of\s+marmara)\b", re.IGNORECASE),
        "the Black Sea",
        "Karadeniz -> yanlis deniz adi duzeltildi",
    ),
    (
        re.compile(r"\br[iı]ht[iı]m\w*|\biskele\w*|\bliman\w*|\btersane\s+r[iı]ht[iı]m\w*|\bquay\b|\bwharf\b|\bpier\b", re.IGNORECASE),
        re.compile(r"\bkuru\s+havuz\b|\bdry[- ]?dock\w*\b|\bkaraya\s+[cç]ekil\w*\b", re.IGNORECASE),
        re.compile(r"\bdry[- ]?docked\b", re.IGNORECASE),
        "wet waterfront quay",
        "rihtim -> dry-docked uydurmasi duzeltildi",
    ),
    (
        re.compile(r"\br[iı]ht[iı]m\w*|\biskele\w*|\bliman\w*|\btersane\s+r[iı]ht[iı]m\w*|\bquay\b|\bwharf\b|\bpier\b", re.IGNORECASE),
        re.compile(r"\bkuru\s+havuz\b|\bdry[- ]?dock\w*\b|\bkaraya\s+[cç]ekil\w*\b", re.IGNORECASE),
        re.compile(r"\bdry[- ]?dock(?:ing|s)?\b", re.IGNORECASE),
        "waterfront shipyard quay",
        "rihtim -> dry dock uydurmasi duzeltildi",
    ),
    (
        re.compile(r"\bambar\w*|\bkamara\w*|\balt\s+g[uü]verte\w*|\btavlon\w*|\bic\s+mekan\b", re.IGNORECASE),
        re.compile(r"\ba[cç][iı]k\s+hava\b|\bopen\s+sky\b|\bavlu\b|\bcourtyard\b", re.IGNORECASE),
        re.compile(r"\b(?:open\s+sunlit\s+courtyard|under\s+(?:an?\s+)?open\s+(?:blue\s+)?sky)\b", re.IGNORECASE),
        "enclosed timber interior",
        "ic mekan -> acik hava uydurmasi duzeltildi",
    ),
    (
        re.compile(
            r"\bgece\w*|\bkaranl[iı]k\w*|\bdolunay\w*|\bzifiri\b|"
            r"\bmidnight\b|\bnight(?:time)?\b|\bnocturnal\b|\bmoonli(?:ght|t)\b|\bchiaroscuro\b|\blow[- ]key\b",
            re.IGNORECASE,
        ),
        olumlu_gunduz_var_mi,
        re.compile(
            r"\b(?:"
            r"bright\s+midday\s+sunlight|sunny\s+afternoon\s+light|"
            r"bright\s+daylight(?:\s+under\s+(?:a\s+)?(?:sunny|clear)\s+blue\s+sky)?|"
            r"(?:sunny|clear|bright)\s+blue\s+sky|sunny\s+daytime|bright\s+sunlight"
            r")\b",
            re.IGNORECASE,
        ),
        "dim nocturnal misty light",
        "gece -> gunduz isigi uydurmasi duzeltildi",
    ),
)

_MEKAN_TR_KURALLARI = (
    (
        re.compile(r"\bhali[cç]\b|\bgolden\s+horn\b", re.IGNORECASE),
        re.compile(r"\bmarmara\b", re.IGNORECASE),
        re.compile(r"\bmarmara\s+denizi\b", re.IGNORECASE),
        "Haliç",
        "Haliç -> Marmara Denizi uydurmasi duzeltildi",
    ),
    (
        re.compile(r"\br[iı]ht[iı]m\w*|\biskele\w*|\bquay\b|\bwharf\b|\bpier\b", re.IGNORECASE),
        re.compile(r"\bkuru\s+havuz\b|\bdry[- ]?dock\w*\b", re.IGNORECASE),
        re.compile(r"\bkuru\s+havuz(?:da|lu|a)?\b", re.IGNORECASE),
        "rıhtım",
        "rihtim -> kuru havuz uydurmasi duzeltildi",
    ),
)


def _kaynak_norm(kaynak_metin: str, baglam: dict[str, Any] | None = None) -> str:
    parcalar = [str(kaynak_metin or "")]
    if isinstance(baglam, dict):
        for _, oid, tarif, tr_val in _yorumcu._baglam_kayitlari(baglam):
            parcalar.extend([oid, oid.replace("_", " "), tarif, tr_val])
    return " ".join(p for p in parcalar if p).translate(_TR_ASCII)


def _buyuk_harf_uyumu(eslesen: str, hedef: str) -> str:
    if eslesen[:1].isupper() and hedef[:1].islower():
        return hedef[:1].upper() + hedef[1:]
    return hedef


def mekan_duzelt(
    metin: str,
    *,
    kaynak_metin: str = "",
    baglam: dict[str, Any] | None = None,
    dil: str = "en",
) -> tuple[str, list[str]]:
    """Mekan tarifindeki ozel yer adi ve mekan niteligi uydurmalarini duzeltir.
    Donus: (duzeltilmis_metin, notlar)."""
    s = str(metin or "")
    if not s.strip():
        return s, []
    notlar: list[str] = []
    if dil == "en":
        s, ozel_notlar = _yorumcu.ozel_ad_duzelt(s, soz=kaynak_metin, baglam=baglam)
        notlar.extend(ozel_notlar)
        kurallar = _MEKAN_EN_KURALLARI
    else:
        kurallar = _MEKAN_TR_KURALLARI

    kaynak_ascii = _kaynak_norm(kaynak_metin, baglam=baglam)
    if not kaynak_ascii.strip():
        return s, notlar

    for tetik_re, istisna_re, yanlis_re, hedef, aciklama in kurallar:
        if not tetik_re.search(kaynak_ascii):
            continue
        if callable(istisna_re):
            if istisna_re(kaynak_ascii):
                continue
        elif istisna_re.search(kaynak_ascii):
            continue
        if not yanlis_re.search(s):
            continue
        yeni = yanlis_re.sub(lambda m, _h=hedef: _buyuk_harf_uyumu(m.group(0), _h), s)
        if yeni != s:
            s = yeni
            notlar.append(aciklama)
    return s, notlar


def mekan_denetle(
    metin: str,
    *,
    kaynak_metin: str = "",
    baglam: dict[str, Any] | None = None,
    dil: str = "en",
) -> dict[str, Any]:
    """Mekan tarifini denetler ve deterministik duzeltilmis halini dondurur."""
    duz, notlar = mekan_duzelt(metin, kaynak_metin=kaynak_metin, baglam=baglam, dil=dil)
    return {
        "gecti": len(notlar) == 0,
        "duzeltilmis": duz,
        "notlar": notlar,
    }


def ham_mekan_duzelt(
    ham: dict[str, Any],
    *,
    kaynak_metin: str = "",
    baglam: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], list[str]]:
    """_kart_oner locations aday sozlugunun tum alanlarinda mekan kimlik dogrulugu uygular."""
    if not isinstance(ham, dict):
        return ham, []
    yeni = dict(ham)
    notlar: list[str] = []
    for k, v in ham.items():
        if not isinstance(v, str) or not v.strip():
            continue
        dil = "tr" if (k == "title_tr" or k.endswith("_tr")) else "en"
        duz, alan_not = mekan_duzelt(v, kaynak_metin=kaynak_metin, baglam=baglam, dil=dil)
        if alan_not:
            yeni[k] = duz
            notlar.extend(alan_not)
    return yeni, notlar
