"""Gorsel sureklilik sekmesi yanlis yesil gostermez: kimlik yokken 'tamam' olmaz (hikaye zinciri bible'in yerini tutsa bile)."""
from __future__ import annotations

import json
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.tests.film_root import ROOT, SCRIPTS

client = TestClient(app)


@pytest.fixture()
def slug(request):
    ad = "mimari-" + request.node.name.replace("_", "-")[:28]
    subprocess.run([sys.executable, str(SCRIPTS / "film_baslat.py"), ad, "--kok", str(ROOT)], check=True, capture_output=True)
    film = ROOT / ad
    (film / "00_brief" / "anlatim.md").write_text("1. sc01_sh01 · Galata: Dolunay altinda kule.\n", encoding="utf-8")
    (film / "02_senaryo").mkdir(exist_ok=True)
    (film / "02_senaryo" / "hikaye.json").write_text(json.dumps({"anlatim_tur": {"tur": "plan_listesi", "otomatik": True}}), encoding="utf-8")
    (film / "02_senaryo" / "senaryo.json").write_text(json.dumps({"sahneler": [{"id": "s01", "planlar": ["sc01_sh01"]}]}), encoding="utf-8")
    return ad


def _mimari(slug):
    stages = client.get(f"/api/projects/{slug}/state").json()["gui_stages"]
    return next(s for s in stages if s["id"] == "mimari")


def test_hikaye_zinciri_var_kimlik_yok_mimari_tamam_degil(slug):
    s = _mimari(slug)
    assert s["status"] != "tamam"
    assert "karakter" in s["meta"]          # kanit metni kimlik sayisini soyler


def test_kimlik_kaydedilince_mimari_tamam(slug):
    (ROOT / slug / "continuity.json").write_text(json.dumps({"characters": {"m": {"description": "a carpenter"}}, "locations": {}}), encoding="utf-8")
    assert _mimari(slug)["status"] == "tamam"
