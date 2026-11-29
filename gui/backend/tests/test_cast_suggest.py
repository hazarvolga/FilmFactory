"""'AI ile Oner' kartin kendisini anlatir: baglam (plan satirlari, hikaye cumleleri, donem, kardes kartlar), siki talimat,
alakasiz onerilerin elenmesi ve ogeye ozel yedek (amat-v2, 29.11.2026: tum kartlara ayni uc hikaye ani geliyordu). Model calismaz."""
import json

from gui.backend import cast_suggest as cs

CONT = {
    "donem": "17th century Istanbul, Ottoman period, no modern elements",
    "characters": {
        "deli_marangoz": {"description": "Woodworker, barefoot, torn black cloak, emerges from mist",
                          "tr": "Deli Marangoz, çıplak ayaklı, yırtık siyah aba ile sislerden süzülür"},
        "suleyman_reis": {"description": "Captain turning an ancient manuscript page", "tr": "Kaptan, kadim el yazmasını çeviriyor"},
        "kaptan_diyavol_pasa": {"description": "Captain drawing on a parchment map", "tr": "Kaptan, solgun, haritaya çizim yapıyor"},
    },
    "locations": {"galata_setting": {"description": "Galata Tower against stormy clouds", "tr": "Galata Kulesi"}},
    "objects": {"ottoman_war_galleon": {"description": "black three-masted Ottoman war galleon", "tr": "Kara Osmanlı savaş kalyonu"}},
    "time_of_day": {},
}
SHOTS = [
    {"id": "a", "purpose": "02. Deli Marangoz'un Gece Yürüyüşü", "action": "Woodworker walks barefoot through the wet stone alley",
     "characters": ["deli_marangoz"], "location": "galata_setting"},
    {"id": "b", "purpose": "05. Kaderin Rotası", "action": "Captain draws a course on parchment", "characters": ["suleyman_reis"]},
]
ANLATIM = ("0. sc02_sh01 · Kaptan Diyavol Paşa ve Harita: solgun kaptanın parşömen haritada rotayı çizmesi.\n"
           "9. sc02_sh04 · Süleyman Reis ve Kitap: Süleyman Reis'in elleri yasaklı kitabın sayfasını çevirir.\n"
           "1. sc01_sh01 · Galata Dolunayı: Gümüş dolunay altında Galata Kulesi.\n"
           "2. sc01_sh02 · Deli Marangoz'un Gece Yürüyüşü: Islak sokaklarda yalınayak yürüyen Deli Marangoz sisten süzülür.\n"
           "3. sc03_sh03 · Fırtınadaki AMAT: Kara kalyon dalgalarla mücadele eder.\n")

HIKAYE_ANLARI = [
    {"title_tr": "Sisli Galata Kulesi", "desc_tr": "Dolunay altında sisle kaplı Galata silueti.", "desc_en": "Galata Tower under a silver full moon in fog"},
    {"title_tr": "Kara Kalyonun Güvertesi", "desc_tr": "Gece çökmüş zift kokan büyük savaş kalyonu.", "desc_en": "pitch black galleon deck at night"},
    {"title_tr": "Parşömen ve Mum Işığı", "desc_tr": "Loş ışıkta harita üzerinde çizilen rota.", "desc_en": "parchment map by candle light"},
]
KONUYA_UYGUN = [
    {"title_tr": "Sislerden Süzülen Marangoz", "desc_tr": "Yırtık siyah abalı çıplak ayaklı marangoz.", "desc_en": "barefoot woodworker in a torn black cloak, weathered face"},
    {"title_tr": "Islak Taşta Yalınayak", "desc_tr": "Islak taşta yürüyen yırtık abalı adam.", "desc_en": "woodworker, tattered black wool cloak, bare feet, rain-slick skin"},
    {"title_tr": "Siyah Aba Silüeti", "desc_tr": "Sis içinde siyah aba silüeti.", "desc_en": "silhouette of a woodworker in a black cloak, hunched shoulders"},
]


def _film(tmp_path):
    film = tmp_path / "film"
    (film / "00_brief").mkdir(parents=True)
    (film / "02_senaryo").mkdir()
    (film / "03_previz").mkdir()
    (film / "00_brief" / "anlatim.md").write_text(ANLATIM, encoding="utf-8")
    (film / "02_senaryo" / "sinopsis.md").write_text("Deli Marangoz sislerden süzülür. Kaptan haritaya rota çizer.", encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": SHOTS}), encoding="utf-8")
    return film


def test_baglam_planlari_hikaye_cumlelerini_donemi_ve_kardesleri_toplar(tmp_path):
    b = cs.baglam_topla(_film(tmp_path), CONT, "characters", "deli_marangoz")
    assert any("Gece Yürüyüşü" in p for p in b["planlar"]) and not any("Rotası" in p for p in b["planlar"])
    assert any("Deli Marangoz" in c for c in b["hikaye"]) and not any("kalyon" in c.lower() for c in b["hikaye"])
    assert b["donem"].startswith("17th century") and "torn black cloak" in b["mevcut_en"]
    assert "suleyman_reis" in b["kardesler"] and "deli_marangoz" not in b["kardesler"]


def test_kullanici_mesaji_ve_sistem_yalniz_bu_ogeyi_ister(tmp_path):
    film = _film(tmp_path)
    m1 = cs.kullanici_mesaji("characters", "deli_marangoz", cs.baglam_topla(film, CONT, "characters", "deli_marangoz"))
    m2 = cs.kullanici_mesaji("characters", "suleyman_reis", cs.baglam_topla(film, CONT, "characters", "suleyman_reis"))
    assert "deli_marangoz" in m1 and "torn black cloak" in m1 and "Gece Yürüyüşü" in m1 and "17th century" in m1
    assert "suleyman_reis" in m2 and m1 != m2
    assert "ONLY" in cs.SISTEM and "never" in cs.SISTEM.lower()


def test_alakasiz_hikaye_anlari_elenir_ve_ogeye_ozel_yedek_gelir(tmp_path):
    film = _film(tmp_path)
    cagrilar = []
    sonuc = cs.oner(film, CONT, "characters", "deli_marangoz", "", llm=lambda s, u, t: cagrilar.append(u) or HIKAYE_ANLARI)
    assert len(sonuc) == 3 and len(cagrilar) == 2          # ilk cevap alakasiz: bir kez daha sorulur
    metin = json.dumps(sonuc, ensure_ascii=False).lower()
    assert "galata" not in metin and "kalyon" not in metin and "parşömen" not in metin
    assert all("cloak" in s["desc_en"] for s in sonuc)     # yedek kartin kendi Ingilizce tarifini tasir


def test_konuya_uygun_cevap_oldugu_gibi_doner_tekrar_sorulmaz(tmp_path):
    cagrilar = []
    sonuc = cs.oner(_film(tmp_path), CONT, "characters", "deli_marangoz", "", llm=lambda s, u, t: cagrilar.append(1) or KONUYA_UYGUN)
    assert [s["title_tr"] for s in sonuc] == [s["title_tr"] for s in KONUYA_UYGUN] and len(cagrilar) == 1


def test_ikinci_denemede_duzelirse_o_kullanilir_eksik_yedekle_tamamlanir(tmp_path):
    cevaplar = iter([HIKAYE_ANLARI, KONUYA_UYGUN[:2]])
    sonuc = cs.oner(_film(tmp_path), CONT, "characters", "deli_marangoz", "", llm=lambda s, u, t: next(cevaplar))
    assert len(sonuc) == 3 and [s["title_tr"] for s in sonuc[:2]] == [s["title_tr"] for s in KONUYA_UYGUN[:2]]


def test_model_hata_verirse_yedek_ogeye_ozeldir(tmp_path):
    def bozuk(*a):
        raise OSError("MLX kapali")
    sonuc = cs.oner(_film(tmp_path), CONT, "locations", "galata_setting", "", llm=bozuk)
    assert len(sonuc) == 3 and all("galata" in s["desc_en"].lower() for s in sonuc)


def test_ortak_unvan_baska_kartin_hikaye_satirini_getirmez(tmp_path):
    """'Kaptan' iki karakterde ortak: Suleyman Reis'in hikaye satirlari Kaptan Diyavol Pasa'nin satirini icermemeli."""
    b = cs.baglam_topla(_film(tmp_path), CONT, "characters", "suleyman_reis")
    assert any("Süleyman Reis" in c for c in b["hikaye"]) and not any("Diyavol" in c for c in b["hikaye"])


def test_donem_sozcukleri_baska_kartin_adi_sayilmaz(tmp_path):
    """'Ottoman' donem anahtaridir; kalyon kartinin adinda da gectigi icin eskiden Suleyman onerisini eliyordu."""
    ok = {"title_tr": "Osmanlı Kaptanı", "desc_tr": "Osmanlı dönemi kaptan.", "desc_en": "an Ottoman era captain turning an ancient manuscript"}
    sonuc = cs.oner(_film(tmp_path), CONT, "characters", "suleyman_reis", "", llm=lambda s, u, t: [ok, ok, ok])
    assert [s["title_tr"] for s in sonuc] == ["Osmanlı Kaptanı"] * 3


def test_talimat_karakterde_donemine_uygun_kiyafet_ister():
    assert "clothing" in cs.SISTEM and "era" in cs.SISTEM.lower()


def test_yedek_donemi_tasir_ve_sade_kiyafet_demez(tmp_path):
    def bozuk(*a):
        raise OSError("kapali")
    sonuc = cs.oner(_film(tmp_path), CONT, "characters", "deli_marangoz", "", llm=bozuk)
    metin = json.dumps(sonuc, ensure_ascii=False)
    assert "plain clothing" not in metin and "17th century Istanbul" in metin
