"""DZ-3, DZ-4, DZ-11 GUI backend rota testleri."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from gui.backend import brief_draft, cast_ai, guards
from gui.backend.app import app
from gui.backend.routes import projects
from gui.backend.tests.film_root import ORDER_FILM, ROOT, SCRIPTS

sys.path.insert(0, str(SCRIPTS))
import _karakter_sayfa as ks  # noqa: E402

client = TestClient(app)


# ---------------------------------------------------------------- DZ-3
def test_dz3_continuity_draft_kilit_onerir_ve_mevcut_yonetmen_kilidini_ezmez(monkeypatch):
    film = ROOT / ORDER_FILM
    brief_p = film / "00_brief" / "brief.md"
    cont_p = film / "continuity.json"
    eski_brief = brief_p.read_text(encoding="utf-8")
    eski_cont = cont_p.read_text(encoding="utf-8")

    try:
        brief_p.write_text(
            "# Brief\n- Amaç: Karanlık sinematik fragman\n"
            "- Ton: Chiaroscuro ışık, gece sisi, mum ve fener ışığı, düşük anahtar\n",
            encoding="utf-8",
        )
        sablon_cont = {
            "capture_lock": "Shot on a large-format digital cinema camera, 35mm lens feel, natural motion blur, realistic natural light",
            "grade_lock": "neutral natural color, soft contrast, no stylized color grade",
            "characters": {}, "locations": {}, "objects": {}, "time_of_day": {},
        }
        cont_p.write_text(json.dumps(sablon_cont), encoding="utf-8")

        monkeypatch.setattr(
            projects,
            "draft_continuity",
            lambda b, s, anlatim="", kayitli="": {
                "oneri": {"characters": {}, "locations": {}, "objects": {}, "time_of_day": {}, "capture_lock": "", "grade_lock": ""},
                "uyarilar": [],
            },
        )
        monkeypatch.setattr(projects, "unload_model", lambda: None)
        monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)

        r1 = client.post(f"/api/projects/{ORDER_FILM}/continuity/draft")
        assert r1.status_code == 200
        oneri1 = r1.json()["oneri"]
        assert oneri1["capture_lock"] and "realistic natural light" not in oneri1["capture_lock"].lower()
        assert oneri1["grade_lock"] and "neutral natural color, soft contrast" not in oneri1["grade_lock"].lower()
        # continuity.json uzerine yazilmadi (yalniz oneri)
        assert json.loads(cont_p.read_text(encoding="utf-8"))["capture_lock"] == sablon_cont["capture_lock"]

        # Yonetmenin ozel kilidi varsa ASLA ezilmez!
        ozel_cont = {
            **sablon_cont,
            "capture_lock": "Director locked 40mm anamorphic",
            "grade_lock": "Director locked silver bleach look",
        }
        cont_p.write_text(json.dumps(ozel_cont), encoding="utf-8")
        r2 = client.post(f"/api/projects/{ORDER_FILM}/continuity/draft")
        assert r2.status_code == 200
        oneri2 = r2.json()["oneri"]
        assert oneri2["capture_lock"] == "Director locked 40mm anamorphic"
        assert oneri2["grade_lock"] == "Director locked silver bleach look"

        # brief_draft.suggest_locks yardimcisi da ayni kurala uyar.
        kilit = brief_draft.suggest_locks(brief_p.read_text(encoding="utf-8"), mevcut_continuity=ozel_cont)
        assert kilit["capture_lock"] == "Director locked 40mm anamorphic"
        assert "capture_lock" in kilit["korunan"]
    finally:
        brief_p.write_text(eski_brief, encoding="utf-8")
        cont_p.write_text(eski_cont, encoding="utf-8")


# ---------------------------------------------------------------- DZ-4
def test_dz4_cast_ai_mekan_cevirisi_yer_adi_ve_rihtim_niteligini_korur():
    def sahte_gonder(_govde):
        return {
            "choices": [{
                "message": {
                    "content": json.dumps({
                        "text": "Dry-docked wooden pier by the Sea of Marmara under foggy moonlight"
                    })
                }
            }]
        }

    out = cast_ai.translate(
        "Haliç kıyısında sisli dolunay altında ahşap tersane rıhtımı",
        "tr2en",
        kind="mekan",
        gonder=sahte_gonder,
    )
    assert "Sea of Marmara" not in out
    assert "dry-dock" not in out.lower()
    assert "Golden Horn" in out or "Halic" in out


# ---------------------------------------------------------------- DZ-11
def test_dz11_cast_ve_sheets_glb_var_ve_sessiz_yol_neden(tmp_path):
    film = ROOT / ORDER_FILM
    cont_p = film / "continuity.json"
    eski_cont = cont_p.read_text(encoding="utf-8")
    sayfa_kl = ks.sayfa_kok(film) / "ayse__sayfa__s42"
    sayfa_png = sayfa_kl.with_name(sayfa_kl.name + ".png")
    glb_yolu = film / "01_bible" / "referans" / "karakter" / "_glb" / "ayse.glb"

    try:
        # Once mevcut tum .glb olmadigindan emin ol.
        glb_yolu.unlink(missing_ok=True)
        cont = json.loads(eski_cont)
        cont["characters"] = {"ayse": {"tr": "Ayşe", "description": "a woman in a wool cloak"}}
        cont["objects"] = {}
        cont["locations"] = {}
        cont_p.write_text(json.dumps(cont), encoding="utf-8")

        r_cast = client.get(f"/api/projects/{ORDER_FILM}/cast")
        assert r_cast.status_code == 200
        assert r_cast.json()["glb_var"] is False

        # Eski gurultulu yol_neden tasiyan bir sayfa olustur -> sheets bunu temizleyip yol_neden_kod='glb_yok' donmeli.
        sayfa_kl.mkdir(parents=True, exist_ok=True)
        paneller = {}
        for p in ks.PANELLER:
            (sayfa_kl / f"{p}.png").write_bytes(b"\x89PNG\r\n\x1a\n")
            paneller[p] = {"dosya": f"{p}.png", "kaynak": "flux"}
        veri = ks.sayfa_json_kur(
            kimlik="ayse", tur="insan", seed=42, yol="flux",
            yol_neden="3B plan kurulamadi: ayse kartinin .glb dosyasi yok",
            tarif="a woman in a wool cloak", paneller=paneller, prop_kaynak="kostum",
        )
        (sayfa_kl / "sayfa.json").write_text(json.dumps(veri), encoding="utf-8")
        sayfa_png.write_bytes(b"\x89PNG\r\n\x1a\n")

        r_sheets = client.get(f"/api/projects/{ORDER_FILM}/cast/characters/ayse/sheets")
        assert r_sheets.status_code == 200
        sdata = r_sheets.json()
        assert sdata["glb_var"] is False
        assert len(sdata["sheets"]) == 1
        assert sdata["sheets"][0]["yol_neden_kod"] == "glb_yok"
        assert "3B plan kurulamadi" not in (sdata["sheets"][0]["yol_neden"] or "")

        # Bir .glb eklendiginde glb_var True olur.
        glb_yolu.parent.mkdir(parents=True, exist_ok=True)
        glb_yolu.write_bytes(b"glTF\x02\x00\x00\x00\x0c\x00\x00\x00")
        assert client.get(f"/api/projects/{ORDER_FILM}/cast").json()["glb_var"] is True
        assert client.get(f"/api/projects/{ORDER_FILM}/cast/characters/ayse/sheets").json()["glb_var"] is True
    finally:
        cont_p.write_text(eski_cont, encoding="utf-8")
        glb_yolu.unlink(missing_ok=True)
        sayfa_png.unlink(missing_ok=True)
        if sayfa_kl.exists():
            import shutil
            shutil.rmtree(sayfa_kl, ignore_errors=True)
