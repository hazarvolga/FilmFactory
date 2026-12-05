"""Teslim paketi master secimi ve renk katmani dosyalari.

Kural: 07_renk/grade.json `teslim` tercihi (ic -> `_RENK` master; davinci -> temiz `_LOOK0` master + LUT/grade dosyalari),
sonra en buyuk cozunurluk (ad icindeki 2160p/1080p/4k), sonra dosya boyutu, sonra en yeni. Acik secim yalniz
08_teslim/masters altindaki bir video olabilir.
"""
import re
from pathlib import Path

import _ortak

MASTERS_REL = "08_teslim/masters"
DAVINCI_REL = "08_teslim/davinci"
RENK_REL = "07_renk"
VIDEO = (".mp4", ".mov")
RENK_UZANTI = (".cube", ".cdl", ".ccc", ".cc")
_COZ_RE = re.compile(r"(?:^|_)(\d{3,4})p(?=_|$)", re.IGNORECASE)
_4K_RE = re.compile(r"(?:^|_)(?:4k|uhd)(?=_|$)", re.IGNORECASE)
TERCIH_TURU = {"ic": "renk", "davinci": "temiz"}


class MasterHatasi(ValueError):
    """Acik master secimi gecersiz."""


def renk_turu(ad):
    """`_RENK` ic renkli, `_LOOK0` temiz master; ikisi de yoksa None."""
    kok = Path(ad).stem.upper()
    if "_RENK" in kok:
        return "renk"
    if "_LOOK0" in kok:
        return "temiz"
    return None


def cozunurluk(ad):
    kok = Path(ad).stem
    m = _COZ_RE.search(kok)
    if m:
        return int(m.group(1))
    return 2160 if _4K_RE.search(kok) else None


def renk_teslim(film):
    grade = _ortak.json_oku(Path(film) / RENK_REL / "grade.json", {}) or {}
    tercih = grade.get("teslim") if isinstance(grade, dict) else None
    return tercih if tercih in TERCIH_TURU else "ic"


def _adaylar(film):
    kok = Path(film) / MASTERS_REL
    if not kok.is_dir():
        return []
    return sorted(p for p in kok.rglob("*") if p.is_file() and p.suffix.lower() in VIDEO)


def _anahtar(p, tur):
    st = p.stat()
    return (renk_turu(p.name) == tur, cozunurluk(p.name) or 0, st.st_size, st.st_mtime, p.name)


def onerilen(film):
    """Tercihe gore onerilen master (Path) ya da None."""
    adaylar = _adaylar(film)
    if not adaylar:
        return None
    tur = TERCIH_TURU[renk_teslim(film)]
    return max(adaylar, key=lambda p: _anahtar(p, tur))


def aday_listesi(film):
    film = Path(film)
    secilen = onerilen(film)
    return [{"rel_path": p.relative_to(film).as_posix(), "renk": renk_turu(p.name), "cozunurluk": cozunurluk(p.name),
             "boyut": p.stat().st_size, "onerilen": p == secilen} for p in _adaylar(film)]


def acik_master(film, rel):
    """Yonetmenin sectigi master: film-goreli, 08_teslim/masters altinda var olan bir video olmali."""
    film = Path(film).resolve()
    if not rel or Path(rel).is_absolute():
        raise MasterHatasi(f"gecersiz master yolu: {rel!r} (08_teslim/masters altinda film-goreli yol bekleniyor)")
    yol = (film / rel).resolve()
    kok = (film / MASTERS_REL).resolve()
    if not yol.is_relative_to(kok):
        raise MasterHatasi(f"master 08_teslim/masters altinda olmali: {rel}")
    if not yol.is_file() or yol.suffix.lower() not in VIDEO:
        raise MasterHatasi(f"master dosyasi bulunamadi ya da video degil: {rel}")
    return yol


def secim_uyarisi(film, secilen):
    """Tercih edilen turde master yoksa Turkce uyari; uygunsa None."""
    tercih = renk_teslim(film)
    if renk_turu(secilen.name) == TERCIH_TURU[tercih]:
        return None
    if tercih == "ic":
        return "Ic renk teslimi secili ama _RENK master yok; secilen master pakete girdi (sinema.py kurgu ... --renk)."
    return "DaVinci teslimi secili ama temiz _LOOK0 master yok; secilen master pakete girdi."


def _en_yeni_davinci(film):
    kok = Path(film) / DAVINCI_REL
    klasorler = sorted(p for p in kok.iterdir() if p.is_dir()) if kok.is_dir() else []
    return klasorler[-1] if klasorler else None


def renk_dosyalari(film):
    """DaVinci teslimi icin (kaynak, paket ici yol) listesi: en yeni 08_teslim/davinci paketi, yoksa 07_renk grade + LUT/CDL."""
    film = Path(film)
    if renk_teslim(film) != "davinci":
        return []
    dv = _en_yeni_davinci(film)
    if dv is not None:
        return [(p, p.relative_to(dv).as_posix()) for p in sorted(dv.rglob("*")) if p.is_file()]
    renk = film / RENK_REL
    sonuc = []
    if (renk / "grade.json").is_file():
        sonuc.append((renk / "grade.json", "grade.json"))
    if renk.is_dir():
        sonuc += [(p, p.relative_to(renk).as_posix()) for p in sorted(renk.rglob("*"))
                  if p.is_file() and p.suffix.lower() in RENK_UZANTI]
    return sonuc
