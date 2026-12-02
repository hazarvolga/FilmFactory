"""B4: basari yalniz cikis 0 ile; durdurma runner bayragindan, hata nedeni bitis olayinda."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock

import pytest

from gui.backend.runner import SinemaRunner, bitis_olayi


def _sahte_surec(satirlar: list[str], kod: int):
    kalan = [s.encode() + b"\n" for s in satirlar]

    class _Out:
        async def readline(self) -> bytes:
            return kalan.pop(0) if kalan else b""

    class _Proc:
        pid = 999999
        returncode = kod
        stdout = _Out()

        async def wait(self) -> int:
            return kod

    return _Proc()


def _calistir(monkeypatch, satirlar, kod):
    r = SinemaRunner()
    monkeypatch.setattr(r, "_validate_subcommand", lambda _s: None)
    monkeypatch.setattr(asyncio, "create_subprocess_exec", AsyncMock(return_value=_sahte_surec(satirlar, kod)))

    async def _akis():
        job = await r.start_job("kod", [], label="kod")
        q: asyncio.Queue = asyncio.Queue()
        job.subscribers.add(q)
        while True:
            ev = await asyncio.wait_for(q.get(), timeout=2)
            if ev["type"] in ("done", "error"):
                return job, ev

    return asyncio.run(_akis())


def test_basarili_cikis_done(monkeypatch):
    job, ev = _calistir(monkeypatch, ["render tamam"], 0)
    assert job.status == "done"
    assert ev["type"] == "done"
    assert ev == bitis_olayi(job) | {"line": ev["line"]}


@pytest.mark.parametrize("hata", [
    "HATA: plan bulunamadi: sc99_sh99",
    "HATA: Chrome/capture araci bulunamadi",
])
def test_cikis_2_hata_olur_ve_nedeni_tasinir(monkeypatch, hata):
    job, ev = _calistir(monkeypatch, ["hazirlaniyor", hata], 2)
    assert job.status == "error"
    assert ev["type"] == "error"
    assert ev["status"] == "error"
    assert ev["exit_code"] == 2
    assert ev["hata"] == hata.removeprefix("HATA: ")


def test_kullanici_durdurmasi_runner_bayragindan_taninir(monkeypatch):
    r = SinemaRunner()
    monkeypatch.setattr(r, "_validate_subcommand", lambda _s: None)
    monkeypatch.setattr(asyncio, "create_subprocess_exec", AsyncMock(return_value=_sahte_surec([], -15)))

    async def _akis():
        job = await r.start_job("kod", [], label="kod")
        job.stop_requested = True
        q: asyncio.Queue = asyncio.Queue()
        job.subscribers.add(q)
        while True:
            ev = await asyncio.wait_for(q.get(), timeout=2)
            if ev["type"] in ("done", "error"):
                return job, ev

    job, ev = asyncio.run(_akis())
    assert job.status == "stopped"
    assert ev["type"] == "error"
    assert ev["status"] == "stopped"


def test_bitis_olayi_akis_ve_runner_ayni_sozlesme():
    from gui.backend.runner import JobRecord
    job = JobRecord(job_id="x", subcommand="kod", command_label="kod", argv=[], is_gpu=False,
                    status="error", exit_code=2, hata="plan bulunamadi")
    assert bitis_olayi(job) == {"type": "error", "status": "error", "exit_code": 2, "hata": "plan bulunamadi"}
