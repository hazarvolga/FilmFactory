"""Sureklilik onerisi kalite denetimleri ve temizleyicileri (H4).

- H4(a): Anlatimda gecen insan gruplari, araclar ve temel hikaye nesneleri icin kapsama kontrolu (kimlik ya da yeni_oneriler).
- H4(b): Yalniz hayvan karakter varken gorsel_kurallar.anatomi insansi kural iceremez (_karakter.HAYVAN_ANATOMI ile tutarli).
- H4(c): Sablon varsayilanlari (high angle, sharp and dark, bos sablon plani vb.) anlatimla celisiyorsa tasinmaz.
"""
from __future__ import annotations

import re
from typing import Any

import _karakter
import _kimlik_ad
import _muhendislik

INSAN_YOK_NEGATIF_EN = "no people, no humans, no crew"

_INSAN_YOK_RE = re.compile(
    r"\b(insan\s+yok|insans[iı]z|no\s+people|no\s+humans?|without\s+people|zero\s+people|kimse\s+yok)\b",
    re.IGNORECASE,
)
_SHOT_ID_RE = re.compile(r"\b(sc\d+_sh\w+)\b", re.IGNORECASE)
_ACIK_PLAN_SATIR_RE = re.compile(
    r"^\s*(?:#{1,4}\s*)?(?:[-*•]\s*)?(?:\*{1,2})?"
    r"(?:"
    r"(?P<sira_once>\d+)\s*[.)]\s*(?P<etiket_sonra>plan|shot|sahne|kare|scene)\b"
    r"|(?P<etiket>plan|shot|sahne|kare|scene)\s*(?P<sira>\d+)\b"
    r"|`?(?P<shot_id>sc\d+_sh\w+)`?"
    r")"
    r"(?:\*{1,2})?\s*(?:[:·\-–|.]|\s|$)",
    re.IGNORECASE,
)
_NUMARALI_SATIR_RE = re.compile(
    r"^\s*(?:[-*•]\s*)?(?:\*{1,2})?(?P<sira>\d+)\s*[.)]\s*(?:\*{1,2})?\S",
)
_BRIEF_YASAK_SATIR_RE = re.compile(r"^\s*(?:[-*•]\s*)?(?:\*{1,2})?yasak(?:lar)?\b[^:]*:\s*(.*)$", re.IGNORECASE)
_BRIEF_YASAK_BASLIK_RE = re.compile(r"^\s*#{1,4}\s*yasak(?:lar)?\b", re.IGNORECASE)
_BRIEF_INSAN_YASAK_DEGER_RE = re.compile(
    r"\b(?:insan(?:lar)?(?:\s+fig[uü]r\w*|\s+yok|\s+olmas[iı]n)?|insans[iı]z|"
    r"ki[sş]i(?:ler)?|fig[uü]ran\w*|people|humans?|persons?|crew)\b",
    re.IGNORECASE,
)
_CUMLE_BOL_RE = re.compile(r"(?<=[.!?])\s+|\n+")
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
      "fotoğraf makinesi*", "fotograf makinesi*", "dijital kamera*", "video kamera*", "digital camera", "dslr", "camcorder",
      "fotosunu", "fotoğrafını", "fotografini"),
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


_SINEMATOGRAFI_KAMERA_RE = re.compile(
    r"\b(?:"
    r"kamera(?:ya|yi|yı|nin|nın|da|dan)?\s+"
    r"(?:(?:yava[sş][cç]a|h[iı]zla|hafif[cç]e|yumu[sş]ak[cç]a|aniden|sessizce|geri|ileri|yukar[iı]|a[sş]a[gğ][iı]|yana)\s+){0,2}"
    r"(?:yakla[sş]\w*|h[uü]cum\w*|hareket\w*|a[cç][iı]\w*|sabit\w*|takip\w*|kayd[iı]r\w*|pan\w*|tilt\w*|zoom\w*|"
    r"bak\w*|yut\w*|do[gğ]ru\w*|giri[sş]\w*|d[oö]n\w*|[cç]ekil\w*|y[uü]ksel\w*|al[cç]al\w*|s[uü]z[uü]l\w*|"
    r"in(?:er|ip|iyor)\w*|[cç][iı]k(?:ar|ip|ıyor)\w*|g[oö]ster\w*|odaklan\w*|gezin\w*|plan\w*)|"
    r"(?:do[gğ]ru|yutan|bakan)\s+kamera(?:ya|yi|yı)?|"
    r"kamera\s+(?:yakla[sş][iı]m[iı]?|hareket\w*|a[cç][iı]\w*|lens\w*|plan\w*)|kameraya\s+h[uü]cum\w*|kameray[iı]\s+yut\w*|"
    r"camera\s+(?:(?:slowly|gently|smoothly|rapidly|gradually|steadily)\s+){0,2}"
    r"(?:move\w*|motion|angle|pan\w*|tilt\w*|zoom\w*|track\w*|dolly\w*|push\w*|pull\w*|shake|handheld|static|locked|"
    r"approach\w*|rush\w*|glide\w*|drift\w*|sweep\w*|orbit\w*|rise\w*|descend\w*|drop\w*|reveal\w*|linger\w*|"
    r"settle\w*|hold\w*|frame\w*|focus\w*|lens\w*|pov)|"
    r"(?:handheld|wide|low|high|aerial|static)\s+camera|"
    r"(?:toward|towards|into|at|to)\s+(?:the\s+)?(?:camera|lens)"
    r")\b",
    re.IGNORECASE,
)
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
_MODERN_ELEKTRONIK_ID = frozenset({"smartphone_or_camera", "digital_camera", "smartphone", "mobile_phone", "tablet", "laptop"})
_MODERN_NESNE_RE = re.compile(
    r"\b(?:"
    r"smartphone\w*|cellphone\w*|mobile\s+phone\w*|digital\s+camera\w*|modern\s+(?:digital\s+)?camera\w*|"
    r"dslr|mirrorless\s+camera\w*|webcam\w*|camcorder\w*|video\s+camera\w*|photo\s+camera\w*|"
    r"tablet\w*|ipad\w*|laptop\w*|computer\w*|smartwatch\w*|headphone\w*|earbud\w*|drone\w*|"
    r"ak[iı]ll[iı]\s+telefon\w*|cep\s+telefon\w*|dijital\s+kamera\w*|foto[gğ]raf\s+makine\w*|"
    r"diz[uü]st[uü]\s+bilgisayar\w*|telefon\s*/\s*kamera"
    r")\b",
    re.IGNORECASE,
)
_ACIK_MODERN_CIHAZ_RE = re.compile(
    r"\b(?:"
    r"smartphone\w*|cellphone\w*|mobile\s+phone\w*|digital\s+camera\w*|dslr|webcam\w*|camcorder\w*|"
    r"tablet\w*|ipad\w*|laptop\w*|smartwatch\w*|headphone\w*|earbud\w*|drone\w*|"
    r"ak[iı]ll[iı]\s+telefon\w*|cep\s+telefon\w*|dijital\s+kamera\w*|diz[uü]st[uü]\s+bilgisayar\w*"
    r")\b",
    re.IGNORECASE,
)


def sinematografi_kamera_temizle(metin: str) -> str:
    """Sinematografi kamera ifadelerini ('kamera yaklasimi', 'kameraya hucum' vb.) metinden cikarir."""
    return _SINEMATOGRAFI_KAMERA_RE.sub(" ", str(metin or ""))


def tarihsel_donem_mi(metin: str) -> bool:
    """Metin 19. yy ve oncesi tarihsel bir doneme (1670, Osmanli, medieval vb.) isaret ediyorsa True."""
    return bool(_TARIHSEL_DONEM_RE.search(str(metin or "")))


def modern_nesne_mi(oid: str, tarif: str = "", tr_metin: str = "") -> bool:
    """Nesne kimligi ya da tarifi modern elektronik/kamera cihaziysa True."""
    if str(oid or "").strip().lower() in _MODERN_ELEKTRONIK_ID:
        return True
    birlesik = f"{str(oid or '').replace('_', ' ')} {tarif or ''} {tr_metin or ''}"
    return bool(_MODERN_NESNE_RE.search(birlesik))


def acik_modern_cihaz_geciyor_mu(metin: str) -> bool:
    """Metinde sinematografi terimi disinda acikca modern cihaz (akilli telefon, dijital kamera, tablet vb.) geciyor mu?"""
    return bool(_ACIK_MODERN_CIHAZ_RE.search(sinematografi_kamera_temizle(metin)))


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


def eksik_hikaye_ogeleri(
    oneri: dict[str, Any],
    hikaye: str,
    donem: str = "",
    *,
    brief_md: str = "",
    anlatim: str = "",
    shots: Any = None,
) -> list[dict[str, str]]:
    """Anlatimda olumlu gecen ancak sureklilik onerisinde kapsanmayan insan gruplari, araclar ve temel nesneler."""
    metin = str(hikaye or "")
    if not metin.strip():
        return []
    metin_nesne = sinematografi_kamera_temizle(metin)
    tarihsel = tarihsel_donem_mi(donem or str(oneri.get("donem") or "")) or tarihsel_donem_mi(metin)
    eksik: list[dict[str, str]] = []
    kt = oneri.get("karakter_turleri") or {}
    karakter_metinleri = _metinler(oneri, "characters")
    insan_karakterler = [
        (oid, txt) for oid, txt in karakter_metinleri
        if (kt.get(oid) or _karakter.karakter_turu(txt)) == "insan"
    ]
    insansiz = (
        film_insansiz_mi(brief_md=brief_md, anlatim=anlatim, shots=shots, oneri=oneri)
        if (brief_md or anlatim or shots is not None)
        else film_insansiz_mi(anlatim=metin, oneri=oneri)
    )
    if not insansiz:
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
            if tarihsel and id_en in _MODERN_ELEKTRONIK_ID and not acik_modern_cihaz_geciyor_mu(metin_nesne):
                continue
            kaynak_metin = metin_nesne if tablo is TEMEL_NESNELER else metin
            if not any(_olumlu_geciyor_mu(d, kaynak_metin) for d in desenler):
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


# =============================================================================
# SK-10: Unvanli kisi adi taramasi ve insan kaniti (sifir LLM, TR harf uyumlu)
# =============================================================================

_TR_BUYUK = "A-ZÇĞİÖŞÜ"
_TR_KUCUK = "a-zçğıöşü"
_TR_DIACRITIC = set("çğıöşüÇĞİÖŞÜ")
_AD_KELIME = rf"(?:[{_TR_BUYUK}][{_TR_KUCUK}]{{1,}}|[{_TR_BUYUK}]{{2,}})"
_ONEK_UNVAN = r"(?:K[ıiİI]rba[çc]|K[Iİ]RBA[ÇC]|Kaptan|KAPTAN|Deli|DEL[İI])"
_SONEK_UNVAN = r"(?:Pa[şs]a|PA[ŞS]A|Reis|RE[İI]S)"
_SONEK_EK = r"(?:(?:['’][a-zçğıöşüA-ZÇĞİÖŞÜ]+)|(?:n[ıi]n|y[ıi]|ya|yla|da|dan|la|in|i|e|te|ten|le))?"

_UNVANLI_AD_RE = re.compile(
    rf"(?<![{_TR_BUYUK}{_TR_KUCUK}0-9_])"
    rf"(?:"
    rf"(?P<bilesik>{_ONEK_UNVAN}[ \t]+{_AD_KELIME}[ \t]+{_SONEK_UNVAN}){_SONEK_EK}"
    rf"|(?P<sonek>{_AD_KELIME}[ \t]+{_SONEK_UNVAN}){_SONEK_EK}"
    rf"|(?P<onek>{_ONEK_UNVAN}[ \t]+{_AD_KELIME})(?:['’][{_TR_KUCUK}{_TR_BUYUK}]+)?"
    rf")"
    rf"(?![{_TR_BUYUK}{_TR_KUCUK}0-9_])"
)

_UNVAN_DISI_SOZCUKLER = frozenset({
    # Baglac, zamir, belirtec, sayi
    "ve", "ile", "bir", "bu", "su", "ama", "fakat", "ancak", "icin", "gibi", "daha", "cok", "her", "tum",
    "hep", "son", "ilk", "tek", "iki", "uc", "dort", "bes", "bazi", "diger", "baska", "kendi", "yeni", "eski",
    "olan", "olarak", "uzere", "gore", "sonra", "once", "simdi", "burada", "orada", "nasil", "neden", "kim",
    # Yapisal / senaryo / SK-9 plan kimligi sozcukleri
    "plan", "sahne", "perde", "bolum", "sekans", "shot", "scene", "act", "brief", "sinopsis", "senaryo",
    "ozet", "baslik", "not", "revize", "final", "taslak", "kamera", "kadraj", "aci", "olcek", "isik",
    "ses", "muzik", "efekt", "ortam", "replik", "diyalog", "durum", "kural", "yasak", "yasaklar",
    # Mekan, zaman, hava, nesne, kiyafet, cografya, eylem ve sifatlar (yanlis pozitif engeli)
    "kamara", "kabin", "kosk", "kopru", "guverte", "ambar", "rihtim", "tersane", "iskele", "liman",
    "sokak", "cadde", "kule", "kale", "saray", "konak", "ev", "oda", "salon", "koridor", "bahce", "orman",
    "dag", "dagi", "tepe", "vadi", "ada", "burun", "burnu", "korfez", "koy", "koyu",
    "cay", "cayi", "dere", "irmak", "irmagi", "nehir", "nehr", "nehri", "gol", "golu",
    "deniz", "okyanus", "dalga", "firtina", "ruzgar", "yagmur", "kar", "sis", "bulut", "simsek",
    "ates", "alev", "duman", "gece", "sabah", "aksam", "gunduz", "ogle", "safak", "alacakaranlik", "dolunay",
    "gemi", "kalyon", "tekne", "sandal", "harita", "masa", "defter", "gunluk", "kitap", "saat", "mum", "fener", "lamba",
    "sancak", "bayrak", "flama", "boru", "civi", "cekic", "top", "fitil", "kilic", "silah", "tufek", "tabanca", "hancer",
    "pusula", "durbun", "yuzuk", "muhur", "muhr", "muhru", "sandik", "bavul", "canta", "anahtar", "mektup",
    "koltuk", "taht", "ayna", "tablo", "fincan", "bardak", "kadeh", "sise", "kapi", "pencere", "merdiven",
    "direk", "yelken", "halat", "palamar", "pruva", "dumen", "capa",
    "kaftan", "palto", "sapka", "cizme", "ceket", "gomlek", "salvar", "kusak", "sarik", "kavuk", "aba", "entari", "yemeni", "pelerin", "cubbe", "maske",
    "siluet", "darbe", "iz", "izi", "sesi", "saklama",
    "golge", "goz", "gozu", "el", "eli", "ayak", "yuz", "yuzu", "yol", "yolu", "rota", "bakis", "yuruyus", "binis", "cikis", "giris",
    "kacis", "hucum", "yaklasim", "gecis", "yok", "insan", "osmanli", "turk", "genc", "yasli", "buyuk",
    "kucuk", "mumlu", "karanlik", "islak", "solgun", "tarihi", "galata", "kasimpasa", "istanbul",
    # Unvan sozcuklerinin kendisi (iki unvan yan yana isim olmadan gelmesin)
    "kaptan", "deli", "kirbac", "pasa", "reis",
})

_ONEK_MESLEK_KOKLERI = frozenset({
    "marangoz", "denizci", "balikci", "mimar", "doktor", "asker", "korsan",
    "demirci", "terzi", "bekci", "hoca", "dervis", "cocuk", "oglan", "kadin", "adam",
})
_ONEK_MESLEK_EKLER = (
    "larin", "lerin", "lara", "lere", "lari", "leri",
    "nin", "nun", "dan", "den", "tan", "ten", "yla", "yle",
    "un", "in", "da", "de", "ta", "te", "la", "le", "ya", "ye", "u", "i", "a", "e",
)
_KESMESIZ_ACIK_EKLER = ("ndan", "nden", "nin", "nun", "nın", "nün", "yla", "yle")

_KATALOG_INSAN_DESENLERI: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Miço", (r"\bmi[cç]o\w*\b", r"\bcabin\s+boy\b")),
)

_INSAN_IFADE_ANAHTARLARI: tuple[str, ...] = (
    "insan*", "kişi*", "kisi*", "adam*", "kadın*", "kadin*", "çocuk*", "cocuk*",
    "oğlan*", "oglan*", "kız*", "anne*", "baba*", "aile*", "çift*", "cift*",
    "kalabalık*", "kalabalik*", "tayfa*", "mürettebat*", "murettebat*",
    "kaptan*", "marangoz*", "miço*", "mico*", "asker*", "denizci*", "balıkçı*", "balikci*",
    "mimar*", "mühendis*", "muhendis*", "doktor*", "polis*", "şoför*", "sofor*",
    "işçi*", "isci*", "köylü*", "koylu*", "figüran*", "figuran*", "sürücü*", "surucu*",
    "yaya*", "yolcu*", "öğrenci*", "ogrenci*", "öğretmen*", "ogretmen*", "sahibi",
    "human", "humans", "person", "people", "man", "men", "woman", "women",
    "boy", "girl", "child", "children", "couple", "family", "crowd", "crew",
    "sailor", "sailors", "captain", "carpenter", "soldier", "architect", "doctor",
    "police", "driver", "owner", "cabin boy", "pasha",
)


_UNVAN_DISI_EKLER = frozenset({
    "inda", "inde", "unda", "unde", "sinda", "sinde", "sunda", "sunde",
    "sinin", "sunun", "sini", "sunu", "sina", "sine", "suna", "sune",
    "sindan", "sinden", "sundan", "sunden", "indan", "inden", "undan", "unden",
    "la", "le", "yla", "yle", "siyla", "siyle", "suyla", "suyle",
    "iyla", "iyle", "uyla", "uyle", "lari", "leri", "larin", "lerin",
    "larda", "lerde", "lardan", "lerden", "lariyla", "leriyle",
})


def _yasak_ad_parcasi_mi(kelime: str) -> bool:
    """Kelime unvanli kisi adinin isim kismi olamazsa True (plan/mekan/zaman/nesne/baglac)."""
    kat = _kimlik_ad.katla(kelime)
    if not kat:
        return True
    tok = kat[0]
    if len(tok) < 2 or tok.isdigit() or _kimlik_ad.plan_kimligi_mi(tok):
        return True
    if tok in _UNVAN_DISI_SOZCUKLER:
        return True
    for y in _UNVAN_DISI_SOZCUKLER:
        if len(y) < 3:
            continue
        if _kimlik_ad.sozcuk_es(y, tok):
            return True
        if tok.startswith(y) and tok[len(y):] in _UNVAN_DISI_EKLER:
            return True
        if len(y) >= 4 and y[-1] in ("p", "k", "t"):
            yumusak = y[:-1] + {"p": "b", "k": "g", "t": "d"}[y[-1]]
            if tok.startswith(yumusak) and (
                tok[len(yumusak):] in _kimlik_ad._EKLER or tok[len(yumusak):] in _UNVAN_DISI_EKLER
            ):
                return True
    return False


def _alt_dizi_mi(kisa: tuple[str, ...], uzun: tuple[str, ...]) -> bool:
    if not kisa or len(kisa) >= len(uzun):
        return False
    n = len(kisa)
    return any(uzun[i:i + n] == kisa for i in range(len(uzun) - n + 1))


def _diacritic_puani(metin: str) -> int:
    return sum(1 for ch in metin if ch in _TR_DIACRITIC)


def _onek_kesmesiz_ek_soy(unvan: str, isim: str) -> str:
    """Kesme isaretsiz iyelik/hal eki alan onek unvanli adi ('Deli Marangozun' -> 'Deli Marangoz') koklestirir."""
    kat = _kimlik_ad.katla(isim)
    if not kat:
        return f"{unvan} {isim}"
    tok = kat[0]
    for kok in _ONEK_MESLEK_KOKLERI:
        if tok == kok:
            return f"{unvan} {isim}"
        if tok.startswith(kok):
            ek = tok[len(kok):]
            if ek in _ONEK_MESLEK_EKLER and len(isim) > len(ek):
                return f"{unvan} {isim[:-len(ek)]}"
    isim_low = isim.lower()
    for ek in _KESMESIZ_ACIK_EKLER:
        if isim_low.endswith(ek) and len(isim) - len(ek) >= 3:
            return f"{unvan} {isim[:-len(ek)]}"
    return f"{unvan} {isim}"


def unvanli_adlari_tekillestir(adlar: list[str]) -> list[str]:
    """Unvanli ad listesini tekillestirir: bilesik ad ('Kırbaç Süleyman Reis') alt parcalarini
    ('Süleyman Reis', 'Kırbaç Süleyman') yutar; ayni onek unvanli cekimli ciftlerde ('Deli Marangoz' ~
    'Deli Marangozun') kisa koku korur; ayni katlanmis adda Turkce harfli yazimi tercih eder."""
    kayitlar: list[tuple[tuple[str, ...], str]] = []
    indeks: dict[tuple[str, ...], int] = {}
    for ham in adlar:
        ad = re.sub(r"\s+", " ", str(ham or "").strip())
        if not ad:
            continue
        kat = tuple(_kimlik_ad.katla(ad))
        if not kat:
            continue
        if kat in indeks:
            i = indeks[kat]
            if _diacritic_puani(ad) > _diacritic_puani(kayitlar[i][1]):
                kayitlar[i] = (kat, ad)
        else:
            indeks[kat] = len(kayitlar)
            kayitlar.append((kat, ad))

    sonuc: list[str] = []
    for kat, ad in kayitlar:
        if any(_alt_dizi_mi(kat, diger_kat) for diger_kat, _ in kayitlar if diger_kat != kat):
            continue
        if len(kat) == 2 and any(
            len(diger_kat) == 2
            and diger_kat != kat
            and diger_kat[0] == kat[0]
            and len(diger_kat[1]) < len(kat[1])
            and _kimlik_ad.sozcuk_es(diger_kat[1], kat[1])
            for diger_kat, _ in kayitlar
        ):
            continue
        sonuc.append(ad)
    return sonuc


def unvanli_kisi_adlari(metin: str) -> list[str]:
    """Metindeki 'X Paşa'/'X Pasa', 'X Reis', 'Deli X', 'Kaptan X', 'Kırbaç X'/'Kirbac X' ve
    bilesik ('Kırbaç Süleyman Reis', 'Kaptan Diyavol Paşa') kisi adlarini tekil olarak cikarir."""
    s = str(metin or "")
    if not s.strip():
        return []
    ham_adlar: list[str] = []
    for m in _UNVANLI_AD_RE.finditer(s):
        once = s[max(0, m.start() - 36):m.start()]
        sonra = s[m.end():m.end() + 36]
        if _OLUMSUZ_ONCE.search(once) or _OLUMSUZ_SONRA.search(sonra):
            continue
        if m.group("bilesik"):
            parca = re.sub(r"\s+", " ", m.group("bilesik").strip())
            sozcukler = parca.split()
            if len(sozcukler) != 3 or _yasak_ad_parcasi_mi(sozcukler[1]):
                continue
        elif m.group("sonek"):
            parca = re.sub(r"\s+", " ", m.group("sonek").strip())
            sozcukler = parca.split()
            if len(sozcukler) != 2 or _yasak_ad_parcasi_mi(sozcukler[0]):
                continue
        else:
            parca = re.sub(r"\s+", " ", m.group("onek").strip())
            sozcukler = parca.split()
            if len(sozcukler) != 2 or _yasak_ad_parcasi_mi(sozcukler[1]):
                continue
            parca = _onek_kesmesiz_ek_soy(sozcukler[0], sozcukler[1])
        ham_adlar.append(parca)
    return unvanli_adlari_tekillestir(ham_adlar)


def _plan_satir_metinleri(shots: Any) -> list[str]:
    parcalar: list[str] = []
    for s in shots or []:
        if not isinstance(s, dict) or sablon_plan_mi(s):
            continue
        satir = " ".join(
            str(s.get(k) or "").strip()
            for k in ("kaynak_satir", "purpose", "notes_tr", "action", "start_state", "end_state")
            if str(s.get(k) or "").strip()
        )
        if satir:
            parcalar.append(satir)
    return parcalar


def _senaryo_satir_metinleri(senaryo: Any) -> list[str]:
    if not isinstance(senaryo, dict):
        return []
    parcalar: list[str] = []
    for sc in senaryo.get("sahneler") or []:
        if not isinstance(sc, dict):
            continue
        satir = " ".join(
            str(sc.get(k) or "").strip()
            for k in ("baslik", "ozet", "olay", "aksiyon", "gorsel", "metin", "kaynak_satir")
            if str(sc.get(k) or "").strip()
        )
        if satir:
            parcalar.append(satir)
    return parcalar


def _brief_insansiz_mi(brief_md: str) -> bool:
    """Brief genelinde veya Yasaklar bolumunde (tekil plan satiri disinda) insan yasagi varsa True."""
    if not str(brief_md or "").strip():
        return False
    yasak_bolum = False
    for raw in str(brief_md).splitlines():
        satir = raw.strip()
        if not satir:
            continue
        if _BRIEF_YASAK_BASLIK_RE.match(satir):
            yasak_bolum = True
            continue
        if yasak_bolum:
            if satir.startswith("#") or (re.match(r"^[-*•]\s*[^:]+:", satir) and not _BRIEF_YASAK_SATIR_RE.match(satir)):
                yasak_bolum = False
            elif _BRIEF_INSAN_YASAK_DEGER_RE.search(satir):
                return True
        m_y = _BRIEF_YASAK_SATIR_RE.match(satir)
        if m_y:
            if _BRIEF_INSAN_YASAK_DEGER_RE.search(m_y.group(1)):
                return True
            continue
        if not _ACIK_PLAN_SATIR_RE.match(satir) and _INSAN_YOK_RE.search(satir):
            return True
    return False


def _anlatim_satirlarini_ayir(anlatim: str) -> tuple[list[tuple[str, dict[str, Any]]], list[str]]:
    """anlatim metnini (plan_satirlari, genel_satirlar) olarak ayirir."""
    satirlar = str(anlatim or "").splitlines()
    numarali_sayisi = sum(1 for r in satirlar if _NUMARALI_SATIR_RE.match(r.strip()))
    plan_satirlari: list[tuple[str, dict[str, Any]]] = []
    genel_satirlar: list[str] = []
    aktif_baslik: dict[str, Any] | None = None
    for raw in satirlar:
        satir = raw.strip()
        if not satir:
            aktif_baslik = None
            continue
        m_acik = _ACIK_PLAN_SATIR_RE.match(satir)
        if m_acik:
            shot_ids = _SHOT_ID_RE.findall(satir)
            etiket = (m_acik.group("etiket") or m_acik.group("etiket_sonra") or ("shot_id" if m_acik.group("shot_id") else "")).lower()
            sira_raw = m_acik.group("sira") or m_acik.group("sira_once")
            sira = int(sira_raw) if sira_raw and sira_raw.isdigit() else None
            bilgi = {"shot_ids": shot_ids, "etiket": etiket, "sira": sira}
            plan_satirlari.append((satir, bilgi))
            aktif_baslik = bilgi if (satir.startswith("#") or (len(satir) <= 32 and satir.endswith(":"))) else None
            continue
        m_num = _NUMARALI_SATIR_RE.match(satir)
        if m_num and (numarali_sayisi >= 2 or _SHOT_ID_RE.search(satir)):
            bilgi = {"shot_ids": _SHOT_ID_RE.findall(satir), "etiket": "numara", "sira": int(m_num.group("sira"))}
            plan_satirlari.append((satir, bilgi))
            aktif_baslik = None
            continue
        if aktif_baslik is not None and not satir.startswith("#"):
            plan_satirlari.append((satir, aktif_baslik))
            continue
        aktif_baslik = None
        genel_satirlar.append(satir)
    return plan_satirlari, genel_satirlar


def _shot_metni(shot: dict[str, Any]) -> str:
    return " ".join(
        str(shot.get(k) or "").strip()
        for k in ("kaynak_satir", "purpose", "notes_tr", "action", "start_state", "end_state")
        if str(shot.get(k) or "").strip()
    )


def film_insansiz_mi(
    brief_md: str = "",
    anlatim: str = "",
    shots: Any = None,
    oneri: Any = None,
) -> bool:
    """Film geneli insansizsa True; tekil plan satirindaki 'İnsan yok' icin False dondurur.

    Film geneli insansiz:
    - brief_md genel/Yasaklar bolumunde (tekil plan satiri disinda) insan yasagi varsa, VEYA
    - anlatim icinde plan-ozel olmayan (global) bir satirda _INSAN_YOK_RE eslesiyor VE
      baska planlarda/cumlelerde olumlu insan karakter gecmiyorsa.
    """
    if _brief_insansiz_mi(brief_md):
        return True
    plan_satirlari, genel_satirlar = _anlatim_satirlarini_ayir(anlatim)
    if not any(_INSAN_YOK_RE.search(s) for s in genel_satirlar):
        return False
    diger_metinler: list[str] = []
    for s, _ in plan_satirlari:
        if not _INSAN_YOK_RE.search(s):
            diger_metinler.append(s)
    for s in genel_satirlar:
        for cumle in _CUMLE_BOL_RE.split(s):
            c = cumle.strip()
            if c and not _INSAN_YOK_RE.search(c):
                diger_metinler.append(c)
    for sh in shots or []:
        if not isinstance(sh, dict) or sablon_plan_mi(sh):
            continue
        if sh.get("insan_yok") or "no people" in str(sh.get("kacinilacaklar_en") or "").lower():
            continue
        sh_m = _shot_metni(sh)
        if sh_m and not _INSAN_YOK_RE.search(sh_m):
            diger_metinler.append(sh_m)
    diger_tum = "\n".join(diger_metinler)
    if diger_tum.strip() and metinde_insan_geciyor_mu(diger_tum):
        return False
    if diger_tum.strip() and isinstance(oneri, dict):
        diger_kat = set(_kimlik_ad.katla(diger_tum))
        kt = oneri.get("karakter_turleri") if isinstance(oneri.get("karakter_turleri"), dict) else {}
        tr_kar = (
            (oneri.get("tr_etiketler") or {}).get("characters") or {}
            if isinstance(oneri.get("tr_etiketler"), dict)
            else {}
        )
        for oid, tarif in (oneri.get("characters") or {}).items():
            if str(oid) == "giant":
                continue
            tur = kt.get(oid) or _karakter.karakter_turu(tarif)
            if tur != "insan":
                continue
            ad_tok = [t for t in _kimlik_ad.katla(f"{oid} {tr_kar.get(oid, '')}") if len(t) >= 3]
            if ad_tok and any(t in diger_kat for t in ad_tok):
                return False
    return True


def insansiz_plan_kimlikleri(
    anlatim: str = "",
    shots: Any = None,
    plan_idleri: Any = None,
) -> set[str]:
    """Anlatimdaki tekil plan satirlari veya shot metinlerinden yalnizca o plan icin
    'insan yok' / 'no people' belirtilen plan kimliklerini dondurur."""
    sirali_idler: list[str] = []
    for sh in shots or []:
        if not isinstance(sh, dict) or sablon_plan_mi(sh):
            continue
        sid = str(sh.get("id") or "").strip()
        if sid and sid not in sirali_idler:
            sirali_idler.append(sid)
    if plan_idleri:
        ek_idler = list(plan_idleri) if isinstance(plan_idleri, (list, tuple)) else sorted(str(x) for x in plan_idleri if x)
        for pid in ek_idler:
            ps = str(pid).strip()
            if ps and ps not in sirali_idler:
                sirali_idler.append(ps)
    id_norm_map = {sid.lower(): sid for sid in sirali_idler}

    bulunan: set[str] = set()
    for sh in shots or []:
        if not isinstance(sh, dict) or sablon_plan_mi(sh):
            continue
        sid = str(sh.get("id") or "").strip()
        if not sid:
            continue
        if (
            sh.get("insan_yok") is True
            or "no people" in str(sh.get("kacinilacaklar_en") or "").lower()
            or _INSAN_YOK_RE.search(_shot_metni(sh))
        ):
            bulunan.add(sid)

    plan_satirlari, _ = _anlatim_satirlarini_ayir(anlatim)
    for satir, bilgi in plan_satirlari:
        if not _INSAN_YOK_RE.search(satir):
            continue
        eslesti = False
        for raw_sid in bilgi.get("shot_ids") or []:
            key = str(raw_sid).strip().lower()
            if key in id_norm_map:
                bulunan.add(id_norm_map[key])
                eslesti = True
            elif not sirali_idler:
                bulunan.add(str(raw_sid).strip())
                eslesti = True
        if eslesti:
            continue
        sira = bilgi.get("sira")
        if not isinstance(sira, int) or sira < 1:
            continue
        etiket = str(bilgi.get("etiket") or "").lower()
        for aday in (f"plan_{sira}", f"plan {sira}", f"shot_{sira}", f"sh{sira:02d}"):
            if aday in id_norm_map:
                bulunan.add(id_norm_map[aday])
                eslesti = True
                break
        if eslesti:
            continue
        if etiket in ("sahne", "scene"):
            onekler = (f"sc{sira:02d}_", f"sc{sira}_")
            eslesen_sc = [sid for sid in sirali_idler if sid.lower().startswith(onekler)]
            if eslesen_sc:
                bulunan.update(eslesen_sc)
                continue
        if sira <= len(sirali_idler):
            bulunan.add(sirali_idler[sira - 1])
        elif not sirali_idler:
            bulunan.add(f"Plan {sira}")
    return bulunan


def hikayedeki_kisi_adlari(
    anlatim: str = "",
    brief_md: str = "",
    shots: Any = None,
    senaryo: Any = None,
) -> list[str]:
    """Brief/anlatim film geneli insani yasaklamiyorsa anlatim/plan/senaryoda adi gecen unvanli ve katalog kisilerini dondurur."""
    if film_insansiz_mi(brief_md=brief_md, anlatim=anlatim, shots=shots):
        return []
    parcalar = [
        str(anlatim or ""),
        *_senaryo_satir_metinleri(senaryo),
        *_plan_satir_metinleri(shots),
        str(brief_md or ""),
    ]
    tum = "\n".join(p for p in parcalar if p.strip())
    if not tum.strip():
        return []
    bulunan = unvanli_kisi_adlari(tum)
    mevcut_kat = {tuple(_kimlik_ad.katla(a)) for a in bulunan}
    for tr_ad, desenler in _KATALOG_INSAN_DESENLERI:
        kat = tuple(_kimlik_ad.katla(tr_ad))
        if kat in mevcut_kat:
            continue
        if any(
            not _OLUMSUZ_ONCE.search(tum[max(0, m.start() - 36):m.start()])
            and not _OLUMSUZ_SONRA.search(tum[m.end():m.end() + 36])
            for d in desenler
            for m in re.finditer(d, tum, flags=re.IGNORECASE)
        ):
            mevcut_kat.add(kat)
            bulunan.append(tr_ad)
    return bulunan


def metinde_insan_geciyor_mu(metin: str) -> bool:
    """Metinde (olumsuzlanmamis) unvanli kisi adi veya insan/rol ifadesi geciyorsa True."""
    s = _INSAN_YOK_RE.sub(" ", str(metin or ""))
    if not s.strip():
        return False
    if unvanli_kisi_adlari(s):
        return True
    return any(_olumlu_geciyor_mu(k, s) for k in _INSAN_IFADE_ANAHTARLARI)
