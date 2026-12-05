"""Kunye uclari: GET/PUT 08_teslim/kunye.json (AI etiketi satiri silinemez), POST kunye/render -> `bitir credits --film`."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import _kunye
import pytest
from fastapi.testclient import TestClient

from gui.backend import guards
from gui.backend.app import app
from gui.backend.routes import kunye as kunye_route

client = TestClient(app)
SLUG = "kunye-film"
API = f"/api/projects/{SLUG}/kunye"
GOVDE = {"baslik": "Gece Limani", "roller": [{"rol": "Kurgu", "isimler": ["Can Er"]}, {"rol": "Ses Tasarimi", "isimler": []}],
         "ai_araclari": [{"arac": "ACE-Step 1.5", "kullanim": "film muzigi"}]}


@pytest.fixture
def film(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    f = tmp_path / "Filmler" / SLUG
    (f / "08_teslim").mkdir(parents=True)
    (f / "03_previz").mkdir(parents=True)
    (f / "03_previz" / "shotlist.json").write_text(json.dumps({"aspect": "21:9", "shots": []}), encoding="utf-8")
    (f / "08_teslim" / "rights.json").write_text(json.dumps({"other_models": [{"name": "Real-ESRGAN", "license": "BSD", "use": "4K"}]}),
                                                 encoding="utf-8")
    monkeypatch.setattr(guards, "FILMLER_DIR", tmp_path / "Filmler")
    return f


@pytest.fixture
def isler(monkeypatch: pytest.MonkeyPatch) -> list[dict]:
    kayit: list[dict] = []

    async def start_job(komut, argv, **kw):
        kayit.append({"komut": komut, "argv": list(argv), **kw})
        return SimpleNamespace(job_id="j9")
    monkeypatch.setattr(kunye_route.runner, "start_job", start_job)
    return kayit


def test_bos_kunye_iskelet_ve_rights_onerisi(film):
    d = client.get(API).json()
    assert d["kunye"]["roller"] == [] and d["kunye"]["ai_etiketi"] == _kunye.AI_ETIKETI and d["ai_etiketi_kilitli"] is True
    assert d["oneriler"]["ai_araclari"] == [{"arac": "Real-ESRGAN", "kullanim": "4K"}]
    assert d["jenerikler"] == []


def test_put_yazar_txt_turetir_eksikleri_soyler(film):
    r = client.put(API, json=GOVDE)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["kunye"]["kaynak"] == "kunye.json" and d["eksikler"] == ["Ses Tasarimi"]
    kayit = json.loads((film / "08_teslim" / "kunye.json").read_text(encoding="utf-8"))
    assert kayit["ai_etiketi"] == _kunye.AI_ETIKETI
    assert (film / "08_teslim" / "kunye.txt").read_text(encoding="utf-8").splitlines()[1] == "KURGU Can Er"


def test_ai_etiketi_degistirilemez_422(film):
    r = client.put(API, json={**GOVDE, "ai_etiketi": ""})
    assert r.status_code == 422 and "AI etiketi" in r.json()["detail"]
    assert not (film / "08_teslim" / "kunye.json").exists()
    assert client.put(API, json={**GOVDE, "ai_etiketi": _kunye.AI_ETIKETI}).status_code == 200


def test_put_bos_rol_422(film):
    assert client.put(API, json={"roller": [{"rol": " ", "isimler": ["A"]}]}).status_code == 422


def test_render_bitir_credits_film_ile_kuyruga(film, isler):
    assert client.post(f"{API}/render", json={}).status_code == 409
    client.put(API, json=GOVDE)
    r = client.post(f"{API}/render", json={"saniye": 12})
    assert r.status_code == 200, r.text
    f = str(film.resolve())
    assert isler[0]["komut"] == "bitir" and not isler[0].get("is_gpu")
    assert isler[0]["argv"] == ["credits", "--film", f, "-o", f"{f}/08_teslim/jenerik/jenerik-v1.mp4",
                                "--size", "1920x804", "--seconds", "12"]
    assert r.json()["rel_path"] == "08_teslim/jenerik/jenerik-v1.mp4" and r.json()["eksikler"] == ["Ses Tasarimi"]


def test_render_gecersiz_boyut_422(film, isler):
    client.put(API, json=GOVDE)
    assert client.post(f"{API}/render", json={"size": "1920x1080;rm"}).status_code == 422
    assert client.post(f"{API}/render", json={"saniye": 1}).status_code == 422
    assert isler == []



def test_bozuk_kunye_get_ve_render_409_put_duzeltir(film, isler):
    (film / "08_teslim" / "kunye.json").write_text('{"ai_etiketi": "baska"}', encoding="utf-8")
    r = client.get(API)
    assert r.status_code == 409 and "AI etiketi" in r.json()["detail"]
    assert client.post(f"{API}/render", json={}).status_code == 409
    assert isler == []
    assert client.put(API, json=GOVDE).status_code == 200
    assert client.get(API).status_code == 200


def test_json_okunamayan_kunye_409(film):
    (film / "08_teslim" / "kunye.json").write_text("{bozuk", encoding="utf-8")
    r = client.get(API)
    assert r.status_code == 409 and "okunamadi" in r.json()["detail"]
