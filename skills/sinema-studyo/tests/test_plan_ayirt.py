"""Jenerik planlar (uctan-uca-test-kedi, 28.11.2026): senaryo sahnelerinin hepsi ayni acilis cumlesiyle basliyor, niyet karti ilk cumleden
kuruldugu icin 5 plan ayni 'Cat and mouse seen in the forest greenery' oldu ve kurtadam hic gorunmedi. Model calismaz."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _senaryo  # noqa: E402
import oto  # noqa: E402

AC = "Sinirli yavru kedi, ormanin derinliklerinde buyuk fareyi kovaliyor."
SAHNELER = [
    {"id": "sc01_sh01", "purpose": "01. Orman Avi", "notes_tr": AC + " Kovalamaca gergin devam ediyor."},
    {"id": "sc01_sh02", "purpose": "02. Yogun Takip", "notes_tr": AC + " Kovalamaca gergin devam ediyor."},
    {"id": "sc01_sh03", "purpose": "03. Kurtadam Formu", "notes_tr": AC + " Kedi kurtadam bir forma donusuyor."},
]


def test_ayirt_edici_soz_onceki_planlarda_gecen_cumleleri_atar_basligi_tasir():
    onceki = []
    sozler = []
    for s in SAHNELER:
        sozler.append(oto.ayirt_edici_soz(s, onceki))
        onceki.append(s["notes_tr"])
    assert sozler[0].startswith("Orman Avi") and AC in sozler[0]                        # ilk plan: tum not
    assert AC not in sozler[2] and "kurtadam bir forma donusuyor" in sozler[2] and sozler[2].startswith("Kurtadam Formu")
    assert "gergin" not in sozler[2]                                                     # onceki planlarda gecen cumle de atilir


def test_ayirt_edici_soz_hepsi_tekrarsa_baslik_ve_tam_notla_geri_doner():
    s = {"id": "x", "purpose": "02. Yogun Takip", "notes_tr": AC}
    assert oto.ayirt_edici_soz(s, [AC]) == "Yogun Takip: " + AC


def test_niyet_adimi_ayirt_edici_soz_gonderir_ve_ikiz_plan_uyarir(tmp_path):
    film = tmp_path / "film"
    (film / "03_previz").mkdir(parents=True)
    sl = {"shots": [{**s, "taslak": True, "engine": "h3", "size": "Wide shot"} for s in SAHNELER]}
    (film / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")
    gonderilen = []

    def runner(komut, args):
        if komut == "onay":
            return 0, "", ""
        gonderilen.append(args[3])                                                       # niyet yaz <film> <shot> <soz>
        shot = next(x for x in sl["shots"] if x["id"] == args[2])
        shot["niyet"] = {"baslangic": "Cat and mouse seen in the forest greenery."}       # model her plana ayni kareyi yazdi
        yol = film / "03_previz" / "shotlist.json"
        yol.write_text(json.dumps(sl), encoding="utf-8")
        return 0, json.dumps({"durum": "tamam"}), ""
    uyarilar = []
    oto._niyet_yurut(film, runner, [], uyarilar)
    assert len(gonderilen) == 3 and AC not in gonderilen[2] and gonderilen[2].startswith("Kurtadam Formu")
    assert any("ayni baslangic" in u for u in uyarilar)


def test_sahne_istemi_tekrar_yasagi_icerir():
    assert "tekrar" in _senaryo.SISTEM_SAHNE.lower()
