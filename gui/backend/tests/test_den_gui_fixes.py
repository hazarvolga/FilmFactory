"""Regression tests for Track 3 GUI keyframe scene-context & per-shot seed fixes."""
import json
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import storyboard as sb_route
from gui.backend.runner import JobRecord
from gui.backend.tests.film_root import ORDER_FILM, ROOT

client = TestClient(app)
BASE = f"/api/projects/{ORDER_FILM}"
FILM_DIR = ROOT / ORDER_FILM


def test_default_shot_seed_is_deterministic_and_distinct_per_shot():
    s1 = sb_route._default_shot_seed("den", "sc01_sh01")
    s2 = sb_route._default_shot_seed("den", "sc01_sh02")
    s1_again = sb_route._default_shot_seed("den", "sc01_sh01")
    assert s1 == s1_again
    assert s1 != s2
    assert s1 != 101 and s2 != 101


def test_generate_keyframe_populates_placeholder_start_state_and_uses_per_shot_seed(monkeypatch):
    sl_path = FILM_DIR / "03_previz" / "shotlist.json"
    cont_path = FILM_DIR / "continuity.json"
    sen_path = FILM_DIR / "02_senaryo" / "senaryo.json"
    orig_sl = sl_path.read_text(encoding="utf-8") if sl_path.exists() else None
    orig_cont = cont_path.read_text(encoding="utf-8") if cont_path.exists() else None
    orig_sen = sen_path.read_text(encoding="utf-8") if sen_path.exists() else None

    try:
        sl = json.loads(orig_sl) if orig_sl else {"film": ORDER_FILM, "shots": []}
        sid = sl["shots"][0]["id"]
        sl["shots"][0]["start_state"] = "establish the place and the scale"
        sl["shots"][0]["action"] = ""
        sl["shots"][0].pop("niyet", None)
        sl["shots"][0]["notes_tr"] = "Polis arabasi genis caddede takip ediyor."
        sl["shots"][0]["location"] = ""
        sl["shots"][0]["characters"] = []
        sl["shots"][0]["props"] = []
        sl["shots"][0]["time"] = ""
        sl_path.write_text(json.dumps(sl), encoding="utf-8")

        cont = {
            "locations": {"city_avenue": {"description": "Wide multi-lane city asphalt avenue"}},
            "objects": {"police_car": {"description": "Police pursuit sedan with flashing lightbar"}},
            "time_of_day": {"daytime": {"description": "Bright daylight"}},
            "characters": {},
        }
        cont_path.write_text(json.dumps(cont), encoding="utf-8")
        sen_path.parent.mkdir(parents=True, exist_ok=True)
        sen_path.write_text(
            json.dumps({"sahneler": [{"no": 1, "baslik": "Takip", "planlar": [sid], "olay": "Yuksek hizli takip."}]}),
            encoding="utf-8",
        )

        # Dry run must NOT mutate shotlist.json and must derive per-shot seed (not 101)
        monkeypatch.setattr(sb_route.runner, "run_capture", AsyncMock(return_value=(0, "dry ok", "")))
        r_dry = client.post(f"{BASE}/keyframes/generate", json={"shot_id": sid, "katman": "taslak", "dry_run": True})
        assert r_dry.status_code == 200
        dry_data = r_dry.json()
        expected_seed = sb_route._default_shot_seed(ORDER_FILM, sid)
        assert dry_data["seed"] == expected_seed
        sl_after_dry = json.loads(sl_path.read_text(encoding="utf-8"))
        assert sl_after_dry["shots"][0]["start_state"] == "establish the place and the scale"

        # Confirmed run populates concrete start_state & niyet before invoking generator
        fake_job = JobRecord(job_id="kf_den", subcommand="medya", command_label="kf", argv=["medya"], is_gpu=True, slug=ORDER_FILM)
        mock_start = AsyncMock(return_value=fake_job)
        monkeypatch.setattr(sb_route.runner, "start_job", mock_start)
        r_run = client.post(
            f"{BASE}/keyframes/generate",
            json={
                "shot_id": sid,
                "katman": "taslak",
                "dry_run": False,
                "confirm_token": dry_data["confirm_token"],
            },
        )
        assert r_run.status_code == 200
        assert r_run.json()["seed"] == expected_seed
        sl_after_run = json.loads(sl_path.read_text(encoding="utf-8"))
        s_after = sl_after_run["shots"][0]
        assert s_after["start_state"].lower() != "establish the place and the scale"
        assert "police pursuit" in s_after["start_state"].lower() or "avenue" in s_after["start_state"].lower()
        assert s_after.get("niyet") is not None
    finally:
        if orig_sl is None:
            sl_path.unlink(missing_ok=True)
        else:
            sl_path.write_text(orig_sl, encoding="utf-8")
        if orig_cont is None:
            cont_path.unlink(missing_ok=True)
        else:
            cont_path.write_text(orig_cont, encoding="utf-8")
        if orig_sen is None:
            sen_path.unlink(missing_ok=True)
        else:
            sen_path.write_text(orig_sen, encoding="utf-8")
