"""PAKET BL-1a arka uc: bulut kipi ayari ve Google secenekleri API uzerinden."""
import json

import pytest
from fastapi.testclient import TestClient

from gui.backend import models_scan
from gui.backend.app import app
from gui.backend.tests.film_root import ROOT

client = TestClient(app)
CONFIG = ROOT / "yok.json"


@pytest.fixture(autouse=True)
def sahte(monkeypatch):
    monkeypatch.setattr(models_scan._modeller, "fetch_server_models", lambda: ([], {}))
    monkeypatch.setattr(models_scan._modeller, "hf_cache_names", list)
    monkeypatch.setattr(models_scan._modeller._google_bulut, "_anahtar", lambda: "")
    CONFIG.unlink(missing_ok=True)
    yield
    CONFIG.unlink(missing_ok=True)


def test_tarama_bulut_kip_varsayilan_kapali_ve_anahtar_yok_bilgisi():
    d = client.get("/api/models").json()
    assert d["bulut"] == {"kip": "kapali", "dusunme": "low", "google_anahtar_var": False}
    google = [o for c in d["roles"] if c["role"] == "hikaye" for o in c["options"] if o["id"].startswith("google:")]
    assert len(google) == 2 and all(o["installed"] is False for o in google)


def test_bulut_kip_yazilir_ve_gecersiz_deger_422():
    d = client.put("/api/settings/cloud-mode", json={"kip": "zorunlu", "dusunme": "medium"}).json()
    assert d["bulut"]["kip"] == "zorunlu" and d["bulut"]["dusunme"] == "medium"
    assert json.loads(CONFIG.read_text(encoding="utf-8"))["bulut_kip"] == "zorunlu"
    assert client.put("/api/settings/cloud-mode", json={"kip": "belki"}).status_code == 422
    assert client.put("/api/settings/cloud-mode", json={"dusunme": "asiri"}).status_code == 422
    # yalniz verilen alan yazilir
    d2 = client.put("/api/settings/cloud-mode", json={"kip": "kapali"}).json()
    assert d2["bulut"] == {"kip": "kapali", "dusunme": "medium", "google_anahtar_var": False}


def test_anahtarsiz_google_secimi_kaydedilmez_422():
    r = client.put("/api/settings/models", json={"secimler": {"hikaye": "google:gemini-3.1-pro-preview"}})
    assert r.status_code == 422 and "Google anahtarı" in r.json()["detail"]


def test_zorunlu_kipte_shoot_start_mlx_ve_hazirliga_dokunmadan_409(monkeypatch):
    from gui.backend.routes import shoot

    client.put("/api/settings/cloud-mode", json={"kip": "zorunlu"})

    def yasak(*a, **k):
        raise AssertionError("yerel MLX/hazirlik cagrildi")

    monkeypatch.setattr(shoot, "_unload_loaded_mlx_models", yasak)
    r = client.post("/api/projects/deneme-film/shoot/start", json={})
    assert r.status_code == 409 and "bulut_kip" in r.json()["detail"]


def test_zorunlu_kipte_shoot_dry_run_belirtec_uretmez_409():
    client.put("/api/settings/cloud-mode", json={"kip": "zorunlu"})
    r = client.post("/api/projects/deneme-film/shoot/dry-run", json={})
    assert r.status_code == 409 and "bulut_kip" in r.json()["detail"]


def _kuyrukta_cekim(monkeypatch):
    from gui.backend.routes import queue

    oge = {"id": 1, "ad": "c", "komut": ["cekim", "Filmler/deneme-film"], "durum": "bekliyor", "tahmin_dk": 5}
    monkeypatch.setattr(queue, "read_queue", lambda: {"items": [oge]})
    monkeypatch.setattr(queue, "_films_root", lambda: ROOT)
    return queue


def test_zorunlu_kipte_kuyruk_dry_run_belirtec_uretmez_409(monkeypatch):
    queue = _kuyrukta_cekim(monkeypatch)
    client.put("/api/settings/cloud-mode", json={"kip": "zorunlu"})

    async def yasak(*a, **k):
        raise AssertionError("kuyruk calistirildi")

    monkeypatch.setattr(queue.runner, "run_capture", yasak)
    r = client.post("/api/queue/start", json={"dry_run": True})
    assert r.status_code == 409 and "bulut_kip" in r.json()["detail"]


def test_zorunlu_kipte_kuyruk_start_dur_dosyasina_ve_mlx_e_dokunmadan_409(monkeypatch):
    queue = _kuyrukta_cekim(monkeypatch)
    client.put("/api/settings/cloud-mode", json={"kip": "zorunlu"})

    async def yasak(*a, **k):
        raise AssertionError("is baslatildi")

    monkeypatch.setattr(queue.runner, "start_job", yasak)
    monkeypatch.setattr(queue.dry_run_store, "verify", lambda *a, **k: (_ for _ in ()).throw(AssertionError("belirtec")))
    r = client.post("/api/queue/start", json={"confirm_token": "x", "dry_run": False})
    assert r.status_code == 409 and "bulut_kip" in r.json()["detail"]


def test_zorunlu_kipte_kuyruga_h3_isi_eklenmez_409(monkeypatch):
    from gui.backend.routes import queue

    client.put("/api/settings/cloud-mode", json={"kip": "zorunlu"})

    async def yasak(*a, **k):
        raise AssertionError("kuyruga yazildi")

    monkeypatch.setattr(queue.runner, "run_capture", yasak)
    r = client.post("/api/queue/items", json={"ad": "c", "tahmin_dk": 5, "komut": ["cekim", "deneme-film"]})
    assert r.status_code == 409 and "bulut_kip" in r.json()["detail"]


def test_zorunlu_kipte_ram_beklerken_eklenen_h3_isi_dur_ve_belirtece_dokunmaz(monkeypatch):
    from gui.backend.routes import queue

    client.put("/api/settings/cloud-mode", json={"kip": "zorunlu"})
    cagri = {"n": 0}

    def okuyucu():
        cagri["n"] += 1
        isler = [] if cagri["n"] <= 2 else [{"id": 1, "komut": ["cekim", "Filmler/x"], "durum": "bekliyor"}]
        return {"items": isler}

    monkeypatch.setattr(queue, "read_queue", okuyucu)
    monkeypatch.setattr(queue.dry_run_store, "verify", lambda *a, **k: None)
    consumed = []
    monkeypatch.setattr(queue.dry_run_store, "consume", lambda t: consumed.append(t))
    monkeypatch.setattr(queue, "unload_mlx_and_wait", lambda: (_ for _ in ()).throw(AssertionError("mlx")))

    async def sahte_baslat(*a, pre_start=None, **k):
        await pre_start()
        raise AssertionError("is baslatildi")

    monkeypatch.setattr(queue.runner, "start_job", sahte_baslat)
    r = client.post("/api/queue/start", json={"confirm_token": "x", "dry_run": False})
    assert r.status_code == 409 and "bulut_kip" in r.json()["detail"]
    assert consumed == []


def test_zorunlu_kip_ram_beklerken_acilirsa_dur_silinmez_ve_belirtec_tuketilmez(monkeypatch):
    from gui.backend.routes import queue

    durum = {"z": False}
    import _bulut_kip

    monkeypatch.setattr(_bulut_kip, "zorunlu_mu", lambda: durum["z"])
    monkeypatch.setattr(queue, "read_queue", lambda: {"items": [{"id": 1, "komut": ["cekim", "Filmler/x"], "durum": "bekliyor"}]})
    monkeypatch.setattr(queue.dry_run_store, "verify", lambda *a, **k: None)
    consumed = []
    monkeypatch.setattr(queue.dry_run_store, "consume", lambda t: consumed.append(t))
    monkeypatch.setattr(queue, "unload_mlx_and_wait", lambda: None)

    async def telemetri():
        durum["z"] = True  # RAM beklerken kip zorunluya doner
        return {"ram": {}}

    monkeypatch.setattr(queue, "collect_telemetry", telemetri)
    monkeypatch.setattr(queue, "check_ram_preflight", lambda t: None)
    silindi = []

    class SahteDur:
        def exists(self):
            return True

        def unlink(self, missing_ok=False):
            silindi.append(1)

    monkeypatch.setattr(queue, "QUEUE_DUR_FILE", SahteDur())

    async def sahte_baslat(*a, pre_start=None, **k):
        await pre_start()
        raise AssertionError("is baslatildi")

    monkeypatch.setattr(queue.runner, "start_job", sahte_baslat)
    r = client.post("/api/queue/start", json={"confirm_token": "x", "dry_run": False})
    assert r.status_code == 409 and silindi == [] and consumed == []


def test_zorunlu_kip_kuru_calistirma_sirasinda_acilirsa_belirtec_verilmez(monkeypatch):
    import _bulut_kip

    from gui.backend.routes import queue

    durum = {"z": False}
    monkeypatch.setattr(_bulut_kip, "zorunlu_mu", lambda: durum["z"])
    monkeypatch.setattr(queue, "read_queue", lambda: {"items": [{"id": 1, "komut": ["cekim", "Filmler/x"], "durum": "bekliyor"}]})
    monkeypatch.setattr(queue, "_yalniz_bulut_kapisi", queue._yalniz_bulut_kapisi)

    async def kosum(*a, **k):
        return 0, "", ""

    async def telemetri():
        durum["z"] = True
        return {"ram": {}}

    monkeypatch.setattr(queue.runner, "run_capture", kosum)
    monkeypatch.setattr(queue, "collect_telemetry", telemetri)
    verilen = []
    monkeypatch.setattr(queue.dry_run_store, "issue", lambda a: verilen.append(a) or "t")
    r = client.post("/api/queue/start", json={"dry_run": True})
    assert r.status_code == 409 and verilen == []


def test_baslatma_kip_nedeniyle_cocukta_reddedilirse_silinen_dur_geri_konur(monkeypatch, tmp_path):
    from gui.backend.routes import queue

    dur = tmp_path / "DUR"
    dur.write_text("durduruldu: kullanici", encoding="utf-8")
    monkeypatch.setattr(queue, "QUEUE_DUR_FILE", dur)
    monkeypatch.setattr(queue, "read_queue", lambda: {"items": []})
    monkeypatch.setattr(queue.dry_run_store, "verify", lambda *a, **k: None)
    monkeypatch.setattr(queue.dry_run_store, "consume", lambda t: None)
    monkeypatch.setattr(queue, "unload_mlx_and_wait", lambda: None)

    async def telemetri():
        return {"ram": {}}

    monkeypatch.setattr(queue, "collect_telemetry", telemetri)
    monkeypatch.setattr(queue, "check_ram_preflight", lambda t: None)

    class Is:
        job_id = "j"

    async def sahte_baslat(*a, pre_start=None, on_finish=None, **k):
        await pre_start()
        assert not dur.exists()
        on_finish(1)  # cocuk kip kapisinda reddetti
        return Is()

    monkeypatch.setattr(queue.runner, "start_job", sahte_baslat)
    r = client.post("/api/queue/start", json={"confirm_token": "x", "dry_run": False})
    assert r.status_code == 200 and dur.read_text(encoding="utf-8") == "durduruldu: kullanici"
