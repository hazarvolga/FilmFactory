"""Plan yazi bindirmesi: dogrulama, PATCH meta, kod render ucu (--yazi) ve tek plan secimi."""
import json
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.editors import yazi_dogrula
from gui.backend.routes import shoot
from gui.backend.tests.film_root import ORDER_FILM, ROOT

client = TestClient(app)
BASE = f"/api/projects/{ORDER_FILM}"
SHOTLIST = ROOT / ORDER_FILM / "03_previz" / "shotlist.json"


def test_yazi_dogrula_temizler():
    assert yazi_dogrula({"baslik": " 4D ", "alt": " Zaman ", "konum": "sag"}) == {"baslik": "4D", "alt": "Zaman", "konum": "sag"}
    assert yazi_dogrula({"baslik": "BIM"}) == {"baslik": "BIM", "alt": "", "konum": "sol"}


def test_bos_sozluk_yaziyi_kaldirir():
    assert yazi_dogrula({}) is None


@pytest.mark.parametrize("ham", [{"alt": "basliksiz"}, {"baslik": "x" * 81}, {"baslik": "ok", "alt": "y" * 141},
                                 {"baslik": "ok", "konum": "orta"}, {"baslik": "BIM — Model"}, {"baslik": "ok", "alt": "a — b"}])
def test_gecersiz_yazi_422(ham):
    with pytest.raises(HTTPException) as e:
        yazi_dogrula(ham)
    assert e.value.status_code == 422


def test_patch_meta_yaziyi_kaydeder_ve_kaldirir():
    r = client.patch(f"{BASE}/shots/sc01_sh01/meta", json={"yazi": {"baslik": "3D", "alt": "Tek model. Tek gerçek.", "konum": "sag"}})
    assert r.status_code == 200
    kayit = next(s for s in json.loads(SHOTLIST.read_text(encoding="utf-8"))["shots"] if s["id"] == "sc01_sh01")
    assert kayit["yazi"] == {"baslik": "3D", "alt": "Tek model. Tek gerçek.", "konum": "sag"}
    sb = next(s for s in r.json()["storyboard"]["shots"] if s["id"] == "sc01_sh01")
    assert sb["yazi"]["baslik"] == "3D"

    r2 = client.patch(f"{BASE}/shots/sc01_sh01/meta", json={"yazi": {}})
    assert r2.status_code == 200
    kayit = next(s for s in json.loads(SHOTLIST.read_text(encoding="utf-8"))["shots"] if s["id"] == "sc01_sh01")
    assert "yazi" not in kayit


def test_kod_render_yazi_bayragi_ve_plan(monkeypatch):
    mock_capture = AsyncMock(return_value=(0, json.dumps({"durum": "dry-run", "planlar": []}), ""))
    monkeypatch.setattr(shoot.runner, "run_capture", mock_capture)
    r = client.post(f"{BASE}/kod/render", json={"plan": "sc01_sh01", "yazi": True, "dry_run": True})
    assert r.status_code == 200
    args = mock_capture.call_args.args[1]
    assert "--yazi" in args and "--plan" in args and "sc01_sh01" in args
    assert "--sablon" not in args


def test_patch_meta_plan_suresini_ayarlar_ve_sinirlar():
    r = client.patch(f"{BASE}/shots/sc01_sh01/meta", json={"duration_s": 7})
    assert r.status_code == 200
    kayit = next(s for s in json.loads(SHOTLIST.read_text(encoding="utf-8"))["shots"] if s["id"] == "sc01_sh01")
    assert kayit["duration_s"] == 7.0
    assert client.patch(f"{BASE}/shots/sc01_sh01/meta", json={"duration_s": 0.2}).status_code == 422
    assert client.patch(f"{BASE}/shots/sc01_sh01/meta", json={"duration_s": 121}).status_code == 422
