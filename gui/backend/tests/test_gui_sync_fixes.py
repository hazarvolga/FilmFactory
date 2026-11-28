"""Regression tests for GUI <-> Disk <-> Autopilot sync & safety fixes (C8, H4, H5, M1)."""
import json
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.editors import save_continuity, update_shot_gate
from gui.backend.readers import read_storyboard
from gui.backend.routes import oto as oto_route
from gui.backend.routes.storyboard import _shot_has_locked_refs
from gui.backend.runner import JobRecord
from gui.backend.tests.film_root import ORDER_FILM, ROOT

client = TestClient(app)
BASE = f"/api/projects/{ORDER_FILM}"
FILM_DIR = ROOT / ORDER_FILM


def test_save_continuity_protects_server_fields_across_all_four_groups():
    cont_path = FILM_DIR / "continuity.json"
    orig = cont_path.read_text(encoding="utf-8") if cont_path.exists() else None
    try:
        disk = {
            "characters": {
                "kedi": {
                    "description": "Enriched long black alley cat description with amber eyes",
                    "tarif_onceki": "black cat",
                    "tarif_kaynak": "otomatik",
                    "ref": "01_bible/referans/karakter/kedi.png",
                    "kaynak": "otomatik",
                    "tur": "hayvan",
                    "kontrol_gerekli": True,
                }
            },
            "locations": {
                "sokak": {
                    "description": "Wet cobblestone alley",
                    "ref": "01_bible/referans/mekan/sokak.png",
                    "kaynak": "otomatik",
                }
            },
            "objects": {
                "fener": {
                    "description": "Brass lantern",
                    "ref": "01_bible/referans/nesne/fener.png",
                    "kritik": True,
                }
            },
            "time_of_day": {
                "aksam": {
                    "description": "Blue hour dusk",
                    "ref": "01_bible/referans/isik/aksam.png",
                    "kaynak": "otomatik",
                }
            },
        }
        cont_path.write_text(json.dumps(disk), encoding="utf-8")

        # Stale form submits pre-enrichment description and omits ref/kaynak/kontrol_gerekli/time_of_day ref
        stale_client = {
            "characters": {"kedi": {"tr": "Kara kedi", "description": "black cat"}},
            "locations": {"sokak": {"tr": "Sokak", "description": "Wet cobblestone alley"}},
            "objects": {"fener": {"tr": "Fener", "description": "Brass lantern"}},
            "time_of_day": {"aksam": {"tr": "Akşam", "description": "Blue hour dusk"}},
        }
        save_continuity(ORDER_FILM, stale_client)
        saved = json.loads(cont_path.read_text(encoding="utf-8"))

        assert saved["characters"]["kedi"]["ref"] == "01_bible/referans/karakter/kedi.png"
        assert saved["characters"]["kedi"]["tur"] == "hayvan"
        assert saved["characters"]["kedi"]["kontrol_gerekli"] is True
        assert saved["characters"]["kedi"]["description"] == "Enriched long black alley cat description with amber eyes"
        assert saved["characters"]["kedi"]["tarif_onceki"] == "black cat"
        assert saved["characters"]["kedi"]["tarif_kaynak"] == "otomatik"
        assert saved["locations"]["sokak"]["ref"] == "01_bible/referans/mekan/sokak.png"
        assert saved["objects"]["fener"]["ref"] == "01_bible/referans/nesne/fener.png"
        assert saved["objects"]["fener"]["kritik"] is True
        assert saved["time_of_day"]["aksam"]["ref"] == "01_bible/referans/isik/aksam.png"

        # Explicit unlock (preserve_refs=False) can still remove ref
        unlocked = json.loads(cont_path.read_text(encoding="utf-8"))
        unlocked["characters"]["kedi"].pop("ref", None)
        save_continuity(ORDER_FILM, unlocked, preserve_refs=False)
        saved2 = json.loads(cont_path.read_text(encoding="utf-8"))
        assert "ref" not in saved2["characters"]["kedi"]
    finally:
        if orig is None:
            cont_path.unlink(missing_ok=True)
        else:
            cont_path.write_text(orig, encoding="utf-8")


def test_oto_start_uses_is_gpu_true_and_dry_run_skips_brief_autofill(monkeypatch):
    autofill_calls = []
    monkeypatch.setattr(oto_route, "brief_autofill", lambda slug: autofill_calls.append(slug) or ["amac"])
    monkeypatch.setattr(oto_route, "unload_model", lambda: None)

    sample = {"film": ORDER_FILM, "durum": "hazir", "aktif_durak": 1, "adimlar": [], "uyarilar": [], "son_hata": None}
    monkeypatch.setattr(oto_route.runner, "run_capture", AsyncMock(return_value=(0, json.dumps(sample), "")))

    # dry_run=True must NOT call brief_autofill
    r_dry = client.post(f"{BASE}/oto/start", json={"durak": 1, "dry_run": True})
    assert r_dry.status_code == 200
    assert autofill_calls == []

    # dry_run=False must call start_job with is_gpu=True
    fake_job = JobRecord(job_id="oto_gpu", subcommand="oto", command_label="oto", argv=["oto"], is_gpu=True, slug=ORDER_FILM)
    mock_start = AsyncMock(return_value=fake_job)
    monkeypatch.setattr(oto_route.runner, "start_job", mock_start)

    r_run = client.post(f"{BASE}/oto/start", json={"durak": 1, "dry_run": False})
    assert r_run.status_code == 200
    assert mock_start.call_args.kwargs["is_gpu"] is True
    assert autofill_calls == [ORDER_FILM]


def test_storyboard_gate_clears_kontrol_gerekli_and_time_of_day_ref_detected():
    sl_path = FILM_DIR / "03_previz" / "shotlist.json"
    cont_path = FILM_DIR / "continuity.json"
    kf_dir = FILM_DIR / "03_previz" / "keyframes"
    kf_dir.mkdir(parents=True, exist_ok=True)
    kf_rel = "03_previz/keyframes/test_sync_kf.png"
    kf_file = FILM_DIR / kf_rel
    ref_dir = FILM_DIR / "01_bible" / "referans" / "isik"
    ref_dir.mkdir(parents=True, exist_ok=True)
    ref_rel = "01_bible/referans/isik/aksam_test.png"
    ref_file = FILM_DIR / ref_rel

    orig_sl = sl_path.read_text(encoding="utf-8") if sl_path.exists() else None
    orig_cont = cont_path.read_text(encoding="utf-8") if cont_path.exists() else None
    try:
        kf_file.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 20)
        ref_file.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 20)
        sl = json.loads(orig_sl) if orig_sl else {"film": ORDER_FILM, "shots": []}
        sid = sl["shots"][0]["id"]
        sl["shots"][0]["keyframe"] = kf_rel
        sl["shots"][0]["keyframe_kontrol"] = "gerekli"
        sl["shots"][0]["keyframe_denetim"] = {"obj": {"gecti": False, "maddeler": []}}
        sl["shots"][0]["location"] = ""
        sl["shots"][0]["characters"] = []
        sl["shots"][0]["props"] = []
        sl["shots"][0]["time"] = "aksam_test"
        sl_path.write_text(json.dumps(sl), encoding="utf-8")

        cont = json.loads(orig_cont) if orig_cont else {}
        cont.setdefault("time_of_day", {})["aksam_test"] = {"description": "dusk", "ref": ref_rel}
        cont.setdefault("characters", {})["kedi_test"] = {
            "description": "Long enriched cat",
            "tarif_onceki": "cat",
            "tarif_kaynak": "otomatik",
            "kontrol_gerekli": True,
        }
        cont_path.write_text(json.dumps(cont), encoding="utf-8")

        # time_of_day locked ref is detected by _shot_has_locked_refs
        assert _shot_has_locked_refs(ORDER_FILM, sid) is True

        # read_storyboard must NOT default gates to True when keyframe_kontrol == "gerekli"
        sb = read_storyboard(ORDER_FILM)
        shot_out = next(s for s in sb["shots"] if s["id"] == sid)
        assert shot_out["gates"] == {"bakis_yonu": False, "anatomi": False, "fizik": False}

        # GET /cast exposes tarif_onceki, tarif_kaynak, kontrol_gerekli
        r_cast = client.get(f"{BASE}/cast")
        assert r_cast.status_code == 200
        kedi_item = next(c for c in r_cast.json()["characters"] if c["id"] == "kedi_test")
        assert kedi_item["tarif_onceki"] == "cat"
        assert kedi_item["tarif_kaynak"] == "otomatik"
        assert kedi_item["kontrol_gerekli"] is True

        # Selecting/updating a keyframe clears keyframe_kontrol & keyframe_denetim and sets keyframe_kaynak="yonetmen"
        update_shot_gate(ORDER_FILM, sid, keyframe_rel_path=kf_rel)
        sl_after = json.loads(sl_path.read_text(encoding="utf-8"))
        s_after = next(s for s in sl_after["shots"] if s["id"] == sid)
        assert "keyframe_kontrol" not in s_after
        assert "keyframe_denetim" not in s_after
        assert s_after["keyframe_kaynak"] == "yonetmen"
    finally:
        kf_file.unlink(missing_ok=True)
        ref_file.unlink(missing_ok=True)
        if orig_sl is None:
            sl_path.unlink(missing_ok=True)
        else:
            sl_path.write_text(orig_sl, encoding="utf-8")
        if orig_cont is None:
            cont_path.unlink(missing_ok=True)
        else:
            cont_path.write_text(orig_cont, encoding="utf-8")
