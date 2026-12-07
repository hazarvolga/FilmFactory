"""H3 prompt zenginlestirme cekirdegi (_prompt_zengin): girdi imzasi, bolum birlestirme, sureklilik kilidi, LOOK=0,
sinirlar, kayit ve CLI. Model cagrisi her testte sahtedir; canli film verisine dokunulmaz."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _prompt_zengin as pz  # noqa: E402

CONT = {
    "characters": {"golgedeki_gozcu": {"description": "hidden watcher, only deep-set human eyes visible in darkness",
                                        "tr": "Gölgedeki gözcü", "tur": "insan"}},
    "locations": {"kalyon_ambari": {"description": "17th-century Ottoman galleon cargo hold, stacked oak crates, tarred sailcloth",
                                    "tr": "Kalyon ambarı (1670)"}},
    "time_of_day": {"gece_yarisi": {"description": "midnight, single distant oil lantern", "tr": "Gece yarısı"}},
    "objects": {"sandik": {"description": "rough-hewn dark oak cargo crate", "tr": "Sandık"}},
}
PLAN = {
    "id": "sc01_sh01", "engine": "h3", "scene": 1, "duration_s": 5,
    "action": "Kutu/Örtü ardından bakan tekinsiz gözler: zifiri karanlık yarığın içinden izleyiciye bakan gölgeli figürün gözlerine kamera yaklaşımı.",
    "size": "CU to ECU", "angle": "eye-level, straight-on", "move": "slow push-in",
    "characters": ["golgedeki_gozcu"], "location": "kalyon_ambari", "time": "gece_yarisi", "props": ["sandik"],
}

# Model yaniti fikstur'u: ilk cumleler testlerin aradigi ifadeler; ekler ayrinti oz-denetimini gecirir (Gemini yarisi).
BOLUMLER = {
    "kadraj": "Close-up pushing slowly into an extreme close-up, straight-on eye-level framing, 85mm anamorphic lens, 2.39:1, f/2.0. "
              "Foreground cloth fibers and splintered oak edges melt into soft dark blur while razor-sharp focus locks onto "
              "a pair of unsettling human eyes deep inside the pitch-black gap between the stacked crates.",
    "subject_etiket": "Shadowed Watcher",
    "subject_action": "A hidden figure behind crates — only sharp human eyes visible, staring into the lens. Almost the "
                      "entire face is swallowed by shadow; only the faint bridge of a weathered nose and subtle creases "
                      "around the eyelids remain visible. The eyes hold a quiet, calculating stare with natural dark irises "
                      "and faint moisture on the cornea, and they narrow slightly.",
    "environment_etiket": "Galleon Hold at Midnight",
    "environment": "Rough oak crate planks and tarred sailcloth form a narrow dark slit. Dust motes drift. Damp coarse "
                   "burlap folds hang on the other side of the opening, and the old wood shows salt stains, worn nail "
                   "heads and splintered edges around the irregular gap.",
    "lighting_atmosphere": "Low-key chiaroscuro, a faint warm 2000K lantern sliver grazes the wood, teal and orange grade, "
                           "deep blacks. Everything else inside the gap drops into deep nocturnal shadow, with no overhead "
                           "light and no fill. Two tiny wet catchlights sit in the pupils, and faint dust glows where the "
                           "sliver crosses the narrow opening of the hold.",
    "camera_motion": "Slow steady push-in toward the slit, one continuous take, zero shake. The camera creeps closer at an "
                     "even pace until the watching eyes fill the tight gap, gliding level with the eyes while the dust "
                     "keeps floating across the dark foreground.",
    "end_state": "The eyes fill the gap and narrow by a millimetre while the camera settles at the slit; the tiny warm "
                 "catchlights have shifted slightly and the drifting dust hangs almost still.",
    "image_quality": "Photorealistic live-action cinema footage, crisp tactile textures, zero artificial film grain. "
                     "Weathered sailcloth weave, rough splintered oak, fine skin creases and wet corneal reflections stay "
                     "crisp, with natural high dynamic range and deep clean blacks.",
    "avoid": "No glowing eyes, no film grain, no modern boxes, no monster face, no fully lit face, no plastic tarps, "
             "no deformed eyes, no bright fill light.",
}


def _yanit(bolumler=None, bitis="stop", ham=None):
    icerik = ham if ham is not None else json.dumps(bolumler or BOLUMLER)
    return {"choices": [{"message": {"content": icerik}, "finish_reason": bitis}]}


def _film(tmp_path, plan=None, cont=None, aspect="2.39:1", ek_plan=()):
    film = tmp_path / "deneme"
    (film / "03_previz").mkdir(parents=True)
    (film / "02_senaryo").mkdir(parents=True)
    shots = [plan or dict(PLAN), *ek_plan]
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"aspect": aspect, "shots": shots}, ensure_ascii=False),
                                                     encoding="utf-8")
    (film / "continuity.json").write_text(json.dumps(cont or CONT, ensure_ascii=False), encoding="utf-8")
    sahne = {"id": "s01", "no": 1, "baslik": "Ambar", "olay": "Kamera yarığa yaklaşır; gözler bakar.", "planlar": ["sc01_sh01"]}
    (film / "02_senaryo" / "senaryo.json").write_text(json.dumps({"sahneler": [sahne]}, ensure_ascii=False), encoding="utf-8")
    return film


def _plan(film, sid="sc01_sh01"):
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    return next(s for s in sl["shots"] if s["id"] == sid)


# ---------------------------------------------------------------- girdi ve imza

def test_imza_belirlenimci_ve_yalniz_girdiyle_degisir(tmp_path):
    film = _film(tmp_path)
    plan = _plan(film)
    a = pz.girdi_imzasi(pz.girdi_kur(film, plan))
    assert a == pz.girdi_imzasi(pz.girdi_kur(film, plan)) and len(a) == 64
    assert pz.girdi_imzasi(pz.girdi_kur(film, {**plan, "keyframe": "x.png", "prompt_zengin": {"metin": "y"}})) == a
    assert pz.girdi_imzasi(pz.girdi_kur(film, {**plan, "action": "Başka bir eylem."})) != a
    cont = json.loads(json.dumps(CONT))
    cont["locations"]["kalyon_ambari"]["description"] = "a different hold"
    (film / "continuity.json").write_text(json.dumps(cont), encoding="utf-8")
    assert pz.girdi_imzasi(pz.girdi_kur(film, plan)) != a


def test_girdi_sahne_metni_kimlik_tarifleri_ve_oran_tasir(tmp_path):
    film = _film(tmp_path)
    g = pz.girdi_kur(film, _plan(film))
    assert "yarığa yaklaşır" in g["sahne"] and g["aspect"] == "2.39:1" and g["sure_s"] == 5
    assert g["kimlikler"]["characters"][0]["id"] == "golgedeki_gozcu"
    assert "galleon" in g["kimlikler"]["location"]["tarif"] and "midnight" in g["kimlikler"]["time"]["tarif"]
    assert g["kimlikler"]["objects"][0]["id"] == "sandik"


def test_kayitsiz_kimlik_hata_verir(tmp_path):
    film = _film(tmp_path, plan={**PLAN, "characters": ["uydurma"]})
    with pytest.raises(pz.ZenginPromptHatasi) as e:
        pz.girdi_kur(film, _plan(film))
    assert "uydurma" in e.value.mesaj


# ---------------------------------------------------------------- uretim ve birlestirme

def test_bolumler_sabit_sirada_baslikli_birlesir(tmp_path):
    film = _film(tmp_path)
    k = pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit())
    m = k["metin"]
    sira = [m.index(b) for b in ("Continuity lock:", "Close-up pushing slowly", "Subject & Action (Shadowed Watcher):",
                                 "Environment (Galleon Hold at Midnight):", "Camera Motion & Dynamics:",
                                 "Lighting & Atmosphere:", "Image Quality:", "Avoid / Negative constraints:")]
    assert sira == sorted(sira) and m.startswith("Continuity lock:")
    assert k["kaynak"] == "model" and k["girdi_imzasi"] == pz.girdi_imzasi(pz.girdi_kur(film, _plan(film)))
    assert set(pz.BOLUM_ANAHTARLARI) <= set(k["bolumler"])


def test_sureklilik_kilidi_kodla_eklenir_model_yazmasa_da(tmp_path):
    film = _film(tmp_path)
    m = pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit())["metin"]
    kilit = next(s for s in m.split("\n\n") if s.startswith("Continuity lock:"))
    for parca in ("golgedeki_gozcu", "deep-set human eyes", "kalyon_ambari", "Ottoman galleon", "gece_yarisi", "midnight"):
        assert parca in kilit


def test_kamera_bolumu_bitis_durumu_sure_ve_oran_tasir(tmp_path):
    film = _film(tmp_path)
    m = pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit())["metin"]
    kamera = next(s for s in m.split("\n\n") if s.startswith("Camera Motion & Dynamics:"))
    assert "End state: The eyes fill the gap" in kamera and "Duration: 5 seconds." in kamera
    assert "Aspect ratio 2.39:1, one continuous take." in kamera


def test_sistem_istemi_capp_referanslarindan_beslenir(tmp_path):
    film = _film(tmp_path)
    govdeler = []
    pz.uret(film, "sc01_sh01", gonder=lambda g: govdeler.append(g) or _yanit())
    sistem = govdeler[0]["messages"][0]["content"]
    assert "dominant physical change" in sistem and "Avoid keyword soup" in sistem and "AI Video Prompt Card" in sistem


def test_oz_denetim_duserse_geri_bildirimle_bir_kez_yeniden_yazdirir(tmp_path):
    film = _film(tmp_path)
    kotu = {**BOLUMLER, "camera_motion": "Static locked-off camera with a slow push-in. " + BOLUMLER["camera_motion"]}
    yanitlar, govdeler = [_yanit(kotu), _yanit()], []
    k = pz.uret(film, "sc01_sh01", gonder=lambda g: govdeler.append(g) or yanitlar.pop(0))
    assert len(govdeler) == 2 and "Self-check failed" in govdeler[1]["messages"][-1]["content"]
    assert govdeler[1]["messages"][-2]["role"] == "assistant"
    assert k["oz_denetim"] == {"tur": 2, "ilk_tur_hatalari": ["kamera_celiski"]}
    assert any("Öz-denetim ilk turda" in u for u in k["uyarilar"])


def test_oz_denetim_iki_kez_duserse_kayit_yok_kurucuya_doner(tmp_path, capsys):
    import prompt
    film = _film(tmp_path)
    kotu = {**BOLUMLER, "subject_action": "The figure stands, then turns, then finally runs away."}
    with pytest.raises(pz.OzDenetimHatasi) as e:
        pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit(kotu))
    assert e.value.kod == 422 and "kurucu" in e.value.mesaj
    yol = tmp_path / "kotu.json"
    yol.write_text(json.dumps(kotu), encoding="utf-8")
    rc = prompt.main(["zenginlestir", str(film), "--plan", "sc01_sh01", "--yaz", "--json", "--kayitli-yanit", str(yol)])
    out = json.loads(capsys.readouterr().out)
    assert rc == 1 and out["planlar"][0]["durum"] == "hata" and "prompt_zengin" not in _plan(film)
    son = out["planlar"][0]["son_deneme"]
    assert son["subject_action"] == kotu["subject_action"] and son["camera_motion"] == kotu["camera_motion"]
    assert e.value.son_deneme["subject_action"] == kotu["subject_action"]
    assert "son_deneme" not in json.dumps(_plan(film))                                # plan kaydina yazilmaz


def test_oz_denetim_dususu_duz_ciktida_kisaltilmis_son_deneme(tmp_path, capsys):
    import prompt
    film = _film(tmp_path)
    uzun = "The figure stands, then turns, then finally runs away. " + "Dust drifts slowly in the hold. " * 20
    yol = tmp_path / "kotu.json"
    yol.write_text(json.dumps({**BOLUMLER, "subject_action": uzun}), encoding="utf-8")
    prompt.main(["zenginlestir", str(film), "--plan", "sc01_sh01", "--kayitli-yanit", str(yol)])
    cikti = capsys.readouterr().out
    satir = next(s for s in cikti.splitlines() if "son deneme" in s and "subject_action" in s)
    assert "then turns" in satir and len(satir) < 260 and satir.rstrip().endswith("…")


def test_istem_yalniz_kayitli_kimlikleri_verir_ve_uydurmayi_yasaklar(tmp_path):
    film = _film(tmp_path)
    govdeler = []
    pz.uret(film, "sc01_sh01", gonder=lambda g: govdeler.append(g) or _yanit())
    sistem = govdeler[0]["messages"][0]["content"]
    kullanici = govdeler[0]["messages"][1]["content"]
    assert "Never invent" in sistem and "golgedeki_gozcu" in kullanici and "sandik" in kullanici
    assert govdeler[0]["response_format"]["json_schema"]["strict"] is True


def test_uzun_tire_temizlenir(tmp_path):
    film = _film(tmp_path)
    m = pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit())["metin"]
    assert "—" not in m and "behind crates, only sharp" in m


def test_look0_temiz_kaynak_ve_olumlu_renk_ifadesi_temizlenir(tmp_path):
    film = _film(tmp_path)
    k = pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit())
    bol = dict(s.split(":", 1) for s in k["metin"].split("\n\n")[1:])
    assert "teal and orange" not in bol["Lighting & Atmosphere"] and "amber glow" in bol["Lighting & Atmosphere"]
    assert "no film grain" in bol["Image Quality"] and "no LUT look" in bol["Image Quality"]
    assert "no film grain" in bol["Avoid / Negative constraints"].lower()
    assert any("teal and orange" in u for u in k["uyarilar"])


def test_ahsap_damari_grain_sayilmaz_ve_silme_cumleyi_bozmaz():
    metin, silinen = pz.renk_temizle("The lantern sways, so the shadow on the wood grain shifts. Deep black.")
    assert silinen == [] and "wood grain" in metin
    metin, silinen = pz.renk_temizle("The lantern sways with the ship, a teal and orange grade covers it. Deep black.")
    assert silinen == ["teal and orange"] and metin == "The lantern sways with the ship. Deep black."


def test_kadraj_lens_verirse_capture_lens_ifadesi_kilitten_cikar(tmp_path):
    cont = {**CONT, "capture_lock": "Shot on a large-format digital cinema camera, 35mm lens feel, natural motion blur"}
    film = _film(tmp_path, cont=cont)
    kilit = pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit())["bolumler"]["sureklilik"]
    assert "35mm" not in kilit and "large-format digital cinema camera, natural motion blur" in kilit
    lenssiz = {**BOLUMLER, "kadraj": BOLUMLER["kadraj"].replace("85mm anamorphic lens, ", "")}
    k2 = pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit(lenssiz))
    assert "35mm lens feel" in k2["bolumler"]["sureklilik"]


def test_bozuk_yanitta_bir_kez_yeniden_dener(tmp_path):
    film = _film(tmp_path)
    yanitlar = [_yanit(ham="{bozuk"), _yanit()]
    k = pz.uret(film, "sc01_sh01", gonder=lambda g: yanitlar.pop(0))
    assert k["metin"] and yanitlar == []


def test_iki_bozuk_yanitta_hata(tmp_path):
    film = _film(tmp_path)
    eksik = {k: v for k, v in BOLUMLER.items() if k != "camera_motion"}
    with pytest.raises(pz.ZenginPromptHatasi) as e:
        pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit(eksik))
    assert e.value.kod == 502


def test_kesilen_yanit_gecersiz_sayilir(tmp_path):
    film = _film(tmp_path)
    yanitlar = [_yanit(bitis="length"), _yanit()]
    assert pz.uret(film, "sc01_sh01", gonder=lambda g: yanitlar.pop(0))["metin"]


def test_karaktersiz_planda_insan_figuru_uyarisi(tmp_path):
    plan = {**PLAN, "characters": [], "action": "Bos ambar, toz zerrecikleri."}
    film = _film(tmp_path, plan=plan)
    k = pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit({**BOLUMLER,
                                                             "environment": "No people in the hold. " + BOLUMLER["environment"]}))
    assert any("insan" in u for u in k["uyarilar"])
    insansiz = json.loads((Path(__file__).resolve().parent.parent / "references" / "prompt-ornek-gunduz-dis.json")
                          .read_text(encoding="utf-8"))["cikti"]                      # karaktersiz ornek cikti
    k2 = pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit(insansiz))
    assert not any("insan" in u for u in k2["uyarilar"])


def test_7000_karakter_siniri(tmp_path):
    film = _film(tmp_path)
    uzun = {**BOLUMLER, "environment": BOLUMLER["environment"] + " Splintered oak planks frame the slit." * 250}
    k = pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit(uzun))
    assert len(k["metin"]) <= pz.MAKS_KARAKTER and "Continuity lock:" in k["metin"] and "Avoid / Negative constraints:" in k["metin"]
    assert any("kısaltıldı" in u for u in k["uyarilar"])


def test_model_erisilemezse_503(tmp_path):
    film = _film(tmp_path)

    def kapali(_g):
        raise OSError("baglanti yok")
    with pytest.raises(pz.ZenginPromptHatasi) as e:
        pz.uret(film, "sc01_sh01", gonder=kapali)
    assert e.value.kod == 503


# ---------------------------------------------------------------- kayit

def test_yaz_kayit_ekler_yedek_alir_override_a_dokunmaz(tmp_path):
    film = _film(tmp_path, plan={**PLAN, "prompt_override": "yonetmenin metni"})
    k = pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit())
    pz.kaydet(film, "sc01_sh01", k)
    plan = _plan(film)
    assert plan["prompt_zengin"]["metin"] == k["metin"] and plan["prompt_override"] == "yonetmenin metni"
    assert list((film / "03_previz").glob("shotlist.json.*.v1.bak"))


def test_var_olan_kayit_yeniden_olmadan_ezilmez(tmp_path):
    film = _film(tmp_path)
    pz.kaydet(film, "sc01_sh01", pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit()))
    with pytest.raises(pz.ZenginPromptHatasi) as e:
        pz.kaydet(film, "sc01_sh01", {"metin": "yeni"}, yeniden=False, var_olani_koru=True)
    assert e.value.kod == 409
    pz.kaydet(film, "sc01_sh01", {**_plan(film)["prompt_zengin"], "metin": "yeni"}, yeniden=True, var_olani_koru=True)
    assert _plan(film)["prompt_zengin"]["metin"] == "yeni"


def test_elle_kayit_kaynak_elle_ve_imza_guncel(tmp_path):
    film = _film(tmp_path)
    metin = "Close-up.\n\nSubject & Action: eyes.\n\nCamera Motion & Dynamics: push-in.\n\nImage Quality: clean."
    k = pz.elle_kaydet(film, "sc01_sh01", metin)
    assert k["kaynak"] == "elle" and k["girdi_imzasi"] == pz.girdi_imzasi(pz.girdi_kur(film, _plan(film)))
    assert k["bolumler"]["subject_action"] == "eyes." and k["bolumler"]["kadraj"] == "Close-up."
    with pytest.raises(pz.ZenginPromptHatasi):
        pz.elle_kaydet(film, "sc01_sh01", "  ")
    with pytest.raises(pz.ZenginPromptHatasi):
        pz.elle_kaydet(film, "sc01_sh01", "x" * (pz.MAKS_KARAKTER + 1))


def test_tazelik_durumu(tmp_path):
    film = _film(tmp_path)
    assert pz.tazelik(film, _plan(film)) == "yok"
    pz.kaydet(film, "sc01_sh01", pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit()))
    assert pz.tazelik(film, _plan(film)) == "taze" and pz.taze_kayit(film, _plan(film))
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    sl["shots"][0]["action"] = "Degisti."
    (film / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")
    assert pz.tazelik(film, _plan(film)) == "bayat" and pz.taze_kayit(film, _plan(film)) is None


# ---------------------------------------------------------------- hedef secimi (pilot icin)

def test_bayat_hedefleri_eksik_ve_bayat_model_kaydi_elle_degil(tmp_path):
    ek = [{**PLAN, "id": "sc01_sh02"}, {**PLAN, "id": "sc01_sh03"}, {**PLAN, "id": "sc01_sh04"},
          {**PLAN, "id": "kod1", "engine": "kod"}]
    film = _film(tmp_path, ek_plan=ek)
    pz.kaydet(film, "sc01_sh02", pz.uret(film, "sc01_sh02", gonder=lambda g: _yanit()))
    pz.kaydet(film, "sc01_sh03", {**pz.uret(film, "sc01_sh03", gonder=lambda g: _yanit()), "girdi_imzasi": "eski"})
    pz.elle_kaydet(film, "sc01_sh04", "Close-up.")
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    sl["shots"][3]["prompt_zengin"]["girdi_imzasi"] = "eski"
    (film / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")
    hedef, atlanan = pz.hedefler(film, hepsi=True, bayat=True)
    assert [s["id"] for s in hedef] == ["sc01_sh01", "sc01_sh03"]
    assert any("sc01_sh04" in u and "elle" in u for u in atlanan)


# ---------------------------------------------------------------- model secimi

def test_model_secimi_ayar_sonra_qwen_sonra_ilk_hazir(tmp_path, monkeypatch):
    ayar = tmp_path / "config.json"
    monkeypatch.setenv("SINEMA_CONFIG", str(ayar))
    sunucu = [{"id": "m/gemma", "capabilities": ["chat"], "state": "ready"},
              {"id": "mlx-community/Qwen3-Coder-30B-A3B-Instruct-4bit", "capabilities": ["chat"], "state": "unloaded"}]
    monkeypatch.setattr(pz._mlx_istemci, "modeller_listele", lambda **_k: sunucu)
    assert pz.model_sec() == "mlx-community/Qwen3-Coder-30B-A3B-Instruct-4bit"
    ayar.write_text(json.dumps({"prompt_modeli": "m/gemma"}), encoding="utf-8")
    assert pz.model_sec() == "m/gemma"
    ayar.write_text(json.dumps({"prompt_modeli": "yok/model"}), encoding="utf-8")
    assert pz.model_sec() == "m/gemma"


def test_modeller_prompt_rolu(tmp_path, monkeypatch):
    import _modeller
    monkeypatch.setenv("SINEMA_CONFIG", str(tmp_path / "config.json"))
    monkeypatch.setattr(_modeller, "fetch_server_models",
                        lambda: ([{"id": "m/qwen", "capabilities": ["chat"], "state": "ready", "bytes_on_disk": 1}], {"free_mib": 20480}))
    monkeypatch.setattr(_modeller, "hf_cache_names", lambda: [])
    kart = next(c for c in _modeller.scan()["roles"] if c["role"] == "prompt")
    assert [o["id"] for o in kart["options"] if not o.get("bulut")] == ["m/qwen"] and kart["current"]
    _modeller.kaydet({"prompt": "m/qwen"})
    assert json.loads((tmp_path / "config.json").read_text(encoding="utf-8"))["prompt_modeli"] == "m/qwen"


# ---------------------------------------------------------------- CLI

def _kayitli(tmp_path):
    p = tmp_path / "yanit.json"
    p.write_text(json.dumps(BOLUMLER), encoding="utf-8")
    return str(p)


def test_cli_varsayilan_kuru_calisir_yazmaz(tmp_path, capsys):
    import prompt
    film = _film(tmp_path)
    rc = prompt.main(["zenginlestir", str(film), "--plan", "sc01_sh01", "--json", "--kayitli-yanit", _kayitli(tmp_path)])
    out = json.loads(capsys.readouterr().out)
    assert rc == 0 and out["planlar"][0]["yazildi"] is False and "Continuity lock:" in out["planlar"][0]["metin"]
    assert "prompt_zengin" not in _plan(film)


def test_cli_yaz_ve_yeniden(tmp_path, capsys):
    import prompt
    film = _film(tmp_path)
    arg = ["zenginlestir", str(film), "--plan", "sc01_sh01", "--yaz", "--json", "--kayitli-yanit", _kayitli(tmp_path)]
    assert prompt.main(arg) == 0 and _plan(film)["prompt_zengin"]["kaynak"] == "model"
    capsys.readouterr()
    assert prompt.main(arg) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["planlar"][0]["yazildi"] is False and out["planlar"][0]["durum"] == "var"
    assert prompt.main([*arg, "--yeniden"]) == 0
    assert json.loads(capsys.readouterr().out)["planlar"][0]["yazildi"] is True


def test_cli_durum_json(tmp_path, capsys):
    import prompt
    film = _film(tmp_path, plan={**PLAN, "prompt_override": "elle prompt"})
    assert prompt.main(["durum", str(film), "--plan", "sc01_sh01", "--json"]) == 0
    p = json.loads(capsys.readouterr().out)["planlar"][0]
    assert p["tazelik"] == "yok" and p["son_kaynak"] == "override" and "elle prompt" in p["son_prompt"]


def test_cli_kaydet_elle(tmp_path, capsys):
    import prompt
    film = _film(tmp_path)
    assert prompt.main(["kaydet", str(film), "--plan", "sc01_sh01", "--metin", "Close-up.\n\nImage Quality: clean.", "--json"]) == 0
    assert _plan(film)["prompt_zengin"]["kaynak"] == "elle"


def test_cli_on_kontrol_modeli_cagirmaz(tmp_path, capsys, monkeypatch):
    import prompt
    monkeypatch.setattr(pz, "llm_cagir", lambda *a, **k: pytest.fail("on kontrol modeli cagirmamali"))
    monkeypatch.setattr(pz, "model_durumu", lambda: ("m/qwen", True))
    film = _film(tmp_path, ek_plan=[{**PLAN, "id": "bozuk", "characters": ["yok"]}])
    rc = prompt.main(["zenginlestir", str(film), "--hepsi", "--yaz", "--on-kontrol", "--json"])
    out = json.loads(capsys.readouterr().out)
    assert rc == 0 and out["durum"] == "on-kontrol" and out["model"] == "m/qwen" and out["model_hazir"] is True
    assert {p["plan"]: p["durum"] for p in out["planlar"]} == {"sc01_sh01": "uretilecek", "bozuk": "hata"}
    assert out["tahmin_dk"] > 0 and "prompt_zengin" not in _plan(film)


def test_cli_on_kontrol_var_olan_kayit_yeniden_olmadan_red(tmp_path, capsys, monkeypatch):
    import prompt
    monkeypatch.setattr(pz, "model_durumu", lambda: ("m/qwen", True))
    film = _film(tmp_path)
    pz.elle_kaydet(film, "sc01_sh01", "Close-up.")
    assert prompt.main(["zenginlestir", str(film), "--plan", "sc01_sh01", "--yaz", "--on-kontrol", "--json"]) == 2
    out = json.loads(capsys.readouterr().out)
    assert out["planlar"][0]["durum"] == "var" and "--yeniden" in out["mesaj"]
    assert prompt.main(["zenginlestir", str(film), "--plan", "sc01_sh01", "--yaz", "--yeniden", "--on-kontrol", "--json"]) == 0


def test_sinema_komut_haritasi():
    import sinema
    assert sinema.KOMUT["prompt"] == "prompt.py"
