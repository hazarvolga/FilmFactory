#!/usr/bin/env python3
"""sinema-studyo doctor: kurulum, bagimlilik ve model kontrolu. Hicbir sey degistirmez.

  doctor.py            tablo + her eksik icin ne ise yaradigi
  doctor.py --json     makine okunur cikti

ZORUNLU eksikse cikis kodu 1, yalniz opsiyonel eksikse 0.
"""
import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ortak  # noqa: E402
import _prompt_zengin  # noqa: E402
import _voxcpm2  # noqa: E402
import finish  # noqa: E402  (Real-ESRGAN / RIFE arama kurali tek yerde)

AJAN_KLASORLERI = {
    "Claude Code": "~/.claude/skills",
    "Codex / OpenCode / Antigravity (.agents)": "~/.agents/skills",
    "Antigravity IDE": "~/.gemini/config/skills",
    "Antigravity (eski)": "~/.gemini/antigravity/skills",
    "Antigravity CLI": "~/.gemini/antigravity-cli/skills",
    "OpenCode": "~/.config/opencode/skills",
}


def satir(sonuc, seviye, ad, ok, detay, gerek):
    sonuc.append({"seviye": seviye, "ad": ad, "ok": bool(ok), "detay": detay, "ne_icin": gerek})


def _mlx_resident_limiti(ps_cikti=None):
    """Calisan mlx-serve surecinden --max-resident-models degerini okur; yoksa None."""
    if ps_cikti is None:
        try:
            r = subprocess.run(["ps", "-ax", "-o", "args="], capture_output=True, text=True, timeout=3)
            ps_cikti = r.stdout if r.returncode == 0 else ""
        except (OSError, subprocess.SubprocessError):
            return None
    for satir_metin in str(ps_cikti).splitlines():
        if "mlx-serve" not in satir_metin and "mlx_serve" not in satir_metin:
            continue
        m = re.search(r"--max-resident-models(?:=|\s+)(\d+)", satir_metin)
        if m:
            return int(m.group(1))
    return None


def _sistem_ram_gb(machine=None):
    """Toplam sistem bellegini GB cinsinden doner (/v1/models machine.total_mib veya sysctl hw.memsize)."""
    if isinstance(machine, dict) and machine.get("total_mib"):
        try:
            return float(machine["total_mib"]) / 1024.0
        except (TypeError, ValueError):
            pass
    if sys.platform == "darwin":
        try:
            r = subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True, timeout=2)
            if r.returncode == 0 and r.stdout.strip().isdigit():
                return int(r.stdout.strip()) / (1024.0 ** 3)
        except (OSError, subprocess.SubprocessError):
            pass
    return None


def mlx_yerlesik_kontrol(machine=None, ps_cikti=None):
    """48 GB+ Mac'te --max-resident-models 1 ayarini ONERILEN uyari olarak bildirir."""
    limit = _mlx_resident_limiti(ps_cikti=ps_cikti)
    if limit is None:
        return None
    ram_gb = _sistem_ram_gb(machine=machine)
    if ram_gb is not None and ram_gb >= 47.0 and limit == 1:
        return (
            "ONERILEN",
            False,
            f"--max-resident-models 1 ({ram_gb:.0f} GB RAM)",
            "LLM+FLUX gecisinde 503 beklemesi: 48 GB+ Mac'te >= 2 yapin (MLX-Serve ayarlari)",
        )
    ram_etiket = f" ({ram_gb:.0f} GB RAM)" if ram_gb is not None else ""
    return ("BILGI", True, f"--max-resident-models {limit}{ram_etiket}", "")


def yukseltme_araclari():
    """Real-ESRGAN ve RIFE: finish.py'nin gercekten kullandigi yerde aranir (config, PATH, vendor/videoturko)."""
    s = []
    esrgan, _ = finish._realesrgan_bul()
    satir(s, "OPSIYONEL", "Real-ESRGAN", esrgan, esrgan or "yok (lanczos'a duser)", "4K AI upscale")
    rife, model = finish._rife_bul()
    satir(s, "OPSIYONEL", "rife-ncnn-vulkan", rife, f"{rife} ({os.path.basename(model)})" if rife else
          "yok (ffmpeg minterpolate'e duser)", "48 fps ara kare")
    return s


def prompt_zengin_satiri(film):
    """--film verildiginde: H3 zengin prompt tazeligi (BILGI; cikis kodunu etkilemez)."""
    ozet = _prompt_zengin.film_ozeti(film)
    detay = _prompt_zengin.bayat_uyarisi(film) or f"{len(ozet['taze'])} taze, {len(ozet['yok'])} yok, bayat yok"
    return {"seviye": "BILGI", "ad": "H3 zengin prompt", "ok": not ozet["bayat"], "detay": detay,
            "ne_icin": "sinema.py prompt zenginlestir <film> --hepsi --bayat --yaz --yeniden"}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--film", help="film klasoru: filme ozel denetimler (H3 zengin prompt tazeligi)")
    a = ap.parse_args()
    s = []
    if a.film:
        s.append(prompt_zengin_satiri(_ortak.film_yolu(a.film)))
    cfg = _ortak.ayarlar()
    satir(s, "ZORUNLU", "python >= 3.10", sys.version_info >= (3, 10), sys.version.split()[0], "tum betikler")
    for t in ("ffmpeg", "ffprobe"):
        satir(s, "ZORUNLU", t, _ortak.arac(t), _ortak.arac(t) or "yok (brew install ffmpeg)", "tum medya islemleri")
    if _ortak.arac("ffmpeg"):
        f = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout
        satir(s, "ZORUNLU", "ffmpeg overlay", " overlay " in f, "var" if " overlay " in f else "yok",
              "metin katmani: storyboard, jenerik, AI etiketi, afis, altyazi")
        for flt, ne in (("loudnorm", "LUFS"), ("deesser", "VO tedavisi"), ("sidechaincompress", "ducking")):
            satir(s, "ONERILEN", f"ffmpeg {flt}", f" {flt} " in f, "var" if f" {flt} " in f else "yok", ne)
        satir(s, "BILGI", "ffmpeg drawtext/subtitles", True,
              "kullanilmiyor (metin _metin.py ile PNG + overlay)", "")
    import _metin  # noqa: E402
    chrome = _metin.chrome_yolu()
    cv2_var = importlib.util.find_spec("cv2") is not None
    satir(s, "ZORUNLU", "metin katmani", chrome or cv2_var,
          "Chrome" if chrome else ("OpenCV (yalniz ASCII)" if cv2_var else "yok: Chrome kur veya pip install opencv-python"),
          "storyboard, jenerik, AI etiketi, afis, gomulu altyazi")
    satir(s, "ONERILEN", "Chrome/Chromium (Unicode metin)", chrome, chrome or "yok (OpenCV'ye duser, Turkce harfler sadelesir)",
          "Turkce karakterli metin katmani; SINEMA_CHROME ile yol verilebilir")
    import _iskelet  # noqa: E402
    iskelet_ok, iskelet_neden = _iskelet.hazir()
    satir(s, "ONERILEN", "nesne iskeleti (three.js + Chrome + capture.mjs)", iskelet_ok, "hazir" if iskelet_ok else iskelet_neden,
          "kritik tasit referansi: yapi kodla kurulur; yoksa sahne karesine duser (internet gerekmez)")
    satir(s, "ONERILEN", "numpy", importlib.util.find_spec("numpy"), "pip install numpy", "beats, besteci maket/qc")
    satir(s, "OPSIYONEL", "librosa", importlib.util.find_spec("librosa"), "pip install librosa", "daha iyi vurus analizi")
    url = _ortak.mlx_url()
    try:
        with urllib.request.urlopen(url + "/v1/models", timeout=3) as r:
            veri = json.load(r)
        ms = veri.get("data", []) if isinstance(veri, dict) else []
        caps = sorted({c for m in ms for c in (m.get("capabilities") or [])})
        satir(s, "ONERILEN", "MLX-Serve", True, f"{url} ({len(ms)} model; {', '.join(caps)})", "FLUX, ACE-Step, Stable Audio, Kokoro")
        satir(s, "ONERILEN", "ACE-Step (music)", "music" in caps, "yuklu" if "music" in caps else "music yetenekli model yok",
              "film muzigi (besteci.py)")
        yerlesik = mlx_yerlesik_kontrol(machine=veri.get("machine") if isinstance(veri, dict) else None)
        if yerlesik:
            satir(s, yerlesik[0], "MLX-Serve yerlesik model", yerlesik[1], yerlesik[2], yerlesik[3])
    except Exception as e:  # noqa: BLE001
        satir(s, "ONERILEN", "MLX-Serve", False, f"{url} ulasilamadi ({type(e).__name__})", "keyframe, muzik, efekt, Ingilizce TTS")
    vt = _ortak.vt_root()
    satir(s, "OPSIYONEL", "VideoTurko / MiniMax H3", (vt / "engine_mac" / "bin" / "sd-cli").exists(), str(vt),
          "yerel H3 cekim (VT_ROOT veya config.videoturko)")
    s.extend(yukseltme_araclari())
    satir(s, "OPSIYONEL", "mlx-audio (Chatterbox)", importlib.util.find_spec("mlx_audio"), "pip install mlx-audio",
          "yerel cok dilli TTS (Turkce)")
    vk = _voxcpm2.kok()
    satir(s, "OPSIYONEL", "VoxCPM2 (ses tasarimi)", _voxcpm2.kurulu(vk), str(vk) if _voxcpm2.kurulu(vk) else
          f"{vk} yok (vendor/voxcpm2: bash scripts/kur.sh --kok ~/vox)", "tarifle tasarlanan Turkce ses, kelime zamani")
    for t, ne in (("mflux-generate-qwen-edit", "referanstan keyframe, bolgesel duzeltme, detay (gorsel.py)"),
                  ("mflux-generate-z-image-turbo", "daha iyi anatomili metinden gorsel (opsiyonel)")):
        satir(s, "ONERILEN" if "qwen" in t else "OPSIYONEL", t, _ortak.arac(t), _ortak.arac(t) or "uv tool install mflux", ne)
    satir(s, "OPSIYONEL", "mlx-whisper", importlib.util.find_spec("mlx_whisper"), "pip install mlx-whisper",
          "dublaj/altyazi icin transkripsiyon")
    import blender_kopru  # noqa: E402
    blender_yol, _ = blender_kopru.blender_bul()
    satir(s, "OPSIYONEL", "blender", blender_yol, blender_yol or "yok (/Applications/Blender.app veya BLENDER_PATH)",
          "3B sahne ve GLB donanim renderi (blender_kopru.py)")
    satir(s, "OPSIYONEL", "node", _ortak.arac("node"), _ortak.arac("node") or "yok (Node 22+)",
          "kod motoru ve cinecode capture.mjs")
    import _kod_motor  # noqa: E402
    s.extend(_kod_motor.doctor_satirlari())   # secmeli HyperFrames / Remotion CLI (OPSIYONEL)
    satir(s, "OPSIYONEL", "pysubs2", importlib.util.find_spec("pysubs2"), "pip install pysubs2",
          "gelismis altyazi bicimlendirme (ASS/SRT)")
    satir(s, "OPSIYONEL", "scenedetect", importlib.util.find_spec("scenedetect"), "pip install scenedetect",
          "otomatik sahne/kesme bolme (sahne_bol.py)")
    satir(s, "OPSIYONEL", "caffeinate", _ortak.arac("caffeinate"), "yalniz macOS", "gece kuyrugunda uyku engelleme")
    gg = bool(os.environ.get("GOOGLE_TTS_API_KEY")) or bool(_ortak.arac("gcloud"))
    satir(s, "OPSIYONEL", "Google Cloud TTS", gg, "GOOGLE_TTS_API_KEY veya gcloud", "yedek bulut TTS")
    satir(s, "OPSIYONEL", "MuseTalk", bool(cfg.get("musetalk_root")), cfg.get("musetalk_root") or "config.musetalk_root yok",
          "dudak senkronu")
    for ad, kok in (cfg.get("motorlar") or {}).items():
        satir(s, "OPSIYONEL", f"motor {ad}", Path(kok).expanduser().exists(), kok, "motor.py")
    satir(s, "BILGI", "ayar dosyasi", Path(cfg["_dosya"]).exists(), cfg["_dosya"], "yol ve saglayici ayarlari")
    satir(s, "BILGI", "film koku", True, str(_ortak.film_kok()), "Filmler/")
    kurulu = [ad for ad, k in AJAN_KLASORLERI.items() if (Path(k).expanduser() / "sinema-studyo" / "SKILL.md").exists()]
    satir(s, "BILGI", "ajan kurulumu", bool(kurulu), ", ".join(kurulu) or "hicbir ajan klasorunde yok (./install.sh)",
          "Claude Code, Codex, OpenCode, Antigravity")
    if a.json:
        print(json.dumps(s, ensure_ascii=False, indent=1))
    else:
        print(f"sinema-studyo {_ortak.SURUM} doctor\n")
        for x in s:
            d = "OK " if x["ok"] else ("-- " if x["seviye"] in ("OPSIYONEL", "BILGI") else "!! ")
            print(f"{d} {x['seviye']:9} {x['ad']:28} {x['detay']}" + ("" if x["ok"] else f"   [{x['ne_icin']}]"))
    sys.exit(1 if any(x["seviye"] == "ZORUNLU" and not x["ok"] for x in s) else 0)


if __name__ == "__main__":
    main()
