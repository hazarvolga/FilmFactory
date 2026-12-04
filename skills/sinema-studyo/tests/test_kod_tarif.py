"""Sahne tarifi (S4) semasi, set birlesimi ve kamera varsayilanlari (_kod_tarif)."""
import copy
import json
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _kod_tarif  # noqa: E402

SAHTE_KOK = Path(__file__).resolve().parent / "fixtures" / "kod_runtime_kok"

S4_ORNEK = {
    "surum": 1, "katman": "3b", "set_id": "vadi", "sure_s": 4.0, "seed": 42,
    "atmosfer": {"ad": "kar_firtinasi", "yogunluk": 0.7, "ruzgar": [1.0, 0.0, 0.2]},
    "ozne": {"tur": "prosedurel", "ad": "heykel", "glb_id": None, "olcek": 1.0, "konum": [0, 0, 0]},
    "donusum": {"ad": "akan_malzeme", "baslangic_s": 0.5, "bitis_s": 3.5, "malzeme": "altin", "yon": "asagi",
                "parca_sayisi": 20000},
    "kamera": {"hareket": "push_in", "lens_mm": 50, "baslangic_mesafe": 6.0, "bitis_mesafe": 4.0,
               "yukselme_derece": 8.0, "dof": {"acik": True, "f_stop": 2.8, "odak_m": 4.5}, "rack_focus": None,
               "salinim": 0.0},
    "isik": {"anahtar_derece": [35, 40], "anahtar_guc": 1.0, "dolgu_orani": 0.3, "arka_isik": True},
    "stil": None, "zaman": {"baslangic_s": 0.0},
}


@pytest.fixture
def katalog(monkeypatch):
    monkeypatch.setenv("FF_KOD_RUNTIME_KOK", str(SAHTE_KOK))
    return _kod_tarif.katalog_yukle()


def _film(tmp_path):
    film = tmp_path / "film"
    (film / "03_previz").mkdir(parents=True)
    return film


def test_katalog_yukle_env_kokunden(katalog):
    assert katalog["surum"] == 1
    assert "kar_firtinasi" in katalog["atmosfer"]


def test_katalog_yukle_yoksa_acik_hata(tmp_path):
    with pytest.raises(FileNotFoundError):
        _kod_tarif.katalog_yukle(tmp_path)


def test_tarif_dogrula_gecerli_ornek_normalize_eder(katalog):
    tarif, hatalar = _kod_tarif.tarif_dogrula(copy.deepcopy(S4_ORNEK), katalog)
    assert hatalar == []
    assert tarif["atmosfer"]["ad"] == "kar_firtinasi"
    assert tarif["kamera"]["dof"]["f_stop"] == 2.8

    eksik, hatalar2 = _kod_tarif.tarif_dogrula({"atmosfer": {"ad": "sis"}}, katalog)
    assert hatalar2 == []
    assert eksik["surum"] == _kod_tarif.TARIF_SURUM
    assert eksik["atmosfer"]["yogunluk"] == 0.5
    assert eksik["kamera"]["hareket"] == "sabit"
    assert eksik["donusum"]["ad"] == "yok"
    assert eksik["isik"]["arka_isik"] is True
    assert eksik["zaman"] == {"baslangic_s": 0.0}


def test_tarif_dogrula_girdiyi_degistirmez(katalog):
    ham = {"atmosfer": {"ad": "sis"}}
    _kod_tarif.tarif_dogrula(ham, katalog)
    assert ham == {"atmosfer": {"ad": "sis"}}


def test_tarif_bilinmeyen_atmosfer_hata(katalog):
    ham = copy.deepcopy(S4_ORNEK)
    ham["atmosfer"]["ad"] = "duman"
    _, hatalar = _kod_tarif.tarif_dogrula(ham, katalog)
    assert len(hatalar) == 1
    assert "duman" in hatalar[0]
    for kimlik in ("sis", "kar_firtinasi", "uzay"):
        assert kimlik in hatalar[0]


def test_tarif_aralik_disi_lens_hata(katalog):
    ham = copy.deepcopy(S4_ORNEK)
    ham["kamera"]["lens_mm"] = 8
    tarif, hatalar = _kod_tarif.tarif_dogrula(ham, katalog)
    assert any("lens_mm" in h for h in hatalar)


@pytest.mark.parametrize("yol,deger", [
    (("kamera", "dof", "f_stop"), 0.5),
    (("kamera", "salinim"), 1.5),
    (("atmosfer", "yogunluk"), -0.1),
    (("donusum", "parca_sayisi"), 50),
    (("sure_s",), 61),
    (("seed",), -1),
    (("kamera", "lens_mm"), True),
])
def test_tarif_sinirlar_hata_verir(katalog, yol, deger):
    ham = copy.deepcopy(S4_ORNEK)
    hedef = ham
    for k in yol[:-1]:
        hedef = hedef[k]
    hedef[yol[-1]] = deger
    _, hatalar = _kod_tarif.tarif_dogrula(ham, katalog)
    assert hatalar, yol


def test_tarif_bilinmeyen_ust_alan_hata(katalog):
    _, hatalar = _kod_tarif.tarif_dogrula({"renk_tonu": "sepya"}, katalog)
    assert any("renk_tonu" in h for h in hatalar)


def test_tarif_donusum_gecikme_payi_varsayilan_bos_gecerli_deger_normalize(katalog):
    tarif, hatalar = _kod_tarif.tarif_dogrula(copy.deepcopy(S4_ORNEK), katalog)
    assert hatalar == []
    assert tarif["donusum"]["gecikme_payi"] is None  # None: efektin kendi varsayilani (JS 0.55)
    ham = copy.deepcopy(S4_ORNEK)
    ham["donusum"] = {**ham["donusum"], "ad": "parcaciga_dagilma", "yon": "yukari", "gecikme_payi": 0.3}
    tarif, hatalar = _kod_tarif.tarif_dogrula(ham, katalog)
    assert hatalar == []
    assert tarif["donusum"]["gecikme_payi"] == 0.3


@pytest.mark.parametrize("deger", [0.1, 0.95, "yavas", True])
def test_tarif_donusum_gecikme_payi_aralik_disi_hata(katalog, deger):
    ham = copy.deepcopy(S4_ORNEK)
    ham["donusum"] = {**ham["donusum"], "gecikme_payi": deger}
    _, hatalar = _kod_tarif.tarif_dogrula(ham, katalog)
    assert any("gecikme_payi" in h for h in hatalar)


def test_tarif_donusum_zaman_sirasi(katalog):
    ham = copy.deepcopy(S4_ORNEK)
    ham["donusum"]["baslangic_s"] = 3.0
    ham["donusum"]["bitis_s"] = 1.0
    _, hatalar = _kod_tarif.tarif_dogrula(ham, katalog)
    assert hatalar


def test_set_id_deseni_yol_kacisini_reddeder(tmp_path):
    film = _film(tmp_path)
    for kotu in ("../x", "A", "", "x/y", "a" * 33):
        with pytest.raises(ValueError):
            _kod_tarif.set_oku(film, kotu)
    with pytest.raises(ValueError):
        _kod_tarif.set_yaz(film, {"set_id": "../x"})


def test_set_yaz_ve_oku(tmp_path):
    film = _film(tmp_path)
    yol = _kod_tarif.set_yaz(film, {"set_id": "vadi", "katman": "3b", "atmosfer": {"ad": "kar_firtinasi"}})
    assert yol == film / "03_previz" / "kod" / "setler" / "vadi.json"
    veri = _kod_tarif.set_oku(film, "vadi")
    assert veri["set_id"] == "vadi"
    assert veri["surum"] == 1
    assert _kod_tarif.set_oku(film, "yok") is None


def test_birlesik_tarif_plan_kamerasi_seti_ezer_atmosferi_ezmez(tmp_path, katalog):
    film = _film(tmp_path)
    _kod_tarif.set_yaz(film, {
        "set_id": "vadi", "katman": "3b", "seed": 7,
        "atmosfer": {"ad": "kar_firtinasi", "yogunluk": 0.9},
        "kamera": {"hareket": "orbit"},
        "isik": {"anahtar_guc": 2.0},
    })
    shot = {"id": "sc01_sh01", "duration_s": 3.0, "kod_set": "vadi",
            "kod_tarif": {"atmosfer": {"ad": "sis"}, "kamera": {"hareket": "crane", "lens_mm": 35},
                          "isik": {"anahtar_guc": 0.5}}}
    tarif = _kod_tarif.birlesik_tarif(shot, film, katalog)
    assert tarif["atmosfer"]["ad"] == "kar_firtinasi"
    assert tarif["atmosfer"]["yogunluk"] == 0.9
    assert tarif["kamera"]["hareket"] == "crane"
    assert tarif["kamera"]["lens_mm"] == 35
    assert tarif["isik"]["anahtar_guc"] == 0.5
    assert tarif["seed"] == 7
    assert tarif["set_id"] == "vadi"
    assert tarif["sure_s"] == 3.0


def test_birlesik_tarif_setsiz_plan_kamerasiz_varsayilan(tmp_path, katalog):
    film = _film(tmp_path)
    shot = {"id": "p1", "duration_s": 2.0, "size": "wide", "move": "orbit", "kod_tarif": {"atmosfer": {"ad": "uzay"}}}
    tarif = _kod_tarif.birlesik_tarif(shot, film, katalog)
    assert tarif["atmosfer"]["ad"] == "uzay"
    assert tarif["kamera"]["hareket"] == "orbit"
    assert tarif["kamera"]["baslangic_mesafe"] == 10.0


def test_birlesik_tarif_gecersizse_valueerror(tmp_path, katalog):
    film = _film(tmp_path)
    shot = {"id": "p1", "kod_tarif": {"atmosfer": {"ad": "duman"}}}
    with pytest.raises(ValueError):
        _kod_tarif.birlesik_tarif(shot, film, katalog)


def test_kamera_varsayilan_blender_terimleriyle_ayni():
    import _blender_kamera
    shot = {"size": "medium", "angle": "high", "move": "slow push in"}
    k = _kod_tarif.kamera_varsayilan(shot, 96)
    bp = _blender_kamera.kamera_plani("medium", "high", "slow push in", 96)
    assert k["hareket"] == "push_in"
    assert k["baslangic_mesafe"] == bp["baslangic_mesafe"]
    assert k["bitis_mesafe"] == pytest.approx(bp["baslangic_mesafe"] * 0.8)
    assert k["yukselme_derece"] == bp["yukselme_derece"]


def test_kamera_varsayilan_el_kamerasi_salinimli():
    k = _kod_tarif.kamera_varsayilan({"move": "handheld"}, 24)
    assert k["hareket"] == "el_kamerasi"
    assert k["salinim"] > 0


def test_set_dogrula_serbest_modul_deseni(katalog):
    veri, hatalar = _kod_tarif.set_dogrula({"set_id": "vadi", "serbest_modul": "setler/vadi.mjs"}, katalog)
    assert hatalar == []
    assert veri["continuity"] == {"location": None, "objects": []}
    _, hatalar2 = _kod_tarif.set_dogrula({"set_id": "vadi", "serbest_modul": "../../x.mjs"}, katalog)
    assert hatalar2


def test_hata_metinlerinde_uzun_tire_yok(katalog):
    ham = copy.deepcopy(S4_ORNEK)
    ham["atmosfer"]["ad"] = "duman"
    ham["kamera"]["lens_mm"] = 8
    _, hatalar = _kod_tarif.tarif_dogrula(ham, katalog)
    assert all("—" not in h and "--" not in h for h in hatalar)
    json.dumps(hatalar, ensure_ascii=False)


def test_ruzgar_ve_yon_verilmezse_none_js_varsayilani_gecer(katalog):
    tarif, hatalar = _kod_tarif.tarif_dogrula({"atmosfer": {"ad": "sis"}, "donusum": {"ad": "akan_malzeme"}}, katalog)
    assert hatalar == []
    assert tarif["atmosfer"]["ruzgar"] is None
    assert tarif["donusum"]["yon"] is None


def test_ruzgar_siniri_calisma_zamaniyla_ayni(katalog):
    ham = copy.deepcopy(S4_ORNEK)
    ham["atmosfer"]["ruzgar"] = [5.0, 0.0, -5.0]
    assert _kod_tarif.tarif_dogrula(ham, katalog)[1] == []
    ham["atmosfer"]["ruzgar"] = [5.5, 0.0, 0.0]
    assert any("atmosfer.ruzgar" in h for h in _kod_tarif.tarif_dogrula(ham, katalog)[1])


def test_donusum_yonu_katalogdaki_seceneklerle_denetlenir():
    katalog = _kod_tarif.katalog_yukle(Path(__file__).resolve().parent.parent / "kod_runtime")
    ham = {"ozne": {"tur": "prosedurel", "ad": "heykel"}, "donusum": {"ad": "patlama_toplanma", "yon": "asagi"}}
    assert any("donusum.yon" in h for h in _kod_tarif.tarif_dogrula(ham, katalog)[1])
    ham["donusum"]["yon"] = "iceri"
    assert _kod_tarif.tarif_dogrula(ham, katalog)[1] == []
