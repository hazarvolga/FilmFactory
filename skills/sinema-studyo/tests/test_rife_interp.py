"""Kare akicilastirma (finish.py interp): RIFE ikilisi vendor altinda da bulunur, model yolu ve kare sayisi dogru verilir."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import finish  # noqa: E402


def _sahte_ikili(klasor, model="rife-v4.6"):
    klasor.mkdir(parents=True, exist_ok=True)
    ikili = klasor / "rife-ncnn-vulkan"
    ikili.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    ikili.chmod(0o755)
    (klasor / model).mkdir(exist_ok=True)
    return ikili


def test_rife_hedef_kare_fps_oraniyla_olceklenir():
    assert finish.rife_hedef_kare(48, 24.0, 48.0) == 96
    assert finish.rife_hedef_kare(48, 24.0, 60.0) == 120
    assert finish.rife_hedef_kare(33, 16.0, 24.0) == 50          # 16 fps AI klibi -> 24 fps (yuvarlanir)


def test_rife_hedef_kare_gecersiz_girdide_hata_verir():
    with pytest.raises(ValueError):
        finish.rife_hedef_kare(0, 24.0, 48.0)
    with pytest.raises(ValueError):
        finish.rife_hedef_kare(48, 0.0, 48.0)
    with pytest.raises(ValueError):
        finish.rife_hedef_kare(48, 24.0, 24.0)                   # ayni ya da dusuk fps ara kare uretmez


def test_rife_argv_model_yolunu_tam_verir():
    argv = finish.rife_argv("/x/rife/rife-ncnn-vulkan", "/x/rife/rife-v4.6", "/t/in", "/t/out", 96)
    assert argv == ["/x/rife/rife-ncnn-vulkan", "-i", "/t/in", "-o", "/t/out", "-n", "96", "-m", "/x/rife/rife-v4.6"]


def test_rife_bul_config_yolunu_ve_modelini_kullanir(tmp_path, monkeypatch):
    ikili = _sahte_ikili(tmp_path / "ozel")
    monkeypatch.setattr(finish._ortak, "ayarlar", lambda: {"rife": str(ikili)})
    monkeypatch.setattr(finish.shutil, "which", lambda ad: None)
    assert finish._rife_bul() == (str(ikili), str(tmp_path / "ozel" / "rife-v4.6"))


def test_rife_bul_vendor_altindaki_kurulumu_bulur(tmp_path, monkeypatch):
    ikili = _sahte_ikili(tmp_path / "vendor" / "videoturko" / "tools" / "rife")
    monkeypatch.setattr(finish._ortak, "ayarlar", lambda: {})
    monkeypatch.setattr(finish.shutil, "which", lambda ad: None)
    monkeypatch.setattr(finish, "_repo_kok", lambda: str(tmp_path))
    assert finish._rife_bul() == (str(ikili), str(ikili.parent / "rife-v4.6"))


def test_rife_bul_model_klasoru_yoksa_kurulu_saymaz(tmp_path, monkeypatch):
    # Yalniz ikili varsa (modelsiz) calismaz: sessizce RIFE secmek yerine ffmpeg'e dusulur.
    _sahte_ikili(tmp_path / "vendor" / "videoturko" / "tools" / "rife", model="baska-model")
    monkeypatch.setattr(finish._ortak, "ayarlar", lambda: {})
    monkeypatch.setattr(finish.shutil, "which", lambda ad: None)
    monkeypatch.setattr(finish, "_repo_kok", lambda: str(tmp_path))
    assert finish._rife_bul() == (None, None)


def test_realesrgan_bul_degismedi_vendor_upscaler_bulunur(tmp_path, monkeypatch):
    klasor = tmp_path / "vendor" / "videoturko" / "upscaler"
    klasor.mkdir(parents=True)
    ikili = klasor / "realesrgan-ncnn-vulkan"
    ikili.write_text("#!/bin/sh\n", encoding="utf-8")
    ikili.chmod(0o755)
    (klasor / "models").mkdir()
    monkeypatch.setattr(finish._ortak, "ayarlar", lambda: {})
    monkeypatch.setattr(finish.shutil, "which", lambda ad: None)
    monkeypatch.setattr(finish, "_repo_kok", lambda: str(tmp_path))
    assert finish._realesrgan_bul() == (str(ikili), str(klasor / "models"))


def test_doctor_araclari_gercek_yerinde_arar(monkeypatch):
    import doctor
    monkeypatch.setattr(doctor.finish, "_realesrgan_bul", lambda: ("/v/upscaler/realesrgan-ncnn-vulkan", "/v/upscaler/models"))
    monkeypatch.setattr(doctor.finish, "_rife_bul", lambda: (None, None))
    satirlar = {s["ad"]: s for s in doctor.yukseltme_araclari()}
    assert satirlar["Real-ESRGAN"]["ok"] is True and satirlar["Real-ESRGAN"]["detay"] == "/v/upscaler/realesrgan-ncnn-vulkan"
    assert satirlar["rife-ncnn-vulkan"]["ok"] is False and "minterpolate" in satirlar["rife-ncnn-vulkan"]["detay"]


def test_interp_rife_yokken_auto_ffmpege_duser(tmp_path, monkeypatch):
    monkeypatch.setattr(finish, "_rife_bul", lambda model=None: (None, None))
    calisan = []
    monkeypatch.setattr(finish, "ff", lambda argv: calisan.append(argv))
    monkeypatch.setattr(sys, "argv", ["finish.py", "interp", "in.mp4", "-o", str(tmp_path / "o.mp4"), "--fps", "48"])
    finish.main()
    assert len(calisan) == 1 and any("minterpolate=fps=48" in x for x in calisan[0])


def test_interp_rife_secilip_kurulu_degilse_anlasilir_hata(tmp_path, monkeypatch):
    monkeypatch.setattr(finish, "_rife_bul", lambda model=None: (None, None))
    monkeypatch.setattr(sys, "argv", ["finish.py", "interp", "in.mp4", "-o", str(tmp_path / "o.mp4"), "--fps", "48",
                                      "--engine", "rife"])
    with pytest.raises(SystemExit) as e:
        finish.main()
    assert "rife-ncnn-vulkan" in str(e.value)


@pytest.mark.skipif(finish._rife_bul()[0] is None, reason="rife-ncnn-vulkan kurulu degil")
def test_gercek_rife_24_fps_klibi_48_fpse_cikarir(tmp_path):
    kaynak = tmp_path / "k.mp4"
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=24:d=1",
                        "-pix_fmt", "yuv420p", str(kaynak)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    cikti = tmp_path / "o.mp4"
    r = subprocess.run([sys.executable, str(SCRIPTS_DIR / "finish.py"), "interp", str(kaynak), "-o", str(cikti),
                        "--fps", "48", "--engine", "rife", "--codec", "hevc10"], capture_output=True, text=True,
                       env={**os.environ, "PATH": "/opt/homebrew/bin:" + os.environ.get("PATH", "")})
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["engine"] == "rife"
    p = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                        "stream=nb_read_frames,r_frame_rate,pix_fmt,color_space,color_range,codec_tag_string", "-of", "json",
                        str(cikti)], capture_output=True, text=True)
    s = json.loads(p.stdout)["streams"][0]
    assert s["r_frame_rate"] == "48/1" and int(s["nb_read_frames"]) == 48
    # Master kodlamasi: 10-bit HEVC hvc1, Rec.709 sinirli aralik (LOOK=0 standardi).
    assert (s["pix_fmt"], s["codec_tag_string"], s["color_space"], s["color_range"]) == ("yuv420p10le", "hvc1", "bt709", "tv")
