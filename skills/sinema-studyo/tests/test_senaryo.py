"""Senaryo halkasi: sahneler, kimlikle sinirli uretim, baglanti denetimi, ice aktarma, onay. Model taklit edilir."""
import argparse
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _senaryo  # noqa: E402
import hikaye  # noqa: E402

CONT = {"characters": {"kaptan": {"tr": "Kaptan: kirmizi fesli"}, "miço": {}},
        "locations": {"tersane": "a shipyard"}, "time_of_day": {"gece": "night"},
        "objects": {"amat": {"tr": "AMAT kalyonu: kara gemi"}, "fransiz": {"tr": "Fransiz kalyonu: dusman gemi"}}}


def _film(tmp_path, monkeypatch, onayli=True, shots=None, anlatim="Bir gemi, bir kaptan."):
    film = tmp_path / "film"
    (film / "00_brief").mkdir(parents=True)
    (film / "03_previz").mkdir(parents=True)
    (film / "00_brief" / "anlatim.md").write_text(anlatim, encoding="utf-8")
    (film / "continuity.json").write_text(json.dumps(CONT), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": shots or []}), encoding="utf-8")
    monkeypatch.setattr(hikaye._ortak, "film_yolu", lambda f: film)
    monkeypatch.setattr(hikaye._yorumcu, "_model", lambda m=None: "test/model")
    if onayli:
        hikaye.k_sinopsis(_a(), gonder=lambda g: {"choices": [{"message": {"content": "Kaptan gemiye biner."}}]})
        hikaye.k_onayla(_a(not_="tamam"))
    return film


def _a(**kw):
    d = dict(film="f", yeniden=False, json=False, dosya=None, metin=None, not_="", halka="sinopsis", sahne=None, yaz=False,
             cue_olarak_uygula=False)
    d.update(kw)
    return argparse.Namespace(**d)


def _liste(*basliklar):
    def g(govde):
        g.govde = govde
        return {"choices": [{"message": {"content": json.dumps({"sahneler": [{"baslik": b, "ozet": b + " ozeti"} for b in basliklar]})}}]}
    return g


def _detay(**kw):
    d = {"slugline": "DIS. TERSANE - GECE", "mekan": "tersane", "saat": "gece", "karakterler": ["kaptan"], "nesneler": ["amat"],
         "olay": "Kaptan gemiye biner.", "replik": [], "ses": {"ortam": "dalga", "muzik": "viyola", "efekt": ""}, "sure_sn": 3.0,
         "yeni_oneriler": []}
    d.update(kw)

    def g(govde):
        g.govde = govde
        return {"choices": [{"message": {"content": json.dumps(d)}}]}
    return g


def test_sahneler_onayli_sinopsis_ister(tmp_path, monkeypatch):
    _film(tmp_path, monkeypatch, onayli=False)
    with pytest.raises(SystemExit):
        hikaye.k_sahneler(_a(), gonder=_liste("A"))


def test_sahne_listesi_ve_ayrinti_kayitli_kimliklerle_sinirli(tmp_path, monkeypatch):
    film = _film(tmp_path, monkeypatch)
    hikaye.k_sahneler(_a(), gonder=_liste("Kalkis", "Firtina"))
    assert [s["baslik"] for s in _senaryo.yukle(film)["sahneler"]] == ["Kalkis", "Firtina"]
    g = _detay()
    hikaye.k_senaryo(_a(), gonder=g)
    sema = g.govde["response_format"]["json_schema"]["schema"]["properties"]
    assert sema["mekan"]["enum"] == ["tersane"] and sema["karakterler"]["items"]["enum"] == ["kaptan", "miço"]
    assert sema["nesneler"]["items"]["enum"] == ["amat", "fransiz"]
    s1 = _senaryo.yukle(film)["sahneler"][0]
    assert s1["detay"] is True and s1["mekan"] == "tersane" and s1["nesneler"] == ["amat"] and s1["ses"]["muzik"] == "viyola"


def test_kayitsiz_kimlik_yeni_oneriye_gecer_ve_denetimde_gorunur(tmp_path, monkeypatch):
    film = _film(tmp_path, monkeypatch)
    hikaye.k_sahneler(_a(), gonder=_liste("Kalkis"))
    hikaye.k_senaryo(_a(), gonder=_detay(nesneler=["amat", "hayalet_gemi"],
                                         yeni_oneriler=[{"tur": "nesne", "ad": "Hayalet gemi", "neden": "sisten cikar"}]))
    veri = _senaryo.yukle(film)
    assert veri["sahneler"][0]["nesneler"] == ["amat"]
    adlar = {y["ad"].lower() for y in veri["yeni_oneriler"]}
    assert "hayalet gemi" in adlar and "hayalet_gemi" in adlar
    assert {y["ad"].lower() for y in _senaryo.baglanti(film)["eksik_kayit"]} >= {"hayalet gemi"}


def test_baglanti_kullanilmayan_ve_sahnesiz_plan(tmp_path, monkeypatch):
    film = _film(tmp_path, monkeypatch, shots=[{"id": "p1", "scene": 1}, {"id": "p2", "scene": 9}])
    hikaye.k_sahneler(_a(), gonder=_liste("Kalkis"))
    hikaye.k_senaryo(_a(), gonder=_detay())
    b = _senaryo.baglanti(film)
    assert b["kullanilmayan"]["nesne"] == ["fransiz"] and b["kullanilmayan"]["karakter"] == ["miço"]
    assert b["planlar_sahnesiz"] == ["p2"] and b["sahne_planisiz"] == [] and b["sayilar"] == {"sahne": 1, "plan": 2, "karakter": 2, "mekan": 1, "saat": 1, "nesne": 2}


def test_onay_ayrintisiz_sahneyi_ve_notsuzu_reddeder_sinopsis_degisince_bayat(tmp_path, monkeypatch):
    film = _film(tmp_path, monkeypatch)
    hikaye.k_sahneler(_a(), gonder=_liste("Kalkis"))
    with pytest.raises(SystemExit):
        hikaye.k_onayla_senaryo(_a(not_="tamam"))
    hikaye.k_senaryo(_a(), gonder=_detay())
    with pytest.raises(SystemExit):
        hikaye.k_onayla_senaryo(_a(not_=" "))
    hikaye.k_onayla_senaryo(_a(not_="dogru"))
    assert hikaye.durum_hesapla(film)["senaryo"]["durum"] == "onayli"
    hikaye.k_kaydet(_a(metin="Sinopsis degisti."))
    assert hikaye.durum_hesapla(film)["senaryo"]["durum"] == "bayat"


def test_ice_aktar_pik_satirlarindan_turkce_sahne_kurar(tmp_path, monkeypatch):
    shots = [{"id": "sc01_sh01", "scene": 1, "purpose": "01. Galata", "location": "tersane", "time": "gece", "characters": ["kaptan"],
              "props": ["amat"], "audio": "wind", "duration_s": "2.33"}, {"id": "sc01_sh02", "scene": 1, "purpose": "02. Boat"}]
    pik = "AMAT pik noktalari\n1. `sc01_sh01` · Galata Gecesi: Dolunay altinda kule.\n2. sc01_sh02 (Revize) · Tekne: Kaptan kiyiya iner."
    film = _film(tmp_path, monkeypatch, onayli=False, shots=shots, anlatim=pik)
    hikaye.k_ice_aktar(_a())  # kuru calistirma: yazmaz
    assert not _senaryo.yol(film).exists()
    hikaye.k_ice_aktar(_a(yaz=True))
    s = _senaryo.yukle(film)["sahneler"]
    assert [x["baslik"] for x in s] == ["Galata Gecesi", "Tekne"] and s[0]["olay"] == "Dolunay altinda kule."
    assert s[0]["planlar"] == ["sc01_sh01"] and s[0]["mekan"] == "tersane" and s[0]["nesneler"] == ["amat"] and s[0]["ses"]["ortam"] == "wind"
    assert _senaryo.baglanti(film)["planlar_sahnesiz"] == [] and hikaye.durum_hesapla(film)["senaryo"]["kaynak"] == "shotlist"
    with pytest.raises(SystemExit):
        hikaye.k_ice_aktar(_a(yaz=True))


def test_kaydet_senaryo_duzenlenen_sahneyi_dogrular(tmp_path, monkeypatch):
    film = _film(tmp_path, monkeypatch)
    hikaye.k_sahneler(_a(), gonder=_liste("A"))
    f = tmp_path / "s.json"
    f.write_text(json.dumps({"sahneler": [{"id": "s01", "baslik": "Yeni", "mekan": "yok_boyle_yer", "karakterler": ["kaptan", "hayalet"], "detay": True}]}),
                 encoding="utf-8")
    hikaye.k_kaydet_senaryo(_a(dosya=str(f)))
    s = _senaryo.yukle(film)["sahneler"][0]
    assert s["baslik"] == "Yeni" and s["mekan"] == "" and s["karakterler"] == ["kaptan"]
    assert {y["ad"] for y in _senaryo.yukle(film)["yeni_oneriler"]} == {"yok_boyle_yer", "hayalet"}
    assert hikaye.durum_hesapla(film)["senaryo"]["durum"] == "taslak"


# --- C: asagi akis ---
def _onayli_senaryo_film(tmp_path, monkeypatch, shots=None):
    film = _film(tmp_path, monkeypatch, shots=shots)
    hikaye.k_sahneler(_a(), gonder=_liste("Kalkis", "Firtina"))
    hikaye.k_senaryo(_a(), gonder=_detay(ses={"ortam": "dalga", "muzik": "slow cello", "efekt": "tahta gicirtisi"}, sure_sn=4.0))
    return film


def test_plan_taslagi_plansiz_sahneler_icin_iskelet_ekler(tmp_path, monkeypatch):
    film = _onayli_senaryo_film(tmp_path, monkeypatch, shots=[{"id": "sc01_sh01", "scene": 1}])
    pl = _senaryo.plan_taslagi(film)  # sahne 1 plan numarasiyla eslesir, yalniz sahne 2 plansiz
    assert [p["scene"] for p in pl] == [2] and pl[0]["id"] == "sc02_sh01" and pl[0]["location"] == "tersane" and pl[0]["props"] == ["amat"]
    assert pl[0]["duration_s"] == 4.0 and "dalga" in pl[0]["audio_tr"] and pl[0]["audio"] == "" and pl[0]["taslak"] is True
    with pytest.raises(SystemExit):  # onaysiz senaryo ile yazilmaz
        hikaye.k_plan_taslagi(_a(yaz=True))
    hikaye.k_onayla_senaryo(_a(not_="tamam"))
    hikaye.k_plan_taslagi(_a(yaz=True))
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))["shots"]
    assert [p["id"] for p in sl] == ["sc01_sh01", "sc02_sh01"] and (film / "03_previz" / "shotlist.json.bak").exists()
    assert _senaryo.yukle(film)["sahneler"][1]["planlar"] == ["sc02_sh01"] and _senaryo.plan_taslagi(film) == []


def test_ses_taslagi_zaman_ve_cue_uretir_mevcut_cue_sheete_dokunmaz(tmp_path, monkeypatch):
    film = _onayli_senaryo_film(tmp_path, monkeypatch)
    t = _senaryo.ses_taslagi(film)
    assert [(s["giris"], s["cikis"]) for s in t["sahneler"]] == [(0.0, 4.0), (4.0, 8.0)] and t["toplam_sn"] == 8.0
    assert len(t["cues"]) == 1 and t["cues"][0]["gorev"] == "slow cello" and t["cues"][0]["cikis"] == 8.0
    hikaye.k_onayla_senaryo(_a(not_="tamam"))
    (film / "06_ses").mkdir()
    (film / "06_ses" / "cue_sheet.json").write_text('{"cues": ["eski"]}', encoding="utf-8")
    hikaye.k_ses_taslagi(_a(yaz=True))
    assert json.loads((film / "06_ses" / "cue_taslagi.json").read_text(encoding="utf-8"))["cues"][0]["id"] == "1M1"
    assert json.loads((film / "06_ses" / "cue_sheet.json").read_text(encoding="utf-8")) == {"cues": ["eski"]}
    with pytest.raises(SystemExit):
        hikaye.k_ses_taslagi(_a(cue_olarak_uygula=True))
    (film / "06_ses" / "cue_sheet.json").unlink()
    hikaye.k_ses_taslagi(_a(cue_olarak_uygula=True))
    assert json.loads((film / "06_ses" / "cue_sheet.json").read_text(encoding="utf-8"))["cues"][0]["gorev"] == "slow cello"


def test_ses_taslagi_muzik_notu_yoksa_perde_basina_yedek_cue(tmp_path, monkeypatch):
    film = _film(tmp_path, monkeypatch)
    hikaye.k_sahneler(_a(), gonder=_liste("Kalkis", "Firtina"))
    hikaye.k_senaryo(_a(), gonder=_detay(ses={"ortam": "dalga", "muzik": "", "efekt": ""}, sure_sn=4.0))
    veri = _senaryo.yukle(film)
    veri["sahneler"] = [{**s, "perde": i + 1} for i, s in enumerate(veri["sahneler"])]
    _senaryo.kaydet(film, veri)
    t = _senaryo.ses_taslagi(film)
    assert [c["id"] for c in t["cues"]] == ["1M1", "1M2"]
    assert all(c["otomatik_yedek"] is True for c in t["cues"])
    assert t["cues"][0]["gorev"].startswith("Perde 1 muzigi:") and t["cues"][1]["giris"] == 4.0
    assert not any(k.startswith("_") for c in t["cues"] for k in c)


# --- durum: Senaryo asamasi hikaye durumundan ---
def test_durum_senaryo_asamasi_hikaye_zincirini_izler(tmp_path, monkeypatch, capsys):
    import durum
    film = _onayli_senaryo_film(tmp_path, monkeypatch, shots=[{"id": "p1", "scene": 1}])
    (film / "03_previz" / "keyframes").mkdir(parents=True)
    (film / "03_previz" / "keyframes" / "a.png").write_bytes(b"x")
    asamalar, _, lisans = durum.tara(film)
    sen = next(x for x in asamalar if x[0] == "3 Senaryo")
    assert sen[1] is False and "senaryo taslak" in sen[2] and "hikaye zinciri atlandi" in lisans["hikaye"]
    hikaye.k_onayla_senaryo(_a(not_="tamam"))
    asamalar, _, lisans = durum.tara(film)
    sen = next(x for x in asamalar if x[0] == "3 Senaryo")
    assert sen[1] is True and "senaryo onayli" in sen[2] and lisans["hikaye"] == ""


# --- P0-1: plan-taslagi --yaz sonrasi senaryo onayi dusmez, ses-taslagi --yaz calisir ---
def test_plan_taslagi_yaz_sonrasi_senaryo_onayli_kalir_ve_ses_taslagi_calisir(tmp_path, monkeypatch):
    film = _onayli_senaryo_film(tmp_path, monkeypatch, shots=[{"id": "sc01_sh01", "scene": 1}])
    hikaye.k_onayla_senaryo(_a(not_="kullanici onayi"))
    assert hikaye.durum_hesapla(film)["senaryo"]["durum"] == "onayli"
    hikaye.k_plan_taslagi(_a(yaz=True))
    assert hikaye.durum_hesapla(film)["senaryo"]["durum"] == "onayli"
    hikaye.k_ses_taslagi(_a(yaz=True))
    assert (film / "06_ses" / "ses_taslagi.json").exists()
    assert (film / "06_ses" / "cue_taslagi.json").exists()


def test_eski_bicim_hikaye_ozeti_planlar_eklense_de_onayli_kalir(tmp_path, monkeypatch):
    """Mevcut (eski ozetle onaylanmis) filmlerde planlar eklenmisse de onayli kabul edilir."""
    film = _onayli_senaryo_film(tmp_path, monkeypatch)
    hikaye.k_onayla_senaryo(_a(not_="eski onay"))
    # Eski surumdeki gibi planlar=[] dahil ozeti hikaye.json'a yaz, sonra senaryo.json'a planlar ekle
    veri = _senaryo.yukle(film)
    eski_ozet = hikaye._icerik_ozet_eski(veri, plansiz=True)
    js_p = film / "02_senaryo" / "hikaye.json"
    st = json.loads(js_p.read_text(encoding="utf-8"))
    st["senaryo"]["icerik_ozet"] = eski_ozet
    js_p.write_text(json.dumps(st), encoding="utf-8")
    veri["sahneler"][0]["planlar"] = ["sc01_sh01"]
    _senaryo.kaydet(film, veri)
    assert hikaye.durum_hesapla(film)["senaryo"]["durum"] == "onayli"
    hikaye.k_ses_taslagi(_a(yaz=True))
    assert (film / "06_ses" / "ses_taslagi.json").exists()


def test_senaryo_metni_degisince_onay_hala_taslaga_duser(tmp_path, monkeypatch):
    film = _onayli_senaryo_film(tmp_path, monkeypatch)
    hikaye.k_onayla_senaryo(_a(not_="tamam"))
    veri = _senaryo.yukle(film)
    veri["sahneler"][0]["olay"] = "Tamamen baska bir olay."
    _senaryo.kaydet(film, veri)
    assert hikaye.durum_hesapla(film)["senaryo"]["durum"] == "taslak"


# --- P0-2: plan-taslagi Brief sure hedefine uyar, tek sahne tum film suresini yutmaz ---
def test_brief_hedef_sure_farkli_bicimleri_okur(tmp_path):
    film = tmp_path / "f"
    (film / "00_brief").mkdir(parents=True)
    for metin, beklenen in [
        ("- Süre hedefi: 35 sn\n", 35.0),
        ("- Sure hedefi: 1 dk 30 sn\n", 90.0),
        ("- Süre hedefi: 1:15\n", 75.0),
        ("- Süre hedefi: 30-40 sn\n", 35.0),
        ("- Süre hedefi: \n", None),
    ]:
        (film / "00_brief" / "brief.md").write_text(metin, encoding="utf-8")
        assert _senaryo.brief_hedef_sure(film) == beklenen


def test_plan_taslagi_brief_suresine_uyar_son_plan_sismez(tmp_path, monkeypatch):
    """bimmetraj-motion regresyonu: 35 sn brief, 7 sahne, son sahnede 35 sn LLM hatasi -> toplam ~35 sn."""
    film = _film(tmp_path, monkeypatch, shots=[{"id": "sc01_sh01", "scene": 1, "duration_s": 6}])
    (film / "00_brief" / "brief.md").write_text("# Brief\n\n- Süre hedefi: 35 sn\n", encoding="utf-8")
    sureler = [5, 10, 0, 0, 10, 5, 35]
    sahneler = [
        {"id": f"s{i:02d}", "no": i, "baslik": f"Sahne {i}", "ozet": f"Ozet {i}", "detay": True,
         "planlar": [], "yeni_oneriler": [], "karakterler": [], "mekan": "", "saat": "", "nesneler": [],
         "replik": [], "ses": {"ortam": "dijital", "muzik": "minimal", "efekt": ""}, "sure_sn": sn}
        for i, sn in enumerate(sureler, 1)
    ]
    _senaryo.kaydet(film, {"sahneler": sahneler})
    pl = _senaryo.plan_taslagi(film)
    assert len(pl) == 6
    # Son sahne tum 35 saniyeyi almamali
    assert pl[-1]["duration_s"] < 15.0
    # Mevcut 6 sn + yeni 6 plan toplamda 35 sn hedefine uymali
    toplam = 6.0 + sum(p["duration_s"] for p in pl)
    assert abs(toplam - 35.0) < 0.2
    # ses_taslagi da sismemeli (~35 sn)
    ses = _senaryo.ses_taslagi(film)
    assert abs(ses["toplam_sn"] - 35.0) < 0.2
