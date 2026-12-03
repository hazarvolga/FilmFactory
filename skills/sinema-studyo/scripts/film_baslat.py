#!/usr/bin/env python3
"""sinema-studyo: yeni film klasoru kurar (Python 3 standart kutuphane).

  film_baslat.py <slug> --baslik "Film Adi"
  film_baslat.py <slug> --baslik "Film Adi" --kok /baska/Filmler --dry-run

Klasor standardi: STATE.md, continuity.json, 00_brief .. 08_teslim (SKILL.md). CAPP sablonlari
(capp-templates.md) ilgili asama klasorlerine bolunur. Var olan hicbir dosyanin ustune yazilmaz;
yalniz eksik klasor ve dosyalar eklenir.
"""
import argparse
import datetime
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _look_dna  # noqa: E402
import _ortak  # noqa: E402

PKG = _ortak.SKILL_DIR

KLASORLER = [
    "00_brief", "01_bible", "02_senaryo",
    "03_previz/keyframes/_ref", "03_previz/animatic",
    "04_cekim/prompts", "04_cekim/raw", "04_cekim/takes", "04_cekim/sheets", "04_cekim/devir", "04_cekim/logs",
    "05_kurgu/rough", "05_kurgu/export",
    "06_ses/vo", "06_ses/sfx", "06_ses/muzik/cues", "06_ses/mix", "06_ses/stems",
    "06_ses/dublaj", "07_renk/luts", "08_teslim/sosyal", "08_teslim/afis", "08_teslim/altyazi",
    "08_teslim/basin_kiti", "09_arsiv",
    "07_renk", "08_teslim/4k", "08_teslim/masters",
]

SABLONLAR = {
    "STATE.md": "STATE.md",
    "continuity.json": "continuity.json",
    "00_brief/brief.md": "brief.md",
    "03_previz/shotlist.json": "shotlist.json",
    "05_kurgu/edit.json": "edit.json",
    "06_ses/sound.json": "sound.json",
    "06_ses/score_plan.json": "score_plan.json",
    "06_ses/mix/mix.json": "mix.json",
    "08_teslim/rights.json": "rights.json",
    "08_teslim/kunye.txt": "kunye.txt",
}

# capp-templates.md bolum numarasi -> hedef dosya
CAPP_BOLUM = {
    1: "01_bible/01-concept-logline.md",
    2: "01_bible/02-film-dna.md",
    3: "01_bible/03-world-bible.md",
    4: "01_bible/04-character-bible.md",
    5: "01_bible/05-look-bible.md",
    6: "02_senaryo/06-beat-sheet.md",
    7: "02_senaryo/07-scene-breakdown.md",
    8: "03_previz/08-storyboard.md",
    11: "05_kurgu/11-editing-bible.md",
    12: "06_ses/12-sound-music-bible.md",
    13: "08_teslim/13-delivery-checklist.md",
}

H3_TESLIM_SATIRI = ("- MiniMax H3 ciktisi varsa gosterim bolgesi lisansa uygun "
                    "(AB, Birlesik Krallik, Guney Kore, ABD degil).\n")


def capp_bolumleri():
    yol = PKG / "references" / "capp" / "capp-templates.md"
    metin = yol.read_text(encoding="utf-8")
    parcalar = re.split(r"^## (\d+)\. ", metin, flags=re.M)
    bolumler = {}
    for i in range(1, len(parcalar) - 1, 2):
        no = int(parcalar[i])
        govde = parcalar[i + 1]
        baslik, _, icerik = govde.partition("\n")
        bolumler[no] = (baslik.strip(), icerik.strip() + "\n")
    return bolumler


def yaz(hedef: Path, icerik: str, dry: bool, olusan: list):
    if hedef.exists():
        return
    olusan.append(hedef)
    if not dry:
        hedef.parent.mkdir(parents=True, exist_ok=True)
        hedef.write_text(icerik, encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slug", help="klasor adi: kucuk harf, rakam, tire (orn. santiye-tanitim)")
    ap.add_argument("--baslik", help="filmin gorunen adi (varsayilan: slug)")
    ap.add_argument("--kok", default=str(_ortak.film_kok()), help="filmlerin ana klasoru")
    ap.add_argument("--dry-run", action="store_true", help="hicbir sey yazmadan neyin olusacagini goster")
    a = ap.parse_args()

    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{1,60}", a.slug):
        sys.exit("HATA: slug yalniz kucuk harf, rakam, '-' ve '_' icerebilir (orn. santiye-tanitim).")
    baslik = a.baslik or a.slug
    film = Path(a.kok).expanduser().resolve() / a.slug
    degisken = {"{{SLUG}}": a.slug, "{{BASLIK}}": baslik, "{{TARIH}}": datetime.date.today().isoformat()}

    def doldur(s):
        for k, v in degisken.items():
            s = s.replace(k, v)
        return s

    olusan = []
    var_miydi = film.exists()
    for k in KLASORLER:
        d = film / k
        if not d.exists():
            olusan.append(d)
            if not a.dry_run:
                d.mkdir(parents=True, exist_ok=True)

    for hedef, kaynak in SABLONLAR.items():
        icerik = (PKG / "templates" / kaynak).read_text(encoding="utf-8")
        yaz(film / hedef, doldur(icerik), a.dry_run, olusan)

    for no, (baslik_capp, icerik) in capp_bolumleri().items():
        if no not in CAPP_BOLUM:
            continue
        if no == 13:
            icerik = icerik + H3_TESLIM_SATIRI
        govde = f"# {baslik_capp}: {baslik}\n\n> CAPP sablonu. Bos alanlari jenerik dolguyla doldurma.\n\n{icerik}"
        yaz(film / CAPP_BOLUM[no], govde, a.dry_run, olusan)

    look_dna_yol = film / _look_dna.DNA_REL
    if not look_dna_yol.exists():
        olusan.append(look_dna_yol)
        if not a.dry_run:
            _look_dna.kaydet(film, _look_dna.sablon())

    # Onay kapilari yalniz bu surumle ACILAN filmde zorunlu: var olan klasore hat surumu yazilmaz (_kapi.py).
    onay = film / "onaylar.json"
    if not var_miydi and not onay.exists():
        olusan.append(onay)
        if not a.dry_run:
            _ortak.json_yaz(onay, {"hat_surumu": _ortak.SURUM, "omurga_kapi": "engelle", "kip": "otomatik",
                                         "onaylar": {}, "atlamalar": []})

    durum = "VAR (yalniz eksikler eklendi)" if var_miydi else "YENI"
    print(f"Film klasoru: {film} [{durum}]{' (dry-run)' if a.dry_run else ''}")
    if not olusan:
        print("Eksik bir sey yok; hicbir dosyaya dokunulmadi.")
    for p in olusan:
        print(("  + " if p.suffix else "  / ") + str(p.relative_to(film)))
    print("Siradaki adim: 00_brief/brief.md zorunlu alanlari (amac, sure, platform, bolge, GPU butcesi), sonra 'durum'.")


if __name__ == "__main__":
    main()
