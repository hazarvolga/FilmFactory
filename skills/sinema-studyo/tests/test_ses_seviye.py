"""Kurgu ses seviyesi: efekt normalizasyonu ve muzik kisma (gercek ffmpeg ile olculur)."""
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _ses_seviye as sv  # noqa: E402
import kurgu_cikar as kc  # noqa: E402

FF = shutil.which("ffmpeg") or "ffmpeg"

ffmpeg_gerekli = pytest.mark.ffmpeg_gerekli


def test_normalize_tepeyi_hedefe_tasir_ve_sinirlar():
    assert sv.normalize_db(-13.5) == 10.5
    assert sv.normalize_db(-60.0) == sv.NORM_UST          # bos dosya asiri yukseltilmez
    assert sv.normalize_db(2.0) == -5.0
    assert sv.normalize_db(None) == 0.0


def test_kisma_yoksa_ifade_yok():
    assert sv.kisma_ifadesi([], 5) is None
    assert sv.kisma_ifadesi([(1, 2)], 0) is None


def test_seviyele_efekte_norm_muzige_kisma_ortam_dokunulmaz():
    sesler = [{"rol": "music", "yol": "m.wav", "at": 0, "kare": 480},
              {"rol": "effects", "yol": "e.wav", "at": 1.0, "sure": 0.5, "kare": 12},
              {"rol": "ambience", "yol": "a.wav", "at": 0, "kare": 100}]
    yeni = sv.seviyele(sesler, 24, tepe_olc=lambda y: -13.5)
    assert yeni[1]["norm_db"] == 10.5 and "kisma" in yeni[0] and "norm_db" not in yeni[2] and "kisma" not in yeni[2]
    assert "norm_db" not in sesler[1]                       # girdi degismez


def _rms(yol, bas, sure):
    r = subprocess.run([FF, "-v", "info", "-nostats", "-ss", str(bas), "-t", str(sure), "-i", str(yol),
                        "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True, check=False)
    return float(re.search(r"mean_volume:\s*(-?[\d.]+) dB", r.stderr).group(1))


@ffmpeg_gerekli
def test_ffmpeg_ifadesi_muzigi_pencerede_kisar(tmp_path):
    ifade = sv.kisma_ifadesi([(1.0, 2.0)], 6)
    out = tmp_path / "o.wav"
    subprocess.run([FF, "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=440:d=3", "-filter_complex",
                    f"[0:a]volume='{ifade}':eval=frame[a]", "-map", "[a]", str(out)], check=True)
    fark = _rms(out, 0.2, 0.6) - _rms(out, 1.2, 0.6)
    assert 5.0 < fark < 7.0


def test_rough_cmd_kazanc_ve_kisma_tek_volume_zincirinde():
    olay = {"yol": Path("/x/a.mp4"), "giris": 0, "cikis": 48, "meta": {"ses": False}}
    sesler = [{"yol": Path("/x/m.wav"), "at": 0, "kare": 48, "gain_db": -2, "kisma": "1-0.5*clip(t,0,1)"},
              {"yol": Path("/x/e.wav"), "at": 0.5, "kare": 12, "gain_db": -6, "norm_db": 10.5}]
    graf = kc.rough_cmd(Path("/x/o.mp4"), 24, (1920, 1080), [olay], sesler)
    graf = graf[graf.index("-filter_complex") + 1]
    assert "volume=-2dB,adelay=0|0,volume='1-0.5*clip(t,0,1)':eval=frame" in graf
    assert "volume=4.5dB,adelay=500|500" in graf


def test_surum_no_arsivdeki_surumleri_de_sayar(tmp_path):
    (tmp_path / "_arsiv").mkdir()
    (tmp_path / "_arsiv" / "f_rough_v1.mp4").write_bytes(b"")
    (tmp_path / "_arsiv" / "f_rough_v2.mp4").write_bytes(b"")
    (tmp_path / "f_rough_v3.mp4").write_bytes(b"")
    assert kc.surum_no(tmp_path, "f_rough", ".mp4").name == "f_rough_v4.mp4"
