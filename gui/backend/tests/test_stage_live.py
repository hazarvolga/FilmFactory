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


def _write_cut_fixture(film):
    rough = film / "05_kurgu" / "rough"
    rough.mkdir(parents=True, exist_ok=True)
    return rough


def test_ses_miks_pilot_mp4_kurguyla_eslesirse_tamam_bayatsa_siradaki(tmp_path):
    import importlib
    import sys

    from gui.backend.config import SINEMA_PY
    sys.path.insert(0, str(SINEMA_PY.parent))
    mk = importlib.import_module("_miks_kaynak")
    film = ROOT / NEW_FILM
    rough_dir = _write_cut_fixture(film)
    edit = film / "05_kurgu" / "edit.json"
    edit_before = edit.read_text(encoding="utf-8") if edit.exists() else None
    rough, miks = rough_dir / "zz_rough_v1.mp4", rough_dir / "zz_rough_v1_14LUFS.mp4"
    try:
        edit.parent.mkdir(parents=True, exist_ok=True)
        edit.write_text(json.dumps({"fps": 24, "klipler": [], "ses": []}), encoding="utf-8")
        rough.write_bytes(b"rough")
        miks.write_bytes(b"loud")
        assert _gui_stage(NEW_FILM, "ses")["status"] != "tamam"                  # imzasiz MP4 tamam sayilmaz
        mk.yaz(rough, film)
        mk.yaz_miks(miks, rough)
        s = _gui_stage(NEW_FILM, "ses")
        assert s["status"] == "tamam" and "kurguyla eslesiyor" in s["meta"]
        edit.write_text(json.dumps({"fps": 24, "klipler": [], "ses": [{"dosya": "06_ses/x.wav", "rol": "music"}]}), encoding="utf-8")
        s = _gui_stage(NEW_FILM, "ses")                                          # kurgu miksten sonra degisti
        assert s["status"] == "SIRADAKI" and "degismis" in s["meta"]
    finally:
        for p in (rough, miks, rough.with_name(rough.name + ".kaynak.json"), miks.with_name(miks.name + ".kaynak.json")):
            p.unlink(missing_ok=True)
        if edit_before is None:
            edit.unlink(missing_ok=True)
        else:
            edit.write_text(edit_before, encoding="utf-8")
