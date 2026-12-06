"""Unit tests for skills/sinema-studyo/scripts/kod.py and `sinema.py kod`."""
import csv
import json
import subprocess
import sys
from pathlib import Path
from unittest import mock

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import kod  # noqa: E402


def _make_film(tmp_path: Path, shots=None) -> Path:
    film = tmp_path / "deneme-film"
    (film / "03_previz").mkdir(parents=True, exist_ok=True)
    if shots is None:
        shots = [
            {
                "id": "sc01_sh01",
                "scene": 1,
                "engine": "kod",
                "purpose": "01. Teknik Pafta Acilisi",
                "duration_s": 4.0,
                "niyet": {
                    "soz": "Koyu grafit pafta (#0F1115) uzerinde teknik mavi (#38BDF8) 3B IFC kesiti.",
                    "asil_an": "Kesit ayrismasi",
                },
            },
            {
                "id": "sc01_sh02",
                "scene": 1,
                "engine": "h3",
                "purpose": "02. H3 Sahnesi",
                "duration_s": 3.0,
            },
        ]
    sl = {"film": "deneme-film", "fps": 24, "territory": ["TR"], "shots": shots}
    (film / "03_previz" / "shotlist.json").write_text(json.dumps(sl, ensure_ascii=False, indent=2), encoding="utf-8")
    (film / "continuity.json").write_text(json.dumps({"grade_lock": "dark graphite #0F1115"}, indent=2), encoding="utf-8")
    return film


def test_sinema_kod_help():
    sinema_py = SCRIPTS_DIR / "sinema.py"
    r = subprocess.run([sys.executable, str(sinema_py), "kod", "--help"], capture_output=True, text=True)
    assert r.returncode == 0
    assert "--plan" in r.stdout
    assert "--dry-run" in r.stdout
    assert "--sablon" in r.stdout
    assert "--json" in r.stdout


@pytest.mark.parametrize("sablon", ["pafta", "baslik", "veri", "jenerik"])
def test_html_uret_templates_contract(sablon):
    shot = {
        "id": "sc01_sh01",
        "scene": 1,
        "purpose": "01. Veri Ayrışımı",
        "duration_s": 3.5,
        "niyet": {"soz": "Koyu grafit (#10141C) ve parlak turkuaz (#22D3EE) teknik pafta."},
    }
    html = kod.html_uret(shot, "bimmetraj", sablon, 1920, 1080, 24)
    assert "window.READY" in html
    assert "window.captureFrame" in html
    assert "01. Veri Ayrışımı" in html
    assert "#10141C" in html
    assert "#22D3EE" in html
    assert '"frames": 84' in html
    assert '"fps": 24' in html
    assert "http://" not in html and "https://" not in html


def test_dry_run_json_no_writes(tmp_path, monkeypatch, capsys):
    film = _make_film(tmp_path)
    fake_cap = tmp_path / "capture.mjs"
    fake_cap.write_text("// fake", encoding="utf-8")
    monkeypatch.setenv("CINECODE_CAPTURE", str(fake_cap))

    rc = kod.calistir([str(film), "--dry-run", "--json", "--sablon", "veri", "--size", "1920x1080", "--fps", "24"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["durum"] == "dry-run"
    assert out["dry_run"] is True
    assert out["capture_bulundu"] is True
    assert len(out["planlar"]) == 1
    p = out["planlar"][0]
    assert p["shot_id"] == "sc01_sh01"
    assert p["take"] == "sc01_sh01__kod__s1"
    assert p["sablon"] == "veri"
    assert p["kaynak"] == "sablon"
    assert p["kare"] == 96
    assert p["cikti_mp4"] == "04_cekim/takes/sc01_sh01__kod__s1.mp4"
    # Dry-run must not write HTML or takes
    assert not (film / "03_previz" / "kod").exists()
    assert not (film / "04_cekim").exists()


def test_empty_kod_shots_returns_zero(tmp_path, capsys):
    film = _make_film(
        tmp_path,
        shots=[{"id": "sc01_sh01", "scene": 1, "engine": "h3", "purpose": "Only H3", "duration_s": 3.0}],
    )
    rc = kod.calistir([str(film), "--dry-run", "--json"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["durum"] == "bos"
    assert out["planlar"] == []


def test_missing_capture_mjs_graceful(tmp_path, monkeypatch, capsys):
    film = _make_film(tmp_path)
    monkeypatch.setenv("CINECODE_CAPTURE", str(tmp_path / "yok_capture.mjs"))

    rc = kod.calistir([str(film), "--json"])
    assert rc == 2
    out = json.loads(capsys.readouterr().out)
    assert out["durum"] == "eksik_arac"
    assert out["capture_bulundu"] is False
    assert any("capture.mjs" in u for u in out["uyarilar"])


def test_render_and_take_log_recording(tmp_path, monkeypatch, capsys):
    film = _make_film(tmp_path)
    fake_cap = tmp_path / "capture.mjs"
    fake_cap.write_text("// fake", encoding="utf-8")
    monkeypatch.setenv("CINECODE_CAPTURE", str(fake_cap))
    monkeypatch.setattr(kod, "node_bul", lambda: "/usr/local/bin/node")

    calls = []

    def fake_run(cmd, capture_output=True, text=True, check=False):
        calls.append(cmd)
        if "--video" in cmd:
            out_mp4 = Path(cmd[cmd.index("--video") + 1])
            out_mp4.parent.mkdir(parents=True, exist_ok=True)
            out_mp4.write_bytes(b"\x00\x00\x00\x18ftypmp42")
        elif cmd and cmd[0] == "ffmpeg":
            Path(cmd[-1]).write_bytes(b"\xff\xd8\xff\xd9")
        return mock.Mock(returncode=0, stdout="ok", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)

    # Also test --plan selecting an engine="h3" shot explicitly
    rc = kod.calistir([str(film), "--plan", "sc01_sh02", "--sablon", "baslik", "--json"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["durum"] == "tamam"
    assert len(out["planlar"]) == 1
    p = out["planlar"][0]
    assert p["shot_id"] == "sc01_sh02"
    assert p["take"] == "sc01_sh02__kod__s1"
    assert p["durum"] == "tamam"
    assert (film / "03_previz" / "kod" / "_oto_sc01_sh02.html").exists()
    assert (film / "04_cekim" / "takes" / "sc01_sh02__kod__s1.mp4").exists()

    log_path = film / "04_cekim" / "take-log.csv"
    assert log_path.exists()
    with log_path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 1
    row = rows[0]
    assert row["shot"] == "sc01_sh02"
    assert row["katman"] == "kod"
    assert row["genislik"] == "1920"
    assert row["yukseklik"] == "1080"
    assert row["kare"] == "72"
    assert row["take"] == "sc01_sh02__kod__s1"
    assert row["kapi"] == "GECTI"
    assert "motor=kod" in row["not"]

    # Second render increments to s2 without overwriting s1
    rc2 = kod.calistir([str(film), "--plan", "sc01_sh02", "--json"])
    assert rc2 == 0
    out2 = json.loads(capsys.readouterr().out)
    assert out2["planlar"][0]["take"] == "sc01_sh02__kod__s2"
    assert (film / "04_cekim" / "takes" / "sc01_sh02__kod__s2.mp4").exists()


def test_custom_html_preferred_over_template(tmp_path, monkeypatch, capsys):
    film = _make_film(tmp_path)
    kod_dir = film / "03_previz" / "kod"
    kod_dir.mkdir(parents=True, exist_ok=True)
    custom = kod_dir / "sc01_sh01.html"
    custom.write_text("<html><script>window.READY=Promise.resolve({frames:24,fps:24,width:1920,height:1080});</script></html>", encoding="utf-8")
    fake_cap = tmp_path / "capture.mjs"
    fake_cap.write_text("// fake", encoding="utf-8")
    monkeypatch.setenv("CINECODE_CAPTURE", str(fake_cap))

    rc = kod.calistir([str(film), "--dry-run", "--json"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["planlar"][0]["kaynak"] == "ozel"
    assert out["planlar"][0]["html"] == "03_previz/kod/sc01_sh01.html"


def test_invalid_size_and_unknown_plan(tmp_path):
    film = _make_film(tmp_path)
    assert kod.calistir([str(film), "--size", "badsize"]) == 2
    assert kod.calistir([str(film), "--size", "1921x1080"]) == 2
    assert kod.calistir([str(film), "--plan", "nonexistent"]) == 2


def test_overlay_mode_html_and_render(tmp_path, monkeypatch, capsys):
    film = _make_film(tmp_path)
    fake_cap = tmp_path / "capture.mjs"
    fake_cap.write_text("// fake", encoding="utf-8")
    monkeypatch.setenv("CINECODE_CAPTURE", str(fake_cap))
    monkeypatch.setattr(kod, "node_bul", lambda: "/usr/local/bin/node")

    # Generated overlay HTML uses transparent canvas (overlay: true + clearRect)
    shot = {"id": "sc01_sh01", "scene": 1, "purpose": "Overlay", "duration_s": 2.0}
    ov_html = kod.html_uret(shot, "deneme", "pafta", 1920, 1080, 24, overlay=True)
    assert '"overlay": true' in ov_html
    assert "ctx.clearRect(0, 0, W, H)" in ov_html
    assert "alpha: IS_OVERLAY" in ov_html

    # Dry-run overlay plans --out 03_previz/kod/overlays/<shot_id> --format png --fresh
    rc_dry = kod.calistir([str(film), "--plan", "sc01_sh01", "--overlay", "--dry-run", "--json"])
    assert rc_dry == 0
    out_dry = json.loads(capsys.readouterr().out)
    assert out_dry["overlay"] is True
    p = out_dry["planlar"][0]
    assert p["overlay"] is True
    assert p["cikti_klasor"] == "03_previz/kod/overlays/sc01_sh01"
    assert "--out" in p["komut"]
    assert "--format" in p["komut"] and "png" in p["komut"]
    assert "--fresh" in p["komut"]

    # Mocked overlay render writes PNGs into 03_previz/kod/overlays/<shot_id>/ without touching take-log.csv
    def fake_run(cmd, capture_output=True, text=True, check=False):
        out_dir = Path(cmd[cmd.index("--out") + 1])
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "000000.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        (out_dir / "000001.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        return mock.Mock(returncode=0, stdout="ok", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    rc = kod.calistir([str(film), "--plan", "sc01_sh01", "--overlay", "--json"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["durum"] == "tamam"
    assert out["planlar"][0]["kare_uretilen"] == 2
    assert (film / "03_previz" / "kod" / "overlays" / "sc01_sh01" / "000000.png").exists()
    assert not (film / "04_cekim" / "take-log.csv").exists()


def test_sd_cli_calistir_streams_progress_and_saves_log(tmp_path):
    import io
    import cekim_kuyrugu as ck

    logf = tmp_path / "take.log"
    hb_bayrak = tmp_path / "hb.ok"

    class _SinyalBuf(io.StringIO):
        def write(self, s):
            if "calisiyor..." in s and not hb_bayrak.exists():
                hb_bayrak.write_text("1", encoding="utf-8")
            return super().write(s)

    buf = _SinyalBuf()
    py_code = (
        "import os, sys, time\n"
        f"bayrak = {str(hb_bayrak)!r}\n"
        "print('model init ok', flush=True)\n"
        "sys.stdout.write('sampling step 1/6 16%\\r'); sys.stdout.flush()\n"
        "sys.stdout.write('sampling step 6/6 100%\\n'); sys.stdout.flush()\n"
        "son = time.monotonic() + 2.0\n"
        "while not os.path.exists(bayrak) and time.monotonic() < son:\n"
        "    time.sleep(0.02)\n"
        "print('done', flush=True)\n"
    )
    rc = ck.sd_cli_calistir([sys.executable, "-c", py_code], logf, heartbeat_s=0.08, out_stream=buf)
    assert rc == 0
    streamed = buf.getvalue()
    assert "sampling step 1/6 16%" in streamed
    assert "sampling step 6/6 100%" in streamed
    assert "calisiyor..." in streamed
    saved = logf.read_text(encoding="utf-8")
    assert "model init ok" in saved
    assert "sampling step 6/6 100%" in saved
    assert "done" in saved


def test_beats_yukle_valid_missing_and_corrupt(tmp_path):
    film = tmp_path / "f"
    film.mkdir()
    assert kod.beats_yukle(film) == {"bpm": None, "beats": []}

    muzik = film / "02_muzik"
    muzik.mkdir()
    (muzik / "beats.json").write_text("{bozuk", encoding="utf-8")
    assert kod.beats_yukle(film) == {"bpm": None, "beats": []}

    (muzik / "beats.json").write_text(json.dumps({"bpm": 120.5, "beats": [0.5, 1.0, 1.5]}), encoding="utf-8")
    assert kod.beats_yukle(film) == {"bpm": 120.5, "beats": [0.5, 1.0, 1.5]}


def test_html_uret_injects_beats_into_cfg(tmp_path):
    film = tmp_path / "f"
    (film / "02_muzik").mkdir(parents=True)
    (film / "02_muzik" / "beats.json").write_text(json.dumps({"bpm": 110, "beats": [0.25, 0.8]}), encoding="utf-8")
    html = kod.html_uret({"id": "sh01", "duration_s": 2.0}, "Demo", "pafta", 1280, 720, 24, film_dir=film)
    assert '"beats": [0.25, 0.8]' in html
    assert '"bpm": 110' in html


def test_kod_cmd_workers_2d_vs_3d_default_and_verify(tmp_path, capsys):
    film = tmp_path / "f"
    (film / "03_previz").mkdir(parents=True)
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({
        "shots": [
            {"id": "sh01", "engine": "kod", "kod_sablon": "pafta", "duration_s": 2.0},
            {"id": "sh02", "engine": "kod", "kod_sablon": "mimari", "duration_s": 2.0},
        ]
    }), encoding="utf-8")
    rc = kod.calistir([str(film), "--dry-run", "--json", "--verify"])
    assert rc == 0
    rapor = json.loads(capsys.readouterr().out)
    p1 = next(p for p in rapor["planlar"] if p["shot_id"] == "sh01")
    p2 = next(p for p in rapor["planlar"] if p["shot_id"] == "sh02")
    assert "--workers" in p1["komut"] and p1["komut"][p1["komut"].index("--workers") + 1] == "2"
    assert "--workers" in p2["komut"] and p2["komut"][p2["komut"].index("--workers") + 1] == "1"
    assert "--verify" in p1["komut"] and "--verify" in p2["komut"]

    rc2 = kod.calistir([str(film), "--plan", "sh02", "--dry-run", "--json", "--workers", "4"])
    assert rc2 == 0
    rapor2 = json.loads(capsys.readouterr().out)
    k2 = rapor2["planlar"][0]["komut"]
    assert k2[k2.index("--workers") + 1] == "4"


def test_veri_sablon_uses_shot_data_without_hardcoded_bim():
    shot = {
        "id": "sh01",
        "duration_s": 3.0,
        "veri": [
            {"etiket": "GELIR", "deger": 0.75, "birim": "%75"},
            {"etiket": "MALIYET", "deger": 0.42},
        ],
    }
    html = kod.html_uret(shot, "Demo", "veri", 1280, 720, 24)
    assert "GELIR" in html and "MALIYET" in html
    assert "IFC KESIT" not in html and "METRAJ POZ" not in html


def test_html_uret_has_spring_and_beat_pulse_without_dead_gsap():
    html = kod.html_uret({"id": "sh01", "duration_s": 2.0}, "Demo", "pafta", 1280, 720, 24)
    assert "springProgress" in html and "beatPulse" in html
    assert "new Function(atob(" not in html
    assert "http://" not in html and "https://" not in html


def test_calistir_wires_hevc10_and_gorsel_dogrula_at_runtime(tmp_path, monkeypatch, capsys):
    film = tmp_path / "f"
    (film / "03_previz").mkdir(parents=True)
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({"shots": [{"id": "sh01", "engine": "kod", "kod_sablon": "pafta", "duration_s": 1.0}]}),
        encoding="utf-8",
    )
    monkeypatch.setattr(kod, "capture_bul", lambda: Path("/fake/capture.mjs"))
    monkeypatch.setattr(kod, "node_bul", lambda: "/fake/node")
    monkeypatch.setattr(kod, "pafta_uret", lambda *a, **k: None)
    monkeypatch.setattr(kod.ck, "take_log_yaz", lambda *a, **k: None)

    ffmpeg_calls = []

    def fake_run(cmd, **_kw):
        class _R:
            returncode = 0
            stdout = ""
            stderr = ""
        if "--video" in cmd:
            Path(cmd[cmd.index("--video") + 1]).write_bytes(b"h264")
        elif "libx265" in cmd:
            ffmpeg_calls.append(cmd)
            Path(cmd[-1]).write_bytes(b"hevc10")
        return _R()

    qa_calls = []
    monkeypatch.setattr(kod.subprocess, "run", fake_run)
    monkeypatch.setattr(kod._kod_dogrula, "video_dogrula", lambda p, beklenen_boyut=None: (qa_calls.append((p, beklenen_boyut)) or {"ok": True, "kare_sayisi": 24, "hatalar": [], "metrikler": {}}))

    rc = kod.calistir([str(film), "--json", "--codec", "hevc10", "--gorsel-dogrula"])
    assert rc == 0
    rapor = json.loads(capsys.readouterr().out)
    assert len(ffmpeg_calls) == 1
    assert len(qa_calls) == 1
    assert rapor["planlar"][0]["gorsel_qa"]["ok"] is True


def test_html_uret_contains_postmessage_seek_listener():
    html = kod.html_uret({"id": "sh01", "duration_s": 2.0}, "Demo", "pafta", 1280, 720, 24)
    assert "addEventListener('message'" in html
    assert "e.data.type === 'seek'" in html


def test_veri_tur_variants_and_invalid_fallback():
    for tur in ("bar", "cizgi", "kpi", "zaman"):
        html = kod.html_uret(
            {"id": "sh01", "duration_s": 3.0, "veri_tur": tur, "veri": [{"etiket": "Q1", "deger": 0.6, "birim": "60M"}]},
            "Demo", "veri", 1280, 720, 24,
        )
        assert f'"veri_tur": "{tur}"' in html
    html_bad = kod.html_uret({"id": "sh01", "duration_s": 3.0, "veri_tur": "gecersiz"}, "Demo", "veri", 1280, 720, 24)
    assert '"veri_tur": "bar"' in html_bad
    assert "drawVeriCizgi" in html_bad and "drawVeriKpi" in html_bad and "drawVeriZaman" in html_bad


def test_codec_ffmpeg_args_hevc10_and_prores4444_and_invalid(tmp_path):
    src = tmp_path / "in.mp4"
    out_hevc = tmp_path / "out_10bit.mp4"
    cmd_hevc = kod.codec_ffmpeg_args("hevc10", src, out_hevc, 24)
    assert "libx265" in cmd_hevc and "yuv420p10le" in cmd_hevc and "hvc1" in cmd_hevc
    assert "bt709" in cmd_hevc

    png_pat = tmp_path / "%06d.png"
    out_mov = tmp_path / "out_alpha.mov"
    cmd_pr = kod.codec_ffmpeg_args("prores4444", png_pat, out_mov, 24)
    assert "prores_ks" in cmd_pr and "yuva444p10le" in cmd_pr and "-profile:v" in cmd_pr

    with pytest.raises(ValueError):
        kod.codec_ffmpeg_args("vp9_bilinmeyen", src, out_hevc, 24)


def test_kod_cli_accepts_codec_flag_in_dry_run(tmp_path, capsys):
    film = tmp_path / "f"
    (film / "03_previz").mkdir(parents=True)
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({"shots": [{"id": "sh01", "engine": "kod", "kod_sablon": "pafta", "duration_s": 2.0}]}),
        encoding="utf-8",
    )
    rc = kod.calistir([str(film), "--dry-run", "--json", "--codec", "hevc10"])
    assert rc == 0
    rapor = json.loads(capsys.readouterr().out)
    assert rapor["codec"] == "hevc10"
    assert rapor["planlar"][0]["codec"] == "hevc10"
