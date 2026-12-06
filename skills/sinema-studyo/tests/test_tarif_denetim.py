"""Tarif Motoru v2 belirlenimci oz-denetim (`_tarif_denetim`) ve altin ornek olcut testleri. Sifir LLM / GPU."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _kart_profil as kp  # noqa: E402
import _tarif_denetim as td  # noqa: E402


def _gecerli_insan(**degisen):
    temel = {
        "title_tr": "Osmanlı kaptanı",
        "tur": "insan",
        "yas": "man in his late forties",
        "yas_tr": "kırklı yaşlarının sonunda adam",
        "yapi": "tall broad-shouldered sturdy frame",
        "yapi_tr": "uzun boylu geniş omuzlu yapılı gövde",
        "yuz": "angular weathered face, stern brow, deep forehead creases",
        "yuz_tr": "köşeli yıpranmış yüz, sert kaşlar, derin alın çizgileri",
        "goz": "dark brown deep-set eyes, heavy brows",
        "goz_tr": "çukurda koyu kahverengi gözler, gür kaşlar",
        "sac": "short dark graying hair, thick waxed mustache",
        "sac_tr": "kısa kırlaşmış koyu saç, uçları balmumuyla kıvrılmış gür bıyık",
        "ten": "sun-weathered olive skin, coarse cheek pores",
        "ten_tr": "güneşten yanmış buğday ten, belirgin yanak gözenekleri",
        "kiyafet": "heavy dark wool kaftan with braided trim, crimson wool sash, linen under-tunic",
        "kiyafet_tr": "şerit işlemeli ağır koyu yün kaftan, kızıl yün kuşak, keten iç gömlek",
        "ayakkabi": "scuffed dark brown curved-toe leather boots",
        "ayakkabi_tr": "çizik koyu kahverengi deri çizmeler",
        "eller": "calloused sun-darkened hands, scarred knuckles, brass signet ring",
        "eller_tr": "nasırlı güneş yanığı eller, yara izli eklemler, pirinç mühür yüzük",
        "tasinan": "engraved brass dividers tucked into sash",
        "tasinan_tr": "kuşağa sokulmuş işlemeli pirinç pergel",
        "palet": "charcoal wool, deep crimson, weathered brown leather, tarnished brass",
        "palet_tr": "kömür yünü, koyu kızıl, eskitilmiş kahverengi deri, mat pirinç",
        "ayirt": "plain crimson felt fez with dark silk wrap",
        "ayirt_tr": "koyu ipek sarılı sade kızıl keçe fes",
    }
    return {**temel, **degisen}


def test_altin_ornek_oz_denetimden_gecer_ve_deli_marangoz_eski_tarifi_duser():
    ornek = kp.karakter_ornegi()
    assert ornek is not None and {"aciklama", "girdi", "cikti"} <= set(ornek)
    der = kp.derle("characters", ornek["cikti"])
    assert der is not None
    kelime = len(der["desc_en"].split())
    assert 45 <= kelime <= 90
    res = td.denetle(der)
    assert res["gecti"] is True and res["sorunlar"] == [] and res["neden_tr"] == ""
    # Altin ornek kendi Turkce girdisiyle ("30'larının başında...") de sayi_korunumu sahte reddi uretmeden gecer
    res_girdi = td.denetle(der, kaynak_tarif=ornek["girdi"]["turkce_metin"], donem=ornek["girdi"].get("donem", ""))
    assert res_girdi["gecti"] is True, res_girdi

    deli_eski = "Tall, bearded, aged man, worn, dark wet wool cloak, sunken ghost-like face, wet Albanian cobblestones"
    res_deli = td.denetle(deli_eski, tur="insan", donem="17th Century Ottoman")
    assert res_deli["gecti"] is False
    kurallar = {s["kural"] for s in res_deli["sorunlar"]}
    assert {"kelime_sayisi", "mekan_eylem_hava", "benzetme_hijyeni"} <= kurallar
    assert res_deli["geri_bildirim_en"] and res_deli["neden_tr"]


def test_bos_alan_kurallari_insan_hayvan_yaratik():
    der = kp.derle_karakter(_gecerli_insan(goz=""), baslik_gerekli=False, esnek=True)
    res = td.denetle(der)
    assert not res["gecti"] and any(s["kural"] == "bos_alan" and "goz" in s["mesaj_en"] for s in res["sorunlar"])

    # Insan icin yalniz tasinan 'none' olabilir
    der_tasinan_yok = kp.derle("characters", _gecerli_insan(tasinan="none", tasinan_tr="yok"))
    assert der_tasinan_yok is not None
    assert td.denetle(der_tasinan_yok)["gecti"] is True

    # Hayvanda kiyafet, ayakkabi, eller, tasinan 'none' olabilir
    kedi = kp.derle("characters", {
        "title_tr": "Tekir kedi",
        "tur": "hayvan",
        "yas": "young adult alley tomcat", "yas_tr": "genç yetişkin sokak kedisi",
        "yapi": "lithe compact feline body, slender paws", "yapi_tr": "çevik küçük kedi gövdesi",
        "yuz": "narrow triangular muzzle, alert ears", "yuz_tr": "dar üçgen yüz, dik kulaklar",
        "goz": "bright amber irises, vertical black pupils", "goz_tr": "parlak kehribar irisler, dikey siyah göz bebekleri",
        "sac": "short mackerel-striped grey and black fur coat", "sac_tr": "kısa gri siyah çizgili tekir kürk",
        "ten": "dark slate nose leather, pale inner ears", "ten_tr": "koyu gri burun derisi, açık kulak içi",
        "kiyafet": "none", "kiyafet_tr": "yok",
        "ayakkabi": "none", "ayakkabi_tr": "yok",
        "eller": "none", "eller_tr": "yok",
        "tasinan": "none", "tasinan_tr": "yok",
        "palet": "ash grey, charcoal stripes, warm amber", "palet_tr": "kül grisi, kömür çizgiler, sıcak kehribar",
        "ayirt": "notched left ear tip and white chin patch", "ayirt_tr": "çentikli sol kulak ucu ve beyaz çene lekesi",
    })
    assert kedi is not None and td.denetle(kedi)["gecti"] is True


def test_mekan_eylem_hava_sizintisi_ve_kiyafet_yanlis_pozitif_korumasi():
    # Sabit sozluk sizintilari yakalanir
    for kotu in (
        "walking along wet cobblestones at midnight",
        "standing in a cramped cabin while raining",
        "struggling on a foggy shipyard pier",
        "striding through a moonlit harbor street",
    ):
        der = kp.derle_karakter(_gecerli_insan(ayirt=kotu), baslik_gerekli=False, esnek=True)
        res = td.denetle(der)
        assert not res["gecti"] and any(s["kural"] == "mekan_eylem_hava" for s in res["sorunlar"]), kotu

    # Filmin mekan kartlarindan gelen kimlik sozcugu yakalanir
    der_mekan = kp.derle_karakter(_gecerli_insan(ayirt="embroidered Galata crest badge"), baslik_gerekli=False, esnek=True)
    res_mekan = td.denetle(der_mekan, mekan_kartlari={"galata_gece": {"tr": "Galata Kulesi"}})
    assert not res_mekan["gecti"] and any(s["kural"] == "mekan_eylem_hava" for s in res_mekan["sorunlar"])

    # Kiyafet ve doku tamlamalarinda yanlis pozitif URETMEZ
    masum = kp.derle("characters", _gecerli_insan(
        yuz="square jaw, faint scar running down his left cheek",
        kiyafet="floor-length storm-grey and forest-green wool kaftan, midnight-blue silk sash",
        ayakkabi="worn desert brown leather riding boots with low heels",
        tasinan="carved dark oak walking cane with brass knob",
        palet="forest green, desert tan, desert sand, desert beige, desert ochre",
    ))
    assert masum is not None
    res_masum = td.denetle(masum, donem="17th Century Ottoman")
    assert res_masum["gecti"] is True, res_masum

    # Gercek mekan olarak forest / desert yine reddedilir (eylem sozcugu olmadan dogrudan mekan testi)
    for gercek_mekan, anahtar in (("deep dark forest pines", "forest"), ("wide sandy desert dunes", "desert")):
        der_m = kp.derle_karakter(_gecerli_insan(ayirt=gercek_mekan), baslik_gerekli=False, esnek=True)
        res_m = td.denetle(der_m)
        assert not res_m["gecti"] and any(
            s["kural"] == "mekan_eylem_hava" and anahtar in s["mesaj_en"] for s in res_m["sorunlar"]
        ), (gercek_mekan, res_m)


def test_benzetme_donem_yasakli_sayi_ve_kardes_kurallari():
    # Benzetme hijyeni
    der_b = kp.derle("characters", _gecerli_insan(yuz="sunken ghostly face with hollow cheeks"))
    assert not td.denetle(der_b)["gecti"]
    assert any(s["kural"] == "benzetme_hijyeni" for s in td.denetle(der_b)["sorunlar"])

    # Tarihsel donemde modern sozcuk reddedilir, cagdas donemde serbesttir
    der_mod = kp.derle("characters", _gecerli_insan(kiyafet="dark indigo jeans with metal zipper and nylon hoodie"))
    res_hist = td.denetle(der_mod, donem="17th Century Ottoman")
    assert not res_hist["gecti"] and any(s["kural"] == "donem_celiskisi" for s in res_hist["sorunlar"])
    res_mod = td.denetle(der_mod, donem="")
    assert not any(s["kural"] == "donem_celiskisi" for s in res_mod["sorunlar"])

    # Look DNA yasakli terimler her zaman reddedilir
    der_dna = kp.derle("characters", _gecerli_insan(ayirt="faint neon glow talisman on chest"))
    res_dna = td.denetle(der_dna, yasakli_terimler=["neon glow", "arri"])
    assert not res_dna["gecti"] and any(s["kural"] == "yasakli_terim" for s in res_dna["sorunlar"])

    # Sayi korunumu: 3 korunmazsa duser, "3" veya "three" ile gecer; Turkce/Ingilizce yas onyillari adet sayilmaz
    der_no3 = kp.derle("characters", _gecerli_insan())
    res_s = td.denetle(der_no3, kaynak_tarif="45 yaşında kaptan, parmağında 3 altın yüzük", donem="17th Century")
    assert not res_s["gecti"] and any(s["kural"] == "sayi_korunumu" for s in res_s["sorunlar"])
    der_3 = kp.derle("characters", _gecerli_insan(eller="calloused weathered hands wearing three gold rings"))
    assert td.denetle(der_3, kaynak_tarif="45 yaşında kaptan, parmağında 3 altın yüzük", donem="17th Century")["gecti"] is True
    for yas_notu in (
        "30'larının başında kadın araştırmacı",
        "40'larında sert bakışlı denizci",
        "50'lerinde yorgun marangoz",
        "60'lı yaşlarında bilge usta",
        "20'li yaşlarda genç çırak",
        "man in his 40's wearing a wool cloak",
    ):
        assert td.denetle(der_no3, kaynak_tarif=yas_notu, donem="17th Century")["gecti"] is True, yas_notu
    # Gercek adet sayilari (2, 3, 58) yas onyili deseniyle kaybolmaz
    res_adet = td.denetle(der_no3, kaynak_tarif="40'larında kaptan, 2 linen gömlek ve 58 pirinç düğme", donem="17th Century")
    assert not res_adet["gecti"] and any(s["kural"] == "sayi_korunumu" and "2" in s["mesaj_en"] and "58" in s["mesaj_en"] for s in res_adet["sorunlar"])

    # Kardes kart adi ve yuksek ortusme reddedilir
    der_k = kp.derle("characters", _gecerli_insan())
    kardes = {"diyavol_pasa": {"description": der_k["desc_en"], "tr": "Diyavol Paşa"}}
    res_ortus = td.denetle(der_k, kardes_kartlar=kardes, item_id="suleyman_reis", etiket_tr="Süleyman Reis")
    assert not res_ortus["gecti"] and any(s["kural"] == "kardes_benzerligi" for s in res_ortus["sorunlar"])

    der_ad = kp.derle("characters", _gecerli_insan(ayirt="silver brooch gifted by Diyavol Pasa"))
    res_ad = td.denetle(
        der_ad,
        kardes_kartlar={"diyavol_pasa": {"description": "pale tall officer", "tr": "Diyavol Paşa"}},
        item_id="suleyman_reis",
    )
    assert not res_ad["gecti"] and any(s["kural"] == "kardes_adi" for s in res_ad["sorunlar"])


def test_eski_7_alanli_ve_string_kayitlar_hatasiz_okunur():
    eski_7 = {
        "description": "old captain",
        "alanlar": {
            "yas": "man in his fifties",
            "yapi": "broad build",
            "yuz": "weathered face",
            "sac": "grey beard",
            "kiyafet": "dark wool coat",
            "ifade": "grim focus",
            "ayirt": "brass compass",
        },
    }
    okunan = kp.karakter_alanlari(eski_7)
    assert okunan["yas"] == "man in his fifties"
    assert "weathered face" in okunan["yuz"] and "grim focus" in okunan["yuz"]
    assert "ifade" not in okunan
    assert kp.karakter_alanlari({"description": "plain description only"}) == {}
    assert kp.karakter_alanlari("plain string entry") == {}


def test_tarif_temizle_ve_alanlari_temizle_ortak_desenleri_kullanir():
    deli = "Tall, bearded, aged man, worn, dark wet wool cloak, sunken ghost-like face, wet Albanian cobblestones"
    temiz, ayik = td.tarif_temizle(deli)
    assert temiz == "Tall, bearded, aged man, worn, dark wool cloak, sunken gaunt face"
    assert ayik == ["wet", "ghost-like", "wet Albanian cobblestones"]

    kirli = "aged sailor walking along a foggy street at midnight, rain-soaked wool coat, muddy boots, sunken ghostly face"
    temiz2, ayik2 = td.tarif_temizle(kirli)
    low2 = temiz2.lower()
    for yasak in ("walking", "foggy", "street", "midnight", "rain-soaked", "muddy", "ghost"):
        assert yasak not in low2, temiz2
    assert "aged sailor" in low2 and "wool coat" in low2 and "boots" in low2 and "gaunt face" in low2
    assert ayik2

    # Masum kiyafet ve doku tamlamalari bozulmadan aynen korunur (denizci salt-stained dahil)
    masum = (
        "floor-length storm-grey wool kaftan, salt-stained dark wool cloak, "
        "desert brown leather riding boots, oak walking cane, scar running down his left cheek"
    )
    assert td.tarif_temizle(masum) == (masum, [])
    assert td.tarif_temizle("salt-soaked dark wool cloak") == ("dark wool cloak", ["salt-soaked"])

    # Goz baglaminda ghostly / ghost-like -> pale (gaunt eyes olmaz)
    assert td.tarif_temizle("ghostly eyes, sunken ghost-like face") == (
        "pale eyes, sunken gaunt face",
        ["ghostly", "ghost-like"],
    )
    assert td.tarif_temizle("pale ghostly eyes") == ("pale eyes", ["ghostly"])

    ham_alan = {"yuz": "gaunt ghostly face", "kiyafet": "drenched dark wool cloak", "tasinan": "none"}
    temiz_alan, ayik_alan = td.alanlari_temizle(ham_alan)
    assert ham_alan["kiyafet"] == "drenched dark wool cloak"  # girdi mutasyona ugramaz
    assert temiz_alan == {"yuz": "gaunt face", "kiyafet": "dark wool cloak", "tasinan": "none"}
    assert ayik_alan == ["ghostly", "drenched"]
