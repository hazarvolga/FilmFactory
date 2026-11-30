"""Phase 2 (P0) GUI backend & media pipeline wiring tests:
- POST /api/projects/{slug}/story/promote-suggestions
- GET  /api/projects/{slug}/story/coverage-map (?yaz=false|true)
- Asset state & spatial layout injection in cekim_kuyrugu, blender_kopru, gorsel
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.tests.film_root import LEGACY_FILM, ROOT

SCRIPTS = Path(__file__).resolve().parents[3] / "skills" / "sinema-studyo" / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import blender_kopru
import cekim_kuyrugu
import gorsel

client = TestClient(app)
BASE = f"/api/projects/{LEGACY_FILM}/story"
FILM = ROOT / LEGACY_FILM


@pytest.fixture()
def restore_film_state():
    """Backup and restore continuity.json, senaryo.json, shotlist.json and clean Phase 2 artifacts."""
    cont_p = FILM / "continuity.json"
    sen_p = FILM / "02_senaryo" / "senaryo.json"
    sl_p = FILM / "03_previz" / "shotlist.json"
    cov_p = FILM / "03_previz" / "coverage_map.json"
    def _baks():
        return [*FILM.glob("continuity.json.v1.bak"), *FILM.glob("continuity.json.*.v1.bak")]

    orig_cont = cont_p.read_text(encoding="utf-8") if cont_p.exists() else None
    orig_sen = sen_p.read_text(encoding="utf-8") if sen_p.exists() else None
    orig_sl = sl_p.read_text(encoding="utf-8") if sl_p.exists() else None

    cov_p.unlink(missing_ok=True)
    for b in _baks():
        b.unlink(missing_ok=True)
    yield
    if orig_cont is not None:
        cont_p.write_text(orig_cont, encoding="utf-8")
    if orig_sen is not None:
        sen_p.write_text(orig_sen, encoding="utf-8")
    else:
        sen_p.unlink(missing_ok=True)
    if orig_sl is not None:
        sl_p.write_text(orig_sl, encoding="utf-8")
    cov_p.unlink(missing_ok=True)
    for b in _baks():
        b.unlink(missing_ok=True)


def test_promote_suggestions_endpoint_all_and_preserves_phase2_fields(restore_film_state):
    cont_p = FILM / "continuity.json"
    sen_p = FILM / "02_senaryo" / "senaryo.json"
    sen_p.parent.mkdir(parents=True, exist_ok=True)

    cont = json.loads(cont_p.read_text(encoding="utf-8"))
    cont["asset_states"] = {
        "kaptan": [{"sahne_no": 2, "durum": "islak", "tarif_en": "rain-soaked wool coat", "not_tr": "firtina"}]
    }
    cont["spatial_layouts"] = {
        "halic_limani": "stone quay on frame left, open water on frame right"
    }
    cont_p.write_text(json.dumps(cont, ensure_ascii=False, indent=2), encoding="utf-8")

    sen_p.write_text(
        json.dumps(
            {
                "film": LEGACY_FILM,
                "sahneler": [
                    {
                        "no": 1,
                        "baslik": "Acik Deniz",
                        "serbest_beyan": {
                            "mekan": "acik_deniz",
                            "saat": "firtinali_gece",
                            "karakterler": [],
                            "nesneler": ["pusula_kutusu"],
                        },
                    }
                ],
                "yeni_oneriler": [
                    {"tur": "mekan", "ad": "acik_deniz", "tarif": "Dark open sea in storm"},
                    {"tur": "nesne", "ad": "pusula_kutusu", "tarif": "Brass maritime compass box"},
                ],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    resp = client.post(f"{BASE}/promote-suggestions", json={"tumu": True})
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["yazildi"] is True
    assert len(data["eklenen"]) >= 2
    assert list(FILM.glob("continuity.json.*.v1.bak"))

    updated = json.loads(cont_p.read_text(encoding="utf-8"))
    assert "acik_deniz" in updated.get("locations", {})
    assert "pusula_kutusu" in updated.get("objects", {})
    assert updated.get("asset_states") == cont["asset_states"]
    assert updated.get("spatial_layouts") == cont["spatial_layouts"]


def test_promote_suggestions_selective_and_empty_noop(restore_film_state):
    cont_p = FILM / "continuity.json"
    sen_p = FILM / "02_senaryo" / "senaryo.json"
    sen_p.parent.mkdir(parents=True, exist_ok=True)
    sen_p.write_text(
        json.dumps(
            {
                "film": LEGACY_FILM,
                "sahneler": [],
                "yeni_oneriler": [
                    {"tur": "mekan", "ad": "fener_kulesi", "tarif": "Stone lighthouse cliff"},
                    {"tur": "mekan", "ad": "tersane_ic", "tarif": "Wooden shipyard interior"},
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    noop = client.post(f"{BASE}/promote-suggestions", json={"adlar": [], "tumu": False})
    assert noop.status_code == 200
    assert noop.json()["yazildi"] is False and noop.json()["eklenen"] == []

    sel = client.post(f"{BASE}/promote-suggestions", json={"adlar": ["fener_kulesi"], "tumu": False})
    assert sel.status_code == 200, sel.text
    updated = json.loads(cont_p.read_text(encoding="utf-8"))
    assert "fener_kulesi" in updated.get("locations", {})
    assert "tersane_ic" not in updated.get("locations", {})


def _two_suggestions(sen_p):
    sen_p.parent.mkdir(parents=True, exist_ok=True)
    sen_p.write_text(
        json.dumps(
            {
                "film": LEGACY_FILM,
                "sahneler": [],
                "yeni_oneriler": [
                    {"tur": "mekan", "ad": "fener_kulesi", "tarif": "Stone lighthouse cliff"},
                    {"tur": "mekan", "ad": "tersane_ic", "tarif": "Wooden shipyard interior"},
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )


def test_promote_empty_body_promotes_nothing(restore_film_state):
    cont_p = FILM / "continuity.json"
    _two_suggestions(FILM / "02_senaryo" / "senaryo.json")
    before = cont_p.read_text(encoding="utf-8")
    resp = client.post(f"{BASE}/promote-suggestions", json={})
    assert resp.status_code == 200, resp.text
    assert resp.json()["yazildi"] is False and resp.json()["eklenen"] == []
    assert cont_p.read_text(encoding="utf-8") == before
    assert not list(FILM.glob("continuity.json.*.v1.bak"))


def test_promote_selected_ids_only_those(restore_film_state):
    cont_p = FILM / "continuity.json"
    _two_suggestions(FILM / "02_senaryo" / "senaryo.json")
    resp = client.post(f"{BASE}/promote-suggestions", json={"ids": ["tersane_ic"]})
    assert resp.status_code == 200, resp.text
    updated = json.loads(cont_p.read_text(encoding="utf-8"))
    assert "tersane_ic" in updated.get("locations", {})
    assert "fener_kulesi" not in updated.get("locations", {})


def test_two_promotions_keep_first_backup(restore_film_state):
    _two_suggestions(FILM / "02_senaryo" / "senaryo.json")
    r1 = client.post(f"{BASE}/promote-suggestions", json={"adlar": ["fener_kulesi"]})
    assert r1.status_code == 200, r1.text
    baks1 = sorted(FILM.glob("continuity.json.*.v1.bak"))
    assert len(baks1) == 1
    first_content = baks1[0].read_text(encoding="utf-8")
    r2 = client.post(f"{BASE}/promote-suggestions", json={"adlar": ["tersane_ic"]})
    assert r2.status_code == 200, r2.text
    baks2 = sorted(FILM.glob("continuity.json.*.v1.bak"))
    assert len(baks2) == 2
    assert baks1[0] in baks2 and baks1[0].read_text(encoding="utf-8") == first_content


def test_coverage_map_endpoint_readonly_and_persist(restore_film_state):
    sen_p = FILM / "02_senaryo" / "senaryo.json"
    sl_p = FILM / "03_previz" / "shotlist.json"
    cov_p = FILM / "03_previz" / "coverage_map.json"
    sen_p.parent.mkdir(parents=True, exist_ok=True)
    sl_p.parent.mkdir(parents=True, exist_ok=True)

    sen_p.write_text(
        json.dumps(
            {
                "film": LEGACY_FILM,
                "sahneler": [
                    {
                        "no": 1,
                        "id": "s01",
                        "baslik": "Liman",
                        "olay": "Kaptan rihtima iner. Fener yanar.",
                        "replik": [{"kim": "kaptan", "soz": "Yelken acin!"}],
                    }
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    sl_p.write_text(
        json.dumps(
            {
                "film": LEGACY_FILM,
                "shots": [
                    {"id": "sc01_sh01", "scene": 1, "beat": "s01_b01", "coverage": "master"},
                    {"id": "sc01_sh02", "scene": 1, "beat": "s01_b03", "coverage": "close-up"},
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    r_read = client.get(f"{BASE}/coverage-map")
    assert r_read.status_code == 200, r_read.text
    d_read = r_read.json()
    assert d_read["toplam_beat"] == 3
    assert d_read["ortulu_beat"] == 2
    assert d_read["eksik_beat_sayisi"] == 1
    assert not cov_p.exists()

    # GET stays read-only even with legacy ?yaz=true
    assert client.get(f"{BASE}/coverage-map", params={"yaz": "true"}).status_code == 200
    assert not cov_p.exists()

    r_write = client.post(f"{BASE}/coverage-map")
    assert r_write.status_code == 200, r_write.text
    d_write = r_write.json()
    assert d_write["toplam_beat"] == 3 and d_write["ortulu_beat"] == 2
    assert cov_p.exists()
    persisted = json.loads(cov_p.read_text(encoding="utf-8"))
    assert persisted["toplam_beat"] == 3 and persisted["eksik_beat_sayisi"] == 1


def test_media_pipeline_asset_state_and_spatial_layout_injection():
    shot = {
        "id": "sc02_sh01",
        "scene": 2,
        "size": "Medium shot",
        "angle": "Eye level",
        "location": "deck",
        "characters": ["kaptan"],
        "props": ["fener"],
        "action": "Captain steadies the lantern on deck",
        "start_state": "Captain holding the brass lantern",
    }
    cont_legacy = {
        "locations": {"deck": {"description": "weathered oak ship deck"}},
        "characters": {"kaptan": {"description": "bearded Ottoman sea captain"}},
        "objects": {"fener": {"description": "brass oil lantern"}},
    }
    cont_v2 = {
        **cont_legacy,
        "asset_states": {
            "kaptan": [{"sahne_no": 2, "durum": "islak", "tarif_en": "drenched coat dripping seawater", "not_tr": ""}],
            "fener": [{"sahne_no": 1, "durum": "catlak", "tarif_en": "cracked lantern glass", "not_tr": ""}],
        },
        "spatial_layouts": {
            "deck": "main mast center-left, helm wheel frame right, open dark horizon behind",
        },
    }

    # 1. cekim_kuyrugu.prompt_kur
    p_leg = cekim_kuyrugu.prompt_kur(shot, cont_legacy)
    p_v2 = cekim_kuyrugu.prompt_kur(shot, cont_v2)
    assert "drenched coat dripping seawater" not in p_leg.lower()
    assert "drenched coat dripping seawater" in p_v2.lower()
    assert "cracked lantern glass" in p_v2
    assert "main mast center-left, helm wheel frame right" in p_v2

    # 2. blender_kopru._boyama_talimati
    b_leg = blender_kopru._boyama_talimati(shot, cont_legacy)
    b_v2 = blender_kopru._boyama_talimati(shot, cont_v2)
    assert "drenched coat dripping seawater" not in b_leg
    assert "Asset state: drenched coat dripping seawater; cracked lantern glass." in b_v2
    assert "Spatial layout: main mast center-left, helm wheel frame right, open dark horizon behind." in b_v2

    # 3. gorsel.kare_sahnesi
    g_leg = gorsel.kare_sahnesi(shot, "baslangic", cont_legacy)
    g_v2 = gorsel.kare_sahnesi(shot, "baslangic", cont_v2)
    assert "drenched coat dripping seawater" not in g_leg
    assert "drenched coat dripping seawater" in g_v2
    assert "main mast center-left, helm wheel frame right" in g_v2
