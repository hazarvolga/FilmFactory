"""Task 6: GUI backend pilot durum ve olay uclari (/api/projects/{slug}/pilot)."""
import asyncio
import json
from unittest.mock import AsyncMock

from fastapi import HTTPException
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.config import ALLOWED_SUBCOMMANDS
from gui.backend.runner import JobRecord
from gui.backend.tests.film_root import ORDER_FILM

client = TestClient(app)
BASE = f"/api/projects/{ORDER_FILM}"

SAMPLE_DURUM = {
    "pilot": {
        "durum": "bosta",
        "adim": None,
        "karar": None,
        "is": None,
        "sor": [],
        "gecmis": [],
        "uyarilar": [],
        "teslim": None,
        "son_hata": None,
        "bekleyen_geri_sar": None,
        "guncelleme": None,
    },
    "omurga": {"adimlar": [], "siradaki": "sinopsis", "kip": "otomatik"},
    "ekranlar": {"1": "Başlangıç"},
    "karar_verisi": None,
}


def _fake_job(slug=ORDER_FILM):
    return JobRecord(
        job_id="pilot123",
        subcommand="pilot",
        command_label=f"Pilot: {slug}",
        argv=["pilot", "yurut"],
        is_gpu=True,
        slug=slug,
    )


def test_pilot_allowed_subcommands_icinde():
    assert "pilot" in ALLOWED_SUBCOMMANDS


def test_pilot_durum_okunur(monkeypatch):
    from gui.backend.routes import pilot as pilot_route

    mock_cap = AsyncMock(return_value=(0, json.dumps(SAMPLE_DURUM), ""))
    monkeypatch.setattr(pilot_route.runner, "run_capture", mock_cap)

    r = client.get(f"{BASE}/pilot")
    assert r.status_code == 200
    assert r.json()["pilot"]["durum"] == "bosta"
    assert mock_cap.call_args.args[0] == "pilot"
    assert mock_cap.call_args.args[1][0] == "durum"
    assert "--json" in mock_cap.call_args.args[1]


def test_bilinmeyen_olay_422():
    r = client.post(f"{BASE}/pilot/olay", json={"ad": "uc"})
    assert r.status_code == 422


def test_calisirken_ikinci_basla_409(monkeypatch):
    from gui.backend.routes import pilot as pilot_route

    mock_cap = AsyncMock()
    mock_start = AsyncMock()
    monkeypatch.setattr(pilot_route.runner, "run_capture", mock_cap)
    monkeypatch.setattr(pilot_route.runner, "start_job", mock_start)
    monkeypatch.setattr(
        pilot_route.runner,
        "list_jobs",
        lambda: [{"subcommand": "pilot", "slug": ORDER_FILM, "status": "running", "job_id": "p1"}],
    )

    r = client.post(f"{BASE}/pilot/olay", json={"ad": "basla"})
    assert r.status_code == 409
    assert mock_cap.call_count == 0
    assert mock_start.call_count == 0


def test_gecersiz_geri_sar_400(monkeypatch):
    from gui.backend.routes import pilot as pilot_route

    mock_cap = AsyncMock(return_value=(2, "", "HATA: bilinmeyen adim: yok\n"))
    mock_start = AsyncMock()
    monkeypatch.setattr(pilot_route.runner, "run_capture", mock_cap)
    monkeypatch.setattr(pilot_route.runner, "start_job", mock_start)
    monkeypatch.setattr(pilot_route.runner, "list_jobs", list)

    r = client.post(f"{BASE}/pilot/olay", json={"ad": "geri_sar", "veri": {"adim": "yok"}})
    assert r.status_code == 400
    assert "bilinmeyen adim" in r.json()["detail"]
    assert mock_start.call_count == 0


def test_isaretli_kare_kabulsuz_secim_409(monkeypatch):
    """Review I1: skill KABUL_GEREKLI (cikis 4) -> 409, metin aynen; yurutme baslamaz, durum okunmaz."""
    from gui.backend.routes import pilot as pilot_route

    metin = "Bu kare kontrol istiyor; kabul için yönetmen onay penceresini kullanın."
    mock_cap = AsyncMock(return_value=(4, "", f"HATA: {metin}\n"))
    mock_start = AsyncMock()
    monkeypatch.setattr(pilot_route.runner, "run_capture", mock_cap)
    monkeypatch.setattr(pilot_route.runner, "start_job", mock_start)
    monkeypatch.setattr(pilot_route.runner, "list_jobs", list)

    r = client.post(f"{BASE}/pilot/olay", json={"ad": "karar_ver", "veri": {
        "karar": "keyframes", "shot": "sc01_sh01", "aday": "03_previz/keyframes/sc01_sh01__s1.png"}})
    assert r.status_code == 409
    assert r.json()["detail"] == metin
    assert "--" not in r.json()["detail"]
    assert mock_cap.call_count == 1
    assert mock_start.call_count == 0


def test_kabul_gerekli_kodu_skill_ile_ayni():
    from gui.backend.routes import pilot as pilot_route

    assert pilot_route._pilot_kare.__file__.endswith("_pilot_kare.py")
    assert pilot_route.KABUL_GEREKLI_KODU == pilot_route._pilot_kare.KABUL_GEREKLI_KODU == 4


def test_karar_ver_arkaplan_yurutmeyi_baslatir(monkeypatch):
    from gui.backend.routes import pilot as pilot_route

    guncel = {**SAMPLE_DURUM, "pilot": {**SAMPLE_DURUM["pilot"], "durum": "calisiyor"}}
    mock_cap = AsyncMock(side_effect=[
        (0, json.dumps(guncel["pilot"]), ""),
        (0, json.dumps(guncel), ""),
    ])
    mock_start = AsyncMock(return_value=_fake_job())
    monkeypatch.setattr(pilot_route.runner, "run_capture", mock_cap)
    monkeypatch.setattr(pilot_route.runner, "start_job", mock_start)
    monkeypatch.setattr(pilot_route.runner, "list_jobs", list)

    r = client.post(
        f"{BASE}/pilot/olay",
        json={"ad": "karar_ver", "veri": {"karar": "sinopsis", "not": "Uygun"}},
    )
    assert r.status_code == 200
    assert r.json()["pilot"]["durum"] == "calisiyor"

    olay_args = mock_cap.call_args_list[0].args[1]
    assert olay_args[0] == "olay" and olay_args[2] == "karar_ver" and "--veri" in olay_args
    assert mock_start.call_count == 1
    assert mock_start.call_args.args[0] == "pilot"
    assert mock_start.call_args.args[1][0] == "yurut"
    assert mock_start.call_args.kwargs["is_gpu"] is False
    assert mock_start.call_args.kwargs["pre_start"] is None


def test_duraklat_arkaplan_yurutme_baslatmaz(monkeypatch):
    from gui.backend.routes import pilot as pilot_route

    guncel = {**SAMPLE_DURUM, "pilot": {**SAMPLE_DURUM["pilot"], "durum": "duraklatildi"}}
    mock_cap = AsyncMock(side_effect=[
        (0, json.dumps(guncel["pilot"]), ""),
        (0, json.dumps(guncel), ""),
    ])
    mock_start = AsyncMock()
    monkeypatch.setattr(pilot_route.runner, "run_capture", mock_cap)
    monkeypatch.setattr(pilot_route.runner, "start_job", mock_start)
    monkeypatch.setattr(pilot_route.runner, "list_jobs", list)

    r = client.post(f"{BASE}/pilot/olay", json={"ad": "duraklat"})
    assert r.status_code == 200
    assert r.json()["pilot"]["durum"] == "duraklatildi"
    assert mock_start.call_count == 0


def test_cekim_adiminda_pre_start_ram_kontrolu_baglanir(monkeypatch):
    from gui.backend.routes import pilot as pilot_route

    cekim_durum = {
        **SAMPLE_DURUM,
        "pilot": {**SAMPLE_DURUM["pilot"], "durum": "calisiyor"},
        "omurga": {"adimlar": [], "siradaki": "cekim", "kip": "otomatik"},
    }
    mock_cap = AsyncMock(side_effect=[
        (0, json.dumps(cekim_durum["pilot"]), ""),
        (0, json.dumps(cekim_durum), ""),
    ])
    mock_start = AsyncMock(return_value=_fake_job())
    unloaded = []
    ram_checked = []

    monkeypatch.setattr(pilot_route.runner, "run_capture", mock_cap)
    monkeypatch.setattr(pilot_route.runner, "start_job", mock_start)
    monkeypatch.setattr(pilot_route.runner, "list_jobs", list)
    monkeypatch.setattr(pilot_route, "unload_mlx_and_wait", lambda: unloaded.append(True) or {"unloaded": [], "count": 0})
    monkeypatch.setattr(
        pilot_route,
        "collect_telemetry",
        AsyncMock(return_value={"ram": {"available_gb": 32.0, "mlx_serve_rss_gb": 0.5}}),
    )
    monkeypatch.setattr(pilot_route, "check_ram_preflight", lambda tel, h3=True: ram_checked.append(h3))

    r = client.post(f"{BASE}/pilot/olay", json={"ad": "basla"})
    assert r.status_code == 200
    assert mock_start.call_args.kwargs["is_gpu"] is True
    pre_start = mock_start.call_args.kwargs["pre_start"]
    assert pre_start is not None
    asyncio.run(pre_start())
    assert unloaded == [True]
    assert ram_checked == [True]


def test_duraklat_sonrasi_devam_gpu_disi_adimda_gpu_kilidi_istemez(monkeypatch):
    from gui.backend.routes import pilot as pilot_route

    guncel = {
        **SAMPLE_DURUM,
        "pilot": {**SAMPLE_DURUM["pilot"], "durum": "calisiyor"},
        "omurga": {"adimlar": [], "siradaki": "sinopsis", "kip": "otomatik"},
    }
    mock_cap = AsyncMock(side_effect=[
        (0, json.dumps(guncel["pilot"]), ""),
        (0, json.dumps(guncel), ""),
    ])
    mock_start = AsyncMock(return_value=_fake_job())
    monkeypatch.setattr(pilot_route.runner, "run_capture", mock_cap)
    monkeypatch.setattr(pilot_route.runner, "start_job", mock_start)
    monkeypatch.setattr(pilot_route.runner, "list_jobs", list)

    r = client.post(f"{BASE}/pilot/olay", json={"ad": "devam"})
    assert r.status_code == 200
    assert mock_start.call_count == 1
    assert mock_start.call_args.kwargs["is_gpu"] is False
    assert mock_start.call_args.kwargs["pre_start"] is None


def test_devam_gpu_adiminda_409_olursa_pilot_calisiyor_takili_kalmaz(monkeypatch):
    from gui.backend.routes import pilot as pilot_route

    cekim_durum = {
        **SAMPLE_DURUM,
        "pilot": {**SAMPLE_DURUM["pilot"], "durum": "calisiyor"},
        "omurga": {"adimlar": [], "siradaki": "cekim", "kip": "otomatik"},
    }
    mock_cap = AsyncMock(side_effect=[
        (0, json.dumps(cekim_durum["pilot"]), ""),
        (0, json.dumps(cekim_durum), ""),
        (0, json.dumps({**cekim_durum["pilot"], "durum": "duraklatildi"}), ""),
    ])
    mock_start = AsyncMock(side_effect=HTTPException(status_code=409, detail="GPU mesgul"))
    monkeypatch.setattr(pilot_route.runner, "run_capture", mock_cap)
    monkeypatch.setattr(pilot_route.runner, "start_job", mock_start)
    monkeypatch.setattr(pilot_route.runner, "list_jobs", list)

    r = client.post(f"{BASE}/pilot/olay", json={"ad": "devam"})
    assert r.status_code == 409
    assert mock_cap.call_count == 3
    geri_args = mock_cap.call_args_list[2].args[1]
    assert geri_args[0] == "olay" and geri_args[2] == "duraklat"


def test_basla_gpu_adiminda_409_olursa_pilot_durdurulur(monkeypatch):
    from gui.backend.routes import pilot as pilot_route

    cekim_durum = {
        **SAMPLE_DURUM,
        "pilot": {**SAMPLE_DURUM["pilot"], "durum": "calisiyor"},
        "omurga": {"adimlar": [], "siradaki": "cekim", "kip": "otomatik"},
    }
    mock_cap = AsyncMock(side_effect=[
        (0, json.dumps(cekim_durum["pilot"]), ""),
        (0, json.dumps(cekim_durum), ""),
        (0, json.dumps({**cekim_durum["pilot"], "durum": "bosta"}), ""),
    ])
    mock_start = AsyncMock(side_effect=HTTPException(status_code=409, detail="GPU mesgul"))
    monkeypatch.setattr(pilot_route.runner, "run_capture", mock_cap)
    monkeypatch.setattr(pilot_route.runner, "start_job", mock_start)
    monkeypatch.setattr(pilot_route.runner, "list_jobs", list)

    r = client.post(f"{BASE}/pilot/olay", json={"ad": "basla"})
    assert r.status_code == 409
    assert mock_cap.call_count == 3
    geri_args = mock_cap.call_args_list[2].args[1]
    assert geri_args[0] == "olay" and geri_args[2] == "durdur"


def test_kip_sec_yurutme_baslatmaz_ve_guncel_kipi_doner(monkeypatch):
    from gui.backend.routes import pilot as pilot_route

    yonetmen_durum = {
        **SAMPLE_DURUM,
        "omurga": {**SAMPLE_DURUM["omurga"], "kip": "yonetmen"},
    }
    mock_cap = AsyncMock(side_effect=[
        (0, json.dumps(SAMPLE_DURUM["pilot"]), ""),
        (0, json.dumps(yonetmen_durum), ""),
    ])
    mock_start = AsyncMock()
    monkeypatch.setattr(pilot_route.runner, "run_capture", mock_cap)
    monkeypatch.setattr(pilot_route.runner, "start_job", mock_start)
    monkeypatch.setattr(pilot_route.runner, "list_jobs", list)

    r = client.post(f"{BASE}/pilot/olay", json={"ad": "kip_sec", "veri": {"kip": "yonetmen"}})
    assert r.status_code == 200
    assert r.json()["omurga"]["kip"] == "yonetmen"
    assert mock_start.call_count == 0
    olay_args = mock_cap.call_args_list[0].args[1]
    assert olay_args[0] == "olay" and olay_args[2] == "kip_sec"


def test_kip_sec_gecersiz_kip_400(monkeypatch):
    from gui.backend.routes import pilot as pilot_route

    mock_cap = AsyncMock(return_value=(2, "", "HATA: geçersiz kip: hibrit\n"))
    mock_start = AsyncMock()
    monkeypatch.setattr(pilot_route.runner, "run_capture", mock_cap)
    monkeypatch.setattr(pilot_route.runner, "start_job", mock_start)
    monkeypatch.setattr(pilot_route.runner, "list_jobs", list)

    r = client.post(f"{BASE}/pilot/olay", json={"ad": "kip_sec", "veri": {"kip": "hibrit"}})
    assert r.status_code == 400
    assert "geçersiz kip" in r.json()["detail"]
    assert mock_start.call_count == 0


def test_onizleme_sec_yurutme_baslatmaz_ve_secimi_doner(monkeypatch):
    from gui.backend.routes import pilot as pilot_route

    mock_cap = AsyncMock(side_effect=[
        (0, json.dumps(SAMPLE_DURUM["pilot"]), ""),
        (0, json.dumps({**SAMPLE_DURUM, "onizleme": "3b"}), ""),
    ])
    mock_start = AsyncMock()
    monkeypatch.setattr(pilot_route.runner, "run_capture", mock_cap)
    monkeypatch.setattr(pilot_route.runner, "start_job", mock_start)
    monkeypatch.setattr(pilot_route.runner, "list_jobs", list)

    r = client.post(f"{BASE}/pilot/olay", json={"ad": "onizleme_sec", "veri": {"onizleme": "3b"}})
    assert r.status_code == 200
    assert r.json()["onizleme"] == "3b"
    assert mock_start.call_count == 0
    olay_args = mock_cap.call_args_list[0].args[1]
    assert olay_args[0] == "olay" and olay_args[2] == "onizleme_sec"
    assert json.loads(olay_args[olay_args.index("--veri") + 1]) == {"onizleme": "3b"}


def _yeniden_dene_412(monkeypatch, olay_kaydi):
    from gui.backend.routes import pilot as pilot_route

    cekim_durum = {
        **SAMPLE_DURUM,
        "pilot": olay_kaydi,
        "omurga": {"adimlar": [], "siradaki": "cekim", "kip": "otomatik"},
    }
    mock_cap = AsyncMock(side_effect=[
        (0, json.dumps(olay_kaydi), ""),
        (0, json.dumps(cekim_durum), ""),
        (0, json.dumps({**olay_kaydi, "durum": "bekliyor"}), ""),
    ])
    mock_start = AsyncMock(side_effect=HTTPException(status_code=412, detail="Bellek On Kontrolu basarisiz"))
    monkeypatch.setattr(pilot_route.runner, "run_capture", mock_cap)
    monkeypatch.setattr(pilot_route.runner, "start_job", mock_start)
    monkeypatch.setattr(pilot_route.runner, "list_jobs", list)
    r = client.post(f"{BASE}/pilot/olay", json={"ad": "basla"})
    return r, mock_cap


def test_bekliyorken_yeniden_dene_412_ise_durdurulmaz_bekleme_korunur(monkeypatch):
    neden = "Bellek yetmiyor: boş 15.2 GB (en az 24 GB); MLX-Serve 11.7 GB."
    kayit = {**SAMPLE_DURUM["pilot"], "durum": "calisiyor", "adim": "cekim", "bekleme_nedeni": neden}
    r, mock_cap = _yeniden_dene_412(monkeypatch, kayit)
    assert r.status_code == 412
    assert mock_cap.call_count == 3
    geri_args = mock_cap.call_args_list[2].args[1]
    assert geri_args[0] == "olay" and geri_args[2] == "bekle"
    assert "durdur" not in geri_args
    veri = json.loads(geri_args[geri_args.index("--veri") + 1])
    assert veri == {"neden": neden}


def test_bekleme_nedeni_yoksa_basla_geri_almasi_durdurdur(monkeypatch):
    kayit = {**SAMPLE_DURUM["pilot"], "durum": "calisiyor", "bekleme_nedeni": None}
    r, mock_cap = _yeniden_dene_412(monkeypatch, kayit)
    assert r.status_code == 412
    assert mock_cap.call_args_list[2].args[1][2] == "durdur"
