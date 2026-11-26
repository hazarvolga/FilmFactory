#!/usr/bin/env python3
"""sinema-studyo arsiv: yeniden uretilebilir proje arsivi.

  arsiv.py paketle <film> [--medya yok|secili|tam] [--hash-modeller] [--zip]
        09_arsiv/<slug>_<tarih>/: tum plan dosyalari, promptlar, seed'ler, take-log, yan kayitlar,
        manifest.json (surumler, modeller, her dosyanin sha256'si) ve YENIDEN_URET.md
        --medya secili: SECILDI take'ler, secili cue'lar, MX, stem'ler, master'lar; tam: 04_cekim/raw haric her sey
  arsiv.py dogrula <arsiv klasoru veya .zip>          manifest'teki sha256'larla karsilastirir

Not: ayni seed + prompt + model dosyasi + motor surumu ayni sonucu verir; farkli donanim/surumde kucuk sapma olabilir
(H3 '--rng cpu' ile seed'e sadiktir; ACE-Step ve FLUX icin [denenmedi]).
"""
import argparse
import datetime
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ortak  # noqa: E402
from _ortak import json_oku  # noqa: E402

PLAN = ["STATE.md", "continuity.json", "00_brief", "01_bible", "02_senaryo", "03_previz/shotlist.json",
        "03_previz/storyboard_p*.png", "03_previz/keyframes", "04_cekim/take-log.csv", "04_cekim/prompts",
        "04_cekim/sheets", "05_kurgu/*.json", "05_kurgu/*.md", "05_kurgu/export", "06_ses/*.json", "06_ses/mix/mix.json",
        "06_ses/**/*.wav.json", "06_ses/**/qc.md", "06_ses/**/maket.mid", "07_renk/*.json", "07_renk/luts",
        "08_teslim/rights.json", "08_teslim/LICENSE_REPORT.md", "08_teslim/kunye.txt", "08_teslim/altyazi",
        "08_teslim/basin_kiti/basin_kiti.md"]


def sha(p, blok=1 << 20):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while True:
            b = f.read(blok)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def topla(film, desen):
    if any(c in desen for c in "*?"):
        return [p for p in film.glob(desen) if p.is_file()]
    p = film / desen
    if p.is_dir():
        return [x for x in p.rglob("*") if x.is_file()]
    return [p] if p.exists() else []


def surumler():
    s = {"sinema_studyo": _ortak.SURUM, "python": sys.version.split()[0], "platform": platform.platform(),
         "makine": platform.machine()}
    r = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True)
    s["ffmpeg"] = r.stdout.splitlines()[0] if r.returncode == 0 else None
    try:
        with urllib.request.urlopen(_ortak.mlx_url() + "/v1/models", timeout=3) as r:
            s["mlx_serve_modeller"] = [{"id": m.get("id"), "yetenek": m.get("capabilities")} for m in json.load(r).get("data", [])]
    except Exception:  # noqa: BLE001
        s["mlx_serve_modeller"] = "ulasilamadi"
    vt = _ortak.vt_root()
    if vt.exists():
        g = subprocess.run(["git", "-C", str(vt), "rev-parse", "HEAD"], capture_output=True, text=True)
        s["videoturko_git"] = g.stdout.strip() or None
    return s


def model_dosyalari(hashle):
    vt = _ortak.vt_root() / "model"
    out = []
    if vt.exists():
        for p in sorted(vt.glob("*")):
            if p.is_file():
                out.append({"dosya": p.name, "boyut": p.stat().st_size, "sha256": sha(p) if hashle else None})
    return out


def yeniden_uret(film):
    sat = [f"# Yeniden üretim: {film.name}", "",
           "Her satır, seçili çıktıyı aynı seed ve prompt ile yeniden üretir. Önce `sinema.py doctor` ile sürümleri",
           "manifest.json'dakilerle karşılaştır.", "", "## Seçili video take'leri", "",
           "| Plan | Katman | Seed | Prompt | Komut |", "|---|---|---|---|---|"]
    for r in _ortak.take_log(film):
        if r.get("karar", "").upper() != "SECILDI":
            continue
        pr = next(iter(sorted((film / "04_cekim" / "prompts").glob(f"{r['shot']}__p{r['prompt_hash']}*.txt"))), None) \
            if (film / "04_cekim" / "prompts").exists() else None
        motor = "motor" if "-" in r["take"].split("__")[1] else "cekim"
        kom = (f"sinema.py cekim Filmler/{film.name} --sadece {r['shot']} --katman {r['katman']} --seed {r['seed']}"
               if motor == "cekim" else f"sinema.py motor Filmler/{film.name} --motor {r['take'].split('__')[1].rsplit('-', 1)[0]} "
               f"--sadece {r['shot']} --seed {r['seed']}")
        sat.append(f"| {r['shot']} | {r['katman']} | {r['seed']} | `{pr.relative_to(film) if pr else r['prompt_hash']}` | `{kom}` |")
    sat += ["", "## Seçili müzik cue'ları", "", "| Cue | Dosya | Model | Seed | BPM | Ton | Görev |", "|---|---|---|---|---|---|---|"]
    cs = json_oku(film / "06_ses" / "cue_sheet.json", {"cues": []})
    for c in cs.get("cues", []):
        if not c.get("secili"):
            continue
        yan = film / (c["secili"] + ".json")
        m = json.loads(yan.read_text(encoding="utf-8")) if yan.exists() else {}
        sat.append(f"| {c['id']} | `{c['secili']}` | {m.get('model', '?')} | {m.get('seed', '?')} | {m.get('bpm', c.get('bpm'))} | "
                   f"{m.get('keyscale', c.get('keyscale'))} | {m.get('task', 'text2music')} |")
    sat += ["", "Müzik: `besteci maket` aynı score_plan ile aynı maketi üretir; `besteci uret --seed <seed> --aday 1` ile tekrar.", ""]
    return "\n".join(sat)


def k_paketle(a):
    film = _ortak.film_yolu(a.film)
    import _kapi
    _kapi.uygula(film, "TESLIM", "; ".join(_kapi.teslim_sorunlari(film)), False, a.kapi_atla, "arsiv paketle")
    tarih = datetime.datetime.now().strftime("%Y%m%d-%H%M")
    hedef = film / "09_arsiv" / f"{film.name}_{tarih}"
    dosyalar = set()
    for d in PLAN:
        dosyalar.update(topla(film, d))
    if a.medya in ("secili", "tam"):
        log = _ortak.take_log(film)
        for r in log:
            if r.get("karar", "").upper() == "SECILDI":
                for p in (film / "04_cekim" / "takes" / f"{r['take']}.mp4", film / "08_teslim" / "4k" / f"{r['take']}.mp4"):
                    if p.exists():
                        dosyalar.add(p)
        cs = json_oku(film / "06_ses" / "cue_sheet.json", {"cues": []})
        for c in cs.get("cues", []):
            if c.get("secili") and (film / c["secili"]).exists():
                dosyalar.add(film / c["secili"])
        for d in ("06_ses/muzik/MX_tam.wav", "06_ses/stems", "08_teslim/masters", "08_teslim/afis"):
            dosyalar.update(topla(film, d))
    if a.medya == "tam":
        for p in film.rglob("*"):
            if p.is_file() and "04_cekim/raw" not in str(p) and "09_arsiv" not in str(p):
                dosyalar.add(p)
    dosyalar = sorted(x for x in dosyalar if "09_arsiv" not in x.parts)
    kayit = []
    for p in dosyalar:
        rel = p.relative_to(film)
        q = hedef / rel
        q.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, q)
        kayit.append({"yol": str(rel), "boyut": p.stat().st_size, "sha256": sha(p)})
    sl = json_oku(film / "03_previz" / "shotlist.json", {"shots": []})
    motorlar = sorted({s.get("engine", _ortak.varsayilan_motor()) for s in sl.get("shots", [])})
    for prof in _ortak.ENGINES.glob("*.json"):
        if json.loads(prof.read_text())["name"] in motorlar or ("h3" in motorlar and prof.stem == "videoturko-h3"):
            (hedef / "_motor_profilleri").mkdir(exist_ok=True)
            shutil.copy2(prof, hedef / "_motor_profilleri" / prof.name)
    manifest = {"film": film.name, "olusturma": datetime.datetime.now().isoformat(timespec="seconds"), "medya": a.medya,
                "surumler": surumler(), "h3_model_dosyalari": model_dosyalari(a.hash_modeller),
                "meta": _ortak.film_meta(film), "dosyalar": kayit}
    _ortak.json_yaz(hedef / "manifest.json", manifest)
    (hedef / "YENIDEN_URET.md").write_text(yeniden_uret(film), encoding="utf-8")
    toplam = sum(k["boyut"] for k in kayit)
    print(f"arsiv: {hedef} ({len(kayit)} dosya, {toplam / 1e6:.1f} MB)")
    if a.zip:
        z = shutil.make_archive(str(hedef), "zip", root_dir=hedef.parent, base_dir=hedef.name)
        print(f"zip: {z}")


def k_dogrula(a):
    p = Path(a.yol)
    tmp = None
    if p.suffix == ".zip":
        tmp = Path(tempfile.mkdtemp(prefix="arsiv_"))
        with zipfile.ZipFile(p) as z:
            z.extractall(tmp)
        p = next(tmp.iterdir())
    m = json_oku(p / "manifest.json")
    bozuk, eksik = [], []
    for k in m["dosyalar"]:
        f = p / k["yol"]
        if not f.exists():
            eksik.append(k["yol"])
        elif sha(f) != k["sha256"]:
            bozuk.append(k["yol"])
    if tmp:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"{len(m['dosyalar'])} dosya: {len(eksik)} eksik, {len(bozuk)} bozuk")
    for x in eksik + bozuk:
        print("  " + x)
    sys.exit(1 if bozuk or eksik else 0)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="komut", required=True)
    p = alt.add_parser("paketle"); p.add_argument("film"); p.add_argument("--medya", choices=["yok", "secili", "tam"], default="secili")
    p.add_argument("--hash-modeller", action="store_true", help="~30 GiB model dosyalarinin sha256'si (yavas)")
    p.add_argument("--zip", action="store_true")
    p.add_argument("--kapi-atla", metavar="GEREKCE", help="kapiyi yonetmenin acik gerekcesiyle atla; onaylar.json ve durum raporuna yazilir")
    p = alt.add_parser("dogrula"); p.add_argument("yol")
    a = ap.parse_args()
    {"paketle": k_paketle, "dogrula": k_dogrula}[a.komut](a)


if __name__ == "__main__":
    main()
