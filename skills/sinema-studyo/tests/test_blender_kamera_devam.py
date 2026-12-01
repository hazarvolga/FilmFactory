"""Blender planinda `chain_from` ("Onceki planin devami"): kamera onceki planin SON pozundan (lens, mesafe, eksen, yukseklik, hedef)
baslar, planin kendi hareketi korunur. chain_from yoksa kamera davranisi degismez."""
import json

import _blender_sahne_kur as bsk

DNA = {"dp_lens_kilidi": {"odak_araligi_mm": [24, 35, 50, 85]}}
P1 = {"id": "sc01_sh01", "size": "Wide shot", "angle": "eye level", "move": "slow push in on the object"}
P2 = {"id": "sc01_sh02", "size": "Medium shot", "angle": "eye level", "move": "slow arc around the object, side pass to the right"}


def _spec(shot, onceki=None):
    return bsk._kamera_anim_spec_kur(shot, DNA, "genis_arazi", fps=24, frame_end=120, onceki=onceki)


def test_chain_yoksa_kamera_degismez_ve_kesmede_atlama_vardir():
    assert _spec(P2) == _spec(P2, onceki=None)
    assert _spec(P2)["start_location"] != _spec(P1)["end_location"] and _spec(P2)["lens_mm"] != _spec(P1)["lens_mm"]


def test_devam_plani_onceki_planin_son_pozundan_baslar_hareketi_korur():
    s1 = _spec(P1)
    s2 = _spec(P2, onceki=s1)
    for k in ("lens_mm", "elev_deg", "target"):
        assert s2[k] == s1[k]
    assert s2["az_start_deg"] == s1["az_end_deg"] and s2["dist_start"] == s1["dist_end"]
    assert s2["z_offset_start"] == s1["z_offset_end"]
    assert s2["start_location"] == s1["end_location"]                      # kesme noktasinda kamera ayni yerde
    assert s2["move_type"] == "arc-right" and s2["az_end_deg"] == s2["az_start_deg"] + 36.0   # yay hareketi korundu
    assert s2["dist_end"] == s2["dist_start"]                                                # yayda mesafe sabit


def test_devam_plani_push_in_goreli_kalir_ve_zincir_uc_plana_uzar():
    p3 = {"id": "sc01_sh03", "size": "Close-up", "angle": "eye level", "move": "slow push in"}
    s2 = _spec(P2, onceki=_spec(P1))
    s3 = _spec(p3, onceki=s2)
    assert s3["start_location"] == s2["end_location"] and s3["dist_end"] < s3["dist_start"]


def test_plan_sahnesi_spec_chain_from_ile_onceki_plani_zincirler(tmp_path):
    film = tmp_path / "f"
    (film / "03_previz").mkdir(parents=True)
    (film / "continuity.json").write_text(json.dumps({"locations": {"studio_space": {"description": "studio"}}}), encoding="utf-8")
    p2 = {**P2, "location": "studio_space", "duration_s": 5, "chain_from": "sc01_sh01"}
    p1 = {**P1, "location": "studio_space", "duration_s": 5}
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"fps": 24, "shots": [p1, p2]}), encoding="utf-8")
    a = bsk.plan_sahnesi_spec_kur(film, "sc01_sh01")["camera"]
    b = bsk.plan_sahnesi_spec_kur(film, "sc01_sh02")["camera"]
    assert b["start_location"] == a["end_location"] and b["lens_mm"] == a["lens_mm"]
    assert b["devam_kaynak"] == "sc01_sh01" and "devam_kaynak" not in a


def test_chain_from_gecersiz_veya_dongusel_ise_sessizce_baslangica_duser(tmp_path):
    film = tmp_path / "f"
    (film / "03_previz").mkdir(parents=True)
    (film / "continuity.json").write_text(json.dumps({"locations": {"studio_space": {"description": "studio"}}}), encoding="utf-8")
    p1 = {**P1, "location": "studio_space", "duration_s": 5, "chain_from": "sc01_sh02"}
    p2 = {**P2, "location": "studio_space", "duration_s": 5, "chain_from": "sc01_sh01"}
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"fps": 24, "shots": [p1, p2]}), encoding="utf-8")
    cam = bsk.plan_sahnesi_spec_kur(film, "sc01_sh01")["camera"]      # onceki plan yok (kendisinden sonra): zincir yok sayilir
    assert "devam_kaynak" not in cam


def _film3(tmp_path, shots):
    film = tmp_path / "f3"
    (film / "03_previz").mkdir(parents=True)
    (film / "continuity.json").write_text(json.dumps({"locations": {"studio_space": {"description": "studio"},
                                                                    "dis_mekan": {"description": "open field"}}}), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"fps": 24, "shots": shots}), encoding="utf-8")
    return film


def _p(sid, mekan="studio_space", sure=5, **ek):
    return {"id": sid, "location": mekan, "duration_s": sure, "angle": "eye level", **ek}


def test_uc_planli_zincir_her_kesmede_ayni_pozdan_surer(tmp_path):
    film = _film3(tmp_path, [
        _p("a", size="Wide shot", move="slow push in"),
        _p("b", size="Medium shot", move="slow arc around the object, side pass to the right", chain_from="a", sure=3),
        _p("c", size="Close-up", move="slow push in", chain_from="b", sure=7)])
    a, b, c = (bsk.plan_sahnesi_spec_kur(film, k)["camera"] for k in "abc")
    assert b["start_location"] == a["end_location"] and c["start_location"] == b["end_location"]
    assert a["lens_mm"] == b["lens_mm"] == c["lens_mm"]
    assert c["devam_onceki"] == "hesap" and c["frame_end"] != b["frame_end"]       # her plan kendi suresiyle hesaplanir


def test_farkli_mekanda_zincir_kurulmaz_ve_uyari_verir(tmp_path):
    film = _film3(tmp_path, [_p("a", size="Wide shot", move="push in"),
                             _p("b", mekan="dis_mekan", size="Medium shot", move="arc right", chain_from="a")])
    ayri = bsk._kamera_anim_spec_kur(_p("b", mekan="dis_mekan", size="Medium shot", move="arc right"), {}, "genis_arazi", 24, 120)
    b = bsk.plan_sahnesi_spec_kur(film, "b")["camera"]
    assert "devam_kaynak" not in b and "farkli mekan" in b["devam_uyari"]
    assert b["start_location"] == ayri["start_location"]                              # plan kendi kamerasina doner


def test_onceki_plan_icin_cizilmis_sahne_kaydi_hesaptan_once_gelir(tmp_path):
    film = _film3(tmp_path, [_p("a", size="Wide shot", move="push in"),
                             _p("b", size="Medium shot", move="arc right", chain_from="a")])
    gercek = {"lens_mm": 35.0, "elev_deg": 9.0, "target": [0.0, 0.0, 1.2], "az_end_deg": 20.0, "dist_end": 6.0, "z_offset_end": 0.5}
    (film / "03_previz" / "blender").mkdir()
    (film / "03_previz" / "blender" / "a__scene_job.json").write_text(
        json.dumps({"location_id": "studio_space", "camera": gercek}), encoding="utf-8")
    b = bsk.plan_sahnesi_spec_kur(film, "b")["camera"]
    assert b["devam_onceki"] == "cizilmis_sahne" and b["lens_mm"] == 35.0 and b["dist_start"] == 6.0 and b["az_start_deg"] == 20.0


def test_eksik_veya_baska_mekanli_sahne_kaydi_hesaba_duser(tmp_path):
    film = _film3(tmp_path, [_p("a", size="Wide shot", move="push in"),
                             _p("b", size="Medium shot", move="arc right", chain_from="a")])
    (film / "03_previz" / "blender").mkdir()
    (film / "03_previz" / "blender" / "a__scene_job.json").write_text(
        json.dumps({"location_id": "dis_mekan", "camera": {"lens_mm": 85.0}}), encoding="utf-8")
    assert bsk.plan_sahnesi_spec_kur(film, "b")["camera"]["devam_onceki"] == "hesap"
