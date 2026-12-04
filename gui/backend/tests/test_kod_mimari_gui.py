"""GUI: kod 'mimari' (three.js) sablonu, plan parametreleri ve master boyutunda render."""
import json
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import shoot
from gui.backend.runner import JobRecord
from gui.backend.tests.film_root import ORDER_FILM, ROOT

client = TestClient(app)
BASE = f"/api/projects/{ORDER_FILM}"
SHOTLIST = ROOT / ORDER_FILM / "03_previz" / "shotlist.json"


def _shot(sid="sc01_sh01"):
    return next(s for s in json.loads(SHOTLIST.read_text(encoding="utf-8"))["shots"] if s["id"] == sid)


def test_patch_meta_mimari_sablon_ve_parametreler():
    r = client.patch(
        f"{BASE}/shots/sc01_sh01/meta",
        json={"kod_sablon": "mimari", "mimari": {"kat": 32, "plan": "L", "hareket": "orbit", "gecis": False}},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["kod_sablon"] == "mimari"
    assert body["mimari"]["kat"] == 32 and body["mimari"]["plan"] == "L"
    saved = _shot()
    assert saved["kod_sablon"] == "mimari"
    assert saved["mimari"] == {"kat": 32, "plan": "L", "hareket": "orbit", "gecis": False}
    sh = next(s for s in body["storyboard"]["shots"] if s["id"] == "sc01_sh01")
    assert sh["kod_sablon"] == "mimari" and sh["mimari"]["kat"] == 32


def test_patch_meta_mimari_gecersiz_deger_reddedilir():
    assert client.patch(f"{BASE}/shots/sc01_sh01/meta", json={"mimari": {"kat": 0}}).status_code == 422
    assert client.patch(f"{BASE}/shots/sc01_sh01/meta", json={"mimari": {"plan": "yamuk"}}).status_code == 422
    assert client.patch(f"{BASE}/shots/sc01_sh01/meta", json={"mimari": {"bilinmeyen": 1}}).status_code == 422


def _onayli_render(monkeypatch, govde: dict):
    """Paket1 G1: gercek render dry-run belirteci ister; dry-run ciktisi sahtelenir."""
    monkeypatch.setattr(shoot.runner, "run_capture", AsyncMock(return_value=(0, "{}", "")))
    token = client.post(f"{BASE}/kod/render", json={**govde, "dry_run": True}).json()["confirm_token"]
    return client.post(f"{BASE}/kod/render", json={**govde, "confirm_token": token})


def test_kod_render_mimari_ve_boyut(monkeypatch):
    job = JobRecord(job_id="kodm1", subcommand="kod", command_label="x", argv=["kod"], is_gpu=False, slug=ORDER_FILM)
    m = AsyncMock(return_value=job)
    monkeypatch.setattr(shoot.runner, "start_job", m)
    r = _onayli_render(monkeypatch, {"plan": "sc01_sh01", "sablon": "mimari", "size": "2560x1440"})
    assert r.status_code == 200
    argv = m.call_args.args[1]
    assert argv[argv.index("--sablon") + 1] == "mimari"
    assert argv[argv.index("--size") + 1] == "2560x1440"


def test_kod_render_seviye_film_oranindan_boyut_uretir(monkeypatch):
    job = JobRecord(job_id="kodm2", subcommand="kod", command_label="x", argv=["kod"], is_gpu=False, slug=ORDER_FILM)
    m = AsyncMock(return_value=job)
    monkeypatch.setattr(shoot.runner, "start_job", m)
    sl = json.loads(SHOTLIST.read_text(encoding="utf-8"))
    dikey = str(sl.get("aspect") or sl.get("aspect_ratio") or "16:9").strip() == "9:16"
    r = _onayli_render(monkeypatch, {"plan": "sc01_sh01", "sablon": "mimari", "seviye": "1440p"})
    assert r.status_code == 200
    argv = m.call_args.args[1]
    assert argv[argv.index("--size") + 1] == ("1440x2560" if dikey else "2560x1440")
    assert client.post(f"{BASE}/kod/render", json={"plan": "sc01_sh01", "seviye": "8k"}).status_code == 422
