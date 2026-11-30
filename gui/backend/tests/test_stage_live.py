"""F2: stepper statuses are live and read-only; template mix.json is not 'SIRADAKI'."""
import hashlib
import json
import os
from pathlib import Path

from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.tests.film_root import NEW_FILM, ROOT

client = TestClient(app)


def _gui_stage(slug, sid):
    stages = client.get(f"/api/projects/{slug}/state").json()["gui_stages"]
    return next(s for s in stages if s["id"] == sid)


def _snapshot(film):
    out = {}
    for dp, _dn, files in os.walk(film):
        for f in files:
            p = os.path.join(dp, f)
            st = os.stat(p)
            out[p] = (st.st_mtime_ns, hashlib.md5(Path(p).read_bytes()).hexdigest())
    return out


def test_template_mix_json_is_not_siradaki(tmp_path):
    film = ROOT / NEW_FILM
    mix = film / "06_ses" / "mix" / "mix.json"
    original = mix.read_text(encoding="utf-8")
    try:
        assert json.loads(original)["katmanlar"] == []
        assert _gui_stage(NEW_FILM, "ses")["status"] == "bekliyor"
        mix.write_text(json.dumps({"katmanlar": [{"bus": "music", "at": 0}]}), encoding="utf-8")
        assert _gui_stage(NEW_FILM, "ses")["status"] == "SIRADAKI"
    finally:
        mix.write_text(original, encoding="utf-8")


def test_state_get_is_live_and_writes_nothing():
    film = ROOT / NEW_FILM
    state_md = film / "STATE.md"
    stale = state_md.read_text(encoding="utf-8") if state_md.exists() else None
    if stale is not None:
        state_md.write_text(stale.replace("| 0 Brief | tamam |", "| 0 Brief | bekliyor |"), encoding="utf-8")
    before = _snapshot(film)
    body = client.get(f"/api/projects/{NEW_FILM}/state").json()
    assert _snapshot(film) == before
    brief = next(s for s in body["backend_stages"] if s["key"].startswith("0 "))
    assert brief["status"] == "tamam"  # brief.md + territory exist: computed live, not parsed from STATE.md


def test_falls_back_to_state_md_when_live_compute_fails(monkeypatch):
    from gui.backend.readers import _core

    def boom(_film):
        raise RuntimeError("x")
    monkeypatch.setattr(_core, "_live_stages", boom)
    r = client.get(f"/api/projects/{NEW_FILM}/state")
    assert r.status_code == 200 and r.json()["gui_stages"]
