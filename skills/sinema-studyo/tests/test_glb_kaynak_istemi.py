"""3B kaynak istemi: duman/bulut/sis/ay ayiklanir, ic mekan/guverte kesit olarak istenir, tas duvar dayatilmaz."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import gorsel  # noqa: E402


def test_glb_atmosfer_temizle_duman_bulut_ay_atar():
    galata = (
        "1670 Constantinople Galata district at night under silver full moon breaking through heavy storm clouds, "
        "stone Galata Tower silhouette, wet narrow cobblestone alleys, drifting sea mist"
    )
    temiz = gorsel._glb_atmosfer_temizle(galata).lower()
    assert "galata tower" in temiz and "cobblestone" in temiz
    for yasak in ("moon", "cloud", "mist", "midnight", "at night"):
        assert yasak not in temiz


def test_glb_studyo_istemi_ic_mekan_kesit_ve_tas_dayatmaz():
    tavlon = (
        "cramped dark smoky lower gun deck (tavlon) of a 17th-century wooden galleon lined with heavy "
        "cast-bronze cannons, wet oak beams, glowing slow-match fuses, swirling black gunpowder smoke"
    )
    p = gorsel._glb_studyo_istemi("mekan", tavlon).lower()
    assert "cutaway set section" in p
    assert "stonework" not in p
    assert "square base" not in p
    assert "gunpowder smoke" not in p and "slow-match" not in p


def test_glb_studyo_istemi_dis_mekan_temiz_mimari():
    dis = "1670 Constantinople Galata district at night under silver full moon breaking through heavy storm clouds, stone Galata Tower"
    p = gorsel._glb_studyo_istemi("mekan", dis).lower()
    assert "environment set model" in p
    assert "cutaway set section" not in p
    assert "storm clouds" not in p and "full moon" not in p
