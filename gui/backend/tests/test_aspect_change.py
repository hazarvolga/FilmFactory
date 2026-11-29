"""PUT /api/projects/{slug}/aspect: changes a project's aspect ratio only while nothing is produced yet."""
import json
import subprocess
import sys

from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.tests.film_root import NEW_FILM, ROOT, SCRIPTS

client = TestClient(app)
EMPTY_FILM = "bos-oran-film"


def _ensure_empty_film() -> None:
    if not (ROOT / EMPTY_FILM).exists():
        subprocess.run(
            [sys.executable, str(SCRIPTS / "film_baslat.py"), EMPTY_FILM, "--kok", str(ROOT)],
            check=True,
            capture_output=True,
        )


def _shotlist_aspect(slug: str) -> str:
    path = ROOT / slug / "03_previz" / "shotlist.json"
    return json.loads(path.read_text(encoding="utf-8")).get("aspect", "")


def test_empty_project_can_switch_to_21_9():
    _ensure_empty_film()
    r = client.put(f"/api/projects/{EMPTY_FILM}/aspect", json={"aspect": "21:9"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["aspect"] == "21:9"
    assert body["state"]["aspect"] == "21:9"
    assert body["state"]["aspect_specs"]["master_res"] == "3840x1608"
    assert _shotlist_aspect(EMPTY_FILM) == "21:9"


def test_unknown_aspect_is_rejected():
    _ensure_empty_film()
    r = client.put(f"/api/projects/{EMPTY_FILM}/aspect", json={"aspect": "4:3"})
    assert r.status_code == 422


def test_project_with_keyframes_is_rejected_and_untouched():
    before = _shotlist_aspect(NEW_FILM)
    r = client.put(f"/api/projects/{NEW_FILM}/aspect", json={"aspect": "21:9"})
    assert r.status_code == 409
    assert _shotlist_aspect(NEW_FILM) == before
