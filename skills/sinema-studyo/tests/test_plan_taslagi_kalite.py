"""H5: Plan taslagi kalitesi (_senaryo.plan_taslagi ve _tarif).

- H5(a): Plan id sc{sahne_no:02d}_sh{n:02d}.
- H5(b): Sureler 0.5 sn'ye yuvarlanir, toplam hedefi korur, H3 sinirlari [1.0, 8.0] icinde kalir.
- H5(c): action/start_state birlestirmesinde tekrar eden cumleler atilir, karakter tarifi en cok bir kez.
- H5(d): niyet alanlari kelime sinirinda kesilir; ne/asil_an/baslangic birebir ayniysa bosaltilip 'doldur' uyarisi verilir.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _senaryo  # noqa: E402
import _tarif  # noqa: E402
import hikaye  # noqa: E402

DOG_DESC = "Small dog, slender build, alert features, short brown coat, anxious gaze, scratches on flank"
PHONE_DESC = "Thin bezel glass slab, polycarbonate composite, silver gradient, front-facing camera sensor"
STREET_DESC = "Exterior, modern city block facade, polished concrete and glass, wide urban thoroughfare"
DAY_DESC = "Bright warm morning sun, clear blue sky, soft shadows"
UZUN_OLAY = (
    "Küçük kahverengi köpek, modern şehir bloğu cephelerinin hakim olduğu parlak beton ve camlardan oluşan "
    "sokak ortamında, yüksek güneş altında yalnızdır ve endişeli bakışlarla çevresini taramaktadır."
)


def _kaybolus_benzeri_film(tmp_path, sureler=None, brief_hedef="1 dk", mevcut_shots=None):
    film = tmp_path / "film"
    (film / "00_brief").mkdir(parents=True)
    (film / "02_senaryo").mkdir(parents=True)
    (film / "03_previz").mkdir(parents=True)
    if brief_hedef is not None:
        (film / "00_brief" / "brief.md").write_text(f"# Brief\n\n- Süre hedefi: {brief_hedef}\n", encoding="utf-8")
    (film / "continuity.json").write_text(json.dumps({
        "characters": {"small_dog": {"description": DOG_DESC, "tur": "hayvan"}},
        "locations": {"street_setting": {"description": STREET_DESC}},
        "time_of_day": {"daytime": {"description": DAY_DESC}},
        "objects": {"smartphone": {"description": PHONE_DESC, "tur": "arac_gerec"}},
    }), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": mevcut_shots or []}), encoding="utf-8")
    sureler = sureler if sureler is not None else [45, 35, 15, 15, 15, 120, 60, 60]
    sahneler = [
        {
            "id": f"s{i:02d}", "no": i, "baslik": f"Sahne {i}", "ozet": f"Ozet {i}",
            "slugline": f"SAHNE {i}", "mekan": "street_setting", "saat": "daytime",
            "karakterler": ["small_dog"], "nesneler": ["smartphone"] if i % 2 == 0 else [],
            "olay": UZUN_OLAY, "replik": [],
            "ses": {"ortam": "Şehir uğultusu", "muzik": "", "efekt": ""},
            "sure_sn": sn, "planlar": [], "detay": True, "yeni_oneriler": [],
        }
        for i, sn in enumerate(sureler, 1)
    ]
    _senaryo.kaydet(film, {"sahneler": sahneler})
    return film


def test_h5a_plan_id_sahne_numarali(tmp_path):
    film = _kaybolus_benzeri_film(tmp_path)
    pl = _senaryo.plan_taslagi(film)
    assert [p["id"] for p in pl] == [f"sc{i:02d}_sh01" for i in range(1, 9)]
    assert [p["scene"] for p in pl] == list(range(1, 9))

    # Ayni sahnede mevcut sc02_sh01 varsa yeni taslak cakismadan sc02_sh02 alir
    film2 = _kaybolus_benzeri_film(tmp_path / "f2", sureler=[4, 4], mevcut_shots=[{"id": "sc02_sh01", "scene": 99}])
    pl2 = _senaryo.plan_taslagi(film2)
    assert [p["id"] for p in pl2] == ["sc01_sh01", "sc02_sh02"]


def test_h5b_sureler_yarim_sn_yuvarlanir_hedefi_korur_ve_h3_sinirinda_kalir(tmp_path):
    film = _kaybolus_benzeri_film(tmp_path, sureler=[45, 35, 15, 15, 15, 120, 60, 60], brief_hedef="1 dk")
    pl = _senaryo.plan_taslagi(film)
    sureler = [p["duration_s"] for p in pl]
    assert all(_senaryo.H3_PLAN_MIN_SN <= d <= _senaryo.H3_PLAN_MAX_SN for d in sureler)
    assert all(round(d * 2) == d * 2 for d in sureler)
    assert sum(sureler) == 60.0

    # Brief hedefi yokken de 0.5 yuvarlama ve H3 tavan siniri gecerli
    film_hedefsiz = _kaybolus_benzeri_film(tmp_path / "hedefsiz", sureler=[19.09, 4.09, 0.3], brief_hedef=None)
    pl2 = _senaryo.plan_taslagi(film_hedefsiz)
    assert [p["duration_s"] for p in pl2] == [8.0, 4.0, 1.0]


def test_h5c_action_ve_start_state_tekrarsiz_ve_karakter_tarifi_bir_kez(tmp_path):
    film = _kaybolus_benzeri_film(tmp_path, sureler=[5, 5], brief_hedef="10 sn")
    pl = _senaryo.plan_taslagi(film)
    for shot in pl:
        assert shot["start_state"].count(DOG_DESC) == 1
        assert shot["action"].count(DOG_DESC) == 1
        assert shot["start_state"].count(STREET_DESC) == 1
        if "smartphone" in shot["props"]:
            assert shot["start_state"].count(PHONE_DESC) == 1
            assert shot["action"].count(PHONE_DESC) == 1

    # Dogrudan _tarif.plana_uygula tekrarli cumleleri ve yinelenen staging'i eler
    kart = {
        "soz": "Kopek yurur.", "plan_turu": "takip", "asil_an": "Kopek yurur", "baslangic": "Sokakta",
        "bitis": "", "ses_olayi": "", "kesilemez": False,
        "en": {
            "ozne": DOG_DESC, "hedef": "", "eylem": f"{DOG_DESC} trots down the curb. Trots down the curb.",
            "baslangic": f"Medium shot capturing {DOG_DESC} inside {STREET_DESC}. Medium shot capturing {DOG_DESC} inside {STREET_DESC}.",
            "staging": f"{DOG_DESC} grounded within {STREET_DESC}",
            "bitis": "", "ses": "",
        },
    }
    uygulanan = _tarif.plana_uygula({"id": "sc01_sh01"}, kart)
    assert uygulanan["start_state"].count(DOG_DESC) == 1
    assert uygulanan["action"].count(DOG_DESC) == 1


def test_h5d_kelime_siniri_ve_ayni_niyet_alanlarinda_doldur_uyarisi(tmp_path, monkeypatch, capsys):
    assert UZUN_OLAY[:160].endswith("endişel")  # eski [:160] kelime ortasindan kesiyordu
    film = _kaybolus_benzeri_film(tmp_path, sureler=[5, 5], brief_hedef="10 sn")
    pl = _senaryo.plan_taslagi(film)
    kart = pl[0]["niyet"]
    assert len(kart["ne"]) <= 160
    assert "endişel" not in kart["ne"] or "endişeli" in kart["ne"]
    assert UZUN_OLAY.startswith(kart["ne"])
    sonraki = UZUN_OLAY[len(kart["ne"]):][:1]
    assert sonraki in ("", " ", ",", ".")
    # ne/asil_an/baslangic birebir ayni oldugu icin asil_an ve baslangic bosaltilip 'doldur' uyarisi verilir
    assert kart["asil_an"] == ""
    assert kart["baslangic"] == ""
    assert any("doldur" in u.lower() for u in kart.get("uyarilar") or [])
    assert "doldur" in kart.get("uyari", "").lower()

    # hikaye plan-taslagi --json uyarilari ust duzeyde de bildirir
    monkeypatch.setattr(hikaye._ortak, "film_yolu", lambda _f: film)
    hikaye.k_plan_taslagi(argparse.Namespace(film="f", yaz=False, json=True))
    out = json.loads(capsys.readouterr().out)
    assert any("doldur" in u.lower() for u in out["uyarilar"])
