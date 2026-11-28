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
