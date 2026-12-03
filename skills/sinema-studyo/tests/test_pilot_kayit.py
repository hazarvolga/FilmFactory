"""Pilot kaydi (pilot.json) ve olaylari."""
import copy

import pytest

import _adim_durumu
import _pilot_kayit

V = dict(_pilot_kayit.VARSAYILAN)
SIRA = [a["id"] for a in _adim_durumu.tanim()["adimlar"]]


def g(adim):
    return {"adim": adim, "ad": adim, "soz": "", "kaynak": "yonetmen", "zaman": "t"}


def u(adim):
    return {"adim": adim, "metin": "m"}


def test_oku_dosya_yoksa_varsayilan_doner(tmp_path):
    assert _pilot_kayit.oku(tmp_path) == _pilot_kayit.VARSAYILAN


def test_oku_bozuk_dosya_varsayilan_doner(tmp_path):
    (tmp_path / "pilot.json").write_text("{bozuk", encoding="utf-8")
    assert _pilot_kayit.oku(tmp_path) == _pilot_kayit.VARSAYILAN


def test_yaz_oku_gidis_donus(tmp_path):
    y = _pilot_kayit.yaz(tmp_path, {**V, "durum": "calisiyor"})
    assert y["guncelleme"] and _pilot_kayit.oku(tmp_path) == y
    assert not (tmp_path / "oto.json").exists()


def test_geri_sar_sonraki_kararlari_ve_uyarilari_duser():
    k = {**V, "gecmis": [g("sinopsis"), g("keyframes"), g("k2")], "uyarilar": [u("karar_a"), u("k1")], "teslim": {"codec": "hevc10", "boyut": "3840x2160"}}
    y = _pilot_kayit.olay(k, "geri_sar", {"adim": "keyframes"}, SIRA)
    assert [x["adim"] for x in y["gecmis"]] == ["sinopsis"]
    assert [x["adim"] for x in y["uyarilar"]] == ["karar_a"]
    assert y["teslim"] is None and "keyframes" in y["sor"] and y["durum"] == "calisiyor"


def test_geri_sar_ayni_ekrandaki_secim_adimlari_sora_eklenir():
    y = _pilot_kayit.olay(V, "geri_sar", {"adim": "plan_taslagi"}, SIRA)
    assert "keyframes" in y["sor"] and "cekim" not in y["sor"]


def test_geri_sar_ekran_haritasi_verilebilir():
    y = _pilot_kayit.olay(V, "geri_sar", {"adim": "a"}, ["a", "b", "keyframes"], ekran={"a": 1, "b": 1, "keyframes": 1})
    assert y["sor"] == ["keyframes"]


def test_geri_sar_k3_sonrasi_teslimi_korur():
    k = {**V, "teslim": {"codec": "hevc10"}}
    assert _pilot_kayit.olay(k, "geri_sar", {"adim": "lisans_raporu"}, SIRA)["teslim"] == k["teslim"]


def test_geri_sar_k3_ve_oncesi_teslimi_siler():
    k = {**V, "teslim": {"codec": "hevc10"}}
    assert _pilot_kayit.olay(k, "geri_sar", {"adim": "k3"}, SIRA)["teslim"] is None


def test_olay_girdiyi_degistirmez():
    k = dict(V)
    _pilot_kayit.olay(k, "duraklat", {}, SIRA)
    assert k == V


def test_basit_olaylar_durumu_degistirir():
    assert _pilot_kayit.olay(V, "basla", {}, SIRA)["durum"] == "calisiyor"
    assert _pilot_kayit.olay(V, "devam", {}, SIRA)["durum"] == "calisiyor"
    assert _pilot_kayit.olay(V, "duraklat", {}, SIRA)["durum"] == "duraklatildi"
    assert _pilot_kayit.olay(V, "durdur", {}, SIRA)["durum"] == "bosta"


def test_bilinmeyen_olay_hata():
    with pytest.raises(ValueError):
        _pilot_kayit.olay(V, "uc", {}, SIRA)


def test_geri_sar_bilinmeyen_adim_hata():
    with pytest.raises(ValueError):
        _pilot_kayit.olay(V, "geri_sar", {"adim": "yok"}, SIRA)


def test_karar_ekle_kaynak_disi_deger_reddedilir():
    with pytest.raises(ValueError):
        _pilot_kayit.karar_ekle(V, "k2", "K2", "", "ajan")


def test_karar_ekle_ve_uyari_ekle_yeni_sozluk_doner():
    y = _pilot_kayit.karar_ekle(V, "k2", "K2", "tamam", "yonetmen")
    assert V["gecmis"] == [] and y["gecmis"][0]["adim"] == "k2" and y["gecmis"][0]["zaman"]
    z = _pilot_kayit.uyari_ekle(y, "k1", "dikkat")
    assert z["uyarilar"][0] == {"adim": "k1", "metin": "dikkat"} and y["uyarilar"] == []


def test_geri_sar_hedeften_onceki_secim_adimi_sora_girmez():
    y = _pilot_kayit.olay(V, "geri_sar", {"adim": "goz_denetimi"}, SIRA)
    assert "keyframes" not in y["sor"]


def test_geri_sar_anlatim_sinopsisi_sora_ekler():
    assert "sinopsis" in _pilot_kayit.olay(V, "geri_sar", {"adim": "anlatim"}, SIRA)["sor"]


def test_geri_sar_girdiyi_degistirmez():
    k = {**V, "gecmis": [g("sinopsis"), g("k2")], "uyarilar": [u("k1")], "teslim": {"codec": "hevc10"}, "sor": ["cekim"]}
    kopya = copy.deepcopy(k)
    _pilot_kayit.olay(k, "geri_sar", {"adim": "keyframes"}, SIRA)
    assert k == kopya


def test_geri_sar_master_teslimi_siler_ama_k3_sora_girmez():
    # R5: karar adimlari ekransiz; master_teslim durusu teslim=None'dan gelir
    y = _pilot_kayit.olay({**V, "teslim": {"codec": "hevc10"}}, "geri_sar", {"adim": "master"}, SIRA)
    assert y["teslim"] is None and "k3" not in y["sor"]


def test_geri_sar_ic_ogeleri_paylasmaz_ve_k3_yoksa_teslim_korunur():
    k = {**V, "gecmis": [g("sinopsis")], "uyarilar": [u("karar_a")], "teslim": {"codec": "hevc10"}}
    y = _pilot_kayit.olay(k, "geri_sar", {"adim": "keyframes"}, SIRA)
    y["gecmis"][0]["soz"] = "degisti"
    y["uyarilar"][0]["metin"] = "degisti"
    assert k["gecmis"][0]["soz"] == ""
    assert k["uyarilar"][0]["metin"] == "m"

    y_k3suz = _pilot_kayit.olay(k, "geri_sar", {"adim": "a"}, ["a", "b"], ekran={"a": 1, "b": 2})
    assert y_k3suz["teslim"] == {"codec": "hevc10"}
    assert not hasattr(_pilot_kayit, "DURUMLAR")
