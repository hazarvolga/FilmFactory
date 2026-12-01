"""Tests for Layer 2 unified backend MLX/GPU coordination (guards, runner, and system unload)."""

from __future__ import annotations

import asyncio
import time
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from gui.backend import guards
from gui.backend.app import app
from gui.backend.routes import system as system_route
from gui.backend.runner import SinemaRunner

client = TestClient(app)


def _isolated_coord(monkeypatch: pytest.MonkeyPatch) -> guards.GPUJobCoordinator:
    coord = guards.GPUJobCoordinator()
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
    monkeypatch.setattr(coord, "_read_lockfile", lambda: None)
    return coord


def test_mlx_holder_queues_incoming_gpu_and_succeeds_after_release(monkeypatch: pytest.MonkeyPatch):
    coord = _isolated_coord(monkeypatch)
    observed_status: dict[str, object] = {}

    async def _run() -> list[str]:
        order: list[str] = []
        holder_acquired = asyncio.Event()
        waiter_registered = asyncio.Event()

        async def _mlx_holder() -> None:
            async with coord.lease("Sureklilik taslagi: demo", kind="mlx", wait_timeout_s=0.0):
                order.append("mlx_start")
                holder_acquired.set()
                await waiter_registered.wait()
                observed_status.update(coord.current_status())
                await asyncio.sleep(0.05)
                order.append("mlx_end")

        async def _gpu_waiter() -> None:
            await holder_acquired.wait()
            waiter_task = asyncio.create_task(
                coord.acquire("oto-1", "Otomatik Pilot Adim: demo", kind="gpu", wait_timeout_s=2.0)
            )
            # Yield until the waiter enters the condition wait loop.
            for _ in range(50):
                if coord.waiters >= 1:
                    break
                await asyncio.sleep(0.005)
            waiter_registered.set()
            await waiter_task
            order.append("gpu_acquired")
            assert coord.active_kind == "gpu"
            assert coord.waiters == 0
            coord.release("oto-1")

        await asyncio.gather(_mlx_holder(), _gpu_waiter())
        return order

    order = asyncio.run(_run())
    assert order == ["mlx_start", "mlx_end", "gpu_acquired"]
    assert observed_status["busy"] is True
    assert observed_status["active_kind"] == "mlx"
    assert observed_status["waiters"] == 1
    assert observed_status["active_job_label"] == "Sureklilik taslagi: demo"
    idle = coord.current_status()
    assert idle["busy"] is False
    assert idle["active_kind"] is None
    assert idle["waiters"] == 0


def test_gpu_holder_fails_fast_with_409_even_when_wait_timeout_positive(monkeypatch: pytest.MonkeyPatch):
    coord = _isolated_coord(monkeypatch)

    async def _run() -> tuple[float, HTTPException]:
        await coord.acquire("shoot-1", "MiniMax H3 Cekim: demo", kind="gpu")
        try:
            t0 = time.monotonic()
            with pytest.raises(HTTPException) as exc_info:
                async with coord.lease("Brief taslagi: demo", kind="mlx", wait_timeout_s=5.0):
                    pass
            elapsed = time.monotonic() - t0
            return elapsed, exc_info.value
        finally:
            coord.release("shoot-1")

    elapsed, exc = asyncio.run(_run())
    assert exc.status_code == 409
    assert elapsed < 0.5  # must fail fast, never sleep 5s
    assert exc.status_code == 409
    assert exc.detail.startswith("Yerel AI/GPU motoru meşgul: MiniMax H3 Cekim: demo (")
    assert " sn). Otomatik yeniden denenmez; iş bitince aynı düğmeye tekrar basın. " in exc.detail
    assert exc.detail.endswith("Kimin başlattığını ve kuyruğu 'Arka plan işleri' penceresinde görebilirsiniz.")
    assert "Bitince tekrar deneyin" not in exc.detail


def test_mlx_holder_times_out_with_409_when_wait_expires(monkeypatch: pytest.MonkeyPatch):
    coord = _isolated_coord(monkeypatch)

    async def _run() -> HTTPException:
        async with coord.lease("Uzun LLM isi", kind="mlx", wait_timeout_s=0.0):
            with pytest.raises(HTTPException) as exc_info:
                async with coord.lease("Ikinci LLM isi", kind="mlx", wait_timeout_s=0.05):
                    pass
            return exc_info.value

    exc = asyncio.run(_run())
    assert exc.status_code == 409
    assert "Uzun LLM isi" in exc.detail


def test_system_mlx_unload_returns_409_while_busy_and_succeeds_with_force(monkeypatch: pytest.MonkeyPatch):
    coord = _isolated_coord(monkeypatch)
    monkeypatch.setattr(system_route, "gpu_coordinator", coord)
    unload_calls: list[int] = []
    monkeypatch.setattr(
        system_route,
        "unload_mlx_and_wait",
        lambda: unload_calls.append(1) or {"unloaded": ["qwen"], "count": 1},
    )
    monkeypatch.setattr(system_route, "collect_telemetry", AsyncMock(return_value={"ram": {"available_gb": 32.0}}))

    asyncio.run(coord.acquire("active-1", "Kadro onizleme: demo", kind="gpu"))
    try:
        r_busy = client.post("/api/system/mlx/unload")
        assert r_busy.status_code == 409
        assert "Kadro onizleme: demo" in r_busy.json()["detail"]
        assert unload_calls == []

        r_force = client.post("/api/system/mlx/unload", params={"force": "true"})
        assert r_force.status_code == 200
        assert r_force.json()["ok"] is True
        assert r_force.json()["count"] == 1
        assert unload_calls == [1]
    finally:
        coord.release("active-1")


def test_start_job_pre_start_runs_inside_lock_and_releases_on_error(monkeypatch: pytest.MonkeyPatch):
    coord = _isolated_coord(monkeypatch)
    r = SinemaRunner()
    monkeypatch.setattr(r, "_validate_subcommand", lambda _s: None)
    monkeypatch.setattr("gui.backend.runner.gpu_coordinator", coord)

    async def _run() -> None:
        locked_during_pre_start = False

        async def _failing_pre_start() -> None:
            nonlocal locked_during_pre_start
            locked_during_pre_start = coord.is_locked and coord.active_kind == "gpu"
            raise HTTPException(status_code=412, detail="RAM preflight failed")

        with pytest.raises(HTTPException) as exc_info:
            await r.start_job(
                "oto",
                ["baslat", "x"],
                label="Otomatik Pilot: demo",
                is_gpu=True,
                pre_start=_failing_pre_start,
                wait_timeout_s=1.0,
            )
        assert exc_info.value.status_code == 412
        assert locked_during_pre_start is True
        assert coord.is_locked is False
        assert coord.active_kind is None

    asyncio.run(_run())


def test_run_capture_acquires_and_releases_mlx_lease(monkeypatch: pytest.MonkeyPatch):
    coord = _isolated_coord(monkeypatch)
    r = SinemaRunner()
    monkeypatch.setattr(r, "_validate_subcommand", lambda _s: None)
    monkeypatch.setattr("gui.backend.runner.gpu_coordinator", coord)

    observed: dict[str, object] = {}

    class _FakeProc:
        pid = 12345
        returncode = 0

        async def communicate(self) -> tuple[bytes, bytes]:
            observed.update(coord.current_status())
            return b'{"ok": true}\n', b""

    monkeypatch.setattr(asyncio, "create_subprocess_exec", AsyncMock(return_value=_FakeProc()))

    async def _run() -> tuple[int, str, str]:
        return await r.run_capture(
            "hikaye",
            ["sinopsis", "demo", "--json"],
            timeout=10.0,
            gpu_label="Sinopsis: demo",
            gpu_kind="mlx",
            wait_timeout_s=1.0,
        )

    code, out, _err = asyncio.run(_run())
    assert code == 0
    assert '"ok": true' in out
    assert observed["busy"] is True
    assert observed["active_kind"] == "mlx"
    assert observed["active_job_label"] == "Sinopsis: demo"
    assert coord.is_locked is False
