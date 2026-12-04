"""_renk.py: grade.json dogrulama, katman cozumu, guc gomulu LUT ve Look DNA baslangic onerisi (AI yok)."""
import json

import pytest

import _renk


def _film(tmp_path, shots=("sc01_sh01", "sc02_sh01")):
    film = tmp_path / "renk-film"
    (film / "03_previz").mkdir(parents=True)
    (film / "07_renk" / "luts").mkdir(parents=True)
    sl = {"shots": [{"id": s, "scene": int(s[2:4])} for s in shots]}
    (film / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")
    return film


def _cube(yol, n=2, deger=None):
    satirlar = ["TITLE \"t\"", f"LUT_3D_SIZE {n}", ""]
    for b in range(n):
        for g in range(n):
            for r in range(n):
                v = deger or (r / (n - 1), g / (n - 1), b / (n - 1))
                satirlar.append(f"{v[0]:.6f} {v[1]:.6f} {v[2]:.6f}")
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text("\n".join(satirlar) + "\n", encoding="utf-8")
    return yol


@pytest.mark.parametrize("kotu", ["../../x.cube", "/abs/x.cube", "07_renk/luts/../x.cube", "07_renk/luts/.onbellek/a.cube",
                                  "x.png", "07_renk/x.cube", "07_renk\\luts\\a.cube", "", 5])
def test_lut_yolu_kacis_reddedilir(kotu):
    with pytest.raises(_renk.RenkHatasi):
        _renk.lut_yolu_dogrula(kotu)


def test_lut_yolu_kisa_ad_normallesir():
    assert _renk.lut_yolu_dogrula("a.cube") == "07_renk/luts/a.cube"
    assert _renk.lut_yolu_dogrula("07_renk/luts/gece/b.cube") == "07_renk/luts/gece/b.cube"


@pytest.mark.parametrize("kotu", ["drawtext=text=x", "eq=contrast=1;movie=x", "eq=contrast=nan", "eq=contrast=9",
                                  "eq=contrast=1e2", "eq=hue=3", "colorbalance=rm=2", "eq=contrast=1,eq=gamma=1",
                                  "eq=contrast", "lut3d=file=x.cube", "eq=contrast=1:contrast=1.2"])
def test_extra_drawtext_reddedilir(kotu):
    with pytest.raises(_renk.RenkHatasi):
        _renk.extra_dogrula(kotu)


def test_extra_match_ciktisi_kabul():
    metin = "eq=contrast=1.1:brightness=0.02:saturation=0.9,colorbalance=rm=0.01:bm=-0.02"
    assert _renk.extra_dogrula(metin) == metin
    assert _renk.extra_dogrula("") == ""
    assert _renk.extra_ayristir(metin) == {"eq": {"contrast": 1.1, "brightness": 0.02, "saturation": 0.9},
                                           "colorbalance": {"rm": 0.01, "bm": -0.02}}


@pytest.mark.parametrize("grade", [[], {"x": 1}, {"default": {"cdl": {}}}, {"default": {"strength": 1.5}},
                                   {"teslim": "web"}, {"kaynak": "ajan"}, {"scenes": []}, {"shots": {"a": "b"}},
                                   {"default": {"strength": "yuksek"}}, {"default": {"lut": "../x.cube"}},
                                   {"scenes": {"bir": {}}}])
def test_dogrula_bilinmeyen_anahtar_ve_strength_sinir(grade):
    with pytest.raises(_renk.RenkHatasi):
        _renk.dogrula(grade)


def test_kayitsiz_shot_uyari_cokme_degil(tmp_path):
    film = _film(tmp_path)
    _cube(film / "07_renk" / "luts" / "a.cube")
    temiz, uyarilar = _renk.dogrula({"default": {"lut": "a.cube"}, "shots": {"zz": {"strength": 0.5}}}, film)
    assert temiz["default"]["lut"] == "07_renk/luts/a.cube"
    assert any("zz" in u for u in uyarilar)


def test_eksik_lut_dosyasi_uyari(tmp_path):
    film = _film(tmp_path)
    _, uyarilar = _renk.dogrula({"default": {"lut": "yok.cube"}}, film)
    assert any("yok.cube" in u for u in uyarilar)


def test_oku_yoksa_none(tmp_path):
    assert _renk.oku(_film(tmp_path)) == (None, [])


def test_oku_bozuk_json_renk_hatasi(tmp_path):
    film = _film(tmp_path)
    (film / "07_renk" / "grade.json").write_text("{bozuk", encoding="utf-8")
    with pytest.raises(_renk.RenkHatasi) as e:
        _renk.oku(film)
    assert e.value.kod == "bozuk"


def test_yaz_bak_alir(tmp_path):
    film = _film(tmp_path)
    _renk.yaz(film, {"default": {"strength": 0.5}})
    _renk.yaz(film, {"default": {"strength": 0.7}})
    bak = json.loads((film / "07_renk" / "grade.json.bak").read_text(encoding="utf-8"))
    assert bak["default"]["strength"] == 0.5
    assert _renk.oku(film)[0]["default"]["strength"] == 0.7


def test_yaz_gecersizde_dosya_degismez(tmp_path):
    film = _film(tmp_path)
    _renk.yaz(film, {"default": {"strength": 0.5}})
    with pytest.raises(_renk.RenkHatasi):
        _renk.yaz(film, {"default": {"extra": "drawtext=text=x"}})
    assert _renk.oku(film)[0]["default"]["strength"] == 0.5


def test_coz_katman_sirasi():
    g = {"default": {"lut": "07_renk/luts/a.cube", "strength": 0.8},
         "scenes": {"2": {"lut": "07_renk/luts/b.cube"}},
         "shots": {"sc02_sh01": {"extra": "eq=brightness=0.03"}}}
    assert _renk.coz(g, "sc01_sh01", 1) == {"lut": "07_renk/luts/a.cube", "strength": 0.8, "extra": "", "katman": "default"}
    c = _renk.coz(g, "sc02_sh01", 2)
    assert (c["lut"], c["strength"], c["extra"], c["katman"]) == ("07_renk/luts/b.cube", 0.8, "eq=brightness=0.03", "plan")
    assert _renk.coz(g, "sc02_sh02", "2")["katman"] == "sahne"
    assert _renk.coz({}, "x", 1)["lut"] is None


def test_lut_var_ve_teslim_coz():
    assert not _renk.lut_var({"default": {"strength": 1}})
    assert _renk.lut_var({"shots": {"a": {"lut": "07_renk/luts/a.cube"}}})
    assert _renk.teslim_coz({}) == "ic" and _renk.teslim_coz({"teslim": "davinci"}) == "davinci"


def test_karisik_lut_ozdeslik_ve_yarim(tmp_path):
    film = _film(tmp_path)
    _cube(film / "07_renk" / "luts" / "beyaz.cube", deger=(1.0, 1.0, 1.0))
    asil = _renk.karisik_lut(film, "07_renk/luts/beyaz.cube", 1.0)
    assert asil == film / "07_renk" / "luts" / "beyaz.cube"
    yarim = _renk.karisik_lut(film, "07_renk/luts/beyaz.cube", 0.5)
    assert yarim.name == "beyaz_s050.cube" and yarim.parent.name == ".onbellek"
    veri = [ln for ln in yarim.read_text().splitlines() if ln[:1].isdigit()]
    assert veri[0] == "0.500000 0.500000 0.500000"     # siyah kose: 0.5*1 + 0.5*0
    assert veri[-1] == "1.000000 1.000000 1.000000"
    sifir = _renk.karisik_lut(film, "07_renk/luts/beyaz.cube", 0.0)
    assert [ln for ln in sifir.read_text().splitlines() if ln[:1].isdigit()][1] == "1.000000 0.000000 0.000000"


def test_karisik_lut_eksik_dosya_hata(tmp_path):
    with pytest.raises(_renk.RenkHatasi):
        _renk.karisik_lut(_film(tmp_path), "07_renk/luts/yok.cube", 0.5)


def _dna(film, etiket="", sicaklik="", kontrast="", grade_lock=None):
    (film / "01_bible").mkdir(parents=True, exist_ok=True)
    dna = {"yonetmen_dili": {"referans_etiket": etiket},
           "isik_profili": {"sicaklik_tanim": sicaklik, "kontrast_duzeyi": kontrast}}
    (film / "01_bible" / "look_dna.json").write_text(json.dumps(dna), encoding="utf-8")
    if grade_lock is not None:
        (film / "continuity.json").write_text(json.dumps({"grade_lock": grade_lock}), encoding="utf-8")


def test_baslangic_oner_esleme(tmp_path):
    film = _film(tmp_path)
    _dna(film, "barok_chiaroscuro", "sicak tungsten", "yuksek")
    o = _renk.baslangic_oner(film)
    assert o["preset"] == "overcast_drama" and o["strength"] == 0.8
    assert o["params"]["temp"] == pytest.approx(-0.03 + 0.04)
    assert o["params"]["contrast"] == pytest.approx(1.18 + 0.08)
    _dna(film, "", "cool moonlight", "low", grade_lock="neutral natural color")
    o = _renk.baslangic_oner(film)
    assert o["preset"] == "neutral"
    assert o["params"]["temp"] == pytest.approx(-0.04) and o["params"]["contrast"] == pytest.approx(0.92)
    _dna(film, "", grade_lock="moody teal")
    assert _renk.baslangic_oner(film)["preset"] == "filmic_soft"


def test_baslangic_oner_dna_yok_ve_bozuk(tmp_path):
    film = _film(tmp_path)
    assert _renk.baslangic_oner(film)["preset"] == "filmic_soft"
    (film / "01_bible").mkdir()
    (film / "01_bible" / "look_dna.json").write_text("{bozuk", encoding="utf-8")
    o = _renk.baslangic_oner(film)
    assert o["preset"] == "filmic_soft" and o["gerekce"]
