"""Faz 1.5g: RAM bosaltma ucu (POST /api/system/mlx/unload) Cekim adimi baglaminda da calisir.

Gece Limani: pilot cekim adiminda bellek bekledi (`bekliyor`, bellek). Pilot isi GPU kilidini tutarken yonetmen Cekim
ekranindan RAM'i bosaltabilmeli. Arka uc ucu zaten var; SPA faz 3 Cekim ekranina `force=true` ile baglar.
Gercek MLX-Serve istegi yok: bosaltma ve telemetri sahte."""
from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from gui.backend import guards
from gui.backend.app import app
from gui.backend.routes import system as system_route

client = TestClient(app)
PILOT_ETIKETI = "Pilot: gece-limani"


@pytest.fixture
def kurulum(monkeypatch: pytest.MonkeyPatch):
    coord = guards.GPUJobCoordinator()
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
    monkeypatch.setattr(coord, "_read_lockfile", lambda: None)
    monkeypatch.setattr(system_route, "gpu_coordinator", coord)
    cagrilar: list[int] = []
    monkeypatch.setattr(system_route, "unload_mlx_and_wait",
                        lambda: cagrilar.append(1) or {"unloaded": ["qwen3-coder"], "count": 1})
    rss = iter([18.0, 1.5, 1.5, 1.5])
    monkeypatch.setattr(system_route, "_current_mlx_rss_gb", lambda: next(rss))
    monkeypatch.setattr(system_route, "mlx_rss_limit_gb", lambda: 4.0)
    monkeypatch.setattr(system_route, "collect_telemetry",
                        AsyncMock(return_value={"ram": {"available_gb": 30.0, "mlx_serve_rss_gb": 1.5}}))
    return coord, cagrilar


def test_cekim_oncesi_bosta_iken_bosaltir(kurulum):
    _, cagrilar = kurulum
    r = client.post("/api/system/mlx/unload")
    assert r.status_code == 200
    veri = r.json()
    assert veri["ok"] is True and veri["count"] == 1 and cagrilar == [1]
    assert veri["mlx_rss_freed_gb"] == 16.5 and veri["bellek_serbest_birakilmadi"] is False


def test_pilot_cekimde_bellek_beklerken_force_ile_bosaltir(kurulum):
    coord, cagrilar = kurulum
    asyncio.run(coord.acquire("pilot-1", PILOT_ETIKETI, kind="gpu"))
    try:
        mesgul = client.post("/api/system/mlx/unload")
        assert mesgul.status_code == 409 and PILOT_ETIKETI in mesgul.json()["detail"]
        assert cagrilar == []

        r = client.post("/api/system/mlx/unload", params={"force": "true"})
        assert r.status_code == 200
        assert r.json()["ok"] is True and r.json()["count"] == 1
        assert cagrilar == [1]
        assert coord.is_locked                      # pilot isinin kilidi bosaltmayla birakilmaz
    finally:
        coord.release("pilot-1")
