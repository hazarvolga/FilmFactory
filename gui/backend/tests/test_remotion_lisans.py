"""Remotion lisans beyani (remotion_lisans_kabul): h3_lisans_kabul ile ayni yerde, yalniz yonetmen isaretler."""
import json

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.tests.film_root import ORDER_FILM, ROOT

client = TestClient(app)
BASE = f"/api/projects/{ORDER_FILM}"
FILM = ROOT / ORDER_FILM
SHOTLIST = FILM / "03_previz" / "shotlist.json"
BRIEF = FILM / "00_brief" / "brief.md"


@pytest.fixture
def yedekle():
    eski_sl = SHOTLIST.read_text(encoding="utf-8")
    eski_brief = BRIEF.read_text(encoding="utf-8") if BRIEF.exists() else None
    yield
    SHOTLIST.write_text(eski_sl, encoding="utf-8")
    if eski_brief is not None:
        BRIEF.write_text(eski_brief, encoding="utf-8")


def _sl() -> dict:
    return json.loads(SHOTLIST.read_text(encoding="utf-8"))


def _brief_put(**ek):
    govde = {"brief_md": BRIEF.read_text(encoding="utf-8"), "territory": ["TR"], "h3_lisans_kabul": True, **ek}
    return client.put(f"{BASE}/brief", json=govde)


# --- remotion_lisans_kabul: h3_lisans_kabul ile ayni yerde ve bicimde ---

def test_brief_remotion_lisans_kaydedilir_ve_okunur(yedekle):
    r = _brief_put(remotion_lisans_kabul=True)
    assert r.status_code == 200
    assert r.json()["remotion_lisans_kabul"] is True
    assert r.json()["brief"]["remotion_lisans_kabul"] is True
    assert _sl()["remotion_lisans_kabul"] is True

    r = _brief_put(remotion_lisans_kabul=False)
    assert r.json()["remotion_lisans_kabul"] is False
    assert _sl()["remotion_lisans_kabul"] is False


def test_brief_remotion_alani_gonderilmezse_korunur(yedekle):
    """Eski istemci (alanı bilmeyen) ya da brief otomatik doldurma yonetmenin beyanini silmez."""
    _brief_put(remotion_lisans_kabul=True)
    r = _brief_put()
    assert r.status_code == 200
    assert _sl()["remotion_lisans_kabul"] is True
    assert client.get(f"{BASE}/brief").json()["remotion_lisans_kabul"] is True
