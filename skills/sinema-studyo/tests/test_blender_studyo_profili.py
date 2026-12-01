"""Look DNA "notr, aydinlik studyo": sahne tek tek karanlik varsayilanlara degil Look DNA'ya uyar (yumusak isik, notr renk, acik zemin/fon).
Varsayilan (DNA'siz) ve gece davranisi degismez."""
import json

import _blender_sahne_kur as bsk

STUDYO_DNA = {
    "dp_lens_kilidi": {"odak_araligi_mm": [35, 50], "en_boy_orani": "16:9"},
    "isik_profili": {"ana_yon": "genis, yumusak, onden-yukaridan", "kontrast_duzeyi": "dusuk kontrast, aydinlik (high-key) studyo",
                     "sicaklik_tanim": "notr beyaz", "golge_sertligi": "cok yumusak", "pratik_kaynaklar": []},
}
GECE_DNA = {"isik_profili": {"sicaklik_tanim": "cold moonlight + warm lantern", "pratik_kaynaklar": ["oil lantern"]}}
COKU = {"locations": {"studio_space": {"description": "Simple, brightly lit studio setting with clean geometric shapes."}}}


def _film(tmp_path, dna=None):
    film = tmp_path / "f"
    (film / "01_bible").mkdir(parents=True)
    (film / "03_previz").mkdir(parents=True)
    (film / "continuity.json").write_text(json.dumps(COKU), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"fps": 24, "shots": [
        {"id": "sc01_sh01", "location": "studio_space", "duration_s": 5, "size": "Wide shot", "angle": "eye level", "move": "slow push in"}]}), encoding="utf-8")
    if dna is not None:
        (film / "01_bible" / "look_dna.json").write_text(json.dumps(dna), encoding="utf-8")
    return film


def test_aydinlik_studyo_dna_tanir_gece_ve_bos_dna_tanimaz():
    assert bsk.aydinlik_studyo_mu(STUDYO_DNA) is True
    assert bsk.aydinlik_studyo_mu({}) is False
    assert bsk.aydinlik_studyo_mu(GECE_DNA) is False
    karisik = {"isik_profili": {"kontrast_duzeyi": "aydinlik", "sicaklik_tanim": "gece mavisi"}}
    assert bsk.aydinlik_studyo_mu(karisik) is False                 # gece belirtisi varsa gece kazanir


def test_master_set_studyo_profilinde_yumusak_notr_isik_ve_acik_fon_kurar(tmp_path):
    spec = bsk.master_set_spec_kur(_film(tmp_path, STUDYO_DNA), "studio_space")
    assert spec["profil"] == "studyo_aydinlik" and spec["gece"] is False
    assert spec["hdri_path"] is None and spec["world"]["hdri_path"] is None
    assert min(spec["world"]["bg_color"]) >= 0.7 and 0.8 <= spec["world"]["strength"] <= 1.0   # acik, notr fon
    assert 0.35 <= spec["zemin_rgba"][0] <= 0.55                                            # acik ama beyaza kirpilmayan zemin (koyu arazi de degil)
    adlar = {i["name"] for i in spec["lights"]}
    assert "MasterKey_Sun" not in adlar and any(a.startswith("StudioKey") for a in adlar)  # sert gunes yok, yumusak isik kutusu
    for i in spec["lights"]:
        assert max(i["color"]) - min(i["color"]) <= 0.08                                    # notr renk
        assert i["type"] == "AREA" and i["size"] >= 4.0                                     # genis = yumusak golge
    assert sum(i["energy"] for i in spec["lights"]) >= 600


def test_plan_sahnesi_studyo_profili_acik_zemin_ve_notr_yumusak_plan_isigi(tmp_path):
    spec = bsk.plan_sahnesi_spec_kur(_film(tmp_path, STUDYO_DNA), "sc01_sh01")
    assert spec["profil"] == "studyo_aydinlik" and 0.35 <= spec["zemin_rgba"][0] <= 0.55
    assert min(spec["world"]["bg_color"]) >= 0.7
    sl = spec["shot_lights"][0]
    assert sl["type"] == "AREA" and sl["size"] >= 3.0 and max(sl["color"]) - min(sl["color"]) <= 0.08
    assert spec["render"]["width"] == 1344 and spec["render"]["height"] == 768          # 16:9


def test_dna_yokken_varsayilan_sahne_degismez(tmp_path):
    spec = bsk.master_set_spec_kur(_film(tmp_path, None), "studio_space")
    assert spec["profil"] == "standart" and spec["world"]["bg_color"] == [0.16, 0.22, 0.30]
    assert any(i["name"] == "MasterKey_Sun" for i in spec["lights"])
    assert spec.get("zemin_rgba") is None
    plan = bsk.plan_sahnesi_spec_kur(_film(tmp_path / "b", None), "sc01_sh01")
    assert plan["profil"] == "standart" and plan.get("zemin_rgba") is None


def test_gece_dna_gece_kalir_studyo_profili_uygulanmaz(tmp_path):
    film = _film(tmp_path, GECE_DNA)
    spec = bsk.master_set_spec_kur(film, "studio_space")
    assert spec["profil"] == "standart" and spec["gece"] is True


def test_studyo_plan_vurgu_isigi_zeminde_leke_birakmayacak_kadar_kisik():
    assert bsk._STUDYO_VURGU_W <= 80.0
