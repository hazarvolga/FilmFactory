"""Task 5: motor_secimi, animatik ve k3 icin kaynak ve dogrulayicilar (artik tanimsiz degil)."""
import json

import pytest

import _adim_durumu
import _dogrulayici

BRIEF = """# Brief: Test

- Amac (bu film ne ise yarayacak): deneme
- Sure hedefi: 30 sn
- Platform ve en-boy orani: YouTube 16:9
- **Gosterim bolgesi (ulkeler, ISO kodu):** TR
- GPU bütçesi (en fazla kaç saat üretim): 4 saat
"""


@pytest.fixture
def iskelet(tmp_path):
    f = tmp_path / "test-001"
    for d in ("00_brief", "02_senaryo", "03_previz"):
        (f / d).mkdir(parents=True)
    (f / "00_brief" / "brief.md").write_text(BRIEF, encoding="utf-8")
    (f / "00_brief" / "anlatim.md").write_text("Kisa anlatim metni.", encoding="utf-8")
    (f / "02_senaryo" / "senaryo.json").write_text(json.dumps({"sahneler": []}), encoding="utf-8")
    (f / "03_previz" / "shotlist.json").write_text(
        json.dumps({"aspect": "16:9", "territory": "TR", "h3_lisans_kabul": True, "shots": []}),
        encoding="utf-8",
    )
    (f / "continuity.json").write_text(json.dumps({}), encoding="utf-8")
    (f / "onaylar.json").write_text(json.dumps({"kip": "otomatik", "onaylar": {}}), encoding="utf-8")
    return f


def _hepsi_tamam_kaynaklar(tan, k3_durum=None):
    oto_k, akis_k, kapi_k = {}, {}, {}
    for a in tan["adimlar"]:
        k = a.get("kaynak") or ""
        tur, _, ad = k.partition(":")
        if tur == "oto":
            oto_k[ad] = {"durum": "tamam", "kaynak": "yonetmen", "ozet": "ok"}
        elif tur == "akis":
            akis_k[ad] = {"durum": "yapildi", "ozet": "ok", "onay": True}
        elif tur == "kapi":
            kapi_k[ad] = {"durum": "ok", "detay": "ok"}
    kilit_k = {"kilit_1": {"durum": "ok"}, "kilit_2": {"durum": "ok"}}
    dogrulama = {d: {"durum": "gecti", "neden": "ok", "oneri": None, "olcum": {}}
                 for a in tan["adimlar"] for d in a.get("dogrulayicilar") or []}
    return {"oto": oto_k, "akis": akis_k, "kapi": kapi_k, "kilit": kilit_k, "dogrulama": dogrulama,
            "karar": {"karar_a": {"durum": "ok", "not": "ok"}, "k3": k3_durum or {"durum": None}}}


def _adim(rapor, aid):
    return next(a for a in rapor["adimlar"] if a["id"] == aid)


# ---------------------------------------------------------------- workflow.json ve hesapla

def test_uc_adim_artik_tanimsiz_degil(iskelet):
    r = _adim_durumu.hesapla(iskelet)
    for aid in ("motor_secimi", "animatik", "k3"):
        assert _adim(r, aid)["durum"] != "tanimsiz", f"{aid} hala tanimsiz"
    assert not [a["id"] for a in r["adimlar"] if a["durum"] == "tanimsiz"]


# ---------------------------------------------------------------- motor_secili

def test_motor_secili_plan_yoksa_eksik(iskelet):
    sonuc = _dogrulayici.DOGRULAYICILAR["motor_secili"](iskelet)
    assert sonuc["durum"] == "eksik"


def test_motorsuz_plan_motor_secimi_kaldi(iskelet):
    (iskelet / "03_previz" / "shotlist.json").write_text(
        json.dumps({"shots": [{"id": "sc01_sh01", "engine": "h3"}, {"id": "sc01_sh02"}]}),
        encoding="utf-8",
    )
    sonuc = _dogrulayici.DOGRULAYICILAR["motor_secili"](iskelet)
    assert sonuc["durum"] == "kaldi" and "sc01_sh02" in sonuc["neden"] and sonuc["oneri"]

    tan = _adim_durumu.tanim()
    k = _hepsi_tamam_kaynaklar(tan)
    k["dogrulama"]["motor_secili"] = sonuc
    r = _adim_durumu.birlestir(tan, k)
    assert _adim(r, "motor_secimi")["durum"] == "kaldi"


def test_gecersiz_motor_kaldi_gecerli_motorlar_gecti(iskelet):
    (iskelet / "03_previz" / "shotlist.json").write_text(
        json.dumps({"shots": [{"id": "sc01_sh01", "engine": "runway"}]}),
        encoding="utf-8",
    )
    assert _dogrulayici.DOGRULAYICILAR["motor_secili"](iskelet)["durum"] == "kaldi"

    (iskelet / "03_previz" / "shotlist.json").write_text(
        json.dumps({"shots": [
            {"id": "sc01_sh01", "engine": "h3"},
            {"id": "sc01_sh02", "engine": "kod"},
            {"id": "sc01_sh03", "engine": "blender"},
        ]}),
        encoding="utf-8",
    )
    sonuc = _dogrulayici.DOGRULAYICILAR["motor_secili"](iskelet)
    assert sonuc["durum"] == "gecti"


# ---------------------------------------------------------------- animatik_var

def test_animatiksiz_bekliyor(iskelet):
    sonuc = _dogrulayici.DOGRULAYICILAR["animatik_var"](iskelet)
    assert sonuc["durum"] == "eksik"
    r = _adim_durumu.hesapla(iskelet)
    assert _adim(r, "animatik")["durum"] == "bekliyor"


def test_animatik_suresi_pozitifse_gecti_sifirsa_kaldi(iskelet):
    anim = iskelet / "03_previz" / "animatic" / "animatic-v1.mp4"
    anim.parent.mkdir(parents=True)
    anim.write_bytes(b"mp4")

    gecti = _dogrulayici.animatik_var(iskelet, sure=lambda p: 12.5)
    assert gecti["durum"] == "gecti" and gecti["olcum"]["sure"] == 12.5

    kaldi = _dogrulayici.animatik_var(iskelet, sure=lambda p: 0.0)
    assert kaldi["durum"] == "kaldi" and kaldi["oneri"]


# ---------------------------------------------------------------- k3 (karar:k3)

def test_k3_onay_durumlari_ve_bitti(iskelet):
    # Onay yok -> durum None -> omurgada onay_bekliyor (eski karar_a parcalarindan yanlislikla onayli olmaz)
    assert _adim_durumu.karar_durumu(iskelet)["k3"]["durum"] is None
    tan = _adim_durumu.tanim()
    k = _hepsi_tamam_kaynaklar(tan, k3_durum={"durum": None})
    r0 = _adim_durumu.birlestir(tan, k)
    assert _adim(r0, "k3")["durum"] == "onay_bekliyor"
    assert r0["bitti"] is False

    # Otomatik on-onay -> yonetmen onayi sayilmaz, onay_bekliyor
    (iskelet / "onaylar.json").write_text(
        json.dumps({"kip": "otomatik", "onaylar": {"teslim": {"kaynak": "otomatik", "not": "pilot"}}}),
        encoding="utf-8",
    )
    kd_oto = _adim_durumu.karar_durumu(iskelet)
    assert kd_oto["k3"]["durum"] == "otomatik"
    r_oto = _adim_durumu.birlestir(tan, _hepsi_tamam_kaynaklar(tan, k3_durum=kd_oto["k3"]))
    assert _adim(r_oto, "k3")["durum"] == "onay_bekliyor"

    # Yonetmen teslim onayi -> onayli ve tum adimlar tamam -> bitti True
    (iskelet / "onaylar.json").write_text(
        json.dumps({"kip": "otomatik", "onaylar": {"teslim": {"kaynak": "yonetmen", "not": "Teslime hazir"}}}),
        encoding="utf-8",
    )
    kd_yon = _adim_durumu.karar_durumu(iskelet)
    assert kd_yon["k3"]["durum"] == "ok"
    r_ok = _adim_durumu.birlestir(tan, _hepsi_tamam_kaynaklar(tan, k3_durum=kd_yon["k3"]))
    assert _adim(r_ok, "k3")["durum"] == "onayli"
    assert r_ok["bitti"] is True
