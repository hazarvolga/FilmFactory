"""GET /api/projects/{slug}/adimlar: omurga durum modeli; salt okunur, durust (yeni film bitmis gorunmez), 404 ve gecersiz slug."""
from __future__ import annotations

import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.tests.film_root import ROOT, SCRIPTS

client = TestClient(app)


@pytest.fixture()
def slug(request):
    ad = "adimlar-" + request.node.name.replace("_", "-")[:28]
    subprocess.run([sys.executable, str(SCRIPTS / "film_baslat.py"), ad, "--kok", str(ROOT)], check=True, capture_output=True)
    return ad


def test_yeni_film_omurgasi_temelden_baslar_ve_bitmemis(slug):
    r = client.get(f"/api/projects/{slug}/adimlar")
    assert r.status_code == 200
    j = r.json()
    assert [k["id"] for k in j["kararlar"]] == ["karar_a", "k1", "k2", "k3"]
    assert j["siradaki"] in {"temel", "bolge_lisans", "anlatim"}
    assert j["bitti"] is False
    assert j["kosu"]["hedef_karar"] == "karar_a"
    assert not any(a["durum"] in {"gecti", "onayli"} for a in j["adimlar"] if a["no"] and a["no"] >= 5)
    assert j["hatalar"] == []


def test_adimlar_dosya_yazmaz(slug):
    film = ROOT / slug
    once = {p: p.stat().st_mtime_ns for p in film.rglob("*") if p.is_file()}
    client.get(f"/api/projects/{slug}/adimlar")
    assert {p: p.stat().st_mtime_ns for p in film.rglob("*") if p.is_file()} == once


def test_olmayan_film_404():
    assert client.get("/api/projects/yok-boyle-film/adimlar").status_code == 404


def test_gecersiz_slug_reddedilir():
    assert client.get("/api/projects/..%2Fetc/adimlar").status_code in (400, 404, 422)
