"""PUT story/senaryo: siralama, yeniden numaralama ve ekranda gorunmeyen alanlarin korunmasi.

Gecici film koku (film_root) kullanilir; gercek film verisine dokunulmaz.
"""
import json

import pytest
from fastapi.testclient import TestClient

from gui.backend import guards
from gui.backend.app import app
from gui.backend.tests.film_root import LEGACY_FILM, ROOT

client = TestClient(app)
URL = f"/api/projects/{LEGACY_FILM}/story/senaryo"
SENARYO = ROOT / LEGACY_FILM / "02_senaryo" / "senaryo.json"
ARA_DOSYALAR = ("senaryo.json", "senaryo.json.bak", "hikaye.json")

REPLIK = [{"karakter": "Kaptan", "metin": "Demir al."}]
SES = {"ortam": "dalga sesi", "muzik": "gerilim", "efekt": "zincir"}


DETAY = {"ozet_uzun": "Uzun ozet", "notlar": ["a", "b"]}


def _sahne(id_, baslik, **ekstra):
    return {"id": id_, "baslik": baslik, "ozet": f"{baslik} ozeti", **ekstra}


@pytest.fixture(autouse=True)
def temiz(monkeypatch):
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)

    # Ortak fikstur filmin onceki ara dosyalari testten sonra aynen geri konur (sira bagimliligi yok).
    onceki = {n: (SENARYO.parent / n).read_bytes() for n in ARA_DOSYALAR if (SENARYO.parent / n).exists()}
    cont = SENARYO.parents[1] / "continuity.json"
    cont_onceki = cont.read_bytes() if cont.exists() else None

    def sil():
        for n in ARA_DOSYALAR:
            (SENARYO.parent / n).unlink(missing_ok=True)

    sil()
    yield
    sil()
    for n, veri in onceki.items():
        (SENARYO.parent / n).write_bytes(veri)
    if cont_onceki is None:
        cont.unlink(missing_ok=True)
    else:
        cont.write_bytes(cont_onceki)


def _karakter_kaydet(ad):
    cont = SENARYO.parents[1] / "continuity.json"
    veri = json.loads(cont.read_text(encoding="utf-8")) if cont.exists() else {}
    veri.setdefault("characters", {})[ad] = {"look": "test karakteri"}
    cont.write_text(json.dumps(veri, ensure_ascii=False), encoding="utf-8")


def test_put_siralamayi_ve_gorunmeyen_alanlari_korur_no_yeniden_numaralanir():
    _karakter_kaydet("Kaptan")
    s1 = _sahne("s1", "Bir", no=7)
    s2 = _sahne("s2", "Iki", no=9, replik=REPLIK, ses=SES, planlar=["p1"],
                detay=DETAY, karakterler=["Kaptan", "Hayalet"])
    s3 = _sahne("s3", "Uc", no=1)

    r = client.put(URL, json={"sahneler": [s3, s1, s2]})
    assert r.status_code == 200

    kayitli = json.loads(SENARYO.read_text(encoding="utf-8"))["sahneler"]
    assert [s["id"] for s in kayitli] == ["s3", "s1", "s2"]
    assert [s["no"] for s in kayitli] == [1, 2, 3]
    iki = next(s for s in kayitli if s["id"] == "s2")
    assert iki["replik"] == REPLIK
    assert iki["ses"] == SES
    assert iki["planlar"] == ["p1"]
    assert iki["detay"] == DETAY
    # karakterler "kayitliysa korunur": kayitsiz ad yeni_oneriler'e gecer.
    assert iki["karakterler"] == ["Kaptan"]
    assert {"tur": "karakter", "ad": "Hayalet"}.items() <= next(
        y for y in iki["yeni_oneriler"] if y["ad"] == "Hayalet").items()
    for diger in kayitli:
        if diger["id"] != "s2":
            assert diger.get("replik") != REPLIK
            assert diger.get("ses") != SES
            assert diger.get("planlar") != ["p1"]
    assert [s["id"] for s in r.json()["sahneler"]] == ["s3", "s1", "s2"]


def test_put_bos_liste_reddedilir():
    r = client.put(URL, json={"sahneler": []})
    assert 400 <= r.status_code < 500
    assert not SENARYO.exists()
