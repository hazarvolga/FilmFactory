"""CS-2b TDD testleri: POST /api/jobs/{job_id}/cancel (404, 409, DUR once, surec agaci kesme, kuyruk.json temizligi)."""
from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import system as sys_routes
from gui.backend.runner import JobRecord, SinemaRunner
from gui.backend.tests.film_root import NEW_FILM, ROOT, SCRIPTS

if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
import _surec_agaci  # noqa: E402

client = TestClient(app)


def test_cancel_bilinmeyen_job_404():
    r = client.post("/api/jobs/olmayan-is-999/cancel", json={})
    assert r.status_code == 404


def test_cancel_bitmis_job_409(monkeypatch):
    r_inst = SinemaRunner()
    job = JobRecord(job_id="bitmis1", subcommand="cekim", command_label="test", argv=["cekim"], is_gpu=True, status="done")
    r_inst._register(job)
    monkeypatch.setattr(sys_routes, "runner", r_inst)

    r = client.post("/api/jobs/bitmis1/cancel", json={})
    assert r.status_code == 409


def test_cancel_kuyruk_once_dur_yazar_sonra_sureci_keser_ve_kuyruk_json_temizler(tmp_path, monkeypatch):
    cfg_dir = tmp_path / "cfg"
    cfg_dir.mkdir()
    dur_file = cfg_dir / "DUR"
    q_file = cfg_dir / "kuyruk.json"
    q_file.write_text(
        json.dumps({
            "isler": [
                {"id": 1, "ad": "cekim 1", "komut": ["cekim", NEW_FILM], "tahmin_dk": 10, "durum": "calisiyor"},
                {"id": 2, "ad": "cekim 2", "komut": ["cekim", NEW_FILM], "tahmin_dk": 10, "durum": "bekliyor"},
            ]
        }),
        encoding="utf-8",
    )

    monkeypatch.setattr(sys_routes, "CONFIG_DIR", cfg_dir)
    monkeypatch.setattr(sys_routes, "QUEUE_DUR_FILE", dur_file)
    monkeypatch.setattr(sys_routes, "QUEUE_FILE", q_file)

    r_inst = SinemaRunner()
    job = JobRecord(job_id="kuyruk1", subcommand="kuyruk", command_label="Gece Kuyrugu", argv=["kuyruk", "calistir"], is_gpu=True)
    r_inst._register(job)

    sira: list[str] = []

    async def _sahte_stop(job_id: str, grace_seconds: float = 10.0) -> bool:
        # DUR dosyasi stop_job cagrilmadan ONCE yazilmis olmali!
        assert dur_file.exists(), "QUEUE_DUR_FILE stop_job oncesinde yazilmamis!"
        sira.append(f"stop:{job_id}")
        job.stop_requested = True
        job.status = "stopped"
        return True

    monkeypatch.setattr(r_inst, "stop_job", _sahte_stop)
    monkeypatch.setattr(sys_routes, "runner", r_inst)

    r = client.post("/api/jobs/kuyruk1/cancel", json={})
    assert r.status_code == 200, r.text
    assert r.json() == {"ok": True, "job_id": "kuyruk1", "status": "stopped", "cancelled": True}
    assert sira == ["stop:kuyruk1"]
    assert dur_file.exists()

    q_son = json.loads(q_file.read_text(encoding="utf-8"))
    by_id = {i["id"]: i for i in q_son["isler"]}
    assert by_id[1]["durum"] in ("iptal", "durduruldu")
    assert by_id[2]["durum"] == "bekliyor"


def test_cancel_cekim_once_04_cekim_dur_yazar_ve_keser(monkeypatch):
    film_dir = ROOT / NEW_FILM
    dur_file = film_dir / "04_cekim" / "DUR"
    dur_file.unlink(missing_ok=True)

    r_inst = SinemaRunner()
    job = JobRecord(
        job_id="cekim1",
        subcommand="cekim",
        command_label=f"MiniMax H3: {NEW_FILM}",
        argv=["cekim", str(film_dir)],
        is_gpu=True,
        slug=NEW_FILM,
    )
    r_inst._register(job)

    async def _sahte_stop(job_id: str, grace_seconds: float = 10.0) -> bool:
        assert dur_file.exists(), "04_cekim/DUR stop_job oncesinde yazilmamis!"
        job.stop_requested = True
        job.status = "stopped"
        return True

    monkeypatch.setattr(r_inst, "stop_job", _sahte_stop)
    monkeypatch.setattr(sys_routes, "runner", r_inst)

    try:
        r = client.post("/api/jobs/cekim1/cancel", json={})
        assert r.status_code == 200, r.text
        assert r.json() == {"ok": True, "job_id": "cekim1", "status": "stopped", "cancelled": True}
        assert dur_file.exists()
    finally:
        dur_file.unlink(missing_ok=True)


def test_stop_job_ayri_oturumdaki_torun_sureci_de_sonlandirir(tmp_path):
    """start_new_session=True ile alt surec acan (sd-cli gibi) bir torun da stop_job ile kapanir."""
    pid_dosya = tmp_path / "tree_pids.txt"
    betik = tmp_path / "tree.py"
    betik.write_text(
        f"""import os, subprocess, sys, time
child = subprocess.Popen(
    [sys.executable, "-c", "import time; time.sleep(60)"],
    start_new_session=True,
)
with open({str(pid_dosya)!r}, "w") as f:
    f.write(f"{{os.getpid()}} {{child.pid}}\\n")
time.sleep(60)
""",
        encoding="utf-8",
    )

    async def _run():
        r_inst = SinemaRunner()
        proc = await asyncio.create_subprocess_exec(
            sys.executable, str(betik),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            start_new_session=True,
        )
        job = JobRecord(job_id="tree1", subcommand="cekim", command_label="tree", argv=["cekim"], is_gpu=True, proc=proc)
        r_inst._register(job)
        try:
            for _ in range(80):
                if pid_dosya.exists() and len(pid_dosya.read_text().split()) == 2:
                    break
                await asyncio.sleep(0.05)
            pidler = [int(x) for x in pid_dosya.read_text().split()]
            assert len(pidler) == 2
            assert await r_inst.stop_job("tree1", grace_seconds=1.5) is True
            deadline = time.time() + 5.0
            while time.time() < deadline and any(_surec_agaci.yasiyor_mu(p) for p in pidler):
                await asyncio.sleep(0.05)
            assert not any(_surec_agaci.yasiyor_mu(p) for p in pidler)
        finally:
            if proc.returncode is None:
                proc.kill()
                await proc.wait()

    asyncio.run(_run())


def test_mevcut_dur_uclari_ayri_secenek_olarak_korunur(tmp_path, monkeypatch):
    from gui.backend.routes import queue as queue_route
    cfg_dir = tmp_path / "cfg2"
    dur_file = cfg_dir / "DUR"
    monkeypatch.setattr(queue_route, "CONFIG_DIR", cfg_dir)
    monkeypatch.setattr(queue_route, "QUEUE_DUR_FILE", dur_file)

    r1 = client.post("/api/queue/stop")
    assert r1.status_code == 200 and dur_file.exists()

    film_dur = ROOT / NEW_FILM / "04_cekim" / "DUR"
    film_dur.unlink(missing_ok=True)
    try:
        r2 = client.post(f"/api/projects/{NEW_FILM}/shoot/stop")
        assert r2.status_code == 200 and film_dur.exists()
    finally:
        film_dur.unlink(missing_ok=True)
