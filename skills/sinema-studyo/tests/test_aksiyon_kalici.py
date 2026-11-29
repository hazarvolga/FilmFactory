"""Kalici Duzeltme 1 (H3 Fiziksel Aksiyon, Taslak Niyet Yukseltme, _DONUSUM_RE & Turkce mood) testleri."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _senaryo  # noqa: E402
import _tarif  # noqa: E402
import cekim_kuyrugu as ck  # noqa: E402
import oto  # noqa: E402


def test_donusum_regex_fenerin_donusunu_karakter_donusumu_sanmaz():
    assert not _senaryo._DONUSUM_RE.search("Fenerin Dönüşü: sarı ışık ağır ağır dönerek dalgaları aydınlatıyor.")
    assert _senaryo._DONUSUM_RE.search("Kedi ay ışığında kurtadama dönüşür.")
    assert _senaryo._DONUSUM_RE.search("Karakterin kurtadama dönüşümü başlar.")
    assert _senaryo._DONUSUM_RE.search("Kedi aniden dev bir kurtadama dönüştü.")


def test_tarif_varsayilan_niyet_fener_isigi_donusunu_korur_ve_push_in_tuzagina_dusmez():
    cont = {
        "locations": {"coastal_sea": {"description": "Dark vast ocean surface with gentle swells"}},
        "time_of_day": {"foggy_night": {"description": "Foggy coastal night"}},
        "objects": {"lighthouse": {"description": "Old stone lighthouse on rocky shore"}},
    }
    shot = {
        "id": "sc01_sh02", "size": "Wide shot", "angle": "eye level", "move": "slow push-in",
        "location": "coastal_sea", "time": "foggy_night", "props": ["lighthouse"],
        "notes_tr": "Taş deniz fenerinin sarı ışığı ağır ağır dönerek karanlık dalgaları aydınlatıyor.",
    }
    kart = _tarif.varsayilan_niyet_karti(shot, sahne={"baslik": "Fenerin Dönüşü"}, cont=cont)
    assert kart["plan_turu"] == "duragan"
    assert "holds tense focus" not in kart["en"]["eylem"].lower()
    assert "rotates" in kart["en"]["eylem"].lower() and "sweeping" in kart["en"]["eylem"].lower()


def test_oto_niyet_yurut_taslak_karti_llm_ile_yukseltir_hata_halinde_korur(tmp_path):
    film = tmp_path / "fener"
    (film / "03_previz").mkdir(parents=True)
    sl_yol = film / "03_previz" / "shotlist.json"
    taslak_kart = {
        "soz": "Fenerin sarı ışığı ağır ağır dönüyor.",
        "plan_turu": "duragan", "asil_an": "", "baslangic": "fener", "bitis": "", "ses_olayi": "", "kesilemez": False,
        "en": {"ozne": "lighthouse", "hedef": "", "eylem": "rotates", "baslangic": "lighthouse at night", "bitis": "", "ses": ""},
        "kaynak": {"plan_turu": "taslak", "asil_an": "taslak", "baslangic": "taslak", "bitis": "taslak", "ses_olayi": "taslak", "kesilemez": "taslak"},
        "durum": "tamam",
    }
    sl_yol.write_text(json.dumps({"shots": [{
        "id": "sc01_sh01", "engine": "h3", "notes_tr": "Fenerin sarı ışığı ağır ağır dönüyor.",
        "niyet": taslak_kart, "action": "old action",
    }]}), encoding="utf-8")

    cagrilar = []

    def runner(komut, args):
        cagrilar.append((komut, list(args)))
        if komut == "niyet":
            assert "--yeniden" in args
            veri = json.loads(sl_yol.read_text(encoding="utf-8"))
            veri["shots"][0]["niyet"]["kaynak"]["plan_turu"] = "model"
            veri["shots"][0]["action"] = "The lighthouse rotates its golden beam across dark foggy waves"
            sl_yol.write_text(json.dumps(veri), encoding="utf-8")
            return 0, json.dumps({"durum": "tamam"}), ""
        return 0, "", ""

    uyarilar = []
    oto._niyet_yurut(film, runner, [], uyarilar)
    assert any(k == "niyet" and "--yeniden" in a for k, a in cagrilar)
    assert any(k == "onay" and "--kapi" in a for k, a in cagrilar)
    guncel = json.loads(sl_yol.read_text(encoding="utf-8"))
    assert guncel["shots"][0]["niyet"]["kaynak"]["plan_turu"] == "model"
    assert "rotates its golden beam" in guncel["shots"][0]["action"]


def test_cekim_kuyrugu_prompt_kur_turkce_mood_sizdirmaz():
    cont = {
        "locations": {"coastal_sea": {"description": "Dark ocean swells"}},
        "time_of_day": {"foggy_night": {"description": "Foggy night"}},
        "capture_lock": "35mm natural light",
        "grade_lock": "muted cool tones",
    }
    shot = {
        "id": "sc01_sh03", "size": "Wide shot", "angle": "eye level", "move": "static",
        "location": "coastal_sea", "time": "foggy_night",
        "action": "Old stone lighthouse slowly rotates its golden beam across the dark foggy sea",
        "mood": "Dingin, melankolik fon müziği",
    }
    prompt = ck.prompt_kur(shot, cont)
    assert "Dingin" not in prompt and "müziği" not in prompt
    assert "slowly rotates its golden beam" in prompt

    shot_en = {**shot, "mood": "quiet melancholic coastal atmosphere"}
    prompt_en = ck.prompt_kur(shot_en, cont)
    assert "Quiet melancholic coastal atmosphere" in prompt_en
