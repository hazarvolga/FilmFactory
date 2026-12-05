"""mix.json `ducking`: miks plani duzeyinde muzik kanali diyalog kanalina gore sidechain ile bastirilir (ffmpeg calistirmadan)."""
import mix


def test_ducking_kaydi_yoksa_ya_da_kapaliysa_none():
    assert mix.ducking_ayar({}) is None
    assert mix.ducking_ayar({"ducking": {"acik": False, "duck_db": 12}}) is None
    assert mix.ducking_ayar({"ducking": "evet"}) is None


def test_ducking_varsayilanlari_doldurulur():
    d = mix.ducking_ayar({"ducking": {"acik": True}})
    assert d == {"acik": True, "duck_db": 10.0, "attack_ms": 20.0, "release_ms": 400.0, "esik": 0.03}


def test_ducking_degerleri_sinirlanir():
    d = mix.ducking_ayar({"ducking": {"acik": True, "duck_db": 99, "attack_ms": 0, "release_ms": 99999, "esik": 5}})
    assert d["duck_db"] == 30.0 and d["attack_ms"] == 1.0 and d["release_ms"] == 5000.0 and d["esik"] == 1.0


def test_duck_filtresi_tek_kaynak_cmd_duck_ile_ayni_oran():
    assert mix.duck_filtre(10) == "sidechaincompress=threshold=0.03:ratio=5:attack=20:release=400"
    assert mix.duck_filtre(2, attack_ms=35, release_ms=600, esik=0.05) == \
        "sidechaincompress=threshold=0.05:ratio=2:attack=35:release=600"


def test_ducking_kapaliyken_ana_graf_eski_cikti_ile_ayni():
    assert mix.ana_miks_grafi(["DX", "MX"]) == "[0:a][1:a]amix=inputs=2:normalize=0[o]"


def test_ducking_acikken_muzik_diyaloga_gore_bastirilir():
    d = mix.ducking_ayar({"ducking": {"acik": True, "duck_db": 12}})
    g = mix.ana_miks_grafi(["FX", "DX", "MX"], ducking=d)
    assert g == ("[1:a]asplit=2[dxk][dxsc];"
                 "[2:a][dxsc]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=400[mxd];"
                 "[0:a][dxk][mxd]amix=inputs=3:normalize=0[o]")


def test_diyalog_ya_da_muzik_yoksa_ducking_atlanir():
    d = mix.ducking_ayar({"ducking": {"acik": True}})
    assert mix.ana_miks_grafi(["MX", "FX"], ducking=d) == "[0:a][1:a]amix=inputs=2:normalize=0[o]"
    assert mix.ana_miks_grafi(["DX"], ducking=d) == "[0:a]amix=inputs=1:normalize=0[o]"


def test_ducking_ve_alt_bas_mono_birlikte():
    d = mix.ducking_ayar({"ducking": {"acik": True}})
    g = mix.ana_miks_grafi(["DX", "MX"], ducking=d, sub_mono=True)
    assert "[mxd]" in g and g.endswith("amix=inputs=2:normalize=0[o]")
    assert "[mixraw]asplit[slo][shi]" in g
