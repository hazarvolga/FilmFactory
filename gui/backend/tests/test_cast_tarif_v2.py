"""Tarif Motoru v2 (karakter dalgasi) backend entegrasyon testleri:
- POST /cast/translate (mode='tr2en', kind='karakter'): 13 alan yapilandirma, baglam, ayiklanan, onerilen_alanlar, oz-denetim + 1 tekrar + 422
- POST /cast/translate diger modlar/turler: mevcut {"text": ...} sozlesmesi
- cast_ai en2tr deyimsel ceviri + BYOK (hikaye_modeli / hikaye_sohbet / hikaye_bosalt)
- POST /continuity/suggest (characters): oz-denetim, neden donusu, unload_model
- PUT /continuity & editors/brief.py: tur kabul/koruma + alanlar/alanlar_tr/onerilen_alanlar kaliciligi + eski 7-alanli geriye uyum.
Sifir GPU / MLX / canli LLM cagrisi; yalniz tmp_path / throwaway test koku."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from gui.backend import cast_ai, guards
from gui.backend.app import app
from gui.backend.editors import save_continuity
from gui.backend.routes import cast
from gui.backend.tests.film_root import LEGACY_FILM, ROOT

client = TestClient(app)
FILM = ROOT / LEGACY_FILM
CONT = FILM / "continuity.json"


def _ham_yapilandir(**degisen):
    baz = {
        "tur": "insan",
        "yas": "aged man in his late fifties",
        "yas_tr": "ellilerinin sonunda yaşlı adam",
        "yapi": "tall gaunt frame, slightly stooped shoulders",
        "yapi_tr": "uzun zayıf yapı, hafif kambur omuzlar",
        "yuz": "hollow-cheeked pale angular face, deep frown lines, haunted stare",
        "yuz_tr": "çökmüş solgun köşeli yüz, derin alın çizgileri, huzursuz bakış",
        "goz": "dark sunken irises, heavy shadowed lower lids, untamed brows",
        "goz_tr": "çukurda koyu irisler, gölgeli göz altları, gür dağınık kaşlar",
        "sac": "tangled shoulder-length grey hair and ragged full beard",
        "sac_tr": "omuz hizasında dolaşık kır saç ve dağınık uzun sakal",
        "ten": "ashen weather-chapped skin, coarse pores, faint grime",
        "ten_tr": "kül rengi rüzgârdan yıpranmış ten, belirgin gözenekler",
        "kiyafet": "tattered dark charcoal wool aba cloak over coarse unbleached linen shirt",
        "kiyafet_tr": "kaba ham keten gömlek üzerine yırtık koyu yün aba",
        "ayakkabi": "bare calloused feet with cracked dust-stained heels",
        "ayakkabi_tr": "çatlak topuklu çıplak nasırlı ayaklar",
        "eller": "bony scarred carpenter hands with wood-stained nails",
        "eller_tr": "yara izli kemikli marangoz elleri, koyu lekeli tırnaklar",
        "tasinan": "none",
        "tasinan_tr": "yok",
        "palet": "charcoal wool, ash grey, raw linen, weathered skin",
        "palet_tr": "kömür yünü, kül grisi, ham keten, solgun ten",
        "ayirt": "frayed cloak hem and carved oak chip pendant on hemp cord",
        "ayirt_tr": "yırtık aba eteği ve kenevir ipte yontulmuş meşe parçası",
        "onerilen_alanlar": ["goz", "ayakkabi", "eller", "palet", "ayirt"],
        "ayiklanan": ["Islak Arnavut kaldırımlarda"],
    }
    return {**baz, **degisen}


def _sahte_yanit(veri: dict) -> dict:
    return {"choices": [{"message": {"content": json.dumps(veri, ensure_ascii=False)}}]}


@pytest.fixture(autouse=True)
def _temiz_film(monkeypatch):
    onceki = CONT.read_text(encoding="utf-8") if CONT.exists() else None
    dna_yol = FILM / "01_bible" / "look_dna.json"
    onceki_dna = dna_yol.read_text(encoding="utf-8") if dna_yol.exists() else None
    sen_yol = FILM / "02_senaryo" / "senaryo.json"
    onceki_sen = sen_yol.read_text(encoding="utf-8") if sen_yol.exists() else None
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
    monkeypatch.setattr(cast, "unload_model", lambda: None)
    yield
    if onceki is None:
        CONT.unlink(missing_ok=True)
    else:
        CONT.write_text(onceki, encoding="utf-8")
    if onceki_dna is None:
        dna_yol.unlink(missing_ok=True)
    else:
        dna_yol.write_text(onceki_dna, encoding="utf-8")
    if onceki_sen is None:
        sen_yol.unlink(missing_ok=True)
    else:
        sen_yol.write_text(onceki_sen, encoding="utf-8")


def test_post_translate_tr2en_karakter_yapilandirma_baglam_ve_ayiklanan(monkeypatch):
    CONT.write_text(json.dumps({
        "donem": "17th Century Ottoman Istanbul",
        "characters": {
            "deli_marangoz": {"description": "aged woodworker", "tr": "Deli Marangoz"},
            "suleyman_reis": {"description": "sturdy ottoman captain in black coat", "tr": "Süleyman Reis"},
        },
        "locations": {"galata_gece": {"description": "wet cobblestone alley in Galata", "tr": "Galata Kulesi"}},
    }), encoding="utf-8")
    (FILM / "01_bible").mkdir(parents=True, exist_ok=True)
    (FILM / "01_bible" / "look_dna.json").write_text(json.dumps({"yasakli_terimler": ["neon glow", "arri"]}), encoding="utf-8")
    (FILM / "02_senaryo").mkdir(parents=True, exist_ok=True)
    (FILM / "02_senaryo" / "senaryo.json").write_text(json.dumps({"sahneler": [
        {"id": "s02", "mekan": "galata_gece", "saat": "gece", "karakterler": ["deli_marangoz"], "olay": "Marangoz sisli sokakta bekler."},
    ]}), encoding="utf-8")

    yakalanan = []

    def sahte_sohbet(govde):
        yakalanan.append(govde)
        return _sahte_yanit(_ham_yapilandir())

    monkeypatch.setattr(cast_ai._yorumcu, "hikaye_sohbet", sahte_sohbet)

    r = client.post(
        f"/api/projects/{LEGACY_FILM}/cast/translate",
        json={
            "text": "Islak Arnavut kaldırımlarda uzun boylu, sakallı, yaşlı adam, yırtık yün aba, yüzü çökmüş ve hayalet gibi.",
            "mode": "tr2en",
            "kind": "karakter",
            "item_id": "deli_marangoz",
        },
    )
    assert r.status_code == 200, r.text
    d = r.json()
    assert set(d) == {"text", "desc_tr", "tur", "alanlar", "alanlar_tr", "onerilen_alanlar", "ayiklanan"}
    assert d["tur"] == "insan"
    assert 45 <= len(d["text"].split()) <= 90
    assert d["ayiklanan"] == ["Islak Arnavut kaldırımlarda"]
    assert d["onerilen_alanlar"] == ["goz", "ayakkabi", "eller", "palet", "ayirt"]
    assert "cobblestone" not in d["text"].lower() and "ghost-like" not in d["text"].lower()
    # Salt-okunur baglam ve altin ornek few-shot modele ulasti
    sistem_mesaj = yakalanan[0]["messages"][0]["content"]
    kullanici_mesaj = yakalanan[0]["messages"][-1]["content"]
    assert "Arnavut kaldırımı" in sistem_mesaj and "hayalet gibi" in sistem_mesaj
    assert "17th Century Ottoman Istanbul" in kullanici_mesaj
    assert "neon glow" in kullanici_mesaj
    assert "galata_gece" in kullanici_mesaj and "suleyman_reis" in kullanici_mesaj
    assert "Marangoz sisli sokakta bekler" in kullanici_mesaj
    # Few-shot ornek mesaji mevcut
    assert len(yakalanan[0]["messages"]) == 4


def test_post_translate_gecersiz_item_id_422_ve_diger_modlar_korunur(monkeypatch):
    for kotu in ("../etc", "BuyukHarf", "a" * 41, "bosluk var"):
        r = client.post(
            f"/api/projects/{LEGACY_FILM}/cast/translate",
            json={"text": "yaşlı adam", "mode": "tr2en", "kind": "karakter", "item_id": kotu},
        )
        assert r.status_code == 422

    # mode != tr2en veya kind != karakter mevcut {"text": ...} sozlesmesini korur
    monkeypatch.setattr(
        cast_ai._yorumcu, "hikaye_sohbet",
        lambda govde: _sahte_yanit({"text": "Make the cloak darker"}),
    )
    r_note = client.post(
        f"/api/projects/{LEGACY_FILM}/cast/translate",
        json={"text": "aba daha koyu olsun", "mode": "note2en", "kind": "karakter"},
    )
    assert r_note.status_code == 200 and r_note.json() == {"text": "Make the cloak darker"}

    r_mekan = client.post(
        f"/api/projects/{LEGACY_FILM}/cast/translate",
        json={"text": "taş avlu", "mode": "tr2en", "kind": "mekan"},
    )
    assert r_mekan.status_code == 200 and list(r_mekan.json()) == ["text"]


def test_structure_character_oz_denetim_bir_tekrar_sonra_duzelir_ve_cift_hata_422(tmp_path):
    film = tmp_path / "film"
    film.mkdir()
    (film / "continuity.json").write_text(json.dumps({"donem": "17th Century Ottoman"}), encoding="utf-8")

    bozuk = _ham_yapilandir(kiyafet="blue jeans with metal zipper and nylon jacket")
    duzgun = _ham_yapilandir()

    # 1. deneme duser, 2. deneme duzelir -> 200
    cagrilar = []
    kuyruk = iter([bozuk, duzgun])

    def gonder_duzelir(govde):
        cagrilar.append(govde)
        return _sahte_yanit(next(kuyruk))

    res = cast_ai.structure_character("yaşlı marangoz", film_dir=film, gonder=gonder_duzelir)
    assert len(cagrilar) == 2
    assert "Self-check failed" in cagrilar[1]["messages"][-1]["content"]
    assert "jeans" in cagrilar[1]["messages"][-1]["content"]
    assert res["tur"] == "insan"

    # 2. deneme de duserse HTTP 422 + acik Turkce detail, disk degismez
    onceki_bayt = (film / "continuity.json").read_bytes()
    cagrilar2 = []

    def gonder_bozuk(govde):
        cagrilar2.append(govde)
        return _sahte_yanit(bozuk)

    with pytest.raises(HTTPException) as exc_info:
        cast_ai.structure_character("yaşlı marangoz", film_dir=film, gonder=gonder_bozuk)
    assert exc_info.value.status_code == 422
    assert "modern" in exc_info.value.detail.lower()
    assert len(cagrilar2) == 2
    assert (film / "continuity.json").read_bytes() == onceki_bayt


def test_en2tr_deyimsel_ceviri_kurali_ve_byok_hikaye_hatti(tmp_path, monkeypatch):
    assert "waxed mustache" in cast_ai.SISTEM["en2tr"]
    assert "uçları balmumuyla kıvrılmış bıyık" in cast_ai.SISTEM["en2tr"]
    assert "balmumu kokulu bıyık" in cast_ai.SISTEM["en2tr"]

    gorulen = []

    def sahte(govde):
        gorulen.append(govde)
        return _sahte_yanit({"text": "uçları balmumuyla kıvrılmış bıyık"})

    tr = cast_ai.translate("thick, waxed mustache", "en2tr", "karakter", gonder=sahte)
    assert tr == "uçları balmumuyla kıvrılmış bıyık" and "kokulu" not in tr
    assert "waxed mustache" in gorulen[0]["messages"][0]["content"]

    # BYOK seciliyken hikaye_modeli / hikaye_sohbet / hikaye_bosalt kullanilir ve MLX-Serve'e dokunulmaz
    cfg = tmp_path / "config.json"
    cfg.write_text(json.dumps({"niyet_modeli": "yerel/gemma", "hikaye_modeli": "openai_uyumlu"}), encoding="utf-8")
    monkeypatch.setenv("SINEMA_CONFIG", str(cfg))
    monkeypatch.setenv("FF_PROMPT_BASE_URL", "https://ornek.invalid/v1")
    monkeypatch.setenv("FF_PROMPT_API_KEY", "super-gizli-byok-key")
    monkeypatch.setenv("FF_PROMPT_MODEL", "bulut/hikaye-v2")

    byok_cagrilar = []
    gercek_sohbet = cast_ai._yorumcu.hikaye_sohbet
    monkeypatch.setattr(
        cast_ai._yorumcu, "hikaye_sohbet",
        lambda govde: byok_cagrilar.append(govde) or _sahte_yanit({"text": "uçları balmumuyla kıvrılmış bıyık"}),
    )
    monkeypatch.setattr(cast_ai._yorumcu, "_post", lambda *a, **k: pytest.fail("BYOK seciliyken MLX _post cagrilmamali"))
    monkeypatch.setattr(cast_ai._yorumcu, "bosalt", lambda *a, **k: pytest.fail("BYOK seciliyken MLX bosalt cagrilmamali"))

    out = cast_ai.translate("waxed mustache", "en2tr", "karakter")
    assert out == "uçları balmumuyla kıvrılmış bıyık"
    assert byok_cagrilar[0]["model"] == "bulut/hikaye-v2"
    cast_ai.unload_model()  # hikaye_bosalt BYOK'ta MLX bosalt'a dokunmaz

    # Gecersiz BYOK URL -> 422 ve API anahtari sizmaz
    monkeypatch.setenv("FF_PROMPT_BASE_URL", "ftp://ornek.invalid/v1")
    monkeypatch.setattr(cast_ai._yorumcu, "hikaye_sohbet", gercek_sohbet)
    with pytest.raises(HTTPException) as exc_url:
        cast_ai.structure_character("yaşlı kaptan")
    assert exc_url.value.status_code == 422
    assert "super-gizli-byok-key" not in exc_url.value.detail


def test_post_continuity_suggest_karakter_elenince_neden_doner_ve_unload_cagirir(monkeypatch):
    CONT.write_text(json.dumps({
        "donem": "17th Century Ottoman",
        "characters": {"kaptan": {"description": "aged captain", "tr": "Kaptan", "tur": "insan"}},
    }), encoding="utf-8")
    bosaltildi = []
    monkeypatch.setattr(cast, "unload_model", lambda: bosaltildi.append(1))
    bozuk = {"title_tr": "Kötü öneri", **{k: v for k, v in _ham_yapilandir(kiyafet="blue jeans and sneakers").items()
                                         if k not in ("onerilen_alanlar", "ayiklanan")}}
    monkeypatch.setattr(cast, "_llm_cagri", lambda *a: [bozuk])

    r = client.post(
        f"/api/projects/{LEGACY_FILM}/continuity/suggest",
        json={"group": "characters", "item_id": "kaptan", "current_text": ""},
    )
    assert r.status_code == 200
    d = r.json()
    assert d["ok"] is True and d["suggestions"] == [] and "modern" in d.get("neden", "").lower()
    assert bosaltildi == [1]

    # Gecerli oneride neden anahtari donmez ve 13 alan tasinir
    gecerli = {"title_tr": "Osmanlı kaptanı", **{k: v for k, v in _ham_yapilandir().items()
                                                 if k not in ("onerilen_alanlar", "ayiklanan")}}
    monkeypatch.setattr(cast, "_llm_cagri", lambda *a: [gecerli])
    r2 = client.post(
        f"/api/projects/{LEGACY_FILM}/continuity/suggest",
        json={"group": "characters", "item_id": "kaptan", "current_text": ""},
    )
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["ok"] is True and "neden" not in d2 and len(d2["suggestions"]) == 1
    assert d2["suggestions"][0]["tur"] == "insan"
    assert "goz" in d2["suggestions"][0]["alanlar"] and d2["suggestions"][0]["ayiklanan"] == []


def test_save_continuity_karakter_turu_kabul_koruma_alanlar_kalici_ve_eski_kayit_uyumu():
    CONT.write_text(json.dumps({
        "characters": {
            "kaptan": {
                "description": "old captain",
                "tur": "insan",
                "ref": "01_bible/referans/karakter/kaptan__kart__s42.png",
                "kaynak": "yonetmen",
            },
            "eski_7": {
                "description": "legacy seven-field card",
                "alanlar": {
                    "yas": "man in his 40s", "yapi": "lean", "yuz": "angular face",
                    "sac": "dark hair", "kiyafet": "wool coat", "ifade": "calm", "ayirt": "scar",
                },
            },
            "duz_metin": "legacy plain string character",
        }
    }), encoding="utf-8")

    # 1. Bayat/gecersiz/eksik tur gonderilirse diskteki tur ve ref korunur
    save_continuity(LEGACY_FILM, {
        "characters": {
            "kaptan": {"description": "old captain edited", "tur": ""},
            "eski_7": {"description": "legacy seven-field card"},
            "duz_metin": "legacy plain string character",
        }
    })
    disk1 = json.loads(CONT.read_text(encoding="utf-8"))
    assert disk1["characters"]["kaptan"]["tur"] == "insan"
    assert disk1["characters"]["kaptan"]["ref"] == "01_bible/referans/karakter/kaptan__kart__s42.png"

    # 2. Gecerli tur + 12 alan + alanlar_tr + onerilen_alanlar kalici yazilir, ref korunur
    save_continuity(LEGACY_FILM, {
        "characters": {
            "kaptan": {
                "description": "updated captain",
                "tr": "Güncel kaptan",
                "tur": "yaratik",
                "alanlar": {"yas": "ancient sea spirit", "goz": "pale silver irises"},
                "alanlar_tr": {"yas": "kadim deniz varlığı", "goz": "solgun gümüş irisler"},
                "onerilen_alanlar": ["goz"],
            },
            "eski_7": {
                "description": "legacy seven-field card",
                "alanlar": {
                    "yas": "man in his 40s", "yapi": "lean", "yuz": "angular face",
                    "sac": "dark hair", "kiyafet": "wool coat", "ifade": "calm", "ayirt": "scar",
                },
            },
            "duz_metin": "legacy plain string character",
        }
    })
    disk2 = json.loads(CONT.read_text(encoding="utf-8"))
    assert disk2["characters"]["kaptan"]["tur"] == "yaratik"
    assert disk2["characters"]["kaptan"]["alanlar"]["goz"] == "pale silver irises"
    assert disk2["characters"]["kaptan"]["alanlar_tr"]["goz"] == "solgun gümüş irisler"
    assert disk2["characters"]["kaptan"]["onerilen_alanlar"] == ["goz"]
    assert disk2["characters"]["kaptan"]["ref"] == "01_bible/referans/karakter/kaptan__kart__s42.png"

    # 3. GET /cast hem yeni 12-alanli hem eski 7-alanli hem string kaydi hatasiz okur
    r_cast = client.get(f"/api/projects/{LEGACY_FILM}/cast")
    assert r_cast.status_code == 200
    by_id = {c["id"]: c for c in r_cast.json()["characters"]}
    assert by_id["kaptan"]["tur"] == "yaratik" and by_id["kaptan"]["alanlar"]["goz"] == "pale silver irises"
    assert "calm" in by_id["eski_7"]["alanlar"]["yuz"] and "ifade" not in by_id["eski_7"]["alanlar"]
    assert by_id["duz_metin"]["alanlar"] == {} and by_id["duz_metin"]["description"] == "legacy plain string character"
