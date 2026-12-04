"""Paket3 G1: harici take yuklemesi yalniz MP4 (ftyp) kabul eder; gecersiz dosya iz birakmaz."""
from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import shoot
from gui.backend.tests.film_root import ORDER_FILM, ROOT

client = TestClient(app)
URL = f"/api/projects/{ORDER_FILM}/dailies/upload-take"
PARAMS = {"shot_id": "sc01_sh01", "source": "higgsfield"}
GECERLI = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 200
TAKES = ROOT / ORDER_FILM / "04_cekim" / "takes"
LOG = ROOT / ORDER_FILM / "04_cekim" / "take-log.csv"


@pytest.fixture(autouse=True)
def sahte_runner(monkeypatch):
    monkeypatch.setattr(shoot.runner, "run_capture", AsyncMock(return_value=(0, "", "")))


def _kalanlar() -> list[str]:
    return sorted(p.name for p in TAKES.glob("*")) if TAKES.exists() else []


def test_mp4_olmayan_dosya_422_ve_iz_birakmaz():
    onceki = _kalanlar()
    log_once = LOG.read_bytes() if LOG.exists() else None
    r = client.post(URL, params=PARAMS, content=bytes(range(200)))
    assert r.status_code == 422
    assert "MP4 video dosyası değil." in r.text
    assert _kalanlar() == onceki
    assert not [n for n in _kalanlar() if n.endswith(".tmp")]
    assert (LOG.read_bytes() if LOG.exists() else None) == log_once


def test_gecerli_mp4_basligi_kabul_edilir_ve_kaydedilir(monkeypatch):
    kayit = []
    monkeypatch.setattr(shoot, "log_external_take", lambda *a, **k: kayit.append(a))
    r = client.post(URL, params=PARAMS, content=GECERLI)
    assert r.status_code == 200, r.text
    assert len(kayit) == 1
    assert (ROOT / ORDER_FILM / r.json()["rel_path"]).read_bytes() == GECERLI
