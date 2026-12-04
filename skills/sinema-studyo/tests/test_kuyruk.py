"""Karar kuyrugu saf karar fonksiyonu: omurga durumu + pilot kaydi -> sonraki eylem."""
from unittest.mock import ANY

import _adim_durumu
import _kuyruk

TAN = _adim_durumu.tanim()


def om(siradaki, durum, kip="otomatik", neden=""):
    return {"adimlar": [{"id": siradaki, "durum": durum, "neden": neden}], "siradaki": siradaki, "bitti": False, "kip": kip}


def pilot(durum="calisiyor", sor=None, teslim=None):
    return {"durum": durum, "sor": sor or [], "teslim": teslim}


def test_otomatik_kipte_sinopsis_taslagi_hazirsa_karar_bekler():
    e = _kuyruk.sonraki_eylem(om("sinopsis", "onay_bekliyor"), pilot(), TAN)
    assert e == {"tur": "karar_bekle", "adim": "sinopsis", "karar": "sinopsis", "neden": ANY}


def test_otomatik_kipte_karar_a_onay_bekliyorsa_pilot_kendisi_verir():
    assert _kuyruk.sonraki_eylem(om("karar_a", "onay_bekliyor"), pilot(), TAN)["tur"] == "oto_karar"


def test_yonetmen_kipinde_karar_a_durur():
    assert _kuyruk.sonraki_eylem(om("karar_a", "onay_bekliyor", kip="yonetmen"), pilot(), TAN)["tur"] == "karar_bekle"


def test_k3_sirada_teslim_secilmemisse_master_teslim_bekler():
    e = _kuyruk.sonraki_eylem(om("k3", "onay_bekliyor"), pilot(teslim=None), TAN)
    assert (e["tur"], e["karar"]) == ("karar_bekle", "master_teslim")


def test_k3_sirada_teslim_secildiyse_oto_karar():
    teslim = {"codec": "hevc10", "boyut": "3840x2160"}
    assert _kuyruk.sonraki_eylem(om("k3", "onay_bekliyor"), pilot(teslim=teslim), TAN)["tur"] == "oto_karar"


def test_kaldi_olan_adim_hata_doner_ve_nedeni_tasir():
    e = _kuyruk.sonraki_eylem(om("keyframes", "kaldi", neden="siyah kare"), pilot(), TAN)
    assert (e["tur"], e["adim"], e["neden"]) == ("hata", "keyframes", "siyah kare")


def test_duraklatilmis_pilot_bekler():
    assert _kuyruk.sonraki_eylem(om("plan_taslagi", "bekliyor"), pilot(durum="duraklatildi"), TAN)["tur"] == "bekle"


def test_sor_listesindeki_secim_adimi_otomatik_kipte_de_kullaniciya_sorulur():
    e = _kuyruk.sonraki_eylem(om("keyframes", "gecti"), pilot(sor=["keyframes"]), TAN)
    assert (e["tur"], e["karar"]) == ("karar_bekle", "keyframes")


def test_bitti():
    bos = {"adimlar": [], "siradaki": None, "bitti": True, "kip": "otomatik"}
    assert _kuyruk.sonraki_eylem(bos, pilot(), TAN)["tur"] == "bitti"


def test_secim_adimi_uretilmeden_karar_beklenmez_yonetmen_kipinde():
    assert _kuyruk.sonraki_eylem(om("keyframes", "sirada", kip="yonetmen"), pilot(), TAN)["tur"] == "calistir"


def test_yonetmen_kipinde_uretilmis_secim_adimi_karar_bekler():
    e = _kuyruk.sonraki_eylem(om("keyframes", "gecti", kip="yonetmen"), pilot(), TAN)
    assert (e["tur"], e["karar"]) == ("karar_bekle", "keyframes")


def test_otomatik_kipte_secim_adimi_sorulmaz():
    assert _kuyruk.sonraki_eylem(om("keyframes", "gecti"), pilot(), TAN)["tur"] == "calistir"


def test_karar_noktalari_kiplere_gore():
    oto = _kuyruk.karar_noktalari(TAN, "otomatik", [])
    assert oto == {"sinopsis": "sinopsis", "k3": "master_teslim"}
    assert _kuyruk.karar_noktalari(TAN, "otomatik", ["dailies"])["dailies"] == "dailies"
    yon = _kuyruk.karar_noktalari(TAN, "yonetmen", [])
    assert set(oto) < set(yon) and set(_kuyruk.SECIM_ADIMLARI) <= set(yon)


def test_kip_eksikse_otomatik_kip_sessizce_uygulanmaz():
    om_kipsiz = {"adimlar": [{"id": "karar_a", "durum": "onay_bekliyor", "neden": ""}], "siradaki": "karar_a", "bitti": False}
    assert _kuyruk.sonraki_eylem(om_kipsiz, pilot(), TAN)["tur"] == "karar_bekle"
    assert _kuyruk.sonraki_eylem(om("keyframes", "gecti", kip=None), pilot(), TAN)["tur"] == "karar_bekle"
    assert set(_kuyruk.SECIM_ADIMLARI) <= set(_kuyruk.karar_noktalari(TAN, None, []))
