"""Focused tests for Phase 1 GUI gap closures (#54): locked-ref keyframes, music auto-plan/cue edit/--yapi,
mix_youtube_14lufs + edit.json audio/mute auto-wiring, conform overlays + loudnorm, license exit 2,
kod multi-line JSON + kod_sablon persistence, shoot dry-run skip detection, objects suggestion, dailies recommend."""
import csv
import json
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from gui.backend import continuity_draft
from gui.backend.app import app
from gui.backend.routes import master as master_route
from gui.backend.routes import music as music_route
from gui.backend.routes import shoot as shoot_route
from gui.backend.routes import storyboard as sb_route
from gui.backend.runner import JobRecord
from gui.backend.tests.film_root import ORDER_FILM, ROOT

client = TestClient(app)
BASE = f"/api/projects/{ORDER_FILM}"
FILM_DIR = ROOT / ORDER_FILM

ONAY_OK = json.dumps({"hat_surumu": None, "zorunlu": False, "kapilar": [], "keyframe": {}, "gramer": []})


def _capture_router(responses: dict[str, tuple[int, str, str]], calls: list[tuple[str, list[str]]]):
    async def _fake(subcommand: str, args: list[str], timeout: float = 120.0):
        calls.append((subcommand, list(args)))
        if subcommand == "onay":
            return (0, ONAY_OK, "")
        return responses.get(subcommand, (0, "", ""))
    return _fake


def test_keyframe_generate_uses_gorsel_kare_when_locked_ref_exists(monkeypatch):
    ref_rel = "01_bible/referans/mekan/pafta__plaka__s1.png"
    (FILM_DIR / ref_rel).parent.mkdir(parents=True, exist_ok=True)
    (FILM_DIR / ref_rel).write_bytes(b"png")

    cont_path = FILM_DIR / "continuity.json"
    cont = json.loads(cont_path.read_text(encoding="utf-8")) if cont_path.exists() else {}
    cont.setdefault("locations", {})["pafta"] = {"description": "dark graphite board", "ref": ref_rel}
    cont_path.write_text(json.dumps(cont, indent=2), encoding="utf-8")

    assert client.patch(f"{BASE}/shots/sc01_sh01/meta", json={"location": "pafta", "kod_sablon": "veri"}).status_code == 200
    assert client.get(f"{BASE}/storyboard").json()["shots"][0]["kod_sablon"] == "veri"

    calls: list[tuple[str, list[str]]] = []
    monkeypatch.setattr(sb_route.runner, "run_capture", _capture_router({"gorsel": (0, "dry ok", ""), "medya": (0, "dry ok", "")}, calls))

    r_locked = client.post(f"{BASE}/keyframes/generate", json={"shot_id": "sc01_sh01", "dry_run": True})
    assert r_locked.status_code == 200
    assert calls[-1][0] == "gorsel"
    assert calls[-1][1][:1] == ["kare"]

    # Clear location -> falls back to medya gorsel
    assert client.patch(f"{BASE}/shots/sc01_sh01/meta", json={"location": ""}).status_code == 200
    r_free = client.post(f"{BASE}/keyframes/generate", json={"shot_id": "sc01_sh01", "dry_run": True})
    assert r_free.status_code == 200
    assert calls[-1][0] == "medya"


def test_music_auto_plan_cue_update_aday_wav_and_yapi_flag(monkeypatch):
    for p in (FILM_DIR / "06_ses" / "score_plan.json", FILM_DIR / "06_ses" / "cue_sheet.json"):
        p.unlink(missing_ok=True)

    r_plan = client.post(f"{BASE}/music/auto-plan")
    assert r_plan.status_code == 200
    assert "06_ses/score_plan.json" in r_plan.json()["created"]
    assert "06_ses/cue_sheet.json" in r_plan.json()["created"]

    cue_dir = FILM_DIR / "06_ses" / "muzik" / "cues" / "1M1"
    cue_dir.mkdir(parents=True, exist_ok=True)
    (cue_dir / "aday.wav").write_bytes(b"RIFF")

    r_upd = client.put(f"{BASE}/music/cues/1M1", json={"prompt": "tech synth pulse", "bpm": 110, "cikis": 40.0})
    assert r_upd.status_code == 200
    c1 = r_upd.json()["music"]["cues"][0]
    assert c1["prompt"] == "tech synth pulse"
    assert c1["bpm"] == 110
    assert any(a["name"] == "aday.wav" for a in c1["adaylar"])

    calls: list[tuple[str, list[str]]] = []
    monkeypatch.setattr(music_route.runner, "run_capture", _capture_router({"besteci": (0, "dry ok", "")}, calls))
    r_gen = client.post(f"{BASE}/music/cues/1M1/generate", json={"mod": "metin", "yapi": True, "dry_run": True})
    assert r_gen.status_code == 200
    besteci_calls = [args for sub, args in calls if sub == "besteci"]
    assert besteci_calls and "--yapi" in besteci_calls[-1]


def test_audio_mix_youtube_and_kurgu_auto_audio_mute_and_master_flags(monkeypatch):
    mix_dir = FILM_DIR / "06_ses" / "mix"
    mix_dir.mkdir(parents=True, exist_ok=True)
    (mix_dir / "mix_youtube_14lufs.wav").write_bytes(b"RIFF")

    r_aud = client.get(f"{BASE}/audio")
    assert r_aud.status_code == 200
    assert r_aud.json()["latest_mix_rel"] == "06_ses/mix/mix_youtube_14lufs.wav"

    edit_path = FILM_DIR / "05_kurgu" / "edit.json"
    edit_path.write_text(json.dumps({"fps": 24, "klipler": [], "ses": []}), encoding="utf-8")
    r_sync = client.post(f"{BASE}/edit/sync-selected")
    assert r_sync.status_code == 200
    ed = json.loads(edit_path.read_text(encoding="utf-8"))
    assert ed["ses"][0]["dosya"] == "06_ses/mix/mix_youtube_14lufs.wav"
    assert ed["klip_sesi_db"] is None

    ov_dir = FILM_DIR / "03_previz" / "kod" / "overlays"
    ov_dir.mkdir(parents=True, exist_ok=True)
    (ov_dir / "sh01.png").write_bytes(b"png")
    fake_job = JobRecord(job_id="j1", subcommand="bitir", command_label="x", argv=["bitir"], is_gpu=False, slug=ORDER_FILM)
    mock_start = AsyncMock(return_value=fake_job)
    monkeypatch.setattr(master_route.runner, "start_job", mock_start)

    r_conf = client.post(f"{BASE}/master/conform")
    assert r_conf.status_code == 200
    assert "--katman-bindir" in mock_start.call_args.args[1]

    # License report returns 200 + has_critical=True on exit code 2
    calls: list[tuple[str, list[str]]] = []
    monkeypatch.setattr(master_route.runner, "run_capture", _capture_router({"lisans": (2, "rapor yazildi", "KRITIK")}, calls))
    r_lic = client.post(f"{BASE}/license/report", json={"gelir_usd": 0})
    assert r_lic.status_code == 200
    assert r_lic.json()["ok"] is True and r_lic.json()["has_critical"] is True


def test_shoot_dry_run_skip_kod_multiline_json_objects_and_dailies_recommend(monkeypatch):
    # 1) Multi-line JSON parsing in /kod/render dry_run
    pretty_json = json.dumps({"durum": "dry-run", "planlar": [{"shot_id": "sc01_sh01"}]}, indent=2)
    calls: list[tuple[str, list[str]]] = []
    monkeypatch.setattr(shoot_route.runner, "run_capture", _capture_router({"kod": (0, pretty_json, "")}, calls))
    r_kod = client.post(f"{BASE}/kod/render", json={"plan": "sc01_sh01", "dry_run": True})
    assert r_kod.status_code == 200
    assert r_kod.json()["data"]["durum"] == "dry-run"

    # 2) shoot_dry_run detects VAR (atlanacak)
    out = "sc01_sh01__taslak__s42: VAR (atlanacak)\nsc01_sh02__taslak__s42: cekilecek\n"
    monkeypatch.setattr(shoot_route.runner, "run_capture", _capture_router({"cekim": (0, out, "")}, calls))
    r_dry = client.post(f"{BASE}/shoot/dry-run", json={"katman": "taslak"})
    assert r_dry.status_code == 200
    assert r_dry.json()["existing_skipped_count"] == 1
    assert r_dry.json()["planned_count"] == 1

    # 3) continuity_draft supports objects
    ham = {
        "characters": [],
        "locations": [{"id": "board", "tarif": "dark graphite technical board"}],
        "objects": [{"id": "ifc_model", "tarif": "isometric 3D wireframe building model"}],
        "time_of_day": [],
        "capture_lock": "orthographic camera",
        "grade_lock": "neutral color",
        "plan_baglari": [],
    }
    res = continuity_draft.draft_continuity("# Brief\n- Amac: test", [{"id": "sc01_sh01"}],
                                            gonder=lambda _g: {"choices": [{"message": {"content": json.dumps(ham)}}]})
    assert res["oneri"]["objects"] == {"ifc_model": "isometric 3D wireframe building model"}

    # 4) Dailies recommend picks highest-scoring take (kilit > kod > taslak, GECTI > RED)
    csv_path = FILM_DIR / "04_cekim" / "take-log.csv"
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["take", "shot", "katman", "kapi", "gurultu", "karar", "not"])
        w.writeheader()
        w.writerow({"take": "sc01_sh01__taslak__s1", "shot": "sc01_sh01", "katman": "taslak", "kapi": "GECTI", "gurultu": "5", "karar": "", "not": ""})
        w.writerow({"take": "sc01_sh01__kilit__s2", "shot": "sc01_sh01", "katman": "kilit", "kapi": "GECTI", "gurultu": "4", "karar": "", "not": ""})
        w.writerow({"take": "sc01_sh02__taslak__s3", "shot": "sc01_sh02", "katman": "taslak", "kapi": "RED", "gurultu": "12", "karar": "", "not": ""})

    r_rec = client.post(f"{BASE}/dailies/recommend", json={"force": False})
    assert r_rec.status_code == 200
    assert r_rec.json()["selected"]["sc01_sh01"] == "sc01_sh01__kilit__s2"
    # RED take yonetmen gerekcesi olmadan otomatik secilmez (ogrenilenler.md §12)
    assert "sc01_sh02" not in r_rec.json()["selected"]
