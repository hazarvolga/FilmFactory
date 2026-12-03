"""Ekrandan verilen onayda not istege bagli: bos not 422 degil, kayda varsayilan not yazilir."""
from __future__ import annotations

import json
import subprocess
import sys
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.approvals import EKRAN_ONAY_NOTU, ekran_notu
from gui.backend.tests.film_root import ORDER_FILM, ROOT, SCRIPTS

client = TestClient(app)
VARSAYILAN = "Ekrandan onaylandı"


@pytest.fixture()
def slug(request):
    ad = "ekranonay-" + request.node.name.replace("_", "-")[:26]
    subprocess.run([sys.executable, str(SCRIPTS / "film_baslat.py"), ad, "--kok", str(ROOT)], check=True, capture_output=True)
    return ad


def _kayit(slug, kapi):
    return json.loads((ROOT / slug / "onaylar.json").read_text(encoding="utf-8"))["onaylar"][kapi]


def test_ekran_notu_bos_varsayilan_dolu_kirpilir():
    assert EKRAN_ONAY_NOTU == VARSAYILAN
    assert ekran_notu("") == VARSAYILAN
    assert ekran_notu("   ") == VARSAYILAN
    assert ekran_notu(None) == VARSAYILAN
    assert ekran_notu("  tamam  ") == "tamam"


def _sahte_onay(monkeypatch):
    """Storyboard/tema onayinin on kosullari (tahta, kontrol edilmis keyframe, skor plani) bu testin konusu degil:
    onay komutu sahte, aranan sey komuta giden --not degeri."""
    from gui.backend import approvals as ap
    from gui.backend.routes import approvals as route
    cagrilar = []

    async def onay(args):
        cagrilar.append(args)
        return 0, "", ""
    monkeypatch.setattr(ap, "_onay", onay)
    monkeypatch.setattr(ap, "read_approvals", AsyncMock(return_value={}))
    monkeypatch.setattr(route, "_lock_history", AsyncMock(return_value=""))
    return cagrilar


def test_storyboard_notsuz_onaylanir_ve_kayda_varsayilan_not_yazilir(monkeypatch):
    cagrilar = _sahte_onay(monkeypatch)
    r = client.post(f"/api/projects/{ORDER_FILM}/approvals/storyboard", json={"note": ""})
    assert r.status_code == 200, r.text
    assert f"--not={VARSAYILAN}" in cagrilar[0] and "storyboard" in cagrilar[0]


def test_resim_kilidi_notsuz_onaylanir(slug):
    film = ROOT / slug
    (film / "04_cekim" / "takes").mkdir(parents=True, exist_ok=True)
    (film / "04_cekim" / "takes" / "t1.mp4").write_bytes(b"take")
    (film / "05_kurgu").mkdir(exist_ok=True)
    (film / "05_kurgu" / "edit.json").write_text(
        json.dumps({"fps": 24, "klipler": [{"take": "04_cekim/takes/t1.mp4"}]}), encoding="utf-8")
    r = client.post(f"/api/projects/{slug}/approvals/picture-lock", json={"note": " "})
    assert r.status_code == 200, r.text
    assert _kayit(slug, "picture_lock")["not"] == VARSAYILAN


def test_tema_notsuz_onaylanir(monkeypatch):
    cagrilar = _sahte_onay(monkeypatch)
    r = client.post(f"/api/projects/{ORDER_FILM}/approvals/tema", json={"tema": "A", "note": ""})
    assert r.status_code == 200, r.text
    assert f"--not={VARSAYILAN}" in cagrilar[0] and "--tema" in cagrilar[0]


def test_niyet_notsuz_onaylanir(monkeypatch):
    from gui.backend.routes import intent
    mock = AsyncMock(return_value=(0, "", ""))
    monkeypatch.setattr(intent.runner, "run_capture", mock)
    monkeypatch.setattr(intent, "intent_overview", AsyncMock(return_value={}))
    r = client.post(f"/api/projects/{ORDER_FILM}/approvals/niyet", json={"shot_id": "sc01_sh01", "note": " "})
    assert r.status_code == 200, r.text
    assert mock.call_args.args[1][-1] == VARSAYILAN


@pytest.mark.parametrize("adres,kapi", [("sinopsis", "sinopsis"), ("senaryo", "senaryo")])
def test_hikaye_onayi_notsuz_ekran_notuyla_gecer(monkeypatch, adres, kapi):
    from gui.backend.routes import story
    hikaye = AsyncMock(return_value={})
    monkeypatch.setattr(story, "_hikaye", hikaye)
    monkeypatch.setattr(story, "_state", AsyncMock(return_value={}))
    r = client.post(f"/api/projects/{ORDER_FILM}/story/{adres}/approve", json={"not_": ""})
    assert r.status_code == 200, r.text
    args = hikaye.call_args.args[0]
    assert args[0] == "onayla" and args[args.index("--not") + 1] == VARSAYILAN


def test_pilot_karar_ver_notsuz_k1_ekran_notuyla_gecer(monkeypatch):
    from gui.backend.routes import pilot as pilot_route
    mock_cap = AsyncMock(side_effect=[(0, "{}", ""), (0, json.dumps({"pilot": {}, "omurga": {}}), "")])
    monkeypatch.setattr(pilot_route.runner, "run_capture", mock_cap)
    monkeypatch.setattr(pilot_route.runner, "start_job", AsyncMock(return_value=None))
    monkeypatch.setattr(pilot_route.runner, "list_jobs", list)
    client.post(f"/api/projects/{ORDER_FILM}/pilot/olay", json={"ad": "karar_ver", "veri": {"karar": "k1", "not": ""}})
    argv = mock_cap.call_args_list[0].args[1]
    veri = json.loads(argv[argv.index("--veri") + 1])
    assert veri["not"] == VARSAYILAN and veri["karar"] == "k1"


def test_pilot_karar_ver_diger_kararlara_not_eklemez(monkeypatch):
    from gui.backend.routes import pilot as pilot_route
    mock_cap = AsyncMock(side_effect=[(0, "{}", ""), (0, json.dumps({"pilot": {}, "omurga": {}}), "")])
    monkeypatch.setattr(pilot_route.runner, "run_capture", mock_cap)
    monkeypatch.setattr(pilot_route.runner, "start_job", AsyncMock(return_value=None))
    monkeypatch.setattr(pilot_route.runner, "list_jobs", list)
    client.post(f"/api/projects/{ORDER_FILM}/pilot/olay", json={"ad": "karar_ver", "veri": {"karar": "master_teslim"}})
    argv = mock_cap.call_args_list[0].args[1]
    veri = json.loads(argv[argv.index("--veri") + 1])
    assert "not" not in veri


def test_pilot_look_oneri_notsuz_kilit_notunu_da_doldurur():
    from gui.backend.routes import pilot as pilot_route
    girdi = {"karar": "look_oneri", "kilit_notu": " "}
    assert pilot_route._ekran_karar_verisi("karar_ver", girdi) == {"karar": "look_oneri", "kilit_notu": VARSAYILAN, "not": VARSAYILAN}
    assert girdi == {"karar": "look_oneri", "kilit_notu": " "}  # girdi degismez


def test_oto_step_notsuz_onay_ekran_notu_almaz(monkeypatch):
    """MCP `oto_adim` /oto/step uzerinden gelir: bos notla onay komuta not eklemez (CLI reddeder), varsayilan not girmez."""
    from gui.backend.routes import oto as oto_route
    argvler = []

    async def sahte(_cmd, argv, **_kw):
        argvler.append(list(argv))
        return type("J", (), {"job_id": "j1"})()

    monkeypatch.setattr(oto_route.runner, "start_job", sahte)
    monkeypatch.setattr(oto_route, "brief_autofill", lambda _s: [])
    r = client.post(f"/api/projects/{ORDER_FILM}/oto/step", json={"onayla": True, "not_": ""})
    assert r.status_code == 200, r.text
    assert "--onayla" in argvler[0]
    assert "--not" not in argvler[0]
    assert VARSAYILAN not in " ".join(argvler[0])
