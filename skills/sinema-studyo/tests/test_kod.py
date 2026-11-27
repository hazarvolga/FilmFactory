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
