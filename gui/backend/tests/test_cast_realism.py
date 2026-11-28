"""Gerceklik kritik nesne: GUI uclari (kritik isareti, kaynak arama/secme, yapi karti) ve storyboard denetim bayraklari.

Skill komutlari (`gorsel kaynak`, `gorsel kaynak-sec`) taklit edilir; kunyeler ve continuity.json gercek dosyalardir.
"""
import json

import pytest
from fastapi.testclient import TestClient

from gui.backend import cast_ai
from gui.backend.app import app
from gui.backend.routes import cast, cast_realism
from gui.backend.tests.film_root import LEGACY_FILM, ROOT

client = TestClient(app)
BASE = f"/api/projects/{LEGACY_FILM}/cast/objects/galyon"
FILM = ROOT / LEGACY_FILM
CONT = FILM / "continuity.json"
SHOTLIST = FILM / "03_previz" / "shotlist.json"
NESNE = FILM / "01_bible" / "referans" / "nesne"
FOTO = "01_bible/referans/nesne/galyon__foto__1.jpg"
OGELER = [{"ad": "masts", "deger": "three masts"}, {"ad": "hull", "deger": "high stern castle"}]


@pytest.fixture(autouse=True)
def kurulum(monkeypatch):
    onceki = CONT.read_text(encoding="utf-8") if CONT.exists() else None
    onceki_sl = SHOTLIST.read_text(encoding="utf-8") if SHOTLIST.exists() else None
    CONT.write_text(json.dumps({"objects": {"galyon": {"description": "ottoman galleon", "tur": "tasit", "kritik": True,
                                                       "kritik_kaynak": "model"},
                                            "tablet": {"description": "tablet"}}}), encoding="utf-8")
    NESNE.mkdir(parents=True, exist_ok=True)
    (NESNE / "galyon__foto__1.jpg").write_bytes(b"\xff\xd8\xff\xe0jpg")
    (NESNE / "galyon__foto__1.jpg.kaynak.json").write_text(json.dumps({
        "baslik": "Galleon.jpg", "sayfa_url": "https://commons.wikimedia.org/wiki/File:Galleon.jpg", "yazar": "A. Painter",
        "lisans": "Public domain", "lisans_url": "", "puan": 8, "gerekce": "net gemi resmi", "durum": "aday", "aciklama": "", "sorgu": "q"}),
        encoding="utf-8")
    monkeypatch.setattr(cast, "_image_job_running", lambda: False)
    monkeypatch.setattr(cast_realism, "_image_job_running", lambda: False)
    monkeypatch.setattr(cast, "unload_model", lambda: None)
    monkeypatch.setattr(cast_ai, "unload_model", lambda: None)
    yield
    for p in NESNE.glob("galyon__*"):
        p.unlink()
    if onceki is None:
        CONT.unlink(missing_ok=True)
    else:
        CONT.write_text(onceki, encoding="utf-8")
    if onceki_sl is not None:
        SHOTLIST.write_text(onceki_sl, encoding="utf-8")


def _obj():
    return json.loads(CONT.read_text(encoding="utf-8"))["objects"]["galyon"]


def test_realism_okur():
    r = client.get(f"{BASE}/realism").json()
    assert r["kritik"] is True and r["tur"] == "tasit" and r["kritik_kaynak"] == "model" and r["yapi_karti"]["ogeler"] == []
    assert r["kaynaklar"][0]["dosya"] == FOTO and r["kaynaklar"][0]["lisans"] == "Public domain"
    assert client.get(f"/api/projects/{LEGACY_FILM}/cast/objects/yok/realism").status_code == 404
    assert client.get(f"/api/projects/{LEGACY_FILM}/cast/locations/galyon/realism").status_code == 404


def test_get_cast_nesne_rozet_alanlari():
    o = next(x for x in client.get(f"/api/projects/{LEGACY_FILM}/cast").json()["objects"] if x["id"] == "galyon")
    assert o["kritik"] is True and o["tur"] == "tasit"


def test_kritik_isaret_yonetmen_karari(monkeypatch):
    r = client.put(f"{BASE}/critical", json={"kritik": False})
    assert r.status_code == 200 and r.json()["kritik"] is False
    assert _obj()["kritik"] is False and _obj()["kritik_kaynak"] == "yonetmen"
    client.put(f"/api/projects/{LEGACY_FILM}/cast/objects/tablet/critical", json={"kritik": True})
    o = json.loads(CONT.read_text(encoding="utf-8"))["objects"]["tablet"]
    assert o["kritik"] is True and o["kritik_kaynak"] == "yonetmen"


def _runner(monkeypatch, kod=0, out="{}", err=""):
    cagrilar = []

    async def sahte(sub, args, timeout=120.0):
        cagrilar.append((sub, list(args)))
        return kod, out, err

    monkeypatch.setattr(cast_realism.runner, "run_capture", sahte)
    return cagrilar


def test_kaynak_ara_komutu_ve_gpu_korumasi(monkeypatch):
    cagrilar = _runner(monkeypatch)
    r = client.post(f"{BASE}/sources/search", json={"sorgu": "galleon ship painting"})
    assert r.status_code == 200 and r.json()["kaynaklar"][0]["dosya"] == FOTO
    sub, args = cagrilar[0]
    assert sub == "gorsel" and args[0] == "kaynak" and "--nesne" in args and args[args.index("--sorgu") + 1] == "galleon ship painting"
    assert "--json" in args
    monkeypatch.setattr(cast_realism, "_image_job_running", lambda: True)
    assert client.post(f"{BASE}/sources/search", json={}).status_code == 409


def test_kaynak_ara_ag_hatasi_503(monkeypatch):
    _runner(monkeypatch, kod=3, err="HATA: Commons erisilemedi: offline\nUYARI: model bosaltilamadi (x)")
    r = client.post(f"{BASE}/sources/search", json={})
    assert r.status_code == 503 and r.json()["detail"] == "Commons erisilemedi: offline"      # ham HATA/UYARI satirlari kullaniciya gitmez
    _runner(monkeypatch, kod=1, err="bilinmeyen")
    assert client.post(f"{BASE}/sources/search", json={}).status_code == 500
    assert client.post(f"{BASE}/sources/search", json={"sorgu": "x\ny"}).status_code == 422


def test_kaynak_sec_yonetmen_ve_dosya_dogrulama(monkeypatch):
    cagrilar = _runner(monkeypatch)
    assert client.post(f"{BASE}/sources/select", json={"dosya": FOTO}).status_code == 200
    _, args = cagrilar[0]
    assert args[0] == "kaynak-sec" and args[args.index("--dosya") + 1] == FOTO and args[args.index("--kaynak") + 1] == "yonetmen"
    for kotu in ("01_bible/referans/nesne/baska__foto__1.jpg", "../../etc/passwd", "01_bible/referans/karakter/galyon__foto__1.jpg"):
        assert client.post(f"{BASE}/sources/select", json={"dosya": kotu}).status_code == 422


def test_yapi_karti_yaz_yonetmen_ve_dogrulama():
    r = client.put(f"{BASE}/structure", json={"ogeler": OGELER})
    assert r.status_code == 200 and r.json()["yapi_karti"] == {"ogeler": OGELER, "kaynak": "yonetmen"}
    assert _obj()["yapi_karti"]["kaynak"] == "yonetmen"
    assert client.put(f"{BASE}/structure", json={"ogeler": [{"ad": "masts", "deger": "üç direk"}]}).status_code == 422   # Turkce sessizce atilmaz
    assert client.put(f"{BASE}/structure", json={"ogeler": []}).status_code == 422
    assert client.put(f"{BASE}/structure", json={"ogeler": [{"ad": "a", "deger": "x"}] * 2}).status_code == 422          # tekrar


def test_fotograftan_uretim_yapi_kartini_talimata_ekler(monkeypatch):
    client.put(f"{BASE}/structure", json={"ogeler": OGELER})
    cagrilar = []

    async def sahte(sub, args, timeout=120.0):
        cagrilar.append((sub, list(args)))
        return 0, "ok", ""

    monkeypatch.setattr(cast.runner, "run_capture", sahte)
    monkeypatch.setattr(cast, "_unload_image_model", lambda: None)
    r = client.post(f"/api/projects/{LEGACY_FILM}/cast/objects/galyon/from-photo", json={"dosya": FOTO})
    assert r.status_code == 200
    args = cagrilar[0][1]
    assert "Structure: masts: three masts; hull: high stern castle" in args[args.index("--talimat") + 1]


def test_aday_turu_kaynaktan_turetilmis():
    from gui.backend.routes.cast import _kind
    assert _kind("galyon__gorunum__f1.png") == "turetilmis" and _kind("galyon__gorunum__r1.png") == "revize"


def test_storyboard_denetim_bayraklari():
    sl = json.loads(SHOTLIST.read_text(encoding="utf-8")) if SHOTLIST.exists() else {"shots": []}
    ilk = sl["shots"][0]["id"]
    sl["shots"][0].update(keyframe_kontrol="gerekli", keyframe_denetim={"galyon": {"gecti": False, "uyum": 0.33, "maddeler": [
        {"ad": "masts", "uygun": False, "gozlem": "one mast"}]}})
    SHOTLIST.write_text(json.dumps(sl), encoding="utf-8")
    sb = client.get(f"/api/projects/{LEGACY_FILM}/storyboard").json()
    shot = next(s for s in sb["shots"] if s["id"] == ilk)
    assert shot["keyframe_kontrol"] == "gerekli" and shot["keyframe_denetim"]["galyon"]["maddeler"][0]["ad"] == "masts"
