"""gorsel revize: secili adaydan DUZENLEME ile yeni aday (fotokopi yasagi); eskisi silinmez. Gercek model calismaz."""
import argparse
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import gorsel  # noqa: E402


def _kurulum(tmp_path, monkeypatch):
    film = tmp_path / "film"
    ref = film / "01_bible" / "referans" / "karakter"
    ref.mkdir(parents=True)
    aday = ref / "kaptan__kart__s42.png"
    aday.write_bytes(b"png")
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda f: film)
    cagrilar = []

    def sahte(islem, prompt, cikti, w, h, seed, gorseller, dry):
        cagrilar.append(dict(islem=islem, prompt=prompt, cikti=Path(cikti), gorseller=[Path(g) for g in gorseller]))
        Path(cikti).write_bytes(b"yeni")
        return cikti

    monkeypatch.setattr(gorsel, "calistir_motor", sahte)
    return film, aday, cagrilar


def _args(film, **kw):
    d = dict(film=str(film), karakter="kaptan", mekan=None, dosya="", talimat="make the beard shorter", seed=7, dry_run=False)
    d.update(kw)
    return argparse.Namespace(**d)


def test_revize_duzenleme_olarak_yeni_aday_uretir_eskisini_korur(tmp_path, monkeypatch):
    film, aday, cagrilar = _kurulum(tmp_path, monkeypatch)
    gorsel.k_revize(_args(film, dosya=str(aday)))
    assert aday.read_bytes() == b"png"
    c = cagrilar[0]
    assert c["islem"] == "edit" and c["gorseller"] == [aday.resolve()]
    assert "make the beard shorter" in c["prompt"] and "Keep everything else" in c["prompt"]
    assert c["cikti"].name == "kaptan__kart__r1.png" and c["cikti"].exists()


def test_ikinci_revize_sayaci_ilerletir(tmp_path, monkeypatch):
    film, aday, cagrilar = _kurulum(tmp_path, monkeypatch)
    gorsel.k_revize(_args(film, dosya=str(aday)))
    gorsel.k_revize(_args(film, dosya=str(cagrilar[0]["cikti"])))
    assert cagrilar[1]["cikti"].name == "kaptan__kart__r2.png"


def test_mekan_plaka_adi_ve_hatalar(tmp_path, monkeypatch):
    film, aday, cagrilar = _kurulum(tmp_path, monkeypatch)
    mk = film / "01_bible" / "referans" / "mekan"
    mk.mkdir(parents=True)
    (mk / "oda__plaka__s42.png").write_bytes(b"p")
    gorsel.k_revize(_args(film, karakter=None, mekan="oda", dosya=str(mk / "oda__plaka__s42.png")))
    assert cagrilar[0]["cikti"].name == "oda__plaka__r1.png"
    with pytest.raises(SystemExit):
        gorsel.k_revize(_args(film, dosya=str(film / "yok.png")))
    with pytest.raises(SystemExit):
        gorsel.k_revize(_args(film, dosya=str(aday), talimat="  "))
    with pytest.raises(SystemExit):
        gorsel.k_revize(_args(film, karakter=None, mekan=None, dosya=str(aday)))
