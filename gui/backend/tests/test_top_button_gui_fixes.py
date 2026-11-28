"""Regression tests for Track 2 `POST /oto/step` brief autofill without unloading chat LLM."""
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import oto as oto_route
from gui.backend.runner import JobRecord
from gui.backend.tests.film_root import ORDER_FILM

client = TestClient(app)
BASE = f"/api/projects/{ORDER_FILM}"


def test_step_oto_runs_brief_autofill_without_unloading_model(monkeypatch):
    autofill_calls = []
    unload_calls = []
    monkeypatch.setattr(oto_route, "brief_autofill", lambda slug: autofill_calls.append(slug) or ["amac", "sure"])
    monkeypatch.setattr(oto_route, "unload_model", lambda: unload_calls.append(1))
    fake_job = JobRecord(job_id="step123", subcommand="oto", command_label="oto", argv=["oto"], is_gpu=False, slug=ORDER_FILM)
    monkeypatch.setattr(oto_route.runner, "start_job", AsyncMock(return_value=fake_job))

    r = client.post(f"{BASE}/oto/step", json={"onayla": True})
    assert r.status_code == 200
    body = r.json()
    assert body["job_id"] == "step123"
    assert body["brief_doldurulan"] == ["amac", "sure"]
    assert autofill_calls == [ORDER_FILM]
    assert unload_calls == []
