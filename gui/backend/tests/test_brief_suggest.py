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
YANIT = {"ton": "sakin, gunluk", "yasak": "", "referans": "", "zorunlu": "kahve fincani", "izleyici": "genel izleyici", "ses": "anlatim yok",
         "muzik": "sakin piyano", "kurgu": "murch",
         "ton_dayanak": "Kadin kahve yapar", "yasak_dayanak": "", "referans_dayanak": "", "zorunlu_dayanak": "Kadin kahve yapar."}
ALANLAR = ("ton", "yasak", "referans", "zorunlu", "izleyici", "ses", "muzik", "kurgu")
BEKLENEN = {k: YANIT[k] for k in ALANLAR}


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
    assert res["fields"] == BEKLENEN
    assert res["dayanaklar"] == {"ton": "Kadin kahve yapar", "zorunlu": "Kadin kahve yapar."} and res["uyarilar"] == []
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


def test_ungrounded_quote_drops_the_field_with_a_warning_and_accents_are_ignored():
    _senaryo()
    res = brief_draft.suggest_from_script(FILM, gonder=_sahte({**YANIT, "ton": "karanlik", "ton_dayanak": "bu cumle metinde yok",
                                                              "referans": "Kadın Kahve", "referans_dayanak": "KADIN kahve yapar"}))
    assert res["fields"]["ton"] == "" and "ton" not in res["dayanaklar"]
    assert any("ton" in u and "dayanak" in u for u in res["uyarilar"])
    assert res["fields"]["referans"] == "Kadın Kahve"          # buyuk/kucuk harf ve aksan farki dayanagi bozmaz


def test_story_text_is_part_of_the_source_even_when_scenes_exist():
    _senaryo()
    anlatim = FILM / "00_brief" / "anlatim.md"
    anlatim.write_text("AMAT (Ihsan Oktay Anar), spoiler-free hikaye.", encoding="utf-8")
    try:
        metin, tur = brief_draft.kaynak_metni(FILM)
        assert tur == "senaryo" and "Kadin kahve yapar." in metin and "spoiler-free" in metin
        res = brief_draft.suggest_from_script(FILM, gonder=_sahte({**YANIT, "yasak": "olay ozetlemesi yok", "yasak_dayanak": "spoiler-free"}))
        assert res["fields"]["yasak"] == "olay ozetlemesi yok" and res["dayanaklar"]["yasak"] == "spoiler-free"
    finally:
        anlatim.unlink(missing_ok=True)


def test_prompt_asks_for_tone_bans_references_with_quotes():
    assert {"ton", "yasak", "referans"} <= set(brief_draft.ONERI_ALANLARI)
    assert "dayanak" in brief_draft.ONERI_SISTEM.lower()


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


def test_preview_route_does_not_write_brief_or_source_marker(monkeypatch):
    _senaryo(film=STORY_FILM)
    brief = STORY_FILM / "00_brief" / "brief.md"
    marker = STORY_FILM / brief_draft.ONERI_KAYNAK_DOSYASI
    before = brief.read_bytes()
    real_suggest = brief_draft.suggest_from_script
    monkeypatch.setattr(projects, "unload_model", lambda: None)
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
    monkeypatch.setattr(projects, "suggest_from_script",
                        lambda film, *, kaynak_yaz: real_suggest(film, gonder=_sahte(YANIT), kaynak_yaz=kaynak_yaz))

    url = f"/api/projects/{NEW_FILM}/brief/suggest"
    marker.unlink(missing_ok=True)
    response = client.post(url)
    assert response.status_code == 200
    assert response.json()["fields"]["kurgu"] == "murch"
    assert response.json()["dayanaklar"]["ton"] == YANIT["ton_dayanak"]
    assert not marker.exists()
    marker.write_text('{"hash":"older"}', encoding="utf-8")
    assert client.post(url).status_code == 200
    assert marker.read_text(encoding="utf-8") == '{"hash":"older"}'
    assert brief.read_bytes() == before
