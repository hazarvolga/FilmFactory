"""P3: plan meta ucundan hareket kuyrugu (chain_tail_s, chain_tail_ref) ve ref_video yazimi."""
import json

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.tests.film_root import ORDER_FILM, ROOT

client = TestClient(app)
BASE = f"/api/projects/{ORDER_FILM}"
FILM_DIR = ROOT / ORDER_FILM
SHOTLIST = FILM_DIR / "03_previz" / "shotlist.json"


@pytest.fixture(autouse=True)
def _shotlist_geri_yukle():
    eski = SHOTLIST.read_text(encoding="utf-8")
    yield
    SHOTLIST.write_text(eski, encoding="utf-8")


def _plan(shot_id: str) -> dict:
    return next(s for s in json.loads(SHOTLIST.read_text(encoding="utf-8"))["shots"] if s["id"] == shot_id)


def _meta(shot_id: str, **alanlar):
    return client.patch(f"{BASE}/shots/{shot_id}/meta", json=alanlar)


def _zincirle():
    r = client.patch(f"{BASE}/shots/sc01_sh02/chain", json={"chain_from": "sc01_sh01"})
    assert r.status_code == 200


def _ref_klibi(ad: str = "ref/kuyruk.mp4"):
    yol = FILM_DIR / ad
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_bytes(b"mp4")
    return ad


def test_kuyruk_suresi_zincirli_planda_yazilir_ve_doner():
    _zincirle()
    r = _meta("sc01_sh02", chain_tail_s=0.75)
    assert r.status_code == 200
    assert r.json()["chain_tail_s"] == 0.75
    assert _plan("sc01_sh02")["chain_tail_s"] == 0.75


def test_kuyruk_suresi_sifir_alani_kaldirir():
    _zincirle()
    _meta("sc01_sh02", chain_tail_s=0.5, chain_tail_ref=True)
    r = _meta("sc01_sh02", chain_tail_s=0)
    assert r.status_code == 200
    plan = _plan("sc01_sh02")
    assert "chain_tail_s" not in plan
    assert "chain_tail_ref" not in plan     # kuyruk yoksa kuyruk referansi da kalkar


@pytest.mark.parametrize("deger", [0.2, 1.5])
def test_kuyruk_suresi_aralik_disi_422(deger):
    _zincirle()
    assert _meta("sc01_sh02", chain_tail_s=deger).status_code == 422


def test_kuyruk_suresi_zincirsiz_planda_422():
    r = _meta("sc01_sh01", chain_tail_s=0.5)
    assert r.status_code == 422
    assert "chain_from" in r.json()["detail"]


def test_kuyruk_referansi_kuyruk_suresi_ister():
    _zincirle()
    assert _meta("sc01_sh02", chain_tail_ref=True).status_code == 422
    r = _meta("sc01_sh02", chain_tail_s=0.5, chain_tail_ref=True)
    assert r.status_code == 200
    assert r.json()["chain_tail_ref"] is True
    assert _plan("sc01_sh02")["chain_tail_ref"] is True


def test_kuyruk_referansi_false_alani_kaldirir():
    _zincirle()
    _meta("sc01_sh02", chain_tail_s=0.5, chain_tail_ref=True)
    r = _meta("sc01_sh02", chain_tail_ref=False)
    assert r.status_code == 200
    assert r.json()["chain_tail_ref"] is False
    assert "chain_tail_ref" not in _plan("sc01_sh02")


def test_ref_video_film_icindeki_dosyayi_yazar_bos_metin_kaldirir():
    ad = _ref_klibi()
    r = _meta("sc01_sh01", ref_video=ad)
    assert r.status_code == 200
    assert r.json()["ref_video"] == ad
    assert _plan("sc01_sh01")["ref_video"] == ad
    assert _meta("sc01_sh01", ref_video="").status_code == 200
    assert "ref_video" not in _plan("sc01_sh01")


@pytest.mark.parametrize("yol", ["../disari.mp4", "/etc/passwd", "ref/yok.mp4", "00_brief/brief.md"])
def test_ref_video_gecersiz_yolu_reddeder(yol):
    assert _meta("sc01_sh01", ref_video=yol).status_code == 422


def test_ref_video_ile_kuyruk_referansi_birlikte_olamaz():
    _zincirle()
    ad = _ref_klibi()
    _meta("sc01_sh02", chain_tail_s=0.5, chain_tail_ref=True)
    assert _meta("sc01_sh02", ref_video=ad).status_code == 422
    _meta("sc01_sh02", chain_tail_ref=False)
    assert _meta("sc01_sh02", ref_video=ad).status_code == 200
    assert _meta("sc01_sh02", chain_tail_ref=True).status_code == 422


def test_zincir_kaldirilinca_kuyruk_alanlari_da_kalkar():
    _zincirle()
    _meta("sc01_sh02", chain_tail_s=0.5, chain_tail_ref=True)
    r = client.patch(f"{BASE}/shots/sc01_sh02/chain", json={"chain_from": None})
    assert r.status_code == 200
    plan = _plan("sc01_sh02")
    assert not {"chain_from", "chain_tail_s", "chain_tail_ref"} & set(plan)
