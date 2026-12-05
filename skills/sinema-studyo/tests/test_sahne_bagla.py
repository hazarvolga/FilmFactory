"""Sahnelere kayitli karakter baglama ve sekans (perde) onerisi (arka-sokak canli testi, 05.12.2026).
Gercek model cagrisi yok: senaryo uretimi sahte `gonder` ile."""
import argparse
import json
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _sahne_bagla as sb  # noqa: E402
import _senaryo  # noqa: E402
import hikaye  # noqa: E402

CONT = {"characters": {"husnu_usta": {"description": "old man", "tr": "Hüsnü Usta"},
                       "kedi": {"description": "a cat", "tr": "Tekir kedi"}},
        "locations": {"arka_sokak_dukkan": {"tr": "iç mekan, küçük oda, ahşap ve cam yüzeyler, saatlerle kaplı duvar, insan yok"}},
        "time_of_day": {"aksam": {"tr": "Akşam"}},
        "objects": {"pirinc_masa_saat": {"tr": "kalın gövde"}}}


def _yaz(p, v):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(v, ensure_ascii=False), encoding="utf-8")


def _oku(p):
    return json.loads(p.read_text(encoding="utf-8"))


def test_metinde_gecen_kayitli_karakter_baglanir_ve_yeni_oneriden_duser():
    sahne = {"id": "s01", "no": 1, "baslik": "Kapanış", "ozet": "Hüsnü Usta'nın dükkânı.", "olay": "Tezgâhı toplar.",
             "karakterler": [], "nesneler": [], "mekan": "", "saat": "", "replik": [],
             "yeni_oneriler": [{"tur": "karakter", "ad": "Hüsnü Usta", "neden": "kayitli degil"},
                               {"tur": "saat", "ad": "evening", "neden": "kayitli degil"},
                               {"tur": "nesne", "ad": "pirinç masa saati", "neden": "kayitli degil"},
                               {"tur": "nesne", "ad": "anahtarlık", "neden": "kayitli degil"}]}
    yeni = sb.kimlikleri_coz(sahne, CONT, gecis=2)
    assert yeni["karakterler"] == ["husnu_usta"]
    assert yeni["saat"] == "aksam" and yeni["nesneler"] == ["pirinc_masa_saat"]
    assert [y["ad"] for y in yeni["yeni_oneriler"]] == ["anahtarlık"]
    assert yeni["kimlik_kilitli"] is False
    assert sahne["karakterler"] == []           # girdi degismez


def test_replik_sahibi_de_baglanir_metinde_olmayan_baglanmaz():
    sahne = {"id": "s02", "baslik": "Son", "ozet": "Dükkân kararır.", "olay": "", "karakterler": [],
             "replik": [{"kim": "Hüsnü Usta", "soz": "Yarın görüşürüz."}], "yeni_oneriler": []}
    yeni = sb.kimlikleri_coz(sahne, CONT, gecis=2)
    assert yeni["karakterler"] == ["husnu_usta"] and yeni["kimlik_kilitli"] is True


def test_baglanmamis_karakter_raporu():
    sahneler = [{"id": "s01", "ozet": "Hüsnü Usta saati kurar.", "karakterler": []},
                {"id": "s02", "ozet": "Hüsnü Usta çıkar.", "karakterler": ["husnu_usta"]},
                {"id": "s03", "ozet": "Vitrin karanlık.", "karakterler": []}]
    assert sb.baglanmamis_karakterler(sahneler, CONT) == {"s01": ["husnu_usta"]}


def test_perde_onerisi_uc_perde_ve_var_olana_dokunmaz():
    sahneler = [{"id": f"s{i:02d}", "no": i} for i in range(1, 9)]
    assert sb.perde_oner(sahneler) == {"s01": 1, "s02": 1, "s03": 2, "s04": 2, "s05": 2, "s06": 2, "s07": 3, "s08": 3}
    assert sb.perde_oner(sahneler[:2]) == {"s01": 1, "s02": 1}
    assert sb.perde_oner([{**sahneler[0], "perde": "I"}, *sahneler[1:]]) == {}


def _film(tmp_path, sahneler, onay=None):
    film = tmp_path / "arka"
    _yaz(film / "continuity.json", CONT)
    _yaz(film / "02_senaryo" / "senaryo.json", {"son_gecis": 2, "sahneler": sahneler})
    if onay:
        veri = _senaryo.yukle(film)
        _yaz(film / "02_senaryo" / "hikaye.json",
             {"senaryo": {"durum": "onayli", "ust_ozet": "", "icerik_ozet": hikaye._icerik_ozet(veri), "onay": onay}})
    return film


def _ns(film, **k):
    return argparse.Namespace(film=str(film), yaz=k.get("yaz", False), kaynak=k.get("kaynak", "yonetmen"), json=True)


SAHNELER = [{"id": f"s{i:02d}", "no": i, "baslik": f"S{i}", "ozet": "Hüsnü Usta dükkânda.", "detay": True,
             "karakterler": [], "nesneler": [], "mekan": "", "saat": ""} for i in range(1, 5)]


def test_karakter_bagla_komutu_onizler_sonra_yazar(tmp_path, capsys):
    film = _film(tmp_path, SAHNELER)
    hikaye.k_karakter_bagla(_ns(film))
    cikti = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert cikti["oneri"] == {f"s{i:02d}": ["husnu_usta"] for i in range(1, 5)} and cikti["yazildi"] is False
    assert _oku(film / "02_senaryo" / "senaryo.json")["sahneler"][0]["karakterler"] == []
    hikaye.k_karakter_bagla(_ns(film, yaz=True, kaynak="otomatik"))
    assert all(s["karakterler"] == ["husnu_usta"] for s in _oku(film / "02_senaryo" / "senaryo.json")["sahneler"])


def test_pilot_onayli_senaryoya_yazmaz_yonetmen_yazar_ve_onay_tazelenir(tmp_path, capsys):
    film = _film(tmp_path, SAHNELER, onay={"not": "tamam", "kaynak": "yonetmen", "zaman": "x"})
    hikaye.k_karakter_bagla(_ns(film, yaz=True, kaynak="otomatik"))
    cikti = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert cikti["yazildi"] is False and "onayli" in cikti["neden"]
    assert hikaye.durum_hesapla(film)["senaryo"]["durum"] == "onayli"
    hikaye.k_karakter_bagla(_ns(film, yaz=True, kaynak="yonetmen"))
    assert hikaye.durum_hesapla(film)["senaryo"]["durum"] == "taslak"   # ajan onay yazmaz: yonetmen yeniden onaylar


def test_sekans_oner_komutu_perde_yazar_varsa_dokunmaz(tmp_path, capsys):
    film = _film(tmp_path, SAHNELER)
    hikaye.k_sekans_oner(_ns(film, yaz=True, kaynak="otomatik"))
    assert [s["perde"] for s in _oku(film / "02_senaryo" / "senaryo.json")["sahneler"]] == [1, 2, 2, 3]
    hikaye.k_sekans_oner(_ns(film, yaz=True, kaynak="otomatik"))
    cikti = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert cikti["oneri"] == {} and cikti["yazildi"] is False


def test_baglanti_olasi_kopya_ve_baglanmamis_karakteri_uyari_olarak_raporlar(tmp_path):
    cont = {**CONT, "time_of_day": {"aksam": {"tr": "Akşam"}, "evening": {"tr": "lamba"}},
            "objects": {"sc01_sh01": {"tr": "dükkân"}}}
    film = _film(tmp_path, SAHNELER)
    _yaz(film / "continuity.json", cont)
    b = _senaryo.baglanti(film)
    assert b["baglanmamis_karakter"]["s01"] == ["husnu_usta"]
    assert any(c["kimlikler"] == ["aksam", "evening"] for c in b["olasi_kopyalar"]["ciftler"])
    assert b["olasi_kopyalar"]["plan_kimligi"] == [{"grup": "objects", "kimlik": "sc01_sh01"}]
    assert b["sekans_yok"] is True
    assert set(_oku(film / "continuity.json")["time_of_day"]) == {"aksam", "evening"}


def test_senaryo_gecis2_kayitli_karakteri_metinden_baglar(tmp_path, monkeypatch):
    """Model (gemma) karakterler: [] dondurse de metinde gecen kayitli karakter sahneye baglanir."""
    film = _film(tmp_path, [{"id": "s01", "no": 1, "baslik": "Kapanış", "ozet": "Hüsnü Usta dükkânı kapatır.",
                             "detay": False, "planlar": [], "yeni_oneriler": []}])
    (film / "00_brief").mkdir(parents=True)
    (film / "00_brief" / "anlatim.md").write_text("Hüsnü Usta dükkânı kapatır.", encoding="utf-8")
    (film / "02_senaryo" / "sinopsis.md").write_text("Hüsnü Usta akşam dükkânı kapatır.", encoding="utf-8")
    _yaz(film / "02_senaryo" / "hikaye.json", {"sinopsis": {
        "durum": "onayli", "ust_ozet": hikaye.ozet("Hüsnü Usta dükkânı kapatır."),
        "metin_ozet": hikaye.ozet("Hüsnü Usta akşam dükkânı kapatır."), "onay": {"not": "o", "zaman": "x", "kaynak": "yonetmen"}}})
    monkeypatch.setattr(hikaye._ortak, "film_yolu", lambda _f: film)
    monkeypatch.setattr(hikaye._yorumcu, "_model", lambda m=None: "test/model")
    monkeypatch.setattr(_senaryo._yorumcu, "_model", lambda m=None: "test/model")
    yanit = {"slugline": "İÇ. DÜKKÂN - AKŞAM", "mekan": "arka_sokak_dukkan", "saat": "aksam", "karakterler": [],
             "nesneler": [], "olay": "Hüsnü Usta tezgâhı toplar.", "replik": [], "ses": {"ortam": "", "muzik": "", "efekt": ""},
             "sure_sn": 4, "yeni_oneriler": [{"tur": "karakter", "ad": "Hüsnü Usta", "neden": "x"}], "form_transition": [],
             "deger_degisimi": {"giris": "a", "cikis": "b", "kutuplasma": "+ -> -"},
             "mizansen": {"alan_derinligi": "a", "isik_kontrasti": "b", "kompozisyon_notu": "c"},
             "blocking": {"ozne_hareketi": "a", "kamera_iliskisi": "b", "eksen_180": "c"},
             "chion_ses": {"diegetik": "a", "non_diegetik": "b", "akuzmatik": "c", "synchresis_ani": "d", "eklenen_deger": "e"}}

    def gonder(govde):
        return {"choices": [{"message": {"content": json.dumps(yanit, ensure_ascii=False)}}]}
    hikaye.k_senaryo(argparse.Namespace(film="f", sahne=None, not_="", yeniden=False, json=False, gecis=2), gonder=gonder)
    s = _senaryo.yukle(film)["sahneler"][0]
    assert s["karakterler"] == ["husnu_usta"] and s["yeni_oneriler"] == [] and s["kimlik_kilitli"] is True


# --- Duzeltme turu 1 ---
TEK = {"characters": {"deniz": {"tr": "Deniz"}, "kadin": {"tr": "Kadın"}, "umut": {}}}


def _bagli(metin, cont=TEK):
    return sb.metinde_gecen_karakterler({"id": "s01", "ozet": metin}, cont["characters"])


def test_tek_sozcuklu_ad_siradan_sozcuge_baglanmaz():
    assert _bagli("Deniz kenarında yürüyor.") == []                # cumle basi tek eslesme kanit degil
    assert _bagli("Yaşlı kadın sahilde deniz kenarında oturur.") == []
    assert _bagli("Kadın ağlıyor.") == []
    assert _bagli("Gelecek için umut var.") == []                    # tek sozcuklu kimlik duz eslesmez


def test_tek_sozcuklu_ad_cumle_icinde_buyuk_harfle_baglanir():
    assert _bagli("Hüsnü dükkânı açar, Deniz onu izler.") == ["deniz"]


def test_replik_sahibi_tek_sozcuklu_ad_kanittir():
    sahne = {"id": "s01", "ozet": "Rüzgâr eser.", "replik": [{"kim": "Deniz", "soz": "Geldim."}]}
    assert sb.metinde_gecen_karakterler(sahne, TEK["characters"]) == ["deniz"]


def test_karakter_bagla_yalniz_karakter_ekler_onizleme_ile_yazilan_ayni(tmp_path, capsys):
    sahneler = [{**SAHNELER[0], "mekan": "", "saat": "", "yeni_oneriler": [
        {"tur": "mekan", "ad": "arka sokak dükkânı", "neden": "x"}, {"tur": "saat", "ad": "evening", "neden": "x"},
        {"tur": "karakter", "ad": "Hüsnü Usta", "neden": "kayitli degil (gecis 1)"}]}]
    cont = {**CONT, "locations": {"arka_sokak_dukkan": {"tr": "arka sokak dükkân"}}}
    film = _film(tmp_path, sahneler)
    _yaz(film / "continuity.json", cont)
    hikaye.k_karakter_bagla(_ns(film))
    cikti = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    onizleme = cikti["oneri"]
    assert cikti["cozulen_oneri"] == {"s01": ["Hüsnü Usta"]}
    hikaye.k_karakter_bagla(_ns(film, yaz=True))
    veri = _oku(film / "02_senaryo" / "senaryo.json")
    s = veri["sahneler"][0]
    assert s["mekan"] == "" and s["saat"] == ""
    assert [y["tur"] for y in s["yeni_oneriler"]] == ["mekan", "saat"]          # karakter onerisi cozuldu, digerleri durur
    assert all(y["tur"] != "karakter" for y in veri["yeni_oneriler"])          # ust duzey toplama da temiz
    assert {s["id"]: s["karakterler"]} == onizleme


def test_karakter_bagla_bagli_karakterin_artik_onerisini_de_temizler(tmp_path, capsys):
    """Karakter zaten bagliyken kalan '+ Husnu Usta (kayitli degil)' onerisi de cozulen sayilir."""
    sahneler = [{**SAHNELER[0], "karakterler": ["husnu_usta"],
                 "yeni_oneriler": [{"tur": "karakter", "ad": "Hüsnü Usta'nın", "neden": "x"}]}]
    film = _film(tmp_path, sahneler)
    hikaye.k_karakter_bagla(_ns(film, yaz=True))
    cikti = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert cikti["oneri"] == {} and cikti["cozulen_oneri"] == {"s01": ["Hüsnü Usta'nın"]} and cikti["yazildi"] is True
    assert _oku(film / "02_senaryo" / "senaryo.json")["sahneler"][0]["yeni_oneriler"] == []


def test_cumle_basi_ad_baska_yerde_de_buyuk_harfle_geciyorsa_kanit():
    assert _bagli("Deniz kenarında yürür.") == []
    assert _bagli("Deniz kapıyı açar. Sonra Deniz gülümser.") == ["deniz"]
    assert _bagli("Deniz kapıyı açar. Deniz gülümser.") == ["deniz"]       # iki buyuk harfli gecis


def test_ad_alaninda_tek_sozcuklu_kimlik_eslesir():
    sahne = {"id": "s01", "ozet": "Deniz kenarında yürür.", "replik": [{"kim": "umut", "soz": "Merhaba."}]}
    assert sb.metinde_gecen_karakterler(sahne, TEK["characters"]) == ["umut"]
    sahne2 = {"id": "s01", "ozet": "Rüzgâr.", "serbest_beyan": {"karakterler": ["kadin"]}}
    assert sb.metinde_gecen_karakterler(sahne2, TEK["characters"]) == ["kadin"]


# --- Duzeltme turu 3: baslik her sozcugu buyuk harfle yazar, tek sozcuklu ad kaniti degildir ---
BASLIK = {"characters": {"umut": {"tr": "Umut"}, "deniz": {"tr": "Deniz"}, "husnu_usta": {"tr": "Hüsnü Usta"}}}


def test_baslik_buyuk_harfi_tek_sozcuklu_ad_kaniti_degil():
    assert sb.metinde_gecen_karakterler({"id": "s01", "baslik": "Son Bir Umut", "ozet": "Işık söner."},
                                        BASLIK["characters"]) == []
    assert sb.metinde_gecen_karakterler({"id": "s01", "baslik": "Deniz Kenarında", "ozet": "Deniz kenarında yürür."},
                                        BASLIK["characters"]) == []


def test_baslikta_cok_sozcuklu_ad_baglanir():
    assert sb.metinde_gecen_karakterler({"id": "s01", "baslik": "Hüsnü Usta Gidiyor", "ozet": "Kapı kapanır."},
                                        BASLIK["characters"]) == ["husnu_usta"]
