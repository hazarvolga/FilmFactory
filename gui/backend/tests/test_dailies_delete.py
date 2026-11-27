"""Tests for DELETE /api/projects/{slug}/dailies/{take_id} and POST /dailies/purge-rejected."""
import csv
from pathlib import Path

from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.tests.film_root import ORDER_FILM, ROOT

client = TestClient(app)
BASE = f"/api/projects/{ORDER_FILM}"
FILM_DIR = ROOT / ORDER_FILM
CEKIM_DIR = FILM_DIR / "04_cekim"
TAKES_DIR = CEKIM_DIR / "takes"
SHEETS_DIR = CEKIM_DIR / "sheets"
CSV_PATH = CEKIM_DIR / "take-log.csv"

FIELDS = [
    "take", "shot", "katman", "genislik", "yukseklik",
    "seed", "sure_sn", "kapi", "gurultu", "orta_akis", "karar", "not",
]


def _seed_takes(rows: list[dict[str, str]]) -> None:
    TAKES_DIR.mkdir(parents=True, exist_ok=True)
    SHEETS_DIR.mkdir(parents=True, exist_ok=True)
    with CSV_PATH.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for r in rows:
            row = {k: "" for k in FIELDS}
            row.update(r)
            w.writerow(row)
            (TAKES_DIR / f"{row['take']}.mp4").write_bytes(b"fake-mp4")
            (SHEETS_DIR / f"{row['take']}.jpg").write_bytes(b"fake-jpg")


def test_delete_single_take_moves_to_trash_and_updates_csv(tmp_path: Path, monkeypatch):
    trash = tmp_path / "trash"
    monkeypatch.setenv("SINEMA_TRASH_DIR", str(trash))

    _seed_takes([
        {"take": "sc01_sh01__taslak__s42", "shot": "sc01_sh01", "katman": "taslak", "karar": "SECILDI"},
        {"take": "sc01_sh01__taslak__s99", "shot": "sc01_sh01", "katman": "taslak", "karar": "YEDEK"},
    ])

    r = client.delete(f"{BASE}/dailies/sc01_sh01__taslak__s99")
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["deleted"] == "sc01_sh01__taslak__s99"
    assert body["dailies"]["total_takes"] == 1

    # Original files moved out of film folder into SINEMA_TRASH_DIR
    assert not (TAKES_DIR / "sc01_sh01__taslak__s99.mp4").exists()
    assert not (SHEETS_DIR / "sc01_sh01__taslak__s99.jpg").exists()
    assert (TAKES_DIR / "sc01_sh01__taslak__s42.mp4").exists()
    trash_dirs = list(trash.glob(f"{ORDER_FILM}_take_sc01_sh01__taslak__s99_*"))
    assert len(trash_dirs) == 1
    assert (trash_dirs[0] / "sc01_sh01__taslak__s99.mp4").exists()
    assert (trash_dirs[0] / "sc01_sh01__taslak__s99.jpg").exists()

    # Backup created and CSV only has remaining take
    assert (CEKIM_DIR / "take-log.csv.bak").exists()
    with CSV_PATH.open("r", encoding="utf-8", newline="") as f:
        remaining = [row["take"] for row in csv.DictReader(f)]
    assert remaining == ["sc01_sh01__taslak__s42"]

    # Missing take -> 404, traversal -> 400
    assert client.delete(f"{BASE}/dailies/olmayan_take").status_code == 404
    assert client.delete(f"{BASE}/dailies/..bad").status_code == 400


def test_purge_rejected_takes_only_moves_red(tmp_path: Path, monkeypatch):
    trash = tmp_path / "trash"
    monkeypatch.setenv("SINEMA_TRASH_DIR", str(trash))

    _seed_takes([
        {"take": "sc01_sh01__taslak__s1", "shot": "sc01_sh01", "katman": "taslak", "karar": "SECILDI"},
        {"take": "sc01_sh01__taslak__s2", "shot": "sc01_sh01", "katman": "taslak", "karar": "RED"},
        {"take": "sc01_sh02__taslak__s3", "shot": "sc01_sh02", "katman": "taslak", "karar": "RED"},
        {"take": "sc01_sh02__taslak__s4", "shot": "sc01_sh02", "katman": "taslak", "karar": "YEDEK"},
    ])

    r = client.post(f"{BASE}/dailies/purge-rejected")
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["purged_count"] == 2
    assert body["dailies"]["total_takes"] == 2

    # RED files moved to Trash; SECILDI & YEDEK kept
    assert not (TAKES_DIR / "sc01_sh01__taslak__s2.mp4").exists()
    assert not (TAKES_DIR / "sc01_sh02__taslak__s3.mp4").exists()
    assert (TAKES_DIR / "sc01_sh01__taslak__s1.mp4").exists()
    assert (TAKES_DIR / "sc01_sh02__taslak__s4.mp4").exists()
    trash_dirs = list(trash.glob(f"{ORDER_FILM}_red_*"))
    assert len(trash_dirs) == 1
    assert (trash_dirs[0] / "sc01_sh01__taslak__s2.mp4").exists()
    assert (trash_dirs[0] / "sc01_sh02__taslak__s3.jpg").exists()

    # Second purge is a clean no-op
    r2 = client.post(f"{BASE}/dailies/purge-rejected")
    assert r2.status_code == 200
    assert r2.json()["purged_count"] == 0
