"""Senaryo hatti: taslak var ama sahne ayrintisi yazilmamissa pilot gecisleri atlayip onaya gitmemeli."""
import json

import pytest

import oto


@pytest.fixture
def film(tmp_path):
    f = tmp_path / "senaryo"
    (f / "02_senaryo").mkdir(parents=True)
    return f


def _senaryo_yaz(film, sahneler, son_gecis=None):
    veri = {"sahneler": sahneler}
    if son_gecis is not None:
        veri["son_gecis"] = son_gecis
    (film / "02_senaryo" / "senaryo.json").write_text(json.dumps(veri), encoding="utf-8")


def _alt_komutlar(cmds):
    return [args[0] for _, args in cmds]


def test_ayrintisiz_taslakta_gecisler_calisir(film):
    _senaryo_yaz(film, [{"id": "sc01"}, {"id": "sc02"}])
    cmds = oto._senaryo_komutlari(film, "hazir")
    assert ["senaryo", film.as_posix()] == [cmds[0][1][0], cmds[0][1][1]]
    assert cmds[0][1][2:] == ["--gecis", "1"]
    assert "oneri-terfi" in _alt_komutlar(cmds)
    assert _alt_komutlar(cmds)[-1] == "onayla"


def test_kismen_ayrintili_taslakta_gecis1_calisir(film):
    _senaryo_yaz(film, [{"id": "sc01", "detay": "yazildi"}, {"id": "sc02"}])
    cmds = oto._senaryo_komutlari(film, "hazir")
    assert cmds[0][1][2:] == ["--gecis", "1"]


def test_ayrintili_ve_gecis2_bitmis_taslak_yalniz_onaylanir(film):
    _senaryo_yaz(film, [{"id": "sc01", "detay": "a"}, {"id": "sc02", "detay": "b"}], son_gecis=2)
    assert _alt_komutlar(oto._senaryo_komutlari(film, "hazir")) == ["karakter-bagla", "sekans-oner", "onayla"]


def test_ayrintili_gecis1_taslakta_gecis2_calisir(film):
    _senaryo_yaz(film, [{"id": "sc01", "detay": "a"}], son_gecis=1)
    cmds = oto._senaryo_komutlari(film, "hazir")
    assert _alt_komutlar(cmds)[0] == "oneri-terfi"
    assert ["--gecis", "2"] in [args[2:] for _, args in cmds]


def test_onaydan_once_karakter_baglama_ve_sekans_onerisi_otomatik_kaynakla(film):
    """arka-sokak (05.12.2026): pilot sekans uretmiyordu, sahnelere karakter baglanmiyordu. Onaydan once calisir ki
    onayli senaryo bayatlamasin; ikisi de pilotun kendi otomatik kaynagiyla, onay yazmadan."""
    _senaryo_yaz(film, [{"id": "sc01"}])
    cmds = oto._senaryo_komutlari(film, "hazir")
    alt = _alt_komutlar(cmds)
    assert alt[-3:] == ["karakter-bagla", "sekans-oner", "onayla"]
    for _, args in cmds[-3:-1]:
        assert args[-4:] == ["--yaz", "--kaynak", "otomatik", "--json"]
