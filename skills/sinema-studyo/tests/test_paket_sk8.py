"""PAKET SK-8 TDD testleri (P1-a karakter sizintisi + uydurma ayirt, P1-b no-op/rapor tutarliligi,
P2 no-op bayatlik korumasi, P3 TR/alanlar_tr eslesmesi ve dogru duzeltme metni).

Tum testler tmp_path ve mock LLM (`gonder`) ile calisir; canli Filmler/, GPU, FLUX, H3
veya canli MLX-Serve cagrisi yoktur.
"""
from __future__ import annotations

import base64
import json
import sys
import urllib.error
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _karakter_yapilandir as ky  # noqa: E402
import _mekan_denetim as md  # noqa: E402
import _plan_bagla as pb  # noqa: E402
import _sureklilik as su  # noqa: E402
import _tarif_denetim as td  # noqa: E402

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
    "Perde 1 · Kurulum ve Lanetli Yola Çıkış (1670 Galata)\n"
    "1. sc01_sh01 · 1670 Galata ve Haliç Dolunayı: Kara fırtına bulutları arasından sızan gümüş dolunay altında "
    "Galata Kulesi ve Osmanlı silüeti.\n"
    "2. sc01_sh02 · Deli Marangoz'un Gece Yürüyüşü: Islak Galata taş sokaklarında yalınayak, yırtık kara abasıyla "
    "sisten süzülen Deli Marangoz (arkadan takip).\n"
    "3. sc01_sh04 · Kırbaç Süleyman Reis'in Gemiye Binişi: İskele tahtasından kararlı ve gergin adımlarla karanlık güverteye çıkış.\n"
    "4. sc02_sh01 · Kaptan Diyavol Paşa ve Harita: Gerçek alevli çok loş gaz lambası altında solgun kaptanın "
    "parşömen haritada karanlık rotayı çizmesi.\n"
)


def _yaz_json(yol: Path, veri: object) -> Path:
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps(veri, ensure_ascii=False, indent=2), encoding="utf-8")
    return yol


def _yaz_png(yol: Path) -> Path:
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_bytes(_TINY_PNG)
    return yol


def _offline_gonder(_govde: dict) -> dict:
    raise urllib.error.URLError("offline")


def _sk8_film_kur(tmp_path: Path, ad: str = "sk8_film") -> Path:
    film = tmp_path / ad
    for alt in (
        "00_brief",
        "01_bible/referans/karakter",
        "01_bible/referans/mekan",
        "02_senaryo",
        "03_previz/keyframes",
    ):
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
                    "ozet": "Kara fırtına bulutları arasından sızan gümüş dolunay altında Galata Kulesi ve Osmanlı silüeti.",
                    "olay": "Kara fırtına bulutları arasından sızan gümüş dolunay altında Galata Kulesi ve Osmanlı silüeti.",
                    "karakterler": [],
                    "planlar": ["sc01_sh01"],
                },
                {
                    "id": "s02",
                    "no": 2,
                    "baslik": "Deli Marangoz'un Gece Yürüyüşü",
                    "mekan": "galata_streets",
                    "ozet": "Islak Galata taş sokaklarında yalınayak, yırtık kara abasıyla sisten süzülen Deli Marangoz (arkadan takip).",
                    "olay": "Islak Galata taş sokaklarında yalınayak, yırtık kara abasıyla sisten süzülen Deli Marangoz (arkadan takip).",
                    "karakterler": ["deli_marangoz"],
                    "planlar": ["sc01_sh02"],
                },
                {
                    "id": "s04",
                    "no": 4,
                    "baslik": "Kırbaç Süleyman Reis'in Gemiye Binişi",
                    "mekan": "ship_deck",
                    "ozet": "İskele tahtasından kararlı ve gergin adımlarla karanlık güverteye çıkış.",
                    "olay": "İskele tahtasından kararlı ve gergin adımlarla karanlık güverteye çıkış.",
                    "karakterler": ["suleyman_reis"],
                    "planlar": ["sc01_sh04"],
                },
                {
                    "id": "s05",
                    "no": 5,
                    "baslik": "Kaptan Diyavol Paşa ve Harita",
                    "mekan": "captain_quarters",
                    "ozet": "Gerçek alevli çok loş gaz lambası altında solgun kaptanın parşömen haritada karanlık rotayı çizmesi.",
                    "olay": "Gerçek alevli çok loş gaz lambası altında solgun kaptanın parşömen haritada karanlık rotayı çizmesi.",
                    "karakterler": ["diyavol_pasa"],
                    "planlar": ["sc02_sh01"],
                },
            ]
        },
    )
    _yaz_json(
        film / "continuity.json",
        {
            "donem": "17th Century Ottoman setting, period-accurate costumes, architecture, and objects.",
            "characters": {
                "deli_marangoz": {
                    "description": (
                        "Man in his middle years, lean frame, slight stoop in posture, weathered features, "
                        "grim expression, dark eyes, shadowed sockets, dark hair, shoulder length, tanned skin, "
                        "signs of exposure, wearing torn black aba, simple tunic underneath, bare feet, "
                        "hands showing labor marks, black, dark grey, garment edges frayed and uneven"
                    ),
                    "kaynak": "otomatik",
                    "tarif_kaynak": "otomatik",
                    "tr": "Orta yaşlı, ince yapılı, yırtık siyah abasıyla ıslak Galata taş sokaklarından sisle süzülen Usta Marangoz.",
                    "tur": "insan",
                    "ref": "01_bible/referans/karakter/deli_marangoz__sayfa__s42.png",
                },
                "diyavol_pasa": {
                    "description": (
                        "Captain's age, slender, worn frame, slight stoop, gaunt features, weathered skin, "
                        "focused expression, pale, deep-set eyes, intense concentration, short, dark, slightly unkempt hair, "
                        "sallow, wind-beaten complexion, signs of strain, wearing dark, heavy wool coat, fitted breeches, "
                        "leather boots, simple, worn leather boots, long-fingered, stained hands, steady grip, "
                        "deep browns, faded blacks, ochre, captain's ring on left hand"
                    ),
                    "kaynak": "otomatik",
                    "tr": "Solgun kaptan, orta yaşlı, loş odasında titrek gaz lambası altında parşömen haritaya karanlık rotayı çiziyor.",
                    "tur": "insan",
                    "alanlar": {
                        "yas": "captain's age",
                        "yapi": "slender, worn frame, slight stoop",
                        "yuz": "gaunt features, weathered skin, focused expression",
                        "goz": "pale, deep-set eyes, intense concentration",
                        "sac": "short, dark, slightly unkempt hair",
                        "ten": "sallow, wind-beaten complexion, signs of strain",
                        "kiyafet": "dark, heavy wool coat, fitted breeches, leather boots",
                        "ayakkabi": "simple, worn leather boots",
                        "eller": "long-fingered, stained hands, steady grip",
                        "tasinan": "none",
                        "palet": "deep browns, faded blacks, ochre",
                        "ayirt": "captain's ring on left hand",
                    },
                    "alanlar_tr": {
                        "yas": "kaptanın yaşı",
                        "yapi": "ince, yıpranmış yapı, hafif kamburluk",
                        "yuz": "zayıf yüz hatları, yıpranmış cilt, odaklanmış ifade",
                        "goz": "solgun, çukur gözler, yoğun konsantrasyon",
                        "sac": "kısa, koyu, hafif dağınık saç",
                        "ten": "solgun, rüzgârda yıpranmış ten, gerginlik belirtileri",
                        "kiyafet": "koyu, ağır yün cübbe, vücuda oturan pantolonlar, deri botlar",
                        "ayakkabi": "basit, yıpranmış deri botlar",
                        "eller": "uzun parmaklı, lekelenmiş eller, sabit tutuş",
                        "tasinan": "",
                        "palet": "derin kahveler, soluk siyahlar, okra",
                        "ayirt": "soldan yüzük parmağındaki kaptan yüzüğü",
                    },
                    "ref": "01_bible/referans/karakter/diyavol_pasa__sayfa__s42.png",
                },
                "suleyman_reis": {
                    "description": (
                        "Man, sturdy, solid build, upright stance, firm features, set jawline, focused expression, "
                        "steady dark eyes, deep-set gaze, short dark hair, neatly kept, weathered medium tone skin, "
                        "signs of sun exposure, wearing heavy dark wool coat, fitted breeches, leather belt, "
                        "sturdy dark leather boots, worn soles, strong hands, visible calluses, simple ring, "
                        "dark brown, deep red, black, ornate brass buttons on coat cuffs"
                    ),
                    "kaynak": "otomatik",
                    "tr": "Orta yaşlı, kararlı adam, döneme uygun kıyafetlerle iskele tahtasından gergin adımlarla gemiye biniyor.",
                    "tur": "insan",
                    "alanlar": {
                        "yas": "man",
                        "yapi": "sturdy, solid build, upright stance",
                        "yuz": "firm features, set jawline, focused expression",
                        "goz": "steady dark eyes, deep-set gaze",
                        "sac": "short dark hair, neatly kept",
                        "ten": "weathered medium tone skin, signs of sun exposure",
                        "kiyafet": "heavy dark wool coat, fitted breeches, leather belt",
                        "ayakkabi": "sturdy dark leather boots, worn soles",
                        "eller": "strong hands, visible calluses, simple ring",
                        "tasinan": "none",
                        "palet": "dark brown, deep red, black",
                        "ayirt": "ornate brass buttons on coat cuffs",
                    },
                    "alanlar_tr": {
                        "yas": "adam",
                        "yapi": "sağlam, tok yapı, dik duruş",
                        "yuz": "kararlı yüz hatları, belirgin çene hattı, odaklanmış ifade",
                        "goz": "sabit koyu gözler, derin bakış",
                        "sac": "kısa koyu saçlar, düzenli kesim",
                        "ten": "güneşlenmiş orta tonlu ten, yıpranmışlık belirtileri",
                        "kiyafet": "ağır koyu yün ceket, vücuda oturan pantolonlar, deri kemer",
                        "ayakkabi": "sağlam koyu deri botlar, aşınmış tabanlar",
                        "eller": "güçlü eller, belirgin nasırlar, basit yüzük",
                        "tasinan": "",
                        "palet": "koyu kahve, bordo, siyah",
                        "ayirt": "kolyelerde özenli pirinç düğmeler",
                    },
                    "ref": "01_bible/referans/karakter/suleyman_reis__sayfa__s42.png",
                },
            },
            "locations": {
                "galata_streets": {
                    "description": "Wet stone streets of Galata, featuring the silhouette of the Galata Tower and the Bosphorus.",
                    "kaynak": "otomatik",
                    "tr": "Galata Kulesi ve Haliç silüetine sahip ıslak Galata taş sokakları.",
                    "ref": "01_bible/referans/mekan/galata_streets__plaka__s42.png",
                },
                "ship_deck": {
                    "description": "Exterior, open wooden structure, weathered dark wood planks, no people",
                    "tr": "Kalyonun ana güvertesi.",
                },
                "captain_quarters": {
                    "description": "The captain's cabin with dark wood paneling, no people",
                    "tr": "Kaptan kamarası.",
                },
            },
            "objects": {},
            "time_of_day": {},
        },
    )
    _yaz_json(
        film / "03_previz" / "shotlist.json",
        {
            "shots": [
                {
                    "id": "sc01_sh01",
                    "location": "galata_streets",
                    "characters": [],
                    "props": [],
                    "purpose": "1670 Galata ve Haliç Dolunayı",
                },
                {
                    "id": "sc01_sh02",
                    "location": "galata_streets",
                    "characters": ["deli_marangoz"],
                    "props": [],
                    "purpose": "Deli Marangoz'un Gece Yürüyüşü",
                    "notes_tr": "Islak Galata taş sokaklarında yalınayak, yırtık kara abasıyla Deli Marangoz.",
                },
                {
                    "id": "sc01_sh04",
                    "location": "ship_deck",
                    "characters": ["suleyman_reis"],
                    "props": [],
                    "purpose": "Kırbaç Süleyman Reis'in Gemiye Binişi",
                },
                {
                    "id": "sc02_sh01",
                    "location": "captain_quarters",
                    "characters": ["diyavol_pasa"],
                    "props": [],
                    "purpose": "Kaptan Diyavol Paşa ve Harita",
                    "notes_tr": "Loş gaz lambası altında solgun kaptan parşömen haritada karanlık rotayı çizer.",
                },
            ]
        },
    )
    return film


def _temiz_osmanli_kaptan_yaniti() -> dict:
    return {
        "description": (
            "Adult man, slight stoop, gaunt features, weathered skin, focused expression, "
            "pale, deep-set eyes, intense concentration, short, dark, slightly unkempt hair, "
            "sallow, wind-beaten complexion, wearing dark wool Ottoman kaftan over coarse linen entari, "
            "loose dark salvar, woven waist sash, simple worn curved-toe leather boots, "
            "long-fingered stained hands, steady grip, deep browns, faded blacks, ochre, captain's ring on left hand"
        ),
        "tr": (
            "Yetişkin solgun kaptan, hafif kambur duruşlu, yıpranmış tenli, koyu yün Osmanlı kaftanı, "
            "kaba keten entari, bol koyu şalvar, dokuma bel kuşağı ve aşınmış kıvrık burunlu deri çizmeler giyer, "
            "sol elinde kaptan yüzüğü taşır."
        ),
        "alanlar": {
            "yas": "adult man",
            "yapi": "slight stoop",
            "yuz": "gaunt features, weathered skin, focused expression",
            "goz": "pale, deep-set eyes, intense concentration",
            "sac": "short, dark, slightly unkempt hair",
            "ten": "sallow, wind-beaten complexion",
            "kiyafet": "dark wool Ottoman kaftan over coarse linen entari, loose dark salvar, woven waist sash",
            "ayakkabi": "simple worn curved-toe leather boots",
            "eller": "long-fingered, stained hands, steady grip",
            "tasinan": "none",
            "palet": "deep browns, faded blacks, ochre",
            "ayirt": "captain's ring on left hand",
        },
        "alanlar_tr": {
            "yas": "yetişkin adam",
            "yapi": "hafif kamburluk",
            "yuz": "zayıf yüz hatları, yıpranmış cilt, odaklanmış ifade",
            "goz": "solgun, çukur gözler, yoğun konsantrasyon",
            "sac": "kısa, koyu, hafif dağınık saç",
            "ten": "solgun, rüzgârda yıpranmış ten",
            "kiyafet": "kaba keten entari üzerine koyu yün Osmanlı kaftanı, bol koyu şalvar, dokuma bel kuşağı",
            "ayakkabi": "basit aşınmış kıvrık burunlu deri çizmeler",
            "eller": "uzun parmaklı, lekelenmiş eller, sabit tutuş",
            "tasinan": "",
            "palet": "derin kahveler, soluk siyahlar, okra",
            "ayirt": "sol elinde kaptan yüzüğü",
        },
    }


def _sizintili_diyavol_yaniti() -> dict:
    return {
        "description": (
            "Adult man, slight stoop, gaunt features, weathered skin, focused expression, "
            "pale, deep-set eyes, intense concentration, short, dark, slightly unkempt hair, "
            "sallow, wind-beaten complexion, wearing tattered black aba, barefoot, scars, beard, build, "
            "long-fingered, stained hands, steady grip, deep browns, faded blacks, ochre"
        ),
        "tr": "Solgun kaptan, yırtık siyah aba giymiş, çıplak ayaklı, yara izleri, sakal, yapı.",
        "alanlar": {
            "yas": "adult man",
            "yapi": "slight stoop",
            "yuz": "gaunt features, weathered skin, focused expression",
            "goz": "pale, deep-set eyes, intense concentration",
            "sac": "short, dark, slightly unkempt hair",
            "ten": "sallow, wind-beaten complexion",
            "kiyafet": "tattered black aba",
            "ayakkabi": "barefoot",
            "eller": "long-fingered, stained hands, steady grip",
            "tasinan": "none",
            "palet": "deep browns, faded blacks, ochre",
            "ayirt": "scars, beard, build",
        },
    }


# =============================================================================
# P1-a: Karakterler arasi sizinti + uydurma ayirt engeli
# =============================================================================


def test_sk8_p1a_karakter_sizintisi_ve_uydurma_ayirt_oz_denetim_reddeder_ve_yeniden_yazar(tmp_path):
    film = _sk8_film_kur(tmp_path, "sk8_p1a")
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    senaryo = json.loads((film / "02_senaryo" / "senaryo.json").read_text(encoding="utf-8"))
    shots = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))["shots"]

    # 1) Karakter kaynak kaniti yalniz hedef karakterin kendi sahne/planlarindan gelir (baska karakter sizmaz)
    pasa_kanit = td.karakter_kaynagi_topla(
        "diyavol_pasa",
        cont["characters"]["diyavol_pasa"],
        anlatim=OSMANLI_ANLATIM,
        senaryo=senaryo,
        shots=shots,
    )
    assert "diyavol" in pasa_kanit.lower() or "solgun kaptan" in pasa_kanit.lower()
    assert "yalınayak" not in pasa_kanit.lower()
    assert "yırtık kara aba" not in pasa_kanit.lower()

    kardes_kanit = td.diger_karakter_kaynaklari(
        "diyavol_pasa",
        cont,
        anlatim=OSMANLI_ANLATIM,
        senaryo=senaryo,
        shots=shots,
    )
    assert any("yalınayak" in v.lower() or "bare feet" in v.lower() for v in kardes_kanit.values())

    # 2) _tarif_denetim.denetle dogrudan karakter_sizintisi + uydurma_ayirt reddeder
    sizintili = _sizintili_diyavol_yaniti()
    denetim = td.denetle(
        {"desc_en": sizintili["description"], "alanlar": sizintili["alanlar"], "tur": "insan", "tr": sizintili["tr"]},
        tur="insan",
        alanlar=sizintili["alanlar"],
        donem=cont["donem"],
        kardes_kartlar={"deli_marangoz": cont["characters"]["deli_marangoz"]},
        kardes_kaynaklar=kardes_kanit,
        kaynak_tarif=pasa_kanit,
        item_id="diyavol_pasa",
    )
    kurallar = {s["kural"] for s in denetim["sorunlar"]}
    assert denetim["gecti"] is False
    assert "karakter_sizintisi" in kurallar, denetim
    assert "uydurma_ayirt" in kurallar, denetim

    # 3) _DUZELT_LLM_SISTEM baska karaktere ait somut ornekleri (barefoot, tattered black aba) dikte etmez
    sis_low = su._DUZELT_LLM_SISTEM.lower()
    assert "tattered black aba" not in sis_low
    assert "scars, beard, build" not in sis_low

    # 4) kimlik_tarif_duzelt: mock LLM 1. denemede sizintili/uydurma dondurur -> oz-denetim reddeder -> 2. denemede temiz
    cagrilar: list[dict] = []
    kuyruk = iter([_sizintili_diyavol_yaniti(), _temiz_osmanli_kaptan_yaniti()])

    def sahte_gonder(govde: dict) -> dict:
        cagrilar.append(govde)
        return {"choices": [{"message": {"content": json.dumps(next(kuyruk), ensure_ascii=False)}}]}

    res = su.kimlik_tarif_duzelt(film, "diyavol_pasa", grup="characters", onizle=True, gonder=sahte_gonder)
    assert len(cagrilar) == 2
    assert res["degisti"] is True
    yeni_desc = res["yeni"]["description"].lower()
    yeni_alanlar = res["yeni"]["alanlar"]
    assert "tattered black aba" not in yeni_desc
    assert "barefoot" not in yeni_desc
    assert "scars, beard, build" not in yeni_desc
    assert "barefoot" not in yeni_alanlar.get("ayakkabi", "").lower()
    assert "tattered black aba" not in yeni_alanlar.get("kiyafet", "").lower()
    assert "build" != yeni_alanlar.get("ayirt", "").strip().lower()
    assert "scars" not in yeni_alanlar.get("ayirt", "").lower()
    # P2-2: sahte meslek yasi temizlendikten sonra TR metnine kaynaksiz "Orta yaşlı, Yetişkin ..." cift yasi eklenmez
    assert "orta yaşlı, yetişkin" not in res["yeni"]["tr"].lower(), res["yeni"]["tr"]
    assert "orta yaşlı" not in res["yeni"]["tr"].lower(), res["yeni"]["tr"]

    # 4b) Genel sozcukler (ragged, dark, coat, garment) veya hedefin kendi kanitinda gecen ozellik sizinti sayilmaz
    genel_denetim = td.denetle(
        {
            "desc_en": (
                "Adult man, sturdy build, angular weathered face, steady dark eyes, short dark hair, "
                "sun-weathered olive skin, wearing dark wool Ottoman kaftan over ragged linen entari, "
                "loose dark salvar, woven waist sash, worn dark leather boots, calloused hands, dark brown and charcoal, "
                "brass signet ring on left hand"
            ),
            "tur": "insan",
        },
        tur="insan",
        donem=cont["donem"],
        kardes_kaynaklar=kardes_kanit,
        kaynak_tarif=pasa_kanit,
        item_id="diyavol_pasa",
    )
    assert not any(s["kural"] == "karakter_sizintisi" for s in genel_denetim["sorunlar"]), genel_denetim

    # 5) Mock LLM iki denemede de sizintili donerse reddedilir ve temiz deterministik yedek kullanilir
    cagrilar_2: list[dict] = []

    def hep_sizintili(govde: dict) -> dict:
        cagrilar_2.append(govde)
        return {"choices": [{"message": {"content": json.dumps(_sizintili_diyavol_yaniti(), ensure_ascii=False)}}]}

    res_fb = su.kimlik_tarif_duzelt(film, "diyavol_pasa", grup="characters", onizle=True, gonder=hep_sizintili)
    assert len(cagrilar_2) == 2
    assert res_fb["degisti"] is True
    fb_desc = res_fb["yeni"]["description"].lower()
    assert "tattered black aba" not in fb_desc
    assert "barefoot" not in fb_desc
    assert "scars, beard, build" not in fb_desc
    assert "kaftan" in fb_desc


def test_sk8_p1a_karakter_yapilandir_sizinti_ve_uydurma_ayirt_reddeder(tmp_path):
    film = _sk8_film_kur(tmp_path, "sk8_ky_p1a")

    kotu_ky = {
        "tur": "insan",
        "yas": "adult man", "yas_tr": "yetişkin adam",
        "yapi": "slight stoop, medium frame", "yapi_tr": "hafif kambur orta yapı",
        "yuz": "gaunt pale weathered face, focused gaze", "yuz_tr": "solgun zayıf yıpranmış yüz",
        "goz": "pale deep-set eyes, sharp focus", "goz_tr": "solgun çukur gözler",
        "sac": "short dark slightly unkempt hair", "sac_tr": "kısa koyu hafif dağınık saç",
        "ten": "sallow wind-beaten skin, creased pores", "ten_tr": "solgun rüzgârda yıpranmış ten",
        "kiyafet": "tattered black aba cloak over dark linen shirt", "kiyafet_tr": "yırtık kara aba",
        "ayakkabi": "barefoot with weathered calloused feet", "ayakkabi_tr": "yalınayak",
        "eller": "long-fingered stained hands, steady grip", "eller_tr": "uzun parmaklı lekeli eller",
        "tasinan": "none", "tasinan_tr": "yok",
        "palet": "deep browns, faded blacks, ochre", "palet_tr": "koyu kahve, soluk siyah, okra",
        "ayirt": "scars, beard, build", "ayirt_tr": "yara izleri, sakal, yapı",
        "onerilen_alanlar": ["goz", "palet"],
        "ayiklanan": [],
    }
    temiz_ky = {
        **kotu_ky,
        "kiyafet": "dark wool Ottoman kaftan over coarse linen entari, woven waist sash, loose dark salvar",
        "kiyafet_tr": "kaba keten entari üzerine koyu yün Osmanlı kaftanı, dokuma bel kuşağı, bol koyu şalvar",
        "ayakkabi": "simple worn dark brown curved-toe leather boots",
        "ayakkabi_tr": "basit aşınmış koyu kahverengi kıvrık burunlu deri çizmeler",
        "ayirt": "tarnished brass captain's signet ring on left hand",
        "ayirt_tr": "sol elde eskitilmiş pirinç kaptan mühür yüzüğü",
    }

    cagrilar: list[dict] = []
    kuyruk = iter([kotu_ky, temiz_ky])

    def gonder(govde: dict) -> dict:
        cagrilar.append(govde)
        return {"choices": [{"message": {"content": json.dumps(next(kuyruk), ensure_ascii=False)}}]}

    cikti = ky.yapilandir(
        "Solgun kaptan Diyavol Paşa, loş kamarasında haritada rota çizen Osmanlı kaptanı.",
        film_dir=film,
        item_id="diyavol_pasa",
        gonder=gonder,
    )
    assert len(cagrilar) == 2
    assert "tattered black aba" not in cikti["text"].lower()
    assert "barefoot" not in cikti["text"].lower()
    assert "scars, beard, build" not in cikti["text"].lower()
    assert "kaftan" in cikti["text"].lower()


# =============================================================================
# P1-b: Uydurma temizligi no-op + rapor-sonuc tutarliligi + otomatik_duzeltilemedi
# =============================================================================


def test_sk8_p1b_deli_marangoz_uyari_ve_duzeltici_ortak_kaynak_kullanir_ve_uyariyi_kapatir(tmp_path):
    film = _sk8_film_kur(tmp_path, "sk8_p1b_marangoz")

    # 1) Baslangicta donem_uyarilari deli_marangoz icin uydurma_nitelik verir (ve "ince yapili" kaynak sanilmaz!)
    uy_once = [u for u in td.donem_uyarilari_hesapla(film) if u["kimlik"] == "deli_marangoz"]
    assert uy_once, "deli_marangoz icin aktif uydurma_nitelik uyarisi beklenir"
    assert all(u["kod"] == "uydurma_nitelik" for u in uy_once)
    # "ince yapili" LLM tr alani yanlis sekilde iri-yari celiskisi uretmemeli
    assert not any("yapı çelişkisi" in u["mesaj"].lower() for u in uy_once), uy_once

    # 2) Onizleme no-op DONMEZ; middle years + lean frame gercekten temizlenir, yalinayak + torn black aba korunur
    onizle = su.kimlik_tarif_duzelt(film, "deli_marangoz", grup="characters", onizle=True, gonder=_offline_gonder)
    assert onizle["degisti"] is True
    assert onizle["otomatik_duzeltilemedi"] is False
    assert onizle["elle_duzenle_mesaji"] == ""
    yeni_desc = onizle["yeni"]["description"].lower()
    assert "middle years" not in yeni_desc
    assert "lean frame" not in yeni_desc
    assert "lean" not in yeni_desc
    assert "torn black aba" in yeni_desc
    assert "bare feet" in yeni_desc
    assert "orta yaşlı" not in onizle["yeni"]["tr"].lower()
    assert "ince yapılı" not in onizle["yeni"]["tr"].lower()

    # 3) Uygulandiginda ayni denetimde deli_marangoz uyarisi tamamen kaybolur
    uyg = su.kimlik_tarif_duzelt(
        film,
        "deli_marangoz",
        grup="characters",
        onizle=False,
        aday_token=onizle["aday_token"],
        if_match=onizle["onceki_imza"],
    )
    assert uyg["yazildi"] is True
    assert not any(u["kimlik"] == "deli_marangoz" for u in uyg["donem_uyarilari"]), uyg["donem_uyarilari"]

    # 4) P2-1: ref kilitlenip kaynak="yonetmen" yazildiginda bile (tarif_kaynak="otomatik" veya bos)
    #    LLM uretimi tr alani yonetmen kaynak kaniti sanilmaz ve uydurma temizligi baypas edilmez!
    film_ref = _sk8_film_kur(tmp_path, "sk8_p1b_ref_kilit")
    for tk in ("otomatik", ""):
        cont_ref = json.loads((film_ref / "continuity.json").read_text(encoding="utf-8"))
        dm_ref = cont_ref["characters"]["deli_marangoz"]
        dm_ref["kaynak"] = "yonetmen"
        if tk:
            dm_ref["tarif_kaynak"] = tk
        else:
            dm_ref.pop("tarif_kaynak", None)
        _yaz_json(film_ref / "continuity.json", cont_ref)
        uy_ref = [u for u in td.donem_uyarilari_hesapla(film_ref) if u["kimlik"] == "deli_marangoz"]
        assert uy_ref and all(u["kod"] == "uydurma_nitelik" for u in uy_ref), (tk, uy_ref)
        pre_ref = su.kimlik_tarif_duzelt(film_ref, "deli_marangoz", grup="characters", onizle=True, gonder=_offline_gonder)
        assert pre_ref["degisti"] is True, tk
        assert "middle years" not in pre_ref["yeni"]["description"].lower()
        assert "lean" not in pre_ref["yeni"]["description"].lower()


def test_sk8_p1b_diyavol_pasa_worn_frame_gercekten_temizlenir_ve_rapor_sonuc_tutarli(tmp_path):
    film = _sk8_film_kur(tmp_path, "sk8_p1b_rapor")

    # 1) Deterministik yolda slender + worn frame tamamen kaldirilir (ne description ne alanlar.yapi icinde kalir)
    res_off = su.kimlik_tarif_duzelt(film, "diyavol_pasa", grup="characters", onizle=True, gonder=_offline_gonder)
    assert res_off["degisti"] is True
    assert "worn frame" not in res_off["yeni"]["description"].lower()
    assert "slender" not in res_off["yeni"]["description"].lower()
    assert "captain's age" not in res_off["yeni"]["description"].lower()
    assert "worn frame" not in res_off["yeni"]["alanlar"].get("yapi", "").lower()
    assert "slender" not in res_off["yeni"]["alanlar"].get("yapi", "").lower()

    # 2) Mock LLM sonuc icinde "worn frame" ifadesini geri getirirse duzeltmeler ASLA "worn frame temizlendi" diyemez!
    worn_tutan = _temiz_osmanli_kaptan_yaniti()
    worn_tutan["description"] = "Adult man, worn frame, slight stoop, " + worn_tutan["description"].split(", ", 2)[2]
    worn_tutan["alanlar"]["yapi"] = "worn frame, slight stoop"

    res_llm = su.kimlik_tarif_duzelt(
        film,
        "diyavol_pasa",
        grup="characters",
        onizle=True,
        gonder=lambda _g: {"choices": [{"message": {"content": json.dumps(worn_tutan, ensure_ascii=False)}}]},
    )
    assert res_llm["degisti"] is True
    assert "worn frame" in res_llm["yeni"]["description"].lower()
    for not_satir in res_llm["duzeltmeler"]:
        if "temizlendi" in not_satir.lower():
            assert "worn frame" not in not_satir.lower(), f"Hala duran ifade temizlendi diye raporlandi: {not_satir}"


def test_sk8_p1b_aktif_uyari_duzeltilemiyorsa_otomatik_duzeltilemedi_doner(tmp_path):
    film = _sk8_film_kur(tmp_path, "sk8_p1b_unfixable")
    # 1) Film metninde hem Halic hem Bogaz geciyor, bagsiz mekan -> yer_adi_celiskisi aktif ama otomatik duzeltilemez
    (film / "00_brief" / "anlatim.md").write_text(
        "İlk sahne Galata ve Haliç kıyısında.\nSon sahne Boğaz açıklarında.\n",
        encoding="utf-8",
    )
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    cont["locations"]["sahil_yolu"] = {
        "description": "Galata streets above the Bosphorus, no people.",
        "tr": "Taş sahil sokakları.",
        "ref": "01_bible/referans/mekan/sahil_yolu__plaka__s42.png",
    }
    _yaz_json(film / "continuity.json", cont)
    _yaz_json(film / "02_senaryo" / "senaryo.json", {"sahneler": []})
    _yaz_json(film / "03_previz" / "shotlist.json", {"shots": []})

    uy = [u for u in td.donem_uyarilari_hesapla(film) if u["kimlik"] == "sahil_yolu"]
    assert uy, "sahil_yolu icin yer_adi_celiskisi uyarisi beklenir"

    onizle = su.kimlik_tarif_duzelt(film, "sahil_yolu", grup="locations", onizle=True)
    assert onizle["degisti"] is False
    assert onizle["otomatik_duzeltilemedi"] is True
    assert onizle["elle_duzenle_mesaji"] == "Otomatik düzeltilemedi, elle düzenle."
    assert onizle["uyari"] == ""
    assert onizle["etkilenen_kare_sayisi"] == 0
    assert onizle["etkilenen_kareler"] == []


# =============================================================================
# P2: No-op uygula & kilitli kimlik bayatlik korumasi
# =============================================================================


def test_sk8_p2_kilitli_kimlikte_noop_onizle_ve_uygula_bayatlik_ve_yedek_uretmez(tmp_path):
    film = _sk8_film_kur(tmp_path, "sk8_p2_noop")
    cont_yol = film / "continuity.json"
    sl_yol = film / "03_previz" / "shotlist.json"
    ref_rel = "01_bible/referans/karakter/temiz_kaptan__sayfa__s42.png"
    kf_rel = "03_previz/keyframes/sc09_sh01__ref__s42.png"
    _yaz_png(film / ref_rel)
    _yaz_png(film / kf_rel)

    cont = json.loads(cont_yol.read_text(encoding="utf-8"))
    cont["characters"]["temiz_kaptan"] = {
        "description": (
            "Adult man, sturdy build, weathered face, dark wool Ottoman kaftan over coarse linen entari, "
            "woven waist sash, loose dark salvar, worn curved-toe leather boots"
        ),
        "tr": "Temiz Kaptan",
        "tur": "insan",
        "kilitli": True,
        "ref": ref_rel,
    }
    _yaz_json(cont_yol, cont)
    sh = {
        "id": "sc09_sh01",
        "location": "ship_deck",
        "characters": ["temiz_kaptan"],
        "props": [],
        "keyframe": kf_rel,
        "keyframe_kilitli": True,
    }
    sh["keyframe_girdi_imzasi"] = pb.keyframe_girdi_imzasi(sh, cont)
    _yaz_json(sl_yol, {"shots": [sh]})

    cont_once = cont_yol.read_bytes()
    sl_once = sl_yol.read_bytes()

    # 1) Onizleme: degisti=False -> uyari "", etkilenen_kare_sayisi 0, etkilenen_kareler [], otomatik_duzeltilemedi False
    onizle = su.kimlik_tarif_duzelt(film, "temiz_kaptan", grup="characters", onizle=True, gonder=_offline_gonder)
    assert onizle["degisti"] is False
    assert onizle["kilitli"] is True
    assert onizle["uyari"] == ""
    assert "bayat" not in onizle["uyari"].lower()
    assert onizle["etkilenen_kare_sayisi"] == 0
    assert onizle["etkilenen_kareler"] == []
    assert onizle["karar_a_bayat"] is False
    assert onizle["otomatik_duzeltilemedi"] is False
    assert onizle["elle_duzenle_mesaji"] == ""

    # 2) Uygulama (gecerli aday_token ile): disk degismez, yedek olusmaz, ref_bayat / keyframe_bayat ASLA True olmaz
    uyg = su.kimlik_tarif_duzelt(
        film,
        "temiz_kaptan",
        grup="characters",
        onizle=False,
        aday_token=onizle["aday_token"],
        if_match=onizle["onceki_imza"],
    )
    assert uyg["yazildi"] is False
    assert uyg["degisti"] is False
    assert uyg["yedek"] == ""
    assert uyg["uyari"] == ""
    assert uyg["etkilenen_kare_sayisi"] == 0
    assert uyg["etkilenen_kareler"] == []
    assert cont_yol.read_bytes() == cont_once
    assert sl_yol.read_bytes() == sl_once
    assert list(film.glob("continuity.json.*.v1.bak")) == []
    cont_son = json.loads(cont_yol.read_text(encoding="utf-8"))
    sl_son = json.loads(sl_yol.read_text(encoding="utf-8"))
    assert not cont_son["characters"]["temiz_kaptan"].get("ref_bayat")
    assert not sl_son["shots"][0].get("keyframe_bayat")


# =============================================================================
# P3: TR eslesmesi & alanlar_tr senkronizasyonu + dogru duzeltme metni
# =============================================================================


def test_sk8_p3_galata_streets_tr_siluet_eklenir_ve_duzeltme_metni_eklendi_der(tmp_path):
    film = _sk8_film_kur(tmp_path, "sk8_p3_galata")

    onizle = su.kimlik_tarif_duzelt(film, "galata_streets", grup="locations", onizle=True)
    assert onizle["degisti"] is True
    assert "golden horn" in onizle["yeni"]["description"].lower()
    assert "domes" in onizle["yeni"]["description"].lower()
    assert "minarets" in onizle["yeni"]["description"].lower()

    # TR metni de yeni eklenen kubbe/minareli tarihi Osmanli siluetini tasir
    yeni_tr_low = onizle["yeni"]["tr"].lower()
    assert "haliç" in yeni_tr_low
    assert "kubbe" in yeni_tr_low and "minare" in yeni_tr_low
    assert "osmanlı" in yeni_tr_low

    # Yeni eklendigi icin "korundu" degil "eklendi" yazmali
    siluet_notlari = [n for n in onizle["duzeltmeler"] if "silüet" in n.lower()]
    assert siluet_notlari, onizle["duzeltmeler"]
    assert all("eklendi" in n.lower() for n in siluet_notlari), siluet_notlari
    assert not any("korundu" in n.lower() for n in siluet_notlari), siluet_notlari

    # Zaten kubbe/minare iceren temiz mekanda "eklendi" yazilmaz ve no-op doner
    duz_zaten, not_zaten = md.mekan_duzelt(
        "Wet stone streets of Galata, Galata Tower, Golden Horn (Halic), historic Ottoman skyline with domes and minarets.",
        kimlik_metni="Galata Kulesi ve Haliç silüeti",
        bagli_metin="Galata Kulesi ve Haliç dolunayı, Osmanlı silüeti.",
        donem="1670 Ottoman Istanbul",
        dil="en",
        loc_id="galata_streets",
    )
    assert not not_zaten
    assert "domes" in duz_zaten.lower()


def test_sk8_p3_suleyman_reis_tr_yas_korunur_ve_alanlar_tr_avrupa_kalintisi_birakmaz(tmp_path):
    film = _sk8_film_kur(tmp_path, "sk8_p3_suleyman")

    # 1) Mock LLM: alanlar_tr donmuyor ve tr icinde "Orta yaşlı" bilgisini dusuruyor (tam V03 kaniti!)
    eksik_llm_yanit = {
        "description": (
            "Man, sturdy, solid build, upright stance, firm features, set jawline, focused expression, "
            "steady dark eyes, deep-set gaze, short dark hair, weathered medium tone skin, signs of sun exposure, "
            "wearing aba cloak, shalwar, leather belt, dark leather boots, strong hands, visible calluses, "
            "simple ring, dark brown, deep red, black"
        ),
        "tr": (
            "Adam, sağlam, güçlü yapılı, dik duruş, kararlı yüz hatları, odaklanmış ifade, "
            "aba cübbe, şalvar, deri kemer, koyu deri botlar."
        ),
        "alanlar": {
            "yas": "man",
            "yapi": "sturdy, solid build, upright stance",
            "yuz": "firm features, set jawline, focused expression",
            "goz": "steady dark eyes, deep-set gaze",
            "sac": "short dark hair",
            "ten": "weathered medium tone skin, signs of sun exposure",
            "kiyafet": "aba cloak, shalwar, leather belt",
            "ayakkabi": "dark leather boots",
            "eller": "strong hands, visible calluses, simple ring",
            "tasinan": "none",
            "palet": "dark brown, deep red, black",
            "ayirt": "none",
        },
    }

    res_llm = su.kimlik_tarif_duzelt(
        film,
        "suleyman_reis",
        grup="characters",
        onizle=True,
        gonder=lambda _g: {"choices": [{"message": {"content": json.dumps(eksik_llm_yanit, ensure_ascii=False)}}]},
    )
    assert res_llm["degisti"] is True
    # TR metni gecerli "Orta yaşlı" bilgisini korur ve yeni Osmanli kiyafetini tasir
    assert "orta yaşlı" in res_llm["yeni"]["tr"].lower(), res_llm["yeni"]["tr"]
    assert "aba" in res_llm["yeni"]["tr"].lower() and "şalvar" in res_llm["yeni"]["tr"].lower()
    # alanlar_tr eski Avrupa giyim/dugme kalintilarini tasimaz!
    alan_tr = res_llm["yeni"].get("alanlar_tr") or {}
    kiyafet_tr_low = alan_tr.get("kiyafet", "").lower()
    ayirt_tr_low = alan_tr.get("ayirt", "").lower()
    assert "yün ceket" not in kiyafet_tr_low and "pantolon" not in kiyafet_tr_low, alan_tr
    assert "aba" in kiyafet_tr_low and "şalvar" in kiyafet_tr_low, alan_tr
    assert "pirinç düğme" not in ayirt_tr_low, alan_tr
    assert ayirt_tr_low == "", alan_tr

    # 2) Cevrimdisi deterministik yolda da alanlar_tr ve tr senkron guncellenir
    res_off = su.kimlik_tarif_duzelt(film, "suleyman_reis", grup="characters", onizle=True, gonder=_offline_gonder)
    assert res_off["degisti"] is True
    off_tr = res_off["yeni"]["tr"].lower()
    off_alan_tr = res_off["yeni"].get("alanlar_tr") or {}
    assert "orta yaşlı" in off_tr
    assert "yün ceket" not in off_alan_tr.get("kiyafet", "").lower()
    assert "pantolon" not in off_alan_tr.get("kiyafet", "").lower()
    assert "kaftan" in off_alan_tr.get("kiyafet", "").lower()
    assert "şalvar" in off_alan_tr.get("kiyafet", "").lower()
    assert "pirinç düğme" not in off_alan_tr.get("ayirt", "").lower()
    for metin in (res_off["yeni"]["tr"], *off_alan_tr.values(), *res_off["duzeltmeler"]):
        assert "\u2014" not in metin
        assert "adeta" not in metin.lower()
        assert "büyüleyici" not in metin.lower()


# =============================================================================
# P1-a (3-kanal TR sizinti + Uygula savunma derinligi - Codex Varyant a & b)
# =============================================================================


def test_sk8_p1a_tr_ve_alanlar_tr_sizintisi_onizleme_reddeder_ve_uygula_engeller(tmp_path):
    film = _sk8_film_kur(tmp_path, "sk8_p1a_3kanal")
    cont_yol = film / "continuity.json"
    cont = json.loads(cont_yol.read_text(encoding="utf-8"))
    senaryo = json.loads((film / "02_senaryo" / "senaryo.json").read_text(encoding="utf-8"))
    shots = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))["shots"]
    pasa_kanit = td.karakter_kaynagi_topla(
        "diyavol_pasa", cont["characters"]["diyavol_pasa"], anlatim=OSMANLI_ANLATIM, senaryo=senaryo, shots=shots,
    )
    kardes_kanit = td.diger_karakter_kaynaklari(
        "diyavol_pasa", cont, anlatim=OSMANLI_ANLATIM, senaryo=senaryo, shots=shots,
    )

    temiz = _temiz_osmanli_kaptan_yaniti()

    # 1) Codex Varyant (a): EN description + alanlar temiz, yalniz tr sizintili (aksanli + aksansiz/es anlam + BUYUK HARF)
    for bozuk_tr in (
        "Yalınayak, yırtık kara aba giymiş solgun kaptan.",
        "Ciplak ayakli, parcalanmis siyah aba ile solgun kaptan.",
        "ÇIPLAK AYAKLI, YIRTIK SİYAH ABA GİYMİŞ SOLGUN KAPTAN.",
    ):
        varyant_a = {**temiz, "tr": bozuk_tr}
        den_a = td.denetle(
            {
                "desc_en": varyant_a["description"],
                "alanlar": varyant_a["alanlar"],
                "alanlar_tr": varyant_a["alanlar_tr"],
                "tur": "insan",
                "tr": varyant_a["tr"],
            },
            tur="insan",
            alanlar=varyant_a["alanlar"],
            alanlar_tr=varyant_a["alanlar_tr"],
            donem=cont["donem"],
            kardes_kaynaklar=kardes_kanit,
            kaynak_tarif=pasa_kanit,
            item_id="diyavol_pasa",
            desc_tr=varyant_a["tr"],
        )
        assert den_a["gecti"] is False, bozuk_tr
        assert any(s["kural"] == "karakter_sizintisi" for s in den_a["sorunlar"]), (bozuk_tr, den_a)

    # Kendi ozelligi olan kardes (deli_marangoz) icin TR/alanlar_tr sizinti yanlis pozitif uretmez
    mar_kanit = td.karakter_kaynagi_topla(
        "deli_marangoz", cont["characters"]["deli_marangoz"], anlatim=OSMANLI_ANLATIM, senaryo=senaryo, shots=shots,
    )
    mar_kardes = td.diger_karakter_kaynaklari(
        "deli_marangoz", cont, anlatim=OSMANLI_ANLATIM, senaryo=senaryo, shots=shots,
    )
    assert td.karakter_sizintilari(
        {
            "description": "Adult man, wearing tattered black wool aba, barefoot",
            "tr": "Yalınayak, yırtık kara aba giymiş Deli Marangoz.",
            "alanlar": {"kiyafet": "tattered black wool aba", "ayakkabi": "barefoot"},
            "alanlar_tr": {"kiyafet": "yırtık kara aba", "ayakkabi": "yalınayak"},
        },
        kardes_kaynaklar=mar_kardes,
        kaynak_tarif=mar_kanit,
        item_id="deli_marangoz",
        tur="insan",
    ) == []

    # Onizlemede 1. deneme Varyant (a) -> oz-denetim reddeder -> 2. denemede temiz TR kabul edilir
    cagri_a: list[dict] = []
    kuyruk_a = iter([{**temiz, "tr": "Yalınayak, yırtık kara aba giymiş solgun kaptan."}, temiz])

    def gonder_a(govde: dict) -> dict:
        cagri_a.append(govde)
        return {"choices": [{"message": {"content": json.dumps(next(kuyruk_a), ensure_ascii=False)}}]}

    res_a = su.kimlik_tarif_duzelt(film, "diyavol_pasa", grup="characters", onizle=True, gonder=gonder_a)
    assert len(cagri_a) == 2
    assert "yalınayak" not in res_a["yeni"]["tr"].lower()
    assert "yırtık kara aba" not in res_a["yeni"]["tr"].lower()

    # 2) Codex Varyant (b): EN + tr temiz, yalniz alanlar_tr sizintili
    varyant_b = {
        **temiz,
        "alanlar_tr": {
            **temiz["alanlar_tr"],
            "ayakkabi": "yalınayak",
            "kiyafet": "yırtık kara aba",
        },
    }
    den_b = td.denetle(
        {
            "desc_en": varyant_b["description"],
            "alanlar": varyant_b["alanlar"],
            "alanlar_tr": varyant_b["alanlar_tr"],
            "tur": "insan",
            "tr": varyant_b["tr"],
        },
        tur="insan",
        alanlar=varyant_b["alanlar"],
        alanlar_tr=varyant_b["alanlar_tr"],
        donem=cont["donem"],
        kardes_kaynaklar=kardes_kanit,
        kaynak_tarif=pasa_kanit,
        item_id="diyavol_pasa",
        desc_tr=varyant_b["tr"],
    )
    assert den_b["gecti"] is False
    assert any(s["kural"] == "karakter_sizintisi" for s in den_b["sorunlar"]), den_b

    cagri_b: list[dict] = []
    kuyruk_b = iter([varyant_b, temiz])

    def gonder_b(govde: dict) -> dict:
        cagri_b.append(govde)
        return {"choices": [{"message": {"content": json.dumps(next(kuyruk_b), ensure_ascii=False)}}]}

    res_b = su.kimlik_tarif_duzelt(film, "diyavol_pasa", grup="characters", onizle=True, gonder=gonder_b)
    assert len(cagri_b) == 2
    alan_tr_b = res_b["yeni"].get("alanlar_tr") or {}
    assert "yalınayak" not in alan_tr_b.get("ayakkabi", "").lower()
    assert "yırtık kara aba" not in alan_tr_b.get("kiyafet", "").lower()

    # 3) Uygula savunma derinligi: gecerli aday_token ile saklanmis sizintili aday (hem Varyant a hem Varyant b)
    #    diske HIC yazmadan ve yedek almadan OneriHatasi(409/422) ile reddedilir!
    cont_once = cont_yol.read_bytes()
    imza = su.kimlik_imzasi("characters", "diyavol_pasa", cont["characters"]["diyavol_pasa"])
    eski_g = su._kayit_gorunumu(cont["characters"]["diyavol_pasa"])

    for etiket, kotu_yeni in (
        ("varyant_a", {**temiz, "tr": "Yalınayak, yırtık kara aba giymiş solgun kaptan."}),
        ("varyant_b", varyant_b),
        ("varyant_c_en", {**temiz, "description": f"{temiz['description']}, tattered black aba, barefoot"}),
    ):
        tok = su._aday_token_hesapla("characters", "diyavol_pasa", imza, kotu_yeni)
        su._aday_kaydet(
            film,
            "characters",
            "diyavol_pasa",
            onceki_imza=imza,
            aday_token=tok,
            degisti=True,
            eski=eski_g,
            yeni_gorunum=kotu_yeni,
            duzeltmeler=["test"],
        )
        try:
            su.kimlik_tarif_duzelt(
                film,
                "diyavol_pasa",
                grup="characters",
                onizle=False,
                aday_token=tok,
                if_match=imza,
            )
            raise AssertionError(f"{etiket}: sizintili aday uygulamada reddedilmeliydi")
        except su.OneriHatasi as exc:
            assert exc.kod in (409, 422), (etiket, exc.kod, exc.mesaj)
            assert "sızıntı" in exc.mesaj.lower() or "önizle" in exc.mesaj.lower(), exc.mesaj
        assert cont_yol.read_bytes() == cont_once, etiket
        assert list(film.glob("continuity.json.*.v1.bak")) == [], etiket

    # 4) Cevrimdisi / disk uzerinde yalniz TR & alanlar_tr sizintisi: uyari verir ve offline onizlemede temizler
    cont_tr_sizinti = json.loads(cont_yol.read_text(encoding="utf-8"))
    cont_tr_sizinti["characters"]["diyavol_pasa"].update({
        "description": temiz["description"],
        "alanlar": temiz["alanlar"],
        "tr": "Yalınayak, yırtık kara aba giymiş solgun kaptan.",
        "alanlar_tr": {
            **temiz["alanlar_tr"],
            "ayakkabi": "yalınayak",
            "kiyafet": "yırtık kara aba",
        },
    })
    cont_yol.write_text(json.dumps(cont_tr_sizinti, ensure_ascii=False, indent=2), encoding="utf-8")

    uy_tr = [u for u in td.donem_uyarilari_hesapla(film) if u["kimlik"] == "diyavol_pasa"]
    assert any(u["kod"] == "karakter_sizintisi" for u in uy_tr), uy_tr

    def cevrimdisi(_govde: dict) -> dict:
        raise urllib.error.URLError("offline")

    res_off = su.kimlik_tarif_duzelt(film, "diyavol_pasa", grup="characters", onizle=True, gonder=cevrimdisi)
    assert res_off["degisti"] is True
    assert "yalınayak" not in res_off["yeni"]["tr"].lower()
    assert "yırtık kara aba" not in res_off["yeni"]["tr"].lower()
    assert "yalınayak" not in (res_off["yeni"].get("alanlar_tr") or {}).get("ayakkabi", "").lower()
    assert "yırtık kara aba" not in (res_off["yeni"].get("alanlar_tr") or {}).get("kiyafet", "").lower()
    assert res_off["duzeltmeler"], res_off
