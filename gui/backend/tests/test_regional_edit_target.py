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


def _run_edit(monkeypatch, sid: str, source_rel: str, during=None) -> JobRecord:
    body = {"shot_id": sid, "source_rel_path": source_rel, "mode": "duzelt", "box": {"x": 1, "y": 1, "w": 20, "h": 20},
            "instruction_en": "remove the sparks", "feather_px": 12}
    dry = client.post(f"{BASE}/keyframes/regional-edit", json={**body, "dry_run": True})
    assert dry.status_code == 200
    captured = {}

    async def fake_start_job(subcmd, argv, **kwargs):
        captured["on_finish"] = kwargs.get("on_finish")
        captured["job"] = JobRecord(job_id="re_1", subcommand=subcmd, command_label="re", argv=argv, is_gpu=True, slug=ORDER_FILM)
        return captured["job"]

    monkeypatch.setattr(sb_route.runner, "start_job", fake_start_job)
    monkeypatch.setattr(sb_route.runner, "run_capture", AsyncMock(return_value=(0, "", "")))
    run = client.post(f"{BASE}/keyframes/regional-edit", json={**body, "dry_run": False, "confirm_token": dry.json()["confirm_token"]})
    assert run.status_code == 200
    src = FILM_DIR / source_rel
    (src.parent / f"{src.stem}_edit.png").write_bytes(PNG)
    if during:
        during()
    asyncio.run(captured["on_finish"](0))
    return captured["job"]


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


def _hazirla(sl_path, kf_dir, **alanlar):
    sl = json.loads(sl_path.read_text(encoding="utf-8"))
    sid = sl["shots"][0]["id"]
    start = kf_dir / f"{sid}__m_ilk.png"
    start.write_bytes(PNG)
    start_rel = f"03_previz/keyframes/{start.name}"
    sl["shots"][0] = {**sl["shots"][0], "keyframe": start_rel, **alanlar}
    sl_path.write_text(json.dumps(sl), encoding="utf-8")
    return sid, start, start_rel


def _temizle(sl_path, orig_sl, kf_dir, start, existing_archives):
    sl_path.write_text(orig_sl, encoding="utf-8")
    for path in (start, kf_dir / f"{start.stem}_edit.png", kf_dir / _baska_ad(start)):
        path.unlink(missing_ok=True)
    for archive in kf_dir.glob("_eski_v*"):
        if archive.name not in existing_archives:
            shutil.rmtree(archive, ignore_errors=True)
        else:
            (archive / start.name).unlink(missing_ok=True)


def _baska_ad(start):
    return f"{start.stem}__baska.png"


def test_m1_duzeltilen_karede_denetim_alanlari_korunur(monkeypatch):
    sl_path = FILM_DIR / "03_previz" / "shotlist.json"
    kf_dir = FILM_DIR / "03_previz" / "keyframes"
    kf_dir.mkdir(parents=True, exist_ok=True)
    orig_sl = sl_path.read_text(encoding="utf-8")
    existing = {p.name for p in kf_dir.glob("_eski_v*")}
    denetim = {"kisi": 1, "beklenen": 0}
    sid, start, start_rel = _hazirla(sl_path, kf_dir, keyframe_kontrol="gerekli", keyframe_denetim=denetim)
    try:
        _run_edit(monkeypatch, sid, start_rel)
        after = next(s for s in json.loads(sl_path.read_text(encoding="utf-8"))["shots"] if s["id"] == sid)
        assert after["keyframe"] == f"03_previz/keyframes/{start.stem}_edit.png"
        assert after["keyframe_kontrol"] == "gerekli" and after["keyframe_denetim"] == denetim
    finally:
        _temizle(sl_path, orig_sl, kf_dir, start, existing)


def test_m2_hedef_alan_is_surerken_degistiyse_yazilmaz_ve_uyarir(monkeypatch):
    sl_path = FILM_DIR / "03_previz" / "shotlist.json"
    kf_dir = FILM_DIR / "03_previz" / "keyframes"
    kf_dir.mkdir(parents=True, exist_ok=True)
    orig_sl = sl_path.read_text(encoding="utf-8")
    existing = {p.name for p in kf_dir.glob("_eski_v*")}
    sid, start, start_rel = _hazirla(sl_path, kf_dir)
    baska = kf_dir / _baska_ad(start)
    baska_rel = f"03_previz/keyframes/{baska.name}"

    def yonetmen_baska_kare_secer():
        baska.write_bytes(PNG)
        sl = json.loads(sl_path.read_text(encoding="utf-8"))
        sl["shots"] = [{**s, "keyframe": baska_rel} if s["id"] == sid else s for s in sl["shots"]]
        sl_path.write_text(json.dumps(sl), encoding="utf-8")
    try:
        job = _run_edit(monkeypatch, sid, start_rel, during=yonetmen_baska_kare_secer)
        after = next(s for s in json.loads(sl_path.read_text(encoding="utf-8"))["shots"] if s["id"] == sid)
        assert after["keyframe"] == baska_rel
        assert any("UYARI" in line and "yazilmadi" in line for line in job.logs)
    finally:
        _temizle(sl_path, orig_sl, kf_dir, start, existing)
