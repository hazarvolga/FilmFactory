"""E14: Hunyuan3D-2.1 bolge kisiti. Tencent Hunyuan 3D 2.1 Community License AB, Birlesik Krallik ve Guney
Kore'de gecerli degil (vendor/hunyuan3d-mlx/LICENSE). Uyari teslimi durdurmaz (KRITIK degil)."""
import json
import sys

import pytest

import _lisans_hunyuan as lh
import lisans_raporu


def _film(tmp_path, territory, cont):
    film = tmp_path / "kisa"
    (film / "03_previz").mkdir(parents=True)
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({"film": "kisa", "territory": territory, "shots": [{"id": "s01", "engine": "kod"}]}), encoding="utf-8")
    (film / "continuity.json").write_text(json.dumps(cont), encoding="utf-8")
    return film


HUNYUAN = {"objects": {"gemi": {"description": "ship", "glb": "01_bible/referans/nesne/gemi.glb",
                                "kaynak_glb": "hunyuan3d-2.1"}}}
YUKLEME = {"objects": {"gemi": {"description": "ship", "glb": "01_bible/referans/nesne/_glb/gemi.glb",
                                "kaynak_glb": "yukleme"}}}


def _rapor(film, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["lisans_raporu.py", str(film)])
    try:
        lisans_raporu.main()
        kod = 0
    except SystemExit as e:
        kod = e.code
    return kod, (film / "08_teslim" / "LICENSE_REPORT.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("territory", ["AB", "TR, DE", ["UK"], "KR", "GLOBAL"])
def test_ab_bolgesi_ve_hunyuan_glb_uyari_verir(tmp_path, monkeypatch, territory):
    kod, rapor = _rapor(_film(tmp_path, territory, HUNYUAN), monkeypatch)
    assert "UYARI: Hunyuan3D-2.1" in rapor
    assert "nesne:gemi" in rapor
    assert kod == 0   # sert kapi degil: teslimi durdurmaz


def test_tr_bolgesi_uyari_yok(tmp_path, monkeypatch):
    kod, rapor = _rapor(_film(tmp_path, "TR", HUNYUAN), monkeypatch)
    assert "UYARI: Hunyuan3D-2.1" not in rapor
    assert "Hunyuan3D-2.1 GLB:** EVET" in rapor
    assert kod == 0


def test_hunyuan_yok_uyari_yok(tmp_path, monkeypatch):
    _, rapor = _rapor(_film(tmp_path, "AB", YUKLEME), monkeypatch)
    assert "UYARI: Hunyuan3D-2.1" not in rapor
    assert "Hunyuan3D-2.1 GLB:** HAYIR" in rapor


def test_bolge_bos_ise_uyari_verir(tmp_path, monkeypatch):
    _, rapor = _rapor(_film(tmp_path, "", HUNYUAN), monkeypatch)
    assert "UYARI: Hunyuan3D-2.1" in rapor


def test_us_bolgesi_hunyuan_icin_kapsam_icinde(tmp_path, monkeypatch):
    _, rapor = _rapor(_film(tmp_path, "US", HUNYUAN), monkeypatch)
    assert "UYARI: Hunyuan3D-2.1" not in rapor


def test_kaynak_kaydi_olmayan_eski_glb_onizleme_iziyle_olasi_sayilir(tmp_path):
    cont = {"characters": {"ayse": {"description": "x", "glb": "01_bible/referans/karakter/ayse.glb"}},
            "objects": {"kutu": {"description": "y", "glb": "01_bible/referans/nesne/_glb/kutu.glb"}}}
    film = _film(tmp_path, "AB", cont)
    (film / "01_bible" / "referans" / "karakter" / "ayse__glb_onizleme").mkdir(parents=True)
    kayitlar = lh.glb_kayitlari(film, cont)
    assert kayitlar == [{"grup": "karakter", "ad": "ayse", "kesin": False}]


def test_turetilmis_iz_blender_duzenlemesinde_korunur():
    assert lh.turetilmis_izi({"kaynak_glb": "hunyuan3d-2.1"}) == {"glb_turetildigi": "hunyuan3d-2.1"}
    assert lh.turetilmis_izi({"kaynak_glb": "blender", "glb_turetildigi": "hunyuan3d-2.1"}) == {
        "glb_turetildigi": "hunyuan3d-2.1"}
    assert lh.turetilmis_izi({"kaynak_glb": "yukleme"}) == {}
