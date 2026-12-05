"""TDD tests for storage, security, GPU/lifecycle, and telemetry/MCP audit fixes."""

from __future__ import annotations

import asyncio
import csv
import importlib.util
import json
import logging
import re
import sys
import threading
import types
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from gui.backend import editors, guards
from gui.backend.app import _lifespan, app
from gui.backend.routes import cast as cast_route
from gui.backend.routes import oto as oto_route
from gui.backend.routes import queue as queue_route
from gui.backend.routes import shoot as shoot_route
from gui.backend.routes import system as sys_route
from gui.backend.runner import JobRecord, SinemaRunner


def _make_film(tmp_path: Path, slug: str = "audit-film", aspect: str = "16:9") -> Path:
    filmler = tmp_path / "Filmler"
    film = filmler / slug
    (film / "00_brief").mkdir(parents=True)
    (film / "01_bible" / "referans" / "nesne").mkdir(parents=True)
    (film / "03_previz").mkdir(parents=True)
    (film / "04_cekim" / "takes").mkdir(parents=True)
    (film / "05_kurgu").mkdir(parents=True)
    (film / "06_ses" / "muzik" / "cues" / "1M1").mkdir(parents=True)
    (film / "continuity.json").write_text(
        json.dumps({
            "characters": {"kahraman": {"description": "hero", "glb": "01_bible/referans/karakter/_glb/kahraman.glb",
                                        "kaynak_glb": "blender", "glb_turetildigi": "hunyuan3d-2.1"}},
            "locations": {"meydan": {"description": "square"}},
            "objects": {"kilic": {"description": "sword", "glb": "01_bible/referans/nesne/_glb/kilic.glb"}},
            "time_of_day": {"gece": {"description": "night"}},
        }),
        encoding="utf-8",
    )
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({
            "film": slug,
            "fps": 24,
            "aspect": aspect,
            "shots": [
                {"id": "sc01_sh01", "duration_s": 5.0, "engine": "kod", "kod_sablon": "sahne3d"},
            ],
        }),
        encoding="utf-8",
    )
    (film / "06_ses" / "cue_sheet.json").write_text(
        json.dumps({"fps": 24, "cues": [{"id": "1M1", "tema": "A", "prompt": "dark pulse"}]}),
        encoding="utf-8",
    )
    return film


# ---------------------------------------------------------------- 1. Locked atomic writer & editors.py


def test_atomic_write_text_uses_lock_and_survives_concurrent_writes(tmp_path: Path):
    target = tmp_path / "state.json"
    errors: list[Exception] = []

    def _writer(idx: int) -> None:
        try:
            for j in range(10):
                editors.atomic_write_json(target, {"worker": idx, "iter": j})
        except Exception as exc:  # noqa: BLE001 - thread hatasi toplanip dogrulanir
            errors.append(exc)

    threads = [threading.Thread(target=_writer, args=(i,)) for i in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert errors == []
    assert target.exists()
    assert (tmp_path / "state.json.lock").exists()
    assert (tmp_path / "state.json.bak").exists()
    parsed = json.loads(target.read_text(encoding="utf-8"))
    assert "worker" in parsed and "iter" in parsed
    # No stale .tmp.* files left behind
    assert list(tmp_path.glob(".state.json.*")) == []


def test_save_continuity_preserves_glb_and_upload_glb_persists(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    film = _make_film(tmp_path)
    monkeypatch.setattr(guards, "FILMLER_DIR", tmp_path / "Filmler")

    # Stale client omits "glb": save_continuity must preserve it from disk
    editors.save_continuity("audit-film", {
        "characters": {"kahraman": {"description": "updated hero"}},
        "objects": {"kilic": {"description": "updated sword"}},
    })
    saved = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    assert saved["characters"]["kahraman"]["glb"] == "01_bible/referans/karakter/_glb/kahraman.glb"
    # E14: GLB uretim izi sunucu alanidir; bayat form kaydi lisans izini silmez
    assert saved["characters"]["kahraman"]["kaynak_glb"] == "blender"
    assert saved["characters"]["kahraman"]["glb_turetildigi"] == "hunyuan3d-2.1"
    assert saved["objects"]["kilic"]["glb"] == "01_bible/referans/nesne/_glb/kilic.glb"

    # Uploading a new GLB for an existing location must persist its "glb" link
    client = TestClient(app)
    r = client.post(
        "/api/projects/audit-film/cast/upload-glb",
        params={"group": "locations", "name": "meydan"},
        content=b"glTF" + b"\x02\x00\x00\x00" + b"\x00" * 32,
        headers={"Content-Type": "model/gltf-binary"},
    )
    assert r.status_code == 200
    saved2 = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    assert saved2["locations"]["meydan"]["glb"] == "01_bible/referans/mekan/_glb/meydan.glb"
    assert saved2["locations"]["meydan"]["kaynak_glb"] == "yukleme"      # E14: Hunyuan izi yuklemeyle kalkar
    assert "glb_turetildigi" not in saved2["locations"]["meydan"]


def test_sync_edit_clips_supports_9x16_resolution(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    film = _make_film(tmp_path, aspect="9:16")
    monkeypatch.setattr(guards, "FILMLER_DIR", tmp_path / "Filmler")
    csv_path = film / "04_cekim" / "take-log.csv"
    editors._write_take_log_atomic(
        csv_path,
        ["shot", "take", "karar"],
        [{"shot": "sc01_sh01", "take": "sc01_sh01__t1", "karar": "SECILDI"}],
    )

    res = editors.sync_edit_clips_from_selected("audit-film", force=True)
    assert res["synced"] is True
    edit_data = json.loads((film / "05_kurgu" / "edit.json").read_text(encoding="utf-8"))
    assert edit_data["cozunurluk"] == [1080, 1920]


def test_update_shot_meta_returns_sahne3d_yazi_duration_s(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    _make_film(tmp_path)
    monkeypatch.setattr(guards, "FILMLER_DIR", tmp_path / "Filmler")

    res = editors.update_shot_meta(
        "audit-film",
        "sc01_sh01",
        sahne3d={"kamera": "orbit", "ortam": "altin_saat"},
        yazi={"baslik": "Kule", "alt": "2026", "konum": "sag"},
        duration_s=8.5,
    )
    assert res["sahne3d"] == {"kamera": "orbit", "ortam": "altin_saat"}
    assert res["yazi"] == {"baslik": "Kule", "alt": "2026", "konum": "sag"}
    assert res["duration_s"] == 8.5


# ---------------------------------------------------------------- 2. Security & input validation


def test_queue_rejects_destructive_and_arbitrary_paths_accepts_safe(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    _make_film(tmp_path)
    monkeypatch.setattr(guards, "FILMLER_DIR", tmp_path / "Filmler")
    monkeypatch.setattr(queue_route, "FILMLER_DIR", tmp_path / "Filmler")
    monkeypatch.setattr(queue_route, "FILMFACTORY_ROOT", tmp_path)
    monkeypatch.setattr(queue_route.runner, "run_capture", AsyncMock(return_value=(0, "ok", "")))
    monkeypatch.setattr(queue_route, "read_queue", lambda: {"items": []})

    client = TestClient(app)

    bad_commands = [
        ["arsiv", "Filmler/audit-film", "--kalici"],
        ["cekim", "/etc/passwd"],
        ["cekim", "Filmler/../../etc/passwd"],
        ["cekim", "Filmler/audit-film", "--kalici"],
        ["bitir", "upscale", "/etc/passwd", "-o", "/tmp/out.mp4"],
        ["kuyruk", "temizle"],
    ]
    for cmd in bad_commands:
        r = client.post("/api/queue/items", json={"ad": "bad", "komut": cmd})
        assert r.status_code in (400, 422), f"Expected 400/422 for {cmd}, got {r.status_code}"

    r_ok = client.post(
        "/api/queue/items",
        json={"ad": "ok", "komut": ["cekim", "Filmler/audit-film", "--katman", "taslak", "--sadece", "sc01_sh01"]},
    )
    assert r_ok.status_code == 200


def test_save_edit_validates_paths_and_writes_atomically(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    film = _make_film(tmp_path)
    monkeypatch.setattr(guards, "FILMLER_DIR", tmp_path / "Filmler")
    client = TestClient(app)

    r_bad_take = client.put(
        "/api/projects/audit-film/edit",
        json={"klipler": [{"shot": "sc01_sh01", "take": "../../etc/passwd"}]},
    )
    assert r_bad_take.status_code == 403

    r_bad_ses = client.put(
        "/api/projects/audit-film/edit",
        json={"klipler": [], "ses": [{"dosya": "/etc/passwd", "at": 0.0}]},
    )
    assert r_bad_ses.status_code == 403

    r_ok = client.put(
        "/api/projects/audit-film/edit",
        json={
            "klipler": [{"shot": "sc01_sh01", "take": "04_cekim/takes/sc01_sh01__t1.mp4"}],
            "ses": [{"dosya": "06_ses/muzik/MX_tam.wav", "at": 0.0}],
        },
    )
    assert r_ok.status_code == 200
    assert (film / "05_kurgu" / "edit.json.lock").exists()


def test_music_shoot_storyboard_input_validation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    _make_film(tmp_path)
    monkeypatch.setattr(guards, "FILMLER_DIR", tmp_path / "Filmler")
    client = TestClient(app)

    # music: bad cue_id & bad dosya
    assert client.post("/api/projects/audit-film/music/cues/bad;id/tempo").status_code == 422
    assert client.post(
        "/api/projects/audit-film/music/cues/1M1/select",
        json={"dosya": "../../etc/passwd"},
    ).status_code == 403
    assert client.post(
        "/api/projects/audit-film/music/cues/1M1/repaint",
        json={"dosya": "/etc/passwd", "bas": 0.0, "son": 5.0},
    ).status_code == 403

    # shoot: bad sadece & bad seed
    assert client.post(
        "/api/projects/audit-film/shoot/dry-run",
        json={"katman": "taslak", "sadece": "../bad"},
    ).status_code == 400
    assert client.post(
        "/api/projects/audit-film/shoot/dry-run",
        json={"katman": "taslak", "seed": "42;rm -rf /"},
    ).status_code == 400

    # storyboard: bad shot_id
    assert client.patch(
        "/api/projects/audit-film/shots/bad shot/meta",
        json={"engine": "kod"},
    ).status_code == 422
    assert client.post(
        "/api/projects/audit-film/keyframes/generate",
        json={"shot_id": "../evil", "dry_run": True},
    ).status_code == 422


# ---------------------------------------------------------------- 3. GPU lock, preflight & process lifecycle


def test_gpu_coordinator_prevents_toctou_race(monkeypatch: pytest.MonkeyPatch):
    coord = guards.GPUJobCoordinator()

    def _slow_detect() -> None:
        import time
        time.sleep(0.05)

    monkeypatch.setattr(guards, "detect_external_gpu_process", _slow_detect)
    monkeypatch.setattr(coord, "_read_lockfile", lambda: None)

    async def _run() -> list[str]:
        async def _try(jid: str) -> str:
            try:
                await coord.acquire(jid, jid)
                return f"ok:{jid}"
            except HTTPException as exc:
                return f"err:{exc.status_code}"

        results = await asyncio.gather(_try("j1"), _try("j2"))
        coord.release("j1")
        coord.release("j2")
        return results

    results = asyncio.run(_run())
    assert sorted(results) == ["err:409", "ok:j1"] or sorted(results) == ["err:409", "ok:j2"]


def test_oto_step_sets_is_gpu_and_durak2_enforces_ram_preflight(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    _make_film(tmp_path)
    monkeypatch.setattr(guards, "FILMLER_DIR", tmp_path / "Filmler")
    monkeypatch.setattr(oto_route, "brief_autofill", lambda _s: [])

    fake_job = JobRecord(job_id="oto-gpu", subcommand="oto", command_label="oto", argv=["oto"], is_gpu=True)

    async def _fake_start(*_args, pre_start=None, **_kwargs):
        if pre_start is not None:
            await pre_start()
        return fake_job

    mock_start = AsyncMock(side_effect=_fake_start)
    monkeypatch.setattr(oto_route.runner, "start_job", mock_start)

    client = TestClient(app)

    # Next step is GPU step ("keyframes") -> is_gpu=True
    monkeypatch.setattr(
        oto_route.runner,
        "run_capture",
        AsyncMock(return_value=(0, json.dumps({"sonraki_adim": "keyframes", "aktif_durak": 1}), "")),
    )
    r_step = client.post("/api/projects/audit-film/oto/step", json={"onayla": True})
    assert r_step.status_code == 200
    assert mock_start.call_args.kwargs["is_gpu"] is True

    # Durak 2 start with insufficient RAM -> 412
    unloaded: list[int] = []
    monkeypatch.setattr(oto_route, "unload_mlx_and_wait", lambda: unloaded.append(1) or {"unloaded": [], "count": 0})
    monkeypatch.setattr(
        oto_route,
        "collect_telemetry",
        AsyncMock(return_value={"ram": {"available_gb": 5.0, "mlx_serve_rss_gb": 8.0}}),  # film is code-only: light rule (min 8 GB)
    )
    r_low = client.post("/api/projects/audit-film/oto/start", json={"durak": 2, "dry_run": False})
    assert r_low.status_code == 412
    assert unloaded == [1]


def test_cast_gorsel_guards_with_gpu_coordinator(monkeypatch: pytest.MonkeyPatch):
    coord = guards.GPUJobCoordinator()
    monkeypatch.setattr(cast_route, "gpu_coordinator", coord)
    monkeypatch.setattr(cast_route, "_unload_image_model", lambda: None)
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
    monkeypatch.setattr(coord, "_read_lockfile", lambda: None)

    async def _run() -> None:
        await coord.acquire("existing-job", "existing")
        try:
            with pytest.raises(HTTPException) as exc_info:
                await cast_route._gorsel(["karakter", "x"])
            assert exc_info.value.status_code == 409
        finally:
            coord.release("existing-job")

    asyncio.run(_run())


def test_runner_eviction_on_finish_logging_and_shutdown(caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch):
    r = SinemaRunner()
    r._gecmis_siniri = 2
    monkeypatch.setattr(r, "_validate_subcommand", lambda _s: None)

    async def _run() -> None:
        # Pre-fill 2 finished jobs and verify eviction when a 3rd starts
        r._jobs["old1"] = JobRecord(job_id="old1", subcommand="durum", command_label="1", argv=[], is_gpu=False, status="done")
        r._jobs["old2"] = JobRecord(job_id="old2", subcommand="durum", command_label="2", argv=[], is_gpu=False, status="done")
        r._recent_ids.appendleft("old1")
        r._recent_ids.appendleft("old2")

        class _FakeProc:
            pid = 999999
            returncode = 0

            class _Out:
                async def readline(self) -> bytes:
                    return b""

            stdout = _Out()

            async def wait(self) -> int:
                return 0

        monkeypatch.setattr(asyncio, "create_subprocess_exec", AsyncMock(return_value=_FakeProc()))

        def _boom(_code: int) -> None:
            raise RuntimeError("callback exploded")

        with caplog.at_level(logging.ERROR):
            job = await r.start_job("durum", [], label="new", on_finish=_boom)
            await asyncio.sleep(0.05)

        assert "old1" not in r._jobs
        assert job.job_id in r._jobs
        assert any("on_finish callback failed" in rec.message for rec in caplog.records)

        # Shutdown terminates an active child process
        real_proc = await asyncio.create_subprocess_exec(
            sys.executable, "-c", "import time; time.sleep(30)",
            start_new_session=True,
        )
        active_job = JobRecord(job_id="sleep1", subcommand="durum", command_label="sleep", argv=[], is_gpu=False, proc=real_proc)
        r._jobs["sleep1"] = active_job
        await r.shutdown(grace_seconds=2.0)
        assert real_proc.returncode is not None

    asyncio.run(_run())


def test_app_lifespan_invokes_shutdown_hooks(monkeypatch: pytest.MonkeyPatch):
    calls: list[str] = []
    monkeypatch.setattr(sys_route, "stop_telemetry_hub", AsyncMock(side_effect=lambda: calls.append("telemetry")))
    monkeypatch.setattr(app.router, "lifespan_context", _lifespan)
    from gui.backend import app as app_mod
    monkeypatch.setattr(app_mod.runner, "shutdown", AsyncMock(side_effect=lambda: calls.append("runner")))

    async def _run() -> None:
        async with _lifespan(app):
            pass

    asyncio.run(_run())
    assert calls == ["telemetry", "runner"]


# ---------------------------------------------------------------- 4. External take, SSE telemetry & MCP sync


def test_external_take_upload_id_demotion_kapi_and_rank(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    film = _make_film(tmp_path)
    monkeypatch.setattr(guards, "FILMLER_DIR", tmp_path / "Filmler")
    monkeypatch.setattr(shoot_route, "_probe_video_meta", lambda _p: (1920, 1080, 120, 5.0))
    monkeypatch.setattr(shoot_route.runner, "run_capture", AsyncMock(return_value=(0, "", "")))

    # Seed an existing SECILDI take for sc01_sh01
    csv_path = film / "04_cekim" / "take-log.csv"
    editors._write_take_log_atomic(
        csv_path,
        shoot_route._TAKE_LOG_COLS,
        [{
            "shot": "sc01_sh01",
            "katman": "orta",
            "kapi": "GECTI",
            "take": "sc01_sh01__orta__old",
            "karar": "SECILDI",
        }],
    )

    client = TestClient(app)
    r = client.post(
        "/api/projects/audit-film/dailies/upload-take",
        params={"shot_id": "sc01_sh01", "source": "higgsfield"},
        content=b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 244,
    )
    assert r.status_code == 200
    take_id = r.json()["take_id"]
    assert re.fullmatch(r"sc01_sh01__harici_higgsfield__\d{8}_\d{6}_[0-9a-f]{4}", take_id)

    with csv_path.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    old_row = next(row for row in rows if row["take"] == "sc01_sh01__orta__old")
    new_row = next(row for row in rows if row["take"] == take_id)
    assert old_row["karar"] == "YEDEK"
    assert new_row["karar"] == "SECILDI"
    assert new_row["kapi"] == "GECTI"
    assert editors._KATMAN_RANK["harici"] > editors._KATMAN_RANK["orta"]


def test_telemetry_hub_shares_single_sampler_across_subscribers(monkeypatch: pytest.MonkeyPatch):
    call_count = 0

    async def _fake_collect() -> dict[str, Any]:
        nonlocal call_count
        call_count += 1
        return {"tick": call_count}

    monkeypatch.setattr(sys_route, "collect_telemetry", _fake_collect)
    hub = sys_route._TelemetryHub(interval_s=0.05)

    async def _run() -> None:
        q1 = hub.subscribe()
        q2 = hub.subscribe()
        v1 = await asyncio.wait_for(q1.get(), timeout=1.0)
        v2 = await asyncio.wait_for(q2.get(), timeout=1.0)
        assert v1 == v2 == {"tick": 1}
        assert call_count == 1
        hub.unsubscribe(q1)
        hub.unsubscribe(q2)
        await hub.stop()

    asyncio.run(_run())


def test_mcp_summary_matches_all_41_tools_and_dynamic_port(monkeypatch: pytest.MonkeyPatch):
    mcp_path = Path(__file__).resolve().parents[3] / "mcp" / "filmfactory_mcp.py"
    spec = importlib.util.spec_from_file_location("filmfactory_mcp_check", mcp_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    registered = {t.name for t in mod.mcp._tool_manager.list_tools()}
    summarized = {name for name, _ in sys_route._MCP_TOOLS_SUMMARY}
    assert len(registered) == 41   # Paket1 fix 1: kod_render_onizle; Faz E4: kadro_onizleme_onizle; prompt_zengin x3
    assert summarized == registered

    monkeypatch.setattr(sys_route, "HOST", "127.0.0.1")
    monkeypatch.setattr(sys_route, "PORT", 9911)
    status = sys_route._collect_mcp_status()
    assert status["api_url"] == "http://127.0.0.1:9911"
    assert "http://127.0.0.1:9911" in status["json_snippet"]
    assert "http://127.0.0.1:9911" in status["toml_snippet"]


def test_test_cloud_api_does_not_mutate_bulut_motor_global(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(sys_route, "_USER_CFG_DIR", tmp_path)
    monkeypatch.setattr(sys_route, "_CLOUD_APIS_PATH", tmp_path / "cloud_apis.json")
    (tmp_path / "cloud_apis.json").write_text(json.dumps({"google_ai": "AIzaSyTestCloudKey_123456"}), encoding="utf-8")

    sentinel = Path("/original/cloud_apis.json")
    seen_paths: list[Path] = []

    fake_bm = types.SimpleNamespace(
        CLOUD_APIS_PATH=sentinel,
        test_baglanti=lambda provider: (seen_paths.append(fake_bm.CLOUD_APIS_PATH) or {"ok": True, "message": "ok"}),
    )
    monkeypatch.setattr(sys_route, "_import_bulut_motor", lambda: fake_bm)

    client = TestClient(app)
    r = client.post("/api/system/cloud-apis/google_ai/test")
    assert r.status_code == 200
    assert seen_paths == [sentinel]
    assert fake_bm.CLOUD_APIS_PATH == sentinel
