"""Kimlik adi normallestirme ve eslesme (arka-sokak canli testi, 05.12.2026): ayni varlik ikinci kez kaydolmasin."""
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _kimlik_ad as ka  # noqa: E402
import _sureklilik as su  # noqa: E402


def test_plan_ve_sahne_kimligi_deseni():
    for oid in ("sc01_sh01", "sc12_sh03b", "s01", "s7"):
        assert ka.plan_kimligi_mi(oid), oid
    for oid in ("saatler", "sokak_s1", "sc01", "husnu_usta", "s"):
        assert not ka.plan_kimligi_mi(oid), oid


def test_turkce_ek_ve_iyelik_ayni_ad_sayilir():
    assert ka.ayni_ad("pirinç masa saati", "pirinc_masa_saat")
    assert ka.ayni_ad("Saatler", "saat")
    assert ka.ayni_ad("Dükkânın", "dukkan")
    assert ka.ayni_ad("Hüsnü Usta", "husnu_usta")


def test_ek_olmayan_fark_ayni_ad_sayilmaz():
    assert not ka.ayni_ad("kalem", "kale")
    assert not ka.ayni_ad("masal", "masa")
    # fazladan sozcuk ayri varlik olabilir (dukkanin vitrini dukkanin kendisi degil)
    assert not ka.ayni_ad("Kadıköy'deki küçük dükkânın dışı/vitrin", "kadikoy_deki_kucuk_dukkan")


def test_saat_dilimleri_tek_sozlukle_eslesir():
    assert ka.saat_dilimi("Akşam") == ka.saat_dilimi("evening") == "aksam"
    assert ka.saat_dilimi("gece") == ka.saat_dilimi("night")
    assert ka.saat_dilimi("Gün batımı") == ka.saat_dilimi("sunset")
    assert ka.saat_dilimi("Dükkân") is None


def test_kayitli_esini_bul_id_ve_tr_adina_bakar():
    kayitlar = {"husnu_usta": {"tr": "Hüsnü Usta"}, "pirinc_masa_saat": {"tr": "kalın, dikdörtgen gövde ince ayaklarla, masif pirinç"}}
    assert ka.kayitli_esini_bul("characters", "Hüsnü Usta", kayitlar) == "husnu_usta"
    assert ka.kayitli_esini_bul("objects", "pirinç masa saati", kayitlar) == "pirinc_masa_saat"
    assert ka.kayitli_esini_bul("objects", "anahtarlık", kayitlar) is None
    assert ka.kayitli_esini_bul("time_of_day", "evening", {"aksam": {"tr": "Akşam"}}) == "aksam"
    assert ka.kayitli_esini_bul("locations", "evening", {"aksam": {"tr": "Akşam"}}) is None


def test_kimlik_sozcuk_sinirinda_kesilir_ve_alt_cizgiyle_bitmez():
    oid = su.temiz_id("Kadıköy'ün arka sokaklarından birindeki küçük dükkân")
    assert oid == "kadikoy_un_arka_sokaklarindan_birindeki"
    assert not oid.endswith("_") and len(oid) <= 40
    assert su.temiz_id("a" * 50) == "a" * 40
    assert su.temiz_id("Hüsnü Usta") == "husnu_usta"


def test_olasi_kopyalar_arka_sokak_ciftlerini_raporlar():
    cont = {
        "locations": {"arka_sokak_dukkan": {"tr": "iç mekan, küçük dikdörtgen oda, ahşap ve cam yüzeyler, insan yok"},
                      "kadikoy_un_arka_sokaklarindan_birindeki_": {"tr": "Kadıköy'ün arka sokaklarından birindeki küçük dükkân"},
                      "kadikoy_deki_kucuk_dukkan": {"tr": "Kadıköy'deki küçük dükkân"}},
        "time_of_day": {"aksam": {"tr": "Akşam"}, "evening": {"tr": "alçak asılı yapay lamba"}},
        "objects": {"pirinc_masa_saat": {"tr": "kalın gövde"}, "pirinc_masa_saati": {"tr": "pirinç masa saati"},
                    "sc01_sh01": {"tr": "saatlerle kaplı dükkân"}, "anahtarlik": {"tr": "anahtarlık"}},
        "characters": {"husnu_usta": {"tr": "Hüsnü Usta"}},
    }
    rapor = ka.olasi_kopyalar(cont)
    ciftler = {(r["grup"], tuple(sorted(r["kimlikler"]))) for r in rapor["ciftler"]}
    assert ("time_of_day", ("aksam", "evening")) in ciftler
    assert ("objects", ("pirinc_masa_saat", "pirinc_masa_saati")) in ciftler
    assert ("locations", ("kadikoy_deki_kucuk_dukkan", "kadikoy_un_arka_sokaklarindan_birindeki_")) in ciftler
    assert ("locations", ("arka_sokak_dukkan", "kadikoy_un_arka_sokaklarindan_birindeki_")) in ciftler
    assert not any("anahtarlik" in k for _, k in ciftler)
    assert rapor["plan_kimligi"] == [{"grup": "objects", "kimlik": "sc01_sh01"}]


def test_gece_yarisi_ve_aksamustu_ayri_dilim_degil():
    assert ka.saat_dilimi("gece yarısı") is None
    assert ka.saat_dilimi("geceyarisi") is None
    assert ka.saat_dilimi("midnight") is None
    assert ka.saat_dilimi("akşamüstü") is None


def test_tek_harfli_ekte_kok_en_az_dort_harf():
    assert not ka.sozcuk_es("kar", "kara")
    assert not ka.sozcuk_es("bal", "bale")
    assert ka.sozcuk_es("dukkan", "dukkani")
    assert ka.sozcuk_es("saat", "saati")
    assert ka.sozcuk_es("saat", "saatler")
