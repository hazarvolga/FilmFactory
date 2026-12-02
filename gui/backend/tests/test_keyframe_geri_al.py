"""B2: keyframe onayini geri alma komutu hata verirse API basari donmemeli."""

from __future__ import annotations

import asyncio

import pytest
from fastapi import HTTPException

from gui.backend import approvals

TAM = {"bakis_yonu": True, "anatomi": True, "fizik": True}
EKSIK = {"bakis_yonu": True, "anatomi": False, "fizik": True}


@pytest.fixture
def ortam(monkeypatch):
    durum = {"taslak": {}, "kayit": {"sh1": "ok"}, "cagrilar": [], "geri_al_kodu": 1}

    def _taslak_yaz(slug, shot_id, gates=None, **_):
        durum["taslak"] = {**durum["taslak"], shot_id: dict(gates or {})}
        return {"ok": True, "shot_id": shot_id}

    async def _oku(_slug):
        return {"zorunlu": True, "keyframe": dict(durum["kayit"])}

    async def _onay(args):
        durum["cagrilar"].append(args[0])
        if args[0] == "geri-al":
            if durum["geri_al_kodu"] != 0:
                return durum["geri_al_kodu"], "", "HATA: onaylar.json yazilamadi"
            durum["kayit"] = {k: v for k, v in durum["kayit"].items() if k != "sh1"}
        return 0, "", ""

    monkeypatch.setattr(approvals, "update_shot_gate", _taslak_yaz)
    monkeypatch.setattr(approvals, "read_approvals", _oku)
    monkeypatch.setattr(approvals, "_draft_ticks", lambda _s: durum["taslak"])
    monkeypatch.setattr(approvals, "_onay", _onay)
    monkeypatch.setattr(approvals, "film_arg", lambda s: s)
    return durum


def test_geri_al_hatasi_409_doner_ve_nedeni_tasir(ortam):
    with pytest.raises(HTTPException) as hata:
        asyncio.run(approvals.set_keyframe_gate("film", "sh1", EKSIK))
    assert hata.value.status_code == 409
    assert "onaylar.json yazilamadi" in hata.value.detail


def test_geri_al_hatasinda_tekrar_okuma_gercek_onayi_gosterir(ortam):
    with pytest.raises(HTTPException):
        asyncio.run(approvals.set_keyframe_gate("film", "sh1", EKSIK))
    sb = approvals.apply_to_storyboard("film", {"shots": [{"id": "sh1", "gates": EKSIK}]},
                                       {"zorunlu": True, "keyframe": ortam["kayit"]})
    shot = sb["shots"][0]
    assert shot["approval_status"] == "ok"
    assert shot["gates"] == TAM


def test_geri_al_yeniden_denemede_kayit_ve_taslak_tutarli(ortam):
    with pytest.raises(HTTPException):
        asyncio.run(approvals.set_keyframe_gate("film", "sh1", EKSIK))
    ortam["geri_al_kodu"] = 0
    asyncio.run(approvals.set_keyframe_gate("film", "sh1", EKSIK))
    assert ortam["cagrilar"] == ["geri-al", "geri-al"]
    assert "sh1" not in ortam["kayit"]
    assert ortam["taslak"]["sh1"] == EKSIK
