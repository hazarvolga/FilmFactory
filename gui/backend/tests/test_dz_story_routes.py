"""DZ-6 ve DZ-7 GUI backend rota testleri: story/hazirlik ve POST story/senaryo/unapprove."""
from __future__ import annotations

import json
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.tests.film_root import BRIEF, ROOT, SCRIPTS

sys.path.insert(0, str(SCRIPTS.parent / "tests"))
from _ornek_anlatim import ORNEK_ANLATIM

client = TestClient(app)


@pytest.fixture()
def slug(request):
    ad = "dz-story-" + request.node.name.replace("_", "-")[:24]
    subprocess.run([sys.executable, str(SCRIPTS / "film_baslat.py"), ad, "--kok", str(ROOT)], check=True, capture_output=True)
    (ROOT / ad / "00_brief" / "brief.md").write_text(BRIEF, encoding="utf-8")
    subprocess.run(
        [sys.executable, str(SCRIPTS / "sinema.py"), "hikaye", "anlatim", str(ROOT / ad), "--metin", ORNEK_ANLATIM, "--json"],
        check=True,
        capture_output=True,
    )
    return ad


def test_dz6_hazirlik_plan_listesi_filmde_dolu_doner(slug):
    r_imp = client.post(f"/api/projects/{slug}/story/plan-ice-aktar", json={"yaz": True})
    assert r_imp.status_code == 200 and r_imp.json()["sahneler"] == 17

    r_hz = client.get(f"/api/projects/{slug}/story/hazirlik")
    assert r_hz.status_code == 200
    data = r_hz.json()
    assert data["ozet"]["toplam"] == 17
    assert data["ozet"]["ses"] >= 12
    assert len(data["planlar"]) == 17


def test_dz7_senaryo_unapprove_api_sozlesmesi(slug):
    client.post(f"/api/projects/{slug}/story/plan-ice-aktar", json={"yaz": True})
    r_app = client.post(f"/api/projects/{slug}/story/senaryo/approve", json={"not_": "Hazir"})
    assert r_app.status_code == 200
    assert r_app.json()["senaryo"]["durum"] == "onayli"

    sen_yol = ROOT / slug / "02_senaryo" / "senaryo.json"
    sen_once = sen_yol.read_bytes()

    # Onayliyken bos govdeyle geri alma -> 200 {ok: True, durum: "taslak", story: ...}
    r_un = client.post(f"/api/projects/{slug}/story/senaryo/unapprove", json={})
    assert r_un.status_code == 200
    body = r_un.json()
    assert body["ok"] is True
    assert body["durum"] == "taslak"
    assert body["story"]["senaryo"]["durum"] == "taslak"
    assert body["story"]["senaryo"]["onay"] is None
    assert sen_yol.read_bytes() == sen_once

    # Zaten onayli degilken tekrar geri alma -> 409
    r_again = client.post(f"/api/projects/{slug}/story/senaryo/unapprove", json={"not_": "tekrar"})
    assert r_again.status_code == 409
    assert "onaylı değil" in r_again.json()["detail"].lower()
