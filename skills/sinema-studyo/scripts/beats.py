#!/usr/bin/env python3
"""Beat map for music videos and music-driven edits (ffmpeg + numpy; librosa used if installed).

  beats.py analyze <song.wav|mp3> [-o beats.json] [--bpm-hint 120] [--meter 4]
      tempo, beat times, downbeat-aligned bar starts, energy sections (low/mid/high) with times
  beats.py plan <beats.json> --every 2 [--from 0 --to 60]
      cut grid: one cut every N beats -> list of shot lengths to feed the shot list
  beats.py snap <film> --beats beats.json [--max-shift 0.25] [--grid beat|bar] [--dry-run]
      moves each cut in 05_kurgu/edit.json (frames) to the nearest beat or bar line, keeps a .bak copy

The song is the master clock in a music video: plan shot durations from this file, not the other way round.
"""
import argparse, json, os, shutil, subprocess, sys

def load_audio(path, sr=22050):
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                         capture_output=True).stdout
    if not raw:
        sys.exit("could not decode audio")
    return np.frombuffer(raw, dtype=np.float32), sr

def analyze_numpy(y, sr, hint=None):
    """Spectral-flux onsets (hop 256 ~ 12 ms), autocorrelation tempo with sub-frame lag, then a least-squares
    beat grid snapped to nearby onset peaks. Accurate to ~1 frame at 24 fps on steady-tempo music."""
    import numpy as np
    n_fft, hop = 1024, 256
    win = np.hanning(n_fft)
    frames = 1 + (len(y) - n_fft) // hop
    idx = np.arange(n_fft)[None, :] + hop * np.arange(frames)[:, None]
    logm = np.log1p(10 * np.abs(np.fft.rfft(y[idx] * win, axis=1)))
    flux = np.concatenate([[0], np.maximum(0, np.diff(logm, axis=0)).sum(axis=1)])
    flux = (flux - flux.mean()) / (flux.std() + 1e-9)
    fr = sr / hop
    times = (np.arange(len(flux)) * hop + n_fft / 2) / sr - 0.5 * hop / sr   # frame centre, half-hop diff delay
    ac = np.correlate(flux, flux, mode="full")[len(flux) - 1:]
    lo, hi = int(fr * 60 / 200), int(fr * 60 / 60)
    lags = np.arange(lo, hi)
    weight = np.exp(-0.5 * (np.log2((60 * fr / lags) / (hint or 120))) ** 2)
    k = lo + int(np.argmax(ac[lo:hi] * weight))
    a_, b_, c_ = ac[k - 1], ac[k], ac[k + 1]
    lag = k + 0.5 * (a_ - c_) / (a_ - 2 * b_ + c_ + 1e-12)          # parabolic sub-frame lag
    period = lag / fr
    # phase: grid offset maximising onset strength
    phases = np.linspace(0, period, 200, endpoint=False)
    def score(ph):
        g = np.arange(ph, times[-1], period)
        return flux[np.clip(np.searchsorted(times, g), 0, len(flux) - 1)].sum()
    ph = phases[int(np.argmax([score(p) for p in phases]))]
    grid = np.arange(ph, times[-1], period)
    # snap each grid point to the strongest onset within +-12 % of a beat, then refit a straight line, repeat
    for _ in range(3):
        snapped = []
        for g in grid:
            m = (times > g - 0.12 * period) & (times < g + 0.12 * period)
            if m.any():
                j = np.where(m)[0][np.argmax(flux[m])]
                snapped.append(times[j] if flux[j] > 0.5 else g)
            else:
                snapped.append(g)
        snapped = np.array(snapped)
        i = np.arange(len(snapped))
        A = np.vstack([i, np.ones_like(i)]).T
        res = snapped - A @ np.linalg.lstsq(A, snapped, rcond=None)[0]
        keep = np.abs(res) < 0.06
        period, ph = np.linalg.lstsq(A[keep], snapped[keep], rcond=None)[0]
        grid = ph + period * i
    final = []
    for g in grid:   # final local snap (handles small drift), max 40 ms
        m = (times > g - 0.04) & (times < g + 0.04)
        if m.any():
            j = np.where(m)[0][np.argmax(flux[m])]
            final.append(float(times[j]) if flux[j] > 0.5 else float(g))
        else:
            final.append(float(g))
    while final and final[0] < 0:
        final.pop(0)
    return float(60 / period), final

def energy_sections(y, sr, win_s=2.0):
    import numpy as np
    n = int(sr * win_s)
    rms = np.array([np.sqrt(np.mean(y[i:i + n] ** 2)) for i in range(0, len(y) - n, n)])
    if len(rms) == 0:
        return []
    q1, q2 = np.quantile(rms, [0.33, 0.66])
    lab = ["low" if r < q1 else "mid" if r < q2 else "high" for r in rms]
    secs, start = [], 0
    for i in range(1, len(lab) + 1):
        if i == len(lab) or lab[i] != lab[start]:
            secs.append({"start": round(start * win_s, 2), "end": round(i * win_s, 2), "energy": lab[start]})
            start = i
    merged = []
    for s in secs:  # merge sections shorter than 4 s into the previous one
        if merged and s["end"] - s["start"] < 4:
            merged[-1]["end"] = s["end"]
        else:
            merged.append(s)
    return merged

def downbeat(y, sr, beats, meter):
    """Olcu basi fazi: her faz icin vurus anlarindaki dusuk frekans (<150 Hz) enerjisinin ortalamasi; en guclu faz."""
    import numpy as np
    if len(beats) < meter * 2:
        return 0
    n = 2048
    f = np.fft.rfftfreq(n, 1 / sr)
    dus = f < 150
    enerji = []
    for b in beats:
        i = int(b * sr)
        seg = y[i:i + n]
        if len(seg) < n:
            seg = np.pad(seg, (0, n - len(seg)))
        enerji.append(float(np.abs(np.fft.rfft(seg * np.hanning(n)))[dus].sum()))
    enerji = np.array(enerji)
    return int(np.argmax([enerji[k::meter].mean() for k in range(meter)]))

def cmd_analyze(a):
    y, sr = load_audio(a.song)
    try:
        import librosa
        bpm, frames = librosa.beat.beat_track(y=y.astype("float32"), sr=sr, start_bpm=a.bpm_hint or 120)
        beats = librosa.frames_to_time(frames, sr=sr).tolist()
        bpm = float(bpm if not hasattr(bpm, "__len__") else bpm[0]); method = "librosa"
    except ImportError:
        bpm, beats = analyze_numpy(y, sr, a.bpm_hint); method = "numpy"
    bar_bas = downbeat(y, sr, beats, a.meter)
    out = {"song": os.path.abspath(a.song), "duration": round(len(y) / sr, 3), "bpm": round(bpm, 2), "method": method,
           "meter": a.meter, "beat_seconds": round(60 / bpm, 4), "beats": [round(b, 3) for b in beats],
           "bars": [round(b, 3) for b in beats[bar_bas::a.meter]], "downbeat_index": bar_bas,
           "sections": energy_sections(y, sr)}
    p = a.o or os.path.splitext(a.song)[0] + "_beats.json"
    with open(p, "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({k: out[k] for k in ("bpm", "duration", "method")} | {"beats": len(out["beats"]), "sections": out["sections"], "file": p}))

def cmd_plan(a):
    b = json.load(open(a.beats))
    beats = [t for t in b["beats"] if a.start <= t <= (a.to or 1e9)]
    cuts = beats[::a.every]
    lengths = [round(cuts[i + 1] - cuts[i], 3) for i in range(len(cuts) - 1)]
    print(json.dumps({"every_n_beats": a.every, "cuts": cuts, "shot_lengths": lengths,
                      "note": "shots longer than the engine cap need two clips or a longer beat group"}, indent=1))

def cmd_snap(a):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import _ortak
    film = _ortak.film_yolu(a.film)
    bj = json.load(open(a.beats))
    izgara = bj["bars"] if a.grid == "bar" else bj["beats"]
    p = film / "05_kurgu" / "edit.json"
    ed = _ortak.json_oku(p)
    fps = int(ed.get("fps", 24))
    kes, _ = _ortak.kesmeler(film, ed)
    t, moved, rapor = 0.0, 0, []
    for k, (bas, son, shot) in zip(ed.get("klipler", []), kes):
        giris = int(k.get("giris", 0))
        cikis = int(k.get("cikis", giris + round((son - bas) * fps)))
        cut = t + (cikis - giris) / fps
        near = min(izgara, key=lambda x: abs(x - cut)) if izgara else cut
        kaydir = round((near - cut) * fps)
        if izgara and abs(near - cut) <= a.max_shift and kaydir and cikis + kaydir > giris + 5:
            rapor.append({"shot": shot, "kesme_sn": round(cut, 3), "hedef_sn": round(near, 3), "kare": kaydir})
            cikis += kaydir
            moved += 1
        k["giris"], k["cikis"] = giris, cikis
        t += (cikis - giris) / fps
    if not a.dry_run and moved:
        shutil.copy(p, p.with_suffix(".json.bak"))
        _ortak.json_yaz(p, ed)
    print(json.dumps({"clips": len(ed.get("klipler", [])), "snapped": moved, "grid": a.grid,
                      "max_shift": a.max_shift, "changes": rapor, "dry_run": a.dry_run}, indent=1))
    print("Not: cikis kare sayisi klibin kendi uzunlugunu asmamali; kurgu_cikar.py --dry-run ile dogrula.")

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("analyze"); p.add_argument("song"); p.add_argument("-o"); p.add_argument("--bpm-hint", type=float); p.add_argument("--meter", type=int, default=4)
    p = sp.add_parser("plan"); p.add_argument("beats"); p.add_argument("--every", type=int, default=2)
    p.add_argument("--from", dest="start", type=float, default=0); p.add_argument("--to", type=float, default=0)
    p = sp.add_parser("snap"); p.add_argument("film"); p.add_argument("--beats", required=True); p.add_argument("--max-shift", type=float, default=0.25)
    p.add_argument("--grid", choices=["beat", "bar"], default="beat"); p.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    {"analyze": cmd_analyze, "plan": cmd_plan, "snap": cmd_snap}[a.cmd](a)

if __name__ == "__main__":
    main()
