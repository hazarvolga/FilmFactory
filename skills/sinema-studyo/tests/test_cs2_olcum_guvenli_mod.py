"""paket-cs2 TDD testleri: artimli atomik olcum kaydi, --guvenli-mod (TAM_METAL=0) ve kareden once bellek kapisi."""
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


def _mini_film(tmp_path: Path, *, shot_duration: float = 2.33) -> Path:
    film = tmp_path / "cs2-film"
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
                    "duration_s": shot_duration,
                    "location": "liman",
                    "time": "gece",
                    "action": "Fog drifts slowly across the quiet pier",
                    "seeds": [42],
                },
            ],
        }),
        encoding="utf-8",
    )
    return film


def _sahte_sd_cli(tmp_path: Path, *, basarili_ust_sinir: int = 124, argv_log: Path | None = None) -> Path:
    """Sahte sd-cli: cagri argv'sini kaydeder, kare <= ust sinir ise cikti yazar."""
    log_path_repr = repr(str(argv_log)) if argv_log else "None"
    betik = tmp_path / "sahte_sd_cli_cs2.py"
    betik.write_text(
        f"""#!/usr/bin/env python3
import json
import sys
from pathlib import Path

args = sys.argv[1:]
log_path = {log_path_repr}
if log_path:
    p = Path(log_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(args) + "\\n")

frames = int(args[args.index("--video-frames") + 1])
out_path = Path(args[args.index("-o") + 1])
print(f"[I] generate_video frames={{frames}}", flush=True)
print("  |==================================================| 6/6 - 1.00s/it", flush=True)
if frames <= {basarili_ust_sinir}:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(b"RIFF" + b"0" * 128)
    print("[I] generate_video completed in 1.10s", flush=True)
    print("          2147483648  maximum resident set size", flush=True)
    sys.exit(0)
print("[E] ggml: error: Insufficient Memory (kIOGPUCommandBufferCallbackErrorOutOfMemory)", flush=True)
sys.exit(1)
""",
        encoding="utf-8",
    )
    betik.chmod(betik.stat().st_mode | stat.S_IXUSR)
    return betik


def _saglikli_bellek() -> dict:
    return {
        "available_gb": 34.0,
        "wired_gb": 10.5,
        "compressed_gb": 1.2,
        "swap_used_gb": 0.4,
        "swap_total_gb": 4.0,
        "measured": True,
    }


def _olcum_ortam_hazirla(tmp_path: Path, monkeypatch, *, sd_cli: Path):
    model_dir = tmp_path / "model"
    model_dir.mkdir(exist_ok=True)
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
    monkeypatch.setattr(ck, "sistem_bellek_durumu", _saglikli_bellek)


# === Madde 1: Artimli atomik kayit (--olcum) ===


def test_olcum_artimli_atomik_kayit_ikinci_kare_kesilince_ilk_kare_diskte_kalir(tmp_path, monkeypatch):
    film = _mini_film(tmp_path)
    sd_cli = _sahte_sd_cli(tmp_path, basarili_ust_sinir=124)
    _olcum_ortam_hazirla(tmp_path, monkeypatch, sd_cli=sd_cli)
    cikti = tmp_path / "h3-katman-olcum.json"

    replace_cagrilari = []
    gercek_replace = os.replace

    def _izle_replace(src, dst):
        replace_cagrilari.append((str(src), str(dst)))
        return gercek_replace(src, dst)

    monkeypatch.setattr(os, "replace", _izle_replace)

    cagri_sayisi = {"n": 0}
    gercek_sd_calistir = ck.sd_cli_calistir

    def _ikincide_kes(cmd, logf, **kw):
        cagri_sayisi["n"] += 1
        if cagri_sayisi["n"] == 2:
            raise KeyboardInterrupt("kullanici 90 karede durdurdu")
        return gercek_sd_calistir(cmd, logf, **kw)

    monkeypatch.setattr(ck, "sd_cli_calistir", _ikincide_kes)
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
            "73,90",
            "--cikti",
            str(cikti),
        ],
    )

    with pytest.raises(KeyboardInterrupt):
        ck.main()

    assert cikti.is_file(), "Ilk kare bitince JSON hemen atomik yazilmis olmali"
    assert any(dst == str(cikti) for _, dst in replace_cagrilari), "Atomik os.replace kullanilmali"
    veri = json.loads(cikti.read_text(encoding="utf-8"))
    assert len(veri["olcumler"]) == 1
    assert veri["olcumler"][0]["kare"] == 73
    assert veri["olcumler"][0]["basarili"] is True
    assert veri["olcumler"][0]["olcum_modu"] == "standart"
    assert veri["katmanlar"]["orta"]["t2v"] == 73
    assert veri["katmanlar"]["orta"]["kanit"] == "olculdu"
    assert veri["katmanlar"]["orta"]["olcum_modu"] == "standart"


def test_olcum_artimli_kayit_mevcut_diger_katman_ve_modlari_korur(tmp_path, monkeypatch):
    film = _mini_film(tmp_path)
    sd_cli = _sahte_sd_cli(tmp_path, basarili_ust_sinir=124)
    _olcum_ortam_hazirla(tmp_path, monkeypatch, sd_cli=sd_cli)
    cikti = tmp_path / "h3-katman-olcum.json"
    cikti.write_text(
        json.dumps({
            "surum": 1,
            "katmanlar": {
                "kilit": {"w": 1344, "h": 768, "budget": "0.5", "t2v": 73, "i2v": 56, "kanit": "olculdu", "olcum_modu": "standart"},
                "orta_guvenli": {"w": 960, "h": 544, "budget": "0.03", "t2v": 107, "i2v": 90, "kanit": "olculdu", "olcum_modu": "guvenli"},
            },
            "olcumler": [
                {"katman": "orta", "katman_anahtar": "orta_guvenli", "mod": "t2v", "olcum_modu": "guvenli", "kare": 107, "basarili": True},
            ],
        }),
        encoding="utf-8",
    )

    monkeypatch.setattr(
        sys,
        "argv",
        ["cekim_kuyrugu.py", str(film), "--olcum", "--katman", "orta", "--kare", "73", "--cikti", str(cikti)],
    )
    ck.main()

    veri = json.loads(cikti.read_text(encoding="utf-8"))
    assert veri["katmanlar"]["kilit"]["t2v"] == 73
    assert veri["katmanlar"]["kilit"]["kanit"] == "olculdu"
    assert veri["katmanlar"]["orta_guvenli"]["t2v"] == 107
    assert veri["katmanlar"]["orta_guvenli"]["i2v"] == 90
    assert veri["katmanlar"]["orta_guvenli"]["olcum_modu"] == "guvenli"
    assert veri["katmanlar"]["orta"]["t2v"] == 73
    assert veri["katmanlar"]["orta"]["kanit"] == "olculdu"
    assert veri["katmanlar"]["orta"]["olcum_modu"] == "standart"
    assert len(veri["olcumler"]) == 2


# === Madde 2: --guvenli-mod (cekim + --olcum) ===


def test_olcum_varsayilan_ve_guvenli_mod_sd_cli_argv_ve_ayri_anahtar(tmp_path, monkeypatch):
    film = _mini_film(tmp_path)
    argv_log_std = tmp_path / "argv_std.jsonl"
    argv_log_guv = tmp_path / "argv_guv.jsonl"
    cikti = tmp_path / "h3-katman-olcum.json"

    # 1) Standart mod (--guvenli-mod YOK): TAM_METAL=1 bayraklari hic degismez
    sd_std = _sahte_sd_cli(tmp_path, basarili_ust_sinir=73, argv_log=argv_log_std)
    _olcum_ortam_hazirla(tmp_path, monkeypatch, sd_cli=sd_std)
    monkeypatch.setattr(
        sys,
        "argv",
        ["cekim_kuyrugu.py", str(film), "--olcum", "--katman", "orta", "--kare", "73", "--cikti", str(cikti)],
    )
    ck.main()

    std_args = json.loads(argv_log_std.read_text(encoding="utf-8").splitlines()[0])
    assert "--flash-attn" in std_args and std_args[std_args.index("--flash-attn") + 1] == "on"
    assert "--auto-fit" in std_args and std_args[std_args.index("--auto-fit") + 1] == "on"
    assert "minimax_h3_attn_chunk_budget=0.5" in std_args
    assert "--offload-to-cpu" not in std_args
    assert "--backend" not in std_args
    assert "-t" not in std_args

    # 2) Guvenli mod (--guvenli-mod VAR): TAM_METAL=0 bayraklari + ayri "orta_guvenli" anahtari
    sd_guv = _sahte_sd_cli(tmp_path, basarili_ust_sinir=90, argv_log=argv_log_guv)
    _olcum_ortam_hazirla(tmp_path, monkeypatch, sd_cli=sd_guv)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "cekim_kuyrugu.py",
            str(film),
            "--olcum",
            "--katman",
            "orta",
            "--guvenli-mod",
            "--kare",
            "73,90,107",
            "--cikti",
            str(cikti),
        ],
    )
    ck.main()

    guv_lines = [json.loads(s) for s in argv_log_guv.read_text(encoding="utf-8").splitlines() if s.strip()]
    assert len(guv_lines) == 3
    for gargs in guv_lines:
        assert "-t" in gargs and gargs[gargs.index("-t") + 1] == "8"
        assert "--flash-attn" in gargs and gargs[gargs.index("--flash-attn") + 1] == "off,diffusion=on"
        assert "--offload-to-cpu" in gargs
        assert "--backend" in gargs and gargs[gargs.index("--backend") + 1] == "te=cpu"
        assert "minimax_h3_attn_chunk_budget=0.03" in gargs
        assert "--mmap" in gargs
        assert "--auto-fit" not in gargs

    veri = json.loads(cikti.read_text(encoding="utf-8"))
    # Standart "orta" korunmus olmali
    assert veri["katmanlar"]["orta"]["t2v"] == 73
    assert veri["katmanlar"]["orta"]["kanit"] == "olculdu"
    assert veri["katmanlar"]["orta"]["olcum_modu"] == "standart"
    # Guvenli mod ayri "orta_guvenli" anahtarinda olmali
    assert veri["katmanlar"]["orta_guvenli"]["t2v"] == 90
    assert veri["katmanlar"]["orta_guvenli"]["kanit"] == "olculdu"
    assert veri["katmanlar"]["orta_guvenli"]["olcum_modu"] == "guvenli"
    assert veri["katmanlar"]["orta_guvenli"]["budget"] == "0.03"

    # katman_tablosu her iki modu da acikca dondurmeli
    tablo_std = ck.katman_tablosu(olcum_yolu=cikti, api_bicimi=True)
    assert tablo_std["orta"]["t2v"] == 73
    assert tablo_std["orta"]["olcum_modu"] == "standart"

    tablo_guv = ck.katman_tablosu(olcum_yolu=cikti, api_bicimi=True, guvenli_mod=True)
    assert tablo_guv["orta"]["t2v"] == 90
    assert tablo_guv["orta"]["kanit"] == "olculdu"
    assert tablo_guv["orta"]["olcum_modu"] == "guvenli"


def test_cekim_normal_hatta_guvenli_mod_bayraklari_ve_varsayilan_korunur(tmp_path, monkeypatch):
    film = _mini_film(tmp_path, shot_duration=2.33)
    argv_log = tmp_path / "cekim_argv.jsonl"
    sd_cli = _sahte_sd_cli(tmp_path, basarili_ust_sinir=209, argv_log=argv_log)
    _olcum_ortam_hazirla(tmp_path, monkeypatch, sd_cli=sd_cli)
    monkeypatch.setattr(ck, "kapi_olc", lambda raw, kare: ("GECTI", "1.10", "0.50", ""))
    monkeypatch.setattr(_kapi, "storyboard_sorunu_kipe_gore", lambda f: ("", ""))
    monkeypatch.setattr(_kapi, "niyet_sorunu", lambda f, s: "")
    monkeypatch.setattr(_kapi, "bitis_karesi_sorunu", lambda f, s: "")
    monkeypatch.setattr(_kapi, "keyframe_sorunu_kademeli", lambda f, s: ("", ""))
    monkeypatch.setattr(ck, "diyalog_kapisi", lambda *a, **k: None)

    gercek_run = ck.subprocess.run

    def _sahte_ffmpeg(cmd, *args, **kwargs):
        if isinstance(cmd, (list, tuple)) and cmd and cmd[0] == "ffmpeg":
            out_p = Path(cmd[-1])
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"0" * 64)
            return type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})()
        return gercek_run(cmd, *args, **kwargs)

    monkeypatch.setattr(ck.subprocess, "run", _sahte_ffmpeg)

    # 1) --guvenli-mod ile cekim
    monkeypatch.setattr(
        sys,
        "argv",
        ["cekim_kuyrugu.py", str(film), "--katman", "orta", "--guvenli-mod", "--seed", "101", "--yeniden-dene", "0"],
    )
    ck.main()

    # 2) Varsayilan mod (guvenli-mod YOK) ile cekim
    monkeypatch.setattr(
        sys,
        "argv",
        ["cekim_kuyrugu.py", str(film), "--katman", "orta", "--seed", "102", "--yeniden-dene", "0"],
    )
    ck.main()

    cagrilar = [json.loads(s) for s in argv_log.read_text(encoding="utf-8").splitlines() if s.strip()]
    assert len(cagrilar) == 2

    guv_args, std_args = cagrilar[0], cagrilar[1]
    assert "-t" in guv_args and guv_args[guv_args.index("-t") + 1] == "8"
    assert "--flash-attn" in guv_args and guv_args[guv_args.index("--flash-attn") + 1] == "off,diffusion=on"
    assert "--offload-to-cpu" in guv_args
    assert "--backend" in guv_args and guv_args[guv_args.index("--backend") + 1] == "te=cpu"
    assert "minimax_h3_attn_chunk_budget=0.03" in guv_args
    assert "--auto-fit" not in guv_args

    assert "--flash-attn" in std_args and std_args[std_args.index("--flash-attn") + 1] == "on"
    assert "--auto-fit" in std_args and std_args[std_args.index("--auto-fit") + 1] == "on"
    assert "minimax_h3_attn_chunk_budget=0.5" in std_args
    assert "--offload-to-cpu" not in std_args
    assert "--backend" not in std_args
    assert "-t" not in std_args


# === Madde 3: Olcumde her kareden once bellek kapisi ===


def test_olcum_her_kareden_once_swap_kapisi_ikinci_kareyi_calistirmaz(tmp_path, monkeypatch):
    film = _mini_film(tmp_path)
    argv_log = tmp_path / "swap_argv.jsonl"
    sd_cli = _sahte_sd_cli(tmp_path, basarili_ust_sinir=209, argv_log=argv_log)
    _olcum_ortam_hazirla(tmp_path, monkeypatch, sd_cli=sd_cli)
    cikti = tmp_path / "h3-katman-olcum.json"

    sd_cagri = {"n": 0}
    gercek_sd = ck.sd_cli_calistir

    def _sd_sar(cmd, logf, **kw):
        sd_cagri["n"] += 1
        return gercek_sd(cmd, logf, **kw)

    monkeypatch.setattr(ck, "sd_cli_calistir", _sd_sar)

    # Ilk kare tamamlaninca sistemde yuksek swap olussun -> 2. kare oncesi kapi durdurmali
    def _bellek_durumu():
        if sd_cagri["n"] >= 1:
            return {
                "available_gb": 20.0,
                "wired_gb": 14.0,
                "compressed_gb": 4.0,
                "swap_used_gb": 9.8,
                "swap_total_gb": 12.0,
                "measured": True,
            }
        return _saglikli_bellek()

    monkeypatch.setattr(ck, "sistem_bellek_durumu", _bellek_durumu)
    monkeypatch.setattr(
        sys,
        "argv",
        ["cekim_kuyrugu.py", str(film), "--olcum", "--katman", "orta", "--kare", "73,90,107", "--cikti", str(cikti)],
    )
    ck.main()

    # sd-cli yalniz 1. kare (73) icin cagrilmis olmali; 90 ve 107 HIC cagrilmamali
    assert sd_cagri["n"] == 1
    cagrilar = [json.loads(s) for s in argv_log.read_text(encoding="utf-8").splitlines() if s.strip()]
    assert len(cagrilar) == 1
    assert cagrilar[0][cagrilar[0].index("--video-frames") + 1] == "73"

    veri = json.loads(cikti.read_text(encoding="utf-8"))
    assert len(veri["olcumler"]) == 2
    assert veri["olcumler"][0]["kare"] == 73
    assert veri["olcumler"][0]["basarili"] is True
    assert veri["olcumler"][1]["kare"] == 90
    assert veri["olcumler"][1]["basarili"] is False
    assert "bellek siniri" in veri["olcumler"][1]["neden"].lower()
    assert "bellek siniri" in veri["olcumler"][1]["hata"].lower()
    assert veri["katmanlar"]["orta"]["t2v"] == 73
    assert veri["katmanlar"]["orta"]["kanit"] == "olculdu"


def test_olcum_wired_sikistirici_kapisi_ikinci_kareyi_durdurur(tmp_path, monkeypatch):
    film = _mini_film(tmp_path)
    sd_cli = _sahte_sd_cli(tmp_path, basarili_ust_sinir=209)
    _olcum_ortam_hazirla(tmp_path, monkeypatch, sd_cli=sd_cli)
    cikti = tmp_path / "h3-katman-olcum.json"

    sd_cagri = {"n": 0}
    gercek_sd = ck.sd_cli_calistir

    def _sd_sar(cmd, logf, **kw):
        sd_cagri["n"] += 1
        return gercek_sd(cmd, logf, **kw)

    monkeypatch.setattr(ck, "sd_cli_calistir", _sd_sar)

    def _bellek_durumu():
        if sd_cagri["n"] >= 1:
            return {
                "available_gb": 16.0,
                "wired_gb": 18.5,
                "compressed_gb": 5.5,
                "swap_used_gb": 1.0,
                "swap_total_gb": 4.0,
                "measured": True,
            }
        return _saglikli_bellek()

    monkeypatch.setattr(ck, "sistem_bellek_durumu", _bellek_durumu)
    monkeypatch.setattr(
        sys,
        "argv",
        ["cekim_kuyrugu.py", str(film), "--olcum", "--katman", "orta", "--kare", "73,90,107", "--cikti", str(cikti)],
    )
    ck.main()

    assert sd_cagri["n"] == 1
    veri = json.loads(cikti.read_text(encoding="utf-8"))
    assert len(veri["olcumler"]) == 2
    assert veri["olcumler"][1]["kare"] == 90
    assert veri["olcumler"][1]["basarili"] is False
    assert "bellek siniri" in veri["olcumler"][1]["neden"].lower()


def test_olcum_ilk_kare_bellek_sinirindaysa_sd_cli_hic_cagrilmaz_ve_kayit_yazilir(tmp_path, monkeypatch):
    film = _mini_film(tmp_path)
    sd_cli = _sahte_sd_cli(tmp_path, basarili_ust_sinir=209)
    _olcum_ortam_hazirla(tmp_path, monkeypatch, sd_cli=sd_cli)
    cikti = tmp_path / "h3-katman-olcum.json"

    monkeypatch.setattr(
        ck,
        "sd_cli_calistir",
        lambda *a, **k: (_ for _ in ()).throw(AssertionError("sd-cli hic cagrilmamali")),
    )
    monkeypatch.setattr(
        ck,
        "sistem_bellek_durumu",
        lambda: {
            "available_gb": 18.0,
            "wired_gb": 12.0,
            "compressed_gb": 3.0,
            "swap_used_gb": 10.2,
            "swap_total_gb": 12.0,
            "measured": True,
        },
    )
    monkeypatch.setattr(
        sys,
        "argv",
        ["cekim_kuyrugu.py", str(film), "--olcum", "--katman", "orta", "--kare", "73,90", "--cikti", str(cikti)],
    )
    with pytest.raises(SystemExit) as exc:
        ck.main()
    assert exc.value.code == 1
    assert cikti.is_file()
    veri = json.loads(cikti.read_text(encoding="utf-8"))
    assert len(veri["olcumler"]) == 1
    assert veri["olcumler"][0]["kare"] == 73
    assert veri["olcumler"][0]["basarili"] is False
    assert "bellek siniri" in veri["olcumler"][0]["neden"].lower()


def test_katman_tablosu_taslak_ve_kilit_guvenli_anahtarlarini_ayri_okur(tmp_path):
    olcum = tmp_path / "h3-katman-olcum.json"
    olcum.write_text(
        json.dumps({
            "surum": 1,
            "katmanlar": {
                "taslak_guvenli": {"w": 640, "h": 384, "t2v": 192, "i2v": 175, "kanit": "olculdu", "olcum_modu": "guvenli"},
                "kilit_guvenli": {"w": 1344, "h": 768, "t2v": 73, "i2v": 73, "kanit": "olculdu", "olcum_modu": "guvenli"},
            },
        }),
        encoding="utf-8",
    )
    std = ck.katman_tablosu(olcum_yolu=olcum, api_bicimi=True, guvenli_mod=False)
    guv = ck.katman_tablosu(olcum_yolu=olcum, api_bicimi=True, guvenli_mod=True)
    assert std["taslak"]["t2v"] == 209
    assert std["taslak"]["olcum_modu"] == "standart"
    assert std["kilit"]["t2v"] == 56
    assert guv["taslak"]["t2v"] == 192
    assert guv["taslak"]["kanit"] == "olculdu"
    assert guv["taslak"]["olcum_modu"] == "guvenli"
    assert guv["kilit"]["t2v"] == 73
    assert guv["kilit"]["kanit"] == "olculdu"
    assert guv["kilit"]["olcum_modu"] == "guvenli"
    assert guv["orta"]["kanit"] == "olculmedi"
    assert guv["orta"]["olcum_modu"] == "guvenli"


def test_sinema_py_cekim_olcum_guvenli_mod_dry_run(tmp_path):
    import subprocess
    film = _mini_film(tmp_path)
    cikti = tmp_path / "olcum_guv_cli.json"
    sinema_py = SCRIPTS / "sinema.py"
    r = subprocess.run(
        [
            sys.executable, str(sinema_py), "cekim", str(film),
            "--olcum", "--katman", "orta", "--guvenli-mod", "--kare", "73,90",
            "--cikti", str(cikti), "--dry-run",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r.returncode == 0, r.stderr
    assert "orta_guvenli" in r.stdout
    assert "guvenli" in r.stdout
    assert "73, 90" in r.stdout
    assert not cikti.exists()
