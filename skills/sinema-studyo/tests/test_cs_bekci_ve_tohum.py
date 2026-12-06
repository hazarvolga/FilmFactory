"""CS-2a (ilerleme bekcisi) ve CS-2d (RED/takilma sonrasi ayni tohumu tekrar etmeme) TDD testleri."""
from __future__ import annotations

import csv
import json
import stat
import subprocess
import sys
import time
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import _kapi  # noqa: E402
import _ortak  # noqa: E402
import _surec_agaci  # noqa: E402
import cekim_kuyrugu as ck  # noqa: E402


def test_sd_cli_calistir_takilan_surec_grubunu_oldurur_ve_takildi_firlatir(tmp_path):
    """sd-cli ve alt sureci ilerleme uretmeden beklerse tum surec grubu oldurulur."""
    pid_dosya = tmp_path / "pids.txt"
    betik = tmp_path / "takilan_sd.py"
    betik.write_text(
        f"""import os, subprocess, sys, time
p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
with open({str(pid_dosya)!r}, "w") as f:
    f.write(f"{{os.getpid()}} {{p.pid}}\\n")
print("[I] loading tensors...", flush=True)
time.sleep(60)
""",
        encoding="utf-8",
    )
    logf = tmp_path / "sd.log"
    with pytest.raises(ck.Takildi) as exc:
        ck.sd_cli_calistir(
            [sys.executable, str(betik)],
            logf,
            heartbeat_s=0.1,
            stall_timeout_s=0.45,
        )
    assert "takildi (ilerleme yok" in exc.value.not_metni
    assert "dk)" in exc.value.not_metni

    # Hem ana surec hem alt surec kapanmis olmali
    assert pid_dosya.exists()
    pidler = [int(x) for x in pid_dosya.read_text(encoding="utf-8").split()]
    assert len(pidler) == 2
    deadline = time.time() + 5.0
    while time.time() < deadline and any(_surec_agaci.yasiyor_mu(p) for p in pidler):
        time.sleep(0.05)
    assert not any(_surec_agaci.yasiyor_mu(p) for p in pidler)


def test_sd_cli_calistir_ilerleme_akiyorsa_oldurmez(tmp_path):
    betik = tmp_path / "akan_sd.py"
    betik.write_text(
        """import time
for i in range(1, 5):
    print(f"step {i}/4 25%", flush=True)
    time.sleep(0.12)
""",
        encoding="utf-8",
    )
    rc = ck.sd_cli_calistir(
        [sys.executable, str(betik)],
        tmp_path / "ok.log",
        heartbeat_s=0.1,
        stall_timeout_s=0.45,
    )
    assert rc == 0


def test_ilerleme_zaman_asimi_varsayilan_10_dk_ve_ayarlanabilir(monkeypatch):
    monkeypatch.delenv("SINEMA_H3_TAKILMA_SN", raising=False)
    monkeypatch.delenv("SINEMA_H3_TAKILMA_DK", raising=False)
    monkeypatch.setattr(_ortak, "ayarlar", lambda: {})
    assert ck.ilerleme_zaman_asimi_sn() == pytest.approx(600.0)
    assert ck.ilerleme_zaman_asimi_sn(cli_dk=5) == pytest.approx(300.0)
    monkeypatch.setenv("SINEMA_H3_TAKILMA_SN", "12.5")
    assert ck.ilerleme_zaman_asimi_sn() == pytest.approx(12.5)


def test_takildi_notu_10_dk_bicimi():
    exc = ck.Takildi(600.0)
    assert exc.not_metni == "takildi (ilerleme yok 10 dk)"


# --- CS-2d: RED / takilma sonrasi ayni tohumu tekrar etme ------------------------------------------------

def test_yasakli_tohumlar_red_ve_takilma_kayitlarini_toplar():
    log = [
        {"shot": "sc02_sh02", "seed": "433297", "kapi": "RED", "karar": "", "hata_sinifi": "donuk", "not": ""},
        {"shot": "sc02_sh02", "seed": "100", "kapi": "GECTI", "karar": "RED", "hata_sinifi": "", "not": "el bozuk"},
        {"shot": "sc02_sh02", "seed": "200", "kapi": "HATA", "karar": "", "hata_sinifi": "takildi", "not": "takildi (ilerleme yok 10 dk)"},
        {"shot": "sc02_sh02", "seed": "300", "kapi": "GECTI", "karar": "SECILDI", "hata_sinifi": "", "not": ""},
        {"shot": "sc01_sh01", "seed": "433297", "kapi": "RED", "karar": "", "hata_sinifi": "donuk", "not": ""},
    ]
    assert ck.yasakli_tohumlar(log, "sc02_sh02") == {433297, 100, 200}
    assert ck.yasakli_tohumlar(log, "sc01_sh01") == {433297}


def test_otomatik_tohum_secimi_red_ve_takilmis_tohumu_tekrar_etmez():
    log = [
        {"shot": "sc02_sh02", "seed": "433297", "kapi": "RED", "karar": "RED", "hata_sinifi": "donuk", "not": ""},
    ]
    shot = {"id": "sc02_sh02", "seeds": [433297]}
    yeni = ck.otomatik_tohumlar_sec(shot, log)
    assert len(yeni) == 1
    assert yeni[0] != 433297
    # Ikinci kez o yeni tohum da takilsa bir sonrakine gecer
    log.append({"shot": "sc02_sh02", "seed": str(yeni[0]), "kapi": "HATA", "karar": "", "hata_sinifi": "takildi", "not": "takildi (ilerleme yok 10 dk)"})
    yeni2 = ck.otomatik_tohumlar_sec(shot, log)
    assert yeni2[0] not in {433297, yeni[0]}


def test_plan_yeniden_kur_red_ve_takilmis_tohumu_atlar(tmp_path):
    film = tmp_path / "f"
    (film / "04_cekim").mkdir(parents=True)
    # 433297 ve _kurtarma'nin varsayilan urettigi tohumu logda RED/takildi isaretle
    import _kurtarma
    shot = {"id": "sc02_sh02", "action": "Walk across deck"}
    diff1 = _kurtarma.minimal_diff_plan(shot, "genel", 1)
    kurtarma_seed = diff1["guncel_shot"]["seed"]
    ck.take_log_yaz(film, {"shot": "sc02_sh02", "seed": str(kurtarma_seed), "kapi": "HATA", "hata_sinifi": "takildi",
                           "take": "t0", "not": "takildi (ilerleme yok 10 dk)"})
    p = {"shot": shot, "seed": 433297, "take": "sc02_sh02__taslak__s433297__p1234567", "end": None, "ref": None}
    yp = ck.plan_yeniden_kur(p, diff1["guncel_shot"], {}, film=film)
    assert yp["seed"] not in {433297, kurtarma_seed}


# --- Entegrasyon: takilma + --hata-durdur + yeniden denemede yeni tohum ---------------------------------

def _iki_planli_film(tmp_path: Path) -> Path:
    film = tmp_path / "bekci-film"
    (film / "03_previz").mkdir(parents=True)
    (film / "00_brief").mkdir(parents=True)
    (film / "00_brief" / "brief.md").write_text(
        "Amac: test\nSure: 5 sn\nPlatform: YouTube\nGosterim bolgesi: TR\nGPU butcesi: 10 dk\n",
        encoding="utf-8",
    )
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
                {"id": "sc01_sh01", "engine": "h3", "duration_s": 2.0, "location": "liman", "time": "gece",
                 "action": "First shot", "seeds": [433297]},
                {"id": "sc01_sh02", "engine": "h3", "duration_s": 2.0, "location": "liman", "time": "gece",
                 "action": "Second shot", "seeds": [77]},
            ],
        }),
        encoding="utf-8",
    )
    return film


def _sahte_takilan_sd(tmp_path: Path, kayit_json: Path, *, ilk_seed_takilsin: int = 433297) -> Path:
    betik_py = tmp_path / "sahte_sd_bekci_impl.py"
    betik_py.write_text(
        f"""import json, sys, time
from pathlib import Path

args = sys.argv[1:]
if "--warmup" in args:
    sys.exit(0)

seed = int(args[args.index("--seed") + 1])
out_path = Path(args[args.index("-o") + 1])
kayit = Path({str(kayit_json)!r})

if seed != {ilk_seed_takilsin}:
    print("[I] start", flush=True)

mevcut = json.loads(kayit.read_text(encoding="utf-8")) if kayit.exists() else []
mevcut.append({{"seed": seed, "out": out_path.name}})
gecici = kayit.with_suffix(".tmp")
gecici.write_text(json.dumps(mevcut), encoding="utf-8")
gecici.replace(kayit)

if seed == {ilk_seed_takilsin}:
    print("[I] stuck on seed", flush=True)
    time.sleep(60)
out_path.parent.mkdir(parents=True, exist_ok=True)
out_path.write_bytes(b"RIFF" + b"0" * 64)
print("[I] done", flush=True)
""",
        encoding="utf-8",
    )
    betik = tmp_path / "sahte_sd_bekci.py"
    betik.write_text(
        f'#!/bin/sh\nexec "{sys.executable}" "{betik_py}" "$@"\n',
        encoding="utf-8",
    )
    betik.chmod(betik.stat().st_mode | stat.S_IXUSR)
    # macOS ilk-execve dyld/provenance bekletmesi test zaman asimiyla yarismasin:
    # yeni olusturulan calistirilabilir betigi cekim oncesi bir kez --warmup ile isitir.
    subprocess.run([str(betik), "--warmup"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
    return betik


def _mock_post_ffmpeg(monkeypatch):
    orig_run = ck.subprocess.run

    def _run(cmd, *a, **k):
        if isinstance(cmd, (list, tuple)) and cmd and cmd[0] == "ffmpeg":
            hedef = Path(cmd[-1])
            hedef.parent.mkdir(parents=True, exist_ok=True)
            hedef.write_bytes(b"fake-mp4")
            return ck.subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
        return orig_run(cmd, *a, **k)

    monkeypatch.setattr(ck.subprocess, "run", _run)


@pytest.mark.parametrize("hata_durdur", [True, False])
def test_takilan_plan_loga_yazilir_ve_hata_durdur_secimine_uyulur(tmp_path, monkeypatch, hata_durdur):
    film = _iki_planli_film(tmp_path)
    kayit = tmp_path / "kayit.json"
    sd_cli = _sahte_takilan_sd(tmp_path, kayit, ilk_seed_takilsin=433297)
    model_dir = tmp_path / "model"
    model_dir.mkdir()

    monkeypatch.setenv("SINEMA_H3_TAKILMA_SN", "3")
    monkeypatch.setattr(ck, "SD_CLI", sd_cli)
    monkeypatch.setattr(ck, "MODEL", model_dir)
    monkeypatch.setattr(ck, "gpu_mesgul", lambda: False)
    monkeypatch.setattr(ck, "kapi_olc", lambda video, kare: ("GECTI", "0.80", "0.40", ""))
    monkeypatch.setattr(_kapi, "mlx_rss_gb", lambda: 0.0)
    monkeypatch.setattr(_kapi, "zorunlu_mu", lambda *a, **k: False)
    monkeypatch.setattr(ck, "sistem_bellek_durumu", lambda: {
        "available_gb": 36.0, "wired_gb": 10.0, "compressed_gb": 0.5, "swap_used_gb": 0.0, "swap_total_gb": 2.0, "measured": True,
    })
    _mock_post_ffmpeg(monkeypatch)

    argv = ["cekim_kuyrugu.py", str(film), "--katman", "taslak", "--yeniden-dene", "0"]
    if hata_durdur:
        argv.append("--hata-durdur")
    monkeypatch.setattr(sys, "argv", argv)
    with pytest.raises(SystemExit) as e:
        ck.main()
    assert e.value.code == 1

    cagrilar = json.loads(kayit.read_text(encoding="utf-8"))
    if hata_durdur:
        assert len(cagrilar) == 1
    else:
        assert len(cagrilar) == 2
        assert cagrilar[1]["seed"] == 77

    with (film / "04_cekim" / "take-log.csv").open(encoding="utf-8", newline="") as f:
        satirlar = list(csv.DictReader(f))
    takilan = next(r for r in satirlar if r["shot"] == "sc01_sh01")
    assert takilan["kapi"] == "HATA"
    assert takilan["hata_sinifi"] == "takildi"
    assert "takildi (ilerleme yok" in takilan["not"]


def test_takilan_plan_yeniden_denemede_ayni_tohumu_tekrar_etmez(tmp_path, monkeypatch):
    film = _iki_planli_film(tmp_path)
    kayit = tmp_path / "kayit_retry.json"
    sd_cli = _sahte_takilan_sd(tmp_path, kayit, ilk_seed_takilsin=433297)
    model_dir = tmp_path / "model"
    model_dir.mkdir()

    monkeypatch.setenv("SINEMA_H3_TAKILMA_SN", "3")
    monkeypatch.setattr(ck, "SD_CLI", sd_cli)
    monkeypatch.setattr(ck, "MODEL", model_dir)
    monkeypatch.setattr(ck, "gpu_mesgul", lambda: False)
    monkeypatch.setattr(ck, "kapi_olc", lambda video, kare: ("GECTI", "0.80", "0.40", ""))
    monkeypatch.setattr(_kapi, "mlx_rss_gb", lambda: 0.0)
    monkeypatch.setattr(_kapi, "zorunlu_mu", lambda *a, **k: False)
    monkeypatch.setattr(ck, "sistem_bellek_durumu", lambda: {
        "available_gb": 36.0, "wired_gb": 10.0, "compressed_gb": 0.5, "swap_used_gb": 0.0, "swap_total_gb": 2.0, "measured": True,
    })
    _mock_post_ffmpeg(monkeypatch)

    monkeypatch.setattr(sys, "argv", ["cekim_kuyrugu.py", str(film), "--sadece", "sc01_sh01", "--yeniden-dene", "1"])
    ck.main()

    cagrilar = json.loads(kayit.read_text(encoding="utf-8"))
    assert len(cagrilar) == 2
    assert cagrilar[0]["seed"] == 433297
    assert cagrilar[1]["seed"] != 433297
