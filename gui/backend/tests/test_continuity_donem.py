"""`donem` (filmin donem/dunya anahtari) continuity.json'a GUI uzerinden yazilir ve geri okunur; diger alanlar bozulmaz."""
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.tests.film_root import NEW_FILM

client = TestClient(app)
DONEM = "1670 Ottoman Istanbul, period-accurate costumes, architecture and objects, no modern elements"


def test_donem_kaydedilir_ve_geri_okunur():
    url = f"/api/projects/{NEW_FILM}/continuity"
    cont = client.get(url).json()["continuity"]
    r = client.put(url, json={"continuity": {**cont, "donem": DONEM}})
    assert r.status_code == 200, r.text
    geri = client.get(url).json()["continuity"]
    assert geri["donem"] == DONEM
    assert geri.get("characters") == cont.get("characters")


def test_donem_bos_birakilirsa_alan_korunur_bos_yazilir():
    url = f"/api/projects/{NEW_FILM}/continuity"
    cont = client.get(url).json()["continuity"]
    client.put(url, json={"continuity": {**cont, "donem": ""}})
    assert client.get(url).json()["continuity"].get("donem", "") == ""
