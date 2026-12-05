#!/usr/bin/env python3
"""sinema-studyo teslim: teslim paketi hazirlama.

  teslim.py liste <film> [--json]                  paket ogeleri: var/yok, zorunlu mu, dosyalar; lisans kapisi durumu
  teslim.py paket <film> [--oge master --oge stemler ...] [--json]
        08_teslim/paket-<tarih>/ klasoru + manifest.json (her dosyanin sha256, boyut, kaynak yolu).
        Dosyalar KOPYALANIR; kaynak tasinmaz, silinmez. Zorunlu ogeler (master, lisans_raporu) her pakete girer.

Cikis kodlari: 3 = zorunlu oge eksik, 4 = lisans kapisi gecilmedi (H3 bolge/lisans kabul, raporda KRITIK satir).
Lisans kabulu ajan tarafindan yazilmaz; kapi yalniz okunur.
"""
import argparse
import datetime
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ortak  # noqa: E402

KOD_EKSIK_ZORUNLU = 3
KOD_LISANS = 4
VIDEO = (".mp4", ".mov")

# id -> (etiket, zorunlu, kaynak desenleri). "en_yeni": desenden yalniz en yeni dosya alinir.
OGELER = {
    "master": ("Master video", True, [("08_teslim/masters", VIDEO, "en_yeni")]),
    "lisans_raporu": ("Lisans raporu ve haklar", True, [("08_teslim/LICENSE_REPORT.md", None, "tek"),
                                                       ("08_teslim/rights.json", None, "tek")]),
    "altyazilar": ("Altyazilar", False, [("08_teslim/altyazi", (".srt", ".vtt", ".ass"), "hepsi")]),
    "stemler": ("Ses stemleri", False, [("06_ses/stems", (".wav",), "hepsi")]),
    "kunye": ("Kunye ve jenerik", False, [("08_teslim/kunye.json", None, "tek"), ("08_teslim/kunye.txt", None, "tek"),
                                          ("08_teslim/jenerik", VIDEO, "en_yeni")]),
    "kapilar_raporu": ("Uretim kapilari raporu", False, []),   # paket aninda uretilir
    "afis": ("Afis", False, [("08_teslim/afis", (".png", ".jpg", ".jpeg"), "hepsi")]),
    "sosyal": ("Sosyal kesimler", False, [("08_teslim/sosyal", VIDEO, "hepsi")]),
}
ZORUNLU = [k for k, (_, z, _) in OGELER.items() if z]


def _dosyalar(film, oge):
    """Ogenin kaynak dosyalari (film kokune gore, sirali)."""
    sonuc = []
    for yol, uzanti, kip in OGELER[oge][2]:
        p = film / yol
        if kip == "tek":
            if p.is_file():
                sonuc.append(p)
            continue
        adaylar = sorted((x for x in p.rglob("*") if x.is_file() and (uzanti is None or x.suffix.lower() in uzanti)),
                         key=lambda x: (x.stat().st_mtime, x.name)) if p.is_dir() else []
        sonuc += adaylar[-1:] if kip == "en_yeni" else sorted(adaylar)
    return sonuc


def _h3_var(sl):
    return any((s.get("engine") or _ortak.varsayilan_motor()) == "h3" for s in sl.get("shots") or [])


def lisans_engelleri(film):
    """Paket kurulmadan once gecmesi gereken lisans kapisi: H3 bolge/kabul ve LICENSE_REPORT.md KRITIK satirlari."""
    engeller = []
    sl = _ortak.json_oku(film / "03_previz" / "shotlist.json", {}) or {}
    if _h3_var(sl):
        sorun = _ortak.h3_bolge_sorunu(sl)
        if sorun:
            engeller.append(f"MiniMax H3 lisans kapisi: {sorun}")
    rapor = film / "08_teslim" / "LICENSE_REPORT.md"
    if rapor.is_file():
        kritik = [s.strip("- ").strip() for s in rapor.read_text(encoding="utf-8").splitlines() if "KRITIK:" in s]
        engeller += [f"Lisans raporu: {k}" for k in kritik]
    return engeller


def liste(film):
    film = Path(film)
    ogeler = []
    for oid, (etiket, zorunlu, _) in OGELER.items():
        dosyalar = [p.relative_to(film).as_posix() for p in _dosyalar(film, oid)]
        var = True if oid == "kapilar_raporu" else bool(dosyalar)
        if oid == "lisans_raporu":
            var = (film / "08_teslim" / "LICENSE_REPORT.md").is_file()
        ogeler.append({"id": oid, "etiket": etiket, "zorunlu": zorunlu, "var": var, "dosyalar": dosyalar})
    eksik = [o["id"] for o in ogeler if o["zorunlu"] and not o["var"]]
    engeller = [f"zorunlu oge eksik: {e}" for e in eksik] + lisans_engelleri(film)
    return {"ogeler": ogeler, "eksik_zorunlu": eksik, "engeller": engeller, "hazir": not engeller}


def _sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for blok in iter(lambda: f.read(1 << 20), b""):
            h.update(blok)
    return h.hexdigest()


def _kapilar_raporu(film):
    import _uretim_kapilari
    return _uretim_kapilari.dort_kapi_raporu(film)


def _paket_klasoru(film, tarih):
    taban = film / "08_teslim" / f"paket-{tarih}"
    yol, n = taban, 2
    while yol.exists():
        yol, n = taban.with_name(f"{taban.name}-{n}"), n + 1
    return yol


def paket(film, secilen, tarih=None):
    film = Path(film)
    bilinmeyen = [o for o in secilen if o not in OGELER]
    if bilinmeyen:
        _ortak.hata(f"bilinmeyen teslim ogesi: {', '.join(bilinmeyen)} (gecerli: {', '.join(OGELER)})")
    durum = liste(film)
    if durum["eksik_zorunlu"]:
        _ortak.hata("Teslim paketi kurulmadi, zorunlu oge eksik: " + ", ".join(durum["eksik_zorunlu"])
                    + " (master: 08_teslim/masters, lisans raporu: sinema.py lisans <film>)", KOD_EKSIK_ZORUNLU)
    lisans = lisans_engelleri(film)
    if lisans:
        _ortak.hata("Teslim paketi kurulmadi, lisans kapisi gecilmedi: " + "; ".join(lisans), KOD_LISANS)
    ogeler = ZORUNLU + [o for o in dict.fromkeys(secilen) if o not in ZORUNLU]
    hedef = _paket_klasoru(film, tarih or datetime.date.today().isoformat())
    kayitlar, uyarilar = [], []
    for oid in ogeler:
        klasor = hedef / oid
        if oid == "kapilar_raporu":
            klasor.mkdir(parents=True, exist_ok=True)
            yol = klasor / "kapilar_raporu.json"
            _ortak.json_yaz(yol, _kapilar_raporu(film))
            kayitlar.append({"oge": oid, "yol": yol.relative_to(hedef).as_posix(), "kaynak": None,
                             "boyut": yol.stat().st_size, "sha256": _sha(yol)})
            continue
        dosyalar = _dosyalar(film, oid)
        if not dosyalar:
            uyarilar.append(f"{oid}: secildi ama dosya yok, pakete girmedi")
            continue
        for kaynak in dosyalar:
            yol = klasor / kaynak.name
            yol.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(kaynak, yol)
            kayitlar.append({"oge": oid, "yol": yol.relative_to(hedef).as_posix(), "kaynak": kaynak.relative_to(film).as_posix(),
                             "boyut": yol.stat().st_size, "sha256": _sha(yol)})
    manifest = {"film": film.name, "olusturma": datetime.datetime.now().isoformat(timespec="seconds"),
                "sinema_studyo": _ortak.SURUM, "ogeler": ogeler, "dosyalar": kayitlar, "uyarilar": uyarilar}
    _ortak.json_yaz(hedef / "manifest.json", manifest)
    return {"paket": hedef.relative_to(film).as_posix(), "dosya_sayisi": len(kayitlar), "uyarilar": uyarilar}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="komut", required=True)
    p = alt.add_parser("liste"); p.add_argument("film"); p.add_argument("--json", action="store_true")
    p = alt.add_parser("paket"); p.add_argument("film"); p.add_argument("--oge", action="append", default=[])
    p.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    film = _ortak.film_yolu(a.film)
    sonuc = liste(film) if a.komut == "liste" else paket(film, a.oge)
    if a.json:
        print(json.dumps(sonuc, ensure_ascii=False, indent=1))
    elif a.komut == "liste":
        for o in sonuc["ogeler"]:
            print(f"{'VAR' if o['var'] else 'YOK'}  {o['id']}{' (zorunlu)' if o['zorunlu'] else ''}: {len(o['dosyalar'])} dosya")
        for e in sonuc["engeller"]:
            print(f"ENGEL: {e}")
    else:
        print(f"Teslim paketi: {sonuc['paket']} ({sonuc['dosya_sayisi']} dosya)")
        for u in sonuc["uyarilar"]:
            print(f"UYARI: {u}")


if __name__ == "__main__":
    main()
