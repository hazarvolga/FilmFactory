"""Paket1 G7: goz denetimi onayina yonetmenin yazmadigi sabit not ("GUI goz denetimi") dusmez.

Kayit `kaynak: yonetmen` tasir (sinopsis/storyboard ekran onaylarinin alan adlariyla ayni: not, kaynak, zaman);
yonetmen not girdiyse o iletilir, bos ise not gonderilmez.
"""
from __future__ import annotations

import asyncio
import json
import shutil
import uuid
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from gui.backend import approvals
from gui.backend.app import app
from gui.backend.routes import storyboard as storyboard_route
from gui.backend.tests.film_root import NEW_FILM, ROOT

UC = {"bakis_yonu": True, "anatomi": True, "fizik": True}


@pytest.fixture
def sahte_onay(monkeypatch):
    """onay CLI cagrisi yakalanir; taslak isaretleri uc isaretli, film zorunlu kipte."""
    onay = AsyncMock(return_value=(0, "", ""))
    monkeypatch.setattr(approvals, "_onay", onay)
    monkeypatch.setattr(approvals, "update_shot_gate", lambda *a, **k: None)
    monkeypatch.setattr(approvals, "_draft_ticks", lambda slug: {"sc01_sh01": UC})
    monkeypatch.setattr(approvals, "read_approvals", AsyncMock(return_value={"zorunlu": True, "keyframe": {}}))
    return onay


def test_uc_isarette_sabit_not_yazilmaz(sahte_onay):
    asyncio.run(approvals.set_keyframe_gate(NEW_FILM, "sc01_sh01", UC))
    argv = sahte_onay.call_args.args[0]
    assert argv[0] == "ver" and "keyframe" in argv
    assert "GUI goz denetimi" not in argv
    assert not any(a == "--not" or a.startswith("--not=") for a in argv)


def test_yonetmenin_notu_iletilir(sahte_onay):
    asyncio.run(approvals.set_keyframe_gate(NEW_FILM, "sc01_sh01", UC, note="  kare temiz, isik tutarli "))
    argv = sahte_onay.call_args.args[0]
    assert "--not=kare temiz, isik tutarli" in argv


def test_rota_govdesindeki_not_iletilir(monkeypatch):
    yakala = AsyncMock(return_value=None)
    monkeypatch.setattr(storyboard_route, "set_keyframe_gate", yakala)
    client = TestClient(app)
    r = client.patch(f"/api/projects/{NEW_FILM}/shots/sc01_sh01/gate", json={"gates": UC, "note": "temiz"})
    assert r.status_code == 200
    assert yakala.call_args.kwargs.get("note") == "temiz"


def test_gercek_kayit_kaynak_yonetmen_ve_bos_not(tmp_path):
    """onay CLI'si (CPU, yalniz gecici film kopyasina yazar) ile gercek kayit."""
    slug = f"goz-not-{uuid.uuid4().hex[:6]}"
    shutil.copytree(ROOT / NEW_FILM, ROOT / slug)
    try:
        asyncio.run(approvals.set_keyframe_gate(slug, "sc01_sh01", UC))
        kayit = json.loads((ROOT / slug / "onaylar.json").read_text(encoding="utf-8"))["onaylar"]["keyframe"]["sc01_sh01"]
        assert kayit["kaynak"] == "yonetmen"
        assert kayit["not"] == ""
        assert "zaman" in kayit
    finally:
        shutil.rmtree(ROOT / slug, ignore_errors=True)
