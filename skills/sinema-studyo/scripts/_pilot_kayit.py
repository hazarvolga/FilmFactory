"""Pilot kaydi: film kokunde pilot.json (oto.json'a dokunmaz). Olaylar saftir, girdiyi degistirmez."""
import copy
import json
from datetime import datetime, timezone
from pathlib import Path

import _adim_durumu
import _kuyruk
import _ortak

DOSYA = "pilot.json"
VARSAYILAN = {"durum": "bosta", "adim": None, "karar": None, "is": None, "sor": [], "gecmis": [], "uyarilar": [],
              "teslim": None, "son_hata": None, "bekleyen_geri_sar": None, "bekleme_nedeni": None, "guncelleme": None,
              "yurutucu_pid": None}
KAYNAKLAR = ("yonetmen", "otomatik")
_DURUM_OLAYLARI = {"basla": "calisiyor", "devam": "calisiyor", "duraklat": "duraklatildi", "durdur": "bosta"}


def _simdi():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def oku(film):
    """pilot.json; dosya yok ya da bozuksa VARSAYILAN kopyasi."""
    try:
        veri = json.loads((Path(film) / DOSYA).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return copy.deepcopy(VARSAYILAN)
    if not isinstance(veri, dict):
        return copy.deepcopy(VARSAYILAN)
    return {**copy.deepcopy(VARSAYILAN), **veri}


def yaz(film, kayit):
    """Guncelleme damgali yeni kaydi yazar ve dondurur."""
    yeni = {**copy.deepcopy(kayit), "guncelleme": _simdi()}
    _ortak.json_yaz(Path(film) / DOSYA, yeni)
    return yeni


def karar_ekle(kayit, adim, ad, soz, kaynak):
    if kaynak not in KAYNAKLAR:
        raise ValueError(f"gecersiz karar kaynagi: {kaynak}")
    giris = {"adim": adim, "ad": ad, "soz": soz, "kaynak": kaynak, "zaman": _simdi()}
    yeni = copy.deepcopy(kayit)
    return {**yeni, "gecmis": [*yeni.get("gecmis", []), giris]}


def uyari_ekle(kayit, adim, metin):
    yeni = copy.deepcopy(kayit)
    return {**yeni, "uyarilar": [*yeni.get("uyarilar", []), {"adim": adim, "metin": metin}]}


def _ekran_haritasi():
    return {a["id"]: a.get("no") for a in _adim_durumu.tanim()["adimlar"]}


def _geri_sar(kayit, adim, sira, ekran: dict[str, int] | None = None):
    if adim not in sira:
        raise ValueError(f"bilinmeyen adim: {adim}")
    ekran = _ekran_haritasi() if ekran is None else ekran
    hedef = sira.index(adim)
    sonrasi = {a for a in sira if sira.index(a) >= hedef}
    # yalniz hedeften sonra yeniden kosulacak adimlar; karar_a/k1/k2/k3 ekransizdir (R5), teslim durusu teslim=None'dan gelir
    ayni = [a for a in (*_kuyruk.SECIM_ADIMLARI, *_kuyruk.OTOMATIK_KARARLAR)
            if a in sira and sira.index(a) >= hedef and ekran.get(adim) is not None and ekran.get(a) == ekran.get(adim)]
    yeni = copy.deepcopy(kayit)
    mevcut_sor = [s for s in yeni.get("sor", []) if s not in sonrasi]
    sor = [*mevcut_sor, *[a for a in ayni if a not in mevcut_sor]]
    teslim_siler = "k3" in sira and hedef <= sira.index("k3")
    return {**yeni, "durum": "calisiyor", "sor": sor,
            "gecmis": [x for x in yeni.get("gecmis", []) if x.get("adim") not in sonrasi],
            "uyarilar": [x for x in yeni.get("uyarilar", []) if x.get("adim") not in sonrasi],
            "teslim": None if teslim_siler else yeni.get("teslim")}


def olay(kayit, ad, veri, sira, ekran: dict[str, int] | None = None):
    """basla/devam/duraklat/durdur/geri_sar; bilinmeyen olay ya da adim ValueError."""
    if ad in _DURUM_OLAYLARI:
        return {**copy.deepcopy(kayit), "durum": _DURUM_OLAYLARI[ad]}
    if ad == "geri_sar":
        return _geri_sar(kayit, (veri or {}).get("adim"), sira, ekran)
    raise ValueError(f"bilinmeyen olay: {ad}")
