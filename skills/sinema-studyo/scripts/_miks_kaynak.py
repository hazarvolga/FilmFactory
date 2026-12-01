#!/usr/bin/env python3
"""Miks (kurgu MP4'u) gercekten MEVCUT kurguya mi ait? Kanit: kurgu ciktisinin yanina `<mp4>.kaynak.json` imzasi.

Imza: edit.json'un kurguyu belirleyen alanlari (fps, cozunurluk, klipler, ses seritleri, klip sesi) + bunlarin gonderdigi dosyalarin
icerik ozeti (take'ler, muzik, efektler). Kurgu, ses seridi veya bir take degisince imza uyusmaz; eski cikti `tamam` sayilmaz.
-14 LUFS turevi (`*_14LUFS.mp4`) kaynak kaba kurgunun imzasini ve o MP4'un icerik ozetini tasir.
"""
import hashlib
import json
import re
import threading
from pathlib import Path

SURUM = 1
EDIT_ALANLARI = ("fps", "cozunurluk", "klipler", "ses", "klip_sesi_db", "efekt_tepe_db", "muzik_kisma_db", "diyalog_kisma_db")


_OZET_ONBELLEK_SINIR = 256
_OZET_ONBELLEK = {}  # (cozulmus yol, boyut, mtime_ns) -> ozet; en eski girdi atilir
_OZET_KILIT = threading.Lock()


def _hash_hesapla(yol):
    h = hashlib.sha256()
    with yol.open("rb") as f:
        for blok in iter(lambda: f.read(1 << 20), b""):
            h.update(blok)
    return h.hexdigest()[:20]


def _dosya_ozeti(yol):
    yol = Path(yol)
    if not yol.is_file():
        return "yok"
    try:
        st = yol.stat()
        anahtar = (str(yol.resolve()), st.st_size, st.st_mtime_ns)
    except OSError:
        return _hash_hesapla(yol)  # onbellegi atla; hata eskisi gibi yukari cikar
    with _OZET_KILIT:
        if anahtar in _OZET_ONBELLEK:
            return _OZET_ONBELLEK[anahtar]
    ozet = _hash_hesapla(yol)  # hata onbellege girmez
    # Ayni boyut + ayni mtime_ns ile yeniden yazim fark edilmez (kabul edilen sinir).
    with _OZET_KILIT:
        _OZET_ONBELLEK[anahtar] = ozet
        while len(_OZET_ONBELLEK) > _OZET_ONBELLEK_SINIR:
            _OZET_ONBELLEK.pop(next(iter(_OZET_ONBELLEK)))
    return ozet


def _edit_oku(film, edit_yolu):
    yol = Path(film) / (edit_yolu or "05_kurgu/edit.json")
    try:
        return json.loads(yol.read_text(encoding="utf-8")) if yol.is_file() else {}
    except (OSError, ValueError):
        return {}


def imza(film, edit_yolu=None):
    """{'edit': <ozet>, 'dosyalar': {rel: ozet}} (kurguyu belirleyen alanlar + bagli dosyalarin icerigi)."""
    film = Path(film)
    ed = _edit_oku(film, edit_yolu)
    govde = {k: ed.get(k) for k in EDIT_ALANLARI if k in ed}
    dosyalar = {}
    for k in ed.get("klipler") or []:
        if k.get("take"):
            dosyalar[k["take"]] = _dosya_ozeti(film / k["take"])
    for s in ed.get("ses") or []:
        if s.get("dosya"):
            dosyalar[s["dosya"]] = _dosya_ozeti(film / s["dosya"])
    edit_ozet = hashlib.sha256(json.dumps(govde, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:20]
    return {"edit": edit_ozet, "dosyalar": dosyalar}


def _kayit_yolu(mp4):
    mp4 = Path(mp4)
    return mp4.with_name(mp4.name + ".kaynak.json")


def yaz(mp4, film, edit_yolu=None):
    """Kurgu ciktisinin imzasini yazar. `edit_yolu`: film kokune gore (varsayilan 05_kurgu/edit.json)."""
    kayit = {"surum": SURUM, "tur": "kurgu", "edit_yolu": edit_yolu or "05_kurgu/edit.json", "imza": imza(film, edit_yolu),
             "cikti_ozet": _dosya_ozeti(mp4)}
    yol = _kayit_yolu(mp4)
    yol.write_text(json.dumps(kayit, ensure_ascii=False, indent=1), encoding="utf-8")
    return yol


def yaz_miks(miks_mp4, kaynak_mp4):
    """-14 LUFS turevi: kaynak kaba kurgunun imzasini ve o MP4'un icerik ozetini tasir. Kaynak imzasiz ise yazilan kayit da
    imzasiz kalir (denetle `kayitsiz` doner)."""
    kaynak_kayit = _oku(_kayit_yolu(kaynak_mp4))
    kayit = {"surum": SURUM, "tur": "miks", "kaynak_mp4": Path(kaynak_mp4).name, "kaynak_mp4_ozet": _dosya_ozeti(kaynak_mp4), "cikti_ozet": _dosya_ozeti(miks_mp4),
             "edit_yolu": (kaynak_kayit or {}).get("edit_yolu"), "imza": (kaynak_kayit or {}).get("imza")}
    yol = _kayit_yolu(miks_mp4)
    yol.write_text(json.dumps(kayit, ensure_ascii=False, indent=1), encoding="utf-8")
    return yol


def _oku(yol):
    try:
        v = json.loads(Path(yol).read_text(encoding="utf-8"))
        return v if isinstance(v, dict) else None
    except (OSError, ValueError):
        return None


def denetle(film, mp4):
    """('tamam'|'bayat'|'kayitsiz', neden). tamam: imza simdiki edit.json ve dosyalarla ayni (miks icin ayrica kaynak MP4 ayni)."""
    film, mp4 = Path(film), Path(mp4)
    kayit = _oku(_kayit_yolu(mp4))
    if not kayit or not kayit.get("imza") or not kayit.get("cikti_ozet"):
        return "kayitsiz", "kurgu imzasi (.kaynak.json) yok ya da eksik; bu cikti hangi kurgudan geldigi kanitlanamiyor"
    # fail-closed: cikti MP4'un kendisi kayittaki dosya olmali (silinmis ya da baska dosyayla degistirilmis cikti tamam sayilmaz)
    if not mp4.is_file():
        return "bayat", f"cikti MP4 yok ({mp4.name})"
    if _dosya_ozeti(mp4) != kayit["cikti_ozet"]:
        return "bayat", f"cikti MP4 kayittan sonra degismis ({mp4.name})"
    if kayit.get("tur") == "miks":
        kaynak = mp4.with_name(str(kayit.get("kaynak_mp4") or ""))
        if not kaynak.is_file() or _dosya_ozeti(kaynak) != kayit.get("kaynak_mp4_ozet"):
            return "bayat", f"miksin kaynak kaba kurgusu degismis ya da yok ({kayit.get('kaynak_mp4')})"
    simdi, eski = imza(film, kayit.get("edit_yolu")), kayit["imza"]
    if simdi["edit"] != eski.get("edit"):
        return "bayat", "edit.json (klipler/ses seritleri) miksten sonra degismis"
    for rel, ozet in simdi["dosyalar"].items():
        if ozet == "yok":                                  # bagli dosya yok: kayitta da yoksa "ayni" saymak bos bir kanittir
            return "bayat", f"{rel} yok (kurgunun bagli dosyasi bulunamiyor)"
        if eski.get("dosyalar", {}).get(rel) != ozet:
            return "bayat", f"{rel} miksten sonra degismis"
    return "tamam", ""


def _surum_no(ad):
    m = re.search(r"_v(\d+)", ad)
    return int(m.group(1)) if m else -1


def en_yeni_miks(film):
    """05_kurgu/rough altindaki en yuksek surumlu `*_14LUFS.mp4` (yoksa None)."""
    klasor = Path(film) / "05_kurgu" / "rough"
    if not klasor.is_dir():
        return None
    adaylar = sorted(klasor.glob("*_14LUFS.mp4"), key=lambda p: _surum_no(p.name))
    return adaylar[-1] if adaylar else None
