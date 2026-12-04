"""Omurga A1: tek adim kaydi (workflow.json "omurga") ve durustu durum hesabi.

"Tamam" yalniz gecti/onayli; dosya var diye tamam sayilmaz, kapi bloku "kaldi" olur, otomatik on-onay
yonetmen onayi sayilmaz, denetimi olmayan adim "tanimsiz" kalir ve film bitmis gorunmez.
"""
import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _adim_durumu  # noqa: E402

TAMAM = {"gecti", "onayli"}


def _kaynaklar(oto=None, akis=None, kapi=None, kilit=None):
    return {"oto": oto or {}, "akis": akis or {}, "kapi": kapi or {}, "kilit": kilit or {}}


def _hepsi_tamam_kaynaklar():
    """Her kaynak adimi bitmis, onaylar yonetmenden, kapilar temiz, kilitler verilmis."""
    tan = _adim_durumu.tanim()
    oto, akis, kapi = {}, {}, {}
    for a in tan["adimlar"]:
        k = a.get("kaynak") or ""
        tur, _, ad = k.partition(":")
        if tur == "oto":
            oto[ad] = {"durum": "tamam", "kaynak": "yonetmen", "ozet": "ok"}
        elif tur == "akis":
            akis[ad] = {"durum": "yapildi", "ozet": "ok", "onay": True}
        elif tur == "kapi":
            kapi[ad] = {"durum": "ok", "detay": "ok"}
    kilit = {"kilit_1": {"durum": "ok"}, "kilit_2": {"durum": "ok"}}
    dogrulama = {d: {"durum": "gecti", "neden": "ok", "oneri": None, "olcum": {}}
                 for a in tan["adimlar"] for d in a.get("dogrulayicilar") or []}
    return {**_kaynaklar(oto, akis, kapi, kilit), "dogrulama": dogrulama,
            "karar": {"karar_a": {"durum": "ok", "not": "ok"}, "k3": {"durum": "ok", "not": "ok"}}}


def _durum(sonuc, aid):
    return next(a for a in sonuc["adimlar"] if a["id"] == aid)


# ---------------------------------------------------------------- kayit

def test_kayit_gecerli_on_iki_ekran_adimi_ve_dort_karar():
    tan = _adim_durumu.tanim()
    assert [k["id"] for k in tan["kararlar"]] == ["karar_a", "k1", "k2", "k3"]
    nolar = sorted({a["no"] for a in tan["adimlar"] if a.get("no") is not None})
    assert nolar == list(range(1, 13))
    kararli = [a["id"] for a in tan["adimlar"] if a.get("tur") == "karar"]
    assert kararli == ["karar_a", "k1", "k2", "k3"]


def test_kayit_sirasi_senaryo_onayi_kimliklerden_sonra():
    """K25 kok nedeni: senaryo gecis 2 sureklilikten sonra gelir; Look pilotta ayri adimdir."""
    ids = [a["id"] for a in _adim_durumu.tanim()["adimlar"]]
    assert ids.index("look_oneri") < ids.index("sureklilik") < ids.index("senaryo_gecis2") < ids.index("karar_a")
    assert ids.index("karar_a") < ids.index("plan_taslagi") < ids.index("k1") < ids.index("cekim")
    assert ids.index("dailies") < ids.index("kurgu") < ids.index("k2") < ids.index("muzik") < ids.index("k3")


def test_kayit_dogrulama_tekrarli_kimligi_reddeder():
    veri = copy.deepcopy(_adim_durumu.ham_tanim())
    veri["adimlar"].append(dict(veri["adimlar"][0]))
    with pytest.raises(ValueError, match="tekrar"):
        _adim_durumu.dogrula(veri)


def test_kayit_dogrulama_bilinmeyen_girdiyi_reddeder():
    veri = copy.deepcopy(_adim_durumu.ham_tanim())
    veri["adimlar"][1]["girdiler"] = ["olmayan_adim"]
    with pytest.raises(ValueError, match="olmayan_adim"):
        _adim_durumu.dogrula(veri)


def test_kayit_dogrulama_ileri_girdiyi_reddeder():
    """Girdi her zaman kendinden once gelir: dongu ve sira hatasi kayitta yakalanir."""
    veri = copy.deepcopy(_adim_durumu.ham_tanim())
    son = veri["adimlar"][-1]["id"]
    veri["adimlar"][0]["girdiler"] = [son]
    with pytest.raises(ValueError, match="sonra"):
        _adim_durumu.dogrula(veri)


def test_kayit_dogrulama_tanimsiz_karari_reddeder():
    veri = copy.deepcopy(_adim_durumu.ham_tanim())
    hedef = next(a for a in veri["adimlar"] if a.get("tur") != "karar")
    hedef["karar"] = "k9"
    with pytest.raises(ValueError, match="k9"):
        _adim_durumu.dogrula(veri)


# ---------------------------------------------------------------- durum

@pytest.mark.parametrize(("detayli", "durum", "beklenen"), [
    (2, "taslak", "tamam"),
    (1, "taslak", "bekliyor"),
    (2, "bayat", "bekliyor"),
])
def test_senaryonun_ilk_gecisi_ayri_kaynaktan_okunur(monkeypatch, tmp_path, detayli, durum, beklenen):
    import hikaye
    import oto

    monkeypatch.setattr(oto, "durum_hesapla", lambda _film: {
        "adimlar": [{"id": "senaryo", "durum": "hazir", "kaynak": None}]
    })
    monkeypatch.setattr(hikaye, "durum_hesapla", lambda _film: {
        "senaryo": {"sahne": 2, "detayli": detayli, "durum": durum}
    })
    kaynak = _adim_durumu._oto_kaynagi(tmp_path)
    assert kaynak["senaryo_gecis1"]["durum"] == beklenen
    assert kaynak["senaryo"]["durum"] == "hazir"


def test_bos_kaynakla_siradaki_temel_ve_bitmemis():
    r = _adim_durumu.birlestir(_adim_durumu.tanim(), _kaynaklar())
    assert r["siradaki"] == "temel"
    assert r["bitti"] is False
    assert all(a["durum"] not in TAMAM for a in r["adimlar"])
    assert "hazır" not in r["ozet"].lower()


def test_hepsi_tamamken_bile_denetimsiz_adim_filmi_bitmis_gostermez():
    tan = copy.deepcopy(_adim_durumu.tanim())
    hedef = next(a for a in tan["adimlar"] if a["id"] == "animatik")
    hedef.pop("kaynak", None)
    hedef.pop("dogrulayicilar", None)
    r = _adim_durumu.birlestir(tan, _hepsi_tamam_kaynaklar())
    tanimsiz = [a["id"] for a in r["adimlar"] if a["durum"] == "tanimsiz"]
    assert tanimsiz == ["animatik"]
    assert r["bitti"] is False
    assert "denetimi yok" in r["ozet"]


def test_kapi_bloku_adimi_kaldi_yapar_neden_ve_kanit_tasir():
    k = _hepsi_tamam_kaynaklar()
    k["kapi"]["production_gate/take_secimi"] = {"durum": "blok", "detay": "Secili take izlenmemis: sc01_sh01"}
    r = _adim_durumu.birlestir(_adim_durumu.tanim(), k)
    d = _durum(r, "dailies")
    assert d["durum"] == "kaldi"
    assert "izlenmemis" in d["neden"]
    assert d["dogrulandi"] is True
    assert "kaldı" in r["ozet"]


def test_otomatik_on_onay_yonetmen_onayi_sayilmaz():
    """K23: pilotun kaynak=otomatik onayi yonetmen adiminda onay_bekliyor olarak kalir (niyet).
    A4: senaryo onayi Karar A'ya tasindi; senaryo adimlari otomatik on-onayla 'gecti' olur, onay Karar A'da aranir."""
    k = _hepsi_tamam_kaynaklar()
    k["oto"]["senaryo"] = {"durum": "tamam", "kaynak": "otomatik", "ozet": "Onayli"}
    k["oto"]["niyet"] = {"durum": "tamam", "kaynak": "otomatik", "ozet": "Onayli"}
    r = _adim_durumu.birlestir(_adim_durumu.tanim(), k)
    assert _durum(r, "senaryo_gecis1")["durum"] == "gecti"
    assert _durum(r, "senaryo_gecis2")["durum"] == "gecti"
    d = _durum(r, "niyet")
    assert d["durum"] == "onay_bekliyor"
    assert "otomatik" in d["neden"].lower()


def test_dosya_varligi_dogrulanmis_sayilmaz():
    """K32: 'take var' = gecti ama dogrulandi=False; kapidan gelen sonuc dogrulandi=True."""
    r = _adim_durumu.birlestir(_adim_durumu.tanim(), _hepsi_tamam_kaynaklar())
    assert _durum(r, "cekim")["durum"] == "gecti" and _durum(r, "cekim")["dogrulandi"] is False
    assert _durum(r, "goz_denetimi")["dogrulandi"] is True


def test_kilit_verilmemisse_karar_onay_bekler():
    k = _hepsi_tamam_kaynaklar()
    k["kilit"]["kilit_1"] = {"durum": "yok"}
    r = _adim_durumu.birlestir(_adim_durumu.tanim(), k)
    assert _durum(r, "k1")["durum"] == "onay_bekliyor"


def test_karardan_once_uretilen_adim_sira_disi_isaretlenir():
    """K30: K1 verilmeden yapilan cekim gecti kalir ama sira_disi=True gorunur."""
    k = _hepsi_tamam_kaynaklar()
    k["kilit"]["kilit_1"] = {"durum": "yok"}
    r = _adim_durumu.birlestir(_adim_durumu.tanim(), k)
    assert _durum(r, "cekim")["sira_disi"] is True
    assert _durum(r, "plan_taslagi")["sira_disi"] is False


def test_girdisi_hazir_olmayan_bekliyor_hazir_olan_sirada():
    k = _kaynaklar(akis={"temel": {"durum": "yapildi", "ozet": "ok"}})
    r = _adim_durumu.birlestir(_adim_durumu.tanim(), k)
    assert _durum(r, "temel")["durum"] == "gecti"
    assert _durum(r, "anlatim")["durum"] == "sirada"
    assert _durum(r, "sinopsis")["durum"] == "bekliyor"
    assert r["siradaki"] == "bolge_lisans" or r["siradaki"] == "anlatim"


def test_kosu_siradaki_adimin_kararini_hedefler():
    k = _kaynaklar(akis={"temel": {"durum": "yapildi", "ozet": "ok"}})
    r = _adim_durumu.birlestir(_adim_durumu.tanim(), k)
    assert r["kosu"]["hedef_karar"] == "karar_a"
    assert r["kosu"]["kalan"] > 0


# ---------------------------------------------------------------- gercek film

def test_hesapla_gercek_filmde_yazmaz_ve_sema_dondurur(tmp_path):
    film = tmp_path / "film"
    for d in ("00_brief", "02_senaryo", "03_previz"):
        (film / d).mkdir(parents=True)
    (film / "00_brief" / "brief.md").write_text("# Brief: T\n\n- Tür:\n", encoding="utf-8")
    (film / "02_senaryo" / "senaryo.json").write_text(json.dumps({"sahneler": []}), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": []}), encoding="utf-8")
    (film / "continuity.json").write_text(json.dumps({}), encoding="utf-8")
    once = {p: p.stat().st_mtime_ns for p in film.rglob("*")}
    r = _adim_durumu.hesapla(film)
    assert {p: p.stat().st_mtime_ns for p in film.rglob("*")} == once
    assert {"kararlar", "adimlar", "siradaki", "kosu", "bitti", "ozet"} <= set(r)
    for a in r["adimlar"]:
        assert {"id", "ad", "no", "durum", "neden", "karar", "dogrulandi", "sira_disi", "ekran"} <= set(a)
        assert a["durum"] in _adim_durumu.DURUMLAR


def test_denetimsiz_adim_zinciri_atlatmaz():
    """Bos filmde take_qc (tanimsiz) uzerinden dailies/k2/lisans acilmaz: gecilebilirlik gecislidir."""
    r = _adim_durumu.birlestir(_adim_durumu.tanim(), _kaynaklar(kapi={
        "production_gate/take_secimi": {"durum": "blok", "detay": "Plan olmadigi icin"},
        "editorial_gate/lisans_raporu": {"durum": "uyari", "detay": "rapor yok"}}))
    for aid in ("dailies", "k2", "lisans_raporu"):
        assert _durum(r, aid)["durum"] == "bekliyor", aid
        assert _durum(r, aid)["sira_disi"] is False, aid
    assert "kaldı" not in r["ozet"]


def test_onaysiz_akis_adimi_yonetmen_onayi_sayilmaz():
    """Karar A kaydi yoksa 'H3 plani yok' gibi kendiliginden 'yapildi' olan kimlik adimi yonetmen karari sayilmaz
    (A4: eski filmde look onayi da yoksa Karar A eslenmez)."""
    k = _hepsi_tamam_kaynaklar()
    k["karar"] = {"karar_a": {"durum": None}}
    k["akis"]["gorsel_kimlik"] = {"durum": "yapildi", "ozet": "H3 plani yok", "onay": False}
    r = _adim_durumu.birlestir(_adim_durumu.tanim(), k)
    assert _durum(r, "karar_a")["durum"] == "onay_bekliyor"
    assert _durum(r, "plan_taslagi")["sira_disi"] is True


def test_onay_gerekmeyen_oto_adimi_gecti_olur_onayli_degil():
    k = _hepsi_tamam_kaynaklar()
    k["oto"]["niyet"] = {"durum": "tamam", "kaynak": None, "ozet": "AI plani yok"}
    r = _adim_durumu.birlestir(_adim_durumu.tanim(), k)
    assert _durum(r, "niyet")["durum"] == "gecti"


# ---------------------------------------------------------------- A2: dogrulayicilar

def _dog(durum, neden="n", hedef=None):
    return {"durum": durum, "neden": neden, "oneri": {"eylem": "e", "hedef_adim": hedef} if hedef else None, "olcum": {}}


def _hepsi_gecti_dogrulama():
    adlar = {d for a in _adim_durumu.tanim()["adimlar"] for d in a.get("dogrulayicilar") or []}
    return {ad: _dog("gecti") for ad in adlar}


def test_kayit_dogrulayici_adlari_bilinir():
    veri = copy.deepcopy(_adim_durumu.ham_tanim())
    veri["adimlar"][0]["dogrulayicilar"] = ["yok_boyle"]
    with pytest.raises(ValueError, match="yok_boyle"):
        _adim_durumu.dogrula(veri)


def test_kayit_eski_tanimsiz_adimlar_artik_denetimli():
    tan = {a["id"]: a for a in _adim_durumu.tanim()["adimlar"]}
    assert tan["take_qc"]["dogrulayicilar"] == ["take_gorunur"]
    assert tan["gercek_boy"]["dogrulayicilar"] == ["gercek_boy"]
    assert tan["kesilemez_an"]["dogrulayicilar"] == ["kesilemez_an"]
    assert "master_olcum" in tan["master_olcum"]["dogrulayicilar"]
    assert "tek_kimlik" in tan["sureklilik"]["dogrulayicilar"]


def test_dosya_var_ama_dogrulayici_kaldiysa_adim_kalir_ve_oneri_tasir():
    """K44: master dosyasi var (kapi ok) ama goruntu siyah -> master_olcum kaldi, oneri cekime doner."""
    k = _hepsi_tamam_kaynaklar()
    k["dogrulama"] = {**_hepsi_gecti_dogrulama(), "master_olcum": _dog("kaldi", "görüntü siyah", "cekim")}
    r = _adim_durumu.birlestir(_adim_durumu.tanim(), k)
    d = _durum(r, "master_olcum")
    assert d["durum"] == "kaldi" and "siyah" in d["neden"] and d["dogrulandi"] is True
    assert d["oneri"] == {"eylem": "e", "hedef_adim": "cekim"}
    assert d["dogrulayicilar"][0]["ad"] == "master_olcum"


def test_kaynaksiz_adim_dogrulayiciyla_gecer():
    k = _hepsi_tamam_kaynaklar()
    k["dogrulama"] = _hepsi_gecti_dogrulama()
    r = _adim_durumu.birlestir(_adim_durumu.tanim(), k)
    d = _durum(r, "take_qc")
    assert d["durum"] == "gecti" and d["dogrulandi"] is True


def test_uygulanmaz_tamam_sayilir_ama_gecti_degildir():
    k = _hepsi_tamam_kaynaklar()
    k["dogrulama"] = {**_hepsi_gecti_dogrulama(), "gercek_boy": _dog("uygulanmaz", "3B nesne yok")}
    r = _adim_durumu.birlestir(_adim_durumu.tanim(), k)
    assert _durum(r, "gercek_boy")["durum"] == "uygulanmaz"
    assert _durum(r, "referanslar")["durum"] == "gecti"


def test_eksik_olcum_adimi_bekletir_cokmus_olcum_tanimsiz_kalir():
    k = _hepsi_tamam_kaynaklar()
    k["dogrulama"] = {**_hepsi_gecti_dogrulama(), "take_gorunur": _dog("eksik", "take yok"),
                      "kesilemez_an": _dog("hata", "ffmpeg yok")}
    r = _adim_durumu.birlestir(_adim_durumu.tanim(), k)
    assert _durum(r, "take_qc")["durum"] == "sirada"
    assert _durum(r, "kesilemez_an")["durum"] == "tanimsiz" and "ffmpeg" in _durum(r, "kesilemez_an")["neden"]


def test_hepsi_dogrulaninca_yalniz_karar_ve_k3_bekler():
    k = _hepsi_tamam_kaynaklar()
    k["dogrulama"] = _hepsi_gecti_dogrulama()
    r = _adim_durumu.birlestir(_adim_durumu.tanim(), k)
    kalan = {a["id"] for a in r["adimlar"] if a["durum"] not in TAMAM | {"uygulanmaz"}}
    assert kalan <= {"motor_secimi", "animatik", "k3"}
