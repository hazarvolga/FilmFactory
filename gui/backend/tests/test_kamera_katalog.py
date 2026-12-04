"""GET /api/kamera/katalog (salt okunur) ve plan kamerasi elle degisince kamera_kaynak=yonetmen."""
import json

from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.tests.film_root import ORDER_FILM, ROOT

client = TestClient(app)
BASE = f"/api/projects/{ORDER_FILM}"
SHOTLIST = ROOT / ORDER_FILM / "03_previz" / "shotlist.json"


def test_katalog_ucu_olcek_aci_ve_hareketleri_doner():
    r = client.get("/api/kamera/katalog")
    assert r.status_code == 200
    body = r.json()
    assert len(body["olcekler"]) == 9 and len(body["acilar"]) == 11 and len(body["hareketler"]) == 92
    assert body["olcekler"][1] == {**body["olcekler"][1], "en": "Wide shot", "tr": "Geniş plan"}
    assert body["kategoriler"]["pan"] == "Pan ve tilt"
    assert {"id", "ad_tr", "ad_en", "kategori", "ne_zaman", "h3_uyum"} == set(body["hareketler"][0])


def _taslak_plan() -> tuple[str, str]:
    orig = SHOTLIST.read_text(encoding="utf-8")
    sl = json.loads(orig)
    sl["shots"][0].update({"size": "Wide shot", "angle": "Eye level", "move": "Static shot", "kamera_kaynak": "taslak"})
    SHOTLIST.write_text(json.dumps(sl, ensure_ascii=False), encoding="utf-8")
    return orig, sl["shots"][0]["id"]


def _kayit(sid: str) -> dict:
    return next(s for s in json.loads(SHOTLIST.read_text(encoding="utf-8"))["shots"] if s["id"] == sid)


def test_okuyucu_kamera_kaynagini_gosterir():
    orig, sid = _taslak_plan()
    try:
        sb = client.get(f"{BASE}/storyboard").json()
        assert next(s for s in sb["shots"] if s["id"] == sid)["kamera_kaynak"] == "taslak"
    finally:
        SHOTLIST.write_text(orig, encoding="utf-8")


def test_ayni_kamera_degeri_kaydedilince_kaynak_taslak_kalir():
    orig, sid = _taslak_plan()
    try:
        r = client.patch(f"{BASE}/shots/{sid}/meta", json={"size": "Wide shot", "duration_s": 3})
        assert r.status_code == 200
        assert _kayit(sid)["kamera_kaynak"] == "taslak"
    finally:
        SHOTLIST.write_text(orig, encoding="utf-8")


def test_kamera_alani_degisince_kaynak_yonetmen_olur():
    for alan, deger in (("size", "Close-up"), ("angle", "Low angle"), ("move", "Dolly in")):
        orig, sid = _taslak_plan()
        try:
            r = client.patch(f"{BASE}/shots/{sid}/meta", json={alan: deger})
            assert r.status_code == 200
            kayit = _kayit(sid)
            # M3: yonetmen karari alan duzeyinde; plan duzeyi kaynak taslak kalir, diger alanlar hizalanabilir
            assert kayit[alan] == deger and kayit["kamera_yonetmen"] == [alan]
            assert kayit["kamera_kaynak"] == "taslak"
            okunan = next(s for s in r.json()["storyboard"]["shots"] if s["id"] == sid)
            assert okunan["kamera_yonetmen"] == [alan]
        finally:
            SHOTLIST.write_text(orig, encoding="utf-8")


def test_m3_ikinci_alan_listeye_eklenir_tekrar_yazilmaz():
    orig, sid = _taslak_plan()
    try:
        client.patch(f"{BASE}/shots/{sid}/meta", json={"size": "Close-up"})
        client.patch(f"{BASE}/shots/{sid}/meta", json={"move": "Dolly in"})
        client.patch(f"{BASE}/shots/{sid}/meta", json={"size": "Medium shot"})
        assert _kayit(sid)["kamera_yonetmen"] == ["size", "move"]
    finally:
        SHOTLIST.write_text(orig, encoding="utf-8")
