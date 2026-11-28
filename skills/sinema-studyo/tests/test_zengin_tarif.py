"""Zengin tarif (Kalyon 'AMAT'ta neden iyiydi' olcumu, 28.11): ayni yerel model AMAT'in ~120 kelimelik istemiyle inandirici kalyon cizdi,
bizim 9 kelimelik tarifle maket cizdi. Kok neden: sureklilik istemi 'short, max 25 words' diyordu.
Kritik nesne (tasit, yapi, silah, donem_esya) icin 30-60 kelimelik gorsel sartname; yapi karti yalniz YAPI; mevcut tarifi zenginlestirme.
"""
import json
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _sureklilik as su  # noqa: E402
import _yapi  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32
ZENGIN = ("colossal pitch-black three-masted 17th-century Ottoman war galleon with 58 gun ports, tall straight wooden masts, "
          "clean symmetrical square rigging, billowed dark reefed sails, a high carved stern castle with warm glowing lanterns, "
          "dark oak hull with a long bowsprit")


def _kelime(m):
    return len(m.split())


def test_istem_kritik_nesne_icin_zengin_sartname_ister_digerleri_kisa():
    assert "30 to 60 words" in su.SISTEM and "tasit, yapi, silah or donem_esya" in su.SISTEM
    for kelime in ("counts", "colours", "materials", "silhouette"):
        assert kelime in su.SISTEM
    assert "max 25 words" in su.SISTEM                              # sicradan nesne, karakter, mekan kisa kalir


def test_oner_yeterli_token_butcesi_ister():
    gorulen = {}

    def gonder(govde):
        gorulen.update(govde)
        return {"choices": [{"message": {"content": json.dumps({
            "characters": [], "locations": [], "objects": [{"id": "galyon", "tarif": ZENGIN, "tur": "tasit"}], "time_of_day": [],
            "capture_lock": "", "grade_lock": "", "plan_baglari": []})}}]}

    r = su.oner("# Brief\n- Amac: kalyon", [], gonder=gonder)
    assert gorulen["max_tokens"] >= 2200
    assert r["oneri"]["objects"]["galyon"] == ZENGIN and _kelime(ZENGIN) >= 30       # uzun tarif kesilmez


def _gonder_tarif(metin):
    return lambda g: {"choices": [{"message": {"content": json.dumps({"tarif": metin})}}]}


def test_zenginlestir_ingilizce_30_60_kelime_ve_baglam():
    gorulen = {}

    def gonder(govde):
        gorulen.update(govde)
        return _gonder_tarif(ZENGIN)(govde)

    m = su.zenginlestir("galyon", "Three-masted, square-rigged 17th-century Ottoman galleon", tur="tasit",
                        yapi=[{"ad": "masts", "deger": "three masts"}], gonder=gonder)
    assert m == ZENGIN and 30 <= _kelime(m) <= 90
    istem = json.dumps(gorulen["messages"], ensure_ascii=False)
    assert "Three-masted, square-rigged" in istem and "masts: three masts" in istem        # mevcut tarif ve yapi karti baglam
    assert gorulen["max_tokens"] >= 400


def test_zenginlestir_turkce_ya_da_cok_kisa_yaniti_reddeder():
    with pytest.raises(su.OneriHatasi) as e:
        su.zenginlestir("g", "ship", gonder=_gonder_tarif("üç direkli büyük kalyon " * 8))
    assert e.value.kod == 502
    with pytest.raises(su.OneriHatasi):
        su.zenginlestir("g", "ship", gonder=_gonder_tarif("a big ship"))                   # < 15 kelime
    with pytest.raises(su.OneriHatasi) as e:
        su.zenginlestir("g", "ship", gonder=lambda g: (_ for _ in ()).throw(OSError("kapali")))
    assert e.value.kod == 503


def test_kelime_sayisi():
    assert su.tarif_kelime("a b c") == 3 and su.tarif_kelime("") == 0 and su.tarif_kelime({"description": "x y"}) == 2


# ------------------------------------------------------------------ yapi karti: yalniz yapi
def test_kart_uret_istemi_yalniz_yapi_ister(tmp_path):
    gorulen = {}

    def gonder(govde):
        gorulen.update(govde)
        return {"choices": [{"message": {"content": json.dumps({"ogeler": [{"ad": "masts", "deger": "three masts"}]})}}]}

    p = tmp_path / "g.png"
    p.write_bytes(PNG)
    _yapi.kart_uret("g", "galleon", {}, p, gonder=gonder)
    metin = json.dumps(gorulen["messages"], ensure_ascii=False).lower()
    assert "only structure" in metin and "never" in metin
    for sahne in ("smoke", "weather", "flag", "lighting"):
        assert sahne in metin                                                                  # yasak liste istemde acik


def test_kart_uret_sahne_maddelerini_eler(tmp_path):
    p = tmp_path / "g.png"
    p.write_bytes(PNG)
    ham = [{"ad": "masts", "deger": "three tall masts"}, {"ad": "battle_scene", "deger": "surrounded by sea spray and smoke"},
           {"ad": "crowning_flag", "deger": "red flag flying from the mainmast"}, {"ad": "hull", "deger": "high dark wooden hull"},
           {"ad": "sky", "deger": "stormy clouds above"}, {"ad": "gunports", "deger": "visible gun ports along the side"}]
    kart = _yapi.kart_uret("g", "galleon", {}, p, gonder=lambda g: {"choices": [{"message": {"content": json.dumps({"ogeler": ham})}}]})
    assert [o["ad"] for o in kart] == ["masts", "hull", "gunports"]


def test_kart_uret_hepsi_sahneyse_hata(tmp_path):
    p = tmp_path / "g.png"
    p.write_bytes(PNG)
    ham = [{"ad": "weather", "deger": "heavy rain"}, {"ad": "lighting", "deger": "lightning flashes"}]
    with pytest.raises(ValueError):
        _yapi.kart_uret("g", "galleon", {}, p, gonder=lambda g: {"choices": [{"message": {"content": json.dumps({"ogeler": ham})}}]})


def test_yonetmen_karti_sahne_sozcugu_icerse_elenmez():
    # yonetmenin elle yazdigi madde sessizce atilmaz (suzgec yalniz model ciktisina uygulanir)
    assert _yapi.kart_dogrula([{"ad": "flag", "deger": "red flag on the mainmast"}]) == [{"ad": "flag", "deger": "red flag on the mainmast"}]


def test_zengin_sistem_tasitta_kic_ister_siluet_yasak():
    """Olcum 28.11.2026: 'silhouette' sozcugu modeli govde yerine siluete cekti; kic belirsiz kaldi."""
    sistem = su.zengin_sistem("tasit", "Ottoman galleon")
    assert "stern" in sistem and "lantern" in sistem
    assert "never" in sistem.lower() and "silhouette" in sistem
    assert "50 to 80" in sistem


GUCLU_GEMI = ("colossal pitch-black three-masted 17th-century Ottoman war galleon, dark tarred hull with two rows of square gun ports, "
              "three tall straight masts each carrying two yards with furled dark canvas sails, ratlines and shrouds in even ladders, "
              "taut stays running to a long bowsprit, high raised stern castle with carved gilded stern galleries, stern windows "
              "and glowing warm stern lanterns")
ZAYIF_GEMI = ("A towering 17th-century Ottoman galleon with a high, dark wood hull shape, supported by three tall masts fitted with "
              "square rigging, and multiple gun ports lining its flanks, featuring large canvas sails partially set.")


def _sirali(*yanitlar):
    """Her cagride siradaki yaniti verir; gelen govdeleri kaydeder."""
    govdeler, kuyruk = [], list(yanitlar)

    def gonder(govde):
        govdeler.append(govde)
        return {"choices": [{"message": {"content": json.dumps({"tarif": kuyruk.pop(0) if len(kuyruk) > 1 else kuyruk[0]})}}]}
    return gonder, govdeler


def test_zayif_gemi_tarifi_geri_bildirimle_yeniden_denenir():
    """28.11.2026: model 25 kelimeyi 34'e cikardi, kic/fener/yelken yoktu; tarif zorlanmali."""
    gonder, govdeler = _sirali(ZAYIF_GEMI, GUCLU_GEMI)
    m = su.zenginlestir("galyon", "Ottoman galleon", tur="tasit", gonder=gonder)
    assert m == GUCLU_GEMI and len(govdeler) == 2
    geri = json.dumps(govdeler[1]["messages"], ensure_ascii=False)
    assert "stern" in geri and ZAYIF_GEMI[:30] in geri         # onceki zayif yanit ve eksikler modele soylenir


def test_guclu_gemi_tarifi_tek_cagriyla_kabul_edilir():
    gonder, govdeler = _sirali(GUCLU_GEMI)
    assert su.zenginlestir("galyon", "Ottoman galleon", tur="tasit", gonder=gonder) == GUCLU_GEMI and len(govdeler) == 1


def test_surekli_zayif_tarif_en_uzun_adayla_doner_hata_vermez():
    gonder, govdeler = _sirali(ZAYIF_GEMI, ZAYIF_GEMI + " Its hull is weathered.", ZAYIF_GEMI)
    m = su.zenginlestir("galyon", "Ottoman galleon", tur="tasit", gonder=gonder)
    assert m == ZAYIF_GEMI + " Its hull is weathered." and len(govdeler) == 3


MUSKET = ("a long Ottoman flintlock musket with a 42-inch blued steel barrel, a walnut stock, a brass lock mechanism with a "
          "steel hammer, a trigger guard and a grip, engraved silver inlay along the stock and a worn leather sling")


def test_gemi_olmayan_nesnede_kic_zorlamasi_yok():
    gonder, govdeler = _sirali(MUSKET)
    su.zenginlestir("silah", "a long flintlock musket", tur="silah", gonder=gonder)
    assert len(govdeler) == 1
    assert "stern" not in govdeler[0]["messages"][0]["content"] and "ENGINEERING CHECKLIST for a weapon" in govdeler[0]["messages"][0]["content"]


def test_tur_bos_ise_gemi_tarifinden_tasit_cikarilir():
    gonder, govdeler = _sirali(ZAYIF_GEMI, GUCLU_GEMI)
    m = su.zenginlestir("ottoman_galleon", "Ottoman galleon", tur="", gonder=gonder)      # Kalyon v02'de tur kayitsizdi
    assert m == GUCLU_GEMI and len(govdeler) == 2


def test_dogrulanmis_gercek_sisteme_girer_dogrulanmamis_girmez(monkeypatch, tmp_path):
    import _muhendislik
    tablo = tmp_path / "t.json"
    tablo.write_text(json.dumps({"surum": 1, "turler": {"tasit": {"alt_turler": [{
        "id": "gemi", "ad": "sailing ship", "anahtar": ["galleon"], "min_kelime": 5,
        "alanlar": [{"id": "masts", "soru": "number of masts", "anahtar": ["mast"], "sayilabilir": True}],
        "gerceklar": [{"metin": "FACT-ONAYLI", "kaynak": "https://x.org", "dogrulandi": True},
                      {"metin": "FACT-BEKLEYEN", "kaynak": "https://x.org", "dogrulandi": False}]}]}}}), encoding="utf-8")
    monkeypatch.setattr(_muhendislik, "VARSAYILAN", tablo)
    gonder, govdeler = _sirali("an Ottoman galleon with three tall masts carrying square sails, a long bowsprit and a high dark hull")
    su.zenginlestir("galyon", "Ottoman galleon", tur="tasit", gonder=gonder)
    sistem = govdeler[0]["messages"][0]["content"]
    assert "FACT-ONAYLI" in sistem and "FACT-BEKLEYEN" not in sistem


def test_zengin_sistem_yelken_ve_donanim_ister():
    s = su.zengin_sistem("tasit", "Ottoman galleon")
    assert "ratlines" in s and "yards" in s and "bowsprit" in s


def test_kart_uret_tablo_alanlarini_madde_adi_olarak_ister(tmp_path):
    gorulen = {}

    def gonder(govde):
        gorulen.update(govde)
        return {"choices": [{"message": {"content": json.dumps({"ogeler": [{"ad": "masts", "deger": "three masts"}]})}}]}

    p = tmp_path / "g.png"
    p.write_bytes(PNG)
    alt = su.alt_tur("tasit", "galyon", "Ottoman galleon")
    _yapi.kart_uret("g", "galleon", {}, p, gonder=gonder, alanlar=[{"id": a["id"], "soru": a["soru"]} for a in alt["alanlar"]])
    metin = json.dumps(gorulen["messages"], ensure_ascii=False)
    assert "masts = number of masts" in metin and "stern = " in metin and "lanterns = " in metin


def test_tur_cikar_yalniz_tur_bos_ise_metinden_cikarir():
    """Inceleme bulgusu: 'diger/arac_gerec' etiketli 'ship's bell' gemi kontrol listesi aliyordu."""
    assert su.tur_cikar("diger", "ship's bell") is None and su.tur_cikar("arac_gerec", "boat hook") is None
    assert su.tur_cikar("", "Ottoman galleon") == "tasit" and su.tur_cikar("silah", "musket") == "silah"
    gonder, govdeler = _sirali("a brass bell with an engraved rim and a heavy iron clapper hanging from a short wooden yoke here")
    su.zenginlestir("zil", "brass ship's bell", tur="arac_gerec", gonder=gonder)
    assert len(govdeler) == 1 and "ENGINEERING CHECKLIST" not in govdeler[0]["messages"][0]["content"]


def test_kart_uret_sekiz_alan_ve_fazladan_madde_kartı_dusurmez(tmp_path):
    ids = ["masts", "yards_sails", "rigging", "bowsprit", "hull", "gunports", "stern", "lanterns"]
    ogeler = [{"ad": i, "deger": f"value of {i}"} for i in ids] + [{"ad": "decks", "deger": "two gun decks"},
                                                                  {"ad": "flag", "deger": "red flag"}]

    def gonder(govde):
        return {"choices": [{"message": {"content": json.dumps({"ogeler": ogeler})}}]}

    p = tmp_path / "g.png"
    p.write_bytes(PNG)
    kart = _yapi.kart_uret("g", "galleon", {}, p, gonder=gonder, alanlar=[{"id": i, "soru": "q"} for i in ids])
    assert [o["ad"] for o in kart] == ids                      # sahne maddesi (flag) elendi, tablo alanlari once, en fazla 8


def test_bozuk_tablo_zenginlestirmeyi_durdurmaz(monkeypatch, tmp_path):
    """Inceleme bulgusu: elle duzenlenen tabloda virgul hatasi her nesneyi 500'e dusurmemeli; listesiz devam edilir."""
    import _muhendislik
    bozuk = tmp_path / "t.json"
    bozuk.write_text('{"surum": 1, "turler": {"tasit": {"alt_turler": [{"id": "x",}]}}}', encoding="utf-8")
    monkeypatch.setattr(_muhendislik, "VARSAYILAN", bozuk)
    gonder, govdeler = _sirali(GUCLU_GEMI)
    assert su.zenginlestir("galyon", "Ottoman galleon", tur="tasit", gonder=gonder) == GUCLU_GEMI
    assert "ENGINEERING CHECKLIST" not in govdeler[0]["messages"][0]["content"]
    monkeypatch.setattr(_muhendislik, "VARSAYILAN", tmp_path / "yok.json")
    assert su.alt_tur("tasit", "galyon", "Ottoman galleon") is None
    bozuk.write_text(json.dumps({"surum": 1, "turler": {"tasit": []}}), encoding="utf-8")
    monkeypatch.setattr(_muhendislik, "VARSAYILAN", bozuk)
    assert su.alt_tur("tasit", "galyon", "Ottoman galleon") is None
