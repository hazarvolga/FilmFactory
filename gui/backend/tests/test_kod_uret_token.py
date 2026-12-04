"""Faz 5.2: sahne üret / düzelt (ön kontrol + onay belirteci + RAM kapısı) ve şablona dön.

Gerçek sinema.py, LLM ya da GPU çağrısı yok: runner ve telemetri mock.
"""
from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import kod_uret
from gui.backend.tests.film_root import ROOT

client = TestClient(app)
SLUG = "kod-token-film"
FILM = (ROOT / SLUG).resolve()
PLAN = "sc01_sh01"
URL = f"/api/projects/{SLUG}/kod/sahne-uret"
DRY = {"durum": "dry-run", "plan": PLAN, "model": "qwen-coder", "model_hazir": True, "stil": None,
       "tur": 3, "tahmin_dk": 4.5, "uyarilar": ["Kod modeli ve görsel model belleği kullanır."]}
BOL_RAM = {"ram": {"available_gb": 30.0, "mlx_serve_rss_gb": 2.0}, "gpu": {}}
AZ_RAM = {"ram": {"available_gb": 3.0, "mlx_serve_rss_gb": 20.0}, "gpu": {}}


@pytest.fixture(scope="module", autouse=True)
def kod_filmi():
    (FILM / "03_previz").mkdir(parents=True, exist_ok=True)
    sl = {"fps": 24, "shots": [{"id": PLAN}, {"id": "sc01_sh02"}]}
    (FILM / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")


@pytest.fixture
def sahte(monkeypatch):
    """run_capture dry-run JSON'u döndürür; start_job pre_start'ı gerçekten çağırır (RAM kapısı sınanır)."""
    capture = AsyncMock(return_value=(0, json.dumps(DRY), ""))

    async def start(*args, **kwargs):
        if kwargs.get("pre_start") is not None:
            await kwargs["pre_start"]()
        return SimpleNamespace(job_id="j-sahne")

    start_mock = AsyncMock(side_effect=start)
    telemetri = AsyncMock(return_value=BOL_RAM)
    monkeypatch.setattr(kod_uret.runner, "run_capture", capture)
    monkeypatch.setattr(kod_uret.runner, "start_job", start_mock)
    monkeypatch.setattr(kod_uret, "collect_telemetry", telemetri)
    return SimpleNamespace(capture=capture, start=start_mock, telemetri=telemetri)


def _belirtec(govde: dict) -> str:
    r = client.post(URL, json={**govde, "dry_run": True})
    assert r.status_code == 200, r.text
    tok = r.json()["confirm_token"]
    assert tok
    return tok


def test_dry_run_yaniti_ve_argv(sahte):
    r = client.post(URL, json={"plan": PLAN, "stil": "manga", "dry_run": True})
    assert r.status_code == 200, r.text
    veri = r.json()
    assert veri["dry_run"] is True and veri["ok"] is True and veri["confirm_token"]
    assert veri["estimate"] == "Yerel kod modeli · GPU kullanır · ~4.5 dk"
    assert veri["data"] == DRY
    assert sahte.capture.call_args.args[0] == "kod"
    assert sahte.capture.call_args.args[1] == ["sahne-uret", str(FILM), "--plan", PLAN, "--stil", "manga",
                                               "--dry-run", "--json"]
    sahte.start.assert_not_called()


def test_dry_run_cli_hatasi_belirtec_yok(sahte):
    sahte.capture.return_value = (2, json.dumps({"durum": "hata", "mesaj": "shotlist.json'da plan yok"}), "")
    veri = client.post(URL, json={"plan": PLAN, "dry_run": True}).json()
    assert veri["ok"] is False and veri["confirm_token"] is None and veri["exit_code"] == 2


def test_sahne_uret_tokensiz_403_ya_da_422(sahte):
    r = client.post(URL, json={"plan": PLAN})
    assert r.status_code == 422
    assert "ön kontrol" in r.json()["detail"]
    sahte.start.assert_not_called()


def test_sahne_uret_kotu_belirtec_428(sahte):
    assert client.post(URL, json={"plan": PLAN, "confirm_token": "uydurma"}).status_code == 428
    sahte.start.assert_not_called()


def test_sahne_uret_token_argv_degisince_gecersiz(sahte):
    tok = _belirtec({"plan": PLAN, "stil": "manga"})
    r = client.post(URL, json={"plan": PLAN, "stil": "hologram", "confirm_token": tok})
    assert r.status_code == 428
    sahte.start.assert_not_called()


def test_sahne_uret_is_gpu_true(sahte):
    tok = _belirtec({"plan": PLAN})
    r = client.post(URL, json={"plan": PLAN, "confirm_token": tok})
    assert r.status_code == 200, r.text
    assert r.json() == {"ok": True, "job_id": "j-sahne", "stream_url": "/api/jobs/j-sahne/stream"}
    args, kwargs = sahte.start.call_args
    assert args[0] == "kod" and args[1] == ["sahne-uret", str(FILM), "--plan", PLAN]
    assert kwargs["is_gpu"] is True and kwargs["slug"] == SLUG
    assert kwargs["label"].startswith("Sahne üret:")


def test_kayitli_yanit_argvde_yok(sahte):
    tok = _belirtec({"plan": PLAN, "duzeltme": "kamera daha yavaş"})
    client.post(URL, json={"plan": PLAN, "duzeltme": "kamera daha yavaş", "confirm_token": tok})
    for cagri in [*sahte.capture.call_args_list, *sahte.start.call_args_list]:
        assert not any("kayitli" in str(a) for a in cagri.args[1])
    r = client.post(URL, json={"plan": PLAN, "kayitli_yanit": "/tmp/x", "dry_run": True})
    assert r.status_code == 422


def test_duzeltme_argv_ve_etiket(sahte):
    tok = _belirtec({"plan": PLAN, "duzeltme": "kar daha yoğun"})
    r = client.post(URL, json={"plan": PLAN, "duzeltme": "kar daha yoğun", "confirm_token": tok})
    assert r.status_code == 200
    args, kwargs = sahte.start.call_args
    assert args[1] == ["sahne-uret", str(FILM), "--plan", PLAN, "--duzeltme", "kar daha yoğun"]
    assert "düzeltme" in kwargs["label"]


@pytest.mark.parametrize("duzeltme", ["x" * 501, "satir\nsonu", "sekme\tvar", "   "])
def test_duzeltme_uzunluk_siniri_422(sahte, duzeltme):
    r = client.post(URL, json={"plan": PLAN, "duzeltme": duzeltme, "dry_run": True})
    assert r.status_code == 422
    sahte.capture.assert_not_called()


def test_gecersiz_plan_ve_stil(sahte):
    assert client.post(URL, json={"plan": "../x", "dry_run": True}).status_code == 400
    assert client.post(URL, json={"plan": PLAN, "stil": "pastel", "dry_run": True}).status_code == 422
    sahte.capture.assert_not_called()


def test_token_yalniz_is_baslayinca_harcanir(sahte):
    tok = _belirtec({"plan": PLAN})
    sahte.telemetri.return_value = AZ_RAM
    r = client.post(URL, json={"plan": PLAN, "confirm_token": tok})
    assert r.status_code == 412
    assert "8" in r.json()["detail"]   # hafif kural (8 GB), H3'ün 24 GB eşiği değil
    sahte.telemetri.return_value = BOL_RAM
    r = client.post(URL, json={"plan": PLAN, "confirm_token": tok})
    assert r.status_code == 200, r.text
    assert client.post(URL, json={"plan": PLAN, "confirm_token": tok}).status_code == 428


# --- şablona dön ---------------------------------------------------------------

def test_sablona_don_tokensiz_run_capture(sahte):
    sahte.capture.return_value = (0, json.dumps({"durum": "sablona_dondu", "plan": PLAN, "tasinan": []}), "")
    r = client.post(f"/api/projects/{SLUG}/kod/sablona-don", json={"plan": PLAN})
    assert r.status_code == 200, r.text
    assert r.json()["durum"] == "sablona_dondu"
    assert sahte.capture.call_args.args[1] == ["sablona-don", str(FILM), "--plan", PLAN, "--json"]
    sahte.start.assert_not_called()


def test_sablona_don_bilinmeyen_anahtar_422(sahte):
    r = client.post(f"/api/projects/{SLUG}/kod/sablona-don", json={"plan": PLAN, "sil": True})
    assert r.status_code == 422
    sahte.capture.assert_not_called()
