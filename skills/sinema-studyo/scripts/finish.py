#!/usr/bin/env python3
"""Finishing and delivery (ffmpeg; optional realesrgan-ncnn-vulkan / rife-ncnn-vulkan binaries on PATH).

  finish.py upscale  <in> -o out.mp4 --size 3840x2160|3840x1608 [--engine auto(=optical)|realesrgan|hybrid]
                     [--codec hevc10|prores|h264] [--cas 0.0] [--model realesr-animevideov3|realesrgan-x4plus]   temiz LOOK=0 master, gercek Rec.709
  finish.py interp   <in> -o out.mp4 --fps 48 [--engine auto|rife|ffmpeg] [--model rife-v4.6] [--codec h264|hevc10|prores]
  finish.py card     -o card.mp4 --text "TITLE\\nsubtitle" [--seconds 4 --size 1920x1080 --bg black --fontsize 72 --font F]
  finish.py credits  -o credits.mp4 --file credits.txt [--seconds 20 --size 1920x1080]    scrolling end credits
  finish.py credits  -o credits.mp4 --film <film>       end credits from 08_teslim/kunye.json (AI label line always last)
  finish.py label    <in> -o out.mp4 [--text "Yapay zekâ ile üretilmiştir · AI-generated"] [--seconds 0 (=whole film)]
                                                           visible machine-generated disclosure (corner text)
  finish.py subs     <in> --srt subs.srt -o out.mp4 [--burn] [--lang tur]
  finish.py join     a.mp4 b.mp4 ... -o out.mp4            re-encode join (cards + film + credits)
  finish.py export   <in> -o out --preset youtube_4k|youtube_4k_9x16|youtube_1080|vimeo_master|instagram_reels|tiktok|x_twitter|prores_master|archive_h265
  finish.py qc       <in> [--target-lufs -14]               streams, resolution, fps, black/frozen frames, loudness, PASS/WARN list
"""
import argparse, json, os, shutil, subprocess, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _metin  # noqa: E402  (drawtext/libass gerektirmeyen metin katmani)

import _ortak  # noqa: E402
import _bulut_kip  # noqa: E402
_REC709 = _ortak.REC709_ETIKET

PRESETS = {
    "youtube_4k":      {"size": "3840x2160", "v": [*_ortak.rec709_h264(16, "fast"), "-movflags", "+faststart"], "a": ["-c:a", "aac", "-b:a", "384k", "-ar", "48000"], "ext": ".mp4"},
    "youtube_4k_9x16": {"size": "2160x3840", "v": [*_ortak.rec709_h264(16, "fast"), "-movflags", "+faststart"], "a": ["-c:a", "aac", "-b:a", "384k", "-ar", "48000"], "ext": ".mp4"},
    "youtube_4k_21x9": {"size": "3840x1608", "v": [*_ortak.rec709_hevc10(13, "medium"), "-movflags", "+faststart"], "a": ["-c:a", "aac", "-b:a", "384k", "-ar", "48000"], "ext": ".mp4"},
    "youtube_2k_21x9": {"size": "2560x1072", "v": [*_ortak.rec709_hevc10(14, "medium"), "-movflags", "+faststart"], "a": ["-c:a", "aac", "-b:a", "384k", "-ar", "48000"], "ext": ".mp4"},
    "youtube_1080":    {"size": "1920x1080", "v": [*_ortak.rec709_h264(17, "fast"), "-movflags", "+faststart"], "a": ["-c:a", "aac", "-b:a", "320k", "-ar", "48000"], "ext": ".mp4"},
    "vimeo_master":    {"size": None, "v": [*_ortak.rec709_h264(14, "fast"), "-movflags", "+faststart"], "a": ["-c:a", "aac", "-b:a", "320k", "-ar", "48000"], "ext": ".mp4"},
    "instagram_reels": {"size": "1080x1920", "v": [*_ortak.rec709_h264(18, "fast"), "-maxrate", "25M", "-bufsize", "50M", "-movflags", "+faststart"], "a": ["-c:a", "aac", "-b:a", "256k", "-ar", "48000"], "ext": ".mp4", "max_s": 180},
    "tiktok":          {"size": "1080x1920", "v": [*_ortak.rec709_h264(18, "fast"), "-movflags", "+faststart"], "a": ["-c:a", "aac", "-b:a", "256k", "-ar", "48000"], "ext": ".mp4"},
    "x_twitter":       {"size": "1920x1080", "v": [*_ortak.rec709_h264(19, "fast"), "-maxrate", "25M", "-bufsize", "25M", "-movflags", "+faststart"], "a": ["-c:a", "aac", "-b:a", "192k", "-ar", "48000"], "ext": ".mp4", "max_s": 140},
    "prores_master":    {"size": None, "v": ["-c:v", "prores_ks", "-profile:v", "3", "-pix_fmt", "yuv422p10le", *_REC709], "a": ["-c:a", "pcm_s24le", "-ar", "48000"], "ext": ".mov"},
    "prores_master_hw": {"size": None, "v": _ortak.rec709_prores_hw(), "a": ["-c:a", "pcm_s24le", "-ar", "48000"], "ext": ".mov"},
    "archive_h265":     {"size": None, "v": _ortak.rec709_hevc10(18, "slow"), "a": ["-c:a", "flac"], "ext": ".mkv"},
}

FONTS = ["/System/Library/Fonts/Supplemental/Arial Unicode.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf",
         "/Library/Fonts/Arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "C:/Windows/Fonts/arial.ttf"]

def ff(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit("ffmpeg failed: " + r.stderr[-1500:])
    return r

def font(a):
    if getattr(a, "font", None):
        return a.font
    for f in FONTS:
        if os.path.exists(f):
            return f
    return None

def esc(t):
    return t.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\u2019").replace("%", "\\%")

def probe(p):
    j = json.loads(ff(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate,channels,pix_fmt,color_range,color_space,color_transfer,color_primaries:format=duration",
                       "-of", "json", p]).stdout)
    return j

def fit(size, mode="crop"):
    """crop (default): fill the frame, trimming the small aspect difference (VideoTurko 640x384 is 5:3, 16:9 trims ~6 % height).
    pad: keep the whole image with black bars."""
    w, h = size.split("x")
    if mode == "pad":
        return f"scale={w}:{h}:force_original_aspect_ratio=decrease:flags=lanczos:out_range=tv:out_color_matrix=bt709,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1"
    return f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos:out_range=tv:out_color_matrix=bt709,crop={w}:{h},setsar=1"

OPTIK_NETLIK = "unsharp=5:5:0.35:3:3:0.0"   # tek gecis Lanczos + hafif optik netlik (plastik GAN dokusu yok)
HYBRID_OPTIK_PAY = 0.55                    # hybrid: %55 optik + %45 AI (ogrenilenler.md 11)
VARSAYILAN_MODEL = "realesr-animevideov3"  # video icin egitilmis, x4plus'tan 5x hizli (ogrenilenler.md 19)

def upscale_optical_vf(size, fit_mode="crop", cas=0.0):
    """Optik 4K/2K yukseltme zinciri; cas > 0 ise halo-suz AMD Contrast Adaptive Sharpen ekler."""
    vf = f"{fit(size, fit_mode)},{OPTIK_NETLIK}"
    if cas and float(cas) > 0:
        c = min(1.0, max(0.0, float(cas)))
        vf += f",cas={c:.2f}"
    return vf

def max_tp_hesapla(target_lufs, max_tp=None):
    """Sinema / Netflix / ATSC (<= -23 LUFS) icin -2.0 dBTP, web/streaming icin -1.0 dBTP."""
    if max_tp is not None:
        return float(max_tp)
    if target_lufs is not None and float(target_lufs) <= -23.0:
        return -2.0
    return -1.0

def _upscale_video(codec):
    if codec == "prores":
        return ["-c:v", "prores_ks", "-profile:v", "3", "-pix_fmt", "yuv422p10le", *_REC709], ["-c:a", "pcm_s24le", "-ar", "48000"]
    if codec == "prores_hw":
        return _ortak.rec709_prores_hw(), ["-c:a", "pcm_s24le", "-ar", "48000"]
    if codec == "h264":
        return _ortak.rec709_h264(13), ["-c:a", "aac", "-b:a", "320k", "-ar", "48000"]
    return _ortak.rec709_hevc10(13), ["-c:a", "aac", "-b:a", "320k", "-ar", "48000"]

def _repo_kok():
    return os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))


RIFE_MODEL = "rife-v4.6"      # v4 modelleri hedef kare sayisini (-n) serbest alir: 16->24, 24->48, 24->60


def _rife_bul(model=RIFE_MODEL):
    """config.rife, PATH veya vendor/videoturko/tools/rife altinda ikiliyi arar -> (ikili, model klasoru).
    Model klasoru ikilinin yaninda degilse kurulu sayilmaz: rife varsayilan modeli calisma dizinine gore arar."""
    ad = _ortak.ayarlar().get("rife") or "rife-ncnn-vulkan"
    adaylar = [
        os.path.expanduser(ad) if os.path.sep in ad else None,
        shutil.which(ad),
        os.path.join(_repo_kok(), "vendor", "videoturko", "tools", "rife", "rife-ncnn-vulkan"),
    ]
    for yol in adaylar:
        if yol and os.path.isfile(yol) and os.access(yol, os.X_OK):
            model_yolu = os.path.join(os.path.dirname(os.path.realpath(yol)), model)
            if os.path.isdir(model_yolu):
                return yol, model_yolu
    return None, None


def rife_hedef_kare(kare, kaynak_fps, hedef_fps):
    """Kaynak kare sayisindan hedef fps'teki kare sayisi (sure ayni kalir)."""
    if kare <= 0 or kaynak_fps <= 0:
        raise ValueError("kaynak kare sayisi ve fps okunamadi")
    if hedef_fps <= kaynak_fps:
        raise ValueError(f"hedef fps ({hedef_fps:g}) kaynaktan ({kaynak_fps:g}) yuksek olmali")
    return int(round(kare * hedef_fps / kaynak_fps))


def rife_argv(ikili, model_yolu, girdi_klasor, cikti_klasor, hedef_kare):
    return [ikili, "-i", girdi_klasor, "-o", cikti_klasor, "-n", str(hedef_kare), "-m", model_yolu]


def _kare_ve_fps(video):
    r = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                        "stream=nb_read_frames,r_frame_rate", "-of", "json", video], capture_output=True, text=True)
    try:
        akis = json.loads(r.stdout)["streams"][0]
        pay, payda = akis["r_frame_rate"].split("/")
        return int(akis["nb_read_frames"]), int(pay) / int(payda)
    except (KeyError, IndexError, ValueError, ZeroDivisionError, json.JSONDecodeError):
        return 0, 0.0


def _realesrgan_bul():
    """config.realesrgan, PATH veya vendor/videoturko/tools/realesrgan altinda ikiliyi arar."""
    ad = _ortak.ayarlar().get("realesrgan") or "realesrgan-ncnn-vulkan"
    repo_kok = _repo_kok()
    adaylar = [
        os.path.expanduser(ad) if os.path.sep in ad else None,
        shutil.which(ad),
        os.path.join(repo_kok, "vendor", "videoturko", "upscaler", "realesrgan-ncnn-vulkan"),
        os.path.join(repo_kok, "vendor", "videoturko", "tools", "realesrgan", "realesrgan-ncnn-vulkan"),
    ]
    for yol in adaylar:
        if yol and os.path.isfile(yol) and os.access(yol, os.X_OK):
            modeller = os.path.join(os.path.dirname(yol), "models")
            return yol, (modeller if os.path.isdir(modeller) else None)
    return None, None


def _realesrgan():
    """config.realesrgan (yol veya ad) -> (ikili, models klasoru veya None)."""
    yol, modeller = _realesrgan_bul()
    if not yol:
        ad = _ortak.ayarlar().get("realesrgan") or "realesrgan-ncnn-vulkan"
        sys.exit(f"realesrgan-ncnn-vulkan bulunamadi ({ad}); config.realesrgan'a tam yol yaz veya --engine optical kullan")
    return yol, modeller

def _loudnorm_af(a, streams):
    """--loudnorm verildiyse ve girdide ses akisi varsa FFmpeg -af loudnorm argumanlarini doner."""
    if not getattr(a, "loudnorm", False):
        return []
    if not any(s.get("codec_type") == "audio" for s in streams):
        return []
    hedef = getattr(a, "target_lufs", -14.0)
    if hedef is None:
        hedef = -14.0
    tp = max_tp_hesapla(hedef)
    return ["-af", f"loudnorm=I={float(hedef):.1f}:TP={tp:.1f}:LRA=11"]

def cmd_upscale(a):
    """Temiz master yukseltme (LOOK=0: renk/grain yok). Varsayilan optik: tek gecis Lanczos + mikro netlik,
    10-bit HEVC hvc1, gercek Rec.709 donusumu. AI yolu yalniz kayipsiz PNG zinciri kullanir."""
    eng = {"auto": "optical", "lanczos": "optical"}.get(a.engine, a.engine)
    if eng != "optical":
        _bulut_kip.yerel_yol_engelle(f"yerel yukseltme ({eng})")  # probe/ffmpeg'den once
    vopt, aopt = _upscale_video(a.codec)
    streams = probe(a.input)["streams"]
    fps = next(x for x in streams if x["codec_type"] == "video")["r_frame_rate"]
    af = _loudnorm_af(a, streams)
    if eng == "optical":
        ff(["ffmpeg", "-v", "error", "-y", "-i", a.input, "-map", "0:v:0", "-map", "0:a:0?",
            "-vf", upscale_optical_vf(a.size, a.fit, getattr(a, "cas", 0.0)), *vopt, *af, *aopt, "-movflags", "+faststart", a.o])
    else:
        ikili, modeller = _realesrgan()
        with tempfile.TemporaryDirectory(prefix="upscale_") as tmp:
            src, dst = os.path.join(tmp, "in"), os.path.join(tmp, "out")
            os.makedirs(src); os.makedirs(dst)
            ff(["ffmpeg", "-v", "error", "-i", a.input, "-compression_level", "1", os.path.join(src, "%06d.png")])
            r = subprocess.run([ikili, "-i", src, "-o", dst, "-n", a.model, "-s", "4", "-f", "png", "-j", "4:4:4",
                                *(["-m", modeller] if modeller else [])], capture_output=True, text=True)
            if r.returncode:
                sys.exit("realesrgan failed: " + r.stderr[-800:])
            girdi = ["-framerate", fps, "-i", os.path.join(dst, "%06d.png"), "-i", a.input]
            if eng == "hybrid":
                b = HYBRID_OPTIK_PAY
                fc = (f"[1:v]{fit(a.size, a.fit)},fps={fps},format=yuv420p10le[opt];"
                      f"[0:v]{fit(a.size, a.fit)},fps={fps},format=yuv420p10le[ai];"
                      f"[opt][ai]blend=all_expr='A*{b:.2f}+B*{1 - b:.2f}'[v]")
                ff(["ffmpeg", "-v", "error", "-y", *girdi, "-filter_complex", fc, "-map", "[v]", "-map", "1:a:0?",
                    *vopt, *af, *aopt, "-movflags", "+faststart", a.o])
            else:
                ff(["ffmpeg", "-v", "error", "-y", *girdi, "-map", "0:v", "-map", "1:a:0?", "-vf", fit(a.size, a.fit),
                    *vopt, *af, *aopt, "-movflags", "+faststart", a.o])
    print(json.dumps({"out": a.o, "engine": eng, "size": a.size, "codec": a.codec, "loudnorm": bool(af)}))

def cmd_interp(a):
    eng = a.engine
    ikili, model_yolu = _rife_bul(a.model)
    if eng == "auto":
        eng = "rife" if (ikili and not _bulut_kip.zorunlu_mu()) else "ffmpeg"
    if eng == "rife":
        _bulut_kip.yerel_yol_engelle("yerel kare ara degerleme (rife)")
    if eng == "rife" and not ikili:
        sys.exit(f"rife-ncnn-vulkan ya da {a.model} modeli bulunamadi (config.rife'a tam yol yaz, "
                 "vendor/videoturko/tools/rife altina kur, ya da --engine ffmpeg kullan)")
    # Goruntu kodlamasi: h264 = 8-bit onizleme (eski varsayilan), hevc10 / prores = master (LOOK=0, Rec.709 etiketli).
    vopt = _ortak.rec709_h264(15) if a.codec == "h264" else _upscale_video(a.codec)[0]
    if eng == "ffmpeg":
        ff(["ffmpeg", "-v", "error", "-y", "-i", a.input, "-vf",
            f"minterpolate=fps={a.fps}:mi_mode=mci:mc_mode=aobmc:vsbmc=1,scale=iw:ih:{_ortak.REC709_DONUSUM}",
            *vopt, "-c:a", "copy", a.o])
        note = "ffmpeg minterpolate can smear fast motion: review, prefer rife-ncnn-vulkan"
    else:
        kare, kaynak_fps = _kare_ve_fps(a.input)
        try:
            hedef = rife_hedef_kare(kare, kaynak_fps, float(a.fps))
        except ValueError as e:
            sys.exit(f"interp: {e}")
        with tempfile.TemporaryDirectory(prefix="rife_") as tmp:
            src, dst = os.path.join(tmp, "in"), os.path.join(tmp, "out"); os.makedirs(src); os.makedirs(dst)
            ff(["ffmpeg", "-v", "error", "-i", a.input, os.path.join(src, "%08d.png")])
            r = subprocess.run(rife_argv(ikili, model_yolu, src, dst, hedef), capture_output=True, text=True)
            if r.returncode or not os.listdir(dst):
                sys.exit("rife failed: " + (r.stderr or r.stdout)[-800:])
            ff(["ffmpeg", "-v", "error", "-y", "-framerate", str(a.fps), "-i", os.path.join(dst, "%08d.png"), "-i", a.input, "-map", "0:v", "-map", "1:a?",
                "-vf", f"scale=iw:ih:{_ortak.REC709_DONUSUM}", *vopt, "-c:a", "copy", "-movflags", "+faststart", a.o])
        note = f"rife {os.path.basename(model_yolu)}: {kare} kare @ {kaynak_fps:g} fps -> {hedef} kare @ {a.fps} fps"
    print(json.dumps({"out": a.o, "engine": eng, "fps": a.fps, "note": note}))

def text_png(a, text, w, h, fontsize, out, **kw):
    """Metni seffaf PNG'ye yazar (drawtext gerekmez); --font bir dosya yoluysa onu kullanir."""
    return _metin.png(text, out, w, h, boy=fontsize, font_dosyasi=font(a), **kw)

def cmd_card(a):
    w, h = (int(x) for x in a.size.split("x"))
    fade = f"fade=t=in:st=0:d=0.6,fade=t=out:st={max(0, a.seconds - 0.6):.3f}:d=0.6"
    with tempfile.TemporaryDirectory(prefix="card_") as d:
        png = text_png(a, a.text.replace("\\n", "\n"), w, h, a.fontsize, os.path.join(d, "card.png"),
                       hiza="center", dikey="center", satir=1.35)
        ff(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={a.bg}:s={w}x{h}:r={a.fps}:d={a.seconds}",
            "-i", str(png), "-f", "lavfi", "-t", str(a.seconds), "-i", "anullsrc=r=48000:cl=stereo",
            "-filter_complex", f"[0:v][1:v]overlay=0:0,format=yuv420p,{fade}[v]", "-map", "[v]", "-map", "2:a",
            "-t", str(a.seconds), "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", *_REC709, "-c:a", "aac", a.o])
    print(json.dumps({"card": a.o}))

def credits_metni(a):
    """Jenerik metni: --film verilirse 08_teslim/kunye.json (tek kaynak, son satir zorunlu AI etiketi), yoksa --file."""
    if getattr(a, "film", None):
        import _kunye
        film = _ortak.film_yolu(a.film)
        try:
            veri = _kunye.oku(film)
        except _kunye.KunyeBozuk as e:
            sys.exit(f"HATA: {e}")
        if veri.get("kaynak") is None:
            sys.exit("Kunye yok: once 08_teslim/kunye.json doldurun (Studio: Kunye).")
        return _kunye.jenerik_metni(veri)
    if not getattr(a, "file", None):
        sys.exit("credits icin --film ya da --file verin.")
    return open(a.file, encoding="utf-8").read().rstrip("\n")


def cmd_credits(a):
    w, h = (int(x) for x in a.size.split("x"))
    text = credits_metni(a)
    lines = text.count("\n") + 1
    blok_h = int(lines * a.fontsize * 1.4 + a.fontsize)
    speed = (h + blok_h) / a.seconds
    with tempfile.TemporaryDirectory(prefix="credits_") as d:
        png = text_png(a, text, w, blok_h, a.fontsize, os.path.join(d, "credits.png"), hiza="center", satir=1.4)
        ff(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=black:s={w}x{h}:r={a.fps}:d={a.seconds}",
            "-loop", "1", "-i", str(png), "-f", "lavfi", "-t", str(a.seconds), "-i", "anullsrc=r=48000:cl=stereo",
            "-filter_complex", f"[0:v][1:v]overlay=x=0:y='H-t*{speed:.3f}':shortest=1,format=yuv420p[v]",
            "-map", "[v]", "-map", "2:a", "-t", str(a.seconds),
            "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", *_REC709, "-c:a", "aac", a.o])
    print(json.dumps({"credits": a.o, "scroll_px_per_s": round(speed, 1)}))

def _video_boyut(path):
    v = next(s for s in probe(path)["streams"] if s["codec_type"] == "video")
    return int(v["width"]), int(v["height"])

def _codec_sec(codec, crf_h264=15, preset_h264="medium"):
    """codec (h264|hevc10|prores|prores_hw) -> (vopt, aopt, pix_fmt). 10-bit masterlari sessizce 8-bit'e dusurmez."""
    if codec == "hevc10":
        return _ortak.rec709_hevc10(13), ["-c:a", "aac", "-b:a", "320k", "-ar", "48000"], "yuv420p10le"
    if codec == "prores":
        return (["-c:v", "prores_ks", "-profile:v", "3", "-pix_fmt", "yuv422p10le", *_REC709],
                ["-c:a", "pcm_s24le", "-ar", "48000"], "yuv422p10le")
    if codec == "prores_hw":
        return (_ortak.rec709_prores_hw(), ["-c:a", "pcm_s24le", "-ar", "48000"], "p210le")
    return _ortak.rec709_h264(crf_h264, preset_h264), ["-c:a", "aac", "-b:a", "320k", "-ar", "48000"], "yuv420p"


def cmd_label(a):
    w, h = _video_boyut(a.input)
    en = f":enable='lt(t,{a.seconds})'" if a.seconds > 0 else ""
    boy = max(12, h // 36)
    kenar = max(8, h // 40)
    codec = getattr(a, "codec", "h264")
    vopt, _, _ = _codec_sec(codec, crf_h264=15, preset_h264="slow")
    with tempfile.TemporaryDirectory(prefix="label_") as d:
        png = text_png(a, a.text, w - 2 * kenar, boy * 3, boy, os.path.join(d, "label.png"),
                       renk="white@0.85", kutu="0x000000@0.35", hiza="right", dikey="bottom")
        ff(["ffmpeg", "-v", "error", "-y", "-i", a.input, "-i", str(png), "-filter_complex",
            f"[0:v][1:v]overlay={kenar}:H-h-{kenar}{en},scale=iw:ih:{_ortak.REC709_DONUSUM}[v]",
            "-map", "[v]", "-map", "0:a?", *vopt, "-c:a", "copy", a.o])
    print(json.dumps({"out": a.o, "label": a.text, "whole_film": a.seconds <= 0, "codec": codec}))

def _subs_burn(a):
    """Altyaziyi gomer (libass/subtitles filtresi gerekmez): her cue seffaf PNG olur, cue'lar ve aradaki bosluklar
    concat demuxer ile TEK bir seffaf katman akisina dizilir, tek overlay ile basilir (uzun filmde N girdi yok)."""
    cues = sorted(_metin.srt_oku(a.srt))
    if not cues:
        sys.exit(f"altyazi bos veya okunamadi: {a.srt}")
    w, h = _video_boyut(a.input)
    boy = max(14, h // 24)
    alan_h = boy * 4
    codec = getattr(a, "codec", "h264")
    vopt, _, _ = _codec_sec(codec, crf_h264=15, preset_h264="medium")
    with tempfile.TemporaryDirectory(prefix="subs_") as d:
        bos = os.path.join(d, "bos.png")
        ff(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=black@0.0:s={w}x{alan_h},format=rgba",
            "-frames:v", "1", bos])
        satirlar, t = ["ffconcat version 1.0"], 0.0
        for k, (bas, son, metin) in enumerate(cues):
            son = min(son, cues[k + 1][0]) if k + 1 < len(cues) else son   # cakisan cue'yu kirp
            if son <= max(bas, t):
                continue
            if bas > t:
                satirlar += [f"file '{bos}'", f"duration {bas - t:.3f}"]
            png = _metin.png(metin, os.path.join(d, f"s{k:05d}.png"), w, alan_h, boy=boy, hiza="center",
                             dikey="bottom", kutu="0x000000@0.45")
            satirlar += [f"file '{png}'", f"duration {son - max(bas, t):.3f}"]
            t = son
        satirlar += [f"file '{bos}'", "duration 1.000", f"file '{bos}'"]
        liste = os.path.join(d, "katman.ffconcat")
        open(liste, "w", encoding="utf-8").write("\n".join(satirlar) + "\n")
        ff(["ffmpeg", "-v", "error", "-y", "-i", a.input, "-f", "concat", "-safe", "0", "-i", liste,
            "-filter_complex", f"[1:v]format=rgba[s];[0:v][s]overlay=0:H-h-{h // 18}:eof_action=pass,scale=iw:ih:{_ortak.REC709_DONUSUM}[v]",
            "-map", "[v]", "-map", "0:a?", *vopt, "-c:a", "copy", a.o])

def cmd_subs(a):
    if a.burn:
        _subs_burn(a)
    else:
        codec = "mov_text" if a.o.endswith((".mp4", ".mov")) else "srt"
        ff(["ffmpeg", "-v", "error", "-y", "-i", a.input, "-i", a.srt, "-map", "0", "-map", "1", "-c", "copy", "-c:s", codec,
            "-metadata:s:s:0", f"language={a.lang}", a.o])
    print(json.dumps({"out": a.o, "burned": a.burn}))

def cmd_join(a):
    bilgiler = [probe(f) for f in a.inputs]
    v = next(s for s in bilgiler[0]["streams"] if s["codec_type"] == "video")
    size, fps = f"{v['width']}x{v['height']}", v["r_frame_rate"]
    codec = getattr(a, "codec", "h264")
    vopt, aopt, pix = _codec_sec(codec, crf_h264=14, preset_h264="medium")
    inputs, fc = [], []
    for i, (f, info) in enumerate(zip(a.inputs, bilgiler)):
        inputs += ["-i", f]
        has_a = any(s.get("codec_type") == "audio" for s in info.get("streams", []))
        if has_a:
            af = f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo[a{i}]"
        else:
            dur = max(0.04, float((info.get("format") or {}).get("duration") or 0.04))
            af = f"aevalsrc=0|0:d={dur:.6f}:s=48000,aformat=channel_layouts=stereo[a{i}]"
        fc.append(f"[{i}:v]{fit(size)},fps={fps},format={pix}[v{i}];{af}")
    fc.append("".join(f"[v{i}][a{i}]" for i in range(len(a.inputs))) + f"concat=n={len(a.inputs)}:v=1:a=1[v][a]")
    ff(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(fc), "-map", "[v]", "-map", "[a]",
        *vopt, *aopt, a.o])
    print(json.dumps({"out": a.o, "parts": len(a.inputs), "codec": codec}))

def cmd_export(a):
    p = PRESETS[a.preset]
    out = a.o if os.path.splitext(a.o)[1] else a.o + p["ext"]
    vf = ["-vf", fit(p["size"])] if p["size"] else ["-vf", f"scale=iw:ih:{_ortak.REC709_DONUSUM}"]
    af = _loudnorm_af(a, probe(a.input).get("streams", [])) if getattr(a, "loudnorm", False) else []
    ff(["ffmpeg", "-v", "error", "-y", "-i", a.input, *vf, *p["v"], *af, *p["a"], out])
    dur = float(probe(out)["format"]["duration"])
    warn = [f"{a.preset} max length {p['max_s']} s, file is {dur:.0f} s"] if p.get("max_s") and dur > p["max_s"] else []
    print(json.dumps({"out": out, "preset": a.preset, "duration_s": round(dur, 2), "loudnorm": bool(af), "warnings": warn}))

def cmd_qc(a):
    j = probe(a.input)
    v = next((s for s in j["streams"] if s["codec_type"] == "video"), None)
    au = next((s for s in j["streams"] if s["codec_type"] == "audio"), None)
    rep, warn, fail = {"duration_s": round(float(j["format"]["duration"]), 2)}, [], []
    if v:
        rep["video"] = f"{v['codec_name']} {v['width']}x{v['height']} @ {v['r_frame_rate']}"
        import _kapi
        rep["color"] = {k: v.get(k) for k in ("pix_fmt", *_kapi.REC709_ETIKET)}
        renk = _kapi.rec709_sorunu(v, master=a.master)
        if renk:
            fail.append(f"Rec.709 degil ({renk}); QuickTime sahte HDR gosterir, 'bitir upscale' veya 'kurgu --surum master' ile yeniden yaz")
    else:
        warn.append("no video stream")
    if au:
        rep["audio"] = f"{au['codec_name']} {au.get('sample_rate')} Hz {au.get('channels')} ch"
    else:
        warn.append("no audio stream")
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", a.input, "-vf", "blackdetect=d=0.5:pix_th=0.08,freezedetect=n=0.003:d=2", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    blacks = [l.split("black_start:")[1].split()[0] for l in r.splitlines() if "black_start:" in l]
    freezes = [l.split("freeze_start: ")[1].strip() for l in r.splitlines() if "freeze_start:" in l]
    rep["black_segments_at"] = blacks[:20]; rep["frozen_segments_at"] = freezes[:20]
    if len(blacks) > 2: warn.append(f"{len(blacks)} black segments (fades are fine; check the others)")
    if freezes: warn.append(f"{len(freezes)} frozen segments >= 2 s: check for stalled AI clips")
    if au:
        r = ff(["ffmpeg", "-hide_banner", "-nostats", "-i", a.input, "-af", "loudnorm=print_format=json", "-f", "null", "-"]).stderr
        m = json.loads(r[r.rindex("{"):r.rindex("}") + 1])
        max_tp = max_tp_hesapla(a.target_lufs, getattr(a, "max_tp", None))
        rep["loudness"] = {"I": float(m["input_i"]), "TP": float(m["input_tp"]), "LRA": float(m["input_lra"]), "max_tp": max_tp}
        if a.target_lufs is not None and abs(float(m["input_i"]) - a.target_lufs) > 1:
            warn.append(f"loudness {m['input_i']} LUFS, target {a.target_lufs}")
        if float(m["input_tp"]) > max_tp:
            warn.append(f"true peak {m['input_tp']} dBTP > {max_tp}")
    rep["result"] = "FAIL" if fail else ("PASS" if not warn else "WARN")
    rep["failures"] = fail; rep["warnings"] = warn
    rep["not_checked"] = ["AI disclosure label present (look)", "credits/licenses complete", "story/continuity (watch it)"]
    print(json.dumps(rep, indent=1, ensure_ascii=False))
    if fail:
        sys.exit(2)

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("upscale"); p.add_argument("input"); p.add_argument("-o", required=True); p.add_argument("--size", default="1920x1080")
    p.add_argument("--engine", default="auto", choices=["auto", "optical", "lanczos", "realesrgan", "hybrid"])
    p.add_argument("--model", default=VARSAYILAN_MODEL)
    p.add_argument("--codec", default="hevc10", choices=["hevc10", "prores", "prores_hw", "h264"])
    p.add_argument("--fit", default="crop", choices=["crop", "pad"])
    p.add_argument("--cas", type=float, default=0.0, help="AMD Contrast Adaptive Sharpen (0.0=kapali, LOOK=0)")
    p.add_argument("--loudnorm", action="store_true", help="sesi -14 LUFS (yayin standardi) duzeyine normalize et")
    p.add_argument("--target-lufs", type=float, default=-14.0, help="hedef LUFS (--loudnorm ile, varsayilan -14.0)")
    p = sp.add_parser("interp"); p.add_argument("input"); p.add_argument("-o", required=True); p.add_argument("--fps", type=int, default=48)
    p.add_argument("--engine", default="auto", choices=["auto", "rife", "ffmpeg"])
    p.add_argument("--model", default=RIFE_MODEL)
    p.add_argument("--codec", default="h264", choices=["h264", "hevc10", "prores", "prores_hw"])
    for name in ("card", "credits"):
        p = sp.add_parser(name); p.add_argument("-o", required=True); p.add_argument("--size", default="1920x1080"); p.add_argument("--fps", default="24")
        p.add_argument("--font"); p.add_argument("--fontsize", type=int, default=72 if name == "card" else 44)
        p.add_argument("--seconds", type=float, default=4 if name == "card" else 20)
        if name == "card":
            p.add_argument("--text", required=True); p.add_argument("--bg", default="black")
        else:
            p.add_argument("--file", help="duz metin jenerik dosyasi")
            p.add_argument("--film", help="kunyeyi 08_teslim/kunye.json'dan al (AI etiketi satiri zorunlu)")
    p = sp.add_parser("label"); p.add_argument("input"); p.add_argument("-o", required=True); p.add_argument("--font")
    p.add_argument("--text", default="Yapay zekâ ile üretilmiştir · AI-generated"); p.add_argument("--seconds", type=float, default=0)
    p.add_argument("--codec", default="h264", choices=["h264", "hevc10", "prores", "prores_hw"])
    p = sp.add_parser("subs"); p.add_argument("input"); p.add_argument("--srt", required=True); p.add_argument("-o", required=True)
    p.add_argument("--burn", action="store_true"); p.add_argument("--lang", default="tur")
    p.add_argument("--codec", default="h264", choices=["h264", "hevc10", "prores", "prores_hw"])
    p = sp.add_parser("join"); p.add_argument("inputs", nargs="+"); p.add_argument("-o", required=True)
    p.add_argument("--codec", default="h264", choices=["h264", "hevc10", "prores", "prores_hw"])
    p = sp.add_parser("export"); p.add_argument("input"); p.add_argument("-o", required=True); p.add_argument("--preset", required=True, choices=list(PRESETS))
    p.add_argument("--loudnorm", action="store_true", help="sesi -14 LUFS (yayin standardi) duzeyine normalize et")
    p.add_argument("--target-lufs", type=float, default=-14.0, help="hedef LUFS (--loudnorm ile, varsayilan -14.0)")
    p = sp.add_parser("qc"); p.add_argument("input"); p.add_argument("--target-lufs", type=float); p.add_argument("--max-tp", type=float)
    p.add_argument("--master", action="store_true", help="4K master: 10-bit de zorunlu")
    a = ap.parse_args()
    {"upscale": cmd_upscale, "interp": cmd_interp, "card": cmd_card, "credits": cmd_credits, "label": cmd_label, "subs": cmd_subs,
     "join": cmd_join, "export": cmd_export, "qc": cmd_qc}[a.cmd](a)

if __name__ == "__main__":
    main()
