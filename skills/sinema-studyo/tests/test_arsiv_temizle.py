"""Unit tests for `sinema.py arsiv boyut|temizle|sil`."""
import json
import os
import subprocess
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
SINEMA_PY = SCRIPTS_DIR / "sinema.py"


def _run_arsiv(args, env=None):
    full_env = dict(os.environ)
    if env:
        full_env.update(env)
    return subprocess.run(
        [sys.executable, str(SINEMA_PY), "arsiv", *args],
        capture_output=True,
        text=True,
        env=full_env,
    )


def _seed_project(tmp_path: Path, with_final=True) -> Path:
    film = tmp_path / "deneme-proje"
    files = {
        # Strictly preserved files/dirs
        "00_brief/brief.md": b"# Brief\n- Amac: test\n",
        "02_senaryo/sinopsis.md": b"# Sinopsis\n",
        "08_teslim/LICENSE_REPORT.md": b"# Lisans\n",
        "09_arsiv/eski_paket/manifest.json": b"{}",
        "continuity.json": b'{"characters": {}}',
        "STATE.md": b"# STATE: DENEME\n",
        "onaylar.json": b'{"hat_surumu": "2.9.0"}',
        # Preserved metadata under 06_ses and 04_cekim
        "06_ses/cue_sheet.json": b'{"cues": []}',
        "06_ses/muzik/qc.md": b"# QC\n",
        "06_ses/muzik/maket.mid": b"MThd",
        "04_cekim/take-log.csv": b"shot,take\n",
        "03_previz/shotlist.json": b'{"shots": []}',
        # Cleanable heavy intermediates
        "04_cekim/takes/sc01_sh01__taslak__s42.mp4": b"A" * 1000,
        "04_cekim/raw/sc01_sh01__taslak__s42.avi": b"B" * 2000,
        "04_cekim/sheets/sc01_sh01__taslak__s42.jpg": b"C" * 300,
        "03_previz/keyframes/sc01_sh01.png": b"D" * 400,
        "05_kurgu/export/rough.fcpxml": b"E" * 500,
        "06_ses/muzik/MX_tam.wav": b"F" * 600,
        "06_ses/vo/line1.mp3": b"G" * 200,
        "06_ses/stems/dx.flac": b"H" * 150,
        "_eski_v1/eski.bin": b"I" * 250,
        "03_previz/_eski_v2/old.png": b"J" * 100,
    }
    if with_final:
        files["08_teslim/masters/deneme_4k.mp4"] = b"Z" * 1500
    for rel, data in files.items():
        p = film / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    return film


def test_boyut_exact_sizes_and_final_detection(tmp_path):
    film = _seed_project(tmp_path, with_final=True)
    r = _run_arsiv(["boyut", str(film), "--json"])
    assert r.returncode == 0, r.stderr
    data = json.loads(r.stdout)

    assert data["film"] == "deneme-proje"
    assert data["final_var"] is True
    assert data["final_dosyalar"] == ["08_teslim/masters/deneme_4k.mp4"]
    # Cleanable sum: 1000+2000+300+400+500+600+200+150+250+100 = 5500
    assert data["temizlenebilir_bayt"] == 5500
    assert data["toplam_bayt"] == data["temizlenebilir_bayt"] + data["korunacak_bayt"]
    assert data["korunacak_bayt"] > 1500
    assert "04_cekim/takes" in data["temizlenecek_yollar"]
    assert "06_ses/muzik/MX_tam.wav" in data["temizlenecek_yollar"]
    assert "_eski_v1" in data["temizlenecek_yollar"]
    assert "03_previz/_eski_v2" in data["temizlenecek_yollar"]
    # Preserved paths must never be listed
    for kept in ("08_teslim", "09_arsiv", "00_brief", "02_senaryo", "continuity.json", "STATE.md", "onaylar.json", "06_ses/cue_sheet.json"):
        assert not any(y == kept or y.startswith(kept + "/") for y in data["temizlenecek_yollar"])


def test_boyut_no_final_video(tmp_path):
    film = _seed_project(tmp_path, with_final=False)
    r = _run_arsiv(["boyut", str(film), "--json"])
    assert r.returncode == 0
    data = json.loads(r.stdout)
    assert data["final_var"] is False
    assert data["final_dosyalar"] == []


def test_temizle_dry_run_makes_no_changes(tmp_path):
    film = _seed_project(tmp_path)
    trash = tmp_path / "trash"
    r = _run_arsiv(["temizle", str(film), "--dry-run", "--json"], env={"SINEMA_TRASH_DIR": str(trash)})
    assert r.returncode == 0
    data = json.loads(r.stdout)
    assert data["durum"] == "dry-run"
    assert data["dry_run"] is True
    assert data["temizlenen_bayt"] == 5500
    assert data["cop_yolu"] is None
    assert (film / "04_cekim/takes/sc01_sh01__taslak__s42.mp4").exists()
    assert not trash.exists()


def test_temizle_moves_to_trash_and_preserves_protected(tmp_path):
    film = _seed_project(tmp_path)
    trash = tmp_path / "trash"
    r = _run_arsiv(["temizle", str(film), "--json"], env={"SINEMA_TRASH_DIR": str(trash)})
    assert r.returncode == 0, r.stderr
    data = json.loads(r.stdout)

    assert data["durum"] == "tamam"
    assert data["kalici"] is False
    assert data["temizlenen_bayt"] == 5500
    assert data["cop_yolu"] is not None
    cop = Path(data["cop_yolu"])
    assert cop.is_dir()
    assert cop.parent == trash
    assert cop.name.startswith("deneme-proje_ara_")
    # Moved files exist in trash
    assert (cop / "04_cekim/takes/sc01_sh01__taslak__s42.mp4").exists()
    assert (cop / "06_ses/muzik/MX_tam.wav").exists()
    assert (cop / "_eski_v1/eski.bin").exists()
    # Removed from project
    assert not (film / "04_cekim/takes").exists()
    assert not (film / "04_cekim/raw").exists()
    assert not (film / "06_ses/muzik/MX_tam.wav").exists()
    assert not (film / "_eski_v1").exists()
    # Strictly preserved
    for kept in (
        "08_teslim/masters/deneme_4k.mp4",
        "08_teslim/LICENSE_REPORT.md",
        "09_arsiv/eski_paket/manifest.json",
        "00_brief/brief.md",
        "02_senaryo/sinopsis.md",
        "continuity.json",
        "STATE.md",
        "onaylar.json",
        "06_ses/cue_sheet.json",
        "06_ses/muzik/qc.md",
        "06_ses/muzik/maket.mid",
        "04_cekim/take-log.csv",
    ):
        assert (film / kept).exists(), f"missing preserved path: {kept}"


def test_temizle_kalici_deletes_permanently(tmp_path):
    film = _seed_project(tmp_path)
    trash = tmp_path / "trash"
    r = _run_arsiv(["temizle", str(film), "--kalici", "--json"], env={"SINEMA_TRASH_DIR": str(trash)})
    assert r.returncode == 0
    data = json.loads(r.stdout)
    assert data["kalici"] is True
    assert data["cop_yolu"] is None
    assert not (film / "04_cekim/takes").exists()
    assert not trash.exists()
    assert (film / "08_teslim/masters/deneme_4k.mp4").exists()


def test_sil_requires_exact_slug_confirmation(tmp_path):
    film = _seed_project(tmp_path)
    r = _run_arsiv(["sil", str(film), "--onay", "yanlis-slug", "--json"])
    assert r.returncode == 2
    assert "onay" in r.stderr.lower()
    assert film.exists()


def test_sil_dry_run_and_trash_move(tmp_path):
    film = _seed_project(tmp_path)
    trash = tmp_path / "trash"

    r_dry = _run_arsiv(["sil", str(film), "--onay", "deneme-proje", "--dry-run", "--json"], env={"SINEMA_TRASH_DIR": str(trash)})
    assert r_dry.returncode == 0
    d_dry = json.loads(r_dry.stdout)
    assert d_dry["durum"] == "dry-run"
    assert film.exists()

    r = _run_arsiv(["sil", str(film), "--onay", "deneme-proje", "--json"], env={"SINEMA_TRASH_DIR": str(trash)})
    assert r.returncode == 0, r.stderr
    data = json.loads(r.stdout)
    assert data["durum"] == "tamam"
    assert data["kalici"] is False
    assert not film.exists()
    cop = Path(data["cop_yolu"])
    assert cop.is_dir()
    assert cop.parent == trash
    assert cop.name.startswith("deneme-proje_")
    assert (cop / "08_teslim/masters/deneme_4k.mp4").exists()


def test_sil_kalici_deletes_permanently(tmp_path):
    film = _seed_project(tmp_path)
    trash = tmp_path / "trash"
    r = _run_arsiv(["sil", str(film), "--onay", "deneme-proje", "--kalici", "--json"], env={"SINEMA_TRASH_DIR": str(trash)})
    assert r.returncode == 0
    data = json.loads(r.stdout)
    assert data["kalici"] is True
    assert data["cop_yolu"] is None
    assert not film.exists()
    assert not trash.exists()
