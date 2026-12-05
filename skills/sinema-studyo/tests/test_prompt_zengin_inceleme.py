"""Bütün dal incelemesinin Important bulguları (I2-I6, I8, I9) için regresyon testleri. Model ve runner sahtedir."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _look_dna  # noqa: E402
import _prompt_zengin as pz  # noqa: E402
from test_prompt_zengin import BOLUMLER, CONT, PLAN, _film, _plan, _yanit  # noqa: E402


def _bol(k):
    return k["bolumler"]


# ---------------------------------------------------------------- I8 grain yalniz goruntu baglaminda

def test_i8_ahsap_ve_kum_grain_ifadeleri_korunur():
    for masum in ("Light rakes across the grain of the oak planks.", "Sand grain glints on the deck.",
                  "Rice grains spill from a sack.", "The wood grain catches the light."):
        assert pz.renk_temizle(masum) == (masum, []), masum


def test_i8_goruntu_grain_ifadeleri_silinir():
    for kirli in ("Add subtle grain to the image.", "A grainy texture over the frame.", "Heavy film grain throughout."):
        metin, silinen = pz.renk_temizle(kirli + " Deep black.")
        assert silinen and metin == "Deep black.", kirli


# ---------------------------------------------------------------- I9 renk tonu, Kelvin, yasakli terimler, DP adlari

def test_i9_renk_tonu_ifadeleri_silinir_isik_rengi_kalir():
    for kirli in ("A warm amber tint covers the hold.", "Desaturated palette throughout.", "Muted teal tones everywhere.",
                  "A green color cast over the faces."):
        metin, silinen = pz.renk_temizle(kirli + " Warm amber lamplight grazes the wood.")
        assert silinen and metin == "Warm amber lamplight grazes the wood.", kirli
    assert pz.renk_temizle("Warm amber lamplight grazes the wood.")[1] == []


def test_i9_kelvin_gozlenebilir_karsiliga_cevrilir(tmp_path):
    film = _film(tmp_path)
    k = pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit())
    isik = _bol(k)["lighting_atmosphere"]
    assert "2000K" not in k["metin"] and "candlelight" in isik
    assert any("2000K" in u for u in k["uyarilar"])


def test_i9_dp_adi_ekipman_ve_film_yasakli_terimleri_temizlenir(tmp_path):
    film = _film(tmp_path)
    yol = film / _look_dna.DNA_REL
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps({"yasakli_terimler": ["neon"]}), encoding="utf-8")
    isik = "Roger Deakins style low-key light. A neon glow from the hatch, 4:1 contrast ratio, deep blacks."
    k = pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit({**BOLUMLER,
                                                             "lighting_atmosphere": isik + " " + BOLUMLER["lighting_atmosphere"]}))
    assert "Deakins" not in k["metin"] and "neon" not in k["metin"].lower() and "4:1" not in k["metin"]
    assert any("Deakins" in u for u in k["uyarilar"])


def test_i9_avoid_bolumu_cevrilmez(tmp_path):
    film = _film(tmp_path)
    k = pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit({**BOLUMLER, "avoid": "no 5600K daylight, no film grain, " + BOLUMLER["avoid"]}))
    assert "no 5600K daylight" in _bol(k)["avoid"]


def test_i9_istem_kelvin_istemez_gozlenebilir_isik_ister():
    assert "Kelvin" not in pz.ALANLAR.split("Hard rules:")[0]
    assert "observable" in pz.ALANLAR and "Kelvin" in pz.ALANLAR.split("Hard rules:")[1]   # yalniz yasak olarak


def test_i9_yasakli_terim_listesi_imzaya_girer(tmp_path):
    film = _film(tmp_path)
    plan = _plan(film)
    once = pz.girdi_imzasi(pz.girdi_kur(film, plan))
    yol = film / _look_dna.DNA_REL
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps({"yasakli_terimler": ["neon"]}), encoding="utf-8")
    assert pz.girdi_imzasi(pz.girdi_kur(film, plan)) != once


# ---------------------------------------------------------------- I2 elle kayit model cagrisi surerken ezilmez

def test_i2_toplu_bayat_yolu_cagri_sirasinda_yazilan_elle_kaydi_ezmez(tmp_path, monkeypatch, capsys):
    import prompt
    film = _film(tmp_path)

    def yonetmen_araya_girer(govde, gonder=None):
        pz.elle_kaydet(film, "sc01_sh01", "Close-up of the slit.\n\nSubject & Action: Yonetmenin elle metni.")
        return _yanit()

    monkeypatch.setattr(pz, "llm_cagir", yonetmen_araya_girer)
    rc = prompt.main(["zenginlestir", str(film), "--hepsi", "--bayat", "--yaz", "--yeniden", "--json"])
    p = json.loads(capsys.readouterr().out)["planlar"][0]
    kayit = _plan(film)["prompt_zengin"]
    assert rc == 0 and kayit["kaynak"] == "elle" and "Yonetmenin elle metni." in kayit["metin"]
    assert p["durum"] == "var" and p["yazildi"] is False and any("elle" in u for u in p["uyarilar"])


def test_i2_kaydet_elle_koru_kilit_altinda_denetler(tmp_path):
    film = _film(tmp_path)
    pz.elle_kaydet(film, "sc01_sh01", "Close-up.\n\nSubject & Action: Elle.")
    model = pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit())
    with pytest.raises(pz.ElleKorunduHatasi):
        pz.kaydet(film, "sc01_sh01", model, yeniden=True, var_olani_koru=True, elle_koru=True)
    assert _plan(film)["prompt_zengin"]["kaynak"] == "elle"
    pz.kaydet(film, "sc01_sh01", model, yeniden=True, var_olani_koru=True)          # tek plan "otomatige don" ezer
    assert _plan(film)["prompt_zengin"]["kaynak"] == "model"


# ---------------------------------------------------------------- I3 sarmalanmis elle metin

@pytest.mark.parametrize("isaret", ["integrated_multimodal_description: [Shot 1] x", "overall_soundscape: rain",
                                    "non_diegetic_music: N/A", "<Picture 1> (from [Shot 1]) is fully referenced."])
def test_i3_elle_metin_h3_alanlari_tasirsa_reddedilir(tmp_path, isaret):
    film = _film(tmp_path)
    with pytest.raises(pz.ZenginPromptHatasi) as e:
        pz.elle_kaydet(film, "sc01_sh01", f"Close-up of the slit.\n{isaret}")
    assert e.value.kod == 422 and "H3" in e.value.mesaj and "prompt_zengin" not in _plan(film)


def test_i3_prompt_kur_zaten_sarmalanmis_zengin_metni_ikinci_kez_sarmaz(tmp_path):
    import cekim_kuyrugu
    film = _film(tmp_path)
    kayit = pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit())
    sarmali = cekim_kuyrugu._h3_sarmala(kayit["metin"], _plan(film), json.loads((film / "continuity.json").read_text()))
    pz.kaydet(film, "sc01_sh01", {**kayit, "metin": sarmali})
    p = cekim_kuyrugu.prompt_kur(_plan(film), json.loads((film / "continuity.json").read_text()), film=film)
    assert p.count("integrated_multimodal_description:") == 1 and p.count("overall_soundscape:") == 1


# ---------------------------------------------------------------- I5 kurucunun belirlenimci kilitleri zengin yolda

def _cont_oku(film):
    return json.loads((film / "continuity.json").read_text(encoding="utf-8"))


def _kilitli_film(tmp_path):
    cont = json.loads(json.dumps(CONT))
    cont["characters"]["golgedeki_gozcu"]["ref_mod"] = "01_bible/referans/gozcu_coklu.png"
    cont["spatial_layouts"] = {"kalyon_ambari": "Crates line the port side; the hatch ladder stands at the stern end."}
    cont["asset_states"] = {"ortu_yirtik": "the tarp has a fresh tear along its lower edge"}
    return _film(tmp_path, plan={**PLAN, "asset_state": "ortu_yirtik"}, cont=cont)


def _zengin_prompt(film, **kw):
    import cekim_kuyrugu
    pz.kaydet(film, "sc01_sh01", pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit()))
    return cekim_kuyrugu.prompt_kur(_plan(film), _cont_oku(film), film=film, **kw)


def test_i5_zengin_yol_referans_durum_yerlesim_insan_ve_fizik_kilitlerini_tasir(tmp_path):
    import cekim_kuyrugu
    p = _zengin_prompt(_kilitli_film(tmp_path))
    assert "Reference lock: golgedeki_gozcu" in p and "as seen in picture 1" in p
    assert "tarp has a fresh tear" in p and "hatch ladder stands at the stern end" in p
    assert "Realistic matte skin" in p and cekim_kuyrugu.GERCEK_DUNYA_FIZIK_KILIDI in p
    assert p.index("hatch ladder") < p.index("Avoid / Negative constraints:")          # kilitler Avoid'dan once
    assert p.count("integrated_multimodal_description:") == 1


def test_i5_fantastik_profilde_fizik_kilidi_yok(tmp_path):
    import cekim_kuyrugu
    film = _kilitli_film(tmp_path)
    cont = _cont_oku(film)
    (film / "continuity.json").write_text(json.dumps({**cont, "fizik_profili": "fantastik"}), encoding="utf-8")
    assert cekim_kuyrugu.GERCEK_DUNYA_FIZIK_KILIDI not in _zengin_prompt(film)


@pytest.mark.parametrize("degisim", [
    lambda c: {**c, "spatial_layouts": {"kalyon_ambari": "The hatch is now at the bow."}},
    lambda c: {**c, "asset_states": {"ortu_yirtik": "the tarp is burnt"}},
    lambda c: {**c, "fizik_profili": "fantastik"},
    lambda c: {**c, "characters": {"golgedeki_gozcu": {**c["characters"]["golgedeki_gozcu"], "ref_mod": "baska.png"}}},
])
def test_i5_kilit_girdileri_imzaya_girer(tmp_path, degisim):
    film = _kilitli_film(tmp_path)
    once = pz.girdi_imzasi(pz.girdi_kur(film, _plan(film)))
    (film / "continuity.json").write_text(json.dumps(degisim(_cont_oku(film))), encoding="utf-8")
    assert pz.girdi_imzasi(pz.girdi_kur(film, _plan(film))) != once


def test_i5_sozluk_varlik_durumu_python_repr_olarak_gitmez(tmp_path):
    cont = {**json.loads(json.dumps(CONT)), "asset_states": {"ortu": {"sc01": "torn", "sc02": "burnt"}}}
    film = _film(tmp_path, plan={**PLAN, "asset_state": "ortu"}, cont=cont)
    girdi = pz.girdi_kur(film, _plan(film))
    assert "{'" not in json.dumps(girdi["kimlikler"]["asset_states"]) and "torn" in girdi["kimlikler"]["asset_states"][0]


# ---------------------------------------------------------------- I4 7000 siniri son sarmali metinde kesin

H3_MAKS = 7000


def _uzun_bolumler():
    uzun = "The hidden watcher holds a steady gaze while dust drifts across the narrow slit in the dark hold. "
    return {**BOLUMLER, **{k: BOLUMLER[k] + " " + uzun * 16
                           for k in ("subject_action", "environment", "lighting_atmosphere", "image_quality")},
            "avoid": BOLUMLER["avoid"].rstrip(".") + ", " + ", ".join(f"no artefact {i}" for i in range(120))}


def test_i4_zengin_yol_sarmalayici_ve_kuyrukla_birlikte_7000i_asmaz(tmp_path):
    import cekim_kuyrugu
    film = _film(tmp_path, plan={**PLAN, "keyframe": "a.png", "end_keyframe": "b.png", "audio": "creaking wood " * 40})
    pz.kaydet(film, "sc01_sh01", pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit(_uzun_bolumler())))
    ek = 400
    p = cekim_kuyrugu.prompt_kur(_plan(film), _cont_oku(film), film=film, ek_uzunluk=ek)
    assert len(p) + ek <= H3_MAKS and "Continuity lock:" in p and "Avoid / Negative constraints:" in p


def test_i4_elle_kayit_sinira_yakinsa_sarmali_metin_kisaltilir(tmp_path):
    import cekim_kuyrugu
    film = _film(tmp_path, plan={**PLAN, "keyframe": "a.png"})
    cumle = "The watcher stares from the dark slit while dust drifts. "
    pz.elle_kaydet(film, "sc01_sh01", (cumle * 200)[:6990])
    p = cekim_kuyrugu.prompt_kur(_plan(film), _cont_oku(film), film=film)
    assert len(p) <= H3_MAKS and p.count("integrated_multimodal_description:") == 1


def test_i4_sinirla_sonunda_kesin_denetim():
    b = {**_uzun_bolumler(), "sureklilik": "character x: " + "very long lock text " * 300}
    sonuc = pz._sinirla(b, [], sinir=3000)
    assert len(pz.metin_kur(sonuc)) <= 3000


def test_i4_kuyruk_satiri_olan_yeniden_kurulum_siniri_asmaz(tmp_path):
    import cekim_kuyrugu
    film = _film(tmp_path)
    pz.kaydet(film, "sc01_sh01", pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit(_uzun_bolumler())))
    kuyruk = "motion_continuity: " + "continue the exact movement " * 20
    p = {"take": "sc01_sh01__h3__s42__abc1234__a6", "seed": 42, "kuyruk_s": 1.0, "kuyruk_satiri": kuyruk, "end": None,
         "ref": None, "kuyruk_ref": False}
    sonuc = cekim_kuyrugu.plan_yeniden_kur(p, _plan(film), _cont_oku(film), film=film)
    assert len(sonuc["prompt"]) <= H3_MAKS and sonuc["prompt"].endswith(kuyruk)
