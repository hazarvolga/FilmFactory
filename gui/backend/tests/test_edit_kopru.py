"""edit.json ses ogesi: J/L-cut kopru isareti (`_ses_gecis.hizala` yazar, bool) PUT sonrasi korunur."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from gui.backend import guards
from gui.backend.app import app


def _film(tmp_path: Path) -> Path:
    film = tmp_path / "Filmler" / "kopru-film"
    (film / "05_kurgu").mkdir(parents=True)
    (film / "06_ses" / "sfx").mkdir(parents=True)
    return film


def _ses(**ek):
    return {"dosya": "06_ses/sfx/kapi.wav", "at": 1.75, "rol": "effects", "kaynak": "otomatik", **ek}


def test_kopru_isareti_put_sonrasi_korunur(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    film = _film(tmp_path)
    monkeypatch.setattr(guards, "FILMLER_DIR", tmp_path / "Filmler")
    r = TestClient(app).put("/api/projects/kopru-film/edit", json={"klipler": [], "ses": [_ses(kopru=True, fade_in=0.3)]})
    assert r.status_code == 200, r.text
    ed = json.loads((film / "05_kurgu" / "edit.json").read_text(encoding="utf-8"))
    assert ed["ses"][0]["kopru"] is True
    assert ed["ses"][0]["fade_in"] == 0.3


def test_kopru_false_yazilmaz(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    film = _film(tmp_path)
    monkeypatch.setattr(guards, "FILMLER_DIR", tmp_path / "Filmler")
    r = TestClient(app).put("/api/projects/kopru-film/edit", json={"klipler": [], "ses": [_ses(kopru=False)]})
    assert r.status_code == 200, r.text
    ed = json.loads((film / "05_kurgu" / "edit.json").read_text(encoding="utf-8"))
    assert "kopru" not in ed["ses"][0]


@pytest.mark.parametrize("deger", ["evet", 1, 0.25, [True], {"a": 1}])
def test_kopru_gecersiz_deger_422(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, deger):
    _film(tmp_path)
    monkeypatch.setattr(guards, "FILMLER_DIR", tmp_path / "Filmler")
    r = TestClient(app).put("/api/projects/kopru-film/edit", json={"klipler": [], "ses": [_ses(kopru=deger)]})
    assert r.status_code == 422
    assert "kopru" in r.json()["detail"]
