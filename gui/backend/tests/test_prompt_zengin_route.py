"""H3 prompt zenginleştirme uçları: durum (GET), üretim (ön kontrol + belirteç + 8 GB RAM kapısı, LLM işi), toplu üretim,
elle düzenleme (PUT). Gerçek sinema.py, LLM ya da GPU çağrısı yok: runner ve telemetri mock."""
from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.config import ALLOWED_SUBCOMMANDS
from gui.backend.routes import prompt_zengin
from gui.backend.tests.film_root import ROOT

client = TestClient(app)
SLUG = "prompt-zengin-film"
FILM = (ROOT / SLUG).resolve()
PLAN = "sc01_sh01"
URL = f"/api/projects/{SLUG}/shots/{PLAN}/prompt-zengin"
HEPSI = f"/api/projects/{SLUG}/prompt-zengin/hepsi"
ON = {"durum": "on-kontrol", "model": "qwen", "model_hazir": True, "tahmin_dk": 1.0, "mesaj": "",
      "planlar": [{"plan": PLAN, "durum": "uretilecek", "tazelik": "yok"}], "atlanan": []}
BOL_RAM = {"ram": {"available_gb": 30.0, "mlx_serve_rss_gb": 2.0}, "gpu": {}}
AZ_RAM = {"ram": {"available_gb": 3.0, "mlx_serve_rss_gb": 20.0}, "gpu": {}}


@pytest.fixture(scope="module", autouse=True)
def film():
    (FILM / "03_previz").mkdir(parents=True, exist_ok=True)
    (FILM / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [{"id": PLAN}]}), encoding="utf-8")


@pytest.fixture
def sahte(monkeypatch):
    capture = AsyncMock(return_value=(0, json.dumps(ON), ""))

    async def start(*args, **kwargs):
        if kwargs.get("pre_start") is not None:
            await kwargs["pre_start"]()
        return SimpleNamespace(job_id="j-prompt")

    start_mock = AsyncMock(side_effect=start)
    telemetri = AsyncMock(return_value=BOL_RAM)
    monkeypatch.setattr(prompt_zengin.runner, "run_capture", capture)
    monkeypatch.setattr(prompt_zengin.runner, "start_job", start_mock)
    monkeypatch.setattr(prompt_zengin, "collect_telemetry", telemetri)
    return SimpleNamespace(capture=capture, start=start_mock, telemetri=telemetri)


def _belirtec(url: str, govde: dict) -> str:
    r = client.post(url, json={**govde, "dry_run": True})
    assert r.status_code == 200, r.text
    assert r.json()["confirm_token"]
    return r.json()["confirm_token"]


def test_prompt_alt_komutu_izinli():
    assert "prompt" in ALLOWED_SUBCOMMANDS


def test_get_durum_plan_kaydini_dondurur(sahte):
    plan = {"plan": PLAN, "tazelik": "taze", "kaynak": "model", "kayit": {"metin": "x"}, "son_prompt": "p",
            "son_kaynak": "zengin", "hata": None}
    sahte.capture.return_value = (0, json.dumps({"film": SLUG, "ozet": {}, "planlar": [plan]}), "")
    r = client.get(URL)
    assert r.status_code == 200, r.text
    assert r.json() == plan
    assert sahte.capture.call_args.args[:2] == ("prompt", ["durum", str(FILM), "--plan", PLAN, "--json"])


def test_gecersiz_plan_400(sahte):
    assert client.get(f"/api/projects/{SLUG}/shots/..%2Fx/prompt-zengin").status_code in (400, 404)
    assert client.get(f"/api/projects/{SLUG}/shots/a$b/prompt-zengin").status_code == 400


def test_dry_run_on_kontrol_ve_argv(sahte):
    r = client.post(URL, json={"yeniden": True, "dry_run": True})
    v = r.json()
    assert r.status_code == 200 and v["ok"] is True and v["confirm_token"] and v["data"] == ON
    assert "~1 dk" in v["estimate"]
    assert sahte.capture.call_args.args[1] == ["zenginlestir", str(FILM), "--plan", PLAN, "--yaz", "--yeniden",
                                               "--on-kontrol", "--json"]
    sahte.start.assert_not_called()


def test_byok_ucunda_tahmin_yerel_gpu_demez(sahte):
    sahte.capture.return_value = (0, json.dumps({**ON, "saglayici": "openai_uyumlu", "model": "ornek/model-1"}), "")
    v = client.post(URL, json={"dry_run": True}).json()
    assert v["estimate"].startswith("OpenAI uyumlu uç ornek/model-1") and "yerel GPU kullanmaz" in v["estimate"]


def test_belirtecsiz_422_yanlis_belirtec_428(sahte):
    assert client.post(URL, json={}).status_code == 422
    assert client.post(URL, json={"confirm_token": "sahte"}).status_code == 428
    sahte.start.assert_not_called()


def test_belirtec_baska_argv_icin_gecmez(sahte):
    tok = _belirtec(URL, {"yeniden": False})
    assert client.post(URL, json={"yeniden": True, "confirm_token": tok}).status_code == 428


def test_gercek_istek_llm_isi_baslatir(sahte):
    tok = _belirtec(URL, {})
    r = client.post(URL, json={"confirm_token": tok})
    assert r.status_code == 200, r.text
    assert r.json() == {"ok": True, "job_id": "j-prompt", "stream_url": "/api/jobs/j-prompt/stream"}
    args, kw = sahte.start.call_args
    assert args[:2] == ("prompt", ["zenginlestir", str(FILM), "--plan", PLAN, "--yaz", "--json"])
    assert kw["is_gpu"] is True and kw["slug"] == SLUG
    assert client.post(URL, json={"confirm_token": tok}).status_code == 428


def test_ram_yetersizse_412_ve_belirtec_harcanmaz(sahte):
    tok = _belirtec(URL, {})
    sahte.telemetri.return_value = AZ_RAM
    assert client.post(URL, json={"confirm_token": tok}).status_code == 412
    sahte.telemetri.return_value = BOL_RAM
    assert client.post(URL, json={"confirm_token": tok}).status_code == 200


def test_hepsi_varsayilan_bayat_ve_argv(sahte):
    tok = _belirtec(HEPSI, {})
    assert sahte.capture.call_args.args[1] == ["zenginlestir", str(FILM), "--hepsi", "--bayat", "--yaz", "--on-kontrol", "--json"]
    r = client.post(HEPSI, json={"confirm_token": tok})
    assert r.status_code == 200
    assert sahte.start.call_args.args[1] == ["zenginlestir", str(FILM), "--hepsi", "--bayat", "--yaz", "--json"]
    _belirtec(HEPSI, {"sadece_bayat": False, "yeniden": True})
    assert sahte.capture.call_args.args[1] == ["zenginlestir", str(FILM), "--hepsi", "--yaz", "--yeniden", "--on-kontrol", "--json"]


def test_put_elle_kayit(sahte):
    kayit = {"metin": "Close-up.", "kaynak": "elle", "girdi_imzasi": "abc"}
    sahte.capture.return_value = (0, json.dumps({"film": SLUG, "plan": PLAN, "kayit": kayit}), "")
    r = client.put(URL, json={"metin": "Close-up."})
    assert r.status_code == 200 and r.json() == {"ok": True, "plan": PLAN, "kayit": kayit}
    assert sahte.capture.call_args.args[1] == ["kaydet", str(FILM), "--plan", PLAN, "--metin", "Close-up.", "--json"]


def test_put_dogrulama(sahte):
    assert client.put(URL, json={"metin": "   "}).status_code == 422
    assert client.put(URL, json={"metin": "x" * 7001}).status_code == 422
    assert client.put(URL, json={"metin": "a", "kaynak": "model"}).status_code == 422
    sahte.capture.return_value = (2, json.dumps({"hata": "kayitsiz kimlik", "kod": 2}), "")
    r = client.put(URL, json={"metin": "Close-up."})
    assert r.status_code == 422 and "kayitsiz" in r.json()["detail"]
