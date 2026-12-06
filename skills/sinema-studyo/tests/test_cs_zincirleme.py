"""CS-1c ve DZ-16 TDD testleri: uzun plan parcalama, i2v zincirleme, ffmpeg birlestirme ve parca bazli sure tahmini."""
from __future__ import annotations

import csv
import json
import shutil
import stat
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import _kapi  # noqa: E402
import cekim_kuyrugu as ck  # noqa: E402


def test_parca_plani_tavan_alti_tek_parca():
    kt = {"w": 960, "h": 544, "budget": "0.5", "t2v": 56, "i2v": 56, "kanit": "olculmedi"}
    p = ck.parca_plani({"id": "sc01_sh01", "duration_s": 2.0}, kt, init=False, katman="orta")
    assert p["parca_sayisi"] == 1
    assert p["parca_kareleri"] == [56]
    assert p["parcalandi"] is False
    assert p["kirpildi"] is False
    assert p["tavan_kare"] == 56
    assert p["gercek_kare"] == 56
    assert p["kanit"] == "olculmedi"


def test_parca_plani_4sn_orta_katmanda_2_parca_x_2_3_sn():
    kt = {"w": 960, "h": 544, "budget": "0.5", "t2v": 56, "i2v": 56, "kanit": "olculmedi"}
    p = ck.parca_plani({"id": "sc01_sh01", "duration_s": 4.0}, kt, init=False, katman="orta")
    assert p["parca_sayisi"] == 2
    assert p["parca_kareleri"] == [56, 56]
    assert all(ck.kare_izgarasi(k) for k in p["parca_kareleri"])
    assert p["parcalandi"] is True
    assert p["kirpildi"] is False
    assert p["tavan_kare"] == 56
    assert p["gercek_kare"] == 96
    assert p["gercek_sure_sn"] == pytest.approx(4.0, abs=0.05)
    assert p["parca_sure_sn"] == pytest.approx(2.33, abs=0.02)
    assert p["parca_notu"] == "2 parça x 2,3 sn"


def test_parca_plani_6sn_orta_katmanda_3_parca_17k_arti_5():
    kt = {"w": 960, "h": 544, "budget": "0.5", "t2v": 56, "i2v": 56, "kanit": "olculmedi"}
    p = ck.parca_plani({"id": "sc01_sh02", "duration_s": 6.0}, kt, init=True, katman="orta")
    assert p["parca_sayisi"] == 3
    assert p["parca_kareleri"] == [56, 56, 39]
    assert all(ck.kare_izgarasi(k) for k in p["parca_kareleri"])
    assert p["gercek_kare"] == 144
    assert p["gercek_sure_sn"] == pytest.approx(6.0, abs=0.05)
    assert p["parcalandi"] is True and p["kirpildi"] is False


def test_parca_sure_tahmini_ve_red_araligi():
    tek = ck.parca_sure_tahmini("orta", [56], ilk_init=False)
    cift = ck.parca_sure_tahmini("orta", [56, 56], ilk_init=False)
    # 2. parca i2v (1.5x carpan) oldugu icin cift parca tek parcanin 2.5 katidir
    assert cift > tek * 2.0
    min_dk, max_dk = ck.sure_araligi_dk(cift)
    assert min_dk > 0 and max_dk > min_dk


def _zincir_film(tmp_path: Path, duration_s: float = 4.0) -> Path:
    film = tmp_path / "zincir-film"
    (film / "03_previz").mkdir(parents=True)
    (film / "00_brief").mkdir(parents=True)
    (film / "00_brief" / "brief.md").write_text(
        "Amac: test\nSure: 10 sn\nPlatform: YouTube\nGosterim bolgesi: TR\nGPU butcesi: 30 dk\n",
        encoding="utf-8",
    )
    (film / "continuity.json").write_text(
        json.dumps({"characters": {}, "locations": {"liman": "Harbor pier"}, "time_of_day": {"gece": "Night"}}),
        encoding="utf-8",
    )
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({
            "aspect": "16:9",
            "territory": ["TR"],
            "h3_lisans_kabul": True,
            "shots": [
                {
                    "id": "sc01_sh01",
                    "engine": "h3",
                    "duration_s": duration_s,
                    "location": "liman",
                    "time": "gece",
                    "action": "Camera tracks slowly along the stone pier",
                }
            ],
        }),
        encoding="utf-8",
    )
    return film


def _sahte_ffmpeg_sd_cli(tmp_path: Path, kayit_json: Path, *, sesli: bool = True) -> Path:
    """Sahte sd-cli: cagrilari kaydeder ve gercek ffmpeg ile istenen kare sayisinda ufak AVI uretir."""
    betik = tmp_path / "sahte_sd_cli_video.py"
    betik.write_text(
        f"""#!/usr/bin/env python3
import json, os, subprocess, sys
from pathlib import Path

args = sys.argv[1:]
frames = int(args[args.index("--video-frames") + 1])
out_path = Path(args[args.index("-o") + 1])
prompt_path = Path(args[args.index("--prompt-file") + 1])
init_img = args[args.index("--init-img") + 1] if "--init-img" in args else None
kayit_path = Path({str(kayit_json)!r})
mevcut = json.loads(kayit_path.read_text(encoding="utf-8")) if kayit_path.exists() else []
renk = "blue" if len(mevcut) == 0 else "red"
mevcut.append({{
    "frames": frames,
    "init_img": init_img,
    "init_exists": bool(init_img and Path(init_img).is_file()),
    "prompt": prompt_path.read_text(encoding="utf-8"),
    "out": str(out_path),
}})
kayit_path.write_text(json.dumps(mevcut, ensure_ascii=False, indent=2), encoding="utf-8")

env = os.environ.copy()
env["PATH"] = "/opt/homebrew/bin:" + env.get("PATH", "")
cmd = [
    "ffmpeg", "-v", "error", "-y",
    "-f", "lavfi", "-i", f"color=c={{renk}}:s=64x36:r=24",
]
if {sesli!r}:
    cmd += ["-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000"]
cmd += ["-frames:v", str(frames), "-fps_mode", "passthrough", "-c:v", "mjpeg", "-q:v", "3"]
if {sesli!r}:
    cmd += ["-c:a", "pcm_s16le", "-shortest"]
cmd.append(str(out_path))
subprocess.run(cmd, env=env, check=True)
print(f"[I] generate_video 64x36x{{frames}} completed", flush=True)
""",
        encoding="utf-8",
    )
    betik.chmod(betik.stat().st_mode | stat.S_IXUSR)
    return betik


@pytest.mark.ffmpeg_gerekli
@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg yok")
@pytest.mark.parametrize("sesli", [True, False])
def test_uzun_plan_zincirlenir_birlestirilir_ve_take_loga_parca_yazilir(tmp_path, monkeypatch, sesli):
    film = _zincir_film(tmp_path, duration_s=4.0)
    kayit_json = tmp_path / "cagrilar.json"
    sd_cli = _sahte_ffmpeg_sd_cli(tmp_path, kayit_json, sesli=sesli)
    model_dir = tmp_path / "model"
    model_dir.mkdir()

    monkeypatch.setenv("SINEMA_H3_OLCUM", str(tmp_path / "yok.json"))
    monkeypatch.setattr(ck, "SD_CLI", sd_cli)
    monkeypatch.setattr(ck, "MODEL", model_dir)
    monkeypatch.setattr(ck, "gpu_mesgul", lambda: False)
    monkeypatch.setattr(ck, "kapi_olc", lambda video, kare: ("GECTI", "0.80", "0.40", ""))
    monkeypatch.setattr(_kapi, "mlx_rss_gb", lambda: 0.0)
    monkeypatch.setattr(_kapi, "zorunlu_mu", lambda *a, **k: False)
    monkeypatch.setattr(
        ck,
        "sistem_bellek_durumu",
        lambda: {
            "available_gb": 36.0,
            "wired_gb": 10.0,
            "compressed_gb": 0.5,
            "swap_used_gb": 0.0,
            "swap_total_gb": 2.0,
            "measured": True,
        },
    )

    monkeypatch.setattr(sys, "argv", ["cekim_kuyrugu.py", str(film), "--katman", "orta", "--yeniden-dene", "0"])
    ck.main()

    cagrilar = json.loads(kayit_json.read_text(encoding="utf-8"))
    assert len(cagrilar) == 2
    assert cagrilar[0]["frames"] == 56
    assert cagrilar[0]["init_img"] is None
    assert cagrilar[1]["frames"] == 56
    assert cagrilar[1]["init_exists"] is True
    assert "motion_continuity:" in cagrilar[1]["prompt"]

    takes = list((film / "04_cekim" / "takes").glob("sc01_sh01__orta__*.mp4"))
    assert len(takes) == 1
    mp4 = takes[0]
    kare_mp4 = ck.kare_say(mp4)
    assert kare_mp4 is not None and abs(kare_mp4 - 96) <= 1

    raw = film / "04_cekim" / "raw" / f"{mp4.stem}.avi"
    assert raw.exists()
    kare_raw = ck.kare_say(raw)
    assert kare_raw is not None and abs(kare_raw - 96) <= 1

    with (film / "04_cekim" / "take-log.csv").open(encoding="utf-8", newline="") as f:
        satirlar = list(csv.DictReader(f))
    assert len(satirlar) == 1
    assert satirlar[0]["kare"] == "96"
    assert "2 parça x 2,3 sn" in satirlar[0]["not"]
