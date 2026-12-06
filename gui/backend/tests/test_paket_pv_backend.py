"""PAKET PV Backend testleri (routes/oto.py, routes/storyboard.py, routes/pilot.py).

Tum testler yalniz gui/backend/tests gecici film kokunu (tmp_path) kullanir; canli Filmler/ okunmaz/yazilmaz.
"""
from __future__ import annotations

import json
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import oto as oto_route
from gui.backend.tests.film_root import NEW_FILM, ROOT

client = TestClient(app)


def test_pv2_backend_patch_shot_meta_h3e_donunce_bayat_blender_bayragini_temizler():
    """PATCH /shots/{id}/meta ile son blender plani h3'e donunce oto.json'daki bayat
    blender_cekim_bekliyor=True bayragi ve bayat uyari otomatik temizlenir."""
    film_dir = ROOT / NEW_FILM
    sl_path = film_dir / "03_previz" / "shotlist.json"
    oto_path = film_dir / "oto.json"
    orig_sl = sl_path.read_text(encoding="utf-8")
    orig_oto = oto_path.read_text(encoding="utf-8") if oto_path.exists() else None
    try:
        sl = json.loads(orig_sl)
        sl["shots"] = [{"id": "sc01_sh01", "engine": "blender", "duration_s": 5.0}]
        sl_path.write_text(json.dumps(sl), encoding="utf-8")
        oto_path.write_text(
            json.dumps(
                {
                    "durum": "duraklatildi",
                    "aktif_durak": 2,
                    "blender_cekim_bekliyor": True,
                    "uyarilar": ["Blender cekimi onay bekliyor: 1 plan, tahmini ~2.0 dk"],
                }
            ),
            encoding="utf-8",
        )

        r = client.patch(f"/api/projects/{NEW_FILM}/shots/sc01_sh01/meta", json={"engine": "h3"})
        assert r.status_code == 200
        oto_disk = json.loads(oto_path.read_text(encoding="utf-8"))
        assert "blender_cekim_bekliyor" not in oto_disk
        assert oto_disk["durum"] == "hazir"
        assert not any("Blender cekimi onay bekliyor" in u for u in oto_disk.get("uyarilar") or [])
    finally:
        sl_path.write_text(orig_sl, encoding="utf-8")
        if orig_oto is None:
            oto_path.unlink(missing_ok=True)
        else:
            oto_path.write_text(orig_oto, encoding="utf-8")


def test_pv2_backend_get_oto_status_bayat_blender_bayragini_temizler(monkeypatch):
    """GET /oto yaniti bekleyen Blender plani kalmadiysa bayat blender_cekim_bekliyor durumunu temizler."""
    film_dir = ROOT / NEW_FILM
    sl_path = film_dir / "03_previz" / "shotlist.json"
    oto_path = film_dir / "oto.json"
    orig_sl = sl_path.read_text(encoding="utf-8")
    orig_oto = oto_path.read_text(encoding="utf-8") if oto_path.exists() else None
    try:
        sl = json.loads(orig_sl)
        sl["shots"] = [{"id": "sc01_sh01", "engine": "h3", "duration_s": 5.0}]
        sl_path.write_text(json.dumps(sl), encoding="utf-8")
        oto_path.write_text(
            json.dumps(
                {
                    "durum": "duraklatildi",
                    "aktif_durak": 2,
                    "blender_cekim_bekliyor": True,
                    "uyarilar": ["Blender cekimi onay bekliyor: 1 plan"],
                }
            ),
            encoding="utf-8",
        )
        monkeypatch.setattr(oto_route._akis, "hesapla", lambda _f: {"simdi": "cekim", "adimlar": []})
        r = client.get(f"/api/projects/{NEW_FILM}/oto")
        assert r.status_code == 200
        obj = r.json()
        assert obj["durum"] != "duraklatildi"
        assert not any("Blender cekimi onay bekliyor" in u for u in obj.get("uyarilar") or [])
        oto_disk = json.loads(oto_path.read_text(encoding="utf-8"))
        assert "blender_cekim_bekliyor" not in oto_disk
    finally:
        sl_path.write_text(orig_sl, encoding="utf-8")
        if orig_oto is None:
            oto_path.unlink(missing_ok=True)
        else:
            oto_path.write_text(orig_oto, encoding="utf-8")


def test_pv2_backend_get_oto_status_h3_beklerken_durumu_hazir_yapmaz(monkeypatch):
    """GET /oto bayat blender bayragini temizlerken h3_bekleme_nedeni varsa ilk yanitta durumu hazir'a cevirmemeli."""
    film_dir = ROOT / NEW_FILM
    sl_path = film_dir / "03_previz" / "shotlist.json"
    oto_path = film_dir / "oto.json"
    orig_sl = sl_path.read_text(encoding="utf-8")
    orig_oto = oto_path.read_text(encoding="utf-8") if oto_path.exists() else None
    try:
        sl = json.loads(orig_sl)
        sl["shots"] = [{"id": "sc01_sh01", "engine": "h3", "duration_s": 5.0}]
        sl_path.write_text(json.dumps(sl), encoding="utf-8")
        oto_path.write_text(
            json.dumps(
                {
                    "durum": "duraklatildi",
                    "aktif_durak": 2,
                    "blender_cekim_bekliyor": True,
                    "h3_bekleme_nedeni": "H3 çekimi bekliyor: h3_lisans_kabul onaylanmadi",
                    "uyarilar": ["Blender cekimi onay bekliyor: 1 plan"],
                }
            ),
            encoding="utf-8",
        )
        monkeypatch.setattr(oto_route._akis, "hesapla", lambda _f: {"simdi": "cekim", "adimlar": []})
        r = client.get(f"/api/projects/{NEW_FILM}/oto")
        assert r.status_code == 200
        obj = r.json()
        assert obj["durum"] == "duraklatildi"
        assert not any("Blender cekimi onay bekliyor" in u for u in obj.get("uyarilar") or [])
        oto_disk = json.loads(oto_path.read_text(encoding="utf-8"))
        assert "blender_cekim_bekliyor" not in oto_disk
        assert oto_disk["durum"] == "duraklatildi"
    finally:
        sl_path.write_text(orig_sl, encoding="utf-8")
        if orig_oto is None:
            oto_path.unlink(missing_ok=True)
        else:
            oto_path.write_text(orig_oto, encoding="utf-8")


def test_pv5_backend_ensure_shot_scene_context_bagsiz_plana_alakasiz_nesne_sizdirmaz():
    """storyboard._ensure_shot_scene_context bagsiz planda continuity.json'daki alakasiz
    karakter/nesne/mekan tariflerini start_state icine kopyalamaz."""
    from gui.backend.routes import storyboard as sb_route

    film_dir = ROOT / NEW_FILM
    sl_path = film_dir / "03_previz" / "shotlist.json"
    cont_path = film_dir / "continuity.json"
    orig_sl = sl_path.read_text(encoding="utf-8")
    orig_cont = cont_path.read_text(encoding="utf-8") if cont_path.exists() else None
    try:
        cont_path.write_text(
            json.dumps(
                {
                    "characters": {"diyavol_pasa": {"description": "Imposing Ottoman captain in brocade kaftan"}},
                    "objects": {"bronze_cannon": {"description": "Heavy bronze naval cannon"}, "hourglass": {"description": "Brass hourglass"}},
                    "locations": {"galata_cityscape": {"description": "Wet Galata stone streets"}, "captain_cabin": {"description": "Oak captain cabin"}},
                    "time_of_day": {"deep_night": {"description": "Pitch black night"}},
                }
            ),
            encoding="utf-8",
        )
        sl_path.write_text(
            json.dumps(
                {
                    "shots": [
                        {
                            "id": "sc03_sh04",
                            "engine": "h3",
                            "size": "Wide shot",
                            "notes_tr": "Acik denizde karanlik dalgalar.",
                            "start_state": "",
                            "action": "",
                            "characters": [],
                            "location": "",
                            "time": "",
                            "props": [],
                        }
                    ]
                }
            ),
            encoding="utf-8",
        )
        sb_route._ensure_shot_scene_context(NEW_FILM, "sc03_sh04")
        sl_after = json.loads(sl_path.read_text(encoding="utf-8"))
        shot = sl_after["shots"][0]
        start_low = shot["start_state"].lower()
        assert "bronze naval cannon" not in start_low
        assert "brass hourglass" not in start_low
        assert "brocade kaftan" not in start_low
        assert "galata stone streets" not in start_low
    finally:
        sl_path.write_text(orig_sl, encoding="utf-8")
        if orig_cont is None:
            cont_path.unlink(missing_ok=True)
        else:
            cont_path.write_text(orig_cont, encoding="utf-8")


def test_pv6_backend_get_pilot_hata_ayrinti_alanini_doner():
    """GET /api/projects/{slug}/pilot yaniti pilot.json'daki hata_ayrinti ve zengin son_hata alanlarini tasir."""
    film_dir = ROOT / NEW_FILM
    pilot_path = film_dir / "pilot.json"
    orig = pilot_path.read_text(encoding="utf-8") if pilot_path.exists() else None
    try:
        pilot_path.write_text(
            json.dumps(
                {
                    "durum": "hata",
                    "adim": "sinopsis",
                    "son_hata": "Sinopsis: adım üretilemedi (MLX-Serve baglanti reddedildi)",
                    "hata_ayrinti": "MLX-Serve baglanti reddedildi",
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        r = client.get(f"/api/projects/{NEW_FILM}/pilot")
        assert r.status_code == 200
        p = r.json()["pilot"]
        assert p["son_hata"] == "Sinopsis: adım üretilemedi (MLX-Serve baglanti reddedildi)"
        assert p["hata_ayrinti"] == "MLX-Serve baglanti reddedildi"
    finally:
        if orig is None:
            pilot_path.unlink(missing_ok=True)
        else:
            pilot_path.write_text(orig, encoding="utf-8")


