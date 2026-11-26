#!/usr/bin/env python3
"""sinema-studyo inceleme: zaman kodlu yonetmen notlari -> departman is listesi.

  inceleme.py not <film> --tc 00:00:12:05 --metin "muzik burada cok erken giriyor" [--departman muzik] [--yazar Ayse]
  inceleme.py ice-aktar <film> <markers.edl|notlar.csv>   DaVinci Resolve marker EDL'i veya 'tc,not' CSV'si
  inceleme.py liste <film>                                05_kurgu/is_listesi.md: departmana gore, onerilen komutla
  inceleme.py kapat <film> --id 3 [--cozum "kesme 4 kare one alindi"]
  inceleme.py isaretci <film>                             acik notlar -> Resolve marker EDL (Timeline > Import > Timeline Markers from EDL)

Notlar 05_kurgu/inceleme.json'da tutulur. Her not zaman cizelgesindeki plana ve cue'ya otomatik baglanir;
boylece "12. saniyedeki sorun" dogrudan "sc02_sh03'u yeniden cek" veya "1M2'nin 4.1-6.0 saniyesini repaint et" olur.
Resolve'da marker EDL disa aktarma: Timeline (sag tik) > Timelines > Export > Timeline Markers to EDL.
"""
import argparse
import csv
import datetime
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ortak  # noqa: E402
from _ortak import hata, json_oku, json_yaz  # noqa: E402

DEPARTMAN = [
    ("muzik", r"m[uü]zik|cue|tema|skor|melodi|tempo|beat|vuru[sş]"),
    ("ses", r"\bses|diyalog|vo\b|anlat|efekt|foley|miks|g[uü]r[uü]lt|duyul|ortam"),
    ("renk", r"renk|ton\b|s[ıi]cak|so[gğ]uk|kontrast|parlak|karanl[ıi]k|doygun|lut|grade"),
    ("kurgu", r"kesme|kes\b|ritim|uzun|k[ıi]sa|ge[cç]i[sş]|s[ıi]ra|kurgu|erken|ge[cç]\b"),
    ("altyazi", r"altyaz|[cç]eviri|dublaj|dudak"),
]


def yol(film):
    return film / "05_kurgu" / "inceleme.json"


def tahmin_departman(metin):
    t = metin.lower()
    for ad, desen in DEPARTMAN:
        if re.search(desen, t):
            return ad
    return "goruntu"


def not_ekle(film, sn, metin, departman=None, yazar="", kaynak="elle"):
    veri = json_oku(yol(film), {"notlar": []})
    shot, plan_sn = _ortak.shot_bul(film, sn)
    cue, cue_sn = _ortak.cue_bul_sn(film, sn)
    nid = max([n["id"] for n in veri["notlar"]] or [0]) + 1
    n = {"id": nid, "sn": round(sn, 3), "tc": _ortak.sn_tc(sn), "metin": metin.strip(),
         "departman": departman or tahmin_departman(metin), "shot": shot, "plan_sn": plan_sn, "cue": cue, "cue_sn": cue_sn,
         "yazar": yazar, "kaynak": kaynak, "durum": "acik", "tarih": datetime.date.today().isoformat()}
    veri["notlar"].append(n)
    json_yaz(yol(film), veri)
    return n


def k_not(a):
    film = _ortak.film_yolu(a.film)
    fps = int(_ortak.edit_oku(film).get("fps", 24))
    n = not_ekle(film, _ortak.tc_sn(a.tc, fps), a.metin, a.departman, a.yazar)
    print(f"#{n['id']} {n['tc']} [{n['departman']}] plan={n['shot']} (+{n['plan_sn']} sn) cue={n['cue']}: {n['metin']}")


def k_ice_aktar(a):
    film = _ortak.film_yolu(a.film)
    fps = int(_ortak.edit_oku(film).get("fps", 24))
    p = Path(a.dosya)
    kayit = []
    if p.suffix.lower() == ".csv":
        with open(p, newline="", encoding="utf-8-sig") as f:
            for r in csv.reader(f):
                if r and re.match(r"[\d:.;]+$", r[0].strip()):
                    kayit.append((_ortak.tc_sn(r[0], fps), ",".join(r[1:]).strip()))
    else:
        satirlar = p.read_text(encoding="utf-8", errors="replace").splitlines()
        son_tc = None
        for s in satirlar:
            m = re.match(r"\s*\d{3,}\s+\S+\s+\S+\s+\S+\s+([\d:;]{11})\s+([\d:;]{11})\s+([\d:;]{11})\s+([\d:;]{11})", s)
            if m:
                son_tc = m.group(3)
                continue
            mm = re.search(r"\|M:([^|]*)", s)
            if mm and son_tc:
                metin = mm.group(1).strip()
                not_ = re.search(r"\|N:([^|]*)", s)
                if not_ and not_.group(1).strip():
                    metin = f"{metin}: {not_.group(1).strip()}" if metin else not_.group(1).strip()
                kayit.append((_ortak.tc_sn(son_tc, fps), metin))
                son_tc = None
    if kayit and min(k[0] for k in kayit) >= 3600:
        kayit = [(t - 3600, m) for t, m in kayit]  # Resolve zaman cizelgesi 01:00:00:00'dan baslar
    for t, m in kayit:
        n = not_ekle(film, t, m, kaynak=p.name)
        print(f"#{n['id']} {n['tc']} [{n['departman']}] {n['shot']}: {n['metin']}")
    print(f"{len(kayit)} not ice aktarildi.")


def oneri(film, n):
    F = f"Filmler/{film.name}"
    d = n["departman"]
    if d == "muzik" and n["cue"]:
        b = max(0, n["cue_sn"] - 2)
        return f"`sinema.py besteci duzelt {F} --cue {n['cue']} --dosya <secili> --bas {b:.1f} --son {n['cue_sn'] + 2:.1f}` veya cue_sheet giris/hit duzelt + `besteci tempo`"
    if d == "kurgu":
        return f"`05_kurgu/edit.json` -> {n['shot']} giris/cikis; sonra `sinema.py kurgu {F}`"
    if d == "renk":
        return f"`07_renk/grade.json` -> shots.{n['shot']}; Resolve'da plan eslemesi (`renk match`)"
    if d == "ses":
        return f"`06_ses/mix/mix.json` ({n['tc']} civari); `sinema.py miks plan {F}`"
    if d == "altyazi":
        return f"`06_ses/dublaj.json` satiri; `sinema.py dublaj srt {F} --dil <dil>`"
    return f"yeniden cekim: `sinema.py cekim {F} --sadece {n['shot']} --seed 7,1234` (prompt/keyframe'i once duzelt)"


def k_liste(a):
    film = _ortak.film_yolu(a.film)
    veri = json_oku(yol(film), {"notlar": []})
    acik = [n for n in veri["notlar"] if n["durum"] == "acik"]
    md = [f"# Is listesi: {film.name}", "", f"{len(acik)} acik not, {len(veri['notlar']) - len(acik)} kapali. "
          f"Guncelleme: {datetime.datetime.now():%Y-%m-%d %H:%M}", ""]
    for dep in ("goruntu", "kurgu", "renk", "muzik", "ses", "altyazi"):
        grup = [n for n in acik if n["departman"] == dep]
        if not grup:
            continue
        md += [f"## {dep.capitalize()} ({len(grup)})", "", "| # | TC | Plan | Cue | Not | Onerilen islem |", "|---|---|---|---|---|---|"]
        for n in sorted(grup, key=lambda x: x["sn"]):
            md.append(f"| {n['id']} | {n['tc']} | {n['shot'] or '-'} | {n['cue'] or '-'} | {n['metin']} | {oneri(film, n)} |")
        md.append("")
    yeniden = sorted({n["shot"] for n in acik if n["departman"] == "goruntu" and n["shot"]})
    if yeniden:
        md += ["## Toplu yeniden cekim", "", f"`sinema.py cekim Filmler/{film.name} --sadece {','.join(yeniden)} --dry-run`", ""]
    out = film / "05_kurgu" / "is_listesi.md"
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    print(f"\n-> {out}")


def k_kapat(a):
    film = _ortak.film_yolu(a.film)
    veri = json_oku(yol(film))
    n = next((x for x in veri["notlar"] if x["id"] == a.id), None)
    if not n:
        hata(f"not yok: #{a.id}")
    n.update(durum="kapandi", cozum=a.cozum or "", kapanis=datetime.date.today().isoformat())
    json_yaz(yol(film), veri)
    print(f"#{a.id} kapandi.")


def k_isaretci(a):
    film = _ortak.film_yolu(a.film)
    fps = int(_ortak.edit_oku(film).get("fps", 24))
    veri = json_oku(yol(film), {"notlar": []})
    renk = {"goruntu": "Red", "kurgu": "Yellow", "renk": "Purple", "muzik": "Blue", "ses": "Green", "altyazi": "Cyan"}
    sat = [f"TITLE: {film.name} notlar", "FCM: NON-DROP FRAME", ""]
    for i, n in enumerate([x for x in veri["notlar"] if x["durum"] == "acik"], 1):
        tc = _ortak.sn_tc(n["sn"] + 3600, fps)
        tc2 = _ortak.sn_tc(n["sn"] + 3600 + 1 / fps, fps)
        sat.append(f"{i:03d}  001      V     C        {tc} {tc2} {tc} {tc2}  ")
        sat.append(f" |C:ResolveColor{renk.get(n['departman'], 'Red')} |M:#{n['id']} {n['departman']} |D:1 |N:{n['metin']}")
        sat.append("")
    out = film / "05_kurgu" / "export" / f"{film.name}_notlar.edl"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(sat), encoding="utf-8")
    print(f"marker EDL: {out} (Resolve: Timeline > Import > Timeline Markers from EDL)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="komut", required=True)
    p = alt.add_parser("not"); p.add_argument("film"); p.add_argument("--tc", required=True); p.add_argument("--metin", required=True)
    p.add_argument("--departman", choices=["goruntu", "kurgu", "renk", "muzik", "ses", "altyazi"]); p.add_argument("--yazar", default="")
    p = alt.add_parser("ice-aktar"); p.add_argument("film"); p.add_argument("dosya")
    p = alt.add_parser("liste"); p.add_argument("film")
    p = alt.add_parser("kapat"); p.add_argument("film"); p.add_argument("--id", type=int, required=True); p.add_argument("--cozum")
    p = alt.add_parser("isaretci"); p.add_argument("film")
    a = ap.parse_args()
    {"not": k_not, "ice-aktar": k_ice_aktar, "liste": k_liste, "kapat": k_kapat, "isaretci": k_isaretci}[a.komut](a)


if __name__ == "__main__":
    main()
