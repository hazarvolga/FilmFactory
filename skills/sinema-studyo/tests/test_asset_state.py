"""sinema-studyo _asset_state.py (sahne sirali varlik durumu ve mekansal yerlesim) birim testleri."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _asset_state  # noqa: E402
import _ortak  # noqa: E402


def _film_kur(tmp_path: Path, cont: dict | None = None) -> Path:
    film = tmp_path / "ornek-film"
    film.mkdir(parents=True, exist_ok=True)
    if cont is not None:
        _ortak.json_yaz(film / "continuity.json", cont)
    return film


# ---- aktif_durum_bul ----
def test_aktif_durum_bul_bos_veya_eksik_cont():
    assert _asset_state.aktif_durum_bul({}, "kaptan", 1) is None
    assert _asset_state.aktif_durum_bul({"asset_states": {}}, "kaptan", 1) is None
    assert _asset_state.aktif_durum_bul({"asset_states": {"kaptan": []}}, "kaptan", 1) is None
    assert _asset_state.aktif_durum_bul(None, "kaptan", 1) is None
    assert _asset_state.aktif_durum_bul({"asset_states": {"kaptan": []}}, "", 1) is None


def test_aktif_durum_bul_eski_duz_metin_asset_states_ile_cakismaz():
    cont = {"asset_states": {"storm_wet": "soaked wool coat dripping rainwater"}}
    assert _asset_state.aktif_durum_bul(cont, "storm_wet", 2) is None


def test_aktif_durum_bul_sahne_sirali_gecis_ve_kopya_guvenligi():
    cont = {
        "asset_states": {
            "kaptan": [
                {"sahne_no": 5, "durum": "yarali", "tarif_en": "bandaged left forearm, torn sleeve", "not_tr": "catisma sonrasi"},
                {"sahne_no": 2, "durum": "islak", "tarif_en": "rain-soaked wool coat", "not_tr": "firtina"},
            ]
        }
    }
    assert _asset_state.aktif_durum_bul(cont, "kaptan", 1) is None
    d2 = _asset_state.aktif_durum_bul(cont, "kaptan", 2)
    assert d2 is not None and d2["durum"] == "islak"
    d4 = _asset_state.aktif_durum_bul(cont, "kaptan", 4)
    assert d4 is not None and d4["durum"] == "islak"
    d5 = _asset_state.aktif_durum_bul(cont, "kaptan", 5)
    assert d5 is not None and d5["durum"] == "yarali"
    d9 = _asset_state.aktif_durum_bul(cont, "kaptan", 9)
    assert d9 is not None and d9["durum"] == "yarali"

    # Donen sozlugu degistirmek cont'u bozmamali
    d5["durum"] = "bozuldu"
    assert _asset_state.aktif_durum_bul(cont, "kaptan", 5)["durum"] == "yarali"


def test_aktif_durum_bul_gecersiz_sahne_no():
    cont = {"asset_states": {"kaptan": [{"sahne_no": 1, "durum": "temiz", "tarif_en": "clean coat", "not_tr": ""}]}}
    assert _asset_state.aktif_durum_bul(cont, "kaptan", None) is None
    assert _asset_state.aktif_durum_bul(cont, "kaptan", True) is None
    assert _asset_state.aktif_durum_bul(cont, "kaptan", "abc") is None


# ---- durum_ekle ----
def test_durum_ekle_olusturur_siralar_ve_mevcut_alanlari_korur(tmp_path):
    film = _film_kur(tmp_path, {
        "capture_lock": "35mm natural filmic",
        "characters": {"kaptan": "weathered sea captain"},
    })
    e5 = _asset_state.durum_ekle(film, "kaptan", 5, "yarali", "bandaged left hand", "catisma")
    e2 = _asset_state.durum_ekle(film, "kaptan", 2, "islak", "rain-soaked cloak", "yagmur")
    assert e5["sahne_no"] == 5 and e2["sahne_no"] == 2

    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    assert cont["capture_lock"] == "35mm natural filmic"
    assert cont["characters"]["kaptan"] == "weathered sea captain"
    assert [x["sahne_no"] for x in cont["asset_states"]["kaptan"]] == [2, 5]
    assert cont["asset_states"]["kaptan"][0]["not_tr"] == "yagmur"


def test_durum_ekle_ayni_sahnede_gunceller(tmp_path):
    film = _film_kur(tmp_path, {})
    _asset_state.durum_ekle(film, "fener", 3, "kirik", "cracked glass lantern")
    _asset_state.durum_ekle(film, "fener", 3, "sonuk", "shattered unlit brass lantern", "revize")

    cont = _ortak.json_oku(film / "continuity.json")
    assert len(cont["asset_states"]["fener"]) == 1
    assert cont["asset_states"]["fener"][0]["durum"] == "sonuk"
    assert cont["asset_states"]["fener"][0]["tarif_en"] == "shattered unlit brass lantern"


def test_durum_ekle_gecersiz_girdide_hata_verir(tmp_path):
    film = _film_kur(tmp_path, {})
    with pytest.raises(ValueError):
        _asset_state.durum_ekle(film, "", 1, "islak", "wet coat")
    with pytest.raises(ValueError):
        _asset_state.durum_ekle(film, "kaptan", -1, "islak", "wet coat")
    with pytest.raises(ValueError):
        _asset_state.durum_ekle(film, "kaptan", 1, "", "wet coat")
    with pytest.raises(ValueError):
        _asset_state.durum_ekle(film, "kaptan", 1, "islak", "   ")


# ---- durum_ozeti ----
def test_durum_ozeti_eski_filmde_yuzde_yuz_noop(tmp_path):
    film_yok = _film_kur(tmp_path / "a", cont=None)
    shot = {"id": "sc01_sh01", "scene": 1, "characters": ["kaptan"], "location": "kamara"}
    assert _asset_state.durum_ozeti(film_yok, shot) == ""

    film_eski = _film_kur(tmp_path / "b", cont={"characters": {"kaptan": "sea captain"}})
    assert _asset_state.durum_ozeti(film_eski, shot) == ""

    # scene alani yoksa da bos doner
    assert _asset_state.durum_ozeti(film_eski, {"id": "sc01_sh01", "characters": ["kaptan"]}) == ""


def test_durum_ozeti_karakter_nesne_ve_mekan_birlesimi(tmp_path):
    film = _film_kur(tmp_path, {})
    _asset_state.durum_ekle(film, "kaptan", 1, "kuru", "dry dark wool coat")
    _asset_state.durum_ekle(film, "kaptan", 3, "islak", "rain-soaked dark wool coat, wet hair")
    _asset_state.durum_ekle(film, "kilic", 3, "camurlu", "mud-streaked steel blade")
    _asset_state.durum_ekle(film, "guverte", 2, "firtinali", "slick wet timber deck planks")

    shot_s1 = {"id": "sc01_sh01", "scene": 1, "characters": ["kaptan"], "props": ["kilic"], "location": "guverte"}
    ozet_s1 = _asset_state.durum_ozeti(film, shot_s1)
    assert ozet_s1 == "dry dark wool coat"

    shot_s4 = {"id": "sc04_sh01", "scene": 4, "characters": ["kaptan"], "props": ["kilic"], "location": "guverte"}
    ozet_s4 = _asset_state.durum_ozeti(film, shot_s4)
    assert ozet_s4 == "rain-soaked dark wool coat, wet hair; mud-streaked steel blade; slick wet timber deck planks"


def test_durum_ozeti_verilen_cont_ile_diskten_okumadan_calisir():
    cont = {
        "asset_states": {
            "harita": [{"sahne_no": 2, "durum": "yanik", "tarif_en": "charred corner on parchment map.", "not_tr": ""}]
        }
    }
    shot = {"id": "sc02_sh01", "scene": 2, "objects": ["harita"]}
    assert _asset_state.durum_ozeti(None, shot, cont=cont) == "charred corner on parchment map"


# ---- spatial_layout_ozeti ----
def test_spatial_layout_ozeti_yokken_bos_doner():
    assert _asset_state.spatial_layout_ozeti({}, "kamara") == ""
    assert _asset_state.spatial_layout_ozeti({"spatial_layouts": {}}, "kamara") == ""
    assert _asset_state.spatial_layout_ozeti(None, "kamara") == ""
    assert _asset_state.spatial_layout_ozeti({"spatial_layouts": {"kamara": "door on right"}}, "") == ""


def test_spatial_layout_ozeti_duz_metin_liste_ve_sozluk_destegi():
    cont_str = {"spatial_layouts": {"kamara": "porthole window screen-left, oak door screen-right"}}
    assert _asset_state.spatial_layout_ozeti(cont_str, "kamara") == "porthole window screen-left, oak door screen-right"

    cont_dict = {
        "spatial_layouts": {
            "kamara": {
                "axis": "porthole window screen-left, chart table center, oak door screen-right",
                "camera_side": "camera stays south of the 180-degree line",
                "light_direction": "cold moonlight enters from screen-left",
                "not_tr": "Bu Turkce not Ingilizce kilide sizmamali",
            }
        }
    }
    ozet = _asset_state.spatial_layout_ozeti(cont_dict, "kamara")
    assert "porthole window screen-left" in ozet
    assert "180-degree line" in ozet
    assert "cold moonlight enters from screen-left" in ozet
    assert "Turkce" not in ozet

    cont_list = {"spatial_layouts": {"avlu": ["stone arch on left", "well in foreground right"]}}
    assert _asset_state.spatial_layout_ozeti(cont_list, "avlu") == "stone arch on left; well in foreground right"
