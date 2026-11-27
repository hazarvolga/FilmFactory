"""POST /master/conform: cam gibi master icin take bazli AI yukseltme parametreleri (ogrenilenler.md 19)."""
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import master as master_route
from gui.backend.runner import JobRecord
from gui.backend.tests.film_root import ORDER_FILM

client = TestClient(app)
BASE = f"/api/projects/{ORDER_FILM}"


def _mock(monkeypatch):
    job = JobRecord(job_id="cnf1", subcommand="kurgu", command_label="x", argv=["kurgu"], is_gpu=True, slug=ORDER_FILM)
    m = AsyncMock(return_value=job)
    monkeypatch.setattr(master_route.runner, "start_job", m)
    return m


def test_conform_ai_master_argv(monkeypatch):
    m = _mock(monkeypatch)
    r = client.post(f"{BASE}/master/conform", json={"size": "2560x1440", "engine": "realesrgan", "loudnorm": True})
    assert r.status_code == 200
    argv = m.call_args.args[1]
    assert argv[argv.index("--master-boyut") + 1] == "2560x1440"
    assert argv[argv.index("--motor") + 1] == "realesrgan"
    assert "--loudnorm" in argv
    cikti = argv[argv.index("--cikti") + 1]
    assert cikti.endswith(f"08_teslim/masters/{ORDER_FILM}_1440p_ai_LOOK0.mp4")
    assert m.call_args.kwargs["is_gpu"] is True


def test_conform_bos_govde_eski_davranis(monkeypatch):
    m = _mock(monkeypatch)
    r = client.post(f"{BASE}/master/conform")
    assert r.status_code == 200
    argv = m.call_args.args[1]
    assert "--surum" in argv and "--upscale-eksik" in argv
    assert "--master-boyut" not in argv


def test_conform_gecersiz_parametre(monkeypatch):
    _mock(monkeypatch)
    assert client.post(f"{BASE}/master/conform", json={"size": "abc"}).status_code == 422
    assert client.post(f"{BASE}/master/conform", json={"engine": "sihir"}).status_code == 400
