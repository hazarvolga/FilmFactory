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
    if str(en.get("ses", "")).strip():
        uretilen["audio"] = en["ses"].strip()
    return uretilen


def plana_uygula(shot, kart):
    """Karti plana uygular; YENI plan doner. Doldurulan alanlar `niyet_urettigi` listesindedir.
    Kartin onceden urettigi ama yeni tarifin uretmedigi alan silinir (tur/hedef duzeltmesi); yonetmenin alani kalir."""
    yeni = copy.deepcopy(shot)
    onceki = list(yeni.get("niyet_urettigi", []))
    uretilen = _uretilenler(tarif(kart["plan_turu"]), kart)
    for alan in [a for a in onceki if a not in uretilen]:
        yeni.pop(alan, None)
        onceki.remove(alan)
    for alan, metin in uretilen.items():
        if str(yeni.get(alan, "")).strip() and alan not in onceki:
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
