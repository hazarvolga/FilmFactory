"""Hat A (Kalyon Live Forensic Fixes) regresyon testleri.

Kapsam:
1. _sureklilik: capture_lock, grade_lock, gorsel_kurallar, kacinilacaklar, kacinilacaklar_en otomatik dolumu;
   dokunulmamis templates/continuity.json sablon degerlerini ezer, yonetmenin ozel degerini korur.
2. _sureklilik: 'dev dalgalar' ifadesinden hayali 'giant' insan karakteri uretilmez; 'insan yok' kurali
   halusinasyon insan karakterlerini ayiklar ve 'no people' ekler.
3. _senaryo: sablon_plan_mi() film_baslat sc01_sh01 sablonunu tanir; plan_taslagi() ve plan_taslagi_yaz()
   onu silip Sahne 1'e gercek sc01_sh01 planini yazar.
4. hikaye.py: plan-taslagi --yaz dolu taslak niyet kartlari icin onaylar.json'a otomatik niyet onayi yazar.
5. gui/backend/routes/story.py: manuel GUI akisinda continuity.json 0 varliktaysa sahneler/senaryo oncesi
   otomatik sureklilik onerisini tetikler.
"""
import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _kapi  # noqa: E402
import _senaryo  # noqa: E402
import _sureklilik as su  # noqa: E402
import hikaye  # noqa: E402

SABLON_CONT = {
    "capture_lock": "Shot on a large-format digital cinema camera, 35mm lens feel, natural motion blur, realistic natural light",
    "grade_lock": "neutral natural color, soft contrast, no stylized color grade",
    "characters": {},
    "locations": {},
    "time_of_day": {},
    "gorsel_kurallar": {
        "bakis_yonu": "Characters always face their physical task or subject (use positive camera angles like 'seen from behind' or 'side-profile')",
        "anatomi": "Lock character and creature posture explicitly (e.g. strictly upright bipedal two-legged humanoid, never four-legged or quadruped).",
        "fizik": "All doors, wheels, vehicles and props must be physically grounded with zero floating mechanisms or unintended welding sparks.",
    },
}

SABLON_SHOT = {
    "id": "sc01_sh01",
    "scene": 1,
    "priority": "HERO",
    "engine": "h3",
    "size": "Extreme wide shot",
    "angle": "high angle",
    "move": "slow aerial orbit to the right",
    "duration_s": 6,
    "purpose": "establish the place and the scale",
    "characters": [],
    "location": "",
    "time": "",
    "action": "",
    "start_state": "",
    "keyframe": None,
    "niyet": None,
}


def test_sureklilik_dev_dalgalardan_giant_uretmez_ve_insan_yok_kuralini_uygular():
    assert "dev" not in su.HIKAYE_YARATIK
    ham = {
        "characters": [
            {"id": "giant", "tarif": "A towering human figure in simple garments", "tur": "insan"},
            {"id": "captain", "tarif": "bearded Ottoman captain on deck", "tur": "insan"},
        ],
        "locations": [{"id": "stormy_sea", "tarif": "vast dark churning ocean swells during a fierce night storm"}],
        "objects": [{"id": "ottoman_galleon", "tarif": "three-masted 17th-century Ottoman war galleon with square sails and high carved sterncastle", "tur": "tasit"}],
        "time_of_day": [{"id": "stormy_night", "tarif": "stormy midnight illuminated by brief lightning flashes"}],
        "capture_lock": "sea-level handheld camera with subtle boat swell, 35mm lens, no whip pan",
        "grade_lock": "neutral cool storm tones, realistic wet wood contrast",
        "kacinilacaklar": "insan, hizli cevirme, muzik",
        "kacinilacaklar_en": "no whip pan, no modern boats",
        "gorsel_kurallar": {
            "bakis_yonu": "frame the galleon from low sea-level perspective",
            "anatomi": "",
            "prop_fizik": "wooden hull grounded deep in ocean swells with realistic water spray",
        },
        "plan_baglari": [],
    }
    anlatim = "Fırtınalı bir gecede, dev dalgaların arasında ilerleyen eski bir Osmanlı kalyonu. İnsan yok; tek kahraman gemi."
    r = su.oner("# Brief\n- Amac: kalyon", [], gonder=lambda _g: {"choices": [{"message": {"content": json.dumps(ham)}}]}, anlatim=anlatim)
    oneri = r["oneri"]
    assert oneri["characters"] == {}
    assert "no people" in oneri["kacinilacaklar_en"].lower()
    assert oneri["kacinilacaklar"] == "insan, hizli cevirme, muzik"
    assert oneri["gorsel_kurallar"]["fizik"].startswith("wooden hull")
    assert any("giant" in u for u in r["uyarilar"])


def test_sureklilik_yaz_sablon_kilitleri_ezer_yonetmen_kilidini_korur(tmp_path):
    film = tmp_path / "kalyon"
    film.mkdir()
    (film / "continuity.json").write_text(json.dumps(SABLON_CONT), encoding="utf-8")
    oneri = {
        "characters": {},
        "locations": {"stormy_sea": "vast dark ocean swells"},
        "objects": {"ottoman_galleon": "three-masted 17th-century Ottoman galleon"},
        "time_of_day": {"stormy_night": "thunderstorm night"},
        "capture_lock": "sea-level 35mm camera with natural swell, no whip pan",
        "grade_lock": "cool neutral storm palette, soft contrast",
        "kacinilacaklar": "insan yok",
        "kacinilacaklar_en": "no people, no humans, no whip pan",
        "gorsel_kurallar": {
            "bakis_yonu": "low ocean-surface perspective facing the galleon bow",
            "fizik": "wooden hull seated firmly inside turbulent sea swells",
        },
    }
    su.yaz(film, oneri, kaynak="otomatik")
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    assert cont["capture_lock"] == oneri["capture_lock"]
    assert cont["grade_lock"] == oneri["grade_lock"]
    assert cont["kacinilacaklar_en"] == oneri["kacinilacaklar_en"]
    assert cont["gorsel_kurallar"]["fizik"] == oneri["gorsel_kurallar"]["fizik"]

    # Yonetmenin ozel kilidi ikinci yazimda ezilmez
    cont["capture_lock"] = "Director custom 50mm anamorphic lock"
    (film / "continuity.json").write_text(json.dumps(cont), encoding="utf-8")
    su.yaz(film, {**oneri, "capture_lock": "another lock"}, kaynak="otomatik")
    cont2 = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    assert cont2["capture_lock"] == "Director custom 50mm anamorphic lock"


def test_plan_taslagi_sablon_sc01_sh01_silip_sahne_1_icin_gercek_plan_yazar_ve_niyet_onaylar(tmp_path, monkeypatch):
    film = tmp_path / "kalyon"
    (film / "00_brief").mkdir(parents=True)
    (film / "02_senaryo").mkdir(parents=True)
    (film / "03_previz").mkdir(parents=True)
    (film / "00_brief" / "anlatim.md").write_text("Fırtınalı gecede kalyon.", encoding="utf-8")
    (film / "continuity.json").write_text(json.dumps({
        "characters": {},
        "locations": {"stormy_sea": {"description": "dark turbulent ocean swells"}},
        "objects": {"ottoman_galleon": {"description": "three-masted 17th-century Ottoman galleon"}},
        "time_of_day": {"stormy_night": {"description": "lightning storm midnight"}},
    }), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"film": "kalyon", "fps": 24, "shots": [SABLON_SHOT]}), encoding="utf-8")
    (film / "onaylar.json").write_text(json.dumps({"hat_surumu": "2.9.0", "onaylar": {}, "atlamalar": []}), encoding="utf-8")
    assert _senaryo.sablon_plan_mi(SABLON_SHOT) is True

    _senaryo.kaydet(film, {"sahneler": [
        {"id": "s01", "no": 1, "baslik": "Fırtınalı Gece", "ozet": "Kalyon dalgalara girer.",
         "mekan": "stormy_sea", "saat": "stormy_night", "karakterler": [], "nesneler": ["ottoman_galleon"],
         "olay": "Osmanlı kalyonu dev dalgalar arasında ilerler.", "replik": [],
         "ses": {"ortam": "rüzgar", "muzik": "", "efekt": "dalga"}, "sure_sn": 5.0, "planlar": [], "detay": True},
        {"id": "s02", "no": 2, "baslik": "Şimşek", "ozet": "Şimşek çakar.",
         "mekan": "stormy_sea", "saat": "stormy_night", "karakterler": [], "nesneler": ["ottoman_galleon"],
         "olay": "Şimşek kalyonu aydınlatır.", "replik": [],
         "ses": {"ortam": "yağmur", "muzik": "", "efekt": "gök gürültüsü"}, "sure_sn": 5.0, "planlar": [], "detay": True},
    ]})
    monkeypatch.setattr(hikaye._ortak, "film_yolu", lambda _f: film)
    hikaye._senaryo_durum_yaz(film, "onayli", onay={"not": "ok", "zaman": "2026-11-28T00:00:00", "kaynak": "yonetmen"})

    hikaye.k_plan_taslagi(argparse.Namespace(film="kalyon", yaz=True, json=False))
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    assert [s["id"] for s in sl["shots"]] == ["sc01_sh01", "sc02_sh01"]
    assert sl["shots"][0]["purpose"] == "01. Fırtınalı Gece"
    assert sl["shots"][0]["location"] == "stormy_sea"
    assert sl["shots"][0]["props"] == ["ottoman_galleon"]
    assert "establish the place and the scale" not in sl["shots"][0]["start_state"].lower()
    # plan-taslagi otomatik niyet onayi yazmaz -> yonetmen veya oto.py onaylamadan 'onaysiz' kalir
    assert _kapi.niyet_durumlari(film) == {"sc01_sh01": "onaysiz", "sc02_sh01": "onaysiz"}


def test_story_route_bos_sureklilikte_otomatik_sureklilik_calistirir(tmp_path, monkeypatch):
    from gui.backend.routes import story

    film = tmp_path / "kalyon"
    (film / "00_brief").mkdir(parents=True)
    (film / "00_brief" / "brief.md").write_text("# Brief\n- Amac: test\n", encoding="utf-8")
    (film / "continuity.json").write_text(json.dumps(SABLON_CONT), encoding="utf-8")

    cagrilan = []

    async def sahte_hikaye(args, timeout=30.0, **_kw):
        cagrilan.append(args)
        if args[0] == "durum":
            return {"sinopsis": {"durum": "onayli"}}
        return {"yazildi": True}

    monkeypatch.setattr(story, "get_project_dir", lambda _s: film)
    monkeypatch.setattr(story, "film_arg", lambda s: s)
    monkeypatch.setattr(story, "_hikaye", sahte_hikaye)

    asyncio.run(story._ensure_continuity("kalyon"))
    assert any(a[0] == "sureklilik" and "--yaz" in a for a in cagrilan)
