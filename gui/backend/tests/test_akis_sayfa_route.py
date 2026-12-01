"""GET /projects/{slug}/akis-sayfa ve PUT /projects/{slug}/akis-kilit: tek sayfa akis, yumusak sira kilidi."""
from __future__ import annotations

import json
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import story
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
    assert {"adimlar", "simdi", "toplam", "yapilan", "kilit", "sonraki_ekran"} <= set(j)
    assert isinstance(j["sonraki_ekran"]["sekme"], str) and j["sonraki_ekran"]["sekme"]
    assert isinstance(j["sonraki_ekran"]["ad"], str) and j["sonraki_ekran"]["ad"]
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


# --- kilit temizligi: onay uclari ve temizleme ucu ---
KILIT = "00_brief/akis_kilit.json"


def _kilitli_adimlar(film):
    p = film / KILIT
    return json.loads(p.read_text(encoding="utf-8"))["acik_adimlar"] if p.is_file() else None


def _kilit_ac(slug, adim):
    r = client.put(f"/api/projects/{slug}/akis-kilit", json={"adim": adim, "acik": True, "neden": "deneme"})
    assert r.status_code == 200
    assert adim in _kilitli_adimlar(ROOT / slug)


def _temel_doldur(slug):
    """'temel' adimini tamamlar (ilk adim: tek yapilabilir 'yapildi')."""
    (ROOT / slug / "00_brief" / "brief.md").write_text(
        "# Brief\n\n- Amac: test\n- Sure hedefi: 10 sn\n- Platform ve en-boy orani: YouTube 16:9\n", encoding="utf-8")


def test_akis_onay_yapilan_adimin_kilidini_temizler(slug):
    _kilit_ac(slug, "temel")
    _temel_doldur(slug)
    r = client.post(f"/api/projects/{slug}/akis/onay", json={"adim": "gorsel_kurallar", "not_": "tamam"})
    assert r.status_code == 200
    assert "temel" not in _kilitli_adimlar(ROOT / slug)


@pytest.mark.parametrize("uc,adim", [("sinopsis", "sinopsis"), ("senaryo", "senaryo")])
def test_story_onay_temizlemeyi_cagirir(slug, monkeypatch, uc, adim):
    cagrilar = []

    async def sahte_hikaye(args, *a, **k):
        return {}

    async def sahte_state(s):
        return {"ok": True}

    monkeypatch.setattr(story, "_hikaye", sahte_hikaye)
    monkeypatch.setattr(story, "_state", sahte_state)
    monkeypatch.setattr(story._akis_sayfa, "kilit_temizle", lambda film: cagrilar.append(film) or True)
    r = client.post(f"/api/projects/{slug}/story/{uc}/approve", json={"not": "ok"})
    assert r.status_code == 200
    assert r.json() == {"ok": True}
    assert [c.resolve() for c in cagrilar] == [(ROOT / slug).resolve()]


def test_story_onay_temizleme_hatasi_onayi_bozmaz(slug, monkeypatch, caplog):
    async def sahte_hikaye(args, *a, **k):
        return {}

    async def sahte_state(s):
        return {"ok": True}

    def patla(film):
        raise OSError("disk")

    monkeypatch.setattr(story, "_hikaye", sahte_hikaye)
    monkeypatch.setattr(story, "_state", sahte_state)
    monkeypatch.setattr(story._akis_sayfa, "kilit_temizle", patla)
    with caplog.at_level("WARNING"):
        r = client.post(f"/api/projects/{slug}/story/senaryo/approve", json={"not": "ok"})
    assert r.status_code == 200 and r.json() == {"ok": True}
    assert any("kilit" in m.lower() for m in caplog.messages)


def test_story_onay_basarisizsa_temizlenmez(slug, monkeypatch):
    from fastapi import HTTPException

    cagrilar = []

    async def patlayan(args, *a, **k):
        raise HTTPException(status_code=422, detail="x")

    monkeypatch.setattr(story, "_hikaye", patlayan)
    monkeypatch.setattr(story._akis_sayfa, "kilit_temizle", lambda film: cagrilar.append(film))
    assert client.post(f"/api/projects/{slug}/story/senaryo/approve", json={"not": "ok"}).status_code == 422
    assert cagrilar == []


def test_temizle_ucu_yapilan_adimi_temizler(slug):
    _kilit_ac(slug, "temel")
    _temel_doldur(slug)  # dogrudan dosyaya yazilir: temizleme tetiklenmez
    assert "temel" in _kilitli_adimlar(ROOT / slug)
    r = client.post(f"/api/projects/{slug}/akis-kilit/temizle")
    assert r.status_code == 200 and "adimlar" in r.json()
    assert "temel" not in _kilitli_adimlar(ROOT / slug)
    assert client.post(f"/api/projects/{slug}/akis-kilit/temizle").status_code == 200  # idempotent


def test_temizle_ucu_yapilmamis_adima_dokunmaz(slug):
    _kilit_ac(slug, "gorsel_kurallar")
    assert client.post(f"/api/projects/{slug}/akis-kilit/temizle").status_code == 200
    assert "gorsel_kurallar" in _kilitli_adimlar(ROOT / slug)


def test_temizle_ucu_kilit_dosyasi_yokken_dosya_olusturmaz(slug):
    film = ROOT / slug
    assert not (film / KILIT).exists()
    assert client.post(f"/api/projects/{slug}/akis-kilit/temizle").status_code == 200
    assert not (film / KILIT).exists()


def test_temizle_ucu_bilinmeyen_slug_404():
    assert client.post("/api/projects/yok-boyle-film/akis-kilit/temizle").status_code == 404
