"""B-02: bos sureklilikte senaryo yazimi kimlikleri sessizce otomatik yazmaz; acik onay (sureklilik_oner) ister."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from gui.backend import guards
from gui.backend.app import app
from gui.backend.routes import story as story_route

client = TestClient(app)
URL = "/api/projects/bos_sur/story/senaryo"


def _film(tmp_path: Path, cont: dict[str, Any] | None = None) -> Path:
    film = tmp_path / "bos_sur"
    (film / "00_brief").mkdir(parents=True)
    (film / "02_senaryo").mkdir(parents=True)
    (film / "00_brief" / "brief.md").write_text("# Brief\n", encoding="utf-8")
    (film / "continuity.json").write_text(json.dumps(cont or {}), encoding="utf-8")
    return film


def _kur(monkeypatch, tmp_path: Path, cont: dict[str, Any] | None = None) -> list[list[str]]:
    _film(tmp_path, cont)
    monkeypatch.setattr(guards, "FILMLER_DIR", tmp_path)
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
    cagrilar: list[list[str]] = []

    async def sahte_hikaye(args: list[str], **_: Any) -> dict[str, Any]:
        cagrilar.append(list(args))
        return {"sinopsis": {"durum": "onayli"}} if args[0] == "durum" else {}

    async def sahte_durum(_slug: str) -> dict[str, Any]:
        return {"ok": True}

    monkeypatch.setattr(story_route, "_hikaye", sahte_hikaye)
    monkeypatch.setattr(story_route, "_state", sahte_durum)
    return cagrilar


def test_bos_sureklilikte_onaysiz_senaryo_409_ve_hicbir_sey_yazilmaz(monkeypatch, tmp_path):
    cagrilar = _kur(monkeypatch, tmp_path)
    r = client.post(URL, json={})
    assert r.status_code == 409
    assert "Süreklilik boş" in r.json()["detail"]
    assert cagrilar == []


def test_bos_sureklilikte_acik_onayla_once_sureklilik_onerilir(monkeypatch, tmp_path):
    cagrilar = _kur(monkeypatch, tmp_path)
    r = client.post(URL, json={"sureklilik_oner": True})
    assert r.status_code == 200
    assert [c[0] for c in cagrilar] == ["durum", "sureklilik", "senaryo"]


def test_birinci_gecis_sureklilik_istemez(monkeypatch, tmp_path):
    cagrilar = _kur(monkeypatch, tmp_path)
    r = client.post(URL, json={"gecis": 1})
    assert r.status_code == 200
    assert [c[0] for c in cagrilar] == ["senaryo"]


def test_dolu_sureklilikte_onay_gerekmez(monkeypatch, tmp_path):
    cagrilar = _kur(monkeypatch, tmp_path, {"characters": {"kahraman": {"description": "tall sailor"}}})
    r = client.post(URL, json={})
    assert r.status_code == 200
    assert [c[0] for c in cagrilar] == ["senaryo"]
