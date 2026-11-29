"""FilmFactory MCP Server birim testleri (HTTP mock + araç şema kontrolü)."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

import pytest

MCP_PATH = Path(__file__).resolve().parents[1] / "filmfactory_mcp.py"


def _load_mod():
    spec = importlib.util.spec_from_file_location("filmfactory_mcp", MCP_PATH)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_mcp_tools_registered():
    mod = _load_mod()
    tools = {t.name for t in mod.mcp._tool_manager.list_tools()}
    expected = {
        "filmfactory_saglik",
        "filmfactory_ram_bosalt",
        "film_listele",
        "film_olustur",
        "film_durum",
        "brief_anlatim_yaz",
        "hikaye_durum",
        "hikaye_uret",
        "kadro_listele",
        "kadro_onizleme_uret",
        "kadro_3d_glb_uret",
        "kadro_kilitle",
        "storyboard_durum",
        "kod_render_baslat",
        "kurgu_ve_master_durum",
        "is_durumu",
    }
    assert expected.issubset(tools)


def test_kadro_3d_glb_uret_forwards_payload(monkeypatch: pytest.MonkeyPatch):
    mod = _load_mod()
    calls: list[tuple[str, str, Any]] = []

    def fake_api(method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        calls.append((method, path, kwargs.get("json_body")))
        return {"ok": True, "job_id": "abc123"}

    monkeypatch.setattr(mod, "_api", fake_api)
    out = mod.kadro_3d_glb_uret("yozgatli-zombikler", "objects", "yozgat_saat_kulesi")
    assert out == {"ok": True, "job_id": "abc123"}
    assert calls == [
        ("POST", "/api/projects/yozgatli-zombikler/cast/object-glb", {"name": "yozgat_saat_kulesi", "group": "objects"})
    ]


def test_is_durumu_filters_by_job_id(monkeypatch: pytest.MonkeyPatch):
    mod = _load_mod()
    monkeypatch.setattr(
        mod,
        "_api",
        lambda *_a, **_k: {"jobs": [{"job_id": "j1", "status": "done"}, {"job_id": "j2", "status": "running"}]},
    )
    res = mod.is_durumu("j2")
    assert res == {"found": True, "job": {"job_id": "j2", "status": "running"}}
