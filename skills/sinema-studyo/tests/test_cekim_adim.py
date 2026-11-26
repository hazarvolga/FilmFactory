"""sinema-studyo cekim adim on ayari testleri (cekim_kuyrugu.py --adim 4|6|8). Model calismaz."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import cekim_kuyrugu  # noqa: E402


def test_varsayilan_alti_adim_bugunku_bayraklari_verir():
    assert cekim_kuyrugu.adim_argv(6) == [
        "--steps", "6", "--sampling-method", "euler", "--sigmas", "hyperflow-h3-flash-6", "--cfg-scale", "1.0"]


@pytest.mark.parametrize("adim", [4, 8])
def test_adim_sayisi_ve_sigma_on_ayari_birlikte_degisir(adim):
    argv = cekim_kuyrugu.adim_argv(adim)
    assert argv[argv.index("--steps") + 1] == str(adim)
    assert argv[argv.index("--sigmas") + 1] == f"hyperflow-h3-flash-{adim}"


def test_alti_adimda_take_adi_eski_bicimde_kalir():
    assert cekim_kuyrugu.take_adi("sc01_sh01", "taslak", 42, "abc1234", 6) == "sc01_sh01__taslak__s42__pabc1234"


def test_farkli_adim_ayri_take_adi_verir_eski_take_ezilmez():
    alti = cekim_kuyrugu.take_adi("sc01_sh01", "taslak", 42, "abc1234", 6)
    sekiz = cekim_kuyrugu.take_adi("sc01_sh01", "taslak", 42, "abc1234", 8)
    assert sekiz == alti + "__a8"
    assert sekiz.split("__")[1] == "taslak"            # arsiv.py katmani ikinci parcadan okur


def test_dort_adim_yalniz_taslak_katmanda_serbest():
    assert cekim_kuyrugu.adim_sorunu(4, "taslak") == ""
    assert "taslak" in cekim_kuyrugu.adim_sorunu(4, "kilit")
    assert cekim_kuyrugu.adim_sorunu(4, "orta") != ""


@pytest.mark.parametrize("adim,katman", [(6, "taslak"), (6, "kilit"), (8, "kilit"), (8, "orta")])
def test_alti_ve_sekiz_adim_her_katmanda_serbest(adim, katman):
    assert cekim_kuyrugu.adim_sorunu(adim, katman) == ""


def test_olculmus_adim_yalniz_alti():
    assert cekim_kuyrugu.adim_olculdu(6) is True
    assert cekim_kuyrugu.adim_olculdu(4) is False and cekim_kuyrugu.adim_olculdu(8) is False
