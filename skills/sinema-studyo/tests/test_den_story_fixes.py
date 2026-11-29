"""Local-First Consistency Upgrade (Track 1) regresyon testleri.

Kapsam:
1. plan_taslagi her plana deterministik sahne-temelli `niyet` karti + somut `start_state`/`action` yazar
   (asla `niyet: yok` ya da `"establish the place and the scale"` birakmaz).
2. niyet.yaz model kapali / zaman asimi / yer tutucu yanitta deterministik `varsayilan_niyet_karti`'na duser.
3. _sureklilik aksiyon-mekan fiziksel uyum kapisi: arac kovalamacasi / polis takibi hikayesinde
   `narrow` / `alley` / `cobblestone` sokak tariflerini genis cok seritli asfalt bulvara yukseltir.
4. bilinenler() saat/isik dahil 260 karaktere kadar arac/karakter/mekan sartnamesini korur.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _niyet  # noqa: E402
import _senaryo  # noqa: E402
import _sureklilik as su  # noqa: E402
import _tarif  # noqa: E402
import _yorumcu  # noqa: E402
import hikaye  # noqa: E402
import niyet  # noqa: E402


def _den_film(tmp_path):
    film = tmp_path / "den"
    (film / "02_senaryo").mkdir(parents=True)
    (film / "03_previz").mkdir(parents=True)
    (film / "continuity.json").write_text(json.dumps({
        "characters": {
            "police_driver": {"description": "veteran Turkish police officer in dark navy uniform seated behind the steering wheel", "tur": "insan"},
        },
        "locations": {
            "city_avenue": {"description": "wide multi-lane urban asphalt avenue flanked by lit storefronts and streetlamps"},
        },
        "objects": {
            "police_car": {"description": "modern white-and-blue Turkish police sedan with flashing roof lightbar", "tur": "tasit"},
            "stolen_car": {"description": "matte black sports coupe with tinted windows and scarred rear bumper", "tur": "tasit"},
        },
        "time_of_day": {
            "rainy_night": {"description": "wet rainy midnight with neon reflections on slick asphalt"},
        },
    }), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": []}), encoding="utf-8")
    _senaryo.kaydet(film, {"sahneler": [
        {
            "id": "s01", "no": 1, "baslik": "Polis Kovalamacasi",
            "slugline": "DIS. SEHIR BULVARI - GECE", "mekan": "city_avenue", "saat": "rainy_night",
            "karakterler": ["police_driver"], "nesneler": ["police_car", "stolen_car"],
            "olay": "Polis arabasi yagmurlu bulvarda calinti siyah spor arabayi yuksek hizla kovalar.",
            "replik": [], "ses": {"ortam": "siren ve yagmur", "muzik": "hizli perkusyon", "efekt": "lastik gicirtisi"},
            "sure_sn": 3.5, "planlar": [], "detay": True,
        },
    ]})
    return film


def test_plan_taslagi_her_plana_somut_niyet_karti_ve_start_state_yazar(tmp_path):
    film = _den_film(tmp_path)
    pl = _senaryo.plan_taslagi(film)
    assert len(pl) == 1
    shot = pl[0]
    kart = shot["niyet"]
    assert _niyet.kart_sorunu(kart) == ""
    assert _tarif.eksik_soru(kart) == ""
    assert kart["durum"] == "tamam"
    assert kart["plan_turu"] == "takip"
    assert kart["kaynak"]["plan_turu"] == "taslak"
    assert kart["ne"] and kart["kamera_fikri"]
    assert len(shot["start_state"].split()) >= 20
    assert "establish the place and the scale" not in shot["start_state"].lower()
    assert "wide multi-lane urban asphalt avenue" in shot["start_state"]
    assert "police" in shot["start_state"].lower()
    assert shot["action"]


def test_niyet_yaz_model_kapali_veya_yer_tutucuda_deterministik_karta_duser(tmp_path):
    film = _den_film(tmp_path)
    sl_path = film / "03_previz" / "shotlist.json"
    sl_path.write_text(json.dumps({"shots": [{
        "id": "sc01_sh01", "scene": 1, "location": "city_avenue", "time": "rainy_night",
        "characters": ["police_driver"], "props": ["police_car", "stolen_car"],
        "notes_tr": "Polis arabasi calinti araci kovalar.", "start_state": "establish the place and the scale",
    }]}), encoding="utf-8")

    def kapali(_soz, mevcut=None):
        raise _yorumcu.YorumHatasi("MLX-Serve kapali")

    r = niyet.yaz(film, "sc01_sh01", "Polis arabasi calinti araci kovalar.", yorumla=kapali, yedek_taslak=True)
    assert r["durum"] == "taslak" and "uyari" in r
    shot = json.loads(sl_path.read_text(encoding="utf-8"))["shots"][0]
    assert shot["niyet"]["plan_turu"] == "takip"
    assert shot["niyet"]["kaynak"]["plan_turu"] == "taslak"
    assert "establish the place and the scale" not in shot["start_state"].lower()
    assert len(shot["start_state"].split()) >= 20


def test_niyet_yaz_yer_tutucu_start_state_donen_modeli_yakalar(tmp_path):
    film = _den_film(tmp_path)
    sl_path = film / "03_previz" / "shotlist.json"
    sl_path.write_text(json.dumps({"shots": [{
        "id": "sc01_sh01", "scene": 1, "location": "city_avenue", "time": "rainy_night",
        "characters": ["police_driver"], "props": ["police_car"],
        "notes_tr": "Polis arabasi kavsakta doner.",
    }]}), encoding="utf-8")

    def yer_tutucu(_soz, mevcut=None):
        return {
            "plan_turu": "duragan", "asil_an": "", "baslangic": "sokak", "bitis": "",
            "ses_olayi": "", "kesilemez": False,
            "en": {"ozne": "", "hedef": "", "eylem": "", "baslangic": "establish the place and the scale", "bitis": "", "ses": ""},
        }

    r = niyet.yaz(film, "sc01_sh01", "Polis arabasi kavsakta doner.", yorumla=yer_tutucu, yedek_taslak=True)
    assert r["durum"] == "taslak" and "uyari" in r
    shot = json.loads(sl_path.read_text(encoding="utf-8"))["shots"][0]
    assert "establish the place and the scale" not in shot["start_state"].lower()
    assert "wide multi-lane urban asphalt avenue" in shot["start_state"]


def test_sureklilik_arac_kovalamacasinda_dar_sokak_tarifini_genis_asfalt_bulvara_yukseltir():
    assert "ACTION-LOCATION COMPATIBILITY" in su.SISTEM
    ham = {
        "characters": [{"id": "driver", "tarif": "tense driver in dark jacket", "tur": "insan"}],
        "locations": [
            {"id": "narrow_city_streets", "tarif": "narrow cobblestone city street lined with old shuttered shops at night"},
            {"id": "police_station", "tarif": "fluorescent-lit concrete police briefing room"},
        ],
        "objects": [
            {"id": "police_car", "tarif": "white and blue police patrol sedan with flashing siren lights on the roof", "tur": "tasit"},
        ],
        "time_of_day": [{"id": "night", "tarif": "rainy urban night"}],
        "capture_lock": "anamorphic 35mm cinematic look",
        "grade_lock": "neutral contrast",
        "plan_baglari": [],
    }
    r = su.oner(
        "# Brief\n- Amac: gece polis arabasi kovalamacasi",
        [],
        gonder=lambda _g: {"choices": [{"message": {"content": json.dumps(ham)}}]},
        anlatim="Gece yagmurda polis arabasi calinti otomobili sehirde yuksek hizla kovalar.",
    )
    sokak = r["oneri"]["locations"]["narrow_city_streets"].lower()
    assert "narrow" not in sokak and "cobblestone" not in sokak
    assert "wide" in sokak and "asphalt" in sokak
    assert "briefing room" in r["oneri"]["locations"]["police_station"].lower()
    assert any("narrow_city_streets" in u and "bulvara" in u for u in r["uyarilar"])


def test_sureklilik_yaya_hikayesinde_dar_sokaga_dokunmaz():
    oneri = {"locations": {"old_alley": "narrow cobblestone pedestrian alley at dusk"}, "objects": {}, "characters": {}}
    duz = su.aksiyon_mekan_uyumu_duzelt(oneri, "Yalniz bir adam eski sokakta yurur.", [])
    assert duz == []
    assert "narrow cobblestone" in oneri["locations"]["old_alley"]


def test_bilinenler_arac_karakter_mekan_ve_saat_sartnamesini_korur(tmp_path):
    film = _den_film(tmp_path)
    metin = hikaye.bilinenler(film)
    assert "Turkish police sedan" in metin
    assert "wide multi-lane urban asphalt avenue" in metin
    assert "Saat: rainy night" in metin
