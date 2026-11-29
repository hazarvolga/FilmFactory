"""Yalniz kod ile uretilen film: referans onizlemesi (AI video icin kimlik referansi) gerekmez (meridian-tower-bim, 29.11.2026:
pilot, hic AI plani olmayan filmde mekanin referans resmini uretmeye calisip 'mekan tarifi yok' hatasiyla durdu)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import oto  # noqa: E402
from test_oto import _seed_film  # noqa: E402


def _planli_film(tmp_path, motorlar):
    film = _seed_film(tmp_path)
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    sl["shots"] = [{"id": f"sc01_sh{i + 1:02d}", "engine": m, "kod_sablon": "sahne3d", "duration_s": 5, "location": "kule",
                    "purpose": f"Plan {i + 1}", "taslak": True, "action": "kule kurulur"} for i, m in enumerate(motorlar)]
    (film / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")
    (film / "continuity.json").write_text(json.dumps({"characters": {}, "locations": {"kule": {"glb": "x.glb"}}}), encoding="utf-8")
    return film


def _adim(film, ad):
    return next(a for a in oto.durum_hesapla(film)["adimlar"] if a["id"] == ad)


def test_yalniz_kod_planli_filmde_referans_adimi_tamam_sayilir(tmp_path):
    film = _planli_film(tmp_path, ["kod", "kod"])
    ref = _adim(film, "referanslar")
    assert ref["durum"] == "tamam"
    assert "AI plani yok" in ref["ozet"]


def test_bir_ai_plani_varsa_referans_adimi_bekler(tmp_path):
    film = _planli_film(tmp_path, ["kod", "h3"])
    ref = _adim(film, "referanslar")
    assert ref["durum"] == "bekliyor"
    assert "0/1 kimlik kilitli" in ref["ozet"]
