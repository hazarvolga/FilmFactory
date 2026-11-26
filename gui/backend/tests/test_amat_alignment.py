"""Legacy 21:9 films (AMAT): sizes, newest-first listings, FLF2V plans without niyet cards. No model runs."""
import json
import os
import sys

from fastapi.testclient import TestClient

from gui.backend import readers
from gui.backend.app import app
from gui.backend.tests.film_root import LEGACY_FILM, ROOT, SCRIPTS

client = TestClient(app)


def _touch(path, mtime, data=b"x"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    os.utime(path, (mtime, mtime))


def test_keyframe_sizes_match_the_skill():
    sys.path.insert(0, str(SCRIPTS))
    import _ortak
    for aspect in ("21:9", "16:9"):
        w, h = _ortak.KARE_BOYUT[aspect]
        assert readers.ASPECT_SPECS[aspect]["keyframe_res"] == f"{w}x{h}"


def test_kurgu_exports_are_newest_first_with_mtime():
    kurgu = ROOT / LEGACY_FILM / "05_kurgu"
    _touch(kurgu / "eski_v1.mp4", 1_700_000_000)
    _touch(kurgu / "yeni_v3.mp4", 1_800_000_000)
    _touch(kurgu / "orta_v2.edl", 1_750_000_000)
    ex = readers.read_edit_overview(LEGACY_FILM)["exports"]
    names = [e["name"] for e in ex]
    assert names.index("yeni_v3.mp4") < names.index("orta_v2.edl") < names.index("eski_v1.mp4")
    assert all("mtime" in e for e in ex)


def test_master_lists_4k_clips_and_masters_newest_first():
    teslim = ROOT / LEGACY_FILM / "08_teslim"
    _touch(teslim / "4k" / "a_kilit.mp4", 1_700_000_000)
    _touch(teslim / "4k" / "b_kilit.mp4", 1_800_000_000)
    _touch(teslim / "masters" / "m_eski.mp4", 1_700_000_000)
    _touch(teslim / "masters" / "m_yeni.mp4", 1_800_000_000)
    m = readers.read_master(LEGACY_FILM)
    assert [c["name"] for c in m["clips_4k"]][:2] == ["b_kilit.mp4", "a_kilit.mp4"]
    names = [x["name"] for x in m["masters"]]
    assert names.index("m_yeni.mp4") < names.index("m_eski.mp4")


def test_flf2v_plan_without_niyet_card_counts_as_two_frame():
    path = ROOT / LEGACY_FILM / "03_previz" / "shotlist.json"
    original = path.read_text(encoding="utf-8")
    try:
        sl = json.loads(original)
        sl["shots"][0]["end_keyframe"] = "03_previz/keyframes/sc01_sh01_end.png"
        path.write_text(json.dumps(sl), encoding="utf-8")
        shots = {s["id"]: s for s in client.get(f"/api/projects/{LEGACY_FILM}/intent").json()["shots"]}
        first, second = sl["shots"][0]["id"], sl["shots"][1]["id"]
        assert shots[first]["two_frame"] is True and shots[second]["two_frame"] is False
    finally:
        path.write_text(original, encoding="utf-8")


def test_end_frame_candidates_include_legacy_end_files():
    from gui.backend.routes import intent as intent_routes
    kf = ROOT / LEGACY_FILM / "03_previz" / "keyframes"
    kf.mkdir(parents=True, exist_ok=True)
    (kf / "pX__kilit__s1__bitis.png").write_bytes(b"x")
    (kf / "pX__kilit__s623_end.png").write_bytes(b"x")
    (kf / "pX__kilit__s623_start.png").write_bytes(b"x")
    got = intent_routes._end_candidates(LEGACY_FILM, "pX")
    assert got == ["03_previz/keyframes/pX__kilit__s1__bitis.png", "03_previz/keyframes/pX__kilit__s623_end.png"]


def test_layer_resolution_follows_the_film_aspect():
    from gui.backend.routes import shoot
    specs = readers.ASPECT_SPECS["21:9"]
    assert shoot._layer_resolution("taslak", specs, "640x384") == "768x320"
    assert shoot._layer_resolution("kilit", specs, "1344x768") == "1344x576"
    assert shoot._layer_resolution("orta", readers.ASPECT_SPECS["16:9"], "x") == "960x544"
    assert shoot._layer_resolution("taslak", {}, "640x384") == "640x384"
