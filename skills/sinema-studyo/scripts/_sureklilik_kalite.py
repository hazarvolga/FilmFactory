"""Sureklilik onerisi kalite denetimleri ve temizleyicileri (H4).

- H4(a): Anlatimda gecen insan gruplari, araclar ve temel hikaye nesneleri icin kapsama kontrolu (kimlik ya da yeni_oneriler).
- H4(b): Yalniz hayvan karakter varken gorsel_kurallar.anatomi insansi kural iceremez (_karakter.HAYVAN_ANATOMI ile tutarli).
- H4(c): Sablon varsayilanlari (high angle, sharp and dark, bos sablon plani vb.) anlatimla celisiyorsa tasinmaz.
"""
from __future__ import annotations

import re
from typing import Any

import _karakter
import _muhendislik

_INSAN_YOK_RE = re.compile(
    r"\b(insan\s+yok|insans[iı]z|no\s+people|no\s+humans?|without\s+people|zero\s+people|kimse\s+yok)\b",
    re.IGNORECASE,
)
_OLUMSUZ_ONCE = re.compile(
    r"\b(?:no|not|without|avoid|never|zero|non|hi[çc]|yasak)\b(?:\s+\w+|\s*[,/]\s*){0,3}\W*$",
    re.IGNORECASE,
)
_OLUMSUZ_SONRA = re.compile(
    r"^\W*(?:(?:,|/|ve|veya|or|and)\s+\w+){0,2}\s*(?:yok|yoktur|olmas[ıi]n|de[ğg]il|bulunmaz|i[çc]ermez|hari[çc]|yasak)\b",
    re.IGNORECASE,
)

# (id_en, tr_ad, tur, alt_tur, hikaye_desenleri, kapsama_anahtarlari)
INSAN_GRUPLARI: tuple[tuple[str, str, str, str, tuple[str, ...], tuple[str, ...]], ...] = (
    ("couple", "çift", "karakter", "insan",
     ("çift*", "cift*", "couple", "karı koca", "kari koca"),
     ("couple", "pair", "husband", "wife", "partner", "partners", "cift", "çift")),
    ("family", "aile", "karakter", "insan",
     ("aile*", "family"),
     ("family", "parents", "mother", "father", "aile")),
    ("crowd", "kalabalık", "karakter", "insan",
     ("kalabalık*", "kalabalik*", "crowd"),
     ("crowd", "bystanders", "pedestrians", "people", "kalabalik")),
    ("crew", "ekip", "karakter", "insan",
     ("tayfa*", "mürettebat*", "murettebat*", "crew"),
     ("crew", "sailors", "team", "tayfa")),
)

ARACLAR: tuple[tuple[str, str, str, str, tuple[str, ...], tuple[str, ...]], ...] = (
    ("car", "araba", "nesne", "tasit",
     ("araba*", "otomobil*", "car", "cars", "sedan", "suv", "automobile", "minibüs*", "minibus*"),
     ("car", "sedan", "coupe", "suv", "automobile", "vehicle", "van", "araba", "otomobil")),
    ("truck", "kamyon", "nesne", "tasit",
     ("kamyon*", "truck", "lorry"),
     ("truck", "lorry", "pickup", "vehicle", "kamyon")),
    ("bus", "otobüs", "nesne", "tasit",
     ("otobüs*", "otobus*", "bus"),
     ("bus", "coach", "otobus")),
    ("motorcycle", "motosiklet", "nesne", "tasit",
     ("motosiklet*", "motorcycle", "motorbike"),
     ("motorcycle", "motorbike", "scooter")),
    ("bicycle", "bisiklet", "nesne", "tasit",
     ("bisiklet*", "bicycle"),
     ("bicycle", "bike")),
    ("train", "tren", "nesne", "tasit",
     ("tren*", "train", "locomotive"),
     ("train", "locomotive", "wagon", "tram")),
    ("aircraft", "uçak", "nesne", "tasit",
     ("uçak*", "ucak*", "helikopter*", "airplane", "aircraft", "helicopter"),
     ("plane", "airplane", "aircraft", "jet", "helicopter")),
    ("ship", "gemi", "nesne", "tasit",
     ("gemi*", "kalyon*", "tekne*", "sandal*", "ship", "galleon", "boat", "vessel", "yacht"),
     ("ship", "galleon", "boat", "vessel", "frigate", "yacht", "rowboat")),
)

TEMEL_NESNELER: tuple[tuple[str, str, str, str, tuple[str, ...], tuple[str, ...]], ...] = (
    ("smartphone_or_camera", "telefon / kamera", "nesne", "arac_gerec",
     ("akıllı telefon*", "akilli telefon*", "cep telefonu*", "telefon*", "smartphone", "phone",
      "fotoğraf makinesi*", "fotograf makinesi*", "kamera*", "camera", "fotosunu", "fotoğrafını", "fotografini"),
     ("phone", "smartphone", "mobile", "camera", "telefon", "kamera")),
    ("tablet", "tablet", "nesne", "arac_gerec", ("tablet*",), ("tablet", "ipad")),
    ("laptop", "dizüstü bilgisayar", "nesne", "arac_gerec", ("laptop*", "dizüstü*", "dizustu*"), ("laptop", "computer", "notebook")),
    ("letter", "mektup", "nesne", "diger", ("mektup*", "letter"), ("letter", "envelope", "note", "parchment")),
    ("map", "harita", "nesne", "diger", ("harita*", "map"), ("map", "chart", "parchment")),
    ("lantern", "fener", "nesne", "arac_gerec", ("el feneri*", "fener*", "lantern"), ("lantern", "flashlight", "lamp", "lighthouse")),
    ("suitcase", "bavul", "nesne", "diger", ("bavul*", "valiz*", "suitcase", "backpack"), ("suitcase", "luggage", "bag", "backpack")),
)

_INSANSI_KURAL_ZORUNLU_RE = re.compile(
    r"\b(never\s+four[- ]legged|never\s+quadruped|strictly\s+upright)\b",
    re.IGNORECASE,
)
_INSANSI_ANATOMI_RE = re.compile(
    r"\b(bipedal|humanoid|two[- ]legged|upright|five\s+fingers|human\s+hands?|"
    r"human\s+posture|human\s+anatomy|human\s+body|person|people|"
    r"clothing|clothes|arms?|insans[iı]|iki\s+ayak\w*|be[sş]\s+parmak\w*)\b",
    re.IGNORECASE,
)
_ANATOMI_OLUMSUZ_ONCE = re.compile(r"\b(?:never|no|not|without|non|zero)\b(?:\s+\w+){0,2}\s*$", re.IGNORECASE)
_ANATOMI_OLUMSUZ_SONRA = re.compile(r"^\s*(?:g[oö]r[uü]nmez|olmaz|de[ğg]il|yok|giymez)\b", re.IGNORECASE)
HAYVAN_ANATOMI_TR = (
    "Hayvanlar doğal anatomi ve duruşunu korur (dört ayaklılar dört ayak üzerinde kalır), "
    "insansı görünmez ve giysi giymez; uzuv bozulması yok."
)

_KARANLIK_HIKAYE_RE = re.compile(
    r"\b(gece\w*|karanl[iı]k\w*|korku\w*|gerilim\w*|f[iı]rt[iı]na\w*|kasvet\w*|"
    r"noir|horror|dark|night|midnight|storm\w*|gloom\w*|thriller|grim|shadow\w*)\b",
    re.IGNORECASE,
)
_AYDINLIK_HIKAYE_RE = re.compile(
    r"\b(umutlu\w*|duygusal\w*|g[uü]nd[uü]z\w*|g[uü]ne[sş]\w*|sabah\w*|s[iı]cak\w*|ne[sş]e\w*|"
    r"hopeful|warm|bright|daytime|sunny|morning|heartwarming|emotional)\b",
    re.IGNORECASE,
)
_SAAT_KAMERA_ACISI_RE = re.compile(
    r"\b(high\s+angle|low\s+angle|wide\s+shot|close[- ]?up|aerial\s+(?:view|shot|angle)|"
    r"bird'?s[- ]?eye|dutch\s+angle|establishing\s+shot)\b",
    re.IGNORECASE,
)
_SAAT_KAMERA_ACISI_TR_RE = re.compile(
    r"\b(y[uü]ksek\s+a[cç][iı]|al[cç]ak\s+a[cç][iı]|geni[sş]\s+[cç]ekim|yak[iı]n\s+[cç]ekim)\b",
    re.IGNORECASE,
)
_KARANLIK_SABLON_RE = re.compile(
    r"\b(sharp\s+and\s+dark|harsh\s+and\s+dark|harsh\s+dark(?:\s+shadows?)?|"
    r"pitch\s+dark|bleak\s+and\s+dark|ominous\s+dark|cold\s+dark)\b",
    re.IGNORECASE,
)
_KARANLIK_SABLON_TR_RE = re.compile(
    r"\b(keskin\s+ve\s+koyu|sert\s+ve\s+karanl[iı]k|koyu\s+ve\s+kasvetli)\b",
    re.IGNORECASE,
)
_GUNDUZ_IPUCU_RE = re.compile(r"\b(day|daytime|sun|sunny|morning|noon|afternoon|gunduz|gündüz|sabah)\b", re.IGNORECASE)
_SABLON_CELISKI_ISARETLERI = (
    "shot on a large-format digital cinema camera, 35mm lens feel",
    "neutral natural color, soft contrast, no stylized color grade",
    "lock character and creature posture explicitly",
    "strictly upright bipedal",
    "all doors, wheels, vehicles and props",
    "unintended welding sparks",
    "establish the place and the scale",
    "establish the environment",
    "characters always face their physical task",
    "e.g.",
)


def _olumlu_geciyor_mu(anahtar: str, metin: str) -> bool:
    if anahtar.endswith("*"):
        desen = re.compile(r"\b" + re.escape(anahtar[:-1]) + r"\w*", re.IGNORECASE)
    else:
        desen = re.compile(r"\b" + re.escape(anahtar) + r"\b", re.IGNORECASE)
    for m in desen.finditer(metin):
        once = metin[max(0, m.start() - 36):m.start()]
        sonra = metin[m.end():m.end() + 36]
        if not _OLUMSUZ_ONCE.search(once) and not _OLUMSUZ_SONRA.search(sonra):
            return True
    return False


def sablon_plan_mi(shot: Any) -> bool:
    """templates/shotlist.json'un dokunulmamis sc01_sh01 sablon planiysa True."""
    if not isinstance(shot, dict):
        return False
    if shot.get("keyframe") or shot.get("niyet"):
        return False
    if shot.get("characters") or shot.get("location") or shot.get("time") or shot.get("props"):
        return False
    amac = str(shot.get("purpose") or "").strip().lower()
    if amac in {"establish the place and the scale", "establish the place and scale"}:
        return True
    return (
        not str(shot.get("start_state") or "").strip()
        and not str(shot.get("action") or "").strip()
        and str(shot.get("size") or "").strip() == "Extreme wide shot"
    )


def _metinler(oneri: dict[str, Any], grup: str) -> list[tuple[str, str]]:
    tr_map = (oneri.get("tr_etiketler") or {}).get(grup) or {}
    return [
        (oid, f"{oid.replace('_', ' ')} {tarif} {tr_map.get(oid, '')}")
        for oid, tarif in (oneri.get(grup) or {}).items()
    ]


def eksik_hikaye_ogeleri(oneri: dict[str, Any], hikaye: str) -> list[dict[str, str]]:
    """Anlatimda olumlu gecen ancak sureklilik onerisinde kapsanmayan insan gruplari, araclar ve temel nesneler."""
    metin = str(hikaye or "")
    if not metin.strip():
        return []
    eksik: list[dict[str, str]] = []
    kt = oneri.get("karakter_turleri") or {}
    karakter_metinleri = _metinler(oneri, "characters")
    insan_karakterler = [
        (oid, txt) for oid, txt in karakter_metinleri
        if (kt.get(oid) or _karakter.karakter_turu(txt)) == "insan"
    ]
    if not _INSAN_YOK_RE.search(metin):
        for id_en, tr_ad, tur, alt_tur, desenler, kapsama in INSAN_GRUPLARI:
            if not any(_olumlu_geciyor_mu(d, metin) for d in desenler):
                continue
            kapsandi = len(insan_karakterler) >= 2 or any(
                _muhendislik.sozcuk_var(k, txt) for _, txt in insan_karakterler for k in kapsama
            )
            if not kapsandi:
                eksik.append({
                    "id_en": id_en, "tur": tur, "alt_tur": alt_tur, "ad": tr_ad,
                    "neden": f"Anlatımda geçen '{tr_ad}' insan grubu süreklilik önerisinde yok.",
                })

    nesne_metinleri = _metinler(oneri, "objects")
    for tablo in (ARACLAR, TEMEL_NESNELER):
        for id_en, tr_ad, tur, alt_tur, desenler, kapsama in tablo:
            if not any(_olumlu_geciyor_mu(d, metin) for d in desenler):
                continue
            kapsandi = any(_muhendislik.sozcuk_var(k, txt) for _, txt in nesne_metinleri for k in kapsama)
            if not kapsandi:
                eksik.append({
                    "id_en": id_en, "tur": tur, "alt_tur": alt_tur, "ad": tr_ad,
                    "neden": f"Anlatımda geçen '{tr_ad}' süreklilik önerisinde yok.",
                })
    return eksik


def hayvan_yalniz_mi(characters: dict[str, Any], karakter_turleri: dict[str, str] | None = None) -> bool:
    """Karakter listesi bos degil ve tum karakterler 'hayvan' turundeyse True."""
    if not characters:
        return False
    turler = karakter_turleri or {}
    return all((turler.get(oid) or _karakter.karakter_turu(val)) == "hayvan" for oid, val in characters.items())


def insansi_anatomi_mi(metin: Any) -> bool:
    s = str(metin or "").strip()
    if not s or s == _karakter.HAYVAN_ANATOMI or s == HAYVAN_ANATOMI_TR:
        return False
    if _INSANSI_KURAL_ZORUNLU_RE.search(s):
        return True
    for m in _INSANSI_ANATOMI_RE.finditer(s):
        once = s[max(0, m.start() - 24):m.start()]
        sonra = s[m.end():m.end() + 24]
        if not _ANATOMI_OLUMSUZ_ONCE.search(once) and not _ANATOMI_OLUMSUZ_SONRA.search(sonra):
            return True
    return False


def hayvan_anatomisi_duzelt(oneri: dict[str, Any], uyarilar: list[str] | None = None) -> bool:
    """Yalniz hayvan karakter varken gorsel_kurallar.anatomi insansi kural tasimaz (HAYVAN_ANATOMI)."""
    if not hayvan_yalniz_mi(oneri.get("characters") or {}, oneri.get("karakter_turleri")):
        return False
    gk = dict(oneri.get("gorsel_kurallar") or {})
    mevcut = str(gk.get("anatomi") or "").strip()
    if mevcut and not insansi_anatomi_mi(mevcut) and not _sablon_ifadesi_mi(mevcut):
        return False
    if mevcut and insansi_anatomi_mi(mevcut) and uyarilar is not None:
        uyarilar.append("gorsel_kurallar.anatomi: yalnız hayvan karakter olduğu için insansı kural hayvan kuralıyla değiştirildi")
    gk["anatomi"] = _karakter.HAYVAN_ANATOMI
    oneri["gorsel_kurallar"] = gk
    ktr = dict(oneri.get("kurallar_tr") or {})
    if not str(ktr.get("anatomi") or "").strip() or insansi_anatomi_mi(ktr.get("anatomi")):
        ktr["anatomi"] = HAYVAN_ANATOMI_TR
        oneri["kurallar_tr"] = ktr
    return True


def _sablon_ifadesi_mi(deger: Any) -> bool:
    s = str(deger or "").strip().lower()
    return bool(s) and any(isaret in s for isaret in _SABLON_CELISKI_ISARETLERI)


def _parcalari_suz(metin: str, desenler: list[re.Pattern[str]]) -> tuple[str, bool]:
    parcalar = [p.strip() for p in str(metin or "").split(",") if p.strip()]
    kalan = [p for p in parcalar if not any(d.search(p) for d in desenler)]
    degisti = len(kalan) != len(parcalar)
    sonuc = ", ".join(kalan)
    if sonuc and str(metin).lstrip()[:1].isupper():
        sonuc = sonuc[:1].upper() + sonuc[1:]
    return sonuc, degisti


def sablon_celiski_temizle(
    oneri: dict[str, Any],
    tr_etiketler: dict[str, dict[str, str]],
    hikaye: str,
    uyarilar: list[str] | None = None,
) -> None:
    """Anlatimla celisen sablon varsayilanlarini (high angle, sharp and dark, sablon kilitleri) temizler."""
    metin = str(hikaye or "")
    karanlik_hikaye = bool(_KARANLIK_HIKAYE_RE.search(metin))
    aydinlik_hikaye = bool(_AYDINLIK_HIKAYE_RE.search(metin)) and not karanlik_hikaye

    saatler = oneri.get("time_of_day") or {}
    saat_tr = tr_etiketler.get("time_of_day") or {}
    for oid, tarif in list(saatler.items()):
        desenler_en: list[re.Pattern[str]] = []
        desenler_tr: list[re.Pattern[str]] = []
        if not _SAAT_KAMERA_ACISI_RE.search(metin):
            desenler_en.append(_SAAT_KAMERA_ACISI_RE)
            desenler_tr.append(_SAAT_KAMERA_ACISI_TR_RE)
        gunduz_saat = bool(_GUNDUZ_IPUCU_RE.search(f"{oid.replace('_', ' ')} {tarif}"))
        if aydinlik_hikaye or (gunduz_saat and not karanlik_hikaye):
            desenler_en.append(_KARANLIK_SABLON_RE)
            desenler_tr.append(_KARANLIK_SABLON_TR_RE)
        if not desenler_en:
            continue
        temiz_en, degisti = _parcalari_suz(tarif, desenler_en)
        if degisti:
            if temiz_en:
                saatler[oid] = temiz_en
            else:
                saatler.pop(oid, None)
            if oid in saat_tr:
                temiz_tr, _ = _parcalari_suz(saat_tr[oid], desenler_tr)
                if temiz_tr:
                    saat_tr[oid] = temiz_tr
                else:
                    saat_tr.pop(oid, None)
            if uyarilar is not None:
                uyarilar.append(f"{oid}: anlatımla çelişen şablon varsayılanı temizlendi")

    for kilit in ("capture_lock", "grade_lock"):
        val = str(oneri.get(kilit) or "").strip()
        if not val:
            continue
        if _sablon_ifadesi_mi(val) or (aydinlik_hikaye and _KARANLIK_SABLON_RE.search(val)):
            oneri[kilit] = ""
            if isinstance(oneri.get("kurallar_tr"), dict):
                oneri["kurallar_tr"].pop(kilit, None)
            if uyarilar is not None:
                uyarilar.append(f"{kilit}: şablon varsayılanı anlatımla çeliştiği için taşınmadı")

    gk = oneri.get("gorsel_kurallar")
    if isinstance(gk, dict):
        for alan in list(gk):
            val = str(gk.get(alan) or "").strip()
            if _sablon_ifadesi_mi(val) or (aydinlik_hikaye and _KARANLIK_SABLON_RE.search(val)):
                gk.pop(alan, None)
                if isinstance(oneri.get("kurallar_tr"), dict):
                    oneri["kurallar_tr"].pop(alan, None)
                if uyarilar is not None:
                    uyarilar.append(f"gorsel_kurallar.{alan}: şablon varsayılanı taşınmadı")
        if not gk:
            oneri.pop("gorsel_kurallar", None)
