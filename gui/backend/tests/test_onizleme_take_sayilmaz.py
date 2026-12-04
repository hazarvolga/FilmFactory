"""Blockout/onizleme render'lari (kapi=ONIZLEME) GUI take sayimina ve dailies'e girmez."""
from gui.backend.readers._core import _read_take_log_rows


def test_onizleme_satiri_take_sayilmaz(tmp_path):
    (tmp_path / "04_cekim").mkdir()
    (tmp_path / "04_cekim" / "take-log.csv").write_text(
        "zaman,shot,take,katman,kapi\n"
        "t,sc01_sh01,sc01_sh01__blender__1,blender,ONIZLEME\n"
        "t,sc01_sh01,sc01_sh01__taslak__s1,taslak,GECTI\n", encoding="utf-8")
    assert [r["take"] for r in _read_take_log_rows(tmp_path)] == ["sc01_sh01__taslak__s1"]
