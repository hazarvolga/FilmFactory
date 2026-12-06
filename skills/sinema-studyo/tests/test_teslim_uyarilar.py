"""teslim manifest uyarilari: ducking acikken stem uyarisi, bayat lisans raporu uyarisi;
KRITIK satiri eslesmesi _sosyal_merkez.KRITIK_SATIRI ile (KRİTİK yazimi da)."""
import json
import os

import pytest

import teslim

DUCK_UYARI = "MX stemi ducking öncesidir; stemlerin toplamı master'a eşit değildir"


def _film(tmp_path, rapor="- Kritik lisans engeli gorulmedi.\n"):
    f = tmp_path / "film"
    (f / "03_previz").mkdir(parents=True)
    (f / "08_teslim" / "masters").mkdir(parents=True)
    (f / "06_ses" / "stems").mkdir(parents=True)
    (f / "03_previz" / "shotlist.json").write_text(json.dumps({"territory": ["TR"], "shots": []}), encoding="utf-8")
    (f / "08_teslim" / "masters" / "film_1080p_ai_LOOK0.mp4").write_bytes(b"m")
    (f / "08_teslim" / "rights.json").write_text("{}", encoding="utf-8")
    r = f / "08_teslim" / "LICENSE_REPORT.md"
    r.write_text("# L\n" + rapor, encoding="utf-8")
    os.utime(r, (r.stat().st_atime, r.stat().st_mtime + 10))  # rapor haklardan yeni
    (f / "06_ses" / "stems" / "MX.wav").write_bytes(b"RIFF")
    return f


@pytest.fixture(autouse=True)
def kapilar_sahte(monkeypatch):
    monkeypatch.setattr(teslim, "_kapilar_raporu", lambda film: {"hazir": True})
    monkeypatch.setattr(teslim, "_master_medya_sorunu", lambda film, master: None)


def _ducking(film, acik=True):
    (film / "06_ses" / "mix").mkdir(parents=True, exist_ok=True)
    (film / "06_ses" / "mix" / "mix.json").write_text(json.dumps({"ducking": {"acik": acik}}), encoding="utf-8")


def _uyarilar(film, secilen):
    sonuc = teslim.paket(film, secilen, tarih="2026-12-05")
    return json.loads((film / sonuc["paket"] / "manifest.json").read_text(encoding="utf-8"))["uyarilar"]


def test_ducking_acik_ve_stemler_seciliyse_uyari(tmp_path):
    film = _film(tmp_path)
    _ducking(film)
    assert DUCK_UYARI in _uyarilar(film, ["stemler"])


def test_ducking_acik_ama_stem_secilmediyse_uyari_yok(tmp_path):
    film = _film(tmp_path)
    _ducking(film)
    assert DUCK_UYARI not in _uyarilar(film, [])


def test_ducking_kapaliysa_uyari_yok(tmp_path):
    film = _film(tmp_path)
    _ducking(film, acik=False)
    assert DUCK_UYARI not in _uyarilar(film, ["stemler"])


def test_lisans_raporu_haklardan_eskiyse_bayat_uyarisi_paket_durmaz(tmp_path):
    film = _film(tmp_path)
    h = film / "08_teslim" / "rights.json"
    r = film / "08_teslim" / "LICENSE_REPORT.md"
    os.utime(h, (h.stat().st_atime, r.stat().st_mtime + 60))
    uyarilar = _uyarilar(film, [])
    assert any("lisans raporu bayat olabilir, yeniden üret" in u for u in uyarilar)


def test_lisans_raporu_guncelse_bayat_uyarisi_yok(tmp_path):
    film = _film(tmp_path)
    assert not any("bayat" in u for u in _uyarilar(film, []))


@pytest.mark.parametrize("satir", ["- KRİTİK: ses klonlama izni yok\n", "KRITIK : bolge bos\n", "* Kritik: muzik\n"])
def test_kritik_yazim_bicimleri_paketi_durdurur(tmp_path, satir):
    film = _film(tmp_path, rapor=satir)
    assert teslim.lisans_engelleri(film)
    with pytest.raises(SystemExit) as e:
        teslim.paket(film, [], tarih="2026-12-05")
    assert e.value.code == teslim.KOD_LISANS


def test_kritik_kelimesi_satir_icinde_gecerse_engel_degil(tmp_path):
    film = _film(tmp_path, rapor="- Kritik lisans engeli gorulmedi.\n- Not: KRITIK: kelimesi aciklamada\n")
    assert teslim.lisans_engelleri(film) == []
