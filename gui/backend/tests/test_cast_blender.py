"""Kart 3D menusu: 'Blender'da ac' ve 'Blender'dan al' rotalari `sinema.py blender ac|glb-al` komutlarini cagirir (Blender calismaz)."""
import json
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import cast as cast_route
from gui.backend.tests.film_root import NEW_FILM

client = TestClient(app)
BASE = f"/api/projects/{NEW_FILM}/cast"


def _yakala(monkeypatch, cikti, kod=0, hata=""):
    mok = AsyncMock(return_value=(kod, json.dumps(cikti), hata))
    monkeypatch.setattr(cast_route.runner, "run_capture", mok)
    monkeypatch.setattr(cast_route.subprocess, "run", lambda *a, **k: None)      # panoya kopyalama (pbcopy)
    return mok


def test_blender_ac_komutu_dogru_argumanlarla_cagirir(monkeypatch):
    mok = _yakala(monkeypatch, {"ok": True, "glb": "x.glb", "export_yolu": "01_bible/referans/nesne/_blender_cikis/gemi.glb"})
    r = client.post(f"{BASE}/objects/gemi/blender-ac")
    assert r.status_code == 200, r.text
    assert r.json()["export_yolu"].endswith("_blender_cikis/gemi.glb") and "Blender" in r.json()["mesaj"]
    alt, args = mok.call_args.args[0], mok.call_args.args[1]
    assert alt == "blender" and args[0] == "ac" and "--grup" in args and args[args.index("--grup") + 1] == "nesne"
    assert args[args.index("--ad") + 1] == "gemi"


def test_blender_al_komutu_cagirir_ve_sonucu_doner(monkeypatch):
    mok = _yakala(monkeypatch, {"ok": True, "glb": "01_bible/referans/karakter/reis.glb", "bytes": 1234})
    r = client.post(f"{BASE}/characters/reis/blender-al")
    assert r.status_code == 200 and r.json()["glb"].endswith("reis.glb")
    assert mok.call_args.args[1][0] == "glb-al" and mok.call_args.args[1][mok.call_args.args[1].index("--grup") + 1] == "karakter"


def test_blender_komutu_hata_verirse_okunur_mesaj_doner(monkeypatch):
    _yakala(monkeypatch, {}, kod=1, hata="HATA: Kartin .glb dosyasi yok")
    r = client.post(f"{BASE}/objects/gemi/blender-ac")
    assert r.status_code == 400 and "glb" in r.json()["detail"].lower()


def test_gunun_saati_ve_gecersiz_ad_reddedilir(monkeypatch):
    _yakala(monkeypatch, {})
    assert client.post(f"{BASE}/time_of_day/gece/blender-ac").status_code == 422
    assert client.post(f"{BASE}/objects/BÜYÜK/blender-ac").status_code == 422
