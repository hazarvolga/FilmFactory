"""Intent (niyet) routes on a throwaway 2.6 film (film_root.INTENT_FILM). No language or image model runs."""
import subprocess

import pytest
from fastapi.testclient import TestClient

from gui.backend import guards
from gui.backend.app import app
from gui.backend.routes import intent
from gui.backend.tests.film_root import INTENT_FILM, LEGACY_FILM, ROOT

client = TestClient(app)
BASE = f"/api/projects/{INTENT_FILM}"


def _shot(data, sid="sc01_sh01"):
    return next(s for s in data["shots"] if s["id"] == sid)


def test_overview_lists_cards_and_states():
    data = client.get(f"{BASE}/intent").json()
    assert data["zorunlu"] is True
    assert [s["id"] for s in data["shots"]] == ["sc01_sh01", "sc01_sh02"]
    assert _shot(data)["card"]["plan_turu"] == "duragan"
    assert _shot(data)["state"] in ("onaysiz", "ok", "bayat")


def test_approval_records_with_or_without_a_note_and_revokes():
    r = client.post(f"{BASE}/approvals/niyet", json={"shot_id": "sc01_sh02", "note": " "})
    assert r.status_code == 200 and _shot(r.json(), "sc01_sh02")["state"] == "ok"
    assert client.delete(f"{BASE}/approvals/niyet/sc01_sh02").status_code == 200
    r = client.post(f"{BASE}/approvals/niyet", json={"shot_id": "sc01_sh02", "note": "kart dogru"})
    assert r.status_code == 200 and _shot(r.json(), "sc01_sh02")["state"] == "ok"
    r = client.delete(f"{BASE}/approvals/niyet/sc01_sh02")
    assert r.status_code == 200 and _shot(r.json(), "sc01_sh02")["state"] == "onaysiz"


def test_write_refuses_empty_sentence_and_running_image_job(monkeypatch):
    assert client.post(f"{BASE}/shots/sc01_sh01/intent", json={"soz": ""}).status_code == 422
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: "sd-cli (PID 123)")
    r = client.post(f"{BASE}/shots/sc01_sh01/intent", json={"soz": "kapi carpar"})
    assert r.status_code == 409 and "sd-cli" in r.json()["detail"]


def test_existing_card_is_not_overwritten_without_yeniden(monkeypatch):
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
    r = client.post(f"{BASE}/shots/sc01_sh01/intent", json={"soz": "kapi carpar"})
    assert r.status_code == 409 and "var" in r.json()["detail"]


def test_field_correction_without_model_changes_card_and_marks_director():
    r = client.post(f"{BASE}/shots/sc01_sh01/intent/correct", json={"alan": "ses_olayi", "deger": "uzakta martı"})
    assert r.status_code == 200
    card = _shot(r.json()["intent"])["card"]
    assert card["ses_olayi"] == "uzakta martı" and card["kaynak"]["ses_olayi"] == "yonetmen"
    assert client.post(f"{BASE}/shots/sc01_sh01/intent/correct", json={}).status_code == 422


def test_moment_on_missing_take_is_refused_and_on_real_clip_is_recorded():
    assert client.post(f"{BASE}/shots/sc01_sh01/intent/moment", json={"take": "yok", "kare": 3}).status_code == 409
    assert client.post(f"{BASE}/shots/sc01_sh01/intent/moment", json={"take": "../x", "kare": 3}).status_code == 400
    takes = ROOT / INTENT_FILM / "04_cekim" / "takes"
    takes.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=64x64:r=24:d=1",
                    "-pix_fmt", "yuv420p", str(takes / "t1.mp4")], check=True)
    r = client.post(f"{BASE}/shots/sc01_sh01/intent/moment", json={"take": "t1", "kare": 12})
    assert r.status_code == 200 and _shot(r.json()["intent"])["card"]["an"]["kare"] == 12


def test_end_keyframe_dry_run_on_static_card_explains_what_is_missing():
    r = client.post(f"{BASE}/shots/sc01_sh02/end-keyframe/generate", json={"dry_run": True})
    assert r.status_code == 409 and "niyet duzelt" in r.json()["detail"]


def test_end_keyframe_selection_writes_shotlist_and_rejects_outside_paths():
    kf = ROOT / INTENT_FILM / "03_previz" / "keyframes" / "sc01_sh02__ref__s42__bitis.png"
    kf.write_bytes(b"png")
    r = client.patch(f"{BASE}/shots/sc01_sh02/end-keyframe", json={"rel_path": "03_previz/keyframes/" + kf.name})
    assert r.status_code == 200
    shot = _shot(r.json(), "sc01_sh02")
    assert shot["end_keyframe"].endswith(kf.name) and shot["end_candidates"] == [shot["end_keyframe"]]
    bad = client.patch(f"{BASE}/shots/sc01_sh02/end-keyframe", json={"rel_path": "../../etc/passwd"})
    assert bad.status_code == 400


def test_bad_shot_id_and_legacy_film():
    assert client.post(f"{BASE}/shots/a%20b/intent/moment", json={"take": "t1", "kare": 1}).status_code == 400
    data = client.get(f"/api/projects/{LEGACY_FILM}/intent").json()
    assert data["zorunlu"] is False and all(s["card"] is None for s in data["shots"])


@pytest.mark.gpu_algilama_gercek
def test_gpu_guard_detects_external_gpu_process(monkeypatch):
    yakala = []

    class R:
        returncode = 1
        stdout = ""

    def calistir(args, **kw):
        yakala.append(args)
        return R()

    monkeypatch.setattr(guards.subprocess, "run", calistir)
    assert guards.detect_external_gpu_process() is None
    assert any("[s]d-cli" in arg for a in yakala for arg in a)   # bracket hilesi: pgrep kendi komut satirinda eslesmesin
    assert intent  # intent routes delegate to unified gpu_coordinator


def test_chain_links_only_to_an_earlier_shot_and_can_be_removed():
    r = client.patch(f"{BASE}/shots/sc01_sh02/chain", json={"chain_from": "sc01_sh01"})
    assert r.status_code == 200
    sh = _shot(r.json(), "sc01_sh02")
    assert sh["chain_from"] == "sc01_sh01" and sh["prev_id"] == "sc01_sh01"
    assert _shot(r.json(), "sc01_sh01")["prev_id"] is None
    assert client.patch(f"{BASE}/shots/sc01_sh01/chain", json={"chain_from": "sc01_sh02"}).status_code == 422
    r = client.patch(f"{BASE}/shots/sc01_sh02/chain", json={"chain_from": None})
    assert r.status_code == 200 and _shot(r.json(), "sc01_sh02")["chain_from"] is None


def test_intent_overview_carries_the_motion_tail_fields():
    client.patch(f"{BASE}/shots/sc01_sh02/chain", json={"chain_from": "sc01_sh01"})
    assert _shot(client.get(f"{BASE}/intent").json(), "sc01_sh02")["chain_tail_s"] is None
    client.patch(f"{BASE}/shots/sc01_sh02/meta", json={"chain_tail_s": 0.5, "chain_tail_ref": True})
    sh = _shot(client.get(f"{BASE}/intent").json(), "sc01_sh02")
    assert sh["chain_tail_s"] == 0.5 and sh["chain_tail_ref"] is True
    r = client.patch(f"{BASE}/shots/sc01_sh02/chain", json={"chain_from": None})
    sh = _shot(r.json(), "sc01_sh02")
    assert sh["chain_tail_s"] is None and sh["chain_tail_ref"] is False


def test_shot_camera_fields_are_saved_through_meta():
    r = client.patch(f"{BASE}/shots/sc01_sh01/meta", json={"size": "Wide  shot", "angle": "low angle", "move": "slow push-in"})
    assert r.status_code == 200 and r.json()["size"] == "Wide shot" and r.json()["move"] == "slow push-in"
    shot = next(s for s in r.json()["storyboard"]["shots"] if s["id"] == "sc01_sh01")
    assert shot["size"] == "Wide shot" and shot["angle"] == "low angle"
    assert client.patch(f"{BASE}/shots/sc01_sh01/meta", json={"move": "x" * 200}).status_code == 422
