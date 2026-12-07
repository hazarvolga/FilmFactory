"""PAKET SK-9 TDD testleri:
- P1: Kimlik / plan karismasi (plan eylemi/kompozisyon/kamera/isik reddi + kiyafet katmani korunumu)
- P1: Alan dolgu degerleri ("Not specified", "Not visible", "none", "(boş)" vb.) bos "" olur
- P2: Rol sozcugu yanlis pozitif (terfi edilmis kimlik id/etiket/yeni_oneriler kaniti + "cabin boy"/"cabin" korunumu)
- P2: Donem kostumu sizinti sayilmaz (mico ciplak ayak/yemeni -> karakter_sizintisi yok; diyavol_pasa 3 kanal sizintisi reddedilir)
- P3: TR tutarliligi (EN entari -> TR entari, kaftan degil; diyavol_pasa kaynaksiz "orta yaşlı" kalkar, suleyman_reis kaynakli korunur)

Tum testler tmp_path ve mock LLM (`gonder`) ile calisir; canli Filmler/, GPU, FLUX, H3 veya MLX-Serve cagrisi yoktur.
"""
from __future__ import annotations

import json
import sys
import urllib.error
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _karakter_yapilandir as ky  # noqa: E402
import _kart_profil as kp  # noqa: E402
import _sureklilik as su  # noqa: E402
import _tarif_denetim as td  # noqa: E402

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
    "1. sc01_sh02 · Deli Marangoz: Islak Galata taş sokaklarında yalınayak, yırtık kara abasıyla "
    "sisten süzülen Deli Marangoz.\n"
    "2. sc01_sh04 · Süleyman Reis: Orta yaşlı, kararlı Süleyman Reis iskele tahtasından karanlık güverteye çıkar.\n"
    "3. sc02_sh01 · Kaptan Diyavol Paşa: Loş gaz lambası altında solgun kaptan parşömen haritada karanlık rotayı çizer.\n"
    "4. sc03_sh06 · Alacakaranlık Sisinde Boru: Genç çocuk alacakaranlık sisinde pirinç boruyu dudaklarına götürür.\n"
)

MICO_ESKI_DESC = (
    "Young cabin boy wearing coarse dark linen entari tunic, woven woolen waist sash, "
    "loose dark salvar, weathered bare feet or worn leather yemeni"
)


def _yaz_json(yol: Path, veri: object) -> Path:
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps(veri, ensure_ascii=False, indent=2), encoding="utf-8")
    return yol


def _offline_gonder(_govde: dict) -> dict:
    raise urllib.error.URLError("offline")


def _sk9_film_kur(tmp_path: Path, ad: str = "sk9_film", *, mico_kayit: dict | None = None) -> Path:
    film = tmp_path / ad
    for alt in ("00_brief", "01_bible", "02_senaryo", "03_previz"):
        (film / alt).mkdir(parents=True, exist_ok=True)
    (film / "00_brief" / "brief.md").write_text(OSMANLI_BRIEF, encoding="utf-8")
    (film / "00_brief" / "anlatim.md").write_text(OSMANLI_ANLATIM, encoding="utf-8")
    _yaz_json(film / "onaylar.json", {"hat_surumu": "2.6", "onaylar": {}, "atlamalar": []})
    _yaz_json(
        film / "02_senaryo" / "senaryo.json",
        {
            "yeni_oneriler": [
                {
                    "tur": "karakter",
                    "ad": "Miço",
                    "neden": "Pirinç boruyu çalan genç denizci çocuk (cabin boy).",
                }
            ],
            "sahneler": [
                {
                    "id": "s02",
                    "no": 2,
                    "baslik": "Deli Marangoz",
                    "mekan": "galata_streets",
                    "ozet": "Islak Galata taş sokaklarında yalınayak, yırtık kara abasıyla Deli Marangoz.",
                    "olay": "Islak Galata taş sokaklarında yalınayak, yırtık kara abasıyla Deli Marangoz.",
                    "karakterler": ["deli_marangoz"],
                    "planlar": ["sc01_sh02"],
                },
                {
                    "id": "s04",
                    "no": 4,
                    "baslik": "Süleyman Reis",
                    "mekan": "ship_deck",
                    "ozet": "Orta yaşlı, kararlı Süleyman Reis güverteye çıkar.",
                    "olay": "Orta yaşlı, kararlı Süleyman Reis güverteye çıkar.",
                    "karakterler": ["suleyman_reis"],
                    "planlar": ["sc01_sh04"],
                },
                {
                    "id": "s05",
                    "no": 5,
                    "baslik": "Kaptan Diyavol Paşa",
                    "mekan": "captain_cabin",
                    "ozet": "Loş gaz lambası altında solgun kaptan parşömen haritada karanlık rotayı çizer.",
                    "olay": "Loş gaz lambası altında solgun kaptan parşömen haritada karanlık rotayı çizer.",
                    "karakterler": ["diyavol_pasa"],
                    "planlar": ["sc02_sh01"],
                },
                {
                    "id": "s06",
                    "no": 6,
                    "baslik": "Alacakaranlık Borusu",
                    "mekan": "ship_deck",
                    "ozet": "Alacakaranlık sisinde genç çocuk pirinç boruyu dudaklarına götürür.",
                    "olay": "Alacakaranlık sisinde genç çocuk pirinç boruyu dudaklarına götürür.",
                    "karakterler": ["mico"],
                    "planlar": ["sc03_sh06"],
                    "yeni_oneriler": [
                        {
                            "tur": "karakter",
                            "ad": "Miço",
                            "neden": "Alacakaranlık sisinde pirinç boruyu üfleyen genç miço.",
                        }
                    ],
                },
            ],
        },
    )
    mico_varsayilan = {
        "description": MICO_ESKI_DESC,
        "tr": "Miço",
        "kaynak": "senaryo_terfi",
        "not": "Alacakaranlık sisinde pirinç boruyu üfleyen genç miço.",
        "tur": "insan",
    }
    _yaz_json(
        film / "continuity.json",
        {
            "donem": "17th Century Ottoman setting, period-accurate costumes, architecture, and objects.",
            "characters": {
                "deli_marangoz": {
                    "description": (
                        "Adult man, slight stoop, weathered face, grim expression, dark eyes, shoulder-length dark hair, "
                        "tanned skin, wearing torn black wool aba over coarse linen entari, barefoot with weathered bare feet, "
                        "calloused hands, charcoal and black palette"
                    ),
                    "tr": "Yalınayak, yırtık kara yün aba giymiş Deli Marangoz.",
                    "kaynak": "otomatik",
                    "tur": "insan",
                },
                "diyavol_pasa": {
                    "description": (
                        "Captain's age, slender, worn frame, slight stoop, gaunt features, weathered skin, "
                        "focused expression, pale deep-set eyes, short dark hair, sallow wind-beaten complexion, "
                        "wearing dark heavy wool coat, fitted breeches, simple worn leather boots, "
                        "long-fingered stained hands, deep browns and ochre, captain's ring on left hand"
                    ),
                    "tr": "Solgun kaptan, orta yaşlı, loş kamarasında haritada rota çiziyor.",
                    "kaynak": "otomatik",
                    "tur": "insan",
                    "alanlar": {
                        "yas": "captain's age",
                        "yapi": "slender, worn frame, slight stoop",
                        "yuz": "gaunt features, weathered skin, focused expression",
                        "goz": "pale deep-set eyes",
                        "sac": "short dark hair",
                        "ten": "sallow wind-beaten complexion",
                        "kiyafet": "dark heavy wool coat, fitted breeches",
                        "ayakkabi": "simple worn leather boots",
                        "eller": "long-fingered stained hands",
                        "tasinan": "none",
                        "palet": "deep browns, ochre",
                        "ayirt": "captain's ring on left hand",
                    },
                    "alanlar_tr": {
                        "yas": "orta yaşlı kaptanın yaşı",
                        "yapi": "ince, yıpranmış yapı, hafif kamburluk",
                        "yuz": "zayıf yüz hatları, yıpranmış ten, odaklanmış ifade",
                        "goz": "solgun çukur gözler",
                        "sac": "kısa koyu saç",
                        "ten": "solgun rüzgârda yıpranmış ten",
                        "kiyafet": "koyu ağır yün ceket, vücuda oturan pantolonlar",
                        "ayakkabi": "basit yıpranmış deri botlar",
                        "eller": "uzun parmaklı lekeli eller",
                        "tasinan": "(boş)",
                        "palet": "koyu kahve, okra",
                        "ayirt": "sol elde kaptan yüzüğü",
                    },
                },
                "suleyman_reis": {
                    "description": (
                        "Man in his middle years, sturdy solid build, upright stance, firm features, steady dark eyes, "
                        "short dark hair, weathered skin, wearing heavy dark wool coat, fitted breeches, leather belt, "
                        "sturdy dark leather boots, strong calloused hands, dark brown and deep red, ornate brass buttons"
                    ),
                    "tr": "Orta yaşlı, kararlı adam, döneme uygun kıyafetlerle güverteye çıkıyor.",
                    "kaynak": "otomatik",
                    "tur": "insan",
                    "alanlar": {
                        "yas": "man in his middle years",
                        "yapi": "sturdy solid build, upright stance",
                        "kiyafet": "heavy dark wool coat, fitted breeches, leather belt",
                        "ayakkabi": "sturdy dark leather boots",
                        "ayirt": "ornate brass buttons",
                    },
                    "alanlar_tr": {
                        "yas": "orta yaşlı adam",
                        "yapi": "sağlam tok yapı, dik duruş",
                        "kiyafet": "ağır koyu yün ceket, vücuda oturan pantolonlar, deri kemer",
                        "ayakkabi": "sağlam koyu deri botlar",
                        "ayirt": "pirinç düğmeler",
                    },
                },
                "mico": mico_kayit if mico_kayit is not None else mico_varsayilan,
            },
            "locations": {
                "galata_streets": {"description": "Wet stone streets of Galata, no people", "tr": "Galata sokakları"},
                "ship_deck": {"description": "Open wooden galleon main deck, no people", "tr": "Ana güverte"},
                "captain_cabin": {"description": "Dark oak captain cabin interior, no people", "tr": "Kaptan kamarası"},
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
                    "id": "sc01_sh02",
                    "location": "galata_streets",
                    "characters": ["deli_marangoz"],
                    "props": [],
                    "purpose": "Deli Marangoz gece yürüyüşü",
                    "notes_tr": "Yalınayak, yırtık kara abasıyla Deli Marangoz.",
                },
                {
                    "id": "sc01_sh04",
                    "location": "ship_deck",
                    "characters": ["suleyman_reis"],
                    "props": [],
                    "purpose": "Süleyman Reis güverteye çıkış",
                    "notes_tr": "Orta yaşlı, kararlı Süleyman Reis güverteye çıkar.",
                },
                {
                    "id": "sc02_sh01",
                    "location": "captain_cabin",
                    "characters": ["diyavol_pasa"],
                    "props": [],
                    "purpose": "Kaptan Diyavol Paşa harita",
                    "notes_tr": "Loş gaz lambası altında solgun kaptan parşömen haritada karanlık rotayı çizer.",
                },
                {
                    "id": "sc03_sh06",
                    "location": "ship_deck",
                    "characters": ["mico"],
                    "props": [],
                    "purpose": "Alacakaranlık sisinde genç çocuk pirinç boruyu dudaklarına götürür.",
                    "notes_tr": "Alacakaranlık sisinde pirinç boruyu dudaklarına götüren genç çocuk profili.",
                },
            ]
        },
    )
    return film


def _temiz_mico_yaniti() -> dict:
    return {
        "description": MICO_ESKI_DESC,
        "tr": "Kaba koyu keten entari, dokuma yün bel kuşağı, bol koyu şalvar ve aşınmış deri yemeni giyen genç miço.",
        "alanlar": {
            "yas": "young cabin boy",
            "yapi": "slender youthful build",
            "kiyafet": "coarse dark linen entari tunic, woven woolen waist sash, loose dark salvar",
            "ayakkabi": "weathered bare feet or worn leather yemeni",
            "tasinan": "",
            "ayirt": "",
        },
        "alanlar_tr": {
            "yas": "genç miço",
            "yapi": "ince genç yapı",
            "kiyafet": "kaba koyu keten entari, dokuma yün bel kuşağı, bol koyu şalvar",
            "ayakkabi": "yıpranmış çıplak ayaklar veya aşınmış deri yemeni",
            "tasinan": "",
            "ayirt": "",
        },
    }


def _bozuk_plan_eylem_mico_yaniti() -> dict:
    return {
        "description": "Young boy profile against twilight mist, holding the brass horn to his lips",
        "tr": "Alacakaranlık sisinde pirinç boruyu dudaklarına götüren genç çocuk, koyu yün Osmanlı kaftanı ve bol şalvar.",
        "alanlar": {
            "yas": "young boy",
            "yapi": "Not specified",
            "kiyafet": "coarse dark linen entari tunic, woven woolen waist sash, loose dark salvar",
            "ayakkabi": "Not visible",
            "tasinan": "none",
            "ayirt": "(boş)",
        },
        "alanlar_tr": {
            "yas": "genç çocuk",
            "yapi": "belirtilmemiş",
            "kiyafet": "koyu yün Osmanlı kaftanı ve bol şalvar",
            "ayakkabi": "görünmüyor",
            "tasinan": "(boş)",
            "ayirt": "belirtilmemiş",
        },
    }


# =============================================================================
# P1: Kimlik / plan karismasi (eylem / kompozisyon / kamera / kiyafet korunumu)
# =============================================================================


def test_sk9_p1_plan_eylem_ve_kompozisyon_dili_oz_denetimde_reddedilir():
    for kotu_desc in (
        "Young boy profile against twilight mist, holding the brass horn to his lips",
        "Adult man silhouette against foggy horizon, wearing dark wool Ottoman kaftan, camera framing",
        "Young cabin boy raising the brass horn to his lips in dramatic lighting, close-up shot",
    ):
        den = td.denetle(
            {"desc_en": kotu_desc, "tur": "insan"},
            tur="insan",
            donem="17th Century Ottoman setting",
            item_id="mico",
        )
        kurallar = {s["kural"] for s in den["sorunlar"]}
        assert den["gecti"] is False, (kotu_desc, den)
        assert kurallar & {"plan_kompozisyon", "mekan_eylem_hava"}, (kotu_desc, den)


def test_sk9_p1_mico_llm_plan_eylemi_dondururse_reddedilir_ve_kiyafet_katmani_korunur(tmp_path):
    # Mico'da kucuk bir anakronizm (modern shirt) koyarak LLM yolunu tetikle:
    # 1. senaryo: 1. deneme canli V03 plan/eylem hatasi -> oz-denetim reddeder -> 2. deneme temiz entari/salvar/yemeni
    mico_anakronik = {
        "description": (
            "Young cabin boy wearing modern shirt, coarse dark linen entari tunic, "
            "woven woolen waist sash, loose dark salvar, weathered bare feet or worn leather yemeni"
        ),
        "tr": "Miço",
        "kaynak": "senaryo_terfi",
        "not": "Alacakaranlık sisinde pirinç boruyu üfleyen genç miço.",
        "tur": "insan",
        "alanlar": {
            "yas": "young cabin boy",
            "yapi": "",
            "kiyafet": "modern shirt, coarse dark linen entari tunic, woven woolen waist sash, loose dark salvar",
            "ayakkabi": "weathered bare feet or worn leather yemeni",
        },
    }
    film = _sk9_film_kur(tmp_path, "sk9_p1_retry", mico_kayit=mico_anakronik)
    cagrilar: list[dict] = []
    kuyruk = iter([_bozuk_plan_eylem_mico_yaniti(), _temiz_mico_yaniti()])

    def gonder_duzelir(govde: dict) -> dict:
        cagrilar.append(govde)
        return {"choices": [{"message": {"content": json.dumps(next(kuyruk), ensure_ascii=False)}}]}

    res = su.kimlik_tarif_duzelt(film, "mico", grup="characters", onizle=True, gonder=gonder_duzelir)
    assert len(cagrilar) == 2, "1. denemedeki plan/eylem dili oz-denetimle reddedilip 2. denemeye gecmeli"
    yeni_desc = res["yeni"]["description"].lower()
    assert "profile" not in yeni_desc
    assert "twilight mist" not in yeni_desc
    assert "holding the brass horn" not in yeni_desc
    assert "to his lips" not in yeni_desc
    assert "cabin boy" in yeni_desc
    assert "entari" in yeni_desc and "salvar" in yeni_desc

    # 2. senaryo: LLM iki denemede de plan/eylem dondurur -> mevcut gecerli kiyafet katmani korunur, ASLA ezilmez!
    cagrilar_2: list[dict] = []

    def gonder_hep_bozuk(govde: dict) -> dict:
        cagrilar_2.append(govde)
        return {"choices": [{"message": {"content": json.dumps(_bozuk_plan_eylem_mico_yaniti(), ensure_ascii=False)}}]}

    res_fb = su.kimlik_tarif_duzelt(film, "mico", grup="characters", onizle=True, gonder=gonder_hep_bozuk)
    assert len(cagrilar_2) == 2
    fb_desc = res_fb["yeni"]["description"].lower()
    assert "profile" not in fb_desc
    assert "against twilight mist" not in fb_desc
    assert "holding the brass horn" not in fb_desc
    assert "entari" in fb_desc
    assert "salvar" in fb_desc
    assert "sash" in fb_desc
    assert "cabin boy" in fb_desc


def test_sk9_p1_karakter_yapilandir_plan_eylem_ve_dolgu_alanlari_reddeder(tmp_path):
    film = _sk9_film_kur(tmp_path, "sk9_p1_ky")
    kotu = {
        "tur": "insan",
        "yas": "young cabin boy", "yas_tr": "genç miço",
        "yapi": "Not specified", "yapi_tr": "belirtilmemiş",
        "yuz": "young boy profile against twilight mist", "yuz_tr": "alacakaranlık sisinde profil",
        "goz": "dark attentive eyes, fine dark lashes", "goz_tr": "dikkatli koyu gözler",
        "sac": "short tousled dark brown hair", "sac_tr": "kısa dağınık koyu kahverengi saç",
        "ten": "sun-tanned weathered youthful skin", "ten_tr": "güneşte yanmış genç ten",
        "kiyafet": "coarse dark linen entari tunic, woven woolen waist sash, loose dark salvar",
        "kiyafet_tr": "kaba koyu keten entari, dokuma yün bel kuşağı, bol koyu şalvar",
        "ayakkabi": "Not visible", "ayakkabi_tr": "görünmüyor",
        "eller": "small weathered deckhand hands, rough nails", "eller_tr": "küçük yıpranmış tayfa elleri",
        "tasinan": "holding the brass horn to his lips", "tasinan_tr": "pirinç boruyu dudaklarına götürüyor",
        "palet": "dark linen, muted wool brown, charcoal", "palet_tr": "koyu keten, mat yün kahve, kömür",
        "ayirt": "woven wool sash knotted at left hip", "ayirt_tr": "sol kalçada düğümlü dokuma yün kuşak",
        "onerilen_alanlar": ["goz", "sac"],
        "ayiklanan": [],
    }
    temiz = {
        **kotu,
        "yapi": "slender youthful frame, narrow shoulders", "yapi_tr": "ince genç yapı, dar omuzlar",
        "yuz": "youthful weathered face, alert brow, sun-chapped cheeks", "yuz_tr": "genç yıpranmış yüz, dikkatli kaşlar",
        "ayakkabi": "weathered bare feet or worn leather yemeni", "ayakkabi_tr": "yıpranmış çıplak ayaklar veya aşınmış deri yemeni",
        "tasinan": "plain valveless brass naval horn on hemp sling", "tasinan_tr": "kenevir askılı sade pirinç gemi borusu",
    }
    cagrilar: list[dict] = []
    kuyruk = iter([kotu, temiz])

    def gonder(govde: dict) -> dict:
        cagrilar.append(govde)
        return {"choices": [{"message": {"content": json.dumps(next(kuyruk), ensure_ascii=False)}}]}

    cikti = ky.yapilandir(
        "Genç miço, kaba koyu keten entari, dokuma yün kuşak ve bol koyu şalvar giyer.",
        film_dir=film,
        item_id="mico",
        gonder=gonder,
    )
    assert len(cagrilar) == 2
    assert "profile" not in cikti["text"].lower()
    assert "twilight mist" not in cikti["text"].lower()
    assert "not specified" not in cikti["text"].lower()
    assert "not visible" not in cikti["text"].lower()
    assert "cabin boy" in cikti["text"].lower()


# =============================================================================
# P1: Alan dolgu degerleri ("Not specified", "Not visible", "none", "(boş)") -> ""
# =============================================================================


def test_sk9_p1_dolgu_alanlar_bos_string_doner_ve_tarife_sizmaz(tmp_path):
    dolgu_ornekler = [
        "Not specified",
        "Not visible",
        "unspecified",
        "unknown",
        "N/A",
        "none",
        "(boş)",
        "(bos)",
        "belirtilmemiş",
        "görünmüyor",
    ]
    for d in dolgu_ornekler:
        assert td.dolgu_deger_mi(d) is True, d

    # 1) derle_karakter dolgu degerlerini desc_en/desc_tr ve alanlar/alanlar_tr icine sizdirmaz
    der = kp.derle_karakter(
        {
            "tur": "insan",
            "yas": "young cabin boy", "yas_tr": "genç miço",
            "yapi": "Not specified", "yapi_tr": "belirtilmemiş",
            "yuz": "weathered young face", "yuz_tr": "yıpranmış genç yüz",
            "goz": "dark eyes", "goz_tr": "koyu gözler",
            "sac": "short dark hair", "sac_tr": "kısa koyu saç",
            "ten": "sun-tanned skin", "ten_tr": "güneşte yanmış ten",
            "kiyafet": "coarse dark linen entari tunic", "kiyafet_tr": "kaba koyu keten entari",
            "ayakkabi": "Not visible", "ayakkabi_tr": "görünmüyor",
            "eller": "small calloused hands", "eller_tr": "küçük nasırlı eller",
            "tasinan": "(boş)", "tasinan_tr": "(boş)",
            "palet": "dark linen, charcoal", "palet_tr": "koyu keten, kömür",
            "ayirt": "unknown", "ayirt_tr": "belirtilmemiş",
        },
        baslik_gerekli=False,
        esnek=True,
    )
    assert der is not None
    assert der["alanlar"]["yapi"] == ""
    assert der["alanlar"]["ayakkabi"] == ""
    assert der["alanlar"]["tasinan"] == ""
    assert der["alanlar"]["ayirt"] == ""
    assert der["alanlar_tr"]["yapi"] == ""
    assert der["alanlar_tr"]["ayakkabi"] == ""
    assert der["alanlar_tr"]["tasinan"] == ""
    assert der["alanlar_tr"]["ayirt"] == ""
    for yasak in ("not specified", "not visible", "(boş)", "unknown", "belirtilmemiş", "görünmüyor"):
        assert yasak not in der["desc_en"].lower()
        assert yasak not in der["desc_tr"].lower()

    # 2) kimlik_tarif_duzelt diskteki dolgu alanlari "" olarak temizler ("average build" uydurmaz!)
    mico_dolgulu = {
        "description": f"{MICO_ESKI_DESC}, Not specified, Not visible",
        "tr": "Miço, belirtilmemiş",
        "kaynak": "senaryo_terfi",
        "not": "Genç miço",
        "tur": "insan",
        "alanlar": {
            "yas": "young cabin boy",
            "yapi": "Not specified",
            "kiyafet": "coarse dark linen entari tunic, woven woolen waist sash, loose dark salvar",
            "ayakkabi": "Not visible",
            "tasinan": "none",
            "ayirt": "(boş)",
        },
        "alanlar_tr": {
            "yas": "genç miço",
            "yapi": "belirtilmemiş",
            "kiyafet": "kaba koyu keten entari, dokuma yün bel kuşağı, bol koyu şalvar",
            "ayakkabi": "görünmüyor",
            "tasinan": "(boş)",
            "ayirt": "(bos)",
        },
    }
    film = _sk9_film_kur(tmp_path, "sk9_p1_dolgu", mico_kayit=mico_dolgulu)
    res = su.kimlik_tarif_duzelt(film, "mico", grup="characters", onizle=True, gonder=_offline_gonder)
    assert res["degisti"] is True
    yeni_alan = res["yeni"]["alanlar"]
    yeni_alan_tr = res["yeni"].get("alanlar_tr") or {}
    assert yeni_alan["yapi"] == ""
    assert yeni_alan["ayakkabi"] == ""
    assert yeni_alan["tasinan"] == ""
    assert yeni_alan["ayirt"] == ""
    assert yeni_alan_tr["yapi"] == ""
    assert yeni_alan_tr["ayakkabi"] == ""
    assert yeni_alan_tr["tasinan"] == ""
    assert yeni_alan_tr["ayirt"] == ""
    for yasak in ("not specified", "not visible", "(boş)", "(bos)"):
        assert yasak not in res["yeni"]["description"].lower()
        assert yasak not in res["yeni"]["tr"].lower()
    assert "belirtilmemiş" not in res["yeni"]["tr"].lower()


# =============================================================================
# P2: Rol sozcugu yanlis pozitif ("cabin boy" / "cabin" + terfi/kimlik kaniti)
# =============================================================================


def test_sk9_p2_cabin_boy_rol_sozcugu_korunur_ve_terfi_kaniti_sayilir(tmp_path):
    film = _sk9_film_kur(tmp_path, "sk9_p2_rol")
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    senaryo = json.loads((film / "02_senaryo" / "senaryo.json").read_text(encoding="utf-8"))
    shots = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))["shots"]

    # 1) Metinde kendi id'siyle ("mico") gecmese bile id/etiket/terfi kaydi gecerli kanit sayilir
    mico_kanit = td.karakter_kaynagi_topla(
        "mico",
        cont["characters"]["mico"],
        anlatim=OSMANLI_ANLATIM,
        senaryo=senaryo,
        shots=shots,
    )
    low_k = mico_kanit.lower()
    assert "miço" in low_k or "mico" in low_k, mico_kanit
    assert "cabin boy" in low_k, mico_kanit

    # 2) captain_cabin mekan karti varken bile "cabin boy" mekan sizintisi sayilmaz ve silinmez!
    temiz, ayik = td.tarif_temizle(
        MICO_ESKI_DESC,
        mekan_kartlari=cont["locations"],
        kaynak_tarif=mico_kanit,
    )
    assert "cabin boy" in temiz.lower(), (temiz, ayik)
    assert temiz == MICO_ESKI_DESC and ayik == []

    den = td.denetle(
        {"desc_en": MICO_ESKI_DESC, "tur": "insan", "tr": "Miço"},
        tur="insan",
        donem=cont["donem"],
        mekan_kartlari=cont["locations"],
        kaynak_tarif=mico_kanit,
        item_id="mico",
        etiket_tr="Miço",
    )
    assert not any(s["kural"] == "mekan_eylem_hava" for s in den["sorunlar"]), den

    # Gercek mekan sizintisi ("standing in a cramped cabin") hala yakalanir!
    den_gercek_mekan = td.denetle(
        {"desc_en": "Adult man standing in a cramped cabin, dark wool Ottoman kaftan", "tur": "insan"},
        tur="insan",
        donem=cont["donem"],
        mekan_kartlari=cont["locations"],
        item_id="diyavol_pasa",
    )
    assert any(s["kural"] == "mekan_eylem_hava" for s in den_gercek_mekan["sorunlar"]), den_gercek_mekan


# =============================================================================
# P2: Donem kostumu sizinti sayilmaz (mico bare feet / yemeni vs diyavol_pasa)
# =============================================================================


def test_sk9_p2_mico_donem_kostumu_sizinti_sayilmaz_ama_diyavol_pasa_sizintisi_yakalanir(tmp_path):
    film = _sk9_film_kur(tmp_path, "sk9_p2_kostum")
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    senaryo = json.loads((film / "02_senaryo" / "senaryo.json").read_text(encoding="utf-8"))
    shots = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))["shots"]

    # 1) mico donem/terfi sablonundaki "weathered bare feet or worn leather yemeni" -> karakter_sizintisi YOK!
    uy_mico = [u for u in td.donem_uyarilari_hesapla(film) if u["kimlik"] == "mico"]
    assert not any(u["kod"] == "karakter_sizintisi" for u in uy_mico), uy_mico
    assert uy_mico == [], uy_mico

    # Mico icin kimlik_tarif_duzelt temiz kartta no-op kalir ve "cabin boy" / "bare feet" korunur
    res_mico = su.kimlik_tarif_duzelt(film, "mico", grup="characters", onizle=True, gonder=_offline_gonder)
    assert res_mico["degisti"] is False
    assert "cabin boy" in res_mico["yeni"]["description"].lower()
    assert "bare feet" in res_mico["yeni"]["description"].lower()

    # 2) Mico'ya Deli Marangoz'un "tattered black aba"si sizarsa o HALA karakter_sizintisi sayilir!
    mico_kardes = td.diger_karakter_kaynaklari("mico", cont, anlatim=OSMANLI_ANLATIM, senaryo=senaryo, shots=shots)
    mico_kanit = td.karakter_kaynagi_topla("mico", cont["characters"]["mico"], anlatim=OSMANLI_ANLATIM, senaryo=senaryo, shots=shots)
    bulgu_aba = td.karakter_sizintilari(
        {"description": f"{MICO_ESKI_DESC}, tattered black aba"},
        kardes_kaynaklar=mico_kardes,
        kaynak_tarif=mico_kanit,
        item_id="mico",
        tur="insan",
        donem=cont["donem"],
    )
    assert any("aba" in b["etiket_en"].lower() for b in bulgu_aba), bulgu_aba

    # 3) Diyavol Pasa'ya Marangoz'un barefoot/yalınayak + tattered black aba/yırtık kara aba sizmasi
    #    tum 3 kanalda (EN, tr, alanlar_tr) reddedilmeye devam eder!
    pasa_kanit = td.karakter_kaynagi_topla(
        "diyavol_pasa", cont["characters"]["diyavol_pasa"], anlatim=OSMANLI_ANLATIM, senaryo=senaryo, shots=shots,
    )
    pasa_kardes = td.diger_karakter_kaynaklari(
        "diyavol_pasa", cont, anlatim=OSMANLI_ANLATIM, senaryo=senaryo, shots=shots,
    )
    for kanal_ad, hedef in (
        ("en", {"description": "Adult man, wearing tattered black aba, barefoot"}),
        ("tr", {"description": "Adult man, dark wool Ottoman kaftan", "tr": "Yalınayak, yırtık kara aba giymiş kaptan."}),
        ("alanlar_tr", {
            "description": "Adult man, dark wool Ottoman kaftan",
            "tr": "Solgun kaptan",
            "alanlar_tr": {"ayakkabi": "yalınayak", "kiyafet": "yırtık kara aba"},
        }),
    ):
        bulgu = td.karakter_sizintilari(
            hedef,
            kardes_kaynaklar=pasa_kardes,
            kaynak_tarif=pasa_kanit,
            item_id="diyavol_pasa",
            tur="insan",
            donem=cont["donem"],
        )
        assert bulgu, (kanal_ad, hedef)


# =============================================================================
# P3: TR tutarliligi (EN entari -> TR entari; kaynaksiz "orta yaşlı" kalmaz)
# =============================================================================


def test_sk9_p3_tr_kiyafet_en_ile_birebir_ve_diyavol_pasa_kaynaksiz_orta_yasli_kalkar(tmp_path):
    # 1) EN entari (kaftan yok) -> TR entari yazar, ASLA kaftan uydurmaz!
    mico_entari_tr_bozuk = {
        "description": MICO_ESKI_DESC,
        "tr": "Genç miço, koyu yün Osmanlı kaftanı ve bol şalvar giyer.",
        "kaynak": "senaryo_terfi",
        "not": "Genç miço",
        "tur": "insan",
        "alanlar": {
            "yas": "young cabin boy",
            "kiyafet": "coarse dark linen entari tunic, woven woolen waist sash, loose dark salvar",
            "ayakkabi": "weathered bare feet or worn leather yemeni",
        },
        "alanlar_tr": {
            "yas": "genç miço",
            "kiyafet": "koyu yün Osmanlı kaftanı ve bol şalvar",
            "ayakkabi": "deri botlar",
        },
    }
    film = _sk9_film_kur(tmp_path, "sk9_p3_tr", mico_kayit=mico_entari_tr_bozuk)

    res_mico = su.kimlik_tarif_duzelt(film, "mico", grup="characters", onizle=True, gonder=_offline_gonder)
    assert res_mico["degisti"] is True
    mico_tr_low = res_mico["yeni"]["tr"].lower()
    mico_alan_tr = res_mico["yeni"].get("alanlar_tr") or {}
    assert "entari" in mico_tr_low, res_mico["yeni"]["tr"]
    assert "kaftan" not in mico_tr_low, res_mico["yeni"]["tr"]
    assert "entari" in mico_alan_tr.get("kiyafet", "").lower(), mico_alan_tr
    assert "kaftan" not in mico_alan_tr.get("kiyafet", "").lower(), mico_alan_tr
    assert "şalvar" in mico_alan_tr.get("kiyafet", "").lower(), mico_alan_tr
    assert "kuşak" in mico_alan_tr.get("kiyafet", "").lower() or "kuşağı" in mico_alan_tr.get("kiyafet", "").lower(), mico_alan_tr
    assert "yemeni" in mico_alan_tr.get("ayakkabi", "").lower(), mico_alan_tr

    # 2) Diyavol Pasa: offline deterministik duzeltmede bile kaynaksiz "orta yaşlı" hem yeni.tr hem yeni.alanlar_tr'den kalkar!
    res_pasa = su.kimlik_tarif_duzelt(film, "diyavol_pasa", grup="characters", onizle=True, gonder=_offline_gonder)
    assert res_pasa["degisti"] is True
    assert "orta yaşlı" not in res_pasa["yeni"]["tr"].lower(), res_pasa["yeni"]["tr"]
    pasa_alan_tr = res_pasa["yeni"].get("alanlar_tr") or {}
    assert "orta yaşlı" not in pasa_alan_tr.get("yas", "").lower(), pasa_alan_tr
    assert pasa_alan_tr.get("tasinan", "") == "", pasa_alan_tr

    # 3) Suleyman Reis: kaynakta gercekten "Orta yaşlı" geciyor -> korunur!
    res_sul = su.kimlik_tarif_duzelt(film, "suleyman_reis", grup="characters", onizle=True, gonder=_offline_gonder)
    assert res_sul["degisti"] is True
    assert "orta yaşlı" in res_sul["yeni"]["tr"].lower(), res_sul["yeni"]["tr"]
    assert "kaftan" in res_sul["yeni"]["tr"].lower() or "kaftan" in (res_sul["yeni"].get("alanlar_tr") or {}).get("kiyafet", "").lower()
    for metin in (res_mico["yeni"]["tr"], res_pasa["yeni"]["tr"], res_sul["yeni"]["tr"]):
        assert "\u2014" not in metin
        assert ("ade" + "ta") not in metin.lower()
        assert ("büyü" + "leyici") not in metin.lower()


def test_sk9_p3_denetle_tr_entari_kaftan_uyumsuzlugunu_yakalar():
    den = td.denetle(
        {
            "desc_en": (
                "Young cabin boy, slender youthful build, weathered young face, dark attentive eyes, "
                "short dark brown hair, sun-tanned skin, wearing coarse dark linen entari tunic, "
                "woven woolen waist sash, loose dark salvar, weathered bare feet or worn leather yemeni, "
                "small calloused hands, dark linen and charcoal palette, woven wool sash knotted at left hip"
            ),
            "tr": "Genç miço, koyu yün Osmanlı kaftanı ve bol şalvar giyer.",
            "alanlar": {
                "kiyafet": "coarse dark linen entari tunic, woven woolen waist sash, loose dark salvar",
                "ayakkabi": "weathered bare feet or worn leather yemeni",
            },
            "alanlar_tr": {
                "kiyafet": "koyu yün Osmanlı kaftanı ve bol şalvar",
                "ayakkabi": "aşınmış deri yemeni",
            },
            "tur": "insan",
        },
        tur="insan",
        donem="17th Century Ottoman setting",
        item_id="mico",
    )
    assert den["gecti"] is False
    assert any(s["kural"] == "tr_kiyafet_uyumsuzlugu" for s in den["sorunlar"]), den


# =============================================================================
# SK-9 EK: P1 Bayat Zincir (prompt_zengin + ref_bayat -> gorsel kare / --zorla)
# =============================================================================


def test_sk9_ek_imza_ve_tarif_uygula_etkilenen_prompt_zengin_bayatlar_ilgisiz_korunur(tmp_path):
    import _plan_bagla as pb
    import _prompt_zengin as pz

    film = _sk9_film_kur(tmp_path, "sk9_ek_tarif_bayat")
    cont_yol = film / "continuity.json"
    sl_yol = film / "03_previz" / "shotlist.json"
    cont = json.loads(cont_yol.read_text(encoding="utf-8"))
    sl = json.loads(sl_yol.read_text(encoding="utf-8"))

    # sc02_sh01 -> diyavol_pasa (etkilenen), sc01_sh02 -> deli_marangoz (ilgisiz)
    for s in sl["shots"]:
        imza = pb.prompt_zengin_girdi_imzasi(s, cont)
        assert isinstance(imza, str) and len(imza) == 64
        s["prompt_zengin"] = {
            "metin": f"Rich prompt for {s['id']}",
            "bolumler": {"kadraj": "Medium shot", "environment": "Dark wooden cabin", "lighting_atmosphere": "Dim oil lamp"},
            "girdi_imzasi": imza,
            "plan_girdi_imzasi": imza,
            "bayat": False,
            "bayat_neden": "",
            "kaynak": "model",
        }
    _yaz_json(sl_yol, sl)

    # Baslangicta ikisi de taze ve ref_bayat=False
    for sid in ("sc02_sh01", "sc01_sh02"):
        s = next(x for x in sl["shots"] if x["id"] == sid)
        dur = pb.plan_bayatlik_durumu(film, s, cont)
        assert dur["prompt_bayat"] is False, (sid, dur)
        assert dur["ref_bayat"] is False, (sid, dur)
        assert dur["bayat_refler"] == []

    # diyavol_pasa'ya kilitli ref koy ki uygulayinca ref_bayat=True da isaretlensin
    ref_rel = "01_bible/referans/karakter/diyavol_pasa__sayfa__s42.png"
    (film / ref_rel).parent.mkdir(parents=True, exist_ok=True)
    (film / ref_rel).write_bytes(b"png")
    cont["characters"]["diyavol_pasa"]["ref"] = ref_rel
    _yaz_json(cont_yol, cont)

    # Onizle + Uygula (diyavol_pasa tarifi duzeltilir)
    onizle = su.kimlik_tarif_duzelt(film, "diyavol_pasa", grup="characters", onizle=True, gonder=_offline_gonder)
    assert onizle["degisti"] is True
    uyg = su.kimlik_tarif_duzelt(
        film,
        "diyavol_pasa",
        grup="characters",
        onizle=False,
        aday_token=onizle["aday_token"],
        if_match=onizle["onceki_imza"],
    )
    assert uyg["yazildi"] is True

    cont_son = json.loads(cont_yol.read_text(encoding="utf-8"))
    sl_son = json.loads(sl_yol.read_text(encoding="utf-8"))
    by_id = {x["id"]: x for x in sl_son["shots"]}

    # Etkilenen plan sc02_sh01: prompt_zengin.bayat=True, bayat_neden dolu, plan_bayatlik_durumu prompt_bayat + ref_bayat True!
    assert by_id["sc02_sh01"]["prompt_zengin"]["bayat"] is True
    assert by_id["sc02_sh01"]["prompt_zengin"]["bayat_neden"]
    dur_pasa = pb.plan_bayatlik_durumu(film, by_id["sc02_sh01"], cont_son)
    assert dur_pasa["prompt_bayat"] is True
    assert dur_pasa["ref_bayat"] is True
    assert any(r["kimlik"] == "diyavol_pasa" and r["grup"] == "characters" for r in dur_pasa["bayat_refler"])

    # Ilgisiz plan sc01_sh02: dokunulmaz, taze kalir!
    assert by_id["sc01_sh02"]["prompt_zengin"]["bayat"] is False
    dur_mar = pb.plan_bayatlik_durumu(film, by_id["sc01_sh02"], cont_son)
    assert dur_mar["prompt_bayat"] is False
    assert dur_mar["ref_bayat"] is False
    assert dur_mar["bayat_refler"] == []

    # prompt_zengin yeniden kaydedilince (elle_kaydet) bayat=False, bayat_neden="" ve yeni imza yazilir
    pz.elle_kaydet(film, "sc02_sh01", "Medium shot in dim cabin.\n\nEnvironment: Dark oak planks.")
    sl_yen = json.loads(sl_yol.read_text(encoding="utf-8"))
    s_yen = next(x for x in sl_yen["shots"] if x["id"] == "sc02_sh01")
    assert s_yen["prompt_zengin"]["bayat"] is False
    assert s_yen["prompt_zengin"]["bayat_neden"] == ""
    assert pb.plan_bayatlik_durumu(film, s_yen, cont_son)["prompt_bayat"] is False


def test_sk9_ek_gorsel_kare_cli_bayat_prompt_ve_ref_reddeder_zorla_gecer(tmp_path, monkeypatch, capsys):
    import _plan_bagla as pb
    import gorsel

    film = _sk9_film_kur(tmp_path, "sk9_ek_cli")
    cont_yol = film / "continuity.json"
    sl_yol = film / "03_previz" / "shotlist.json"
    cont = json.loads(cont_yol.read_text(encoding="utf-8"))
    sl = json.loads(sl_yol.read_text(encoding="utf-8"))
    s0 = next(x for x in sl["shots"] if x["id"] == "sc02_sh01")
    s0["action"] = "Captain traces route on map"
    s0["start_state"] = "Captain leaning over map table"
    s0["prompt_zengin"] = {
        "metin": "Old rich prompt",
        "girdi_imzasi": "0" * 64,
        "bayat": True,
        "bayat_neden": "kimlik tarifi duzeltildi",
    }
    _yaz_json(sl_yol, sl)

    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda _f: film)
    cagrilar: list[str] = []
    monkeypatch.setattr(gorsel, "calistir_motor", lambda islem, prompt, *a, **kw: cagrilar.append(prompt))

    # 1) CLI gorsel kare (--zorla yok): bayat prompt -> sifir disi cikis + net Turkce mesaj, motor cagrilmaz
    monkeypatch.setattr(sys, "argv", ["gorsel.py", "kare", str(film), "--shot", "sc02_sh01", "--aday", "1", "--seed", "42", "--dry-run"])
    with pytest.raises(SystemExit) as exc_p:
        gorsel.main()
    assert exc_p.value.code != 0
    out_p = capsys.readouterr()
    assert "Prompt bayat: önce zengin promptu yenile" in (out_p.err + out_p.out)
    assert cagrilar == []

    # 2) Prompt taze ama kilitli ref_bayat=True -> sifir disi cikis + net Turkce mesaj
    imza = pb.prompt_zengin_girdi_imzasi(s0, cont)
    s0["prompt_zengin"] = {"metin": "Fresh prompt", "girdi_imzasi": imza, "plan_girdi_imzasi": imza, "bayat": False, "bayat_neden": ""}
    _yaz_json(sl_yol, sl)
    cont["characters"]["diyavol_pasa"]["ref_bayat"] = True
    cont["characters"]["diyavol_pasa"]["ref_bayat_neden"] = "tarif duzeltildi"
    _yaz_json(cont_yol, cont)

    monkeypatch.setattr(sys, "argv", ["gorsel.py", "kare", str(film), "--shot", "sc02_sh01", "--aday", "1", "--seed", "42", "--dry-run"])
    with pytest.raises(SystemExit) as exc_r:
        gorsel.main()
    assert exc_r.value.code != 0
    out_r = capsys.readouterr()
    assert "Karakter sayfası bayat: önce kadro sayfasını yeniden üret ve kilitle" in (out_r.err + out_r.out)
    assert cagrilar == []

    # 3) --zorla ile gecer ve motor (dry-run) cagrilir
    monkeypatch.setattr(sys, "argv", ["gorsel.py", "kare", str(film), "--shot", "sc02_sh01", "--aday", "1", "--seed", "42", "--dry-run", "--zorla"])
    gorsel.main()
    assert len(cagrilar) == 1


# =====================================================================
# SK-9 FIX (P1-1 k_onayla ref_bayat, P1-2 apply savunma, P2 rol_havuzu)
# =====================================================================


def test_sk9_fix_p1_k_onayla_ref_bayat_temizler_ve_gorsel_kare_acilir(tmp_path, monkeypatch, capsys):
    import argparse

    import _plan_bagla as pb
    import gorsel

    film = _sk9_film_kur(tmp_path, "sk9_fix_k_onayla")
    cont_yol = film / "continuity.json"
    sl_yol = film / "03_previz" / "shotlist.json"
    cont = json.loads(cont_yol.read_text(encoding="utf-8"))
    sl = json.loads(sl_yol.read_text(encoding="utf-8"))
    s0 = next(x for x in sl["shots"] if x["id"] == "sc02_sh01")
    s0["action"] = "Captain traces route on map"
    s0["start_state"] = "Captain at map table"
    imza = pb.prompt_zengin_girdi_imzasi(s0, cont)
    s0["prompt_zengin"] = {
        "metin": "Fresh prompt",
        "girdi_imzasi": imza,
        "plan_girdi_imzasi": imza,
        "bayat": False,
        "bayat_neden": "",
    }
    _yaz_json(sl_yol, sl)
    cont["characters"]["diyavol_pasa"]["ref_bayat"] = True
    cont["characters"]["diyavol_pasa"]["ref_bayat_neden"] = "tarif duzeltildi"
    _yaz_json(cont_yol, cont)

    ref_dir = film / "01_bible" / "referans" / "karakter"
    ref_dir.mkdir(parents=True, exist_ok=True)
    yeni_ref = ref_dir / "diyavol_pasa__kart__s99.png"
    yeni_ref.write_bytes(b"\x89PNG\r\n\x1a\n")

    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda _f: film)
    cagrilar: list[str] = []
    monkeypatch.setattr(gorsel, "calistir_motor", lambda islem, prompt, *a, **kw: cagrilar.append(prompt))

    # Kilit yenilenmeden once gorsel kare engellenir
    monkeypatch.setattr(sys, "argv", ["gorsel.py", "kare", str(film), "--shot", "sc02_sh01", "--aday", "1", "--seed", "42", "--dry-run"])
    with pytest.raises(SystemExit) as exc_once:
        gorsel.main()
    assert exc_once.value.code != 0
    capsys.readouterr()

    # gorsel.k_onayla ile yeni ref kilitlenince ref_bayat ve ref_bayat_neden temizlenir!
    gorsel.k_onayla(
        argparse.Namespace(
            film=str(film),
            dosya=str(yeni_ref),
            karakter="diyavol_pasa",
            mekan=None,
            nesne=None,
            saat=None,
            stres=[],
            kaynak="yonetmen",
        )
    )
    capsys.readouterr()

    cont_sonra = json.loads(cont_yol.read_text(encoding="utf-8"))
    pasa_sonra = cont_sonra["characters"]["diyavol_pasa"]
    assert pasa_sonra["ref"] == "01_bible/referans/karakter/diyavol_pasa__kart__s99.png"
    assert "ref_bayat" not in pasa_sonra
    assert "ref_bayat_neden" not in pasa_sonra

    durum = pb.plan_bayatlik_durumu(film, s0, cont_sonra)
    assert durum["ref_bayat"] is False
    assert durum["bayat_refler"] == []

    # Artik --zorla OLMADAN gorsel kare basariyla gecer!
    monkeypatch.setattr(sys, "argv", ["gorsel.py", "kare", str(film), "--shot", "sc02_sh01", "--aday", "1", "--seed", "42", "--dry-run"])
    gorsel.main()
    assert len(cagrilar) == 1


def test_sk9_fix_p1_apply_savunma_derinligi_eylem_kiyafet_kaybi_ve_dolgu_409_reddeder(tmp_path):
    film = _sk9_film_kur(tmp_path, "sk9_fix_apply_savunma")
    cont_yol = film / "continuity.json"
    cont = json.loads(cont_yol.read_text(encoding="utf-8"))
    mico = cont["characters"]["mico"]
    imza = su.kimlik_imzasi("characters", "mico", mico)
    eski_g = su._kayit_gorunumu(mico)
    cont_once = cont_yol.read_bytes()

    temiz_yeni = {
        "description": MICO_ESKI_DESC,
        "tr": "Genç miço, kaba koyu keten entari, dokuma yün kuşak ve bol koyu şalvar giyer.",
        "alanlar": {
            "yas": "young cabin boy",
            "yapi": "slender youthful build",
            "kiyafet": "coarse dark linen entari tunic, woven woolen waist sash, loose dark salvar",
            "ayakkabi": "weathered bare feet or worn leather yemeni",
        },
        "alanlar_tr": {
            "yas": "genç miço",
            "yapi": "ince genç yapı",
            "kiyafet": "kaba koyu keten entari, dokuma yün kuşak, bol koyu şalvar",
            "ayakkabi": "yıpranmış çıplak ayaklar veya eski deri yemeni",
        },
    }

    kotu_adaylar = (
        (
            "eylem_dili",
            {
                **temiz_yeni,
                "description": (
                    "Young cabin boy wearing coarse dark linen entari tunic, "
                    "holding the brass horn to his lips"
                ),
            },
        ),
        (
            "kiyafet_kaybi",
            {
                **temiz_yeni,
                "description": "Young cabin boy, slender youthful build, weathered young face, dark attentive eyes, short dark brown hair",
            },
        ),
        (
            "dolgu_alanlar",
            {
                **temiz_yeni,
                "alanlar": {**temiz_yeni["alanlar"], "ayakkabi": "Not visible"},
            },
        ),
        (
            "dolgu_alanlar_tr",
            {
                **temiz_yeni,
                "alanlar_tr": {**temiz_yeni["alanlar_tr"], "yapi": "(boş)"},
            },
        ),
        (
            "dolgu_description",
            {
                **temiz_yeni,
                "description": f"{MICO_ESKI_DESC}, Not specified",
            },
        ),
        (
            "dolgu_tr",
            {
                **temiz_yeni,
                "tr": "Genç miço, kıyafet belirtilmemiş.",
            },
        ),
    )

    for etiket, kotu_yeni in kotu_adaylar:
        tok = su._aday_token_hesapla("characters", "mico", imza, kotu_yeni)
        su._aday_kaydet(
            film,
            "characters",
            "mico",
            onceki_imza=imza,
            aday_token=tok,
            degisti=True,
            eski=eski_g,
            yeni_gorunum=kotu_yeni,
            duzeltmeler=["test"],
        )
        with pytest.raises(su.OneriHatasi) as exc:
            su.kimlik_tarif_duzelt(
                film,
                "mico",
                grup="characters",
                onizle=False,
                aday_token=tok,
                if_match=imza,
            )
        assert exc.value.kod == 409, (etiket, exc.value.kod, exc.value.mesaj)
        assert cont_yol.read_bytes() == cont_once, etiket
        assert list(film.glob("continuity.json.*.v1.bak")) == [], etiket


def test_sk9_fix_p2_siradan_karakter_llm_halusinasyonla_kendini_muaf_kilamaz(tmp_path):
    film = _sk9_film_kur(tmp_path, "sk9_fix_p2_muaf_yok")
    cont_yol = film / "continuity.json"
    cont = json.loads(cont_yol.read_text(encoding="utf-8"))
    # Ust-rutbe unvani tasimayan siradan karakter (kaynaginda koylu/mico/tayfa/yalinayak YOK)
    cont["characters"]["demirci_hasan"] = {
        "description": "Adult man, broad shoulders, wearing charcoal hoodie over dark linen shirt and worn leather boots",
        "tr": "Hasan, koyu keten gömlek giyen adam.",
        "tur": "insan",
        "alanlar": {
            "yas": "adult man",
            "yapi": "broad shoulders",
            "kiyafet": "charcoal hoodie over dark linen shirt",
            "ayakkabi": "worn leather boots",
        },
        "alanlar_tr": {
            "yas": "yetişkin adam",
            "yapi": "geniş omuzlar",
            "kiyafet": "koyu keten gömlek üzerine kapüşonlu",
            "ayakkabi": "eski deri botlar",
        },
    }
    _yaz_json(cont_yol, cont)
    anlatim_yol = film / "00_brief" / "anlatim.md"
    anlatim_yol.write_text(
        anlatim_yol.read_text(encoding="utf-8")
        + "\nHasan ambar başında durur, koyu keten gömlek ve deri bot giyer.\n",
        encoding="utf-8",
    )

    kardes = td.diger_karakter_kaynaklari(
        "demirci_hasan",
        cont,
        anlatim=anlatim_yol.read_text(encoding="utf-8"),
        senaryo=json.loads((film / "02_senaryo" / "senaryo.json").read_text(encoding="utf-8")),
        shots=json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))["shots"],
    )
    kaynak = td.karakter_kaynagi_topla(
        "demirci_hasan",
        cont["characters"]["demirci_hasan"],
        anlatim=anlatim_yol.read_text(encoding="utf-8"),
    )

    # 1) Aday desc_en icine "peasant barefoot" yazilsa bile kendini muaf kilamaz!
    bulgu_en = td.karakter_sizintilari(
        {"description": "Peasant barefoot man wearing dark linen shirt", "tr": "Hasan, koyu keten gömlek giyen adam."},
        kardes_kaynaklar=kardes,
        kaynak_tarif=kaynak,
        item_id="demirci_hasan",
        etiket_tr="Hasan, koyu keten gömlek giyen adam.",
        donem=cont["donem"],
        tur="insan",
    )
    assert any(b["etiket_tr"] == "yalınayak" for b in bulgu_en), bulgu_en

    # 2) LLM 1. turda aday desc_en="cabin boy barefoot..." ve tr="Yalınayak tayfa Hasan..." dondururse
    #    oz-denetim 1. turda reddedip 2. turu ister!
    cagrilar: list[list[dict]] = []

    def _sahte_llm(mesajlar):
        cagrilar.append(list(mesajlar))
        if len(cagrilar) == 1:
            return {
                "choices": [{
                    "message": {
                        "content": json.dumps({
                            "description": "Cabin boy barefoot man, broad shoulders, wearing coarse dark linen entari, weathered bare feet",
                            "tr": "Yalınayak tayfa Hasan, kaba koyu keten entari giyer.",
                            "alanlar": {
                                "yas": "adult man",
                                "yapi": "broad shoulders",
                                "yuz": "weathered face",
                                "gozler": "dark eyes",
                                "sac": "short dark hair",
                                "ten": "sun-tanned skin",
                                "kiyafet": "coarse dark linen entari",
                                "ayakkabi": "barefoot",
                                "eller": "calloused hands",
                                "tasinan": "",
                                "renk_paleti": "charcoal and dark linen",
                                "ayirt": "",
                            },
                            "alanlar_tr": {
                                "yas": "yetişkin adam",
                                "yapi": "geniş omuzlar",
                                "kiyafet": "kaba koyu keten entari",
                                "ayakkabi": "yalınayak",
                            },
                        }, ensure_ascii=False)
                    }
                }]
            }
        return {
            "choices": [{
                "message": {
                    "content": json.dumps({
                        "description": (
                            "Adult man, broad shoulders, weathered face, dark eyes, short dark hair, "
                            "sun-tanned skin, wearing coarse dark linen entari over dark wool vest, "
                            "worn leather boots, calloused hands, charcoal and dark linen palette"
                        ),
                        "tr": "Hasan, kaba koyu keten entari, koyu yün yelek ve eski deri botlar giyer.",
                        "alanlar": {
                            "yas": "adult man",
                            "yapi": "broad shoulders",
                            "yuz": "weathered face",
                            "gozler": "dark eyes",
                            "sac": "short dark hair",
                            "ten": "sun-tanned skin",
                            "kiyafet": "coarse dark linen entari over dark wool vest",
                            "ayakkabi": "worn leather boots",
                            "eller": "calloused hands",
                            "tasinan": "",
                            "renk_paleti": "charcoal and dark linen",
                            "ayirt": "",
                        },
                        "alanlar_tr": {
                            "yas": "yetişkin adam",
                            "yapi": "geniş omuzlar",
                            "kiyafet": "kaba koyu keten entari ve koyu yün yelek",
                            "ayakkabi": "eski deri botlar",
                        },
                    }, ensure_ascii=False)
                }
            }]
        }

    res = su.kimlik_tarif_duzelt(film, "demirci_hasan", grup="characters", onizle=True, gonder=_sahte_llm)
    assert len(cagrilar) == 2, f"Halusinasyonlu 1. tur reddedilmeliydi: {res['yeni']}"
    assert "barefoot" not in res["yeni"]["description"].lower()
    assert "yalınayak" not in res["yeni"]["tr"].lower()
    assert "yalınayak" not in (res["yeni"].get("alanlar_tr") or {}).get("ayakkabi", "").lower()

    # 3) Uygula savunma derinligi: sahte token icinde tr="Yalınayak tayfa Hasan" da 409 ile reddedilir!
    imza_h = su.kimlik_imzasi("characters", "demirci_hasan", cont["characters"]["demirci_hasan"])
    eski_h = su._kayit_gorunumu(cont["characters"]["demirci_hasan"])
    kotu_h = {
        **res["yeni"],
        "tr": "Yalınayak tayfa Hasan, kaba koyu keten entari giyer.",
    }
    tok_h = su._aday_token_hesapla("characters", "demirci_hasan", imza_h, kotu_h)
    su._aday_kaydet(
        film,
        "characters",
        "demirci_hasan",
        onceki_imza=imza_h,
        aday_token=tok_h,
        degisti=True,
        eski=eski_h,
        yeni_gorunum=kotu_h,
        duzeltmeler=["test"],
    )
    with pytest.raises(su.OneriHatasi) as exc_h:
        su.kimlik_tarif_duzelt(
            film,
            "demirci_hasan",
            grup="characters",
            onizle=False,
            aday_token=tok_h,
            if_match=imza_h,
        )
    assert exc_h.value.kod == 409


# =====================================================================
# SK-9 EK-2 (Madde 1: alanlar_tr byte-esit koruma + bozuk TR sozcuk;
#            Madde 2: serbest tr tutarliligi - yas, yalinayak, plan eylemi)
# =====================================================================


def test_sk9_ek2_m1_degismeyen_en_alanlar_tr_byte_esit_korunur(tmp_path):
    film = _sk9_film_kur(tmp_path, "sk9_ek2_byte_esit")
    cont_yol = film / "continuity.json"
    cont = json.loads(cont_yol.read_text(encoding="utf-8"))
    eski_palet_tr = "derin kahveler, soluk siyahlar, okra"
    eski_ten_tr = "rüzgârda yıpranmış ten"
    cont["characters"]["diyavol_pasa"].update({
        "description": (
            "Adult man, slight stoop, gaunt features, pale deep-set eyes, short dark hair, "
            "weathered wind-beaten skin, wearing dark heavy wool coat, fitted breeches, worn leather boots, "
            "deep browns, faded blacks, ochre, captain's ring on left hand"
        ),
        "tr": "Yetişkin erkek, koyu yün ceket ve deri çizmeler giyer.",
        "alanlar": {
            "yas": "adult man",
            "yapi": "slight stoop",
            "yuz": "gaunt features",
            "goz": "pale deep-set eyes",
            "sac": "short dark hair",
            "ten": "weathered, wind-beaten skin",
            "kiyafet": "dark heavy wool coat, fitted breeches",
            "ayakkabi": "worn leather boots",
            "eller": "long-fingered stained hands",
            "tasinan": "",
            "palet": "deep browns, faded blacks, ochre",
            "ayirt": "captain's ring on left hand",
        },
        "alanlar_tr": {
            "yas": "yetişkin erkek",
            "yapi": "hafif kamburluk",
            "yuz": "çökük yüz hatları",
            "goz": "solgun çukur gözler",
            "sac": "kısa koyu saç",
            "ten": eski_ten_tr,
            "kiyafet": "ağır koyu yün ceket, vücuda oturan pantolon",
            "ayakkabi": "eski deri çizmeler",
            "eller": "uzun parmaklı lekeli eller",
            "tasinan": "",
            "palet": eski_palet_tr,
            "ayirt": "sol elde kaptan yüzüğü",
        },
    })
    _yaz_json(cont_yol, cont)

    # LLM EN palet ve ten'i HIC degistirmiyor ama alanlar_tr karsiliklarini bozup yeniden yaziyor!
    bozan_llm_yanit = {
        "description": (
            "Adult man, slight stoop, gaunt features, pale deep-set eyes, short dark hair, "
            "weathered wind-beaten skin, wearing dark wool Ottoman kaftan over coarse linen entari, "
            "loose dark salvar, woven waist sash, worn leather boots, deep browns, faded blacks, ochre, "
            "captain's ring on left hand"
        ),
        "tr": (
            "Yetişkin erkek, hafif kamburluk, kaba keten entari üzerine koyu yün Osmanlı kaftanı, "
            "bol koyu şalvar, dokuma bel kuşağı, eski deri çizmeler, sol elde kaptan yüzüğü."
        ),
        "alanlar": {
            "yas": "adult man",
            "yapi": "slight stoop",
            "yuz": "gaunt features",
            "goz": "pale deep-set eyes",
            "sac": "short dark hair",
            "ten": "weathered, wind-beaten skin",
            "kiyafet": "dark wool Ottoman kaftan over coarse linen entari, loose dark salvar, woven waist sash",
            "ayakkabi": "worn leather boots",
            "eller": "long-fingered stained hands",
            "tasinan": "",
            "palet": "deep browns, faded blacks, ochre",
            "ayirt": "captain's ring on left hand",
        },
        "alanlar_tr": {
            "yas": "yetişkin erkek",
            "yapi": "hafif kamburluk",
            "yuz": "çökük yüz hatları",
            "goz": "solgun çukur gözler",
            "sac": "kısa koyu saç",
            "ten": "rüzgârlara dayanmış cilt",
            "kiyafet": "kaba keten entari üzerine koyu yün Osmanlı kaftanı, bol koyu şalvar, dokuma bel kuşağı",
            "ayakkabi": "eski deri çizmeler",
            "eller": "uzun parmaklı lekeli eller",
            "tasinan": "",
            "palet": "derin kahilidler, solmuş siyahlar, okra",
            "ayirt": "sol elde kaptan yüzüğü",
        },
    }

    res = su.kimlik_tarif_duzelt(
        film,
        "diyavol_pasa",
        grup="characters",
        onizle=True,
        gonder=lambda _g: {"choices": [{"message": {"content": json.dumps(bozan_llm_yanit, ensure_ascii=False)}}]},
    )
    assert res["degisti"] is True
    alan_tr = res["yeni"]["alanlar_tr"]
    # EN degismedigi icin eski temiz TR degerleri BYTE-ESIT korunur!
    assert alan_tr["palet"] == eski_palet_tr, alan_tr
    assert alan_tr["ten"] == eski_ten_tr, alan_tr
    # Degisen kiyafet ise yeni Osmanli kiyafetiyle guncellenir
    assert "kaftan" in alan_tr["kiyafet"].lower() and "şalvar" in alan_tr["kiyafet"].lower(), alan_tr


def test_sk9_ek2_m1_degisen_en_alaninda_bozuk_tr_sozcuk_yakalanir_ve_apply_409_engeller(tmp_path):
    # 1) Birim kontrol: bozuk sozcukler yakalanir; gecerli Turkce ve Osmanli terimlerinde 0 yanlis pozitif!
    bozuk = td.tr_bozuk_sozcukler("derin kahilidler, solmuş siyahlar, okra")
    assert any("kahilidler" in b.lower() for b in bozuk), bozuk
    assert td.tr_bozuk_sozcukler("deep browns, faded blacks, ochre")
    assert td.tr_bozuk_sozcukler("koyu Ã§izme ve ÅŸalvar")
    assert td.tr_bozuk_sozcukler(
        "Genç miço, Diyavol Paşa, Deli Marangoz, kaba keten entari, koyu yün Osmanlı kaftanı, "
        "yırtık kara aba, bol şalvar, dokuma bel kuşağı, aşınmış deri yemeni, "
        "derin kahveler, soluk siyahlar, okra, rüzgârda yıpranmış ten."
    ) == []

    # 2) Degisen EN alaninda LLM 1. turda "derin kahilidler..." dondururse reddedilip 2. tur istenir!
    film = _sk9_film_kur(tmp_path, "sk9_ek2_bozuk_retry")
    cont_yol = film / "continuity.json"
    cont = json.loads(cont_yol.read_text(encoding="utf-8"))
    cont["characters"]["diyavol_pasa"].update({
        "description": (
            "Adult man, slight stoop, wearing dark heavy wool coat, fitted breeches, worn leather boots, "
            "deep browns, faded blacks, ochre"
        ),
        "tr": "Yetişkin erkek, koyu yün ceket giyer.",
        "alanlar": {
            "yas": "adult man",
            "yapi": "slight stoop",
            "kiyafet": "dark heavy wool coat, fitted breeches",
            "ayakkabi": "worn leather boots",
            "palet": "deep browns, faded blacks, ochre",
            "ayirt": "captain's ring on left hand",
        },
        "alanlar_tr": {
            "yas": "yetişkin erkek",
            "yapi": "hafif kamburluk",
            "kiyafet": "koyu yün ceket, pantolon",
            "ayakkabi": "eski deri çizmeler",
            "palet": "derin kahveler, soluk siyahlar, okra",
            "ayirt": "sol elde kaptan yüzüğü",
        },
    })
    _yaz_json(cont_yol, cont)

    temiz_desc = (
        "Adult man, slight stoop, wearing dark wool Ottoman kaftan over coarse linen entari, "
        "loose dark salvar, woven waist sash, worn leather boots, deep browns, dark charcoal, burnt ochre, "
        "captain's ring on left hand"
    )
    alanlar_degisen = {
        "yas": "adult man",
        "yapi": "slight stoop",
        "kiyafet": "dark wool Ottoman kaftan over coarse linen entari, loose dark salvar, woven waist sash",
        "ayakkabi": "worn leather boots",
        "palet": "deep browns, dark charcoal, burnt ochre",
        "ayirt": "captain's ring on left hand",
    }
    tur1_bozuk = {
        "description": temiz_desc,
        "tr": "Yetişkin erkek, kaba keten entari üzerine koyu yün Osmanlı kaftanı, bol koyu şalvar, eski deri çizmeler.",
        "alanlar": alanlar_degisen,
        "alanlar_tr": {
            "yas": "yetişkin erkek",
            "yapi": "hafif kamburluk",
            "kiyafet": "kaba keten entari üzerine koyu yün Osmanlı kaftanı, bol koyu şalvar, dokuma bel kuşağı",
            "ayakkabi": "eski deri çizmeler",
            "palet": "derin kahilidler, koyu kömür, yanık okra",
            "ayirt": "sol elde kaptan yüzüğü",
        },
    }
    tur2_temiz = {
        **tur1_bozuk,
        "alanlar_tr": {
            **tur1_bozuk["alanlar_tr"],
            "palet": "derin kahveler, koyu kömür, yanık okra",
        },
    }

    cagrilar: list[dict] = []
    kuyruk = iter([tur1_bozuk, tur2_temiz])

    def _gonder(g):
        cagrilar.append(g)
        return {"choices": [{"message": {"content": json.dumps(next(kuyruk), ensure_ascii=False)}}]}

    res = su.kimlik_tarif_duzelt(film, "diyavol_pasa", grup="characters", onizle=True, gonder=_gonder)
    assert len(cagrilar) == 2, "Degisen EN alanindaki bozuk TR sozcugu (kahilidler) 1. turda reddedilmeliydi"
    assert "kahilidler" not in res["yeni"]["alanlar_tr"]["palet"].lower()
    assert "kahveler" in res["yeni"]["alanlar_tr"]["palet"].lower()

    # 2b) LLM iki turda da bozuk sozcuk dondururse yedek temiz doner (kahilidler asla sizmaz)
    #     ve eski tr icinde "kahilidler" olsa bile beyaz listeye alinmaz!
    cagrilar_2: list[dict] = []

    def _hep_bozuk(g):
        cagrilar_2.append(g)
        return {"choices": [{"message": {"content": json.dumps(tur1_bozuk, ensure_ascii=False)}}]}

    res_fb = su.kimlik_tarif_duzelt(film, "diyavol_pasa", grup="characters", onizle=True, gonder=_hep_bozuk)
    assert len(cagrilar_2) == 2
    assert "kahilidler" not in res_fb["yeni"]["alanlar_tr"]["palet"].lower()
    assert td.tr_bozuk_sozcukler("derin kahilidler", izinli_adlar=["Yetişkin erkek, derin kahilidler giyer."])

    # 3) Uygula savunma derinligi (onizle=False): bozuk sozcuklu TR adayi 409 ile reddedilir, diske yazilmaz!
    cont_once = cont_yol.read_bytes()
    imza = su.kimlik_imzasi("characters", "diyavol_pasa", cont["characters"]["diyavol_pasa"])
    eski_g = su._kayit_gorunumu(cont["characters"]["diyavol_pasa"])
    for etiket, kotu_yeni in (
        ("bozuk_alanlar_tr", tur1_bozuk),
        ("bozuk_tr", {**tur2_temiz, "tr": "Yetişkin erkek, derin kahilidler içinde Osmanlı kaftanı giyer."}),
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
        with pytest.raises(su.OneriHatasi) as exc:
            su.kimlik_tarif_duzelt(
                film,
                "diyavol_pasa",
                grup="characters",
                onizle=False,
                aday_token=tok,
                if_match=imza,
            )
        assert exc.value.kod == 409, (etiket, exc.value.kod, exc.value.mesaj)
        assert cont_yol.read_bytes() == cont_once, etiket
        assert list(film.glob("continuity.json.*.v1.bak")) == [], etiket


def test_sk9_ek2_m2_diyavol_pasa_yas_ve_tr_plan_eylemi_uyari_duzeltme_ve_409(tmp_path):
    film = _sk9_film_kur(tmp_path, "sk9_ek2_pasa_tr")
    cont_yol = film / "continuity.json"
    cont = json.loads(cont_yol.read_text(encoding="utf-8"))
    temiz_pasa_en = (
        "Adult man, slight stoop, gaunt features, pale deep-set eyes, short dark hair, "
        "weathered wind-beaten skin, wearing dark wool Ottoman kaftan over coarse linen entari, "
        "loose dark salvar, woven waist sash, worn curved-toe leather boots, captain's ring on left hand"
    )
    bozuk_pasa_tr = (
        "Solgun kaptan, orta yaşlı, loş odasında titrek gaz lambası altında parşömen haritaya karanlık rotayı çiziyor."
    )
    pasa_alanlar = {
        "yas": "adult man",
        "yapi": "slight stoop",
        "kiyafet": "dark wool Ottoman kaftan over coarse linen entari, loose dark salvar, woven waist sash",
        "ayakkabi": "worn curved-toe leather boots",
        "ayirt": "captain's ring on left hand",
    }
    pasa_alanlar_tr = {
        "yas": "yetişkin erkek",
        "yapi": "hafif kamburluk",
        "kiyafet": "kaba keten entari üzerine koyu yün Osmanlı kaftanı, bol koyu şalvar, dokuma bel kuşağı",
        "ayakkabi": "kıvrık burunlu eski deri çizmeler",
        "ayirt": "sol elde kaptan yüzüğü",
    }
    cont["characters"]["diyavol_pasa"].update({
        "description": temiz_pasa_en,
        "tr": bozuk_pasa_tr,
        "alanlar": pasa_alanlar,
        "alanlar_tr": pasa_alanlar_tr,
    })
    _yaz_json(cont_yol, cont)

    # 1) Oz-denetim (denetle + tarif_uyarilari) hem yas celiskisini hem TR plan eylemini yakalar!
    den = td.denetle(
        {"desc_en": temiz_pasa_en, "tr": bozuk_pasa_tr, "alanlar": pasa_alanlar, "alanlar_tr": pasa_alanlar_tr, "tur": "insan"},
        tur="insan",
        item_id="diyavol_pasa",
        donem=cont["donem"],
    )
    kodlar = {s["kural"] for s in den["sorunlar"]}
    assert "tr_yas_uyumsuzlugu" in kodlar, den
    assert "tr_plan_eylemi" in kodlar, den

    uyarilar = td.tarif_uyarilari(
        {"desc_en": temiz_pasa_en, "tr": bozuk_pasa_tr, "alanlar": pasa_alanlar, "alanlar_tr": pasa_alanlar_tr, "tur": "insan"},
        tur="insan",
        item_id="diyavol_pasa",
        donem=cont["donem"],
    )
    uy_kodlar = {u["kod"] for u in uyarilar}
    assert "tr_yas_uyumsuzlugu" in uy_kodlar and "tr_plan_eylemi" in uy_kodlar, uyarilar

    # 2) Onizleme (offline bile olsa!) tr_uyarilari gosterir ve temiz kalici serbest tr turetilir!
    res = su.kimlik_tarif_duzelt(film, "diyavol_pasa", grup="characters", onizle=True, gonder=_offline_gonder)
    assert res["degisti"] is True
    assert res.get("tr_uyarilari"), res
    yeni_tr_low = res["yeni"]["tr"].lower()
    assert "orta yaşlı" not in yeni_tr_low, res["yeni"]["tr"]
    assert "çiziyor" not in yeni_tr_low, res["yeni"]["tr"]
    assert "haritaya" not in yeni_tr_low, res["yeni"]["tr"]
    assert "kaftan" in yeni_tr_low and "entari" in yeni_tr_low, res["yeni"]["tr"]

    # 3) Uygula savunma derinligi (onizle=False): temizlenmemis yas celiskisi veya TR plan eylemi 409 ile reddedilir!
    cont_once = cont_yol.read_bytes()
    imza = su.kimlik_imzasi("characters", "diyavol_pasa", cont["characters"]["diyavol_pasa"])
    eski_g = su._kayit_gorunumu(cont["characters"]["diyavol_pasa"])
    for etiket, kotu_tr in (
        ("tr_yas_celiskisi", "Orta yaşlı kaptan, kaba keten entari üzerine koyu yün Osmanlı kaftanı ve eski deri çizmeler giyer."),
        ("tr_plan_eylemi", "Yetişkin erkek, kaba keten entari üzerine koyu yün Osmanlı kaftanı giymiş, haritaya karanlık rotayı çiziyor."),
    ):
        kotu_yeni = {
            "description": temiz_pasa_en,
            "tr": kotu_tr,
            "alanlar": pasa_alanlar,
            "alanlar_tr": pasa_alanlar_tr,
        }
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
        with pytest.raises(su.OneriHatasi) as exc:
            su.kimlik_tarif_duzelt(
                film,
                "diyavol_pasa",
                grup="characters",
                onizle=False,
                aday_token=tok,
                if_match=imza,
            )
        assert exc.value.kod == 409, (etiket, exc.value.kod, exc.value.mesaj)
        assert cont_yol.read_bytes() == cont_once, etiket
        assert list(film.glob("continuity.json.*.v1.bak")) == [], etiket


def test_sk9_ek2_m2_deli_marangoz_en_bare_feet_tr_yalinayak_uyari_duzeltme_ve_409(tmp_path):
    film = _sk9_film_kur(tmp_path, "sk9_ek2_marangoz_tr")
    cont_yol = film / "continuity.json"
    cont = json.loads(cont_yol.read_text(encoding="utf-8"))
    mar_desc = (
        "Adult man, slight stoop, weathered features, grim expression, dark eyes, shoulder-length dark hair, "
        "tanned skin, wearing torn black wool aba over coarse linen entari, bare feet, calloused hands"
    )
    eksik_mar_tr = "Yetişkin adam, yırtık kara yün aba ve kaba keten entari giyen usta marangoz."
    mar_alanlar = {
        "yas": "adult man",
        "yapi": "slight stoop",
        "kiyafet": "torn black wool aba over coarse linen entari",
        "ayakkabi": "bare feet",
    }
    mar_alanlar_tr = {
        "yas": "yetişkin adam",
        "yapi": "hafif kamburluk",
        "kiyafet": "kaba keten entari üzerine yırtık kara yün aba",
        "ayakkabi": "yalınayak",
    }
    cont["characters"]["deli_marangoz"].update({
        "description": mar_desc,
        "tr": eksik_mar_tr,
        "alanlar": mar_alanlar,
        "alanlar_tr": mar_alanlar_tr,
    })
    _yaz_json(cont_yol, cont)

    # 1) Oz-denetim (denetle + tarif_uyarilari) tr_yalinayak_eksik uyarisini yakalar!
    den = td.denetle(
        {"desc_en": mar_desc, "tr": eksik_mar_tr, "alanlar": mar_alanlar, "alanlar_tr": mar_alanlar_tr, "tur": "insan"},
        tur="insan",
        item_id="deli_marangoz",
        donem=cont["donem"],
    )
    assert any(s["kural"] == "tr_yalinayak_eksik" for s in den["sorunlar"]), den

    uy = td.tarif_uyarilari(
        {"desc_en": mar_desc, "tr": eksik_mar_tr, "alanlar": mar_alanlar, "alanlar_tr": mar_alanlar_tr, "tur": "insan"},
        tur="insan",
        item_id="deli_marangoz",
        donem=cont["donem"],
    )
    assert any(u["kod"] == "tr_yalinayak_eksik" for u in uy), uy

    # 2) Onizleme tr_uyarilari gosterir ve serbest tr icine yalinayak yansitir!
    res = su.kimlik_tarif_duzelt(film, "deli_marangoz", grup="characters", onizle=True, gonder=_offline_gonder)
    assert res["degisti"] is True
    assert res.get("tr_uyarilari"), res
    yeni_tr_low = res["yeni"]["tr"].lower()
    assert "yalınayak" in yeni_tr_low or "çıplak ayak" in yeni_tr_low, res["yeni"]["tr"]

    # 3) Uygula savunma derinligi (onizle=False): yalinayak eksik serbest tr 409 ile reddedilir, diske yazilmaz!
    cont_once = cont_yol.read_bytes()
    imza = su.kimlik_imzasi("characters", "deli_marangoz", cont["characters"]["deli_marangoz"])
    eski_g = su._kayit_gorunumu(cont["characters"]["deli_marangoz"])
    kotu_yeni = {
        "description": mar_desc,
        "tr": "Yetişkin adam, kaba keten entari üzerine yırtık kara yün aba giyer.",
        "alanlar": mar_alanlar,
        "alanlar_tr": mar_alanlar_tr,
    }
    tok = su._aday_token_hesapla("characters", "deli_marangoz", imza, kotu_yeni)
    su._aday_kaydet(
        film,
        "characters",
        "deli_marangoz",
        onceki_imza=imza,
        aday_token=tok,
        degisti=True,
        eski=eski_g,
        yeni_gorunum=kotu_yeni,
        duzeltmeler=["test"],
    )
    with pytest.raises(su.OneriHatasi) as exc:
        su.kimlik_tarif_duzelt(
            film,
            "deli_marangoz",
            grup="characters",
            onizle=False,
            aday_token=tok,
            if_match=imza,
        )
    assert exc.value.kod == 409, (exc.value.kod, exc.value.mesaj)
    assert cont_yol.read_bytes() == cont_once
    assert list(film.glob("continuity.json.*.v1.bak")) == []


# =====================================================================
# SK-9 EK-2 FIX (#362 / #363: P1-1, P2-1..4, P3-1..2)
# =====================================================================


def test_sk9_ek2_fix_p1_boy_bone_ve_p3_fonotaktik_yanlis_pozitif_yok(tmp_path):
    # P1-1 + P3-1: gecerli Turkce ve Osmanli sozcuklerinde 0 yanlis pozitif
    assert td.tr_bozuk_sozcukler("orta boy, sağlam yapı") == []
    assert td.tr_bozuk_sozcukler("koyu yün bone, profile uygun başlık") == []
    assert td.tr_bozuk_sozcukler(
        "İshak, teshir, takdir, kataloglar, soyadlar, diyaloglar, şalvar, aba, entari, yemeni, "
        "kaftan, okra, rüzgârda, yıpranmış, miço, diyavol, marangoz, güverte, kalyon"
    ) == []
    # Gercek bozulma hala yakalanir
    assert any("kahilidler" in x.lower() for x in td.tr_bozuk_sozcukler("derin kahilidler, solmuş siyahlar"))

    # "orta boy, sağlam yapı" EN degismediginde byte-esit korunur ve onizle=False 409 VERMEZ!
    film = _sk9_film_kur(tmp_path, "sk9_ek2_fix_boy")
    cont_yol = film / "continuity.json"
    cont = json.loads(cont_yol.read_text(encoding="utf-8"))
    eski_yapi_tr = "orta boy, sağlam yapı"
    cont["characters"]["diyavol_pasa"].update({
        "description": (
            "Adult man, medium build, sturdy frame, wearing dark heavy wool coat, fitted breeches, worn leather boots"
        ),
        "tr": "Yetişkin erkek, orta boy, sağlam yapı, koyu yün ceket giyer.",
        "alanlar": {
            "yas": "adult man",
            "yapi": "medium build, sturdy frame",
            "kiyafet": "dark heavy wool coat, fitted breeches",
            "ayakkabi": "worn leather boots",
        },
        "alanlar_tr": {
            "yas": "yetişkin erkek",
            "yapi": eski_yapi_tr,
            "kiyafet": "koyu yün ceket, pantolon",
            "ayakkabi": "eski deri çizmeler",
        },
    })
    _yaz_json(cont_yol, cont)

    llm_yanit = {
        "description": (
            "Adult man, medium build, sturdy frame, wearing dark wool Ottoman kaftan over coarse linen entari, "
            "loose dark salvar, woven waist sash, worn leather boots"
        ),
        "tr": (
            "Yetişkin erkek, orta boy, sağlam yapı, kaba keten entari üzerine koyu yün Osmanlı kaftanı, "
            "bol koyu şalvar, eski deri çizmeler giyer."
        ),
        "alanlar": {
            "yas": "adult man",
            "yapi": "medium build, sturdy frame",
            "kiyafet": "dark wool Ottoman kaftan over coarse linen entari, loose dark salvar, woven waist sash",
            "ayakkabi": "worn leather boots",
        },
        "alanlar_tr": {
            "yas": "yetişkin erkek",
            "yapi": "orta boylu, dayanıklı gövde",
            "kiyafet": "kaba keten entari üzerine koyu yün Osmanlı kaftanı, bol koyu şalvar, dokuma bel kuşağı",
            "ayakkabi": "eski deri çizmeler",
        },
    }
    res_pre = su.kimlik_tarif_duzelt(
        film,
        "diyavol_pasa",
        grup="characters",
        onizle=True,
        gonder=lambda _g: {"choices": [{"message": {"content": json.dumps(llm_yanit, ensure_ascii=False)}}]},
    )
    assert res_pre["degisti"] is True
    assert res_pre["aday_token"]
    assert res_pre["yeni"]["alanlar_tr"]["yapi"] == eski_yapi_tr, res_pre["yeni"]["alanlar_tr"]

    res_app = su.kimlik_tarif_duzelt(
        film,
        "diyavol_pasa",
        grup="characters",
        onizle=False,
        aday_token=res_pre["aday_token"],
        if_match=res_pre["onceki_imza"],
    )
    assert res_app["yazildi"] is True
    disk_pasa = json.loads(cont_yol.read_text(encoding="utf-8"))["characters"]["diyavol_pasa"]
    assert disk_pasa["alanlar_tr"]["yapi"] == eski_yapi_tr


def test_sk9_ek2_fix_p2_kirli_eski_alanlar_tr_geri_sizmaz_ve_tr_bozuk_llm_tetikler(tmp_path):
    # 1) _alanlar_tr_senkronize: EN eslenmeyen parca ("muted slate") + kirli eski TR ("derin kahilidler, soluk arduvaz")
    #    bozuk sozcugu ASLA geri enjekte etmez!
    senk = su._alanlar_tr_senkronize(
        {"palet": "deep browns, muted slate"},
        {"palet": "deep browns, muted slate"},
        {"palet": "derin kahilidler, soluk arduvaz"},
        osmanli_mi=True,
    )
    assert "kahilidler" not in senk.get("palet", "").lower(), senk

    # 2) EN tamamen temiz, yalniz alanlar_tr["palet"] bozuk ("derin kahilidler, soluk arduvaz") -> LLM tetiklenir ve temizler!
    film = _sk9_film_kur(tmp_path, "sk9_ek2_fix_kirli_tr")
    cont_yol = film / "continuity.json"
    cont = json.loads(cont_yol.read_text(encoding="utf-8"))
    temiz_en = (
        "Adult man, slight stoop, wearing dark wool Ottoman kaftan over coarse linen entari, "
        "loose dark salvar, woven waist sash, worn leather boots, deep browns, muted slate, captain's ring on left hand"
    )
    cont["characters"]["diyavol_pasa"].update({
        "description": temiz_en,
        "tr": (
            "Yetişkin erkek, hafif kamburluk, kaba keten entari üzerine koyu yün Osmanlı kaftanı, "
            "bol koyu şalvar, eski deri çizmeler, sol elde kaptan yüzüğü."
        ),
        "alanlar": {
            "yas": "adult man",
            "yapi": "slight stoop",
            "kiyafet": "dark wool Ottoman kaftan over coarse linen entari, loose dark salvar, woven waist sash",
            "ayakkabi": "worn leather boots",
            "palet": "deep browns, muted slate",
            "ayirt": "captain's ring on left hand",
        },
        "alanlar_tr": {
            "yas": "yetişkin erkek",
            "yapi": "hafif kamburluk",
            "kiyafet": "kaba keten entari üzerine koyu yün Osmanlı kaftanı, bol koyu şalvar, dokuma bel kuşağı",
            "ayakkabi": "eski deri çizmeler",
            "palet": "derin kahilidler, soluk arduvaz",
            "ayirt": "sol elde kaptan yüzüğü",
        },
    })
    _yaz_json(cont_yol, cont)

    cagrilar: list[dict] = []
    temiz_llm = {
        "description": temiz_en,
        "tr": cont["characters"]["diyavol_pasa"]["tr"],
        "alanlar": cont["characters"]["diyavol_pasa"]["alanlar"],
        "alanlar_tr": {
            **cont["characters"]["diyavol_pasa"]["alanlar_tr"],
            "palet": "derin kahveler, soluk arduvaz",
        },
    }

    def _gonder_temiz(g):
        cagrilar.append(g)
        return {"choices": [{"message": {"content": json.dumps(temiz_llm, ensure_ascii=False)}}]}

    res_llm = su.kimlik_tarif_duzelt(film, "diyavol_pasa", grup="characters", onizle=True, gonder=_gonder_temiz)
    assert len(cagrilar) >= 1, "EN temiz / TR bozuk kartta LLM yeniden ceviri icin cagrilmaliydi"
    assert res_llm["yeni"]["alanlar_tr"]["palet"] == "derin kahveler, soluk arduvaz"
    assert res_llm["otomatik_duzeltilemedi"] is False and res_llm["aday_token"]

    # 3) P2-3: Cozulemeyen TR bozulmasi kaldiginda (offline + bilinmeyen EN "muted slate" -> kalan TR uyarisi)
    #    degisti=True olsa bile otomatik_duzeltilemedi=True ve aday_token="" doner!
    cont["characters"]["diyavol_pasa"]["alanlar"]["palet"] = "deep browns, burnished bronze"
    cont["characters"]["diyavol_pasa"]["alanlar_tr"]["palet"] = "derin kahilidler, parlak bronze"
    _yaz_json(cont_yol, cont)
    res_cozulmez = su.kimlik_tarif_duzelt(film, "diyavol_pasa", grup="characters", onizle=True, gonder=_offline_gonder)
    assert res_cozulmez["otomatik_duzeltilemedi"] is True, res_cozulmez
    assert res_cozulmez["aday_token"] == "", res_cozulmez
    assert res_cozulmez["elle_duzenle_mesaji"], res_cozulmez

    # 4) P2-3c: onizle=False 409 hata mesajinda "aday" / "token" / "belirteç" gecmez!
    imza = su.kimlik_imzasi("characters", "diyavol_pasa", cont["characters"]["diyavol_pasa"])
    eski_g = su._kayit_gorunumu(cont["characters"]["diyavol_pasa"])
    kotu_yeni = {
        **temiz_llm,
        "tr": "Yetişkin erkek, derin kahilidler giyer.",
    }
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
    with pytest.raises(su.OneriHatasi) as exc:
        su.kimlik_tarif_duzelt(film, "diyavol_pasa", grup="characters", onizle=False, aday_token=tok, if_match=imza)
    assert exc.value.kod == 409
    msj_low = exc.value.mesaj.lower()
    assert "aday" not in msj_low and "token" not in msj_low and "belirteç" not in msj_low, exc.value.mesaj


def test_sk9_ek2_fix_p2_giyiyor_takiyor_kalici_ve_donem_uyarilari_ek2_raporlar(tmp_path):
    # P2-2: kalici kostum/aksesuar fiilleri yanlis pozitif uretmez; gercek sahne eylemleri yakalanir
    assert td.tr_plan_eylemleri("Yetişkin erkek, kaba keten entari üzerine koyu yün Osmanlı kaftanı giyiyor.") == []
    assert td.tr_plan_eylemleri("Sol elinde kaptan yüzüğü takıyor, belinde dokuma kuşak kuşanıyor.") == []
    assert td.tr_plan_eylemleri("Solgun kaptan parşömen haritaya karanlık rotayı çiziyor.")
    assert td.tr_plan_eylemleri("Alacakaranlık sisinde boruyu üflüyor.")
    assert td.tr_plan_eylemleri("Güverteden dürbünle ufka bakıyor.")

    # P2-4: donem_uyarilari_hesapla ve karakter_uyarilari 4 yeni EK-2 kuralini raporlar!
    film = _sk9_film_kur(tmp_path, "sk9_ek2_fix_donem_uy")
    cont_yol = film / "continuity.json"
    cont = json.loads(cont_yol.read_text(encoding="utf-8"))
    cont["characters"]["diyavol_pasa"].update({
        "description": (
            "Adult man, slight stoop, wearing dark wool Ottoman kaftan over coarse linen entari, "
            "loose dark salvar, worn leather boots"
        ),
        "tr": "Solgun kaptan, orta yaşlı, loş kamarasında parşömen haritaya karanlık rotayı çiziyor.",
        "alanlar": {
            "yas": "adult man",
            "yapi": "slight stoop",
            "kiyafet": "dark wool Ottoman kaftan over coarse linen entari, loose dark salvar",
            "ayakkabi": "worn leather boots",
            "palet": "deep browns, faded blacks, ochre",
        },
        "alanlar_tr": {
            "yas": "yetişkin erkek",
            "yapi": "hafif kamburluk",
            "kiyafet": "kaba keten entari üzerine koyu yün Osmanlı kaftanı, bol koyu şalvar",
            "ayakkabi": "eski deri çizmeler",
            "palet": "derin kahilidler, solmuş siyahlar, okra",
        },
    })
    cont["characters"]["deli_marangoz"].update({
        "description": "Adult man, slight stoop, wearing torn black wool aba over coarse linen entari, bare feet",
        "tr": "Yetişkin adam, kaba keten entari üzerine yırtık kara yün aba giyen usta marangoz.",
        "alanlar": {
            "yas": "adult man",
            "yapi": "slight stoop",
            "kiyafet": "torn black wool aba over coarse linen entari",
            "ayakkabi": "bare feet",
        },
        "alanlar_tr": {
            "yas": "yetişkin adam",
            "yapi": "hafif kamburluk",
            "kiyafet": "kaba keten entari üzerine yırtık kara yün aba",
            "ayakkabi": "yalınayak",
        },
    })
    _yaz_json(cont_yol, cont)

    uy_tum = td.donem_uyarilari_hesapla(film)
    pasa_kodlar = {u["kod"] for u in uy_tum if u["kimlik"] == "diyavol_pasa"}
    mar_kodlar = {u["kod"] for u in uy_tum if u["kimlik"] == "deli_marangoz"}
    assert "tr_bozuk_sozcuk" in pasa_kodlar, pasa_kodlar
    assert "tr_yas_uyumsuzlugu" in pasa_kodlar, pasa_kodlar
    assert "tr_plan_eylemi" in pasa_kodlar, pasa_kodlar
    assert "tr_yalinayak_eksik" in mar_kodlar, mar_kodlar



