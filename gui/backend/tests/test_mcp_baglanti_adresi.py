"""L-04: MCP istemcisi yalniz FilmFactory kaydi bu sunucunun adresine bakiyorsa "Bagli" sayilir.
Gercek ~/.claude.json ve diger istemci dosyalarina dokunulmaz: hedefler gecici dizine yonlendirilir."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from gui.backend.routes import system as system_route


@pytest.fixture
def hedefler(tmp_path, monkeypatch):
    yollar = {"json": tmp_path / "claude.json", "toml": tmp_path / "config.toml"}
    monkeypatch.setattr(system_route, "_mcp_client_targets", lambda: [
        {"id": "claude_code", "name": "Claude Code", "kind": "json", "path": yollar["json"]},
        {"id": "codex", "name": "Codex", "kind": "toml", "path": yollar["toml"]},
    ])
    monkeypatch.setattr(system_route, "_api_base_url", lambda: "http://127.0.0.1:8756")
    return yollar


def _json(path: Path, url: str | None) -> None:
    entry = {"command": "py", "args": ["m.py"], **({"env": {"FILMFACTORY_API_URL": url}} if url else {})}
    path.write_text(json.dumps({"mcpServers": {"filmfactory": entry}}), encoding="utf-8")


def _istemciler() -> dict[str, dict]:
    return {c["id"]: c for c in system_route._collect_mcp_status()["clients"]}


def test_baska_adrese_bakan_kayit_bagli_sayilmaz_ve_adresi_doner(hedefler):
    _json(hedefler["json"], "http://127.0.0.1:8742")
    c = _istemciler()["claude_code"]
    assert c["configured"] is False
    assert c["configured_url"] == "http://127.0.0.1:8742"


def test_adres_yoksa_mcp_varsayilani_8742_sayilir(hedefler):
    _json(hedefler["json"], None)
    c = _istemciler()["claude_code"]
    assert (c["configured"], c["configured_url"]) == (False, "http://127.0.0.1:8742")


def test_ayni_adres_bagli(hedefler):
    _json(hedefler["json"], "http://127.0.0.1:8756/")
    hedefler["toml"].write_text('[mcp_servers.filmfactory]\ncommand = "py"\n\n[mcp_servers.filmfactory.env]\n'
                                'FILMFACTORY_API_URL = "http://127.0.0.1:8756"\n', encoding="utf-8")
    c = _istemciler()
    assert c["claude_code"]["configured"] is True
    assert c["codex"]["configured"] is True


def test_kayit_yoksa_adres_bos(hedefler):
    hedefler["json"].write_text("{}", encoding="utf-8")
    c = _istemciler()["claude_code"]
    assert (c["configured"], c["configured_url"]) == (False, None)
