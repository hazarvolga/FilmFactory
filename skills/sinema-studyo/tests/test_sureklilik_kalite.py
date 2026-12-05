"""H4: Sureklilik onerisi kalitesi (_sureklilik, _sureklilik_kalite).

- H4(a): Anlatimda gecen insan grubu / arac / nesne icin kimlik onerisi ya da yeni_oneriler.
- H4(b): Yalniz hayvan karakter varken gorsel_kurallar.anatomi insansi kural iceremez (HAYVAN_ANATOMI).
- H4(c): Anlatimla celisen sablon varsayilanlari tasinmaz; _kart_profil mekan 'no people' korunur.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _karakter  # noqa: E402
import _kart_profil  # noqa: E402
import _sureklilik as su  # noqa: E402
import _sureklilik_kalite as sk  # noqa: E402

KAYBOLUS_ANLATIM_YEDEK = (
    "evden kaçan küçük bir köpeğin sokakta bir hayvan saver çifrle karşılaşması "
    "ama hayvansever çiftin arabasındaki köpekler yüzünden bu kaybolmuş köpeği arabalarına alamamalı "
    "ve sadece fotusunu çekip sosyal medyadan belki sahibi vardır diye fotosunun, sosyal medyadan paylaşmalı "
    "ve sonra köpeği bir arayışa girmeleri, sahibini ve köpeği bulma çabaları"
)
KAYBOLUS_BRIEF_YEDEK = "# Brief: Kayboluş\n\n- Tür: Kısa film\n- Amaç: Kaybolan köpeğin sahibini bulmak.\n- Süre hedefi: 1 dk\n- Ton / duygu: Umutlu ve duygusal.\n"


def _kaybolus_metinleri(tmp_path):
    kaynak = Path("/Users/hazarvolgaekiz/dev/shared/FilmFactory/Filmler/kaybolus/00_brief")
    hedef = tmp_path / "girdi"
    hedef.mkdir(parents=True, exist_ok=True)
    anlatim_p = kaynak / "anlatim.md"
    brief_p = kaynak / "brief.md"
    if anlatim_p.exists() and brief_p.exists():
        (hedef / "anlatim.md").write_text(anlatim_p.read_text(encoding="utf-8"), encoding="utf-8")
        (hedef / "brief.md").write_text(brief_p.read_text(encoding="utf-8"), encoding="utf-8")
    else:
        (hedef / "anlatim.md").write_text(KAYBOLUS_ANLATIM_YEDEK, encoding="utf-8")
        (hedef / "brief.md").write_text(KAYBOLUS_BRIEF_YEDEK, encoding="utf-8")
    return (hedef / "brief.md").read_text(encoding="utf-8"), (hedef / "anlatim.md").read_text(encoding="utf-8")


def _ham_sadece_kopek(**ek):
    base = {
        "characters": [{"id": "small_dog", "tarif": "small brown stray dog with alert eyes", "tr": "Küçük köpek", "tur": "hayvan"}],
        "locations": [{"id": "street_setting", "tarif": "modern urban street facade with concrete and glass", "tr": "Sokak"}],
        "objects": [{"id": "smartphone", "tarif": "hand-held silver smartphone with front camera", "tr": "Akıllı telefon", "tur": "arac_gerec"}],
        "time_of_day": [{"id": "daytime", "tarif": "High sun, high angle, bright white, clear blue sky, sharp and dark, dry air",
                         "tr": "Gündüz vakti, yüksek güneş, yüksek açı, parlak beyaz, keskin ve koyu, kuru hava"}],
        "capture_lock": "handheld 35mm street camera",
        "grade_lock": "warm natural daylight tones",
        "kacinilacaklar": "",
        "kacinilacaklar_en": "",
        "donem": "Contemporary city setting",
        "gorsel_kurallar": {
            "bakis_yonu": "eye-level tracking with the dog",
            "anatomi": "strictly upright bipedal two-legged humanoid, never four-legged",
            "fizik": "grounded street surface",
        },
        "kurallar_tr": {k: "" for k in su.KURALLAR_TR_ALANLARI},
        "plan_baglari": [],
    }
    base.update(ek)
    return base


def _yanit(icerik):
    return {"choices": [{"message": {"content": json.dumps(icerik)}}]}


def test_h4a_kopek_cift_araba_eksikse_geri_bildirimle_kimlik_eklenir():
    ilk = _ham_sadece_kopek()
    ikinci = _ham_sadece_kopek(
        characters=[
            *ilk["characters"],
            {"id": "animal_lover_couple", "tarif": "warm-hearted man and woman in their thirties wearing casual denim jackets",
             "tr": "Hayvansever çift", "tur": "insan"},
        ],
        objects=[
            *ilk["objects"],
            {"id": "family_car", "tarif": "compact silver four-door hatchback car parked along the curb with clean glass windows",
             "tr": "Çiftin arabası", "tur": "tasit"},
        ],
    )
    yanitlar = iter([_yanit(ilk), _yanit(ikinci)])
    istekler = []

    def gonder(g):
        istekler.append(g)
        return next(yanitlar)

    r = su.oner(
        KAYBOLUS_BRIEF_YEDEK,
        [],
        gonder=gonder,
        anlatim="Küçük bir köpek sokakta hayvansever bir çift ve arabasıyla karşılaşır.",
    )
    assert len(istekler) == 2
    geri_bildirim = istekler[1]["messages"][-1]["content"]
    assert "couple" in geri_bildirim and "car" in geri_bildirim
    assert "animal_lover_couple" in r["oneri"]["characters"]
    assert "family_car" in r["oneri"]["objects"]
    assert r["yeni_oneriler"] == []


def test_h4a_kaybolus_anlatiminda_model_atlarsa_cift_ve_araba_yeni_onerilere_duser(tmp_path):
    brief_md, anlatim = _kaybolus_metinleri(tmp_path)
    r = su.oner(brief_md, [], gonder=lambda _g: _yanit(_ham_sadece_kopek()), anlatim=anlatim)
    adlar = {(y["tur"], y["ad"]) for y in r["yeni_oneriler"]}
    assert ("karakter", "çift") in adlar
    assert ("nesne", "araba") in adlar
    assert any("çift" in u for u in r["uyarilar"])
    assert any("araba" in u for u in r["uyarilar"])


def test_h4b_yalniz_hayvan_karakterde_insansi_anatomi_hayvan_kuralina_doner(tmp_path):
    ham = _ham_sadece_kopek()
    r = su.oner(KAYBOLUS_BRIEF_YEDEK, [], gonder=lambda _g: _yanit(ham), anlatim="Küçük köpek sokakta yalnız yürür.")
    anatomi = r["oneri"]["gorsel_kurallar"]["anatomi"]
    assert anatomi == _karakter.HAYVAN_ANATOMI
    assert not sk.insansi_anatomi_mi(anatomi)
    assert any("anatomi" in u for u in r["uyarilar"])

    # yaz_ayrintili da templates/continuity.json insansi sablonunu hayvan kuralina cevirir
    film = tmp_path / "hayvan_film"
    film.mkdir()
    (film / "continuity.json").write_text(json.dumps({
        "characters": {}, "locations": {}, "objects": {}, "time_of_day": {},
        "gorsel_kurallar": {
            "anatomi": "Lock character and creature posture explicitly (e.g. strictly upright bipedal two-legged humanoid, never four-legged).",
        },
    }), encoding="utf-8")
    su.yaz(film, {**r["oneri"], "gorsel_kurallar": {}}, kaynak="otomatik")
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    assert cont["gorsel_kurallar"]["anatomi"] == _karakter.HAYVAN_ANATOMI


def test_h4b_insan_ve_hayvan_birlikteyken_insan_anatomi_kurali_kalabilir():
    ham = _ham_sadece_kopek(
        characters=[
            {"id": "small_dog", "tarif": "small brown dog", "tr": "Küçük köpek", "tur": "hayvan"},
            {"id": "owner", "tarif": "young woman in a blue coat searching the street", "tr": "Sahibi", "tur": "insan"},
        ],
        gorsel_kurallar={
            "bakis_yonu": "natural eyelines",
            "anatomi": "realistic human posture with five fingers and natural quadruped dog posture",
            "fizik": "grounded street contact",
        },
    )
    r = su.temizle(ham, KAYBOLUS_BRIEF_YEDEK, set(), anlatim="Kadın köpeğini arar.")
    assert "five fingers" in r["oneri"]["gorsel_kurallar"]["anatomi"]


def test_h4c_celisen_sablon_varsayilanlari_tasinmaz_ve_mekan_no_people_korunur():
    sablon_shot = {
        "id": "sc01_sh01", "size": "Extreme wide shot", "angle": "high angle",
        "purpose": "establish the place and the scale", "characters": [], "location": "",
        "time": "", "action": "", "start_state": "", "keyframe": None, "niyet": None,
    }
    gonderilen = []

    def gonder(g):
        gonderilen.append(g)
        return _yanit(_ham_sadece_kopek(capture_lock="Wide shot, establishing the environment."))

    r = su.oner(KAYBOLUS_BRIEF_YEDEK, [sablon_shot], gonder=gonder, anlatim="Küçük bir köpek güneşli sokakta yürür.")
    # Sablon plani modele gitmez
    assert "establish the place and the scale" not in gonderilen[0]["messages"][1]["content"]
    # time_of_day icindeki celisen 'high angle' ve 'sharp and dark' temizlenir
    saat_en = r["oneri"]["time_of_day"]["daytime"].lower()
    assert "high angle" not in saat_en and "sharp and dark" not in saat_en
    assert "high sun" in saat_en and "clear blue sky" in saat_en
    saat_tr = r["oneri"]["tr_etiketler"]["time_of_day"]["daytime"].lower()
    assert "yüksek açı" not in saat_tr and "keskin ve koyu" not in saat_tr

    # Karanlik firtina hikayesinde karanlik ifade silinmez
    karanlik = _ham_sadece_kopek(
        time_of_day=[{"id": "storm_night", "tarif": "stormy midnight, sharp and dark, wet air", "tr": "Fırtınalı gece"}],
    )
    r2 = su.temizle(karanlik, "# Brief\n- Ton: karanlık fırtına ve gerilim\n", set(), anlatim="Fırtınalı karanlık gece.")
    assert "sharp and dark" in r2["oneri"]["time_of_day"]["storm_night"].lower()

    # Mekan profilindeki bilincli 'no people' kurali korunur
    assert _kart_profil.profil("locations").son_ek == "no people"
