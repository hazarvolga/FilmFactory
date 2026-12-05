"""H6: Plan taslagi / plan listesi yazildiktan sonra STATE.md mevcut durum yazicisiyla yenilenir."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _senaryo  # noqa: E402
import hikaye  # noqa: E402

ESKI_STATE = """# STATE: Kayboluş

## Otomatik durum

<!-- otomatik:baslangic -->
_Otomatik durum (2026-12-05 20:20, durum.py)_

| Asama | Durum | Kanit |
|---|---|---|
| 4 Previz | SIRADAKI | 1 plan, 0 keyframe, 0 tahta sayfasi |
<!-- otomatik:bitis -->

## Yönetmen notları

- Özel yönetmen notu korunmalı.
"""

SABLON_SHOT = {
    "id": "sc01_sh01", "scene": 1, "priority": "HERO", "engine": "h3",
    "size": "Extreme wide shot", "angle": "high angle", "move": "slow aerial orbit to the right",
    "duration_s": 6, "purpose": "establish the place and the scale",
    "characters": [], "location": "", "time": "", "action": "", "start_state": "",
    "keyframe": None, "niyet": None,
}


def _film_hazirla(tmp_path, sahne_sayisi=8):
    film = tmp_path / "kaybolus_test"
    (film / "00_brief").mkdir(parents=True)
    (film / "02_senaryo").mkdir(parents=True)
    (film / "03_previz").mkdir(parents=True)
    (film / "00_brief" / "brief.md").write_text(
        "# Brief: Kayboluş\n\n- Tür: Kısa film\n- Amaç: Kaybolan köpeğin sahibini bulmak.\n"
        "- Süre hedefi: 1 dk\n- Platform ve en-boy oranı: YouTube 16:9\n- Gösterim bölgesi: TR\n"
        "- Ton / duygu: Umutlu ve duygusal.\n",
        encoding="utf-8",
    )
    (film / "00_brief" / "anlatim.md").write_text("Küçük köpek sokakta hayvansever bir çiftin arabasıyla karşılaşır.", encoding="utf-8")
    (film / "02_senaryo" / "sinopsis.md").write_text("Kaybolan köpek sokakta çiftle karşılaşır.", encoding="utf-8")
    (film / "continuity.json").write_text(json.dumps({
        "characters": {"small_dog": {"description": "small brown stray dog", "tur": "hayvan"}},
        "locations": {"street": {"description": "sunny city street"}},
        "time_of_day": {"daytime": {"description": "bright morning sun"}},
        "objects": {},
    }), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({"film": "kaybolus_test", "fps": 24, "territory": ["TR"], "h3_lisans_kabul": True, "shots": [SABLON_SHOT]}),
        encoding="utf-8",
    )
    (film / "STATE.md").write_text(ESKI_STATE, encoding="utf-8")
    sahneler = [
        {
            "id": f"s{i:02d}", "no": i, "baslik": f"Sahne {i}", "ozet": f"Ozet {i}",
            "mekan": "street", "saat": "daytime", "karakterler": ["small_dog"], "nesneler": [],
            "olay": f"Sahne {i} olayi.", "replik": [], "ses": {"ortam": "sehir", "muzik": "", "efekt": ""},
            "sure_sn": 7.5, "planlar": [], "detay": True, "yeni_oneriler": [],
        }
        for i in range(1, sahne_sayisi + 1)
    ]
    _senaryo.kaydet(film, {"sahneler": sahneler})
    hikaye._yaz_durum(film, "Kaybolan köpek sokakta çiftle karşılaşır.", "onayli",
                      onay={"not": "ok", "zaman": "2026-12-05T00:00:00", "kaynak": "yonetmen"})
    hikaye._senaryo_durum_yaz(film, "onayli", ust=hikaye.ozet("Kaybolan köpek sokakta çiftle karşılaşır."),
                              onay={"not": "ok", "zaman": "2026-12-05T00:00:00", "kaynak": "yonetmen"})
    return film


def test_plan_taslagi_yaz_sonrasi_state_md_yenilenir_ve_elle_not_korunur(tmp_path, monkeypatch):
    film = _film_hazirla(tmp_path, sahne_sayisi=8)
    monkeypatch.setattr(hikaye._ortak, "film_yolu", lambda _f: film)

    # Kuru calistirma (yaz=False) STATE.md'ye dokunmaz
    hikaye.k_plan_taslagi(argparse.Namespace(film="f", yaz=False, json=False))
    assert "1 plan, 0 keyframe" in (film / "STATE.md").read_text(encoding="utf-8")

    # yaz=True sonrasi STATE.md 8 plan olarak yenilenir ve yonetmen notu korunur
    hikaye.k_plan_taslagi(argparse.Namespace(film="f", yaz=True, json=False))
    state = (film / "STATE.md").read_text(encoding="utf-8")
    assert "8 plan, 0 keyframe" in state
    assert "1 plan, 0 keyframe" not in state
    assert "Özel yönetmen notu korunmalı." in state
    assert "senaryo onayli (8/8 sahne)" in state


def test_plan_ice_aktar_yaz_sonrasi_state_md_yenilenir(tmp_path, monkeypatch):
    film = tmp_path / "plan_listesi_film"
    (film / "00_brief").mkdir(parents=True)
    (film / "02_senaryo").mkdir(parents=True)
    (film / "03_previz").mkdir(parents=True)
    (film / "00_brief" / "anlatim.md").write_text(
        "1. sc01_sh01 · Giris (4 sn): Kopek sokakta yurur.\n"
        "2. sc02_sh01 · Karsilasma (5 sn): Ciftin arabasi durur.\n"
        "3. sc03_sh01 · Paylasim (4 sn): Telefonla foto cekilir.\n",
        encoding="utf-8",
    )
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [SABLON_SHOT]}), encoding="utf-8")
    (film / "STATE.md").write_text(ESKI_STATE, encoding="utf-8")
    monkeypatch.setattr(hikaye._ortak, "film_yolu", lambda _f: film)

    # dry-run STATE.md'yi degistirmez
    hikaye.k_plan_ice_aktar(argparse.Namespace(film="f", yaz=False, yeniden=False, json=False))
    assert "1 plan, 0 keyframe" in (film / "STATE.md").read_text(encoding="utf-8")

    # yaz=True sonrasi 3 plan olarak yenilenir
    hikaye.k_plan_ice_aktar(argparse.Namespace(film="f", yaz=True, yeniden=False, json=False))
    state = (film / "STATE.md").read_text(encoding="utf-8")
    assert "3 plan, 0 keyframe" in state
    assert "Özel yönetmen notu korunmalı." in state
