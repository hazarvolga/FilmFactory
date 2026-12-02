"""Faz 3 / Task 5: Story-to-Motion salt-okunur oneri motoru testleri."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _kod_oneri


def test_plan_kod_onerileri_detects_templates_and_veri_tur():
    sl = {
        "shots": [
            {"id": "sh01", "engine": "h3", "purpose": "Acilis baslik karti"},
            {"id": "sh02", "engine": "h3", "purpose": "2010-2026 kronoloji ve zaman cizelgesi"},
            {"id": "sh03", "engine": "h3", "purpose": "Sirket gelirleri karsilastirma grafigi"},
            {"id": "sh04", "engine": "h3", "purpose": "Bina kat plani ve mimari kesit"},
            {"id": "sh05", "engine": "h3", "purpose": "Karakter koridorda yurur"},
            {"id": "sh06", "engine": "h3", "purpose": "Kapanis jenerik akisi"},
        ]
    }
    res = {o["shot_id"]: o for o in _kod_oneri.plan_kod_onerileri(sl)}
    assert res["sh01"]["onerilen_sablon"] == "baslik"
    assert res["sh02"]["onerilen_sablon"] == "veri" and res["sh02"]["onerilen_veri_tur"] == "zaman"
    assert res["sh03"]["onerilen_sablon"] == "veri" and res["sh03"]["onerilen_veri_tur"] == "bar"
    assert res["sh04"]["onerilen_sablon"] == "mimari"
    assert "sh05" not in res
    assert res["sh06"]["onerilen_sablon"] == "jenerik"
