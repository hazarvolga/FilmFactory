"""Akis tek sayfa modeli: _akis.hesapla ciktisini 4 gorunur duruma (yapildi, bekleniyor, eskimis, sirada)
cevirir ve yumusak sira kilidini 00_brief/akis_kilit.json'da tutar.

Alttaki yapildi/bayat sinyallerini yeniden hesaplamaz; yalniz donusturur. hesapla_sayfa hicbir dosya yazmaz.
"""
import json
import os
import tempfile
from datetime import datetime
from pathlib import Path

import _akis

KILIT_DOSYASI = "00_brief/akis_kilit.json"


def _varsayilan_kilit():
    return {"tumu_acik": False, "acik_adimlar": [], "kayitlar": []}


def kilit_oku(film):
    """Bozuk, eksik ya da tipi yanlis dosya varsayilana (hepsi sirali) doner, hicbir zaman hata vermez."""
    try:
        veri = json.loads((Path(film) / KILIT_DOSYASI).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return _varsayilan_kilit()
    if not isinstance(veri, dict):
        return _varsayilan_kilit()
    acik = veri.get("acik_adimlar", [])
    kayit = veri.get("kayitlar", [])
    if (not isinstance(veri.get("tumu_acik", False), bool) or not isinstance(acik, list)
            or not all(isinstance(x, str) for x in acik) or not isinstance(kayit, list)
            or not all(isinstance(k, dict) for k in kayit)):
        return _varsayilan_kilit()
    return {"tumu_acik": veri.get("tumu_acik", False), "acik_adimlar": list(acik), "kayitlar": list(kayit)}


def kilit_yaz(film, adim_id, acik, neden):
    """adim_id None = tum adimlar. Gerekce zorunlu; sert kapi adimi arayuz kilidiyle acilamaz. Atomik yazar."""
    neden = (neden or "").strip() if isinstance(neden, str) else ""
    if not neden:
        raise ValueError("Kilit değişikliği için gerekçe yazın.")
    if adim_id is not None:
        adim = next((a for a in _akis.tanim()["adimlar"] if a["id"] == adim_id), None)
        if adim is None:
            raise ValueError(f"Bilinmeyen adım: {adim_id}")
        if adim.get("sert_kapi"):
            raise ValueError(f"{adim['ad']} sert kapıdır; sıra kilidiyle açılamaz.")
    kilit = kilit_oku(film)
    if adim_id is None:
        kilit["tumu_acik"] = bool(acik)
        if not acik:
            kilit["acik_adimlar"] = []
    else:
        kalan = [a for a in kilit["acik_adimlar"] if a != adim_id]
        kilit["acik_adimlar"] = kalan + [adim_id] if acik else kalan
    kilit["kayitlar"].append({"adim": adim_id, "acik": bool(acik), "neden": neden,
                              "zaman": datetime.now().astimezone().isoformat(timespec="seconds")})
    yol = Path(film) / KILIT_DOSYASI
    yol.parent.mkdir(parents=True, exist_ok=True)
    fd, gecici = tempfile.mkstemp(dir=yol.parent, prefix=".akis_kilit-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(kilit, f, ensure_ascii=False, indent=2)
        os.replace(gecici, yol)
    except BaseException:
        Path(gecici).unlink(missing_ok=True)
        raise
    return kilit


def _durumlar(adimlar):
    """_akis adimlari -> {id: 4 durumdan biri}. Ilk etkin-yapilmamis adim tek bekleniyor."""
    sonuc, bekleyen_var = {}, False
    for a in adimlar:
        bayat = a["durum"] == "yapildi" and bool(a.get("bayat"))
        etkin_yapildi = a["durum"] == "yapildi" and not bayat
        if etkin_yapildi:
            sonuc[a["id"]] = "yapildi"
        elif not bekleyen_var:
            sonuc[a["id"]] = "bekleniyor"
            bekleyen_var = True
        else:
            sonuc[a["id"]] = "eskimis" if bayat else "sirada"
    return sonuc


def hesapla_sayfa(film):
    film = Path(film)
    akis = _akis.hesapla(film)
    tanim = {a["id"]: a for a in _akis.tanim()["adimlar"]}
    kilit = kilit_oku(film)
    durum = _durumlar(akis["adimlar"])
    adimlar = []
    for a in akis["adimlar"]:
        t = tanim.get(a["id"], {})
        sert = bool(t.get("sert_kapi"))
        acik = not sert and (kilit["tumu_acik"] or a["id"] in kilit["acik_adimlar"])
        adimlar.append({
            "id": a["id"], "ad": a["ad"], "aciklama": a["neden"], "durum": durum[a["id"]], "ozet": a["ozet"],
            "bagli_adimlar": list(t.get("bagli_oldugu", [])), "sert_kapi": sert, "kilit": "acik" if acik else "sirali",
            "hedef": a["hedef"], "eylem": a["eylem"], "onay": a["onay"],
        })
    return {"adimlar": adimlar,
            "simdi": next((a["id"] for a in adimlar if a["durum"] == "bekleniyor"), None),
            "toplam": len(adimlar), "yapilan": sum(1 for a in adimlar if a["durum"] == "yapildi"),
            "kilit": {"tumu_acik": kilit["tumu_acik"], "kayitlar": kilit["kayitlar"]}}
