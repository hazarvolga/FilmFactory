"""PAKET SK (SK-1..SK-5) TDD dogrulama testleri.

Tum testler tmp_path ve sahte/mock runner ile calisir; canli Filmler/, GPU, FLUX, H3
veya canli MLX-Serve cagrisi yoktur.
"""
from __future__ import annotations

import argparse
import base64
import json
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _karakter_yapilandir as ky  # noqa: E402
import _kart_oner as ko  # noqa: E402
import _kart_profil as kp  # noqa: E402
import _mekan_denetim as md  # noqa: E402
import _plan_bagla as pb  # noqa: E402
import _prompt_zengin as pz  # noqa: E402
import _sureklilik as su  # noqa: E402
import _tarif_denetim as td  # noqa: E402
import gorsel  # noqa: E402
import hikaye  # noqa: E402
import oto  # noqa: E402

_TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aRX0AAAAASUVORK5CYII="
)

OSMANLI_BRIEF = (
    "# Brief: Tarihi Kalyon Fragmani\n"
    "- Tür: Fragman\n"
    "- Amaç: 1670 Osmanlı İstanbul denizcilik gerilim filmi fragmanı\n"
    "- Süre hedefi: 1 dk\n"
    "- Tahmini plan sayısı: 17\n"
    "- Platform ve en-boy oranı: Sinema 21:9\n"
    "- Gösterim bölgesi (ülkeler, ISO kodu): TR\n"
    "- Ton / duygu: Karanlık, gerilim dolu ağır atmosfer\n"
    "- GPU bütçesi (en fazla kaç saat üretim): 4 saat\n"
)

OSMANLI_ANLATIM = (
    "Perde 1 · Kurulum (1670 Galata)\n"
    "1. sc01_sh01 · 1670 Galata ve Haliç Dolunayı: Kara fırtına bulutları arasından sızan gümüş dolunay altında Galata Kulesi ve Osmanlı silüeti.\n"
    "2. sc01_sh02 · Deli Marangoz'un Gece Yürüyüşü: Islak Galata taş sokaklarında yalınayak, yırtık kara abasıyla sisten süzülen Deli Marangoz.\n"
    "3. sc01_sh03 · 58 Toplu Kara Kalyon AMAT: Kasımpaşa tersane rıhtımında gece yarısı sise gömülü dev ziftli meşe savaş kalyonu.\n"
    "4. sc01_sh04 · Kırbaç Süleyman Reis'in Gemiye Binişi: İskele tahtasından kararlı adımlarla karanlık güverteye çıkış.\n"
    "5. sc02_sh01 · Kaptan Diyavol Paşa ve Harita: Gerçek alevli çok loş yağ lambası altında solgun kaptanın parşömen haritada karanlık rotayı çizmesi.\n"
    "6. sc02_sh03 · Direğe Çivilenen Kara Sancak: Kalın siyah dövme demir çivinin çekiç darbeleriyle ana direğe ve kara sancağa çakılması.\n"
    "7. sc02_sh04 · Yasaklı Kitap: Süleyman Reis'in ellerinin mum ışığında yasaklı kitabın ağır parşömen sayfasını çevirmesi.\n"
    "8. sc02_sh05 · Kutu Ardından Bakan Tekinsiz Gözler: Zifiri karanlık yarığın içinden bakan gölgeli figürün tekinsiz gözlerine kamera yaklaşımı.\n"
    "9. sc03_sh01 · Sis Duvarından Çıkan Hayalet Kalyon: Beyaz deniz sisi duvarının derinliklerinden beliren dev altın aslan pruvalı hayalet gemi.\n"
    "10. sc03_sh01b · Tavlon Top Güvertesi ve Yanan Fitiller: Rıhtım tekrarı yerine karanlık dumanlı alt güvertede bronz toplar başında kor gibi parlayan top fitilleri.\n"
    "11. sc03_sh02 · Halatta Koşan Kara Fareler: Islak palamar halatı boyunca sise doğru kaçışan kara fareler.\n"
    "12. sc03_sh03 · Fırtınadaki Görkemli AMAT: 58 toplu kara kalyonun dev Akdeniz dalgaları ve mavi şimşekler altında mücadelesi.\n"
    "13. sc03_sh04 · Denizde Yanan Kalyon: Gece karanlığında kara dalgalar üzerinde alevlere teslim olan dev ahşap gemi.\n"
    "14. sc03_sh05 · Karanlık Ambarda Mumlu Süleyman Reis: Çok loş boş ambarda tek mum aleviyle dehşetle bakan Süleyman Reis.\n"
    "15. sc03_sh06 · Pirinç Boruyu Kaldıran Miço Silüeti: Alacakaranlık sisinde kıyamet borusunu dudağına götüren genç çocuk profili.\n"
    "16. sc04_sh01 · AMAT Pruvasının Kameraya Hücumu: Alevler ve dalgalar arasından kamerayı yutan kara pruva.\n"
)


def _yaz_json(yol: Path, veri: object) -> Path:
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps(veri, ensure_ascii=False, indent=2), encoding="utf-8")
    return yol


def _yaz_png(yol: Path) -> Path:
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_bytes(_TINY_PNG)
    return yol


def _baz_film(tmp_path: Path, ad: str = "sk_film", brief: str = OSMANLI_BRIEF, anlatim: str = OSMANLI_ANLATIM) -> Path:
    film = tmp_path / ad
    for alt in ("00_brief", "01_bible", "02_senaryo", "03_previz", "04_cekim", "05_kurgu", "06_ses"):
        (film / alt).mkdir(parents=True, exist_ok=True)
    (film / "00_brief" / "brief.md").write_text(brief, encoding="utf-8")
    (film / "00_brief" / "anlatim.md").write_text(anlatim, encoding="utf-8")
    _yaz_json(film / "onaylar.json", {"hat_surumu": "2.6", "onaylar": {}, "atlamalar": []})
    return film


def _osmanli_karakter(**degisen: str) -> dict[str, object]:
    baz: dict[str, object] = {
        "title_tr": "Osmanlı kaptanı",
        "tur": "insan",
        "yas": "adult man, seasoned sailor",
        "yas_tr": "deneyimli yetişkin denizci",
        "yapi": "sturdy solid build, upright stance",
        "yapi_tr": "sağlam tok yapı, dik duruş",
        "yuz": "angular weathered face, firm jawline, focused expression",
        "yuz_tr": "köşeli yıpranmış yüz, belirgin çene hattı, odaklanmış ifade",
        "goz": "steady dark brown eyes, deep-set gaze, thick brows",
        "goz_tr": "sabit koyu kahverengi gözler, derin bakış, gür kaşlar",
        "sac": "short dark graying hair, thick mustache",
        "sac_tr": "kısa kırlaşmış koyu saç, gür bıyık",
        "ten": "sun-weathered olive skin, coarse cheek pores",
        "ten_tr": "güneşten yanmış buğday ten, belirgin gözenekler",
        "kiyafet": "dark wool Ottoman kaftan over coarse linen entari, wide crimson sash, loose dark salvar",
        "kiyafet_tr": "kaba keten entari üzerine koyu yün Osmanlı kaftanı, geniş kızıl kuşak, bol koyu şalvar",
        "ayakkabi": "worn dark brown curved-toe leather boots",
        "ayakkabi_tr": "aşınmış koyu kahverengi kıvrık burunlu deri çizmeler",
        "eller": "strong calloused hands, scarred knuckles, plain silver ring",
        "eller_tr": "güçlü nasırlı eller, yara izli eklemler, sade gümüş yüzük",
        "tasinan": "none",
        "tasinan_tr": "yok",
        "palet": "charcoal wool, deep crimson, raw linen, dark leather",
        "palet_tr": "kömür yünü, koyu kızıl, ham keten, koyu deri",
        "ayirt": "wrapped dark cloth kavuk turban over felt cap",
        "ayirt_tr": "keçe külah üzerine sarılı koyu kumaş kavuk",
        "onerilen_alanlar": ["goz", "ten", "palet"],
        "ayiklanan": [],
    }
    baz.update(degisen)
    return baz


# =============================================================================
# SK-1: Donem kostumu tarife zorunlu (yerel + BYOK) ve Avrupa/modern sizinti reddi
# =============================================================================


@pytest.mark.parametrize(
    "sizinti",
    [
        "heavy dark wool coat, leather belt",
        "buttoned coat with collar, dark sash",
        "fitted breeches and leather belt",
        "dark wool breeches with belt",
        "dark kaftan with ornate brass buttons",
        "tailored suit with dark vest",
        "modern shirt with collar",
        "charcoal suit and tie",
        "dark leather jacket",
        "dark wool trousers",
    ],
)
def test_sk1_tarif_denetim_osmanli_doneminde_avrupa_ve_modern_giysileri_hata_olarak_yakalar(sizinti):
    alan = "ayirt" if "ornate brass buttons" in sizinti else "kiyafet"
    der = kp.derle_karakter(_osmanli_karakter(**{alan: sizinti}), baslik_gerekli=False, esnek=True)
    res = td.denetle(der, donem="1670 Ottoman Istanbul, period-accurate costumes, architecture and objects")
    assert res["gecti"] is False, (sizinti, res)
    assert any(s["kural"] == "donem_celiskisi" for s in res["sorunlar"]), (sizinti, res)

    # Donemsiz/cagdas filmde bu ifadeler donem_celiskisi uretmez
    res_cagdas = td.denetle(der, donem="")
    assert not any(s["kural"] == "donem_celiskisi" for s in res_cagdas["sorunlar"])


def test_sk1_karakter_yapilandir_ve_sureklilik_osmanli_kostum_katmanini_zorunlu_tutar_ve_ret_sonrasi_yeniden_yazar(tmp_path, monkeypatch):
    film = _baz_film(tmp_path, "sk1_film")
    _yaz_json(
        film / "continuity.json",
        {
            "donem": "",
            "characters": {
                "suleyman_reis": {"description": "Determined Ottoman captain", "tr": "Süleyman Reis", "tur": "insan"}
            },
            "locations": {},
            "time_of_day": {},
            "objects": {},
        },
    )

    # 1) _karakter_yapilandir kullanici mesaji Osmanli kostum katmanini acikca ister
    baglam = ky.proje_baglami(film, "suleyman_reis")
    msg = ky.yapilandir_kullanici_mesaji("Süleyman Reis kararlı Osmanlı denizcisi", "suleyman_reis", baglam)
    low_msg = msg.lower()
    assert "kaftan" in low_msg and ("shalwar" in low_msg or "salvar" in low_msg) and "sash" in low_msg

    # 2) _sureklilik._girdi de brief/anlatimdan cikan doneme gore kostum katmanini tasir
    su_girdi = su._girdi(OSMANLI_BRIEF, [], anlatim=OSMANLI_ANLATIM)
    assert "kaftan" in su_girdi.lower() and ("breeches" in su_girdi.lower() or "buttoned coat" in su_girdi.lower())

    # 3) Hem yerel hem BYOK yolunda Avrupa kostum sizintisi reddedilir ve yeniden yazim dongusu tetiklenir
    bozuk = _osmanli_karakter(
        kiyafet="heavy dark wool coat, fitted breeches, leather belt",
        ayirt="ornate brass buttons on coat cuffs",
    )
    duzgun = _osmanli_karakter()

    for byok in (False, True):
        if byok:
            cfg = tmp_path / "byok_cfg.json"
            cfg.write_text(json.dumps({"hikaye_modeli": "openai_uyumlu"}), encoding="utf-8")
            monkeypatch.setenv("SINEMA_CONFIG", str(cfg))
            monkeypatch.setenv("FF_PROMPT_BASE_URL", "https://ornek.invalid/v1")
            monkeypatch.setenv("FF_PROMPT_API_KEY", "sk-test-dummy-key")
            monkeypatch.setenv("FF_PROMPT_MODEL", "bulut/test-model")
        else:
            monkeypatch.delenv("SINEMA_CONFIG", raising=False)
            monkeypatch.delenv("FF_PROMPT_BASE_URL", raising=False)
            monkeypatch.delenv("FF_PROMPT_API_KEY", raising=False)
            monkeypatch.delenv("FF_PROMPT_MODEL", raising=False)

        cagrilar = []
        kuyruk = iter([bozuk, duzgun])

        def sahte_sohbet(govde):
            cagrilar.append(govde)
            return {"choices": [{"message": {"content": json.dumps(next(kuyruk), ensure_ascii=False)}}]}

        monkeypatch.setattr(ky._yorumcu, "hikaye_sohbet", sahte_sohbet)
        sonuc = ky.yapilandir("Süleyman Reis kararlı Osmanlı denizcisi", film_dir=film, item_id="suleyman_reis")
        assert len(cagrilar) == 2, f"byok={byok} iken ret -> yeniden yazim tetiklenmedi"
        assert "fitted breeches" in cagrilar[1]["messages"][-1]["content"].lower()
        assert "kaftan" in sonuc["text"].lower()
        assert "breeches" not in sonuc["text"].lower()

    # 4) _kart_oner de ayni ret -> yeniden yazim dongusunu tetikler
    bozuk_oneri = {k: v for k, v in bozuk.items() if k not in ("onerilen_alanlar", "ayiklanan")}
    duzgun_oneri = {k: v for k, v in duzgun.items() if k not in ("onerilen_alanlar", "ayiklanan")}
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    cont["donem"] = "1670 Ottoman Istanbul, period-accurate costumes"
    ko_cagri = []
    ko_kuyruk = iter([[bozuk_oneri], [duzgun_oneri]])

    def sahte_ko_llm(sistem, kullanici, sicaklik, sema):
        ko_cagri.append(kullanici)
        return next(ko_kuyruk)

    oneriler = ko.tasarimlar(film, cont, "characters", "suleyman_reis", llm=sahte_ko_llm, adet=1)
    assert len(ko_cagri) == 2
    assert len(oneriler) == 1 and "kaftan" in oneriler[0]["desc_en"].lower()


# =============================================================================
# SK-2: Uydurma ozellik temizligi (in his middle years, lean frame, captain's age)
# =============================================================================


def test_sk2_uydurma_yas_ve_beden_denetim_ve_deterministik_temizlik():
    kaynak_marangoz = "Islak Galata taş sokaklarında yalınayak, yırtık kara abasıyla sisten süzülen Deli Marangoz."
    uydurma_marangoz = _osmanli_karakter(
        yas="man in his middle years",
        yas_tr="orta yaşlarında adam",
        yapi="lean frame, slight stoop in posture",
        yapi_tr="ince yapılı, hafif kambur duruş",
        kiyafet="torn black wool aba over coarse linen entari, woven belt",
        kiyafet_tr="kaba keten entari üzerine yırtık kara yün aba, dokuma kuşak",
        ayakkabi="barefoot, calloused weathered feet",
        ayakkabi_tr="yalınayak, nasırlı yıpranmış ayaklar",
    )
    der_m = kp.derle_karakter(uydurma_marangoz, baslik_gerekli=False, esnek=True)
    res_m = td.denetle(der_m, donem="1670 Ottoman Istanbul", kaynak_tarif=kaynak_marangoz)
    assert res_m["gecti"] is False
    assert any(s["kural"] == "uydurma_nitelik" for s in res_m["sorunlar"])

    # Meslek/unvan iceren sahte yas ("captain's age") kaynak bos olsa bile reddedilir
    uydurma_pasa = _osmanli_karakter(
        yas="captain's age",
        yas_tr="kaptanın yaşı",
        yapi="slender, worn frame, slight stoop",
    )
    der_p = kp.derle_karakter(uydurma_pasa, baslik_gerekli=False, esnek=True)
    res_p = td.denetle(der_p, donem="1670 Ottoman Istanbul", kaynak_tarif="Solgun kaptan haritada rota çizer.")
    assert res_p["gecti"] is False
    assert any(s["kural"] == "uydurma_nitelik" for s in res_p["sorunlar"])
    res_p_bos = td.denetle(der_p, donem="1670 Ottoman Istanbul", kaynak_tarif="")
    assert any(s["kural"] == "uydurma_nitelik" for s in res_p_bos["sorunlar"])

    # Deterministik temizlik uydurma yas/beden ifadelerini ayiklar, somut kaynak ayrintilarini korur
    temiz_alan, ayik = td.alanlari_temizle(
        {
            "yas": "man in his middle years",
            "yapi": "lean frame, slight stoop in posture",
            "kiyafet": "torn black wool aba over coarse linen entari",
            "ayakkabi": "barefoot, calloused weathered feet",
        },
        kaynak_tarif=kaynak_marangoz,
    )
    assert "middle years" not in temiz_alan["yas"].lower()
    assert "lean frame" not in temiz_alan["yapi"].lower()
    assert "torn black wool aba" in temiz_alan["kiyafet"].lower()
    assert "barefoot" in temiz_alan["ayakkabi"].lower()
    assert ayik

    temiz_pasa, ayik_p = td.alanlari_temizle(
        {"yas": "captain's age", "yapi": "slender, worn frame"},
        kaynak_tarif="Solgun kaptan Diyavol Paşa",
    )
    assert "captain's age" not in temiz_pasa["yas"].lower()
    assert temiz_pasa["yas"].strip() != ""
    assert ayik_p


# =============================================================================
# SK-3: Yer adi celiskisi ve tarihi Osmanli/Istanbul silueti denetimi
# =============================================================================


def test_sk3_halic_bosphorus_celiskisi_duzeltilir_ve_osmanli_silueti_korunur(tmp_path):
    kaynak = "1670 Galata ve Haliç Dolunayı: Gümüş dolunay altında Galata Kulesi ve Osmanlı silüeti."
    donem = "1670 Ottoman Istanbul, period-accurate costumes, architecture and objects"

    # 1) Bosphorus -> Golden Horn duzeltmesi + Osmanli silueti (kubbe/minare) korunumu
    bozuk_en = "Wet stone streets of Galata, featuring the silhouette of the Galata Tower and the Bosphorus."
    duz_en, notlar = md.mekan_duzelt(bozuk_en, kaynak_metin=kaynak, donem=donem, dil="en")
    assert "bosphorus" not in duz_en.lower()
    assert "golden horn" in duz_en.lower()
    assert "domes" in duz_en.lower() and "minarets" in duz_en.lower()
    assert notlar

    # 2) Kasimpasa yerine baska yer adi gelirse duzeltilir
    kaynak_k = "Kasımpaşa tersane rıhtımında gece yarısı sise gömülü savaş kalyonu."
    duz_k, not_k = md.mekan_duzelt(
        "Foggy wooden shipyard quay in Karakoy along the harbor.",
        kaynak_metin=kaynak_k,
        donem=donem,
        dil="en",
    )
    assert "karakoy" not in duz_k.lower()
    assert "kasimpasa" in duz_k.lower()
    assert not_k

    # 3) Salt-okunur uyari dedektoru yer_adi_celiskisi ve tarihi_siluet_eksik kodlarini doner
    uyarilar = md.mekan_uyarilari(
        "galata_streets",
        {"description": bozuk_en, "tr": "Galata Kulesi ve Haliç silüeti"},
        kaynak_metin=kaynak,
        donem=donem,
    )
    kodlar = {u["kod"] for u in uyarilar}
    assert "yer_adi_celiskisi" in kodlar
    assert "tarihi_siluet_eksik" in kodlar

    # 4) _sureklilik.temizle mekan tarifini otomatik duzeltir
    ham = {
        "characters": [],
        "locations": [{"id": "galata_streets", "tarif": bozuk_en, "tr": "Galata Kulesi ve Haliç"}],
        "objects": [],
        "time_of_day": [],
        "capture_lock": "",
        "grade_lock": "",
        "kacinilacaklar": "",
        "kacinilacaklar_en": "",
        "donem": donem,
        "gorsel_kurallar": {"bakis_yonu": "", "anatomi": "", "fizik": ""},
        "kurallar_tr": {"capture_lock": "", "grade_lock": "", "audio_default": "", "bakis_yonu": "", "anatomi": "", "fizik": ""},
        "plan_baglari": [],
    }
    temiz = su.temizle(ham, OSMANLI_BRIEF, set(), anlatim=OSMANLI_ANLATIM)
    loc_desc = temiz["oneri"]["locations"]["galata_streets"]
    assert "bosphorus" not in loc_desc.lower()
    assert "golden horn" in loc_desc.lower()
    assert "domes" in loc_desc.lower() and "minarets" in loc_desc.lower()


def test_sk3_p2_ayni_filmde_halic_ve_bogaz_birbirini_degistirmez_ve_bagsiz_belirsiz_yalniz_uyari_verir(tmp_path):
    """SK-3 P2 (#242): Ayni filmde Halic + Bogaz sahneleri birbirini bozmaz; bagsiz belirsiz durumda yalniz uyari uretilir."""
    film_metni = "İlk sahne Galata ve Haliç kıyısında. Son sahne Boğaz açıklarında."
    donem = "1670 Ottoman Istanbul, period-accurate costumes, architecture and objects"

    # 1) galata_halic: kendi kimligi/bagli sahnesi Halic; baska sahnedeki Bogaz istisna sayilmaz -> Bosphorus kalkar, Golden Horn kalir
    duz_halic, not_halic = md.mekan_duzelt(
        "Galata streets above the Bosphorus, no people.",
        kimlik_metni="Galata ve Haliç sokakları",
        bagli_metin="İlk sahne Galata ve Haliç kıyısında.",
        film_metni=film_metni,
        donem=donem,
        loc_id="galata_halic",
        dil="en",
    )
    assert "bosphorus" not in duz_halic.lower()
    assert "golden horn" in duz_halic.lower()
    assert "domes" in duz_halic.lower() and "minarets" in duz_halic.lower()
    assert not_halic

    # 1b) Yalniz loc_id=galata_halic + film_metni (bagli_metin olmadan) verilse dahi kendi kimligindeki Halic kaniti baskindir
    duz_halic_id, _ = md.mekan_duzelt(
        "Galata streets above the Bosphorus, no people.",
        kaynak_metin=film_metni,
        donem=donem,
        loc_id="galata_halic",
        dil="en",
    )
    assert "bosphorus" not in duz_halic_id.lower()
    assert "golden horn" in duz_halic_id.lower()

    # 2) bogaz_aciklari: ayri Bogaz kimligi; baska sahnedeki Halic kaniti Golden Horn ekleyemez, Bosphorus korunur
    bogaz_girdi = "Dark misty Bosphorus strait waters at night, no people."
    duz_bogaz, not_bogaz = md.mekan_duzelt(
        bogaz_girdi,
        kimlik_metni="Boğaz açıkları",
        bagli_metin="Son sahne Boğaz açıklarında.",
        film_metni=film_metni,
        donem=donem,
        loc_id="bogaz_aciklari",
        dil="en",
    )
    assert duz_bogaz == bogaz_girdi
    assert "golden horn" not in duz_bogaz.lower()
    assert "bosphorus" in duz_bogaz.lower()
    assert not_bogaz == []

    # 3) Bagsiz belirsiz durum: mekan hicbir sahne/plana bagli degil, kendi adinda Halic/Bogaz yok, film metninde ikisi de var
    belirsiz_girdi = "Galata streets above the Bosphorus, no people."
    duz_belirsiz, not_belirsiz = md.mekan_duzelt(
        belirsiz_girdi,
        kimlik_metni="Taş sahil sokakları",
        bagli_metin="",
        film_metni=film_metni,
        donem=donem,
        loc_id="galata_sokaklari",
        dil="en",
    )
    assert duz_belirsiz == belirsiz_girdi, f"Belirsiz durumda tarif degismemeli: {duz_belirsiz}"
    assert "golden horn" not in duz_belirsiz.lower()
    assert not_belirsiz

    uy_belirsiz = md.mekan_uyarilari(
        "galata_sokaklari",
        {"description": belirsiz_girdi, "tr": "Taş sahil sokakları"},
        bagli_metin="",
        film_metni=film_metni,
        donem=donem,
    )
    assert any(u["kod"] == "yer_adi_celiskisi" for u in uy_belirsiz), uy_belirsiz

    # 4) _sureklilik.temizle uzerinden iki ayri mekan ayni filmde birbirini etkilemez
    ham = {
        "characters": [],
        "locations": [
            {"id": "galata_halic", "tarif": "Galata streets above the Bosphorus, no people.", "tr": "Galata ve Haliç"},
            {"id": "bogaz_aciklari", "tarif": bogaz_girdi, "tr": "Boğaz açıkları"},
            {"id": "galata_sokaklari", "tarif": belirsiz_girdi, "tr": "Taş sahil sokakları"},
        ],
        "objects": [],
        "time_of_day": [],
        "capture_lock": "",
        "grade_lock": "",
        "kacinilacaklar": "",
        "kacinilacaklar_en": "",
        "donem": donem,
        "gorsel_kurallar": {"bakis_yonu": "", "anatomi": "", "fizik": ""},
        "kurallar_tr": {"capture_lock": "", "grade_lock": "", "audio_default": "", "bakis_yonu": "", "anatomi": "", "fizik": ""},
        "plan_baglari": [],
    }
    temiz = su.temizle(ham, "# Brief\n- Amaç: 1670 Osmanlı İstanbul\n", set(), anlatim=film_metni)
    assert "bosphorus" not in temiz["oneri"]["locations"]["galata_halic"].lower()
    assert "golden horn" in temiz["oneri"]["locations"]["galata_halic"].lower()
    assert temiz["oneri"]["locations"]["bogaz_aciklari"] == bogaz_girdi
    assert "golden horn" not in temiz["oneri"]["locations"]["bogaz_aciklari"].lower()
    assert temiz["oneri"]["locations"]["galata_sokaklari"] == belirsiz_girdi
    assert any("galata_sokaklari" in u for u in temiz["uyarilar"])


# =============================================================================
# SK-4: Eksik kimlik onerileri (ust + sahne duzeyi) + pilot otomatik terfi & baglama
# =============================================================================


def test_sk4_eksik_kimlik_onerileri_tum_adlandirilmis_ogeleri_ve_sahne_duzeyini_doldurur(tmp_path):
    film = _baz_film(tmp_path, "sk4_eksik")
    cont = {
        "donem": "1670 Ottoman Istanbul, period-accurate costumes, architecture and objects",
        "characters": {
            "deli_marangoz": {"description": "Ottoman carpenter", "tr": "Deli Marangoz", "tur": "insan"},
            "suleyman_reis": {"description": "Ottoman sailor", "tr": "Süleyman Reis", "tur": "insan"},
            "diyavol_pasa": {"description": "Ottoman captain", "tr": "Diyavol Paşa", "tur": "insan"},
        },
        "locations": {
            "galata_streets": {"description": "Galata stone street", "tr": "Galata sokakları"},
            "shipyard_wharf": {"description": "Kasimpasa shipyard quay", "tr": "Kasımpaşa rıhtımı"},
            "captain_quarters": {"description": "Captain cabin", "tr": "Kaptan kamarası"},
            "ship_deck": {"description": "Main deck of galleon", "tr": "Ana güverte"},
            "empty_hold": {"description": "Empty cargo hold", "tr": "Boş ambar"},
        },
        "time_of_day": {
            "silver_full_moon": {"description": "Silver full moon through storm clouds", "tr": "Gümüş dolunay"},
            "midnight_fog": {"description": "Deep night shrouded in fog", "tr": "Sisli gece yarısı"},
            "twilight_dawn": {"description": "Twilight mist", "tr": "Alacakaranlık sisi"},
        },
        "objects": {
            "galleon_amat": {"description": "58-gun Ottoman war galleon AMAT", "tr": "AMAT kalyonu", "tur": "tasit"},
            "parchment_map": {"description": "Parchment map", "tr": "Parşömen harita", "tur": "diger"},
            "forbidden_book": {"description": "Forbidden manuscript book", "tr": "Yasaklı kitap", "tur": "donem_esya"},
        },
    }
    sahneler = [
        {"id": "s06", "no": 6, "baslik": "Direğe Çivilenen Kara Sancak",
         "olay": "Kalın siyah dövme demir çivinin çekiç darbeleriyle ana direğe ve kara sancağa çakılması.",
         "planlar": ["sc02_sh03"], "yeni_oneriler": []},
        {"id": "s07", "no": 7, "baslik": "Yasaklı Kitap",
         "olay": "Süleyman Reis'in ellerinin mum ışığında yasaklı kitabın sayfasını çevirmesi.",
         "planlar": ["sc02_sh04"], "yeni_oneriler": []},
        {"id": "s08", "no": 8, "baslik": "Tekinsiz Gözler",
         "olay": "Zifiri karanlık yarığın içinden bakan gölgeli figürün tekinsiz gözleri.",
         "planlar": ["sc02_sh05"], "yeni_oneriler": []},
        {"id": "s09", "no": 9, "baslik": "Sis Duvarından Çıkan Hayalet Kalyon",
         "olay": "Beyaz deniz sisi duvarının derinliklerinden beliren dev altın aslan pruvalı hayalet gemi.",
         "planlar": ["sc03_sh01"], "yeni_oneriler": []},
        {"id": "s10", "no": 10, "baslik": "Tavlon Top Güvertesi ve Yanan Fitiller",
         "olay": "Rıhtım tekrarı yerine karanlık dumanlı alt güvertede bronz toplar başında kor gibi parlayan top fitilleri.",
         "planlar": ["sc03_sh01b"], "yeni_oneriler": []},
        {"id": "s11", "no": 11, "baslik": "Halatta Koşan Kara Fareler",
         "olay": "Islak palamar halatı boyunca kaçışan kara fareler.",
         "planlar": ["sc03_sh02"], "yeni_oneriler": []},
        {"id": "s12", "no": 12, "baslik": "Fırtınadaki Görkemli AMAT",
         "olay": "58 toplu kara kalyonun dev Akdeniz dalgaları ve mavi şimşekler altında mücadelesi.",
         "planlar": ["sc03_sh03"], "yeni_oneriler": []},
        {"id": "s13", "no": 13, "baslik": "Denizde Yanan Kalyon",
         "olay": "Gece karanlığında kara dalgalar üzerinde alevlere teslim olan dev ahşap gemi.",
         "planlar": ["sc03_sh04"], "yeni_oneriler": []},
        {"id": "s15", "no": 15, "baslik": "Pirinç Boruyu Kaldıran Miço Silüeti",
         "olay": "Alacakaranlık sisinde kıyamet borusunu dudağına götüren genç çocuk profili.",
         "planlar": ["sc03_sh06"], "yeni_oneriler": []},
        {"id": "s16", "no": 16, "baslik": "AMAT Pruvasının Kameraya Hücumu",
         "olay": "Alevler ve dalgalar arasından kamerayı yutan kara pruva.",
         "planlar": ["sc04_sh01"], "yeni_oneriler": []},
    ]
    shots = [
        {"id": s["planlar"][0], "engine": "h3", "purpose": s["baslik"], "notes_tr": s["olay"],
         "characters": [], "location": "", "time": "", "props": []}
        for s in sahneler
    ]
    _yaz_json(film / "continuity.json", cont)
    _yaz_json(film / "02_senaryo" / "senaryo.json", {"sahneler": sahneler, "yeni_oneriler": []})
    _yaz_json(film / "03_previz" / "shotlist.json", {"shots": shots})

    # 1) planlari_bagla tek basina continuity.json'a YAZMAZ (PV-3 korunumu),
    #    ancak hem ust duzey senaryo.yeni_oneriler hem sahneler[*].yeni_oneriler dolar!
    res = pb.planlari_bagla(film, yaz=True, kaynak="otomatik")
    assert json.loads((film / "continuity.json").read_text(encoding="utf-8")) == cont

    id_en_set = {o["id_en"] for o in res["yeni_oneriler"]}
    beklenen_idler = {
        "mico", "kara_fareler", "hayalet_kalyon", "tekinsiz_gozlu_figur",
        "kara_sancak", "demir_civi", "cekic", "bronz_toplar", "top_fitili", "mum", "pirinc_boru",
        "acik_deniz", "top_guvertesi", "firtina_gecesi",
    }
    assert beklenen_idler <= id_en_set, f"Eksik kalanlar: {beklenen_idler - id_en_set}"

    sen_disk = json.loads((film / "02_senaryo" / "senaryo.json").read_text(encoding="utf-8"))
    assert len(sen_disk["yeni_oneriler"]) >= len(beklenen_idler)
    sahne_by_id = {s["id"]: s for s in sen_disk["sahneler"]}
    assert any("sancak" in y["ad"].lower() for y in sahne_by_id["s06"]["yeni_oneriler"])
    assert any("bronz" in y["ad"].lower() for y in sahne_by_id["s10"]["yeni_oneriler"])
    assert any("top güvertesi" in y["ad"].lower() for y in sahne_by_id["s10"]["yeni_oneriler"])
    assert any("miço" in y["ad"].lower() for y in sahne_by_id["s15"]["yeni_oneriler"])
    assert any("açık deniz" in y["ad"].lower() for y in sahne_by_id["s13"]["yeni_oneriler"])
    assert any("fırtına gecesi" in y["ad"].lower() for y in sahne_by_id["s12"]["yeni_oneriler"])


def test_sk4_pilot_otomatik_terfi_continuityye_yazar_yonetmeni_ezmez_ve_planlara_baglar(tmp_path):
    film = _baz_film(tmp_path, "sk4_terfi")
    cont = {
        "donem": "1670 Ottoman Istanbul, period-accurate costumes, architecture and objects",
        "characters": {
            "suleyman_reis": {
                "description": "Director locked custom Ottoman captain description",
                "tr": "Süleyman Reis",
                "tur": "insan",
                "kaynak": "yonetmen",
            }
        },
        "locations": {
            "shipyard_wharf": {"description": "Kasimpasa wooden quay", "tr": "Tersane rıhtımı", "kaynak": "yonetmen"},
            "ship_deck": {"description": "Open main deck of galleon", "tr": "Ana güverte", "kaynak": "yonetmen"},
        },
        "time_of_day": {
            "midnight_fog": {"description": "Deep foggy night", "tr": "Sisli gece", "kaynak": "yonetmen"},
        },
        "objects": {
            "galleon_amat": {"description": "58-gun Ottoman galleon AMAT", "tr": "AMAT kalyonu", "tur": "tasit", "kaynak": "yonetmen"},
        },
    }
    sahneler = [
        {"id": "s06", "no": 6, "baslik": "Direğe Çivilenen Kara Sancak",
         "olay": "Kalın siyah dövme demir çivinin çekiç darbeleriyle ana direğe ve kara sancağa çakılması.",
         "planlar": ["sc02_sh03"], "yeni_oneriler": []},
        {"id": "s09", "no": 9, "baslik": "Sis Duvarından Çıkan Hayalet Kalyon",
         "olay": "Beyaz deniz sisi duvarının derinliklerinden beliren dev altın aslan pruvalı hayalet kalyon.",
         "planlar": ["sc03_sh01"], "yeni_oneriler": []},
        {"id": "s10", "no": 10, "baslik": "Tavlon Top Güvertesi ve Yanan Fitiller",
         "olay": "Rıhtım tekrarı yerine karanlık dumanlı alt güvertede bronz toplar başında kor gibi parlayan top fitilleri.",
         "planlar": ["sc03_sh01b"], "yeni_oneriler": []},
        {"id": "s11", "no": 11, "baslik": "Halatta Koşan Kara Fareler",
         "olay": "Islak palamar halatı boyunca kaçışan kara fareler.",
         "planlar": ["sc03_sh02"], "yeni_oneriler": []},
        {"id": "s12", "no": 12, "baslik": "Fırtınadaki Görkemli AMAT",
         "olay": "58 toplu kara kalyonun dev Akdeniz dalgaları ve mavi şimşekler altında mücadelesi.",
         "planlar": ["sc03_sh03"], "yeni_oneriler": []},
        {"id": "s15", "no": 15, "baslik": "Pirinç Boruyu Kaldıran Miço Silüeti",
         "olay": "Alacakaranlık sisinde pirinç boruyu dudağına götüren Miço silüeti.",
         "planlar": ["sc03_sh06"], "yeni_oneriler": []},
    ]
    shots = [
        {"id": s["planlar"][0], "engine": "h3", "purpose": s["baslik"], "notes_tr": s["olay"],
         "characters": [], "location": "", "time": "", "props": []}
        for s in sahneler
    ]
    _yaz_json(film / "continuity.json", cont)
    _yaz_json(film / "02_senaryo" / "senaryo.json", {"sahneler": sahneler, "yeni_oneriler": []})
    _yaz_json(film / "03_previz" / "shotlist.json", {"shots": shots})

    uyarilar: list[str] = []
    terfi = oto._pilot_onerileri_terfi_ve_bagla(film, uyarilar)
    assert terfi["eklenen"]

    cont_son = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    # Yonetmen kaydi asla ezilmemeli
    assert cont_son["characters"]["suleyman_reis"]["description"] == "Director locked custom Ottoman captain description"
    assert cont_son["characters"]["suleyman_reis"]["kaynak"] == "yonetmen"

    # Yeni ogeler kaynak="otomatik" ile terfi etmis olmali
    assert cont_son["characters"]["mico"]["kaynak"] == "otomatik"
    assert cont_son["characters"]["kara_fareler"]["kaynak"] == "otomatik"
    assert cont_son["objects"]["kara_sancak"]["kaynak"] == "otomatik"
    assert cont_son["objects"]["bronz_toplar"]["kaynak"] == "otomatik"
    assert cont_son["objects"]["pirinc_boru"]["kaynak"] == "otomatik"
    assert cont_son["objects"]["hayalet_kalyon"]["kaynak"] == "otomatik"
    assert cont_son["locations"]["acik_deniz"]["kaynak"] == "otomatik"
    assert cont_son["locations"]["top_guvertesi"]["kaynak"] == "otomatik"
    assert cont_son["time_of_day"]["firtina_gecesi"]["kaynak"] == "otomatik"

    # Planlara baglanmis olmali
    sl_son = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    by_id = {s["id"]: s for s in sl_son["shots"]}
    assert "kara_sancak" in by_id["sc02_sh03"]["props"]
    assert "hayalet_kalyon" in by_id["sc03_sh01"]["props"]
    assert by_id["sc03_sh01"]["location"] == "acik_deniz"
    assert by_id["sc03_sh01b"]["location"] == "top_guvertesi"
    assert "bronz_toplar" in by_id["sc03_sh01b"]["props"]
    assert "kara_fareler" in by_id["sc03_sh02"]["characters"]
    assert by_id["sc03_sh03"]["location"] == "acik_deniz"
    assert by_id["sc03_sh03"]["time"] == "firtina_gecesi"
    assert "mico" in by_id["sc03_sh06"]["characters"]
    assert "pirinc_boru" in by_id["sc03_sh06"]["props"]


def test_sk4_p2_yok_sayilan_oneri_otomatik_ve_toplu_terfide_atlanir_tekil_yonetmen_terfisi_ekler_ve_cikarir(tmp_path):
    """SK-4/SK-6 P2 (#243): Yok sayilan oge pilot/toplu terfide geri donmez; acik tekil yonetmen terfisi ekler ve yok_sayilanlar'dan cikarir."""
    import _senaryo

    film = _baz_film(tmp_path, "sk4_yoksay")
    cont = {
        "donem": "1670 Ottoman Istanbul, period-accurate costumes, architecture and objects",
        "characters": {},
        "locations": {},
        "time_of_day": {},
        "objects": {},
    }
    sahneler = [
        {
            "id": "s06",
            "no": 6,
            "baslik": "Direğe Çivilenen Kara Sancak",
            "olay": "Kalın demir çivi ve çekiç darbeleriyle kara sancak ana direğe çakılır.",
            "planlar": ["sc02_sh03"],
            "yeni_oneriler": [
                {"tur": "nesne", "ad": "Kara sancak", "neden": "Sahnede geçer."},
                {"tur": "nesne", "ad": "Demir çivi", "neden": "Sahnede geçer."},
            ],
        }
    ]
    shots = [
        {"id": "sc02_sh03", "engine": "h3", "purpose": "Direğe Çivilenen Kara Sancak",
         "notes_tr": "Kalın demir çivi ve çekiç ile kara sancak direğe çakılır.",
         "characters": [], "location": "", "time": "", "props": []}
    ]
    _yaz_json(film / "continuity.json", cont)
    _yaz_json(film / "02_senaryo" / "senaryo.json", {
        "sahneler": sahneler,
        "yeni_oneriler": [
            {"tur": "nesne", "ad": "Kara sancak", "neden": "Üst düzey öneri."},
            {"tur": "nesne", "ad": "Demir çivi", "neden": "Üst düzey öneri."},
        ],
    })
    _yaz_json(film / "03_previz" / "shotlist.json", {"shots": shots})

    # Yonetmen "Kara sancak" onerisini yok sayar
    _senaryo.oneri_yok_say(film, "Kara sancak", tur="nesne")
    assert any(o["ad"] == "Kara sancak" for o in _senaryo.yok_sayilanlar(film))

    # 1) Pilot otomatik terfi (kaynak="otomatik") yeniden calisir -> Kara sancak continuity.json'a EKLENMEZ
    uyarilar: list[str] = []
    oto._pilot_onerileri_terfi_ve_bagla(film, uyarilar)
    cont_oto = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    assert "kara_sancak" not in (cont_oto.get("objects") or {})
    assert "demir_civi" in (cont_oto.get("objects") or {})

    # 2) Toplu terfi (tumu=True) -> yok sayilan Kara sancak'i atlar
    toplu = su.onerileri_terfi_et(film, yaz=True, tumu=True)
    assert "kara_sancak" not in [e["id"] for e in toplu["eklenen"]]
    assert any(a["id"] == "kara_sancak" and a["neden"] == "yok_sayildi" for a in toplu["atlanan"])
    cont_toplu = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    assert "kara_sancak" not in (cont_toplu.get("objects") or {})

    # 3) Acik tekil yonetmen terfisi (kaynak="yonetmen", secili adlar=["Kara sancak"], tumu=False)
    #    -> continuity.json'a ekler VE yok_sayilanlar'dan cikarir
    tekil = su.onerileri_terfi_et(film, adlar=["Kara sancak"], yaz=True, kaynak="yonetmen", tumu=False)
    assert any(e["id"] == "kara_sancak" for e in tekil["eklenen"])
    cont_son = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    assert "kara_sancak" in (cont_son.get("objects") or {})
    assert cont_son["objects"]["kara_sancak"]["kaynak"] == "yonetmen"
    assert not any(o["ad"].casefold() == "kara sancak" for o in _senaryo.yok_sayilanlar(film))


# =============================================================================
# SK-5: Keyframe anakronizm yasagi + eylem koruma + acik deniz yalitimi
# =============================================================================


def test_sk5_keyframe_tarihsel_anakronizm_negatif_ve_avoid_ekler_donemsizde_degismez(tmp_path, monkeypatch):
    film = _baz_film(tmp_path, "sk5_neg")
    cont_hist = {
        "donem": "1670 Ottoman Istanbul, period-accurate costumes, architecture and objects",
        "characters": {
            "mico": {"description": "Young Ottoman cabin boy in coarse linen entari and woolen sash", "tur": "insan"}
        },
        "locations": {},
        "time_of_day": {},
        "objects": {},
    }
    shot = {
        "id": "sc03_sh06",
        "engine": "h3",
        "size": "Medium shot",
        "angle": "Eye level",
        "characters": ["mico"],
        "purpose": "Pirinç Boruyu Kaldıran Miço Silüeti",
        "notes_tr": "Alacakaranlık sisinde kıyamet borusunu dudağına götüren genç çocuk profili.",
        "start_state": "Young Ottoman cabin boy raising a plain historic valveless brass horn",
    }
    _yaz_json(film / "continuity.json", cont_hist)
    _yaz_json(film / "03_previz" / "shotlist.json", {"shots": [shot]})

    cagrilar = []

    def sahte_motor(islem, prompt, cikti, w=1344, h=768, seed=42, gorseller=(), dry=False, negatif=""):
        cagrilar.append({"islem": islem, "prompt": prompt, "negatif": negatif})
        _yaz_png(Path(cikti))
        _yaz_json(Path(str(cikti) + ".json"), {"islem": islem, "prompt": prompt, "negatif": negatif, "girdiler": []})
        return cikti

    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda _f: film)
    monkeypatch.setattr(gorsel._ortak, "ayarlar", lambda: {})
    monkeypatch.setattr(gorsel, "calistir_motor", sahte_motor)

    gorsel.k_kare(argparse.Namespace(film=str(film), shot="sc03_sh06", aday=1, seed=42, mod="foto", dry_run=False, hangi="baslangic"))
    assert len(cagrilar) == 1
    neg_low = cagrilar[0]["negatif"].lower()
    prompt_low = cagrilar[0]["prompt"].lower()
    for yasak in ("valved trumpet", "piston valves", "brass band horn", "buttoned coat", "tailored suit",
                  "modern shirt", "wristwatch", "kerosene lamp", "electric light", "modern clothing"):
        assert yasak in neg_low, (yasak, neg_low)
    assert "avoid:" in prompt_low and "valved trumpet" in prompt_low

    # Donemsiz filmde keyframe negatif ve Avoid eklenmez
    film_mod = _baz_film(tmp_path, "sk5_mod", brief="# Brief\n- Amaç: Modern şehir belgeseli\n", anlatim="Günümüz şehri.")
    _yaz_json(film_mod / "continuity.json", {"donem": "", "characters": {}, "locations": {}, "time_of_day": {}, "objects": {}})
    _yaz_json(film_mod / "03_previz" / "shotlist.json", {"shots": [{"id": "sh1", "engine": "h3", "start_state": "City street"}]})
    cagrilar.clear()
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda _f: film_mod)
    gorsel.k_kare(argparse.Namespace(film=str(film_mod), shot="sh1", aday=1, seed=42, mod="foto", dry_run=False, hangi="baslangic"))
    assert cagrilar[0]["negatif"] == ""
    assert "valved trumpet" not in cagrilar[0]["prompt"].lower()


def test_sk5_eylem_koruma_alevler_hucum_sancak_fitil_dusmez_ve_acik_deniz_yalitilir(tmp_path, monkeypatch):
    film = _baz_film(tmp_path, "sk5_eylem")
    deck_png = _yaz_png(film / "01_bible" / "referans" / "mekan" / "ship_deck__plaka__s42.png")
    wharf_png = _yaz_png(film / "01_bible" / "referans" / "mekan" / "shipyard_wharf__plaka__s42.png")
    cont = {
        "donem": "1670 Ottoman Istanbul, period-accurate costumes, architecture and objects",
        "characters": {},
        "locations": {
            "ship_deck": {"description": "Wooden main deck planks of galleon", "tr": "Ana güverte", "ref": deck_png.relative_to(film).as_posix()},
            "shipyard_wharf": {"description": "Kasimpasa shipyard wooden quay", "tr": "Tersane rıhtımı", "ref": wharf_png.relative_to(film).as_posix()},
        },
        "time_of_day": {},
        "objects": {
            "galleon_amat": {"description": "Colossal pitch-black 58-gun Ottoman war galleon", "tur": "tasit"},
        },
    }
    shots = [
        {
            "id": "sc03_sh04", "engine": "h3", "size": "Wide shot", "angle": "Eye level",
            "location": "ship_deck",  # eski yanlis baglama bile acik denize sizmamali
            "props": ["galleon_amat"],
            "purpose": "Denizde Yanan Kalyon",
            "notes_tr": "Gece karanlığında kara dalgalar üzerinde alevlere teslim olan dev ahşap gemi.",
            "start_state": "Dark wooden ship floating on black water at night",  # alevler dusmus!
        },
        {
            "id": "sc04_sh01", "engine": "h3", "size": "Wide shot", "angle": "Low angle",
            "location": "ship_deck",
            "props": ["galleon_amat"],
            "purpose": "AMAT Pruvasının Kameraya Hücumu",
            "notes_tr": "Alevler ve dalgalar arasından kamerayı yutan kara pruva.",
            "start_state": "Dark galleon silhouette in the fog",  # hem hucum hem alevler dusmus!
        },
        {
            "id": "sc03_sh01", "engine": "h3", "size": "Wide shot", "angle": "Eye level",
            "location": "shipyard_wharf",
            "purpose": "Sis Duvarından Çıkan Hayalet Kalyon",
            "notes_tr": "Beyaz deniz sisi duvarının derinliklerinden yavaşça beliren dev altın aslan pruvalı hayalet gemi.",
            "start_state": "Ghostly galleon emerging from thick sea fog",
        },
    ]
    _yaz_json(film / "continuity.json", cont)
    _yaz_json(film / "03_previz" / "shotlist.json", {"shots": shots})

    # 1) _plan_bagla acik deniz planlarina shipyard_wharf veya ship_deck baglamaz
    for sh in shots:
        sh_bos = {**sh, "location": ""}
        r = pb.plani_bagla(sh_bos, cont)
        assert r["location"] == "", (sh["id"], r["location"])

    # 2) gorsel.k_kare acik deniz planinda ship_deck / shipyard_wharf plakasini yalitir VE alevler + hucum + acik deniz korunur
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda _f: film)
    monkeypatch.setattr(gorsel._ortak, "ayarlar", lambda: {})
    monkeypatch.setattr(gorsel._referans, "tek_gorunum", lambda p: p)
    sonuclar = {}

    def sahte_motor(islem, prompt, cikti, w=1344, h=768, seed=42, gorseller=(), dry=False, negatif=""):
        sid = Path(cikti).name.split("__")[0]
        sonuclar[sid] = {"prompt": prompt, "gorseller": [Path(g).name for g in gorseller], "negatif": negatif}
        return cikti

    monkeypatch.setattr(gorsel, "calistir_motor", sahte_motor)
    for sid in ("sc03_sh04", "sc04_sh01", "sc03_sh01"):
        gorsel.k_kare(argparse.Namespace(film=str(film), shot=sid, aday=1, seed=42, mod="foto", dry_run=True, hangi="baslangic"))

    # Acik deniz planlarina ship_deck / shipyard_wharf referansi ve tarifi sizmamali
    for sid in ("sc03_sh04", "sc04_sh01", "sc03_sh01"):
        assert "ship_deck__plaka__s42.png" not in sonuclar[sid]["gorseller"], (sid, sonuclar[sid]["gorseller"])
        assert "shipyard_wharf__plaka__s42.png" not in sonuclar[sid]["gorseller"], (sid, sonuclar[sid]["gorseller"])
        assert "open stormy sea" in sonuclar[sid]["prompt"].lower() or "open sea" in sonuclar[sid]["prompt"].lower()

    # Eylem anlari keyframe isteminde kesin korunur
    assert "flames" in sonuclar["sc03_sh04"]["prompt"].lower()
    assert "charging directly toward the camera" in sonuclar["sc04_sh01"]["prompt"].lower()
    assert "flames" in sonuclar["sc04_sh01"]["prompt"].lower()

    # 3) _prompt_zengin.eylem_koru sancak + bronz toplar & yanan fitiller anlarini da korur
    sancak_metin, sancak_ek = pz.eylem_koru(
        "Close-up of wooden mast in fog.",
        "Direğe Çivilenen Kara Sancak: Kalın siyah dövme demir çivinin çekiç darbeleriyle ana direğe ve kara sancağa çakılması.",
    )
    assert "black banner" in sancak_metin.lower() and "iron spike" in sancak_metin.lower() and sancak_ek

    top_metin, top_ek = pz.eylem_koru(
        "Dark smoky lower wooden deck.",
        "Tavlon Top Güvertesi ve Yanan Fitiller: karanlık dumanlı alt güvertede bronz toplar başında kor gibi parlayan top fitilleri.",
    )
    assert "bronze" in top_metin.lower() and "cannon" in top_metin.lower() and "fuse" in top_metin.lower() and top_ek


def test_sk5_p2_eylem_koru_baglamsiz_alev_ve_olumsuzlama_eklemez_baslangic_bitis_ayrilir():
    """SK-5 P2 (#249): Genel alev / somine / olumsuzlama gemi yangini eklemez; bitis eylemi baslangic karesine sizmaz."""
    # 1) Baska nesneye ait alev (somine) -> govde yangini YOK
    m_somine, ek_somine = pz.eylem_koru(
        "Warm cabin interior looking through a rain-streaked window.",
        "Pencereden şöminedeki alevler görünür.",
    )
    assert "flames" not in m_somine.lower() and "hull" not in m_somine.lower()
    assert "alevler" not in ek_somine

    # 2) Olumsuzlanmis cumle ("degil") -> govde yangini YOK
    m_degil, ek_degil = pz.eylem_koru(
        "Wet wooden deck of the dark galleon at night.",
        "Gemi alevler içinde değil; güvertesi ıslak ama sağlam.",
    )
    assert "flames" not in m_degil.lower() and "engulfed" not in m_degil.lower()
    assert "alevler" not in ek_degil

    # 3) Baslangic vs Bitis ayrimi: end_prompt baslangic karesine sizmaz, bitis karesinde korunur
    shot_ayri = {
        "id": "sc_ayri",
        "size": "Wide shot",
        "angle": "Eye level",
        "start_state": "A quiet shot of the intact ship",
        "end_prompt": "Kalyon alevlere teslim olur.",
    }
    baslangic_metin = gorsel.kare_sahnesi(shot_ayri, "baslangic", cont={})
    bitis_metin = gorsel.kare_sahnesi(shot_ayri, "bitis", cont={})
    assert "flames" not in baslangic_metin.lower() and "engulfed" not in baslangic_metin.lower(), baslangic_metin
    assert "flames" in bitis_metin.lower() and "engulfed" in bitis_metin.lower(), bitis_metin

    # 4) Pozitif vaka (sc03_sh04): gemi + alevler ayni olumlu cumlede -> hala VAR
    m_poz, ek_poz = pz.eylem_koru(
        "Dark wooden ship floating on black water at night.",
        "Denizde Yanan Kalyon: Gece karanlığında kara dalgalar üzerinde alevlere teslim olan dev ahşap gemi.",
    )
    assert "flames" in m_poz.lower() and "alevler" in ek_poz


def test_sk5_p2_keyframe_negatif_donem_bolge_profili_ve_brief_suzgeci(tmp_path):
    """SK-5 KAPSAM P2 (#251): Anakronizm negatifleri donem+bolge profilinden turer ve brief'te acikca istenen ogeleri yasaklamaz."""
    # 1) 1670 Osmanli -> valved trumpet / buttoned coat / tailored suit / kerosene lamp negatifte VAR
    film_osm = _baz_film(tmp_path, "sk5_osm")
    cont_osm = {"donem": "1670 Ottoman Istanbul, period-accurate costumes, architecture and objects"}
    neg_osm = gorsel.keyframe_negatif(film_osm, cont_osm).lower()
    assert "valved trumpet" in neg_osm
    assert "buttoned coat" in neg_osm
    assert "tailored suit" in neg_osm
    assert "kerosene lamp" in neg_osm

    # 2) 1890 Paris -> tailored suit / buttoned coat / kerosene lamp negatifte YOK; 20-21. yy anakronizmleri VAR
    film_paris = _baz_film(
        tmp_path,
        "sk5_paris",
        brief="# Brief: Paris\n- Amaç: 1890 Paris sokak draması\n",
        anlatim="1890 Paris bulvarlarında yağmurlu akşam.",
    )
    cont_paris = {"donem": "1890 Paris, 19th-century European costumes and architecture"}
    neg_paris = gorsel.keyframe_negatif(film_paris, cont_paris).lower()
    assert "tailored suit" not in neg_paris, neg_paris
    assert "buttoned coat" not in neg_paris, neg_paris
    assert "kerosene lamp" not in neg_paris, neg_paris
    assert "smartphone" in neg_paris and "neon" in neg_paris

    # 3) Brief/anlatim metninde acikca istenen oge ("takım elbiseli adam", "gaz lambası") ASLA negatife girmez
    film_brief = _baz_film(
        tmp_path,
        "sk5_brief_istek",
        brief="# Brief: Zaman Yolculuğu\n- Amaç: 1670 Osmanlı İstanbul içinde takım elbiseli adam ve gaz lambası taşıyan gezgin\n",
        anlatim="Takım elbiseli adam elinde gaz lambası ile Galata sokaklarında yürür.",
    )
    neg_brief = gorsel.keyframe_negatif(film_brief, cont_osm).lower()
    assert "tailored suit" not in neg_brief, neg_brief
    assert "kerosene lamp" not in neg_brief, neg_brief
    assert "valved trumpet" in neg_brief  # istenmeyen anakronizm hala yasakli

    # 4) Profilsiz / donemsiz film -> donem negatifi YOK
    film_bos = _baz_film(
        tmp_path,
        "sk5_profilsiz",
        brief="# Brief: Çağdaş Film\n- Amaç: Günümüz şehir belgeseli\n",
        anlatim="Çağdaş şehir caddesi.",
    )
    assert gorsel.keyframe_negatif(film_bos, {"donem": ""}) == ""
    assert gorsel.keyframe_negatif(film_bos, {"donem": "contemporary documentary"}) == ""
