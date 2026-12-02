"""Unit tests for `--katman-bindir` transparent overlay compositing in kurgu_cikar.py."""
import json
import subprocess
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import kurgu_cikar as kc  # noqa: E402


def test_overlay_bul_seq_000000_and_000001_and_frame04(tmp_path):
    ov_root = tmp_path / "03_previz" / "kod" / "overlays"
    # 000000.png sequence with full shot_id
    d1 = ov_root / "sc01_sh01"
    d1.mkdir(parents=True)
    (d1 / "000000.png").write_bytes(b"png")
    (d1 / "000001.png").write_bytes(b"png")

    res1 = kc.overlay_bul(tmp_path, "sc01_sh01")
    assert res1 is not None
    assert res1["tur"] == "sekans"
    assert res1["desen"] == "%06d.png"
    assert res1["baslangic"] == 0
    assert res1["kare_sayisi"] == 2

    # 000001.png sequence with short sh02 alias
    d2 = ov_root / "sh02"
    d2.mkdir(parents=True)
    (d2 / "000001.png").write_bytes(b"png")
    (d2 / "000002.png").write_bytes(b"png")

    res2 = kc.overlay_bul(tmp_path, "sc01_sh02")
    assert res2 is not None
    assert res2["tur"] == "sekans"
    assert res2["desen"] == "%06d.png"
    assert res2["baslangic"] == 1
    assert res2["yol"] == d2

    # frame_%04d.png sequence
    d3 = ov_root / "sc01_sh03"
    d3.mkdir(parents=True)
    (d3 / "frame_0001.png").write_bytes(b"png")
    res3 = kc.overlay_bul(tmp_path, "sc01_sh03")
    assert res3 is not None
    assert res3["desen"] == "frame_%04d.png"
    assert res3["baslangic"] == 1

    # Single static transparent PNG (short alias)
    (ov_root / "sh04.png").write_bytes(b"png")
    res4 = kc.overlay_bul(tmp_path, "sc02_sh04")
    assert res4 is not None
    assert res4["tur"] == "png"
    assert res4["yol"] == ov_root / "sh04.png"

    # Full shot_id takes precedence over short alias
    (ov_root / "sc02_sh04.png").write_bytes(b"png")
    res4_full = kc.overlay_bul(tmp_path, "sc02_sh04")
    assert res4_full["yol"] == ov_root / "sc02_sh04.png"

    # Missing returns None
    assert kc.overlay_bul(tmp_path, "sc99_sh99") is None


def test_rough_cmd_without_and_with_overlays(tmp_path):
    clip1 = tmp_path / "c1.mp4"
    clip2 = tmp_path / "c2.mp4"
    audio = tmp_path / "mx.wav"
    ov_dir = tmp_path / "ov_seq"
    ov_png = tmp_path / "ov_static.png"
    out = tmp_path / "out.mp4"

    base_olaylar = [
        {"yol": clip1, "giris": 0, "cikis": 24, "meta": {"w": 1920, "h": 1080, "kare": 24, "ses": True, "kanal": 2}, "overlay": None},
        {"yol": clip2, "giris": 0, "cikis": 24, "meta": {"w": 1920, "h": 1080, "kare": 24, "ses": False, "kanal": 0}, "overlay": None},
    ]
    sesler = [{"yol": audio, "at": 0.0, "kare": 48, "gain_db": -3}]

    # Without overlays: exact legacy behavior, audio stream index = 2
    cmd_plain = kc.rough_cmd(out, 24, (1920, 1080), base_olaylar, sesler)
    fc_plain = cmd_plain[cmd_plain.index("-filter_complex") + 1]
    assert "overlay=" not in fc_plain
    assert "[2:a]aresample=48000" in fc_plain

    # With overlays on both clips: input indices shift cleanly (0=c1, 1=ov1, 2=c2, 3=ov2, 4=mx.wav)
    ov_olaylar = [
        {**base_olaylar[0], "overlay": {"tur": "sekans", "yol": ov_dir, "desen": "%06d.png", "baslangic": 1, "kare_sayisi": 24}},
        {**base_olaylar[1], "overlay": {"tur": "png", "yol": ov_png, "desen": "ov_static.png", "baslangic": 0, "kare_sayisi": 1}},
    ]
    cmd_ov = kc.rough_cmd(out, 24, (1920, 1080), ov_olaylar, sesler)
    fc_ov = cmd_ov[cmd_ov.index("-filter_complex") + 1]
    assert "-start_number" in cmd_ov
    assert str(ov_dir / "%06d.png") in cmd_ov
    assert "-loop" in cmd_ov
    assert str(ov_png) in cmd_ov
    assert "[vb0][vo0]overlay=0:0:eof_action=pass:format=yuv420,format=yuv420p,setsar=1[v0]" in fc_ov
    assert "[vb1][vo1]overlay=0:0:eof_action=pass:format=yuv420,format=yuv420p,setsar=1[v1]" in fc_ov
    assert "shortest=1" not in fc_ov
    assert "[0:a]atrim=" in fc_ov
    assert "[4:a]aresample=48000" in fc_ov


def test_kurgu_cli_dry_run_flag_behavior(tmp_path):
    film = tmp_path / "test-ov"
    (film / "04_cekim" / "takes").mkdir(parents=True)
    (film / "05_kurgu").mkdir(parents=True)
    ov_dir = film / "03_previz" / "kod" / "overlays" / "sh01"
    ov_dir.mkdir(parents=True)

    # Create tiny 12-frame synthetic MP4 + transparent PNG overlay
    take_mp4 = film / "04_cekim" / "takes" / "sc01_sh01__taslak__s1.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x10141c:s=320x180:r=24:d=0.5",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", str(take_mp4)],
        check=True,
    )
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x38bdf8@0.5:s=320x180:r=24:d=0.1",
         "-frames:v", "1", "-pix_fmt", "rgba", str(ov_dir / "000001.png")],
        check=True,
    )
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({"film": "test-ov", "fps": 24, "shots": [{"id": "sc01_sh01", "duration_s": 0.5}]}),
        encoding="utf-8",
    )
    (film / "05_kurgu" / "edit.json").write_text(
        json.dumps({"fps": 24, "baslik": "Test", "cozunurluk": [320, 180],
                    "klipler": [{"shot": "sc01_sh01", "take": "04_cekim/takes/sc01_sh01__taslak__s1.mp4"}]}),
        encoding="utf-8",
    )

    sinema_py = SCRIPTS_DIR / "sinema.py"
    # Without --katman-bindir: no overlay mentioned
    r_off = subprocess.run([sys.executable, str(sinema_py), "kurgu", str(film), "--dry-run"], capture_output=True, text=True)
    assert r_off.returncode == 0, r_off.stderr
    assert "+ katman:" not in r_off.stdout

    # With --katman-bindir: overlay detected and real render succeeds WITHOUT truncating the 12-frame base video
    r_on = subprocess.run([sys.executable, str(sinema_py), "kurgu", str(film), "--katman-bindir"], capture_output=True, text=True)
    assert r_on.returncode == 0, r_on.stderr
    assert "+ katman: 03_previz/kod/overlays/sh01" in r_on.stdout
    out_mp4 = film / "05_kurgu" / "rough" / "test-ov_rough_v1.mp4"
    assert out_mp4.exists()
    out_meta = kc.probe(out_mp4)
    assert out_meta["kare"] == 12
