"""PAKET SK-7 (SK-7a tarif duzelt + SK-7b TR/EN oneri tekillestirme) TDD testleri.

Tum testler tmp_path ve mock LLM (`gonder`) ile calisir; canli Filmler/, GPU, FLUX, H3
veya canli MLX-Serve cagrisi yoktur.
"""
from __future__ import annotations

import base64
import json
import subprocess
import sys
import urllib.error
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _adim_durumu as ad  # noqa: E402
import _kimlik_eslestir as ke  # noqa: E402
import _plan_bagla as pb  # noqa: E402
import _sureklilik as su  # noqa: E402

_TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aRX0AAAAASUVORK5CYII="
)

OSMANLI_BRIEF = (
    "# Brief: Tarihi Kalyon Fragmani\n"
    "- Tür: Fragman\n"
    "- Amaç: 1670 Osmanlı İstanbul denizcilik gerilim filmi fragmanı\n"
    "- Süre hedefi: 1 dk\n"
    "- Platform ve en-boy oranı: Sinema 21:9\n"
    "- Gösterim bölgesi (ülkeler, ISO kodu): TR\n"
    "- Ton / duygu: Karanlık, gerilim dolu ağır atmosfer\n"
    "- GPU bütçesi: 4 saat\n"
)

OSMANLI_ANLATIM = (
    "1. sc01_sh01 · 1670 Galata ve Haliç Dolunayı: Gümüş dolunay altında Galata Kulesi ve Osmanlı silüeti.\n"
    "2. sc01_sh02 · Deli Marangoz'un Gece Yürüyüşü: Islak Galata taş sokaklarında yalınayak, yırtık kara abasıyla Deli Marangoz.\n"
    "3. sc01_sh04 · Kırbaç Süleyman Reis'in Gemiye Binişi: Süleyman Reis kararlı adımlarla karanlık güverteye çıkar.\n"
    "4. sc02_sh01 · Kaptan Diyavol Paşa ve Harita: Solgun kaptan Diyavol Paşa parşömen haritada karanlık rotayı çizer.\n"
    "5. sc03_sh01b · Tavlon Top Güvertesi: Bronz toplar başında yanan fitiller.\n"
    "6. sc03_sh06 · Pirinç Boru: Miço pirinç boruyu dudağına götürür.\n"
)


def _yaz_json(yol: Path, veri: object) -> Path:
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps(veri, ensure_ascii=False, indent=2), encoding="utf-8")
    return yol


def _yaz_png(yol: Path) -> Path:
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_bytes(_TINY_PNG)
    return yol


def _film_kur(tmp_path: Path, ad_str: str = "sk7_film") -> Path:
    film = tmp_path / ad_str
    for alt in ("00_brief", "01_bible/referans/karakter", "01_bible/referans/mekan", "02_senaryo", "03_previz/keyframes"):
        (film / alt).mkdir(parents=True, exist_ok=True)
    (film / "00_brief" / "brief.md").write_text(OSMANLI_BRIEF, encoding="utf-8")
    (film / "00_brief" / "anlatim.md").write_text(OSMANLI_ANLATIM, encoding="utf-8")
    _yaz_json(film / "onaylar.json", {"hat_surumu": "2.6", "onaylar": {}, "atlamalar": []})
    _yaz_json(
        film / "02_senaryo" / "senaryo.json",
        {
            "sahneler": [
                {
                    "id": "s01",
                    "no": 1,
                    "baslik": "1670 Galata ve Haliç Dolunayı",
                    "mekan": "galata_streets",
                    "ozet": "Galata Kulesi ve Haliç kıyısında Osmanlı silüeti.",
                    "karakterler": ["deli_marangoz"],
                    "planlar": ["sc01_sh01", "sc01_sh02"],
                },
                {
                    "id": "s02",
                    "no": 2,
                    "baslik": "Süleyman Reis Gemiye Biner",
                    "mekan": "galleon_deck",
                    "ozet": "Süleyman Reis karanlık güverteye adım atar.",
                    "karakterler": ["suleyman_reis", "diyavol_pasa"],
                    "planlar": ["sc01_sh04", "sc02_sh01"],
                },
            ]
        },
    )
    _yaz_json(
        film / "continuity.json",
        {
            "donem": "1670 Ottoman Istanbul, period-accurate costumes, architecture and objects",
            "characters": {
                "suleyman_reis": {
                    "description": "Man, sturdy build, wearing heavy dark wool coat, fitted breeches, ornate brass buttons",
                    "tr": "Süleyman Reis",
                    "tur": "insan",
                    "glb": "01_bible/referans/karakter/_glb/suleyman_reis.glb",
                    "alanlar": {
                        "yas": "man",
                        "yapi": "sturdy build",
                        "kiyafet": "heavy dark wool coat, fitted breeches",
                        "ayirt": "ornate brass buttons",
                    },
                },
                "diyavol_pasa": {
                    "description": "Captain's age, slender, worn frame, wearing dark, heavy wool coat, fitted breeches",
                    "tr": "Solgun kaptan Diyavol Paşa",
                    "tur": "insan",
                    "alanlar": {
                        "yas": "captain's age",
                        "yapi": "slender, worn frame",
                        "kiyafet": "dark, heavy wool coat, fitted breeches",
                    },
                },
                "deli_marangoz": {
                    "description": "Man in his middle years, lean frame, wearing torn black aba, bare feet",
                    "tr": "Deli Marangoz",
                    "tur": "insan",
                    "alanlar": {
                        "yas": "man in his middle years",
                        "yapi": "lean frame, stooped shoulders",
                        "kiyafet": "torn black wool aba",
                        "ayakkabi": "barefoot, weathered bare feet",
                    },
                },
            },
            "locations": {
                "galata_streets": {
                    "description": "Wet stone streets of Galata, featuring the silhouette of the Galata Tower and the Bosphorus.",
                    "tr": "Galata Kulesi ve Haliç silüetine sahip ıslak Galata taş sokakları.",
                },
                "galleon_deck": {
                    "description": "Open tarred oak timber deck of a 17th-century Ottoman war galleon, no people.",
                    "tr": "Osmanlı savaş kalyonunun açık meşe güvertesi.",
                },
            },
            "objects": {
                "pirinc_boru": {
                    "description": "Hand-held hammered 17th-century valveless conical brass naval horn with flared bell",
                    "tr": "pirinç boru",
                    "tur": "donem_esya",
                },
                "bronz_toplar": {
                    "description": "Row of heavy cast-bronze 17th-century Ottoman naval cannons on wooden carriages",
                    "tr": "bronz toplar",
                    "tur": "silah",
                },
                "kara_sancak": {
                    "description": "Heavy coarse pitch-black woven wool naval war banner with frayed hem",
                    "tr": "kara sancak",
                    "tur": "donem_esya",
                },
                "hayalet_kalyon": {
                    "description": "Colossal weathered pale-timber three-masted 17th-century ghost war galleon",
                    "tr": "hayalet kalyon",
                    "tur": "tasit",
                },
                "demir_civi": {
                    "description": "Thick hand-forged square-shafted black iron shipwright spike",
                    "tr": "demir çivi",
                    "tur": "donem_esya",
                },
                "amat_kalyonu": {
                    "description": "Colossal pitch-black 58-gun three-masted 17th-century Ottoman war galleon",
                    "tr": "AMAT kalyonu",
                    "tur": "tasit",
                },
            },
            "time_of_day": {
                "dolunay_gecesi": {
                    "description": "Cold silver moonlight filtering through heavy dark storm clouds at night",
                    "tr": "Dolunay gecesi",
                }
            },
        },
    )
    _yaz_json(
        film / "03_previz" / "shotlist.json",
        {
            "shots": [
                {
                    "id": "sc01_sh01",
                    "location": "galata_streets",
                    "time": "dolunay_gecesi",
                    "characters": [],
                    "props": [],
                    "purpose": "Galata Kulesi ve Haliç silüeti",
                },
                {
                    "id": "sc01_sh04",
                    "location": "galleon_deck",
                    "time": "dolunay_gecesi",
                    "characters": ["suleyman_reis"],
                    "props": [],
                    "purpose": "Süleyman Reis güverteye çıkar",
                },
            ]
        },
    )
    return film


def _sahte_osmanli_gonder(yakalanan: list[dict] | None = None, *, ilk_bozuk: bool = False):
    cagri = {"n": 0}

    def gonder(govde: dict) -> dict:
        cagri["n"] += 1
        if yakalanan is not None:
            yakalanan.append(govde)
        if ilk_bozuk and cagri["n"] == 1:
            yanit = {
                "description": "Adult man, sturdy build, wearing heavy dark wool coat, fitted breeches, ornate brass buttons",
                "tr": "Süleyman Reis",
                "alanlar": {
                    "yas": "adult man",
                    "yapi": "sturdy build",
                    "kiyafet": "heavy dark wool coat, fitted breeches",
                    "ayirt": "ornate brass buttons",
                },
            }
        else:
            yanit = {
                "description": (
                    "Adult man, sturdy build, wearing dark wool Ottoman kaftan over coarse linen entari, "
                    "wide woven crimson sash, loose dark salvar, braided cord fastenings, worn curved-toe leather boots"
                ),
                "tr": "Süleyman Reis",
                "alanlar": {
                    "yas": "adult man",
                    "yapi": "sturdy build",
                    "kiyafet": "dark wool Ottoman kaftan over coarse linen entari, wide woven crimson sash, loose dark salvar",
                    "ayakkabi": "worn curved-toe leather boots",
                    "ayirt": "braided cord fastenings",
                },
            }
        return {"choices": [{"message": {"content": json.dumps(yanit, ensure_ascii=False)}}]}

    return gonder


# =============================================================================
# SK-7a: Mevcut kimlik icin "Tarif Duzelt" (karakter, mekan, onizleme, kilit, bayatlik)
# =============================================================================


def test_sk7a_suleyman_reis_osmanli_donem_duzeltme_llm_ve_offline_yedek(tmp_path):
    film = _film_kur(tmp_path, "sk7_suleyman")
    yakalanan: list[dict] = []

    # 1) Mock LLM ile (ilk deneme Avrupa giyimi -> oz-denetim reddeder -> 2. deneme Osmanli katmani)
    sonuc = su.kimlik_tarif_duzelt(
        film,
        "suleyman_reis",
        grup="characters",
        onizle=True,
        gonder=_sahte_osmanli_gonder(yakalanan, ilk_bozuk=True),
    )
    assert len(yakalanan) == 2
    assert "kaftan" in yakalanan[0]["messages"][-1]["content"].lower()
    assert sonuc["degisti"] is True
    assert sonuc["onizleme"] is True
    assert sonuc["yazildi"] is False
    assert isinstance(sonuc["onceki_imza"], str) and len(sonuc["onceki_imza"]) == 64
    yeni_desc = sonuc["yeni"]["description"].lower()
    for yasak in ("wool coat", "breeches", "brass buttons"):
        assert yasak not in yeni_desc
    assert any(k in yeni_desc for k in ("kaftan", "entari", "salvar", "shalwar", "sash", "kusak"))
    assert "sturdy build" in yeni_desc

    # 2) LLM cevrimdisi iken deterministik donem kostum duzeltmesi + acik Turkce bilgi
    def offline(_govde):
        raise urllib.error.URLError("offline")

    sonuc_off = su.kimlik_tarif_duzelt(film, "suleyman_reis", grup="characters", onizle=True, gonder=offline)
    assert sonuc_off["degisti"] is True
    off_desc = sonuc_off["yeni"]["description"].lower()
    for yasak in ("wool coat", "breeches", "brass buttons"):
        assert yasak not in off_desc
    assert any(k in off_desc for k in ("kaftan", "entari", "salvar", "sash"))
    assert any("çevrimdışı" in d.lower() or "belirlenimci" in d.lower() for d in sonuc_off["duzeltmeler"])
    for d in sonuc_off["duzeltmeler"]:
        assert "—" not in d and "adeta" not in d.lower() and "büyüleyici" not in d.lower()


def test_sk7a_galata_streets_sk3_yer_adi_ve_osmanli_siluet_duzeltme(tmp_path):
    film = _film_kur(tmp_path, "sk7_galata")
    onizle = su.kimlik_tarif_duzelt(film, "galata_streets", grup="locations", onizle=True)
    assert isinstance(onizle.get("aday_token"), str) and len(onizle["aday_token"]) == 64
    sonuc = su.kimlik_tarif_duzelt(
        film,
        "galata_streets",
        grup="locations",
        onizle=False,
        aday_token=onizle["aday_token"],
        if_match=onizle["onceki_imza"],
    )
    assert sonuc["yazildi"] is True
    assert sonuc["degisti"] is True
    assert sonuc["yedek"] and Path(sonuc["yedek"]).is_file()
    yeni_desc = sonuc["yeni"]["description"]
    assert "bosphorus" not in yeni_desc.lower()
    assert "golden horn" in yeni_desc.lower()
    assert "domes" in yeni_desc.lower() and "minarets" in yeni_desc.lower()
    # Guncel donem_uyarilari icinde galata_streets uyarisi kalmaz
    assert not any(u["kimlik"] == "galata_streets" for u in sonuc["donem_uyarilari"])


def test_sk7a_deli_marangoz_ve_diyavol_pasa_uydurma_temizlenir_somut_ayrinti_korunur(tmp_path):
    film = _film_kur(tmp_path, "sk7_uydurma")

    def offline(_govde):
        raise urllib.error.URLError("offline")

    # Deli Marangoz: middle years + lean temizlenir; yalinayak + yirtik kara aba korunur
    res_m = su.kimlik_tarif_duzelt(film, "deli_marangoz", grup="characters", onizle=True, gonder=offline)
    assert res_m["degisti"] is True
    desc_m = res_m["yeni"]["description"].lower()
    assert "middle years" not in desc_m
    assert "lean" not in desc_m
    assert "bare" in desc_m or "barefoot" in desc_m
    assert "torn black" in desc_m and "aba" in desc_m
    alan_m = res_m["yeni"]["alanlar"]
    assert "middle years" not in alan_m.get("yas", "").lower()
    assert "lean" not in alan_m.get("yapi", "").lower()
    assert "barefoot" in alan_m.get("ayakkabi", "").lower()

    # Diyavol Pasa: captain's age + slender + Avrupa giyimi temizlenir
    res_d = su.kimlik_tarif_duzelt(film, "diyavol_pasa", grup="characters", onizle=True, gonder=offline)
    assert res_d["degisti"] is True
    desc_d = res_d["yeni"]["description"].lower()
    assert "captain's age" not in desc_d
    assert "wool coat" not in desc_d and "breeches" not in desc_d
    assert "captain's age" not in res_d["yeni"]["alanlar"].get("yas", "").lower()


def test_sk7a_onizleme_diske_hic_yazmaz_bayt_birebir_korunur(tmp_path):
    film = _film_kur(tmp_path, "sk7_onizle")
    cont_yol = film / "continuity.json"
    sl_yol = film / "03_previz" / "shotlist.json"
    cont_once = cont_yol.read_bytes()
    sl_once = sl_yol.read_bytes()

    sonuc = su.kimlik_tarif_duzelt(
        film,
        "suleyman_reis",
        grup="characters",
        onizle=True,
        gonder=_sahte_osmanli_gonder(),
    )
    assert sonuc["onizleme"] is True
    assert sonuc["yazildi"] is False
    assert sonuc["yedek"] == ""
    assert cont_yol.read_bytes() == cont_once
    assert sl_yol.read_bytes() == sl_once
    assert list(film.glob("continuity.json.*.v1.bak")) == []


def test_sk7a_kilitli_kimlik_end_characters_imzasiz_kare_ilgisiz_plan_ve_karar_a(tmp_path):
    film = _film_kur(tmp_path, "sk7_bayat")
    cont_yol = film / "continuity.json"
    sl_yol = film / "03_previz" / "shotlist.json"
    onay_yol = film / "onaylar.json"

    # Kilitli karakter sayfasi PNG + GLB dosyasi
    ref_rel = "01_bible/referans/karakter/suleyman_reis__sayfa__s42.png"
    _yaz_png(film / ref_rel)
    glb_rel = "01_bible/referans/karakter/_glb/suleyman_reis.glb"
    (film / glb_rel).parent.mkdir(parents=True, exist_ok=True)
    (film / glb_rel).write_bytes(b"glTF\x02\x00\x00\x00")

    cont = json.loads(cont_yol.read_text(encoding="utf-8"))
    cont["characters"]["suleyman_reis"]["ref"] = ref_rel
    cont["characters"]["suleyman_reis"]["glb"] = glb_rel
    cont["characters"]["suleyman_reis"]["tur"] = "insan"
    _yaz_json(cont_yol, cont)

    # 4 plan:
    # 1) sc01_sh04: kilitli yonetmen karesi (imzali, suleyman_reis)
    # 2) sc02_sh02: imzasiz eski kare (suleyman_reis)
    # 3) sc02_sh03: yalniz end_characters icinde suleyman_reis var (imzali)
    # 4) sc99_sh01: ilgisiz plan (sadece deli_marangoz, imzali)
    kf1 = "03_previz/keyframes/sc01_sh04__ref__s42.png"
    kf2 = "03_previz/keyframes/sc02_sh02__ref__s42.png"
    kf3 = "03_previz/keyframes/sc02_sh03__ref__s42.png"
    kf4 = "03_previz/keyframes/sc99_sh01__ref__s42.png"
    for kf in (kf1, kf2, kf3, kf4):
        _yaz_png(film / kf)

    s1 = {
        "id": "sc01_sh04",
        "location": "galleon_deck",
        "time": "dolunay_gecesi",
        "characters": ["suleyman_reis"],
        "props": [],
        "keyframe": kf1,
        "keyframe_kaynak": "yonetmen",
        "keyframe_kilitli": True,
    }
    s1["keyframe_girdi_imzasi"] = pb.keyframe_girdi_imzasi(s1, cont)

    s2 = {
        "id": "sc02_sh02",
        "location": "galleon_deck",
        "time": "dolunay_gecesi",
        "characters": ["suleyman_reis"],
        "props": [],
        "keyframe": kf2,
        # Kasitli olarak keyframe_girdi_imzasi YOK (imzasiz eski kare!)
    }

    s3 = {
        "id": "sc02_sh03",
        "location": "galleon_deck",
        "time": "dolunay_gecesi",
        "characters": ["deli_marangoz"],
        "start_characters": ["deli_marangoz"],
        "end_characters": ["suleyman_reis"],
        "props": [],
        "keyframe": kf3,
    }
    s3["keyframe_girdi_imzasi"] = pb.keyframe_girdi_imzasi(s3, cont)

    s4 = {
        "id": "sc99_sh01",
        "location": "galata_streets",
        "time": "dolunay_gecesi",
        "characters": ["deli_marangoz"],
        "props": [],
        "keyframe": kf4,
    }
    s4["keyframe_girdi_imzasi"] = pb.keyframe_girdi_imzasi(s4, cont)

    _yaz_json(sl_yol, {"shots": [s1, s2, s3, s4]})

    # Yonetmen onaylari: keyframe + karar_a
    karar_ozet_once = ad.karar_a_ozeti(film)
    _yaz_json(
        onay_yol,
        {
            "hat_surumu": "2.6",
            "onaylar": {
                "karar_a": {"ozet": karar_ozet_once, "kaynak": "yonetmen", "not": "Hikaye ve kimlikler onayli"},
                "keyframe": {"sc01_sh04": {"ozet": "abc123", "kaynak": "yonetmen", "bakis": "ok", "anatomi": "ok", "fizik": "ok"}},
            },
            "atlamalar": [],
        },
    )
    assert ad.karar_durumu(film)["karar_a"]["durum"] == "ok"

    # 1) Onizleme: kilitli + 3 kare (s1, s2 imzasiz, s3 end_characters), s4 ilgisiz dahil degil!
    onizle = su.kimlik_tarif_duzelt(
        film, "suleyman_reis", grup="characters", onizle=True, gonder=_sahte_osmanli_gonder()
    )
    assert onizle["kilitli"] is True
    assert onizle["etkilenen_kare_sayisi"] == 3
    assert set(onizle["etkilenen_kareler"]) == {"sc01_sh04", "sc02_sh02", "sc02_sh03"}
    assert "sc99_sh01" not in onizle["etkilenen_kareler"]
    assert "Uygularsan kilit ve 3 kare bayat olur." in onizle["uyari"]

    # 2) Uygulama (aday_token + if_match ile; ikinci LLM cagrisi YAPILMAZ)
    ikinci_llm: list[dict] = []
    uyg = su.kimlik_tarif_duzelt(
        film,
        "suleyman_reis",
        grup="characters",
        onizle=False,
        aday_token=onizle["aday_token"],
        if_match=onizle["onceki_imza"],
        gonder=_sahte_osmanli_gonder(ikinci_llm),
    )
    assert ikinci_llm == []
    assert uyg["yazildi"] is True
    assert uyg["onizleme"] is False
    assert uyg["degisti"] is True
    assert uyg["yedek"] and Path(uyg["yedek"]).is_file()

    # ref, dosya, .glb, ID, tur korunur; ref_bayat + tarif_kaynak/kaynak/tarif_onceki yazilir
    cont_son = json.loads(cont_yol.read_text(encoding="utf-8"))
    sr = cont_son["characters"]["suleyman_reis"]
    assert sr["ref"] == ref_rel and (film / ref_rel).is_file()
    assert sr["glb"] == glb_rel and (film / glb_rel).is_file()
    assert sr["tur"] == "insan"
    assert sr["ref_bayat"] is True
    assert sr["ref_bayat_neden"] == "tarif duzeltildi"
    assert sr["kaynak"] == "duzeltme"
    assert sr["tarif_kaynak"] == "duzeltme"
    assert "heavy dark wool coat" in sr["tarif_onceki"]

    # keyframe_girdi_imzasi end_characters icin degismis olmalidir
    assert pb.keyframe_girdi_imzasi(s3, cont_son) != s3["keyframe_girdi_imzasi"]
    assert pb.keyframe_girdi_imzasi(s4, cont_son) == s4["keyframe_girdi_imzasi"]

    # shotlist: s1, s2 (imzasiz), s3 (end_characters) bayat; s1 kilit/dosya/onay korunur; s4 ilgisiz bayat OLMAZ!
    sl_son = {x["id"]: x for x in json.loads(sl_yol.read_text(encoding="utf-8"))["shots"]}
    for sid in ("sc01_sh04", "sc02_sh02", "sc02_sh03"):
        assert sl_son[sid]["keyframe_bayat"] is True, sid
        assert sl_son[sid]["keyframe_durum"] == "bayat", sid
        assert sl_son[sid]["keyframe_bayat_neden"] == "kimlik tarifi duzeltildi", sid
    assert sl_son["sc01_sh04"]["keyframe"] == kf1 and (film / kf1).is_file()
    assert sl_son["sc01_sh04"]["keyframe_kaynak"] == "yonetmen"
    assert sl_son["sc01_sh04"]["keyframe_kilitli"] is True
    assert not sl_son["sc99_sh01"].get("keyframe_bayat")
    assert sl_son["sc99_sh01"].get("keyframe_durum") != "bayat"

    # onaylar.json onay izi silinmez, ancak Karar A ozeti otomatik bayat olur
    onay_son = json.loads(onay_yol.read_text(encoding="utf-8"))
    assert onay_son["onaylar"]["keyframe"]["sc01_sh04"]["kaynak"] == "yonetmen"
    assert onay_son["onaylar"]["karar_a"]["kaynak"] == "yonetmen"
    assert ad.karar_durumu(film)["karar_a"]["durum"] == "bayat"

    # 3) Temiz kartta yeniden onizle + uygula -> NO-OP (yedek ve bayatlik uretmez!)
    baklar_once = set(film.glob("continuity.json.*.v1.bak"))
    cont_byte = cont_yol.read_bytes()
    sl_byte = sl_yol.read_bytes()
    tekrar_onizle = su.kimlik_tarif_duzelt(
        film, "suleyman_reis", grup="characters", onizle=True, gonder=_sahte_osmanli_gonder()
    )
    assert tekrar_onizle["degisti"] is False
    tekrar = su.kimlik_tarif_duzelt(
        film,
        "suleyman_reis",
        grup="characters",
        onizle=False,
        aday_token=tekrar_onizle["aday_token"],
        if_match=tekrar_onizle["onceki_imza"],
        gonder=_sahte_osmanli_gonder(),
    )
    assert tekrar["yazildi"] is False
    assert tekrar["degisti"] is False
    assert tekrar["yedek"] == ""
    assert set(film.glob("continuity.json.*.v1.bak")) == baklar_once
    assert cont_yol.read_bytes() == cont_byte
    assert sl_yol.read_bytes() == sl_byte


def test_sk7a_if_match_uyusmazligi_409_ve_diske_dokunmaz(tmp_path):
    film = _film_kur(tmp_path, "sk7_conflict")
    cont_yol = film / "continuity.json"
    onizle = su.kimlik_tarif_duzelt(
        film, "galata_streets", grup="locations", onizle=True
    )
    imza = onizle["onceki_imza"]
    token = onizle["aday_token"]

    # Araya elle duzenleme girer
    cont = json.loads(cont_yol.read_text(encoding="utf-8"))
    cont["locations"]["galata_streets"]["tr"] = "Elle duzenlenmis Galata notu"
    _yaz_json(cont_yol, cont)
    elle_bytes = cont_yol.read_bytes()

    with pytest.raises(su.OneriHatasi) as exc:
        su.kimlik_tarif_duzelt(
            film, "galata_streets", grup="locations", onizle=False, aday_token=token, if_match=imza
        )
    assert exc.value.kod == 409
    assert cont_yol.read_bytes() == elle_bytes
    assert list(film.glob("continuity.json.*.v1.bak")) == []


def test_sk7a_p1_tek_llm_cagrisi_crimson_indigo_ve_aday_saklama(tmp_path):
    film = _film_kur(tmp_path, "sk7_p1_tek_llm")
    cont_yol = film / "continuity.json"
    sl_yol = film / "03_previz" / "shotlist.json"
    onay_yol = film / "onaylar.json"
    _yaz_json(onay_yol, {"hat_surumu": "2.6", "onaylar": {}, "atlamalar": []})
    cont_once = cont_yol.read_bytes()
    sl_once = sl_yol.read_bytes()
    onay_once = onay_yol.read_bytes()

    cagrilar: list[dict] = []

    def iki_renkli_gonder(govde):
        cagrilar.append(govde)
        if len(cagrilar) == 1:
            return {
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "description": "Man, sturdy build, wearing dark Ottoman wool kaftan, crimson woven sash, loose shalwar, leather boots",
                                    "tr": "Süleyman Reis",
                                    "alanlar": {
                                        "yas": "man",
                                        "yapi": "sturdy build",
                                        "kiyafet": "dark Ottoman wool kaftan, crimson woven sash, loose shalwar",
                                        "ayakkabi": "leather boots",
                                        "ayirt": "weathered sailor hands",
                                    },
                                }
                            )
                        }
                    }
                ]
            }
        return {
            "choices": [
                {
                    "message": {
                        "content": json.dumps(
                            {
                                "description": "Man, sturdy build, wearing dark Ottoman wool kaftan, indigo woven sash, loose shalwar, leather boots",
                                "tr": "Süleyman Reis",
                                "alanlar": {
                                    "yas": "man",
                                    "yapi": "sturdy build",
                                    "kiyafet": "dark Ottoman wool kaftan, indigo woven sash, loose shalwar",
                                    "ayakkabi": "leather boots",
                                    "ayirt": "weathered sailor hands",
                                },
                            }
                        )
                    }
                }
            ]
        }

    # 1) Onizleme: model 1 kez cagrilir (crimson), aday 01_bible/.duzeltme_adaylari altinda saklanir; ana dosyalar bayt birebir korunur
    onizle = su.kimlik_tarif_duzelt(
        film, "suleyman_reis", grup="characters", onizle=True, gonder=iki_renkli_gonder
    )
    assert len(cagrilar) == 1
    assert "crimson" in onizle["yeni"]["description"].lower()
    assert "indigo" not in onizle["yeni"]["description"].lower()
    token = onizle["aday_token"]
    assert isinstance(token, str) and len(token) == 64
    aday_yol = film / "01_bible" / ".duzeltme_adaylari" / "characters__suleyman_reis.json"
    assert aday_yol.is_file()
    assert cont_yol.read_bytes() == cont_once
    assert sl_yol.read_bytes() == sl_once
    assert onay_yol.read_bytes() == onay_once
    assert list(film.glob("continuity.json.*.v1.bak")) == []

    # 2) Uygulama: ikinci model cagrisi YOK, diske onizlenen (crimson) yazilir, aday dosyasi tuketilir/silinir
    uyg = su.kimlik_tarif_duzelt(
        film,
        "suleyman_reis",
        grup="characters",
        onizle=False,
        aday_token=token,
        if_match=onizle["onceki_imza"],
        gonder=iki_renkli_gonder,
    )
    assert len(cagrilar) == 1
    assert uyg["yazildi"] is True
    assert "crimson" in uyg["yeni"]["description"].lower()
    assert "indigo" not in uyg["yeni"]["description"].lower()
    disk_desc = json.loads(cont_yol.read_text(encoding="utf-8"))["characters"]["suleyman_reis"]["description"].lower()
    assert "crimson" in disk_desc and "indigo" not in disk_desc
    assert not aday_yol.exists()


def test_sk7a_p1_aday_token_eksik_baska_kimlik_tamper_araya_duzenleme_ve_tekrar(tmp_path):
    film = _film_kur(tmp_path, "sk7_p1_guard")
    cont_yol = film / "continuity.json"
    onizle_g = su.kimlik_tarif_duzelt(film, "galata_streets", grup="locations", onizle=True)
    onizle_s = su.kimlik_tarif_duzelt(
        film, "suleyman_reis", grup="characters", onizle=True, gonder=_sahte_osmanli_gonder()
    )
    cont_once = cont_yol.read_bytes()

    # 1) Tokensiz uygulama (if_match verilse bile!) -> 422, yazma/yedek yok
    for bos_token in (None, "", "   "):
        with pytest.raises(su.OneriHatasi) as exc_422:
            su.kimlik_tarif_duzelt(
                film,
                "galata_streets",
                grup="locations",
                onizle=False,
                aday_token=bos_token,
                if_match=onizle_g["onceki_imza"],
            )
        assert exc_422.value.kod == 422
    assert cont_yol.read_bytes() == cont_once
    assert list(film.glob("continuity.json.*.v1.bak")) == []

    # 2) Baska kimligin tokeni -> 409, yazma/yedek yok
    with pytest.raises(su.OneriHatasi) as exc_baska:
        su.kimlik_tarif_duzelt(
            film,
            "suleyman_reis",
            grup="characters",
            onizle=False,
            aday_token=onizle_g["aday_token"],
        )
    assert exc_baska.value.kod == 409
    assert cont_yol.read_bytes() == cont_once
    assert list(film.glob("continuity.json.*.v1.bak")) == []

    # 3) Aday dosyasi diskte kurcalanirsa -> 409, yazma/yedek yok
    aday_s_yol = film / "01_bible" / ".duzeltme_adaylari" / "characters__suleyman_reis.json"
    bozuk_aday = json.loads(aday_s_yol.read_text(encoding="utf-8"))
    bozuk_aday["yeni"]["description"] = "Tampered unauthorized description"
    _yaz_json(aday_s_yol, bozuk_aday)
    with pytest.raises(su.OneriHatasi) as exc_tamper:
        su.kimlik_tarif_duzelt(
            film,
            "suleyman_reis",
            grup="characters",
            onizle=False,
            aday_token=onizle_s["aday_token"],
        )
    assert exc_tamper.value.kod == 409
    assert cont_yol.read_bytes() == cont_once
    assert list(film.glob("continuity.json.*.v1.bak")) == []

    # 4) Araya elle duzenleme (if_match verilmese bile aday.onceki_imza yakalar) -> 409, yazma/yedek yok
    cont_d = json.loads(cont_yol.read_text(encoding="utf-8"))
    cont_d["locations"]["galata_streets"]["tr"] = "Elle guncellenmis Galata"
    _yaz_json(cont_yol, cont_d)
    elle_bytes = cont_yol.read_bytes()
    with pytest.raises(su.OneriHatasi) as exc_elle:
        su.kimlik_tarif_duzelt(
            film,
            "galata_streets",
            grup="locations",
            onizle=False,
            aday_token=onizle_g["aday_token"],
        )
    assert exc_elle.value.kod == 409
    assert cont_yol.read_bytes() == elle_bytes
    assert list(film.glob("continuity.json.*.v1.bak")) == []

    # 5) Yeniden onizle + uygula -> basarili, ayni tokenla 2. uygulama -> 409 ve yeni yedek olusmaz
    onizle_g2 = su.kimlik_tarif_duzelt(film, "galata_streets", grup="locations", onizle=True)
    uyg_g = su.kimlik_tarif_duzelt(
        film,
        "galata_streets",
        grup="locations",
        onizle=False,
        aday_token=onizle_g2["aday_token"],
    )
    assert uyg_g["yazildi"] is True
    baklar_sonra = set(film.glob("continuity.json.*.v1.bak"))
    cont_sonra = cont_yol.read_bytes()
    with pytest.raises(su.OneriHatasi) as exc_tekrar:
        su.kimlik_tarif_duzelt(
            film,
            "galata_streets",
            grup="locations",
            onizle=False,
            aday_token=onizle_g2["aday_token"],
        )
    assert exc_tekrar.value.kod == 409
    assert set(film.glob("continuity.json.*.v1.bak")) == baklar_sonra
    assert cont_yol.read_bytes() == cont_sonra


def test_sk7a_cli_sinema_sureklilik_duzelt_onizle_uygula_ve_if_match_hata(tmp_path):
    film = _film_kur(tmp_path, "sk7_cli")
    sinema_py = SCRIPTS_DIR / "sinema.py"
    cont_yol = film / "continuity.json"
    once_bytes = cont_yol.read_bytes()

    # 1) CLI --onizle --json (aday_token uretir, continuity.json bayt birebir korunur)
    r1 = subprocess.run(
        [sys.executable, str(sinema_py), "sureklilik", "duzelt", str(film), "--id", "galata_streets", "--onizle", "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r1.returncode == 0, r1.stderr
    d1 = json.loads(r1.stdout)
    assert d1["kimlik"] == "galata_streets"
    assert d1["grup"] == "locations"
    assert d1["onizleme"] is True
    assert d1["yazildi"] is False
    assert d1["degisti"] is True
    assert isinstance(d1.get("aday_token"), str) and len(d1["aday_token"]) == 64
    assert "golden horn" in d1["yeni"]["description"].lower()
    assert cont_yol.read_bytes() == once_bytes

    # 2) CLI --aday-token olmadan uygulama (yalniz --if-match ile bile!) -> hata, yazmaz
    r_notok = subprocess.run(
        [
            sys.executable, str(sinema_py), "sureklilik", "duzelt", str(film),
            "--id", "galata_streets", "--if-match", d1["onceki_imza"], "--json",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r_notok.returncode != 0
    assert cont_yol.read_bytes() == once_bytes

    # 3) CLI yanlis --aday-token / --if-match -> sifirdan farkli cikis kodu, yazmaz
    r_bad = subprocess.run(
        [
            sys.executable, str(sinema_py), "sureklilik", "duzelt", str(film),
            "--id", "galata_streets", "--aday-token", "0" * 64, "--if-match", d1["onceki_imza"], "--json",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r_bad.returncode != 0
    assert cont_yol.read_bytes() == once_bytes

    # 4) CLI gecerli --aday-token + --if-match ile uygulama -> yazar; ayni tokenla 2. uygulama -> hata
    r2 = subprocess.run(
        [
            sys.executable, str(sinema_py), "sureklilik", "duzelt", str(film),
            "--id", "galata_streets", "--aday-token", d1["aday_token"], "--if-match", d1["onceki_imza"], "--json",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r2.returncode == 0, r2.stderr
    d2 = json.loads(r2.stdout)
    assert d2["yazildi"] is True
    assert d2["onizleme"] is False
    assert d2["yedek"] and Path(d2["yedek"]).is_file()
    assert "golden horn" in json.loads(cont_yol.read_text(encoding="utf-8"))["locations"]["galata_streets"]["description"].lower()
    r3 = subprocess.run(
        [
            sys.executable, str(sinema_py), "sureklilik", "duzelt", str(film),
            "--id", "galata_streets", "--aday-token", d1["aday_token"], "--json",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert r3.returncode != 0


# =============================================================================
# SK-7b: Ortak TR/EN eslestirici ve oneri tekillestirme
# =============================================================================


@pytest.mark.parametrize(
    ("aday_id", "aday_tr", "aday_desc", "beklenen"),
    [
        ("ringing_trumpet", "çalan boru", "brass trumpet sounding in mist", "pirinc_boru"),
        ("brass_trumpet", "pirinç boru", "brass trumpet", "pirinc_boru"),
        ("brass_horn", "", "conical brass naval horn", "pirinc_boru"),
        ("cannon_barrels", "top namluları", "row of bronze cannon barrels", "bronz_toplar"),
        ("bronze_cannons", "bronz toplar", "cast bronze naval cannons", "bronz_toplar"),
        ("black_banner", "siyah sancak", "weathered black wool banner", "kara_sancak"),
        ("ghost_galleon", "hayalet gemi", "colossal phantom three-masted galleon", "hayalet_kalyon"),
        ("iron_nail", "demir çivi", "hand-forged black iron nail", "demir_civi"),
    ],
)
def test_sk7b_ortak_eslestirici_tr_en_ve_es_anlamli_kopyalari_yakalar(tmp_path, aday_id, aday_tr, aday_desc, beklenen):
    film = _film_kur(tmp_path, "sk7_es")
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    es, neden = ke.eslesen_kimlik(
        "objects", aday_id, cont["objects"], tr=aday_tr, description=aday_desc
    )
    assert es == beklenen, (aday_id, es, neden)
    assert neden


def test_sk7b_ortak_eslestirici_ayri_varliklari_yanlis_eslemez(tmp_path):
    film = _film_kur(tmp_path, "sk7_ayri")
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    # pirinc_kum_saati != pirinc_boru (ortak malzeme 'pirinc' tek basina eslesmez)
    es1, _ = ke.eslesen_kimlik("objects", "brass_hourglass", cont["objects"], tr="pirinç kum saati", description="brass hourglass with golden sand")
    assert es1 is None
    # hayalet_kalyon != amat_kalyonu (hayalet ayirimi)
    objs_yalniz_amat = {"amat_kalyonu": cont["objects"]["amat_kalyonu"]}
    es2, _ = ke.eslesen_kimlik("objects", "ghost_galleon", objs_yalniz_amat, tr="hayalet kalyon", description="pale phantom ghost galleon")
    assert es2 is None
    # Iki farkli karakter (suleyman_reis vs diyavol_pasa)
    chars_yalniz_s = {"suleyman_reis": cont["characters"]["suleyman_reis"]}
    es3, _ = ke.eslesen_kimlik("characters", "diyavol_pasa", chars_yalniz_s, tr="Diyavol Paşa", description="pale Ottoman naval captain")
    assert es3 is None


def test_sk7b_sureklilik_onerisi_ve_plan_bagla_ortak_tekillestirme_kullanir(tmp_path):
    film = _film_kur(tmp_path, "sk7_dedup")
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))

    # 1) kayitlilari_ayikla: ringing_trumpet ve cannon_barrels mevcut pirinc_boru/bronz_toplar ile eslenip cikarilir
    oneri = {
        "characters": {},
        "locations": {},
        "objects": {
            "ringing_trumpet": "hammered brass naval trumpet sounding in fog",
            "cannon_barrels": "heavy cast-bronze naval cannon barrels in gunports",
            "brass_hourglass": "antique brass-and-glass hourglass with fine golden sand",
        },
        "time_of_day": {},
        "tr_etiketler": {
            "objects": {
                "ringing_trumpet": "çalan boru",
                "cannon_barrels": "top namluları",
                "brass_hourglass": "pirinç kum saati",
            }
        },
    }
    temiz, uyarilar = su.kayitlilari_ayikla(oneri, cont)
    assert "ringing_trumpet" not in temiz["objects"]
    assert "cannon_barrels" not in temiz["objects"]
    assert "brass_hourglass" in temiz["objects"]
    assert any("ringing_trumpet" in u and "pirinc_boru" in u for u in uyarilar)
    assert any("cannon_barrels" in u and "bronz_toplar" in u for u in uyarilar)

    # 2) yaz_ayrintili de ayni ortak eslestiriciyle kopya eklemez
    eklenen, es_sayilan = su.yaz_ayrintili(film, oneri, kaynak="otomatik")
    assert ("objects", "ringing_trumpet", "pirinc_boru") in es_sayilan
    assert ("objects", "cannon_barrels", "bronz_toplar") in es_sayilan
    assert ("objects", "brass_hourglass") in eklenen
    cont_son = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    assert "ringing_trumpet" not in cont_son["objects"]
    assert "cannon_barrels" not in cont_son["objects"]

    # 3) _plan_bagla.eksik_kimlik_onerileri de EN kayitlar varken TR kopya onermez (tek kaynak!)
    cont_en = {
        "objects": {
            "ringing_trumpet": {"description": "valveless conical brass trumpet", "tr": "brass trumpet"},
            "cannon_barrels": {"description": "row of bronze naval cannon barrels", "tr": "cannon barrels"},
        }
    }
    shots = [
        {"id": "sc03_sh01b", "purpose": "Bronz toplar", "notes_tr": "Alt güvertede bronz toplar başında fitil."},
        {"id": "sc03_sh06", "purpose": "Pirinç boru", "notes_tr": "Miço pirinç boruyu dudağına götürür."},
    ]
    eksikler = pb.eksik_kimlik_onerileri(shots, cont_en)
    eksik_idler = {e["id_en"] for e in eksikler}
    assert "pirinc_boru" not in eksik_idler
    assert "bronz_toplar" not in eksik_idler
    assert "mico" in eksik_idler

    # 4) onerileri_terfi_et de ayni ortak eslestiriciyle ringing_trumpet / cannon_barrels eklemez
    sen_yol = film / "02_senaryo" / "senaryo.json"
    sen = json.loads(sen_yol.read_text(encoding="utf-8"))
    sen["yeni_oneriler"] = [
        {"tur": "nesne", "ad": "ringing_trumpet", "neden": "kopya"},
        {"tur": "nesne", "ad": "cannon_barrels", "neden": "kopya"},
    ]
    _yaz_json(sen_yol, sen)
    terfi = su.onerileri_terfi_et(film, yaz=False, ek_oneriler=[])
    assert terfi["eklenen"] == []
    atlanan_map = {a["id"]: a.get("kayitli") for a in terfi["atlanan"]}
    assert atlanan_map.get("ringing_trumpet") == "pirinc_boru"
    assert atlanan_map.get("cannon_barrels") == "bronz_toplar"


def test_sk7b_bilesik_nesne_yanlis_eslesmez_ve_bos_tr_desc_ile_yakalar():
    objs = {
        "top_fitili": {"description": "Twisted hemp artillery slow-match cannon fuse", "tr": "fitil", "tur": "donem_esya"},
        "ahsap_masa": {"description": "Heavy weathered oak table", "tr": "ahşap masa", "tur": "diger"},
        "pirinc_boru": {"description": "Valveless brass naval horn", "tr": "pirinç boru", "tur": "donem_esya"},
        "bronz_toplar": {"description": "Cast bronze Ottoman naval cannons", "tr": "bronz toplar", "tur": "silah"},
    }
    # cannon_barrels -> top_fitili'ne degil bronz_toplar'a eslenir (tr/desc bos olsa bile!)
    es_c, _ = ke.eslesen_kimlik("objects", "cannon_barrels", objs, tr="", description="")
    assert es_c == "bronz_toplar"
    # ringing_trumpet -> tr/desc bos olsa bile pirinc_boru'ya eslenir
    es_t, _ = ke.eslesen_kimlik("objects", "ringing_trumpet", objs, tr="", description="")
    assert es_t == "pirinc_boru"
    # cannon_barrels yalniz top_fitili varken eslesmez
    es_f, _ = ke.eslesen_kimlik("objects", "cannon_barrels", {"top_fitili": objs["top_fitili"]}, tr="", description="")
    assert es_f is None
    # masa_saati ahsap_masa ile yanlis eslesmez
    es_m, _ = ke.eslesen_kimlik("objects", "masa_saati", {"ahsap_masa": objs["ahsap_masa"]}, tr="masa saati", description="brass desk clock")
    assert es_m is None


def test_sk7a_byok_yolu_ve_kilitli_sifir_kare_uyarisi(tmp_path, monkeypatch):
    film = _film_kur(tmp_path, "sk7_byok")
    cont_yol = film / "continuity.json"
    ref_rel = "01_bible/referans/karakter/suleyman_reis__kart__s42.png"
    _yaz_png(film / ref_rel)
    cont = json.loads(cont_yol.read_text(encoding="utf-8"))
    cont["characters"]["suleyman_reis"]["ref"] = ref_rel
    _yaz_json(cont_yol, cont)
    _yaz_json(film / "03_previz" / "shotlist.json", {"shots": []})

    cfg = tmp_path / "byok_cfg.json"
    cfg.write_text(json.dumps({"hikaye_modeli": "openai_uyumlu"}), encoding="utf-8")
    monkeypatch.setenv("SINEMA_CONFIG", str(cfg))
    monkeypatch.setenv("FF_PROMPT_BASE_URL", "https://ornek.invalid/v1")
    monkeypatch.setenv("FF_PROMPT_API_KEY", "sk-test-dummy-key")
    monkeypatch.setenv("FF_PROMPT_MODEL", "bulut/sk7-model")

    yakalanan: list[dict] = []
    sonuc = su.kimlik_tarif_duzelt(
        film,
        "suleyman_reis",
        grup="characters",
        onizle=True,
        gonder=_sahte_osmanli_gonder(yakalanan),
    )
    assert len(yakalanan) == 1
    assert yakalanan[0]["model"] == "bulut/sk7-model"
    assert sonuc["kilitli"] is True
    assert sonuc["etkilenen_kare_sayisi"] == 0
    assert sonuc["uyari"] == "Uygularsan kilit bayat olur."

