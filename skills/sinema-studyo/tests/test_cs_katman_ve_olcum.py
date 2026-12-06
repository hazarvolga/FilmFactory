"""CS-1b ve CS-1d TDD testleri: tek kaynak katman tavanlari, olcum dosyasi okuma ve --olcum araci (sahte sd-cli)."""
from __future__ import annotations

import json
import os
import stat
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import _kapi  # noqa: E402
import cekim_kuyrugu as ck  # noqa: E402


def _mini_film(tmp_path: Path) -> Path:
    film = tmp_path / "olcum-film"
    (film / "03_previz").mkdir(parents=True)
    (film / "00_brief").mkdir(parents=True)
    (film / "00_brief" / "brief.md").write_text(
        "Amac: test\nSure: 10 sn\nPlatform: YouTube\nGosterim bolgesi: TR\nGPU butcesi: 30 dk\n",
        encoding="utf-8",
    )
    (film / "continuity.json").write_text(
        json.dumps({"characters": {}, "locations": {"liman": "Harbor pier at night"}, "time_of_day": {"gece": "Night"}}),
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
                    "duration_s": 4.0,
                    "location": "liman",
                    "time": "gece",
                    "action": "Fog drifts slowly across the quiet pier",
                },
                {
                    "id": "sc01_sh02",
                    "engine": "h3",
                    "duration_s": 6.0,
                    "location": "liman",
                    "time": "gece",
                    "action": "Lantern sways in the sea breeze",
                },
            ],
        }),
        encoding="utf-8",
    )
    return film


def _sahte_sd_cli(tmp_path: Path, basarili_ust_sinir: int = 124) -> Path:
    """Sahte sd-cli: kare <= basarili_ust_sinir ise cikti dosyasi yazar; ustunde OOM ile 1 doner."""
    betik = tmp_path / "sahte_sd_cli.py"
    betik.write_text(
        f"""#!/usr/bin/env python3
import sys
from pathlib import Path

args = sys.argv[1:]
frames = int(args[args.index("--video-frames") + 1])
out_path = Path(args[args.index("-o") + 1])
print(f"[I] generate_video frames={{frames}}", flush=True)
print("  |==================================================| 6/6 - 1.00s/it", flush=True)
if frames <= {basarili_ust_sinir}:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(b"RIFF" + b"0" * 128)
    print("[I] generate_video completed in 1.20s", flush=True)
    print("          2147483648  maximum resident set size", flush=True)
    sys.exit(0)
print("[E] ggml: error: Insufficient Memory (kIOGPUCommandBufferCallbackErrorOutOfMemory)", flush=True)
sys.exit(1)
""",
        encoding="utf-8",
    )
    betik.chmod(betik.stat().st_mode | stat.S_IXUSR)
    return betik


def test_katman_tablosu_varsayilan_kanit_normallesir(tmp_path, monkeypatch):
    monkeypatch.setenv("SINEMA_H3_OLCUM", str(tmp_path / "yok.json"))
    tablo = ck.katman_tablosu(api_bicimi=True)
    assert tablo == {
        "taslak": {"w": 640, "h": 384, "t2v": 209, "i2v": 192, "kanit": "olculdu", "olcum_modu": "standart"},
        "orta": {"w": 960, "h": 544, "t2v": 56, "i2v": 56, "kanit": "olculmedi", "olcum_modu": "standart"},
        "kilit": {"w": 1344, "h": 768, "t2v": 56, "i2v": 56, "kanit": "olculdu", "olcum_modu": "standart"},
    }


def test_katman_tablosu_olcum_dosyasindan_tavan_ve_kanit_okur(tmp_path):
    olcum = tmp_path / "h3-katman-olcum.json"
    olcum.write_text(
        json.dumps({
            "surum": 1,
            "katmanlar": {
                "orta": {"w": 960, "h": 544, "t2v": 124, "i2v": 107, "kanit": "olculdu"},
                "kilit": {"w": 1344, "h": 768, "t2v": 56, "i2v": 56, "kanit": "denenmedi"},
            },
        }),
        encoding="utf-8",
    )
    tablo = ck.katman_tablosu(olcum_yolu=olcum, api_bicimi=True)
    assert tablo["orta"] == {"w": 960, "h": 544, "t2v": 124, "i2v": 107, "kanit": "olculdu", "olcum_modu": "standart"}
    assert tablo["kilit"]["kanit"] == "olculmedi"
    assert tablo["taslak"] == {"w": 640, "h": 384, "t2v": 209, "i2v": 192, "kanit": "olculdu", "olcum_modu": "standart"}


def test_olcum_kareleri_17k_arti_5_izgarasina_oturtulur():
    sonuc = ck.olcum_karelerini_coz("97,121,145")
    assert [x["kare"] for x in sonuc] == [90, 124, 141]
    assert [x["istenen_kare"] for x in sonuc] == [97, 121, 145]
    assert all(ck.kare_izgarasi(x["kare"]) for x in sonuc)


def test_olcum_araci_sahte_sd_cli_ile_json_yazar_ve_tavan_gunceller(tmp_path, monkeypatch):
    film = _mini_film(tmp_path)
    sd_cli = _sahte_sd_cli(tmp_path, basarili_ust_sinir=124)
    model_dir = tmp_path / "model"
    model_dir.mkdir()
    cikti = tmp_path / "h3-katman-olcum.json"

    monkeypatch.setattr(ck, "SD_CLI", sd_cli)
    monkeypatch.setattr(ck, "MODEL", model_dir)
    monkeypatch.setattr(ck, "gpu_mesgul", lambda: False)
    monkeypatch.setattr(
        ck,
        "kare_say",
        lambda video, **kw: (
            int(Path(video).stem.rsplit("__", 1)[-1].rstrip("k"))
            if Path(video).is_file() and Path(video).stat().st_size > 0 and Path(video).stem.endswith("k")
            else None
        ),
    )
    monkeypatch.setattr(_kapi, "mlx_rss_gb", lambda: 0.0)
    monkeypatch.setattr(
        ck,
        "sistem_bellek_durumu",
        lambda: {
            "available_gb": 34.0,
            "wired_gb": 11.2,
            "compressed_gb": 0.8,
            "swap_used_gb": 0.5,
            "swap_total_gb": 4.0,
            "measured": True,
        },
    )

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "cekim_kuyrugu.py",
            str(film),
            "--olcum",
            "--katman",
            "orta",
            "--kare",
            "97,121,145",
            "--sadece",
            "sc01_sh01",
            "--cikti",
            str(cikti),
        ],
    )
    ck.main()

    assert cikti.exists()
    veri = json.loads(cikti.read_text(encoding="utf-8"))
    assert len(veri["olcumler"]) == 3
    by_kare = {o["kare"]: o for o in veri["olcumler"]}
    assert by_kare[90]["basarili"] is True
    assert by_kare[124]["basarili"] is True
    assert by_kare[141]["basarili"] is False
    assert "Insufficient Memory" in by_kare[141]["hata"] or "OOM" in by_kare[141]["hata"]
    assert by_kare[90]["tepe_wired_gb"] == pytest.approx(11.2)
    assert by_kare[90]["tepe_swap_gb"] == pytest.approx(0.5)
    assert by_kare[90]["tepe_rss_gb"] == pytest.approx(2.0, abs=0.1)
    assert by_kare[90]["sure_sn"] >= 0.0

    # Katman kaniti en yuksek basarili kareye (124) guncellenmis olmali
    assert veri["katmanlar"]["orta"]["t2v"] == 124
    assert veri["katmanlar"]["orta"]["kanit"] == "olculdu"
    # Ayni dosyayi okuyan katman_tablosu artik orta=124 olculdu doner
    okunan = ck.katman_tablosu(olcum_yolu=cikti, api_bicimi=True)
    assert okunan["orta"]["t2v"] == 124
    assert okunan["orta"]["kanit"] == "olculdu"
    # Olcum take-log.csv'yi kirletmez
    assert not (film / "04_cekim" / "take-log.csv").exists()


def test_olcum_dry_run_sd_cli_calistirmaz(tmp_path, monkeypatch, capsys):
    film = _mini_film(tmp_path)
    cikti = tmp_path / "olcum.json"
    monkeypatch.setattr(ck, "sd_cli_calistir", lambda *a, **k: (_ for _ in ()).throw(AssertionError("sd-cli calismamali")))
    monkeypatch.setattr(
        sys,
        "argv",
        ["cekim_kuyrugu.py", str(film), "--olcum", "--katman", "orta", "--kare", "97,121", "--cikti", str(cikti), "--dry-run"],
    )
    ck.main()
    out = capsys.readouterr().out
    assert "90" in out and "124" in out
    assert not cikti.exists()


def test_sinema_py_cekim_olcum_dry_run_tek_komut(tmp_path):
    import subprocess
    film = _mini_film(tmp_path)
    cikti = tmp_path / "olcum_cli.json"
    sinema_py = SCRIPTS / "sinema.py"
    r = subprocess.run(
        [
            sys.executable, str(sinema_py), "cekim", str(film),
            "--olcum", "--katman", "orta", "--kare", "97,121,145",
            "--cikti", str(cikti), "--dry-run",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r.returncode == 0, r.stderr
    assert "90, 124, 141" in r.stdout
    assert not cikti.exists()
