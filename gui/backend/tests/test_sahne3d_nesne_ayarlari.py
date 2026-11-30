"""sahne3d nesne ayarlari dogrulamasi (422) ve kod sablonu otomatik secimi API alanlari."""
import pytest
from fastapi import HTTPException

from gui.backend.editors import sahne3d_dogrula
from gui.backend.kod_sablon import KOD_SABLONLAR, sablon_bilgisi


def test_eski_anahtarlar_ve_yeniler_birlikte_gecer():
    out = sahne3d_dogrula({"kamera": "dolly", "ortam": "studyo_karanlik", "nesne_renk": "Turuncu", "emisyon": "3",
                           "hareket": "Yukselme", "hareket_mesafe": 2})
    assert out == {"kamera": "dolly", "ortam": "studyo_karanlik", "nesne_renk": "turuncu", "emisyon": 3.0,
                   "hareket": "yukselme", "hareket_mesafe": 2.0}


def test_eski_plan_yeni_anahtar_eklenmez():
    assert sahne3d_dogrula({"kamera": "orbit"}) == {"kamera": "orbit"}


@pytest.mark.parametrize("ham", [{"nesne_renk": "gokkusagi"}, {"emisyon": 7}, {"hareket": "ucma"}, {"hareket_mesafe": -2}])
def test_gecersiz_deger_422(ham):
    with pytest.raises(HTTPException) as e:
        sahne3d_dogrula(ham)
    assert e.value.status_code == 422


def test_sablon_bilgisi_otomatik_ve_acik(tmp_path):
    glb = tmp_path / "01_bible" / "referans" / "nesne" / "_glb"
    glb.mkdir(parents=True)
    (glb / "turuncu_kure.glb").write_bytes(b"glTF-sahte")
    plan = {"id": "p", "engine": "kod", "props": ["turuncu_kure"]}
    oto = sablon_bilgisi(plan, tmp_path)
    assert oto["kod_sablon_otomatik"] is True and oto["kod_sablon_acik"] is None
    assert oto["kod_sablonlar"] == list(KOD_SABLONLAR)
    assert oto["kod_sablon"] in ("sahne3d", "pafta")       # three.js kurulu degilse pafta
    acik = sablon_bilgisi({**plan, "kod_sablon": "baslik"}, tmp_path)
    assert (acik["kod_sablon"], acik["kod_sablon_acik"], acik["kod_sablon_otomatik"]) == ("baslik", "baslik", False)
    assert sablon_bilgisi({"id": "p", "engine": "h3", "props": ["turuncu_kure"]}, tmp_path)["kod_sablon"] == "pafta"
