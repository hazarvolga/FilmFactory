"""Secmeli kod motorlari (cinecode ana; HyperFrames, Remotion secmeli): lisans beyani, plan meta, uclar, kuyruk."""
import json
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import queue, shoot
from gui.backend.tests.film_root import ORDER_FILM, ROOT

client = TestClient(app)
BASE = f"/api/projects/{ORDER_FILM}"
FILM = ROOT / ORDER_FILM
SHOTLIST = FILM / "03_previz" / "shotlist.json"
BRIEF = FILM / "00_brief" / "brief.md"


@pytest.fixture
def yedekle():
    eski_sl = SHOTLIST.read_text(encoding="utf-8")
    eski_brief = BRIEF.read_text(encoding="utf-8") if BRIEF.exists() else None
    yield
    SHOTLIST.write_text(eski_sl, encoding="utf-8")
    if eski_brief is not None:
        BRIEF.write_text(eski_brief, encoding="utf-8")


def _sl() -> dict:
    return json.loads(SHOTLIST.read_text(encoding="utf-8"))


def _brief_put(**ek):
    govde = {"brief_md": BRIEF.read_text(encoding="utf-8"), "territory": ["TR"], "h3_lisans_kabul": True, **ek}
    return client.put(f"{BASE}/brief", json=govde)


# --- plan meta: kod_motoru ---

def test_plan_meta_kod_motoru_yazilir_okunur_kaldirilir(yedekle):
    r = client.patch(f"{BASE}/shots/sc01_sh01/meta", json={"kod_motoru": "hyperframes"})
    assert r.status_code == 200
    assert r.json()["kod_motoru"] == "hyperframes"
    plan = next(s for s in r.json()["storyboard"]["shots"] if s["id"] == "sc01_sh01")
    assert plan["kod_motoru"] == "hyperframes"
    assert next(s for s in _sl()["shots"] if s["id"] == "sc01_sh01")["kod_motoru"] == "hyperframes"

    r = client.patch(f"{BASE}/shots/sc01_sh01/meta", json={"kod_motoru": ""})
    assert r.status_code == 200
    assert r.json()["kod_motoru"] == ""
    assert "kod_motoru" not in next(s for s in _sl()["shots"] if s["id"] == "sc01_sh01")


def test_plan_meta_gecersiz_kod_motoru_reddedilir(yedekle):
    r = client.patch(f"{BASE}/shots/sc01_sh01/meta", json={"kod_motoru": "gsap"})
    assert r.status_code == 422


# --- GET kod/motorlar ---

def test_kod_motorlari_ucu(yedekle):
    r = client.get(f"{BASE}/kod/motorlar")
    assert r.status_code == 200
    motorlar = r.json()["motorlar"]
    assert [m["ad"] for m in motorlar] == ["cinecode", "hyperframes", "remotion"]
    assert [m["etiket"] for m in motorlar] == ["cinecode (ana)", "HyperFrames", "Remotion"]
    assert [m["varsayilan"] for m in motorlar] == [True, False, False]
    assert [m["lisans_gerekli"] for m in motorlar] == [False, False, True]
    for m in motorlar:
        assert set(m) == {"ad", "etiket", "hazir", "neden", "varsayilan", "lisans_gerekli"}
        assert isinstance(m["hazir"], bool) and isinstance(m["neden"], str)
    remotion = motorlar[2]
    if not remotion["hazir"]:
        assert remotion["neden"]


def test_kod_motorlari_remotion_lisans_nedeni(yedekle, monkeypatch, tmp_path):
    import _kod_motor

    yol = tmp_path / "remotion" / "node_modules" / ".bin" / "remotion"
    yol.parent.mkdir(parents=True)
    yol.write_text("", encoding="utf-8")
    (tmp_path / "remotion" / "node_modules" / ".remotion" / "chrome-headless-shell").mkdir(parents=True)
    monkeypatch.setattr(_kod_motor, "MOTOR_KOK", tmp_path)
    _brief_put(remotion_lisans_kabul=False)
    remotion = client.get(f"{BASE}/kod/motorlar").json()["motorlar"][2]
    assert remotion["hazir"] is False and "lisans" in remotion["neden"].lower()
    _brief_put(remotion_lisans_kabul=True)
    remotion = client.get(f"{BASE}/kod/motorlar").json()["motorlar"][2]
    assert remotion == {**remotion, "hazir": True, "neden": ""}


# --- kod/render govdesinde motor ---

def test_kod_render_motor_argv(monkeypatch):
    mock_capture = AsyncMock(return_value=(0, json.dumps({"durum": "dry-run", "planlar": []}), ""))
    monkeypatch.setattr(shoot.runner, "run_capture", mock_capture)
    r = client.post(f"{BASE}/kod/render", json={"plan": "sc01_sh01", "motor": "hyperframes", "dry_run": True})
    assert r.status_code == 200
    args = mock_capture.call_args.args[1]
    assert args[args.index("--motor") + 1] == "hyperframes"

    mock_capture.reset_mock()
    client.post(f"{BASE}/kod/render", json={"plan": "sc01_sh01", "dry_run": True})
    assert "--motor" not in mock_capture.call_args.args[1]

    assert client.post(f"{BASE}/kod/render", json={"motor": "gsap", "dry_run": True}).status_code == 422


# --- kuyruk: --motor beyaz listesi ---

def test_kuyruk_kod_motor_bayragi_beyaz_liste():
    temiz = queue._validate_queue_command(["kod", ORDER_FILM, "--plan", "sc01_sh01", "--motor", "remotion"])
    assert temiz[-2:] == ["--motor", "remotion"]
    assert queue._validate_queue_command(["kod", ORDER_FILM, "--motor=hyperframes"])[-1] == "--motor=hyperframes"
    for kotu in (["kod", ORDER_FILM, "--motor", "gsap"], ["kod", ORDER_FILM, "--motor=../x"], ["kod", ORDER_FILM, "--motor"]):
        with pytest.raises(HTTPException) as e:
            queue._validate_queue_command(kotu)
        assert e.value.status_code == 400
    with pytest.raises(HTTPException):
        queue._validate_queue_command(["cekim", ORDER_FILM, "--motor", "remotion"])


def test_arka_uc_motor_listesi_skill_ile_ayni():
    import _kod_motor

    from gui.backend.editors import shots

    assert shots.VALID_KOD_MOTORLARI == _kod_motor.KOD_MOTORLARI
