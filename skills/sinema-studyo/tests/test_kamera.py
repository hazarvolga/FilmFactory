"""sinema-studyo kamera hareketi katalogu testleri (_kamera.py, kamera.py, _tarif kok gruplari)."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _gramer  # noqa: E402
import _kamera  # noqa: E402
import _tarif  # noqa: E402
import kamera  # noqa: E402

ESKI_GRUPLAR = (
    ("dolly", "push"), ("truck", "track"), ("pan",), ("tilt",), ("orbit", "arc"),
    ("cran",), ("rack focus",), ("handheld",), ("zoom",))
ZORUNLU = ("id", "ad_tr", "ad_en", "kategori", "kok", "istem", "ne_zaman", "tuzak", "h3_uyum")


# ---- katalog butunlugu ----
def test_katalogda_92_benzersiz_hareket_ve_8_kategori_var():
    hareketler = _kamera.hareketler()
    assert len(hareketler) == 92
    assert len({h["id"] for h in hareketler}) == 92
    assert len(_kamera.kategoriler()) == 8
    assert {h["kategori"] for h in hareketler} == set(_kamera.kategoriler())


def test_her_hareketin_zorunlu_alanlari_dolu():
    for h in _kamera.hareketler():
        eksik = [a for a in ZORUNLU if a != "kok" and not str(h.get(a, "")).strip()]
        assert not eksik, f"{h.get('id')}: bos alan {eksik}"
        assert "kok" in h


def test_h3_uyumu_yalniz_uc_degerden_biri():
    assert {h["h3_uyum"] for h in _kamera.hareketler()} <= {"guclu", "riskli", "denenmedi"}


def test_turkce_alanlarda_uzun_tire_yok():
    for h in _kamera.hareketler():
        assert "—" not in h["ad_tr"] + h["ne_zaman"] + h["tuzak"], h["id"]


def test_katalog_istemi_tek_kamera_hareketi_sayilir():
    for h in _kamera.hareketler():
        gruplar = _gramer._hareket_gruplari(h["istem"])
        assert len(gruplar) <= 1, f"{h['id']}: {h['istem']!r} -> {gruplar}"


def test_hareketler_kopya_doner_katalog_degismez():
    _kamera.hareketler()[0]["ad_tr"] = "bozuldu"
    assert _kamera.hareketler()[0]["ad_tr"] != "bozuldu"


# ---- arama ve bulma ----
def test_bul_kimlikle_getirir_bilinmeyende_none():
    assert _kamera.bul("dolly-in")["ad_en"] == "Dolly in"
    assert _kamera.bul("uydurma-hareket") is None


def test_ara_ingilizce_adla_bulur():
    assert "whip-pan-right" in {h["id"] for h in _kamera.ara("whip pan")}


def test_ara_turkce_adla_ve_aksansiz_yazimla_bulur():
    aksanli = {h["id"] for h in _kamera.ara("yörünge")}
    aksansiz = {h["id"] for h in _kamera.ara("yorunge")}
    assert "orbit-clockwise" in aksanli and aksanli == aksansiz


def test_ara_kategoriyle_daraltir():
    sonuc = _kamera.ara("", kategori="araclar")
    assert len(sonuc) == 4 and all(h["kategori"] == "araclar" for h in sonuc)


def test_ara_eslesme_yoksa_bos_liste():
    assert _kamera.ara("zzz-olmayan") == []


# ---- _tarif kok gruplari ----
def test_eski_dokuz_grup_sirasiyla_korunur():
    yeni = _tarif.KAMERA_HAREKETLERI
    assert len(yeni) > len(ESKI_GRUPLAR)
    for eski, simdiki in zip(ESKI_GRUPLAR, yeni):
        assert simdiki[:len(eski)] == eski


@pytest.mark.parametrize("metin", ["slow pedestal up", "slow dutch roll to a slant", "short jib up", "small slider move"])
def test_yeni_kokler_taninir(metin):
    assert len(_gramer._hareket_gruplari(metin)) == 1


def test_bilesik_hareket_tek_hareket_sayilir():
    assert _gramer.karmasiklik_uyarilari([{"id": "a", "move": "slow dolly zoom on his face"}]) == []
    assert _gramer.karmasiklik_uyarilari([{"id": "a", "move": "dolly zoom then pan right"}])


def test_eski_cift_hareket_uyarisi_surer():
    assert _gramer.karmasiklik_uyarilari([{"id": "a", "move": "slow orbit while craning down"}])
    assert _gramer.karmasiklik_uyarilari([{"id": "a", "move": "slow dolly push in"}]) == []


# ---- komut ----
def test_komut_goster_json_tek_hareketi_basar(capsys):
    kamera.main(["goster", "crane-up", "--json"])
    assert json.loads(capsys.readouterr().out)["id"] == "crane-up"


def test_komut_liste_kategoriyle_sayar(capsys):
    kamera.main(["liste", "--kategori", "zoom", "--json"])
    assert len(json.loads(capsys.readouterr().out)) == 11


def test_komut_ara_duz_metinde_istemi_gosterir(capsys):
    kamera.main(["ara", "dolly in"])
    assert "dolly-in" in capsys.readouterr().out


def test_komut_bilinmeyen_kimlikte_cikis_2():
    with pytest.raises(SystemExit) as e:
        kamera.main(["goster", "uydurma"])
    assert e.value.code == 2


def test_komut_bilinmeyen_kategoride_cikis_2():
    with pytest.raises(SystemExit) as e:
        kamera.main(["liste", "--kategori", "uydurma"])
    assert e.value.code == 2


# ---- olcek / aci listeleri ve GUI ozeti ----
def test_olcek_ve_aci_listeleri_sabit_sirada_ingilizce_ve_turkce():
    assert len(_kamera.OLCEKLER) == 9 and len(_kamera.ACILAR) == 11
    assert _kamera.OLCEKLER[0]["en"] == "Extreme wide shot" and _kamera.OLCEKLER[0]["tr"] == "Çok geniş plan"
    assert _kamera.OLCEKLER[-1]["en"] == "Insert detail shot" and _kamera.OLCEKLER[-1]["tr"] == "Detay planı"
    assert _kamera.ACILAR[0]["en"] == "Eye level" and _kamera.ACILAR[-1]["tr"] == "Profil"
    for oge in (*_kamera.OLCEKLER, *_kamera.ACILAR):
        assert set(oge) == {"en", "tr", "ne_zaman"} and all(str(v).strip() for v in oge.values())
        assert "—" not in oge["tr"] + oge["ne_zaman"]


def test_katalog_ozeti_gui_icin_kisa_alanlari_doner():
    ozet = _kamera.katalog_ozeti()
    assert set(ozet) == {"olcekler", "acilar", "hareketler", "kategoriler"}
    assert len(ozet["olcekler"]) == 9 and len(ozet["acilar"]) == 11 and len(ozet["hareketler"]) == 92
    assert set(ozet["hareketler"][0]) == {"id", "ad_tr", "ad_en", "kategori", "ne_zaman", "h3_uyum"}
    assert ozet["kategoriler"] == _kamera.kategoriler()
    ozet["olcekler"][0]["tr"] = "bozuldu"
    assert _kamera.katalog_ozeti()["olcekler"][0]["tr"] == "Çok geniş plan"
