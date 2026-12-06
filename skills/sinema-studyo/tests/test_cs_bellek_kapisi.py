"""CS-2c skill TDD testleri: cekim oncesi ve plan arasi wired+sikistirici+takas bellek kapisi."""
from __future__ import annotations

import json
import stat
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import _kapi  # noqa: E402
import cekim_kuyrugu as ck  # noqa: E402

VM_STAT_YUKSEK = """Mach Virtual Memory Statistics: (page size of 16384 bytes)
Pages free:                              1200000.
Pages inactive:                           700000.
Pages speculative:                        100000.
Pages wired down:                        1250000.
Pages occupied by compressor:             350000.
"""


@pytest.mark.bos_ram_gercek
def test_sistem_bellek_durumu_vm_stat_ve_swap_okur(monkeypatch):
    def _run(argv, **_k):
        if argv[0] == "vm_stat":
            return subprocess.CompletedProcess(argv, 0, stdout=VM_STAT_YUKSEK, stderr="")
        if argv[0] == "sysctl":
            return subprocess.CompletedProcess(
                argv, 0, stdout="vm.swapusage: total = 10240.00M  used = 9216.00M  free = 1024.00M\n", stderr=""
            )
        raise AssertionError(argv)

    monkeypatch.setattr(ck.subprocess, "run", _run)
    d = ck.sistem_bellek_durumu()
    assert d["measured"] is True
    assert d["wired_gb"] > 18.0
    assert d["compressed_gb"] > 5.0
    assert d["swap_used_gb"] == pytest.approx(9.0, abs=0.1)
    assert d["swap_total_gb"] == pytest.approx(10.0, abs=0.1)


def test_bellek_baskisi_sorunu_wired_sikistirici_ve_takas_degerlerini_yazar():
    temiz = {"wired_gb": 10.0, "compressed_gb": 1.0, "swap_used_gb": 1.5, "swap_total_gb": 4.0, "measured": True}
    assert ck.bellek_baskisi_sorunu(temiz) == ""

    baskili = {"wired_gb": 18.5, "compressed_gb": 5.2, "swap_used_gb": 9.4, "swap_total_gb": 12.0, "measured": True}
    neden = ck.bellek_baskisi_sorunu(baskili)
    assert neden
    assert "18.5" in neden and "5.2" in neden and "9.4" in neden
    assert "wired" in neden.lower() and "sıkıştırıcı" in neden.lower() and "takas" in neden.lower()
    assert "—" not in neden


def _iki_planli_film_24(tmp_path: Path) -> Path:
    film = tmp_path / "bellek-ara-film"
    (film / "03_previz").mkdir(parents=True)
    (film / "00_brief").mkdir(parents=True)
    (film / "00_brief" / "brief.md").write_text(
        "Amac: test\nSure: 5 sn\nPlatform: YouTube\nGosterim bolgesi: TR\nGPU butcesi: 10 dk\n",
        encoding="utf-8",
    )
    (film / "onaylar.json").write_text(json.dumps({"hat_surumu": "2.6", "onaylar": {}, "atlamalar": []}), encoding="utf-8")
    (film / "continuity.json").write_text(
        json.dumps({"characters": {}, "locations": {"liman": "Harbor"}, "time_of_day": {"gece": "Night"}}),
        encoding="utf-8",
    )
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({
            "aspect": "16:9",
            "territory": ["TR"],
            "h3_lisans_kabul": True,
            "shots": [
                {"id": "sc01_sh01", "engine": "h3", "duration_s": 2.0, "location": "liman", "time": "gece", "action": "First"},
                {"id": "sc01_sh02", "engine": "h3", "duration_s": 2.0, "location": "liman", "time": "gece", "action": "Second"},
            ],
        }),
        encoding="utf-8",
    )
    return film


def test_plan_arasi_bellek_baskisi_ikinci_plani_baslatmaz(tmp_path, monkeypatch, capsys):
    film = _iki_planli_film_24(tmp_path)
    kayit = tmp_path / "cagrilar.json"
    sd_cli = tmp_path / "sahte_sd.py"
    sd_cli.write_text(
        f"""#!/usr/bin/env python3
import json, sys
from pathlib import Path
args = sys.argv[1:]
out = Path(args[args.index("-o") + 1])
out.parent.mkdir(parents=True, exist_ok=True)
out.write_bytes(b"RIFF" + b"0" * 64)
k = Path({str(kayit)!r})
m = json.loads(k.read_text()) if k.exists() else []
m.append(out.name)
k.write_text(json.dumps(m))
""",
        encoding="utf-8",
    )
    sd_cli.chmod(sd_cli.stat().st_mode | stat.S_IXUSR)
    model_dir = tmp_path / "model"
    model_dir.mkdir()

    monkeypatch.setattr(ck, "SD_CLI", sd_cli)
    monkeypatch.setattr(ck, "MODEL", model_dir)
    monkeypatch.setattr(ck, "gpu_mesgul", lambda: False)
    monkeypatch.setattr(ck, "kapi_olc", lambda video, kare: ("GECTI", "0.80", "0.40", ""))
    monkeypatch.setattr(_kapi, "mlx_rss_gb", lambda: 0.0)
    monkeypatch.setattr(_kapi, "bos_ram_gb", lambda: 36.0)
    for ad in ("brief_sorunu", "storyboard_sorunu", "niyet_sorunu", "bitis_karesi_sorunu"):
        monkeypatch.setattr(_kapi, ad, lambda *a, **k: "")
    monkeypatch.setattr(_kapi, "storyboard_sorunu_kipe_gore", lambda f: ("", ""))
    monkeypatch.setattr(_kapi, "keyframe_sorunu_kademeli", lambda f, s: ("", ""))
    monkeypatch.setattr(ck, "diyalog_kapisi", lambda *a, **k: None)

    orig_run = ck.subprocess.run

    def _mock_ff(cmd, *a, **k):
        if isinstance(cmd, (list, tuple)) and cmd and cmd[0] == "ffmpeg":
            p = Path(cmd[-1])
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"mp4")
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
        return orig_run(cmd, *a, **k)

    monkeypatch.setattr(ck.subprocess, "run", _mock_ff)

    # 1. kontrol (cekim oncesi) ve 2. kontrol (plan 1 oncesi) saglikli; 3. kontrol (plan 2 oncesi) yuksek baski!
    durumlar = iter([
        {"available_gb": 36.0, "wired_gb": 10.0, "compressed_gb": 0.5, "swap_used_gb": 0.5, "swap_total_gb": 4.0, "measured": True},
        {"available_gb": 35.0, "wired_gb": 11.0, "compressed_gb": 0.5, "swap_used_gb": 0.5, "swap_total_gb": 4.0, "measured": True},
        {"available_gb": 25.0, "wired_gb": 19.2, "compressed_gb": 5.4, "swap_used_gb": 9.8, "swap_total_gb": 12.0, "measured": True},
    ])
    son_durum = {"available_gb": 25.0, "wired_gb": 19.2, "compressed_gb": 5.4, "swap_used_gb": 9.8, "swap_total_gb": 12.0, "measured": True}
    monkeypatch.setattr(ck, "sistem_bellek_durumu", lambda: next(durumlar, son_durum))

    monkeypatch.setattr(sys, "argv", ["cekim_kuyrugu.py", str(film), "--yeniden-dene", "0"])
    with pytest.raises(SystemExit) as e:
        ck.main()
    assert e.value.code == 3
    err = capsys.readouterr().err
    assert "BELLEK KAPISI" in err
    assert "19.2" in err and "9.8" in err
    # Yalniz ilk plan cekildi, ikinci plan baslatilmadi!
    cagrilar = json.loads(kayit.read_text(encoding="utf-8"))
    assert len(cagrilar) == 1
    assert cagrilar[0].startswith("sc01_sh01__")
