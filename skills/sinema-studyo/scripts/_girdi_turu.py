"""Anlatim girdi turu tanima: fikir | sinopsis | plan_listesi | tam_senaryo (modelsiz, kural tabanli).

plan_listesi : '12. sc03_sh01 (Revize) · Baslik: aciklama' biciminde >= 3 pik satiri (_senaryo.PIK).
tam_senaryo  : >= 3 slugline (INT./EXT./IC./DIS./SAHNE n).
sinopsis     : yapisiz, uzun duz metin (>= 120 kelime).
fikir        : geri kalan her sey (bir cumle, bir paragraf, kisa not).
"""
import datetime as dt
import re
from pathlib import Path

import _ortak
import _plan_ice
import _senaryo

TURLER = ("fikir", "sinopsis", "plan_listesi", "tam_senaryo")
ESIK_PIK = 3
ESIK_SLUGLINE = 3
ESIK_SINOPSIS_KELIME = 120
KIMLIK = re.compile(r"\bsc\d+_sh\w+", re.IGNORECASE)
SLUGLINE = re.compile(
    r"^\s*(?:\d+[.)]\s*)?(?:(?:INT|EXT|IC|İÇ|DIS|DIŞ|I/E)\.|(?:INT|EXT)\./(?:EXT|INT)\.|SAHNE\s+\d+)",
    re.IGNORECASE,
)
MADDE = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")


def _satir_say(metin, desen):
    return sum(1 for s in metin.splitlines() if desen.match(s))


def _pik_satir_say(metin):
    """Kimlikli pik satirlari, zaman damgali satirlar veya numarali 'N. Baslik: aciklama' satirlari (slugline haric)."""
    toplam = 0
    for s in metin.splitlines():
        if SLUGLINE.match(s):
            continue
        if _senaryo.PIK.match(s) or _senaryo.PIK_ZAMAN.match(s) or _senaryo.PIK_NUMARA.match(s):
            toplam += 1
    return toplam


def girdi_turu(metin):
    """Metni siniflandirir: {"tur": ..., "kanit": {"kelime", "pik_satir", "kimlikli", "slugline"}}."""
    metin = str(metin or "")
    kanit = {
        "kelime": len(metin.split()),
        "pik_satir": _pik_satir_say(metin),
        "kimlikli": sum(1 for s in metin.splitlines() if KIMLIK.search(s)),
        "slugline": _satir_say(metin, SLUGLINE),
    }
    if kanit["pik_satir"] >= ESIK_PIK or kanit["kimlikli"] >= ESIK_PIK:
        tur = "plan_listesi"
    elif kanit["slugline"] >= ESIK_SLUGLINE:
        tur = "tam_senaryo"
    elif kanit["kelime"] >= ESIK_SINOPSIS_KELIME and _satir_say(metin, MADDE) < 3:
        tur = "sinopsis"
    else:
        tur = "fikir"
    return {"tur": tur, "kanit": kanit}


def _anlatim(film):
    p = Path(film) / "00_brief" / "anlatim.md"
    return p.read_text(encoding="utf-8") if p.exists() else ""


def kaydet(film, tur=None):
    """Anlatim turunu hikaye.json'a (kilit altinda) yazar; tur verilmezse algilar ve otomatik=True olur."""
    alg = girdi_turu(_anlatim(film))
    kayit = {"tur": tur or alg["tur"], "otomatik": tur is None, "kanit": alg["kanit"],
             "zaman": dt.datetime.now().isoformat(timespec="seconds")}
    _ortak.json_guncelle(Path(film) / "02_senaryo" / "hikaye.json", lambda st: {**st, "anlatim_tur": kayit}, {})
    return {"tur": kayit["tur"], "otomatik": kayit["otomatik"], "kanit": kayit["kanit"]}


def taze_zincirde_kaydet(film):
    """F6 sonrasi tuzak: tur kaydi olmayan ESKI anlatimli filmde, zincir hala tazeyse (onayli sinopsis ve sahne yok) ve algi
    plan_listesi/tam_senaryo + ayristirilabilir plan satiri veriyorsa turu otomatik=True yazar. Kayitli turun, ilerlemis zincirin
    uzerine asla yazmaz. -> yazilan kayit ya da None."""
    film = Path(film)
    hikaye = _ortak.json_oku(film / "02_senaryo" / "hikaye.json", {}) or {}
    if isinstance(hikaye.get("anlatim_tur"), dict) and hikaye["anlatim_tur"].get("tur") in TURLER:
        return None
    sin = hikaye.get("sinopsis") if isinstance(hikaye.get("sinopsis"), dict) else {}
    if sin.get("durum") == "onayli":
        return None
    sen = _ortak.json_oku(film / "02_senaryo" / "senaryo.json", {}) or {}
    if sen.get("sahneler"):
        return None
    metin = _anlatim(film)
    if girdi_turu(metin)["tur"] not in ("plan_listesi", "tam_senaryo") or not _plan_ice.satirlari_ayir(metin)[0]:
        return None
    return kaydet(film)
