#!/usr/bin/env python3
"""sinema-studyo tarif defteri (2.6.0): plan turune gore soru, Ingilizce istem kaliplari ve kesilemez pencere.

Icerik references/tarifler.json'dadir. Kart (`_niyet`) bu modulde plan alanlarina cevrilir.
`plana_uygula` girdiyi degistirmez; dolu ve `niyet_urettigi` listesinde olmayan alan yonetmenindir.
"""
import copy
import functools
import re
from pathlib import Path

import _kamera
import _ortak

TARIF_YOLU = Path(__file__).resolve().parent.parent / "references" / "tarifler.json"

# (plan alani, tarif kalibi anahtari)
_PLAN_ALANLARI = (
    ("action", "eylem_kalip"),
    ("start_state", "baslangic_kalip"),
    ("end_prompt", "bitis_kalip"),
)

# Kamera hareketi es anlam gruplari (kucuk harfli kokler); `_gramer` bir planin `move` metninde bunlari sayar.
# Kaynak: references/kamera-hareketleri.json (`kok_gruplari`); ilk dokuz grup 2.6'daki sirayla durur.
KAMERA_HAREKETLERI = _kamera.kok_gruplari()
# Adinda iki kok gecen ama tek hareket olan terimler (dolly zoom): tek grup sayilir.
BILESIK_HAREKETLER = _kamera.bilesik()


class _Bos(dict):
    """format_map icin: eksik en anahtari bos dize olur."""

    def __missing__(self, anahtar):
        return ""


@functools.lru_cache(maxsize=1)
def _defter():
    return _ortak.json_oku(TARIF_YOLU)


def tarif(plan_turu):
    """Plan turunun tarifi (kopya). Bilinmeyen tur fatal hata."""
    defter = _defter()
    if plan_turu not in defter:
        _ortak.hata(f"tarif yok: {plan_turu!r}")
    return copy.deepcopy(defter[plan_turu])


def tur_var_mi(plan_turu):
    """Plan turu tarif defterinde var mi (bilinmeyen turde `tarif` cikar; once bunu sor)."""
    return plan_turu in _defter()


def eksik_soru(kart):
    """Tarifin zorunlu alani bossa tarifin sabit sorusu, yoksa ''. Bilinmeyen tur de bir sorudur (cikis yok)."""
    if not tur_var_mi(kart.get("plan_turu")):
        return (f"plan turu taninmiyor: {kart.get('plan_turu')!r}. Bu plan hangisi: "
                f"{', '.join(_defter())}? ('niyet duzelt' ile yaz)")
    t = tarif(kart.get("plan_turu"))
    if any(not str(kart.get(alan, "")).strip() for alan in t["zorunlu"]):
        return t["soru"]
    return ""


def _secmeli(kalip, en):
    """`[ ... {x} ...]` parcasi, icindeki her anahtar doluysa kalir (koseli parantezsiz), yoksa duser."""
    def tut(m):
        dolu = all(str(en.get(k, "")).strip() for k in re.findall(r"{(\w+)}", m.group(1)))
        return m.group(1) if dolu else ""
    return re.sub(r"\[([^\[\]]*)\]", tut, kalip)


def _doldur(kalip, en):
    kalip = _secmeli(kalip, en)
    metin = kalip.format_map(_Bos({k: v for k, v in en.items() if isinstance(v, str)}))
    metin = re.sub(r"\s+", " ", metin).strip()
    return re.sub(r"\s+([,.;])", r"\1", metin)


# plan_turu -> varsayilan kamera hizalamasi (taslak/celisen kamera degerlerini duzeltmek icin)
_TUR_KAMERA = {
    "duragan": ("Medium shot", "eye level", "locked-off static frame"),
    "takip": ("Medium shot", "eye level", "tracking shot, truck alongside the subject"),
    "yaklasma": ("Medium close-up", "eye level", "slow dolly in"),
    "acilis": ("Wide shot", "low angle", "slow tilt up reveal"),
    "darbe": ("Close-up", "low angle", "locked-off close-up on the point of impact"),
    "zirve": ("Medium close-up", "low angle", "slow dolly in toward the peak"),
    "kalabalik": ("Wide shot", "high angle", "slow orbit around the crowd"),
}
_KAMERA_CELISKI = {
    "duragan": re.compile(r"\b(dolly|push|pull|track|truck|handheld|sway|drift|orbit|pan|crane|zoom)\b", re.I),
    "yaklasma": re.compile(r"\b(dolly out|pull back|pull out|static|locked[- ]?off)\b", re.I),
    "takip": re.compile(r"\b(static|locked[- ]?off|dolly out|pull back)\b", re.I),
    "darbe": re.compile(r"\b(dolly out|pull back|drift)\b", re.I),
}


def _kamera_celisir_mi(plan_turu, move):
    desen = _KAMERA_CELISKI.get(plan_turu)
    return bool(desen and desen.search(str(move or "")))


def _gorsel_zenginlestir(start_state, en):
    """`en` icindeki somut gorsel alanlari (staging, gaze_direction, lighting, relative_scale) tekrar etmeden `start_state`'e ekler."""
    parcalar = [start_state] if start_state else []
    mevcut = start_state.lower()
    for anahtar in ("staging", "gaze_direction", "relative_scale", "lighting"):
        deger = str(en.get(anahtar) or "").strip().rstrip(".")
        if deger and deger.lower() not in mevcut:
            parcalar.append(deger)
            mevcut += " " + deger.lower()
    return ". ".join(p.rstrip(".") for p in parcalar if p) if parcalar else ""


def _uretilenler(t, kart):
    """Kartin `en` karsiliklarindan uretilen plan alanlari; bos cikan alan atlanir."""
    en = kart.get("en") or {}
    uretilen = {}
    for alan, anahtar in _PLAN_ALANLARI:
        if alan == "end_prompt" and not t["iki_kare"]:
            continue
        if not any(en.get(k) for k in re.findall(r"{(\w+)}", t[anahtar]) if k != "hedef"):
            continue
        metin = _doldur(t[anahtar], en)
        if metin:
            uretilen[alan] = metin
    if uretilen.get("start_state") or any(str(en.get(k) or "").strip() for k in ("staging", "gaze_direction", "relative_scale", "lighting")):
        zengin = _gorsel_zenginlestir(uretilen.get("start_state", ""), en)
        if zengin:
            uretilen["start_state"] = zengin
    if str(en.get("ses", "")).strip():
        uretilen["audio"] = en["ses"].strip()
    for plan_alani, en_alani in (("size", "camera_size"), ("angle", "camera_angle"), ("move", "camera_move")):
        if str(en.get(en_alani, "")).strip():
            uretilen[plan_alani] = str(en[en_alani]).strip()
    return uretilen


def plana_uygula(shot, kart):
    """Karti plana uygular; YENI plan doner. Doldurulan alanlar `niyet_urettigi` listesindedir.
    Kartin onceden urettigi ama yeni tarifin uretmedigi alan silinir (tur/hedef duzeltmesi); yonetmenin alani kalir.
    Taslak/celisen kamera alanlari plan_turu ile hizalanir."""
    yeni = copy.deepcopy(shot)
    onceki = list(yeni.get("niyet_urettigi", []))
    plan_turu = kart["plan_turu"]
    uretilen = _uretilenler(tarif(plan_turu), kart)
    taslak_kamera = bool(yeni.get("taslak") or yeni.get("kamera_kaynak") == "taslak")
    vars_size, vars_angle, vars_move = _TUR_KAMERA.get(plan_turu, ("", "", ""))
    if taslak_kamera or _kamera_celisir_mi(plan_turu, yeni.get("move")):
        if "size" not in uretilen and vars_size and (taslak_kamera or not str(yeni.get("size", "")).strip()):
            uretilen["size"] = vars_size
        if "angle" not in uretilen and vars_angle and (taslak_kamera or not str(yeni.get("angle", "")).strip()):
            uretilen["angle"] = vars_angle
        if "move" not in uretilen and vars_move and (taslak_kamera or _kamera_celisir_mi(plan_turu, yeni.get("move"))):
            uretilen["move"] = vars_move
    for alan in [a for a in onceki if a not in uretilen]:
        yeni.pop(alan, None)
        onceki.remove(alan)
    for alan, metin in uretilen.items():
        kamera_ezilebilir = alan in ("size", "angle", "move") and (
            taslak_kamera or (alan == "move" and _kamera_celisir_mi(plan_turu, yeni.get("move")))
        )
        if str(yeni.get(alan, "")).strip() and alan not in onceki and not kamera_ezilebilir:
            continue
        yeni[alan] = metin
        if alan not in onceki:
            onceki.append(alan)
    yeni["niyet_urettigi"] = onceki
    return yeni


def kesilemez_penceresi(kart):
    """Kesilemez kartin an cevresindeki (bas, bit) saniye penceresi; an ya da pencere yoksa None."""
    if not tur_var_mi(kart.get("plan_turu")):
        return None
    sn = (kart.get("an") or {}).get("sn")
    pencere = tarif(kart["plan_turu"])["pencere_sn"]
    if not kart.get("kesilemez") or isinstance(sn, bool) or not isinstance(sn, (int, float)) or not pencere:
        return None
    return (round(max(0.0, sn - pencere), 3), round(sn + pencere, 3))


YER_TUTUCU_START = frozenset({
    "establish the place and the scale",
    "establish the scene",
    "establishing shot",
    "the scene",
    "none",
    "n/a",
})

_TUR_BELIRLE = (
    ("darbe", re.compile(r"\b(sald[iı]r|vuru[sş]|vurur|[cç]arp|patla|at[iı]l|s[iı][cç]ra|yakala|impact|strike|crash|slam|pounce|attack)\w*", re.I)),
    ("zirve", re.compile(r"\b(zirve|doruk|patlama|climax|finale|showdown)\w*", re.I)),
    ("takip", re.compile(r"\b(kovala|ko[sş]|ka[cç]|takip|pe[sş]inden|chase|pursuit|flee|run|track|race|speeding)\w*", re.I)),
    ("acilis", re.compile(r"\b(belir|ortaya\s+[cç][iı]k|sisten|karanl[iı]ktan|reveal|emerge|tilt\s+up)\w*", re.I)),
    ("yaklasma", re.compile(r"\b(yak[iı]n|y[uü]z[uü]|g[oö]z[uü]|bak[iı][sş]|f[iı]s[iı]lt|d[oö]n[uü][sş]|close|face|eye|whisper|transform|dolly\s+in|push)\w*", re.I)),
    ("kalabalik", re.compile(r"\b(kalabal[iı]k|s[uü]r[uü]|tayfa|crowd|swarm|fleet)\w*", re.I)),
)
_TUR_EYLEM_EN = {
    "duragan": "holds steady in the scene",
    "takip": "moves rapidly through the environment",
    "yaklasma": "holds tense focus as tension builds",
    "acilis": "emerges clearly into view",
    "darbe": "collides with sudden force",
    "zirve": "reaches the decisive dramatic climax",
    "kalabalik": "moves together with offset energy",
}


def yer_tutucu_mu(metin):
    """start_state/baslangic bos ya da jenerik sablon yer tutucusuysa True."""
    s = str(metin or "").strip().lower().rstrip(".")
    return not s or s in YER_TUTUCU_START


def _kimlik_tarifleri(cont, grup, idler):
    kayitlar = (cont or {}).get(grup) or {}
    out = []
    for oid in idler or []:
        t = _ortak.sureklilik_tarifi(kayitlar.get(oid)) if oid in kayitlar else ""
        t = t.strip().rstrip(".")
        out.append(t if t else str(oid).replace("_", " "))
    return [x for x in out if x]


def _plan_turu_tahmin(metin, move=""):
    birlesik = f"{metin} {move}"
    for tur, desen in _TUR_BELIRLE:
        if desen.search(birlesik):
            return tur
    return "duragan"


def varsayilan_niyet_karti(shot, sahne=None, cont=None, soz=""):
    """Sahne + continuity verisinden deterministik, gecerli ve somut bir niyet karti kurar (asla bos/yer tutucu birakmaz)."""
    shot = shot or {}
    sahne = sahne or {}
    cont = cont or {}
    ham_soz = (
        str(soz or "").strip()
        or str(shot.get("notes_tr") or "").strip()
        or str(sahne.get("olay") or "").strip()
        or str(sahne.get("ozet") or "").strip()
        or str(sahne.get("baslik") or "").strip()
        or str(shot.get("purpose") or "").strip()
        or str(shot.get("id") or "Sahne plani")
    )
    tur = _plan_turu_tahmin(f"{ham_soz} {sahne.get('baslik', '')}", shot.get("move", ""))
    size, angle, move = _TUR_KAMERA.get(tur, ("Medium shot", "eye level", "locked-off static frame"))
    size = str(shot.get("size") or size).strip()
    angle = str(shot.get("angle") or angle).strip()
    move = str(shot.get("move") or move).strip()
    if _kamera_celisir_mi(tur, move):
        move = _TUR_KAMERA[tur][2]

    chars = _kimlik_tarifleri(cont, "characters", shot.get("characters") or sahne.get("karakterler") or [])
    props = _kimlik_tarifleri(cont, "objects", shot.get("props") or sahne.get("nesneler") or [])
    loc_id = shot.get("location") or sahne.get("mekan") or ""
    loc_t = (_kimlik_tarifleri(cont, "locations", [loc_id]) or ["detailed cinematic environment"])[0]
    time_id = shot.get("time") or sahne.get("saat") or ""
    time_t = (_kimlik_tarifleri(cont, "time_of_day", [time_id]) or [""])[0]

    ozneler = chars + props
    ozne_en = ozneler[0] if ozneler else loc_t
    hedef_en = ozneler[1] if len(ozneler) > 1 else ""
    eylem_en = _TUR_EYLEM_EN.get(tur, "holds steady in the scene")

    # 25+ kelimelik somut acilis sahnelemesi (asla "establish the place and the scale" ya da 2 kelimelik stub degil)
    ozne_blok = ", ".join(ozneler[:3]) if ozneler else f"the open expanse of {loc_t}"
    zaman_blok = f" under {time_t} lighting and atmosphere" if time_t else " with natural directional lighting and realistic depth"
    hedef_blok = f", positioned in clear spatial tension with {hedef_en}" if hedef_en else ""
    baslangic_en = (
        f"{size} from {angle} capturing {ozne_blok} positioned clearly inside {loc_t}{hedef_blok}{zaman_blok}, "
        f"with grounded physical scale, crisp foreground-to-background separation and authentic environmental textures"
    )
    bitis_en = (
        f"{size} closing beat as {ozne_en} completes the motion inside {loc_t}{zaman_blok}"
        if tarif(tur)["iki_kare"] else ""
    )

    ses_tr = str(shot.get("audio_tr") or "").strip()
    if not ses_tr and isinstance(sahne.get("ses"), dict):
        ses_tr = ", ".join(v for v in (sahne["ses"].get("efekt"), sahne["ses"].get("ortam")) if v)
    if tur == "darbe" and not ses_tr:
        ses_tr = "sert fiziksel temas sesi"
    ses_en = "impact sound and environmental ambience" if tur == "darbe" else ""

    asil_an_tr = "" if tur == "duragan" else ham_soz[:160]
    baslangic_tr = ham_soz[:160]
    bitis_tr = f"Son kare: {ham_soz[:140]}" if tarif(tur)["iki_kare"] else ""
    kamera_fikri = f"{size}, {angle}, {move}"

    kart = {
        "soz": ham_soz,
        "ne": ham_soz[:160],
        "plan_turu": tur,
        "asil_an": asil_an_tr,
        "baslangic": baslangic_tr,
        "bitis": bitis_tr,
        "ses_olayi": ses_tr,
        "kesilemez": tur in ("darbe", "zirve"),
        "kamera_fikri": kamera_fikri,
        "durum": "tamam",
        "en": {
            "ozne": ozne_en,
            "hedef": hedef_en,
            "eylem": eylem_en,
            "baslangic": baslangic_en,
            "bitis": bitis_en,
            "ses": ses_en,
            "staging": f"{ozne_blok} grounded within {loc_t}",
            "lighting": time_t or "natural directional cinematic lighting",
            "camera_size": size,
            "camera_angle": angle,
            "camera_move": move,
        },
        "kaynak": {a: "taslak" for a in ("plan_turu", "asil_an", "baslangic", "bitis", "ses_olayi", "kesilemez")},
        "duzeltmeler": [],
    }
    return kart
