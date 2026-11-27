"""Tests for Kurgu overlay discovery (`overlay_shots`), `--katman-bindir`, and selected-take edit.json sync."""
import csv
import json
import shutil
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import master as master_route
from gui.backend.runner import JobRecord
from gui.backend.tests.film_root import ORDER_FILM, ROOT

client = TestClient(app)
BASE = f"/api/projects/{ORDER_FILM}"
FILM_DIR = ROOT / ORDER_FILM
OVERLAYS_DIR = FILM_DIR / "03_previz" / "kod" / "overlays"
EDIT_JSON = FILM_DIR / "05_kurgu" / "edit.json"
TAKE_LOG = FILM_DIR / "04_cekim" / "take-log.csv"


def test_edit_overview_discovers_full_and_short_overlay_shots():
    if OVERLAYS_DIR.exists():
        shutil.rmtree(OVERLAYS_DIR)

    # Initially empty
    r0 = client.get(f"{BASE}/edit")
    assert r0.status_code == 200
    assert r0.json()["overlay_shots"] == []

    # Create full-ID PNG sequence dir for sc01_sh01 and short-ID static PNG for sc01_sh02
    (OVERLAYS_DIR / "sc01_sh01").mkdir(parents=True, exist_ok=True)
    (OVERLAYS_DIR / "sc01_sh01" / "000001.png").write_bytes(b"png")
    (OVERLAYS_DIR / "sh02.png").write_bytes(b"png")

    try:
        r1 = client.get(f"{BASE}/edit")
        assert r1.status_code == 200
        assert r1.json()["overlay_shots"] == ["sc01_sh01", "sc01_sh02"]
    finally:
        shutil.rmtree(OVERLAYS_DIR, ignore_errors=True)


def test_rough_edit_forwards_katman_bindir_flag(monkeypatch):
    fake_job = JobRecord(
        job_id="kurgu123456",
        subcommand="kurgu",
        command_label="Kaba Kurgu",
        argv=["kurgu"],
        is_gpu=False,
        slug=ORDER_FILM,
    )
    mock_start = AsyncMock(return_value=fake_job)
    monkeypatch.setattr(master_route.runner, "start_job", mock_start)

    # Default (false): --katman-bindir omitted
    r_off = client.post(f"{BASE}/edit/rough", json={"render_yok": False})
    assert r_off.status_code == 200
    assert mock_start.call_args.args[0] == "kurgu"
    assert "--katman-bindir" not in mock_start.call_args.args[1]

    # Enabled (true): --katman-bindir appended
    r_on = client.post(f"{BASE}/edit/rough", json={"render_yok": False, "katman_bindir": True})
    assert r_on.status_code == 200
    assert mock_start.call_args.args[0] == "kurgu"
    assert "--katman-bindir" in mock_start.call_args.args[1]


def test_sync_edit_clips_from_selected_auto_and_force(monkeypatch):
    # Seed take-log.csv with SECILDI takes in reverse order of shotlist.json
    TAKE_LOG.parent.mkdir(parents=True, exist_ok=True)
    with TAKE_LOG.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["take", "shot", "katman", "karar"])
        w.writeheader()
        w.writerow({"take": "sc01_sh02__kod__s1", "shot": "sc01_sh02", "katman": "kod", "karar": "SECILDI"})
        w.writerow({"take": "sc01_sh01__taslak__s42", "shot": "sc01_sh01", "katman": "taslak", "karar": "SECILDI"})
        w.writerow({"take": "sc01_sh01__taslak__s99", "shot": "sc01_sh01", "katman": "taslak", "karar": "RED"})

    # Reset edit.json to empty klipler
    EDIT_JSON.parent.mkdir(parents=True, exist_ok=True)
    EDIT_JSON.write_text(json.dumps({"fps": 24, "klipler": []}, indent=2), encoding="utf-8")

    fake_job = JobRecord(
        job_id="kurgu999",
        subcommand="kurgu",
        command_label="Kaba Kurgu",
        argv=["kurgu"],
        is_gpu=False,
        slug=ORDER_FILM,
    )
    monkeypatch.setattr(master_route.runner, "start_job", AsyncMock(return_value=fake_job))

    # 1) POST /edit/rough auto-populates empty edit.json in shotlist.json order
    r = client.post(f"{BASE}/edit/rough", json={"render_yok": False})
    assert r.status_code == 200
    saved = json.loads(EDIT_JSON.read_text(encoding="utf-8"))
    assert saved["klipler"] == [
        {"shot": "sc01_sh01", "take": "04_cekim/takes/sc01_sh01__taslak__s42.mp4"},
        {"shot": "sc01_sh02", "take": "04_cekim/takes/sc01_sh02__kod__s1.mp4"},
    ]
    assert (EDIT_JSON.with_name("edit.json.bak")).exists()

    # 2) Manual edit is preserved on subsequent /edit/rough (force=False)
    manual = [{"shot": "sc01_sh01", "take": "04_cekim/takes/custom.mp4"}]
    EDIT_JSON.write_text(json.dumps({"fps": 24, "klipler": manual}), encoding="utf-8")
    assert client.post(f"{BASE}/edit/rough", json={"render_yok": False}).status_code == 200
    assert json.loads(EDIT_JSON.read_text(encoding="utf-8"))["klipler"] == manual

    # 3) Explicit POST /edit/sync-selected overwrites with force=True
    r_sync = client.post(f"{BASE}/edit/sync-selected")
    assert r_sync.status_code == 200
    assert r_sync.json()["synced"] is True
    assert r_sync.json()["clip_count"] == 2
    assert json.loads(EDIT_JSON.read_text(encoding="utf-8"))["klipler"][0]["take"] == "04_cekim/takes/sc01_sh01__taslak__s42.mp4"
