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
        "Haliç yerine Marmara Denizi yazılmış; Haliç (Golden Horn) olarak düzeltildi",
    ),
    (
        re.compile(r"\bhali[cç]\b|\bgolden\s+horn\b", re.IGNORECASE),
        re.compile(r"\bbogaz(?:ici)?\b|\bbosphorus\b", re.IGNORECASE),
        re.compile(r"\b(?:the\s+)?bosphorus(?:\s+strait)?\b", re.IGNORECASE),
        "the Golden Horn (Halic)",
        "Kaynak metinde Haliç geçerken tarifte Bosphorus yazılmış; Golden Horn olarak düzeltildi",
    ),
    (
        re.compile(r"\bkasimpasa\b", re.IGNORECASE),
        re.compile(r"\b(?:karakoy|besiktas|uskudar|eminonu|kadikoy|venice|venetian|genoa|genoese)\b", re.IGNORECASE),
        re.compile(r"\b(?:karakoy|besiktas|uskudar|eminonu|kadikoy|venice|venetian|genoa|genoese)\b", re.IGNORECASE),
        "Kasimpasa",
        "Kaynak metinde Kasımpaşa geçerken çelişen yer adı yazılmış; Kasımpaşa olarak düzeltildi",
    ),
    (
        re.compile(r"\bgalata\b", re.IGNORECASE),
        re.compile(r"\b(?:venice|florence|naples)\b", re.IGNORECASE),
        re.compile(r"\b(?:venice|florence|naples)\b", re.IGNORECASE),
        "Galata",
        "Kaynak metinde Galata geçerken çelişen şehir adı yazılmış; Galata olarak düzeltildi",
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
        re.compile(r"\bhali[cç]\b|\bgolden\s+horn\b", re.IGNORECASE),
        re.compile(r"\bbogaz(?:ici)?\b|\bbosphorus\b", re.IGNORECASE),
        re.compile(r"\b(?:[İiIı]stanbul\s+)?bo[gğ]az(?:i[cç]i)?\b", re.IGNORECASE),
        "Haliç",
        "Kaynak metinde Haliç geçerken Boğaz yazılmış; Haliç olarak düzeltildi",
    ),
    (
        re.compile(r"\bkasimpasa\b", re.IGNORECASE),
        re.compile(r"\b(?:karakoy|besiktas|uskudar|eminonu|kadikoy)\b", re.IGNORECASE),
        re.compile(r"\b(?:karak[oö]y|be[sş]ikta[sş]|[uü]sk[uü]dar|emin[oö]n[uü]|kad[iı]k[oö]y)\b", re.IGNORECASE),
        "Kasımpaşa",
        "Kaynak metinde Kasımpaşa geçerken çelişen semt adı yazılmış; Kasımpaşa olarak düzeltildi",
    ),
    (
        re.compile(r"\bgalata\b", re.IGNORECASE),
        re.compile(r"\b(?:venedik|floransa|napoli|venice|florence|naples)\b", re.IGNORECASE),
        re.compile(r"\b(?:venedik|floransa|napoli)\b", re.IGNORECASE),
        "Galata",
        "Kaynak metinde Galata geçerken çelişen şehir adı yazılmış; Galata olarak düzeltildi",
    ),
    (
        re.compile(r"\br[iı]ht[iı]m\w*|\biskele\w*|\bquay\b|\bwharf\b|\bpier\b", re.IGNORECASE),
        re.compile(r"\bkuru\s+havuz\b|\bdry[- ]?dock\w*\b", re.IGNORECASE),
        re.compile(r"\bkuru\s+havuz(?:da|lu|a)?\b", re.IGNORECASE),
        "rıhtım",
        "rihtim -> kuru havuz uydurmasi duzeltildi",
    ),
)

_YER_ADI_KURAL_SAYISI = 7  # _MEKAN_EN_KURALLARI icindeki ilk 7 kural cografi yer adi celiskisidir
_YER_ADI_TR_KURAL_SAYISI = 4  # _MEKAN_TR_KURALLARI icindeki ilk 4 kural cografi yer adi celiskisidir
_OSMANLI_TARIH_RE = re.compile(
    r"\b(?:ottoman|osmanli|1670|1[5-8]\d\d|1[5-8]th[- ]century|1[5-8]\.\s*(?:yy|yuzyil))\b",
    re.IGNORECASE,
)
_SILUET_KAYNAK_RE = re.compile(
    r"\b(?:galata\s+(?:tower|kulesi)|osmanli\s+siluet\w*|ottoman\s+(?:skyline|silhouette)|halic|golden\s+horn)\b",
    re.IGNORECASE,
)
_SILUET_HEDEF_MEKAN_RE = re.compile(
    r"\b(?:galata|halic|golden\s+horn|ottoman\s+(?:skyline|silhouette)|osmanli\s+siluet)\b",
    re.IGNORECASE,
)
_SILUET_IC_MEKAN_RE = re.compile(
    r"\b(?:interior|cabin|kamara|hold|ambar|lower\s+deck|gun\s+deck|shipyard|tersane|wharf|quay|rihtim|deck|guverte)\b",
    re.IGNORECASE,
)
_SILUET_VAR_EN_RE = re.compile(r"\b(?:domes?|minarets?|mosque\s+silhouettes?)\b", re.IGNORECASE)
_SILUET_VAR_TR_RE = re.compile(r"\b(?:kubbe\w*|minare\w*)\b", re.IGNORECASE)
_HALIC_RE = re.compile(r"\bhali[cç]\b|\bgolden\s+horn\b", re.IGNORECASE)
_CELISEN_SU_RE = re.compile(r"\b(?:bogaz(?:ici)?|bosphorus|marmara|aegean|ege|karadeniz|black\s+sea)\b", re.IGNORECASE)
_COGRAFI_YER_RE = re.compile(
    r"\b(?:hali[cç]|golden\s+horn|bogaz(?:ici)?|bosphorus|marmara|kasimpasa|karakoy|besiktas|"
    r"uskudar|eminonu|kadikoy|akdeniz|mediterranean|karadeniz|black\s+sea|aegean|ege)\b",
    re.IGNORECASE,
)


def mekan_kaynagi_topla(
    loc_id: str,
    kayit: Any = None,
    *,
    senaryo: dict[str, Any] | None = None,
    shots: list[dict[str, Any]] | None = None,
    plan_baglari: list[dict[str, Any]] | None = None,
) -> tuple[str, str]:
    """Bir mekan kimligi icin (kimlik_metni, bagli_sahne_ve_plan_metni) dondurur (film geneli metin HARIC)."""
    lid = str(loc_id or "").strip()
    kimlik_parca: list[str] = []
    if isinstance(kayit, dict):
        for k in ("tr", "ad", "baslik"):
            v = str(kayit.get(k) or "").strip()
            if v:
                kimlik_parca.append(v)
    elif isinstance(kayit, str) and kayit.strip():
        kimlik_parca.append(kayit.strip())

    bagli_plan_idleri: set[str] = set()
    bagli_parca: list[str] = []
    for b in plan_baglari or []:
        if isinstance(b, dict) and str(b.get("location") or "").strip() == lid and b.get("shot"):
            bagli_plan_idleri.add(str(b["shot"]).strip())

    shot_by_id: dict[str, dict[str, Any]] = {}
    for sh in shots or []:
        if not isinstance(sh, dict):
            continue
        sid = str(sh.get("id") or "").strip()
        if sid:
            shot_by_id[sid] = sh
        if lid and str(sh.get("location") or "").strip() == lid:
            if sid:
                bagli_plan_idleri.add(sid)

    for pid in sorted(bagli_plan_idleri):
        sh = shot_by_id.get(pid)
        if not isinstance(sh, dict):
            continue
        for k in ("purpose", "notes_tr", "kaynak_satir", "baslik", "action", "subject_action", "environment", "setting"):
            v = str(sh.get(k) or "").strip()
            if v:
                bagli_parca.append(v)

    sahneler = (senaryo or {}).get("sahneler") if isinstance(senaryo, dict) else []
    for sc in sahneler or []:
        if not isinstance(sc, dict):
            continue
        sc_locs = {
            str(x).strip()
            for x in [sc.get("mekan_id"), sc.get("location"), *(sc.get("locations") or [])]
            if x
        }
        sc_planlar = {str(p).strip() for p in (sc.get("planlar") or []) if p}
        bagli_mi = bool(lid and (lid in sc_locs or (sc_planlar & bagli_plan_idleri)))
        if not bagli_mi:
            continue
        for k in ("baslik", "slugline", "mekan", "mekan_tr", "ozet", "olay", "aksiyon", "gorsel_not", "goruntu", "anlatim"):
            v = str(sc.get(k) or "").strip()
            if v:
                bagli_parca.append(v)

    return " ".join(kimlik_parca), " ".join(bagli_parca)


def _tarihi_siluet_gerekli_mi(metin: str, kaynak_ascii: str, donem: str = "", loc_id: str = "") -> bool:
    birlesik_kaynak = f"{str(donem or '').translate(_TR_ASCII)} {kaynak_ascii}".strip()
    if not (_OSMANLI_TARIH_RE.search(birlesik_kaynak) and _SILUET_KAYNAK_RE.search(birlesik_kaynak)):
        return False
    hedef_ascii = f"{str(loc_id or '').replace('_', ' ')} {metin}".translate(_TR_ASCII)
    if _SILUET_IC_MEKAN_RE.search(hedef_ascii):
        return False
    return bool(_SILUET_HEDEF_MEKAN_RE.search(hedef_ascii))


def _siluet_ekle(metin: str, *, kaynak_ascii: str, dil: str = "en", halic_izni: bool = True) -> tuple[str, str]:
    s = str(metin or "").strip()
    if not s:
        return s, ""
    if dil == "en":
        if _SILUET_VAR_EN_RE.search(s):
            return s, ""
        ek = "historic Ottoman skyline with domes and minarets"
        s_ascii = s.translate(_TR_ASCII)
        if (
            halic_izni
            and _HALIC_RE.search(kaynak_ascii)
            and not _CELISEN_SU_RE.search(s_ascii)
            and "golden horn" not in s.lower()
        ):
            ek += " along the Golden Horn"
        m_son = re.search(r"(,\s*no\s+people\.?)$", s, re.IGNORECASE)
        if m_son:
            govde = s[:m_son.start()].rstrip(" .")
            return f"{govde}, {ek}{m_son.group(1)}", "Tarihi Osmanlı İstanbul silüeti (kubbe ve minareler) eklendi"
        nokta = "." if s.endswith(".") else ""
        return f"{s.rstrip(' .')}, {ek}{nokta}", "Tarihi Osmanlı İstanbul silüeti (kubbe ve minareler) eklendi"
    if _SILUET_VAR_TR_RE.search(s):
        return s, ""
    s_ascii = s.translate(_TR_ASCII)
    ek_tr = "kubbe ve minareli tarihi Osmanlı İstanbul silüeti"
    if (
        halic_izni
        and _HALIC_RE.search(kaynak_ascii)
        and not _CELISEN_SU_RE.search(s_ascii)
        and not _HALIC_RE.search(s)
    ):
        ek_tr = f"Haliç boyunca {ek_tr}"
    m_son_tr = re.search(r"(,\s*insan\s+yok\.?)$", s, re.IGNORECASE)
    if m_son_tr:
        govde = s[:m_son_tr.start()].rstrip(" .")
        return f"{govde}, {ek_tr}{m_son_tr.group(1)}", "Tarihi Osmanlı İstanbul silüeti (kubbe ve minareler) eklendi"
    nokta = "." if s.endswith(".") else ""
    return f"{s.rstrip(' .')}, {ek_tr}{nokta}", "Tarihi Osmanlı İstanbul silüeti (kubbe ve minareler) eklendi"


def _kaynak_norm(kaynak_metin: str, baglam: dict[str, Any] | None = None) -> str:
    parcalar = [str(kaynak_metin or "")]
    if isinstance(baglam, dict):
        for _, oid, tarif, tr_val in _yorumcu._baglam_kayitlari(baglam):
            parcalar.extend([oid, oid.replace("_", " "), tarif, tr_val])
    return " ".join(p for p in parcalar if p).translate(_TR_ASCII)


def _istisna_var_mi(istisna_re: Any, metin_ascii: str) -> bool:
    if not metin_ascii:
        return False
    if callable(istisna_re):
        return bool(istisna_re(metin_ascii))
    return bool(istisna_re.search(metin_ascii))


def _kanit_hazirla(
    *,
    loc_id: str = "",
    kimlik_metni: str = "",
    bagli_metin: str = "",
    film_metni: str = "",
    kaynak_metin: str = "",
    baglam: dict[str, Any] | None = None,
) -> tuple[str, str, bool]:
    """(ozel_ascii, film_ascii, bagli_var) uclusunu dondurur.

    ozel_ascii: mekan kimliginin kendi kaydi (loc_id, tr/ad) + ona bagli sahne/plan metinleri.
    film_ascii: film geneli metin (yalniz bagli degilse ve kimlik kendi yer adini tasimiyorsa bakilir).
    """
    ozel_parcalar = [
        str(loc_id or "").replace("_", " ").strip(),
        str(kimlik_metni or "").strip(),
        str(bagli_metin or "").strip(),
    ]
    ozel_ascii = " ".join(p for p in ozel_parcalar if p).translate(_TR_ASCII)
    bagli_var = bool(str(bagli_metin or "").strip())
    film_ham = str(film_metni or kaynak_metin or "")
    film_ascii = _kaynak_norm(film_ham, baglam=baglam)
    return ozel_ascii, film_ascii, bagli_var


def _buyuk_harf_uyumu(eslesen: str, hedef: str) -> str:
    if eslesen[:1].isupper() and hedef[:1].islower():
        return hedef[:1].upper() + hedef[1:]
    return hedef


def mekan_duzelt(
    metin: str,
    *,
    kaynak_metin: str = "",
    kimlik_metni: str = "",
    bagli_metin: str = "",
    film_metni: str = "",
    baglam: dict[str, Any] | None = None,
    dil: str = "en",
    donem: str = "",
    siluet_koru: bool = True,
    loc_id: str = "",
) -> tuple[str, list[str]]:
    """Mekan tarifindeki ozel yer adi, mekan niteligi uydurmalari ve tarihi siluet eksigini duzeltir.

    SK-3 P2: Cografi yer adi kaniti film geneli metinden degil, kimligin kendi kaydindan (loc_id/tr)
    ve o mekana bagli sahne/plan metninden alinir. Mekan hicbir sahne/plana bagli degilse ve film
    metninde birden fazla celisen yer adi geciyorsa tarif degistirilmeden yalniz uyari uretilir.
    Donus: (duzeltilmis_metin, notlar)."""
    s = str(metin or "")
    if not s.strip():
        return s, []
    notlar: list[str] = []
    soz_ozel = " ".join(p for p in (kimlik_metni, bagli_metin, film_metni or kaynak_metin) if p)
    if dil == "en":
        s, ozel_notlar = _yorumcu.ozel_ad_duzelt(s, soz=soz_ozel, baglam=baglam)
        notlar.extend(ozel_notlar)
        kurallar = _MEKAN_EN_KURALLARI
        cografi_sinir = _YER_ADI_KURAL_SAYISI
    else:
        kurallar = _MEKAN_TR_KURALLARI
        cografi_sinir = _YER_ADI_TR_KURAL_SAYISI

    ozel_ascii, film_ascii, bagli_var = _kanit_hazirla(
        loc_id=loc_id,
        kimlik_metni=kimlik_metni,
        bagli_metin=bagli_metin,
        film_metni=film_metni,
        kaynak_metin=kaynak_metin,
        baglam=baglam,
    )
    tum_ascii = f"{ozel_ascii} {film_ascii}".strip()
    if not tum_ascii:
        return s, notlar

    belirsiz_cografi = False
    for idx, (tetik_re, istisna_re, yanlis_re, hedef, aciklama) in enumerate(kurallar):
        cografi_mi = idx < cografi_sinir
        if cografi_mi:
            ozel_tetik = bool(ozel_ascii and tetik_re.search(ozel_ascii))
            ozel_istisna = _istisna_var_mi(istisna_re, ozel_ascii)
            ozel_yer_var = bool(ozel_ascii and _COGRAFI_YER_RE.search(ozel_ascii))
            if ozel_tetik or ozel_istisna or bagli_var or ozel_yer_var:
                # Kimligin kendi kaydi veya bagli sahnesi belirleyicidir; baska sahnedeki yer adi asla sizmaz
                if not ozel_tetik or ozel_istisna:
                    continue
                if not yanlis_re.search(s):
                    continue
                yeni = yanlis_re.sub(lambda m, _h=hedef: _buyuk_harf_uyumu(m.group(0), _h), s)
                if yeni != s:
                    s = yeni
                    notlar.append(aciklama)
                continue

            # Mekan bagli degil ve kendi kimliginde yer adi yok -> film metnine bak
            film_tetik = bool(film_ascii and tetik_re.search(film_ascii))
            film_istisna = _istisna_var_mi(istisna_re, film_ascii)
            if film_tetik and film_istisna:
                # Belirsiz durum: film metninde birden fazla celisen yer adi var -> tarifi degistirme, uyari uret
                if yanlis_re.search(s) or tetik_re.search(s):
                    belirsiz_cografi = True
                    uyari = (
                        "Film metninde birden fazla çelişen yer adı geçiyor ve mekan sahne veya plana bağlı değil; "
                        "tarif değiştirilmeden bırakıldı."
                    )
                    if uyari not in notlar:
                        notlar.append(uyari)
                continue
            if not film_tetik or film_istisna:
                continue
            if not yanlis_re.search(s):
                continue
            yeni = yanlis_re.sub(lambda m, _h=hedef: _buyuk_harf_uyumu(m.group(0), _h), s)
            if yeni != s:
                s = yeni
                notlar.append(aciklama)
            continue

        # Cografi olmayan fiziksel / isik kurallari (rihtim/dry-docked, ambar/open sky, gece/daylight)
        k_kaynak = ozel_ascii if (bagli_var and ozel_ascii) else tum_ascii
        if not tetik_re.search(k_kaynak):
            continue
        if _istisna_var_mi(istisna_re, k_kaynak):
            continue
        if not yanlis_re.search(s):
            continue
        yeni = yanlis_re.sub(lambda m, _h=hedef: _buyuk_harf_uyumu(m.group(0), _h), s)
        if yeni != s:
            s = yeni
            notlar.append(aciklama)

    if siluet_koru and not belirsiz_cografi:
        ozel_yer_var = bool(ozel_ascii and _COGRAFI_YER_RE.search(ozel_ascii))
        siluet_kaynak = ozel_ascii if (bagli_var or ozel_yer_var) else tum_ascii
        if _tarihi_siluet_gerekli_mi(s, siluet_kaynak, donem=donem, loc_id=loc_id):
            if bagli_var or ozel_yer_var:
                halic_izni = bool(_HALIC_RE.search(ozel_ascii) and not _CELISEN_SU_RE.search(ozel_ascii))
            else:
                halic_izni = bool(_HALIC_RE.search(film_ascii) and not _CELISEN_SU_RE.search(film_ascii))
            s_sil, sil_not = _siluet_ekle(s, kaynak_ascii=siluet_kaynak, dil=dil, halic_izni=halic_izni)
            if sil_not:
                s = s_sil
                notlar.append(sil_not)
    return s, notlar


def mekan_denetle(
    metin: str,
    *,
    kaynak_metin: str = "",
    kimlik_metni: str = "",
    bagli_metin: str = "",
    film_metni: str = "",
    baglam: dict[str, Any] | None = None,
    dil: str = "en",
    donem: str = "",
    loc_id: str = "",
) -> dict[str, Any]:
    """Mekan tarifini denetler ve deterministik duzeltilmis halini dondurur."""
    duz, notlar = mekan_duzelt(
        metin,
        kaynak_metin=kaynak_metin,
        kimlik_metni=kimlik_metni,
        bagli_metin=bagli_metin,
        film_metni=film_metni,
        baglam=baglam,
        dil=dil,
        donem=donem,
        loc_id=loc_id,
    )
    return {
        "gecti": len(notlar) == 0,
        "duzeltilmis": duz,
        "notlar": notlar,
    }


def mekan_uyarilari(
    loc_id: str,
    kayit: Any,
    *,
    kaynak_metin: str = "",
    bagli_metin: str = "",
    film_metni: str = "",
    donem: str = "",
) -> list[dict[str, str]]:
    """Tek bir mekan kaydi icin salt-okunur yer adi celiskisi ve tarihi siluet uyarilari uretir."""
    if isinstance(kayit, dict):
        desc_en = str(kayit.get("description") or kayit.get("lock_tokens") or "").strip()
        tr_metin = str(kayit.get("tr") or "").strip()
    else:
        desc_en = str(kayit or "").strip()
        tr_metin = ""
    if not desc_en and not tr_metin:
        return []
    ozel_ascii, film_ascii, bagli_var = _kanit_hazirla(
        loc_id=loc_id,
        kimlik_metni=tr_metin,
        bagli_metin=bagli_metin,
        film_metni=film_metni,
        kaynak_metin=kaynak_metin,
    )
    tum_ascii = f"{ozel_ascii} {film_ascii}".strip()
    uyarilar: list[dict[str, str]] = []
    gorulen: set[tuple[str, str]] = set()
    belirsiz_cografi = False

    def _ekle(kod: str, mesaj: str) -> None:
        anahtar = (kod, mesaj)
        if anahtar not in gorulen:
            gorulen.add(anahtar)
            uyarilar.append({
                "grup": "locations",
                "kimlik": str(loc_id),
                "kod": kod,
                "mesaj": mesaj,
            })

    def _uyari_metni(aciklama: str) -> str:
        # Salt-okunur uyarida "duzeltildi" yerine beklenen duzeltmeyi acikca soyle
        return re.sub(r"\bolarak\s+d[uü]zeltildi\.?$", "olmalıdır.", str(aciklama or "").strip())

    if tum_ascii and desc_en:
        for idx, (tetik_re, istisna_re, yanlis_re, _hedef, aciklama) in enumerate(_MEKAN_EN_KURALLARI):
            cografi_mi = idx < _YER_ADI_KURAL_SAYISI
            if cografi_mi:
                ozel_tetik = bool(ozel_ascii and tetik_re.search(ozel_ascii))
                ozel_istisna = _istisna_var_mi(istisna_re, ozel_ascii)
                ozel_yer_var = bool(ozel_ascii and _COGRAFI_YER_RE.search(ozel_ascii))
                if ozel_tetik or ozel_istisna or bagli_var or ozel_yer_var:
                    if ozel_tetik and not ozel_istisna and yanlis_re.search(desc_en):
                        _ekle("yer_adi_celiskisi", _uyari_metni(aciklama))
                    continue
                film_tetik = bool(film_ascii and tetik_re.search(film_ascii))
                film_istisna = _istisna_var_mi(istisna_re, film_ascii)
                if film_tetik and film_istisna:
                    if yanlis_re.search(desc_en) or tetik_re.search(desc_en):
                        belirsiz_cografi = True
                        _ekle(
                            "yer_adi_celiskisi",
                            "Film metninde birden fazla çelişen yer adı geçiyor ve mekan hiçbir sahne veya plana bağlı değil; yer adı belirsiz.",
                        )
                    continue
                if film_tetik and not film_istisna and yanlis_re.search(desc_en):
                    _ekle("yer_adi_celiskisi", _uyari_metni(aciklama))
                continue

            k_kaynak = ozel_ascii if (bagli_var and ozel_ascii) else tum_ascii
            if not tetik_re.search(k_kaynak):
                continue
            if _istisna_var_mi(istisna_re, k_kaynak):
                continue
            if yanlis_re.search(desc_en):
                _ekle("mekan_celiskisi", _uyari_metni(aciklama))

        if not belirsiz_cografi:
            ozel_yer_var = bool(ozel_ascii and _COGRAFI_YER_RE.search(ozel_ascii))
            siluet_kaynak = ozel_ascii if (bagli_var or ozel_yer_var) else tum_ascii
            if _tarihi_siluet_gerekli_mi(desc_en, siluet_kaynak, donem=donem, loc_id=loc_id) and not _SILUET_VAR_EN_RE.search(desc_en):
                _ekle(
                    "tarihi_siluet_eksik",
                    "Tarihi Osmanlı İstanbul silüeti (kubbe ve minareler) mekan tarifinde eksik.",
                )
    return uyarilar


def ham_mekan_duzelt(
    ham: dict[str, Any],
    *,
    kaynak_metin: str = "",
    kimlik_metni: str = "",
    bagli_metin: str = "",
    film_metni: str = "",
    baglam: dict[str, Any] | None = None,
    donem: str = "",
    loc_id: str = "",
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
        duz, alan_not = mekan_duzelt(
            v,
            kaynak_metin=kaynak_metin,
            kimlik_metni=kimlik_metni,
            bagli_metin=bagli_metin,
            film_metni=film_metni,
            baglam=baglam,
            dil=dil,
            donem=donem,
            siluet_koru=False,
            loc_id=loc_id,
        )
        if alan_not:
            yeni[k] = duz
            notlar.extend(alan_not)
    ozel_ascii, film_ascii, bagli_var = _kanit_hazirla(
        loc_id=loc_id,
        kimlik_metni=kimlik_metni,
        bagli_metin=bagli_metin,
        film_metni=film_metni,
        kaynak_metin=kaynak_metin,
        baglam=baglam,
    )
    belirsiz = any("çelişen yer adı" in n and "değiştirilmeden" in n for n in notlar)
    if not belirsiz:
        ozel_yer_var = bool(ozel_ascii and _COGRAFI_YER_RE.search(ozel_ascii))
        siluet_kaynak = ozel_ascii if (bagli_var or ozel_yer_var) else f"{ozel_ascii} {film_ascii}".strip()
        tum_en = " ".join(str(v) for k, v in yeni.items() if isinstance(v, str) and k != "title_tr" and not k.endswith("_tr"))
        if _tarihi_siluet_gerekli_mi(tum_en, siluet_kaynak, donem=donem, loc_id=loc_id) and not _SILUET_VAR_EN_RE.search(tum_en):
            if bagli_var or ozel_yer_var:
                halic_izni = bool(_HALIC_RE.search(ozel_ascii) and not _CELISEN_SU_RE.search(ozel_ascii))
            else:
                halic_izni = bool(_HALIC_RE.search(film_ascii) and not _CELISEN_SU_RE.search(film_ascii))
            hedef_alan = "mimari" if isinstance(yeni.get("mimari"), str) and yeni["mimari"].strip() else "ayirt"
            if isinstance(yeni.get(hedef_alan), str) and yeni[hedef_alan].strip():
                yeni[hedef_alan], sil_not = _siluet_ekle(
                    yeni[hedef_alan], kaynak_ascii=siluet_kaynak, dil="en", halic_izni=halic_izni
                )
                if sil_not:
                    notlar.append(sil_not)
                tr_alan = f"{hedef_alan}_tr"
                if isinstance(yeni.get(tr_alan), str) and yeni[tr_alan].strip():
                    yeni[tr_alan], _ = _siluet_ekle(
                        yeni[tr_alan], kaynak_ascii=siluet_kaynak, dil="tr", halic_izni=halic_izni
                    )
    return yeni, notlar
