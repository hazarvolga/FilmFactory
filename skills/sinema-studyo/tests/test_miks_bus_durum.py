"""mix.json `bus_durum`: kanal seviyesi, sessiz ve solo miks render'ina uygulanir; kayit yoksa cikti degismez."""
import mix

KATMANLAR = [
    {"file": "a.wav", "at": 0, "gain_db": -3, "bus": "music"},
    {"file": "b.wav", "at": 1, "bus": "dialogue"},
    {"file": "c.wav", "at": 2, "gain_db": 2},  # bus yok -> effects
]


def _dosyalar(katmanlar):
    return [k["file"] for k in katmanlar]


def test_bus_durum_yoksa_katmanlar_aynen_doner():
    assert mix.bus_uygula(KATMANLAR, None) is KATMANLAR
    assert mix.bus_uygula(KATMANLAR, {}) is KATMANLAR


def test_sessiz_kanalin_katmanlari_cikar():
    assert _dosyalar(mix.bus_uygula(KATMANLAR, {"music": {"mute": True}})) == ["b.wav", "c.wav"]


def test_solo_varsa_yalniz_solo_kanallar_kalir():
    assert _dosyalar(mix.bus_uygula(KATMANLAR, {"dialogue": {"solo": True}})) == ["b.wav"]
    assert _dosyalar(mix.bus_uygula(KATMANLAR, {"dialogue": {"solo": True}, "effects": {"solo": True}})) == ["b.wav", "c.wav"]


def test_sessiz_solodan_once_gelir():
    assert mix.bus_uygula(KATMANLAR, {"music": {"solo": True, "mute": True}}) == []


def test_kanal_seviyesi_katman_kazancina_eklenir_ve_girdi_degismez():
    sonuc = mix.bus_uygula(KATMANLAR, {"music": {"gain_db": -6}, "effects": {"gain_db": 1.5}})
    assert [k.get("gain_db", 0) for k in sonuc] == [-9, 0, 3.5]
    assert KATMANLAR[0]["gain_db"] == -3 and KATMANLAR[2]["gain_db"] == 2
