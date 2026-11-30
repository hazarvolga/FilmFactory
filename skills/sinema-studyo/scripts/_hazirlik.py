"""Plan hazirligi: her plan icin kimlik (mekan, saat, kisi), isik, kamera, sure, ses ve niyet durumu. Salt okunur.

Amac: 'sahne ayrintili' gibi yanıltici tek bir sayi yerine, kaliteli bir sekans icin neyin hala bos oldugunu gostermek.
Kaynaklar: shotlist.json (plan alanlari), senaryo.json (sahne ses notu), continuity.json (film kilitleri), _kapi (niyet karti).
"""
from pathlib import Path

import _brief_temel
import _kapi
import _ortak
import _plan_ice
import _senaryo
import _sureklilik

OZET_ALANLARI = ("mekan", "saat", "kisi", "isik", "ses", "niyet")


def _dolu(deger):
    return bool(deger) and (not isinstance(deger, str) or bool(deger.strip()))


def _sure(shot):
    """{sn, varsayilan}: plan listesi satirinda acik 'N sn' yoksa ve sure varsayilansa varsayilandir."""
    sn = float(shot.get("duration_s") or 0)
    if shot.get("kaynak") != _plan_ice.KAYNAK:
        return {"sn": sn, "varsayilan": False}
    acik = bool(_plan_ice.SURE.search(str(shot.get("kaynak_satir") or "")))
    return {"sn": sn, "varsayilan": (not acik) and sn == _plan_ice.VARSAYILAN_SURE_SN}


def hesapla(film):
    """{planlar: [...], ozet: {...}, olcek: {...}, film_kilitleri_sablon: bool}. Hicbir dosya yazmaz."""
    film = Path(film)
    sl = _ortak.json_oku(film / "03_previz" / "shotlist.json", {"shots": []}) or {}
    shots = sl.get("shots", [])
    cont = _ortak.json_oku(film / "continuity.json", {}) or {}
    sahne_ses = {}
    for sahne in _senaryo.yukle(film).get("sahneler") or []:
        if any((sahne.get("ses") or {}).values()):
            for pid in sahne.get("planlar") or []:
                sahne_ses[pid] = True
    niyet = _kapi.niyet_durumlari(film)
    planlar = []
    for s in shots:
        pid = s.get("id")
        planlar.append({
            "id": pid, "baslik": s.get("purpose") or pid, "sure": _sure(s),
            "kimlik": {"mekan": _dolu(s.get("location")), "saat": _dolu(s.get("time")), "kisi": _dolu(s.get("characters"))},
            "isik": _dolu(s.get("lighting")),
            "kamera": "taslak" if s.get("kamera_kaynak") == "taslak" else "belirlendi",
            "ses": _dolu(s.get("audio")) or bool(sahne_ses.get(pid)),
            "niyet": niyet.get(pid) == "ok",
        })
    ozet = {"toplam": len(planlar),
            **{k: sum(1 for p in planlar if (p["kimlik"].get(k) if k in p["kimlik"] else p[k])) for k in OZET_ALANLARI},
            "kamera_taslak": sum(1 for p in planlar if p["kamera"] == "taslak"),
            "sure_varsayilan": sum(1 for p in planlar if p["sure"]["varsayilan"])}
    kilitler = [cont.get("capture_lock"), cont.get("grade_lock")]
    return {"planlar": planlar, "ozet": ozet, "olcek": _brief_temel.olcek(film),
            "film_kilitleri_sablon": any(_sureklilik._sablon_kilit_mi(k) for k in kilitler)}
