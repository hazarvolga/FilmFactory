"""Bolgesel duzeltme bitince sonuc, duzeltilen karenin yerine yazilir (ilk kare ya da son kare)."""
import asyncio
import json
import shutil
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import storyboard as sb_route
from gui.backend.runner import JobRecord
from gui.backend.tests.film_root import ORDER_FILM, ROOT

client = TestClient(app)
BASE = f"/api/projects/{ORDER_FILM}"
FILM_DIR = ROOT / ORDER_FILM
PNG = b"\x89PNG\r\n\x1a\n"


def _run_edit(monkeypatch, sid: str, source_rel: str) -> None:
    body = {"shot_id": sid, "source_rel_path": source_rel, "mode": "duzelt", "box": {"x": 1, "y": 1, "w": 20, "h": 20},
            "instruction_en": "remove the sparks", "feather_px": 12}
    dry = client.post(f"{BASE}/keyframes/regional-edit", json={**body, "dry_run": True})
    assert dry.status_code == 200
    captured = {}

    async def fake_start_job(subcmd, argv, **kwargs):
        captured["on_finish"] = kwargs.get("on_finish")
        return JobRecord(job_id="re_1", subcommand=subcmd, command_label="re", argv=argv, is_gpu=True, slug=ORDER_FILM)

    monkeypatch.setattr(sb_route.runner, "start_job", fake_start_job)
    monkeypatch.setattr(sb_route.runner, "run_capture", AsyncMock(return_value=(0, "", "")))
    run = client.post(f"{BASE}/keyframes/regional-edit", json={**body, "dry_run": False, "confirm_token": dry.json()["confirm_token"]})
    assert run.status_code == 200
    src = FILM_DIR / source_rel
    (src.parent / f"{src.stem}_edit.png").write_bytes(PNG)
    asyncio.run(captured["on_finish"](0))


def test_end_frame_edit_updates_end_keyframe_not_start(monkeypatch):
    sl_path = FILM_DIR / "03_previz" / "shotlist.json"
    kf_dir = FILM_DIR / "03_previz" / "keyframes"
    kf_dir.mkdir(parents=True, exist_ok=True)
    orig_sl = sl_path.read_text(encoding="utf-8")
    existing_archives = {p.name for p in kf_dir.glob("_eski_v*")}
    sl = json.loads(orig_sl)
    sid = sl["shots"][0]["id"]
    start, end = kf_dir / f"{sid}__re_ilk.png", kf_dir / f"{sid}__re__bitis.png"
    made = [start, end, kf_dir / f"{start.stem}_edit.png", kf_dir / f"{end.stem}_edit.png"]
    try:
        start.write_bytes(PNG)
        end.write_bytes(PNG)
        start_rel, end_rel = f"03_previz/keyframes/{start.name}", f"03_previz/keyframes/{end.name}"
        sl["shots"][0] = {**sl["shots"][0], "keyframe": start_rel, "end_keyframe": end_rel}
        sl_path.write_text(json.dumps(sl), encoding="utf-8")

        _run_edit(monkeypatch, sid, end_rel)
        after = next(s for s in json.loads(sl_path.read_text(encoding="utf-8"))["shots"] if s["id"] == sid)
        assert after["end_keyframe"] == f"03_previz/keyframes/{end.stem}_edit.png"
        assert after["keyframe"] == start_rel

        _run_edit(monkeypatch, sid, start_rel)
        after = next(s for s in json.loads(sl_path.read_text(encoding="utf-8"))["shots"] if s["id"] == sid)
        assert after["keyframe"] == f"03_previz/keyframes/{start.stem}_edit.png"
        assert after["end_keyframe"] == f"03_previz/keyframes/{end.stem}_edit.png"
    finally:
        sl_path.write_text(orig_sl, encoding="utf-8")
        for path in made:
            path.unlink(missing_ok=True)
        for archive in kf_dir.glob("_eski_v*"):
            if archive.name not in existing_archives:
                shutil.rmtree(archive, ignore_errors=True)
            else:
                for name in (start.name, end.name):
                    (archive / name).unlink(missing_ok=True)
