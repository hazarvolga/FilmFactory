#!/usr/bin/env python3
"""Mixing and loudness (ffmpeg only).

  mix.py measure <file>                                    integrated LUFS, true peak, LRA (EBU R128 meter)
  mix.py master  <in> -o out.mp4 --target youtube|spotify|apple_music|ebu_r128|atsc_a85|netflix|instagram|tiktok|cinema_ref
                                                           two-pass loudnorm, video stream copied
  mix.py duck    <video> --music m.wav -o out.mp4 [--music-db -6 --duck-db 10 --music-start 0]
                                                           music under the shot audio, ducked when dialogue/foley is loud
  mix.py plan    <film> [--plan 06_ses/mix/mix.json] [--carve] [--sub-mono]
                                                           render mix.json -> 06_ses/mix/mix-vN.wav + DX/MX/FX/FOL/AMB stems (48k/24-bit)
  mix.py stems   <film|video> --out-dir 06_ses/stems       with a film: bus stems from mix.json; with a video: its mixed audio track only
  mix.py sahne   <file> --kesmeler 4.2,9.8,15.0            loudness per scene; flags jumps > 3 LU between neighbours
  mix.py onizle  <film> [--profil studyo|kulaklik|telefon|tv] [--kaynak mix.wav]
                                                           dinleme profili onizlemesi -> 06_ses/onizleme/<profil>.wav (master degismez)
  mix.py seviye  <file> [--nokta 240]                      ebur128 momentary/short-term zaman serisi (seyrek, LUFS)
  mix.py layer   <video> --add sfx.wav@3.2:-4 [--add amb.wav@0:-12] -o out.mp4
                                                           place extra sounds at times (seconds) with gain (dB)

Targets are delivery norms, not taste. Measure the whole programme, not a single shot.
"""
import argparse, json, math, os, re, subprocess, sys
from pathlib import Path

TARGETS = {  # integrated LUFS (netflix = dialog-gated -27 LKFS), true peak dBTP, loudness range hint
    "youtube": (-14, -1.0, 11), "spotify": (-14, -1.0, 11), "apple_music": (-16, -1.0, 11),
    "instagram": (-14, -1.0, 9), "tiktok": (-14, -1.0, 9), "ebu_r128": (-23, -1.0, 15),
    "atsc_a85": (-24, -2.0, 15), "netflix": (-27, -2.0, 18), "cinema_ref": (-27, -2.0, 20),
}
TARGET_NOTES = {
    "netflix": "dialog-gated (-27 LKFS, -2.0 dBTP; duz integrated olcum degil)",
    "atsc_a85": "US broadcast (-24 LKFS, -2.0 dBTP)",
    "cinema_ref": "wide dynamic range cinema reference (-27 LKFS, -2.0 dBTP)",
}

def ff(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit("ffmpeg failed: " + r.stderr[-1200:])
    return r

def _loudnorm_json(stderr, path):
    start = stderr.rfind("{")
    end = stderr.rfind("}")
    if start < 0 or end <= start:
        sys.exit(f"loudnorm olcumu okunamadi ({path}): ses akisi bos veya bozuk")
    try:
        return json.loads(stderr[start:end + 1])
    except ValueError as exc:
        sys.exit(f"loudnorm JSON okunamadi ({path}): {exc}")


def measure(path):
    r = ff(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", "loudnorm=print_format=json", "-f", "null", "-"])
    j = _loudnorm_json(r.stderr, path)
    return {"integrated_lufs": float(j["input_i"]), "true_peak_dbtp": float(j["input_tp"]), "lra": float(j["input_lra"]),
            "threshold": float(j["input_thresh"]), "offset": float(j["target_offset"])}

def _olcum_imzasi(yol):
    st = yol.stat()
    return {"dosya": yol.name, "boyut": st.st_size, "mtime_ns": st.st_mtime_ns,
            "ctime_ns": st.st_ctime_ns}


def proje_miksi_olc(path):
    """Mevcut olcum ciktisini yalniz film miksinin yanina kaydet; ham kaynaklara dokunma."""
    yol = Path(path).resolve()
    wav = yol.parent.parts[-2:] == ("06_ses", "mix") and yol.suffix.lower() == ".wav"
    pilot = yol.parent.parts[-2:] == ("05_kurgu", "rough") and yol.name.endswith("_14LUFS.mp4")
    if not (wav or pilot):
        return measure(path)
    import _ortak
    once = _olcum_imzasi(yol)
    olcum = measure(path)
    if once == _olcum_imzasi(yol):
        sayilar = {k: v if math.isfinite(v) else None for k, v in olcum.items()}
        _ortak.json_yaz(yol.with_name(yol.name + ".qc.json"), {"kaynak": once, "olcum": sayilar})
    return olcum


def kayitli_lufs(yol):
    try:
        kayit = json.loads(yol.with_name(yol.name + ".qc.json").read_text(encoding="utf-8"))
        if kayit["kaynak"] == _olcum_imzasi(yol):
            lufs = kayit["olcum"]["integrated_lufs"]
            if type(lufs) in (int, float) and math.isfinite(lufs):
                return lufs
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return None


def phase_check(path):
    """Mono-uyumluluk faz korelasyonu (aphasemeter): +1 tam mono uyumlu, <0 faz iptali riski."""
    r = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", path,
         "-af", "aphasemeter=video=0,ametadata=print:key=lavfi.aphasemeter.phase:file=-", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    vals = [float(m.group(1)) for m in re.finditer(r"lavfi\.aphasemeter\.phase=(-?[0-9.]+)", r.stdout + "\n" + r.stderr)]
    if not vals:
        return {"phase_min": None, "phase_mean": None, "mono_ok": None}
    mean_v = round(sum(vals) / len(vals), 3)
    min_v = round(min(vals), 3)
    return {"phase_min": min_v, "phase_mean": mean_v, "mono_ok": mean_v >= 0.0}

def carve_filter(freq=2000, q=1.4, gain_db=-3.0):
    """Diyalog anlasilabilirligi icin MX/AMB uzerinde 1-3 kHz spektral oyma filtresi."""
    return f"equalizer=f={freq}:t=q:w={q}:g={gain_db}"

def sub_mono_filter(freq=100, in_lbl="[0:a]", out_lbl="[o]"):
    """<100 Hz alt bas enerjiyi mono toplar (telefon/2.0 downmix faz iptalini onler)."""
    return (f"{in_lbl}asplit[slo][shi];"
            f"[slo]lowpass=f={freq},pan=stereo|c0=0.5*c0+0.5*c1|c1=0.5*c0+0.5*c1[slom];"
            f"[shi]highpass=f={freq}[shim];"
            f"[slom][shim]amix=inputs=2:normalize=0{out_lbl}")

def _video_ses_var(yol):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0",
                        "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(yol)],
                       capture_output=True, text=True)
    return bool(r.stdout.strip())


def _video_sure(yol):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=nw=1:nk=1", str(yol)], capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def cmd_measure(a):
    m = proje_miksi_olc(a.file)
    verdict = {
        k: (math.isfinite(m["integrated_lufs"]) and math.isfinite(m["true_peak_dbtp"])
            and abs(m["integrated_lufs"] - v[0]) <= 1.0 and m["true_peak_dbtp"] <= v[1])
        for k, v in TARGETS.items()
    }
    print(json.dumps({**m, "phase": phase_check(a.file), "meets": [k for k, ok in verdict.items() if ok]}, indent=1))

def cmd_master(a):
    I, TP, LRA = TARGETS[a.target]
    m = measure(a.input)
    if all(math.isfinite(m[k]) for k in ("integrated_lufs", "true_peak_dbtp", "lra", "threshold", "offset")):
        af = (f"loudnorm=I={I}:TP={TP}:LRA={LRA}:measured_I={m['integrated_lufs']}:measured_TP={m['true_peak_dbtp']}:"
              f"measured_LRA={m['lra']}:measured_thresh={m['threshold']}:offset={m['offset']}:linear=true,aresample=48000")
    else:
        af = f"loudnorm=I={I}:TP={TP}:LRA={LRA},aresample=48000"
    Path(a.o).parent.mkdir(parents=True, exist_ok=True)
    vid = ["-c:v", "copy"] if not a.audio_only else ["-vn"]
    ff(["ffmpeg", "-v", "error", "-y", "-i", a.input, "-af", af, *vid, "-c:a", "aac" if not a.o.endswith(".wav") else "pcm_s24le",
        *(["-b:a", "320k"] if not a.o.endswith(".wav") else []), a.o])
    after = proje_miksi_olc(a.o)
    print(json.dumps({"target": a.target, "goal": {"I": I, "TP": TP}, "before": m, "after": after}, indent=1))

DUCK_VARSAYILAN = {"duck_db": 10.0, "attack_ms": 20.0, "release_ms": 400.0, "esik": 0.03}
DUCK_SINIR = {"duck_db": (1.0, 30.0), "attack_ms": (1.0, 1000.0), "release_ms": (10.0, 5000.0), "esik": (0.001, 1.0)}


def duck_filtre(duck_db, attack_ms=20.0, release_ms=400.0, esik=0.03):
    """Muzigi diyalog/efekt altinda bastiran sidechain kompresor (tek kaynak: `duck` ve miks plani `ducking`)."""
    return (f"sidechaincompress=threshold={esik:g}:ratio={max(2.0, duck_db / 2):g}"
            f":attack={attack_ms:g}:release={release_ms:g}")


def ducking_ayar(plan):
    """mix.json `ducking` kaydini sinirli degerlerle doner; kayit yoksa ya da `acik` degilse None (eski cikti degismez)."""
    ham = plan.get("ducking") if isinstance(plan, dict) else None
    if not isinstance(ham, dict) or ham.get("acik") is not True:
        return None
    ayar = {"acik": True}
    for alan, varsayilan in DUCK_VARSAYILAN.items():
        try:
            deger = float(ham.get(alan, varsayilan))
        except (TypeError, ValueError):
            deger = varsayilan
        alt, ust = DUCK_SINIR[alan]
        ayar[alan] = min(ust, max(alt, deger))
    return ayar


def ana_miks_grafi(stem_adlari, ducking=None, sub_mono=False, master=None):
    """Stem dosyalarini (girdi sirasi = stem_adlari) ana miks grafina baglar:
    ducking -> amix -> alt bas mono -> ana cikis kanali (master seviye/sessiz) -> [o]."""
    etiket = {s: f"[{i}:a]" for i, s in enumerate(stem_adlari)}
    parcalar = []
    if ducking and "DX" in etiket and "MX" in etiket:
        parcalar.append(f"{etiket['DX']}asplit=2[dxk][dxsc]")
        filtre = duck_filtre(ducking["duck_db"], ducking["attack_ms"], ducking["release_ms"], ducking["esik"])
        parcalar.append(f"{etiket['MX']}[dxsc]{filtre}[mxd]")
        etiket = {**etiket, "DX": "[dxk]", "MX": "[mxd]"}
    master = master or {"gain_db": 0.0, "mute": False}
    master_var = master["mute"] or master["gain_db"] != 0.0
    cikis = "[mixout]" if master_var else "[o]"
    girdiler = "".join(etiket[s] for s in stem_adlari)
    parcalar.append(f"{girdiler}amix=inputs={len(stem_adlari)}:normalize=0{'[mixraw]' if sub_mono else cikis}")
    if sub_mono:
        parcalar.append(sub_mono_filter(100, "[mixraw]", cikis))
    if master_var:
        parcalar.append(f"[mixout]volume={'0' if master['mute'] else format(master['gain_db'], 'g') + 'dB'}[o]")
    return ";".join(parcalar)


def cmd_duck(a):
    d = int(a.music_start * 1000)
    Path(a.o).parent.mkdir(parents=True, exist_ok=True)
    fc = (f"[1:a]adelay={d}|{d},volume={a.music_db}dB,aformat=channel_layouts=stereo[m];"
          f"[0:a]aformat=channel_layouts=stereo,asplit=2[sc][dry];"
          f"[m][sc]{duck_filtre(a.duck_db)}[md];"
          f"[dry][md]amix=inputs=2:duration=first:normalize=0[a]")
    ff(["ffmpeg", "-v", "error", "-y", "-i", a.video, "-i", a.music, "-filter_complex", fc, "-map", "0:v", "-map", "[a]",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "320k", a.o])
    print(json.dumps({"out": a.o, "music_db": a.music_db, "duck_db": a.duck_db}))

BUS_STEM = {"dialogue": "DX", "music": "MX", "effects": "FX", "foley": "FOL", "ambience": "AMB"}
BUS_DB = {"dialogue": 0, "foley": -1, "effects": -2, "ambience": -3, "music": -4}


MASTER_BUS = "master"
MASTER_SINIR_DB = (-60.0, 12.0)


def master_ayar(bus_durum):
    """`bus_durum.master` ana cikis kanali: seviye (dB, sinirli) ve sessiz. Kayit yoksa notr."""
    ham = (bus_durum or {}).get(MASTER_BUS) if isinstance(bus_durum, dict) else None
    ham = ham if isinstance(ham, dict) else {}
    try:
        kazanc = float(ham.get("gain_db") or 0.0)
    except (TypeError, ValueError):
        kazanc = 0.0
    alt, ust = MASTER_SINIR_DB
    return {"gain_db": min(ust, max(alt, kazanc)), "mute": ham.get("mute") is True}


def bus_uygula(katmanlar, bus_durum):
    """mix.json `bus_durum` kanal durumunu katmanlara uygular: sessiz kanal cikar, solo varsa yalniz solo kanallar kalir,
    kanal seviyesi katman kazancina eklenir. Kayit yoksa liste aynen doner (eski mix.json ciktisi degismez)."""
    bus_durum = {b: d for b, d in (bus_durum or {}).items() if b != MASTER_BUS}
    if not bus_durum:
        return katmanlar
    def kanal(k):
        return bus_durum.get(k.get("bus", "effects")) or {}
    solo_var = any(d.get("solo") for d in bus_durum.values() if isinstance(d, dict))
    kalan = [k for k in katmanlar if not kanal(k).get("mute") and (kanal(k).get("solo") or not solo_var)]
    return [{**k, "gain_db": float(k.get("gain_db", 0)) + float(kanal(k)["gain_db"])} if kanal(k).get("gain_db") else k for k in kalan]


def render_plan(film, plan_p, out_mix, stem_dir, carve=False, sub_mono=False):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import _ortak
    plan = _ortak.json_oku(plan_p)
    kat = plan.get("katmanlar", [])
    if not kat:
        sys.exit("mix.json 'katmanlar' bos")
    kat = bus_uygula(kat, plan.get("bus_durum"))
    if not kat:
        sys.exit("Tum kanallar sessiz: mikste duyulacak katman kalmadi")
    for k in kat:
        yol = os.path.join(film, str(k.get("file") or ""))
        if not k.get("file") or not os.path.isfile(yol):
            sys.exit(f"mix.json ses dosyasi bulunamadi: {yol}")
    sure = plan.get("sure") or max(float(k.get("at", 0)) + (_ortak.ffprobe_sure(os.path.join(film, k["file"])) - float(k.get("trim", 0)))
                                   for k in kat)
    gruplar = {}
    for k in kat:
        gruplar.setdefault(BUS_STEM.get(k.get("bus", "effects"), "FX"), []).append(k)
    has_dx = "DX" in gruplar
    os.makedirs(stem_dir, exist_ok=True)
    stemler = {}
    for stem, ks in gruplar.items():
        inputs, fc, lab = [], [], []
        for i, k in enumerate(ks):
            inputs += ["-i", os.path.join(film, k["file"])]
            ms = int(float(k.get("at", 0)) * 1000)
            g = float(k.get("gain_db", 0)) + BUS_DB.get(k.get("bus", "effects"), -2)
            ch = f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo"
            if k.get("trim"):
                ch += f",atrim=start={float(k['trim'])},asetpts=PTS-STARTPTS"
            if k.get("fade_in"):
                ch += f",afade=t=in:d={float(k['fade_in'])}"
            if k.get("fade_out"):
                d = _ortak.ffprobe_sure(os.path.join(film, k["file"])) - float(k.get("trim", 0))
                ch += f",afade=t=out:st={max(0, d - float(k['fade_out'])):.3f}:d={float(k['fade_out'])}"
            if k.get("eq"):
                ch += f",{k['eq']}"
            elif carve and has_dx and stem in ("MX", "AMB"):
                ch += f",{carve_filter()}"
            if k.get("pan"):
                p_ = max(-1, min(1, float(k["pan"])))
                ch += f",pan=stereo|c0={1 - max(0, p_):.3f}*c0|c1={1 + min(0, p_):.3f}*c1"
            ch += f",volume={g}dB,adelay={ms}|{ms}[s{i}]"
            fc.append(ch); lab.append(f"[s{i}]")
        fc.append("".join(lab) + f"amix=inputs={len(lab)}:normalize=0:duration=longest,apad,atrim=0:{sure:.3f}[o]")
        out = os.path.join(stem_dir, f"{stem}.wav")
        ff(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(fc), "-map", "[o]", "-c:a", "pcm_s24le", out])
        stemler[stem] = out
    ins = []
    for v in stemler.values():
        ins += ["-i", v]
    mix_fc = ana_miks_grafi(list(stemler), ducking=ducking_ayar(plan), sub_mono=sub_mono,
                            master=master_ayar(plan.get("bus_durum")))
    Path(out_mix).parent.mkdir(parents=True, exist_ok=True)
    ff(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", mix_fc, "-map", "[o]", "-c:a", "pcm_s24le", out_mix])
    return stemler, sure


def cmd_plan(a):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import _ortak
    film = str(_ortak.film_yolu(a.film))
    plan_p = a.plan or os.path.join(film, "06_ses", "mix", "mix.json")
    n = 1
    while os.path.exists(os.path.join(film, "06_ses", "mix", f"mix-v{n}.wav")):
        n += 1
    out = os.path.join(film, "06_ses", "mix", f"mix-v{n}.wav")
    stemler, sure = render_plan(film, plan_p, out, os.path.join(film, "06_ses", "stems"),
                                carve=getattr(a, "carve", False), sub_mono=getattr(a, "sub_mono", False))
    print(json.dumps({"mix": out, "sure": round(sure, 2), "stems": stemler, "olcum": proje_miksi_olc(out)}, indent=1))


def cmd_sahne(a):
    kes = [0.0] + [float(x) for x in a.kesmeler.split(",") if x.strip()]
    sure = None
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", a.file],
                       capture_output=True, text=True)
    sure = float(r.stdout.strip() or 0)
    kes.append(sure)
    sonuc = []
    for b0, b1 in zip(kes, kes[1:]):
        if b1 - b0 < 0.5:
            continue
        rr = ff(["ffmpeg", "-hide_banner", "-nostats", "-ss", str(b0), "-t", str(b1 - b0), "-i", a.file,
                 "-af", "loudnorm=print_format=json", "-f", "null", "-"])
        j = _loudnorm_json(rr.stderr, a.file)
        sonuc.append({"bas": b0, "son": round(b1, 3), "lufs": float(j["input_i"])})
    for x, y in zip(sonuc, sonuc[1:]):
        if math.isfinite(x["lufs"]) and math.isfinite(y["lufs"]) and abs(x["lufs"] - y["lufs"]) > 3:
            y["uyari"] = f"onceki sahneye gore {y['lufs'] - x['lufs']:+.1f} LU"
    print(json.dumps(sonuc, indent=1))


def cmd_stems(a):
    if os.path.isdir(a.video):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import _ortak
        film = str(_ortak.film_yolu(a.video))
        tmp = os.path.join(film, "06_ses", "mix", "_stems_mix.wav")
        stemler, _ = render_plan(film, os.path.join(film, "06_ses", "mix", "mix.json"), tmp, a.out_dir)
        os.remove(tmp)
        print(json.dumps({"stems": stemler}, indent=1))
        return
    print("UYARI: video verildi; ayri bus'lar ayrilamaz, yalniz miks ses izi cikarilir. Gercek DX/MX/FX icin: mix.py stems <film>")
    _stems_video(a)


def _stems_video(a):
    os.makedirs(a.out_dir, exist_ok=True)
    base = os.path.splitext(os.path.basename(a.video))[0]
    out = os.path.join(a.out_dir, f"{base}_mix.wav")
    ff(["ffmpeg", "-v", "error", "-y", "-i", a.video, "-vn", "-ar", "48000", "-c:a", "pcm_s24le", out])
    print(json.dumps({"stem": out}))

# Dinleme profili: YALNIZ onizleme icin. Master ve mix-vN dosyasina hicbir zaman uygulanmaz.
DINLEME_FILTRE = {
    "studyo": "anull",
    "kulaklik": "crossfeed=strength=0.3:range=0.5",
    "telefon": "highpass=f=300,lowpass=f=3400,pan=mono|c0=0.5*c0+0.5*c1,acompressor=threshold=-18dB:ratio=3:attack=5:release=80",
    "tv": "highpass=f=80,lowpass=f=12000,acompressor=threshold=-22dB:ratio=2:attack=10:release=200",
}
VARSAYILAN_PROFIL = "studyo"
_MIX_SURUM = re.compile(r"^mix-v(\d+)\.wav$")


def onizleme_filtre(profil):
    if profil not in DINLEME_FILTRE:
        raise ValueError(f"bilinmeyen dinleme profili: {profil} (gecerli: {', '.join(DINLEME_FILTRE)})")
    return DINLEME_FILTRE[profil]


def onizleme_komutu(kaynak, cikti, profil):
    return ["ffmpeg", "-v", "error", "-y", "-i", kaynak, "-af", onizleme_filtre(profil),
            "-ar", "48000", "-c:a", "pcm_s24le", cikti]


def onizleme_kaynagi(film):
    """En yuksek surumlu mix-vN.wav (sayisal sira: v10 > v9); yoksa None."""
    d = Path(film) / "06_ses" / "mix"
    surumler = [(int(m.group(1)), p) for p in d.glob("mix-v*.wav") if (m := _MIX_SURUM.match(p.name))] if d.is_dir() else []
    return str(max(surumler)[1]) if surumler else None


def plan_dinleme_profili(film):
    try:
        plan = json.loads((Path(film) / "06_ses" / "mix" / "mix.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return VARSAYILAN_PROFIL
    profil = plan.get("dinleme_profili") if isinstance(plan, dict) else None
    return profil if profil in DINLEME_FILTRE else VARSAYILAN_PROFIL


def cmd_onizle(a):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import _ortak
    film = str(_ortak.film_yolu(a.film))
    profil = a.profil or plan_dinleme_profili(film)
    if profil not in DINLEME_FILTRE:
        sys.exit(f"Bilinmeyen dinleme profili: {profil}")
    kaynak = a.kaynak or onizleme_kaynagi(film)
    if not kaynak or not os.path.isfile(kaynak):
        sys.exit("Onizlenecek miks yok: once miks render alin (06_ses/mix/mix-vN.wav).")
    cikti = os.path.join(film, "06_ses", "onizleme", f"{profil}.wav")
    Path(cikti).parent.mkdir(parents=True, exist_ok=True)
    ff(onizleme_komutu(kaynak, cikti, profil))
    print(json.dumps({"profil": profil, "kaynak": kaynak, "onizleme": cikti, "not": "yalniz onizleme; master degismedi"}))


# Canli VU / seviye seridi icin ebur128 zaman serisi (momentary 400 ms, short-term 3 s).
_EBUR_SATIR = re.compile(r"t:\s*([\d.]+)\s+TARGET:.*?M:\s*(-?inf|-?[\d.]+)\s+S:\s*(-?inf|-?[\d.]+)")
SEVIYE_TABAN_LUFS = -70.0   # EBU R128 mutlak kapisi: altindaki deger sessizlik sayilir (None)


def _lufs(ham):
    try:
        v = float(ham)
    except ValueError:
        return None
    return v if math.isfinite(v) and v > SEVIYE_TABAN_LUFS else None


def ebur128_ayristir(stderr):
    """ffmpeg `-af ebur128` ciktisindaki satirlari [{t, m, s}] serisine cevirir (LUFS; sessizlik None)."""
    return [{"t": round(float(m.group(1)), 3), "m": _lufs(m.group(2)), "s": _lufs(m.group(3))}
            for m in _EBUR_SATIR.finditer(stderr or "")]


def _en_yuksek(degerler):
    var = [v for v in degerler if v is not None]
    return max(var) if var else None


def seviye_seyrelt(seri, nokta):
    """Seriyi en fazla `nokta` kovaya indirir; kova zamani ilk orneginki, degerler kovadaki en yuksek seviye."""
    if len(seri) <= nokta:
        return list(seri)
    kovalar = [[] for _ in range(nokta)]
    for i, ornek in enumerate(seri):
        kovalar[i * nokta // len(seri)].append(ornek)
    return [{"t": k[0]["t"], "m": _en_yuksek(o["m"] for o in k), "s": _en_yuksek(o["s"] for o in k)} for k in kovalar if k]


def cmd_seviye(a):
    r = ff(["ffmpeg", "-hide_banner", "-nostats", "-i", a.file, "-af", "ebur128", "-f", "null", "-"])
    seri = ebur128_ayristir(r.stderr)
    if not seri:
        sys.exit(f"ebur128 olcumu okunamadi ({a.file}): ses akisi bos veya bozuk")
    print(json.dumps({"dosya": a.file, "sure": seri[-1]["t"], "aralik_sn": 0.1, "birim": "LUFS",
                      "noktalar": seviye_seyrelt(seri, a.nokta)}))


def cmd_layer(a):
    Path(a.o).parent.mkdir(parents=True, exist_ok=True)
    inputs, fc = ["-i", a.video], []
    if _video_ses_var(a.video):
        labels = ["[0:a]"]
    else:
        dur = max(0.04, _video_sure(a.video))
        fc.append(f"aevalsrc=0|0:d={dur:.6f}:s=48000,aformat=channel_layouts=stereo[base]")
        labels = ["[base]"]
    for i, spec in enumerate(a.add, 1):
        m = re.match(r"(.+)@([\d.]+)(?::(-?[\d.]+))?$", spec)
        if not m:
            sys.exit(f"bad --add {spec}: use file.wav@seconds[:gain_db]")
        f, t, g = m.group(1), float(m.group(2)), float(m.group(3) or 0)
        inputs += ["-i", f]
        ms = int(t * 1000)
        fc.append(f"[{i}:a]aformat=channel_layouts=stereo,adelay={ms}|{ms},volume={g}dB[s{i}]")
        labels.append(f"[s{i}]")
    fc.append("".join(labels) + f"amix=inputs={len(labels)}:duration=first:normalize=0[a]")
    ff(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(fc), "-map", "0:v", "-map", "[a]",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "320k", a.o])
    print(json.dumps({"out": a.o, "layers": len(a.add)}))

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("measure"); p.add_argument("file")
    p = sp.add_parser("master"); p.add_argument("input"); p.add_argument("-o", required=True); p.add_argument("--target", required=True, choices=list(TARGETS)); p.add_argument("--audio-only", action="store_true")
    p = sp.add_parser("duck"); p.add_argument("video"); p.add_argument("--music", required=True); p.add_argument("-o", required=True)
    p.add_argument("--music-db", type=float, default=-6); p.add_argument("--duck-db", type=float, default=10); p.add_argument("--music-start", type=float, default=0)
    p = sp.add_parser("stems"); p.add_argument("video"); p.add_argument("--out-dir", required=True)
    p = sp.add_parser("plan"); p.add_argument("film"); p.add_argument("--plan")
    p.add_argument("--carve", action="store_true", help="diyalog varken MX/AMB uzerinde 1-3 kHz spektral oyma uygula")
    p.add_argument("--sub-mono", action="store_true", help="<100 Hz alt bas enerjiyi mono topla")
    p = sp.add_parser("sahne"); p.add_argument("file"); p.add_argument("--kesmeler", required=True)
    p = sp.add_parser("onizle"); p.add_argument("film"); p.add_argument("--profil", choices=list(DINLEME_FILTRE)); p.add_argument("--kaynak")
    p = sp.add_parser("seviye"); p.add_argument("file"); p.add_argument("--nokta", type=int, default=240)
    p = sp.add_parser("layer"); p.add_argument("video"); p.add_argument("--add", action="append", required=True); p.add_argument("-o", required=True)
    a = ap.parse_args()
    {"measure": cmd_measure, "master": cmd_master, "duck": cmd_duck, "stems": cmd_stems, "layer": cmd_layer,
     "plan": cmd_plan, "sahne": cmd_sahne, "onizle": cmd_onizle, "seviye": cmd_seviye}[a.cmd](a)

if __name__ == "__main__":
    main()
