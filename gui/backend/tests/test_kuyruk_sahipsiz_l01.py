from gui.backend.tests.test_kuyruk_baslatma_denetim import NEW_FILM, _dry, _is, _kuyruk, client, queue_route
from unittest.mock import AsyncMock


# --- L-01 -------------------------------------------------------------------------------------------------------

def test_kuyruk_ogeleri_film_adi_ve_sahipsiz_isaretini_tasir(monkeypatch):
    monkeypatch.setattr(queue_route, "read_queue", lambda: _kuyruk(
        _is(1, ["cekim", "silinmis-film", "--sadece", "sc01_sh01"]),
        _is(2, ["kod", f"Filmler/{NEW_FILM}", "--plan", "p1"]),
        _is(3, ["besteci", "uret", NEW_FILM, "--cue", "c1"]),
    ))
    items = client.get("/api/queue").json()["items"]
    assert [(i["film"], i["sahipsiz"]) for i in items] == [
        ("silinmis-film", True), (NEW_FILM, False), (NEW_FILM, False)]


def test_bitir_mutlak_yolundan_film_okunur(monkeypatch):
    kaynak = str(queue_route.FILMLER_DIR / NEW_FILM / "06_kurgu" / "x.mp4")
    monkeypatch.setattr(queue_route, "read_queue", lambda: _kuyruk(_is(1, ["bitir", "export", kaynak])))
    item = client.get("/api/queue").json()["items"][0]
    assert (item["film"], item["sahipsiz"]) == (NEW_FILM, False)


def test_sahipsiz_bekleyen_is_varken_kuyruk_baslamaz(monkeypatch):
    monkeypatch.setattr(queue_route, "read_queue", lambda: _kuyruk(
        _is(1, ["cekim", "silinmis-film", "--sadece", "sc01_sh01"]),
        _is(2, ["cekim", "baska-silinmis", "--sadece", "x"], durum="tamam"),
    ))
    res = _dry(monkeypatch)
    assert res["ok"] is False
    assert res["confirm_token"] is None
    assert [i["id"] for i in res["sahipsiz"]] == [1]

    start = AsyncMock()
    monkeypatch.setattr(queue_route.runner, "start_job", start)
    from gui.backend.guards import dry_run_store
    token = dry_run_store.issue(["kuyruk", "calistir"])
    r = client.post("/api/queue/start", json={"dry_run": False, "confirm_token": token})
    assert r.status_code == 409
    assert "silinmis-film" in r.json()["detail"]
    start.assert_not_called()
