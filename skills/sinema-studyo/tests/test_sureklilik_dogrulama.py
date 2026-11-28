"""Surekliligin dogrulanmasi: yer tutucu kayitlar (none, unknown_setting) elenir; hikayede gecen yaratik (kurtadam) karakter olarak
kapsanir (once geri bildirimle yeniden istenir, yine yoksa standart kayit eklenir). uctan-uca-test-kedi bulgusu, 28.11.2026."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _sureklilik as su  # noqa: E402

BOS = {"locations": [], "objects": [], "time_of_day": [], "capture_lock": "", "grade_lock": "", "plan_baglari": []}


def _yanit(karakterler, **ek):
    icerik = {**BOS, "characters": [{"id": i, "tarif": t, "tur": tur} for i, t, tur in karakterler], **ek}
    return {"choices": [{"message": {"content": json.dumps(icerik)}}]}


def test_yer_tutucu_kayitlar_elenir_uyari_verir():
    ham = {**BOS, "characters": [{"id": "kitten", "tarif": "small kitten", "tur": "hayvan"},
                                 {"id": "none", "tarif": "None specified", "tur": "insan"}],
           "locations": [{"id": "forest", "tarif": "dense forest"}, {"id": "unknown_setting", "tarif": "Undefined pursuit environment"}],
           "objects": [{"id": "none", "tarif": "None specified", "tur": "diger"}, {"id": "lantern", "tarif": "hand-held brass lantern", "tur": "arac_gerec"}]}
    r = su.temizle(ham, "kedi fare orman", set())
    assert list(r["oneri"]["characters"]) == ["kitten"] and list(r["oneri"]["locations"]) == ["forest"]
    assert list(r["oneri"]["objects"]) == ["lantern"]
    assert sum("yer tutucu" in u for u in r["uyarilar"]) == 3


def test_yer_tutucu_tespiti_mesru_aciklamayi_elemez():
    assert su.placeholder_mi("none", "") and su.placeholder_mi("unknown_setting", "a forest") and su.placeholder_mi("x", "Not specified")
    assert su.placeholder_mi("x", "N/A") and su.placeholder_mi("x", "Undefined pursuit environment")
    assert not su.placeholder_mi("stranger", "an unknown stranger in a long grey cloak")
    assert not su.placeholder_mi("noni", "a nonsense-free woman named Noni") and not su.placeholder_mi("cat", "a grey cat")


def test_hikayedeki_yaratik_eksikse_geri_bildirimle_yeniden_istenir():
    yanitlar = iter([_yanit([("kitten", "small kitten", "hayvan"), ("rat", "large rat", "hayvan")]),
                     _yanit([("kitten", "small kitten", "hayvan"), ("rat", "large rat", "hayvan"),
                             ("werewolf", "werewolf form of the kitten", "yaratik")])])
    govdeler = []

    def gonder(g):
        govdeler.append(g)
        return next(yanitlar)
    r = su.oner("# Brief", [], gonder=gonder, anlatim="Kedi fareyi kovalarken kurtadama dönüşür.")
    assert len(govdeler) == 2 and "werewolf" in json.dumps(govdeler[1]["messages"][-1])
    assert "werewolf" in r["oneri"]["characters"] and r["oneri"]["karakter_turleri"]["werewolf"] == "yaratik"


def test_yaratik_yine_yoksa_standart_kayit_eklenir_ve_uyari_verir():
    gonder = lambda g: _yanit([("kitten", "small kitten", "hayvan")])  # noqa: E731
    r = su.oner("# Brief", [], gonder=gonder, anlatim="Kedi fareyi kovalarken kurtadama dönüşür.")
    assert "werewolf" in r["oneri"]["characters"] and r["oneri"]["karakter_turleri"]["werewolf"] == "yaratik"
    assert any("werewolf" in u and "eklendi" in u for u in r["uyarilar"])


def test_yaratik_anilmiyorsa_tek_istek():
    sayac = []
    r = su.oner("# Brief", [], gonder=lambda g: sayac.append(1) or _yanit([("kitten", "small kitten", "hayvan")]), anlatim="Kedi fareyi kovalar.")
    assert len(sayac) == 1 and "werewolf" not in r["oneri"]["characters"]


def test_pilot_yer_tutucu_kayitlar_icin_referans_uretmez(tmp_path):
    import oto
    film = tmp_path / "film"
    film.mkdir()
    (film / "continuity.json").write_text(json.dumps({
        "characters": {"kitten": {"description": "small kitten"}}, "locations": {"unknown_setting": {"description": "Undefined pursuit environment"}},
        "objects": {"none": {"description": "None specified"}}}), encoding="utf-8")
    assert [k["id"] for k in oto._sureklilik_kimlikleri(film)] == ["kitten"]
