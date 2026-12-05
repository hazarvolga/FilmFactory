"""C-07: basarisiz dry-run (code != 0) asla confirm_token vermez (shoot/dry-run ve keyframes/generate)."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from gui.backend import guards
from gui.backend.routes import shoot as shoot_route
from gui.backend.routes import storyboard as sb_route


def _film(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, slug: str = "c07-film") -> str:
    film = tmp_path / slug
    (film / "03_previz").mkdir(parents=True)
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({"shots": [{"id": "sc01_sh01", "engine": "h3"}]}),
        encoding="utf-8",
    )
    monkeypatch.setattr(guards, "FILMLER_DIR", tmp_path)
    return slug


@pytest.mark.parametrize("exit_code", [1, 2, 3])
def test_shoot_dry_run_nonzero_never_issues_token(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, exit_code: int):
    slug = _film(tmp_path, monkeypatch)
    monkeypatch.setattr(
        shoot_route,
        "read_project_state",
        lambda _s: {
            "brief_gate_error": "",
            "h3_gate_error": "",
            "aspect": "16:9",
            "aspect_specs": {"master_res": "1920x1080", "keyframe_taslak_res": "640x384"},
        },
    )
    monkeypatch.setattr(shoot_route, "read_approvals", AsyncMock(return_value={"closed_gates": [], "warnings": [], "gramer": []}))
    monkeypatch.setattr(shoot_route, "collect_telemetry", AsyncMock(return_value={"ram": {}, "gpu": {}}))
    monkeypatch.setattr(shoot_route.runner, "run_capture", AsyncMock(return_value=(exit_code, "", "HATA: gecersiz plan")))

    issued: list[list[str]] = []
    monkeypatch.setattr(shoot_route.dry_run_store, "issue", lambda argv: issued.append(argv) or "yasak-token")

    res = asyncio.run(shoot_route.shoot_dry_run(slug, shoot_route.ShootRequest(katman="taslak", sadece="sc01_sh01")))
    assert res["ok"] is False
    assert res["exit_code"] == exit_code
    assert res["confirm_token"] is None
    assert issued == []


def test_shoot_dry_run_zero_with_open_gates_issues_token(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    slug = _film(tmp_path, monkeypatch)
    monkeypatch.setattr(
        shoot_route,
        "read_project_state",
        lambda _s: {
            "brief_gate_error": "",
            "h3_gate_error": "",
            "aspect": "16:9",
            "aspect_specs": {"master_res": "1920x1080", "keyframe_taslak_res": "640x384"},
        },
    )
    monkeypatch.setattr(shoot_route, "read_approvals", AsyncMock(return_value={"closed_gates": [], "warnings": [], "gramer": []}))
    monkeypatch.setattr(shoot_route, "collect_telemetry", AsyncMock(return_value={"ram": {}, "gpu": {}}))
    monkeypatch.setattr(shoot_route.runner, "run_capture", AsyncMock(return_value=(0, "sc01_sh01__taslak__s42: cekilecek\n", "")))

    res = asyncio.run(shoot_route.shoot_dry_run(slug, shoot_route.ShootRequest(katman="taslak", sadece="sc01_sh01")))
    assert res["ok"] is True
    assert res["gates_ok"] is True
    assert isinstance(res["confirm_token"], str) and res["confirm_token"]


@pytest.mark.parametrize("exit_code", [1, 2, 3])
def test_keyframe_generate_dry_run_nonzero_never_issues_token(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, exit_code: int):
    slug = _film(tmp_path, monkeypatch)
    monkeypatch.setattr(sb_route.runner, "run_capture", AsyncMock(return_value=(exit_code, "", "HATA: gorsel dry-run")))

    issued: list[list[str]] = []
    monkeypatch.setattr(sb_route.dry_run_store, "issue", lambda argv: issued.append(argv) or "yasak-token")

    res = asyncio.run(
        sb_route.generate_keyframe(slug, sb_route.KeyframeGenerateRequest(shot_id="sc01_sh01", katman="taslak", dry_run=True))
    )
    assert res["dry_run"] is True
    assert res["ok"] is False
    assert res["confirm_token"] is None
    assert issued == []


def test_keyframe_generate_dry_run_zero_issues_token(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    slug = _film(tmp_path, monkeypatch)
    monkeypatch.setattr(sb_route.runner, "run_capture", AsyncMock(return_value=(0, "dry ok", "")))

    res = asyncio.run(
        sb_route.generate_keyframe(slug, sb_route.KeyframeGenerateRequest(shot_id="sc01_sh01", katman="taslak", dry_run=True))
    )
    assert res["dry_run"] is True
    assert res["ok"] is True
    assert isinstance(res["confirm_token"], str) and res["confirm_token"]
