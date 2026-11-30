"""Senaryodan oner: model cagrisi sahte; film kokunde tmp film kullanilir, gercek Filmler'e dokunulmaz."""
import json

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from gui.backend import brief_draft, guards
from gui.backend.app import app
from gui.backend.routes import projects
from gui.backend.tests.film_root import NEW_FILM, ROOT

client = TestClient(app)
FILM = ROOT / "oneri-film"  # bos, ayri film: baska testlerin yazdigi anlatim/sinopsis karismaz
(FILM / "00_brief").mkdir(parents=True, exist_ok=True)
(FILM / "00_brief" / "brief.md").write_text("# Brief\n\n- Amac: test\n", encoding="utf-8")
SENARYO = FILM / "02_senaryo" / "senaryo.json"
KAYNAK = FILM / "00_brief" / "oneri_kaynak.json"
STORY_FILM = ROOT / NEW_FILM
SAHNELER = {"sahneler": [{"id": "s1", "no": 1, "baslik": "Mutfak", "olay": "Kadin kahve yapar.",
                          "ses": {"ortam": "yagmur", "muzik": "", "efekt": ""}}]}
YANIT = {"kurgu": "murch", "zorunlu": "kahve fincani", "izleyici": "genel izleyici", "ses": "anlatim yok", "muzik": "sakin piyano"}


@pytest.fixture(autouse=True)
def temiz():
    yield
    for p in (SENARYO, KAYNAK, FILM / "02_senaryo" / "sinopsis.md", STORY_FILM / "02_senaryo" / "senaryo.json",
              STORY_FILM / "00_brief" / "oneri_kaynak.json"):
        p.unlink(missing_ok=True)


def _senaryo(veri=SAHNELER, film=FILM):
    yol = film / "02_senaryo" / "senaryo.json"
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps(veri), encoding="utf-8")


def _sahte(icerik):
    return lambda govde: {"choices": [{"message": {"content": json.dumps(icerik)}}]}


def test_suggests_from_scenes_sends_schema_and_writes_marker_only():
    _senaryo()
    yakala = {}

    def gonder(govde):
        yakala.update(govde)
        return _sahte(YANIT)(govde)

    brief_before = (FILM / "00_brief" / "brief.md").read_text(encoding="utf-8")
    res = brief_draft.suggest_from_script(FILM, gonder=gonder)
    assert res["fields"] == YANIT
    assert "Kadin kahve yapar." in yakala["messages"][1]["content"] and yakala["response_format"]["type"] == "json_schema"
    marker = json.loads(KAYNAK.read_text(encoding="utf-8"))
    assert marker["hash"] == brief_draft.kaynak_hash(FILM) and marker["zaman"] and res["kaynak"]["hash"] == marker["hash"]
    assert (FILM / "00_brief" / "brief.md").read_text(encoding="utf-8") == brief_before  # never saved to the brief


def test_kurgu_outside_allowed_ids_becomes_empty_and_text_is_trimmed():
    _senaryo()
    res = brief_draft.suggest_from_script(FILM, gonder=_sahte({**YANIT, "kurgu": "spielberg", "muzik": "x" * 900}))
    assert res["fields"]["kurgu"] == "" and len(res["fields"]["muzik"]) <= brief_draft.MAX_ALAN
    ok = brief_draft.suggest_from_script(FILM, gonder=_sahte({**YANIT, "kurgu": "Tarkovsky"}))
    assert ok["fields"]["kurgu"] == "tarkovsky"
    assert set(brief_draft.KURGU_IDLERI) >= {"otomatik", "fragman-evi", "lee-smith"}


def test_falls_back_to_synopsis_and_story_text_then_422_when_nothing():
    with pytest.raises(HTTPException) as e:
        brief_draft.suggest_from_script(FILM, gonder=_sahte(YANIT))
    assert e.value.status_code == 422 and not KAYNAK.exists()
    sinopsis = FILM / "02_senaryo" / "sinopsis.md"
    sinopsis.parent.mkdir(parents=True, exist_ok=True)
    sinopsis.write_text("Bir kadin kahve yapar.", encoding="utf-8")
    metin, tur = brief_draft.kaynak_metni(FILM)
    assert tur == "sinopsis" and "Bir kadin kahve yapar." in metin


def test_model_down_is_503_and_unreadable_is_502_without_marker():
    _senaryo()

    def kapali(g):
        raise OSError("baglanti yok")

    with pytest.raises(HTTPException) as e:
        brief_draft.suggest_from_script(FILM, gonder=kapali)
    assert e.value.status_code == 503 and "MLX-Serve" in e.value.detail
    with pytest.raises(HTTPException) as e:
        brief_draft.suggest_from_script(FILM, gonder=lambda g: {"choices": [{"message": {"content": "{bozuk"}}]})
    assert e.value.status_code == 502 and not KAYNAK.exists()


def test_hash_changes_when_scenes_change_and_story_exposes_it():
    _senaryo(film=STORY_FILM)
    h1 = brief_draft.kaynak_hash(STORY_FILM)
    brief_draft.suggest_from_script(STORY_FILM, gonder=_sahte(YANIT))
    st = client.get(f"/api/projects/{NEW_FILM}/story").json()
    assert st["senaryo_hash"] == h1 and st["oneri_kaynak"]["hash"] == h1
    _senaryo({"sahneler": [{**SAHNELER["sahneler"][0], "olay": "Kadin cay yapar."}]}, film=STORY_FILM)
    st = client.get(f"/api/projects/{NEW_FILM}/story").json()
    assert st["senaryo_hash"] != h1 and st["oneri_kaynak"]["hash"] == h1


def test_route_unloads_model_returns_contract_and_maps_errors(monkeypatch):
    _senaryo(film=STORY_FILM)
    bosalt = []
    monkeypatch.setattr(projects, "unload_model", lambda: bosalt.append(1))
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
    monkeypatch.setattr(projects, "suggest_from_script",
                        lambda d: {"fields": dict(YANIT), "kaynak": {"hash": "abc", "zaman": "t", "tur": "senaryo"}})
    r = client.post(f"/api/projects/{NEW_FILM}/brief/draft-from-script")
    assert r.status_code == 200 and r.json()["fields"]["kurgu"] == "murch" and r.json()["kaynak"]["hash"] == "abc" and bosalt == [1]

    def kapali(d):
        raise HTTPException(status_code=503, detail="Yerel dil modeline ulasilamadi (MLX-Serve kapali olabilir).")

    monkeypatch.setattr(projects, "suggest_from_script", kapali)
    r = client.post(f"/api/projects/{NEW_FILM}/brief/draft-from-script")
    assert r.status_code == 503 and "MLX-Serve" in r.json()["detail"]
