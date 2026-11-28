"""Regression tests for Track 3 `den`/`dem` autopilot `niyet` fallback & auto-approval fixes."""
import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import _kapi  # noqa: E402
import _niyet  # noqa: E402
import oto  # noqa: E402


def _make_chase_film(tmp_path: Path) -> Path:
    film = tmp_path / "den_chase"
    (film / "00_brief").mkdir(parents=True)
    (film / "02_senaryo").mkdir(parents=True)
    (film / "03_previz").mkdir(parents=True)
    (film / "continuity.json").write_text(
        json.dumps({
            "characters": {},
            "locations": {
                "city_boulevard": {"description": "Wide multi-lane urban asphalt boulevard at daylight"}
            },
            "objects": {
                "police_car": {"description": "Black and white police pursuit sedan with flashing roof lightbar"},
                "stolen_car": {"description": "Dark silver getaway coupe speeding through traffic"},
            },
            "time_of_day": {
                "daytime": {"description": "Crisp bright daylight"}
            },
        }),
        encoding="utf-8",
    )
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({
            "film": "den_chase",
            "fps": 24,
            "aspect": "16:9",
            "shots": [
                {
                    "id": "sc01_sh01",
                    "scene": 1,
                    "engine": "h3",
                    "size": "Medium shot",
                    "angle": "eye level",
                    "move": "tracking shot, truck alongside the subject",
                    "purpose": "01. Kovalamaca Basliyor",
                    "notes_tr": "Polis siren sesleriyle hirsizlarin pesine dusuyor.",
                    "start_state": "establish the place and the scale",
                    "audio_tr": "Sehir sokaklari, Polis siren sesleri",
                    "characters": [],
                    "location": "",
                    "time": "",
                    "props": [],
                    "taslak": True,
                },
                {
                    "id": "sc01_sh02",
                    "scene": 2,
                    "engine": "h3",
                    "size": "Close-up",
                    "angle": "low angle",
                    "move": "locked-off static frame",
                    "purpose": "02. Yuksek Risk",
                    "notes_tr": "Hirsizlarin arabasi viraji aliyor.",
                    "characters": [],
                    "location": "",
                    "time": "",
                    "props": [],
                    "taslak": True,
                },
            ],
        }),
        encoding="utf-8",
    )
    (film / "onaylar.json").write_text(
        json.dumps({"hat_surumu": "2.9.0", "onaylar": {}, "atlamalar": []}),
        encoding="utf-8",
    )
    return film


def test_niyet_yurut_deterministic_fallback_and_auto_approval_when_llm_offline(tmp_path):
    film = _make_chase_film(tmp_path)
    calls = []

    def offline_llm_runner(komut, args):
        calls.append((komut, list(args)))
        if komut == "niyet" and args[0] == "yaz":
            return 3, "", "MLX-Serve offline"
        if komut == "onay" and args[0] == "ver" and "--kapi" in args and "niyet" in args:
            sid = args[args.index("--shot") + 1]
            kaynak = args[args.index("--kaynak") + 1]
            kart = _niyet.kart_oku(film, sid)
            onay_p = film / "onaylar.json"
            data = json.loads(onay_p.read_text(encoding="utf-8"))
            data.setdefault("onaylar", {}).setdefault("niyet", {})[sid] = {
                "ozet": _niyet.icerik_ozeti(kart),
                "not": "Otomatik pilot (Durak 1)",
                "kaynak": kaynak,
            }
            onay_p.write_text(json.dumps(data), encoding="utf-8")
            return 0, "ok", ""
        return 0, "", ""

    uyarilar = []
    oto._niyet_yurut(film, offline_llm_runner, [], uyarilar)

    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    for shot in sl["shots"]:
        assert shot.get("niyet"), f"{shot['id']} must not be left without niyet"
        assert _niyet.kart_sorunu(shot["niyet"]) == ""
        assert shot["start_state"].lower() != "establish the place and the scale"
        assert "police pursuit" in shot["start_state"].lower() or "boulevard" in shot["start_state"].lower()
        assert shot["action"].strip() != ""

    # Auto-approval was issued for both shots with --kaynak otomatik
    onay_calls = [a for k, a in calls if k == "onay" and a[0] == "ver" and "niyet" in a]
    assert len(onay_calls) == 2
    assert all(a[a.index("--kaynak") + 1] == "otomatik" for a in onay_calls)

    # _kapi recognizes auto-filled + auto-approved niyet cards as ok (no block)
    assert _kapi.niyet_durumlari(film) == {"sc01_sh01": "ok", "sc01_sh02": "ok"}
    assert _kapi.niyet_sorunu(film) == ""
    assert any("otomatik taslak kart" in u for u in uyarilar)


def test_kapi_still_flags_genuinely_missing_niyet_card(tmp_path):
    film = _make_chase_film(tmp_path)
    durum = _kapi.niyet_durumlari(film)
    assert durum == {"sc01_sh01": "yok", "sc01_sh02": "yok"}
    assert "niyet karti yok" in _kapi.niyet_sorunu(film)
