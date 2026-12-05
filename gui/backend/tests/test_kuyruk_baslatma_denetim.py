"""2. dalga kabuk-kuyruk: C-05 (belirtec yalniz is baslayinca harcanir), C-07 (basarisiz dry-run belirtec vermez),
L-01 (filmi olmayan kuyruk isi sahipsiz gorunur ve kuyruk onunla baslamaz). Canli kuyruk.json'a dokunulmaz:
`read_queue` gecici bir sozlukle degistirilir."""
from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import queue as queue_route
from gui.backend.runner import JobRecord
from gui.backend.tests.film_root import NEW_FILM

client = TestClient(app)


def _kuyruk(*isler: dict) -> dict:
    return {"items": list(isler), "pending_minutes": 0, "dur_flag_active": False,
            "latest_report_name": None, "latest_report_md": ""}


def _is(id_: int, komut: list[str], durum: str = "bekliyor") -> dict:
    return {"id": id_, "ad": f"is {id_}", "komut": komut, "tahmin_dk": 2.0, "durum": durum}


@pytest.fixture
def bos_kuyruk(monkeypatch):
    monkeypatch.setattr(queue_route, "read_queue", lambda: _kuyruk(_is(1, ["cekim", NEW_FILM, "--sadece", "sc01_sh01"])))
    monkeypatch.setattr(queue_route, "unload_mlx_and_wait", lambda: {"unloaded": [], "count": 0})


def _dry(monkeypatch, code: int = 0) -> dict:
    monkeypatch.setattr(queue_route.runner, "run_capture", AsyncMock(return_value=(code, "dry", "" if code == 0 else "HATA: x")))
    monkeypatch.setattr(queue_route, "collect_telemetry", AsyncMock(return_value={"ram": {"available_gb": 30.0, "mlx_serve_rss_gb": 0.0}}))
    r = client.post("/api/queue/start", json={"dry_run": True})
    assert r.status_code == 200
    return r.json()


# --- C-05 -------------------------------------------------------------------------------------------------------

def test_ram_on_denetimi_basarisizsa_belirtec_harcanmaz_ikinci_onay_gecer(monkeypatch, bos_kuyruk):
    token = _dry(monkeypatch)["confirm_token"]
    assert token

    async def _baslat(*_a, pre_start=None, **_k):
        await pre_start()
        return JobRecord(job_id="q1", subcommand="kuyruk", command_label="q", argv=["kuyruk"], is_gpu=True)

    monkeypatch.setattr(queue_route.runner, "start_job", AsyncMock(side_effect=_baslat))
    monkeypatch.setattr(queue_route, "collect_telemetry", AsyncMock(return_value={"ram": {"available_gb": 2.0, "mlx_serve_rss_gb": 0.0}}))

    def _yetersiz(_t):
        raise HTTPException(status_code=412, detail="RAM yetersiz")

    monkeypatch.setattr(queue_route, "check_ram_preflight", _yetersiz)
    r1 = client.post("/api/queue/start", json={"dry_run": False, "confirm_token": token})
    assert r1.status_code == 412

    monkeypatch.setattr(queue_route, "check_ram_preflight", lambda _t: None)
    r2 = client.post("/api/queue/start", json={"dry_run": False, "confirm_token": token})
    assert r2.status_code == 200, r2.text
    r3 = client.post("/api/queue/start", json={"dry_run": False, "confirm_token": token})
    assert r3.status_code == 428  # basariyla baslayinca harcandi
