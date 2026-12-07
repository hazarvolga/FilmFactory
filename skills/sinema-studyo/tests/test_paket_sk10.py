"""PAKET SK-10 TDD testleri: sureklilik onerisi saglamlastirma.

Kapsam:
1. Ornek sizintisi (`SISTEM` soyutlama + `temizle()` normalize birebir ornek temizligi).
2. Ters koruma (insan yasaklanmamis + anlatimda insan varken kacinilacaklar/kurallar_tr temizligi; `_INSAN_YOK_RE` korunumu).
3. Bos kadro kapisi (`oner()` tek tekrar + `_yaniti_oku` guvenligi + acik uyari; `oto.py` sureklilik ve senaryo hatti durdurma).
4. Unvanli ad taramasi (`X Pasa`, `X Reis`, `Deli X`, `Kaptan X`, `Kirbac X`, bilesik ad tekillestirme, TR harf, SK-9 ayrimi).

Tum testler tmp_path ve sahte `gonder`/runner ile calisir; canli Filmler/, GPU, FLUX, H3 veya MLX-Serve cagrisi yoktur.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _plan_bagla as pb  # noqa: E402
import _senaryo as sen  # noqa: E402
import _sureklilik as su  # noqa: E402
import oto  # noqa: E402

V04_BRIEF = (
    "# Brief: Kalyon Fragmani\n"
    "- Tür: Fragman\n"
    "- Amaç: 1670 Osmanlı İstanbul denizcilik gerilim filmi fragmanı\n"
    "- Süre hedefi: 1 dk\n"
    "- Platform ve en-boy oranı: Sinema 21:9\n"
    "- Gösterim bölgesi (ülkeler, ISO kodu): TR\n"
    "- Ton / duygu: Karanlık, gerilim dolu ağır atmosfer\n"
    "- Yasaklar:\n"
    "- GPU bütçesi (en fazla kaç saat üretim): 4 saat\n"
)

V04_ANLATIM = (
    "Perde 1 · Kurulum (1670 Galata)\n"
    "1. sc01_sh01 · Galata Dolunayı: Galata Kulesi üzerinde fırtına bulutları.\n"
    "2. sc01_sh02 · Deli Marangoz'un Gece Yürüyüşü: Islak Galata taş sokaklarında yalınayak yürüyen Deli Marangoz.\n"
    "3. sc01_sh04 · Kırbaç Süleyman Reis'in Gemiye Binişi: Kırbaç Süleyman Reis iskele tahtasından karanlık güverteye çıkar.\n"
    "4. sc02_sh01 · Diyavol Paşa ve Harita: Diyavol Paşa gaz lambası altında parşömen haritada rota çizer.\n"
    "5. sc02_sh04 · Yasaklı Kitap: Süleyman Reis mum ışığında yasaklı kitabın sayfasını çevirir.\n"
)

V04_SHOTS = [
    {"id": "sc01_sh01", "purpose": "Galata acilisi", "location": "", "time": "", "characters": [], "props": []},
    {"id": "sc01_sh02", "purpose": "Deli Marangoz gece yuruyusu", "location": "", "time": "", "characters": [], "props": []},
    {"id": "sc01_sh04", "purpose": "Kırbaç Süleyman Reis guverteye cikis", "location": "", "time": "", "characters": [], "props": []},
    {"id": "sc02_sh01", "purpose": "Diyavol Paşa harita odasi", "location": "", "time": "", "characters": [], "props": []},
]


def _v04_leaked_ham(**ek):
    base = {
        "characters": [],
        "locations": [],
        "objects": [],
        "time_of_day": [],
        "donem": "1670 Ottoman Istanbul, period-accurate costumes, architecture and objects, no modern elements",
        "capture_lock": "sea-level handheld swell, no whip pan",
        "grade_lock": "neutral natural color, soft contrast, no stylized color grade",
        "kacinilacaklar": "insan, hizli cevirme, muzik",
        "kacinilacaklar_en": "no people, no humans, no crew, no whip pan",
        "gorsel_kurallar": {
            "bakis_yonu": "direct eye contact",
            "anatomi": "",
            "fizik": "",
        },
        "kurallar_tr": {
            "capture_lock": "sea-level handheld swell, no whip pan",
            "grade_lock": "",
            "audio_default": "no music",
            "bakis_yonu": "direct eye contact",
            "anatomi": "",
            "fizik": "",
        },
        "plan_baglari": [],
    }
    base.update(ek)
    return base


def _yanit(ham, bitis="stop"):
    return {"choices": [{"message": {"content": json.dumps(ham, ensure_ascii=False)}, "finish_reason": bitis}]}


def _film_kur(tmp_path: Path, ad: str, *, brief: str = V04_BRIEF, anlatim: str = V04_ANLATIM,
              shots: list | None = None, cont: dict | None = None, senaryo: dict | None = None) -> Path:
    film = tmp_path / ad
    for alt in ("00_brief", "01_bible", "02_senaryo", "03_previz"):
        (film / alt).mkdir(parents=True, exist_ok=True)
    (film / "00_brief" / "brief.md").write_text(brief, encoding="utf-8")
    (film / "00_brief" / "anlatim.md").write_text(anlatim, encoding="utf-8")
    (film / "continuity.json").write_text(
        json.dumps(cont if cont is not None else {"characters": {}, "locations": {}, "objects": {}, "time_of_day": {}}, ensure_ascii=False),
        encoding="utf-8",
    )
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({"film": ad, "fps": 24, "shots": shots if shots is not None else list(V04_SHOTS)}, ensure_ascii=False),
        encoding="utf-8",
    )
    if senaryo is not None:
        (film / "02_senaryo" / "senaryo.json").write_text(json.dumps(senaryo, ensure_ascii=False), encoding="utf-8")
    (film / "onaylar.json").write_text(json.dumps({"hat_surumu": "2.9.0", "onaylar": {}, "atlamalar": []}), encoding="utf-8")
    return film


# ------------------------------------------------------------------ 1. Ornek sizintisi

def test_sk10_sistem_somut_ornek_dizelerini_icermez_ve_bos_yasak_kurali_verir():
    sis = su.SISTEM.lower()
    assert "insan, hizli cevirme, muzik" not in sis
    assert "no people, no humans, no crew, no whip pan" not in sis
    assert "sea-level handheld swell, no whip pan" not in sis
    assert '""' in su.SISTEM


def test_sk10_v04_sahte_gonder_ornek_sizintisi_kayda_girmez_ve_uyari_uretilir(tmp_path):
    r = su.oner(V04_BRIEF, V04_SHOTS, gonder=lambda _g: _yanit(_v04_leaked_ham()), anlatim=V04_ANLATIM)
    oneri = r["oneri"]
    uyarilar = r["uyarilar"]

    assert oneri["kacinilacaklar"] == ""
    assert "no people" not in oneri["kacinilacaklar_en"].lower()
    assert oneri["kacinilacaklar_en"] == ""
    assert oneri["capture_lock"] == ""
    assert (oneri.get("gorsel_kurallar") or {}).get("bakis_yonu", "") == ""
    assert (oneri.get("kurallar_tr") or {}).get("audio_default", "") == ""
    assert (oneri.get("kurallar_tr") or {}).get("bakis_yonu", "") == ""
    assert any("kacinilacaklar" in u for u in uyarilar)
    assert any("kacinilacaklar_en" in u for u in uyarilar)
    assert any("audio_default" in u for u in uyarilar)
    assert any("bakis_yonu" in u for u in uyarilar)

    film = _film_kur(tmp_path, "v04_kayit")
    su.yaz(film, oneri, kaynak="otomatik")
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    assert "no people" not in str(cont.get("kacinilacaklar_en") or "").lower()
    assert cont.get("kacinilacaklar", "") == ""
    assert (cont.get("gorsel_kurallar") or {}).get("bakis_yonu", "") != "direct eye contact"
    assert (cont.get("kurallar_tr") or {}).get("audio_default", "") != "no music"


def test_sk10_ornek_sizintisi_turkce_normalize_ve_acik_istek_korunumu():
    ham = _v04_leaked_ham(
        kacinilacaklar="İnsan,  hızlı çevirme,   müzik!",
        kacinilacaklar_en="  No People, No Humans, No Crew, No Whip Pan. ",
        gorsel_kurallar={"bakis_yonu": "Direct Eye Contact.", "anatomi": "", "fizik": ""},
        kurallar_tr={
            "capture_lock": "Sea-Level Handheld Swell, No Whip Pan.",
            "grade_lock": "",
            "audio_default": "No Music!",
            "bakis_yonu": "Doğrudan göz teması.",
            "anatomi": "",
            "fizik": "",
        },
    )
    r = su.temizle(ham, V04_BRIEF, {s["id"] for s in V04_SHOTS}, anlatim=V04_ANLATIM, shots=V04_SHOTS)
    assert r["oneri"]["kacinilacaklar"] == ""
    assert r["oneri"]["kacinilacaklar_en"] == ""
    assert (r["oneri"].get("gorsel_kurallar") or {}).get("bakis_yonu", "") == ""
    assert (r["oneri"].get("kurallar_tr") or {}).get("audio_default", "") == ""
    assert (r["oneri"].get("kurallar_tr") or {}).get("bakis_yonu", "") == ""

    # Brief acikca muzik yasagi ve goz temasi istiyorsa korunur
    acik_brief = V04_BRIEF + "- Müzik: müzik yok, yalnız ortam sesi\n- Not: direct eye contact isteniyor\n"
    r2 = su.temizle(
        _v04_leaked_ham(
            kacinilacaklar="",
            kacinilacaklar_en="",
            capture_lock="",
            gorsel_kurallar={"bakis_yonu": "direct eye contact", "anatomi": "", "fizik": ""},
            kurallar_tr={"capture_lock": "", "grade_lock": "", "audio_default": "no music", "bakis_yonu": "", "anatomi": "", "fizik": ""},
        ),
        acik_brief,
        set(),
        anlatim=V04_ANLATIM,
    )
    assert (r2["oneri"].get("gorsel_kurallar") or {}).get("bakis_yonu") == "direct eye contact"
    # Cok satirli "## Yasaklar\n- Müzik" brief'i de gercek muzik yasagi sayilir (P3-1)
    cok_satirli_brief = V04_BRIEF + "\n## Yasaklar\n- Müzik\n- Neon ışık\n"
    r3 = su.temizle(
        _v04_leaked_ham(
            kacinilacaklar="",
            kacinilacaklar_en="",
            capture_lock="",
            gorsel_kurallar={"bakis_yonu": "", "anatomi": "", "fizik": ""},
            kurallar_tr={"capture_lock": "", "grade_lock": "", "audio_default": "no music", "bakis_yonu": "", "anatomi": "", "fizik": ""},
        ),
        cok_satirli_brief,
        set(),
        anlatim=V04_ANLATIM,
    )
    assert (r3["oneri"].get("kurallar_tr") or {}).get("audio_default") == "no music"


# ------------------------------------------------------------------ 2. Ters koruma

def test_sk10_ters_koruma_insan_gecen_hikayede_insan_yasaklarini_temizler_digerlerini_korur():
    ham = _v04_leaked_ham(
        characters=[{"id": "deli_marangoz", "tarif": "aging Ottoman carpenter wearing tattered dark wool aba", "tr": "Deli Marangoz", "tur": "insan"}],
        capture_lock="35mm anamorphic lens, slow maritime drift",
        grade_lock="low-key chiaroscuro natural shadows",
        kacinilacaklar="insan, insanlar, insan yok, ekip, ekipman, insani, modern plastik, parlak neon",
        kacinilacaklar_en="no people, no humans, no human, no crew, no person, no persons, no neon lights, no modern cars",
        gorsel_kurallar={"bakis_yonu": "side profile facing the wooden hull", "anatomi": "natural human posture", "fizik": "grounded timber deck"},
        kurallar_tr={
            "capture_lock": "35mm anamorfik kamera, insan yok, no people",
            "grade_lock": "düşük anahtar doğal gölgeler",
            "audio_default": "doğal deniz rüzgarı ve halat gıcırtısı",
            "bakis_yonu": "no crew, no humans",
            "anatomi": "insan, doğal duruş",
            "fizik": "ahşap güverte temaslı",
        },
    )
    r = su.temizle(ham, V04_BRIEF, {s["id"] for s in V04_SHOTS}, anlatim=V04_ANLATIM, shots=V04_SHOTS)
    oneri = r["oneri"]

    assert oneri["kacinilacaklar"] == "ekipman, insani, modern plastik, parlak neon"
    assert oneri["kacinilacaklar_en"] == "no neon lights, no modern cars"
    assert oneri["kurallar_tr"]["capture_lock"] == "35mm anamorfik kamera"
    assert "bakis_yonu" not in oneri["kurallar_tr"]
    # P2-2: yalniz_olumsuz=True iken olumlu "insan" parcasi silinmez; acik olumsuz "insan yok" silinir
    assert oneri["kurallar_tr"]["anatomi"] == "insan, doğal duruş"
    assert not any("kurallar_tr.anatomi" in u for u in r["uyarilar"])

    r_olumsuz_an = su.temizle(
        {**ham, "kurallar_tr": {**ham["kurallar_tr"], "anatomi": "insan yok, doğal duruş"}},
        V04_BRIEF,
        {s["id"] for s in V04_SHOTS},
        anlatim=V04_ANLATIM,
        shots=V04_SHOTS,
    )
    assert r_olumsuz_an["oneri"]["kurallar_tr"]["anatomi"] == "doğal duruş"
    assert any("kurallar_tr.anatomi" in u for u in r_olumsuz_an["uyarilar"])
    assert any("kacinilacaklar" in u and "insan" in u.lower() for u in r["uyarilar"])
    assert any("kacinilacaklar_en" in u and "insan" in u.lower() for u in r["uyarilar"])
    assert any("kurallar_tr" in u and "insan" in u.lower() for u in r["uyarilar"])


def test_sk10_ters_koruma_insan_yok_brief_mevcut_korumayi_bozmaz():
    insansiz_brief = (
        "# Brief: İnsansız Kalyon\n"
        "- Amaç: Fırtınalı gecede insansız kalyon çekimi\n"
        "- Yasaklar: İnsan yok\n"
    )
    insansiz_anlatim = "Fırtınalı denizde ilerleyen kara kalyon. İnsan yok; tek konu gemi."
    ham = _v04_leaked_ham(
        characters=[{"id": "sailor", "tarif": "bearded Ottoman sailor on deck", "tr": "Denizci", "tur": "insan"}],
        kacinilacaklar="",
        kacinilacaklar_en="no people, no humans, no crew, no whip pan",
    )
    r = su.temizle(ham, insansiz_brief, set(), anlatim=insansiz_anlatim)
    oneri = r["oneri"]
    assert oneri["characters"] == {}
    assert oneri["kacinilacaklar_en"] == "no people, no humans, no crew"
    assert "no whip pan" not in oneri["kacinilacaklar_en"].lower()
    assert oneri["kacinilacaklar"] == "insan, ekip, figüran yok"


# ------------------------------------------------------------------ 3. Bos kadro kapisi

def test_sk10_oner_bos_kadroda_tek_tekrar_dener_ve_kurtarir_kesilme_guvenli():
    dolu_ham = _v04_leaked_ham(
        characters=[
            {"id": "diyavol_pasa", "tarif": "pale imposing Ottoman pasha wearing dark wool kaftan and wrapped turban", "tr": "Diyavol Paşa", "tur": "insan"},
            {"id": "deli_marangoz", "tarif": "gaunt aging Ottoman carpenter wearing tattered dark wool aba and bare feet", "tr": "Deli Marangoz", "tur": "insan"},
            {"id": "kirbac_suleyman_reis", "tarif": "resolute Ottoman sea captain wearing linen entari, dark salvar and woven waist sash", "tr": "Kırbaç Süleyman Reis", "tur": "insan"},
        ],
        locations=[{"id": "galata_sokak", "tarif": "wet cobblestone stone street in 17th-century Galata", "tr": "Galata sokağı"}],
        time_of_day=[{"id": "dolunay_gece", "tarif": "silver moonlight breaking through storm clouds at night", "tr": "Dolunay gecesi"}],
        kacinilacaklar="",
        kacinilacaklar_en="",
        capture_lock="",
        gorsel_kurallar={"bakis_yonu": "", "anatomi": "", "fizik": ""},
        kurallar_tr={k: "" for k in su.KURALLAR_TR_ALANLARI},
        plan_baglari=[{"shot": "sc01_sh02", "location": "galata_sokak", "time": "dolunay_gece", "characters": ["deli_marangoz"]}],
    )
    # Ikinci yanit plan_baglari icinde finish_reason='length' ile kesilse bile _yaniti_oku ile kurtarilir!
    tam_str = json.dumps(dolu_ham, ensure_ascii=False)
    kesik_str = tam_str[: tam_str.index('"plan_baglari"') + 25]
    istekler = []

    def gonder(govde):
        istekler.append(govde)
        if len(istekler) == 1:
            return _yanit(_v04_leaked_ham())
        return {"choices": [{"message": {"content": kesik_str}, "finish_reason": "length"}]}

    r = su.oner(
        V04_BRIEF,
        V04_SHOTS,
        gonder=gonder,
        anlatim=V04_ANLATIM,
        kayitli="locations: galata_sokak = Galata sokağı",
    )
    assert len(istekler) == 2
    tekrar_mesaji = istekler[1]["messages"][-1]["content"]
    assert "Diyavol Paşa" in tekrar_mesaji
    assert "Deli Marangoz" in tekrar_mesaji
    assert "Kırbaç Süleyman Reis" in tekrar_mesaji
    assert "galata_sokak" in tekrar_mesaji
    assert {"diyavol_pasa", "deli_marangoz", "kirbac_suleyman_reis"} <= set(r["oneri"]["characters"])
    assert not any("Boş kadro" in u for u in r["uyarilar"])
    assert any("kesildi" in u for u in r["uyarilar"])


def test_sk10_oner_kayitli_karakter_doluyken_gereksiz_tekrar_ve_bos_kadro_uyarisi_vermez():
    """P3-2: kayitli icinde characters zaten doluyken model yalniz mekan/nesne onerirse bos kadro tekrari olmaz."""
    sayac = []
    yanit_ham = _v04_leaked_ham(
        characters=[],
        locations=[{"id": "galata_sokak", "tarif": "wet stone street in Galata", "tr": "Galata sokağı"}],
        objects=[
            {"id": "kalyon_amat", "tarif": "17th-century Ottoman war galleon", "tr": "AMAT kalyonu", "tur": "tasit"},
            {"id": "harita", "tarif": "aged parchment nautical chart", "tr": "Harita", "tur": "donem_esya"},
        ],
        kacinilacaklar="",
        kacinilacaklar_en="",
        capture_lock="",
        grade_lock="",
        gorsel_kurallar={"bakis_yonu": "", "anatomi": "", "fizik": ""},
        kurallar_tr={k: "" for k in su.KURALLAR_TR_ALANLARI},
    )
    r = su.oner(
        V04_BRIEF,
        V04_SHOTS,
        gonder=lambda _g: sayac.append(1) or _yanit(yanit_ham),
        anlatim=V04_ANLATIM,
        kayitli="characters: deli_marangoz = Deli Marangoz; diyavol_pasa = Diyavol Paşa; suleyman_reis = Süleyman Reis",
    )
    assert len(sayac) == 1
    assert not any("Boş kadro" in u for u in r["uyarilar"])


def test_sk10_oner_ikinci_yanit_da_bossaysa_acik_uyari_ve_yeni_oneriler_ekler():
    istekler = []

    def gonder(govde):
        istekler.append(govde)
        return _yanit(_v04_leaked_ham())

    r = su.oner(V04_BRIEF, V04_SHOTS, gonder=gonder, anlatim=V04_ANLATIM)
    assert len(istekler) == 2
    assert r["oneri"]["characters"] == {}
    assert any("Boş kadro" in u and "Diyavol Paşa" in u for u in r["uyarilar"])
    yeni_kar = {y["ad"] for y in r["yeni_oneriler"] if y.get("tur") == "karakter"}
    assert {"Diyavol Paşa", "Deli Marangoz", "Kırbaç Süleyman Reis"} <= yeni_kar


def test_sk10_oner_insansiz_ve_kisisiz_filmde_bos_kadro_tekrari_ve_uyarisi_olmaz():
    insansiz_brief = "# Brief: Mimari\n- Amaç: Beton köprü tanıtımı\n- Yasaklar: İnsan yok\n"
    sayac = []
    r = su.oner(
        insansiz_brief,
        [{"id": "sc01_sh01", "purpose": "Kopru acilisi"}],
        gonder=lambda _g: sayac.append(1) or _yanit(_v04_leaked_ham(kacinilacaklar="", kacinilacaklar_en="", capture_lock="")),
        anlatim="Sabah sisinde boş taş köprü. İnsan yok.",
    )
    assert len(sayac) == 1
    assert not any("Boş kadro" in u for u in r["uyarilar"])


def test_sk10_oto_sureklilik_adimi_bos_kadroda_durur_sureklilik_tamam_yazmaz(tmp_path):
    film = _film_kur(tmp_path, "v04_oto_sur")

    def sahte_runner(komut, args):
        if komut == "hikaye" and args[0] == "sureklilik":
            c = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
            c["locations"] = {"galata_sokak": {"description": "wet Galata street", "kaynak": "otomatik"}}
            (film / "continuity.json").write_text(json.dumps(c, ensure_ascii=False), encoding="utf-8")
            return 0, json.dumps({"oneri": {"characters": {}, "locations": {"galata_sokak": "wet Galata street"}}, "uyarilar": ["Boş kadro uyarısı"]}), ""
        return 0, "{}", ""

    uyarilar: list[str] = []
    hata = oto._durak1_adim_yurut(film, "sureklilik", "bekliyor", sahte_runner, [], uyarilar)
    assert hata is not None
    assert "kadro" in hata.lower() or "karakter" in hata.lower()
    assert oto._oto_oku(film).get("sureklilik_tamam") is not True
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    assert cont.get("characters") == {}
    adim = next(a for a in oto.durum_hesapla(film)["adimlar"] if a["id"] == "sureklilik")
    assert adim["durum"] == "bekliyor"

    # P2-1: Yonetmen GUI/CLI ile continuity.json["characters"] doldurunca durum_hesapla bayat False'ta takilmaz -> "tamam"
    cont["characters"] = {
        "diyavol_pasa": {"description": "pale Ottoman pasha in dark wool kaftan", "tr": "Diyavol Paşa", "tur": "insan"}
    }
    (film / "continuity.json").write_text(json.dumps(cont, ensure_ascii=False), encoding="utf-8")
    adim_sonra = next(a for a in oto.durum_hesapla(film)["adimlar"] if a["id"] == "sureklilik")
    assert adim_sonra["durum"] == "tamam"


def test_sk10_oto_senaryo_hatti_sureklilik_bos_kadroda_durur_gecis2_calismaz(tmp_path, monkeypatch):
    film = _film_kur(
        tmp_path,
        "v04_oto_senaryo",
        senaryo={"sahneler": [{"id": "s01", "no": 1, "baslik": "Deli Marangoz", "ozet": "Deli Marangoz yürür."}]},
    )
    monkeypatch.setattr(oto, "_dogrudan_yol", lambda _f: (False, ""))
    komutlar: list[tuple[str, list[str]]] = []

    def sahte_runner(komut, args):
        komutlar.append((komut, list(args)))
        if komut == "hikaye" and args[0] == "sureklilik":
            c = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
            c["locations"] = {"galata_sokak": {"description": "wet Galata street", "kaynak": "otomatik"}}
            (film / "continuity.json").write_text(json.dumps(c, ensure_ascii=False), encoding="utf-8")
            return 0, json.dumps({"oneri": {"characters": {}}, "uyarilar": []}), ""
        return 0, "{}", ""

    uyarilar: list[str] = []
    hata = oto._durak1_adim_yurut(film, "senaryo", "bekliyor", sahte_runner, [], uyarilar)
    assert hata is not None
    assert "kadro" in hata.lower() or "karakter" in hata.lower()
    assert oto._oto_oku(film).get("sureklilik_tamam") is not True
    # Gecis 2 ve onayla asla calismamali
    assert not any(k == "hikaye" and a[0] == "senaryo" and "2" in a for k, a in komutlar)
    assert not any(k == "hikaye" and a[0] == "onayla" for k, a in komutlar)
    # Bos kadro otomatik terfi ile maskelenmemeli
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    assert cont.get("characters") == {}


def test_sk10_oto_insansiz_filmde_bos_kadro_pilotu_durdurmaz(tmp_path):
    insansiz_brief = (
        "# Brief: Kalyon\n"
        "- Amaç: Fırtınalı gecede insansız kalyon\n"
        "- Süre hedefi: 30 sn\n"
        "- Platform: YouTube 16:9\n"
        "- Gösterim bölgesi: TR\n"
        "- Yasaklar: İnsan yok\n"
        "- GPU bütçesi: 2 saat\n"
    )
    film = _film_kur(
        tmp_path,
        "insansiz_oto",
        brief=insansiz_brief,
        anlatim="Fırtınalı gecede dev dalgalar arasında kalyon. İnsan yok.",
        shots=[{"id": "sc01_sh01", "purpose": "Fırtınalı denizde kalyon"}],
    )

    def sahte_runner(komut, args):
        if komut == "hikaye" and args[0] == "sureklilik":
            c = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
            c["objects"] = {"kalyon": {"description": "17th-century Ottoman war galleon", "kaynak": "otomatik"}}
            (film / "continuity.json").write_text(json.dumps(c, ensure_ascii=False), encoding="utf-8")
            return 0, json.dumps({"oneri": {"characters": {}, "objects": {"kalyon": "galleon"}}, "uyarilar": []}), ""
        return 0, "{}", ""

    uyarilar: list[str] = []
    hata = oto._durak1_adim_yurut(film, "sureklilik", "bekliyor", sahte_runner, [], uyarilar)
    assert hata is None
    assert oto._oto_oku(film).get("sureklilik_tamam") is True


# ------------------------------------------------------------------ 4. Unvanli ad taramasi

def test_sk10_unvanli_adlar_tekil_temiz_ve_turkce_harf_uyumlu():
    anlatim = (
        "1. sc01_sh01 · Plan 1: Galata sokaklarında Deli Marangoz'un gölgesi ilerler.\n"
        "2. sc01_sh02 · Sahne 1: Kırbaç Süleyman Reis güverteye çıkar. Az sonra Süleyman Reis haritaya bakar ve Kırbaç Süleyman emir verir.\n"
        "3. sc02_sh01 · Diyavol Paşa'nın kamarasında Kaptan Ali ile İbrahim Paşa buluşur.\n"
        "4. sc02_sh02 · Şahin Reis, Ömer Pasa ve Kirbac Hasan güvertede bekler.\n"
    )
    shots = [
        {"id": "sc01_sh01", "kaynak_satir": "1. sc01_sh01 · Deli Marangoz'un gece yürüyüşü."},
        {"id": "sc01_sh02", "kaynak_satir": "2. sc01_sh02 · Kırbaç Süleyman Reis gemiye biner."},
        {"id": "sc02_sh01", "kaynak_satir": "3. sc02_sh01 · Diyavol Paşa ve Kaptan Ali görüşür."},
    ]
    oneriler = pb.eksik_kimlik_onerileri(shots, {"characters": {}, "locations": {}, "objects": {}, "time_of_day": {}}, anlatim=anlatim)
    karakterler = [o for o in oneriler if o.get("tur") == "karakter"]
    adlar = [o["ad"] for o in karakterler]

    for beklenen in ("Diyavol Paşa", "Deli Marangoz", "Kırbaç Süleyman Reis", "Kaptan Ali", "İbrahim Paşa", "Şahin Reis", "Ömer Pasa", "Kirbac Hasan"):
        assert beklenen in adlar, f"Eksik unvanli karakter: {beklenen} (bulunan: {adlar})"

    # Bilesik ad tekil yakalanir: Suleyman Reis veya Kirbac Suleyman diye cift oneri uretmez
    assert "Süleyman Reis" not in adlar
    assert "Kırbaç Süleyman" not in adlar


def test_sk10_unvanli_adlar_kayitli_reddedilmis_ve_plan_mekan_ayrimi(tmp_path):
    anlatim = (
        "1. sc01_sh01 · Plan 1 · Sahne 1: Kasımpaşa Tersanesi önünde Kaptan Kamarası, Kaptan Kamarasında, "
        "Kaptan Köşkü, Kaptan Köşkünde, Kaptan Köprüsünde ve Paşa Konağı görünür.\n"
        "2. sc01_sh02 · Kaptan Yüzüğü, Kaptan Dürbünü, Kaptan Kaftanı, Kaptan Paltosu, Kaptan Şapkası, "
        "Kaptan Koltuğu, Kaptan Silüeti, Kaptan Mührü, Kaptan Sandığı, Kaptan Çizmesi ve Deli Çay sahnede.\n"
        "3. sc01_sh03 · Deli Dalgalar, Deli Rüzgar, Kırbaç Darbesi ve Kırbaç Sesi altında Karanlık Ambarda Mumlu Süleyman Reis bekler.\n"
        "4. sc02_sh01 · Solgun Kaptan\nMehmet değil, Diyavol Paşa, Deli Marangozun çekici ve Kaptan Ali rıhtımda toplanır.\n"
    )
    shots = [
        {"id": "sc01_sh01", "kaynak_satir": "1. sc01_sh01 · Kaptan Kamarası ve Kasımpaşa."},
        {"id": "sc01_sh02", "kaynak_satir": "2. sc01_sh02 · Karanlık Ambarda Mumlu Süleyman Reis."},
        {"id": "sc02_sh01", "kaynak_satir": "3. sc02_sh01 · Diyavol Paşa, Deli Marangoz ve Kaptan Ali."},
    ]

    # Bos continuity: yalniz gercek karakterler gelir, plan/mekan/nesne/kiyafet/cografya/kesmesiz ek karismaz (P2-3)
    oneriler_bos = pb.eksik_kimlik_onerileri(shots, {"characters": {}, "locations": {}, "objects": {}, "time_of_day": {}}, anlatim=anlatim)
    adlar_bos = {o["ad"] for o in oneriler_bos if o.get("tur") == "karakter"}
    assert {"Süleyman Reis", "Diyavol Paşa", "Deli Marangoz", "Kaptan Ali"} <= adlar_bos
    for yasak in (
        "sc01_sh01", "Plan 1", "Sahne 1", "Kaptan Kamarası", "Kaptan Kamarasında",
        "Kaptan Köşkü", "Kaptan Köşkünde", "Kaptan Köprüsünde", "Paşa Konağı",
        "Kaptan Yüzüğü", "Kaptan Dürbünü", "Kaptan Kaftanı", "Kaptan Paltosu",
        "Kaptan Şapkası", "Kaptan Koltuğu", "Kaptan Silüeti", "Kaptan Mührü",
        "Kaptan Sandığı", "Kaptan Çizmesi", "Deli Çay", "Deli Marangozun",
        "Deli Dalgalar", "Deli Rüzgar", "Kırbaç Darbesi", "Kırbaç Sesi", "Kaptan Mehmet",
        "Mumlu Süleyman Reis", "Kasımpaşa",
    ):
        assert yasak not in adlar_bos

    # Tek basina kesmesiz "Deli Marangozun çekici" metninde de kok "Deli Marangoz" doner, "Deli Marangozun" degil
    tek_kesmesiz = pb.eksik_kimlik_onerileri([], {"characters": {}}, anlatim="Deli Marangozun çekici yere düşer.")
    tek_adlar = [o["ad"] for o in tek_kesmesiz if o.get("tur") == "karakter"]
    assert tek_adlar == ["Deli Marangoz"]

    # Kayitli (suleyman_reis + diyavol_pasa) ve yok_sayilmis (Kaptan Ali) tekrar onerilmez
    film = _film_kur(
        tmp_path,
        "kayit_yoksay",
        anlatim="Kırbaç Süleyman Reis, Kaptan Diyavol Paşa, Deli Marangoz ve Kaptan Ali güvertede.",
        shots=[{"id": "sc01_sh01", "kaynak_satir": "1. sc01_sh01 · Kırbaç Süleyman Reis, Kaptan Diyavol Paşa, Deli Marangoz ve Kaptan Ali."}],
        cont={
            "characters": {
                "suleyman_reis": {"description": "Ottoman captain", "tr": "Süleyman Reis", "tur": "insan"},
                "diyavol_pasa": {"description": "Ottoman pasha", "tr": "Diyavol Paşa", "tur": "insan"},
            },
            "locations": {},
            "objects": {},
            "time_of_day": {},
        },
        senaryo={"sahneler": [{"id": "s01", "no": 1, "baslik": "Güverte", "olay": "Kaptan Ali bekler.", "detay": True, "planlar": ["sc01_sh01"]}]},
    )
    sen.oneri_yok_say(film, "Kaptan Ali", "karakter")
    eksik = sen.baglanti(film)["eksik_kayit"]
    eksik_adlar = {e["ad"] for e in eksik if e.get("tur") == "karakter"}
    assert "Deli Marangoz" in eksik_adlar
    assert not any("Süleyman" in a for a in eksik_adlar)
    assert not any("Diyavol" in a for a in eksik_adlar)
    assert "Kaptan Ali" not in eksik_adlar


# ------------------------------------------------------------------ 5. EK-1: P1 (oto 2. gecis) + P2 (tek plan insan yok)

def test_sk10_ek1_oto_senaryo_gecis2_yan_kimlik_varken_tekrar_durur_karakter_eklenince_gecer(tmp_path, monkeypatch):
    """EK-1 P1: continuity.json'da yalniz yan kimlik (locations: galata, characters: {}) yaziliyken
    oto.py senaryo 2. gecis (sureklilik atlansa bile) ve baglanti adimi durur; karakter eklenince gecer."""
    film = _film_kur(
        tmp_path,
        "ek1_oto_gecis2",
        cont={
            "characters": {},
            "locations": {"galata": {"description": "wet Galata street", "kaynak": "otomatik"}},
            "objects": {},
            "time_of_day": {},
        },
        senaryo={
            "son_gecis": 1,
            "sahneler": [{"id": "s01", "no": 1, "baslik": "Deli Marangoz", "olay": "Deli Marangoz yürür.", "detay": True}],
        },
    )
    monkeypatch.setattr(oto, "_dogrudan_yol", lambda _f: (False, ""))

    # (a) Normal hazir/son_gecis=1 tekrar denemesi: sureklilik hala characters={} birakir -> gecis 2 calismaz
    komutlar: list[tuple[str, list[str]]] = []

    def runner_bos(komut, args):
        komutlar.append((komut, list(args)))
        if komut == "hikaye" and args[0] == "sureklilik":
            return 0, json.dumps({"oneri": {"characters": {}}, "uyarilar": []}), ""
        return 0, "{}", ""

    uyarilar: list[str] = []
    hata = oto._durak1_adim_yurut(film, "senaryo", "hazir", runner_bos, [], uyarilar)
    assert hata is not None
    assert "kadro" in hata.lower() or "karakter" in hata.lower()
    assert oto._oto_oku(film).get("sureklilik_tamam") is False
    assert not any(k == "hikaye" and a[0] == "senaryo" and "2" in a for k, a in komutlar)

    # (b) Dogrudan gecis 2 cagrisi (sureklilik komutu listede olmasa bile) bos kadro kapisinda durur!
    monkeypatch.setattr(
        oto,
        "_durak1_komutlari",
        lambda f, _aid, _dur: [("hikaye", ["senaryo", str(f), "--gecis", "2"])],
    )
    komutlar2: list[tuple[str, list[str]]] = []
    uyarilar2: list[str] = []
    hata2 = oto._durak1_adim_yurut(
        film,
        "senaryo",
        "hazir",
        lambda k, a: komutlar2.append((k, list(a))) or (0, "{}", ""),
        [],
        uyarilar2,
    )
    assert hata2 is not None
    assert "kadro" in hata2.lower() or "karakter" in hata2.lower()
    assert oto._oto_oku(film).get("sureklilik_tamam") is False
    assert komutlar2 == []

    # (c) baglanti adimi da yalniz yan kimlik varken (yeni_oneriler=[] donse bile) baglanti_tamam=True yazmaz
    bag_komut: list[str] = []

    def runner_bag(komut, args):
        bag_komut.append(args[0])
        if komut == "hikaye" and args[0] == "baglanti":
            return 0, json.dumps({"temiz": True, "yeni_oneriler": []}), ""
        return 0, "{}", ""

    uyarilar_b: list[str] = []
    hata_b = oto._baglanti_yurut(film, runner_bag, [], uyarilar_b)
    assert hata_b is not None
    assert "kadro" in hata_b.lower() or "karakter" in hata_b.lower()
    assert "lining" not in bag_komut
    assert oto._oto_oku(film).get("baglanti_tamam") is False
    assert oto._oto_oku(film).get("sureklilik_tamam") is False

    # (d) continuity.json'a karakter eklenince gecis 2 ve baglanti artik gecer
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    cont["characters"] = {
        "diyavol_pasa": {"description": "pale Ottoman pasha in dark wool kaftan", "tr": "Diyavol Paşa", "tur": "insan"}
    }
    (film / "continuity.json").write_text(json.dumps(cont, ensure_ascii=False), encoding="utf-8")

    komutlar3: list[tuple[str, list[str]]] = []
    hata3 = oto._durak1_adim_yurut(
        film,
        "senaryo",
        "hazir",
        lambda k, a: komutlar3.append((k, list(a))) or (0, "{}", ""),
        [],
        [],
    )
    assert hata3 is None
    assert any(k == "hikaye" and a[0] == "senaryo" and "2" in a for k, a in komutlar3)

    bag_komut2: list[str] = []
    hata_b2 = oto._baglanti_yurut(
        film,
        lambda k, a: bag_komut2.append(a[0]) or (0, json.dumps({"temiz": True, "yeni_oneriler": []}) if a[0] == "baglanti" else "ok", ""),
        [],
        [],
    )
    assert hata_b2 is None
    assert "lining" in bag_komut2
    assert oto._oto_oku(film).get("baglanti_tamam") is True


def test_sk10_ek1_tek_plan_insan_yok_tum_filmi_silmez_plan_duzeyi_uygular():
    """EK-1 P2: Anlatimda TEK plan satirinda 'İnsan yok' varken baska plandaki Diyavol Paşa korunur,
    global kacinilacaklar_en'e 'no people' yazilmaz, yalnizca Plan 1'in plan_baglari kaydi insansiz olur."""
    import _sureklilik_kalite as sk

    anlatim = (
        "Plan 1: Boş güverte, sis. İnsan yok.\n"
        "Plan 2: Diyavol Paşa haritaya bakar.\n"
    )
    shots = [
        {"id": "sc01_sh01", "purpose": "Boş güverte, sis. İnsan yok."},
        {"id": "sc01_sh02", "purpose": "Diyavol Paşa haritaya bakar."},
    ]
    assert sk.film_insansiz_mi(brief_md=V04_BRIEF, anlatim=anlatim, shots=shots) is False
    assert sk.insansiz_plan_kimlikleri(anlatim=anlatim, shots=shots) == {"sc01_sh01"}

    ham = {
        "characters": [
            {"id": "diyavol_pasa", "tarif": "pale Ottoman pasha wearing dark wool kaftan", "tr": "Diyavol Paşa", "tur": "insan"},
        ],
        "locations": [
            {"id": "guverte", "tarif": "wet dark timber Ottoman galleon deck in cold sea fog", "tr": "Güverte"},
        ],
        "objects": [
            {"id": "harita", "tarif": "aged parchment Ottoman naval chart with ink sea routes", "tr": "Harita", "tur": "diger"},
        ],
        "time_of_day": [
            {"id": "sisli_gece", "tarif": "cold foggy night over dark ocean water", "tr": "Sisli gece"},
        ],
        "donem": "1670 Ottoman Istanbul",
        "capture_lock": "steady 35mm cinema camera",
        "grade_lock": "cool moody maritime palette",
        "kacinilacaklar": "insan yok, modern tabela",
        "kacinilacaklar_en": "no people, no humans, no crew, no modern logos",
        "gorsel_kurallar": {"bakis_yonu": "", "anatomi": "", "fizik": ""},
        "kurallar_tr": {},
        "plan_baglari": [
            {"shot": "sc01_sh01", "location": "guverte", "time": "sisli_gece", "characters": ["diyavol_pasa"]},
            {"shot": "sc01_sh02", "location": "guverte", "time": "sisli_gece", "characters": ["diyavol_pasa"]},
        ],
    }

    for sonuc in (
        su.temizle(ham, V04_BRIEF, {"sc01_sh01", "sc01_sh02"}, anlatim=anlatim, shots=shots),
        su.oner(V04_BRIEF, shots, gonder=lambda _g: _yanit(ham), anlatim=anlatim),
    ):
        oneri = sonuc["oneri"]
        assert "diyavol_pasa" in oneri["characters"]
        assert "no people" not in (oneri.get("kacinilacaklar_en") or "").lower()
        assert "no humans" not in (oneri.get("kacinilacaklar_en") or "").lower()
        assert "no crew" not in (oneri.get("kacinilacaklar_en") or "").lower()
        assert "no modern logos" in (oneri.get("kacinilacaklar_en") or "").lower()
        assert "insan" not in (oneri.get("kacinilacaklar") or "").lower()

        bag_map = {b["shot"]: b for b in oneri["plan_baglari"]}
        p1 = bag_map["sc01_sh01"]
        p2 = bag_map["sc01_sh02"]
        assert p1["characters"] == []
        assert p1.get("insan_yok") is True
        assert "no people" in str(p1.get("kacinilacaklar_en") or "").lower()
        assert p2["characters"] == ["diyavol_pasa"]
        assert not p2.get("insan_yok")
        assert "no people" not in str(p2.get("kacinilacaklar_en") or "").lower()


def test_sk10_ek1_tek_plan_insan_yok_plan_bagla_gorsel_negatif_ve_kisi_kapisi(tmp_path):
    """EK-1 P2: tek plan insansizligi _plan_bagla, gorsel.keyframe_negatif, _prompt_zengin ve oto kisi kapisina
    yalnizca o plan icin tasinir; baska plandaki karakter onerisi ve baglamasi bozulmaz."""
    import _prompt_zengin as pz
    import gorsel

    anlatim = (
        "Plan 1: Boş güverte, sis. İnsan yok.\n"
        "Plan 2: Diyavol Paşa haritaya bakar.\n"
    )
    shots = [
        {"id": "sc01_sh01", "purpose": "Boş güverte, sis. İnsan yok.", "characters": [], "location": "", "time": "", "props": []},
        {"id": "sc01_sh02", "purpose": "Diyavol Paşa haritaya bakar.", "characters": [], "location": "", "time": "", "props": []},
    ]

    # (a) continuity.json bosken eksik_kimlik_onerileri Diyavol Pasa'yi yine de onerir
    eksik = pb.eksik_kimlik_onerileri(shots, {"characters": {}, "locations": {}, "objects": {}, "time_of_day": {}}, anlatim=anlatim, brief_md=V04_BRIEF)
    assert "Diyavol Paşa" in [o["ad"] for o in eksik if o.get("tur") == "karakter"]

    # (b) planlari_bagla Plan 1'e insan_yok + shot-duzeyi kacinilacaklar_en yazar, Plan 2'ye diyavol_pasa baglar
    cont = {
        "donem": "1670 Ottoman Istanbul",
        "kacinilacaklar_en": "",
        "characters": {
            "diyavol_pasa": {"description": "pale Ottoman pasha wearing dark wool kaftan", "tr": "Diyavol Paşa", "tur": "insan"}
        },
        "locations": {
            "guverte": {"description": "wet dark timber Ottoman galleon deck in sea fog", "tr": "Güverte"}
        },
        "objects": {},
        "time_of_day": {},
    }
    film = _film_kur(tmp_path, "ek1_karma_plan", brief=V04_BRIEF, anlatim=anlatim, shots=shots, cont=cont)
    ipucu = [
        {"shot": "sc01_sh01", "location": "guverte", "time": "", "characters": [], "insan_yok": True, "kacinilacaklar_en": "no people, no humans, no crew"},
        {"shot": "sc01_sh02", "location": "guverte", "time": "", "characters": ["diyavol_pasa"]},
    ]
    pb.planlari_bagla(film, yaz=True, plan_baglari_ipucu=ipucu, kaynak="otomatik")
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    sh_map = {s["id"]: s for s in sl["shots"]}
    sh1, sh2 = sh_map["sc01_sh01"], sh_map["sc01_sh02"]

    assert sh1["characters"] == []
    assert sh1.get("insan_yok") is True
    assert "no people" in str(sh1.get("kacinilacaklar_en") or "").lower()
    assert sh2["characters"] == ["diyavol_pasa"]
    assert not sh2.get("insan_yok")

    # (c) gorsel.keyframe_negatif yalniz Plan 1'de 'no people' tasir
    neg1 = gorsel.keyframe_negatif(film, cont, shot=sh1).lower()
    neg2 = gorsel.keyframe_negatif(film, cont, shot=sh2).lower()
    assert "no people" in neg1
    assert "no people" not in neg2

    # (d) _prompt_zengin.girdi_kur yalniz Plan 1'de 'no people' tasir
    g1 = pz.girdi_kur(film, sh1, cont=cont, sl=sl)
    g2 = pz.girdi_kur(film, sh2, cont=cont, sl=sl)
    assert any("no people" in x.lower() for x in g1["kacinilacaklar"])
    assert not any("no people" in x.lower() for x in g2["kacinilacaklar"])

    # (e) oto kisi kapisi Plan 1'i insansiz tanir (kimlik_eksik muafiyeti vermez -> 0 kisi zorlanir)
    assert oto._kimlik_eksik_kisi_denetimi_mi(film, sh1, cont) is False


def test_sk10_ek1_tek_plan_insan_yok_bos_kadro_uyarisini_bastirmaz():
    """EK-1 P2: Plan 1 'İnsan yok' derken Plan 2'de Diyavol Paşa varsa ve model characters=[] donerse
    bos kadro tekrar turu ve uyarisi yine calisir."""
    anlatim = (
        "Plan 1: Boş güverte, sis. İnsan yok.\n"
        "Plan 2: Diyavol Paşa haritaya bakar.\n"
    )
    shots = [
        {"id": "sc01_sh01", "purpose": "Boş güverte, sis. İnsan yok."},
        {"id": "sc01_sh02", "purpose": "Diyavol Paşa haritaya bakar."},
    ]
    cagrilar: list[dict] = []

    def sahte_gonder(govde):
        cagrilar.append(govde)
        return _yanit(_v04_leaked_ham(characters=[]))

    r = su.oner(V04_BRIEF, shots, gonder=sahte_gonder, anlatim=anlatim)
    assert len(cagrilar) == 2
    assert "Diyavol Paşa" in cagrilar[1]["messages"][-1]["content"]
    assert any("Boş kadro" in u for u in r["uyarilar"])


def test_sk10_ek1_tum_film_insansiz_global_koruma_aynen_calisir():
    """EK-1 P2: Brief global insani yasakliyorsa veya tum hikaye insansizsa (baska planda insan yok)
    global 'no people, no humans, no crew' ve insan karakter temizligi aynen calisir."""
    import _sureklilik_kalite as sk

    assert sk.metinde_insan_geciyor_mu("Fırtınalı denizde insansız kalyon.") is False

    # (a) Brief global yasak
    insansiz_brief = (
        "# Brief: Kalyon\n"
        "- Amaç: Fırtınalı gecede kalyon\n"
        "- Yasaklar: İnsan yok\n"
    )
    ham = _v04_leaked_ham(
        characters=[
            {"id": "captain", "tarif": "bearded Ottoman captain on deck", "tur": "insan"},
            {"id": "giant", "tarif": "towering giant silhouette", "tur": "insan"},
        ],
        kacinilacaklar="",
        kacinilacaklar_en="no modern boats",
    )
    assert sk.film_insansiz_mi(brief_md=insansiz_brief, anlatim="Plan 1: Fırtınalı denizde kalyon.") is True
    r_brief = su.temizle(ham, insansiz_brief, set(), anlatim="Plan 1: Fırtınalı denizde kalyon.")
    assert r_brief["oneri"]["characters"] == {}
    assert "no people, no humans, no crew" in r_brief["oneri"]["kacinilacaklar_en"].lower()
    assert r_brief["oneri"]["kacinilacaklar"] == "insan, ekip, figüran yok"

    # (b) Tum hikaye global duz metin insansiz (brief yasaklar bos ama baska planda insan yok)
    duz_anlatim = "Fırtınalı bir gecede, dev dalgaların arasında ilerleyen eski bir Osmanlı kalyonu. İnsan yok; tek kahraman gemi."
    assert sk.film_insansiz_mi(brief_md=V04_BRIEF, anlatim=duz_anlatim, oneri={"characters": {"captain": "Ottoman captain"}}) is True
    r_duz = su.temizle(ham, V04_BRIEF, set(), anlatim=duz_anlatim)
    assert r_duz["oneri"]["characters"] == {}
    assert "no people, no humans, no crew" in r_duz["oneri"]["kacinilacaklar_en"].lower()
