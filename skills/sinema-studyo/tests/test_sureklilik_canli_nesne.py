"""F28: modelin nesne diye verdigi canli varliklar (cocuk, hayvan) karaktere tasinir; cansiz nesneler yerinde kalir."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _sureklilik as su  # noqa: E402

BOS = {"characters": [], "locations": [], "objects": [], "time_of_day": [], "capture_lock": "", "grade_lock": "",
       "kacinilacaklar": "", "kacinilacaklar_en": "", "donem": "", "gorsel_kurallar": {}, "kurallar_tr": {}, "plan_baglari": []}


def _ham(nesneler, **ek):
    return {**BOS, "objects": nesneler, **ek}


def _nesne(oid, tarif, tur="diger"):
    return {"id": oid, "tarif": tarif, "tr": "x", "tur": tur}


COCUK = _nesne("funeral_organ_silhouette", "Youthful boy profile holding brass horn, aged brass, darkened bronze", "donem_esya")
FARE = _nesne("black_mice", "Rodents clinging to a damp mooring rope amidst swirling fog, matted fur, soaked black")
GEMI = _nesne("phantom_galleon", "Massive hull with golden lion prow, weathered wood and illusionary mist", "tasit")
KAFES = _nesne("bird_cage", "Bird cage of brass wire with a hinged door, tarnished, hand-held size")
BOYUT = _nesne("shadowy_lantern", "Heavy iron lantern with glass panes, life-size proportions for a human hand, human scale")


def test_gercek_model_ciktisi_silueti_ve_gozleri_karaktere_tasir():
    """amat-v03 canli yanit: konu 'of' sonrasindadir."""
    mico = _nesne("funeral_organ_silhouette", "Silhouette of a young boy bringing a brass horn to his lips in twilight mist.")
    gozler = _nesne("shadowy_eyes", "The eyes of a shadowed figure peering from a dark recess, conveying mystery.")
    fareler = _nesne("black_mice", "Rats fleeing along a wet mooring rope into the mist.")
    s = su.temizle(_ham([mico, gozler, fareler]), "Amac: film", set())
    assert set(s["oneri"]["characters"]) == {"funeral_organ_silhouette", "shadowy_eyes", "black_mice"}
    assert s["oneri"]["karakter_turleri"] == {"funeral_organ_silhouette": "insan", "shadowy_eyes": "insan", "black_mice": "hayvan"}


def test_temsil_onekli_cansiz_nesneler_yerinde_kalir():
    direk = _nesne("mast_silhouette", "Silhouette of a ship's mast against the moon, tall and straight")
    saat = _nesne("clock_hands", "Hands of a clock with brass numerals, tarnished, hand-held size")
    kafa = _nesne("figurehead", "Carved wooden figure head of a golden lion on the prow")
    s = su.temizle(_ham([direk, saat, kafa]), "Amac: film", set())
    assert set(s["oneri"]["objects"]) == {"mast_silhouette", "clock_hands", "figurehead"}


def test_boyut_belirten_nesne_adi_canli_sayilmaz():
    kasa = _nesne("man_sized_crate", "Man-sized wooden crate with iron straps, stenciled lid")
    s = su.temizle(_ham([kasa]), "Amac: film", set())
    assert "man_sized_crate" in s["oneri"]["objects"] and s["oneri"]["characters"] == {}


def test_cocuk_nesne_olarak_geldiyse_insan_karakterine_tasinir():
    s = su.temizle(_ham([COCUK]), "Amac: film", set())
    assert "funeral_organ_silhouette" in s["oneri"]["characters"]
    assert "funeral_organ_silhouette" not in s["oneri"]["objects"]
    assert s["oneri"]["karakter_turleri"]["funeral_organ_silhouette"] == "insan"
    assert "funeral_organ_silhouette" not in s["oneri"].get("nesne_turleri", {})
    assert any("karakter olarak alındı" in u for u in s["uyarilar"])


def test_hayvan_nesne_olarak_geldiyse_hayvan_karakterine_tasinir():
    s = su.temizle(_ham([FARE]), "Amac: film", set())
    assert s["oneri"]["karakter_turleri"]["black_mice"] == "hayvan"
    assert "black_mice" not in s["oneri"]["objects"]


def test_cansiz_nesneler_yerinde_kalir():
    s = su.temizle(_ham([GEMI, KAFES, BOYUT]), "Amac: film", set())
    assert set(s["oneri"]["objects"]) == {"phantom_galleon", "bird_cage", "shadowy_lantern"}
    assert s["oneri"]["characters"] == {}


def test_tasinan_karakter_plan_baglarinda_gecerli_ve_tr_etiketi_tasinir():
    ham = _ham([COCUK], plan_baglari=[{"shot": "sc03_sh06", "location": "", "time": "", "characters": ["funeral_organ_silhouette"]}])
    s = su.temizle(ham, "Amac: film", {"sc03_sh06"})
    assert s["oneri"]["plan_baglari"][0]["characters"] == ["funeral_organ_silhouette"]
    assert s["oneri"]["tr_etiketler"]["characters"]["funeral_organ_silhouette"] == "x"
    assert "objects" not in s["oneri"].get("tr_etiketler", {})


def test_ayni_kimlik_zaten_karakterse_nesne_kopyasi_atilir():
    ham = _ham([COCUK], characters=[{"id": "funeral_organ_silhouette", "tarif": "Boy of ten in a wool tunic", "tr": "c", "tur": "insan"}])
    s = su.temizle(ham, "Amac: film", set())
    assert s["oneri"]["characters"]["funeral_organ_silhouette"] == "Boy of ten in a wool tunic"
    assert "funeral_organ_silhouette" not in s["oneri"]["objects"]
