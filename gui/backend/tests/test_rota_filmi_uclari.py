"""B11: look-dna, kurtarma, pickup and kapilar routes (valid, unknown slug, traversal)."""

import json
import shutil

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.tests.film_root import ROOT

client = TestClient(app)
SLUG = "b11-rota-film"
FILM = ROOT / SLUG
UNKNOWN = "b11-yok-film"
TRAVERSAL_SLUGS = ["..", "%2e%2e", "..%2f..%2fetc", "a..b/../c", "Bad.Slug", "a%00b", "-x"]
SHOTLIST = {"shots": [{"id": "sc01_sh01", "action": "a slow walk", "seed": 42, "camera_movement": "slow dolly in"}]}


@pytest.fixture(autouse=True)
def film():
    shutil.rmtree(FILM, ignore_errors=True)
    (FILM / "03_previz").mkdir(parents=True)
    (FILM / "03_previz" / "shotlist.json").write_text(json.dumps(SHOTLIST), encoding="utf-8")
    yield FILM
    shutil.rmtree(FILM, ignore_errors=True)


def _urls(suffix: str, slug: str) -> str:
    return f"/api/projects/{slug}/{suffix}"


# ---------- look-dna
def test_look_dna_get_empty_returns_template() -> None:
    resp = client.get(_urls("look-dna", SLUG))
    assert resp.status_code == 200
    data = resp.json()
    assert data["var"] is False and data["kilitli"] is False
    assert data["sablon"]


def test_look_dna_save_then_get_then_lock() -> None:
    dna = client.get(_urls("look-dna", SLUG)).json()["sablon"]
    saved = client.put(_urls("look-dna", SLUG), json={"dna": dna})
    assert saved.status_code == 200
    assert (FILM / "01_bible" / "look_dna.json").is_file()
    assert client.get(_urls("look-dna", SLUG)).json()["var"] is True

    locked = client.post(_urls("look-dna/lock", SLUG), json={"not_": "yonetmen onayi"})
    assert locked.status_code == 200
    assert locked.json()["kilitli"] is True
    assert locked.json()["dna"]["kilit_notu"] == "yonetmen onayi"

    again = client.put(_urls("look-dna", SLUG), json={"dna": dna})
    assert again.status_code == 409


def test_look_dna_corrupt_file_is_422() -> None:
    (FILM / "01_bible").mkdir()
    (FILM / "01_bible" / "look_dna.json").write_text("{bozuk", encoding="utf-8")
    assert client.get(_urls("look-dna", SLUG)).status_code == 422


# ---------- kurtarma
def test_kurtarma_plan_valid_first_attempt_changes_only_seed() -> None:
    resp = client.post(_urls("kurtarma/plan", SLUG), json={"shot_id": "sc01_sh01", "hata_sinifi": "anatomi", "deneme_no": 1})
    assert resp.status_code == 200
    plan = resp.json()["plan"]
    assert plan["degisen_alan"] == "seed"
    assert plan["limit_asildi"] is False


def test_kurtarma_limit_exceeded_recommends_recovery() -> None:
    resp = client.post(_urls("kurtarma/plan", SLUG), json={"shot_id": "sc01_sh01", "deneme_no": 4})
    assert resp.status_code == 200
    assert resp.json()["plan"]["limit_asildi"] is True


def test_kurtarma_unknown_shot_404_and_bad_input() -> None:
    assert client.post(_urls("kurtarma/plan", SLUG), json={"shot_id": "sc99_sh99"}).status_code == 404
    assert client.post(_urls("kurtarma/plan", SLUG), json={"shot_id": "../x"}).status_code == 400
    assert client.post(_urls("kurtarma/plan", SLUG), json={"shot_id": "sc01_sh01", "deneme_no": 0}).status_code == 422


# ---------- pickup
def _add(**over) -> dict:
    body = {"kaynak_shot": "sc01_sh01", "coverage_turu": "insert", "gerekce": "elin yakin plani"} | over
    return client.post(_urls("pickup", SLUG), json=body)


def test_pickup_add_list_update() -> None:
    assert client.get(_urls("pickup", SLUG)).json()["pickups"] == []
    added = _add()
    assert added.status_code == 200
    pid = added.json()["pickup"]["pickup_id"]
    assert pid == "sc01_sh01_pk01"

    listed = client.get(_urls("pickup", SLUG)).json()
    assert [p["pickup_id"] for p in listed["pickups"]] == [pid]
    assert "planlandi" in listed["gecerli_durumlar"]

    upd = client.put(_urls(f"pickup/{pid}", SLUG), json={"durum": "planlandi"})
    assert upd.status_code == 200 and upd.json()["pickup"]["durum"] == "planlandi"
    assert [p["pickup_id"] for p in client.get(_urls("pickup?durum=acik", SLUG)).json()["pickups"]] == []


def test_pickup_validation_errors() -> None:
    assert _add(coverage_turu="yok").status_code == 422
    assert _add(gerekce=" ").status_code == 422
    assert _add(kaynak_shot="../x").status_code == 422
    assert client.get(_urls("pickup?durum=yok", SLUG)).status_code == 422
    assert client.put(_urls("pickup/yok_pk01", SLUG), json={"durum": "kabul"}).status_code == 404
    pid = _add().json()["pickup"]["pickup_id"]
    assert client.put(_urls(f"pickup/{pid}", SLUG), json={"durum": "yok"}).status_code == 422
    assert client.put(_urls("pickup/a..b", SLUG), json={"durum": "kabul"}).status_code in (400, 404)


# ---------- kapilar
def test_kapilar_report_shape() -> None:
    resp = client.get(_urls("kapilar", SLUG))
    assert resp.status_code == 200
    data = resp.json()
    assert data["durum"] in ("ok", "uyari", "blok")
    for key in ("script_gate", "look_gate", "production_gate", "editorial_gate"):
        assert key in data


# ---------- shared: unknown slug and traversal
@pytest.mark.parametrize("method,suffix,body", [
    ("get", "look-dna", None),
    ("put", "look-dna", {"dna": {}}),
    ("post", "look-dna/lock", {"not_": ""}),
    ("post", "look-dna/unlock", {"neden": "revizyon"}),
    ("post", "kurtarma/plan", {"shot_id": "sc01_sh01"}),
    ("get", "pickup", None),
    ("post", "pickup", {"kaynak_shot": "a", "coverage_turu": "insert", "gerekce": "x"}),
    ("put", "pickup/sc01_sh01_pk01", {"durum": "kabul"}),
    ("get", "kapilar", None),
])
def test_unknown_slug_is_404_and_traversal_is_rejected(method, suffix, body) -> None:
    call = getattr(client, method)
    kwargs = {"json": body} if body is not None else {}
    assert call(_urls(suffix, UNKNOWN), **kwargs).status_code == 404
    for bad in TRAVERSAL_SLUGS:
        resp = call(_urls(suffix, bad), **kwargs)
        # 405: the client normalizes '..' away so the URL never reaches this route (SPA fallback is GET only)
        assert resp.status_code in (400, 403, 404, 405), (bad, resp.status_code)
    assert not (ROOT.parent / "look_dna.json").exists()


def test_invalid_slug_reaching_route_is_400() -> None:
    assert client.get(_urls("look-dna", "Bad.Slug")).status_code == 400
    assert client.get(_urls("kapilar", "-x")).status_code == 400
