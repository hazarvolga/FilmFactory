"""color.py renk katmani alt komutlari: baslangic, ayarla, teslim, davinci-paket (07_renk/grade.json).

  color.py baslangic <film> [--yaz] [--yeniden]     Look DNA'dan baslangic LUT'u (yazmadan onizleme JSON'u)
  color.py ayarla <film> --hedef default|sahne:N|plan:ID [--lut L] [--strength S] [--extra E] [--sil]
  color.py teslim <film> ic|davinci                  ic renkli master (varsayilan) ya da DaVinci icin temiz + LUT
  color.py davinci-paket <film>                      08_teslim/davinci/<zaman>/: LUT'lar, grade.json, renk_haritasi.csv
"""
from __future__ import annotations

import csv
import json
import shutil
import sys
import time
from pathlib import Path

import _ortak
import _renk

DAVINCI_REL = "08_teslim/davinci"
CIKIS_DEFAULT_DOLU = 3


def _yaz_json(veri: dict) -> None:
    print(json.dumps(veri, ensure_ascii=False, indent=1))


def _film(arg: str) -> Path:
    film = _ortak.film_yolu(arg)
    if not film.is_dir():
        sys.exit(f"Film klasoru yok: {film}")
    return film


def _oku(film: Path) -> dict | None:
    try:
        return _renk.oku(film)[0]
    except _renk.RenkHatasi as e:
        sys.exit(str(e))


def k_baslangic(a) -> None:
    import color

    film = _film(a.film)
    oneri = _renk.baslangic_oner(film)
    mevcut = _oku(film)
    if not a.yaz:
        _yaz_json({"yazildi": False, "oneri": oneri, "mevcut_default": (mevcut or {}).get("default") or None})
        return
    if mevcut and mevcut.get("default") and not a.yeniden:
        print("grade.json'da dolu bir default var; ezmek icin --yeniden verin.", file=sys.stderr)
        sys.exit(CIKIS_DEFAULT_DOLU)
    color.lut_yaz(film / oneri["lut"], oneri["preset"], oneri["params"])
    yeni = json.loads(json.dumps(mevcut)) if mevcut else {"kaynak": "otomatik", "teslim": "ic"}
    yeni["default"] = {"lut": oneri["lut"], "strength": oneri["strength"]}
    try:
        grade, uyarilar = _renk.yaz(film, yeni)
    except _renk.RenkHatasi as e:
        sys.exit(str(e))
    _yaz_json({"yazildi": True, "oneri": oneri, "grade": grade, "uyarilar": uyarilar})


def _hedef_coz(hedef: str) -> tuple[str, str | None]:
    if hedef == "default":
        return "default", None
    tur, _, anahtar = hedef.partition(":")
    alan = {"sahne": "scenes", "plan": "shots"}.get(tur)
    if not alan or not anahtar:
        sys.exit(f"--hedef default, sahne:N ya da plan:ID olmali: {hedef!r}")
    return alan, anahtar


def k_ayarla(a) -> None:
    film = _film(a.film)
    alan, anahtar = _hedef_coz(a.hedef)
    degisiklik = {k: v for k, v in (("lut", a.lut), ("strength", a.strength), ("extra", a.extra)) if v is not None}
    if not degisiklik and not a.sil:
        sys.exit("En az biri gerekli: --lut, --strength, --extra ya da --sil.")

    def fn(g: dict) -> None:
        if alan == "default":
            g["default"] = {} if a.sil else {**(g.get("default") or {}), **degisiklik}
            return
        harita = dict(g.get(alan) or {})
        if a.sil:
            harita.pop(anahtar, None)
        else:
            harita[anahtar] = {**(harita.get(anahtar) or {}), **degisiklik}
        g[alan] = harita

    _oku(film)
    try:
        grade, uyarilar = _renk.guncelle(film, fn)
    except _renk.RenkHatasi as e:
        sys.exit(str(e))
    _yaz_json({"grade": grade, "uyarilar": uyarilar})


def k_teslim(a) -> None:
    film = _film(a.film)
    _oku(film)
    try:
        grade, uyarilar = _renk.guncelle(film, lambda g: g.update(teslim=a.teslim))
    except _renk.RenkHatasi as e:
        sys.exit(str(e))
    _yaz_json({"teslim": grade["teslim"], "uyarilar": uyarilar})


def _paket_adi(lut_rel: str, guc: float) -> str:
    """Paket icindeki LUT adi: alt klasor '__' ile, guc < 1 ise _s<guc 4 basamak> eki (orn. a_s0p8000.cube)."""
    taban = lut_rel[len(_renk.LUT_REL) + 1:-len(".cube")].replace("/", "__")
    return f"{taban}.cube" if guc >= 0.999 else f"{taban}_s{guc:.4f}".replace(".", "p") + ".cube"


def _paket_klasoru(film: Path) -> Path:
    """Her paket kendi zaman damgali klasorune yazilir: eski paket silinmez, bayat LUT karismaz."""
    damga = time.strftime("%Y%m%d-%H%M%S")
    kok = film / DAVINCI_REL / damga
    n = 2
    while kok.exists():
        kok, n = film / DAVINCI_REL / f"{damga}-{n}", n + 1
    return kok


def k_davinci_paket(a) -> None:
    """DaVinci icin: gucu gomulu LUT kopyalari, grade.json ve plan -> LUT tablosu. Temiz master ayrica aktarilir."""
    film = _film(a.film)
    grade = _oku(film)
    if not _renk.lut_var(grade):
        sys.exit(_renk.BOS_KATMAN_MESAJI)
    kok = _paket_klasoru(film)
    (kok / "luts").mkdir(parents=True)
    kopyalanan: dict[tuple[str, float], str] = {}

    def paketle(lut: str, guc: float) -> str:
        anahtar = (lut, guc)
        if anahtar not in kopyalanan:
            etkin = _renk.karisik_lut(film, lut, guc)
            ad = _paket_adi(lut, guc)
            shutil.copy2(etkin, kok / "luts" / ad)
            kopyalanan[anahtar] = f"luts/{ad}"
        return kopyalanan[anahtar]

    satirlar = []
    try:
        for p in _renk.planlar(film, grade):
            lut = paketle(p["lut"], p["strength"]) if p["lut"] else ""
            satirlar.append({"shot_id": p["shot_id"], "sahne": p["sahne"], "lut": lut, "strength": p["strength"],
                             "extra": p["extra"], "katman": p["katman"] or ""})
        varsayilan = grade.get("default") or {}
        if varsayilan.get("lut"):
            paketle(varsayilan["lut"], float(varsayilan.get("strength", 1.0)))
    except _renk.RenkHatasi as e:
        sys.exit(str(e))
    shutil.copy2(film / _renk.GRADE_REL, kok / "grade.json")
    with open(kok / "renk_haritasi.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["shot_id", "sahne", "lut", "strength", "extra", "katman"])
        w.writeheader()
        w.writerows(satirlar)
    dosyalar = sorted(p.relative_to(film).as_posix() for p in kok.rglob("*") if p.is_file())
    _yaz_json({"klasor": kok.relative_to(film).as_posix(), "dosyalar": dosyalar, "plan_sayisi": len(satirlar),
               "not": "Resolve: temiz master'i ice aktarin, her plana renk_haritasi.csv'deki LUT'u verin; "
                      "extra (eq/colorbalance) ayarlari elle uygulanir."})


def ekle(sp) -> dict:
    """color.py ayristiricisina alt komutlari ekler; komut -> islev haritasi dondurur."""
    p = sp.add_parser("baslangic", help="Look DNA'dan baslangic LUT'u")
    p.add_argument("film")
    p.add_argument("--yaz", action="store_true")
    p.add_argument("--yeniden", action="store_true", help="dolu default'u ez")
    p = sp.add_parser("ayarla", help="grade.json ogesi yaz/sil")
    p.add_argument("film")
    p.add_argument("--hedef", required=True, help="default | sahne:N | plan:ID")
    p.add_argument("--lut")
    p.add_argument("--strength", type=float)
    p.add_argument("--extra")
    p.add_argument("--sil", action="store_true")
    p = sp.add_parser("teslim", help="teslim bicimi")
    p.add_argument("film")
    p.add_argument("teslim", choices=list(_renk.TESLIMLER))
    p = sp.add_parser("davinci-paket", help="08_teslim/davinci paketi")
    p.add_argument("film")
    return {"baslangic": k_baslangic, "ayarla": k_ayarla, "teslim": k_teslim, "davinci-paket": k_davinci_paket}
