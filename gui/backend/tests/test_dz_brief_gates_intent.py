"""DZ-8, DZ-9, DZ-13 GUI backend testleri."""
from __future__ import annotations

import json
import sys

from fastapi.testclient import TestClient

from gui.backend import approvals
from gui.backend.app import app
from gui.backend.readers import brief as brief_reader
from gui.backend.readers import read_storyboard
from gui.backend.tests.film_root import INTENT_FILM, NEW_FILM, ROOT, SCRIPTS

sys.path.insert(0, str(SCRIPTS))
import onay  # noqa: E402

client = TestClient(app)


# ---------------------------------------------------------------- DZ-8
def test_dz8_brief_h3_lisans_tam_metni_ve_yerel_yol_doner_kabul_degismez(monkeypatch, tmp_path):
    sl_p = ROOT / NEW_FILM / "03_previz" / "shotlist.json"
    eski_sl = sl_p.read_text(encoding="utf-8")
    try:
        sl = json.loads(eski_sl)
        sl["h3_lisans_kabul"] = False
        sl_p.write_text(json.dumps(sl), encoding="utf-8")

        r = client.get(f"/api/projects/{NEW_FILM}/brief")
        assert r.status_code == 200
        data = r.json()
        assert data["h3_license_path"]
        assert "MiniMax H3" in data["h3_license_text"]
        assert data["h3_lisans_kabul"] is False

        # Lisans dosyalari yoksa bos string doner, hata vermez ve h3_lisans_kabul degismez.
        monkeypatch.setattr(brief_reader, "_REPO_ROOT", tmp_path)
        r2 = client.get(f"/api/projects/{NEW_FILM}/brief")
        assert r2.status_code == 200
        d2 = r2.json()
        assert d2["h3_license_path"] == ""
        assert d2["h3_license_text"] == ""
        assert d2["h3_lisans_kabul"] is False
    finally:
        sl_p.write_text(eski_sl, encoding="utf-8")


# ---------------------------------------------------------------- DZ-9
def test_dz9_storyboard_kayitsiz_ve_otomatik_goz_denetimi_ayrimi():
    film = ROOT / NEW_FILM
    onay_p = film / "onaylar.json"
    sl_p = film / "03_previz" / "shotlist.json"
    gui_gates_p = film / "03_previz" / ".gui_gates.json"
    eski_onay = onay_p.read_text(encoding="utf-8") if onay_p.exists() else None
    eski_sl = sl_p.read_text(encoding="utf-8")
    eski_gui_gates = gui_gates_p.read_text(encoding="utf-8") if gui_gates_p.exists() else None
    kf = film / "03_previz" / "keyframes" / "sc01_sh01__dz9.png"
    kf.parent.mkdir(parents=True, exist_ok=True)
    kf.write_bytes(b"\x89PNG\r\n\x1a\nfake")

    try:
        sl = json.loads(eski_sl)
        sl["shots"][0]["keyframe"] = "03_previz/keyframes/sc01_sh01__dz9.png"
        sl_p.write_text(json.dumps(sl), encoding="utf-8")
        gui_gates_p.unlink(missing_ok=True)
        onay_p.write_text(json.dumps({"hat_surumu": "2.9.0", "onaylar": {}, "atlamalar": []}), encoding="utf-8")

        # 1. Kayitsiz: gates_kayitli False, gates hepsi False, gates_kaynak None
        sb0 = client.get(f"/api/projects/{NEW_FILM}/storyboard").json()
        s0 = next(s for s in sb0["shots"] if s["id"] == "sc01_sh01")
        assert s0["gates_kayitli"] is False
        assert s0["gates_kaynak"] is None
        assert s0["gates"] == {"bakis_yonu": False, "anatomi": False, "fizik": False}

        # 2. Pilot otomatik on-kayit: gates_kaynak == "otomatik", yonetmen onayi sayilmaz (gates False)!
        assert onay.ver_keyframe(film, "sc01_sh01", "ok", "ok", "ok", "oto", kaynak="otomatik") == ""
        sb1 = client.get(f"/api/projects/{NEW_FILM}/storyboard").json()
        s1 = next(s for s in sb1["shots"] if s["id"] == "sc01_sh01")
        assert s1["gates_kaynak"] == "otomatik"
        assert s1["gates"] == {"bakis_yonu": False, "anatomi": False, "fizik": False}

        # 3. Yonetmen onayi: gates_kaynak == "yonetmen", gates True!
        assert onay.ver_keyframe(film, "sc01_sh01", "ok", "ok", "ok", "yonetmen bakti", kaynak="yonetmen") == ""
        sb2 = client.get(f"/api/projects/{NEW_FILM}/storyboard").json()
        s2 = next(s for s in sb2["shots"] if s["id"] == "sc01_sh01")
        assert s2["gates_kaynak"] == "yonetmen"
        assert s2["gates_kayitli"] is True
        assert s2["gates"] == {"bakis_yonu": True, "anatomi": True, "fizik": True}
    finally:
        kf.unlink(missing_ok=True)
        sl_p.write_text(eski_sl, encoding="utf-8")
        if eski_gui_gates is None:
            gui_gates_p.unlink(missing_ok=True)
        else:
            gui_gates_p.write_text(eski_gui_gates, encoding="utf-8")
        if eski_onay is None:
            onay_p.unlink(missing_ok=True)
        else:
            onay_p.write_text(eski_onay, encoding="utf-8")


def test_dz9_apply_to_storyboard_kayitsiz_ve_otomatik_saf_kontrol():
    sb_oto = approvals.apply_to_storyboard(
        NEW_FILM,
        {"shots": [{"id": "sh1", "gates": {"bakis_yonu": True, "anatomi": True, "fizik": True}, "gates_kayitli": False}]},
        {"zorunlu": True, "keyframe": {"sh1": "ok"}, "kaynak": {"keyframe": {"sh1": "otomatik"}}},
    )
    sh = sb_oto["shots"][0]
    assert sh["gates_kaynak"] == "otomatik"
    assert sh["gates"] == {"bakis_yonu": False, "anatomi": False, "fizik": False}

    # Eski filmde (zorunlu=False) gates_kayitli=False iken gates asla True donmez.
    sb_eski = approvals.apply_to_storyboard(
        NEW_FILM,
        {"shots": [{"id": "sh1", "gates": {"bakis_yonu": True, "anatomi": True, "fizik": True}, "gates_kayitli": False}]},
        {"zorunlu": False, "keyframe": {}},
    )
    assert sb_eski["shots"][0]["gates"] == {"bakis_yonu": False, "anatomi": False, "fizik": False}


# ---------------------------------------------------------------- DZ-13
def test_dz13_intent_taslak_planda_niyet_kaynak_ve_neden_doner():
    film = ROOT / INTENT_FILM
    sl_p = film / "03_previz" / "shotlist.json"
    eski_sl = sl_p.read_text(encoding="utf-8")
    try:
        sl = json.loads(eski_sl)
        sl["shots"][1]["niyet"] = {
            **sl["shots"][1]["niyet"],
            "durum": "taslak",
            "kaynak": {"plan_turu": "taslak", "asil_an": "taslak", "baslangic": "taslak"},
            "taslak_neden": "MLX-Serve HTTP 503 nedeniyle taslak kullanıldı.",
        }
        sl_p.write_text(json.dumps(sl, ensure_ascii=False), encoding="utf-8")

        data = client.get(f"/api/projects/{INTENT_FILM}/intent").json()
        sh1 = next(s for s in data["shots"] if s["id"] == "sc01_sh01")
        sh2 = next(s for s in data["shots"] if s["id"] == "sc01_sh02")

        assert sh1["niyet_kaynak"] in ("model", "yonetmen")
        assert sh1["niyet_neden"] == ""
        assert sh2["niyet_kaynak"] == "taslak"
        assert sh2["niyet_neden"] == "MLX-Serve HTTP 503 nedeniyle taslak kullanıldı."
        assert sh2["niyet_hata"] == sh2["niyet_neden"]

        # taslak_neden yoksa varsayilan Turkce mesaj doner.
        sl["shots"][1]["niyet"].pop("taslak_neden", None)
        sl_p.write_text(json.dumps(sl, ensure_ascii=False), encoding="utf-8")
        data2 = client.get(f"/api/projects/{INTENT_FILM}/intent").json()
        sh2b = next(s for s in data2["shots"] if s["id"] == "sc01_sh02")
        assert sh2b["niyet_kaynak"] == "taslak"
        assert sh2b["niyet_neden"] == "Dil modeli niyet kartını yazamadı; otomatik taslak kullanıldı."
        assert sh2b["niyet_hata"] == sh2b["niyet_neden"]

        # Storyboard okuyucusu da ayni alanlari tasir.
        sb = read_storyboard(INTENT_FILM)
        sb2 = next(s for s in sb["shots"] if s["id"] == "sc01_sh02")
        assert sb2["niyet_kaynak"] == "taslak"
        assert sb2["niyet_neden"] == "Dil modeli niyet kartını yazamadı; otomatik taslak kullanıldı."
    finally:
        sl_p.write_text(eski_sl, encoding="utf-8")
