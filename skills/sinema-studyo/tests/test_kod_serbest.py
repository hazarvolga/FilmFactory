"""Serbest katman: kod modeli rolu, istem kurucu ve yerel kod modeli cagrisi (_kod_serbest)."""
import json
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _modeller  # noqa: E402
import _ortak  # noqa: E402

KOD_MODELI = "mlx-community/Qwen3-Coder-30B-A3B-Instruct-4bit"


def test_kod_rolu_listede():
    assert "kod" in _modeller.ROLES
    baslik, yardim, anahtar = _modeller.ROLES["kod"]
    assert baslik == "Kod üretimi"
    assert anahtar == ("kod_modeli",)
    assert "—" not in yardim


def test_kod_modeli_varsayilan(monkeypatch, tmp_path):
    assert _ortak.VARSAYILAN["kod_modeli"] == KOD_MODELI
    monkeypatch.setenv("SINEMA_CONFIG", str(tmp_path / "yok.json"))
    assert _ortak.ayarlar()["kod_modeli"] == KOD_MODELI


def test_kod_rolu_secenekleri_sohbet_modelleri(monkeypatch, tmp_path):
    monkeypatch.setenv("SINEMA_CONFIG", str(tmp_path / "c.json"))
    sunucu = [{"id": KOD_MODELI, "capabilities": ["chat"], "state": "ready"}]
    monkeypatch.setattr(_modeller, "fetch_server_models", lambda: (sunucu, {}))
    monkeypatch.setattr(_modeller, "hf_cache_names", lambda: [])
    kart = next(c for c in _modeller.scan()["roles"] if c["role"] == "kod")
    assert [o["id"] for o in kart["options"]] == [KOD_MODELI]
    assert kart["current"] == KOD_MODELI
    _modeller.kaydet({"kod": KOD_MODELI})
    assert json.loads((tmp_path / "c.json").read_text())["kod_modeli"] == KOD_MODELI
