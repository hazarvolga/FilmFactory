"""One-sentence brief draft: no real model call (gonder is injected or the route function is patched)."""
import json

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from gui.backend import brief_draft
from gui.backend.app import app
from gui.backend.routes import intent, projects
from gui.backend.tests.film_root import NEW_FILM

client = TestClient(app)
ORNEK = {k: f"{k} degeri" for k in brief_draft.ALANLAR}


def _sahte(icerik):
    return lambda govde: {"choices": [{"message": {"content": json.dumps(icerik)}}]}


def test_draft_returns_every_field_and_sends_schema():
    yakala = {}

    def gonder(govde):
        yakala.update(govde)
        return _sahte(ORNEK)(govde)

    alanlar = brief_draft.draft_brief("yagmurlu bir sabah", gonder=gonder)
    assert set(alanlar) == set(brief_draft.ALANLAR) and alanlar["sure"] == "sure degeri"
    assert yakala["temperature"] == 0 and yakala["response_format"]["type"] == "json_schema"


def test_draft_rejects_empty_and_unreadable():
    with pytest.raises(HTTPException) as e:
        brief_draft.draft_brief("  ", gonder=_sahte(ORNEK))
    assert e.value.status_code == 422
    with pytest.raises(HTTPException) as e:
        brief_draft.draft_brief("x", gonder=lambda g: {"choices": [{"message": {"content": "{bozuk"}}]})
    assert e.value.status_code == 502


def test_route_unloads_model_and_refuses_while_image_job_runs(monkeypatch):
    bosalt = []
    monkeypatch.setattr(projects, "draft_brief", lambda c: dict(ORNEK))
    monkeypatch.setattr(projects, "unload_model", lambda: bosalt.append(1))
    monkeypatch.setattr(projects, "_image_job_running", lambda: False)
    r = client.post(f"/api/projects/{NEW_FILM}/brief/draft", json={"cumle": "kisa bir film"})
    assert r.status_code == 200 and r.json()["fields"]["amac"] == "amac degeri" and bosalt == [1]
    monkeypatch.setattr(projects, "_image_job_running", lambda: True)
    assert client.post(f"/api/projects/{NEW_FILM}/brief/draft", json={"cumle": "x"}).status_code == 409
    assert intent  # same sd-cli check as the intent routes


def test_long_story_text_is_accepted_and_sent_whole():
    uzun = "Sahne 1. Mutfak, sabah. " * 600  # about 14k characters: a screenplay excerpt
    yakala = {}

    def gonder(govde):
        yakala.update(govde)
        return _sahte(ORNEK)(govde)

    brief_draft.draft_brief(uzun, gonder=gonder)
    assert yakala["messages"][1]["content"] == uzun.strip()
    with pytest.raises(HTTPException) as e:
        brief_draft.draft_brief("x" * (brief_draft.MAX_METIN + 1), gonder=_sahte(ORNEK))
    assert e.value.status_code == 422 and "30000" in e.value.detail


def test_route_keeps_story_text_next_to_the_brief(monkeypatch):
    monkeypatch.setattr(projects, "draft_brief", lambda c: dict(ORNEK))
    monkeypatch.setattr(projects, "unload_model", lambda: None)
    monkeypatch.setattr(projects, "_image_job_running", lambda: False)
    metin = "Yagmurlu bir sabah.\n\nKahve, pencere, sehir."
    assert client.post(f"/api/projects/{NEW_FILM}/brief/draft", json={"cumle": metin}).status_code == 200
    assert client.get(f"/api/projects/{NEW_FILM}/brief").json()["anlatim"].strip() == metin
    client.post(f"/api/projects/{NEW_FILM}/brief/draft", json={"cumle": "baska", "kaydet": False})
    assert client.get(f"/api/projects/{NEW_FILM}/brief").json()["anlatim"].strip() == metin
