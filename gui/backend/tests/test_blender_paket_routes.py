"""Faz B / B7: Blender paketi rotalari (qa, atmosfer, hava: is; turntable: dry-run + belirtec). runner sahte, canli film yok."""
from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from gui.backend.routes import blender_paket as bpr
from gui.backend.tests.film_root import NEW_FILM

_app = FastAPI()
_app.include_router(bpr.router, prefix="/api")
client = TestClient(_app)
BASE = f"/api/projects/{NEW_FILM}"
QA = f"{BASE}/shots/sc01_sh01/blender-qa"
ATM = f"{BASE}/shots/sc01_sh01/blender-atmosfer"
HAVA = f"{BASE}/shots/sc01_sh01/blender-hava"
TT = f"{BASE}/cast/characters/ayse/blender-turntable"
PLAN = {"ok": True, "islem": "turntable", "tahmin_dk": 2, "cikti_blend": "x.turntable.blend"}
DURUM_UYGUN = {"ok": True, "blender_path": "/Applications/Blender.app", "surum": "5.3.0", "surum_uygun": True}


@pytest.fixture
def sahte(monkeypatch):
    start = AsyncMock(return_value=SimpleNamespace(job_id="j-bp"))
    durum = {"veri": DURUM_UYGUN}
    plan = {"sonuc": (0, json.dumps(PLAN), "")}

    async def _capture(kind, argv, timeout=None):
        if argv[:1] == ["durum"]:
            return 0, json.dumps(durum["veri"]), ""
        return plan["sonuc"]

    capture = AsyncMock(side_effect=_capture)
    monkeypatch.setattr(bpr.runner, "start_job", start)
    monkeypatch.setattr(bpr.runner, "run_capture", capture)
    monkeypatch.setattr(bpr, "collect_telemetry", AsyncMock(return_value={"ram": {"available_gb": 30}, "gpu": {}}))
    return SimpleNamespace(start=start, capture=capture, durum=durum, plan=plan)


def _argv(mock):
    return [str(a) for a in mock.call_args.args[1]]


def _plan_argv(mock):
    return [[str(a) for a in c.args[1]] for c in mock.call_args_list if c.args[1][:1] != ["durum"]][-1]


def test_qa_dry_run_is_baslatmaz(sahte):
    r = client.post(QA, json={"profil": "game", "dry_run": True})
    assert r.status_code == 200, r.text
    assert r.json()["dry_run"] is True and r.json()["plan"]["ok"] is True
    sahte.start.assert_not_called()
    argv = _argv(sahte.capture)
    assert argv[0] == "qa" and argv[2:] == ["--plan", "sc01_sh01", "--profil", "game", "--sadece-plan", "--json"]


def test_qa_gorsel_gpu_kilidi(sahte):
    assert client.post(QA, json={"profil": "render", "gorsel": True}).json()["job_id"] == "j-bp"
    assert sahte.start.call_args.kwargs["is_gpu"] is True and "--gorsel" in _argv(sahte.start)
    client.post(QA, json={})
    assert sahte.start.call_args.kwargs["is_gpu"] is False and "--gorsel" not in _argv(sahte.start)
    assert sahte.start.call_args.args[0] == "blender"


def test_atmosfer_argv(sahte):
    r = client.post(ATM, json={"zaman": "golden", "bulut": 0.3, "gorus_m": 400, "yon": 90, "uzerine_yaz": True,
                               "renk_yaz": False})
    assert r.status_code == 200, r.text
    argv = _argv(sahte.start)
    assert argv[0] == "atmosfer" and argv[2:] == ["--plan", "sc01_sh01", "--zaman", "golden", "--bulut", "0.3",
                                                  "--gorus-m", "400.0", "--yon", "90.0", "--uzerine-yaz",
                                                  "--renk-yazma", "--json"]
    assert sahte.start.call_args.kwargs["is_gpu"] is False


def test_hava_argv(sahte):
    client.post(HAVA, json={"tur": "kar", "siddet": "heavy", "kar_kati": 0.5, "simsek": 2, "max_parcacik": 200000})
    argv = _argv(sahte.start)
    assert argv[:3] == ["hava", argv[1], "--plan"] and "--kar-kati" in argv and "--simsek" in argv
    assert argv[argv.index("--max-parcacik") + 1] == "200000" and argv[argv.index("--tur") + 1] == "kar"


@pytest.mark.parametrize("url,govde", [
    (QA, {"profil": "render", "kaynak": "x"}), (ATM, {"zaman": "golden", "grade": True}),
    (HAVA, {"tur": "kar", "save": "x.blend"}), (TT, {"motor": "workbench", "dry_run": True, "rig": "hdri"}),
    (QA, {"__proto__": {}}),
])
def test_bilinmeyen_anahtar_422(sahte, url, govde):
    assert client.post(url, json=govde).status_code == 422
    sahte.start.assert_not_called()
    sahte.capture.assert_not_called()


@pytest.mark.parametrize("url,govde", [
    (ATM, {"zaman": "dusk"}), (ATM, {}), (ATM, {"zaman": "golden", "bulut": 1.5}), (ATM, {"zaman": "noon", "yon": 400}),
    (HAVA, {"tur": "dolu"}), (HAVA, {"tur": "kar", "siddet": "asiri"}), (HAVA, {"tur": "kar", "islaklik": -0.1}),
    (QA, {"profil": "roblox"}), (TT, {"motor": "cycles", "dry_run": True}), (TT, {"boyut": "9999x1", "dry_run": True}),
])
def test_gecersiz_zaman_422(sahte, url, govde):
    assert client.post(url, json=govde).status_code == 422
    sahte.start.assert_not_called()


def test_hava_max_parcacik_siniri(sahte):
    assert client.post(HAVA, json={"tur": "yagmur", "max_parcacik": 400001}).status_code == 422
    assert client.post(HAVA, json={"tur": "yagmur", "max_parcacik": 400000}).status_code == 200
    assert client.post(HAVA, json={"kaldir": True}).status_code == 200
    assert "--kaldir" in _argv(sahte.start) and "--tur" not in _argv(sahte.start)
    assert client.post(HAVA, json={}).status_code == 422  # tur ya da kaldir gerekli


@pytest.mark.parametrize("kotu", ["a..b", "-x", "a b", "%2E%2E"])
def test_plan_kimligi_gecis_400(sahte, kotu):
    assert client.post(f"{BASE}/shots/{kotu}/blender-qa", json={}).status_code == 400
    sahte.start.assert_not_called()


def test_plan_kimligi_bolu_ve_nokta_nokta_rota_yok(sahte):
    assert client.post(f"{BASE}/shots/a%2Fb/blender-qa", json={}).status_code in (400, 404)
    assert client.post(f"{BASE}/shots/../blender-qa", json={}).status_code in (400, 404)  # istemci yolu normallestirir
    sahte.start.assert_not_called()


def test_turntable_kart_yolu_dogrulanir(sahte):
    assert client.post(f"{BASE}/cast/locations/liman/blender-turntable", json={"dry_run": True}).status_code == 400
    assert client.post(f"{BASE}/cast/characters/Ayse/blender-turntable", json={"dry_run": True}).status_code == 400
    sahte.capture.assert_not_called()


def test_cli_hatasi_400_metniyle(sahte):
    sahte.plan["sonuc"] = (1, "", "HATA: Plan sahnesi bulunamadi: sc01_sh01.blend.")
    r = client.post(ATM, json={"zaman": "golden", "dry_run": True})
    assert r.status_code == 400 and "Plan sahnesi bulunamadi" in r.json()["detail"]


def test_turntable_dry_run_belirtec_verir(sahte):
    r = client.post(TT, json={"motor": "eevee", "boyut": "512x512", "dry_run": True})
    assert r.status_code == 200, r.text
    veri = r.json()
    assert veri["dry_run"] is True and veri["confirm_token"] and veri["estimated_minutes"] == 2
    assert veri["ram_preflight"] == {"available_gb": 30}
    assert veri["blender"]["hazir"] is True and veri["blocked_reason"] is None
    argv = _plan_argv(sahte.capture)
    assert argv[0] == "turntable" and argv[2:] == ["--grup", "karakter", "--ad", "ayse", "--motor", "eevee", "--boyut",
                                                   "512x512", "--sadece-plan", "--json"]
    sahte.start.assert_not_called()


def test_turntable_belirtecsiz_reddedilir(sahte):
    assert client.post(TT, json={"motor": "workbench"}).status_code == 428
    assert client.post(TT, json={"motor": "workbench", "confirm_token": "uydurma"}).status_code == 428
    sahte.start.assert_not_called()


def test_turntable_argv_degisirse_belirtec_gecmez(sahte):
    token = client.post(TT, json={"motor": "workbench", "dry_run": True}).json()["confirm_token"]
    assert client.post(TT, json={"motor": "eevee", "confirm_token": token}).status_code == 428
    obj = f"{BASE}/cast/objects/ayse/blender-turntable"
    assert client.post(obj, json={"motor": "workbench", "confirm_token": token}).status_code == 428
    sahte.start.assert_not_called()


def test_turntable_ram_on_kontrolu_ve_mlx(sahte, monkeypatch):
    cagri = []
    monkeypatch.setattr(bpr, "unload_mlx_and_wait", lambda: cagri.append("mlx"))
    monkeypatch.setattr(bpr, "check_ram_preflight", lambda t, h3=True: cagri.append(("ram", h3)))
    token = client.post(TT, json={"dry_run": True}).json()["confirm_token"]
    r = client.post(TT, json={"confirm_token": token})
    assert r.status_code == 200 and r.json()["job_id"] == "j-bp"
    kw = sahte.start.call_args.kwargs
    assert kw["is_gpu"] is True and _argv(sahte.start)[-2:] == ["--onay", "--json"]
    asyncio.run(kw["pre_start"]())
    assert cagri == ["mlx", ("ram", False)]


def test_belirtec_yalniz_is_baslayinca_harcanir(sahte):
    token = client.post(TT, json={"dry_run": True}).json()["confirm_token"]
    sahte.start.side_effect = RuntimeError("GPU mesgul")
    with pytest.raises(RuntimeError):
        client.post(TT, json={"confirm_token": token})
    sahte.start.side_effect = None
    assert client.post(TT, json={"confirm_token": token}).status_code == 200
    assert client.post(TT, json={"confirm_token": token}).status_code == 428


def test_cikti_var_hatasi_gui_diliyle(sahte):
    """M8: GUI kullanicisi CLI bayragi gormez; Uzerine yaz kutusu soylenir."""
    sahte.plan["sonuc"] = (1, "", ("HATA: Cikti zaten var: 03_previz/blender/sc01_sh01.atmosfer.blend. "
                                  "Ezmek icin --uzerine-yaz verin (once .bak alinir)."))
    r = client.post(ATM, json={"zaman": "golden", "dry_run": True})
    detay = r.json()["detail"]
    assert r.status_code == 400 and "--" not in detay
    assert "sc01_sh01.atmosfer.blend" in detay and "üzerine yaz kutusunu işaretleyip" in detay


def test_renk_yazma_nedeni_gui_diliyle(sahte):
    plan = {**PLAN, "islem": "atmosfer", "renk": {"yazilir": False, "neden": "--renk-yazma: grade.json'a yazılmadı."}}
    sahte.plan["sonuc"] = (0, json.dumps(plan), "")
    neden = client.post(ATM, json={"zaman": "golden", "renk_yaz": False, "dry_run": True}).json()["plan"]["renk"]["neden"]
    assert "--" not in neden and "grade.json" in neden


@pytest.mark.parametrize("durum,parca", [
    ({"ok": False, "blender_path": None, "surum": None, "surum_uygun": False}, "bulunamadı"),
    ({"ok": True, "blender_path": "/b", "surum": "4.2.1", "surum_uygun": False}, "4.2.1"),
])
def test_turntable_blender_yok_ya_da_eski_engeller(sahte, monkeypatch, durum, parca):
    """M4: Blender yok/eski ise dry-run engel bildirir, belirtec vermez; baslatma MLX bosaltmadan once reddeder."""
    cagri = []
    monkeypatch.setattr(bpr, "unload_mlx_and_wait", lambda: cagri.append("mlx"))
    sahte.durum["veri"] = durum
    veri = client.post(TT, json={"dry_run": True}).json()
    assert veri["blender"]["hazir"] is False and parca in veri["blocked_reason"]
    assert veri["confirm_token"] is None
    sahte.durum["veri"] = DURUM_UYGUN
    token = client.post(TT, json={"dry_run": True}).json()["confirm_token"]
    sahte.durum["veri"] = durum
    r = client.post(TT, json={"confirm_token": token})
    assert r.status_code == 409 and parca in r.json()["detail"]
    sahte.start.assert_not_called()
    assert cagri == []
