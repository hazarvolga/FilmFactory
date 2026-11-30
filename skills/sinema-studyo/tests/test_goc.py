"""sinema.py goc: v3 sema gocu (kuru kosu varsayilan, yedek, geri al, idempotans, belirsiz eslesme)."""
import hashlib
import json
from pathlib import Path

import pytest

import _goc


def _sha_agaci(kok: Path) -> dict:
    return {
        str(p.relative_to(kok)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(kok.rglob("*"))
        if p.is_file() and _goc.YEDEK_KLASORU not in p.parts and p.suffix != ".lock"
    }


def _yaz(p: Path, veri) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(veri, ensure_ascii=False, indent=2), encoding="utf-8")


LOOK_BIBLE = """# Look Bible
"""


@pytest.fixture
def film(tmp_path):
    f = tmp_path / "eski-film"
    _yaz(f / "continuity.json", {
        "locations": {
            "halic_su_gecesi": {"description": "harbor at night"},
            "ship_deck": {"description": "deck"},
            "captain_cabin": {"description": "cabin"},
            "boatyard_quay": {"description": "yard"},
            "acik_deniz": {"description": "open sea"},
        },
        "characters": {},
    })
    _yaz(f / "02_senaryo" / "senaryo.json", {"sahneler": [], "yeni_oneriler": []})
    _yaz(f / "03_previz" / "shotlist.json", {"film": "x", "shots": []})
    (f / "01_bible").mkdir(parents=True)
    (f / "01_bible" / "05-look-bible.md").write_text(LOOK_BIBLE, encoding="utf-8")
    bl = f / "03_previz" / "blender"
    bl.mkdir(parents=True)
    for ad in ("amat_set_a_halic", "amat_set_c_guverte", "amat_set_c_kamara", "amat_set_b_tersane"):
        (bl / f"{ad}.blend").write_bytes(b"BLEND" + ad.encode())
    return f


@pytest.fixture(autouse=True)
def _dna_sahte(monkeypatch):
    """Bible ayristirmasi bu testin konusu degil: sabit bir DNA dondur."""
    monkeypatch.setattr(_goc._look_dna, "yukle", lambda film: {"schema_version": "1.0", "kilitli": True, "yonetmen_dili": {}})


def test_kuru_kosu_hicbir_sey_yazmaz(film, capsys):
    onceki = _sha_agaci(film)
    _goc.main([str(film)])
    rapor = json.loads(capsys.readouterr().out)
    assert rapor["degisecek_dosya_sayisi"] == 4
    assert "kuru_kosu" in rapor["mod"]
    assert _sha_agaci(film) == onceki
    assert not (film / _goc.YEDEK_KLASORU).exists()


def test_uygula_goc_eder_ve_yedek_alir(film, capsys):
    _goc.main([str(film), "--uygula"])
    capsys.readouterr()
    cont = json.loads((film / "continuity.json").read_text())
    assert cont["schema_version"] == "2.0"
    assert cont["asset_states"] == {} and cont["spatial_layouts"] == {}
    assert cont["locations"]["ship_deck"]["master_blend"] == "03_previz/blender/amat_set_c_guverte.blend"
    assert cont["locations"]["halic_su_gecesi"]["master_blend"].endswith("amat_set_a_halic.blend")
    assert "master_blend" not in cont["locations"]["acik_deniz"]
    assert json.loads((film / "02_senaryo" / "senaryo.json").read_text())["schema_version"] == "2.0"
    dna = json.loads((film / "01_bible" / "look_dna.json").read_text())
    assert dna["kilitli"] is False  # asla otomatik kilitlenmez
    assert (film / "03_previz" / "coverage_map.json").is_file()
    yedekler = list((film / _goc.YEDEK_KLASORU).iterdir())
    assert len(yedekler) == 1
    man = json.loads((yedekler[0] / _goc.MANIFEST).read_text())
    assert sorted(man["yedeklenen"]) == ["02_senaryo/senaryo.json", "continuity.json"]
    assert sorted(man["yeni_olusturulan"]) == ["01_bible/look_dna.json", "03_previz/coverage_map.json"]


def test_geri_al_byte_esdeger(film, capsys):
    onceki = _sha_agaci(film)
    _goc.main([str(film), "--uygula"])
    _goc.main([str(film), "--geri-al"])
    capsys.readouterr()
    assert _sha_agaci(film) == onceki


def test_uygula_idempotent(film, capsys):
    _goc.main([str(film), "--uygula"])
    capsys.readouterr()
    ilk = _sha_agaci(film)
    n_yedek = len(list((film / _goc.YEDEK_KLASORU).iterdir()))
    _goc.main([str(film), "--uygula"])
    rapor = json.loads(capsys.readouterr().out)
    assert rapor["degisecek_dosya_sayisi"] == 0
    assert _sha_agaci(film) == ilk
    assert len(list((film / _goc.YEDEK_KLASORU).iterdir())) == n_yedek


def test_belirsiz_eslesme_karar_gerekli(film, capsys):
    # iki mekan ayni sete aday olur -> hicbiri yazilmaz
    cont = json.loads((film / "continuity.json").read_text())
    cont["locations"]["ship_deck_alt"] = {"description": "ikinci guverte"}
    (film / "continuity.json").write_text(json.dumps(cont), encoding="utf-8")
    _goc.main([str(film), "--uygula"])
    capsys.readouterr()
    sonuc = json.loads((film / "continuity.json").read_text())["locations"]
    assert "master_blend" not in sonuc["ship_deck"]
    assert "master_blend" not in sonuc["ship_deck_alt"]
    assert sonuc["captain_cabin"]["master_blend"].endswith("kamara.blend")
    plan = _goc.plan_olustur(film)
    assert {k["mekan"] for k in plan["karar_gerekli"]} == {"ship_deck", "ship_deck_alt"}


def test_belirsiz_kuru_kosu_raporu(film):
    (film / "03_previz" / "blender" / "amat_set_d_guverte.blend").write_bytes(b"x")
    plan = _goc.plan_olustur(film)
    mekanlar = {k["mekan"] for k in plan["karar_gerekli"]}
    assert "ship_deck" in mekanlar
    assert "ship_deck" not in plan["degisiklikler"][0]["master_blend_yazilacak"]


def test_geri_al_yedek_yoksa_hata(film):
    with pytest.raises(SystemExit):
        _goc.main([str(film), "--geri-al"])
