"""Faz 1.4: pilot Durdur ucu yalniz pilot.json'u degil, calisan `pilot yurut` isinin surec grubunu da kapatir."""
import asyncio
import json
import sys
import time
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.runner import JobRecord, SinemaRunner
from gui.backend.tests.film_root import ORDER_FILM

client = TestClient(app)
BASE = f"/api/projects/{ORDER_FILM}"
BOSTA = {"durum": "bosta", "adim": None, "karar": None, "is": None, "sor": [], "gecmis": [], "uyarilar": [],
         "teslim": None, "son_hata": None, "bekleyen_geri_sar": None, "guncelleme": None}
DURUM = {"pilot": BOSTA, "omurga": {"adimlar": [], "siradaki": "cekim", "kip": "otomatik"}, "ekranlar": {},
         "karar_verisi": None}


def _is(slug=ORDER_FILM):
    return JobRecord(job_id="pilot123", subcommand="pilot", command_label=f"Pilot: {slug}", argv=["pilot", "yurut"],
                     is_gpu=True, slug=slug)


def test_durdur_calisan_pilot_isini_durdurur(monkeypatch):
    from gui.backend.routes import pilot as pilot_route

    mock_cap = AsyncMock(side_effect=[(0, json.dumps(BOSTA), ""), (0, json.dumps(DURUM), "")])
    mock_stop = AsyncMock(return_value=True)
    monkeypatch.setattr(pilot_route.runner, "run_capture", mock_cap)
    monkeypatch.setattr(pilot_route.runner, "list_jobs", lambda: [_is().summary()])
    monkeypatch.setattr(pilot_route.runner, "stop_job", mock_stop)

    r = client.post(f"{BASE}/pilot/olay", json={"ad": "durdur"})
    assert r.status_code == 200
    mock_stop.assert_awaited_once()
    assert mock_stop.call_args.args[0] == "pilot123"
    assert mock_cap.call_args_list[0].args[1][2] == "durdur"     # once skill olayi (bosta + PID agaci)


def test_duraklat_isi_durdurmaz(monkeypatch):
    from gui.backend.routes import pilot as pilot_route

    mock_cap = AsyncMock(side_effect=[(0, json.dumps(BOSTA), ""), (0, json.dumps(DURUM), "")])
    mock_stop = AsyncMock(return_value=True)
    monkeypatch.setattr(pilot_route.runner, "run_capture", mock_cap)
    monkeypatch.setattr(pilot_route.runner, "list_jobs", lambda: [_is().summary()])
    monkeypatch.setattr(pilot_route.runner, "stop_job", mock_stop)

    r = client.post(f"{BASE}/pilot/olay", json={"ad": "duraklat"})
    assert r.status_code == 200
    mock_stop.assert_not_awaited()


def _yasiyor(pid):
    import os
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    import subprocess
    durum = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], check=False, capture_output=True,
                           text=True).stdout.strip()
    return bool(durum) and not durum.startswith("Z")


def test_stop_job_surec_grubunu_alt_surecleriyle_kapatir(tmp_path):
    kayit = tmp_path / "torun.txt"
    torun_betik = tmp_path / "torun.py"
    torun_betik.write_text("import os, sys, time\nopen(sys.argv[1], 'w').write(str(os.getpid()))\ntime.sleep(60)\n",
                           encoding="utf-8")
    betik = (f"import subprocess, sys, time; subprocess.Popen([sys.executable, {str(torun_betik)!r}, {str(kayit)!r}]); "
             "time.sleep(60)")

    async def senaryo():
        r = SinemaRunner()
        proc = await asyncio.create_subprocess_exec(sys.executable, "-c", betik, start_new_session=True)
        job = _is()
        job.proc = proc
        r._register(job)
        for _ in range(100):
            if kayit.exists() and kayit.read_text().strip():
                break
            await asyncio.sleep(0.05)
        torun = int(kayit.read_text())
        assert await r.stop_job("pilot123", grace_seconds=2.0)
        assert job.stop_requested
        await asyncio.wait_for(proc.wait(), timeout=5)
        son = time.time() + 5
        while time.time() < son and _yasiyor(torun):
            await asyncio.sleep(0.1)
        return torun

    torun = asyncio.run(senaryo())
    assert not _yasiyor(torun)


def test_stop_job_bilinmeyen_ya_da_bitmis_is_false():
    r = SinemaRunner()
    assert asyncio.run(r.stop_job("yok")) is False
