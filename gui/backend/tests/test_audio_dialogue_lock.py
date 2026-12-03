"""Ses ekrani diyalog kilidi: durum + zamanlama okunur, kilit yalniz ekrandan istekle `ses kilitle` calistirir."""
import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import audio
from gui.backend.tests.film_root import LEGACY_FILM

client = TestClient(app)
BASE = f"/api/projects/{LEGACY_FILM}/audio/dialogue"


@pytest.fixture
def capture(monkeypatch):
    cagrilar = []

    async def run_capture(script, argv, **kw):
        cagrilar.append((script, argv))
        return 0, "1 VO kilitlendi", ""
    monkeypatch.setattr(audio.runner, "run_capture", run_capture)
    return cagrilar


def test_dialogue_status_returns_lock_and_timing(monkeypatch):
    monkeypatch.setattr(audio._diyalog_kilidi, "kilit_durumu", lambda film: {"VO1": "kilitli"})
    monkeypatch.setattr(audio._diyalog_kilidi, "zamanlama", lambda film, sure_fn=None: {"sc01_sh01": {"durum": "sigar"}})
    r = client.get(BASE)
    assert r.status_code == 200
    assert r.json() == {"kilit": {"VO1": "kilitli"}, "zamanlama": {"sc01_sh01": {"durum": "sigar"}}}


def test_lock_runs_ses_kilitle_with_studio_source(capture):
    r = client.post(f"{BASE}/lock", json={"vo": ["VO1"]})
    assert r.status_code == 200
    script, argv = capture[0]
    assert script == "ses" and argv[0] == "kilitle"
    assert argv[argv.index("--vo") + 1] == "VO1"
    assert argv[argv.index("--kaynak") + 1] == audio.DIALOGUE_LOCK_SOURCE


def test_lock_rejects_bad_vo_id(capture):
    r = client.post(f"{BASE}/lock", json={"vo": ["../x"]})
    assert r.status_code == 400 and capture == []


def test_lock_requires_explicit_vo_ids(capture):
    r = client.post(f"{BASE}/lock", json={"vo": []})
    assert r.status_code == 422 and capture == []
