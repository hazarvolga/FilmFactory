"""Omurga A4: Karar A (hikaye + look + kimlik tek yonetmen karari), adim sirasi ve kayitsiz oge dongusu (K25/K27).

Karar A yalniz yonetmenin sozuyle yazilir; pilot yazmaz. Hikaye, look ya da kimlikler degisirse karar bayat olur.
Eski filmde ayri ayri verilmis senaryo + ton/stil + kimlik onaylari Karar A'ya eslenir.
"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _adim_durumu  # noqa: E402
import _dogrulayici  # noqa: E402
import _look_dna  # noqa: E402
import _senaryo  # noqa: E402
import onay  # noqa: E402
import oto  # noqa: E402

CONT = {"characters": {"reis": {"description": "sea captain", "tr": "Reis"}},
        "locations": {"acik_deniz": {"description": "stormy open sea", "tr": "Açık deniz"}},
        "objects": {"amat_kalyonu": {"description": "Three-masted galleon", "tr": "AMAT kalyonu"}}}
DOLU_DNA = {"schema_version": 1, "palet": "cold teal, amber lightning", "isik": "low-key storm light",
            "lens": "35mm anamorphic", "doku": "wet wood, sea spray"}


@pytest.fixture()
def film(tmp_path):
    f = tmp_path / "film"
    for d in ("00_brief", "01_bible", "02_senaryo", "03_previz"):
        (f / d).mkdir(parents=True)
    (f / "continuity.json").write_text(json.dumps(CONT), encoding="utf-8")
    (f / "02_senaryo" / "senaryo.json").write_text(json.dumps(
        {"sahneler": [{"id": "s1", "no": 1, "olay": "Kalyon fırtınada ilerler."}]}), encoding="utf-8")
    (f / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": []}), encoding="utf-8")
    return f


def _dna_yaz(film, veri):
    (film / "01_bible" / "look_dna.json").write_text(json.dumps(veri), encoding="utf-8")


# ---------------------------------------------------------------- kayit sirasi

def _adim(kimlik):
    return next(a for a in _adim_durumu.tanim()["adimlar"] if a["id"] == kimlik)


def test_senaryo_ve_look_onayi_karar_a_ya_tasindi():
    assert _adim("senaryo_gecis2")["onay"] == "yok"
    assert _adim("look_oneri")["onay"] == "yok"
    assert _adim("karar_a")["kaynak"] == "karar:karar_a"


def test_gecis2_kimliklerden_sonra_baglanti_ondan_sonra():
    ids = [a["id"] for a in _adim_durumu.tanim()["adimlar"]]
    assert ids.index("sureklilik") < ids.index("senaryo_gecis2") < ids.index("baglanti") < ids.index("karar_a")
    assert ids.index("look_tutarlilik") < ids.index("karar_a") < ids.index("plan_taslagi")


def test_look_adimlari_kilit_degil_icerik_olcer():
    assert _adim("look_oneri").get("dogrulayicilar") == ["look_belirli"]
    assert _adim("look_tutarlilik").get("dogrulayicilar") == ["look_tutarli"]


# ---------------------------------------------------------------- look dogrulayicilari

def test_look_belirli_sablon_dna_eksik_dolu_dna_gecti(film):
    assert _dogrulayici.look_belirli(film)["durum"] == "eksik"
    _dna_yaz(film, _look_dna.sablon())
    assert _dogrulayici.look_belirli(film)["durum"] == "eksik"
    _dna_yaz(film, DOLU_DNA)
    assert _dogrulayici.look_belirli(film)["durum"] == "gecti"


def test_look_tutarli_kilitsiz_dna_gecer_yasakli_terim_kalir(film, monkeypatch):
    _dna_yaz(film, DOLU_DNA)
    assert _dogrulayici.look_tutarli(film)["durum"] == "gecti"
    monkeypatch.setattr(_look_dna, "dogrula", lambda veri: ["yonetmen adi: Kubrick"])
    sonuc = _dogrulayici.look_tutarli(film)
    assert sonuc["durum"] == "kaldi" and "Kubrick" in sonuc["neden"]
    assert sonuc["oneri"]["hedef_adim"] == "look_oneri"


# ---------------------------------------------------------------- Karar A yazimi

def test_karar_a_sozsuz_verilemez(film):
    _dna_yaz(film, DOLU_DNA)
    assert onay.ver_karar_a(film, "")
    assert not (film / "onaylar.json").exists()


def test_karar_a_otomatik_kaynakla_verilemez(film):
    _dna_yaz(film, DOLU_DNA)
    assert "yonetmen" in onay.ver_karar_a(film, "beğendim", kaynak="otomatik")
    assert not (film / "onaylar.json").exists()


def test_karar_a_sozle_kaydedilir_ve_look_dna_yi_kilitler(film):
    _dna_yaz(film, DOLU_DNA)
    assert onay.ver_karar_a(film, "Hikâye ve look tamam, devam.") == ""
    kayit = json.loads((film / "onaylar.json").read_text())["onaylar"]["karar_a"]
    assert kayit["kaynak"] == "yonetmen" and kayit["not"] == "Hikâye ve look tamam, devam."
    dna = _look_dna.yukle(film)
    assert dna["kilitli"] is True and dna["kilit_notu"] == "Hikâye ve look tamam, devam."
    assert _adim_durumu.karar_durumu(film)["karar_a"]["durum"] == "ok"


def test_karar_a_sonrasi_senaryo_degisirse_bayat(film):
    _dna_yaz(film, DOLU_DNA)
    onay.ver_karar_a(film, "tamam")
    (film / "02_senaryo" / "senaryo.json").write_text(json.dumps(
        {"sahneler": [{"id": "s1", "no": 1, "olay": "Kalyon limana döner."}]}), encoding="utf-8")
    assert _adim_durumu.karar_durumu(film)["karar_a"]["durum"] == "bayat"


def test_karar_a_kimlik_tarifi_degisirse_bayat_bayrak_degisirse_degil(film):
    _dna_yaz(film, DOLU_DNA)
    onay.ver_karar_a(film, "tamam")
    cont = json.loads((film / "continuity.json").read_text())
    cont["objects"]["amat_kalyonu"]["kontrol_gerekli"] = True  # pilotun is bayragi: karari bozmaz
    (film / "continuity.json").write_text(json.dumps(cont), encoding="utf-8")
    assert _adim_durumu.karar_durumu(film)["karar_a"]["durum"] == "ok"
    cont["objects"]["amat_kalyonu"]["description"] = "Two-masted brig"
    (film / "continuity.json").write_text(json.dumps(cont), encoding="utf-8")
    assert _adim_durumu.karar_durumu(film)["karar_a"]["durum"] == "bayat"


# ---------------------------------------------------------------- birlestirme

def _kaynaklar(karar=None, senaryo_kaynak="otomatik", gorsel_onay=False, kimlik="yapildi"):
    return {"oto": {"senaryo": {"durum": "tamam", "kaynak": senaryo_kaynak}},
            "akis": {"gorsel_kurallar": {"durum": "yapildi" if gorsel_onay else "bekliyor", "onay": gorsel_onay},
                     "gorsel_kimlik": {"durum": kimlik}},
            "karar": {"karar_a": karar} if karar else {}}


def _karar_a(kaynaklar):
    sonuc = _adim_durumu.birlestir(_adim_durumu.tanim(), kaynaklar)
    return next(a for a in sonuc["adimlar"] if a["id"] == "karar_a")


def test_karar_a_kaydi_ok_ise_onayli_bayat_ise_bayat():
    assert _adim_durumu._ham_karar({"durum": "ok"}, {})[0] == "onayli"
    assert _adim_durumu._ham_karar({"durum": "bayat"}, {})[0] == "bayat"


def test_eski_filmin_uc_ayri_onayi_karar_a_ya_eslenir():
    durum, neden = _adim_durumu._ham_karar(None, _kaynaklar(senaryo_kaynak="yonetmen", gorsel_onay=True))
    assert durum == "onayli" and "eski" in neden.lower()


def test_eksik_parca_varsa_karar_a_beklemede_ve_eksigi_soyler():
    durum, neden = _adim_durumu._ham_karar(None, _kaynaklar(senaryo_kaynak="otomatik", gorsel_onay=True))
    assert durum is None and "senaryo" in neden.lower()


# ---------------------------------------------------------------- pilot

def _sahte_durum(eksik):
    adimlar = [{"id": a, "durak": 1, "durum": "eksik" if a in eksik else "tamam", "ad": a, "sekme": a}
               for a in oto.DURAK1_ADIMLAR]
    return {"film": "film", "adimlar": adimlar, "h3_lisans_gerekli": False, "durum": "hazir", "ozet": "",
            "uyarilar": [], "calistirilan": []}


def test_yeni_filmde_pilot_karar_a_verilmeden_plan_taslagina_gecmez(film, monkeypatch):
    (film / "onaylar.json").write_text(json.dumps({"onaylar": {}, "omurga_kapi": "engelle"}), encoding="utf-8")
    monkeypatch.setattr(oto, "durum_hesapla", lambda f: _sahte_durum({"plan_taslagi", "niyet"}))
    monkeypatch.setattr(oto._girdi_turu, "taze_zincirde_kaydet", lambda f: None)
    monkeypatch.setattr(_adim_durumu, "karar_durumu", lambda f: {"karar_a": {"durum": None}})
    cagrilar = []
    rc, rapor = oto.baslat(film, durak=1, calistir=lambda k, a: cagrilar.append((k, a)) or (0, "", ""))
    assert rc == 0 and cagrilar == []
    assert rapor["durum"] == "duraklatildi" and "Karar A" in rapor["ozet"]
    assert json.loads((film / "oto.json").read_text())["durum"] == "duraklatildi"


def test_eski_filmde_karar_a_uyari_olur_pilot_surer(film, monkeypatch):
    monkeypatch.setattr(oto, "durum_hesapla", lambda f: _sahte_durum({"plan_taslagi"}))
    monkeypatch.setattr(oto._girdi_turu, "taze_zincirde_kaydet", lambda f: None)
    monkeypatch.setattr(_adim_durumu, "karar_durumu", lambda f: {"karar_a": {"durum": None}})
    monkeypatch.setattr(oto, "_sablon_planlari_temizle", lambda f: None)
    monkeypatch.setattr(oto, "_omurga_kapisi", lambda *a, **k: None)
    cagrilar = []
    rc, rapor = oto.baslat(film, durak=1, calistir=lambda k, a: cagrilar.append((k, a)) or (0, "", ""))
    assert any(a[0] == "plan-taslagi" for _, a in cagrilar)
    assert any("Karar A" in u for u in rapor["uyarilar"])


def test_karar_a_verildiyse_pilot_plan_taslagina_gecer(film, monkeypatch):
    (film / "onaylar.json").write_text(json.dumps({"onaylar": {}, "omurga_kapi": "engelle"}), encoding="utf-8")
    monkeypatch.setattr(oto, "durum_hesapla", lambda f: _sahte_durum({"plan_taslagi"}))
    monkeypatch.setattr(oto._girdi_turu, "taze_zincirde_kaydet", lambda f: None)
    monkeypatch.setattr(_adim_durumu, "karar_durumu", lambda f: {"karar_a": {"durum": "ok"}})
    monkeypatch.setattr(oto, "_sablon_planlari_temizle", lambda f: None)
    monkeypatch.setattr(oto, "_omurga_kapisi", lambda *a, **k: None)
    cagrilar = []
    oto.baslat(film, durak=1, calistir=lambda k, a: cagrilar.append((k, a)) or (0, "", ""))
    assert any(a[0] == "plan-taslagi" for _, a in cagrilar)


def test_pilot_karar_a_yazmaz():
    kaynak = (Path(oto.__file__)).read_text(encoding="utf-8")
    assert "karar_a\", \"--not" not in kaynak and "ver_karar_a" not in kaynak


# ---------------------------------------------------------------- K25/K27 kayitsiz oge

ONERILER = [{"tur": "nesne", "ad": "AMAT kalyonu", "neden": "", "sahneler": [1]},
            {"tur": "mekan", "ad": "Fırtına", "neden": "olay", "sahneler": [1]},
            {"tur": "nesne", "ad": "Sandal", "neden": "", "sahneler": [2]}]


def test_continuityde_kayitli_oneri_eksik_sayilmaz():
    kalan = _senaryo.kayitsiz_oneriler(ONERILER, CONT, [])
    assert [o["ad"] for o in kalan] == ["Fırtına", "Sandal"]


def test_id_ile_kayitli_oneri_de_dusulur():
    kalan = _senaryo.kayitsiz_oneriler([{"tur": "mekan", "ad": "acik_deniz", "neden": "", "sahneler": [1]}], CONT, [])
    assert kalan == []


def test_yok_sayilan_oneri_eksik_sayilmaz():
    kalan = _senaryo.kayitsiz_oneriler(ONERILER, CONT, [{"tur": "mekan", "ad": "fırtına"}])
    assert [o["ad"] for o in kalan] == ["Sandal"]


def test_oneri_yok_say_ayri_dosyaya_yazilir_senaryoya_dokunmaz(film):
    once = (film / "02_senaryo" / "senaryo.json").read_bytes()
    _senaryo.oneri_yok_say(film, "Fırtına", "mekan")
    _senaryo.oneri_yok_say(film, "Fırtına", "mekan")  # tekrar: tek kayit
    assert (film / "02_senaryo" / "senaryo.json").read_bytes() == once
    assert _senaryo.yok_sayilanlar(film) == [{"tur": "mekan", "ad": "Fırtına"}]


def test_baglanti_eksik_kayit_kayitlilari_ve_yok_sayilanlari_dusurur(film, monkeypatch):
    sen = {"sahneler": [{"id": "s1", "no": 1, "olay": "x", "detay": True, "planlar": [],
                         "yeni_oneriler": [o for o in ONERILER if o["sahneler"] == [1]]}]}
    (film / "02_senaryo" / "senaryo.json").write_text(json.dumps(sen), encoding="utf-8")
    _senaryo.oneri_yok_say(film, "Fırtına", "mekan")
    adlar = [o["ad"] for o in _senaryo.baglanti(film)["eksik_kayit"]]
    assert adlar == []


def test_oneri_yoksay_komutu(film):
    import subprocess
    betik = Path(oto.__file__).resolve().parent / "hikaye.py"
    r = subprocess.run([sys.executable, str(betik), "oneri-yoksay", str(film), "Fırtına", "--tur", "mekan", "--json"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert _senaryo.yok_sayilanlar(film) == [{"tur": "mekan", "ad": "Fırtına"}]
