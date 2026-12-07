"""PZ-2: prompt kalite olcutu. Uc kural soyut ifadeyle sistem istemine girer; ornek konusu sizmaz."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import _prompt_zengin  # noqa: E402

SIZINTI = ("hourglass", "sandglass", "galleon", "caravaggio", "1670", "1950k", "ottoman", "captain")


def _metin() -> str:
    return _prompt_zengin.sistem_metni()


def test_donem_ve_malzeme_gerceklik_kurali_var():
    t = _metin()
    assert "PERIOD AND MATERIAL REALISM" in t
    assert "anachronis" in t.split("PERIOD AND MATERIAL REALISM")[1][:600].lower()


def test_fiziksel_butunluk_cumlesi_kurali_var():
    t = _metin()
    assert "PHYSICAL INTEGRITY" in t
    govde = t.split("PHYSICAL INTEGRITY")[1][:600].lower()
    assert "single" in govde and "floating" in govde


def test_karaktersiz_nesne_planinda_hareket_nesneden_gelir():
    t = _metin()
    assert "OBJECT-ONLY SHOTS" in t
    assert "itself" in t.split("OBJECT-ONLY SHOTS")[1][:600].lower()


def test_ornek_konusu_sistem_istemine_sizmaz():
    t = _metin().lower()
    for sozcuk in SIZINTI:
        assert sozcuk not in t, sozcuk


def test_kelvin_ve_ressam_yasagi_degismedi():
    assert "No Kelvin numbers" in _metin() and "director or cinematographer names" in _metin()
