#!/usr/bin/env python3
"""sinema-studyo teslim: teslim paketi hazirlama.

  teslim.py liste <film> [--master 08_teslim/masters/<dosya>] [--json]  paket ogeleri, master medya kapisi, lisans kapisi
  teslim.py paket <film> [--oge master --oge stemler ...] [--master 08_teslim/masters/<dosya>] [--json]
        08_teslim/paket-<tarih>/ klasoru + manifest.json (her dosyanin sha256, boyut, kaynak yolu).
        Dosyalar KOPYALANIR; kaynak tasinmaz, silinmez. Zorunlu ogeler (master, lisans_raporu) her pakete girer.
        Master: --master verilmezse 07_renk/grade.json `teslim` tercihine (ic -> _RENK, davinci -> _LOOK0 + LUT/grade
        dosyalari `renk/` altina) ve en buyuk cozunurluge gore secilir (_teslim_master.py).

Cikis kodlari: 3 = zorunlu oge eksik, 4 = lisans kapisi gecilmedi (H3 bolge/lisans kabul, raporda KRITIK satir),
5 = secilen master gecersiz (yol, bos dosya veya medya dogrulamasi).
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
import _teslim_master  # noqa: E402
from _sosyal_merkez import KRITIK_SATIRI  # noqa: E402

KOD_EKSIK_ZORUNLU = 3
KOD_LISANS = 4
KOD_GECERSIZ_MASTER = 5
DUCK_STEM_UYARI = "MX stemi ducking öncesidir; stemlerin toplamı master'a eşit değildir"
BAYAT_RAPOR_UYARI = "LICENSE_REPORT.md rights.json'dan eski: lisans raporu bayat olabilir, yeniden üret (sinema.py lisans <film>)"
VIDEO = (".mp4", ".mov")

# id -> (etiket, zorunlu, kaynak desenleri). "en_yeni": desenden yalniz en yeni dosya alinir;
# "master": renk tercihi + cozunurluk kurali ya da acik secim (_teslim_master).
OGELER = {
    "master": ("Master video", True, [("08_teslim/masters", VIDEO, "master")]),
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


def _dosyalar(film, oge, master=None):
    """Ogenin kaynak dosyalari (film kokune gore, sirali). `master`: acik secilmis master yolu."""
    sonuc = []
    for yol, uzanti, kip in OGELER[oge][2]:
        p = film / yol
        if kip == "master":
            secilen = master or _teslim_master.onerilen(film)
            sonuc += [secilen] if secilen else []
            continue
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
        kritik = [s.strip().lstrip("-* ").strip() for s in rapor.read_text(encoding="utf-8").splitlines()
                  if KRITIK_SATIRI.match(s)]
        engeller += [f"Lisans raporu: {k}" for k in kritik]
    return engeller


def _secili_master_coz(film, master=None):
    """Secilen master yolunu cozer: acik secim varsa dogrular (MasterHatasi), yoksa onerilen."""
    film = Path(film).resolve()
    if master is None:
        return _teslim_master.onerilen(film)
    if isinstance(master, Path) and master.is_absolute():
        try:
            master = master.resolve().relative_to(film).as_posix()
        except ValueError as e:
            raise _teslim_master.MasterHatasi(f"master 08_teslim/masters altinda olmali: {master}") from e
    return _teslim_master.acik_master(film, str(master))


def _master_medya_sorunu(film, master):
    import _uretim_kapilari
    return _uretim_kapilari.master_dogrula(master, film=film)


def liste(film, master=None):
    film = Path(film).resolve()
    master_hata = None
    secilen_master = None
    try:
        secilen_master = _secili_master_coz(film, master)
    except _teslim_master.MasterHatasi as e:
        master_hata = str(e)
    master_medya_hata = _master_medya_sorunu(film, secilen_master) if secilen_master is not None else None

    ogeler = []
    for oid, (etiket, zorunlu, _) in OGELER.items():
        if oid == "master":
            dosyalar = [secilen_master.relative_to(film).as_posix()] if secilen_master else []
            var = bool(secilen_master) and master_medya_hata is None
        else:
            dosyalar = [p.relative_to(film).as_posix() for p in _dosyalar(film, oid)]
            var = True if oid == "kapilar_raporu" else bool(dosyalar)
            if oid == "lisans_raporu":
                var = (film / "08_teslim" / "LICENSE_REPORT.md").is_file()
        ogeler.append({"id": oid, "etiket": etiket, "zorunlu": zorunlu, "var": var, "dosyalar": dosyalar})

    eksik = [
        o["id"] for o in ogeler
        if o["zorunlu"] and not o["var"] and not (o["id"] == "master" and (master_hata or master_medya_hata))
    ]
    engeller = [f"zorunlu oge eksik: {e}" for e in eksik]
    if master_hata:
        engeller.append(f"gecersiz master: {master_hata}")
    elif master_medya_hata and secilen_master is not None:
        secilen_rel = secilen_master.relative_to(film).as_posix()
        engeller.append(f"gecersiz master ({secilen_rel}): {master_medya_hata}")
    engeller += lisans_engelleri(film)

    onerilen = _teslim_master.onerilen(film)
    return {
        "ogeler": ogeler,
        "eksik_zorunlu": eksik,
        "engeller": engeller,
        "hazir": not engeller,
        "renk_teslim": _teslim_master.renk_teslim(film),
        "master_adaylari": _teslim_master.aday_listesi(film),
        "master_onerilen": onerilen.relative_to(film).as_posix() if onerilen else None,
        "master_secilen": secilen_master.relative_to(film).as_posix() if secilen_master else None,
        "master_sorunu": master_hata or master_medya_hata,
    }


def _ducking_acik(film):
    plan = _ortak.json_oku(film / "06_ses" / "mix" / "mix.json", {}) or {}
    duck = plan.get("ducking") if isinstance(plan, dict) else None
    return isinstance(duck, dict) and duck.get("acik") is True


def _rapor_bayat(film):
    rapor, haklar = film / "08_teslim" / "LICENSE_REPORT.md", film / "08_teslim" / "rights.json"
    return rapor.is_file() and haklar.is_file() and haklar.stat().st_mtime > rapor.stat().st_mtime


def _ilk_uyarilar(film, ogeler, master):
    uyarilar = []
    secim = _teslim_master.secim_uyarisi(film, master)
    if secim:
        uyarilar.append(secim)
    if "stemler" in ogeler and _ducking_acik(film):
        uyarilar.append(DUCK_STEM_UYARI)
    if _rapor_bayat(film):
        uyarilar.append(BAYAT_RAPOR_UYARI)
    return uyarilar


def _kopyala(film, hedef, oid, kaynak, paket_ici):
    yol = hedef / oid / paket_ici
    yol.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(kaynak, yol)
    return {"oge": oid, "yol": yol.relative_to(hedef).as_posix(), "kaynak": kaynak.relative_to(film).as_posix(),
            "boyut": yol.stat().st_size, "sha256": _sha(yol)}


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


def paket(film, secilen, tarih=None, master=None):
    film = Path(film).resolve()
    secilen_master = None
    if master is not None:
        try:
            secilen_master = _secili_master_coz(film, master)
        except _teslim_master.MasterHatasi as e:
            _ortak.hata(f"Teslim paketi kurulmadi: {e}", KOD_GECERSIZ_MASTER)
    bilinmeyen = [o for o in secilen if o not in OGELER]
    if bilinmeyen:
        _ortak.hata(f"bilinmeyen teslim ogesi: {', '.join(bilinmeyen)} (gecerli: {', '.join(OGELER)})")
    durum = liste(film, master=secilen_master)
    if durum["eksik_zorunlu"]:
        _ortak.hata("Teslim paketi kurulmadi, zorunlu oge eksik: " + ", ".join(durum["eksik_zorunlu"])
                    + " (master: 08_teslim/masters, lisans raporu: sinema.py lisans <film>)", KOD_EKSIK_ZORUNLU)
    if durum["master_sorunu"]:
        hedef_rel = durum["master_secilen"] or (str(master) if master is not None else "master")
        _ortak.hata(f"Teslim paketi kurulmadi, gecersiz master ({hedef_rel}): {durum['master_sorunu']}",
                    KOD_GECERSIZ_MASTER)
    lisans = lisans_engelleri(film)
    if lisans:
        _ortak.hata("Teslim paketi kurulmadi, lisans kapisi gecilmedi: " + "; ".join(lisans), KOD_LISANS)
    ogeler = ZORUNLU + [o for o in dict.fromkeys(secilen) if o not in ZORUNLU]
    master = secilen_master or (film / durum["master_secilen"])
    hedef = _paket_klasoru(film, tarih or datetime.date.today().isoformat())
    kayitlar, uyarilar = [], _ilk_uyarilar(film, ogeler, master)
    for oid in ogeler:
        klasor = hedef / oid
        if oid == "kapilar_raporu":
            klasor.mkdir(parents=True, exist_ok=True)
            yol = klasor / "kapilar_raporu.json"
            _ortak.json_yaz(yol, _kapilar_raporu(film))
            kayitlar.append({"oge": oid, "yol": yol.relative_to(hedef).as_posix(), "kaynak": None,
                             "boyut": yol.stat().st_size, "sha256": _sha(yol)})
            continue
        dosyalar = _dosyalar(film, oid, master)
        if not dosyalar:
            uyarilar.append(f"{oid}: secildi ama dosya yok, pakete girmedi")
            continue
        kayitlar += [_kopyala(film, hedef, oid, kaynak, kaynak.name) for kaynak in dosyalar]
    renk = _teslim_master.renk_dosyalari(film)
    if _teslim_master.renk_teslim(film) == "davinci" and not renk:
        uyarilar.append("DaVinci teslimi secili ama renk katmani (LUT/grade.json) yok; yalniz temiz master paketlendi.")
    kayitlar += [_kopyala(film, hedef, "renk", kaynak, ic) for kaynak, ic in renk]
    master_rel = master.relative_to(film).as_posix()
    manifest = {"film": film.name, "olusturma": datetime.datetime.now().isoformat(timespec="seconds"),
                "sinema_studyo": _ortak.SURUM, "ogeler": ogeler, "master": master_rel,
                "renk_teslim": _teslim_master.renk_teslim(film), "dosyalar": kayitlar, "uyarilar": uyarilar}
    _ortak.json_yaz(hedef / "manifest.json", manifest)
    return {"paket": hedef.relative_to(film).as_posix(), "dosya_sayisi": len(kayitlar), "master": master_rel,
            "uyarilar": uyarilar}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="komut", required=True)
    p = alt.add_parser("liste"); p.add_argument("film")
    p.add_argument("--master", help="acik master secimi: 08_teslim/masters altinda film-goreli yol")
    p.add_argument("--json", action="store_true")
    p = alt.add_parser("paket"); p.add_argument("film"); p.add_argument("--oge", action="append", default=[])
    p.add_argument("--master", help="acik master secimi: 08_teslim/masters altinda film-goreli yol")
    p.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    film = _ortak.film_yolu(a.film)
    sonuc = liste(film, master=a.master) if a.komut == "liste" else paket(film, a.oge, master=a.master)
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
