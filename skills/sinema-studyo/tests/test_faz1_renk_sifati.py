"""Faz 1.5d (Gece Limani): renk temizligi cumleyi "soften into a blurred." gibi yarim birakiyordu."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _prompt_zengin as pz  # noqa: E402



def test_renk_sifati_isimden_once_ise_yalniz_sifat_silinir():
    assert pz.renk_temizle("Distant lights soften into a blurred teal haze.") == (
        "Distant lights soften into a blurred haze.", ["teal"])
    metin, silinen = pz.renk_temizle("The lights soften into a blurred, desaturated haze. Deep black.")
    assert metin == "The lights soften into a blurred haze. Deep black." and silinen == ["desaturated"]
    metin, _ = pz.renk_temizle("Snow drifts past a teal-tinted lamp on the quay.")
    assert metin == "Snow drifts past a lamp on the quay."


def test_isimsiz_kalacak_cumle_butunuyle_atilir():
    metin, silinen = pz.renk_temizle("The lights soften into a blurred, desaturated palette. Deep black.")
    assert metin == "Deep black." and silinen
    metin, _ = pz.renk_temizle("Fog rolls in, teal tones. Deep black.")
    assert metin == "Deep black."


def test_olumsuz_cumledeki_sifata_dokunulmaz():
    assert pz.renk_temizle("No teal haze over the water.") == ("No teal haze over the water.", [])


def test_eski_davranis_korunur():
    metin, silinen = pz.renk_temizle("The lantern sways with the ship, a teal and orange grade covers it. Deep black.")
    assert silinen == ["teal and orange"] and metin == "The lantern sways with the ship. Deep black."
    metin, silinen = pz.renk_temizle("A grainy texture over the frame. Deep black.")
    assert metin == "Deep black." and silinen


def test_inceleme_i4_ara_cumlecik_butunuyle_silinir():
    metin, silinen = pz.renk_temizle("Fog rolls in, grainy film texture, the man turns.")
    assert metin == "Fog rolls in, the man turns." and silinen


def test_inceleme_i4_ve_ile_baglanan_sifat_degismez():
    assert pz.renk_temizle("Her scarf, teal and wet, flutters in the wind.") == (
        "Her scarf, teal and wet, flutters in the wind.", [])
