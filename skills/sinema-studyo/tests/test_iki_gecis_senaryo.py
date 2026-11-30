"""Faz 2 (P0) Iki Gecisli Senaryo -> Sureklilik omurga testleri.

Gecis 1 (serbest yapisal cikarim) -> oneri-terfi -> Gecis 2 (kimlik kilitleme) -> geri-al (rollback).
"""
import argparse
import json
import sys
import types
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _senaryo  # noqa: E402
import _sureklilik  # noqa: E402
import hikaye  # noqa: E402


def _hazir_film(tmp_path, monkeypatch):
    film = tmp_path / "kalyon_film"
    (film / "00_brief").mkdir(parents=True)
    (film / "02_senaryo").mkdir(parents=True)
    (film / "00_brief" / "anlatim.md").write_text(
        "Kalyon Halic limanindan ayrilir ve gece acik denizde firtinaya yakalanir.",
        encoding="utf-8",
    )
    (film / "02_senaryo" / "sinopsis.md").write_text(
        "Kalyon Halic limanindan ayrilip acik denizde firtina icinde yol alir.",
        encoding="utf-8",
    )
    (film / "continuity.json").write_text(
        json.dumps(
            {
                "locations": {"halic_limani": {"description": "17th-century Ottoman Golden Horn harbor"}},
                "characters": {"kaptan": {"description": "Ottoman sea captain", "tur": "insan"}},
                "objects": {"amat_kalyonu": {"description": "pitch-black Ottoman galleon", "tur": "tasit"}},
                "time_of_day": {"gece": {"description": "dark stormy night"}},
                "asset_states": {"amat_kalyonu": [{"sahne_no": 1, "durum": "temiz", "tarif_en": "dry hull"}]},
                "spatial_layouts": {"halic_limani": {"en_m": 40.0, "boy_m": 80.0, "eksen_180_deg": 0, "ogeler": [], "kamera_noktalari": []}},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    sin_metin = (film / "02_senaryo" / "sinopsis.md").read_text(encoding="utf-8")
    anl_metin = (film / "00_brief" / "anlatim.md").read_text(encoding="utf-8")
    (film / "02_senaryo" / "hikaye.json").write_text(
        json.dumps(
            {
                "sinopsis": {
                    "durum": "onayli",
                    "ust_ozet": hikaye.ozet(anl_metin),
                    "metin_ozet": hikaye.ozet(sin_metin),
                    "onay": {"not": "onay", "zaman": "2026-11-30T10:00:00", "kaynak": "yonetmen"},
                }
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    (film / "02_senaryo" / "senaryo.json").write_text(
        json.dumps(
            {
                "sahneler": [
                    {
                        "id": "s01",
                        "no": 1,
                        "baslik": "Acik Denizde Firtina",
                        "ozet": "Kalyon acik denizde dev dalgalarla savasir.",
                        "detay": False,
                        "planlar": [],
                        "yeni_oneriler": [],
                        "dramaturji_ek": {"paket_surum": "1.0", "alt_metin": "kaderle yuzlesme"},
                    }
                ]
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(hikaye._ortak, "film_yolu", lambda _f: film)
    monkeypatch.setattr(hikaye._yorumcu, "_model", lambda m=None: "test/model")
    monkeypatch.setattr(_senaryo._yorumcu, "_model", lambda m=None: "test/model")
    return film


def _sahte_gonder(yanit_dict):
    yakala = {}

    def g(govde):
        yakala.update(govde)
        return {"choices": [{"message": {"content": json.dumps(yanit_dict, ensure_ascii=False)}}]}

    g.yakala = yakala
    return g


def test_gecis1_semasi_kati_enum_kilidi_icermez():
    sema = _senaryo._sema_sahne_gecis1()
    props = sema["properties"]
    assert "enum" not in props["mekan"]
    assert "enum" not in props["saat"]
    assert "enum" not in props["karakterler"]["items"]
    assert "enum" not in props["nesneler"]["items"]
    for alan in ("serbest_beyan", "deger_degisimi", "mizansen", "blocking", "chion_ses"):
        assert alan in props


def test_gecis1_tek_mekanli_continuityde_acik_denizi_limana_zorlamaz(tmp_path, monkeypatch):
    film = _hazir_film(tmp_path, monkeypatch)
    ids, _ = _senaryo.kimlikler(film)
    assert ids["mekan"] == ["halic_limani"]

    gecis1_yanit = {
        "slugline": "DIS. ACIK DENIZ - FIRTINALI GECE",
        "mekan": "acik_deniz",
        "saat": "firtinali_gece",
        "karakterler": ["kaptan"],
        "nesneler": ["amat_kalyonu", "pusula"],
        "olay": "Kalyon acik denizde dev dalgalar arasinda yalpalar.",
        "replik": [{"kim": "kaptan", "soz": "Yelkenleri toplayin!"}],
        "ses": {"ortam": "firtina ruzgari ve dalga ugultusu", "muzik": "dusuk yayli gerilimi", "efekt": "halat gicirtisi"},
        "sure_sn": 18.0,
        "yeni_oneriler": [{"tur": "mekan", "ad": "acik_deniz", "neden": "sahne limandan cikti, acik denizde geciyor"}],
        "form_transition": [],
        "serbest_beyan": {
            "mekan": "acik_deniz",
            "saat": "firtinali_gece",
            "karakterler": ["kaptan"],
            "nesneler": ["amat_kalyonu", "pusula"],
        },
        "deger_degisimi": {"giris": "guvenli_liman", "cikis": "kacinilmaz_tehdit", "kutuplasma": "+ -> -"},
        "mizansen": {"alan_derinligi": "derin odak", "isik_kontrasti": "yuksek fener kontrasti", "kompozisyon_notu": "egik ufuk cizgisi"},
        "blocking": {"ozne_hareketi": "pruva soldan saga yarmakta", "kamera_iliskisi": "pruva hizasinda alcalan takip", "eksen_180": "sol_dan_saga"},
        "chion_ses": {
            "diegetik": "dalga carpmasi ve halat sesi",
            "non_diegetik": "derin yayli ostinato",
            "akuzmatik": "sis icinden gelen can sesi",
            "synchresis_ani": "dalga patlamasiyla ani kesme",
            "eklenen_deger": "gorunmeyen derinlik tehdidi",
        },
    }
    g = _sahte_gonder(gecis1_yanit)
    a = argparse.Namespace(film="f", sahne=None, not_="", yeniden=False, json=False, gecis=1)
    hikaye.k_senaryo(a, gonder=g)

    assert g.yakala["response_format"]["json_schema"]["name"] == "sahne_gecis1"
    sen = _senaryo.yukle(film)
    assert sen["schema_version"] == "2.0"
    assert sen["son_gecis"] == 1
    s1 = sen["sahneler"][0]
    assert s1["mekan"] == ""
    assert s1["mekan"] != "halic_limani"
    assert s1["kimlik_kilitli"] is False
    assert s1["serbest_beyan"]["mekan"] == "acik_deniz"
    assert s1["serbest_beyan"]["saat"] == "firtinali_gece"
    assert "pusula" in s1["serbest_beyan"]["nesneler"]
    assert s1["deger_degisimi"]["kutuplasma"] == "+ -> -"
    assert s1["mizansen"]["alan_derinligi"] == "derin odak"
    assert s1["blocking"]["eksen_180"] == "sol_dan_saga"
    assert s1["chion_ses"]["akuzmatik"] == "sis icinden gelen can sesi"
    assert s1["dramaturji_ek"]["alt_metin"] == "kaderle yuzlesme"

    oneriler_ad = {(y["tur"], y["ad"]) for y in s1["yeni_oneriler"]}
    assert ("mekan", "acik_deniz") in oneriler_ad
    assert ("saat", "firtinali_gece") in oneriler_ad
    assert ("nesne", "pusula") in oneriler_ad
    # Ayni mekan iki kez tekrar edilmemeli
    assert sum(1 for y in s1["yeni_oneriler"] if y["tur"] == "mekan" and y["ad"] == "acik_deniz") == 1
    # senaryo.json.v1.bak yedegi alinmis olmali
    assert list((film / "02_senaryo").glob("senaryo.json.*.v1.bak"))


def test_oneri_terfi_gecis2_kilidi_ve_geri_al(tmp_path, monkeypatch):
    film = _hazir_film(tmp_path, monkeypatch)

    # 1) Gecis 1 calistir
    gecis1_yanit = {
        "slugline": "DIS. ACIK DENIZ - GECE",
        "mekan": "Açık Deniz",
        "saat": "gece",
        "karakterler": ["kaptan"],
        "nesneler": ["amat_kalyonu"],
        "olay": "Kalyon acik denizde ilerler.",
        "replik": [],
        "ses": {"ortam": "dalga", "muzik": "gerilim", "efekt": "ruzgar"},
        "sure_sn": 12.0,
        "yeni_oneriler": [{"tur": "mekan", "ad": "Açık Deniz", "neden": "yeni mekan"}],
        "form_transition": [],
        "serbest_beyan": {"mekan": "Açık Deniz", "saat": "gece", "karakterler": ["kaptan"], "nesneler": ["amat_kalyonu"]},
        "deger_degisimi": {"giris": "sakin", "cikis": "tehlike", "kutuplasma": "+ -> -"},
        "mizansen": {"alan_derinligi": "derin", "isik_kontrasti": "yuksek", "kompozisyon_notu": "genis"},
        "blocking": {"ozne_hareketi": "ileri", "kamera_iliskisi": "takip", "eksen_180": "L2R"},
        "chion_ses": {"diegetik": "dalga", "non_diegetik": "yayli", "akuzmatik": "can", "synchresis_ani": "yildirim", "eklenen_deger": "korku"},
    }
    hikaye.k_senaryo(
        argparse.Namespace(film="f", sahne=None, not_="", yeniden=False, json=False, gecis=1),
        gonder=_sahte_gonder(gecis1_yanit),
    )

    # 2) Dry-run oneri-terfi dosyaya yazmamali
    dry = _sureklilik.onerileri_terfi_et(film, yaz=False)
    assert any(e["grup"] == "locations" and e["id"] == "acik_deniz" for e in dry["eklenen"])
    assert dry["yazildi"] is False
    assert dry["yedek"] == ""
    assert not list(film.glob("continuity.json.*.v1.bak"))

    # 3) Gercek terfi (yaz=True): acik_deniz continuity.json'a eklenir, v1.bak alinir, asset_states & spatial_layouts korunur
    terfi = _sureklilik.onerileri_terfi_et(film, yaz=True)
    assert terfi["yazildi"] is True
    assert any(e["grup"] == "locations" and e["id"] == "acik_deniz" for e in terfi["eklenen"])
    assert any(a["id"] == "kaptan" for a in terfi["atlanan"])
    assert list(film.glob("continuity.json.*.v1.bak"))
    assert terfi["yedek"].endswith(".v1.bak")

    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    assert "acik_deniz" in cont["locations"]
    assert "halic_limani" in cont["locations"]
    assert cont["asset_states"]["amat_kalyonu"][0]["durum"] == "temiz"
    assert cont["spatial_layouts"]["halic_limani"]["en_m"] == 40.0

    # 4) Gecis 2: artik acik_deniz continuity.json icinde -> sahne kimlik_kilitli=True olur
    gecis2_yanit = {
        **gecis1_yanit,
        "mekan": "acik_deniz",
        "yeni_oneriler": [],
    }
    g2 = _sahte_gonder(gecis2_yanit)
    hikaye.k_senaryo(
        argparse.Namespace(film="f", sahne=None, not_="", yeniden=False, json=False, gecis=2),
        gonder=g2,
    )
    assert "acik_deniz" in g2.yakala["response_format"]["json_schema"]["schema"]["properties"]["mekan"]["enum"]
    sen2 = _senaryo.yukle(film)
    s1_kilitli = sen2["sahneler"][0]
    assert s1_kilitli["mekan"] == "acik_deniz"
    assert s1_kilitli["kimlik_kilitli"] is True
    assert s1_kilitli["yeni_oneriler"] == []
    assert s1_kilitli["dramaturji_ek"]["alt_metin"] == "kaderle yuzlesme"
    assert _senaryo.baglanti(film)["eksik_kayit"] == []

    # 5) geri_al: hem senaryo hem continuity v1.bak'tan geri yuklenebilir
    res_c = _senaryo.geri_al(film, hedef="continuity")
    assert res_c["geri_yuklendi"] is True
    cont_geri = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    assert "acik_deniz" not in cont_geri["locations"]
    assert "halic_limani" in cont_geri["locations"]

    res_s = _senaryo.geri_al(film, hedef="senaryo")
    assert res_s["geri_yuklendi"] is True
    sen_geri = _senaryo.yukle(film)
    assert sen_geri["sahneler"][0]["kimlik_kilitli"] is False


def test_hikaye_cli_alt_komutlari_oneri_terfi_geri_al_ve_lining(tmp_path, monkeypatch, capsys):
    film = _hazir_film(tmp_path, monkeypatch)
    # Senaryoya kayitsiz mekan ekleyelim
    sen = _senaryo.yukle(film)
    sen["sahneler"][0]["serbest_beyan"] = {"mekan": "Karanlik Magara", "saat": "gece", "karakterler": [], "nesneler": []}
    _senaryo.kaydet(film, sen)

    hikaye.main(["oneri-terfi", "f", "--id", "karanlik_magara", "--yaz", "--json"])
    out = json.loads(capsys.readouterr().out)
    assert out["yazildi"] is True
    assert [e["id"] for e in out["eklenen"]] == ["karanlik_magara"]

    hikaye.main(["geri-al", "f", "--hedef", "continuity", "--json"])
    out_geri = json.loads(capsys.readouterr().out)
    assert out_geri["geri_yuklendi"] is True
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    assert "karanlik_magara" not in cont["locations"]

    # Lazy-import _lining testi
    sahte_lining = types.ModuleType("_lining")
    _veri = {
        "sahneler": [{"sahne_id": "s01", "beatler": [{"beat_id": "b1", "tur": "aksiyon", "planlar": ["sc01_sh01"], "ortulu": True}], "eksik_beat_sayisi": 0}],
    }
    sahte_lining.lining_hesapla = lambda f: _veri
    sahte_lining.lining_yaz = lambda f: (Path(f) / "coverage_map.json", {**_veri, "yazildi": True})
    monkeypatch.setitem(sys.modules, "_lining", sahte_lining)
    hikaye.main(["lining", "f", "--yaz", "--json"])
    out_lin = json.loads(capsys.readouterr().out)
    assert out_lin["yazildi"] is True
    assert out_lin["sahneler"][0]["eksik_beat_sayisi"] == 0


def test_yedekle_v1_zaman_damgali_ve_geri_al_en_yeni(tmp_path):
    hedef = tmp_path / "continuity.json"
    hedef.write_text('{"s": 1}', encoding="utf-8")
    y1 = _senaryo.yedekle_v1(hedef)
    hedef.write_text('{"s": 2}', encoding="utf-8")
    y2 = _senaryo.yedekle_v1(hedef)
    assert y1 != y2 and y1.exists() and y2.exists()
    assert json.loads(y1.read_text(encoding="utf-8")) == {"s": 1}
    hedef.write_text('{"s": 3}', encoding="utf-8")
    _senaryo.geri_al(tmp_path, hedef="continuity")
    assert json.loads(hedef.read_text(encoding="utf-8")) == {"s": 2}
