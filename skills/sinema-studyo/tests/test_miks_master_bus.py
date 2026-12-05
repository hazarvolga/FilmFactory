"""mix.json `bus_durum.master`: ana cikis kanali seviyesi ve sessizi render sonunda uygulanir; kanal solo/sessiz mantigina karismaz."""
import mix

KATMANLAR = [{"file": "a.wav", "bus": "music"}, {"file": "b.wav", "bus": "dialogue"}]


def test_master_kaydi_yoksa_notr():
    assert mix.master_ayar(None) == {"gain_db": 0.0, "mute": False}
    assert mix.master_ayar({"music": {"mute": True}}) == {"gain_db": 0.0, "mute": False}
    assert mix.master_ayar({"master": {"gain_db": "x"}}) == {"gain_db": 0.0, "mute": False}


def test_master_degerleri_sinirlanir():
    assert mix.master_ayar({"master": {"gain_db": -99}})["gain_db"] == -60.0
    assert mix.master_ayar({"master": {"gain_db": 40, "mute": True}}) == {"gain_db": 12.0, "mute": True}


def test_master_kanal_bus_uygulamasina_karismaz():
    assert mix.bus_uygula(KATMANLAR, {"master": {"solo": True, "mute": True, "gain_db": -6}}) == KATMANLAR


def test_notr_master_grafi_degistirmez():
    assert mix.ana_miks_grafi(["DX"], master={"gain_db": 0.0, "mute": False}) == "[0:a]amix=inputs=1:normalize=0[o]"


def test_master_seviyesi_grafin_sonunda():
    g = mix.ana_miks_grafi(["DX", "MX"], sub_mono=True, master={"gain_db": -3.5, "mute": False})
    assert g.endswith(";[mixout]volume=-3.5dB[o]")
    assert "amix=inputs=2:normalize=0[mixout]" in g


def test_master_sessiz_sifir_kazanc():
    g = mix.ana_miks_grafi(["DX"], master={"gain_db": -3.0, "mute": True})
    assert g == "[0:a]amix=inputs=1:normalize=0[mixout];[mixout]volume=0[o]"
