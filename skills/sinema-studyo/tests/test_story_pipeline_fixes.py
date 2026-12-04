"""Story-to-Shotlist pipeline P0/H6/H7/M5 regresyon testleri.

Kapsam:
- C3: sahne-temelli kamera secimi (kor sira%4 yok) + replik/slugline/mood korunumu + _tarif kamera hizalamasi
- C4: _yorumcu Call 1 bosa `en` uretmez, Call 2 continuity baglami + gorsel alanlar alir; `darbe` cekic sablonu yok
- C5: form_transition (start_characters / end_characters) ayrimi, YARATIK_VARSAYILAN giysisiz kurtadam, bilinenler 70-karakter kesmez
- H6/H7/M5: zenginlestir_genel assistant+user rol alternasyonu, anlatim ozel adlari, ASCII Turkce suzgeci,
  HAYVANA_YASAK bipedal/boots/fingers, sahne_detay_uret onceki sahne olayi + tekillestirme, audio_tr -> en.ses
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _senaryo  # noqa: E402
import _sureklilik as su  # noqa: E402
import _tarif  # noqa: E402
import _yorumcu  # noqa: E402
import hikaye  # noqa: E402
from yardimci import _kart  # noqa: E402


# ------------------------------------------------------------------ C3: sahne-temelli kamera + niyet kamera hizalamasi
def test_plan_taslagi_sahne_icerigine_gore_kamera_secer_ve_alanlari_korur(tmp_path):
    film = tmp_path / "film"
    (film / "02_senaryo").mkdir(parents=True)
    (film / "03_previz").mkdir(parents=True)
    (film / "continuity.json").write_text(json.dumps({
        "characters": {"kitten": {"description": "small orange kitten", "tur": "hayvan"},
                       "mouse": {"description": "tiny field mouse", "tur": "hayvan"}},
        "locations": {"forest": {"description": "dense pine forest"}},
        "time_of_day": {"night": {"description": "moonlit night"}},
    }), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": []}), encoding="utf-8")
    _senaryo.kaydet(film, {"sahneler": [
        {"id": "s01", "no": 1, "baslik": "Kovalamaca", "slugline": "DIS. ORMAN - GECE",
         "mekan": "forest", "saat": "night", "karakterler": ["kitten", "mouse"], "nesneler": [],
         "olay": "Kedi fareyi yosunlu ormanda hizla kovalar.", "replik": [{"kim": "kitten", "soz": "Miyav"}],
         "ses": {"ortam": "rüzgar sesi", "muzik": "gerilimli yayli", "efekt": "yaprak hışırtısı"},
         "sure_sn": 3.0, "planlar": [], "detay": True},
        {"id": "s02", "no": 2, "baslik": "Yuzlesme", "slugline": "DIS. ORMAN - GECE",
         "mekan": "forest", "saat": "night", "karakterler": ["kitten"], "nesneler": [],
         "olay": "Yakin bakis, kedinin gozleri parlar.", "replik": [],
         "ses": {"ortam": "sessizlik", "muzik": "tense drone", "efekt": ""},
         "sure_sn": 2.5, "planlar": [], "detay": True},
    ]})
    pl = _senaryo.plan_taslagi(film)
    assert len(pl) == 2
    assert "tracking" in pl[0]["move"].lower()
    assert pl[0]["slugline"] == "DIS. ORMAN - GECE"
    assert pl[0]["dialogue"] == [{"kim": "kitten", "soz": "Miyav"}]
    assert pl[0]["mood"] == "gerilimli yayli"
    assert pl[0]["kamera_kaynak"] == "taslak"
    assert pl[0]["audio"] == "" and "rüzgar sesi" in pl[0]["audio_tr"]
    assert pl[1]["size"] == "Close-up"


def test_tarif_plana_uygula_celisen_taslak_kamerayi_hizalar_ve_english_audio_yazar():
    taslak_shot = {
        "id": "sc01_sh01", "size": "Extreme wide shot", "angle": "high angle",
        "move": "slow dolly out", "audio": "", "audio_tr": "rüzgar sesi",
        "taslak": True, "kamera_kaynak": "taslak",
    }
    kart = _kart(plan_turu="yaklasma", en={
        "ozne": "the orange kitten", "eylem": "crouches low", "hedef": "the field mouse",
        "baslangic": "A small orange kitten crouched low on a mossy forest trail, dappled moonlight filtering through tall pines.",
        "staging": "kitten foreground left, tiny mouse darting right",
        "gaze_direction": "side-profile facing right",
        "lighting": "cool silver moonlight through pine canopy",
        "relative_scale": "kitten four times larger than tiny mouse",
        "ses": "rustling pine needles and soft paws",
    })
    out = _tarif.plana_uygula(taslak_shot, kart)
    assert "dolly in" in out["move"].lower()
    assert "dolly out" not in out["move"].lower()
    assert out["audio"] == "rustling pine needles and soft paws"
    assert "side-profile facing right" in out["start_state"]
    assert "kitten four times larger than tiny mouse" in out["start_state"]
    assert "cool silver moonlight" in out["start_state"]


def test_tarif_duragan_planda_handheld_sway_kalmaz():
    shot = {"id": "sc01_sh03", "size": "Close-up", "angle": "eye level",
            "move": "static with slight handheld sway", "taslak": True}
    kart = _kart(plan_turu="duragan", en={"ozne": "empty forest path", "eylem": "lies still",
                                          "baslangic": "Empty mossy forest path bathed in quiet moonlight."})
    out = _tarif.plana_uygula(shot, kart)
    assert "locked-off static" in out["move"].lower()
    assert "handheld" not in out["move"].lower()


# ------------------------------------------------------------------ C4: _yorumcu Call 1/2 + continuity + darbe sablonu
def test_yorumcu_call1_en_uretmeyen_sema_kullanir_ve_call2_continuity_baglami_alir(tmp_path):
    assert "en" not in _yorumcu.SEMA["required"] and "en" not in _yorumcu.SEMA["properties"]
    for gorsel_alan in _yorumcu.EN_GORSEL_ANAHTARLARI:
        assert gorsel_alan in _yorumcu.EN_SEMA["properties"]
    film = tmp_path / "film"
    film.mkdir()
    (film / "continuity.json").write_text(json.dumps({
        "characters": {"kitten": {"description": "small orange tabby kitten with green eyes", "tur": "hayvan"}},
        "locations": {"forest": {"description": "misty dark pine forest"}},
    }), encoding="utf-8")
    baglam = _yorumcu.baglam_hazirla(film, {"characters": ["kitten"], "location": "forest"})
    assert baglam["characters"]["kitten"]["tur"] == "hayvan"

    istekler = []

    def gonder(govde):
        istekler.append(govde)
        if govde["response_format"]["json_schema"]["name"] == _yorumcu.EN_SEMA_ADI:
            return {"choices": [{"message": {"content": json.dumps({
                "ozne": "small orange tabby kitten", "hedef": "", "eylem": "pounces onto mossy ground",
                "baslangic": "Small orange tabby kitten crouched low on mossy forest floor under pale moonlight.",
                "bitis": "Kitten lands softly among wet pine needles.", "ses": "soft thud on moss",
                "staging": "kitten centered low in foreground", "gaze_direction": "side-profile facing right",
                "lighting": "cool moonlight shafts", "relative_scale": "", "camera_size": "Medium close-up",
                "camera_angle": "low angle", "camera_move": "locked-off static frame",
            })}}]}
        return {"choices": [{"message": {"content": json.dumps({
            "plan_turu": "darbe", "asil_an": "kedi atlar", "baslangic": "kedi egilir",
            "bitis": "kedi yere iner", "ses_olayi": "yumusak dusus", "kesilemez": True,
        })}}]}

    kart = _yorumcu.yorumla("Kedi yosunlu zemine atlar.", gonder=gonder, baglam=baglam)
    assert len(istekler) == 2
    assert "small orange tabby kitten" in istekler[1]["messages"][1]["content"]
    assert kart["en"]["staging"] == "kitten centered low in foreground"
    assert kart["en"]["camera_size"] == "Medium close-up"


def test_darbe_tarifi_cekic_sablonu_kullanmaz():
    kart = _kart(plan_turu="darbe", en={
        "ozne": "the orange kitten", "hedef": "the field mouse", "eylem": "pounces",
        "baslangic": "Orange kitten suspended mid-leap above the mossy forest floor.",
        "bitis": "Orange kitten lands squarely on the mossy earth as the mouse darts away.",
    })
    out = _tarif.plana_uygula({"id": "a"}, kart)
    assert "peak of the swing" not in out["start_state"]
    assert "firm contact" not in out["end_prompt"]
    assert "suspended mid-leap" in out["start_state"]
    assert "lands squarely" in out["end_prompt"]


# ------------------------------------------------------------------ C5: form_transition + giysisiz kurtadam + bilinenler 260
def test_plan_taslagi_donusum_sahnesinde_start_ve_end_karakterlerini_ayirir(tmp_path):
    film = tmp_path / "film"
    (film / "02_senaryo").mkdir(parents=True)
    (film / "03_previz").mkdir(parents=True)
    (film / "continuity.json").write_text(json.dumps({
        "characters": {
            "kitten": {"description": "small orange kitten", "tur": "hayvan"},
            "mouse": {"description": "tiny brown mouse", "tur": "hayvan"},
            "werewolf": {"description": "tall grey-furred werewolf creature", "tur": "yaratik"},
        },
        "locations": {"forest": {"description": "dark forest"}},
    }), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": []}), encoding="utf-8")
    _senaryo.kaydet(film, {"sahneler": [
        {"id": "s05", "no": 5, "baslik": "Donusum", "mekan": "forest", "saat": "",
         "karakterler": ["kitten", "mouse", "werewolf"], "nesneler": [],
         "olay": "Kedi ay isiginda kurtadama donusur.", "replik": [],
         "ses": {"ortam": "", "muzik": "", "efekt": "uluma"}, "sure_sn": 4.0, "planlar": [], "detay": True},
    ]})
    pl = _senaryo.plan_taslagi(film)
    assert pl[0]["form_transition"] == [{"from_id": "kitten", "to_id": "werewolf"}]
    assert pl[0]["start_characters"] == ["kitten", "mouse"]
    assert pl[0]["end_characters"] == ["mouse", "werewolf"]
    assert pl[0]["characters"] == ["kitten", "mouse"]  # ayni karede hem kedi hem kurtadam yok


def test_yaratik_varsayilan_kurtadamda_kiyafet_yok_ve_bilinenler_70_karakterde_kesmez(tmp_path):
    assert "clothes" not in su.YARATIK_VARSAYILAN["werewolf"].lower()
    assert "tattered" not in su.YARATIK_VARSAYILAN["werewolf"].lower()
    film = tmp_path / "film"
    film.mkdir()
    uzun = "tall upright wolf-headed werewolf creature with thick silver-grey fur, glowing amber eyes, long curved dark claws and muscular shoulders"
    (film / "continuity.json").write_text(json.dumps({
        "characters": {"werewolf": {"description": uzun, "tur": "yaratik"}}
    }), encoding="utf-8")
    metin = hikaye.bilinenler(film)
    assert "muscular shoulders" in metin and "[yaratik]" in metin


# ------------------------------------------------------------------ H6/H7/M5: retry alternasyon, ASCII Turkce, context hygiene
def test_zenginlestir_genel_retry_assistant_user_alternasyonunu_korur():
    istekler = []
    yanitlar = iter([
        {"choices": [{"message": {"content": json.dumps({"tarif": "a small orange kitten wearing boots and bipedal posture with fingers"})}}]},
        {"choices": [{"message": {"content": json.dumps({
            "tarif": "small orange tabby kitten with soft striped fur, bright green eyes, delicate white paws, pink nose, alert pointed ears and long tail"
        })}}]},
    ])

    def gonder(govde):
        istekler.append(govde["messages"])
        return next(yanitlar)

    sonuc = su.zenginlestir_genel("characters", "kitten", "small kitten", tur="hayvan", gonder=gonder)
    assert "tabby kitten" in sonuc
    assert len(istekler) == 2
    roller = [m["role"] for m in istekler[1]]
    assert roller == ["system", "user", "assistant", "user"]


def test_sureklilik_anlatimdaki_turkce_ozel_adi_dusurmez_ve_ascii_turkceyi_yakalar():
    assert _yorumcu._turkce_kalan("small kedi running in dark orman", set()) == ["kedi", "orman"]
    assert _yorumcu._turkce_kalan("small orange kitten running in dark pine forest", set()) == []
    ham = {
        "characters": [{"id": "caglar", "tarif": "young sailor Çağlar with weathered face", "tur": "insan"}],
        "locations": [{"id": "forest", "tarif": "dark orman with tall trees"}],
        "objects": [], "time_of_day": [], "capture_lock": "", "grade_lock": "", "plan_baglari": [],
    }
    sonuc = su.temizle(ham, "# Brief\n- Amac: test", set(), anlatim="Çağlar ormanda yürür.")
    assert "caglar" in sonuc["oneri"]["characters"]
    assert "forest" not in sonuc["oneri"]["locations"]


def test_sahne_detay_uret_onceki_sahne_olayini_aktarir_ve_uzun_anlatimi_kisaltir():
    yakala = {}

    def gonder(govde):
        yakala.update(govde)
        return {"choices": [{"message": {"content": json.dumps({
            "slugline": "DIS. ORMAN - GECE", "mekan": "forest", "saat": "night",
            "karakterler": ["kitten"], "nesneler": [], "olay": "Kedi agacin altinda durur.",
            "replik": [], "ses": {"ortam": "ruzgar", "muzik": "", "efekt": ""},
            "sure_sn": 3.0, "yeni_oneriler": [], "form_transition": [],
        })}}]}

    tum = [
        {"no": 1, "baslik": "Giris", "ozet": "Kedi yurur", "olay": "Kedi yosunlu patikadan yavasca gecer."},
        {"no": 2, "baslik": "Durak", "ozet": "Kedi durur"},
    ]
    ids = {"mekan": ["forest"], "saat": ["night"], "karakterler": ["kitten"], "nesneler": []}
    _senaryo.sahne_detay_uret(tum[1], tum, "Kisa sinopsis.", "Uzun anlatim " * 500, ids, "Karakterler: kitten (small cat)", gonder=gonder)
    icerik = yakala["messages"][1]["content"]
    assert "ONCEKI SAHNE OLAYI" in icerik and "yosunlu patikadan" in icerik
    assert len(icerik) < 4000


def test_tarif_plana_uygula_yonetmen_kamerasini_ezmez():
    shot = {
        "id": "sc01_sh01", "size": "Close-up", "angle": "Low angle", "move": "Static shot",
        "taslak": True, "kamera_kaynak": "yonetmen", "niyet_urettigi": ["size", "angle", "move"],
    }
    kart = _kart(plan_turu="yaklasma", en={
        "ozne": "the kitten", "eylem": "crouches", "hedef": "the mouse",
        "baslangic": "A kitten crouched on a trail.", "ses": "soft paws",
    })
    out = _tarif.plana_uygula(shot, kart)
    assert (out["size"], out["angle"], out["move"]) == ("Close-up", "Low angle", "Static shot")
    assert not {"size", "angle", "move"} & set(out["niyet_urettigi"])


def test_m3_alan_duzeyinde_yonetmen_kamerasi_yalniz_o_alani_korur():
    shot = {
        "id": "sc01_sh01", "size": "Extreme wide shot", "angle": "high angle", "move": "Static shot",
        "taslak": True, "kamera_kaynak": "taslak", "kamera_yonetmen": ["move"],
    }
    kart = _kart(plan_turu="yaklasma", en={
        "ozne": "the kitten", "eylem": "crouches", "hedef": "the mouse",
        "baslangic": "A kitten crouched on a trail.", "ses": "soft paws",
    })
    out = _tarif.plana_uygula(shot, kart)
    assert out["move"] == "Static shot"
    assert (out["size"], out["angle"]) == ("Medium close-up", "eye level")
    assert "move" not in out["niyet_urettigi"]
    assert out["kamera_yonetmen"] == ["move"]
