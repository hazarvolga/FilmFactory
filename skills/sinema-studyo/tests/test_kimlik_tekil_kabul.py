"""Kimlik kabulunde tekillestirme (arka-sokak, 05.12.2026): taslak, oneri terfisi ve sureklilik --yaz ayni varligi
ikinci kez kaydetmez, plan kimligini kimlik saymaz; mevcut bozuk kayitlar otomatik birlestirilmez."""
import json
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _sureklilik as su  # noqa: E402


def _yaz(p, v):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(v, ensure_ascii=False), encoding="utf-8")


def _oku(p):
    return json.loads(p.read_text(encoding="utf-8"))


def _film(tmp_path, cont, sahneler):
    film = tmp_path / "arka"
    _yaz(film / "continuity.json", cont)
    _yaz(film / "02_senaryo" / "senaryo.json", {"son_gecis": 1, "sahneler": sahneler})
    return film


def test_taslak_plan_kimligini_nesne_olarak_almaz():
    ham = {"characters": [], "time_of_day": [],
           "locations": [{"id": "shop", "tarif": "small clock repair shop interior", "tr": "dükkân"}],
           "objects": [{"id": "sc01_sh01", "tarif": "small shop interior walls covered in clocks", "tr": "dükkân"},
                       {"id": "brass_clock", "tarif": "heavy brass desk clock", "tr": "pirinç saat", "tur": "diger"}]}
    sonuc = su.temizle(ham, "Amac: test", {"sc01_sh01"})
    assert set(sonuc["oneri"]["objects"]) == {"brass_clock"}
    assert any("sc01_sh01" in u for u in sonuc["uyarilar"])


def test_terfi_ek_farki_ve_saat_esini_yeni_kayit_acmaz(tmp_path):
    cont = {"objects": {"pirinc_masa_saat": {"description": "brass desk clock", "tr": "kalın gövde", "kaynak": "otomatik"}},
            "time_of_day": {"evening": {"description": "warm lamp light", "tr": "sıcak lamba"}},
            "characters": {"husnu_usta": {"description": "old man", "tr": "Hüsnü Usta"}}}
    sahne = {"id": "s01", "no": 1, "yeni_oneriler": [
        {"tur": "nesne", "ad": "pirinç masa saati", "neden": "kayitli degil (gecis 1)"},
        {"tur": "saat", "ad": "Akşam", "neden": "kayitli degil (gecis 1)"},
        {"tur": "karakter", "ad": "Hüsnü Usta'nın", "neden": "kayitli degil (gecis 1)"},
        {"tur": "nesne", "ad": "sc01_sh02", "neden": "kayitli degil (gecis 1)"},
        {"tur": "nesne", "ad": "anahtarlık", "neden": "kayitli degil (gecis 1)"}],
        "serbest_beyan": {"mekan": "", "saat": "", "karakterler": [], "nesneler": []}}
    film = _film(tmp_path, cont, [sahne])
    sonuc = su.onerileri_terfi_et(film, yaz=True)
    yeni = _oku(film / "continuity.json")
    assert set(yeni["objects"]) == {"pirinc_masa_saat", "anahtarlik"}
    assert set(yeni["time_of_day"]) == {"evening"}
    assert set(yeni["characters"]) == {"husnu_usta"}
    esler = {(a["id"], a.get("kayitli")) for a in sonuc["atlanan"]}
    assert ("pirinc_masa_saati", "pirinc_masa_saat") in esler
    assert ("aksam", "evening") in esler


def test_terfi_ayni_turda_iki_yazimi_tek_kayit_yapar(tmp_path):
    sahneler = [{"id": "s01", "no": 1, "yeni_oneriler": [{"tur": "mekan", "ad": "Kadıköy'deki küçük dükkân"}]},
                {"id": "s02", "no": 2, "yeni_oneriler": [{"tur": "mekan", "ad": "Kadıköy'deki küçük dükkânın"}]}]
    film = _film(tmp_path, {}, sahneler)
    su.onerileri_terfi_et(film, yaz=True)
    assert set(_oku(film / "continuity.json")["locations"]) == {"kadikoy_deki_kucuk_dukkan"}


def test_sureklilik_yaz_ayni_adi_ve_plan_kimligini_eklemez(tmp_path):
    film = _film(tmp_path, {"time_of_day": {"aksam": {"description": "Akşam", "tr": "Akşam", "kaynak": "senaryo_terfi"}},
                            "objects": {"saatler": {"description": "Saatler", "tr": "Saatler"}}}, [])
    oneri = {"characters": {}, "locations": {}, "time_of_day": {"evening": "warm amber lamp glow, deepening twilight"},
             "objects": {"saat": "wall clocks, many faces", "sc02_sh01": "shop interior"}}
    eklenen, es = su.yaz_ayrintili(film, oneri, kaynak="otomatik")
    yeni = _oku(film / "continuity.json")
    assert set(yeni["time_of_day"]) == {"aksam"}
    assert set(yeni["objects"]) == {"saatler"}
    assert ("time_of_day", "evening", "aksam") in es
    assert eklenen == []


def test_mevcut_kopyalar_otomatik_birlestirilmez(tmp_path):
    cont = {"time_of_day": {"aksam": {"tr": "Akşam"}, "evening": {"tr": "lamba"}}}
    film = _film(tmp_path, cont, [])
    su.yaz_ayrintili(film, {"characters": {}, "locations": {}, "objects": {}, "time_of_day": {}}, kaynak="otomatik")
    assert set(_oku(film / "continuity.json")["time_of_day"]) == {"aksam", "evening"}


def test_kayitlilari_ayikla_taslaktan_kopyalari_cikarir():
    cont = {"time_of_day": {"aksam": {"tr": "Akşam"}}, "objects": {"pirinc_masa_saat": {"tr": "kalın gövde"}}}
    oneri = {"characters": {}, "locations": {}, "objects": {"pirinc_masa_saati": "brass clock", "pirinc_masa_saat": "brass"},
             "time_of_day": {"evening": "lamp"}, "tr_etiketler": {"time_of_day": {"evening": "Akşam"}}}
    yeni, uyarilar = su.kayitlilari_ayikla(oneri, cont)
    assert set(yeni["objects"]) == {"pirinc_masa_saat"}       # birebir ayni kimlik kalir (on yuz zaten atlar)
    assert yeni["time_of_day"] == {}
    assert len(uyarilar) == 2
    assert oneri["time_of_day"] == {"evening": "lamp"}          # girdi degismez
