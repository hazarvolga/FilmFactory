"""Kart tarifi cekirdegi skill'dedir: "Brief'ten oner" taslagi ve otomatik pilot, 'AI ile Oner' ile ayni sekme profilini
kullanir (29.11.2026: profiller yalniz GUI'deydi, toplu oneride tarifler kisa ve alansiz kaliyordu). Model calismaz."""
import json

import pytest

import _kart_oner as ko
import _sureklilik as su
import oto

pytestmark = pytest.mark.zenginlestir_gercek

GERCEK_YEREL_LLM = ko.yerel_llm      # conftest her testte `yerel_llm`i kapatir; gercek islev burada saklanir


def _alanlar(group, i=1, **degisen):
    if group == "characters":
        en = {a: f"{a} detail {i} crafted form" for a, _ in ko.profil.profil(group).alanlar}
        baz = {"title_tr": f"Tasarım {i}", "tur": "insan", **en, **{f"{a}_tr": f"tr {v}" for a, v in en.items()}}
        return {**baz, **degisen}
    en = {a: f"{a} detail {i}" for a, _ in ko.profil.profil(group).alanlar}
    return {"title_tr": f"Tasarım {i}", **en, **{f"{a}_tr": f"tr {v}" for a, v in en.items()}, **degisen}


def _film(tmp_path, cont=None):
    film = tmp_path / "film"
    (film / "02_senaryo").mkdir(parents=True)
    (film / "02_senaryo" / "senaryo.json").write_text(json.dumps({"sahneler": [
        {"id": "s01", "mekan": "quay", "saat": "night", "karakterler": ["reis"], "nesneler": [], "olay": "Reis rıhtımda bekler."}]}),
        encoding="utf-8")
    if cont is not None:
        (film / "continuity.json").write_text(json.dumps(cont), encoding="utf-8")
    return film


ONERI = {"characters": {"reis": "A captain"}, "locations": {"quay": "A stone quay"}, "objects": {}, "time_of_day": {"night": "Night"},
         "karakter_turleri": {"reis": "insan"}, "tr_etiketler": {"characters": {"reis": "Reis"}}, "donem": "17th century Istanbul",
         "plan_baglari": []}


# --- tasarimlar: gecerli secenekler, yedeksiz ---

def test_tasarimlar_gecerli_secenek_yoksa_bos_doner_ve_adet_dolunca_durur(tmp_path):
    film = _film(tmp_path)
    cont = {"characters": {"reis": {"description": "A captain"}}}
    assert ko.tasarimlar(film, cont, "characters", "reis", "", llm=lambda *a: []) == []
    cagri = []
    tek = ko.tasarimlar(film, cont, "characters", "reis", "",
                        llm=lambda *a: cagri.append(1) or [_alanlar("characters", 1), _alanlar("characters", 2)], adet=1)
    assert len(tek) == 1 and len(cagri) == 1


def test_hayvan_karakterde_giysi_ya_da_insan_ozelligi_yazan_secenek_elenir(tmp_path):
    cont = {"characters": {"kitten": {"description": "Small kitten", "tur": "hayvan"}}}
    giysili = _alanlar("characters", 1, tur="hayvan", kiyafet="small red wool jacket")
    dogal = _alanlar(
        "characters", 2, tur="hayvan",
        kiyafet="none", kiyafet_tr="yok",
        ayakkabi="none", ayakkabi_tr="yok",
        eller="none", eller_tr="yok",
        tasinan="none", tasinan_tr="yok",
        yas="young kitten", yuz="round face, green eyes",
    )
    sonuc = ko.tasarimlar(_film(tmp_path), cont, "characters", "kitten", "", llm=lambda *a: [giysili, dogal])
    assert [s["title_tr"] for s in sonuc] == ["Tasarım 2"]
    assert sonuc[0]["tur"] == "hayvan" and sonuc[0]["alanlar"]["kiyafet"] == "none"
    assert "animal" in ko.profil.sistem("characters").lower()


# --- toplu zenginlestirme: "Brief'ten oner" taslagi ---

def test_toplu_zenginlestirme_her_karti_kendi_profiliyle_doldurur_girdiyi_degistirmez(tmp_path):
    semalar = []

    def llm(sistem, kullanici, sicaklik, sema):
        semalar.append(sema)
        grup = next(g for g in su.GRUPLAR if ko.profil.sema(g) == sema)
        return [_alanlar(grup)]
    onceki = json.dumps(ONERI, sort_keys=True)
    yeni, uyarilar = ko.toplu_zenginlestir(_film(tmp_path), ONERI, llm)
    assert json.dumps(ONERI, sort_keys=True) == onceki and uyarilar == []
    assert "kiyafet detail 1" in yeni["characters"]["reis"] and yeni["locations"]["quay"].endswith("no people")
    assert "kaynak detail 1" in yeni["time_of_day"]["night"].lower()
    assert yeni["tr_etiketler"]["characters"]["reis"].startswith("Reis, tr ") and "insan yok" in yeni["tr_etiketler"]["locations"]["quay"]
    assert semalar == [ko.profil.sema("characters"), ko.profil.sema("locations"), ko.profil.sema("time_of_day")]
    assert yeni["plan_baglari"] == [] and yeni["karakter_turleri"] == {"reis": "insan"}


def test_toplu_zenginlestirmede_kanit_senaryodan_ve_donemden_gelir(tmp_path):
    mesajlar = []
    ko.toplu_zenginlestir(_film(tmp_path), ONERI, lambda s, k, t, sema: mesajlar.append(k) or [])
    reis = next(m for m in mesajlar if m.startswith("ITEM: reis"))
    assert "Reis rıhtımda bekler" in reis and "17th century Istanbul" in reis and "kind: insan" in reis


def test_toplu_zenginlestirmede_gecersiz_kalan_kart_kisa_tarifiyle_kalir_ve_uyarilir(tmp_path):
    def llm(sistem, kullanici, sicaklik, sema):
        return [_alanlar("locations")] if sema == ko.profil.sema("locations") else []
    yeni, uyarilar = ko.toplu_zenginlestir(_film(tmp_path), ONERI, llm)
    assert yeni["characters"]["reis"] == "A captain" and yeni["locations"]["quay"] != "A stone quay"
    assert any(u.startswith("reis:") and "kisa tarif" in u for u in uyarilar) and not any(u.startswith("quay:") for u in uyarilar)


def test_toplu_zenginlestirme_model_yoksa_ilk_hatada_durur_tek_uyari_verir(tmp_path):
    cagri = []

    def kapali(*a):
        cagri.append(1)
        raise OSError("MLX kapali")
    yeni, uyarilar = ko.toplu_zenginlestir(_film(tmp_path), ONERI, kapali)
    assert len(cagri) == 1 and len(uyarilar) == 1 and "dil modeli" in uyarilar[0]
    assert yeni["characters"] == ONERI["characters"] and yeni["locations"] == ONERI["locations"]


def test_yerel_llm_grubun_semasini_ve_sicakligi_modele_tasir():
    govdeler = []

    def gonder(yol, govde, timeout=None):
        govdeler.append((yol, govde, timeout))
        return {"choices": [{"message": {"content": json.dumps({"suggestions": [{"title_tr": "x"}]})}}]}
    sema = ko.profil.sema("objects")
    assert GERCEK_YEREL_LLM("SISTEM", "KULLANICI", 0.8, sema, gonder=gonder) == [{"title_tr": "x"}]
    yol, govde, timeout = govdeler[0]
    assert yol == "/v1/chat/completions" and govde["temperature"] == 0.8 and timeout == ko.ZAMAN_ASIMI_SN
    assert govde["response_format"]["json_schema"]["schema"] == sema and govde["messages"][0]["content"] == "SISTEM"


# --- otomatik pilot ayni profili kullanir ---

def test_pilot_kisa_tarifi_sekme_profiliyle_zenginlestirir(tmp_path, monkeypatch):
    film = _film(tmp_path, {"donem": "17th century Istanbul", "characters": {"reis": {"description": "A captain", "tr": "Reis", "tur": "insan"}}})
    monkeypatch.setattr(ko, "yerel_llm", lambda *a, **k: [_alanlar("characters")])
    monkeypatch.setattr(su, "zenginlestir_genel", lambda *a, **k: pytest.fail("profil basarili: eski genel zenginlestirme cagrilmamali"))
    uyarilar = []
    oto._zenginlestir_kimlik(film, {"tur": "karakter", "id": "reis"}, uyarilar)
    kayit = json.loads((film / "continuity.json").read_text(encoding="utf-8"))["characters"]["reis"]
    assert "wearing kiyafet detail 1" in kayit["description"] and kayit["tarif_onceki"] == "A captain"
    assert kayit["tarif_kaynak"] == "otomatik" and kayit["tr"] == "Reis" and uyarilar == []


def test_pilot_profil_sonuc_vermezse_eski_genel_zenginlestirmeye_duser(tmp_path, monkeypatch):
    film = _film(tmp_path, {"locations": {"quay": {"description": "A stone quay"}}})
    monkeypatch.setattr(ko, "yerel_llm", lambda *a, **k: [])
    monkeypatch.setattr(su, "zenginlestir_genel", lambda grup, ad, tarif, tur="", gonder=None: "old style " + "word " * 20)
    oto._zenginlestir_kimlik(film, {"tur": "mekan", "id": "quay"}, [])
    assert json.loads((film / "continuity.json").read_text(encoding="utf-8"))["locations"]["quay"]["description"].startswith("old style")


def test_nesnede_yuzyil_sirasi_sayi_kilidi_sayilmaz(tmp_path):
    """Gercek modelde goruldu (amat-v2 kalyonu): '58-gun ... 17th-century' tarifinde 17 de kilit sayildi, '58 guns, three masts'
    diyen butun tasarimlar elendi. Sira sayilari (17th, 1st) ve donemdeki sayilar parca adedi degildir."""
    cont = {"donem": "1670 Istanbul", "objects": {"galleon": {"description": "Black 58-gun three-masted 17th-century galleon of 1670"}}}
    tasarim = _alanlar("objects", 1, parcalar="58 guns, three masts")
    assert len(ko.tasarimlar(_film(tmp_path), cont, "objects", "galleon", "", llm=lambda *a: [tasarim])) == 1
    assert ko.tasarimlar(_film(tmp_path / "b"), cont, "objects", "galleon", "", llm=lambda *a: [_alanlar("objects", 1, parcalar="40 guns")]) == []


def test_toplu_zenginlestirme_kayitli_kartin_tarifini_kanit_olarak_tasir(tmp_path):
    """Gercek modelde goruldu (amat-v2): taslak 'deri terlik' onerdi, oysa kayitli kartta 'ciplak ayakli' yaziyordu. Toplu akis
    kartin briefden yeni cikan kisa tarifini goruyor, yonetmenin kayitli kartini gormuyordu."""
    film = _film(tmp_path, {"characters": {"reis": {"description": "Barefoot captain in a torn black cloak", "tr": "Reis, çıplak ayaklı"}}})
    mesajlar = []
    ko.toplu_zenginlestir(film, ONERI, lambda s, k, t, sema: mesajlar.append(k) or [])
    reis = next(m for m in mesajlar if m.startswith("ITEM: reis"))
    assert "Barefoot captain in a torn black cloak" in reis and "çıplak ayaklı" in reis and "never contradict" in reis
    assert "SAVED CARD" not in next(m for m in mesajlar if m.startswith("ITEM: quay"))     # kayitli karti olmayan ogede satir yok


# --- olculen uc puruz (amat-v2, gemma-4-e4b, 29.11.2026) ---

def test_yaratikta_tarifte_giysi_gecmiyorsa_kiyafet_alani_tarife_girmez(tmp_path):
    """Olculdu: 'ghost' 6 tasarimin 6'sinda 'wearing translucent vapor form' aldi. Yaratikta giysi yalniz kartin tarifi anarsa."""
    cont = {"characters": {"ghost": {"description": "A spectral, pale, translucent entity", "tur": "yaratik"},
                           "knight": {"description": "Undead knight in rusted plate armour", "tur": "yaratik"}}}
    uydurma = _alanlar("characters", 1, kiyafet="translucent vapor form")
    ghost = ko.tasarimlar(_film(tmp_path), cont, "characters", "ghost", "", llm=lambda *a: [uydurma])[0]
    assert "wearing" not in ghost["desc_en"] and "vapor form" not in ghost["desc_en"] and "tr translucent vapor form" not in ghost["desc_tr"]
    zirhli = ko.tasarimlar(_film(tmp_path / "b"), cont, "characters", "knight", "", llm=lambda *a: [_alanlar("characters", 1, kiyafet="rusted plate armour")])[0]
    assert "wearing rusted plate armour" in zirhli["desc_en"]


def test_insanda_kiyafet_alani_her_zaman_tarife_girer(tmp_path):
    cont = {"characters": {"reis": {"description": "A captain", "tur": "insan"}}}
    assert "wearing kiyafet detail 1" in ko.tasarimlar(_film(tmp_path), cont, "characters", "reis", "", llm=lambda *a: [_alanlar("characters")])[0]["desc_en"]


def _mekan_film(tmp_path):
    film = tmp_path / "film"
    (film / "02_senaryo").mkdir(parents=True)
    (film / "02_senaryo" / "senaryo.json").write_text(json.dumps({"sahneler": [
        {"id": "s03", "mekan": "boatyard_quay", "saat": "night", "karakterler": [], "nesneler": ["ottoman_war_galleon", "parchment_map"],
         "olay": "Kalyon rıhtımda bekler."}]}), encoding="utf-8")
    return film


MEKAN_CONT = {"locations": {"boatyard_quay": {"description": "Shipyard quay, foggy"}},
              "objects": {"ottoman_war_galleon": {"description": "black three-masted war galleon", "tur": "tasit"},
                          "parchment_map": {"description": "parchment map"}}}


def test_mekan_plakasi_sahnesine_bagli_nesneyi_anan_secenegi_eler(tmp_path):
    """Olculdu: 'boatyard_quay' icin 'mooring area alongside hulls', 'large volume for vessel movement' yazildi. Plaka bostur:
    sahneye bagli nesnenin adi (galleon, map) ve gemi ise es anlamlilari (ship, vessel, hull) plaka tarifine giremez."""
    secenekler = [_alanlar("locations", 1, mimari="mooring area alongside hulls"),
                  _alanlar("locations", 2, olcek="large volume for vessel movement"),
                  _alanlar("locations", 3, ayirt="a parchment map pinned to a post"),
                  {**_alanlar("locations", 4), "olcek_tr": "büyük gemi için geniş alan"},
                  _alanlar("locations", 5, mimari="stone quay of a shipyard, about eighty metres long")]
    sonuc = ko.tasarimlar(_mekan_film(tmp_path), MEKAN_CONT, "locations", "boatyard_quay", "", llm=lambda *a: secenekler)
    assert [s["title_tr"] for s in sonuc] == ["Tasarım 5"]                     # 'shipyard' gemi adi degildir


def test_mekan_talimati_alani_olcuyle_tarif_ettirir_ve_istem_bagli_nesneleri_yasak_diye_soyler(tmp_path):
    assert "never name what will occupy it" in ko.profil.sistem("locations")
    mesajlar = []
    ko.tasarimlar(_mekan_film(tmp_path), MEKAN_CONT, "locations", "boatyard_quay", "", llm=lambda s, k, t, sema: mesajlar.append(k) or [])
    assert "DO NOT NAME" in mesajlar[0] and "galleon" in mesajlar[0]


def test_nesnede_bos_sozcuklu_bicim_ya_da_parca_elenir(tmp_path):
    """Olculdu (toplu akis, ince kanit): 'cannon_barrels' icin 'cylinder shapes in formation ... one unit' yazildi."""
    cont = {"objects": {"cannon_barrels": {"description": "Bronze cannon barrels"}}}
    secenekler = [_alanlar("objects", 1, bicim="cylinder shapes in formation"), _alanlar("objects", 2, parcalar="one unit"),
                  _alanlar("objects", 3, bicim="long tapered bronze cannon barrel with flared muzzle", parcalar="one barrel, two trunnions")]
    sonuc = ko.tasarimlar(_film(tmp_path), cont, "objects", "cannon_barrels", "", llm=lambda *a: secenekler)
    assert [s["title_tr"] for s in sonuc] == ["Tasarım 3"]
    assert "ONE" in ko.profil.sistem("objects") and "real parts" in ko.profil.sistem("objects")


def test_karakter_sistem_istemi_altin_ornegi_duzey_ornegi_olarak_tasir():
    sistem = ko.profil.sistem("characters")
    assert "Do NOT copy any content" in sistem
    assert "Saha araştırmacısı" in sistem and "waxed-cotton" in sistem


def test_yerel_llm_byok_hikaye_sohbeti_kullanir_mlx_cagirmaz(tmp_path, monkeypatch):
    import _yorumcu

    cfg = tmp_path / "config.json"
    cfg.write_text(json.dumps({"niyet_modeli": "yerel/gemma", "hikaye_modeli": "openai_uyumlu"}), encoding="utf-8")
    monkeypatch.setenv("SINEMA_CONFIG", str(cfg))
    monkeypatch.setenv("FF_PROMPT_BASE_URL", "https://ornek.invalid/v1")
    monkeypatch.setenv("FF_PROMPT_API_KEY", "gizli-anahtar-123")
    monkeypatch.setenv("FF_PROMPT_MODEL", "bulut/buyuk")

    cagrilan = []
    monkeypatch.setattr(
        _yorumcu, "hikaye_sohbet",
        lambda govde, timeout=None: cagrilan.append((govde, timeout)) or {
            "choices": [{"message": {"content": json.dumps({"suggestions": [{"title_tr": "ok"}]})}}]
        },
    )
    monkeypatch.setattr(_yorumcu, "_post", lambda *a, **k: pytest.fail("BYOK seciliyken MLX _post cagrilmamali"))
    res = GERCEK_YEREL_LLM("SYS", "USR", 0.5, ko.profil.sema("characters"))
    assert res == [{"title_tr": "ok"}]
    assert cagrilan[0][0]["model"] == "bulut/buyuk"


def test_karakter_oz_denetim_dususu_bir_kez_tekrar_sorar_ve_neden_dondurur(tmp_path):
    cont = {"donem": "17th Century Ottoman", "characters": {"reis": {"description": "Aged captain", "tur": "insan"}}}
    bozuk = _alanlar("characters", 1, kiyafet="blue jeans with plastic zipper")
    gecerliler = [
        _alanlar("characters", i, kiyafet=f"heavy dark wool kaftan variant {i} over coarse linen shirt")
        for i in (2, 3, 4)
    ]

    # 1. denemede duser, 2. denemede Ingilizce geri bildirimle gecer
    cagrilar = []
    cevaplar = iter([[bozuk], gecerliler])

    def llm_duzelir(sistem, kullanici, sicaklik, sema):
        cagrilar.append(kullanici)
        return next(cevaplar)

    oneriler, neden = ko.oner_sonuc(_film(tmp_path), cont, "characters", "reis", "", llm=llm_duzelir)
    assert len(cagrilar) == 2 and "Self-check failed" in cagrilar[1] and "jeans" in cagrilar[1]
    assert [o["title_tr"] for o in oneriler] == ["Tasarım 2", "Tasarım 3", "Tasarım 4"] and neden == ""

    # 2. denemede de duserse elenir, bos liste + Turkce neden doner (tam 2 cagri)
    cagrilar2 = []

    def llm_hep_bozuk(sistem, kullanici, sicaklik, sema):
        cagrilar2.append(kullanici)
        return [bozuk]

    oneriler2, neden2 = ko.oner_sonuc(_film(tmp_path / "b"), cont, "characters", "reis", "", llm=llm_hep_bozuk)
    assert len(cagrilar2) == 2 and oneriler2 == [] and "modern" in neden2.lower()
