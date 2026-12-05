"""GPU kilidi kararı kod.py ile aynı şablon seçimini kullanır: şablonsuz + planlı .glb'li plan sahne3d'dir."""
from __future__ import annotations

import json

import pytest

import _kod_mimari
from gui.backend.routes import shoot
from gui.backend.routes.shoot import KodRenderRequest, _kod_render_needs_gpu


def _film(tmp_path, shots, glb=True):
    film = tmp_path / "demo"
    (film / "03_previz").mkdir(parents=True)
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": shots}), encoding="utf-8")
    if glb:
        d = film / "01_bible" / "referans" / "nesne" / "_glb"
        d.mkdir(parents=True)
        (d / "kure.glb").write_bytes(b"glTF-sahte")
    return film


@pytest.fixture
def three_var(monkeypatch, tmp_path):
    sahte = tmp_path / "three.module.js"
    sahte.write_text("//", encoding="utf-8")
    monkeypatch.setattr(_kod_mimari, "three_yolu", lambda: sahte)


def _bagla(monkeypatch, film):
    monkeypatch.setattr(shoot, "get_project_dir", lambda _s: film)


def test_sablonsuz_glb_li_tek_plan_gpu_ister(tmp_path, monkeypatch, three_var):
    film = _film(tmp_path, [{"id": "sh01", "engine": "kod", "props": ["kure"]}])
    _bagla(monkeypatch, film)
    assert _kod_render_needs_gpu("demo", KodRenderRequest(plan="sh01")) is True


def test_sablonsuz_glb_li_plan_motoru_kod_degilse_de_plan_secilince_gpu_ister(tmp_path, monkeypatch, three_var):
    # kod.py --plan motoru filtrelemez; secilen plan sahne3d'ye duser.
    film = _film(tmp_path, [{"id": "sh01", "engine": "h3", "props": ["kure"]}])
    _bagla(monkeypatch, film)
    assert _kod_render_needs_gpu("demo", KodRenderRequest(plan="sh01")) is True


def test_plansiz_toplu_sablonsuz_glb_li_kod_plani_gpu_ister(tmp_path, monkeypatch, three_var):
    film = _film(tmp_path, [
        {"id": "sh01", "engine": "kod", "props": ["kure"]},
        {"id": "sh02", "engine": "h3", "props": ["kure"]},
    ])
    _bagla(monkeypatch, film)
    assert _kod_render_needs_gpu("demo", KodRenderRequest()) is True


def test_sablonsuz_glb_siz_plan_gpu_istemez(tmp_path, monkeypatch, three_var):
    film = _film(tmp_path, [{"id": "sh01", "engine": "kod", "props": ["kure"]}], glb=False)
    _bagla(monkeypatch, film)
    assert _kod_render_needs_gpu("demo", KodRenderRequest(plan="sh01")) is False
    assert _kod_render_needs_gpu("demo", KodRenderRequest()) is False


def test_acik_sablon_onceligi_korunur(tmp_path, monkeypatch, three_var):
    film = _film(tmp_path, [
        {"id": "sh01", "engine": "kod", "props": ["kure"]},
        {"id": "sh02", "engine": "kod", "kod_sablon": "pafta", "props": ["kure"]},
    ])
    _bagla(monkeypatch, film)
    assert _kod_render_needs_gpu("demo", KodRenderRequest(plan="sh01", sablon="pafta")) is False
    assert _kod_render_needs_gpu("demo", KodRenderRequest(plan="sh02")) is False
    assert _kod_render_needs_gpu("demo", KodRenderRequest(sablon="mimari")) is True


def test_gpu_sablon_kumesi_kod_py_ile_ayni_nesne():
    import kod

    assert shoot.KOD_GPU_SABLONLAR is kod._GPU_SABLONLAR
