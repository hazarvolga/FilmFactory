"""F26: plan listesi girdisinde STATE.md yanlis 'hikaye zinciri atlandi' uyarisi ve 'Mimari' yonlendirmesi vermez."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import durum  # noqa: E402

ANLATIM = "AMAT\n\n1. sc01_sh01 · Galata: Dolunay altinda kule.\n2. sc01_sh02 · Marangoz: Islak sokakta yuruyus.\n"
SHOT = {"id": "sc01_sh01", "scene": 1, "purpose": "01. Galata", "action": "Dolunay altinda kule.", "kaynak": "plan_listesi"}


def _film(tmp_path, *, keyframe=False):
    film = tmp_path / "film"
    for d in ("00_brief", "02_senaryo", "03_previz"):
        (film / d).mkdir(parents=True)
    (film / "00_brief" / "anlatim.md").write_text(ANLATIM, encoding="utf-8")
    (film / "02_senaryo" / "hikaye.json").write_text(json.dumps({"anlatim_tur": {"tur": "plan_listesi", "otomatik": True}}), encoding="utf-8")
    (film / "02_senaryo" / "senaryo.json").write_text(json.dumps({"sahneler": [{"id": "s01", "planlar": ["sc01_sh01"]}]}), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [SHOT]}), encoding="utf-8")
    if keyframe:
        (film / "03_previz" / "keyframes").mkdir()
        (film / "03_previz" / "keyframes" / "a.png").write_bytes(b"x")
    return film


def test_plan_listesinden_gelen_planlar_icin_zincir_atlandi_uyarisi_yok(tmp_path):
    _, _, lisans = durum.tara(_film(tmp_path))
    assert lisans["hikaye"] == ""


def test_senaryo_onaysizken_keyframe_uretildiyse_uyari_surer(tmp_path):
    _, _, lisans = durum.tara(_film(tmp_path, keyframe=True))
    assert "hikaye zinciri atlandi" in lisans["hikaye"]


def test_hikaye_zinciri_varsa_mimari_bible_beklemez(tmp_path):
    asamalar, _, _ = durum.tara(_film(tmp_path))
    mimari = next(a for a in asamalar if a[0] == "1 Mimari")
    assert mimari[1] is True and "hikaye" in mimari[2]
