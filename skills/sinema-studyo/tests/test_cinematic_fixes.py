"""Kalici sinematik duzeltmeler: bitis karesi aci kilidi, insansiz H3 istem temizligi, xfade/dissolve kurgu gecisi."""
import argparse
import json

import cekim_kuyrugu
import gorsel
import kurgu_cikar
import oto


def test_gorsel_bitis_karesi_acilis_karesini_ilk_referans_alir(tmp_path, monkeypatch):
    film = tmp_path / "kalyon"
    (film / "00_brief").mkdir(parents=True)
    (film / "03_previz" / "keyframes").mkdir(parents=True)
    (film / "00_brief" / "brief.md").write_text("Yasaklar: insan yok\n", encoding="utf-8")
    start_kf = film / "03_previz" / "keyframes" / "sc01_sh02__ref__s42.png"
    start_kf.write_bytes(b"png-start")
    obj_ref = film / "03_previz" / "galleon.png"
    obj_ref.write_bytes(b"png-obj")

    (film / "continuity.json").write_text(json.dumps({
        "objects": {"galleon": {"desc": "Ottoman galleon", "ref": "03_previz/galleon.png"}},
        "locations": {"sea": {"desc": "Stormy sea"}},
    }), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({
        "shots": [{
            "id": "sc01_sh02",
            "location": "sea",
            "props": ["galleon"],
            "keyframe": "03_previz/keyframes/sc01_sh02__ref__s42.png",
            "end_prompt": "galleon plunges through a massive cresting wave",
        }],
    }), encoding="utf-8")

    yakalanan = {}

    def sahte_kare_uret(a, out, sahne, seed, refs_tuple, boyut_tuple, **kwargs):
        refler, adlar, *_ = refs_tuple
        yakalanan["refler"] = list(refler)
        yakalanan["adlar"] = list(adlar)

    monkeypatch.setattr(gorsel, "_kare_uret", sahte_kare_uret)
    args = argparse.Namespace(
        film=str(film), shot="sc01_sh02", mod="referans", hangi="bitis",
        aday=1, seed=42, zorla=False,
    )
    gorsel.k_kare(args)

    assert yakalanan["refler"][0] == start_kf
    assert "image 1" in yakalanan["adlar"][0]
    assert "camera angle" in yakalanan["adlar"][0]
    assert any("image 2" in a for a in yakalanan["adlar"][1:])


def test_cekim_kuyrugu_insansiz_planda_bakis_yonu_ve_yok_sizdirmaz():
    cont = {
        "locations": {"sea": {"desc": "dark stormy open sea"}},
        "gorsel_kurallar": {
            "bakis_yonu": "Characters always face the storm in every shot.",
            "anatomi": "Yok.",
            "fizik": "Realistic ocean spray and wood buoyancy.",
        },
    }
    shot = {
        "id": "sc01_sh01",
        "location": "sea",
        "size": "wide shot",
        "action": "Ottoman galleon rises over a massive wave.",
    }
    istem = cekim_kuyrugu.prompt_kur(shot, cont)
    assert "Characters always face" not in istem
    assert "Yok." not in istem
    assert "Realistic ocean spray" in istem


def test_kurgu_cikar_dissolve_xfade_ve_duz_concat_uyumlulugu(tmp_path):
    v1, v2 = tmp_path / "a.mp4", tmp_path / "b.mp4"
    olaylar_duz = [
        {"yol": v1, "giris": 0, "cikis": 48, "meta": {"ses": True}},
        {"yol": v2, "giris": 0, "cikis": 48, "meta": {"ses": True}},
    ]
    cmd_duz = kurgu_cikar.rough_cmd(tmp_path / "out1.mp4", 24, (1920, 1080), olaylar_duz)
    fc_duz = cmd_duz[cmd_duz.index("-filter_complex") + 1]
    assert "concat=n=2:v=1:a=1[vcat][a0]" in fc_duz
    assert "xfade=" not in fc_duz

    olaylar_dissolve = [
        {"yol": v1, "giris": 0, "cikis": 48, "meta": {"ses": True}},
        {"yol": v2, "giris": 0, "cikis": 48, "meta": {"ses": True}, "gecis": "dissolve", "gecis_sn": 0.25},
    ]
    cmd_dis = kurgu_cikar.rough_cmd(tmp_path / "out2.mp4", 24, (1920, 1080), olaylar_dissolve)
    fc_dis = cmd_dis[cmd_dis.index("-filter_complex") + 1]
    assert "xfade=transition=fade:duration=0.2500:offset=1.7500[vcat]" in fc_dis
    assert "acrossfade=d=0.2500:c1=tri:c2=tri[a_cat]" in fc_dis


def test_oto_gecisleri_esle_sert_atlamada_dissolve_ekler(tmp_path, monkeypatch):
    film = tmp_path / "f"
    klipler = [
        {"shot": "sc01_sh01", "take": "04_cekim/takes/a.mp4"},
        {"shot": "sc01_sh02", "take": "04_cekim/takes/b.mp4"},
        {"shot": "sc01_sh03", "take": "04_cekim/takes/c.mp4"},
    ]
    rapor = [
        {"kimden": "sc01_sh01", "kime": "sc01_sh02", "sert": True, "uygulandi": True, "skor": 0.0095, "onceki_skor": 0.012},
        {"kimden": "sc01_sh02", "kime": "sc01_sh03", "sert": False, "uygulandi": True, "skor": 0.003, "onceki_skor": 0.004},
    ]
    monkeypatch.setattr(oto._gecis, "planla_ve_uygula", lambda f, k, fps, elle=None: (k, rapor))

    sonuc = oto._gecisleri_esle(film, klipler, 24)
    assert "gecis" not in sonuc[0]
    assert sonuc[1]["gecis"] == "dissolve"
    assert sonuc[1]["gecis_sn"] == 0.25
    assert "gecis" not in sonuc[2]
