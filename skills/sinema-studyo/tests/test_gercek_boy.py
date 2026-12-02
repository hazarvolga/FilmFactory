"""Omurga A2b / K33: gercek boy tariften gelir ve Blender plan isine olcek olarak tasinir.

Kalyon denemesinde 50 m'lik kalyon GLB kendi olceginde (~2 m) ve yarisi suya batmis kondu; ayni varligin iki
GLB'si yan yana durdu. Bu testler saf Python tarafini olcer (Blender calismaz).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _blender_sahne_kur as bsk  # noqa: E402
import _gercek_boy  # noqa: E402

# ---------------------------------------------------------------- oneri


def test_tarifteki_acik_sayi_kazanir():
    r = _gercek_boy.oner({"tr": "38 metrelik üç direkli kalyon", "description": "galleon"})
    assert r == {"gercek_boy_m": 38.0, "boy_kaynagi": "tarif_sayi", "boy_guven": "yuksek"}


def test_ingilizce_metre_ve_ondalik_virgul():
    assert _gercek_boy.oner({"description": "a 4,5 m wooden rowboat"})["gercek_boy_m"] == 4.5
    assert _gercek_boy.oner({"description": "tower 25 meters tall"})["gercek_boy_m"] == 25.0


def test_top_sayisi_metre_sanilmaz_tip_tablosuna_duser():
    r = _gercek_boy.oner({"tr": "17. yüzyıl Osmanlı kalyonu AMAT: üç direkli, 58 toplu savaş gemisi",
                          "description": "Three-masted galleon, oak hull tarred, 58-gun warship"})
    assert r["boy_kaynagi"] == "tip_tablosu"
    assert 45 <= r["gercek_boy_m"] <= 55


def test_tip_tablosu_tipik_nesneler():
    beklenen = {"small wooden rowboat": 4.0, "adult man": 1.75, "old stone lighthouse": 25.0,
                "black horse": 2.4, "vintage car": 4.5, "tabby cat": 0.5}
    for tarif, boy in beklenen.items():
        r = _gercek_boy.oner({"description": tarif})
        assert r is not None and abs(r["gercek_boy_m"] - boy) <= boy * 0.25, (tarif, r)


def test_bilinmeyen_nesne_oneri_yok():
    assert _gercek_boy.oner({"description": "mysterious glowing artifact"}) is None


def test_yonetmen_kaydi_degismez():
    kayit = {"description": "galleon", "gercek_boy_m": 30, "boy_kaynagi": "yonetmen"}
    assert _gercek_boy.boy_coz(kayit)["gercek_boy_m"] == 30


def test_tasit_su_cekimi():
    assert _gercek_boy.su_cekimi_m({"description": "Three-masted galleon"}, 50.0) > 0
    assert _gercek_boy.su_cekimi_m({"description": "old stone lighthouse"}, 25.0) == 0.0


# ---------------------------------------------------------------- Blender plan isi

CONT = {
    "objects": {
        "amat_kalyonu": {"description": "Three-masted galleon, oak hull tarred, 58-gun warship",
                         "glb": "01_bible/referans/nesne/_glb/amat_kalyonu.glb"},
        "amat": {"description": "AMAT", "glb": "01_bible/referans/nesne/amat.glb"},
        "sandal": {"description": "small wooden rowboat"},
    },
    "locations": {"deniz": {"description": "stormy open sea"}},
}


def _film(tmp_path, props, characters=None):
    film = tmp_path / "film"
    (film / "01_bible" / "referans" / "nesne" / "_glb").mkdir(parents=True)
    (film / "03_previz").mkdir(parents=True)
    for rel in ("01_bible/referans/nesne/_glb/amat_kalyonu.glb", "01_bible/referans/nesne/amat.glb"):
        (film / rel).write_bytes(b"glTF")
    (film / "continuity.json").write_text(json.dumps(CONT), encoding="utf-8")
    shot = {"id": "sh01", "size": "Wide shot", "location": "deniz", "props": props, "characters": characters or []}
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"fps": 24, "shots": [shot]}), encoding="utf-8")
    return film


def test_ayni_varligin_iki_glbsi_tek_prop_olur(tmp_path):
    film = _film(tmp_path, ["amat_kalyonu", "amat"])
    props = bsk._prop_spec_kur(film, CONT, {"props": ["amat_kalyonu", "amat"]})
    assert [p["id"] for p in props] == ["amat_kalyonu"]


def test_prop_gercek_boy_ve_su_cekimi_tasir(tmp_path):
    film = _film(tmp_path, ["amat_kalyonu"])
    p = bsk._prop_spec_kur(film, CONT, {"props": ["amat_kalyonu"]})[0]
    assert 45 <= p["gercek_boy_m"] <= 55 and p["boy_kaynagi"] == "tip_tablosu"
    assert p["su_cekimi_m"] > 0


def test_proplar_boylarina_gore_aralikli_dizilir(tmp_path):
    film = _film(tmp_path, ["amat_kalyonu", "sandal"])
    a, b = bsk._prop_spec_kur(film, CONT, {"props": ["amat_kalyonu", "sandal"]})
    assert abs(a["location"][0] - b["location"][0]) >= (a["gercek_boy_m"] + b["gercek_boy_m"]) / 2


def test_buyuk_kahraman_nesne_kamerayi_olcekler(tmp_path):
    film = _film(tmp_path, ["amat_kalyonu"])
    cam = bsk.plan_sahnesi_spec_kur(film, "sh01")["camera"]
    assert cam["dist_start"] >= 40.0, "50 m kalyonu genis planda gorecek kadar uzak olmali"
    assert cam["target"][2] > 5.0
    assert cam["olcek_carpani"] > 1.0


def test_insanli_planda_kamera_insan_olceginde_kalir(tmp_path):
    film = _film(tmp_path, ["amat_kalyonu"], characters=["reis"])
    cont = json.loads((film / "continuity.json").read_text())
    cont["characters"] = {"reis": {"description": "sea captain", "tur": "insan"}}
    (film / "continuity.json").write_text(json.dumps(cont), encoding="utf-8")
    cam = bsk.plan_sahnesi_spec_kur(film, "sh01")["camera"]
    assert cam["dist_start"] <= 15.0 and cam.get("olcek_carpani", 1.0) == 1.0


# ---------------------------------------------------------------- bpy yerlesim matematigi (saf)

def test_glb_en_uzun_boyutu_gercek_boya_getirilir_ve_su_hattina_oturur():
    """GLB ~2 m uzun, merkezi orijinde (yarisi suyun altinda): 50 m'ye olceklenir, 4 m su cekimiyle oturur."""
    olcek, oteleme = bsk.glb_yerlesim_hesapla((-1.0, -0.3, -0.5), (1.0, 0.3, 0.5), 50.0, (10.0, 2.5, 0.0), 4.0)
    assert olcek == 25.0
    assert oteleme == (10.0, 2.5, -4.0 + 12.5)  # alt yuz z = -0.5*25 + oteleme_z = -4.0


def test_bos_bbox_olceklenmez():
    assert bsk.glb_yerlesim_hesapla((0, 0, 0), (0, 0, 0), 50.0, (0, 0, 0), 0.0) == (1.0, (0.0, 0.0, 0.0))


def test_kahraman_mesafesi_kadrajdan_genis_planda_gemi_kadrajin_yarisi():
    """Genis plan: 50 m gemi yatay gorus alaninin ~yarisini kaplar; yakin plan daha yakin, ama gemi icinde degil."""
    import math
    genis = bsk.kahraman_mesafesi("Wide shot", 24.0, 50.0)
    yatay = 2 * genis * math.tan(math.atan(18.0 / 24.0))
    assert 0.35 <= 50.0 / yatay <= 0.6
    yakin = bsk.kahraman_mesafesi("Close-up", 85.0, 50.0)
    assert 25.0 < yakin < genis
