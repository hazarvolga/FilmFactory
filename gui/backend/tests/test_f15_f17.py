"""F15 (memory preflight rules, honest unload) and F17 (live project list cards)."""
import hashlib
import json
import os
import urllib.request
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from gui.backend import guards
from gui.backend.app import app
from gui.backend.readers import _core
from gui.backend.routes import oto as oto_route
from gui.backend.routes import system as system_route
from gui.backend.tests.film_root import NEW_FILM, ROOT

client = TestClient(app)


def _snapshot(film):
    out = {}
    for dp, _dn, files in os.walk(film):
        for f in files:
            p = os.path.join(dp, f)
            out[p] = (os.stat(p).st_mtime_ns, hashlib.md5(Path(p).read_bytes()).hexdigest())
    return out


# ---------- F15a: preflight rules ----------
def test_h3_rule_unchanged():
    with pytest.raises(HTTPException) as e:
        guards.check_ram_preflight({"ram": {"available_gb": 22.7, "mlx_serve_rss_gb": 0.5}})
    assert e.value.status_code == 412 and "H3 kurali" in e.value.detail
    with pytest.raises(HTTPException):
        guards.check_ram_preflight({"ram": {"available_gb": 40.0, "mlx_serve_rss_gb": 5.5}})
    guards.check_ram_preflight({"ram": {"available_gb": 30.0, "mlx_serve_rss_gb": 1.0}})


def test_light_rule_ignores_h3_threshold_and_names_itself():
    guards.check_ram_preflight({"ram": {"available_gb": 22.7, "mlx_serve_rss_gb": 5.5}}, h3=False)
    with pytest.raises(HTTPException) as e:
        guards.check_ram_preflight({"ram": {"available_gb": 5.0, "mlx_serve_rss_gb": 0.0}}, h3=False)
    assert e.value.status_code == 412 and "hafif kural" in e.value.detail


def test_film_has_h3_shots(tmp_path):
    (tmp_path / "03_previz").mkdir()
    sl = tmp_path / "03_previz" / "shotlist.json"
    sl.write_text(json.dumps({"shots": [{"id": "A", "engine": "kod"}]}), encoding="utf-8")
    assert guards.film_has_h3_shots(tmp_path) is False
    sl.write_text(json.dumps({"shots": [{"id": "A", "engine": "kod"}, {"id": "B"}]}), encoding="utf-8")
    assert guards.film_has_h3_shots(tmp_path) is True
    assert guards.film_has_h3_shots(tmp_path / "yok") is True   # no plan yet: conservative H3


def _start_oto(monkeypatch, shots, durak):
    film = ROOT / NEW_FILM
    sl_path = film / "03_previz" / "shotlist.json"
    orig = sl_path.read_text(encoding="utf-8")
    sl = json.loads(orig)
    sl["shots"] = shots
    sl_path.write_text(json.dumps(sl), encoding="utf-8")
    seen = []
    monkeypatch.setattr(oto_route, "unload_mlx_and_wait", lambda: {"unloaded": [], "count": 0})
    monkeypatch.setattr(
        oto_route, "collect_telemetry",
        AsyncMock(return_value={"ram": {"available_gb": 22.7, "mlx_serve_rss_gb": 0.5}}),
    )
    real = oto_route.check_ram_preflight

    def spy(tel, **kw):
        seen.append(kw.get("h3", True))
        return real(tel, **kw)

    monkeypatch.setattr(oto_route, "check_ram_preflight", spy)

    async def fake_start(_cmd, _argv, **kw):
        await kw["pre_start"]()
        return type("J", (), {"job_id": "j1"})()

    monkeypatch.setattr(oto_route.runner, "start_job", fake_start)
    try:
        return client.post(f"/api/projects/{NEW_FILM}/oto/start", json={"durak": durak, "dry_run": False}), seen
    finally:
        sl_path.write_text(orig, encoding="utf-8")


def test_oto_code_only_film_uses_light_rule(monkeypatch):
    r, seen = _start_oto(monkeypatch, [{"id": "K1", "engine": "kod"}], 2)
    assert r.status_code == 200 and seen == [False]


def test_oto_h3_film_keeps_h3_rule(monkeypatch):
    r, seen = _start_oto(monkeypatch, [{"id": "H1", "engine": "h3"}], 2)
    assert seen == [True]
    assert r.status_code == 412 and "H3 kurali" in r.json()["detail"]


# ---------- F15b: honest unload ----------
def test_unload_reports_held_memory(monkeypatch):
    monkeypatch.setattr(system_route, "unload_mlx_and_wait", lambda: {"unloaded": [], "count": 0})
    monkeypatch.setattr(system_route, "collect_telemetry", AsyncMock(return_value={"ram": {}}))
    monkeypatch.setattr(system_route, "_current_mlx_rss_gb", lambda: 5.5)
    monkeypatch.setattr(system_route, "mlx_rss_limit_gb", lambda: 4.0)
    body = client.post("/api/system/mlx/unload").json()
    assert body["unloaded"] == [] and body["bellek_serbest_birakilmadi"] is True
    assert body["mlx_rss_held_gb"] == 5.5 and "yeniden baslatin" in body["bellek_ipucu"]


def test_unload_reports_freed_memory(monkeypatch):
    rss = iter([5.5, 0.4])
    monkeypatch.setattr(system_route, "unload_mlx_and_wait", lambda: {"unloaded": ["m"], "count": 1})
    monkeypatch.setattr(system_route, "collect_telemetry", AsyncMock(return_value={"ram": {}}))
    monkeypatch.setattr(system_route, "_current_mlx_rss_gb", lambda: next(rss))
    monkeypatch.setattr(system_route, "mlx_rss_limit_gb", lambda: 4.0)
    body = client.post("/api/system/mlx/unload").json()
    assert body["bellek_serbest_birakilmadi"] is False and body["mlx_rss_freed_gb"] == 5.1
    assert "bellek_ipucu" not in body


def test_unload_never_posts_anything_but_unload_model(monkeypatch):
    calls = []

    class R:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return json.dumps({"data": [{"id": "m", "loaded": False, "state": "unloaded", "bytes_resident": 0}]}).encode()

    def fake_open(req, timeout=0):
        calls.append(getattr(req, "full_url", req))
        return R()

    monkeypatch.setattr(urllib.request, "urlopen", fake_open)
    assert guards.unload_mlx_and_wait(0)["count"] == 0
    assert all(str(c).endswith("/v1/models") for c in calls)


# ---------- F17: live list cards ----------
def _card(slug):
    return next(p for p in client.get("/api/projects").json()["projects"] if p["slug"] == slug)


def test_list_uses_live_stage_not_stale_state_md():
    film = ROOT / NEW_FILM
    state_md = film / "STATE.md"
    orig = state_md.read_text(encoding="utf-8")
    try:
        stale = "# STATE: Eski\n\n| Asama | Durum | Kanit |\n|---|---|---|\n| 0 Brief | SIRADAKI | eski |\n"
        state_md.write_text(stale, encoding="utf-8")
        live = _core._live_stages(film)
        want = next((s["key"] for s in live if s["status"] == "SIRADAKI"), live[-1]["key"])
        before = _snapshot(film)
        card = _card(NEW_FILM)
        assert _snapshot(film) == before          # list never writes (STATE.md included)
        assert card["current_stage"] == want
        assert card["shot_count"] == len(json.loads((film / "03_previz" / "shotlist.json").read_text())["shots"])
    finally:
        state_md.write_text(orig, encoding="utf-8")


def test_stage_cache_hits_then_invalidates_on_mtime(monkeypatch):
    film = ROOT / NEW_FILM
    _core._STAGE_CACHE.clear()
    n = {"c": 0}
    real = _core._live_stages

    def counting(fd):
        n["c"] += 1 if Path(fd).name == NEW_FILM else 0
        return real(fd)

    monkeypatch.setattr(_core, "_live_stages", counting)
    _card(NEW_FILM)
    _card(NEW_FILM)
    assert n["c"] == 1
    onay = film / "onaylar.json"
    existed = onay.exists()
    orig = onay.read_text(encoding="utf-8") if existed else None
    try:
        if not existed:
            onay.write_text("{}", encoding="utf-8")
        else:
            os.utime(onay, ns=(onay.stat().st_atime_ns, onay.stat().st_mtime_ns + 5_000_000_000))
        _card(NEW_FILM)
        assert n["c"] == 2
    finally:
        if existed:
            onay.write_text(orig, encoding="utf-8")
        else:
            onay.unlink(missing_ok=True)


def test_list_falls_back_to_state_md_on_live_error(monkeypatch):
    _core._STAGE_CACHE.clear()

    def boom(_fd):
        raise RuntimeError("x")

    monkeypatch.setattr(_core, "_live_stages", boom)
    assert _card(NEW_FILM)["current_stage"]
    _core._STAGE_CACHE.clear()
