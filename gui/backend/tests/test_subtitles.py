"""Altyazi ucu: GET /subtitles durumu okur, POST /subtitles `sinema.py dublaj` hattini calistirir."""
import json

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import subtitles as subtitles_route
from gui.backend.tests.film_root import ORDER_FILM, ROOT

client = TestClient(app)
BASE = f"/api/projects/{ORDER_FILM}/subtitles"
FILM = (ROOT / ORDER_FILM).resolve()        # guards.get_project_dir cozulmus yolu verir (macOS /private)
DUBLAJ = FILM / "06_ses" / "dublaj.json"
ALTYAZI = FILM / "08_teslim" / "altyazi"


@pytest.fixture(autouse=True)
def _temiz():
    def sil():
        DUBLAJ.unlink(missing_ok=True)
        if ALTYAZI.exists():
            for f in ALTYAZI.iterdir():
                f.unlink()
    sil()
    yield
    sil()


def _dublaj_yaz(satirlar, kaynak="tr", diller=()):
    DUBLAJ.parent.mkdir(parents=True, exist_ok=True)
    DUBLAJ.write_text(json.dumps({"kaynak_dil": kaynak, "diller": list(diller), "satirlar": satirlar}), encoding="utf-8")


def _sahte_hat(monkeypatch, cevaplar):
    """runner.run_capture yerine: alt komutlari kaydeder, `cevaplar[args[0]]` -> (kod, cikti, hata)."""
    cagrilar = []

    async def run_capture(subcommand, args, timeout=120.0, **_kw):
        cagrilar.append((subcommand, list(args)))
        sonuc = cevaplar.get(args[0], (0, "", ""))
        return sonuc(args) if callable(sonuc) else sonuc
    monkeypatch.setattr(subtitles_route.runner, "run_capture", run_capture)
    return cagrilar


def test_get_hazirlik_yokken_bos_durum_doner():
    r = client.get(BASE)
    assert r.status_code == 200
    assert r.json() == {"hazir": False, "kaynak_dil": None, "diller": [], "satir_sayisi": 0, "dosyalar": []}


def test_get_dilleri_satir_sayisini_ve_dosyalari_listeler():
    _dublaj_yaz([{"id": "D1", "at": 0, "sure": 2, "metin": "Merhaba", "ceviri": {"en": "Hello"}},
                 {"id": "D2", "at": 3, "sure": 2, "metin": "", "ceviri": {}}], kaynak="tr", diller=["en"])
    ALTYAZI.mkdir(parents=True, exist_ok=True)
    (ALTYAZI / f"{ORDER_FILM}.tr.srt").write_text("1\n", encoding="utf-8")
    (ALTYAZI / f"{ORDER_FILM}.tr.ass").write_text("[Script Info]\n", encoding="utf-8")
    (ALTYAZI / "not.txt").write_text("x", encoding="utf-8")
    body = client.get(BASE).json()
    assert body["hazir"] is True and body["kaynak_dil"] == "tr" and body["diller"] == ["tr", "en"]
    assert body["satir_sayisi"] == 1                              # metni olan satirlar
    assert sorted(d["rel_path"] for d in body["dosyalar"]) == [
        f"08_teslim/altyazi/{ORDER_FILM}.tr.ass", f"08_teslim/altyazi/{ORDER_FILM}.tr.srt"]


def test_post_kelime_senkronlu_srt_komutunu_calistirir_ve_uyarilari_ayirir(monkeypatch):
    _dublaj_yaz([{"id": "D1", "at": 0, "sure": 2, "metin": "Merhaba", "ceviri": {}}])

    def srt(args):
        ALTYAZI.mkdir(parents=True, exist_ok=True)
        (ALTYAZI / f"{ORDER_FILM}.tr.srt").write_text("1\n", encoding="utf-8")
        return 0, "UYARI blok 2: okuma hizi 19 karakter/sn (>17). Metni kisalt.\nSRT: x (3 blok, kelime senkronlu).\n", ""
    cagrilar = _sahte_hat(monkeypatch, {"srt": srt})
    r = client.post(BASE, json={"dil": "tr", "kelime": True})
    assert r.status_code == 200
    assert cagrilar == [("dublaj", ["srt", str(FILM), "--dil", "tr", "--kelime"])]     # hazirlik var: yeniden kurulmaz
    body = r.json()
    assert body["ok"] is True
    assert body["uyarilar"] == ["UYARI blok 2: okuma hizi 19 karakter/sn (>17). Metni kisalt."]
    assert [d["name"] for d in body["dosyalar"]] == [f"{ORDER_FILM}.tr.srt"]


def test_post_kelime_kapaliyken_bayrak_gonderilmez(monkeypatch):
    _dublaj_yaz([{"id": "D1", "at": 0, "sure": 2, "metin": "Merhaba", "ceviri": {}}])
    cagrilar = _sahte_hat(monkeypatch, {})
    assert client.post(BASE, json={"dil": "tr", "kelime": False}).status_code == 200
    assert cagrilar == [("dublaj", ["srt", str(FILM), "--dil", "tr"])]


def test_post_hazirlik_yoksa_once_hazirlar(monkeypatch):
    def hazirla(args):
        _dublaj_yaz([{"id": "D1", "at": 0, "sure": 2, "metin": "Hello", "ceviri": {}}], kaynak="en")
        return 0, "dublaj.json: 1 diyalog satiri.", ""
    cagrilar = _sahte_hat(monkeypatch, {"hazirla": hazirla})
    assert client.post(BASE, json={"dil": "en"}).status_code == 200
    assert cagrilar == [("dublaj", ["hazirla", str(FILM), "--kaynak-dil", "en"]),
                        ("dublaj", ["srt", str(FILM), "--dil", "en", "--kelime"])]


def test_post_diyalog_satiri_yoksa_anlasilir_hata_verir_ve_srt_calistirmaz(monkeypatch):
    def hazirla(args):
        _dublaj_yaz([])
        return 0, "dublaj.json: 0 diyalog satiri.", ""
    cagrilar = _sahte_hat(monkeypatch, {"hazirla": hazirla})
    r = client.post(BASE, json={"dil": "tr"})
    assert r.status_code == 422 and "diyalog" in r.json()["detail"].lower()
    assert [c[1][0] for c in cagrilar] == ["hazirla"]
    assert not DUBLAJ.exists()                                    # bos hazirlik birakilmaz: kurgu degisince yeniden denenir


def test_post_komut_hatasini_kullaniciya_aktarir(monkeypatch):
    _dublaj_yaz([{"id": "D1", "at": 0, "sure": 2, "metin": "", "ceviri": {}}])
    _sahte_hat(monkeypatch, {"srt": (1, "", "HATA: tr icin metni olan diyalog satiri yok")})
    r = client.post(BASE, json={"dil": "tr"})
    assert r.status_code == 400 and "metni olan" in r.json()["detail"]


@pytest.mark.parametrize("dil", ["", "TR", "tr; rm -rf", "türkçe", "--yeniden"])
def test_post_gecersiz_dil_kodunu_reddeder(monkeypatch, dil):
    cagrilar = _sahte_hat(monkeypatch, {})
    assert client.post(BASE, json={"dil": dil}).status_code == 422
    assert cagrilar == []
