"""Karakter sayfasi saf kurallari (Faz C): 4 tam boy gorunum + 6 detay paneli, sabit yerlesim, sayfa.json.

Neden ayri paneller: tek istemli pano (2026-11-26 olcumu) bolme cizgisi ve tutarsiz yuz verdi, profil 3/4 ile ayni cikti.
Tutarlilik zincirle saglanir: `on` metinden (t2i), `goz` ve `yuz_profil` yakin kaynak olarak `yuz_on.png`'den, diger
edit panelleri `on.png`'den duzenlenir. Istemler pozitif fiziksel kamera dili kullanir (ogrenilenler 2), detay panelleri
yalniz kendi alanina odaklanir ve arka plani stüdyo grisine sifirlar. 3B yolunda turntable kareleri yalniz poz/siluet/aci
referansidir, sayfaya ham konmaz.

Depolama: 01_bible/referans/karakter/<ad>__sayfa__s<S>[_r<n>]/ (10 panel + sayfa.json), birlesik PNG klasorun yaninda.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
from pathlib import Path
from typing import Callable

import _karakter
import _tarif_denetim

PANELLER = ("on", "uc_ceyrek", "profil", "arka", "yuz_on", "goz", "yuz_profil", "eller", "prop", "ayakkabi")
UST = PANELLER[:4]
ALT = PANELLER[4:]
BIRINCIL = ("on", "uc_ceyrek", "yuz_on")
YAKIN_KAYNAK = frozenset({"goz", "yuz_profil"})
BOYUT = {"tam": (704, 1408), "detay": (832, 1152)}
FON = (128, 128, 128)
TUVAL = (2048, 1488)
KENAR, ARA = 32, 16
UST_YUKSEKLIK = 968
SAYFA_RE = re.compile(r"^[a-z0-9_]{1,40}__sayfa__s\d{1,6}(_r\d{1,3})?$")
AD_RE = re.compile(r"^[a-z0-9_]{1,40}$")
YOLLAR = ("otomatik", "flux", "3b")
TOHUM_BAS, TOHUM_ADIM = 42, 10
PROP_KOSTUM = "close-up of the outer garment fastening and fabric texture at the chest"
SAYFA_SURUM = 1

ORTAK = "neutral mid-grey seamless studio background, even soft studio light"
ZEMIN_T2I = "plain seamless grey floor"
_ARKA_PLAN_GOVDE = (
    "replace the floor and background with the plain seamless mid-grey studio sweep; "
    "no ground texture, no paving, no environment"
)
ARKA_PLAN_SIFIRLA = f"{_ARKA_PLAN_GOVDE}; clothing dry"
_ARKA_PLAN_SIFIRLA_TUR = {
    "insan": ARKA_PLAN_SIFIRLA,
    "hayvan": f"{_ARKA_PLAN_GOVDE}; coat dry",
    "yaratik": f"{_ARKA_PLAN_GOVDE}; surface dry",
}
_YAZISIZ = "no text, no labels, no borders, no dividing lines"
_KELIME = {"insan": "person", "hayvan": "animal", "yaratik": "creature"}
_KILIT = {
    "insan": "same person, same face, hair, clothing and accessories",
    "hayvan": "same animal, same face, fur, markings and proportions",
    "yaratik": "same creature, same face, anatomy, surface details and proportions",
}
_DETAY_KILIT_INSAN = {
    "yuz_on": "same person, same face, hair, skin and exact same collar and shoulder fabric colour and texture",
    "yuz_profil": "same person, same face, hair, skin and exact same collar and shoulder fabric colour and texture",
    "goz": "same person, same eye, brow and skin",
    "eller": "same person, same hands, skin tone and sleeve cuffs",
    "ayakkabi": "same person, same footwear and lower garment",
    "prop": "same person, same outer garment and costume fabric",
}
_DETAY_KILIT_YALINAYAK = "same person, same bare feet, weathered skin and lower garment hem"
_DETAY_KILIT_HAYVAN = {
    "yuz_on": "same animal, same face, fur and markings",
    "yuz_profil": "same animal, same face, fur and markings",
    "goz": "same animal, same eye, iris and surrounding fur",
    "eller": "same animal, same front paws, fur and markings",
    "ayakkabi": "same animal, same feet or paws, claws and fur",
    "prop": "same animal, same coat, fur and surface markings",
}
_DETAY_KILIT_YARATIK = {
    "yuz_on": "same creature, same face, surface details and markings",
    "yuz_profil": "same creature, same face, surface details and markings",
    "goz": "same creature, same eye, brow and surface details",
    "eller": "same creature, same hands or paws and surface details",
    "ayakkabi": "same creature, same feet or paws and surface details",
    "prop": "same creature, same surface details and markings",
}
_DETAY_KILIT = {
    "insan": _DETAY_KILIT_INSAN,
    "hayvan": _DETAY_KILIT_HAYVAN,
    "yaratik": _DETAY_KILIT_YARATIK,
}
_SAC_TUTARLILIK_PANELLER = frozenset({"arka", "profil", "yuz_profil"})
_TAM_BOY = "whole body from head to feet visible in frame"
_ACI = {
    "on": f"front view, standing straight and facing the camera, arms relaxed at the sides, {_TAM_BOY}",
    "uc_ceyrek": f"three-quarter view, body turned about 45 degrees to the left, face still turned toward the camera, {_TAM_BOY}",
    "profil": ("exact side profile, body and face turned 90 degrees to the left, nose pointing at the left frame edge, "
               f"only one eye visible, {_TAM_BOY}"),
    "arka": f"seen from behind, back turned to the camera, face not visible, {_TAM_BOY}",
    "yuz_on": "close-up portrait of the face, head and shoulders, front view, looking into the camera",
    "goz": ("extreme macro close-up of a single eye only, iris, pupil, eyelid and eyelashes fill the frame, "
            "no nose or mouth visible, no hands, no fingers, no side figure, no wide framing"),
    "yuz_profil": ("close-up exact side profile of the head and shoulders, face turned 90 degrees to the left, "
                   "nose pointing at the left frame edge, only one eye visible"),
    "eller": ("close-up of both hands only resting palms down on a plain grey surface or flat neutral tabletop, "
              "natural anatomy, five fingers on each hand, relaxed fingers, isolated hands and wrists only, "
              "no lap, no knees, no floor, no torso, no body visible"),
    "ayakkabi": ("from mid-shin down only, lower shins, ankles and both feet side by side on the grey floor, "
                 "footwear fills the frame, strictly below the knees, no waist, no torso, no chest, no upper body, no head"),
}
_ACI_YALINAYAK = (
    "from mid-shin down only, lower shins, ankles and both bare feet side by side on the plain grey floor, "
    "completely barefoot with no shoes, no boots, no sandals and no socks, strictly below the knees, "
    "no waist, no torso, no chest, no upper body, no head"
)
_YAKA_SUREKLILIK = (
    "keeping the exact same neckline, collar and shoulder fabric colour and texture as {ref_img}, "
    "no different or invented clothing"
)
_YALINAYAK_RE = re.compile(r"\b(?:barefoot|bare(?:\s+[a-z-]+){0,3}\s+feet|unshod)\b", re.IGNORECASE)
_AYAKKABI_GIYILI_RE = re.compile(r"\b(?:boots?|shoes?|sandals?|slippers?|clogs?|moccasins?)\b", re.IGNORECASE)
_YAKA_RENK_KUMA_RE = re.compile(
    r"\b(?:black|charcoal|soot|dark|navy|indigo|blue|olive|green|forest|brown|chestnut|burgundy|crimson|red|maroon|"
    r"grey|gray|white|ivory|cream|beige|ochre|gold|golden|tan|muted|faded|deep|pale|"
    r"coarse|heavy|thick|rough|woven|tattered|frayed|weathered|waxed-cotton|wool|linen|silk|velvet|cotton|cloth|fabric|felt|fur|leather)\b",
    re.IGNORECASE,
)
_PANEL_NEGATIF_INSAN = {
    "goz": "fingers, hands, second figure, side figure, wide face framing, nose, mouth, full head",
    "ayakkabi": "torso, waist, chest, upper body, head, face, shoulders",
    "ayakkabi_yalinayak": "shoes, boots, sandals, slippers, socks, footwear, torso, waist, chest, upper body, head, face, shoulders",
    "eller": "lap, knees, thighs, floor, torso, chest, full body, head, face",
    "yuz_on": "different clothing, invented garment, changed collar colour",
    "yuz_profil": "different clothing, different shirt, different coat, changed collar colour, invented garment",
}
_HAYVAN_ACI = {
    "eller": "close-up of the front paws / hands exactly as described, both side by side",
    "ayakkabi": "close-up of the feet or paws, both side by side, claws and pads visible",
    "prop": "close-up of the natural fur, coat markings and surface texture",
}

_CUMLECIK_BOL = re.compile(r"\s*[,;]\s*")
_KOL_UCU_RE = re.compile(r"\b(?:sleeves?|cuffs?|wrists?|gauntlets?|bracers?|rolled[- ]up|forearms?)\b", re.IGNORECASE)
_ALT_GIYSI_RE = re.compile(
    r"\b(?:trousers?|pants?|breeches|shalwar|salwar|skirt|hem|floor-length|ankle-length|"
    r"leggings?|stockings?|hose|ankles?|shins?|calves|calf)\b",
    re.IGNORECASE,
)
_GIYSI_PARCA_RE = re.compile(
    r"\b(?:cloak|coat|jacket|kaftan|robe|tunic|cape|mantle|vest|waistcoat|doublet|shirt|blouse|dress|gown|"
    r"jerkin|shawl|scarf|sash|belt|buckle|trousers?|pants?|breeches|skirt|boots?|shoes?|sandals?|slippers?|"
    r"footwear|gloves?|satchel|bag|lantern|cane|staff|sword|dagger|pistol|compass|carrying|holding|wearing|"
    r"dressed|clad|garment|aba|fez|turban|hat|cap|hood)\b",
    re.IGNORECASE,
)
_DIS_GIYSI_RE = re.compile(
    r"\b(?:cloak|coat|jacket|kaftan|robe|tunic|cape|mantle|vest|waistcoat|doublet|shirt|blouse|dress|gown|"
    r"jerkin|shawl|scarf|sash|wool|linen|velvet|silk|leather|fabric|cloth|garment|aba)\b",
    re.IGNORECASE,
)
_GOZ_PARCA_RE = re.compile(
    r"\b(?:eyes?|iris(?:es)?|eyelash(?:es)?|lash(?:es)?|eyebrows?|brows?|pupils?|gaze|eyelids?|crow'?s\s+feet|under[- ]?eye)\b",
    re.IGNORECASE,
)
_TEN_PARCA_RE = re.compile(
    r"\b(?:skin|complexion|pores?|freckles?|weathered|pale|olive|tan|tanned|sunburn|wrinkled|scarred|chalk-white|sallow|ruddy)\b",
    re.IGNORECASE,
)
_YUZ_PARCA_RE = re.compile(
    r"\b(?:face|faced|cheek|cheekbones?|jaw|chin|nose|forehead|brow|brows?|lips?|mouth|wrinkle|wrinkled|crease|creases|"
    r"scar|scars|sunken|gaunt|beard|bearded|mustache|moustache|stubble|hair|haired|bun|braid|braided|curls?|bald|"
    r"eyes?|iris(?:es)?|lashes?|skin|complexion|pores?|ears?|muzzle|snout|whiskers|fur|coat|mane)\b",
    re.IGNORECASE,
)
_SAC_PARCA_RE = re.compile(
    r"\b(?:hair|haired|beard|bearded|mustache|moustache|stubble|bun|braid|braided|curls?|bald|fur|coat|mane)\b",
    re.IGNORECASE,
)
_ELLER_PARCA_RE = re.compile(
    r"\b(?:hands?|fingers?|knuckles?|nails?|fingernails?|palms?|wrists?|gloves?|mittens?|rings?|callous(?:ed)?|claws?|paws?|cuffs?|sleeves?)\b",
    re.IGNORECASE,
)
_AYAKKABI_PARCA_RE = re.compile(
    r"\b(?:boots?|shoes?|sandals?|slippers?|clogs?|footwear|barefoot|bare\s+feet|feet|foot|soles?|heels?|toes?|paws?|hooves?|claws?)\b",
    re.IGNORECASE,
)
_YAS_OZNE_RE = re.compile(
    r"\b(?:man|woman|boy|girl|child|elder|youth|aged|old|young|middle-aged|elderly|twenties|thirties|forties|"
    r"fifties|sixties|seventies|\d0s|year-old|cat|kitten|tomcat|dog|puppy|wolf|horse|bird|fox|bear|rat|mouse|"
    r"creature|werewolf|dragon|monster|sailor|captain|carpenter|person)\b",
    re.IGNORECASE,
)


def _tur(tur: str) -> str:
    if tur not in _KELIME:
        raise ValueError(f"bilinmeyen karakter turu: {tur!r}")
    return tur


def kaynak_paneli(panel: str, yol: str = "flux") -> str | None:
    """Panelin duzenleme kaynagi olan panel adi: `on` -> None, `goz`/`yuz_profil` -> 'yuz_on', digerleri -> 'on'."""
    if panel not in PANELLER:
        raise ValueError(f"bilinmeyen panel: {panel!r}")
    if panel == "on":
        return None
    if panel in YAKIN_KAYNAK:
        return "yuz_on"
    return "on"


def _yalinayak_mi(temiz_tarif: str, alanlar: dict | None) -> bool:
    """Karakterin ayakkabi alani ya da temiz tarifi yalinayak/barefoot belirtiyorsa True."""
    ayak = _alan_degeri(alanlar, "ayakkabi")
    if ayak:
        return bool(_YALINAYAK_RE.search(ayak)) and not bool(_AYAKKABI_GIYILI_RE.search(ayak))
    return bool(_YALINAYAK_RE.search(temiz_tarif or "")) and not bool(_AYAKKABI_GIYILI_RE.search(temiz_tarif or ""))


def _yaka_kostum_ozeti(temiz_tarif: str, alanlar: dict | None) -> str:
    """yuz_on / yuz_profil icin giysi isimlerini (kaftan, boots vb.) sizdirmadan yalniz yaka/omuz renk+kumas ipucu."""
    kaynaklar = [
        _alan_degeri(alanlar, "palet"),
        _alan_degeri(alanlar, "kiyafet") or temiz_tarif,
    ]
    bulunan: list[str] = []
    gorulen: set[str] = set()
    for metin in kaynaklar:
        if not metin:
            continue
        for m in _YAKA_RENK_KUMA_RE.finditer(metin):
            tok = m.group(0).lower()
            if tok not in gorulen:
                bulunan.append(tok)
                gorulen.add(tok)
            if len(bulunan) >= 5:
                break
        if len(bulunan) >= 5:
            break
    if not bulunan:
        return ""
    return f"collar and shoulders in {' '.join(bulunan[:5])} fabric"


def panel_negatif(panel: str, tur: str, tarif: str = "", alanlar: dict | None = None) -> str:
    """Edit detay panelleri icin panel-ozel negatif istem (insan disinda bos)."""
    if tur != "insan":
        return ""
    if panel == "ayakkabi" and _yalinayak_mi(tarif, alanlar):
        return _PANEL_NEGATIF_INSAN["ayakkabi_yalinayak"]
    return _PANEL_NEGATIF_INSAN.get(panel, "")


def _aci(panel: str, tur: str, prop: str, ref_img: str = "image 1", yalinayak: bool = False) -> str:
    if panel not in PANELLER:
        raise ValueError(f"bilinmeyen panel: {panel!r}")
    if panel == "prop":
        if prop and prop != PROP_KOSTUM:
            return f"close-up detail of the carried item: {prop}, exactly as worn or held"
        if tur == "hayvan":
            return _HAYVAN_ACI["prop"]
        return PROP_KOSTUM
    if tur != "insan" and panel in _HAYVAN_ACI:
        return _HAYVAN_ACI[panel]
    if tur == "insan" and panel == "ayakkabi" and yalinayak:
        metin = _ACI_YALINAYAK
    else:
        metin = _ACI[panel]
    if tur == "insan" and panel in ("yuz_on", "yuz_profil"):
        metin = f"{metin}, {_YAKA_SUREKLILIK.format(ref_img=ref_img)}"
    if tur == "insan" and panel in _SAC_TUTARLILIK_PANELLER:
        metin = f"{metin}, same hairline, same hair length and beard as {ref_img}"
    return metin


def _tur_eki(tur: str, panel: str = "on") -> str:
    if tur == "hayvan":
        if panel in UST:
            return "Natural animal anatomy and proportions, bare animal with no accessories."
        return "Natural animal anatomy, bare animal with no accessories."
    if tur == "yaratik":
        return "Anatomy exactly as described, " + _karakter.YARATIK_UZUV.rstrip(", ") + "."
    if panel in UST:
        return "Realistic proportions, garments exactly as described."
    return ""


def _arka_plan_sifirla(tur: str) -> str:
    return _ARKA_PLAN_SIFIRLA_TUR[tur]


def _detay_kilit(panel: str, tur: str, tasinan_var: bool, yalinayak: bool = False) -> str:
    if panel == "prop" and tasinan_var:
        return f"same {_KELIME[tur]}, same carried item"
    if panel == "ayakkabi" and tur == "insan" and yalinayak:
        return _DETAY_KILIT_YALINAYAK
    return _DETAY_KILIT[tur].get(panel, _KILIT[tur])


_BOS_ALAN = frozenset({"", "none", "n/a", "na", "nothing", "-", "yok", "no clothing", "null"})


def _alan_degeri(alanlar: dict | None, anahtar: str) -> str:
    if not isinstance(alanlar, dict):
        return ""
    deger = str(alanlar.get(anahtar) or "").strip().rstrip(".")
    return "" if deger.lower() in _BOS_ALAN else deger


def tarif_ve_alan_temizle(
    tarif: str,
    alanlar: dict | None = None,
    *,
    mekan_kartlari=None,
    kaynak_tarif: str = "",
) -> tuple[str, dict[str, str] | None, list[str]]:
    """Tarif ve (varsa) alanlardan mekan/eylem/hava/zemin ve benzetmeleri `_tarif_denetim` ile ayiklar.
    Donus: (temiz_tarif, temiz_alanlar, ayiklanan)."""
    temiz_tarif, ayik_tarif = _tarif_denetim.tarif_temizle(tarif, mekan_kartlari=mekan_kartlari)
    ayiklanan = list(ayik_tarif)
    gorulen = {a.lower() for a in ayiklanan}
    temiz_alanlar: dict[str, str] | None = None
    if isinstance(alanlar, dict):
        temiz_alanlar, ayik_alan = _tarif_denetim.alanlari_temizle(
            alanlar, mekan_kartlari=mekan_kartlari, kaynak_tarif=kaynak_tarif or tarif,
        )
        for a in ayik_alan:
            if a.lower() not in gorulen:
                ayiklanan.append(a)
                gorulen.add(a.lower())
    return temiz_tarif, temiz_alanlar, ayiklanan


def _cumlecikler(metin: str) -> list[str]:
    return [p.strip() for p in _CUMLECIK_BOL.split(str(metin or "").strip()) if p.strip()]


def _benzersiz_birlestir(parcalar: list[str]) -> str:
    sonuc: list[str] = []
    gorulen: set[str] = set()
    for p in parcalar:
        for alt in _CUMLECIK_BOL.split(str(p or "").strip()):
            s = alt.strip().rstrip(".")
            if s and s.lower() not in gorulen:
                sonuc.append(s)
                gorulen.add(s.lower())
    return ", ".join(sonuc)


def _parca_sec(metin: str, desen: re.Pattern, *, disla: re.Pattern | None = None) -> list[str]:
    return [p for p in _cumlecikler(metin) if desen.search(p) and not (disla and disla.search(p))]


def _kisa_kimlik(temiz_tarif: str, alanlar: dict | None, tur: str, *, sac_dahil: bool = False) -> str:
    """Detay paneli yedegi: asla tam tarifi yapistirmaz; yalniz yas + (istege bagli) sac ya da kisa ozne doner."""
    yas = _alan_degeri(alanlar, "yas")
    sac = _alan_degeri(alanlar, "sac") if sac_dahil else ""
    if yas or sac:
        return _benzersiz_birlestir([yas, sac])
    ozne_basi = _karakter._GIYSI_KES.split(str(temiz_tarif or ""), maxsplit=1)[0]
    parcalar = [p for p in _cumlecikler(ozne_basi) if not _GIYSI_PARCA_RE.search(p)]
    secilen: list[str] = []
    if sac_dahil:
        secilen.extend(p for p in parcalar if _SAC_PARCA_RE.search(p))
    secilen.extend(p for p in parcalar if _YAS_OZNE_RE.search(p))
    if secilen:
        return _benzersiz_birlestir(secilen[:2])
    if parcalar:
        ilk = " ".join(parcalar[0].split()[:6])
        return ilk
    return _KELIME[tur]


def _kiyafet_parca(alanlar: dict | None, temiz_tarif: str, desen: re.Pattern) -> list[str]:
    kiyafet = _alan_degeri(alanlar, "kiyafet")
    if kiyafet:
        return _parca_sec(kiyafet, desen)
    return _parca_sec(temiz_tarif, desen)


def _panel_odagi(
    panel: str,
    temiz_tarif: str,
    prop: str,
    alanlar: dict | None,
    tur: str,
) -> tuple[str, str]:
    """(panel_odak, etkin_prop): tam boy paneller temiz tam tarifi alir; detay panelleri yalniz kendi odak
    alanini alir (alan eksikse temizlenmis tarifin ilgili cumleciginden ya da kisa kimlikten uretilir)."""
    ham_prop = str(prop or "").strip()
    if ham_prop and ham_prop != PROP_KOSTUM:
        etkin_prop = _tarif_denetim.tarif_temizle(ham_prop)[0]
    else:
        etkin_prop = ""

    if panel in UST:
        return temiz_tarif, etkin_prop

    if panel == "prop":
        if not etkin_prop:
            if isinstance(alanlar, dict):
                tasinan = _alan_degeri(alanlar, "tasinan")
                if tasinan:
                    etkin_prop = tasinan
                elif "tasinan" not in alanlar:
                    secilen, kaynak = prop_sec(temiz_tarif)
                    if kaynak == "tarif":
                        etkin_prop = secilen
            else:
                secilen, kaynak = prop_sec(temiz_tarif)
                if kaynak == "tarif":
                    etkin_prop = secilen
        if etkin_prop:
            return etkin_prop, etkin_prop
        if tur == "hayvan":
            parcalar = [p for k in ("sac", "palet") if (p := _alan_degeri(alanlar, k))]
            return (_benzersiz_birlestir(parcalar) or _kisa_kimlik(temiz_tarif, alanlar, tur)), ""
        kiyafet = _alan_degeri(alanlar, "kiyafet")
        if kiyafet:
            dis = _parca_sec(kiyafet, _DIS_GIYSI_RE) or [kiyafet]
            palet = _alan_degeri(alanlar, "palet")
            return _benzersiz_birlestir(dis[:2] + ([palet] if palet else [])), ""
        dis_tarif = _parca_sec(temiz_tarif, _DIS_GIYSI_RE)
        return (_benzersiz_birlestir(dis_tarif[:2]) or _kisa_kimlik(temiz_tarif, alanlar, tur)), ""

    if panel == "goz":
        goz = _alan_degeri(alanlar, "goz")
        yas = _alan_degeri(alanlar, "yas")
        ten = "" if tur == "hayvan" else _alan_degeri(alanlar, "ten")
        parcalar = [p for p in (goz, yas, ten) if p]
        if not goz:
            parcalar = _parca_sec(temiz_tarif, _GOZ_PARCA_RE, disla=_GIYSI_PARCA_RE) + parcalar
        if not ten and not alanlar and tur != "hayvan":
            parcalar.extend(_parca_sec(temiz_tarif, _TEN_PARCA_RE, disla=_GIYSI_PARCA_RE))
        if not parcalar:
            parcalar.append(_kisa_kimlik(temiz_tarif, alanlar, tur))
        return _benzersiz_birlestir(parcalar), etkin_prop

    if panel == "eller":
        eller = _alan_degeri(alanlar, "eller")
        yas = _alan_degeri(alanlar, "yas")
        ten = "" if tur == "hayvan" else _alan_degeri(alanlar, "ten")
        parcalar = [p for p in (eller, yas, ten) if p]
        if not eller:
            parcalar = _parca_sec(temiz_tarif, _ELLER_PARCA_RE, disla=_ALT_GIYSI_RE) + parcalar
        if not ten and not alanlar and tur != "hayvan":
            parcalar.extend(_parca_sec(temiz_tarif, _TEN_PARCA_RE, disla=_GIYSI_PARCA_RE))
        if tur == "insan":
            parcalar.extend(_kiyafet_parca(alanlar, temiz_tarif, _KOL_UCU_RE))
        if not parcalar:
            parcalar.append(_kisa_kimlik(temiz_tarif, alanlar, tur))
        return _benzersiz_birlestir(parcalar), etkin_prop

    if panel == "ayakkabi":
        ayakkabi = _alan_degeri(alanlar, "ayakkabi")
        parcalar = [ayakkabi] if ayakkabi else _parca_sec(temiz_tarif, _AYAKKABI_PARCA_RE)
        if tur == "insan":
            parcalar.extend(_kiyafet_parca(alanlar, temiz_tarif, _ALT_GIYSI_RE))
        if not parcalar:
            parcalar.append(_kisa_kimlik(temiz_tarif, alanlar, tur))
        return _benzersiz_birlestir(parcalar), etkin_prop

    if panel in ("yuz_on", "yuz_profil"):
        parcalar = [p for k in ("yuz", "sac", "ten", "goz") if (p := _alan_degeri(alanlar, k))]
        if not parcalar:
            yuz_parcalar = _parca_sec(temiz_tarif, _YUZ_PARCA_RE, disla=_GIYSI_PARCA_RE)
            kimlik = _kisa_kimlik(temiz_tarif, alanlar, tur, sac_dahil=True)
            parcalar = [kimlik, *yuz_parcalar] if yuz_parcalar else [kimlik]
        if tur == "insan":
            yaka_ozet = _yaka_kostum_ozeti(temiz_tarif, alanlar)
            if yaka_ozet:
                parcalar.append(yaka_ozet)
        return _benzersiz_birlestir(parcalar), etkin_prop

    return _kisa_kimlik(temiz_tarif, alanlar, tur), etkin_prop


def panel_istemi(
    panel: str,
    tarif: str,
    tur: str,
    donem: str = "",
    prop: str = "",
    yapi: bool = False,
    alanlar: dict | None = None,
    mekan_kartlari=None,
) -> str:
    """Panel istemi. `on` (yapi=False) metinden uretimdir; `goz`/`yuz_profil` image 1 (`yuz_on.png`), digerleri
    image 1 (`on.png`) kilidiyle duzenlemedir. `yapi=True` (3B yolu): image 1 turntable acisi, `on` disinda
    image 2 = `on.png`. Panel istemine girmeden once tarif ve alanlar temizlenir; detay panelleri tam tarif almaz."""
    tur = _tur(tur)
    kelime = _KELIME[tur]
    temiz_tarif, temiz_alanlar, _ = tarif_ve_alan_temizle(tarif, alanlar, mekan_kartlari=mekan_kartlari)
    temiz_tarif = temiz_tarif or kelime
    panel_odak, etkin_prop = _panel_odagi(panel, temiz_tarif, prop, temiz_alanlar, tur)
    donem_eki = f" Period: {str(donem).strip().rstrip('.')}." if str(donem or "").strip() else ""

    if yapi and panel in UST:
        ref_img = "image 2" if panel != "on" else "image 1"
        aci = _aci(panel, tur, etkin_prop, ref_img=ref_img)
        ek = _tur_eki(tur, panel)
        son_parcalar = [p for p in (ek, f"{ORTAK}, {_arka_plan_sifirla(tur)}, {_YAZISIZ}.") if p]
        son = " " + " ".join(son_parcalar) + donem_eki
        bas = (f"Use image 1 only as the pose, silhouette, proportion and camera angle reference (a plain grey 3D render); "
               f"render it as a photorealistic photograph of the single {kelime}: {temiz_tarif}.")
        kimlik = "" if panel == "on" else f" Keep the {_KILIT[tur]} as in image 2."
        return f"{bas}{kimlik} Camera framing: {aci}.{son}"

    yalinayak = tur == "insan" and _yalinayak_mi(temiz_tarif, temiz_alanlar)
    if panel == "on":
        aci = _aci(panel, tur, etkin_prop, yalinayak=yalinayak)
        ek = _tur_eki(tur, panel)
        son_parcalar = [p for p in (ek, f"{ORTAK}, {ZEMIN_T2I}, {_YAZISIZ}.") if p]
        son = " " + " ".join(son_parcalar) + donem_eki
        return f"Full-body photograph of the same single {kelime}: {temiz_tarif}. {aci[0].upper() + aci[1:]}.{son}"

    aci = _aci(panel, tur, etkin_prop, yalinayak=yalinayak)
    ek = _tur_eki(tur, panel)
    son_parcalar = [p for p in (ek, f"{ORTAK}, {_arka_plan_sifirla(tur)}, {_YAZISIZ}.") if p]
    son = " " + " ".join(son_parcalar) + donem_eki

    if panel in UST:
        return (f"Using the {kelime} in image 1: the {_KILIT[tur]} as in image 1 ({temiz_tarif}). "
                f"New camera framing: {aci}.{son}")

    tasinan_var = bool(etkin_prop and etkin_prop != PROP_KOSTUM)
    kilit = _detay_kilit(panel, tur, tasinan_var, yalinayak=yalinayak)
    odak_goster = panel_odak and not (panel == "prop" and tasinan_var and panel_odak == etkin_prop)
    odak_cumlesi = f" Focus details: {panel_odak}." if odak_goster else ""
    return (f"Using the {kelime} in image 1: the {kilit} as in image 1.{odak_cumlesi} "
            f"New camera framing: {aci}.{son}")


_YAN_CUMLE = re.compile(r"\b(?:holding|carrying)\b\s+(.+)", re.IGNORECASE)


def prop_sec(tarif: str, prop: str = "", alanlar: dict | None = None, *, mekan_kartlari=None) -> tuple[str, str]:
    """(metin, kaynak): --prop > alanlar['tasinan'] > tarifteki holding|carrying yan cumlesi > kostum detayi."""
    if str(prop or "").strip():
        return str(prop).strip(), "arg"
    temiz_tarif, temiz_alanlar, _ = tarif_ve_alan_temizle(tarif, alanlar, mekan_kartlari=mekan_kartlari)
    tasinan = _alan_degeri(temiz_alanlar, "tasinan")
    if tasinan:
        return tasinan, "alanlar"
    m = _YAN_CUMLE.search(temiz_tarif)
    if m:
        parca = _karakter._GIYSI_KES.split(m.group(1), maxsplit=1)[0]
        parca = re.split(r"[.,;:]", parca, maxsplit=1)[0].strip()
        parca = re.sub(r"\s+(?:and|while)$", "", parca).strip()
        if parca:
            return parca, "tarif"
    return PROP_KOSTUM, "kostum"


def _dagit(toplam: int, adet: int) -> list[int]:
    taban, kalan = divmod(toplam, adet)
    return [taban + (1 if i < kalan else 0) for i in range(adet)]


def yerlesim(surum: int = 1) -> dict:
    """{surum, w, h, hucreler: {panel: (x, y, w, h)}}; ust 4 tam boy, alt 6 detay, kalan pikseller soldan dagitilir."""
    if surum != 1:
        raise ValueError(f"bilinmeyen yerlesim surumu: {surum}")
    w, h = TUVAL
    ic = w - 2 * KENAR
    hucreler: dict[str, tuple[int, int, int, int]] = {}
    for sira, adlar, y, yuk in ((UST, UST, KENAR, UST_YUKSEKLIK),
                                (ALT, ALT, KENAR + UST_YUKSEKLIK + ARA, h - 2 * KENAR - UST_YUKSEKLIK - ARA)):
        x = KENAR
        for ad, gen in zip(adlar, _dagit(ic - ARA * (len(sira) - 1), len(sira))):
            hucreler[ad] = (x, y, gen, yuk)
            x += gen + ARA
    return {"surum": surum, "w": w, "h": h, "hucreler": hucreler}


def sayfa_adi(ad: str, seed: int, rev: int = 0) -> str:
    adi = f"{ad}__sayfa__s{int(seed)}" + (f"_r{int(rev)}" if rev else "")
    if not AD_RE.fullmatch(str(ad)) or not SAYFA_RE.fullmatch(adi):
        raise ValueError(f"gecersiz sayfa adi: {adi!r}")
    return adi


def sayfa_adi_gecerli(sayfa: str, ad: str) -> bool:
    return bool(SAYFA_RE.fullmatch(str(sayfa))) and str(sayfa).startswith(f"{ad}__sayfa__s")


def taban_ad(sayfa: str) -> str:
    return re.sub(r"_r\d{1,3}$", "", str(sayfa))


def _dolu(kok: Path, adi: str) -> bool:
    return any((kok / f"{adi}{ek}").exists() for ek in ("", ".yarim", ".png"))


def sonraki_rev(klasor_koku, taban: str) -> int:
    kok, taban = Path(klasor_koku), taban_ad(taban)
    n = 1
    while _dolu(kok, f"{taban}_r{n}"):
        n += 1
    return n


def sonraki_tohum(klasor_koku, ad: str) -> int:
    """42 + 10 x (bu kimligin sayfa sayisi); ad doluysa bir adim daha (GUI belirteci bu degere baglidir)."""
    kok = Path(klasor_koku)
    desen = re.compile(rf"^{re.escape(ad)}__sayfa__s(\d+)(?:\.yarim|\.png)?$")
    tohumlar = {m.group(1) for p in (kok.iterdir() if kok.is_dir() else []) if (m := desen.match(p.name))}
    tohum = TOHUM_BAS + TOHUM_ADIM * len(tohumlar)
    while _dolu(kok, f"{ad}__sayfa__s{tohum}"):
        tohum += TOHUM_ADIM
    return tohum


def tarif_sha(tarif: str) -> str:
    return hashlib.sha256(str(tarif or "").strip().encode("utf-8")).hexdigest()


def sayfa_json_kur(*, kimlik: str, tur: str, seed: int, yol: str, yol_neden: str, tarif: str, paneller: dict,
                   prop_kaynak: str, kaynak_sayfa: str | None = None,
                   ayiklanan: list[str] | tuple[str, ...] | None = None,
                   yol_neden_kod: str | None = None) -> dict:
    """Yeni sozluk (girdi degismez)."""
    y = yerlesim()
    kod, _ = yol_neden_siniflandir(yol_neden)
    return {"surum": SAYFA_SURUM, "kimlik": kimlik, "tur": tur, "seed": int(seed), "yol": yol, "yol_neden": yol_neden,
            "yol_neden_kod": yol_neden_kod or kod,
            "tarif_sha": tarif_sha(tarif), "kaynak_sayfa": kaynak_sayfa, "prop_kaynak": prop_kaynak,
            "ayiklanan": list(ayiklanan or ()), "paneller": copy.deepcopy(paneller), "birincil": list(BIRINCIL),
            "yerlesim": {"surum": y["surum"], "w": y["w"], "h": y["h"]}}


def sayfa_kok(film) -> Path:
    return Path(film) / "01_bible" / "referans" / "karakter"


def sayfa_dogrula(film, yol, ad: str) -> dict:
    """Sayfa klasoru (ya da birlesik PNG) karakter referans kokunde, ad deseni tutuyor, kimlik == ad, 10 panel klasor icinde.
    Aksi halde ValueError. Donus: sayfa.json icerigi."""
    yol = Path(yol)
    klasor = yol.with_suffix("") if yol.suffix.lower() == ".png" else yol
    kok = sayfa_kok(film).resolve()
    if not sayfa_adi_gecerli(klasor.name, ad):
        raise ValueError(f"gecersiz sayfa adi: {klasor.name!r}")
    gercek = klasor.resolve()
    if klasor.parent.resolve() != kok or gercek != kok / klasor.name or not gercek.is_dir():
        raise ValueError("sayfa klasoru karakter referans klasorunun icinde degil")
    try:
        veri = json.loads((gercek / "sayfa.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"sayfa.json okunamadi: {exc}") from exc
    if not isinstance(veri, dict) or veri.get("kimlik") != ad:
        raise ValueError("sayfa bu kimlige ait degil")
    paneller = veri.get("paneller")
    if not isinstance(paneller, dict) or set(PANELLER) - set(paneller):
        raise ValueError("sayfada eksik panel var")
    for p in PANELLER:
        dosya = (paneller.get(p) or {}).get("dosya") if isinstance(paneller.get(p), dict) else None
        if not isinstance(dosya, str) or not dosya or Path(dosya).is_absolute():
            raise ValueError(f"panel dosyasi gecersiz: {p}")
        hedef = (gercek / dosya).resolve()
        if not hedef.is_relative_to(gercek) or not hedef.is_file():
            raise ValueError(f"panel dosyasi klasor disinda ya da yok: {p}")
    return veri


def kilit_denetle(film, grup: str, ad: str, yol) -> None:
    """Kilit ve taslak secim kapisi: `__sayfa__` dosyasi yalniz karakter grubunda ve dogrulanmis haliyle ref olabilir.
    Sayfa olmayan dosyaya dokunmaz. Aksi halde ValueError."""
    if "__sayfa__" not in Path(yol).name:
        return
    if grup not in ("characters", "karakter"):
        raise ValueError("karakter sayfasi yalniz karakter referansi olabilir")
    sayfa_dogrula(film, yol, ad)


Planla = Callable[[], dict]


def _varsayilan_planla(film, ad: str) -> Planla:
    def planla() -> dict:
        import _blender_paket
        return _blender_paket.plan_kur(film, "turntable", grup="karakter", ad=ad, sadece_plan=True)
    return planla


def _turntable_durum(film, ad: str, planla: Planla | None) -> tuple[dict | None, str]:
    plan = (planla or _varsayilan_planla(film, ad))()
    job = plan.get("job_veri") or {}
    render = job.get("render") or {}
    klasor, adlar = Path(str(render.get("klasor") or "")), list(render.get("adlar") or [])
    kareler = {a: klasor / f"{a}.png" for a in adlar if a in UST}
    eksik = [a for a in UST if a not in kareler or not kareler[a].is_file()]
    if eksik:
        return None, f"turntable karesi eksik: {', '.join(eksik)}"
    girdi = Path(str(job.get("girdi") or ""))
    if girdi.is_file() and min(p.stat().st_mtime for p in kareler.values()) < girdi.stat().st_mtime:
        return None, "turntable kareleri 3B modelden eski"
    return kareler, "4 turntable karesi hazir"


def turntable_kareleri(film, ad: str, planla: Planla | None = None) -> dict | None:
    """{on|uc_ceyrek|profil|arka: Path} ya da None; yollar Faz B plan ciktisindan okunur (elle yazilmaz)."""
    return _turntable_durum(film, ad, planla)[0]


_GLB_YOK_METIN = "2B/FLUX yolu (.glb yok)"


def filmde_glb_var(film) -> bool:
    """Filmde herhangi bir kimlikte (.glb alani veya referans klasorlerinde) gercek .glb dosyasi var mi?"""
    film_p = Path(film)
    ref_kok = film_p / "01_bible" / "referans"
    for alt in ("karakter", "nesne", "mekan"):
        kl = ref_kok / alt
        if not kl.is_dir():
            continue
        if any(kl.glob("*.glb")) or ((kl / "_glb").is_dir() and any((kl / "_glb").glob("*.glb"))):
            return True
    cont_p = film_p / "continuity.json"
    if cont_p.is_file():
        try:
            cont = json.loads(cont_p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            cont = {}
        if isinstance(cont, dict):
            for grup in ("characters", "objects", "locations"):
                for kayit in (cont.get(grup) or {}).values():
                    if isinstance(kayit, dict) and isinstance(kayit.get("glb"), str) and kayit["glb"].strip():
                        if (film_p / kayit["glb"].strip()).is_file():
                            return True
    return False


def yol_neden_siniflandir(neden: str | None) -> tuple[str, str]:
    """yol_neden metnini sessiz koda ve gurultusuz kisa metne ayirir -> (kod, temiz_metin)."""
    ham = str(neden or "").strip()
    alt = ham.lower()
    if not ham:
        return "flux_secildi", ""
    if ".glb" in alt and ("yok" in alt or "bulunamadi" in alt or "eksik" in alt):
        return "glb_yok", _GLB_YOK_METIN
    if "4 turntable karesi hazir" in alt:
        return "3b_hazir", ham
    if "turntable karesi eksik" in alt:
        return "turntable_eksik", ham
    if "3b modelden eski" in alt:
        return "turntable_bayat", ham
    if "flux yolu secildi" in alt:
        return "flux_secildi", ham
    return "3b_hata", ham


def yol_sec(film, ad: str, tercih: str, planla: Planla | None = None) -> dict:
    """{yol: flux|3b, neden, neden_kod, kareler}. otomatik: kareler hazir ve guncelse 3b, yoksa flux."""
    if tercih not in YOLLAR:
        raise ValueError(f"bilinmeyen yol: {tercih!r}")
    if tercih == "flux":
        return {"yol": "flux", "neden": "FLUX yolu secildi", "neden_kod": "flux_secildi", "kareler": None}
    try:
        kareler, neden = _turntable_durum(film, ad, planla)
    except Exception as exc:  # noqa: BLE001 - plan hatasi flux'a duser, neden yazilir
        ham_neden = f"3B plan kurulamadi: {exc}"
        kod, temiz_neden = yol_neden_siniflandir(ham_neden)
        if tercih == "3b":
            raise ValueError(f"3B yolu kullanilamaz: {ham_neden}") from exc
        return {"yol": "flux", "neden": temiz_neden, "neden_kod": kod, "kareler": None}
    if kareler:
        return {"yol": "3b", "neden": neden, "neden_kod": "3b_hazir", "kareler": kareler}
    if tercih == "3b":
        raise ValueError(f"3B yolu kullanilamaz: {neden}")
    kod, temiz_neden = yol_neden_siniflandir(neden)
    return {"yol": "flux", "neden": temiz_neden, "neden_kod": kod, "kareler": None}
