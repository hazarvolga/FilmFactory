"""B4: Blender set/scene/floorplan --blend must respect the GPU lock (409 when H3 holds it)."""

from __future__ import annotations

import asyncio
import json
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from gui.backend import guards
from gui.backend import runner as runner_mod
from gui.backend.routes import blender as blender_route
from gui.backend.tests.film_root import NEW_FILM

_app = FastAPI()
_app.include_router(blender_route.router, prefix="/api")
client = TestClient(_app)

SET_URL = f"/api/projects/{NEW_FILM}/locations/galata/blender-set"
SCENE_URL = f"/api/projects/{NEW_FILM}/shots/sh01/blender-scene"
FLOOR_URL = f"/api/projects/{NEW_FILM}/scenes/sc01/floorplan"


def _fake_coord(monkeypatch: pytest.MonkeyPatch) -> guards.GPUJobCoordinator:
    coord = guards.GPUJobCoordinator()
    monkeypatch.setattr(runner_mod, "gpu_coordinator", coord)
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
    monkeypatch.setattr(coord, "_read_lockfile", lambda: None)
    return coord


def _stub_exec(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    calls: list[int] = []

    async def _fake_exec(*_a, **_k):
        calls.append(1)

        class _P:
            returncode = 0

            async def communicate(self):
                return json.dumps({"ok": True}).encode(), b""

        return _P()

    monkeypatch.setattr(asyncio, "create_subprocess_exec", _fake_exec)
    monkeypatch.setattr(runner_mod.runner, "_validate_subcommand", lambda _s: None)
    return calls


@pytest.mark.parametrize(
    ("url", "body"),
    [(SET_URL, None), (SCENE_URL, None), (FLOOR_URL, {"svg": True, "blend": True})],
)
def test_blender_endpoints_409_when_gpu_busy(monkeypatch: pytest.MonkeyPatch, url, body):
    coord = _fake_coord(monkeypatch)
    calls = _stub_exec(monkeypatch)

    async def _hold_and_post() -> int:
        await coord.acquire("h3-job", "H3 cekim")
        try:
            return await asyncio.to_thread(lambda: client.post(url, json=body).status_code)
        finally:
            coord.release("h3-job")

    assert asyncio.run(_hold_and_post()) == 409
    assert calls == []


@pytest.mark.parametrize("url", [SET_URL, SCENE_URL])
def test_blender_endpoints_pass_gpu_label(monkeypatch: pytest.MonkeyPatch, url):
    mock_cap = AsyncMock(return_value=(0, json.dumps({"ok": True}), ""))
    monkeypatch.setattr(blender_route.runner, "run_capture", mock_cap)
    assert client.post(url).status_code == 200
    kw = mock_cap.call_args.kwargs
    assert kw["gpu_label"] and kw["gpu_kind"] == "gpu"


def test_floorplan_svg_only_is_not_gpu_gated(monkeypatch: pytest.MonkeyPatch):
    mock_cap = AsyncMock(return_value=(0, json.dumps({"ok": True}), ""))
    monkeypatch.setattr(blender_route.runner, "run_capture", mock_cap)
    assert client.post(FLOOR_URL, json={"svg": True, "blend": False}).status_code == 200
    assert "gpu_label" not in mock_cap.call_args.kwargs
    assert client.post(FLOOR_URL, json={"svg": True, "blend": True}).status_code == 200
    assert mock_cap.call_args.kwargs["gpu_label"]
