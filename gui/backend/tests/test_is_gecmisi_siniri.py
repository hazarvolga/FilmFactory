"""B3: 50 islik gecmis siniri hala calisan isi listeden ve mesguliyet denetiminden dusurmemeli."""

from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from gui.backend import guards
from gui.backend.app import app
from gui.backend.routes import projects as projects_route
from gui.backend.runner import JobRecord
from gui.backend.tests.film_root import ORDER_FILM

client = TestClient(app)
BASE = f"/api/projects/{ORDER_FILM}"


def _is(job_id: str, slug: str | None, status: str) -> JobRecord:
    return JobRecord(job_id=job_id, subcommand="kod", command_label="kod", argv=[], is_gpu=False,
                     slug=slug, status=status)


@pytest.fixture
def dolu_gecmis(monkeypatch):
    """En eski kayit calisiyor, ardindan 49 tamamlanmis is, sonra bir yeni is kaydediliyor."""
    r = projects_route.runner
    monkeypatch.setattr(r, "_jobs", {})
    monkeypatch.setattr(r, "_recent_ids", type(r._recent_ids)())
    r._register(_is("eski-calisan", ORDER_FILM, "running"))
    for i in range(49):
        r._register(_is(f"bitti-{i}", "baska-film", "done"))
    r._register(_is("yeni", "baska-film", "done"))
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
    return r


def test_calisan_is_listede_kalir(dolu_gecmis):
    ids = [j["job_id"] for j in dolu_gecmis.list_jobs()]
    assert "eski-calisan" in ids
    assert "yeni" in ids


def test_calisan_is_projeyi_mesgul_tutar(dolu_gecmis):
    assert projects_route._slug_busy(ORDER_FILM) is True


@pytest.mark.parametrize("govde", [
    {"mode": "ara_dosyalar"},
    {"mode": "tum_proje", "confirm_slug": ORDER_FILM},
])
def test_temizlik_calisan_iste_409_verir_ve_komut_calismaz(dolu_gecmis, monkeypatch, govde):
    komut = AsyncMock(return_value=(0, "{}", ""))
    monkeypatch.setattr(projects_route.runner, "run_capture", komut)
    r = client.post(f"{BASE}/cleanup", json=govde)
    assert r.status_code == 409
    assert komut.call_count == 0
