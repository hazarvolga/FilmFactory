#!/usr/bin/env python3
"""sinema-studyo arsiv: yeniden uretilebilir proje arsivi.

  arsiv.py paketle <film> [--medya yok|secili|tam] [--hash-modeller] [--zip]
        09_arsiv/<slug>_<tarih>/: tum plan dosyalari, promptlar, seed'ler, take-log, yan kayitlar,
        manifest.json (surumler, modeller, her dosyanin sha256'si) ve YENIDEN_URET.md
        --medya secili: SECILDI take'ler, secili cue'lar, MX, stem'ler, master'lar; tam: 04_cekim/raw haric her sey
  arsiv.py dogrula <arsiv klasoru veya .zip>          manifest'teki sha256'larla karsilastirir
  arsiv.py boyut <film> [--json]                      toplam, temizlenebilir ve korunacak bayt boyutlari
  arsiv.py temizle <film> [--dry-run] [--kalici] [--json]
                                                      ara dosyalari Cop Sepeti'ne tasir (--kalici ile siler)
  arsiv.py sil <film> --onay <slug> [--dry-run] [--kalici] [--json]
                                                      tum proje klasorunu Cop Sepeti'ne tasir (--kalici ile siler)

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


KORUNAN_KOKLER = frozenset({"08_teslim", "09_arsiv", "00_brief", "02_senaryo", "continuity.json", "STATE.md", "onaylar.json"})
TEMIZLENECEK_KLASORLER = (
    "04_cekim/takes",
    "04_cekim/raw",
    "04_cekim/sheets",
    "03_previz/keyframes",
    "05_kurgu/export",
)
SES_UZANTILARI = frozenset({".wav", ".mp3", ".flac"})
FINAL_UZANTILARI = frozenset({".mp4", ".mov", ".mkv"})


def _cop_koku():
    env_yol = os.environ.get("SINEMA_TRASH_DIR")
    if env_yol:
        return Path(env_yol).expanduser()
    return Path.home() / ".Trash"


def _benzersiz_yol(kok, ad):
    hedef = kok / ad
    i = 1
    while hedef.exists():
        hedef = kok / f"{ad}_{i}"
        i += 1
    return hedef


def _guvenli_boyut(p):
    try:
        if p.is_symlink() or not p.is_file():
            return 0
        return p.stat().st_size
    except OSError:
        return 0


def _klasor_boyutu(p):
    if p.is_symlink():
        return 0
    if p.is_file():
        return _guvenli_boyut(p)
    toplam = 0
    for root, _, files in os.walk(p, followlinks=False):
        for fn in files:
            toplam += _guvenli_boyut(Path(root) / fn)
    return toplam


def _korunan_mi(rel_parts):
    return bool(rel_parts) and rel_parts[0] in KORUNAN_KOKLER


def _alt_yol_mu(yol, ustler):
    for u in ustler:
        try:
            yol.relative_to(u)
            return True
        except ValueError:
            continue
    return False


def boyut_hesapla(film):
    """Film klasorundeki toplam, temizlenebilir ve korunacak baytlari ile hedef yollari hesaplar."""
    film = Path(film).resolve()
    if not film.exists() or not film.is_dir():
        raise FileNotFoundError(f"film klasoru bulunamadi: {film}")

    toplam_bayt = _klasor_boyutu(film)

    # Final teslim videolari (08_teslim/ altinda .mp4/.mov/.mkv)
    final_dosyalar = []
    teslim_dir = film / "08_teslim"
    if teslim_dir.is_dir():
        for root, _, files in os.walk(teslim_dir, followlinks=False):
            for fn in files:
                p = Path(root) / fn
                if not p.is_symlink() and p.suffix.lower() in FINAL_UZANTILARI:
                    final_dosyalar.append(p.relative_to(film).as_posix())
    final_dosyalar.sort()

    # Temizlenecek klasorler ve dosyalar (korunan kokler asla dahil edilmez)
    secilen_klasorler = []
    for rel in TEMIZLENECEK_KLASORLER:
        p = film / rel
        if p.is_dir() and not p.is_symlink():
            secilen_klasorler.append(p)

    # Korunan kokler disindaki tum _eski_v* klasorleri
    for root, dirs, _ in os.walk(film, followlinks=False):
        root_p = Path(root)
        rel_root = root_p.relative_to(film)
        if rel_root.parts and _korunan_mi(rel_root.parts):
            dirs[:] = []
            continue
        secilen_alt = []
        for d in list(dirs):
            dp = root_p / d
            rel_d = dp.relative_to(film)
            if _korunan_mi(rel_d.parts):
                dirs.remove(d)
                continue
            if d.startswith("_eski_v") and not dp.is_symlink():
                if not _alt_yol_mu(dp, secilen_klasorler):
                    secilen_klasorler.append(dp)
                secilen_alt.append(d)
        for d in secilen_alt:
            dirs.remove(d)

    # 06_ses/ altindaki .wav/.mp3/.flac dosyalari (.json/.md/.mid korunur)
    secilen_dosyalar = []
    ses_dir = film / "06_ses"
    if ses_dir.is_dir():
        for root, dirs, files in os.walk(ses_dir, followlinks=False):
            root_p = Path(root)
            if _alt_yol_mu(root_p, secilen_klasorler):
                dirs[:] = []
                continue
            for fn in files:
                fp = root_p / fn
                if not fp.is_symlink() and fp.suffix.lower() in SES_UZANTILARI:
                    secilen_dosyalar.append(fp)

    temizlenecek_nesneler = sorted(set(secilen_klasorler) | set(secilen_dosyalar), key=lambda x: x.relative_to(film).as_posix())
    temizlenebilir_bayt = sum(_klasor_boyutu(x) for x in temizlenecek_nesneler)
    korunacak_bayt = max(0, toplam_bayt - temizlenebilir_bayt)

    return {
        "film": film.name,
        "toplam_bayt": toplam_bayt,
        "temizlenebilir_bayt": temizlenebilir_bayt,
        "korunacak_bayt": korunacak_bayt,
        "final_var": bool(final_dosyalar),
        "final_dosyalar": final_dosyalar,
        "temizlenecek_yollar": [x.relative_to(film).as_posix() for x in temizlenecek_nesneler],
    }


def _bayt_fmt(b):
    if b >= 1024 ** 3:
        return f"{b / (1024 ** 3):.2f} GB"
    if b >= 1024 ** 2:
        return f"{b / (1024 ** 2):.1f} MB"
    if b >= 1024:
        return f"{b / 1024:.1f} KB"
    return f"{b} B"


def k_boyut(a):
    film = _ortak.film_yolu(a.film)
    try:
        rapor = boyut_hesapla(film)
    except FileNotFoundError as e:
        print(f"HATA: {e}", file=sys.stderr)
        sys.exit(2)
    if a.as_json:
        print(json.dumps(rapor, ensure_ascii=False, indent=2))
        return
    print(f"Film: {rapor['film']}")
    print(f"  Toplam         : {_bayt_fmt(rapor['toplam_bayt'])} ({rapor['toplam_bayt']} B)")
    print(f"  Temizlenebilir : {_bayt_fmt(rapor['temizlenebilir_bayt'])} ({len(rapor['temizlenecek_yollar'])} oge)")
    print(f"  Korunacak      : {_bayt_fmt(rapor['korunacak_bayt'])}")
    print(f"  Final teslim   : {'VAR' if rapor['final_var'] else 'YOK'} ({len(rapor['final_dosyalar'])} video)")


def k_temizle(a):
    film = _ortak.film_yolu(a.film)
    try:
        bilgi = boyut_hesapla(film)
    except FileNotFoundError as e:
        print(f"HATA: {e}", file=sys.stderr)
        sys.exit(2)

    yollar = bilgi["temizlenecek_yollar"]
    rapor = {
        "film": bilgi["film"],
        "komut": "temizle",
        "durum": "bos" if not yollar else ("dry-run" if a.dry_run else "tamam"),
        "dry_run": bool(a.dry_run),
        "kalici": bool(a.kalici),
        "final_var": bilgi["final_var"],
        "final_dosyalar": bilgi["final_dosyalar"],
        "temizlenen_bayt": bilgi["temizlenebilir_bayt"],
        "korunacak_bayt": bilgi["korunacak_bayt"],
        "temizlenen_yollar": yollar,
        "cop_yolu": None,
    }

    if yollar and not a.dry_run:
        if a.kalici:
            for rel in yollar:
                src = film / rel
                if src.is_dir() and not src.is_symlink():
                    shutil.rmtree(src)
                elif src.exists() or src.is_symlink():
                    src.unlink()
        else:
            cop_kok = _cop_koku()
            cop_kok.mkdir(parents=True, exist_ok=True)
            damga = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
            cop_hedef = _benzersiz_yol(cop_kok, f"{film.name}_ara_{damga}")
            cop_hedef.mkdir(parents=True, exist_ok=True)
            for rel in yollar:
                src = film / rel
                if not src.exists():
                    continue
                dst = cop_hedef / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(src), str(dst))
            rapor["cop_yolu"] = str(cop_hedef)

    if a.as_json:
        print(json.dumps(rapor, ensure_ascii=False, indent=2))
        return
    if not yollar:
        print(f"{rapor['film']}: temizlenecek ara dosya yok.")
        return
    eylem = "temizlenecek (dry-run)" if a.dry_run else ("kalici silindi" if a.kalici else f"Cop Sepeti'ne tasindi: {rapor['cop_yolu']}")
    print(f"{rapor['film']}: {len(yollar)} oge ({_bayt_fmt(rapor['temizlenen_bayt'])}) {eylem}.")


def k_sil(a):
    film = _ortak.film_yolu(a.film)
    if not film.exists() or not film.is_dir():
        print(f"HATA: film klasoru bulunamadi: {film}", file=sys.stderr)
        sys.exit(2)
    if (a.onay or "").strip() != film.name:
        print(
            f"HATA: silme onayi uyusmuyor (--onay '{a.onay or ''}' != '{film.name}'). "
            "Tum projeyi silmek icin tam klasor adini --onay ile verin.",
            file=sys.stderr,
        )
        sys.exit(2)

    toplam = _klasor_boyutu(film)
    rapor = {
        "film": film.name,
        "komut": "sil",
        "durum": "dry-run" if a.dry_run else "tamam",
        "dry_run": bool(a.dry_run),
        "kalici": bool(a.kalici),
        "silinen_bayt": toplam,
        "cop_yolu": None,
    }

    if not a.dry_run:
        if a.kalici:
            shutil.rmtree(film)
        else:
            cop_kok = _cop_koku()
            cop_kok.mkdir(parents=True, exist_ok=True)
            damga = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
            cop_hedef = _benzersiz_yol(cop_kok, f"{film.name}_{damga}")
            shutil.move(str(film), str(cop_hedef))
            rapor["cop_yolu"] = str(cop_hedef)

    if a.as_json:
        print(json.dumps(rapor, ensure_ascii=False, indent=2))
        return
    eylem = "silinecek (dry-run)" if a.dry_run else ("kalici silindi" if a.kalici else f"Cop Sepeti'ne tasindi: {rapor['cop_yolu']}")
    print(f"{rapor['film']}: {_bayt_fmt(toplam)} {eylem}.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="komut", required=True)
    p = alt.add_parser("paketle"); p.add_argument("film"); p.add_argument("--medya", choices=["yok", "secili", "tam"], default="secili")
    p.add_argument("--hash-modeller", action="store_true", help="~30 GiB model dosyalarinin sha256'si (yavas)")
    p.add_argument("--zip", action="store_true")
    p.add_argument("--kapi-atla", metavar="GEREKCE", help="kapiyi yonetmenin acik gerekcesiyle atla; onaylar.json ve durum raporuna yazilir")
    p = alt.add_parser("dogrula"); p.add_argument("yol")
    p = alt.add_parser("boyut"); p.add_argument("film"); p.add_argument("--json", dest="as_json", action="store_true")
    p = alt.add_parser("temizle"); p.add_argument("film")
    p.add_argument("--dry-run", action="store_true"); p.add_argument("--kalici", action="store_true")
    p.add_argument("--json", dest="as_json", action="store_true")
    p = alt.add_parser("sil"); p.add_argument("film"); p.add_argument("--onay", required=True)
    p.add_argument("--dry-run", action="store_true"); p.add_argument("--kalici", action="store_true")
    p.add_argument("--json", dest="as_json", action="store_true")
    a = ap.parse_args()
    {"paketle": k_paketle, "dogrula": k_dogrula, "boyut": k_boyut, "temizle": k_temizle, "sil": k_sil}[a.komut](a)


if __name__ == "__main__":
    main()
