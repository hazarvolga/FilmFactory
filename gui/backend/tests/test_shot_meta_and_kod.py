"""Tests for per-shot engine/continuity PATCH meta, keyframe actual size/layer, and POST /kod/render."""
import json
import struct
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import shoot
from gui.backend.runner import JobRecord
from gui.backend.tests.film_root import ORDER_FILM, ROOT

client = TestClient(app)
BASE = f"/api/projects/{ORDER_FILM}"
FILM_DIR = ROOT / ORDER_FILM
SHOTLIST = FILM_DIR / "03_previz" / "shotlist.json"
CONTINUITY = FILM_DIR / "continuity.json"


def _ensure_continuity() -> None:
    cont = json.loads(CONTINUITY.read_text(encoding="utf-8")) if CONTINUITY.exists() else {}
    cont.setdefault("locations", {})["teknik_pafta"] = {"tr": "Koyu grafit pafta", "description": "Dark graphite board"}
    cont.setdefault("objects", {})["ifc_model"] = {"tr": "3B IFC tel kafes", "description": "3D IFC wireframe"}
    cont.setdefault("objects", {})["revizyon_bulutu"] = {"tr": "Amber revizyon bulutu", "description": "Amber cloud"}
    CONTINUITY.write_text(json.dumps(cont, ensure_ascii=False, indent=2), encoding="utf-8")


def test_patch_shot_meta_engine_and_continuity_links():
    _ensure_continuity()

    r = client.patch(
        f"{BASE}/shots/sc01_sh01/meta",
        json={"engine": "kod", "location": "teknik_pafta", "props": ["ifc_model", "revizyon_bulutu"]},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["engine"] == "kod"
    assert body["location"] == "teknik_pafta"
    assert body["props"] == ["ifc_model", "revizyon_bulutu"]

    # Storyboard response reflects updated meta and continuity_options
    sb = body["storyboard"]
    assert "teknik_pafta" in sb["continuity_options"]["locations"]
    assert "ifc_model" in sb["continuity_options"]["objects"]
    sh = next(s for s in sb["shots"] if s["id"] == "sc01_sh01")
    assert sh["engine"] == "kod"
    assert sh["location"] == "teknik_pafta"
    assert sh["props"] == ["ifc_model", "revizyon_bulutu"]

    # Persisted in shotlist.json
    saved = next(s for s in json.loads(SHOTLIST.read_text(encoding="utf-8"))["shots"] if s["id"] == "sc01_sh01")
    assert saved["engine"] == "kod"
    assert saved["location"] == "teknik_pafta"
    assert saved["props"] == ["ifc_model", "revizyon_bulutu"]

    # Clearing location & props and switching back to h3 works
    r2 = client.patch(f"{BASE}/shots/sc01_sh01/meta", json={"engine": "h3", "location": "", "props": []})
    assert r2.status_code == 200
    assert r2.json()["engine"] == "h3"
    assert r2.json()["location"] == ""
    assert r2.json()["props"] == []


def test_patch_shot_meta_validation():
    _ensure_continuity()
    assert client.patch(f"{BASE}/shots/sc01_sh01/meta", json={"engine": "gecersiz"}).status_code == 422
    assert client.patch(f"{BASE}/shots/sc01_sh01/meta", json={"location": "yok_mekan"}).status_code == 422
    assert client.patch(f"{BASE}/shots/sc01_sh01/meta", json={"props": ["yok_nesne"]}).status_code == 422
    assert client.patch(f"{BASE}/shots/olmayan_plan/meta", json={"engine": "kod"}).status_code == 404


def test_storyboard_reports_actual_png_size_and_layer():
    # Write a minimal valid PNG header (640x384) to sc01_sh01's taslak keyframe
    kf_path = FILM_DIR / "03_previz" / "keyframes" / "sc01_sh01__taslak__s42.png"
    png_header = b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", 640, 384) + b"\x08\x02\x00\x00\x00"
    kf_path.write_bytes(png_header)

    r = client.get(f"{BASE}/storyboard")
    assert r.status_code == 200
    sh = next(s for s in r.json()["shots"] if s["id"] == "sc01_sh01")
    assert sh["keyframe_size"] == "640x384"
    assert sh["keyframe_layer"] == "taslak"


def test_kod_render_argv_and_dry_run_and_background_job(monkeypatch):
    # Validation checks
    assert client.post(f"{BASE}/kod/render", json={"sablon": "gecersiz"}).status_code == 422
    assert client.post(f"{BASE}/kod/render", json={"size": "bad"}).status_code == 422
    assert client.post(f"{BASE}/kod/render", json={"fps": 5}).status_code == 422
    assert client.post(f"{BASE}/kod/render", json={"plan": "../evil"}).status_code == 400

    # Dry run calls runner.run_capture("kod", [..., "--dry-run", "--json"])
    mock_capture = AsyncMock(return_value=(0, json.dumps({"durum": "dry-run", "planlar": [{"shot_id": "sc01_sh01"}]}), ""))
    monkeypatch.setattr(shoot.runner, "run_capture", mock_capture)

    r_dry = client.post(
        f"{BASE}/kod/render",
        json={"plan": "sc01_sh01", "sablon": "pafta", "size": "1920x1080", "fps": 24, "dry_run": True},
    )
    assert r_dry.status_code == 200
    data = r_dry.json()
    assert data["dry_run"] is True
    assert data["ok"] is True
    assert data["data"]["durum"] == "dry-run"
    called_sub, called_args = mock_capture.call_args.args[:2]
    assert called_sub == "kod"
    assert "--plan" in called_args and "sc01_sh01" in called_args
    assert "--sablon" in called_args and "pafta" in called_args
    assert "--size" in called_args and "1920x1080" in called_args
    assert "--dry-run" in called_args and "--json" in called_args

    # Real render starts non-GPU background job via runner.start_job("kod", ..., is_gpu=False)
    fake_job = JobRecord(
        job_id="kod123456789",
        subcommand="kod",
        command_label="Kodla uret",
        argv=["kod"],
        is_gpu=False,
        slug=ORDER_FILM,
    )
    mock_start = AsyncMock(return_value=fake_job)
    monkeypatch.setattr(shoot.runner, "start_job", mock_start)

    # Paket1 G1: gercek render once dry-run belirteci alir
    token = client.post(f"{BASE}/kod/render", json={"plan": "sc01_sh01", "sablon": "veri", "dry_run": True}).json()["confirm_token"]
    r_run = client.post(
        f"{BASE}/kod/render", json={"plan": "sc01_sh01", "sablon": "veri", "dry_run": False, "confirm_token": token}
    )
    assert r_run.status_code == 200
    assert r_run.json()["ok"] is True
    assert r_run.json()["job_id"] == "kod123456789"
    assert mock_start.call_args.args[0] == "kod"
    assert mock_start.call_args.kwargs["is_gpu"] is False
    assert mock_start.call_args.kwargs["slug"] == ORDER_FILM


def test_patch_shot_meta_sets_characters_and_drops_deleted_ids():
    """Plan panelinden karakter baglanir/kaldirilir. Karti silinmis bir kimlik (yanki-7: 'shadow_projection') planda asili
    kaliyordu ve arayuzde duzeltilemiyordu: yeni liste kaydedilince yalniz kayitli kimlikler kalir, kayitsiz kimlik reddedilir."""
    _ensure_continuity()
    cont = client.get(f"{BASE}/continuity").json()["continuity"]
    client.put(f"{BASE}/continuity", json={"continuity": {**cont, "characters": {"selin": "a woman", "kemal": "a man"}}})
    r = client.patch(f"{BASE}/shots/sc01_sh01/meta", json={"characters": ["selin", "kemal", "selin"]})
    assert r.status_code == 200 and r.json()["characters"] == ["selin", "kemal"]
    sh = next(s for s in r.json()["storyboard"]["shots"] if s["id"] == "sc01_sh01")
    assert sh["characters"] == ["selin", "kemal"]
    assert client.patch(f"{BASE}/shots/sc01_sh01/meta", json={"characters": ["yok_kisi"]}).status_code == 422
    assert client.patch(f"{BASE}/shots/sc01_sh01/meta", json={"characters": []}).json()["characters"] == []
    assert client.patch(f"{BASE}/shots/sc01_sh01/meta", json={"engine": "h3"}).json()["characters"] == []   # verilmezse dokunulmaz


def test_patch_shot_meta_engine_blender_kabul_edilir_unity_reddedilir():
    onceki = json.loads(SHOTLIST.read_text(encoding="utf-8"))
    eski = next(s for s in onceki["shots"] if s["id"] == "sc01_sh01").get("engine", "h3")
    try:
        r = client.patch(f"{BASE}/shots/sc01_sh01/meta", json={"engine": "blender"})
        assert r.status_code == 200
        assert r.json()["engine"] == "blender"
        sb = r.json()["storyboard"]
        assert next(s for s in sb["shots"] if s["id"] == "sc01_sh01")["engine"] == "blender"
        kayit = json.loads(SHOTLIST.read_text(encoding="utf-8"))
        assert next(s for s in kayit["shots"] if s["id"] == "sc01_sh01")["engine"] == "blender"
        # bilinmeyen motor hala reddedilir ve hata uc secenegi soyler
        bad = client.patch(f"{BASE}/shots/sc01_sh01/meta", json={"engine": "unity"})
        assert bad.status_code == 422 and "blender" in str(bad.json()["detail"])
    finally:
        client.patch(f"{BASE}/shots/sc01_sh01/meta", json={"engine": eski})


def test_patch_shot_meta_gecis_kesme_dissolve_otomatik_dogrulanir_ve_okuyucuya_yansir():
    orig = SHOTLIST.read_text(encoding="utf-8")
    sl = json.loads(orig)
    sid = sl["shots"][0]["id"]
    try:
        r = client.patch(f"{BASE}/shots/{sid}/meta", json={"gecis": "kesme"})
        assert r.status_code == 200 and r.json()["gecis"] == "kesme"
        assert next(s for s in r.json()["storyboard"]["shots"] if s["id"] == sid)["gecis"] == "kesme"
        assert next(s for s in json.loads(SHOTLIST.read_text(encoding="utf-8"))["shots"] if s["id"] == sid)["gecis"] == "kesme"
        assert client.patch(f"{BASE}/shots/{sid}/meta", json={"gecis": "dissolve"}).json()["gecis"] == "dissolve"
        # otomatik: alan kalkar (pilot kare eslestirmesine geri doner)
        r = client.patch(f"{BASE}/shots/{sid}/meta", json={"gecis": "otomatik"})
        assert r.status_code == 200 and r.json()["gecis"] == ""
        assert "gecis" not in next(s for s in json.loads(SHOTLIST.read_text(encoding="utf-8"))["shots"] if s["id"] == sid)
        bad = client.patch(f"{BASE}/shots/{sid}/meta", json={"gecis": "wipe"})
        assert bad.status_code == 422
    finally:
        SHOTLIST.write_text(orig, encoding="utf-8")
