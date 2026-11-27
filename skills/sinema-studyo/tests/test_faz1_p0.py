"""Faz 1 P0 skill testleri: besteci yeni aday seed artisi, finish --loudnorm, gorsel k_mekan/k_isik grafik uyumu."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import besteci  # noqa: E402
import finish  # noqa: E402
import gorsel  # noqa: E402
import mlx_medya  # noqa: E402


# --- 1. besteci uret --aday 1: aday.wav varsa seed artirip aday_s43.wav, aday_s44.wav uretir ---
def test_besteci_uret_mevcut_aday_varsa_yeni_seed_secer_ve_kaydeder(tmp_path, monkeypatch):
    film = tmp_path / "film"
    ses = film / "06_ses"
    cues_dir = ses / "muzik" / "cues" / "1M1"
    cues_dir.mkdir(parents=True)
    (ses / "score_plan.json").write_text(json.dumps({
        "stil": {"keyscale": "D minor", "palet": "minimal synth"},
        "temalar": {"A": {"motif": "D4:1 F4:1", "akorlar": "Dm"}},
    }), encoding="utf-8")
    (ses / "cue_sheet.json").write_text(json.dumps({
        "fps": 24,
        "cues": [{"id": "1M1", "giris": 0.0, "cikis": 10.0, "bpm": 100, "meter": "4/4",
                  "keyscale": "D minor", "prompt": "minimal pulse", "adaylar": [], "secili": None}],
    }), encoding="utf-8")
    monkeypatch.setattr(besteci._ortak, "film_yolu", lambda f: film)
    import _kapi
    monkeypatch.setattr(_kapi, "uygula", lambda *a, **k: None)
    monkeypatch.setattr(mlx_medya, "model_sec", lambda tur, m, dry: "ace-step-1.5")

    istekler = []

    def sahte_istek(uc, govde, dry):
        istekler.append(dict(govde))
        return (b"RIFF\x00\x00\x00\x00WAVE", "audio/wav")

    monkeypatch.setattr(mlx_medya, "istek", sahte_istek)

    def calistir(yeniden=False):
        a = argparse.Namespace(film=str(film), cue="1M1", mod="metin", aday=1, seed=42,
                               yapi=False, ekstra=None, dry_run=False, yeniden=yeniden, kapi_atla=None)
        besteci.k_uret(a)

    calistir()
    calistir()
    calistir()

    assert [x["seed"] for x in istekler] == [42, 43, 44]
    assert (cues_dir / "aday.wav").exists()
    assert (cues_dir / "aday_s43.wav").exists()
    assert (cues_dir / "aday_s44.wav").exists()
    cs = json.loads((ses / "cue_sheet.json").read_text(encoding="utf-8"))
    adaylar = cs["cues"][0]["adaylar"]
    assert "06_ses/muzik/cues/1M1/aday.wav" in adaylar
    assert "06_ses/muzik/cues/1M1/aday_s43.wav" in adaylar
    assert "06_ses/muzik/cues/1M1/aday_s44.wav" in adaylar


# --- 2. finish.py --loudnorm: upscale ve export -14 LUFS loudnorm uygular ---
def _sesli_klip(yol):
    subprocess.run([
        "ffmpeg", "-v", "error", "-y",
        "-f", "lavfi", "-i", "color=c=0x11151C:s=320x180:r=24:d=1.5",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=1.5",
        "-af", "volume=-24dB",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
        str(yol),
    ], check=True)


def test_finish_upscale_loudnorm_ff_argumani_ekler_ve_sesi_normalize_eder(tmp_path):
    src = tmp_path / "in.mp4"
    out = tmp_path / "out.mp4"
    _sesli_klip(src)
    a = argparse.Namespace(input=str(src), o=str(out), size="640x360", engine="optical",
                           model="realesrgan-x4plus", codec="h264", fit="crop", cas=0.0,
                           loudnorm=True, target_lufs=-14.0)
    finish.cmd_upscale(a)
    assert out.exists() and out.stat().st_size > 0
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(out),
                        "-af", "loudnorm=print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True, check=True).stderr
    m = json.loads(r[r.rindex("{"):r.rindex("}") + 1])
    # -24 dB civarindaki girdi -14 LUFS hedefine yaklasmis olmali
    assert -16.5 <= float(m["input_i"]) <= -12.0


def test_finish_export_loudnorm_opsiyonel_ve_sessiz_videoda_hata_vermez(tmp_path, monkeypatch):
    yakala = []
    monkeypatch.setattr(finish, "ff", lambda cmd: yakala.append(cmd))
    monkeypatch.setattr(finish, "probe", lambda p: {
        "streams": [{"codec_type": "video"}, {"codec_type": "audio"}],
        "format": {"duration": "10.0"},
    })
    a = argparse.Namespace(input="in.mp4", o=str(tmp_path / "exp.mp4"), preset="youtube_1080",
                           loudnorm=True, target_lufs=-14.0)
    finish.cmd_export(a)
    assert "-af" in yakala[0] and "loudnorm=I=-14.0:TP=-1.0:LRA=11" in yakala[0]

    # Sessiz videoda -af eklenmez
    yakala.clear()
    monkeypatch.setattr(finish, "probe", lambda p: {
        "streams": [{"codec_type": "video"}],
        "format": {"duration": "10.0"},
    })
    finish.cmd_export(a)
    assert "-af" not in yakala[0]


# --- 3. gorsel.py k_mekan & k_isik grafik niyette photographic / borders-frames-screens zorlamaz ---
def test_gorsel_mekan_ve_isik_grafik_planda_photographic_ve_cerceve_negatifini_atlar(tmp_path, monkeypatch):
    film = tmp_path / "film"
    (film / "00_brief").mkdir(parents=True)
    (film / "00_brief" / "brief.md").write_text("- Referanslar: Koyu grafit teknik pafta (#0F1115), Swiss grid\n", encoding="utf-8")
    (film / "continuity.json").write_text(json.dumps({
        "capture_lock": "Fixed orthographic technical camera, motion graphic",
        "locations": {"pafta": {"description": "Dark graphite technical board with hairline grid and title block"}},
        "time_of_day": {"grafik_ton": {"description": "Flat high-contrast editorial lighting on dark graphite"}},
    }), encoding="utf-8")
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda f: film)

    cagrilar = []
    monkeypatch.setattr(gorsel, "calistir_motor", lambda islem, prompt, cikti, w, h, seed, gorseller, dry, neg="":
                        cagrilar.append({"prompt": prompt, "neg": neg}))

    gorsel.k_mekan(argparse.Namespace(film=str(film), ad="pafta", tarif=None, aday=1, seed=42, dry_run=True, negatif=""))
    gorsel.k_isik(argparse.Namespace(film=str(film), ad="grafik_ton", tarif=None, aday=1, seed=42, dry_run=True, negatif=""))

    assert len(cagrilar) == 2
    for c in cagrilar:
        assert "photographic" not in c["prompt"].lower()
        assert "no photorealism" in c["prompt"].lower()
        for yasak in ("borders", "frames", "dividing lines", "screens"):
            assert yasak not in c["neg"].lower()
