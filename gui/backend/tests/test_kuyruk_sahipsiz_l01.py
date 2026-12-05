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
    from gui.backend import guards

    kaynak = str(guards.FILMLER_DIR / NEW_FILM / "06_kurgu" / "x.mp4")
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


def test_kuyruk_ekle_olmayan_filmi_reddeder(tmp_path, monkeypatch):
    from gui.backend import guards

    kok = tmp_path / "Filmler"
    (kok / "mevcut-film").mkdir(parents=True)
    monkeypatch.setattr(guards, "FILMLER_DIR", kok)
    monkeypatch.setattr(queue_route, "FILMFACTORY_ROOT", tmp_path)
    run_capture = AsyncMock(return_value=(0, "#1 eklendi", ""))
    monkeypatch.setattr(queue_route.runner, "run_capture", run_capture)
    monkeypatch.setattr(queue_route, "read_queue", lambda: _kuyruk())

    komutlar = [
        ["cekim", "olmayan-film", "--sadece", "sc01_sh01"],
        ["cekim", "Filmler/olmayan-film", "--sadece", "sc01_sh01"],
        ["kod", "olmayan-film", "--plan", "sc01_sh01"],
        ["besteci", "uret", "olmayan-film", "--cue", "1M1"],
        ["bitir", "export", "Filmler/olmayan-film/05_kurgu/x.mp4"],
        ["bitir", "export", str(kok / "olmayan-film" / "05_kurgu" / "x.mp4")],
    ]
    for komut in komutlar:
        r = client.post("/api/queue/items", json={"ad": "sahipsiz", "komut": komut})
        assert r.status_code == 404, f"guards.get_project_dir 404 donmeli: {komut} -> {r.status_code} {r.text}"
    run_capture.assert_not_called()


def test_kuyruk_ekle_dinamik_kokte_mevcut_filmi_kabul_eder(tmp_path, monkeypatch):
    from gui.backend import guards

    kok = tmp_path / "ozel_filmler"
    (kok / "mevcut-film").mkdir(parents=True)
    monkeypatch.setattr(guards, "FILMLER_DIR", kok)
    run_capture = AsyncMock(return_value=(0, "#1 eklendi", ""))
    monkeypatch.setattr(queue_route.runner, "run_capture", run_capture)
    monkeypatch.setattr(queue_route, "read_queue", lambda: _kuyruk())

    komutlar = [
        ["cekim", "mevcut-film", "--sadece", "sc01_sh01"],
        ["kod", "mevcut-film", "--plan", "sc01_sh01"],
        ["besteci", "uret", "mevcut-film", "--cue", "1M1"],
        ["bitir", "export", str(kok / "mevcut-film" / "05_kurgu" / "x.mp4")],
    ]
    for komut in komutlar:
        r = client.post("/api/queue/items", json={"ad": "gecerli", "komut": komut})
        assert r.status_code == 200, f"{komut} -> {r.status_code} {r.text}"
    assert run_capture.await_count == len(komutlar)


def test_kuyruk_kok_farkliyken_filmler_goreli_yolu_400_doner(tmp_path, monkeypatch):
    from gui.backend import guards

    kok_a = tmp_path / "A"
    kok_b = tmp_path / "B"
    (kok_a / "kisa").mkdir(parents=True)
    (kok_b / "Filmler" / "kisa").mkdir(parents=True)
    monkeypatch.setattr(guards, "FILMLER_DIR", kok_a)
    monkeypatch.setattr(queue_route, "FILMFACTORY_ROOT", kok_b)
    run_capture = AsyncMock(return_value=(0, "#1 eklendi", ""))
    monkeypatch.setattr(queue_route.runner, "run_capture", run_capture)
    monkeypatch.setattr(queue_route, "read_queue", lambda: _kuyruk())

    for komut in (
        ["cekim", "Filmler/kisa", "--sadece", "sc01_sh01"],
        ["bitir", "export", "Filmler/kisa/05_kurgu/x.mp4"],
    ):
        r = client.post("/api/queue/items", json={"ad": "farkli-kok", "komut": komut})
        assert r.status_code == 400, f"{komut} -> {r.status_code} {r.text}"
    run_capture.assert_not_called()


def test_kuyruk_ekle_guards_get_project_dir_cozucusunu_cagirir(tmp_path, monkeypatch):
    from gui.backend import guards

    kok = tmp_path / "dinamik_kok"
    (kok / "dinamik-film").mkdir(parents=True)
    gorulen: list[str] = []
    gercek = guards.get_project_dir

    def _izle(slug: str, must_exist: bool = True):
        gorulen.append(slug)
        return gercek(slug, must_exist=must_exist)

    monkeypatch.setattr(guards, "FILMLER_DIR", kok)
    monkeypatch.setattr(guards, "get_project_dir", _izle)
    monkeypatch.setattr(queue_route.runner, "run_capture", AsyncMock(return_value=(0, "#1 eklendi", "")))
    monkeypatch.setattr(queue_route, "read_queue", lambda: _kuyruk())

    r = client.post("/api/queue/items", json={"ad": "ok", "komut": ["cekim", "dinamik-film", "--sadece", "sc01_sh01"]})
    assert r.status_code == 200, r.text
    assert gorulen == ["dinamik-film"]
