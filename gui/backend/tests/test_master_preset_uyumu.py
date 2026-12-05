"""Arka ucun onerdigi her master preseti finish.py PRESETS icinde olmali (9:16 dahil)."""
import finish

from gui.backend.readers import _core


def test_arka_uc_onerdigi_her_master_preseti_finishte_var():
    onerilen = {v["master_preset"] for v in _core.ASPECT_SPECS.values()}
    assert "youtube_4k_9x16" in onerilen
    assert onerilen <= set(finish.PRESETS)
