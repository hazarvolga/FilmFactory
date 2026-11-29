"""One-sentence brief draft: no real model call (gonder is injected or the route function is patched)."""
import json

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from gui.backend import brief_draft, guards
from gui.backend.app import app
from gui.backend.routes import intent, projects
from gui.backend.tests.film_root import NEW_FILM

client = TestClient(app)
ORNEK = {k: f"{k} degeri" for k in brief_draft.ALANLAR}


def _sahte(icerik):
    return lambda govde: {"choices": [{"message": {"content": json.dumps(icerik)}}]}


def test_draft_returns_every_field_and_sends_schema():
    yakala = {}

    def gonder(govde):
        yakala.update(govde)
        return _sahte(ORNEK)(govde)

    alanlar = brief_draft.draft_brief("yagmurlu bir sabah", gonder=gonder)
    assert set(alanlar) == set(brief_draft.ALANLAR) and alanlar["amac"] == "amac degeri"
    assert yakala["temperature"] == 0 and yakala["response_format"]["type"] == "json_schema"


def test_draft_rejects_empty_and_unreadable():
    with pytest.raises(HTTPException) as e:
        brief_draft.draft_brief("  ", gonder=_sahte(ORNEK))
    assert e.value.status_code == 422
    with pytest.raises(HTTPException) as e:
        brief_draft.draft_brief("x", gonder=lambda g: {"choices": [{"message": {"content": "{bozuk"}}]})
    assert e.value.status_code == 502


def test_route_unloads_model_and_refuses_while_image_job_runs(monkeypatch):
    bosalt = []
    monkeypatch.setattr(projects, "draft_brief", lambda c: dict(ORNEK))
    monkeypatch.setattr(projects, "unload_model", lambda: bosalt.append(1))
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
    r = client.post(f"/api/projects/{NEW_FILM}/brief/draft", json={"cumle": "kisa bir film"})
    assert r.status_code == 200 and r.json()["fields"]["amac"] == "amac degeri" and bosalt == [1]
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: "sd-cli (PID 123)")
    assert client.post(f"/api/projects/{NEW_FILM}/brief/draft", json={"cumle": "x"}).status_code == 409
    assert intent  # unified under gpu_coordinator


def test_long_story_text_is_accepted_and_sent_whole():
    uzun = "Sahne 1. Mutfak, sabah. " * 600  # about 14k characters: a screenplay excerpt
    yakala = {}

    def gonder(govde):
        yakala.update(govde)
        return _sahte(ORNEK)(govde)

    brief_draft.draft_brief(uzun, gonder=gonder)
    assert yakala["messages"][1]["content"] == uzun.strip()
    with pytest.raises(HTTPException) as e:
        brief_draft.draft_brief("x" * (brief_draft.MAX_METIN + 1), gonder=_sahte(ORNEK))
    assert e.value.status_code == 422 and "30000" in e.value.detail


def test_route_keeps_story_text_next_to_the_brief(monkeypatch):
    monkeypatch.setattr(projects, "draft_brief", lambda c: dict(ORNEK))
    monkeypatch.setattr(projects, "unload_model", lambda: None)
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
    metin = "Yagmurlu bir sabah.\n\nKahve, pencere, sehir."
    assert client.post(f"/api/projects/{NEW_FILM}/brief/draft", json={"cumle": metin}).status_code == 200
    assert client.get(f"/api/projects/{NEW_FILM}/brief").json()["anlatim"].strip() == metin
    client.post(f"/api/projects/{NEW_FILM}/brief/draft", json={"cumle": "baska", "kaydet": False})
    assert client.get(f"/api/projects/{NEW_FILM}/brief").json()["anlatim"].strip() == metin


# ------------------------------------------------------------------ normalle: uydurma ve gecersiz degerleri sinirla (28.11.2026 uctan uca test)
def _ham(**ek):
    return {**{k: "" for k in brief_draft.ALANLAR}, "amac": "x", "ton": "gergin", **ek}


def test_normalle_gpu_butcesi_secenek_kumesine_iner():
    n = brief_draft.normalle
    assert n(_ham(gpu="3 gün"), "")["gpu"] == "4 saat"            # '3 gun' gecersiz birim degil ama sinir disi: tavana
    assert n(_ham(gpu="45 dakika"), "")["gpu"] == "1 saat" and n(_ham(gpu="20 dk"), "")["gpu"] == "30 dk"
    assert n(_ham(gpu="yeterince"), "")["gpu"] == "1 saat" and n(_ham(gpu=""), "")["gpu"] == "1 saat"
    assert n(_ham(gpu="2 saat"), "")["gpu"] == "2 saat"


def test_normalle_sure_makul_degilse_varsayilan():
    n = brief_draft.normalle
    assert n(_ham(sure="1 dk"), "")["sure"] == "1 dk" and n(_ham(sure="10 saniye"), "")["sure"] == "10 sn"
    assert n(_ham(sure="3 gün"), "")["sure"] == "30 sn" and n(_ham(sure="uzun"), "")["sure"] == "30 sn"
    assert n(_ham(sure="9 saat"), "")["sure"] == "30 sn"


def test_normalle_platform_metinde_gecmiyorsa_youtube_16_9():
    n = brief_draft.normalle
    assert n(_ham(platform="Sinema 21:9"), "kedi fareyi kovalar")["platform"] == "YouTube 16:9"
    assert n(_ham(platform="Sinema 21:9"), "sinema icin 21:9 bir film")["platform"] == "Sinema 21:9"
    assert n(_ham(platform="Instagram Reels 9:16"), "reels videosu")["platform"] == "Instagram Reels 9:16"
    assert n(_ham(platform="TikTok"), "tiktok icin")["platform"] == "TikTok 9:16" and n(_ham(platform=""), "")["platform"] == "YouTube 16:9"


def test_normalle_metinde_dayanagi_olmayan_alanlari_bosaltir():
    n = brief_draft.normalle
    uydurma = _ham(yasaklar="Karakterlerin konusmasi", ses="Doga sesleri", muzik="Gerilimli orkestral", izleyici="Genc yetiskinler",
                   teslim="Goruntu kurgusu")
    bos = n(uydurma, "Kedi fareyi kovalar, kurtadama doner.")
    assert all(bos[k] == "" for k in ("yasaklar", "ses", "muzik", "izleyici", "teslim")) and bos["amac"] == "x" and bos["ton"] == "gergin"
    dolu = n(uydurma, "Konusma olmasin, sadece doga sesi ve gerilimli muzik. Genc izleyici icin. Teslim: mp4.")
    assert all(dolu[k] for k in ("yasaklar", "ses", "muzik", "izleyici", "teslim"))


def test_draft_brief_normalize_eder():
    ham = _ham(sure="1 dk", platform="Sinema 21:9", gpu="3 gün", yasaklar="insan benzeri duygusal catismalar")
    alanlar = brief_draft.draft_brief("yavru kedi fareyi kovalar", gonder=_sahte(ham))
    assert (alanlar["platform"], alanlar["gpu"], alanlar["yasaklar"]) == ("YouTube 16:9", "4 saat", "")
