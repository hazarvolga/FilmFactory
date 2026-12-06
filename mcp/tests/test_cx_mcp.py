"""CX-6: MCP varsayilan port 8756, FILMFACTORY_API_URL onceligi ve dinamik baglanti hatasi testleri."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

import httpx
import pytest

MCP_PATH = Path(__file__).resolve().parents[1] / "filmfactory_mcp.py"


def _yukle(monkeypatch: pytest.MonkeyPatch, api_url: str | None = None):
    if api_url is None:
        monkeypatch.delenv("FILMFACTORY_API_URL", raising=False)
    else:
        monkeypatch.setenv("FILMFACTORY_API_URL", api_url)
    spec = importlib.util.spec_from_file_location("filmfactory_mcp_cx6", MCP_PATH)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _baglanti_hatasi_istemcisi():
    class _Istemci:
        def __init__(self, **_kw: Any) -> None:
            pass

        def __enter__(self) -> _Istemci:  # noqa: PYI034
            return self

        def __exit__(self, *_a: object) -> None:
            return None

        def request(self, method: str, url: str, **_kw: Any) -> Any:
            raise httpx.ConnectError("connection refused", request=httpx.Request(method, url))

    return _Istemci


def _kayitli_istemci(kayit: list[str]):
    class _Yanit:
        status_code = 200

        def json(self) -> dict[str, Any]:
            return {"ok": True}

    class _Istemci:
        def __init__(self, **_kw: Any) -> None:
            pass

        def __enter__(self) -> _Istemci:  # noqa: PYI034
            return self

        def __exit__(self, *_a: object) -> None:
            return None

        def request(self, _method: str, url: str, **_kw: Any) -> _Yanit:
            kayit.append(url)
            return _Yanit()

    return _Istemci


def test_varsayilan_api_base_8756_ve_eski_8742_yok(monkeypatch: pytest.MonkeyPatch):
    mod = _yukle(monkeypatch, api_url=None)
    assert mod.API_BASE == "http://127.0.0.1:8756"
    assert "http://127.0.0.1:8756" in (mod.mcp.instructions or "")
    assert "8742" not in (mod.__doc__ or "")


def test_bos_env_degiskeni_varsayilan_8756ya_duser(monkeypatch: pytest.MonkeyPatch):
    mod = _yukle(monkeypatch, api_url="   ")
    assert mod.API_BASE == "http://127.0.0.1:8756"


def test_filmfactory_api_url_env_oncelikli_ve_sondaki_slashi_siler(monkeypatch: pytest.MonkeyPatch):
    mod = _yukle(monkeypatch, api_url="http://127.0.0.1:9123/")
    assert mod.API_BASE == "http://127.0.0.1:9123"
    assert "http://127.0.0.1:9123" in (mod.mcp.instructions or "")

    istekler: list[str] = []
    monkeypatch.setattr(mod.httpx, "Client", _kayitli_istemci(istekler))
    mod._api("GET", "/api/health")
    assert istekler == ["http://127.0.0.1:9123/api/health"]


def test_baglanti_hatasi_varsayilan_8756_adresini_ve_portunu_gosterir(monkeypatch: pytest.MonkeyPatch):
    mod = _yukle(monkeypatch, api_url=None)
    monkeypatch.setattr(mod.httpx, "Client", _baglanti_hatasi_istemcisi())
    with pytest.raises(RuntimeError) as exc_info:
        mod._api("GET", "/api/health")
    mesaj = str(exc_info.value)
    assert "http://127.0.0.1:8756" in mesaj
    assert "--host 127.0.0.1 --port 8756" in mesaj
    assert "8742" not in mesaj


def test_baglanti_hatasi_ozel_api_url_icin_dinamik_host_ve_port_gosterir(monkeypatch: pytest.MonkeyPatch):
    mod = _yukle(monkeypatch, api_url="http://localhost:9123")
    monkeypatch.setattr(mod.httpx, "Client", _baglanti_hatasi_istemcisi())
    with pytest.raises(RuntimeError) as exc_info:
        mod._api("GET", "/api/projects")
    mesaj = str(exc_info.value)
    assert "http://localhost:9123" in mesaj
    assert "--host localhost --port 9123" in mesaj
    assert "8742" not in mesaj
    assert "8756" not in mesaj


def test_baglanti_hatasi_calisma_zamaninda_degisen_api_basei_yansitir(monkeypatch: pytest.MonkeyPatch):
    mod = _yukle(monkeypatch, api_url=None)
    monkeypatch.setattr(mod, "API_BASE", "http://127.0.0.1:9876")
    monkeypatch.setattr(mod.httpx, "Client", _baglanti_hatasi_istemcisi())
    with pytest.raises(RuntimeError) as exc_info:
        mod._api("GET", "/api/jobs")
    mesaj = str(exc_info.value)
    assert "http://127.0.0.1:9876" in mesaj
    assert "--host 127.0.0.1 --port 9876" in mesaj
    assert "8742" not in mesaj
    assert "8756" not in mesaj
