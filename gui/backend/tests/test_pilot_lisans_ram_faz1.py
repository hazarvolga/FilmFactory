"""Faz 1.5a yeniden inceleme: H3 lisansi yokken GUI'den baslatilan pilotun cekim adiminda H3 RAM on kontrolu
yapilmaz (bu turda H3 calismaz, yalniz kod/Blender kalemleri); hafif esik uygulanir. CLI `_cekim_engeli` ile ayni."""
import asyncio
import json
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import pilot as pilot_route
from gui.backend.tests.film_root import ORDER_FILM, ROOT
from gui.backend.tests.test_pilot_route import SAMPLE_DURUM, _fake_job

client = TestClient(app)
SHOTLIST = ROOT / ORDER_FILM / "03_previz" / "shotlist.json"


@pytest.fixture
def lisans(request):
    yedek = SHOTLIST.read_text(encoding="utf-8")
    sl = json.loads(yedek)
    sl["shots"] = [{**s, "engine": "h3"} for s in sl.get("shots") or []] or [{"id": "sc01_sh01", "engine": "h3"}]
    sl["h3_lisans_kabul"] = request.param
    SHOTLIST.write_text(json.dumps(sl), encoding="utf-8")
    yield request.param
    SHOTLIST.write_text(yedek, encoding="utf-8")


def _cekim_pre_start(monkeypatch):
    cekim = {**SAMPLE_DURUM, "pilot": {**SAMPLE_DURUM["pilot"], "durum": "calisiyor"},
             "omurga": {"adimlar": [], "siradaki": "cekim", "kip": "otomatik"}}
    monkeypatch.setattr(pilot_route.runner, "run_capture", AsyncMock(side_effect=[
        (0, json.dumps(cekim["pilot"]), ""), (0, json.dumps(cekim), "")]))
    mock_start = AsyncMock(return_value=_fake_job())
    monkeypatch.setattr(pilot_route.runner, "start_job", mock_start)
    monkeypatch.setattr(pilot_route.runner, "list_jobs", list)
    monkeypatch.setattr(pilot_route, "unload_mlx_and_wait", lambda: {"unloaded": [], "count": 0})
    monkeypatch.setattr(pilot_route, "collect_telemetry",
                        AsyncMock(return_value={"ram": {"available_gb": 12.0, "mlx_serve_rss_gb": 0.5}}))
    esikler = []
    monkeypatch.setattr(pilot_route, "check_ram_preflight", lambda tel, h3=True: esikler.append(h3))
    r = client.post(f"/api/projects/{ORDER_FILM}/pilot/olay", json={"ad": "basla"})
    assert r.status_code == 200
    asyncio.run(mock_start.call_args.kwargs["pre_start"]())
    return esikler


@pytest.mark.parametrize("lisans,beklenen", [(False, [False]), (True, [True])], indirect=["lisans"])
def test_cekim_ram_on_kontrolu_lisansa_gore(monkeypatch, lisans, beklenen):
    assert _cekim_pre_start(monkeypatch) == beklenen
