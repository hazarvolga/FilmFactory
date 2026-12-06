"""Paket DZ-B arka uc denetimi (DZ-10): pilot `muzik` adiminda MLX bosaltilmaz ve 24 GB H3 RAM istenmez."""
import asyncio
import json
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.guards import check_ram_preflight
from gui.backend.routes import pilot as pilot_route
from gui.backend.tests.film_root import ORDER_FILM, ROOT
from gui.backend.tests.test_pilot_route import SAMPLE_DURUM, _fake_job

client = TestClient(app)
SHOTLIST = ROOT / ORDER_FILM / "03_previz" / "shotlist.json"


@pytest.fixture
def h3_lisansli_film():
    yedek = SHOTLIST.read_text(encoding="utf-8")
    sl = json.loads(yedek)
    sl["shots"] = [{**s, "engine": "h3"} for s in sl.get("shots") or []] or [{"id": "sc01_sh01", "engine": "h3"}]
    sl["h3_lisans_kabul"] = True
    SHOTLIST.write_text(json.dumps(sl), encoding="utf-8")
    yield
    SHOTLIST.write_text(yedek, encoding="utf-8")


def _olay_pre_start(monkeypatch, siradaki: str, *, ram_check=None, available_gb: float = 12.0):
    durum = {
        **SAMPLE_DURUM,
        "pilot": {**SAMPLE_DURUM["pilot"], "durum": "calisiyor", "adim": siradaki},
        "omurga": {"adimlar": [], "siradaki": siradaki, "kip": "otomatik"},
    }
    monkeypatch.setattr(
        pilot_route.runner,
        "run_capture",
        AsyncMock(side_effect=[(0, json.dumps(durum["pilot"]), ""), (0, json.dumps(durum), "")]),
    )
    mock_start = AsyncMock(return_value=_fake_job())
    monkeypatch.setattr(pilot_route.runner, "start_job", mock_start)
    monkeypatch.setattr(pilot_route.runner, "list_jobs", list)

    unloaded = []
    monkeypatch.setattr(
        pilot_route,
        "unload_mlx_and_wait",
        lambda: unloaded.append(True) or {"unloaded": [], "count": 0},
    )
    monkeypatch.setattr(
        pilot_route,
        "collect_telemetry",
        AsyncMock(return_value={"ram": {"available_gb": available_gb, "mlx_serve_rss_gb": 6.0}}),
    )
    if ram_check is not None:
        monkeypatch.setattr(pilot_route, "check_ram_preflight", ram_check)

    resp = client.post(f"/api/projects/{ORDER_FILM}/pilot/olay", json={"ad": "basla"})
    assert resp.status_code == 200
    pre_start = mock_start.call_args.kwargs["pre_start"]
    assert mock_start.call_args.kwargs["is_gpu"] is True
    assert pre_start is not None
    asyncio.run(pre_start())
    return unloaded


def test_pilot_muzik_adiminda_mlx_bosaltilmaz_ve_h3_ram_istenmez(monkeypatch, h3_lisansli_film):
    esikler = []
    unloaded = _olay_pre_start(
        monkeypatch,
        "muzik",
        ram_check=lambda tel, h3=True: esikler.append(h3),
    )
    assert unloaded == []
    assert esikler == [False]


def test_pilot_muzik_adimi_12gb_ramde_412_vermeden_devam_eder(monkeypatch, h3_lisansli_film):
    # Gercek check_ram_preflight: 12 GB RAM, H3 24 GB esiginin altindadir ama hafif esik icin yeterlidir.
    unloaded = _olay_pre_start(
        monkeypatch,
        "muzik",
        ram_check=check_ram_preflight,
        available_gb=12.0,
    )
    assert unloaded == []


def test_pilot_cekim_adiminda_mlx_bosaltma_ve_h3_esigi_korunur(monkeypatch, h3_lisansli_film):
    esikler = []
    unloaded = _olay_pre_start(
        monkeypatch,
        "cekim",
        ram_check=lambda tel, h3=True: esikler.append(h3),
        available_gb=32.0,
    )
    assert unloaded == [True]
    assert esikler == [True]
