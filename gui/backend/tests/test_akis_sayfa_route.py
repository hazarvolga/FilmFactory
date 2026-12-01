"""GET /projects/{slug}/akis-sayfa ve PUT /projects/{slug}/akis-kilit: tek sayfa akis, yumusak sira kilidi."""
from __future__ import annotations

import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.tests.film_root import ROOT, SCRIPTS

client = TestClient(app)
DURUMLAR = {"yapildi", "bekleniyor", "eskimis", "sirada"}


@pytest.fixture()
def slug(request):
    ad = "sayfa-" + request.node.name.replace("_", "-")[:30]
    subprocess.run([sys.executable, str(SCRIPTS / "film_baslat.py"), ad, "--kok", str(ROOT)], check=True, capture_output=True)
    return ad


def _anlik(film):
    return {p: (p.stat().st_mtime_ns, p.stat().st_size) for p in film.rglob("*")}


def _sirada(slug):
    j = client.get(f"/api/projects/{slug}/akis-sayfa").json()
    return next(a["id"] for a in j["adimlar"] if a["durum"] == "sirada" and not a["sert_kapi"])


def test_get_sema(slug):
    r = client.get(f"/api/projects/{slug}/akis-sayfa")
    assert r.status_code == 200
    j = r.json()
    assert {"adimlar", "simdi", "toplam", "yapilan", "kilit"} <= set(j)
    assert j["toplam"] == len(j["adimlar"])
    for a in j["adimlar"]:
        assert {"id", "ad", "aciklama", "durum", "bagli_adimlar", "sert_kapi", "kilit"} <= set(a)
        assert a["durum"] in DURUMLAR


def test_bilinmeyen_slug_404():
    assert client.get("/api/projects/yok-boyle-film/akis-sayfa").status_code == 404
    r = client.put("/api/projects/yok-boyle-film/akis-kilit", json={"adim": None, "acik": True, "neden": "x"})
    assert r.status_code == 404


def test_gecersiz_slug_reddedilir():
    assert client.get("/api/projects/..%2Fetc/akis-sayfa").status_code in (400, 404, 422)


def test_get_dosya_yazmaz(slug):
    film = ROOT / slug
    once = _anlik(film)
    client.get(f"/api/projects/{slug}/akis-sayfa")
    assert _anlik(film) == once


def test_put_kilidi_yazar_ve_doner(slug):
    adim = _sirada(slug)
    r = client.put(f"/api/projects/{slug}/akis-kilit", json={"adim": adim, "acik": True, "neden": "denemek istiyorum"})
    assert r.status_code == 200
    j = r.json()
    assert next(a for a in j["adimlar"] if a["id"] == adim)["kilit"] == "acik"
    assert j["kilit"]["kayitlar"][-1]["neden"] == "denemek istiyorum"
    assert (ROOT / slug / "00_brief" / "akis_kilit.json").is_file()


def test_bos_neden_422(slug):
    adim = _sirada(slug)
    for neden in ("", "   "):
        r = client.put(f"/api/projects/{slug}/akis-kilit", json={"adim": adim, "acik": True, "neden": neden})
        assert r.status_code == 422


def test_neden_zorunlu_422(slug):
    assert client.put(f"/api/projects/{slug}/akis-kilit", json={"adim": None, "acik": True}).status_code == 422


def test_neden_501_karakter_422_500_kabul(slug):
    adim = _sirada(slug)
    r = client.put(f"/api/projects/{slug}/akis-kilit", json={"adim": adim, "acik": True, "neden": "a" * 501})
    assert r.status_code == 422
    r = client.put(f"/api/projects/{slug}/akis-kilit", json={"adim": adim, "acik": True, "neden": "a" * 500})
    assert r.status_code == 200


def test_acik_siki_bool_422(slug):
    r = client.put(f"/api/projects/{slug}/akis-kilit", json={"adim": None, "acik": "yes", "neden": "x"})
    assert r.status_code == 422


def test_bilinmeyen_adim_422(slug):
    r = client.put(f"/api/projects/{slug}/akis-kilit", json={"adim": "yok-adim", "acik": True, "neden": "x"})
    assert r.status_code == 422


def test_sert_kapi_adimi_422(slug):
    r = client.put(f"/api/projects/{slug}/akis-kilit", json={"adim": "kapilar", "acik": True, "neden": "x"})
    assert r.status_code == 422


def test_adim_null_hepsini_acar_sert_kapi_haric(slug):
    r = client.put(f"/api/projects/{slug}/akis-kilit", json={"adim": None, "acik": True, "neden": "hepsi"})
    assert r.status_code == 200
    j = r.json()
    assert j["kilit"]["tumu_acik"] is True
    for a in j["adimlar"]:
        if a["sert_kapi"]:
            assert a["kilit"] == "sirali"
        elif a["durum"] in ("sirada", "eskimis"):
            assert a["kilit"] == "acik"
