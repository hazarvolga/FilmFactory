"""Tests for async_job mode on story/cast routes and blender router wiring on app."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from gui.backend import guards
from gui.backend.app import app
from gui.backend.routes import cast as cast_route
from gui.backend.routes import cast_gate
from gui.backend.routes import story as story_route
from gui.backend.runner import JobRecord

client = TestClient(app)


def _make_film(tmp_path: Path, slug: str = "demo_async") -> Path:
    film = tmp_path / slug
    (film / "00_brief").mkdir(parents=True)
    (film / "01_bible" / "referans" / "karakter").mkdir(parents=True)
    (film / "02_senaryo").mkdir(parents=True)
    (film / "continuity.json").write_text(
        json.dumps({"characters": {"kahraman": {"description": "tall sailor"}}}),
        encoding="utf-8",
    )
    return film


def _fake_start_job(captured: list[dict[str, Any]]):
    async def _start_job(
        subcommand: str,
        args: list[str],
        label: str,
        slug: str | None = None,
        is_gpu: bool = False,
        on_finish: Any = None,
        pre_start: Any = None,
        wait_timeout_s: float = 0.0,
    ) -> JobRecord:
        if pre_start is not None:
            await pre_start()
        captured.append({
            "subcommand": subcommand,
            "args": list(args),
            "label": label,
            "slug": slug,
            "is_gpu": is_gpu,
            "has_on_finish": on_finish is not None,
            "wait_timeout_s": wait_timeout_s,
        })
        return JobRecord(
            job_id="job_async_01",
            subcommand=subcommand,
            command_label=label,
            argv=[subcommand, *args],
            is_gpu=is_gpu,
            slug=slug,
            status="running",
        )

    return _start_job


def test_story_senaryo_async_job(monkeypatch, tmp_path: Path) -> None:
    _make_film(tmp_path)
    monkeypatch.setattr(guards, "FILMLER_DIR", tmp_path)
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)

    captured: list[dict[str, Any]] = []
    monkeypatch.setattr(story_route.runner, "start_job", _fake_start_job(captured))

    resp = client.post(
        "/api/projects/demo_async/story/senaryo",
        json={"sahne": 2, "not_": "daha karanlik", "yeniden": True, "async_job": True},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["job_id"] == "job_async_01"
    assert data["status"] == "running"
    assert data["stream_url"] == "/api/jobs/job_async_01/stream"

    assert len(captured) == 1
    call = captured[0]
    assert call["subcommand"] == "hikaye"
    assert call["is_gpu"] is True
    assert call["args"][0] == "senaryo"
    assert "--sahne" in call["args"]
    assert "2" in call["args"]
    assert "--not" in call["args"]
    assert "daha karanlik" in call["args"]
    assert "--yeniden" in call["args"]


def test_story_sinopsis_and_sahneler_async_job(monkeypatch, tmp_path: Path) -> None:
    _make_film(tmp_path)
    monkeypatch.setattr(guards, "FILMLER_DIR", tmp_path)
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)

    captured: list[dict[str, Any]] = []
    monkeypatch.setattr(story_route.runner, "start_job", _fake_start_job(captured))

    r1 = client.post(
        "/api/projects/demo_async/story/sinopsis",
        json={"yeniden": True, "async_job": True},
    )
    assert r1.status_code == 200
    assert r1.json()["job_id"] == "job_async_01"
    assert r1.json()["status"] == "running"

    r2 = client.post(
        "/api/projects/demo_async/story/sahneler",
        json={"yeniden": False, "async_job": True},
    )
    assert r2.status_code == 200
    assert r2.json()["job_id"] == "job_async_01"
    assert r2.json()["status"] == "running"

    assert [c["args"][0] for c in captured] == ["sinopsis", "sahneler"]
    assert all(c["subcommand"] == "hikaye" and c["is_gpu"] is True for c in captured)


def _sahte_kapi(monkeypatch, olaylar: list[str]) -> None:
    async def telemetri() -> dict[str, Any]:
        return {"ram": {"available_gb": 30.0, "mlx_serve_rss_gb": 0.0}, "gpu": {"busy": False}}

    monkeypatch.setattr(cast_gate, "collect_telemetry", telemetri)
    monkeypatch.setattr(cast_gate, "unload_mlx_and_wait", lambda: olaylar.append("bosalt") or {})
    monkeypatch.setattr(cast_gate, "check_ram_preflight", lambda _t, *, h3=True: olaylar.append("ram"))


def test_cast_preview_async_job_belirtecsiz_baslamaz(monkeypatch, tmp_path: Path) -> None:
    _make_film(tmp_path)
    monkeypatch.setattr(guards, "FILMLER_DIR", tmp_path)
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
    captured: list[dict[str, Any]] = []
    olaylar: list[str] = []
    monkeypatch.setattr(cast_route.runner, "start_job", _fake_start_job(captured))
    _sahte_kapi(monkeypatch, olaylar)
    resp = client.post(
        "/api/projects/demo_async/cast/characters/kahraman/preview",
        json={"en": "weathered sailor in rain", "aday": 2, "async_job": True},
    )
    assert resp.status_code == 428
    assert captured == [] and olaylar == []


def test_cast_preview_async_job(monkeypatch, tmp_path: Path) -> None:
    _make_film(tmp_path)
    monkeypatch.setattr(guards, "FILMLER_DIR", tmp_path)
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)

    captured: list[dict[str, Any]] = []
    olaylar: list[str] = []
    monkeypatch.setattr(cast_route.runner, "start_job", _fake_start_job(captured))
    _sahte_kapi(monkeypatch, olaylar)

    url = "/api/projects/demo_async/cast/characters/kahraman/preview"
    govde = {"en": "weathered sailor in rain", "aday": 2, "async_job": True}
    on = client.post(url, json={**govde, "dry_run": True})
    assert on.status_code == 200 and captured == [] and olaylar == []
    resp = client.post(url, json={**govde, "confirm_token": on.json()["confirm_token"]})
    assert resp.status_code == 200
    assert olaylar == ["bosalt", "ram"]
    data = resp.json()
    assert data["job_id"] == "job_async_01"
    assert data["status"] == "running"
    assert data["en"] == "weathered sailor in rain"

    assert len(captured) == 1
    call = captured[0]
    assert call["subcommand"] == "gorsel"
    assert call["is_gpu"] is True
    assert call["has_on_finish"] is True
    assert call["args"][0] == "karakter"
    assert "--ad" in call["args"]
    assert "kahraman" in call["args"]


def test_cast_revise_async_job(monkeypatch, tmp_path: Path) -> None:
    film = _make_film(tmp_path)
    cand = film / "01_bible" / "referans" / "karakter" / "kahraman__kart_01.png"
    cand.write_bytes(b"\x89PNG\r\n\x1a\n")

    monkeypatch.setattr(guards, "FILMLER_DIR", tmp_path)
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
    monkeypatch.setattr(cast_route, "translate", lambda *_a, **_kw: "add wool coat")
    monkeypatch.setattr(cast_route, "unload_model", lambda: None)

    captured: list[dict[str, Any]] = []
    monkeypatch.setattr(cast_route.runner, "start_job", _fake_start_job(captured))

    rel = str(cand.relative_to(film))
    resp = client.post(
        "/api/projects/demo_async/cast/characters/kahraman/revise",
        json={"dosya": rel, "not_tr": "yun palto ekle", "async_job": True},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["job_id"] == "job_async_01"
    assert data["status"] == "running"
    assert data["talimat"] == "add wool coat"

    assert len(captured) == 1
    call = captured[0]
    assert call["subcommand"] == "gorsel"
    assert call["is_gpu"] is True
    assert call["has_on_finish"] is True
    assert call["args"][0] == "revize"
    assert "--talimat" in call["args"]
    assert "add wool coat" in call["args"]


def test_blender_router_mounted_on_app(monkeypatch) -> None:
    paths = set(app.openapi()["paths"].keys())
    assert "/api/projects/{slug}/blender/status" in paths
    assert "/api/projects/{slug}/shoot/blender/dry-run" in paths
    assert "/api/projects/{slug}/shoot/blender/start" in paths

    async def _fake_run_capture(sub: str, args: list[str], timeout: float = 30.0):
        assert sub == "blender"
        assert args == ["durum", "--json"]
        return 0, json.dumps({"ok": True, "surum": "4.3.2", "blender_path": "/Applications/Blender.app"}), ""

    monkeypatch.setattr(story_route.runner, "run_capture", _fake_run_capture)
    resp = client.get("/api/projects/demo_async/blender/status")
    assert resp.status_code == 200
    assert resp.json()["available"] is True
    assert resp.json()["version"] == "4.3.2"
