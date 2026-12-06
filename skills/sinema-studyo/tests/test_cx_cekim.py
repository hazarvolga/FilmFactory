"""CX-2 (H3 take siniflandirma, yeniden cekim, bozuk mp4 atlama) ve CX-4 (kapasite olcumu kare/provenance dogrulama) TDD testleri."""
from __future__ import annotations

import csv
import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import _kapi  # noqa: E402
import _uretim_kapilari  # noqa: E402
import cekim_kuyrugu as ck  # noqa: E402
import oto  # noqa: E402


def _ffmpeg_env() -> dict[str, str]:
    env = os.environ.copy()
    env["PATH"] = "/opt/homebrew/bin:" + env.get("PATH", "")
    return env


def _gercek_video_yaz(hedef: Path, kare: int = 12, *, faststart: bool = False, sesli: bool = False) -> Path:
    hedef.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-v", "error", "-y",
        "-f", "lavfi", "-i", "color=c=blue:s=64x36:r=24",
    ]
    if sesli:
        cmd += ["-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000"]
    cmd += ["-frames:v", str(kare), "-fps_mode", "passthrough"]
    if hedef.suffix.lower() == ".avi":
        cmd += ["-c:v", "mjpeg", "-q:v", "3"]
        if sesli:
            cmd += ["-c:a", "pcm_s16le", "-shortest"]
    else:
        cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p"]
        if sesli:
            cmd += ["-c:a", "aac", "-shortest"]
        if faststart:
            cmd += ["-movflags", "+faststart"]
    cmd.append(str(hedef))
    subprocess.run(cmd, env=_ffmpeg_env(), check=True)
    return hedef


def _mdat_kesik_mp4_yaz(hedef: Path, kare: int = 12) -> Path:
    gecici = hedef.with_name(hedef.stem + "__tam.mp4")
    _gercek_video_yaz(gecici, kare=kare, faststart=True, sesli=True)
    ham = gecici.read_bytes()
    gecici.unlink()
    mdat = ham.find(b"mdat")
    assert mdat > 0, "faststart MP4 icinde mdat kutusu bulunamadi"
    hedef.write_bytes(ham[: mdat + 4])
    return hedef


def _h3_film(tmp_path: Path, shots: list[dict], *, aspect: str = "16:9", h3_ok: bool = True) -> Path:
    film = tmp_path / "cx-film"
    (film / "00_brief").mkdir(parents=True)
    (film / "02_senaryo").mkdir(parents=True)
    (film / "03_previz").mkdir(parents=True)
    (film / "04_cekim" / "takes").mkdir(parents=True)
    (film / "06_ses").mkdir(parents=True)
    (film / "00_brief" / "brief.md").write_text(
        "- Amac: test\n- Sure: 10 sn\n- Platform: YouTube 16:9\n- Gosterim bolgesi: TR\n- GPU butcesi: 60 dk\n",
        encoding="utf-8",
    )
    (film / "00_brief" / "anlatim.md").write_text("Test filmi anlatimi.", encoding="utf-8")
    (film / "continuity.json").write_text(
        json.dumps({"characters": {}, "locations": {"liman": "Harbor pier at night"}, "time_of_day": {"gece": "Night"}}),
        encoding="utf-8",
    )
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({
            "film": "cx-film",
            "fps": 24,
            "aspect": aspect,
            "territory": ["TR"],
            "h3_lisans_kabul": h3_ok,
            "shots": shots,
        }),
        encoding="utf-8",
    )
    (film / "06_ses" / "cue_sheet.json").write_text(json.dumps({"cues": []}), encoding="utf-8")
    return film


def _take_log_yaz(film: Path, satirlar: list[dict]) -> None:
    alanlar = ["zaman", "shot", "katman", "kapi", "gurultu", "orta_akis", "take", "karar", "not", "hata_sinifi"]
    p = film / "04_cekim" / "take-log.csv"
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=alanlar)
        w.writeheader()
        for r in satirlar:
            w.writerow({k: r.get(k, "") for k in alanlar})


def _take_dosyasi(film: Path, take: str, veri: bytes | None = None) -> Path:
    p = film / "04_cekim" / "takes" / f"{take}.mp4"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(__import__("yardimci").gecerli_minik_mp4() if veri is None else veri)
    return p


# =============================================================================
# CX-2: H3 Take Siniflandirma, Yeniden Cekim, --sadece, chain_from, :2217
# =============================================================================


def test_h3_siniflandir_gecti_gecerli_dosya_hazir(tmp_path):
    film = _h3_film(tmp_path, [{"id": "sc01_sh01", "engine": "h3", "duration_s": 3.0}])
    _take_dosyasi(film, "sc01_sh01__taslak__s42")
    _take_log_yaz(film, [{"shot": "sc01_sh01", "katman": "taslak", "kapi": "GECTI", "take": "sc01_sh01__taslak__s42"}])

    sinif = oto.h3_siniflandir(film, "taslak")
    assert sinif == {"eksik": [], "bekleyen_yedek": [], "hazir": ["sc01_sh01"]}
    assert oto.cekilecek_h3(film, "taslak") == []


def test_h3_siniflandir_hata_durduruldu_ve_onizleme_eksik(tmp_path):
    film = _h3_film(tmp_path, [
        {"id": "sc01_sh01", "engine": "h3", "duration_s": 2.0},
        {"id": "sc01_sh02", "engine": "h3", "duration_s": 2.0},
        {"id": "sc01_sh03", "engine": "h3", "duration_s": 2.0},
    ])
    for t in ("t1", "t2", "t3"):
        _take_dosyasi(film, t)
    _take_log_yaz(film, [
        {"shot": "sc01_sh01", "katman": "taslak", "kapi": "HATA", "take": "t1"},
        {"shot": "sc01_sh02", "katman": "taslak", "kapi": "GECTI", "hata_sinifi": "durduruldu", "take": "t2"},
        {"shot": "sc01_sh03", "katman": "taslak", "kapi": "ONIZLEME", "take": "t3"},
    ])

    sinif = oto.h3_siniflandir(film, "taslak")
    assert sinif == {"eksik": ["sc01_sh01", "sc01_sh02", "sc01_sh03"], "bekleyen_yedek": [], "hazir": []}
    assert oto.cekilecek_h3(film, "taslak") == ["sc01_sh01", "sc01_sh02", "sc01_sh03"]


def test_h3_siniflandir_yedek_dailies_bekler_otomatik_cekilmez_ve_secilmez(tmp_path):
    film = _h3_film(tmp_path, [{"id": "sc01_sh01", "engine": "h3", "duration_s": 2.0}])
    _take_dosyasi(film, "sc01_sh01__taslak__s42")
    _take_log_yaz(film, [
        {
            "shot": "sc01_sh01",
            "katman": "taslak",
            "kapi": "RED",
            "hata_sinifi": "gurultu",
            "karar": "YEDEK",
            "take": "sc01_sh01__taslak__s42",
        },
    ])

    sinif = oto.h3_siniflandir(film, "taslak")
    assert sinif == {"eksik": [], "bekleyen_yedek": ["sc01_sh01"], "hazir": []}
    assert oto.cekilecek_h3(film, "taslak") == []

    # Dailies oto-secim YEDEK'i otomatik SECILDI yapmaz
    assert oto._dailies_oto_sec(film) == 0

    # Durak 2: otomatik yeniden cekim yapmaz, kurguya gecmez, dailies bekleme kapisinda durur
    calls = []

    def runner(komut, args):
        calls.append((komut, list(args)))
        return 0, "ok", ""

    rc, rapor = oto.baslat(film, durak=2, katman="taslak", calistir=runner, mlx_bosalt_fn=lambda: None)
    assert rc == 0
    assert not any(k == "cekim" for k, _ in calls)
    assert not any(k == "kurgu" for k, _ in calls)
    assert "take yok" in (rapor.get("bekleme_nedeni") or rapor.get("ozet") or "").lower()
    assert any("YEDEK" in u for u in rapor.get("uyarilar") or [])


def test_h3_siniflandir_silinmis_ve_sifir_bayt_dosya_eksik(tmp_path):
    film = _h3_film(tmp_path, [
        {"id": "sc01_sh01", "engine": "h3", "duration_s": 2.0},
        {"id": "sc01_sh02", "engine": "h3", "duration_s": 2.0},
    ])
    # sh01 dosyasi hic yok (silinmis), sh02 dosyasi 0 bayt
    _take_dosyasi(film, "sc01_sh02__taslak__s42", veri=b"")
    _take_log_yaz(film, [
        {"shot": "sc01_sh01", "katman": "taslak", "kapi": "GECTI", "karar": "SECILDI", "take": "sc01_sh01__taslak__s42"},
        {"shot": "sc01_sh02", "katman": "taslak", "kapi": "GECTI", "karar": "SECILDI", "take": "sc01_sh02__taslak__s42"},
    ])

    sinif = oto.h3_siniflandir(film, "taslak")
    assert sinif == {"eksik": ["sc01_sh01", "sc01_sh02"], "bekleyen_yedek": [], "hazir": []}
    assert oto.cekilecek_h3(film, "taslak") == ["sc01_sh01", "sc01_sh02"]


def test_h3_siniflandir_yanlis_katman_eksik(tmp_path):
    film = _h3_film(tmp_path, [{"id": "sc01_sh01", "engine": "h3", "duration_s": 2.0}])
    _take_dosyasi(film, "sc01_sh01__taslak__s42")
    _take_log_yaz(film, [
        {"shot": "sc01_sh01", "katman": "taslak", "kapi": "GECTI", "karar": "SECILDI", "take": "sc01_sh01__taslak__s42"},
    ])

    assert oto.h3_siniflandir(film, "taslak") == {"eksik": [], "bekleyen_yedek": [], "hazir": ["sc01_sh01"]}
    assert oto.h3_siniflandir(film, "orta") == {"eksik": ["sc01_sh01"], "bekleyen_yedek": [], "hazir": []}
    assert oto.cekilecek_h3(film, "orta") == ["sc01_sh01"]


def test_h3_siniflandir_yonetmen_acik_secildi_hazir_ve_yonetmen_red_asla_oto_secilmez(tmp_path):
    film = _h3_film(tmp_path, [
        {"id": "sc01_sh01", "engine": "h3", "duration_s": 2.0},
        {"id": "sc01_sh02", "engine": "h3", "duration_s": 2.0},
    ])
    _take_dosyasi(film, "sc01_sh01__taslak__s42")
    _take_dosyasi(film, "sc01_sh02__taslak__s42")
    _take_log_yaz(film, [
        # Yonetmen kapi=RED olani acikca SECILDI isaretlemis -> hazir!
        {"shot": "sc01_sh01", "katman": "taslak", "kapi": "RED", "karar": "SECILDI", "take": "sc01_sh01__taslak__s42"},
        # Yonetmen kapi=GECTI olani acikca RED isaretlemis -> eksik + asla oto secilmez!
        {"shot": "sc01_sh02", "katman": "taslak", "kapi": "GECTI", "karar": "RED", "take": "sc01_sh02__taslak__s42"},
    ])

    sinif = oto.h3_siniflandir(film, "taslak")
    assert sinif == {"eksik": ["sc01_sh02"], "bekleyen_yedek": [], "hazir": ["sc01_sh01"]}
    assert oto._dailies_oto_sec(film) == 0
    satirlar = {r["take"]: r["karar"] for r in oto._take_log_satirlari(film)}
    assert satirlar["sc01_sh02__taslak__s42"] == "RED"


def test_oto_karisik_iki_plan_dry_run_ve_yurutme_sadece_eksigi_ceker(tmp_path):
    film = _h3_film(tmp_path, [
        {"id": "sc01_sh01", "engine": "h3", "duration_s": 2.0},
        {"id": "sc01_sh02", "engine": "h3", "duration_s": 2.0},
    ])
    _take_dosyasi(film, "sc01_sh01__taslak__s42")
    _take_log_yaz(film, [
        {"shot": "sc01_sh01", "katman": "taslak", "kapi": "GECTI", "take": "sc01_sh01__taslak__s42"},
        {"shot": "sc01_sh02", "katman": "taslak", "kapi": "HATA", "take": "sc01_sh02__taslak__s1"},
    ])

    assert oto.cekilecek_h3(film, "taslak") == ["sc01_sh02"]

    plan, _ = oto._durak2_plan(film, "taslak", 4)
    h3_plan_args = next(args for ad, komut, args in plan if ad == "h3_cekim" and komut == "cekim")
    assert "--sadece" in h3_plan_args
    assert h3_plan_args[h3_plan_args.index("--sadece") + 1] == "sc01_sh02"

    calls = []

    def runner(komut, args):
        calls.append((komut, list(args)))
        if komut == "cekim":
            _take_dosyasi(film, "sc01_sh02__taslak__s99")
            with (film / "04_cekim" / "take-log.csv").open("a", encoding="utf-8", newline="") as fh:
                fh.write(",sc01_sh02,taslak,GECTI,0.4,0.3,sc01_sh02__taslak__s99,,,\n")
        elif komut == "kurgu":
            (film / "05_kurgu" / "rough").mkdir(parents=True, exist_ok=True)
            __import__("yardimci").imzali_kaba_kurgu(film, "cx_rough.mp4")
        return 0, "ok", ""

    rc, rapor = oto.baslat(film, durak=2, katman="taslak", calistir=runner, mlx_bosalt_fn=lambda: None)
    assert rc == 0, rapor.get("son_hata")
    cekim_args = next(a for k, a in calls if k == "cekim")
    assert "--sadece" in cekim_args
    assert cekim_args[cekim_args.index("--sadece") + 1] == "sc01_sh02"


def test_oto_son_secildi_kapisi_silinmis_veya_bos_dosyayi_reddeder(tmp_path):
    film = _h3_film(tmp_path, [{"id": "sc01_sh01", "engine": "h3", "duration_s": 2.0}])
    calls = []

    def runner_dosyasiz_secildi(komut, args):
        calls.append((komut, list(args)))
        if komut == "cekim":
            # Take-log'a SECILDI yazilsa bile dosya 0 bayt -> kurguya ASLA gecilmemeli
            _take_dosyasi(film, "sc01_sh01__taslak__s42", veri=b"")
            _take_log_yaz(film, [
                {"shot": "sc01_sh01", "katman": "taslak", "kapi": "GECTI", "karar": "SECILDI", "take": "sc01_sh01__taslak__s42"},
            ])
        return 0, "ok", ""

    rc, rapor = oto.baslat(film, durak=2, katman="taslak", calistir=runner_dosyasiz_secildi, mlx_bosalt_fn=lambda: None)
    assert rc == 0
    assert any(k == "cekim" for k, _ in calls)
    assert not any(k == "kurgu" for k, _ in calls)
    assert "take yok" in (rapor.get("bekleme_nedeni") or rapor.get("ozet") or "").lower()


def test_zincirli_chain_from_sira_ve_onceki_kaynak_take_korunur(tmp_path, monkeypatch):
    # 1) Ikisi de eksik ve shotlist'te ters sirada olsa bile once kaynak (sc01_sh01), sonra bagli plan (sc01_sh02)
    film_ters = _h3_film(tmp_path / "ters", [
        {"id": "sc01_sh02", "engine": "h3", "duration_s": 2.0, "chain_from": "sc01_sh01"},
        {"id": "sc01_sh01", "engine": "h3", "duration_s": 2.0},
    ])
    assert oto.cekilecek_h3(film_ters, "taslak") == ["sc01_sh01", "sc01_sh02"]

    # 2) sc01_sh01 hazir (GECTI, henuz SECILDI degil, gecerli gercek video), sc01_sh02 (chain_from=sc01_sh01) eksik:
    #    oto yalniz --sadece sc01_sh02 verir ve cekim_kuyrugu sc01_sh01'in gecerli take'ini zincir kaynagi olarak korur
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("ffmpeg/ffprobe yok")

    film = _h3_film(tmp_path / "zincir", [
        {"id": "sc01_sh01", "engine": "h3", "duration_s": 2.0, "location": "liman", "time": "gece", "action": "First", "seeds": [11]},
        {"id": "sc01_sh02", "engine": "h3", "duration_s": 2.0, "location": "liman", "time": "gece", "action": "Second", "seeds": [22], "chain_from": "sc01_sh01"},
    ])
    kaynak_take = "sc01_sh01__taslak__s11__p1111111"
    _gercek_video_yaz(film / "04_cekim" / "takes" / f"{kaynak_take}.mp4", kare=12)
    _take_log_yaz(film, [
        {"shot": "sc01_sh01", "katman": "taslak", "kapi": "GECTI", "take": kaynak_take},
        {"shot": "sc01_sh02", "katman": "taslak", "kapi": "HATA", "take": "sc01_sh02__taslak__s9__p0000000"},
    ])
    assert oto.cekilecek_h3(film, "taslak") == ["sc01_sh02"]

    kayit_json = tmp_path / "zincir_cagrilar.json"
    sd_cli = tmp_path / "sahte_sd_zincir.py"
    sd_cli.write_text(
        f"""#!{sys.executable}
import json, os, subprocess, sys
from pathlib import Path
args = sys.argv[1:]
out_p = Path(args[args.index("-o") + 1])
init_img = args[args.index("--init-img") + 1] if "--init-img" in args else None
kayit_p = Path({str(kayit_json)!r})
mevcut = json.loads(kayit_p.read_text(encoding="utf-8")) if kayit_p.exists() else []
mevcut.append({{"out": out_p.name, "init_img": init_img, "init_exists": bool(init_img and Path(init_img).is_file())}})
kayit_p.write_text(json.dumps(mevcut), encoding="utf-8")
env = os.environ.copy()
env["PATH"] = "/opt/homebrew/bin:" + env.get("PATH", "")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=green:s=64x36:r=24",
                "-frames:v", "12", "-fps_mode", "passthrough", "-c:v", "mjpeg", str(out_p)], env=env, check=True)
""",
        encoding="utf-8",
    )
    sd_cli.chmod(sd_cli.stat().st_mode | stat.S_IXUSR)
    model_dir = tmp_path / "model"
    model_dir.mkdir()

    monkeypatch.setattr(ck, "SD_CLI", sd_cli)
    monkeypatch.setattr(ck, "MODEL", model_dir)
    monkeypatch.setattr(ck, "gpu_mesgul", lambda: False)
    monkeypatch.setattr(ck, "kapi_olc", lambda video, kare: ("GECTI", "0.70", "0.40", ""))
    monkeypatch.setattr(ck, "gecis_farki", lambda a, b: 0.05)
    monkeypatch.setattr(_kapi, "mlx_rss_gb", lambda: 0.0)
    monkeypatch.setattr(_kapi, "zorunlu_mu", lambda *a, **k: False)
    monkeypatch.setattr(ck, "sistem_bellek_durumu", lambda: {
        "available_gb": 36.0, "wired_gb": 10.0, "compressed_gb": 0.5, "swap_used_gb": 0.0, "swap_total_gb": 2.0, "measured": True,
    })
    monkeypatch.setattr(sys, "argv", ["cekim_kuyrugu.py", str(film), "--katman", "taslak", "--sadece", "sc01_sh02", "--yeniden-dene", "0"])
    ck.main()

    cagrilar = json.loads(kayit_json.read_text(encoding="utf-8"))
    assert len(cagrilar) == 1
    assert cagrilar[0]["out"].startswith("sc01_sh02__taslak__")
    assert cagrilar[0]["init_exists"] is True


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="ffmpeg/ffprobe yok")
@pytest.mark.parametrize("bozuk_tur", ["sifir_bayt", "bozuk_15_bayt", "mdat_kesik"])
def test_cekim_kuyrugu_mp4_atlama_gecersiz_dosyayi_atlamaz(tmp_path, monkeypatch, bozuk_tur):
    film = _h3_film(tmp_path, [
        {"id": "sc01_sh01", "engine": "h3", "duration_s": 2.0, "location": "liman", "time": "gece", "action": "Pier shot", "seeds": [42]},
    ])
    cagrildi = []
    sd_cli = tmp_path / "sahte_sd_2217.py"
    sd_cli.write_text(
        f"""#!{sys.executable}
import os, subprocess, sys
from pathlib import Path
args = sys.argv[1:]
out_p = Path(args[args.index("-o") + 1])
Path({str(tmp_path / 'sd_calisti.flag')!r}).write_text("1", encoding="utf-8")
env = os.environ.copy()
env["PATH"] = "/opt/homebrew/bin:" + env.get("PATH", "")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=red:s=64x36:r=24",
                "-frames:v", "12", "-fps_mode", "passthrough", "-c:v", "mjpeg", str(out_p)], env=env, check=True)
""",
        encoding="utf-8",
    )
    sd_cli.chmod(sd_cli.stat().st_mode | stat.S_IXUSR)
    model_dir = tmp_path / "model"
    model_dir.mkdir()

    monkeypatch.setattr(ck, "take_adi", lambda *a, **k: "sc01_sh01__taslak__s42__p0000000")
    hedef_mp4 = film / "04_cekim" / "takes" / "sc01_sh01__taslak__s42__p0000000.mp4"
    if bozuk_tur == "sifir_bayt":
        hedef_mp4.write_bytes(b"")
    elif bozuk_tur == "bozuk_15_bayt":
        hedef_mp4.write_bytes(b"bozuk-video-15b")
    else:
        _mdat_kesik_mp4_yaz(hedef_mp4, kare=12)

    monkeypatch.setattr(ck, "SD_CLI", sd_cli)
    monkeypatch.setattr(ck, "MODEL", model_dir)
    monkeypatch.setattr(ck, "gpu_mesgul", lambda: False)
    monkeypatch.setattr(ck, "kapi_olc", lambda video, kare: ("GECTI", "0.50", "0.30", ""))
    monkeypatch.setattr(_kapi, "mlx_rss_gb", lambda: 0.0)
    monkeypatch.setattr(_kapi, "zorunlu_mu", lambda *a, **k: False)
    monkeypatch.setattr(ck, "sistem_bellek_durumu", lambda: {
        "available_gb": 36.0, "wired_gb": 10.0, "compressed_gb": 0.5, "swap_used_gb": 0.0, "swap_total_gb": 2.0, "measured": True,
    })
    monkeypatch.setattr(sys, "argv", ["cekim_kuyrugu.py", str(film), "--katman", "taslak", "--yeniden-dene", "0"])
    ck.main()

    assert (tmp_path / "sd_calisti.flag").exists(), f"{bozuk_tur} bozuk dosya atlanmamaliydi"
    assert ck.kare_say(hedef_mp4) == 12
    assert not cagrildi


def test_cekim_kuyrugu_uretim_kapilari_video_medya_dogrula_delegasyonu(tmp_path, monkeypatch):
    video = tmp_path / "v.mp4"
    video.write_bytes(b"x")
    cagrilar = []

    def sahte_dogrula(dosya, *, ses_gerekli=False, kare_sayisi_gerekli=False, zaman_asimi=15.0):
        cagrilar.append((Path(dosya), ses_gerekli, kare_sayisi_gerekli, zaman_asimi))
        return {
            "gecerli": True,
            "hata": None,
            "sure": 1.0,
            "kare_sayisi": 56 if kare_sayisi_gerekli else None,
            "video_akisi": {"codec_type": "video"},
            "ses_akisi": None,
            "stderr": "",
        }

    monkeypatch.setattr(_uretim_kapilari, "video_medya_dogrula", sahte_dogrula, raising=False)
    assert ck.kare_say(video, timeout=12.0) == 56
    assert ck._take_mp4_gecerli(video) is True
    assert cagrilar[0] == (video, False, True, 12.0)
    assert cagrilar[1][0] == video and cagrilar[1][1] is False and cagrilar[1][2] is False


# =============================================================================
# CX-4: Kapasite Olcumu Kare Sayisi, Bozuk/Kesik Video & Provenance
# =============================================================================


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="ffmpeg/ffprobe yok")
def test_kare_say_guvenli_timeout_ffprobe_yok_bozuk_ve_mdat_kesik(tmp_path, monkeypatch):
    bozuk = tmp_path / "bozuk15.avi"
    bozuk.write_bytes(b"0123456789abcde")
    assert ck.kare_say(bozuk) is None

    kesik = _mdat_kesik_mp4_yaz(tmp_path / "kesik.mp4", kare=12)
    assert ck.kare_say(kesik) is None

    gecerli = _gercek_video_yaz(tmp_path / "tam.avi", kare=12)
    assert ck.kare_say(gecerli) == 12

    # TimeoutExpired -> None
    def _timeout(*a, **k):
        raise subprocess.TimeoutExpired(cmd="ffprobe", timeout=1.0)

    monkeypatch.setattr(ck._uretim_kapilari.subprocess, "run", _timeout)
    assert ck.kare_say(gecerli, timeout=1.0) is None

    # ffprobe yok (FileNotFoundError) -> None
    def _yok(*a, **k):
        raise FileNotFoundError("ffprobe yok")

    monkeypatch.setattr(ck._uretim_kapilari.subprocess, "run", _yok)
    assert ck.kare_say(gecerli) is None


def _olcum_ortam_hazirla(tmp_path: Path, monkeypatch, sd_cli: Path):
    model_dir = tmp_path / "model"
    model_dir.mkdir(exist_ok=True)
    monkeypatch.setattr(ck, "SD_CLI", sd_cli)
    monkeypatch.setattr(ck, "MODEL", model_dir)
    monkeypatch.setattr(ck, "gpu_mesgul", lambda: False)
    monkeypatch.setattr(_kapi, "mlx_rss_gb", lambda: 0.0)
    monkeypatch.setattr(ck, "sistem_bellek_durumu", lambda: {
        "available_gb": 34.0, "wired_gb": 10.0, "compressed_gb": 1.0,
        "swap_used_gb": 0.2, "swap_total_gb": 4.0, "measured": True,
    })


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="ffmpeg/ffprobe yok")
@pytest.mark.parametrize("mod_bozuk", ["bozuk_15_bayt", "mdat_kesik"])
def test_olcum_rc0_bozuk_ve_mdat_kesik_video_basarisiz_tavan_korunur(tmp_path, monkeypatch, mod_bozuk):
    film = _h3_film(tmp_path, [
        {"id": "sc01_sh01", "engine": "h3", "duration_s": 2.0, "location": "liman", "time": "gece", "action": "Harbor"},
    ])
    cikti = tmp_path / "h3-katman-olcum.json"
    # Mevcut basarili olcum korunmali
    cikti.write_text(json.dumps({
        "surum": 1,
        "katmanlar": {
            "orta": {"w": 960, "h": 544, "budget": "0.5", "t2v": 73, "i2v": 56, "kanit": "olculdu", "olcum_modu": "standart"},
        },
        "olcumler": [
            {"katman": "orta", "katman_anahtar": "orta", "mod": "t2v", "girdi_tipi": "t2v",
             "olcum_modu": "standart", "oran": "16:9", "w": 960, "h": 544, "kare": 73, "olculen_kare": 73, "basarili": True},
        ],
    }), encoding="utf-8")

    kesik_kaynak = _mdat_kesik_mp4_yaz(tmp_path / "sablon_kesik.mp4", kare=12) if mod_bozuk == "mdat_kesik" else None
    sd_cli = tmp_path / f"sd_{mod_bozuk}.py"
    if mod_bozuk == "bozuk_15_bayt":
        yaz_kod = 'out_p.write_bytes(b"0123456789abcde")'
    else:
        yaz_kod = f'out_p.write_bytes(Path({str(kesik_kaynak)!r}).read_bytes())'
    sd_cli.write_text(
        f"""#!{sys.executable}
import sys
from pathlib import Path
args = sys.argv[1:]
out_p = Path(args[args.index("-o") + 1])
out_p.parent.mkdir(parents=True, exist_ok=True)
{yaz_kod}
print("[I] completed", flush=True)
sys.exit(0)
""",
        encoding="utf-8",
    )
    sd_cli.chmod(sd_cli.stat().st_mode | stat.S_IXUSR)
    _olcum_ortam_hazirla(tmp_path, monkeypatch, sd_cli)

    monkeypatch.setattr(sys, "argv", [
        "cekim_kuyrugu.py", str(film), "--olcum", "--katman", "orta", "--kare", "90", "--cikti", str(cikti),
    ])
    with pytest.raises(SystemExit) as exc:
        ck.main()
    assert exc.value.code == 1

    veri = json.loads(cikti.read_text(encoding="utf-8"))
    son = veri["olcumler"][-1]
    assert son["kare"] == 90
    assert son["basarili"] is False
    assert son["hata"]
    # Mevcut basarili tavan (73) ASLA yukselmemis ve bozulmamis olmali
    assert veri["katmanlar"]["orta"]["t2v"] == 73
    assert veri["katmanlar"]["orta"]["kanit"] == "olculdu"


def test_olcum_eksik_kare_ve_fazla_supheli_kare_basarisiz_tavan_korunur(tmp_path, monkeypatch):
    film = _h3_film(tmp_path, [
        {"id": "sc01_sh01", "engine": "h3", "duration_s": 2.0, "location": "liman", "time": "gece", "action": "Harbor"},
    ])
    cikti = tmp_path / "h3-katman-olcum.json"
    cikti.write_text(json.dumps({
        "surum": 1,
        "katmanlar": {
            "orta": {"w": 960, "h": 544, "budget": "0.5", "t2v": 73, "i2v": 56, "kanit": "olculdu", "olcum_modu": "standart"},
        },
        "olcumler": [
            {"katman": "orta", "katman_anahtar": "orta", "mod": "t2v", "girdi_tipi": "t2v",
             "olcum_modu": "standart", "oran": "16:9", "w": 960, "h": 544, "kare": 73, "olculen_kare": 73, "basarili": True},
        ],
    }), encoding="utf-8")

    sd_cli = tmp_path / "sd_kare_sapma.py"
    sd_cli.write_text(
        f"""#!{sys.executable}
import sys
from pathlib import Path
args = sys.argv[1:]
out_p = Path(args[args.index("-o") + 1])
out_p.parent.mkdir(parents=True, exist_ok=True)
out_p.write_bytes(b"RIFF" + b"0" * 64)
sys.exit(0)
""",
        encoding="utf-8",
    )
    sd_cli.chmod(sd_cli.stat().st_mode | stat.S_IXUSR)
    _olcum_ortam_hazirla(tmp_path, monkeypatch, sd_cli)

    # 90 kare istendiginde 80 (eksik), 107 istendiginde 120 (fazla/supheli) donsun
    def sahte_kare_say(video, **kw):
        ad = Path(video).name
        if "90k" in ad:
            return 80
        if "107k" in ad:
            return 120
        return None

    monkeypatch.setattr(ck, "kare_say", sahte_kare_say)
    monkeypatch.setattr(sys, "argv", [
        "cekim_kuyrugu.py", str(film), "--olcum", "--katman", "orta", "--kare", "90,107", "--cikti", str(cikti),
    ])
    with pytest.raises(SystemExit) as exc:
        ck.main()
    assert exc.value.code == 1

    veri = json.loads(cikti.read_text(encoding="utf-8"))
    by_kare = {o["kare"]: o for o in veri["olcumler"][1:]}
    assert by_kare[90]["basarili"] is False and by_kare[90]["olculen_kare"] == 80
    assert "eksik" in by_kare[90]["hata"].lower()
    assert by_kare[107]["basarili"] is False and by_kare[107]["olculen_kare"] == 120
    assert "fazla" in by_kare[107]["hata"].lower()
    assert veri["katmanlar"]["orta"]["t2v"] == 73
    assert veri["katmanlar"]["orta"]["kanit"] == "olculdu"


def test_olcum_provenance_farkli_oran_ortak_tavani_artirmaz_ve_mod_girdi_ayrimi_korunur(tmp_path, monkeypatch):
    # 21:9 filmde (1152x480) basarili olcum ortak 16:9 (960x544) orta tavanini YUKSELTMEMELI!
    film_219 = _h3_film(tmp_path / "f219", [
        {"id": "sc01_sh01", "engine": "h3", "duration_s": 2.0, "location": "liman", "time": "gece", "action": "Harbor"},
    ], aspect="21:9")
    cikti = tmp_path / "h3-katman-olcum.json"

    sd_cli = tmp_path / "sd_ok.py"
    sd_cli.write_text(
        f"""#!{sys.executable}
import sys
from pathlib import Path
args = sys.argv[1:]
out_p = Path(args[args.index("-o") + 1])
out_p.parent.mkdir(parents=True, exist_ok=True)
out_p.write_bytes(b"RIFF" + b"0" * 64)
sys.exit(0)
""",
        encoding="utf-8",
    )
    sd_cli.chmod(sd_cli.stat().st_mode | stat.S_IXUSR)
    _olcum_ortam_hazirla(tmp_path, monkeypatch, sd_cli)

    def sahte_kare_say(video, **kw):
        import re
        m = re.search(r"__(\d+)k\.avi$", Path(video).name)
        return int(m.group(1)) if m else None

    monkeypatch.setattr(ck, "kare_say", sahte_kare_say)
    monkeypatch.setattr(sys, "argv", [
        "cekim_kuyrugu.py", str(film_219), "--olcum", "--katman", "orta", "--kare", "107", "--cikti", str(cikti),
    ])
    ck.main()

    veri = json.loads(cikti.read_text(encoding="utf-8"))
    kayit = veri["olcumler"][0]
    assert kayit["basarili"] is True
    assert kayit["oran"] == "21:9"
    assert kayit["cozunurluk"] == "1152x480"
    assert kayit["girdi_tipi"] == "t2v"
    assert kayit["olcum_modu"] == "standart"
    # Ortak 16:9 orta tavani degismemis olmali (56, olculmedi)
    assert veri["katmanlar"]["orta"]["t2v"] == 56
    assert veri["katmanlar"]["orta"]["kanit"] == "olculmedi"
    assert ck.katman_coz("orta", "16:9", olcum_yolu=cikti)["t2v"] == 56
    assert ck.katman_coz("orta", "21:9", olcum_yolu=cikti)["t2v"] == 107

    # Elle/eski bozuk provenance (21:9 / 1152x480 veya guvenli mod) ortak orta kaydina yazilmissa katman_tablosu reddeder
    bozuk_json = tmp_path / "bozuk_prov.json"
    bozuk_json.write_text(json.dumps({
        "surum": 1,
        "katmanlar": {
            "orta": {"w": 1152, "h": 480, "oran": "21:9", "t2v": 124, "i2v": 107, "kanit": "olculdu", "olcum_modu": "standart"},
            "kilit": {"w": 1344, "h": 768, "oran": "16:9", "t2v": 90, "i2v": 90, "kanit": "olculdu", "olcum_modu": "guvenli"},
        },
    }), encoding="utf-8")
    tablo_std = ck.katman_tablosu(olcum_yolu=bozuk_json, guvenli_mod=False)
    assert tablo_std["orta"]["t2v"] == 56 and tablo_std["orta"]["kanit"] == "olculmedi"
    assert tablo_std["kilit"]["t2v"] == 56


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="ffmpeg/ffprobe yok")
def test_olcum_gercek_ffmpeg_video_tam_kare_basarili_olur(tmp_path, monkeypatch):
    film = _h3_film(tmp_path, [
        {"id": "sc01_sh01", "engine": "h3", "duration_s": 2.0, "location": "liman", "time": "gece", "action": "Harbor"},
    ], aspect="16:9")
    cikti = tmp_path / "olcum_gercek.json"
    sd_cli = tmp_path / "sd_real_ffmpeg.py"
    sd_cli.write_text(
        f"""#!{sys.executable}
import os, subprocess, sys
from pathlib import Path
args = sys.argv[1:]
frames = int(args[args.index("--video-frames") + 1])
out_p = Path(args[args.index("-o") + 1])
out_p.parent.mkdir(parents=True, exist_ok=True)
env = os.environ.copy()
env["PATH"] = "/opt/homebrew/bin:" + env.get("PATH", "")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=blue:s=64x36:r=24",
                "-frames:v", str(frames), "-fps_mode", "passthrough", "-c:v", "mjpeg", str(out_p)], env=env, check=True)
""",
        encoding="utf-8",
    )
    sd_cli.chmod(sd_cli.stat().st_mode | stat.S_IXUSR)
    _olcum_ortam_hazirla(tmp_path, monkeypatch, sd_cli)

    monkeypatch.setattr(sys, "argv", [
        "cekim_kuyrugu.py", str(film), "--olcum", "--katman", "orta", "--kare", "56", "--cikti", str(cikti),
    ])
    ck.main()

    veri = json.loads(cikti.read_text(encoding="utf-8"))
    assert veri["olcumler"][0]["basarili"] is True
    assert veri["olcumler"][0]["olculen_kare"] == 56
    assert veri["olcumler"][0]["oran"] == "16:9"
    assert veri["olcumler"][0]["cozunurluk"] == "960x544"
    assert veri["katmanlar"]["orta"]["t2v"] == 56
    assert veri["katmanlar"]["orta"]["kanit"] == "olculdu"


def test_eksik_h3_geriye_uyumlu_imza_ve_film_parametresi(tmp_path):
    shots = [
        {"id": "sc01_sh01", "engine": "h3"},
        {"id": "sc01_sh02", "engine": "h3"},
    ]
    log = [
        {"shot": "sc01_sh01", "katman": "taslak", "kapi": "GECTI", "take": "sc01_sh01__taslak__s1"},
        {"shot": "sc01_sh02", "katman": "taslak", "kapi": "HATA", "take": "sc01_sh02__taslak__s2"},
    ]
    # film=None (eski 3 argumanli imza) geriye uyumlu calisir
    assert oto._eksik_h3(shots, log, "taslak") == ["sc01_sh02"]

    # film verilince diskteki dosya da dogrulanir
    film = _h3_film(tmp_path, shots)
    assert oto._eksik_h3(shots, log, "taslak", film=film) == ["sc01_sh01", "sc01_sh02"]
    _take_dosyasi(film, "sc01_sh01__taslak__s1")
    assert oto._eksik_h3(shots, log, "taslak", film=film) == ["sc01_sh02"]


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="ffmpeg/ffprobe yok")
def test_cekim_kuyrugu_mp4_atlama_gecerli_video_atlar_ve_yuzde85_kesigi_atlamaz(tmp_path, monkeypatch):
    # 1) Gecerli gercek MP4 -> atlanir (sd-cli cagrilmaz)
    film_ok = _h3_film(tmp_path / "ok", [
        {"id": "sc01_sh01", "engine": "h3", "duration_s": 2.0, "location": "liman", "time": "gece", "action": "Pier", "seeds": [42]},
    ])
    monkeypatch.setattr(ck, "take_adi", lambda *a, **k: "sc01_sh01__taslak__s42__p0000000")
    hedef_ok = film_ok / "04_cekim" / "takes" / "sc01_sh01__taslak__s42__p0000000.mp4"
    _gercek_video_yaz(hedef_ok, kare=12, faststart=True, sesli=True)

    sd_ok = tmp_path / "sd_cagrilmamali.py"
    sd_ok.write_text(f"#!{sys.executable}\nimport sys; sys.exit(99)\n", encoding="utf-8")
    sd_ok.chmod(sd_ok.stat().st_mode | stat.S_IXUSR)
    model_dir = tmp_path / "model"
    model_dir.mkdir(exist_ok=True)
    monkeypatch.setattr(ck, "SD_CLI", sd_ok)
    monkeypatch.setattr(ck, "MODEL", model_dir)
    monkeypatch.setattr(ck, "gpu_mesgul", lambda: False)
    monkeypatch.setattr(_kapi, "mlx_rss_gb", lambda: 0.0)
    monkeypatch.setattr(_kapi, "zorunlu_mu", lambda *a, **k: False)
    monkeypatch.setattr(ck, "sistem_bellek_durumu", lambda: {
        "available_gb": 36.0, "wired_gb": 10.0, "compressed_gb": 0.5, "swap_used_gb": 0.0, "swap_total_gb": 2.0, "measured": True,
    })
    monkeypatch.setattr(sys, "argv", ["cekim_kuyrugu.py", str(film_ok), "--katman", "taslak", "--yeniden-dene", "0"])
    ck.main()

    # 2) %85 kesik +faststart MP4 -> atlanmaz (yeniden cekim yapilir)
    film_kesik = _h3_film(tmp_path / "kesik85", [
        {"id": "sc01_sh01", "engine": "h3", "duration_s": 2.0, "location": "liman", "time": "gece", "action": "Pier", "seeds": [42]},
    ])
    tam = tmp_path / "tam_96.mp4"
    _gercek_video_yaz(tam, kare=96, faststart=True, sesli=True)
    ham = tam.read_bytes()
    hedef_kesik = film_kesik / "04_cekim" / "takes" / "sc01_sh01__taslak__s42__p0000000.mp4"
    hedef_kesik.write_bytes(ham[: int(len(ham) * 0.85)])
    assert ck._take_mp4_gecerli(hedef_kesik) is False


def test_olcum_guvenli_standart_ve_i2v_t2v_ayrimi_korunur(tmp_path, monkeypatch):
    film = _h3_film(tmp_path, [
        {
            "id": "sc01_sh01",
            "engine": "h3",
            "duration_s": 2.0,
            "location": "liman",
            "time": "gece",
            "action": "Harbor",
            "keyframe": "03_previz/keyframes/sc01_sh01.png",
        },
    ], aspect="16:9")
    kf = film / "03_previz" / "keyframes" / "sc01_sh01.png"
    kf.parent.mkdir(parents=True, exist_ok=True)
    kf.write_bytes(b"\x89PNG\r\n\x1a\n")
    cikti = tmp_path / "h3-katman-olcum.json"
    cikti.write_text(json.dumps({
        "surum": 1,
        "katmanlar": {
            "orta": {"w": 960, "h": 544, "budget": "0.5", "t2v": 73, "i2v": 56, "kanit": "olculdu", "olcum_modu": "standart"},
            "orta_guvenli": {"w": 960, "h": 544, "budget": "0.03", "t2v": 90, "i2v": 73, "kanit": "olculdu", "olcum_modu": "guvenli"},
        },
        "olcumler": [],
    }), encoding="utf-8")

    sd_cli = tmp_path / "sd_i2v.py"
    sd_cli.write_text(
        f"""#!{sys.executable}
import sys
from pathlib import Path
args = sys.argv[1:]
out_p = Path(args[args.index("-o") + 1])
out_p.parent.mkdir(parents=True, exist_ok=True)
out_p.write_bytes(b"RIFF" + b"0" * 64)
sys.exit(0)
""",
        encoding="utf-8",
    )
    sd_cli.chmod(sd_cli.stat().st_mode | stat.S_IXUSR)
    _olcum_ortam_hazirla(tmp_path, monkeypatch, sd_cli)
    monkeypatch.setattr(ck, "kare_hazirla", lambda src, dst, w, h: Path(dst).write_bytes(b"png"))
    monkeypatch.setattr(ck, "kare_say", lambda video, **kw: 107)

    # Guvenli mod i2v = 107 olcumu yalniz orta_guvenli.i2v'yi gunceller; orta.t2v, orta.i2v ve orta_guvenli.t2v korunur
    monkeypatch.setattr(sys, "argv", [
        "cekim_kuyrugu.py", str(film), "--olcum", "--katman", "orta", "--guvenli-mod", "--kare", "107", "--cikti", str(cikti),
    ])
    ck.main()

    veri = json.loads(cikti.read_text(encoding="utf-8"))
    assert veri["katmanlar"]["orta"]["t2v"] == 73
    assert veri["katmanlar"]["orta"]["i2v"] == 56
    assert veri["katmanlar"]["orta_guvenli"]["t2v"] == 90
    assert veri["katmanlar"]["orta_guvenli"]["i2v"] == 107
    assert veri["olcumler"][-1]["girdi_tipi"] == "i2v"
    assert veri["olcumler"][-1]["olcum_modu"] == "guvenli"


# =============================================================================
# CX-2 Ikinci Tur (#295): Tek Medya Dogrulayici + Surec Ici Onbellek + Hedef Satir
# =============================================================================


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="ffmpeg/ffprobe yok")
@pytest.mark.parametrize("bozuk_tur", ["dolu_bozuk_bayt", "mdat_kesik"])
def test_oto_dolu_ama_bozuk_gecti_secildi_eksik_sayilir_ve_kurguya_sizmaz(tmp_path, bozuk_tur):
    film = _h3_film(tmp_path, [{"id": "sc01_sh01", "engine": "h3", "duration_s": 2.0}])
    take = "sc01_sh01__taslak__s42"
    hedef = film / "04_cekim" / "takes" / f"{take}.mp4"
    if bozuk_tur == "dolu_bozuk_bayt":
        hedef.write_bytes(b"dolu-ama-bozuk-mp4-verisi-1234567890")
    else:
        _mdat_kesik_mp4_yaz(hedef, kare=24)

    satir = {"shot": "sc01_sh01", "katman": "taslak", "kapi": "GECTI", "karar": "SECILDI", "take": take}
    _take_log_yaz(film, [satir])

    # Dolu ama bozuk MP4 ASLA hazir veya kullanilabilir SECILDI sayilmamali
    assert oto.h3_siniflandir(film, "taslak") == {"eksik": ["sc01_sh01"], "bekleyen_yedek": [], "hazir": []}
    assert oto.cekilecek_h3(film, "taslak") == ["sc01_sh01"]
    assert oto._secili_take_kullanilabilir(film, satir) is False

    # Durak 2: cekim bozuk dosyayi biraksa bile kurguya ASLA gecilmez
    calls = []

    def runner(komut, args):
        calls.append((komut, list(args)))
        return 0, "ok", ""

    rc, rapor = oto.baslat(film, durak=2, katman="taslak", calistir=runner, mlx_bosalt_fn=lambda: None)
    assert rc == 0
    assert any(k == "cekim" for k, _ in calls)
    assert not any(k == "kurgu" for k, _ in calls)
    assert "take yok" in (rapor.get("bekleme_nedeni") or rapor.get("ozet") or "").lower()


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="ffmpeg/ffprobe yok")
def test_oto_minik_gercek_mp4_ile_hazir_ve_secildi_gecer(tmp_path):
    film = _h3_film(tmp_path, [{"id": "sc01_sh01", "engine": "h3", "duration_s": 2.0}])
    take = "sc01_sh01__taslak__s42"
    _gercek_video_yaz(film / "04_cekim" / "takes" / f"{take}.mp4", kare=24, faststart=True, sesli=True)
    satir = {"shot": "sc01_sh01", "katman": "taslak", "kapi": "GECTI", "karar": "SECILDI", "take": take}
    _take_log_yaz(film, [satir])

    assert oto.h3_siniflandir(film, "taslak") == {"eksik": [], "bekleyen_yedek": [], "hazir": ["sc01_sh01"]}
    assert oto.cekilecek_h3(film, "taslak") == []
    assert oto._secili_take_kullanilabilir(film, satir) is True


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="ffmpeg/ffprobe yok")
def test_take_mp4_onbellek_ikinci_cagrida_ffprobe_cagirmaz_mtime_ve_boyutla_yeniler(tmp_path, monkeypatch):
    film = _h3_film(tmp_path, [
        {"id": "sc01_sh01", "engine": "h3", "duration_s": 2.0},
        {"id": "sc01_sh99", "engine": "kod", "duration_s": 2.0},
    ])
    take = "sc01_sh01__taslak__s42"
    mp4 = film / "04_cekim" / "takes" / f"{take}.mp4"
    _gercek_video_yaz(mp4, kare=24, faststart=True, sesli=True)
    # Ilgisiz satirlar (kod, HATA, yanlis katman) icin ffprobe HIC cagrilmamali
    (film / "04_cekim" / "takes" / "kod_take.mp4").write_bytes(b"kod-bozuk")
    (film / "04_cekim" / "takes" / "hata_take.mp4").write_bytes(b"hata-bozuk")
    (film / "04_cekim" / "takes" / "kilit_take.mp4").write_bytes(b"kilit-bozuk")
    _take_log_yaz(film, [
        {"shot": "sc01_sh99", "katman": "kod", "kapi": "GECTI", "take": "kod_take"},
        {"shot": "sc01_sh01", "katman": "taslak", "kapi": "HATA", "take": "hata_take"},
        {"shot": "sc01_sh01", "katman": "kilit", "kapi": "GECTI", "take": "kilit_take"},
        {"shot": "sc01_sh01", "katman": "taslak", "kapi": "GECTI", "take": take},
    ])

    ck._take_mp4_onbellek_temizle()
    ffprobe_cagrilari = []
    dogrulama_cagrilari = []
    orig_run = ck._uretim_kapilari.subprocess.run
    orig_dogrula = ck._uretim_kapilari.video_medya_dogrula

    def _say_run(cmd, *a, **k):
        if isinstance(cmd, (list, tuple)) and cmd and Path(str(cmd[0])).name == "ffprobe":
            ffprobe_cagrilari.append(str(cmd[-1]))
        return orig_run(cmd, *a, **k)

    def _say_dogrula(dosya, *a, **k):
        dogrulama_cagrilari.append(str(dosya))
        return orig_dogrula(dosya, *a, **k)

    monkeypatch.setattr(ck._uretim_kapilari.subprocess, "run", _say_run)
    monkeypatch.setattr(ck._uretim_kapilari, "video_medya_dogrula", _say_dogrula)

    # 1. cagri: yalniz hedef H3 adayi icin 1 kez tek kaynak dogrulamasi + ffprobe cagirir
    assert oto.h3_siniflandir(film, "taslak") == {"eksik": [], "bekleyen_yedek": [], "hazir": ["sc01_sh01"]}
    assert len(dogrulama_cagrilari) == 1
    assert dogrulama_cagrilari[0].endswith(f"{take}.mp4")
    c1 = len(ffprobe_cagrilari)
    assert c1 >= 1
    assert all(x.endswith(f"{take}.mp4") for x in ffprobe_cagrilari)

    # 2. cagri: ayni dosya (path, size, mtime_ns) -> onbellek isabeti, 0 yeni ffprobe cagrisi
    assert oto.h3_siniflandir(film, "taslak") == {"eksik": [], "bekleyen_yedek": [], "hazir": ["sc01_sh01"]}
    assert ck._take_mp4_gecerli(mp4) is True
    assert len(dogrulama_cagrilari) == 1
    assert len(ffprobe_cagrilari) == c1

    # mtime degisince -> yeniden dogrular
    st = mp4.stat()
    os.utime(mp4, ns=(st.st_atime_ns, st.st_mtime_ns + 2_000_000_000))
    assert oto.h3_siniflandir(film, "taslak") == {"eksik": [], "bekleyen_yedek": [], "hazir": ["sc01_sh01"]}
    assert len(dogrulama_cagrilari) == 2
    c2 = len(ffprobe_cagrilari)
    assert c2 > c1

    # boyut/icerik degisince (bozuk baytlarla ezilince) -> yeniden dogrular ve eksik'e dusurur
    mp4.write_bytes(b"bozuk-icerik-degisti")
    assert oto.h3_siniflandir(film, "taslak") == {"eksik": ["sc01_sh01"], "bekleyen_yedek": [], "hazir": []}
    assert len(dogrulama_cagrilari) == 3
    assert len(ffprobe_cagrilari) > c2


