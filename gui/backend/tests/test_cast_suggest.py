"""'AI ile Oner' her sekmede kendi isine gore calisir: karakter, mekan, nesne ve gunun saati ayri alan semasi ister,
kanitini senaryo sahnelerinden (senaryo.json) toplar, Ingilizce tarifi alanlardan kodla birlestirir. Jenerik yedek yoktur
(amat-v2, 29.11.2026: iki karaktere ayni "Dogal Gercekci Portre" yedekleri geliyordu). Model calismaz."""
import json

from gui.backend import cast_suggest as cs
from gui.backend import cast_suggest_profil as csp

CONT = {
    "donem": "17th century Istanbul, Ottoman period, no modern elements",
    "characters": {
        "deli_marangoz": {"description": "Woodworker, barefoot, torn black cloak, emerges from mist", "tur": "insan",
                          "tr": "Deli Marangoz, çıplak ayaklı, yırtık siyah aba ile sislerden süzülür"},
        "suleyman_reis": {"description": "Captain turning an ancient manuscript page", "tr": "Kaptan, kadim el yazmasını çeviriyor"},
        "kaptan_diyavol_pasa": {"description": "Captain drawing on a parchment map", "tr": "Kaptan, solgun, haritaya çizim yapıyor"},
    },
    "locations": {"galata_setting": {"description": "Galata Tower against stormy clouds", "tr": "Galata Kulesi"},
                  "boatyard_quay": {"description": "Kasimpasa shipyard quay, foggy", "tr": "Tersane rıhtımı"}},
    "objects": {"ottoman_war_galleon": {"description": "black 58-gun three-masted Ottoman war galleon", "tr": "Kara Osmanlı savaş kalyonu"},
                "parchment_map": {"description": "Parchment map on a table", "tr": "Parşömen harita"}},
    "time_of_day": {"full_moon_night": {"description": "Night under a silver full moon", "tr": "Dolunaylı gece"},
                    "midnight_fog": {"description": "Midnight shrouded in thick fog", "tr": "Sisli gece yarısı"}},
}
SHOTS = [
    {"id": "a", "purpose": "02. Deli Marangoz'un Gece Yürüyüşü", "action": "Woodworker walks barefoot through the wet stone alley",
     "characters": ["deli_marangoz"], "location": "galata_setting"},
    {"id": "b", "purpose": "05. Kaderin Rotası", "action": "Captain draws a course on parchment", "characters": ["suleyman_reis"]},
]
SAHNELER = [
    {"id": "s01", "mekan": "galata_setting", "saat": "full_moon_night", "karakterler": [], "nesneler": ["ottoman_war_galleon"],
     "olay": "Gümüş dolunay altında Galata silüeti belirir.", "ses": {"ortam": "Fırtınalı hava"}},
    {"id": "s02", "mekan": "galata_setting", "saat": "full_moon_night", "karakterler": ["deli_marangoz"], "nesneler": [],
     "olay": "Deli Marangoz ıslak taş sokaklarda yırtık siyah abasıyla yürür.", "ses": {"ortam": "Islak sokak uğultusu"}},
    {"id": "s04", "mekan": "boatyard_quay", "saat": "midnight_fog", "karakterler": ["suleyman_reis"], "nesneler": ["ottoman_war_galleon"],
     "olay": "Süleyman Reis gergin adımlarla kalyonun güvertesine çıkar.", "ses": {"ortam": "Sisli tersane"}},
]
ANLATIM = ("0. sc02_sh01 · Kaptan Diyavol Paşa ve Harita: solgun kaptanın parşömen haritada rotayı çizmesi.\n"
           "9. sc02_sh04 · Süleyman Reis ve Kitap: Süleyman Reis'in elleri yasaklı kitabın sayfasını çevirir.\n"
           "1. sc01_sh01 · Galata Dolunayı: Gümüş dolunay altında Galata Kulesi.\n"
           "2. sc01_sh02 · Deli Marangoz'un Gece Yürüyüşü: Islak sokaklarda yalınayak yürüyen Deli Marangoz sisten süzülür.\n"
           "3. sc03_sh03 · Fırtınadaki AMAT: Kara kalyon dalgalarla mücadele eder.\n")


def _tr(alanlar: dict[str, str]) -> dict[str, str]:
    """Modelin cevabi gibi: her Ingilizce alanin yaninda Turkce esi (`<alan>_tr`)."""
    return {**alanlar, **{f"{k}_tr": f"tr {v}" for k, v in alanlar.items() if k not in ("title_tr", "tur")}}


def _karakter(i: int, **degisen: str) -> dict[str, str]:
    temel = {
        "title_tr": f"Marangoz tasarımı {i}",
        "tur": "insan",
        "yas": f"man in his {50 + i}s",
        "yapi": "lean wiry build, stooped narrow shoulders",
        "yuz": f"gaunt hollowed face with {i + 2} deep forehead lines, wary gaze",
        "goz": "dark sunken hazel irises, bushy brows",
        "sac": "matted grey hair and unkempt long beard",
        "ten": "pale weather-chapped skin, deep cheek creases",
        "kiyafet": "torn black wool aba cloak over a coarse linen shirt",
        "ayakkabi": "bare calloused dusty feet, cracked heels",
        "eller": "gnarled calloused carpenter hands, splinters, stained nails",
        "tasinan": "worn iron hand-adze tucked in rope belt",
        "palet": "soot black, ash grey, unbleached linen, dull iron",
        "ayirt": "frayed hem and notched wooden amulet cord",
    }
    return _tr({**temel, **degisen})


UC_KARAKTER = [_karakter(1), _karakter(2), _karakter(3)]


def _film(tmp_path):
    film = tmp_path / "film"
    (film / "00_brief").mkdir(parents=True)
    (film / "02_senaryo").mkdir()
    (film / "03_previz").mkdir()
    (film / "00_brief" / "anlatim.md").write_text(ANLATIM, encoding="utf-8")
    (film / "02_senaryo" / "sinopsis.md").write_text("Deli Marangoz sislerden süzülür. Kaptan haritaya rota çizer.", encoding="utf-8")
    (film / "02_senaryo" / "senaryo.json").write_text(json.dumps({"sahneler": SAHNELER}), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": SHOTS}), encoding="utf-8")
    return film


def _kayitci(cevaplar):
    """Sirayla cevap veren sahte model; cagrilari (sicaklik, sema, kullanici) olarak saklar."""
    cagrilar: list[tuple[float, dict, str]] = []
    kuyruk = iter(cevaplar)

    def llm(sistem, kullanici, sicaklik, sema):
        cagrilar.append((sicaklik, sema, kullanici))
        return next(kuyruk)
    return llm, cagrilar


# --- baglam: senaryodan gelen kanit ---

def test_baglam_planlari_hikaye_cumlelerini_donemi_ve_kardesleri_toplar(tmp_path):
    b = cs.baglam_topla(_film(tmp_path), CONT, "characters", "deli_marangoz")
    assert any("Gece Yürüyüşü" in p for p in b["planlar"]) and not any("Rotası" in p for p in b["planlar"])
    assert any("Deli Marangoz" in c for c in b["hikaye"]) and not any("kalyon" in c.lower() for c in b["hikaye"])
    assert b["donem"].startswith("17th century") and "torn black cloak" in b["mevcut_en"]
    assert "suleyman_reis" in b["kardesler"] and "deli_marangoz" not in b["kardesler"]


def test_ortak_unvan_baska_kartin_hikaye_satirini_getirmez(tmp_path):
    b = cs.baglam_topla(_film(tmp_path), CONT, "characters", "suleyman_reis")
    assert any("Süleyman Reis" in c for c in b["hikaye"]) and not any("Diyavol" in c for c in b["hikaye"])


def test_karakter_baglami_yalniz_gectigi_senaryo_sahnelerini_tasir(tmp_path):
    b = cs.baglam_topla(_film(tmp_path), CONT, "characters", "deli_marangoz")
    assert len(b["sahneler"]) == 1 and "yırtık siyah abasıyla" in b["sahneler"][0]
    assert "galata_setting" in b["sahneler"][0] and "full_moon_night" in b["sahneler"][0]


def test_mekan_baglami_orada_gecen_sahneleri_saatleri_ve_nesneleri_tasir(tmp_path):
    b = cs.baglam_topla(_film(tmp_path), CONT, "locations", "boatyard_quay")
    assert len(b["sahneler"]) == 1
    assert all(p in b["sahneler"][0] for p in ("midnight_fog", "ottoman_war_galleon", "suleyman_reis", "güvertesine"))


def test_gunun_saati_baglami_o_saatte_gecen_sahneleri_ve_ortami_tasir(tmp_path):
    b = cs.baglam_topla(_film(tmp_path), CONT, "time_of_day", "full_moon_night")
    assert len(b["sahneler"]) == 2 and "Fırtınalı hava" in b["sahneler"][0] and "galata_setting" in b["sahneler"][0]
    assert not any("tersane" in s.lower() for s in b["sahneler"])


def test_nesne_baglami_gectigi_sahneleri_tasir(tmp_path):
    b = cs.baglam_topla(_film(tmp_path), CONT, "objects", "ottoman_war_galleon")
    assert len(b["sahneler"]) == 2 and any("boatyard_quay" in s for s in b["sahneler"])


def test_senaryo_yoksa_baglam_bos_sahneyle_calisir(tmp_path):
    film = _film(tmp_path)
    (film / "02_senaryo" / "senaryo.json").unlink()
    assert cs.baglam_topla(film, CONT, "characters", "deli_marangoz")["sahneler"] == []


# --- profiller: her sekmenin kendi semasi ve talimati ---

def test_her_sekmenin_alan_semasi_kendine_ozeldir():
    alanlar = {g: set(csp.sema(g)["properties"]["suggestions"]["items"]["required"]) for g in csp.PROFILLER}
    assert {"tur", *csp.KARAKTER_GORSEL_ALANLARI} <= alanlar["characters"]
    assert {"mimari", "malzeme", "olcek", "atmosfer"} <= alanlar["locations"] and "yas" not in alanlar["locations"]
    assert {"bicim", "malzeme", "renk", "parcalar"} <= alanlar["objects"]
    assert {"kaynak", "yon", "golge"} <= alanlar["time_of_day"] and "kiyafet" not in alanlar["time_of_day"]
    assert all("title_tr" in a and "desc_tr" not in a for a in alanlar.values())
    assert {"yas_tr", "goz_tr", "kiyafet_tr", "ayakkabi_tr"} <= alanlar["characters"] and {"kaynak_tr", "golge_tr"} <= alanlar["time_of_day"]


def test_her_sekmenin_talimati_kendi_isini_anlatir():
    s = {g: csp.sistem(g) for g in csp.PROFILLER}
    assert len(set(s.values())) == 4
    assert "clothing" in s["characters"] and "era" in s["characters"].lower()
    assert "no people" in s["locations"].lower()
    assert "number" in s["objects"].lower()
    assert "light" in s["time_of_day"].lower() and "clothing" not in s["time_of_day"]


def test_kullanici_mesaji_senaryo_sahnelerini_ve_yalniz_bu_ogeyi_tasir(tmp_path):
    film = _film(tmp_path)
    m1 = cs.kullanici_mesaji("characters", "deli_marangoz", cs.baglam_topla(film, CONT, "characters", "deli_marangoz"))
    m2 = cs.kullanici_mesaji("characters", "suleyman_reis", cs.baglam_topla(film, CONT, "characters", "suleyman_reis"))
    assert "deli_marangoz" in m1 and "torn black cloak" in m1 and "17th century" in m1 and "yırtık siyah abasıyla" in m1
    assert "güvertesine" in m2 and "güvertesine" not in m1


# --- oner: alanlardan birlestirme, eleme, deneme, yedeksizlik ---

def test_ingilizce_tarif_alanlardan_kodla_birlestirilir(tmp_path):
    llm, cagrilar = _kayitci([UC_KARAKTER])
    sonuc = cs.oner(_film(tmp_path), CONT, "characters", "deli_marangoz", "", llm=llm)
    assert len(sonuc) == 3 and len(cagrilar) == 1
    assert cagrilar[0][1] == csp.sema("characters")
    assert set(sonuc[0]) == {"title_tr", "desc_tr", "desc_en", "tur", "alanlar", "alanlar_tr", "onerilen_alanlar", "ayiklanan"}
    assert sonuc[0]["tur"] == "insan" and sonuc[0]["ayiklanan"] == []
    assert list(sonuc[0]["alanlar"]) == list(csp.KARAKTER_GORSEL_ALANLARI)
    for alan in csp.KARAKTER_GORSEL_ALANLARI:
        assert UC_KARAKTER[0][alan] in sonuc[0]["desc_en"].lower()
    assert "wearing torn black wool aba cloak" in sonuc[0]["desc_en"]


def test_turkce_tarif_de_alanlardan_birlesir_ve_kartin_adiyla_baslar(tmp_path):
    """Secilen oneri kartin Turkce metni olur: sahne cumlesi degil, ad + 12 gorsel alan (yas, yapi, yuz...)."""
    llm, _ = _kayitci([UC_KARAKTER])
    tr = cs.oner(_film(tmp_path), CONT, "characters", "deli_marangoz", "", llm=llm)[0]["desc_tr"]
    assert tr.startswith("Deli Marangoz, ")
    for alan in csp.KARAKTER_GORSEL_ALANLARI:
        assert f"tr {UC_KARAKTER[0][alan]}" in tr


def test_alan_degerleri_cumle_ortasinda_kucuk_harfle_birlesir():
    derlenen = csp.derle("characters", _karakter(1, yas="Man in his sixties", yapi="Sturdy, medium build"))
    assert derlenen["desc_en"].startswith("Man in his sixties, sturdy, medium build, ")


def test_eksik_alanli_secenek_elenir_ve_artan_sicaklikla_yeniden_sorulur(tmp_path):
    eksik = [_karakter(1, yuz=""), {**_karakter(2), "kiyafet_tr": "  "}, _karakter(3)]
    llm, cagrilar = _kayitci([eksik, [_karakter(4), _karakter(5)]])
    sonuc = cs.oner(_film(tmp_path), CONT, "characters", "deli_marangoz", "", llm=llm)
    assert [s["title_tr"] for s in sonuc] == ["Marangoz tasarımı 3", "Marangoz tasarımı 4", "Marangoz tasarımı 5"]
    assert [c[0] for c in cagrilar] == [0.5, 0.8]
    assert "Marangoz tasarımı 3" in cagrilar[1][2]          # ikinci istem onceki kabul edileni soyler: farkli tasarim istenir


def test_uc_denemede_dolmazsa_jenerik_yedek_eklenmez(tmp_path):
    llm, cagrilar = _kayitci([[_karakter(1)], [], [_karakter(2)]])
    sonuc = cs.oner(_film(tmp_path), CONT, "characters", "deli_marangoz", "", llm=llm)
    assert [s["title_tr"] for s in sonuc] == ["Marangoz tasarımı 1", "Marangoz tasarımı 2"]
    assert [c[0] for c in cagrilar] == [0.5, 0.8, 0.9]


def test_tekrarlayan_secenek_bir_kez_sayilir(tmp_path):
    llm, _ = _kayitci([[_karakter(1), _karakter(1), _karakter(1)], [], []])
    assert len(cs.oner(_film(tmp_path), CONT, "characters", "deli_marangoz", "", llm=llm)) == 1


def test_kardes_kartin_adini_anan_secenek_elenir(tmp_path):
    def pasa(i: int, **degisen: str) -> dict[str, str]:
        return _karakter(i, title_tr=f"Paşa tasarımı {i}", **degisen)
    llm, _ = _kayitci([[pasa(1, ayirt="standing beside Suleyman Reis"), pasa(2), pasa(3)], [], []])
    sonuc = cs.oner(_film(tmp_path), CONT, "characters", "kaptan_diyavol_pasa", "", llm=llm)
    assert [s["title_tr"] for s in sonuc] == ["Paşa tasarımı 2", "Paşa tasarımı 3"]


def test_model_hata_verirse_tek_oneri_mevcut_tarif_ve_donemdir(tmp_path):
    def bozuk(*a):
        raise OSError("MLX kapali")
    sonuc = cs.oner(_film(tmp_path), CONT, "characters", "deli_marangoz", "", llm=bozuk)
    assert len(sonuc) == 1
    assert "torn black cloak" in sonuc[0]["desc_en"] and "17th century Istanbul" in sonuc[0]["desc_en"]
    assert "Portre" not in json.dumps(sonuc, ensure_ascii=False) and "Deli Marangoz" in sonuc[0]["desc_tr"]


def test_tek_oneri_donemi_ikinci_kez_eklemez(tmp_path):
    cont = {**CONT, "locations": {"boatyard_quay": {"description": "Shipyard quay, 17th century Istanbul, Ottoman period", "tr": "Rıhtım"}}}
    sonuc = cs.oner(_film(tmp_path), cont, "locations", "boatyard_quay", "", llm=lambda *a: [])
    assert sonuc[0]["desc_en"].count("17th century Istanbul") == 1


def test_mekan_tarifi_insansiz_biter(tmp_path):
    mekan = _tr({"title_tr": "Sisli rıhtım", "ortam": "exterior waterfront shipyard quay",
             "mimari": "long stone quay with timber slipways", "malzeme": "wet granite blocks and tarred oak planks",
             "olcek": "wide open quay about ninety metres long", "atmosfer": "dense low fog", "ayirt": "iron mooring rings"})
    llm, cagrilar = _kayitci([[mekan], [], []])
    sonuc = cs.oner(_film(tmp_path), CONT, "locations", "boatyard_quay", "", llm=llm)
    assert sonuc[0]["desc_en"].endswith("no people") and "long stone quay" in sonuc[0]["desc_en"]
    assert sonuc[0]["desc_tr"].endswith("insan yok")
    assert cagrilar[0][1] == csp.sema("locations")


def test_nesnede_mevcut_tarifteki_sayi_korunmayan_secenek_elenir(tmp_path):
    def nesne(i: int, parcalar: str) -> dict[str, str]:
        return _tr({"title_tr": f"Kalyon {i}", "bicim": f"tall hull variant {i}", "malzeme": "tarred oak",
                    "renk": "pitch black", "parcalar": parcalar, "durum": "weathered", "olcek": "colossal"})
    llm, _ = _kayitci([[nesne(1, "40 guns, three masts"), nesne(2, "58 guns, three masts")], [], []])
    sonuc = cs.oner(_film(tmp_path), CONT, "objects", "ottoman_war_galleon", "", llm=llm)
    assert [s["title_tr"] for s in sonuc] == ["Kalyon 2"] and "58 guns" in sonuc[0]["desc_en"]


def test_gunun_saati_alt_dizgi_olan_kardes_adi_yuzunden_elenmez(tmp_path):
    """'night', 'midnight' kartinin kendi adinin parcasidir: 'full_moon_night' kardesi yuzunden yasaklanmaz."""
    isik = _tr({"title_tr": "Sisli gece yarısı", "kaynak": "faint diffused glow in the night sky",
            "yon": "soft top light", "renk": "cold blue-grey", "gokyuzu": "heavy fog bank", "golge": "almost shadowless",
            "atmosfer": "dense wet haze"})
    llm, _ = _kayitci([[isik], [], []])
    sonuc = cs.oner(_film(tmp_path), CONT, "time_of_day", "midnight_fog", "", llm=llm)
    assert [s["title_tr"] for s in sonuc] == ["Sisli gece yarısı"]


def test_giysisiz_yaratikta_kiyafet_tarife_girmez():
    derlenen = csp.derle("characters", _karakter(1, tur="yaratik", kiyafet="none"))
    assert derlenen is not None and "wearing" not in derlenen["desc_en"] and "tr none" not in derlenen["desc_tr"]
    assert derlenen["tur"] == "yaratik" and derlenen["alanlar"]["kiyafet"] == "none"


def test_donem_satiri_kiyafet_ve_mimarinin_doneme_ait_olmasini_ister(tmp_path):
    m = cs.kullanici_mesaji("characters", "deli_marangoz", cs.baglam_topla(_film(tmp_path), CONT, "characters", "deli_marangoz"))
    assert "must belong to this era" in m


def test_ingilizce_alanda_buyuk_i_turkce_noktasiz_i_olmaz():
    derlenen = csp.derle("characters", {**_karakter(1, yuz="Intense focus, gaunt cheeks"), "yuz_tr": "Islak bakış, çökmüş yanaklar"})
    assert "intense focus" in derlenen["desc_en"] and "ıslak bakış" in derlenen["desc_tr"]


def test_ingilizce_alana_turkce_yazan_secenek_elenir():
    """Gercek modelde goruldu (mekan sekmesi): 'mimari' alanina 'ıslak Arnavut kaldırımlar' yazildi; FLUX tarifi Ingilizce olmali."""
    assert csp.derle("characters", _karakter(1, yapi="ıslak ve yıpranmış gövde")) is None
    assert csp.derle("characters", _karakter(1, yapi="eski tas sokaklar ve duvarlar icin dar alan")) is not None  # harf yoksa ayirt edilemez


def test_talimat_duz_alanlarin_ingilizce_olmasini_ister():
    assert "ENGLISH ONLY" in csp.ORTAK


def test_uzun_etiket_ad_sayilmaz_kimlikten_ad_turetilir(tmp_path):
    """Kartin Turkce metni bir ad degil de uzun bir cumleyse ('Referans verdigim gorseli kullanarak yeniden uret') ad kimlikten gelir."""
    cont = {**CONT, "characters": {**CONT["characters"], "deli_marangoz": {"description": "Woodworker", "tr": "Referans verdiğim görseli kullanarak yeniden üret"}}}
    llm, _ = _kayitci([UC_KARAKTER])
    assert cs.oner(_film(tmp_path), cont, "characters", "deli_marangoz", "", llm=llm)[0]["desc_tr"].startswith("Deli Marangoz, ")


def _kalyon(i: int, **degisen: str) -> dict[str, str]:
    return _tr({"title_tr": f"Kalyon {i}", "bicim": f"tall hull variant {i}", "malzeme": "heavy tarred oak", "renk": "pitch black",
                "parcalar": "58 guns, three masts", "durum": "weathered", "olcek": "colossal", **degisen})


def test_kardes_kimligindeki_genel_sozcuk_tek_basina_elemez(tmp_path):
    """Gercek modelde goruldu: 'black_crow_rats' ve 'heavy_manuscript' kardesleri yuzunden 'pitch black' ve 'heavy oak' diyen
    uc kalyon onerisinin ucu de eleniyordu. Kardes ancak adinin TUM sozcukleri gecerse anilmis sayilir."""
    cont = {**CONT, "objects": {**CONT["objects"], "black_crow_rats": {"description": "Rats on a rope", "tr": "Islak halatta kaçan fareler"},
                                "heavy_manuscript": {"description": "Heavy book", "tr": "Ağır parşömen kitabı"}}}
    llm, _ = _kayitci([[_kalyon(1), _kalyon(2, ayirt="x", durum="swarmed by black crow rats"), _kalyon(3)], [], []])
    sonuc = cs.oner(_film(tmp_path), cont, "objects", "ottoman_war_galleon", "", llm=llm)
    assert [s["title_tr"] for s in sonuc] == ["Kalyon 1", "Kalyon 3"]


def test_mekan_ve_nesnede_kardesin_turkce_aciklamasi_yasak_sozcuk_uretmez(tmp_path):
    """Mekan/nesne etiketinin ilk parcasi ad degil aciklamadir ('Yoğun, koyu renkli...'): 'yoğun sis' diyen oneri elenmemeli."""
    cont = {**CONT, "locations": {**CONT["locations"], "captain_cabin": {"description": "Cabin", "tr": "Yoğun, koyu renkli ahşap kabin"}}}
    mekan = _tr({"title_tr": "Sisli rıhtım", "ortam": "exterior quay", "mimari": "long stone quay", "malzeme": "wet granite",
                 "olcek": "wide open quay", "atmosfer": "dense fog", "ayirt": "iron mooring rings"})
    mekan = {**mekan, "atmosfer_tr": "yoğun sis"}
    llm, _ = _kayitci([[mekan], [], []])
    sonuc = cs.oner(_film(tmp_path), cont, "locations", "boatyard_quay", "", llm=llm)
    assert len(sonuc) == 1 and "yoğun sis" in sonuc[0]["desc_tr"]


def test_adi_olmayan_mekan_nesne_ve_saatte_turkce_metne_ingilizce_kimlik_eklenmez(tmp_path):
    """Gercek modelde goruldu: etiketi uzun bir aciklama olan kalyonda Turkce metin 'Ottoman War Galleon, ...' diye basliyordu."""
    cont = {**CONT, "objects": {"ottoman_war_galleon": {"description": "black 58-gun galleon", "tr": "Kolossal siyah 58 toplu üç direkli Osmanlı savaş kalyonu"}}}
    llm, _ = _kayitci([[_kalyon(1)], [], []])
    tr = cs.oner(_film(tmp_path), cont, "objects", "ottoman_war_galleon", "", llm=llm)[0]["desc_tr"]
    assert tr.startswith("tr tall hull variant 1") and "Ottoman War Galleon" not in tr


def test_karakterde_tek_sozcuklu_unvan_yerine_kimlikten_ad_gelir(tmp_path):
    """'Kaptan' iki karakterin ortak unvani: karta uygulanan metin 'Suleyman Reis, ...' ile baslamali ki kartlar karismasin."""
    llm, _ = _kayitci([UC_KARAKTER])
    assert cs.oner(_film(tmp_path), CONT, "characters", "suleyman_reis", "", llm=llm)[0]["desc_tr"].startswith("Suleyman Reis, ")
