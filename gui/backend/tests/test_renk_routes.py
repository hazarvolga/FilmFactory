"""Renk rotalari (07_renk/grade.json): gecici film kokunde; ffmpeg ve isler sahte, gercek film verisine dokunulmaz."""
from __future__ import annotations

import itertools
import json
import shutil
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import master as master_route
from gui.backend.routes import renk as renk_route
from gui.backend.runner import JobRecord
from gui.backend.tests.film_root import ROOT

import _renk  # isort: skip
import color  # isort: skip

client = TestClient(app)
_SAYAC = itertools.count(1)


@pytest.fixture
def film():
    slug = f"renk-film-{next(_SAYAC)}"
    kok = ROOT.resolve() / slug
    (kok / "03_previz").mkdir(parents=True)
    (kok / "04_cekim" / "takes").mkdir(parents=True)
    (kok / "07_renk" / "luts").mkdir(parents=True)
    sl = {"fps": 24, "shots": [{"id": "sc01_sh01", "scene": 1}, {"id": "sc02_sh01", "scene": 2}]}
    (kok / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")
    color.lut_yaz(kok / "07_renk" / "luts" / "a.cube", "teal_orange", {}, size=3)
    yield slug, kok
    shutil.rmtree(kok, ignore_errors=True)


def _url(slug, ek=""):
    return f"/api/projects/{slug}/renk{ek}"


def _sahte_capture(monkeypatch, cikti=(0, "{}", "")):
    m = AsyncMock(return_value=cikti)
    monkeypatch.setattr(renk_route.runner, "run_capture", m)
    return m


def test_get_bos_film(film):
    slug, _ = film
    r = client.get(_url(slug))
    assert r.status_code == 200
    d = r.json()
    assert d["grade"] is None and d["var"] is False and d["teslim"] == "ic" and d["lut_var"] is False
    assert d["lutlar"] == ["07_renk/luts/a.cube"]
    assert "teal_orange" in d["hazir_ayarlar"]
    assert d["baslangic_onerisi"]["strength"] == 0.8
    assert [p["shot_id"] for p in d["planlar"]] == ["sc01_sh01", "sc02_sh01"]


def test_put_gecerli_ve_bak(film):
    slug, kok = film
    r = client.put(_url(slug), json={"grade": {"kaynak": "otomatik", "default": {"lut": "a.cube", "strength": 0.6}}})
    assert r.status_code == 200
    d = r.json()
    assert d["grade"]["default"]["lut"] == "07_renk/luts/a.cube"
    assert d["grade"]["kaynak"] == "yonetmen"         # ekrandan kayit yonetmen kaynagidir
    assert d["planlar"][0]["lut"] == "07_renk/luts/a.cube" and d["planlar"][0]["katman"] == "default"
    client.put(_url(slug), json={"grade": {"default": {"strength": 0.4}}})
    assert json.loads((kok / "07_renk" / "grade.json.bak").read_text())["default"]["strength"] == 0.6


@pytest.mark.parametrize("grade", [
    {"default": {"lut": "../../x.cube"}},
    {"default": {"extra": "drawtext=text=x"}},
    {"default": {"cdl": {}}},
    {"bilinmeyen": 1},
    {"default": {"strength": 2}},
])
def test_put_gecersiz_422_dosya_yazilmaz(film, grade):
    slug, kok = film
    r = client.put(_url(slug), json={"grade": grade})
    assert r.status_code == 422
    assert not (kok / "07_renk" / "grade.json").exists()


def test_put_govdede_bilinmeyen_anahtar_422(film):
    slug, _ = film
    assert client.put(_url(slug), json={"grade": {}, "fazla": 1}).status_code == 422


def test_bozuk_grade_get_422_500_degil(film):
    slug, kok = film
    (kok / "07_renk" / "grade.json").write_text("{bozuk", encoding="utf-8")
    r = client.get(_url(slug))
    assert r.status_code == 422 and "bozuk" in r.json()["detail"]


def test_kayitsiz_shot_uyari_200(film):
    slug, _ = film
    r = client.put(_url(slug), json={"grade": {"shots": {"zz_yok": {"strength": 0.5}}}})
    assert r.status_code == 200
    assert any("zz_yok" in u for u in r.json()["uyarilar"])


def test_baslangic_gercek_ve_409(film):
    slug, kok = film
    r = client.post(_url(slug, "/baslangic"), json={})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["grade"]["default"] == {"lut": "07_renk/luts/baslangic.cube", "strength": 0.8}
    assert d["grade"]["kaynak"] == "otomatik" and d["oneri"]["preset"]
    assert (kok / "07_renk" / "luts" / "baslangic.cube").is_file()
    assert client.post(_url(slug, "/baslangic"), json={}).status_code == 409
    assert client.post(_url(slug, "/baslangic"), json={"yeniden": True}).status_code == 200
    assert client.post(_url(slug, "/baslangic"), json={"yeni": True}).status_code == 422


def test_scopes_argv_ve_eksik_take(film, monkeypatch):
    slug, kok = film
    assert client.post(_url(slug, "/scopes"), json={"take": "yok"}).status_code == 404
    assert client.post(_url(slug, "/scopes"), json={"take": "../x"}).status_code == 422
    (kok / "04_cekim" / "takes" / "t1.mp4").write_bytes(b"x")
    m = _sahte_capture(monkeypatch, (0, json.dumps({"scopes": "07_renk/scopes/t1_500ms.png", "layout": "l"}), ""))
    r = client.post(_url(slug, "/scopes"), json={"take": "t1", "at": 0.5})
    assert r.status_code == 200 and r.json() == {"png": "07_renk/scopes/t1_500ms.png", "duzen": "l"}
    argv = m.call_args.args[1]
    assert m.call_args.args[0] == "renk" and argv[:2] == ["scopes", "t1"] and argv[argv.index("--at") + 1] == "0.5"
    assert argv[argv.index("--film") + 1] == str(kok)


def test_esle_yaz_argv_ve_hata(film, monkeypatch):
    slug, kok = film
    (kok / "04_cekim" / "takes" / "ref.mp4").write_bytes(b"x")
    cikti = {"suggested_filter": "eq=contrast=1.1", "yazildi": True, "kirpilan": [], "uyarilar": []}
    m = _sahte_capture(monkeypatch, (0, json.dumps(cikti), ""))
    r = client.post(_url(slug, "/esle"), json={"referans_take": "ref", "plan": "sc02_sh01", "yaz": True})
    assert r.status_code == 200 and r.json()["onerilen_filtre"] == "eq=contrast=1.1" and r.json()["yazildi"]
    argv = m.call_args.args[1]
    assert argv[0] == "match" and "--yaz" in argv and argv[argv.index("--plan") + 1] == "sc02_sh01"
    _sahte_capture(monkeypatch, (1, "", "match: sc02_sh01 icin SECILDI take yok"))
    r = client.post(_url(slug, "/esle"), json={"referans_take": "ref", "plan": "sc02_sh01"})
    assert r.status_code == 422 and "SECILDI" in r.json()["detail"]
    assert client.post(_url(slug, "/esle"), json={"referans_take": "ref", "plan": "a;b"}).status_code == 422


def test_onizleme_start_job_argv(film, monkeypatch):
    slug, kok = film
    assert client.post(_url(slug, "/onizleme"), json={}).status_code == 409
    _renk.yaz(kok, {"default": {"lut": "a.cube"}})
    job = JobRecord(job_id="rnk1", subcommand="renk", command_label="x", argv=["renk"], is_gpu=False, slug=slug)
    m = AsyncMock(return_value=job)
    monkeypatch.setattr(renk_route.runner, "start_job", m)
    r = client.post(_url(slug, "/onizleme"), json={})
    assert r.status_code == 200 and r.json()["job_id"] == "rnk1"
    assert m.call_args.args[:2] == ("renk", ["grade", str(kok), "--force"])
    assert m.call_args.kwargs["is_gpu"] is False


def test_davinci_paket_gercek(film):
    slug, kok = film
    assert client.post(_url(slug, "/davinci-paket"), json={}).status_code == 409
    _renk.yaz(kok, {"default": {"lut": "a.cube", "strength": 0.5}})
    r = client.post(_url(slug, "/davinci-paket"), json={})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["klasor"].startswith("08_teslim/davinci/") and d["plan_sayisi"] == 2
    assert f"{d['klasor']}/renk_haritasi.csv" in d["dosyalar"]
    assert (kok / d["klasor"] / "luts" / "a_s0p5000.cube").is_file()


def test_teslim(film):
    slug, kok = film
    r = client.post(_url(slug, "/teslim"), json={"teslim": "davinci"})
    assert r.status_code == 200 and r.json()["teslim"] == "davinci"
    assert _renk.oku(kok)[0]["teslim"] == "davinci"
    assert client.post(_url(slug, "/teslim"), json={"teslim": "web"}).status_code == 422


def _conform_mock(monkeypatch, slug):
    job = JobRecord(job_id="cnf2", subcommand="kurgu", command_label="x", argv=["kurgu"], is_gpu=False, slug=slug)
    m = AsyncMock(return_value=job)
    monkeypatch.setattr(master_route.runner, "start_job", m)
    return m


def test_conform_renk_ic_argv_ve_409(film, monkeypatch):
    slug, kok = film
    m = _conform_mock(monkeypatch, slug)
    govde = {"size": "1920x1080", "engine": "optical", "renk": "ic"}
    r = client.post(f"/api/projects/{slug}/master/conform", json=govde)
    assert r.status_code == 409 and "temiz master" in r.json()["detail"]
    masters = kok / "08_teslim" / "masters"
    masters.mkdir(parents=True)
    (masters / f"{slug}_1080p_optical_LOOK0.mp4").write_bytes(b"x")
    r = client.post(f"/api/projects/{slug}/master/conform", json=govde)
    assert r.status_code == 409 and _renk.BOS_KATMAN_MESAJI in r.json()["detail"]
    _renk.yaz(kok, {"default": {"lut": "a.cube"}})
    r = client.post(f"/api/projects/{slug}/master/conform", json=govde)
    assert r.status_code == 200
    argv = m.call_args.args[1]
    assert "--renk" in argv
    assert argv[argv.index("--cikti") + 1].endswith(f"08_teslim/masters/{slug}_1080p_optical_RENK.mp4")
    assert client.post(f"/api/projects/{slug}/master/conform", json={**govde, "renk": "sepya"}).status_code == 422


def test_conform_varsayilan_temiz_degismez(film, monkeypatch):
    slug, _ = film
    m = _conform_mock(monkeypatch, slug)
    r = client.post(f"/api/projects/{slug}/master/conform", json={"size": "1920x1080", "engine": "optical"})
    assert r.status_code == 200
    argv = m.call_args.args[1]
    assert "--renk" not in argv and argv[argv.index("--cikti") + 1].endswith("_1080p_optical_LOOK0.mp4")


def test_esle_gosterilen_filtreyi_yazar_yeniden_hesaplamaz(film, monkeypatch):
    """M9: yaz + filtre: penceredeki filtre dogrulanip yazilir, eslesme yeniden calismaz."""
    slug, kok = film
    (kok / "04_cekim" / "takes" / "ref.mp4").write_bytes(b"x")
    m = _sahte_capture(monkeypatch)
    r = client.post(_url(slug, "/esle"), json={"referans_take": "ref", "plan": "sc02_sh01", "yaz": True,
                                               "filtre": "eq=brightness=0.00001"})
    assert r.status_code == 200 and r.json()["yazildi"] is True
    assert r.json()["onerilen_filtre"] == "eq=brightness=0.00001"
    assert m.call_count == 0
    assert _renk.oku(kok)[0]["shots"]["sc02_sh01"]["extra"] == "eq=brightness=0.00001"
    kotu = {"referans_take": "ref", "plan": "sc02_sh01", "yaz": True, "filtre": "drawtext=text=x"}
    assert client.post(_url(slug, "/esle"), json=kotu).status_code == 422
    assert client.post(_url(slug, "/esle"), json={**kotu, "yaz": False, "filtre": "eq=gamma=1"}).status_code == 422


def test_lut_listesi_guvensiz_adlari_gostermez(film):
    """I2: tirnakli LUT dosyasi listede yer almaz (secilse dogrulamadan gecmezdi)."""
    slug, kok = film
    (kok / "07_renk" / "luts" / "a'b.cube").write_text("x", encoding="utf-8")
    assert client.get(_url(slug)).json()["lutlar"] == ["07_renk/luts/a.cube"]
    r = client.put(_url(slug), json={"grade": {"default": {"lut": "a'b.cube"}}})
    assert r.status_code == 422
