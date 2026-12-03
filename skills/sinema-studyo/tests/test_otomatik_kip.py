"""Faz B: otomatik kip. Yonetmen kararlari (Karar A, K1, K2) otomatik kipte pilotu durdurmaz, uyari olur; pilot
yine de Karar A'yi asla yazmaz. 'kaldi' adim (gercek eksik) her kipte durdurur. H3 lisansi hic otomatiklesmez."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

import _adim_durumu  # noqa: E402
import _omurga_kapi  # noqa: E402
import oto  # noqa: E402


def _omurga(**durumlar):
    adimlar = []
    for a in _adim_durumu.tanim()["adimlar"]:
        d = durumlar.get(a["id"], "onayli" if a.get("tur") == "karar" else "gecti")
        adimlar.append({"id": a["id"], "ad": a["ad"], "tur": a.get("tur", "adim"), "durum": d, "neden": "",
                        "oneri": None})
    return {"adimlar": adimlar, "bitti": False, "ozet": "omurga ozeti", "siradaki": None, "kosu": {}}


@pytest.fixture()
def film(tmp_path):
    f = tmp_path / "film"
    for d in ("00_brief", "02_senaryo", "03_previz", "05_kurgu", "08_teslim"):
        (f / d).mkdir(parents=True)
    (f / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [{"id": "sh01", "engine": "kod"}]}), encoding="utf-8")
    (f / "continuity.json").write_text("{}", encoding="utf-8")
    return f


def _kip(film, kip):
    (film / "onaylar.json").write_text(json.dumps({"onaylar": {}, "omurga_kapi": "engelle", "kip": kip}), encoding="utf-8")


def test_kip_varsayilani_yonetmen_yeni_film_otomatik(film, tmp_path):
    assert _adim_durumu.karar_kipi(film) == "yonetmen"
    _kip(film, "otomatik")
    assert _adim_durumu.karar_kipi(film) == "otomatik"
    subprocess.run([sys.executable, str(SCRIPTS / "film_baslat.py"), "yeni", "--kok", str(tmp_path)], check=True,
                   capture_output=True)
    assert _adim_durumu.karar_kipi(tmp_path / "yeni") == "otomatik"


def test_otomatik_kipte_onay_bekleyen_karar_durdurmaz_uyari_olur(film, monkeypatch):
    _kip(film, "otomatik")
    monkeypatch.setattr(_adim_durumu, "hesapla", lambda f: _omurga(karar_a="onay_bekliyor", k1="onay_bekliyor"))
    assert _omurga_kapi.giris(film, 2) is None
    uyarilar = _omurga_kapi.otomatik_uyarilari(film, 2)
    assert len(uyarilar) == 2 and all("otomatik geçildi" in u for u in uyarilar)


def test_otomatik_kipte_girdisi_hazir_olmayan_karar_yine_durdurur(film, monkeypatch):
    _kip(film, "otomatik")
    monkeypatch.setattr(_adim_durumu, "hesapla", lambda f: _omurga(k1="bekliyor"))
    assert _omurga_kapi.giris(film, 2)["adim"] == "k1"


def test_otomatik_kipte_kaldi_adim_yine_durdurur(film, monkeypatch):
    _kip(film, "otomatik")
    monkeypatch.setattr(_adim_durumu, "hesapla", lambda f: _omurga(goz_denetimi="kaldi", k1="onay_bekliyor"))
    assert _omurga_kapi.giris(film, 2)["adim"] == "goz_denetimi"


def test_yonetmen_kipinde_onay_bekleyen_karar_durdurur(film, monkeypatch):
    _kip(film, "yonetmen")
    monkeypatch.setattr(_adim_durumu, "hesapla", lambda f: _omurga(k1="onay_bekliyor"))
    assert _omurga_kapi.giris(film, 2)["adim"] == "k1"
    assert _omurga_kapi.otomatik_uyarilari(film, 2) == []


def test_otomatik_kipte_karar_a_bekletmez_ama_eksik_girdide_bekletir(film, monkeypatch):
    _kip(film, "otomatik")
    monkeypatch.setattr(_adim_durumu, "hesapla", lambda f: _omurga(karar_a="onay_bekliyor"))
    assert _omurga_kapi.karar_a_sorunu(film) is None
    monkeypatch.setattr(_adim_durumu, "hesapla", lambda f: _omurga(karar_a="bekliyor"))
    assert _omurga_kapi.karar_a_sorunu(film) is not None


def test_otomatik_kipte_durak3_k2_siz_baslar_ve_uyarir(film, monkeypatch):
    _kip(film, "otomatik")
    hedef = film / "08_teslim" / "masters" / "m.mp4"
    monkeypatch.setattr(oto, "_durak3_plan", lambda f, b: ([("master", "teslim", [str(f)])], film / "x.mp4", hedef))
    monkeypatch.setattr(_adim_durumu, "hesapla", lambda f: _omurga(k2="onay_bekliyor"))
    cagrilar = []
    rc, rapor = oto.baslat(film, durak=3, calistir=lambda k, a: cagrilar.append(k) or (0, "", ""))
    assert cagrilar and rapor["durum"] != "duraklatildi"
    assert any("K2" in u and "otomatik geçildi" in u for u in rapor["uyarilar"])


def test_pilot_otomatik_kipte_de_karar_a_yazmaz(film, monkeypatch):
    _kip(film, "otomatik")
    monkeypatch.setattr(_adim_durumu, "hesapla", lambda f: _omurga(karar_a="onay_bekliyor"))
    assert oto._karar_a_kapisi(film, [], uyarilar := []) is None
    assert any("Karar A" in u for u in uyarilar)
    assert "karar_a" not in json.loads((film / "onaylar.json").read_text())["onaylar"]


def test_kip_degistirme_komutu_tek_hattan(film):
    _kip(film, "otomatik")
    r = subprocess.run([sys.executable, str(SCRIPTS / "onay.py"), "kip", str(film), "--kip", "yonetmen"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    veri = json.loads((film / "onaylar.json").read_text())
    assert veri["kip"] == "yonetmen" and veri["omurga_kapi"] == "engelle"
    r = subprocess.run([sys.executable, str(SCRIPTS / "onay.py"), "kip", str(film), "--kip", "hizli"],
                       capture_output=True, text=True)
    assert r.returncode != 0


def test_hunyuan_glb_varsayilan_kapali(monkeypatch):
    monkeypatch.setattr(oto._ortak, "ayarlar", lambda: {})
    assert oto._glb_otomatik_mi() is False
    monkeypatch.setattr(oto._ortak, "ayarlar", lambda: {"glb_otomatik": True})
    assert oto._glb_otomatik_mi() is True


def test_prova_niyet_ve_keyframe_uretimini_gosterir(film, monkeypatch):
    """Prova gercek kosuyla ayni isi soyler: kartsiz AI plani icin niyet, karesiz AI plani icin keyframe (GPU)."""
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [
        {"id": "sh01", "engine": "h3", "notes_tr": "Gemi dalgada"}, {"id": "sh02", "engine": "kod"}]}), encoding="utf-8")
    monkeypatch.setattr(oto, "_diskte_keyframe", lambda f, s: None)
    niyet = oto._durak1_prova_komutlari(film, "niyet", "bekliyor")
    kare = oto._durak1_prova_komutlari(film, "keyframes", "bekliyor")
    assert [(k, a[0], a[2]) for k, a in niyet] == [("niyet", "yaz", "sh01")]
    assert [(k, a[0], a[3]) for k, a in kare] == [("gorsel", "kare", "sh01")]


# ---------------------------------------------------------------- goz denetimi (3 madde) otomatik kipte uyari

import _kapi  # noqa: E402
import _uretim_kapilari  # noqa: E402


def _kareli_film(film, kontrol=False):
    kf = film / "03_previz" / "keyframes"
    kf.mkdir(parents=True, exist_ok=True)
    (kf / "sh01.png").write_bytes(b"\x89PNG\r\n\x1a\nkare")
    shot = {"id": "sh01", "engine": "h3", "keyframe": "03_previz/keyframes/sh01.png",
            **({"keyframe_kontrol": "gerekli"} if kontrol else {})}
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [shot]}), encoding="utf-8")


def test_otomatik_kipte_goz_kaydi_eksik_uyari_olur_blok_degil(film):
    _kareli_film(film)
    _kip(film, "otomatik")
    blok, uyari = _kapi.keyframe_sorunu_kipe_gore(film)
    assert blok == "" and "sh01" in uyari
    _kip(film, "yonetmen")
    blok, uyari = _kapi.keyframe_sorunu_kipe_gore(film)
    assert "sh01" in blok and uyari == ""


def test_otomatik_kipte_kontrol_gerekli_kare_yine_bloklar(film):
    _kareli_film(film, kontrol=True)
    _kip(film, "otomatik")
    blok, _ = _kapi.keyframe_sorunu_kipe_gore(film)
    assert "kontrol gerekli" in blok


def test_otomatik_kipte_look_gate_goz_maddesi_otomatik_isaretli(film):
    _kareli_film(film)
    _kip(film, "otomatik")
    madde = next(m for m in _uretim_kapilari._look_gate(film, json.loads(
        (film / "03_previz" / "shotlist.json").read_text()))["maddeler"] if m["id"] == "keyframe_goz")
    assert madde["durum"] == "uyari" and madde.get("otomatik") is True


def test_otomatik_isaretli_kapi_maddesi_kaldi_degil_onay_bekliyor():
    assert _adim_durumu._ham_kapi({"durum": "uyari", "detay": "x", "otomatik": True})[0] == "onay_bekliyor"
    assert _adim_durumu._ham_kapi({"durum": "blok", "detay": "x"})[0] == "kaldi"


def test_otomatik_kipte_goz_denetimi_durak2_yi_durdurmaz_uyarir(film, monkeypatch):
    _kip(film, "otomatik")
    monkeypatch.setattr(_adim_durumu, "hesapla", lambda f: _omurga(goz_denetimi="onay_bekliyor"))
    assert _omurga_kapi.giris(film, 2) is None
    assert any("Göz denetimi" in u and "otomatik geçildi" in u for u in _omurga_kapi.otomatik_uyarilari(film, 2))


def test_otomatik_kipte_onay_listesi_goz_ve_storyboard_eksigini_uyari_yapar_blok_degil(film):
    """GUI 'Onayla ve Cekimi Baslat' dugmesi onay liste kapilarindan beslenir: otomatik kipte engel olmamali."""
    import onay
    _kareli_film(film)
    (film / "03_previz" / "storyboard_p1.png").write_bytes(b"png")
    _kip(film, "otomatik")
    veri = onay.durum_ozeti(film)
    engeller = {k["ad"] for k in veri["kapilar"] if k["sorun"]}
    assert "keyframe" not in engeller and "storyboard" not in engeller
    assert {u["ad"] for u in veri["uyarilar"]} >= {"keyframe", "storyboard"}
    _kip(film, "yonetmen")
    veri = onay.durum_ozeti(film)
    assert {k["ad"] for k in veri["kapilar"] if k["sorun"]} >= {"keyframe", "storyboard"} and veri["uyarilar"] == []


def test_otomatik_kipte_kontrol_gerekli_onay_listesinde_blok_kalir(film):
    import onay
    _kareli_film(film, kontrol=True)
    _kip(film, "otomatik")
    assert any(k["ad"] == "keyframe" and "kontrol gerekli" in k["sorun"] for k in onay.durum_ozeti(film)["kapilar"])
