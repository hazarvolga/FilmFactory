"""B-01: bayat Hikaye formu kaydi, 3B panelinin mekana yazdigi kaynak_nesne ve bolge alanlarini silmez."""
from gui.backend.editors.brief import _sunucu_alanlarini_koru


def test_bayat_form_mekan_kaynak_nesne_ve_bolgeyi_korur():
    disk = {"locations": {"guverte": {"description": "Deck", "kaynak_nesne": "amat_kalyonu", "bolge": "guverte"}}}
    bayat_form = {"locations": {"guverte": {"tr": "Güverte", "description": "Deck at dusk"}}}

    sonuc = _sunucu_alanlarini_koru(disk, bayat_form)

    mekan = sonuc["locations"]["guverte"]
    assert mekan["kaynak_nesne"] == "amat_kalyonu"
    assert mekan["bolge"] == "guverte"
    assert mekan["description"] == "Deck at dusk"


def test_bag_kaldirilmissa_bayat_form_geri_getirmez():
    disk = {"locations": {"guverte": {"description": "Deck"}}}
    bayat_form = {"locations": {"guverte": {"description": "Deck", "kaynak_nesne": "amat_kalyonu", "bolge": "ic"}}}

    mekan = _sunucu_alanlarini_koru(disk, bayat_form)["locations"]["guverte"]

    assert "kaynak_nesne" not in mekan
    assert "bolge" not in mekan
