"""9:16 master preset: youtube_4k_9x16 finish.py PRESETS icinde olmali ve dikey olcek/kirpma uretmeli."""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import finish  # noqa: E402

def test_youtube_4k_9x16_preset_dikey_ve_youtube_4k_kodlamasiyla_ayni():
    p = finish.PRESETS["youtube_4k_9x16"]
    assert p["size"] == "2160x3840"
    assert p["v"] == finish.PRESETS["youtube_4k"]["v"]
    assert p["a"] == ["-c:a", "aac", "-b:a", "384k", "-ar", "48000"]
    assert p["ext"] == ".mp4"


def test_export_9x16_argv_dikey_olcek_ve_kirpma_uretir(tmp_path, monkeypatch):
    yakala = []
    monkeypatch.setattr(finish, "ff", lambda cmd: yakala.append(cmd))
    monkeypatch.setattr(finish, "probe", lambda p: {"streams": [{"codec_type": "video"}], "format": {"duration": "8.0"}})
    a = argparse.Namespace(input="in.mp4", o=str(tmp_path / "dikey"), preset="youtube_4k_9x16",
                           loudnorm=False, target_lufs=-14.0)
    finish.cmd_export(a)
    cmd = yakala[0]
    vf = cmd[cmd.index("-vf") + 1]
    assert vf.startswith("scale=2160:3840:force_original_aspect_ratio=increase")
    assert "crop=2160:3840" in vf
    assert cmd[-1].endswith("dikey.mp4")


def test_export_parser_9x16_presetini_kabul_eder(monkeypatch):
    cagri = []
    monkeypatch.setattr(finish, "cmd_export", lambda a: cagri.append(a.preset))
    monkeypatch.setattr(sys, "argv", ["finish.py", "export", "in.mp4", "-o", "out", "--preset", "youtube_4k_9x16"])
    finish.main()
    assert cagri == ["youtube_4k_9x16"]

