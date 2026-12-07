"""Teknik kart notlarinin _prompt_zengin'e baglantisi: kapaliyken girdi ve imza degismez, aciksa notlar girdiye,
istege ve sistem kuralina girer. Model cagrisi yok."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _prompt_zengin as pz  # noqa: E402
from test_prompt_zengin import _film, _plan  # noqa: E402


def test_kapaliyken_girdi_ve_imza_degismez(tmp_path, monkeypatch):
    film = _film(tmp_path)
    plan = _plan(film)
    monkeypatch.delenv("FF_TEKNIK_KART", raising=False)
    kapali = pz.girdi_kur(film, plan)
    assert "teknik_notlari" not in kapali
    monkeypatch.setenv("FF_TEKNIK_KART", "0")
    sifir = pz.girdi_kur(film, plan)
    assert pz.girdi_imzasi(sifir) == pz.girdi_imzasi(kapali)


def test_acikken_notlar_girdiye_girer_ve_imza_degisir(tmp_path, monkeypatch):
    film = _film(tmp_path)
    plan = _plan(film)
    monkeypatch.delenv("FF_TEKNIK_KART", raising=False)
    kapali_imza = pz.girdi_imzasi(pz.girdi_kur(film, plan))
    monkeypatch.setenv("FF_TEKNIK_KART", "5f")
    acik = pz.girdi_kur(film, plan)
    assert acik["teknik_notlari"] and len(acik["teknik_notlari"]) <= 5
    assert all("differs_from" in n for n in acik["teknik_notlari"])
    assert pz.girdi_imzasi(acik) != kapali_imza


def test_istem_ve_sistem_kurali_yalniz_notlu_girdide(tmp_path, monkeypatch):
    film = _film(tmp_path)
    plan = _plan(film)
    monkeypatch.delenv("FF_TEKNIK_KART", raising=False)
    kapali = pz.girdi_kur(film, plan)
    assert "TECHNIQUE_NOTES" not in pz._istem(kapali)
    assert "TECHNIQUE_NOTES" not in pz._govde("m", kapali)["messages"][0]["content"]
    monkeypatch.setenv("FF_TEKNIK_KART", "2")
    acik = pz.girdi_kur(film, plan)
    istek = json.loads(pz._istem(acik))
    assert 1 <= len(istek["TECHNIQUE_NOTES"]) <= 2
    assert "TECHNIQUE_NOTES" in pz._govde("m", acik)["messages"][0]["content"]


def test_notlar_plana_aykiri_teknik_eklemez(tmp_path, monkeypatch):
    film = _film(tmp_path)
    plan = _plan(film)
    monkeypatch.setenv("FF_TEKNIK_KART", "5")
    notlar = pz.girdi_kur(film, plan)["teknik_notlari"]
    adlar = " ".join(n["technique"].lower() for n in notlar)
    assert "whip" not in adlar and "crash" not in adlar and "fisheye" not in adlar
