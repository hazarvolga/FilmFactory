"""API contract and guardrail tests for FilmFactory Studio GUI backend (fixture film root, see film_root.py)."""
import json
import sys

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.config import GUI_DIST_DIR
from gui.backend.tests.film_root import (
    LEGACY_FILM,
    NEW_FILM,
    ROOT,
    SCRIPTS,
    approve_intent,
)

sys.path.insert(0, str(SCRIPTS))
import _ortak

client = TestClient(app)
_ARAYUZ_YOK = pytest.mark.skipif(
    not (GUI_DIST_DIR / "index.html").exists(),
    reason="gui/frontend/dist derlenmemis (CI backend isi frontend derlemez)",
)
GATES_OK = {"bakis_yonu": True, "anatomi": True, "fizik": True}


def _approvals_file(slug):
    return json.loads((ROOT / slug / "onaylar.json").read_text(encoding="utf-8"))


def _gate(slug, shot, gates):
    return client.patch(f"/api/projects/{slug}/shots/{shot}/gate", json={"gates": gates})


def _shot(slug, shot_id):
    shots = client.get(f"/api/projects/{slug}/storyboard").json()["shots"]
    return next(s for s in shots if s["id"] == shot_id)


# ---------------------------------------------------------------- existing contract
def test_health_reports_installed_skill_version():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert r.json()["sinema_version"] == _ortak.SURUM


def test_doctor_reports_ace_step_capabilities():
    doc = client.get("/api/system/doctor")
    assert doc.status_code == 200
    assert "ace_step_capabilities" in doc.json()


def test_projects_list_and_storyboard_read_from_film_root():
    slugs = [p["slug"] for p in client.get("/api/projects").json()["projects"]]
    assert NEW_FILM in slugs and LEGACY_FILM in slugs
    sb = client.get(f"/api/projects/{NEW_FILM}/storyboard").json()
    assert sb["aspect"] == "16:9" and len(sb["shots"]) == 2


def test_music_read_lists_cues():
    mus = client.get(f"/api/projects/{NEW_FILM}/music")
    assert mus.status_code == 200
    assert [c["id"] for c in mus.json()["cues"]] == ["1M1"]


def test_fsq_cover_and_repaint_guards():
    r_gen = client.post(f"/api/projects/{NEW_FILM}/music/cues/1M1/generate",
                        json={"mod": "cover", "aday": 1, "dry_run": True})
    assert r_gen.status_code == 409
    r_rep = client.post(f"/api/projects/{NEW_FILM}/music/cues/1M1/repaint",
                        json={"dosya": "06_ses/muzik/cues/1M1/aday_s403.wav", "bas": 10.0, "son": 15.0})
    assert r_rep.status_code == 409


def test_shoot_start_requires_dry_run_confirm_token():
    r = client.post(f"/api/projects/{NEW_FILM}/shoot/start", json={"katman": "taslak", "sadece": "sc01_sh01"})
    assert r.status_code == 428


def test_path_sandbox_blocks_traversal():
    assert client.get("/api/projects/..%2F..%2Fetc/storyboard").status_code in (400, 404)
    assert client.get(f"/api/media/{NEW_FILM}/../../AGENTS.md").status_code in (403, 404)


@_ARAYUZ_YOK
def test_spa_index_served():
    r = client.get("/")
    assert r.status_code == 200
    assert "AffeXFILM" in r.text


@_ARAYUZ_YOK
def test_spa_index_is_not_cached_so_new_builds_show_without_hard_refresh():
    assert "no-cache" in client.get("/").headers.get("cache-control", "")


# ---------------------------------------------------------------- approval record (onaylar.json)
def test_new_film_keyframes_start_unchecked():
    shot = _shot(NEW_FILM, "sc01_sh01")
    assert shot["approval_status"] == "eksik"
    assert shot["gates"] == {"bakis_yonu": False, "anatomi": False, "fizik": False}


def test_legacy_film_unchecked_until_director_ticks_and_writes_no_approval_file():
    # I3: denetlenmemis kare "gecti" sayilmaz (eski GUI varsayilani tam isaretliydi).
    shot = _shot(LEGACY_FILM, "sc01_sh01")
    assert shot["gates"] == {"bakis_yonu": False, "anatomi": False, "fizik": False}
    assert shot["gates_kayitli"] is False
    assert _gate(LEGACY_FILM, "sc01_sh01", GATES_OK).status_code == 200
    assert not (ROOT / LEGACY_FILM / "onaylar.json").exists()


def test_partial_ticks_do_not_record_an_approval():
    r = _gate(NEW_FILM, "sc01_sh02", {"bakis_yonu": True, "anatomi": False, "fizik": False})
    assert r.status_code == 200
    assert "sc01_sh02" not in _approvals_file(NEW_FILM)["onaylar"].get("keyframe", {})
    assert _shot(NEW_FILM, "sc01_sh02")["gates"]["bakis_yonu"] is True


def test_three_ticks_record_keyframe_approval_and_untick_revokes_it():
    assert _gate(NEW_FILM, "sc01_sh01", GATES_OK).status_code == 200
    assert "sc01_sh01" in _approvals_file(NEW_FILM)["onaylar"]["keyframe"]
    assert _shot(NEW_FILM, "sc01_sh01")["approval_status"] == "ok"
    assert _gate(NEW_FILM, "sc01_sh01", {**GATES_OK, "anatomi": False}).status_code == 200
    assert "sc01_sh01" not in _approvals_file(NEW_FILM)["onaylar"]["keyframe"]
    assert _shot(NEW_FILM, "sc01_sh01")["approval_status"] == "eksik"


def test_changed_keyframe_shows_stale_and_unchecked():
    _gate(NEW_FILM, "sc01_sh01", GATES_OK)
    kf = ROOT / NEW_FILM / "03_previz" / "keyframes" / "sc01_sh01__taslak__s42.png"
    eski = kf.read_bytes()
    kf.write_bytes(b"yeniden uretildi")
    try:
        shot = _shot(NEW_FILM, "sc01_sh01")
        assert shot["approval_status"] == "bayat" and not any(shot["gates"].values())
    finally:
        kf.write_bytes(eski)


def test_dry_run_issues_token_while_only_warning_gates_are_open():
    # Storyboard onayi eksigi artik her kipte uyaridir; yonetmen kipinde de belirteci esirgemez.
    assert client.post(f"/api/projects/{NEW_FILM}/kip", json={"kip": "yonetmen"}).status_code == 200
    try:
        r = client.post(f"/api/projects/{NEW_FILM}/shoot/dry-run", json={"katman": "taslak"})
    finally:
        client.post(f"/api/projects/{NEW_FILM}/kip", json={"kip": "otomatik"})
    assert r.status_code == 200
    data = r.json()
    assert data["closed_gates"] == []
    assert any("storyboard" in g["ad"] for g in data["gate_warnings"])
    assert data["gates_ok"] is (data["exit_code"] != 3)
    if data["gates_ok"]:
        assert data["confirm_token"]


def test_yeni_filmde_uyari_kapilari_closed_gates_e_girmez():
    ap = client.get(f"/api/projects/{NEW_FILM}/approvals").json()
    assert ap["zorunlu"] is True and ap["closed_gates"] == []
    uyarilar = {w["ad"]: w for w in ap["warnings"]}
    assert "storyboard" in uyarilar and uyarilar["storyboard"]["sorun"]
    assert all(g["ad"] in ("keyframe kontrol",) for g in ap["closed_gates"])


def test_storyboard_approval_with_blank_note_and_unapproved_niyet_is_recorded_with_a_warning():
    # Not istege bagli ve NIYET onayi uyari kademesi: bos not 422 vermez, onaysiz kartlar onayi engellemez.
    r = client.post(f"/api/projects/{NEW_FILM}/approvals/storyboard", json={"note": "  "})
    assert r.status_code == 200
    assert "storyboard" in _approvals_file(NEW_FILM)["onaylar"]


def test_storyboard_approval_is_refused_only_by_a_hard_keyframe_kontrol_mark():
    yol = ROOT / NEW_FILM / "03_previz" / "shotlist.json"
    orijinal = yol.read_text(encoding="utf-8")
    veri = json.loads(orijinal)
    veri["shots"][1]["keyframe_kontrol"] = "gerekli"
    try:
        yol.write_text(json.dumps(veri), encoding="utf-8")
        r = client.post(f"/api/projects/{NEW_FILM}/approvals/storyboard", json={"note": "evet"})
        assert r.status_code == 409 and "sc01_sh02" in r.json()["detail"]
    finally:
        yol.write_text(orijinal, encoding="utf-8")


def test_storyboard_approval_not_refused_by_a_missing_or_failed_eye_check():
    _gate(NEW_FILM, "sc01_sh01", GATES_OK)
    _gate(NEW_FILM, "sc01_sh02", {**GATES_OK, "fizik": False})
    r = client.post(f"/api/projects/{NEW_FILM}/approvals/storyboard", json={"note": "evet"})
    assert r.status_code == 200


def test_music_generate_not_blocked_by_unapproved_theme():
    # Tema onayi uyari kademesinde: closed_gates'e girmez, _theme_gate_error bos doner.
    r = client.post(f"/api/projects/{NEW_FILM}/music/cues/1M1/generate", json={"mod": "metin", "dry_run": True})
    assert r.status_code == 200
    assert r.json()["gate_error"] == ""


def test_full_approval_flow_opens_the_gates():
    for shot in ("sc01_sh01", "sc01_sh02"):
        assert _gate(NEW_FILM, shot, GATES_OK).status_code == 200
    approve_intent(NEW_FILM)
    r = client.post(f"/api/projects/{NEW_FILM}/approvals/storyboard", json={"note": "evet budur"})
    assert r.status_code == 200
    assert client.post(f"/api/projects/{NEW_FILM}/approvals/tema", json={"tema": "A", "note": "tema tamam"}).status_code == 200
    ap = client.get(f"/api/projects/{NEW_FILM}/approvals").json()
    assert ap["zorunlu"] is True and ap["closed_gates"] == []
    assert _approvals_file(NEW_FILM)["onaylar"]["storyboard"]["not"] == "evet budur"
    dry = client.post(f"/api/projects/{NEW_FILM}/shoot/dry-run", json={"katman": "taslak"}).json()
    assert dry["closed_gates"] == [] and dry["gates_ok"] is True
    gen = client.post(f"/api/projects/{NEW_FILM}/music/cues/1M1/generate", json={"mod": "metin", "dry_run": True})
    assert gen.json()["confirm_token"]


def test_legacy_film_reports_gates_as_warnings_only():
    ap = client.get(f"/api/projects/{LEGACY_FILM}/approvals").json()
    assert ap["zorunlu"] is False and ap["closed_gates"] == []
