"""Regression tests for Hat C (Kalyon live forensic fixes) in oto.py."""
import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import oto  # noqa: E402


def _make_kalyon_like_film(tmp_path: Path) -> Path:
    film = tmp_path / "kalyon_forensic"
    (film / "00_brief").mkdir(parents=True)
    (film / "02_senaryo").mkdir(parents=True)
    (film / "03_previz" / "keyframes").mkdir(parents=True)
    (film / "00_brief" / "brief.md").write_text(
        "- Amac: kalyon\n- Sure: 10s\n- Platform: YouTube\n- Gosterim bolgesi: TR\n- GPU butcesi: 1h\n",
        encoding="utf-8",
    )
    (film / "00_brief" / "anlatim.md").write_text("Firtinali denizde 17. yuzyil kalyonu.", encoding="utf-8")
    (film / "continuity.json").write_text(
        json.dumps({"characters": {}, "locations": {}, "objects": {}, "time_of_day": {}}),
        encoding="utf-8",
    )
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({
            "film": "kalyon_forensic",
            "fps": 24,
            "aspect": "16:9",
            "shots": [
                {
                    "id": "sc01_sh01",
                    "engine": "h3",
                    "purpose": "Kalyon firtinada",
                    "notes_tr": "Kalyon dalgalari yarar.",
                    "niyet": {"soz": "Kalyon", "baslangic": "Galleon at sea"},
                }
            ],
        }),
        encoding="utf-8",
    )
    return film


def test_oto_detects_and_binds_existing_disk_keyframe_without_overwriting(tmp_path):
    film = _make_kalyon_like_film(tmp_path)
    user_kf = film / "03_previz" / "keyframes" / "sc01_sh01__taslak__s646875.png"
    user_kf.write_bytes(b"\x89PNG\r\n\x1a\n")

    # durum_hesapla must recognize existing disk PNG even before shotlist.json has "keyframe"
    rapor = oto.durum_hesapla(film)
    kf_step = next(a for a in rapor["adimlar"] if a["id"] == "keyframes")
    assert kf_step["durum"] == "tamam"

    # _keyframes_yurut must bind the existing disk PNG and NEVER call `gorsel kare`
    calls = []

    def fail_if_called(komut, args):
        calls.append((komut, args))
        raise AssertionError(f"Should not regenerate existing user keyframe: {komut} {args}")

    uyarilar = []
    oto._keyframes_yurut(film, fail_if_called, [], uyarilar)
    assert calls == []
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    assert sl["shots"][0]["keyframe"] == "03_previz/keyframes/sc01_sh01__taslak__s646875.png"
    assert sl["shots"][0]["keyframe_kaynak"] == "yonetmen"
