"""Tests for project disk usage (`disk_bytes`, GET /disk) and two-tier cleanup/delete (POST /cleanup)."""
import json
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from gui.backend import guards
from gui.backend.app import app
from gui.backend.routes import projects as projects_route
from gui.backend.tests.film_root import ORDER_FILM, ROOT

client = TestClient(app)
BASE = f"/api/projects/{ORDER_FILM}"


def test_list_projects_includes_disk_bytes():
    r = client.get("/api/projects")
    assert r.status_code == 200
    items = r.json()["projects"]
    target = next(p for p in items if p["slug"] == ORDER_FILM)
    assert isinstance(target["disk_bytes"], int)
    assert target["disk_bytes"] > 0


def test_get_project_disk_calls_arsiv_boyut(monkeypatch):
    sample = {
        "toplam_bayt": 150_000_000,
        "temizlenebilir_bayt": 120_000_000,
        "korunacak_bayt": 30_000_000,
        "final_var": True,
        "final_dosyalar": ["08_teslim/masters/film.mp4"],
        "temizlenecek_yollar": ["04_cekim/takes", "03_previz/keyframes"],
    }
    mock_cap = AsyncMock(return_value=(0, json.dumps(sample), ""))
    monkeypatch.setattr(projects_route.runner, "run_capture", mock_cap)

    r = client.get(f"{BASE}/disk")
    assert r.status_code == 200
    assert r.json() == sample
    sub, args = mock_cap.call_args.args[:2]
    assert sub == "arsiv"
    assert args[0] == "boyut"
    assert "--json" in args


def test_cleanup_ara_dosyalar_trash_and_permanent(monkeypatch):
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
    mock_cap = AsyncMock(return_value=(0, json.dumps({"temizlenen_bayt": 50_000_000, "kalici": False}), ""))
    monkeypatch.setattr(projects_route.runner, "run_capture", mock_cap)

    r1 = client.post(f"{BASE}/cleanup", json={"mode": "ara_dosyalar"})
    assert r1.status_code == 200
    assert r1.json()["ok"] is True
    assert r1.json()["mode"] == "ara_dosyalar"
    sub, args = mock_cap.call_args.args[:2]
    assert sub == "arsiv"
    assert args[0] == "temizle"
    assert "--kalici" not in args

    r2 = client.post(f"{BASE}/cleanup", json={"mode": "ara_dosyalar", "permanent": True})
    assert r2.status_code == 200
    assert "--kalici" in mock_cap.call_args.args[1]


def test_cleanup_tum_proje_requires_exact_confirm_slug(monkeypatch):
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
    mock_cap = AsyncMock(return_value=(0, json.dumps({"silinen_bayt": 150_000_000}), ""))
    monkeypatch.setattr(projects_route.runner, "run_capture", mock_cap)

    # Wrong or empty confirm_slug -> 422 without calling runner
    assert client.post(f"{BASE}/cleanup", json={"mode": "tum_proje", "confirm_slug": ""}).status_code == 422
    assert client.post(f"{BASE}/cleanup", json={"mode": "tum_proje", "confirm_slug": "yanlis"}).status_code == 422
    assert mock_cap.call_count == 0

    # Exact slug -> calls arsiv sil --onay <slug> --json
    r_trash = client.post(f"{BASE}/cleanup", json={"mode": "tum_proje", "confirm_slug": ORDER_FILM, "permanent": False})
    assert r_trash.status_code == 200
    args = mock_cap.call_args.args[1]
    assert args[0] == "sil"
    assert "--onay" in args and ORDER_FILM in args
    assert "--kalici" not in args

    r_perm = client.post(f"{BASE}/cleanup", json={"mode": "tum_proje", "confirm_slug": ORDER_FILM, "permanent": True})
    assert r_perm.status_code == 200
    assert "--kalici" in mock_cap.call_args.args[1]


def test_cleanup_refuses_when_job_running(monkeypatch):
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
    monkeypatch.setattr(
        projects_route.runner,
        "list_jobs",
        lambda: [{"slug": ORDER_FILM, "status": "running"}],
    )
    r = client.post(f"{BASE}/cleanup", json={"mode": "ara_dosyalar"})
    assert r.status_code == 409


# ---------------------------------------------------------------- E3: pilot karar beklerken temizlik yok
PILOT = ROOT / ORDER_FILM / "pilot.json"


@pytest.fixture
def pilot_kaydi(monkeypatch):
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
    onceki = PILOT.read_bytes() if PILOT.exists() else None

    def yaz(icerik: str) -> None:
        PILOT.write_text(icerik, encoding="utf-8")

    yield yaz
    if onceki is None:
        PILOT.unlink(missing_ok=True)
    else:
        PILOT.write_bytes(onceki)


@pytest.mark.parametrize("durum", ["bekliyor", "calisiyor"])
def test_pilot_bekliyorken_tum_proje_409_ve_arsiv_cagrilmaz(monkeypatch, pilot_kaydi, durum):
    pilot_kaydi(json.dumps({"durum": durum}))
    mock_cap = AsyncMock(return_value=(0, "{}", ""))
    monkeypatch.setattr(projects_route.runner, "run_capture", mock_cap)
    r = client.post(f"{BASE}/cleanup", json={"mode": "tum_proje", "confirm_slug": ORDER_FILM})
    assert r.status_code == 409
    assert "Pilot" in r.json()["detail"]
    assert mock_cap.call_count == 0


def test_pilot_bekliyorken_ara_dosyalar_409(monkeypatch, pilot_kaydi):
    pilot_kaydi(json.dumps({"durum": "bekliyor"}))
    mock_cap = AsyncMock(return_value=(0, "{}", ""))
    monkeypatch.setattr(projects_route.runner, "run_capture", mock_cap)
    r = client.post(f"{BASE}/cleanup", json={"mode": "ara_dosyalar"})
    assert r.status_code == 409
    assert mock_cap.call_count == 0


def test_pilot_bosta_ise_temizlik_calisir(monkeypatch, pilot_kaydi):
    pilot_kaydi(json.dumps({"durum": "bosta"}))
    mock_cap = AsyncMock(return_value=(0, json.dumps({"temizlenen_bayt": 1}), ""))
    monkeypatch.setattr(projects_route.runner, "run_capture", mock_cap)
    r = client.post(f"{BASE}/cleanup", json={"mode": "ara_dosyalar"})
    assert r.status_code == 200
    assert mock_cap.call_count == 1


def test_pilot_kaydi_bozuksa_temizlik_engellenmez(monkeypatch, pilot_kaydi):
    pilot_kaydi("{bozuk")
    mock_cap = AsyncMock(return_value=(0, json.dumps({"temizlenen_bayt": 1}), ""))
    monkeypatch.setattr(projects_route.runner, "run_capture", mock_cap)
    r = client.post(f"{BASE}/cleanup", json={"mode": "ara_dosyalar"})
    assert r.status_code == 200


def test_pilot_okuma_hatasi_temizligi_engellemez(monkeypatch, pilot_kaydi):
    import _pilot_kayit

    def patla(film):
        raise RuntimeError("okunamadi")

    monkeypatch.setattr(_pilot_kayit, "oku", patla)
    mock_cap = AsyncMock(return_value=(0, json.dumps({"temizlenen_bayt": 1}), ""))
    monkeypatch.setattr(projects_route.runner, "run_capture", mock_cap)
    r = client.post(f"{BASE}/cleanup", json={"mode": "ara_dosyalar"})
    assert r.status_code == 200
