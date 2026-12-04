#!/usr/bin/env python3
"""Color tools (stdlib + ffmpeg). Generated LUTs are standard .cube files usable in DaVinci Resolve, Premiere, FCP, OBS.

  color.py make   -o look.cube [--preset NAME] [--contrast 1.1 --saturation 0.9 --temp 0.05 --tint 0
                  --lift 0.02 --gamma 1.0 --gain 1.0 --shadows-tint 0,0.03,0.05 --highlights-tint 0.05,0.02,-0.03 --fade 0.03]
  color.py apply  <in> <lut.cube> -o out.mp4 [--strength 0.8]       grade a clip (strength = mix with original)
  color.py grade  <film> [--katman taslak|kilit|4k] [--force] [--dry-run]  LUT preview of every SECILDI take (07_renk/grade.json)
  color.py scopes <video> [--at 2.0] -o scopes.png                  frame + waveform + vectorscope + histogram
  color.py stats  <video>                                           mean luma/chroma/saturation (for matching)
  color.py match  <reference> [target] [--film F --plan ID --yaz]   eq/colorbalance filter toward reference (--yaz: shots.<ID>.extra)
  color.py scopes <take|video> --film F [--at 1.0]                  -> 07_renk/scopes/<ad>_<ms>ms.png

Presets: neutral, filmic_soft, teal_orange, bleach_bypass, warm_vintage, cool_night, noir_bw, music_video_punch, golden_hour, overcast_drama
07_renk/grade.json: {"kaynak": "otomatik|yonetmen", "teslim": "ic|davinci", "default": {"lut": "07_renk/luts/main.cube", "strength": 0.8},
                     "scenes": {"3": {"lut": "07_renk/luts/night.cube"}}, "shots": {"sc03_sh02": {"extra": "eq=brightness=0.03"}}}
  Dogrulama ve katman cozumu: _renk.py (lut yalniz 07_renk/luts/ altinda; extra yalniz eq/colorbalance, sayisal).
"""
import argparse, json, os, subprocess, sys

PRESETS = {
    "neutral": {},
    "filmic_soft": {"contrast": 1.05, "saturation": 0.92, "lift": 0.02, "fade": 0.02, "highlights_tint": (0.01, 0.005, -0.01)},
    "teal_orange": {"contrast": 1.12, "saturation": 1.05, "shadows_tint": (-0.03, 0.02, 0.05), "highlights_tint": (0.05, 0.02, -0.04)},
    "bleach_bypass": {"contrast": 1.3, "saturation": 0.45, "gamma": 0.95},
    "warm_vintage": {"contrast": 0.95, "saturation": 0.85, "temp": 0.06, "fade": 0.05, "lift": 0.03},
    "cool_night": {"contrast": 1.1, "saturation": 0.8, "temp": -0.08, "gain": 0.92, "shadows_tint": (-0.02, 0.0, 0.04)},
    "noir_bw": {"contrast": 1.35, "saturation": 0.0, "gamma": 0.95},
    "music_video_punch": {"contrast": 1.2, "saturation": 1.25, "shadows_tint": (0.02, -0.02, 0.05), "highlights_tint": (0.04, 0.0, 0.03)},
    "golden_hour": {"contrast": 1.05, "saturation": 1.1, "temp": 0.09, "tint": 0.01, "highlights_tint": (0.05, 0.03, -0.02)},
    "overcast_drama": {"contrast": 1.18, "saturation": 0.75, "temp": -0.03, "gamma": 0.97},
}

def clamp(x):
    return 0.0 if x < 0 else 1.0 if x > 1 else x

def transform(r, g, b, p):
    r += p["temp"]; b -= p["temp"]; g += p["tint"]
    out = []
    for c in (r, g, b):
        c = p["lift"] + c * (p["gain"] - p["lift"])
        c = clamp(c) ** (1.0 / p["gamma"])
        c = (c - 0.5) * p["contrast"] + 0.5  # linear contrast around mid grey
        c = 0.5 + (c - 0.5) * (1 - abs(c - 0.5) * 0.2 * (p["contrast"] - 1))  # soften clipping (filmic shoulder/toe)
        out.append(c)
    l = 0.2126 * out[0] + 0.7152 * out[1] + 0.0722 * out[2]
    out = [l + (c - l) * p["saturation"] for c in out]
    if p.get("subtractive"):
        chroma = max(out) - min(out)
        density = max(0.55, 1.0 - 0.22 * chroma * p["saturation"])
        out = [c * density for c in out]
    w_sh, w_hi = clamp(1 - l * 2), clamp(l * 2 - 1)
    out = [c + w_sh * p["shadows_tint"][i] + w_hi * p["highlights_tint"][i] for i, c in enumerate(out)]
    out = [p["fade"] + c * (1 - p["fade"]) for c in out]
    return [clamp(c) for c in out]

def lut_yaz(yol, preset="neutral", ayarlar=None, size=33):
    """preset + ayarlar (contrast, saturation, temp, ..., shadows_tint) ile .cube yazar; parametreleri dondurur."""
    p = {"contrast": 1.0, "saturation": 1.0, "temp": 0.0, "tint": 0.0, "lift": 0.0, "gamma": 1.0, "gain": 1.0,
         "shadows_tint": (0, 0, 0), "highlights_tint": (0, 0, 0), "fade": 0.0, "subtractive": False}
    p.update(PRESETS.get(preset, {}))
    p.update({k: tuple(v) if k.endswith("_tint") else v for k, v in (ayarlar or {}).items() if v is not None})
    n = size
    lines = [f'TITLE "{os.path.splitext(os.path.basename(str(yol)))[0]}"', f"LUT_3D_SIZE {n}", ""]
    for bi in range(n):
        for gi in range(n):
            for ri in range(n):
                r, g, b = transform(ri / (n - 1), gi / (n - 1), bi / (n - 1), p)
                lines.append(f"{r:.6f} {g:.6f} {b:.6f}")
    os.makedirs(os.path.dirname(os.path.abspath(str(yol))), exist_ok=True)
    with open(yol, "w") as f:
        f.write("\n".join(lines) + "\n")
    return p

def cmd_make(a):
    ayarlar = {k: getattr(a, k) for k in ("contrast", "saturation", "temp", "tint", "lift", "gamma", "gain", "fade")}
    if getattr(a, "subtractive", False):
        ayarlar["subtractive"] = True
    for k in ("shadows_tint", "highlights_tint"):
        v = getattr(a, k)
        if v:
            ayarlar[k] = tuple(float(x) for x in v.split(","))
    p = lut_yaz(a.o, a.preset, ayarlar, a.size)
    print(json.dumps({"lut": a.o, "size": a.size, "params": {k: v for k, v in p.items()}}))

def ff(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit("ffmpeg failed: " + r.stderr[-1200:])
    return r

def lut_filter(lut, strength, extra=""):
    lut_esc = lut.replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
    core = f"lut3d=file='{lut_esc}':interp=tetrahedral"
    if extra:
        core += "," + extra
    if strength >= 0.999:
        return core
    return f"split[o][g];[g]{core}[gr];[o][gr]blend=all_mode=normal:all_opacity={strength}"

def cmd_apply(a):
    vf = lut_filter(os.path.abspath(a.lut), a.strength)
    ff(["ffmpeg", "-v", "error", "-y", "-i", a.input, "-filter_complex", f"[0:v]{vf},format=yuv420p[v]", "-map", "[v]", "-map", "0:a?",
        "-c:v", "libx264", "-crf", "14", "-preset", "slow", "-c:a", "copy", a.o])
    print(json.dumps({"graded": a.o}))

def _renk_modulleri():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import _ortak, _renk
    return _ortak, _renk

def cmd_grade(a):
    """07_renk/grade.json ile take-log'daki SECILDI take'lere LUT uygular -> 07_renk/graded/<take>.mov (onizleme).
    Teslim icin ic renkli master `kurgu_cikar.py --surum master --renk` ile uretilir; bu cikti hizli onizlemedir."""
    _ortak, _renk = _renk_modulleri()
    film = str(_ortak.film_yolu(a.film))
    try:
        cfg, _ = _renk.oku(film)
    except _renk.RenkHatasi as e:
        sys.exit(str(e))
    if cfg is None:
        sys.exit("07_renk/grade.json yok. Renk ekranindan LUT secin ya da: sinema.py renk baslangic <film> --yaz")
    sl = _ortak.json_oku(os.path.join(film, "03_previz", "shotlist.json"), {"shots": []})
    log = _ortak.take_log(film)
    os.makedirs(os.path.join(film, "07_renk", "graded"), exist_ok=True)
    done = []
    for s in sl.get("shots", []):
        if a.katman == "4k":
            take = _ortak.secili_take(log, s["id"], "kilit") or _ortak.secili_take(log, s["id"])
        else:
            take = _ortak.secili_take(log, s["id"], a.katman) if a.katman else _ortak.secili_take(log, s["id"])
        if not take:
            continue
        src = os.path.join(film, "04_cekim", "takes", f"{take}.mp4")
        if a.katman == "4k":
            src = os.path.join(film, "08_teslim", "4k", f"{take}.mp4")
        if not os.path.exists(src):
            continue
        out = os.path.join(film, "07_renk", "graded", f"{take}.mov")
        if os.path.exists(out) and not a.force:
            continue
        c = _renk.coz(cfg, s["id"], s.get("scene", ""))
        if not c.get("lut"):
            continue
        if a.dry_run:   # dry-run diske yazmaz (guc gomulu LUT onbellegi de uretilmez)
            done.append({"take": take, "lut": c["lut"], "strength": c["strength"]}); continue
        try:
            lut = str(_renk.karisik_lut(film, c["lut"], float(c["strength"])))
        except _renk.RenkHatasi as e:
            sys.exit(f"{s['id']}: {e}")
        vf = lut_filter(os.path.abspath(lut), 1.0, c.get("extra", ""))
        ff(["ffmpeg", "-v", "error", "-y", "-i", src, "-filter_complex", f"[0:v]{vf},format=yuv420p[v]", "-map", "[v]", "-map", "0:a?",
            "-c:v", "libx264", "-crf", "12", "-preset", "slow", "-c:a", "pcm_s16le", out])
        done.append(os.path.basename(out))
    print(json.dumps({"graded": done, "dry_run": a.dry_run}, indent=1))

def video_coz(film, ad):
    """Take adi (04_cekim/takes/<ad>.mp4), film-goreli yol ya da mutlak yol -> var olan video yolu."""
    adaylar = [ad] if os.path.isabs(ad) else [os.path.join(film, ad), os.path.join(film, "04_cekim", "takes", f"{ad}.mp4")]
    for y in adaylar:
        if os.path.isfile(y):
            return y
    sys.exit(f"Video bulunamadi: {ad}")

def cmd_scopes(a):
    out, goster = a.o or "scopes.png", None
    video = a.video
    if a.film:
        _ortak, _ = _renk_modulleri()
        film = str(_ortak.film_yolu(a.film))
        video = video_coz(film, a.video)
        goster = f"07_renk/scopes/{os.path.splitext(os.path.basename(video))[0]}_{int(round(a.at * 1000))}ms.png"
        out = os.path.join(film, goster)
        os.makedirs(os.path.dirname(out), exist_ok=True)
    fc = ("[0:v]scale=640:-2,format=yuv444p,split=4[a][b][c][d];[b]waveform=mode=column:display=overlay:intensity=0.2,scale=640:360[w];"
          "[c]vectorscope=mode=color3,scale=360:360,pad=640:360:(ow-iw)/2:0[vs];[d]histogram=display_mode=overlay,scale=640:360[h];"
          "[a]scale=640:360[f];[f][w]hstack[top];[vs][h]hstack[bot];[top][bot]vstack[o]")
    ff(["ffmpeg", "-v", "error", "-y", "-ss", str(a.at), "-i", video, "-filter_complex", fc, "-map", "[o]", "-frames:v", "1", out])
    print(json.dumps({"scopes": goster or out, "layout": "top: frame | waveform ; bottom: vectorscope | histogram"}))

def stats(path):
    r = ff(["ffmpeg", "-v", "error", "-i", path, "-vf", "fps=4,signalstats,metadata=print:file=-", "-f", "null", "-"])
    vals = {}
    for line in r.stdout.splitlines():
        if "lavfi.signalstats." in line:
            k, v = line.split("lavfi.signalstats.")[1].split("=")
            vals.setdefault(k, []).append(float(v))
    keys = ("YAVG", "YLOW", "YHIGH", "UAVG", "VAVG", "SATAVG")
    return {k: round(sum(vals[k]) / len(vals[k]), 2) for k in keys if k in vals}

def cmd_stats(a):
    print(json.dumps(stats(a.video)))

def match_filtresi(reference, target):
    r, t = stats(reference), stats(target)
    rng_r, rng_t = max(1, r["YHIGH"] - r["YLOW"]), max(1, t["YHIGH"] - t["YLOW"])
    contrast = round(rng_r / rng_t, 3)
    bright = round((r["YAVG"] - t["YAVG"] * contrast + 128 * (contrast - 1)) / 255, 3)
    sat = round(r["SATAVG"] / max(1, t["SATAVG"]), 3)
    rr = round((r["VAVG"] - t["VAVG"]) / 255 * 2, 3)   # V (Cr) shift -> red midtones
    bb = round((r["UAVG"] - t["UAVG"]) / 255 * 2, 3)   # U (Cb) shift -> blue midtones
    _, _renk = _renk_modulleri()
    sinir = _renk.EXTRA_SINIRLARI
    ham = {"contrast": contrast, "brightness": bright, "saturation": sat, "rm": rr, "bm": bb}
    kirp = {k: min(max(v, sinir["eq" if k in sinir["eq"] else "colorbalance"][k][0]),
                   sinir["eq" if k in sinir["eq"] else "colorbalance"][k][1]) for k, v in ham.items()}
    kirpilan = sorted(k for k in ham if kirp[k] != ham[k])
    filt = (f"eq=contrast={kirp['contrast']:g}:brightness={kirp['brightness']:g}:saturation={kirp['saturation']:g},"
            f"colorbalance=rm={kirp['rm']:g}:bm={kirp['bm']:g}")
    return r, t, filt, kirpilan

def cmd_match(a):
    if not a.film:
        if not a.target:
            sys.exit("match: hedef video ya da --film F --plan ID gerekli.")
        r, t, filt, kirpilan = match_filtresi(a.reference, a.target)
        print(json.dumps({"reference": r, "target": t, "suggested_filter": filt, "kirpilan": kirpilan,
                          "use": "07_renk/grade.json shots.<id>.extra; ya da --film F --plan ID --yaz"}))
        return
    _ortak, _renk = _renk_modulleri()
    film = str(_ortak.film_yolu(a.film))
    ref = video_coz(film, a.reference)
    if a.target:
        hedef = video_coz(film, a.target)
    else:
        take = _ortak.secili_take(_ortak.take_log(film), a.plan) if a.plan else None
        if not take:
            sys.exit(f"match: {a.plan or '--plan'} icin SECILDI take yok; hedef video verin.")
        hedef = video_coz(film, take)
    r, t, filt, kirpilan = match_filtresi(ref, hedef)
    uyari = [f"Sinir disi deger kirpildi: {', '.join(kirpilan)} (gozle kontrol edin)."] if kirpilan else []
    sonuc = {"reference": r, "target": t, "suggested_filter": filt, "kirpilan": kirpilan, "yazildi": False, "uyarilar": uyari}
    if a.yaz:
        if not a.plan:
            sys.exit("match --yaz icin --plan ID gerekli.")
        def fn(g):
            shots = dict(g.get("shots") or {})
            shots[a.plan] = {**(shots.get(a.plan) or {}), "extra": filt}
            g["shots"] = shots
        try:
            _renk.oku(film)
            _, uyarilar = _renk.guncelle(film, fn)
        except _renk.RenkHatasi as e:
            sys.exit(f"Onerilen filtre yazilamadi: {e}")
        sonuc.update(yazildi=True, uyarilar=uyari + uyarilar)
    print(json.dumps(sonuc, ensure_ascii=False))

def main():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import _renk_komut
    ap = argparse.ArgumentParser(description=__doc__ + "\n" + (_renk_komut.__doc__ or ""), formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("make"); p.add_argument("-o", required=True); p.add_argument("--preset", default="neutral", choices=list(PRESETS))
    p.add_argument("--size", type=int, default=33)
    for k in ("contrast", "saturation", "temp", "tint", "lift", "gamma", "gain", "fade"):
        p.add_argument("--" + k, type=float)
    p.add_argument("--shadows-tint"); p.add_argument("--highlights-tint")
    p.add_argument("--subtractive", action="store_true", help="cikarmali CMY film yogunlugu doygunlugu (eklemeli RGB neon kirpmasini onler)")
    p = sp.add_parser("apply"); p.add_argument("input"); p.add_argument("lut"); p.add_argument("-o", required=True); p.add_argument("--strength", type=float, default=1.0)
    p = sp.add_parser("grade"); p.add_argument("film"); p.add_argument("--katman", choices=["taslak", "kilit", "4k"]); p.add_argument("--force", action="store_true"); p.add_argument("--dry-run", action="store_true")
    p = sp.add_parser("scopes"); p.add_argument("video"); p.add_argument("--at", type=float, default=1.0); p.add_argument("-o")
    p.add_argument("--film", help="video take adi/film-goreli; cikti 07_renk/scopes/<ad>_<ms>ms.png")
    p = sp.add_parser("stats"); p.add_argument("video")
    p = sp.add_parser("match"); p.add_argument("reference"); p.add_argument("target", nargs="?")
    p.add_argument("--film"); p.add_argument("--plan", help="hedef plan (SECILDI take); --yaz ile shots.<plan>.extra yazilir")
    p.add_argument("--yaz", action="store_true")
    islevler = {"make": cmd_make, "apply": cmd_apply, "grade": cmd_grade, "scopes": cmd_scopes, "stats": cmd_stats, "match": cmd_match}
    islevler.update(_renk_komut.ekle(sp))
    a = ap.parse_args()
    islevler[a.cmd](a)

if __name__ == "__main__":
    main()
