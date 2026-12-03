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
    monkeypatch.setattr(oto._dogrulayici, "look_belirli", lambda f: {"durum": "gecti"})  # look onceden belirli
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


def test_yeni_filmde_dry_run_plani_karar_a_da_keser(film, monkeypatch):
    """Dry-run gercek kosunun yapacagini soyler: Karar A yoksa plan taslagi ve sonrasi planlanmaz, ozet karari anar."""
    (film / "onaylar.json").write_text(json.dumps({"onaylar": {}, "omurga_kapi": "engelle"}), encoding="utf-8")
    monkeypatch.setattr(oto, "durum_hesapla", lambda f: _sahte_durum({"baglanti", "plan_taslagi", "ses_taslagi"}))
    monkeypatch.setattr(_adim_durumu, "karar_durumu", lambda f: {"karar_a": {"durum": None}})
    rc, rapor = oto.baslat(film, durak=1, dry_run=True)
    adimlar = [c["adim"] for c in rapor["calistirilan"]]
    assert rc == 0 and "baglanti" in adimlar
    assert "plan_taslagi" not in adimlar and "ses_taslagi" not in adimlar
    assert "Karar A" in rapor["ozet"]


def test_karar_a_verildiyse_dry_run_plan_taslagini_planlar(film, monkeypatch):
    (film / "onaylar.json").write_text(json.dumps({"onaylar": {}, "omurga_kapi": "engelle"}), encoding="utf-8")
    monkeypatch.setattr(oto, "durum_hesapla", lambda f: _sahte_durum({"plan_taslagi"}))
    monkeypatch.setattr(_adim_durumu, "karar_durumu", lambda f: {"karar_a": {"durum": "ok"}})
    _, rapor = oto.baslat(film, durak=1, dry_run=True)
    assert "plan_taslagi" in [c["adim"] for c in rapor["calistirilan"]]


# ---------------------------------------------------------------- A6 kabul + kod denetimi

def test_yeni_filmde_eski_onaylar_karar_a_ya_eslenmez_ve_eski_diye_anilmaz():
    """Yeni (omurga kapili) filmde Karar A yalniz yonetmenin kendi kararidir; eski uc onay onu yerine koymaz."""
    kaynaklar = _kaynaklar(senaryo_kaynak="yonetmen", gorsel_onay=True)
    kaynaklar["karar"] = {"_kipi": "engelle"}
    durum, neden = _adim_durumu._ham_karar(None, kaynaklar)
    assert durum is None and "eski" not in neden.lower() and "Karar A" in neden


def test_karar_a_sorunu_once_bitmesi_gerekenleri_sayar(monkeypatch):
    """Pilot Karar A'da durunca karardan onceki eksik adimlari ve ilk donulecek adimi soyler."""
    import _omurga_kapi
    monkeypatch.setattr(_adim_durumu, "karar_durumu", lambda f: {"karar_a": {"durum": None}})
    adimlar = [{"id": "sinopsis", "ad": "Sinopsis", "tur": "adim", "durum": "gecti", "neden": ""},
               {"id": "look_oneri", "ad": "Look önerisi", "tur": "adim", "durum": "sirada", "neden": ""},
               {"id": "referanslar", "ad": "Referanslar", "tur": "adim", "durum": "kaldi", "neden": "kimlik görseli yok"},
               {"id": "karar_a", "ad": "Karar A", "tur": "karar", "durum": "bekliyor", "neden": ""},
               {"id": "plan_taslagi", "ad": "Plan taslağı", "tur": "adim", "durum": "bekliyor", "neden": ""}]
    monkeypatch.setattr(_adim_durumu, "hesapla", lambda f: {"adimlar": adimlar})
    sorun = _omurga_kapi.karar_a_sorunu("film")
    metin = " ".join(sorun["mesajlar"])
    assert "Look önerisi" in metin and "Referanslar (kimlik görseli yok)" in metin and "Plan" not in metin
    assert sorun["hedef_adim"] == "look_oneri"


def test_kayitsiz_turu_bilinmeyen_oneri_baska_grubun_genis_kimligine_yutulmaz():
    cont = {"characters": {"gemi_kaptani": {"tr": "Gemi kaptanı"}}, "objects": {"amat_kalyonu": {"tr": "Amat kalyonu"}}}
    kalan = _senaryo.kayitsiz_oneriler([{"ad": "gemi"}, {"ad": "amat", "tur": "nesne"}], cont, [])
    assert [o["ad"] for o in kalan] == ["gemi"]


def _yok_say_isci(args):
    film, ad = args
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
    import _senaryo as s
    s.oneri_yok_say(Path(film), ad, "nesne")


def test_oneri_yok_say_es_zamanli_cagrida_kayit_kaybolmaz(film):
    import multiprocessing
    adlar = [f"oge{i}" for i in range(8)]
    with multiprocessing.get_context("spawn").Pool(8) as havuz:
        havuz.map(_yok_say_isci, [(str(film), a) for a in adlar])
    assert sorted(o["ad"] for o in _senaryo.yok_sayilanlar(film)) == adlar


# ---------------------------------------------------------------- A6: Karar A oncesi look, kaynak ve referans pilotta

def test_yeni_filmde_pilot_karar_a_dan_once_look_kaynak_ve_referansi_yurutur(film, monkeypatch):
    (film / "onaylar.json").write_text(json.dumps({"onaylar": {}, "omurga_kapi": "engelle"}), encoding="utf-8")
    monkeypatch.setattr(oto, "durum_hesapla", lambda f: _sahte_durum({"kaynaklar", "referanslar", "plan_taslagi"}))
    monkeypatch.setattr(oto._girdi_turu, "taze_zincirde_kaydet", lambda f: None)
    monkeypatch.setattr(_adim_durumu, "karar_durumu", lambda f: {"karar_a": {"durum": None}})
    monkeypatch.setattr(oto._dogrulayici, "look_belirli", lambda f: {"durum": "eksik"})
    yurutulen = []
    monkeypatch.setattr(oto, "_durak1_adim_yurut", lambda f, a, d, r, c, u: yurutulen.append(a) or None)
    rc, rapor = oto.baslat(film, durak=1, calistir=lambda k, a: (0, "", ""))
    assert yurutulen == ["look", "kaynaklar", "referanslar"]
    assert rc == 0 and rapor["durum"] == "duraklatildi" and "Karar A" in rapor["ozet"]


def test_look_adimi_dna_oner_yaz_komutunu_tek_hattan_calistirir(film, monkeypatch):
    monkeypatch.setattr(oto._dogrulayici, "look_belirli", lambda f: {"durum": "eksik"})
    cagrilar = []
    hata = oto._durak1_adim_yurut(film, "look", "bekliyor", lambda k, a: cagrilar.append((k, a)) or (0, "", ""), [], [])
    assert hata is None and cagrilar == [("dna", ["oner", str(film), "--yaz"])]


def test_look_belirliyse_look_adimi_atlanir(film, monkeypatch):
    monkeypatch.setattr(oto._dogrulayici, "look_belirli", lambda f: {"durum": "gecti"})
    cagrilar = []
    assert oto._durak1_adim_yurut(film, "look", "bekliyor", lambda k, a: cagrilar.append(k) or (0, "", ""), [], []) is None
    assert cagrilar == []


def test_yeni_filmde_referans_ara_kapisi_yok_karar_a_kapsar(film, monkeypatch):
    (film / "onaylar.json").write_text(json.dumps({"onaylar": {}, "omurga_kapi": "engelle"}), encoding="utf-8")
    monkeypatch.setattr(oto, "durum_hesapla", lambda f: _sahte_durum({"keyframes"}))
    monkeypatch.setattr(oto._girdi_turu, "taze_zincirde_kaydet", lambda f: None)
    monkeypatch.setattr(_adim_durumu, "karar_durumu", lambda f: {"karar_a": {"durum": "ok"}})
    monkeypatch.setattr(oto._dogrulayici, "look_belirli", lambda f: {"durum": "gecti"})
    monkeypatch.setattr(oto, "_omurga_kapisi", lambda *a, **k: None)
    yurutulen = []
    monkeypatch.setattr(oto, "_durak1_adim_yurut", lambda f, a, d, r, c, u: yurutulen.append(a) or None)
    oto.baslat(film, durak=1, calistir=lambda k, a: (0, "", ""), referans_duraklat=True)
    assert "keyframes" in yurutulen
    assert not json.loads((film / "oto.json").read_text()).get("referans_bekliyor")


def test_eski_filmde_sira_ve_referans_kapisi_degismez(film, monkeypatch):
    monkeypatch.setattr(oto, "durum_hesapla", lambda f: _sahte_durum({"keyframes"}))
    monkeypatch.setattr(oto._girdi_turu, "taze_zincirde_kaydet", lambda f: None)
    monkeypatch.setattr(oto, "_omurga_kapisi", lambda *a, **k: None)
    yurutulen = []
    monkeypatch.setattr(oto, "_durak1_adim_yurut", lambda f, a, d, r, c, u: yurutulen.append(a) or None)
    rc, _ = oto.baslat(film, durak=1, calistir=lambda k, a: (0, "", ""), referans_duraklat=True)
    assert "keyframes" not in yurutulen and "look" not in yurutulen
    assert json.loads((film / "oto.json").read_text()).get("referans_bekliyor") is True


def test_yeni_filmde_dry_run_look_komutunu_karar_a_dan_once_planlar(film, monkeypatch):
    (film / "onaylar.json").write_text(json.dumps({"onaylar": {}, "omurga_kapi": "engelle"}), encoding="utf-8")
    monkeypatch.setattr(oto, "durum_hesapla", lambda f: _sahte_durum({"plan_taslagi"}))
    monkeypatch.setattr(_adim_durumu, "karar_durumu", lambda f: {"karar_a": {"durum": None}})
    monkeypatch.setattr(oto._dogrulayici, "look_belirli", lambda f: {"durum": "eksik"})
    _, rapor = oto.baslat(film, durak=1, dry_run=True)
    assert [c["komut"][:2] for c in rapor["calistirilan"]] == [["dna", "oner"]]


def test_plan_elle_yapildiysa_da_karar_a_sonrasi_adim_yurumez(film, monkeypatch):
    """Yonetmen plani elle yaptiysa plan_taslagi 'tamam'dir; pilot yine de Karar A'siz ses taslagina gecmez."""
    (film / "onaylar.json").write_text(json.dumps({"onaylar": {}, "omurga_kapi": "engelle"}), encoding="utf-8")
    monkeypatch.setattr(oto, "durum_hesapla", lambda f: _sahte_durum({"ses_taslagi"}))
    monkeypatch.setattr(oto._girdi_turu, "taze_zincirde_kaydet", lambda f: None)
    monkeypatch.setattr(_adim_durumu, "karar_durumu", lambda f: {"karar_a": {"durum": None}})
    monkeypatch.setattr(oto._dogrulayici, "look_belirli", lambda f: {"durum": "gecti"})
    yurutulen = []
    monkeypatch.setattr(oto, "_durak1_adim_yurut", lambda f, a, d, r, c, u: yurutulen.append(a) or None)
    rc, rapor = oto.baslat(film, durak=1, calistir=lambda k, a: (0, "", ""))
    assert yurutulen == [] and rapor["durum"] == "duraklatildi" and "Karar A" in rapor["ozet"]
    _, prova = oto.baslat(film, durak=1, dry_run=True)
    assert prova["calistirilan"] == [] and "Karar A" in prova["ozet"]


def test_dry_run_kaynak_ve_referans_uretimini_gosterir(film, monkeypatch):
    """Prova gercek kosunun GPU isini saklamaz: referansi eksik her kimlik ve kaynagi bekleyen her nesne listelenir."""
    (film / "onaylar.json").write_text(json.dumps({"onaylar": {}, "omurga_kapi": "engelle"}), encoding="utf-8")
    monkeypatch.setattr(oto, "durum_hesapla", lambda f: _sahte_durum({"kaynaklar", "referanslar", "plan_taslagi"}))
    monkeypatch.setattr(_adim_durumu, "karar_durumu", lambda f: {"karar_a": {"durum": None}})
    monkeypatch.setattr(oto._dogrulayici, "look_belirli", lambda f: {"durum": "gecti"})
    monkeypatch.setattr(oto._oto_kritik, "kaynak_durumu", lambda f: (["amat"], [], [], ["amat"]))
    monkeypatch.setattr(oto, "_sureklilik_kimlikleri", lambda f: [
        {"id": "deniz", "tur": "mekan", "ref": None}, {"id": "gece", "tur": "isik", "ref": "x.png"}])
    _, rapor = oto.baslat(film, durak=1, dry_run=True)
    komutlar = [(c["adim"], c["komut"][:2]) for c in rapor["calistirilan"]]
    assert komutlar == [("kaynaklar", ["gorsel", "kaynak"]), ("referanslar", ["gorsel", "mekan"])]
