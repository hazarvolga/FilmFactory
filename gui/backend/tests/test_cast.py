"""Kadro (karakter/mekan) rotalari: model ve gorsel uretimi calismaz; runner ve ceviri taklit edilir."""
import json

import pytest
from fastapi.testclient import TestClient

from gui.backend import cast_ai, guards
from gui.backend.app import app
from gui.backend.routes import cast, cast_gate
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
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
    monkeypatch.setattr(cast, "unload_model", lambda: None)
    monkeypatch.setattr(cast, "_unload_image_model", lambda flux=False: None)
    monkeypatch.setattr(cast_gate, "unload_mlx_and_wait", lambda: {"unloaded": [], "count": 0})
    monkeypatch.setattr(cast_gate, "collect_telemetry", _bol_ram)
    yield
    if onceki is None:
        CONT.unlink(missing_ok=True)
    else:
        CONT.write_text(onceki, encoding="utf-8")


async def _bol_ram():
    return {"ram": {"available_gb": 30.0, "mlx_serve_rss_gb": 0.0}, "gpu": {"busy": False}}


def _onkontrol(group, card, govde):
    """Faz E4: once dry-run; donen `en` ve `confirm_token` ile gercek govde."""
    r = client.post(f"{BASE}/{group}/{card}/preview", json={**govde, "dry_run": True})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["dry_run"] is True and d["confirm_token"]
    return {**govde, "en": d["en"], "confirm_token": d["confirm_token"]}


def _runner(monkeypatch, yazilacak=None):
    cagrilar = []

    async def sahte(sub, args, timeout=120.0, **_kw):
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
    govde = _onkontrol("characters", "kaptan", {"tr": "yipranmis yasli kaptan", "aday": 2, "negatif": "castle"})
    assert govde["en"] == "weathered old captain" and cagrilar == []
    r = client.post(f"{BASE}/characters/kaptan/preview", json=govde)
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
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: "sd-cli (PID 123)")
    assert client.post(f"{BASE}/characters/kaptan/preview", json={"tr": "x"}).status_code == 409
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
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


# --- nesneler, storyboard'dan al, gercek foto, planlar ---
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32


def _shotlist(shots):
    path = FILM / "03_previz" / "shotlist.json"
    onceki = path.read_text(encoding="utf-8")
    sl = json.loads(onceki)
    path.write_text(json.dumps({**sl, "shots": shots}), encoding="utf-8")
    return path, onceki


def test_get_cast_has_objects_and_candidate_kinds():
    CONT.write_text(json.dumps({"objects": {"gemi": {"description": "a galleon", "tr": "kalyon"}}}), encoding="utf-8")
    kl = FILM / "01_bible" / "referans" / "nesne"
    kl.mkdir(parents=True, exist_ok=True)
    (kl / "gemi__gorunum__s42.png").write_bytes(PNG)
    (kl / "gemi__foto__1.jpg").write_bytes(b"\xff\xd8\xffjpeg")
    (kl / "gemi__kare__sc01_sh03.png").write_bytes(PNG)
    o = client.get(BASE).json()["objects"][0]
    assert o["id"] == "gemi" and o["tr"] == "kalyon"
    assert {c["kind"] for c in o["candidates"]} == {"aday", "foto", "storyboard"}


def test_keyframes_linked_first_and_adopt_copies_without_touching_the_original():
    CONT.write_text(json.dumps({"locations": {"oda": "a room"}}), encoding="utf-8")
    kf = FILM / "03_previz" / "keyframes"
    kf.mkdir(parents=True, exist_ok=True)
    (kf / "a.png").write_bytes(PNG)
    (kf / "b.png").write_bytes(PNG)
    path, onceki = _shotlist([{"id": "s1", "location": "oda", "keyframe": "03_previz/keyframes/a.png", "purpose": "A"},
                              {"id": "s2", "location": "baska", "keyframe": "03_previz/keyframes/b.png", "purpose": "B"}])
    try:
        r = client.get(f"{BASE}/locations/oda/keyframes").json()
        assert [k["shot"] for k in r["linked"]] == ["s1"] and [k["shot"] for k in r["others"]] == ["s2"]
        ok = client.post(f"{BASE}/locations/oda/adopt", json={"rel_path": "03_previz/keyframes/a.png"})
        assert ok.status_code == 200 and any(c["kind"] == "storyboard" for c in ok.json()["candidates"])
        assert (kf / "a.png").read_bytes() == PNG
        for kotu in ("continuity.json", "../../etc/passwd", "03_previz/shotlist.json"):
            assert client.post(f"{BASE}/locations/oda/adopt", json={"rel_path": kotu}).status_code == 422
    finally:
        path.write_text(onceki, encoding="utf-8")


def test_upload_accepts_real_images_only():
    CONT.write_text(json.dumps({"locations": {"galata": "a tower"}}), encoding="utf-8")
    r = client.post(f"{BASE}/locations/galata/upload", content=PNG, headers={"content-type": "image/png"})
    assert r.status_code == 200 and any(c["kind"] == "foto" and c["name"].endswith(".png") for c in r.json()["candidates"])
    assert client.post(f"{BASE}/locations/galata/upload", content=b"MZ not an image").status_code == 422
    assert client.post(f"{BASE}/locations/galata/upload", content=b"").status_code == 422


def test_from_photo_uses_foto_mode_and_the_saved_description(monkeypatch):
    CONT.write_text(json.dumps({"locations": {"galata": {"description": "Galata Tower at night, 1670"}}}), encoding="utf-8")
    kl = FILM / "01_bible" / "referans" / "mekan"
    kl.mkdir(parents=True, exist_ok=True)
    (kl / "galata__foto__1.png").write_bytes(PNG)
    cagrilar = _runner(monkeypatch)
    r = client.post(f"{BASE}/locations/galata/from-photo", json={"dosya": "01_bible/referans/mekan/galata__foto__1.png"})
    assert r.status_code == 200
    args = cagrilar[0][1]
    assert args[0] == "revize" and "--foto" in args and "Galata Tower at night, 1670" in args
    CONT.write_text(json.dumps({"locations": {"galata": ""}}), encoding="utf-8")
    assert client.post(f"{BASE}/locations/galata/from-photo", json={"dosya": "01_bible/referans/mekan/galata__foto__1.png"}).status_code == 422


def test_object_plans_set_and_clear_props():
    CONT.write_text(json.dumps({"objects": {"gemi": "a galleon"}}), encoding="utf-8")
    path, onceki = _shotlist([{"id": "s1"}, {"id": "s2", "props": ["gemi", "baska"]}])
    try:
        assert client.put(f"{BASE}/objects/gemi/plans", json={"shots": ["s1"]}).status_code == 200
        shots = {s["id"]: s for s in json.loads(path.read_text(encoding="utf-8"))["shots"]}
        assert shots["s1"]["props"] == ["gemi"] and shots["s2"]["props"] == ["baska"]
        assert [x["linked"] for x in client.get(f"{BASE}/objects/gemi/plans").json()["shots"]] == [True, False]
        assert client.put(f"{BASE}/objects/gemi/plans", json={"shots": ["yok"]}).status_code == 404
    finally:
        path.write_text(onceki, encoding="utf-8")


def test_time_of_day_has_previews_and_uses_the_saat_flag(monkeypatch):
    CONT.write_text(json.dumps({"time_of_day": {"gece": {"description": "cold moonlight", "tr": "soguk ay isigi"}}}), encoding="utf-8")
    cagrilar = _runner(monkeypatch, ["01_bible/referans/isik/gece__isik__s42.png"])
    r = client.post(f"{BASE}/time_of_day/gece/preview", json=_onkontrol("time_of_day", "gece", {"en": "cold moonlight", "aday": 1}))
    assert r.status_code == 200 and cagrilar[0][1][0] == "isik" and "--tarif" in cagrilar[0][1]
    got = client.get(BASE).json()
    assert got["time_of_day"][0]["candidates"][0]["name"] == "gece__isik__s42.png"
    assert client.post(f"{BASE}/time_of_day/gece/lock", json={"dosya": "01_bible/referans/isik/gece__isik__s42.png"}).status_code == 200
    assert cagrilar[-1][1][:3][0] == "onayla" and "--saat" in cagrilar[-1][1]


def test_get_cast_exposes_cutout_url_when_cutout_exists():
    CONT.write_text(
        json.dumps({
            "characters": {"kaptan": {"description": "old captain", "tr": "yasli kaptan"}},
            "objects": {"gemi": {"description": "a galleon", "tr": "kalyon"}},
            "locations": {"oda": "a small room"},
        }),
        encoding="utf-8",
    )
    char_cut = FILM / "01_bible" / "referans" / "karakter" / "kaptan.cutout.png"
    obj_cut = FILM / "01_bible" / "referans" / "nesne" / "gemi.cutout.png"
    loc_cut = FILM / "01_bible" / "referans" / "mekan" / "oda.cutout.png"
    char_cut.parent.mkdir(parents=True, exist_ok=True)
    obj_cut.parent.mkdir(parents=True, exist_ok=True)
    char_cut.write_bytes(PNG)
    obj_cut.write_bytes(PNG)
    loc_cut.unlink(missing_ok=True)
    try:
        data = client.get(BASE).json()
        kaptan = data["characters"][0]
        gemi = data["objects"][0]
        oda = data["locations"][0]
        assert kaptan["cutout_url"] == f"/api/media/{LEGACY_FILM}/01_bible/referans/karakter/kaptan.cutout.png"
        assert gemi["cutout_url"] == f"/api/media/{LEGACY_FILM}/01_bible/referans/nesne/gemi.cutout.png"
        assert oda["cutout_url"] is None
        media_resp = client.get(gemi["cutout_url"])
        assert media_resp.status_code == 200 and media_resp.content == PNG
    finally:
        char_cut.unlink(missing_ok=True)
        obj_cut.unlink(missing_ok=True)


def test_object_glb_accepts_any_locked_2d_ref_and_passes_gorsel(monkeypatch):
    from types import SimpleNamespace

    ref_rel = "01_bible/referans/karakter/kaptan__kart__s42.png"
    ref_path = FILM / ref_rel
    ref_path.parent.mkdir(parents=True, exist_ok=True)
    ref_path.write_bytes(PNG)

    captured: list[tuple[str, list[str]]] = []

    async def fake_start_job(sub, argv, **_kw):
        captured.append((sub, list(argv)))
        return SimpleNamespace(job_id="glb-test-1", status="running")

    monkeypatch.setattr(cast.runner, "start_job", fake_start_job)

    r = client.post(
        f"{BASE}/object-glb",
        json={"name": "kaptan", "group": "characters", "image_rel_path": ref_rel},
    )
    assert r.status_code == 200 and r.json()["job_id"] == "glb-test-1"
    assert len(captured) == 1
    sub, argv = captured[0]
    assert sub == "gorsel"
    assert argv[0] == "glb"
    assert "--nesne" in argv and argv[argv.index("--nesne") + 1] == "kaptan"
    assert "--grup" in argv and argv[argv.index("--grup") + 1] == "karakter"
    assert "--gorsel" in argv and argv[argv.index("--gorsel") + 1] == str(ref_path.resolve())


@pytest.mark.parametrize(("group", "card", "folder"), [
    ("characters", "kaptan", "karakter"),
    ("locations", "oda", "mekan"),
    ("objects", "fener", "nesne"),
    ("time_of_day", "sabah", "isik"),
])
def test_flux_preview_and_explicit_reference_save(monkeypatch, group, card, folder):
    original = json.loads(CONT.read_bytes())
    original.setdefault(group, {})[card] = {"description": "Reference description", "ref": "existing.png"}
    CONT.write_text(json.dumps(original), encoding="utf-8")
    before = CONT.read_bytes()
    path = f"01_bible/referans/{folder}/{card}__test__s98765.png"
    calls = _runner(monkeypatch, [path])
    govde = _onkontrol(group, card, {"en": "Reference description", "flux": True, "aday": 1})
    preview = client.post(f"{BASE}/{group}/{card}/preview", json=govde)
    assert preview.status_code == 200
    assert "--flux" in calls[0][1]
    assert any(item["rel_path"] == path for item in preview.json()["candidates"])
    assert CONT.read_bytes() == before

    continuity_url = f"/api/projects/{LEGACY_FILM}/continuity"
    update = {"group": group, "card": card, "path": path}
    invalid = client.put(continuity_url, json={"continuity": original, "references": [update, {**update, "path": "continuity.json"}]})
    assert invalid.status_code == 422
    assert CONT.read_bytes() == before

    saved = client.put(continuity_url, json={"continuity": original, "references": [update]})
    assert saved.status_code == 200
    assert json.loads(CONT.read_bytes())[group][card]["ref"] == path


# ---------------------------------------------------------------- E4: kadro onizleme kapisi
def _sayac(monkeypatch):
    sayac = {"run": 0, "job": 0}

    async def run(*_a, **_k):
        sayac["run"] += 1
        return 0, "ok", ""

    async def job(*_a, **_k):
        sayac["job"] += 1
        raise AssertionError("is baslamamali")

    monkeypatch.setattr(cast.runner, "run_capture", run)
    monkeypatch.setattr(cast.runner, "start_job", job)
    return sayac


def test_preview_dry_run_belirtec_verir_is_baslatmaz(monkeypatch):
    sayac = _sayac(monkeypatch)
    monkeypatch.setattr(cast, "translate", lambda tr, mode, kind: "old captain in rain")
    for async_job in (False, True):
        r = client.post(f"{BASE}/characters/kaptan/preview",
                        json={"tr": "yagmurda kaptan", "aday": 2, "flux": True, "dry_run": True, "async_job": async_job})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["confirm_token"] and d["en"] == "old captain in rain"
        assert d["argv_ozeti"]["aday"] == 2 and d["argv_ozeti"]["flux"] is True
        assert d["estimate"] and d["ram_preflight"]["available_gb"] == 30.0
    assert sayac == {"run": 0, "job": 0}


@pytest.mark.parametrize("async_job", [False, True])
def test_preview_belirtecsiz_409_ya_da_422(monkeypatch, async_job):
    sayac = _sayac(monkeypatch)
    cevrildi = []
    monkeypatch.setattr(cast, "translate", lambda *a, **k: cevrildi.append(1) or "x")
    # en yok: on kontrol yapilmamis (422), ceviri de GPU da yok
    r = client.post(f"{BASE}/characters/kaptan/preview", json={"tr": "kaptan", "async_job": async_job})
    assert r.status_code == 422 and "Önce ön kontrol yapın." in r.text
    # en var ama belirtec yok: belirtec deposu 428 doner (cast_sheet ile ayni sozlesme)
    r = client.post(f"{BASE}/characters/kaptan/preview", json={"en": "captain", "async_job": async_job})
    assert r.status_code == 428
    assert sayac == {"run": 0, "job": 0} and cevrildi == []


def test_preview_belirtecle_calisir_ve_belirtec_harcanir(monkeypatch):
    cagrilar = _runner(monkeypatch)
    govde = _onkontrol("characters", "kaptan", {"en": "old captain", "aday": 1})
    assert client.post(f"{BASE}/characters/kaptan/preview", json=govde).status_code == 200
    assert len(cagrilar) == 1
    ikinci = client.post(f"{BASE}/characters/kaptan/preview", json=govde)
    assert ikinci.status_code == 428 and len(cagrilar) == 1


def test_preview_argv_degisirse_belirtec_gecmez(monkeypatch):
    cagrilar = _runner(monkeypatch)
    govde = _onkontrol("characters", "kaptan", {"en": "old captain", "aday": 1, "negatif": "castle"})
    r = client.post(f"{BASE}/characters/kaptan/preview", json={**govde, "negatif": "ship"})
    assert r.status_code == 428 and cagrilar == []


def test_preview_ram_yetersizse_baslamaz(monkeypatch):
    from fastapi import HTTPException

    cagrilar = _runner(monkeypatch)
    govde = _onkontrol("characters", "kaptan", {"en": "old captain", "aday": 1})

    def yetersiz(_telemetry, *, h3=True):
        raise HTTPException(status_code=409, detail="RAM yetersiz")

    monkeypatch.setattr(cast_gate, "check_ram_preflight", yetersiz)
    r = client.post(f"{BASE}/characters/kaptan/preview", json=govde)
    assert r.status_code == 409 and cagrilar == []
    monkeypatch.setattr(cast_gate, "check_ram_preflight", lambda _t, *, h3=True: None)
    # belirtec harcanmadi: ayni belirtecle yeniden denenebilir
    assert client.post(f"{BASE}/characters/kaptan/preview", json=govde).status_code == 200
    assert len(cagrilar) == 1


def test_preview_mlx_bosaltma_isten_once(monkeypatch):
    olaylar = []

    async def run(sub, args, timeout=120.0, **_k):
        olaylar.append("gorsel")
        return 0, "ok", ""

    monkeypatch.setattr(cast.runner, "run_capture", run)
    monkeypatch.setattr(cast_gate, "unload_mlx_and_wait", lambda: olaylar.append("bosalt") or {})
    govde = _onkontrol("characters", "kaptan", {"en": "old captain", "aday": 1})
    assert olaylar == []
    assert client.post(f"{BASE}/characters/kaptan/preview", json=govde).status_code == 200
    assert olaylar == ["bosalt", "gorsel"]


def test_preview_istek_alanlari_sinirli():
    r = client.post(f"{BASE}/characters/kaptan/preview", json={"en": "x", "confirm_token": "t" * 65})
    assert r.status_code == 422
