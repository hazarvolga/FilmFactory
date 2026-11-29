"""Tests for Autopilot (`/oto`) routes and `kaynak: otomatik` approval badge surfacing."""
import json
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import oto as oto_route
from gui.backend.runner import JobRecord
from gui.backend.tests.film_root import ORDER_FILM, ROOT

client = TestClient(app)
BASE = f"/api/projects/{ORDER_FILM}"
FILM_DIR = ROOT / ORDER_FILM

SAMPLE_OTO = {
    "film": ORDER_FILM,
    "durum": "hazir",
    "aktif_durak": 1,
    "mevcut_asama": "sinopsis",
    "sonraki_adim": "sinopsis",
    "sonraki_sekme": "brief",
    "ozet": "Sinopsis taslağı hazırlanabilir",
    "otomatik_onay_sayisi": 1,
    "h3_lisans_gerekli": False,
    "adimlar": [
        {"id": "sinopsis", "ad": "Sinopsis", "durak": 1, "sekme": "brief", "durum": "hazir", "kaynak": None, "ozet": ""},
    ],
    "son_hata": None,
}


def test_oto_status_start_step_stop_routes(monkeypatch):
    # GET /oto
    mock_cap = AsyncMock(return_value=(0, json.dumps(SAMPLE_OTO), ""))
    monkeypatch.setattr(oto_route.runner, "run_capture", mock_cap)
    r_get = client.get(f"{BASE}/oto")
    assert r_get.status_code == 200
    assert r_get.json()["durum"] == "hazir"
    assert mock_cap.call_args.args[0] == "oto"
    assert mock_cap.call_args.args[1][0] == "durum"

    # POST /oto/start invalid durak -> 422
    assert client.post(f"{BASE}/oto/start", json={"durak": 9}).status_code == 422

    # POST /oto/start dry_run=True -> synchronous capture
    r_dry = client.post(f"{BASE}/oto/start", json={"durak": 1, "dry_run": True})
    assert r_dry.status_code == 200
    assert r_dry.json()["dry_run"] is True
    assert "--dry-run" in mock_cap.call_args.args[1]

    # POST /oto/start dry_run=False -> background job
    fake_job = JobRecord(job_id="oto123", subcommand="oto", command_label="oto", argv=["oto"], is_gpu=False, slug=ORDER_FILM)
    mock_start = AsyncMock(return_value=fake_job)
    monkeypatch.setattr(oto_route.runner, "start_job", mock_start)

    r_run = client.post(f"{BASE}/oto/start", json={"durak": 1, "dry_run": False})
    assert r_run.status_code == 200
    assert r_run.json()["job_id"] == "oto123"
    assert mock_start.call_args.args[0] == "oto"
    assert mock_start.call_args.args[1][0] == "baslat"

    # Durak 2 dry-run & start forward --katman and --adim
    r_d2_dry = client.post(f"{BASE}/oto/start", json={"durak": 2, "katman": "orta", "adim": 6, "dry_run": True})
    assert r_d2_dry.status_code == 200
    d2_args = mock_cap.call_args.args[1]
    assert "--durak" in d2_args and "2" in d2_args
    assert "--katman" in d2_args and "orta" in d2_args
    assert "--adim" in d2_args and "6" in d2_args
    assert "--dry-run" in d2_args

    # Durak 3 start forwards --boyut (mock preflight so test never touches live MLX-Serve)
    monkeypatch.setattr(oto_route, "unload_mlx_and_wait", lambda: {"unloaded": [], "count": 0})
    monkeypatch.setattr(
        oto_route,
        "collect_telemetry",
        AsyncMock(return_value={"ram": {"available_gb": 32.0, "mlx_serve_rss_gb": 0.5}}),
    )
    r_d3 = client.post(f"{BASE}/oto/start", json={"durak": 3, "boyut": "3840x2160", "dry_run": False})
    assert r_d3.status_code == 200
    d3_args = mock_start.call_args.args[1]
    assert "--durak" in d3_args and "3" in d3_args
    assert "--boyut" in d3_args and "3840x2160" in d3_args

    # Validation guards for adim & boyut
    assert client.post(f"{BASE}/oto/start", json={"durak": 2, "adim": 5}).status_code == 422
    assert client.post(f"{BASE}/oto/start", json={"durak": 3, "boyut": "bad"}).status_code == 422

    # POST /oto/step -> background job with --onayla
    r_step = client.post(f"{BASE}/oto/step", json={"onayla": True, "not_": "devam"})
    assert r_step.status_code == 200
    assert r_step.json()["job_id"] == "oto123"
    step_args = mock_start.call_args.args[1]
    assert step_args[0] == "adim" and "--onayla" in step_args and "--not" in step_args

    # POST /oto/stop -> durdur
    stopped = {**SAMPLE_OTO, "durum": "duraklatildi"}
    monkeypatch.setattr(oto_route.runner, "run_capture", AsyncMock(return_value=(0, json.dumps(stopped), "")))
    r_stop = client.post(f"{BASE}/oto/stop")
    assert r_stop.status_code == 200
    assert r_stop.json()["durum"] == "duraklatildi"


def test_approvals_exposes_kaynak_otomatik():
    onay_path = FILM_DIR / "onaylar.json"
    orig = onay_path.read_text(encoding="utf-8") if onay_path.exists() else None
    try:
        onay_path.write_text(
            json.dumps({
                "hat_surumu": "2.9.0",
                "onaylar": {
                    "storyboard": {"not": "oto", "zaman": "2026-11-27", "ozet": "abc", "kaynak": "otomatik"},
                    "tema": {"A": {"not": "ok", "zaman": "2026-11-27", "ozet": "xyz"}},
                },
            }),
            encoding="utf-8",
        )
        r = client.get(f"{BASE}/approvals")
        assert r.status_code == 200
        kaynak = r.json()["kaynak"]
        assert kaynak["storyboard"] == "otomatik"
        assert kaynak["tema"]["A"] == "yonetmen"
    finally:
        if orig is None:
            onay_path.unlink(missing_ok=True)
        else:
            onay_path.write_text(orig, encoding="utf-8")
