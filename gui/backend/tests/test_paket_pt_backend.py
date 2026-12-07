"""Paket PT (PT-3, PT-2) backend API TDD testleri.

Canli MLX-Serve (127.0.0.1:11234), GPU veya Filmler/ dizinine ASLA dokunmaz; tum HTTP/runner cagrilari mock'tur.
"""
from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
from fastapi.testclient import TestClient

from gui.backend import guards, models_scan, telemetry
from gui.backend.app import app
from gui.backend.routes import pilot as pilot_route
from gui.backend.routes import queue as queue_route
from gui.backend.routes import shoot as shoot_route
from gui.backend.routes import system as sys_routes

client = TestClient(app)


def _sahte_proje_kur(tmp_path, slug: str = "pt-backend-test"):
    root = tmp_path / "Filmler"
    film = root / slug
    (film / "00_brief").mkdir(parents=True)
    (film / "00_brief" / "brief.md").write_text(
        "# Brief: Test\n- Amac: deneme\n- Sure hedefi: 30 sn\n- Platform ve en-boy orani: YouTube 16:9\n"
        "- Gosterim bolgesi: TR\n- GPU butcesi: 4 saat\n",
        encoding="utf-8",
    )
    (film / "03_previz").mkdir(parents=True)
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({
            "aspect": "16:9",
            "territory": "TR",
            "h3_lisans_kabul": True,
            "shots": [
                {"id": "sc01_sh01", "engine": "h3", "duration_s": 4.0, "action": "walks"},
                {"id": "sc01_sh02", "engine": "h3", "duration_s": 4.0, "action": "turns"},
            ],
        }),
        encoding="utf-8",
    )
    (film / "onaylar.json").write_text(json.dumps({"kip": "otomatik", "onaylar": {}}), encoding="utf-8")
    return root, film


# ================================================================ PT-3


def test_pt3_pilot_olay_guvenli_mod_sec_yurutucu_baslatmadan_durum_doner(tmp_path, monkeypatch):
    root, film = _sahte_proje_kur(tmp_path)
    monkeypatch.setattr(guards, "FILMLER_DIR", root.resolve())

    sample_durum = {
        "pilot": {"durum": "bosta", "adim": None},
        "omurga": {"adimlar": [], "siradaki": "temel", "kip": "otomatik"},
        "ekranlar": {},
        "karar_verisi": None,
        "onizleme": "flux",
        "guvenli_mod": True,
    }
    mock_cap = AsyncMock(side_effect=[
        (0, json.dumps(sample_durum["pilot"]), ""),
        (0, json.dumps(sample_durum), ""),
    ])
    mock_start = AsyncMock()
    monkeypatch.setattr(pilot_route.runner, "run_capture", mock_cap)
    monkeypatch.setattr(pilot_route.runner, "start_job", mock_start)
    monkeypatch.setattr(pilot_route.runner, "list_jobs", list)

    r = client.post(
        "/api/projects/pt-backend-test/pilot/olay",
        json={"ad": "guvenli_mod_sec", "veri": {"guvenli_mod": True}},
    )
    assert r.status_code == 200, r.text
    assert r.json()["guvenli_mod"] is True
    assert mock_start.call_count == 0
    olay_args = mock_cap.call_args_list[0].args[1]
    assert olay_args[0] == "olay" and olay_args[2] == "guvenli_mod_sec"
    assert json.loads(olay_args[olay_args.index("--veri") + 1]) == {"guvenli_mod": True}


def test_pt3_queue_allowed_flags_locks_guvenli_mod(tmp_path, monkeypatch):
    root, _ = _sahte_proje_kur(tmp_path)
    monkeypatch.setattr(queue_route, "_films_root", lambda: root.resolve())
    assert "--guvenli-mod" in queue_route._ALLOWED_QUEUE_FLAGS["cekim"]
    cleaned = queue_route._validate_queue_command(
        ["cekim", "pt-backend-test", "--katman", "orta", "--guvenli-mod"]
    )
    assert "--guvenli-mod" in cleaned


def test_pt3_shoot_dry_run_ve_start_tek_ve_toplu_planda_guvenli_mod_ve_sure(tmp_path, monkeypatch):
    root, film = _sahte_proje_kur(tmp_path)
    olcum = tmp_path / "h3-katman-olcum.json"
    olcum.write_text(
        json.dumps({
            "surum": 1,
            "katmanlar": {
                "orta": {"w": 960, "h": 544, "t2v": 73, "i2v": 73, "kanit": "olculdu", "olcum_modu": "standart"},
                "orta_guvenli": {"w": 960, "h": 544, "t2v": 107, "i2v": 107, "kanit": "olculdu", "olcum_modu": "guvenli"},
            },
        }),
        encoding="utf-8",
    )
    monkeypatch.setenv("SINEMA_H3_OLCUM", str(olcum))
    monkeypatch.setattr(guards, "FILMLER_DIR", root.resolve())
    monkeypatch.setattr(
        shoot_route,
        "read_project_state",
        lambda slug: {
            "brief_gate_error": "",
            "h3_gate_error": "",
            "aspect": "16:9",
            "aspect_specs": {"master_res": "1920x1080", "keyframe_orta_res": "960x544"},
        },
    )
    monkeypatch.setattr(shoot_route, "read_approvals", AsyncMock(return_value={"warnings": [], "gramer": []}))
    monkeypatch.setattr(shoot_route, "closed_for", lambda approvals, gates: [])
    monkeypatch.setattr(
        shoot_route,
        "collect_telemetry",
        AsyncMock(return_value={"ram": {"available_gb": 32.0, "available_measured": True}, "gpu": {"locked": False}}),
    )

    # Dry-run stdout olmadan parca_toplam_sn yolunu test et (hem tek plan hem tum/toplu plan)
    captured_dry = []

    async def fake_run_capture(sub, argv, timeout=30.0):
        captured_dry.append((sub, list(argv)))
        if "--sadece" in argv:
            out = "- sc01_sh01__orta_s101: 96 kare\n"
        else:
            out = "- sc01_sh01__orta_s101: 96 kare\n- sc01_sh02__orta_s101: 96 kare\n"
        return 0, out, ""

    monkeypatch.setattr(shoot_route.runner, "run_capture", fake_run_capture)

    # 1) Tek plan: standart vs guvenli mod
    r_single_std = client.post(
        "/api/projects/pt-backend-test/shoot/dry-run",
        json={"katman": "orta", "sadece": "sc01_sh01", "guvenli_mod": False},
    )
    assert r_single_std.status_code == 200, r_single_std.text
    d_single_std = r_single_std.json()
    assert "--guvenli-mod" not in captured_dry[-1][1]
    assert d_single_std["parca_bilgisi"][0]["tavan_kare"] == 73
    assert d_single_std["parca_bilgisi"][0]["parca_sayisi"] == 2

    r_single_guv = client.post(
        "/api/projects/pt-backend-test/shoot/dry-run",
        json={"katman": "orta", "sadece": "sc01_sh01", "guvenli_mod": True},
    )
    assert r_single_guv.status_code == 200, r_single_guv.text
    d_single_guv = r_single_guv.json()
    assert "--guvenli-mod" in captured_dry[-1][1]
    assert d_single_guv["guvenli_mod"] is True
    assert d_single_guv["olcum_modu"] == "guvenli"
    assert d_single_guv["parca_bilgisi"][0]["tavan_kare"] == 107
    assert d_single_guv["parca_bilgisi"][0]["parca_sayisi"] == 1

    # 2) Tum planlar (toplu): guvenli mod tum planlar icin ayri tavan + ~1.6x sure + --guvenli-mod
    # Ayni 1 parcalik planlarda (2.0 sn = 48 kare <= 73 ve <= 107) guvenli mod suresi ~1.6x daha uzun cikar!
    sl_p = film / "03_previz" / "shotlist.json"
    sl = json.loads(sl_p.read_text(encoding="utf-8"))
    for sh in sl["shots"]:
        sh["duration_s"] = 2.33
    sl_p.write_text(json.dumps(sl), encoding="utf-8")

    r_all_std = client.post(
        "/api/projects/pt-backend-test/shoot/dry-run",
        json={"katman": "orta", "guvenli_mod": False},
    )
    r_all_guv = client.post(
        "/api/projects/pt-backend-test/shoot/dry-run",
        json={"katman": "orta", "guvenli_mod": True},
    )
    assert r_all_std.status_code == 200 and r_all_guv.status_code == 200
    d_all_std, d_all_guv = r_all_std.json(), r_all_guv.json()
    assert "--guvenli-mod" in captured_dry[-1][1]
    assert len(d_all_guv["parca_bilgisi"]) == 2
    assert all(p["tavan_kare"] == 107 for p in d_all_guv["parca_bilgisi"])
    assert d_all_guv["estimated_minutes"] > d_all_std["estimated_minutes"]
    assert round(d_all_guv["estimated_minutes"] / d_all_std["estimated_minutes"], 1) == 1.6

    # 3) shoot/start hem tek plan hem toplu planda --guvenli-mod bayragini runner.start_job'a gecirir
    started = []

    async def fake_start_job(sub, argv, **kwargs):
        started.append((sub, list(argv)))
        return SimpleNamespace(job_id="job-pt3")

    monkeypatch.setattr(shoot_route.runner, "start_job", fake_start_job)

    r_start_single = client.post(
        "/api/projects/pt-backend-test/shoot/start",
        json={
            "katman": "orta",
            "sadece": "sc01_sh01",
            "guvenli_mod": True,
            "confirm_token": d_single_guv["confirm_token"],
        },
    )
    assert r_start_single.status_code == 200, r_start_single.text
    assert "--guvenli-mod" in started[-1][1]
    assert "--sadece" in started[-1][1]

    r_start_all = client.post(
        "/api/projects/pt-backend-test/shoot/start",
        json={
            "katman": "orta",
            "guvenli_mod": True,
            "confirm_token": d_all_guv["confirm_token"],
        },
    )
    assert r_start_all.status_code == 200, r_start_all.text
    assert "--guvenli-mod" in started[-1][1]
    assert "--sadece" not in started[-1][1]


def test_pt3_quality_policy_put_also_returns_katmanlar_guvenli(tmp_path, monkeypatch):
    monkeypatch.setattr(sys_routes, "_USER_CFG_DIR", tmp_path)
    monkeypatch.setattr(sys_routes, "_QUALITY_POLICY_PATH", tmp_path / "quality_policy.json")
    r = client.put(
        "/api/system/quality-policy",
        json={"prova_katman": "orta", "prova_adim": 6, "final_katman": "kilit", "final_adim": 6},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert "katmanlar_guvenli" in body
    assert set(body["katmanlar_guvenli"]) == {"taslak", "orta", "kilit"}


# ================================================================ PT-2


def _make_fake_async_client(outcomes: list, seen_kwargs: list | None = None):
    """httpx.AsyncClient yerine canli ag cagrisi yapmayan sahte istemci."""
    idx = {"n": 0}

    class _FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            if seen_kwargs is not None:
                seen_kwargs.append(kwargs)

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        async def get(self, url, **kwargs):
            i = idx["n"]
            idx["n"] += 1
            item = outcomes[min(i, len(outcomes) - 1)]
            if isinstance(item, BaseException):
                raise item
            return item

    return _FakeAsyncClient


def _ok_models_response(count: int = 6):
    data = [
        {"id": f"mlx/model-{i}", "state": "ready", "capabilities": ["chat", "music"] if i == 0 else ["chat"]}
        for i in range(count)
    ]
    return SimpleNamespace(status_code=200, json=lambda: {"data": data})


def test_pt2_query_mlx_serve_kapaliyken_bayat_veya_sahte_model_donmez_ve_ilk_zaman_asiminda_toparlar(monkeypatch):
    monkeypatch.setattr(telemetry, "is_fsq_available", lambda: False)

    # 1) Baglanti reddedildiginde hemen online=False, model_count=0, models=[] (trust_env=False)
    seen_kwargs = []
    monkeypatch.setattr(
        telemetry.httpx,
        "AsyncClient",
        _make_fake_async_client([httpx.ConnectError("Connection refused")], seen_kwargs),
    )
    res_off = asyncio.run(telemetry.query_mlx_serve())
    assert res_off["online"] is False
    assert res_off["model_count"] == 0
    assert res_off["models"] == []
    assert seen_kwargs and seen_kwargs[0].get("trust_env") is False

    # 2) Ilk yoklamada gecici ReadTimeout -> 1 kez yeniden dener ve yanlis "Kapali" vermez
    monkeypatch.setattr(
        telemetry.httpx,
        "AsyncClient",
        _make_fake_async_client([httpx.ReadTimeout("slow first probe"), _ok_models_response(2)]),
    )
    res_recover = asyncio.run(telemetry.query_mlx_serve())
    assert res_recover["online"] is True
    assert res_recover["model_count"] == 2
    assert len(res_recover["models"]) == 2

    # 3) Ardisik iki ReadTimeout veya HTTP 503 -> online=False, model_count=0, models=[]
    monkeypatch.setattr(
        telemetry.httpx,
        "AsyncClient",
        _make_fake_async_client([httpx.ReadTimeout("t1"), httpx.ReadTimeout("t2")]),
    )
    res_to = asyncio.run(telemetry.query_mlx_serve())
    assert res_to["online"] is False and res_to["model_count"] == 0 and res_to["models"] == []

    monkeypatch.setattr(
        telemetry.httpx,
        "AsyncClient",
        _make_fake_async_client([SimpleNamespace(status_code=503, json=lambda: {"data": [{"id": "x"}]})]),
    )
    res_503 = asyncio.run(telemetry.query_mlx_serve())
    assert res_503["online"] is False and res_503["model_count"] == 0 and res_503["models"] == []


def test_pt2_tum_uclar_tek_ortak_canli_yoklama_ve_no_store_kullanir(monkeypatch):
    monkeypatch.setattr(telemetry, "is_fsq_available", lambda: False)
    monkeypatch.setattr(
        telemetry,
        "read_macos_ram",
        lambda: {"available_gb": 30.0, "available_measured": True, "mlx_serve_rss_gb": 0.0, "h3_preflight_ok": True},
    )
    monkeypatch.setattr(sys_routes, "_probe_ffmpeg_version", lambda: (True, "7.1.1"))

    # Doctor alt sureci bayat "MLX-Serve ok=True (6 model)" dondurse bile canli query_mlx_serve esastir!
    stale_doctor = json.dumps([
        {"seviye": "ZORUNLU", "ad": "python >= 3.10", "ok": True, "detay": "3.12"},
        {"seviye": "ONERILEN", "ad": "MLX-Serve", "ok": True, "detay": "http://127.0.0.1:11234 (6 model; chat, music)"},
        {"seviye": "ONERILEN", "ad": "ACE-Step (music)", "ok": True, "detay": "yuklu"},
    ])
    monkeypatch.setattr(sys_routes.runner, "run_capture", AsyncMock(return_value=(0, stale_doctor, "")))

    # Once acik (6 model), sonra kapali (ConnectError): hicbir uc bayat 6 model dondurmemeli!
    state = {"online": True}

    class _DynamicAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        async def get(self, url, **kwargs):
            if state["online"]:
                return _ok_models_response(6)
            raise httpx.ConnectError("Connection refused")

    monkeypatch.setattr(telemetry.httpx, "AsyncClient", _DynamicAsyncClient)

    def _fake_urlopen(*args, **kwargs):
        raise OSError("Connection refused")

    monkeypatch.setattr(models_scan._modeller.urllib.request, "urlopen", _fake_urlopen)
    monkeypatch.setattr(models_scan._modeller, "hf_cache_names", lambda: [])

    # 1) MLX acikken: telemetry, health, doctor hepsi online=True ve 6 model + Cache-Control: no-store
    r_tel_on = client.get("/api/system/telemetry")
    r_hlth_on = client.get("/api/health")
    r_doc_on = client.get("/api/system/doctor")
    assert r_tel_on.status_code == 200 and r_tel_on.headers.get("cache-control") == "no-store"
    assert r_hlth_on.status_code == 200 and r_hlth_on.headers.get("cache-control") == "no-store"
    assert r_doc_on.status_code == 200 and r_doc_on.headers.get("cache-control") == "no-store"
    assert r_tel_on.json()["mlx_serve"]["online"] is True
    assert r_tel_on.json()["mlx_serve"]["model_count"] == 6
    assert r_hlth_on.json()["mlx_serve"]["online"] is True
    assert r_hlth_on.json()["mlx_serve"]["model_count"] == 6
    assert r_doc_on.json()["mlx_serve"]["online"] is True
    assert r_doc_on.json()["mlx_serve"]["model_count"] == 6

    # 2) MLX kapandiginda: hicbir uc bayat online=True veya model_count>0 dondurmez!
    state["online"] = False
    r_tel_off = client.get("/api/system/telemetry")
    r_hlth_off = client.get("/api/health")
    r_doc_off = client.get("/api/system/doctor")
    r_mod_off = client.get("/api/models")

    assert r_tel_off.headers.get("cache-control") == "no-store"
    assert r_hlth_off.headers.get("cache-control") == "no-store"
    assert r_doc_off.headers.get("cache-control") == "no-store"
    assert r_mod_off.headers.get("cache-control") == "no-store"

    assert r_tel_off.json()["mlx_serve"]["online"] is False
    assert r_tel_off.json()["mlx_serve"]["model_count"] == 0
    assert r_tel_off.json()["mlx_serve"]["models"] == []

    assert r_hlth_off.json()["mlx_serve"]["online"] is False
    assert r_hlth_off.json()["mlx_serve"]["model_count"] == 0

    doc_off = r_doc_off.json()
    assert doc_off["mlx_serve"]["online"] is False
    assert doc_off["mlx_serve"]["model_count"] == 0
    mlx_item = next(i for i in doc_off["items"] if i["ad"] == "MLX-Serve")
    ace_item = next(i for i in doc_off["items"] if i["ad"] == "ACE-Step (music)")
    assert mlx_item["ok"] is False
    assert "6 model" not in mlx_item["detay"]
    assert ace_item["ok"] is False

    mod_off = r_mod_off.json()
    assert mod_off["server_online"] is False
    metin_role = next(c for c in mod_off["roles"] if c["role"] == "metin")
    assert [o for o in metin_role["options"] if not o.get("bulut")] == []  # BL-1a: Google secenekleri ayri


def test_pt2_telemetry_hub_eski_abonelik_sonrasi_bayat_payload_gondermez(monkeypatch):
    """Son abone ayrildiktan sonra MLX kapanirsa yeni abone eski online=True/6 model snapshot'ini almaz."""
    state = {"online": True, "count": 6}

    async def _fake_collect():
        return {"mlx_serve": {"online": state["online"], "model_count": state["count"]}}

    monkeypatch.setattr(sys_routes, "collect_telemetry", _fake_collect)
    hub = sys_routes._TelemetryHub(interval_s=0.05)

    async def _run():
        q1 = hub.subscribe()
        first = await asyncio.wait_for(q1.get(), timeout=1.0)
        assert first["mlx_serve"] == {"online": True, "model_count": 6}
        hub.unsubscribe(q1)
        await asyncio.sleep(0.02)

        # MLX kapandi; yeni abone eski bayat snapshot'i degil taze offline durumu almali!
        state["online"], state["count"] = False, 0
        q2 = hub.subscribe()
        second = await asyncio.wait_for(q2.get(), timeout=1.0)
        assert second["mlx_serve"] == {"online": False, "model_count": 0}
        hub.unsubscribe(q2)
        await hub.stop()

    asyncio.run(_run())

