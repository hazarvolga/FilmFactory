"""Shot order (drag and drop): only the order changes, a backup is taken, undo restores it."""
import json

from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.tests.film_root import ORDER_FILM, ROOT

client = TestClient(app)
BASE = f"/api/projects/{ORDER_FILM}"
SHOTLIST = ROOT / ORDER_FILM / "03_previz" / "shotlist.json"


def _ids():
    return [s["id"] for s in json.loads(SHOTLIST.read_text(encoding="utf-8"))["shots"]]


def test_reorder_keeps_fields_backs_up_and_undo_restores():
    before = json.loads(SHOTLIST.read_text(encoding="utf-8"))
    original = _ids()
    assert client.get(f"{BASE}/storyboard").json()["undo_available"] is False

    r = client.put(f"{BASE}/shots/order", json={"order": list(reversed(original))})
    assert r.status_code == 200
    assert [s["id"] for s in r.json()["shots"]] == list(reversed(original))
    assert r.json()["undo_available"] is True and r.json()["order_changed_at"]
    after = json.loads(SHOTLIST.read_text(encoding="utf-8"))
    assert {s["id"]: s for s in after["shots"]} == {s["id"]: s for s in before["shots"]}
    assert {k: v for k, v in after.items() if k != "shots"} == {k: v for k, v in before.items() if k != "shots"}
    assert len(list(SHOTLIST.parent.glob("shotlist.json.bak-*"))) == 1

    r = client.post(f"{BASE}/shots/order/undo")
    assert r.status_code == 200 and _ids() == original and r.json()["undo_available"] is False
    assert r.json()["order_changed_at"] is None
    assert client.post(f"{BASE}/shots/order/undo").status_code == 409


def test_order_must_contain_every_shot_exactly_once():
    ids = _ids()
    assert client.put(f"{BASE}/shots/order", json={"order": ids[:1]}).status_code == 422
    assert client.put(f"{BASE}/shots/order", json={"order": [ids[0], ids[0]]}).status_code == 422
    assert client.put(f"{BASE}/shots/order", json={"order": [*ids, "uydurma"]}).status_code == 422
    assert _ids() == ids


def test_same_order_writes_nothing():
    ids = _ids()
    backups = len(list(SHOTLIST.parent.glob("shotlist.json.bak-*")))
    assert client.put(f"{BASE}/shots/order", json={"order": ids}).status_code == 200
    assert len(list(SHOTLIST.parent.glob("shotlist.json.bak-*"))) == backups
