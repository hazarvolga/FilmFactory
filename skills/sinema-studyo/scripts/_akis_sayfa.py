"""Akis tek sayfa modeli: _akis.hesapla ciktisini 4 gorunur duruma (yapildi, bekleniyor, eskimis, sirada)
cevirir ve yumusak sira kilidini 00_brief/akis_kilit.json'da tutar.

Alttaki yapildi/bayat sinyallerini yeniden hesaplamaz; yalniz donusturur. hesapla_sayfa hicbir dosya yazmaz.
Adim tamamlama akislari (sunucu uclari) yazmadan once kilit_temizle(film) cagirmalidir: tamamlanan adimin
kilit kaydi silinir, yoksa adim sonradan tekrar sirada olunca kilitsiz gelir. kilit_yaz bunu kendisi de yapar.
kilit_yaz mevcut olmayan film klasoru icin ValueError verir (klasor olusturmaz).
"""
import json
import os
import tempfile
from datetime import datetime
from pathlib import Path

import _akis
import _brief_temel

KILIT_DOSYASI = "00_brief/akis_kilit.json"
KAYIT_SINIRI = 50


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


def _yaz(film, kilit):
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


def kilit_temizle(film):
    """Yapilmis adimlarin acik kilidini siler; hepsi yapildiysa tumu_acik'i sifirlar. Degisirse yazar, True doner."""
    film = Path(film)
    kilit = kilit_oku(film)
    if not (film / KILIT_DOSYASI).is_file() or not (kilit["acik_adimlar"] or kilit["tumu_acik"]):
        return False
    durum = _durumlar(_akis.hesapla(film)["adimlar"])
    yeni = [a for a in kilit["acik_adimlar"] if durum.get(a) != "yapildi"]
    hepsi = bool(durum) and all(d == "yapildi" for d in durum.values())
    tumu = kilit["tumu_acik"] and not hepsi
    if yeni == kilit["acik_adimlar"] and tumu == kilit["tumu_acik"]:
        return False
    _yaz(film, {**kilit, "acik_adimlar": yeni, "tumu_acik": tumu})
    return True


def kilit_yaz(film, adim_id, acik, neden):
    """adim_id None = tum adimlar. Gerekce zorunlu; sert kapi adimi arayuz kilidiyle acilamaz. Atomik yazar."""
    neden = (neden or "").strip() if isinstance(neden, str) else ""
    if not neden:
        raise ValueError("Kilit değişikliği için gerekçe yazın.")
    if not Path(film).is_dir():
        raise ValueError(f"Film klasörü yok: {film}")
    if adim_id is not None:
        adim = next((a for a in _akis.tanim()["adimlar"] if a["id"] == adim_id), None)
        if adim is None:
            raise ValueError(f"Bilinmeyen adım: {adim_id}")
        if adim.get("sert_kapi"):
            raise ValueError(f"{adim['ad']} sert kapıdır; sıra kilidiyle açılamaz.")
    kilit_temizle(film)
    kilit = kilit_oku(film)
    if adim_id is None:
        kilit["tumu_acik"] = bool(acik)
        if not acik:
            kilit["acik_adimlar"] = []
    else:
        kalan = [a for a in kilit["acik_adimlar"] if a != adim_id]
        kilit["acik_adimlar"] = kalan + [adim_id] if acik else kalan
    # Tarihce bilerek tutulur (son KAYIT_SINIRI satir); aktif kilitler acik_adimlar/tumu_acik icindedir.
    kilit["kayitlar"] = (kilit["kayitlar"] + [{"adim": adim_id, "acik": bool(acik), "neden": neden,
                                               "zaman": datetime.now().astimezone().isoformat(timespec="seconds")}])[-KAYIT_SINIRI:]
    _yaz(film, kilit)
    return kilit


def _durumlar(adimlar):
    """_akis adimlari -> {id: 4 durumdan biri}. Ilk etkin-yapilmamis adim tek bekleniyor."""
    sonuc, bekleyen_var = {}, False
    for a in adimlar:
        bayat = bool(a.get("bayat"))  # bayat adim _akis durumu ne olursa olsun yapildi sayilmaz
        etkin_yapildi = a["durum"] == "yapildi" and not bayat
        if etkin_yapildi:
            sonuc[a["id"]] = "yapildi"
        elif not bekleyen_var:
            sonuc[a["id"]] = "bekleniyor"
            bekleyen_var = True
        else:
            sonuc[a["id"]] = "eskimis" if bayat else "sirada"
    return sonuc


def _sonraki_ekran(akis):
    """_akis'in sonraki_ekran degerini aynen gecirir; eksik/bozuksa workflow.json varsayilani."""
    e = akis.get("sonraki_ekran")
    if isinstance(e, dict) and all(isinstance(e.get(k), str) and e[k] for k in ("sekme", "ad")):
        return {"sekme": e["sekme"], "ad": e["ad"]}
    return dict(_akis.tanim()["sonraki_ekran"])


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
        # Yapilmis ya da bekleniyor adim zaten islem gorur; kilit yalniz sirada/eskimis adimlara etki eder.
        acik = (not sert and durum[a["id"]] in ("sirada", "eskimis")
                and (kilit["tumu_acik"] or a["id"] in kilit["acik_adimlar"]))
        adimlar.append({
            "id": a["id"], "ad": a["ad"], "aciklama": a["neden"], "durum": durum[a["id"]], "ozet": a["ozet"],
            "bagli_adimlar": list(t.get("bagli_oldugu", [])), "sert_kapi": sert, "kilit": "acik" if acik else "sirali",
            "hedef": a["hedef"], "eylem": a["eylem"], "onay": a["onay"],
        })
    return {"adimlar": adimlar,
            "simdi": next((a["id"] for a in adimlar if a["durum"] == "bekleniyor"), None),
            "toplam": len(adimlar), "yapilan": sum(1 for a in adimlar if a["durum"] == "yapildi"),
            "kilit": {"tumu_acik": kilit["tumu_acik"], "kayitlar": kilit["kayitlar"]},
            "sonraki_ekran": _sonraki_ekran(akis),
            # Brief'teki "- Tur:" degeri (yoksa None); arayuz kisa formatta Sekanslar sekmesini gizler.
            "film_tur": _brief_temel.brief_tur(film)}
