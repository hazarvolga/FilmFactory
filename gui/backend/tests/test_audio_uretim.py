"""Dudak senkronu ve SFX uretim uclari: is kuyruguna `sinema.py` alt komutu koyar (GPU kilidi), gercek model cagrisi yok."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import _ortak
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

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


def test_lipsync_pre_start_dil_modelini_bosaltir(film, isler, monkeypatch):
    bosaltilan: list[int] = []
    monkeypatch.setattr(audio_uretim._yorumcu, "bosalt", lambda *a, **k: bosaltilan.append(1))
    assert client.post(f"{API}/lipsync", json={"shot": "sc01_sh01", "ses_rel_path": "06_ses/vo/VO1.wav"}).status_code == 200
    import asyncio
    asyncio.run(isler[0]["pre_start"]())
    assert bosaltilan == [1]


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


# ---------------------------------------------------------------- SFX
def _oneri(film: Path, **ek) -> None:
    oge = {"id": "sfx01", "tur": "efekt", "prompt": "heavy wooden door slam. TrackType: SFX", "sure": 1.5,
           "out": "06_ses/sfx/sfx01.wav", "rol": "effects", "yerlesim": [{"at": 2.5, "sure": 1.5}], "gain_db": -6,
           "not_tr": "Kapi carpmasi", "kaynak": "otomatik", **ek}
    (film / "06_ses" / "sound.json").write_text(json.dumps({"items": [oge]}), encoding="utf-8")


def _mix(film: Path) -> dict:
    return json.loads((film / "06_ses" / "mix" / "mix.json").read_text(encoding="utf-8"))


def test_sfx_listesi_oneri_ve_uretilmis_dosyalar(film):
    _oneri(film)
    (film / "06_ses" / "sfx").mkdir(parents=True)
    (film / "06_ses" / "sfx" / "ruzgar.wav").write_bytes(b"RIFF")
    ogeler = {o["id"]: o for o in client.get(f"{API}/sfx").json()["ogeler"]}
    assert ogeler["sfx01"]["uretildi"] is False and ogeler["sfx01"]["url"] is None
    assert ogeler["ruzgar"]["uretildi"] is True and ogeler["ruzgar"]["mikste"] is False
    assert ogeler["ruzgar"]["url"] == f"/api/media/{SLUG}/06_ses/sfx/ruzgar.wav"


def test_sfx_onerisinden_uretim_medya_efekt_gpu_ve_bellek_bosaltma(film, isler, monkeypatch):
    _oneri(film)
    bosaltilan: list[int] = []
    monkeypatch.setattr(audio_uretim._yorumcu, "bosalt", lambda *a, **k: bosaltilan.append(1))
    r = client.post(f"{API}/sfx", json={"id": "sfx01"})
    assert r.status_code == 200, r.text
    is_ = isler[0]
    assert is_["komut"] == "medya" and is_["is_gpu"] is True
    assert is_["argv"] == ["efekt", "--prompt", "heavy wooden door slam. TrackType: SFX", "--sure", "1.5", "--seed", "42",
                           "--out", str((film / "06_ses" / "sfx" / "sfx01.wav").resolve()), "--film", str(film.resolve())]
    import asyncio
    asyncio.run(is_["pre_start"]())
    assert bosaltilan == [1]
    assert "mix.json" not in [p.name for p in (film / "06_ses").rglob("*.json")]  # mikse otomatik eklenmez


def test_sfx_serbest_istemle_yeni_kimlik(film, isler):
    r = client.post(f"{API}/sfx", json={"prompt": "distant thunder rumble", "sure_sn": 4})
    assert r.status_code == 200 and r.json()["id"] == "sfx_elle_01" and r.json()["rel_path"] == "06_ses/sfx/sfx_elle_01.wav"
    assert isler[0]["argv"][isler[0]["argv"].index("--sure") + 1] == "4"


def test_sfx_uretim_hatalari(film, isler):
    _oneri(film)
    assert client.post(f"{API}/sfx", json={}).status_code == 422
    assert client.post(f"{API}/sfx", json={"id": "yok"}).status_code == 404
    assert client.post(f"{API}/sfx", json={"id": "../x"}).status_code == 422
    assert client.post(f"{API}/sfx", json={"prompt": "x", "sure_sn": 60}).status_code == 422
    (film / "06_ses" / "sfx").mkdir(parents=True)
    (film / "06_ses" / "sfx" / "sfx01.wav").write_bytes(b"RIFF")
    assert client.post(f"{API}/sfx", json={"id": "sfx01"}).status_code == 409
    assert isler == []
    assert client.post(f"{API}/sfx", json={"id": "sfx01", "yeniden": True}).status_code == 200
    assert isler[0]["argv"][-1] == "--yeniden"


def test_sfx_mikse_ekle_oneri_yerlesimi_ve_tekrar_eklemez(film):
    _oneri(film)
    (film / "06_ses" / "sfx").mkdir(parents=True)
    (film / "06_ses" / "sfx" / "sfx01.wav").write_bytes(b"RIFF")
    r = client.post(f"{API}/sfx/sfx01/ekle", json={})
    assert r.status_code == 200 and r.json()["eklendi"] is True
    assert _mix(film)["katmanlar"] == [{"file": "06_ses/sfx/sfx01.wav", "at": 2.5, "gain_db": -6.0, "bus": "effects",
                                        "kaynak": "sfx", "sfx_id": "sfx01"}]
    assert client.post(f"{API}/sfx/sfx01/ekle", json={}).json()["eklendi"] is False
    assert len(_mix(film)["katmanlar"]) == 1
    client.post(f"{API}/sfx/sfx01/ekle", json={"at": 7, "gain_db": -3})
    assert _mix(film)["katmanlar"][1]["at"] == 7.0
    assert next(o for o in client.get(f"{API}/sfx").json()["ogeler"] if o["id"] == "sfx01")["mikste"] is True


def test_sfx_uretilmemis_ekle_409(film):
    _oneri(film)
    assert client.post(f"{API}/sfx/sfx01/ekle", json={}).status_code == 409
    assert client.post(f"{API}/sfx/yok/ekle", json={}).status_code == 404


def test_sfx_onerisi_hikaye_komutu_kuyrukta(film, isler):
    r = client.post(f"{API}/sfx/oner", json={"kaynak": "olay"})
    assert r.status_code == 200
    assert isler[0]["komut"] == "hikaye" and isler[0]["argv"] == ["olay-sfx", str(film.resolve()), "--yaz"]
    assert client.post(f"{API}/sfx/oner", json={"kaynak": "x"}).status_code == 422
