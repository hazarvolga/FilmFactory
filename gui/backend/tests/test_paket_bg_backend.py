"""PAKET BG arka uc testleri:
- POST /api/projects/{slug}/story/bind-characters: mevcut sozlesmeyi bozmadan 4-gruplu shotlist baglamasi
- cast_ai.structure_character -> skill _karakter_yapilandir.yapilandir ortak cekirdek delegasyonu.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from gui.backend import cast_ai
from gui.backend.app import app
from gui.backend.tests.film_root import LEGACY_FILM, ROOT

client = TestClient(app)


def test_bind_characters_route_triggers_4_group_shot_binding(monkeypatch):
    film = ROOT / LEGACY_FILM
    (film / "02_senaryo").mkdir(parents=True, exist_ok=True)
    (film / "03_previz").mkdir(parents=True, exist_ok=True)

    cont_p = film / "continuity.json"
    sen_p = film / "02_senaryo" / "senaryo.json"
    sl_p = film / "03_previz" / "shotlist.json"
    onceki = {p: (p.read_text(encoding="utf-8") if p.exists() else None) for p in (cont_p, sen_p, sl_p)}

    try:
        cont_p.write_text(json.dumps({
            "characters": {"deli_marangoz": {"description": "aging carpenter", "tr": "Deli Marangoz", "tur": "insan"}},
            "locations": {"galata_cityscape": {"description": "Galata stone streets", "tr": "Galata sokakları"}},
            "time_of_day": {"silver_full_moonlight": {"description": "full moonlight", "tr": "dolunay"}},
            "objects": {"brass_hourglass": {"description": "brass hourglass with golden sand", "tr": "pirinç kum saati"}},
        }, ensure_ascii=False), encoding="utf-8")
        sen_p.write_text(json.dumps({
            "sahneler": [{"id": "s01", "no": 1, "baslik": "Acilis", "ozet": "Deli Marangoz Galata'da yurur.", "karakterler": []}],
        }, ensure_ascii=False), encoding="utf-8")
        sl_p.write_text(json.dumps({
            "aspect": "16:9",
            "shots": [
                {
                    "id": "sc01_sh01",
                    "kaynak_satir": "1. sc01_sh01 · Galata üzerinde dolunay altında Deli Marangoz pirinç kum saatini tutar.",
                    "characters": [], "location": "", "time": "", "props": [],
                },
                {
                    "id": "sc01_sh02",
                    "kaynak_satir": "2. sc01_sh02 · Karanlık sessiz dalga.",
                    "characters": [], "location": "", "time": "", "props": [],
                },
            ],
        }, ensure_ascii=False), encoding="utf-8")

        r = client.post(f"/api/projects/{LEGACY_FILM}/story/bind-characters", json={"yaz": True})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["yazildi"] is True
        assert d["oneri"] == {"s01": ["deli_marangoz"]}
        assert d["plan_yazildi"] is True
        assert "sc01_sh01" in d["plan_guncellenen"]
        assert "sc01_sh02" in d["bagsiz_planlar"]

        sl_son = json.loads(sl_p.read_text(encoding="utf-8"))
        sh1 = sl_son["shots"][0]
        assert sh1["characters"] == ["deli_marangoz"]
        assert sh1["location"] == "galata_cityscape"
        assert sh1["time"] == "silver_full_moonlight"
        assert sh1["props"] == ["brass_hourglass"]
    finally:
        for p, val in onceki.items():
            if val is None:
                p.unlink(missing_ok=True)
            else:
                p.write_text(val, encoding="utf-8")


def test_cast_ai_shares_core_with_skill_karakter_yapilandir():
    scripts_dir = str(Path(__file__).resolve().parents[3] / "skills" / "sinema-studyo" / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import _karakter_yapilandir as ky

    assert cast_ai.KARAKTER_YAPILANDIR_SEMA is ky.KARAKTER_YAPILANDIR_SEMA
    assert cast_ai.KARAKTER_YAPILANDIR_SISTEM is ky.KARAKTER_YAPILANDIR_SISTEM
