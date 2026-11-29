"""Ses sekmesi TTS: VoxCPM2 kurulu degilse acik hata, kuruluysa GPU kuyruguna tek is olarak girer."""
import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import audio
from gui.backend.tests.film_root import LEGACY_FILM

client = TestClient(app)
URL = f"/api/projects/{LEGACY_FILM}/audio/tts"
TEK = {"mode": "single", "metin": "Merhaba.", "dil": "tr", "saglayici": "voxcpm2", "out_rel_path": "06_ses/vo/vox_test.wav"}


class _Is:
    job_id = "j-vox"


@pytest.fixture
def isler(monkeypatch):
    cagrilar = []

    async def start_job(script, argv, **kw):
        cagrilar.append((script, argv, kw))
        return _Is()
    monkeypatch.setattr(audio.runner, "start_job", start_job)
    return cagrilar


def test_voxcpm2_not_installed_is_refused_with_a_clear_message(monkeypatch, isler):
    monkeypatch.setattr(audio._voxcpm2, "kurulu", lambda k=None: False)
    r = client.post(URL, json=TEK)
    assert r.status_code == 400 and "VoxCPM2" in r.json()["detail"]
    assert isler == []


def test_voxcpm2_runs_as_a_gpu_job(monkeypatch, isler):
    monkeypatch.setattr(audio._voxcpm2, "kurulu", lambda k=None: True)
    r = client.post(URL, json=TEK)
    assert r.status_code == 200 and r.json()["job_id"] == "j-vox"
    script, argv, kw = isler[0]
    assert script == "ses" and argv[argv.index("--saglayici") + 1] == "voxcpm2"
    assert kw["is_gpu"] is True


def test_chatterbox_runs_as_gpu_and_google_stays_non_gpu_job(isler):
    r_local = client.post(URL, json={**TEK, "saglayici": "chatterbox"})
    assert r_local.status_code == 200 and isler[0][2]["is_gpu"] is True
    r_cloud = client.post(URL, json={**TEK, "saglayici": "google"})
    assert r_cloud.status_code == 200 and isler[1][2]["is_gpu"] is False
