"""Faz C4: karakter sayfasi rotalari (liste, dry-run + belirtecli uretim, panel duzeltme). runner, ceviri ve telemetri sahte;
film gecici kokte, canli film yok."""
from __future__ import annotations

import asyncio
import json
import shutil
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from gui.backend.editors import brief as brief_editor
from gui.backend.routes import cast as cast_route
from gui.backend.routes import cast_sheet as cs
from gui.backend.tests.film_root import ROOT

import _karakter_sayfa as ks  # skill module  # isort: skip

SLUG = "sayfa-film"
FILM = ROOT / SLUG
KOK = FILM / "01_bible" / "referans" / "karakter"
_app = FastAPI()
_app.include_router(cs.router, prefix="/api")
_app.include_router(cast_route.router, prefix="/api")
client = TestClient(_app)
BASE = f"/api/projects/{SLUG}/cast/characters/ayse"
PLAN = {"dry_run": True, "sayfa": "ayse__sayfa__s42", "yol": "flux", "yol_neden": "FLUX yolu secildi",
        "tahmin_dk": 10, "paneller": []}


def _cont(veri):
    (FILM / "continuity.json").write_text(json.dumps(veri), encoding="utf-8")


@pytest.fixture
def sahte(monkeypatch):
    shutil.rmtree(FILM, ignore_errors=True)
    KOK.mkdir(parents=True)
    _cont({"characters": {"ayse": {"description": "a woman in a field jacket"}, "bob": {"description": "a man"}}})
    start = AsyncMock(return_value=SimpleNamespace(job_id="j-s", status="queued"))
    plan = {"sonuc": (0, "bilgi satiri\n" + json.dumps(PLAN), "")}
    capture = AsyncMock(side_effect=lambda kind, argv, timeout=None: plan["sonuc"])
    monkeypatch.setattr(cs.runner, "start_job", start)
    monkeypatch.setattr(cs.runner, "run_capture", capture)
    monkeypatch.setattr(cs, "collect_telemetry", AsyncMock(return_value={"ram": {"available_gb": 30}, "gpu": {}}))
    monkeypatch.setattr(cs, "translate", lambda text, mode, kind="karakter", gonder=None, context="": f"EN({text})")
    monkeypatch.setattr(cs, "unload_model", lambda: None)
    monkeypatch.setattr(cs, "_unload_image_model", lambda flux=False: None)
    yield SimpleNamespace(start=start, capture=capture, plan=plan)
    shutil.rmtree(FILM, ignore_errors=True)


def _sayfa(ad_sayfa="ayse__sayfa__s42", kimlik="ayse", tarif="a woman in a field jacket", png=True, kaynak_sayfa=None):
    kl = KOK / ad_sayfa
    kl.mkdir(parents=True)
    paneller = {}
    for p in ks.PANELLER:
        (kl / f"{p}.png").write_bytes(b"p")
        paneller[p] = {"dosya": f"{p}.png", "kaynak": "t2i" if p == "on" else "edit", "seed": 42, "girdiler": []}
    veri = ks.sayfa_json_kur(kimlik=kimlik, tur="insan", seed=42, yol="flux", yol_neden="n", tarif=tarif,
                             paneller=paneller, prop_kaynak="kostum", kaynak_sayfa=kaynak_sayfa)
    (kl / "sayfa.json").write_text(json.dumps(veri), encoding="utf-8")
    if png:
        (KOK / f"{ad_sayfa}.png").write_bytes(b"birlesik")
    return kl


def _argv(mock):
    return [str(a) for a in mock.call_args.args[1]]


def test_sheets_listeler_bayat_ve_eksik(sahte):
    _sayfa()
    _sayfa("ayse__sayfa__s52", tarif="eski tarif")
    (KOK / "ayse__sayfa__s62.yarim").mkdir()
    (KOK / "ayse__sayfa__s62.yarim" / "on.png").write_bytes(b"p")
    bozuk = _sayfa("ayse__sayfa__s72")
    (bozuk / "goz.png").unlink()
    _sayfa("bob__sayfa__s42", kimlik="bob")
    _cont({"characters": {"ayse": {"description": "a woman in a field jacket",
                                   "ref": "01_bible/referans/karakter/ayse__sayfa__s42.png"}}})
    veri = client.get(f"{BASE}/sheets").json()
    adlar = {s["name"]: s for s in veri["sheets"]}
    assert set(adlar) == {"ayse__sayfa__s42", "ayse__sayfa__s52", "ayse__sayfa__s62"}
    s42 = adlar["ayse__sayfa__s42"]
    assert s42["kilitli"] is True and s42["bayat"] is False and s42["eksik"] is False and s42["seed"] == 42
    assert s42["png"] == "01_bible/referans/karakter/ayse__sayfa__s42.png" and s42["yol"] == "flux"
    assert [p["id"] for p in s42["panels"]] == list(ks.PANELLER)
    assert s42["panels"][0] == {"id": "on", "rel": "01_bible/referans/karakter/ayse__sayfa__s42/on.png", "kaynak": "t2i",
                                "url": f"/api/media/{SLUG}/01_bible/referans/karakter/ayse__sayfa__s42/on.png"}
    assert adlar["ayse__sayfa__s52"]["bayat"] is True and adlar["ayse__sayfa__s52"]["kilitli"] is False
    assert adlar["ayse__sayfa__s62"]["eksik"] is True and adlar["ayse__sayfa__s62"]["png"] is None


def test_sheets_gecersiz_ad(sahte):
    assert client.get(f"/api/projects/{SLUG}/cast/characters/Ayse/sheets").status_code == 422


def test_sheet_tarifsiz_422(sahte):
    _cont({"characters": {"ayse": {}}})
    assert client.post(f"{BASE}/sheet", json={"dry_run": True}).status_code == 422
    sahte.capture.assert_not_called()


def test_sheet_dry_run_belirtec_verir_is_baslatmaz(sahte):
    r = client.post(f"{BASE}/sheet", json={"yol": "flux", "prop": "a brass compass", "dry_run": True})
    assert r.status_code == 200, r.text
    veri = r.json()
    assert veri["dry_run"] is True and veri["confirm_token"] and veri["plan"]["sayfa"] == "ayse__sayfa__s42"
    assert veri["estimated_minutes"] == 10 and veri["ram_preflight"] == {"available_gb": 30}
    argv = _argv(sahte.capture)
    assert argv[0] == "sayfa" and argv[2:] == ["--ad", "ayse", "--yol", "flux", "--seed", "42",
                                               "--prop=a brass compass", "--flux", "--dry-run", "--json"]
    sahte.start.assert_not_called()


def test_sheet_dry_run_cli_hatasi_422(sahte):
    sahte.plan["sonuc"] = (1, "", "HATA: 3B yolu kullanilamaz: turntable karesi eksik: arka")
    r = client.post(f"{BASE}/sheet", json={"yol": "3b", "dry_run": True})
    assert r.status_code == 422 and "turntable karesi eksik" in r.json()["detail"]


def test_sheet_belirtecsiz_reddedilir(sahte):
    assert client.post(f"{BASE}/sheet", json={}).status_code == 428
    assert client.post(f"{BASE}/sheet", json={"confirm_token": "uydurma"}).status_code == 428
    sahte.start.assert_not_called()


def test_sheet_argv_degisirse_belirtec_gecmez(sahte):
    token = client.post(f"{BASE}/sheet", json={"dry_run": True}).json()["confirm_token"]
    assert client.post(f"{BASE}/sheet", json={"yol": "3b", "confirm_token": token}).status_code == 428
    _sayfa()                                    # arada yeni sayfa: tohum 52 olur
    assert client.post(f"{BASE}/sheet", json={"confirm_token": token}).status_code == 428
    sahte.start.assert_not_called()


def test_sheet_pre_start_bosaltir_ve_ram_denetler(sahte, monkeypatch):
    cagri = []
    monkeypatch.setattr(cs, "unload_mlx_and_wait", lambda: cagri.append("mlx"))
    monkeypatch.setattr(cs, "check_ram_preflight", lambda t, h3=True: cagri.append(("ram", h3)))
    monkeypatch.setattr(cs, "_unload_image_model", lambda flux=False: cagri.append(("bosalt", flux)))
    token = client.post(f"{BASE}/sheet", json={"dry_run": True}).json()["confirm_token"]
    r = client.post(f"{BASE}/sheet", json={"confirm_token": token})
    assert r.status_code == 200 and r.json()["job_id"] == "j-s" and r.json()["stream_url"] == "/api/jobs/j-s/stream"
    kw = sahte.start.call_args.kwargs
    assert sahte.start.call_args.args[0] == "gorsel" and kw["is_gpu"] is True
    assert _argv(sahte.start)[-2:] == ["--flux", "--json"] and "--dry-run" not in _argv(sahte.start)
    asyncio.run(kw["pre_start"]())
    asyncio.run(kw["on_finish"](0))
    assert cagri == ["mlx", ("ram", False), ("bosalt", True)]


def test_belirtec_yalniz_is_baslayinca_harcanir(sahte):
    token = client.post(f"{BASE}/sheet", json={"dry_run": True}).json()["confirm_token"]
    sahte.start.side_effect = RuntimeError("GPU mesgul")
    with pytest.raises(RuntimeError):
        client.post(f"{BASE}/sheet", json={"confirm_token": token})
    sahte.start.side_effect = None
    assert client.post(f"{BASE}/sheet", json={"confirm_token": token}).status_code == 200
    assert client.post(f"{BASE}/sheet", json={"confirm_token": token}).status_code == 428


@pytest.mark.parametrize("url,govde", [
    ("sheet", {"dry_run": True, "rig": "x"}), ("sheet", {"__proto__": {}}), ("sheet", {"yol": "blender", "dry_run": True}),
    ("sheet", {"prop": "x" * 161, "dry_run": True}),
    ("sheet/panel", {"sayfa": "ayse__sayfa__s42", "panel": "eller", "not_tr": "x", "confirm_token": "t"}),
    ("sheet/panel", {"sayfa": "ayse__sayfa__s42", "panel": "bacak", "not_tr": "x"}),
    ("sheet/panel", {"sayfa": "ayse__sayfa__s42", "panel": "eller", "not_tr": "x" * 601}),
    ("sheet/panel", {"sayfa": "ayse__sayfa__s42", "panel": "eller", "not_tr": "  "}),
    ("sheet/panel", {"sayfa": "ayse__sayfa__s42", "panel": "eller", "not_tr": "x", "bolge": [1, 2, 3]}),
    ("sheet/panel", {"sayfa": "ayse__sayfa__s42", "panel": "eller", "not_tr": "x", "bolge": [-1, 2, 3, 4]}),
    ("sheet/panel", {"sayfa": "ayse__sayfa__s42", "panel": "eller", "not_tr": "x", "bolge": [1, 2, 0, 4]}),
    ("sheet/panel", {"sayfa": "ayse__sayfa__s42", "panel": "eller", "not_tr": "x", "temel": "arka"}),
    ("sheet/panel", {"sayfa": "ayse__sayfa__s42", "panel": "eller", "not_tr": "x", "bolge": [1, 2, 3, 4], "temel": "on"}),
    ("sheet/panel", {"sayfa": "ayse__sayfa__s42", "panel": "eller", "not_tr": "x", "bolge": [800, 0, 100, 100]}),
    ("sheet/panel", {"sayfa": "ayse__sayfa__s42", "panel": "arka", "not_tr": "x", "bolge": [0, 1300, 10, 200]}),
    ("sheet/panel", {"sayfa": "ayse__sayfa__s42", "panel": "eller", "not_tr": "x", "bolge": ["5", 2, 3, 4]}),
    ("sheet/panel", {"sayfa": "ayse__sayfa__s42", "panel": "eller", "not_tr": "x", "bolge": [5.0, 2, 3, 4]}),
    ("sheet/panel", {"sayfa": "ayse__sayfa__s42", "panel": "eller", "not_tr": "x", "bolge": [True, 2, 3, 4]}),
    ("sheet", {"dry_run": "true"}), ("sheet", {"dry_run": 1}),
])
def test_bilinmeyen_anahtar_422(sahte, url, govde):
    _sayfa()
    assert client.post(f"{BASE}/{url}", json=govde).status_code == 422
    sahte.start.assert_not_called()
    sahte.capture.assert_not_called()


@pytest.mark.parametrize("sayfa", ["../x", "bob__sayfa__s42", "ayse__sayfa__s99", "ayse__sayfa__s42/../x"])
def test_panel_gecersiz_sayfa_adi_ve_baska_kimlik_422(sahte, sayfa):
    _sayfa()
    _sayfa("bob__sayfa__s42", kimlik="bob")
    r = client.post(f"{BASE}/sheet/panel", json={"sayfa": sayfa, "panel": "eller", "not_tr": "eldiven parmaksiz olsun"})
    assert r.status_code == 422
    sahte.start.assert_not_called()


def test_panel_bolge_argv(sahte):
    _sayfa()
    r = client.post(f"{BASE}/sheet/panel", json={"sayfa": "ayse__sayfa__s42", "panel": "eller",
                                                 "not_tr": "eldiven parmaksiz olsun", "bolge": [10, 20, 300, 400]})
    assert r.status_code == 200, r.text
    assert r.json() == {"job_id": "j-s", "status": "queued", "stream_url": "/api/jobs/j-s/stream",
                        "talimat": "EN(eldiven parmaksiz olsun)"}
    argv = _argv(sahte.start)
    assert argv[0] == "sayfa-panel" and argv[2:] == [
        "--ad", "ayse", "--sayfa", "ayse__sayfa__s42", "--panel", "eller", "--talimat=EN(eldiven parmaksiz olsun)",
        "--temel", "panel", "--bolge", "10,20,300,400", "--flux", "--json"]
    assert sahte.start.call_args.kwargs["is_gpu"] is True
    client.post(f"{BASE}/sheet/panel", json={"sayfa": "ayse__sayfa__s42", "panel": "goz", "not_tr": "x", "temel": "on"})
    assert "--bolge" not in _argv(sahte.start) and _argv(sahte.start)[_argv(sahte.start).index("--temel") + 1] == "on"


def test_kind_sayfa():
    assert cast_route._kind("ayse__sayfa__s42.png") == "sayfa"
    assert cast_route._kind("ayse__sayfa__s42_r1.png") == "sayfa"
    assert cast_route._kind("ayse__kart__r1.png") == "revize" and cast_route._kind("ayse__kart__s42.png") == "aday"


def test_taslak_secim_bozuk_sayfa_422(sahte):
    bozuk = _sayfa()
    (bozuk / "goz.png").unlink()
    cont = {"characters": {"ayse": {"description": "a woman"}}}
    with pytest.raises(HTTPException) as e:
        brief_editor._apply_reference_updates(FILM.resolve(), cont, [
            {"group": "characters", "card": "ayse", "path": "01_bible/referans/karakter/ayse__sayfa__s42.png"}])
    assert e.value.status_code == 422 and "ref" not in cont["characters"]["ayse"]
    (bozuk / "goz.png").write_bytes(b"p")
    brief_editor._apply_reference_updates(FILM.resolve(), cont, [
        {"group": "characters", "card": "ayse", "path": "01_bible/referans/karakter/ayse__sayfa__s42.png"}])
    assert cont["characters"]["ayse"] == {"description": "a woman", "ref": "01_bible/referans/karakter/ayse__sayfa__s42.png",
                                          "kaynak": "yonetmen"}


def test_bolge_ust_siniri_panel_boyutunda(sahte):
    _sayfa()
    r = client.post(f"{BASE}/sheet/panel", json={"sayfa": "ayse__sayfa__s42", "panel": "arka", "not_tr": "x",
                                                 "bolge": [0, 0, 704, 1408]})
    assert r.status_code == 200, r.text


def test_prop_tire_ile_baslasa_da_argv_tek_deger(sahte):
    r = client.post(f"{BASE}/sheet", json={"prop": "--onay", "dry_run": True})
    assert r.status_code == 200 and "--prop=--onay" in _argv(sahte.capture)


def test_kilit_bozuk_sayfa_422(sahte):
    """I1: bozuk sayfa kilidi CLI'a gitmeden 422 (taslak secim yoluyla ayni desen)."""
    bozuk = _sayfa()
    (bozuk / "goz.png").unlink()
    r = client.post(f"{BASE}/lock", json={"dosya": "01_bible/referans/karakter/ayse__sayfa__s42.png"})
    assert r.status_code == 422 and "Karakter sayfası geçersiz" in r.json()["detail"]
    sahte.capture.assert_not_called()
    (bozuk / "goz.png").write_bytes(b"p")
    assert client.post(f"{BASE}/lock", json={"dosya": "01_bible/referans/karakter/ayse__sayfa__s42.png"}).status_code == 200
    assert _argv(sahte.capture)[0] == "onayla"


def test_revize_sayfada_422(sahte):
    """I2: kadro revize ucu birlesik sayfayi edit'e gondermez (panel duzeltme sayfa/panel ucundan)."""
    _sayfa()
    r = client.post(f"{BASE}/revise", json={"dosya": "01_bible/referans/karakter/ayse__sayfa__s42.png",
                                            "not_tr": "kirmizi olsun", "async_job": True})
    assert r.status_code == 422 and "Paneli düzelt" in r.json()["detail"]
    sahte.start.assert_not_called()


def test_aday_listesi_sayfa_kopyalarini_dislar(sahte):
    """M1: yedek kirpma (`<sayfa>__tek.png`) ust klasorde kalsa bile kilitlenemez aday olarak listelenmez."""
    _sayfa()
    (KOK / "ayse__sayfa__s42__tek.png").write_bytes(b"k")
    (KOK / "ayse__sayfa__s42__yuz.png").write_bytes(b"k")
    adlar = [c["name"] for c in cast_route._candidates(FILM, "karakter", "ayse")]
    assert adlar == ["ayse__sayfa__s42.png"]
