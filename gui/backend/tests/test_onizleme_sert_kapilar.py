"""I1: tek plan taslak onizlemesi sert kapilari (--kapi-atla ile) gecmez; yalniz secili plana bakar."""
import json

from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.guards import dry_run_store
from gui.backend.routes.shoot import ShootRequest, _build_shoot_argv
from gui.backend.tests.film_root import NEW_FILM, ROOT

client = TestClient(app)
SL = ROOT / NEW_FILM / "03_previz" / "shotlist.json"


def _onizleme(plan):
    return {"katman": "taslak", "sadece": plan, "onizleme": True}


def _isaretle(plan):
    orijinal = SL.read_text(encoding="utf-8")
    veri = json.loads(orijinal)
    veri["shots"] = [dict(s, keyframe_kontrol="gerekli") if s["id"] == plan else s for s in veri["shots"]]
    SL.write_text(json.dumps(veri), encoding="utf-8")
    return orijinal


def test_onizleme_argv_kapi_atla_icermez():
    argv = _build_shoot_argv(NEW_FILM, ShootRequest(**_onizleme("sc01_sh01")))
    assert "--kapi-atla" not in argv


def test_secili_plan_kontrol_gerekli_ise_onizleme_belirteci_verilmez():
    orijinal = _isaretle("sc01_sh02")
    try:
        r = client.post(f"/api/projects/{NEW_FILM}/shoot/dry-run", json=_onizleme("sc01_sh02"))
    finally:
        SL.write_text(orijinal, encoding="utf-8")
    data = r.json()
    assert r.status_code == 200
    assert data["confirm_token"] is None and data["gates_ok"] is False
    assert any("sc01_sh02" in b["sorun"] for b in data["preview_blockers"])
    assert data["closed_gates"] == data["preview_blockers"]


def test_baska_planin_isareti_onizlemeyi_engellemez():
    orijinal = _isaretle("sc01_sh02")
    try:
        r = client.post(f"/api/projects/{NEW_FILM}/shoot/dry-run", json=_onizleme("sc01_sh01"))
    finally:
        SL.write_text(orijinal, encoding="utf-8")
    data = r.json()
    assert data["preview_blockers"] == []
    assert data["gates_ok"] is (data["exit_code"] != 3)


class _GercekIsYok(Exception):
    """Kapi gecilirse GPU isi baslamadan durdurur (test asla gercek cekim baslatmaz)."""


def test_onizleme_start_secili_plan_isaretliyse_409(monkeypatch):
    from gui.backend.routes import shoot

    async def is_yok(*_a, **_k):
        raise _GercekIsYok()
    monkeypatch.setattr(shoot.runner, "start_job", is_yok)
    body = _onizleme("sc01_sh02")
    token = dry_run_store.issue(["cekim", *_build_shoot_argv(NEW_FILM, ShootRequest(**body))])
    orijinal = _isaretle("sc01_sh02")
    try:
        r = client.post(f"/api/projects/{NEW_FILM}/shoot/start", json={**body, "confirm_token": token})
    finally:
        SL.write_text(orijinal, encoding="utf-8")
        dry_run_store.consume(token)
    assert r.status_code == 409
    assert "sc01_sh02" in r.json()["detail"]
