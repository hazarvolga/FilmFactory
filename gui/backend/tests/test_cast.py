"""Kadro (karakter/mekan) rotalari: model ve gorsel uretimi calismaz; runner ve ceviri taklit edilir."""
import json

import pytest
from fastapi.testclient import TestClient

from gui.backend import cast_ai
from gui.backend.app import app
from gui.backend.routes import cast
from gui.backend.tests.film_root import LEGACY_FILM, ROOT

client = TestClient(app)
BASE = f"/api/projects/{LEGACY_FILM}/cast"
FILM = ROOT / LEGACY_FILM
CONT = FILM / "continuity.json"


@pytest.fixture(autouse=True)
def kadro(monkeypatch):
    onceki = CONT.read_text(encoding="utf-8") if CONT.exists() else None
    CONT.write_text(json.dumps({"characters": {"kaptan": {"description": "old captain", "tr": "yasli kaptan"}},
                                "locations": {"oda": "a small room"}, "time_of_day": {"sabah": "grey dawn"}}), encoding="utf-8")
    monkeypatch.setattr(cast, "_image_job_running", lambda: False)
    monkeypatch.setattr(cast, "unload_model", lambda: None)
    monkeypatch.setattr(cast, "_unload_image_model", lambda: None)
    yield
    if onceki is None:
        CONT.unlink(missing_ok=True)
    else:
        CONT.write_text(onceki, encoding="utf-8")


def _runner(monkeypatch, yazilacak=None):
    cagrilar = []

    async def sahte(sub, args, timeout=120.0):
        cagrilar.append((sub, list(args)))
        for yol in (yazilacak or []):
            (FILM / yol).parent.mkdir(parents=True, exist_ok=True)
            (FILM / yol).write_bytes(b"png")
        return 0, "ok", ""

    monkeypatch.setattr(cast.runner, "run_capture", sahte)
    return cagrilar


def test_get_cast_lists_entries_with_turkish_text_and_candidates():
    kl = FILM / "01_bible" / "referans" / "karakter"
    kl.mkdir(parents=True, exist_ok=True)
    (kl / "kaptan__kart__s42.png").write_bytes(b"png")
    r = client.get(BASE).json()
    kaptan = r["characters"][0]
    assert kaptan["id"] == "kaptan" and kaptan["tr"] == "yasli kaptan" and kaptan["description"] == "old captain"
    assert kaptan["candidates"][0]["name"] == "kaptan__kart__s42.png" and kaptan["ref"] is None
    assert r["locations"][0]["description"] == "a small room" and r["time_of_day"][0]["id"] == "sabah"
    assert r["adaylar"]["characters"]["kaptan"][0]["name"] == "kaptan__kart__s42.png"  # also ids not yet saved


def test_preview_translates_then_generates_candidates(monkeypatch):
    cagrilar = _runner(monkeypatch, ["01_bible/referans/karakter/kaptan__kart__s1042.png"])
    monkeypatch.setattr(cast, "translate", lambda tr, mode, kind: "weathered old captain")
    r = client.post(f"{BASE}/characters/kaptan/preview", json={"tr": "yipranmis yasli kaptan", "aday": 2, "negatif": "castle"})
    assert r.status_code == 200 and r.json()["en"] == "weathered old captain"
    sub, args = cagrilar[0]
    assert sub == "gorsel" and args[0] == "karakter" and "--tarif" in args and "weathered old captain" in args
    assert any(c["name"].startswith("kaptan__kart__") for c in r.json()["candidates"])
    assert args[args.index("--negatif") + 1] == "castle"


def test_revise_passes_translated_note_and_stays_inside_the_ad(monkeypatch):
    kl = FILM / "01_bible" / "referans" / "karakter"
    kl.mkdir(parents=True, exist_ok=True)
    (kl / "kaptan__kart__s42.png").write_bytes(b"png")
    (kl / "baska__kart__s42.png").write_bytes(b"png")
    cagrilar = _runner(monkeypatch)
    monkeypatch.setattr(cast, "translate", lambda tr, mode, kind, gonder=None, context="": "Make the beard shorter")
    ok = client.post(f"{BASE}/characters/kaptan/revise",
                     json={"dosya": "01_bible/referans/karakter/kaptan__kart__s42.png", "not_tr": "sakal kisa olsun"})
    assert ok.status_code == 200 and ok.json()["talimat"] == "Make the beard shorter"
    assert cagrilar[0][1][0] == "revize" and "--talimat" in cagrilar[0][1]
    for kotu in ("01_bible/referans/karakter/baska__kart__s42.png", "../../etc/passwd", "continuity.json"):
        r = client.post(f"{BASE}/characters/kaptan/revise", json={"dosya": kotu, "not_tr": "x"})
        assert r.status_code == 422


def test_lock_runs_onayla_and_unlock_removes_ref(monkeypatch):
    kl = FILM / "01_bible" / "referans" / "karakter"
    kl.mkdir(parents=True, exist_ok=True)
    (kl / "kaptan__kart__s42.png").write_bytes(b"png")
    cagrilar = _runner(monkeypatch)
    r = client.post(f"{BASE}/characters/kaptan/lock", json={"dosya": "01_bible/referans/karakter/kaptan__kart__s42.png"})
    assert r.status_code == 200 and cagrilar[0][1][0] == "onayla"
    data = json.loads(CONT.read_text(encoding="utf-8"))
    data["characters"]["kaptan"]["ref"] = "01_bible/referans/karakter/kaptan__kart__s42.png"
    CONT.write_text(json.dumps(data), encoding="utf-8")
    assert client.post(f"{BASE}/characters/kaptan/unlock").json()["ref"] is None
    assert "ref" not in json.loads(CONT.read_text(encoding="utf-8"))["characters"]["kaptan"]


def test_refuses_while_image_job_runs_and_bad_names(monkeypatch):
    monkeypatch.setattr(cast, "_image_job_running", lambda: True)
    assert client.post(f"{BASE}/characters/kaptan/preview", json={"tr": "x"}).status_code == 409
    monkeypatch.setattr(cast, "_image_job_running", lambda: False)
    assert client.post(f"{BASE}/characters/Kotu Ad/preview", json={"tr": "x"}).status_code in (404, 422)
    assert client.post(f"{BASE}/nope/kaptan/preview", json={"tr": "x"}).status_code == 404


def test_translate_validates_and_reads_model_json():
    def cevap(g):
        return {"choices": [{"message": {"content": json.dumps({"text": "a short beard"})}}]}

    assert cast_ai.translate("kisa sakal", "note2en", "karakter", gonder=cevap) == "a short beard"
    from fastapi import HTTPException
    with pytest.raises(HTTPException):
        cast_ai.translate("  ", "tr2en", "karakter", gonder=cevap)
    with pytest.raises(HTTPException):
        cast_ai.translate("x", "kotu", "karakter", gonder=cevap)
    with pytest.raises(HTTPException):
        cast_ai.translate("x", "tr2en", "karakter", gonder=lambda g: {"choices": [{"message": {"content": "{bozuk"}}]})


def test_note_translation_gets_the_current_description_as_context():
    yakala = {}

    def gonder(g):
        yakala.update(g)
        return {"choices": [{"message": {"content": json.dumps({"text": "Make the aba dark red"})}}]}

    cast_ai.translate("aba koyu kirmizi", "note2en", "karakter", gonder=gonder, context="wet dark wool aba cloak")
    assert "wet dark wool aba cloak" in yakala["messages"][1]["content"]
