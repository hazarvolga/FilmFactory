"""L-02: bolge ve H3 lisans sert kapisi tek plan taslak onizlemesini de durdurur (403); belirtec harcanmaz."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from fastapi import HTTPException

from gui.backend import guards
from gui.backend.routes import shoot as shoot_route


def _film(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, slug: str = "h3-kapi") -> str:
    film = tmp_path / slug
    (film / "03_previz").mkdir(parents=True)
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [{"id": "sc01_sh01"}]}), encoding="utf-8")
    monkeypatch.setattr(guards, "FILMLER_DIR", tmp_path)
    return slug


def test_h3_kapisi_onizlemede_de_403_ve_belirtec_kalir(tmp_path, monkeypatch):
    slug = _film(tmp_path, monkeypatch)
    monkeypatch.setattr(shoot_route, "read_project_state",
                        lambda _s: {"brief_gate_error": "", "h3_gate_error": "Gosterim bolgesi (territory) bos"})
    body = shoot_route.ShootRequest(sadece="sc01_sh01", katman="taslak", onizleme=True)
    argv = shoot_route._build_shoot_argv(slug, body)
    token = guards.dry_run_store.issue(["cekim", *argv])
    istek = shoot_route.ShootRequest(sadece="sc01_sh01", katman="taslak", onizleme=True, confirm_token=token)
    with pytest.raises(HTTPException) as e:
        asyncio.run(shoot_route.shoot_start(slug, istek))
    assert e.value.status_code == 403 and "bolge" in e.value.detail
    guards.dry_run_store.verify(token, ["cekim", *argv])  # belirtec harcanmadi
