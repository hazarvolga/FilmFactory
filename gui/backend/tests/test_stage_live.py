"""F2: stepper statuses are live and read-only; template mix.json is not 'SIRADAKI'."""
import hashlib
import json
import os
from pathlib import Path

from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.tests.film_root import NEW_FILM, ROOT

client = TestClient(app)


def _gui_stage(slug, sid):
    stages = client.get(f"/api/projects/{slug}/state").json()["gui_stages"]
    return next(s for s in stages if s["id"] == sid)


def _snapshot(film):
    out = {}
    for dp, _dn, files in os.walk(film):
        for f in files:
            p = os.path.join(dp, f)
            st = os.stat(p)
            out[p] = (st.st_mtime_ns, hashlib.md5(Path(p).read_bytes()).hexdigest())
    return out


def test_template_mix_json_is_not_siradaki(tmp_path):
    film = ROOT / NEW_FILM
    mix = film / "06_ses" / "mix" / "mix.json"
    original = mix.read_text(encoding="utf-8")
    try:
        assert json.loads(original)["katmanlar"] == []
        assert _gui_stage(NEW_FILM, "ses")["status"] == "bekliyor"
        mix.write_text(json.dumps({"katmanlar": [{"bus": "music", "at": 0}]}), encoding="utf-8")
        assert _gui_stage(NEW_FILM, "ses")["status"] == "SIRADAKI"
    finally:
        mix.write_text(original, encoding="utf-8")


def test_state_get_is_live_and_writes_nothing():
    film = ROOT / NEW_FILM
    state_md = film / "STATE.md"
    stale = state_md.read_text(encoding="utf-8") if state_md.exists() else None
    if stale is not None:
        state_md.write_text(stale.replace("| 0 Brief | tamam |", "| 0 Brief | bekliyor |"), encoding="utf-8")
    before = _snapshot(film)
    body = client.get(f"/api/projects/{NEW_FILM}/state").json()
    assert _snapshot(film) == before
    brief = next(s for s in body["backend_stages"] if s["key"].startswith("0 "))
    assert brief["status"] == "tamam"  # brief.md + territory exist: computed live, not parsed from STATE.md


def test_falls_back_to_state_md_when_live_compute_fails(monkeypatch):
    from gui.backend.readers import _core

    def boom(_film):
        raise RuntimeError("x")
    monkeypatch.setattr(_core, "_live_stages", boom)
    r = client.get(f"/api/projects/{NEW_FILM}/state")
    assert r.status_code == 200 and r.json()["gui_stages"]


def _write_cut_fixture(film):
    rough = film / "05_kurgu" / "rough"
    rough.mkdir(parents=True, exist_ok=True)
    return rough


def test_ses_miks_pilot_mp4_kurguyla_eslesirse_tamam_bayatsa_siradaki(tmp_path):
    import importlib
    import sys

    from gui.backend.config import SINEMA_PY
    sys.path.insert(0, str(SINEMA_PY.parent))
    mk = importlib.import_module("_miks_kaynak")
    film = ROOT / NEW_FILM
    rough_dir = _write_cut_fixture(film)
    edit = film / "05_kurgu" / "edit.json"
    edit_before = edit.read_text(encoding="utf-8") if edit.exists() else None
    rough, miks = rough_dir / "zz_rough_v1.mp4", rough_dir / "zz_rough_v1_14LUFS.mp4"
    try:
        edit.parent.mkdir(parents=True, exist_ok=True)
        edit.write_text(json.dumps({"fps": 24, "klipler": [], "ses": []}), encoding="utf-8")
        rough.write_bytes(b"rough")
        miks.write_bytes(b"loud")
        assert _gui_stage(NEW_FILM, "ses")["status"] != "tamam"                  # imzasiz MP4 tamam sayilmaz
        mk.yaz(rough, film)
        mk.yaz_miks(miks, rough)
        s = _gui_stage(NEW_FILM, "ses")
        assert s["status"] == "tamam" and "kurguyla eslesiyor" in s["meta"]
        edit.write_text(json.dumps({"fps": 24, "klipler": [], "ses": [{"dosya": "06_ses/x.wav", "rol": "music"}]}), encoding="utf-8")
        s = _gui_stage(NEW_FILM, "ses")                                          # kurgu miksten sonra degisti
        assert s["status"] == "SIRADAKI" and "degismis" in s["meta"]
    finally:
        for p in (rough, miks, rough.with_name(rough.name + ".kaynak.json"), miks.with_name(miks.name + ".kaynak.json")):
            p.unlink(missing_ok=True)
        if edit_before is None:
            edit.unlink(missing_ok=True)
        else:
            edit.write_text(edit_before, encoding="utf-8")


def _durumlar(slug):
    return {s["id"]: s for s in client.get(f"/api/projects/{slug}/state").json()["gui_stages"]}


def test_4k_master_adimi_muzik_tamam_diye_tamam_olmaz_yalniz_4k_ve_klip_varsa_olur():
    """Regresyon: GUI 'master' durumu durum.py'nin '7' (Muzik) asamasini okuyordu; muzik bitince 0 4K klip ile 'Tamam' yaziyordu."""
    film = ROOT / NEW_FILM
    edit = film / "05_kurgu" / "edit.json"
    cue = film / "06_ses" / "cue_sheet.json"
    k4 = film / "08_teslim" / "4k" / "zz_a_kilit.mp4"
    mx = film / "06_ses" / "muzik" / "MX_tam.wav"
    eski = {p: (p.read_bytes() if p.exists() else None) for p in (edit, cue, mx)}
    try:
        edit.parent.mkdir(parents=True, exist_ok=True)
        mx.parent.mkdir(parents=True, exist_ok=True)
        mx.write_bytes(b"w")
        edit.write_text(json.dumps({"fps": 24, "klipler": [{"shot": "a", "take": "04_cekim/takes/a.mp4"}], "ses": []}), encoding="utf-8")
        cue.write_text(json.dumps({"cues": [{"id": "1M1", "secili": "06_ses/muzik/x.wav"}]}), encoding="utf-8")
        d = _durumlar(NEW_FILM)
        assert d["besteci"]["status"] == "tamam"                       # muzik tamam...
        assert d["master"]["status"] != "tamam" and d["master"]["meta"].startswith("0 4K klip")   # ...ama master degil
        k4.parent.mkdir(parents=True, exist_ok=True)
        k4.write_bytes(b"4k")
        assert _durumlar(NEW_FILM)["master"]["status"] == "tamam"       # 4K klip + kurgu klibi: gercekten tamam
    finally:
        k4.unlink(missing_ok=True)
        for p, v in eski.items():
            if v is None:
                p.unlink(missing_ok=True)
            else:
                p.write_bytes(v)


def test_lisans_raporu_kurgudan_eskiyse_tamam_sayilmaz():
    film = ROOT / NEW_FILM
    rapor = film / "08_teslim" / "LICENSE_REPORT.md"
    edit = film / "05_kurgu" / "edit.json"
    eski = {p: (p.read_bytes() if p.exists() else None) for p in (rapor, edit)}
    try:
        rapor.parent.mkdir(parents=True, exist_ok=True)
        edit.parent.mkdir(parents=True, exist_ok=True)
        edit.write_text(json.dumps({"fps": 24, "klipler": [], "ses": []}), encoding="utf-8")
        rapor.write_text("rapor", encoding="utf-8")
        os.utime(rapor, (1_800_000_000, 1_800_000_000))
        os.utime(edit, (1_800_000_100, 1_800_000_100))                  # kurgu rapordan SONRA degisti
        s = _durumlar(NEW_FILM)["lisans"]
        assert s["status"] != "tamam" and "eski" in s["meta"].lower()
        os.utime(edit, (1_800_000_000, 1_800_000_000))
        os.utime(rapor, (1_800_000_100, 1_800_000_100))                 # rapor kurgudan sonra
        s = _durumlar(NEW_FILM)["lisans"]
        assert s["status"] == "tamam" and s["meta"] == "Rapor hazir"
    finally:
        for p, v in eski.items():
            if v is None:
                p.unlink(missing_ok=True)
            else:
                p.write_bytes(v)
