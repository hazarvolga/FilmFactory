"""Faz 1.1 (Gece Limani testi): duragan plan kamera sabit demektir, karakterin donmasi degil.

sh01/sh02 'stands motionless' zengin promptuyla cekildi; H3 takeleri slayt gibi dondu. Oz-denetim tam hareketsiz
ozneyi sert kuralla dusurur (hareketsiz_ozne), ortam hareketi yoksa yumusak uyarir (ortam_hareketi). Kurucu yol da
duragan eylemi kucuk bir fiziksel eylemle tarif eder. Model cagrisi sahtedir; canli film verisine dokunulmaz."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _prompt_denetim as pd  # noqa: E402
import _prompt_zengin as pz  # noqa: E402
import _tarif  # noqa: E402
from test_prompt_zengin import BOLUMLER, _film, _yanit  # noqa: E402

DONUK = ("The old keeper stands motionless at the end of the snowy pier. His weathered face and grey beard stay "
         "perfectly still, his eyes fixed on the dark horizon.")
CANLI = ("The old keeper stands at the end of the snowy pier with his weathered face and grey beard toward the sea. "
         "His breath fogs in the cold air as he slowly turns his head toward the dark horizon.")


def _kurallar(b):
    return [h["kural"] for h in pd.oz_denetim(b)]


def test_tam_hareketsiz_ozne_sert_kuralla_duser():
    assert "hareketsiz_ozne" in _kurallar({**BOLUMLER, "subject_action": DONUK})
    assert "hareketsiz_ozne" not in pd.YUMUSAK_KURALLAR


def test_kucuk_eylemli_ozne_gecer():
    assert "hareketsiz_ozne" not in _kurallar({**BOLUMLER, "subject_action": CANLI})
    karisik = DONUK + " Only his breath fogs in the freezing air."
    assert "hareketsiz_ozne" not in _kurallar({**BOLUMLER, "subject_action": karisik})


def test_olumsuz_hareket_fiili_eylem_sayilmaz():
    donuk = "The keeper does not move at all on the pier. His weathered face stays frozen in the cold."
    assert "hareketsiz_ozne" in _kurallar({**BOLUMLER, "subject_action": donuk})


def test_ortam_hareketi_yoksa_yumusak_uyari():
    durgun = {**BOLUMLER,
              "environment": "A stone pier with iron bollards, coiled rope and a wooden bench in the harbour.",
              "camera_motion": "Locked-off static frame, one continuous take, zero shake.",
              "end_state": "The keeper faces the sea at the end of the pier, the frame unchanged.",
              "lighting_atmosphere": "Cold blue moonlight from the left, deep shadows on the stones."}
    kurallar = _kurallar(durgun)
    assert "ortam_hareketi" in kurallar
    assert "ortam_hareketi" in pd.YUMUSAK_KURALLAR
    assert "ortam_hareketi" not in _kurallar(BOLUMLER)       # fikstur: dust motes drift


def test_ornek_ciftleri_yeni_kurallardan_gecer():
    for _, cikti in pz._ornek_ciftleri():
        b = {k: v for k, v in json.loads(cikti).items() if not k.endswith("_etiket")}
        kurallar = _kurallar(b)
        assert "hareketsiz_ozne" not in kurallar and "ortam_hareketi" not in kurallar


def test_istem_canli_duragan_kuralini_tasir():
    metin = pz.sistem_metni()
    assert "locked-off" in metin and "never frozen" in metin


def test_model_iki_turda_da_donuk_yazarsa_422(tmp_path):
    film = _film(tmp_path)
    with pytest.raises(pz.OzDenetimHatasi) as e:
        pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit({**BOLUMLER, "subject_action": DONUK}))
    assert e.value.kod == 422
    assert "hareketsiz" in str(e.value)


def test_donuk_ilk_tur_eylemli_ikinci_tur_gecer(tmp_path):
    film = _film(tmp_path)
    canli_ozne = BOLUMLER["subject_action"]
    yanitlar = [_yanit({**BOLUMLER, "subject_action": DONUK}), _yanit({**BOLUMLER, "subject_action": canli_ozne})]
    govdeler = []
    k = pz.uret(film, "sc01_sh01", gonder=lambda g: govdeler.append(g) or yanitlar.pop(0))
    assert "hareketsiz_ozne" in k["oz_denetim"]["ilk_tur_hatalari"]
    assert "small physical action" in govdeler[1]["messages"][-1]["content"]


# ---------------------------------------------------------------- kurucu (model disi) yol

def test_kurucu_duragan_eylem_kucuk_fiziksel_eylem_tasir():
    cont = {"characters": {"fenerci": {"description": "old lighthouse keeper in a heavy wool coat", "tur": "insan"}},
            "locations": {"liman": {"description": "empty snowy fishing harbour"}}}
    shot = {"id": "sc01_sh01", "characters": ["fenerci"], "location": "liman"}
    kart = _tarif.varsayilan_niyet_karti(shot, sahne={}, cont=cont, soz="Fenerci iskelede bekler.")
    assert kart["plan_turu"] == "duragan"
    plan = _tarif.plana_uygula(shot, kart)
    assert "motionless" not in plan["action"].lower()
    assert not pd.hareketsiz_mi(plan["action"])
    assert pd.eylem_var_mi(plan["action"])


def test_duragan_kalip_kamerayi_sabitler_ozneyi_dondurmaz():
    kart = {"plan_turu": "duragan", "soz": "x", "en": {"ozne": "Old lighthouse keeper", "eylem": "waits"}}
    action = _tarif.plana_uygula({"id": "s"}, kart)["action"]
    assert "camera" in action and "locked-off" in action
    assert pd.eylem_var_mi(action), action
