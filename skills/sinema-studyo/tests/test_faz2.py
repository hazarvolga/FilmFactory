"""Faz 2 birim testleri: finish.py, mix.py ve ses.py yukseltmeleri (GPU gerektirmez)."""
import json
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

import finish  # noqa: E402
import mix  # noqa: E402
import ses  # noqa: E402


# ------------------------------------------------------------------ finish.py
def test_finish_max_tp_defaults():
    assert finish.max_tp_hesapla(-14) == -1.0
    assert finish.max_tp_hesapla(-16) == -1.0
    assert finish.max_tp_hesapla(None) == -1.0
    assert finish.max_tp_hesapla(-23) == -2.0
    assert finish.max_tp_hesapla(-24) == -2.0
    assert finish.max_tp_hesapla(-27) == -2.0
    assert finish.max_tp_hesapla(-14, max_tp=-1.5) == -1.5


def test_finish_youtube_2k_21x9_preset():
    assert "youtube_2k_21x9" in finish.PRESETS
    p = finish.PRESETS["youtube_2k_21x9"]
    assert p["size"] == "2560x1072"
    assert "bt709" in p["v"]
    assert "tv" in p["v"]
    assert "hvc1" in p["v"]


def test_finish_upscale_optical_cas():
    vf_default = finish.upscale_optical_vf("3840x1608", "crop", cas=0.0)
    assert "cas=" not in vf_default
    assert "unsharp=" in vf_default
    vf_cas = finish.upscale_optical_vf("3840x1608", "crop", cas=0.35)
    assert vf_cas.endswith(",cas=0.35")


# ------------------------------------------------------------------ mix.py
def test_mix_five_bus_fol_and_netflix_metadata():
    assert mix.BUS_STEM["foley"] == "FOL"
    assert set(mix.BUS_STEM.values()) == {"DX", "MX", "FX", "FOL", "AMB"}
    assert mix.TARGETS["netflix"] == (-27, -2.0, 18)
    assert "dialog-gated" in mix.TARGET_NOTES["netflix"]


def test_mix_carve_and_sub_mono_filters():
    c = mix.carve_filter()
    assert "equalizer=f=2000" in c
    assert "g=-3.0" in c
    sm = mix.sub_mono_filter(100, "[mixraw]", "[o]")
    assert "lowpass=f=100" in sm
    assert "highpass=f=100" in sm
    assert "pan=stereo|c0=0.5*c0+0.5*c1|c1=0.5*c0+0.5*c1" in sm


def test_mix_render_plan_fol_carve_sub_mono_and_phase(tmp_path):
    film = tmp_path / "demo"
    (film / "06_ses" / "mix").mkdir(parents=True)
    for name, freq in (("vo.wav", 440), ("mx.wav", 220), ("fol.wav", 880)):
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"sine=f={freq}:d=1.2",
             "-ar", "48000", "-ac", "2", str(film / "06_ses" / name)],
            check=True,
        )
    plan_p = film / "06_ses" / "mix" / "mix.json"
    plan_p.write_text(json.dumps({
        "katmanlar": [
            {"file": "06_ses/vo.wav", "at": 0.0, "bus": "dialogue"},
            {"file": "06_ses/mx.wav", "at": 0.0, "bus": "music"},
            {"file": "06_ses/fol.wav", "at": 0.1, "bus": "foley"},
        ]
    }), encoding="utf-8")
    out_mix = film / "06_ses" / "mix" / "mix-v1.wav"
    stems, sure = mix.render_plan(str(film), str(plan_p), str(out_mix), str(film / "06_ses" / "stems"),
                                  carve=True, sub_mono=True)
    assert out_mix.exists()
    assert set(stems.keys()) == {"DX", "MX", "FOL"}
    assert Path(stems["FOL"]).exists()
    assert sure >= 1.2
    ph = mix.phase_check(str(out_mix))
    assert ph["phase_mean"] is not None
    assert ph["mono_ok"] is True


# ------------------------------------------------------------------ ses.py
def test_ses_mesafe_lpf_and_tedavi_filters():
    assert ses.mesafe_lpf(0) == ""
    assert ses.mesafe_lpf(15) == ""
    lpf_30 = ses.mesafe_lpf(30)
    lpf_150 = ses.mesafe_lpf(150)
    assert lpf_30.startswith("lowpass=f=")
    assert lpf_150.startswith("lowpass=f=")
    hz_30 = int(lpf_30.split("=")[-1])
    hz_150 = int(lpf_150.split("=")[-1])
    assert hz_150 < hz_30 < 12000

    af, is_fc = ses.tedavi_filtre("oda", lufs=-20, mesafe=150, ir=None)
    assert is_fc is False
    assert f"lowpass=f={hz_150}" in af
    assert "loudnorm=I=-20" in af

    fc, is_fc2 = ses.tedavi_filtre("kuru", lufs=-20, mesafe=50, ir="oda_ir.wav")
    assert is_fc2 is True
    assert "afir=dry=10:wet=10" in fc
    assert "lowpass=f=" in fc


def test_ses_tedavi_with_ir_and_mesafe_ffmpeg(tmp_path):
    vo = tmp_path / "vo.wav"
    ir = tmp_path / "ir.wav"
    out_dir = tmp_path / "out"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=440:d=1.0",
         "-ar", "48000", "-ac", "1", str(vo)],
        check=True,
    )
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anoisesrc=d=0.2:a=0.1",
         "-af", "afade=t=out:st=0.02:d=0.18", "-ar", "48000", "-ac", "1", str(ir)],
        check=True,
    )
    r = subprocess.run(
        [sys.executable, str(SCRIPTS / "ses.py"), "tedavi", str(vo),
         "--ortam", "kuru", "--mesafe", "150", "--ir", str(ir), "--out-dir", str(out_dir)],
        capture_output=True, text=True,
    )
    assert r.returncode == 0, r.stderr
    assert (out_dir / "vo.wav").exists()
