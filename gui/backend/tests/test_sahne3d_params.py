"""sahne3d plan parametreleri: yuksek yapi kadraji ve animasyon baslangic saniyesi dogrulamasi."""
import pytest
from fastapi import HTTPException

from gui.backend.editors import sahne3d_dogrula


def test_kadraj_ve_anim_baslangic_kabul_edilir():
    temiz = sahne3d_dogrula({"kamera": "crane", "ortam": "altin_saat", "kadraj": "yuksek_yapi", "anim_baslangic_s": 22})
    assert temiz == {"kamera": "crane", "ortam": "altin_saat", "kadraj": "yuksek_yapi", "anim_baslangic_s": 22.0}


def test_sifir_baslangic_ve_ondalik_korunur():
    assert sahne3d_dogrula({"anim_baslangic_s": 0})["anim_baslangic_s"] == 0.0
    assert sahne3d_dogrula({"anim_baslangic_s": "7.5"})["anim_baslangic_s"] == 7.5


def test_alanlar_verilmezse_eklenmez():
    assert sahne3d_dogrula({"kamera": "orbit"}) == {"kamera": "orbit"}


@pytest.mark.parametrize("ham", [{"kadraj": "dev"}, {"anim_baslangic_s": -1}, {"anim_baslangic_s": "abc"},
                                 {"anim_baslangic_s": 3601}, {"anim_baslangic_s": True}])
def test_gecersiz_deger_422(ham):
    with pytest.raises(HTTPException) as e:
        sahne3d_dogrula(ham)
    assert e.value.status_code == 422


def test_ortam_son_kabul_edilir_ve_gecersizi_422():
    assert sahne3d_dogrula({"ortam": "gun_isigi", "ortam_son": "gece_sis"}) == {"ortam": "gun_isigi", "ortam_son": "gece_sis"}
    with pytest.raises(HTTPException) as e:
        sahne3d_dogrula({"ortam_son": "ogle"})
    assert e.value.status_code == 422
