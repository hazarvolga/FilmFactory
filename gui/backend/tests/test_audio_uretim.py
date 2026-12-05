"""Dudak senkronu ve SFX uretim uclari: is kuyruguna `sinema.py` alt komutu koyar (GPU kilidi), gercek model cagrisi yok."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

import _ortak
from gui.backend import guards
from gui.backend.app import app
from gui.backend.routes import audio_uretim

client = TestClient(app)
SLUG = "uretim-film"
API = f"/api/projects/{SLUG}/audio"


@pytest.fixture
def film(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    f = tmp_path / "Filmler" / SLUG
    (f / "04_cekim" / "takes").mkdir(parents=True)
    (f / "06_ses" / "vo").mkdir(parents=True)
    (f / "04_cekim" / "takes" / "sc01_sh01__t1.mp4").write_bytes(b"v1")
    (f / "04_cekim" / "takes" / "sc01_sh01__t2.mp4").write_bytes(b"v2")
    (f / "06_ses" / "vo" / "VO1.wav").write_bytes(b"RIFF")
    _ortak.take_log_yaz(f, {"shot": "sc01_sh01", "take": "sc01_sh01__t1", "katman": "kilit", "karar": ""})
    _ortak.take_log_yaz(f, {"shot": "sc01_sh01", "take": "sc01_sh01__t2", "katman": "kilit", "karar": "SECILDI"})
    monkeypatch.setattr(guards, "FILMLER_DIR", tmp_path / "Filmler")
    return f


@pytest.fixture
def isler(monkeypatch: pytest.MonkeyPatch) -> list[dict]:
    kayit: list[dict] = []

    async def start_job(komut, argv, **kw):
        kayit.append({"komut": komut, "argv": list(argv), **kw})
        return SimpleNamespace(job_id="j1")
    monkeypatch.setattr(audio_uretim.runner, "start_job", start_job)
    return kayit


# ---------------------------------------------------------------- dudak senkronu
def test_lipsync_secili_take_ile_ses_dudak_kuyruga_gpu(film, isler):
    r = client.post(f"{API}/lipsync", json={"shot": "sc01_sh01", "ses_rel_path": "06_ses/vo/VO1.wav"})
    assert r.status_code == 200, r.text
    assert r.json()["kaynak_take"] == "sc01_sh01__t2" and r.json()["job_id"] == "j1"
    is_ = isler[0]
    assert is_["komut"] == "ses" and is_["is_gpu"] is True
    film_r = str(film.resolve())
    assert is_["argv"] == ["dudak", f"{film_r}/04_cekim/takes/sc01_sh01__t2.mp4", "--ses", f"{film_r}/06_ses/vo/VO1.wav",
                           "--film", film_r, "--shot", "sc01_sh01"]
    assert "-o" not in is_["argv"]  # cikti yeni take surumu: skill secer, kaynak ezilmez


def test_lipsync_acik_take_secilebilir(film, isler):
    r = client.post(f"{API}/lipsync", json={"shot": "sc01_sh01", "ses_rel_path": "06_ses/vo/VO1.wav", "take": "sc01_sh01__t1"})
    assert r.status_code == 200 and isler[0]["argv"][1].endswith("sc01_sh01__t1.mp4")


def test_lipsync_hatalari(film, isler):
    assert client.post(f"{API}/lipsync", json={"shot": "../x", "ses_rel_path": "06_ses/vo/VO1.wav"}).status_code == 422
    assert client.post(f"{API}/lipsync", json={"shot": "sc01_sh01", "ses_rel_path": "06_ses/vo/yok.wav"}).status_code == 404
    assert client.post(f"{API}/lipsync", json={"shot": "sc01_sh01", "ses_rel_path": "../../etc/passwd"}).status_code == 403
    assert client.post(f"{API}/lipsync", json={"shot": "sc01_sh01", "ses_rel_path": "04_cekim/takes/sc01_sh01__t1.mp4"}).status_code == 422
    assert client.post(f"{API}/lipsync", json={"shot": "sc02_sh01", "ses_rel_path": "06_ses/vo/VO1.wav"}).status_code == 409
    assert client.post(f"{API}/lipsync", json={"shot": "sc01_sh01", "ses_rel_path": "06_ses/vo/VO1.wav", "take": "sc09"}).status_code == 404
    assert isler == []


def test_lipsync_gpu_mesgulse_409_gecer(film, monkeypatch):
    async def mesgul(*_a, **_k):
        raise HTTPException(status_code=409, detail="GPU mesgul")
    monkeypatch.setattr(audio_uretim.runner, "start_job", mesgul)
    r = client.post(f"{API}/lipsync", json={"shot": "sc01_sh01", "ses_rel_path": "06_ses/vo/VO1.wav"})
    assert r.status_code == 409 and json.loads(r.text)["detail"] == "GPU mesgul"
