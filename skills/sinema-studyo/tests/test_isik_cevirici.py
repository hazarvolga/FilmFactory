"""sinema-studyo _isik_cevirici.py (Observable Lighting Translator) birim testleri."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _isik_cevirici  # noqa: E402


# ---- oran cevirisi ve en-boy orani korumasi ----
@pytest.mark.parametrize(
    ("girdi", "beklenen_parca", "yasak_token"),
    [
        ("1:1 flat ratio", "shadowless", "1:1"),
        ("2:1 lighting ratio", "high-key", "2:1"),
        ("4:1 contrast ratio", "detail still readable", "4:1"),
        ("8:1 lighting ratio", "near-black", "8:1"),
        ("16:1 contrast ratio", "fully crushed", "16:1"),
        ("16:1+ noir", "fully crushed", "16:1"),
    ],
)
def test_oranlar_gozlenebilir_ingilizceye_cevrilir(girdi, beklenen_parca, yasak_token):
    sonuc = _isik_cevirici.isik_cevir(shot_lighting=girdi)
    assert beklenen_parca in sonuc["prompt_en"].lower()
    assert yasak_token not in sonuc["prompt_en"]
    assert "ratio" not in sonuc["prompt_en"].lower()
    assert yasak_token in sonuc["temizlenen"]


def test_en_boy_oranlari_isik_orani_olarak_silinmez():
    metin = "2.39:1 wide framing, 16:9 composition, 1.85:1 frame, aspect ratio 1:1"
    assert _isik_cevirici.yasakli_terim_tara(metin) == []


# ---- Kelvin cevirisi ve 4K/8K korumasi ----
@pytest.mark.parametrize(
    ("kelvin", "beklenen_parca"),
    [
        ("1800K", "candlelight"),
        ("2700K", "golden amber"),
        ("3200K", "tungsten"),
        ("3200k", "tungsten"),
        ("5600K", "daylight"),
        ("6500K", "overcast"),
        ("10000K", "blue twilight"),
    ],
)
def test_kelvin_degerleri_gozlenebilir_sicakliga_cevrilir(kelvin, beklenen_parca):
    sonuc = _isik_cevirici.isik_cevir(shot_lighting=f"key light at {kelvin}")
    assert beklenen_parca in sonuc["prompt_en"].lower()
    assert kelvin.lower() not in sonuc["prompt_en"].lower()
    assert any(t.lower() == kelvin.lower() for t in sonuc["temizlenen"])


def test_4k_ve_8k_kelvin_sayilmaz():
    assert _isik_cevirici.yasakli_terim_tara("clean 4K master 8K texture") == []


# ---- set ekipmani temizleme & cevirme ----
@pytest.mark.parametrize(
    ("ekipman", "beklenen_ipucu"),
    [
        ("HMI lamp through window", "daylight beam"),
        ("ARRI SkyPanel overhead", ""),
        ("Aputure 600d from left", "directional light source"),
        ("Kessler slider shot", ""),
        ("12x12 softbox key", "large soft source"),
        ("large diffuser on right", "soft diffused light"),
        ("bounce board fill", "gentle reflected fill"),
        ("kino flo ambient", "tubular ambient"),
        ("tungsten fresnel backlight", "hard-edged beam"),
    ],
)
def test_ekipman_adlari_temizlenir_ve_cevrilir(ekipman, beklenen_ipucu):
    sonuc = _isik_cevirici.isik_cevir(shot_lighting=ekipman)
    alt = sonuc["prompt_en"].lower()
    for yasak in ("hmi", "arri", "aputure", "kessler", "softbox", "diffuser", "bounce board", "kino flo", "fresnel"):
        assert yasak not in alt
    if beklenen_ipucu:
        assert beklenen_ipucu in alt
    assert sonuc["temizlenen"]


# ---- yonetmen / DP ozel ad filtresi ----
@pytest.mark.parametrize(
    "metin",
    [
        "Stanley Kubrick symmetry and cold overhead light",
        "in the style of Roger Deakins with atmospheric haze",
        "Villeneuve brutalist dust beams",
        "Fincher sickly green fluorescent ambience",
        "Tarkovsky misty wet reflections",
        "Nolan natural large format contrast",
        "Hitchcock sharp suspense shadows",
        "Kurosawa rain backlight",
        "Orson Welles hard shadows",
        "Wes Anderson pastel even light",
        "Wong Kar-wai neon night glow",
        "Robert Eggers stark lantern light",
        "Gordon Willis top light",
        "Emmanuel Lubezki natural dusk",
        "Murnau chiaroscuro shadows",
        "Fritz Lang expressionist beams",
        "Guillermo del Toro amber teal shadows",
    ],
)
def test_yonetmen_ve_dp_adlari_uyari_verir_ve_temizlenir(metin):
    bulunan = _isik_cevirici.yasakli_terim_tara(metin)
    assert bulunan, f"isim yakalanmadi: {metin}"

    sonuc = _isik_cevirici.isik_cevir(shot_lighting=metin)
    assert sonuc["uyarilar"], f"uyari uretilmedi: {metin}"
    assert sonuc["temizlenen"]
    # Ozel adlarin hicbiri son promptta kalmamali
    for ad in bulunan:
        assert ad.lower() not in sonuc["prompt_en"].lower()
    # Uyarilarda uzun tire olmamali
    for u in sonuc["uyarilar"]:
        assert "—" not in u


# ---- tam profil + shot + time_of_day cevirisi ----
def test_tam_isik_profili_ve_plan_isigi_birlesir():
    profil = {
        "ana_yon": "side_45",
        "kontrast_duzeyi": "yuksek_dramatik",
        "sicaklik_tanim": "soguk_ay_isigi_ve_sicak_fener",
        "golge_sertligi": "keskin_belirgin",
        "pratik_kaynaklar": ["oil lanterns", "hearth fire"],
    }
    sonuc = _isik_cevirici.isik_cevir(
        isik_profili=profil,
        shot_lighting="8:1 ratio, 3200K key with softbox, wet deck reflections",
        time_of_day="gece",
    )
    p = sonuc["prompt_en"].lower()
    assert "nighttime" in p
    assert "45-degree" in p
    assert "near-black" in p
    assert "moonlight" in p
    assert "oil lanterns and hearth fire" in p
    assert "wet deck reflections" in p
    assert "8:1" not in p
    assert "3200k" not in p
    assert "softbox" not in p
    assert {"8:1", "3200K", "softbox"} <= set(sonuc["temizlenen"])


def test_bos_girdide_bos_sozluk_doner():
    sonuc = _isik_cevirici.isik_cevir()
    assert sonuc == {"prompt_en": "", "uyarilar": [], "temizlenen": []}


def test_ek_yasaklar_taranir_ve_silinir():
    bulunan = _isik_cevirici.yasakli_terim_tara("wet street with neon glow", ek_yasaklar=["neon glow"])
    assert "neon glow" in [x.lower() for x in bulunan]
    sonuc = _isik_cevirici.isik_cevir(shot_lighting="wet street with neon glow", ek_yasaklar=["neon glow"])
    assert "neon glow" not in sonuc["prompt_en"].lower()
    assert "wet street" in sonuc["prompt_en"].lower()


# ---- Dalga A1: baglama bagli ceviri (negatif testler) ----
@pytest.mark.parametrize(
    "metin",
    [
        "woman in a silk dress",
        "the fresnel lens of a lighthouse sweeps the bay",
        "grid cloth texture on the table",
        "2:1 aspect ratio widescreen",
        "4:1 odds in favour",
        "old man looks like Lang",
        "a man named Anderson walks in",
        "Willis opens the door",
    ],
)
def test_baglamsiz_kullanimlar_degismez(metin):
    assert _isik_cevirici.yasakli_terim_tara(metin) == []
    sonuc = _isik_cevirici.metin_temizle(metin)
    assert sonuc["metin"] == metin
    assert sonuc["temizlenen"] == []


@pytest.mark.parametrize(
    ("metin", "beklenen"),
    [
        ("silk diffusion overhead the set", "diffused"),
        ("full grid cloth on the key", "diffused"),
        ("fresnel backlight", "hard-edged"),
        ("in the style of Lang", ""),
        ("shot by Anderson", ""),
        ("a la Welles", ""),
        ("key light at 4:1 contrast", "detail still readable"),
        ("8:1 ratio, hard key", "near-black"),
    ],
)
def test_baglamli_kullanimlar_hala_cevrilir(metin, beklenen):
    sonuc = _isik_cevirici.metin_temizle(metin)
    assert sonuc["temizlenen"], metin
    if beklenen:
        assert beklenen in sonuc["metin"].lower()
    for yasak in ("lang", "anderson", "welles", "silk", "fresnel"):
        assert yasak not in sonuc["metin"].lower()


def test_karakter_beyaz_listesi_stil_kalibini_korur():
    metin = "in the style of Lang"
    assert _isik_cevirici.yasakli_terim_tara(metin, koru_adlar=["Lang"]) == []
    assert _isik_cevirici.metin_temizle(metin, koru_adlar=["Lang"])["metin"] == metin
    assert _isik_cevirici.metin_temizle("Kubrick style", koru_adlar=["Kubrick"])["metin"] == "Kubrick style"
    # beyaz listede olmayan ad yine silinir
    assert _isik_cevirici.metin_temizle("in the style of Lang", koru_adlar=["Anna"])["temizlenen"]


def test_warm_warm_tekrari_tekillenir():
    sonuc = _isik_cevirici.isik_cevir(shot_lighting="warm 3200K key")
    assert "warm warm" not in sonuc["prompt_en"].lower()
    assert "warm amber" in sonuc["prompt_en"].lower()
