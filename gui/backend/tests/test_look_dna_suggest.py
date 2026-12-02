"""POST /projects/{slug}/look-dna/suggest: brief + continuity kaynaklarından Look DNA önerir, diske yazmaz."""
from __future__ import annotations

import json

import pytest
from fastapi import HTTPException

from gui.backend.routes import look_dna


def _sahte_gonder(alanlar: dict[str, str]):
    def gonder(_govde: dict) -> dict:
        return {"choices": [{"message": {"content": json.dumps(alanlar, ensure_ascii=False)}}]}
    return gonder


def test_suggest_look_dna_bos_projede_422(tmp_path):
    with pytest.raises(HTTPException) as exc:
        look_dna.suggest_look_dna(tmp_path, gonder=_sahte_gonder({}))
    assert exc.value.status_code == 422


def test_suggest_look_dna_brief_ve_continuityden_onerir_kaydetmez(tmp_path):
    (tmp_path / "00_brief").mkdir()
    (tmp_path / "00_brief" / "brief.md").write_text("# Brief\n- Ton: karanlik, gerilimli\n- Platform ve en-boy orani: Sinema 2.39:1\n", encoding="utf-8")
    (tmp_path / "continuity.json").write_text(json.dumps({"lighting_rules": "soldan soguk ay isigi"}), encoding="utf-8")

    yanit = {
        "referans_etiket": "barok_chiaroscuro",
        "kamera_mizaci": "sabit, nefes alan el kamerası",
        "kurgu_ritmi": "yavaş, uzun planlar",
        "alan_derinligi": "sığ, arka plan yumuşak",
        "en_boy_orani": "2.39:1",
        "kamera_hareket_siniri": "yalnız yavaş itme",
        "renk_notrlugu": "nötr, LUT yok",
        "ana_yon": "soldan yan ışık",
        "kontrast_duzeyi": "orta-yüksek",
        "sicaklik_tanim": "soğuk gölge, sıcak vurgu",
        "golge_sertligi": "yumuşak",
    }
    res = look_dna.suggest_look_dna(tmp_path, gonder=_sahte_gonder(yanit))
    assert res["dna"]["yonetmen_dili"]["referans_etiket"] == "barok_chiaroscuro"
    assert res["dna"]["yonetmen_dili"]["kamera_mizaci"] == "sabit, nefes alan el kamerası"
    assert res["dna"]["dp_lens_kilidi"]["en_boy_orani"] == "2.39:1"
    assert res["dna"]["isik_profili"]["ana_yon"] == "soldan yan ışık"
    assert not (tmp_path / "01_bible" / "look_dna.json").exists()
