"""Paket CX / Dilim 3 (CX-3) backend API TDD testleri.

shoot/dry-run ile oto/pilot tahmininin tek kaynaktan (_h3_tahmin.py) birebir esitligini dogrular.
Canli MLX-Serve / GPU / Filmler/ dizinine ASLA dokunmaz.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from gui.backend import guards
from gui.backend.app import app
from gui.backend.config import SINEMA_PY
from gui.backend.routes import shoot as shoot_route
from gui.backend.routes import system as sys_routes

if str(SINEMA_PY.parent) not in sys.path:
    sys.path.insert(0, str(SINEMA_PY.parent))

import _h3_tahmin
import _pickup
import cekim_kuyrugu as ck
import oto
import pilot

client = TestClient(app)


def _proje_kur(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    slug: str = "cx-butce-film",
    shots: list[dict],
    aspect: str = "16:9",
    guvenli_mod: bool | None = None,
    butce: str = "4 saat",
) -> Path:
    root = tmp_path / "Filmler"
    film = root / slug
    (film / "00_brief").mkdir(parents=True)
    (film / "00_brief" / "brief.md").write_text(
        f"# Brief: {slug}\n- Amac: test\n- Sure hedefi: 30 sn\n- Platform ve en-boy orani: YouTube {aspect}\n"
        f"- Gosterim bolgesi: TR\n- GPU butcesi: {butce}\n",
        encoding="utf-8",
    )
    (film / "03_previz" / "keyframes").mkdir(parents=True)
    for s in shots:
        kf = s.get("keyframe")
        if kf:
            p = film / kf
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"png")
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({"aspect": aspect, "territory": "TR", "h3_lisans_kabul": True, "shots": shots}),
        encoding="utf-8",
    )
    onay = {"kip": "otomatik", "onaylar": {}}
    if guvenli_mod is not None:
        onay["guvenli_mod"] = guvenli_mod
    (film / "onaylar.json").write_text(json.dumps(onay), encoding="utf-8")

    monkeypatch.setattr(guards, "FILMLER_DIR", root.resolve())
    kt = ck.katman_coz("orta", aspect)
    monkeypatch.setattr(
        shoot_route,
        "read_project_state",
        lambda _s: {
            "brief_gate_error": "",
            "h3_gate_error": "",
            "aspect": aspect,
            "aspect_specs": {
                "master_res": "1920x1080",
                "keyframe_orta_res": f"{kt['w']}x{kt['h']}",
            },
        },
    )
    monkeypatch.setattr(shoot_route, "read_approvals", AsyncMock(return_value={"warnings": [], "gramer": []}))
    monkeypatch.setattr(shoot_route, "closed_for", lambda approvals, gates: [])
    monkeypatch.setattr(
        shoot_route,
        "collect_telemetry",
        AsyncMock(return_value={"ram": {"available_gb": 32.0, "available_measured": True}, "gpu": {"locked": False}}),
    )
    return film


def test_cx3_backend_shoot_dry_run_ve_oto_3sn_vs_25sn_birebir_esit(tmp_path, monkeypatch):
    """3 sn vs 25 sn (standart ve guvenli mod): shoot/dry-run == oto._durak2_plan, 1.6x cift carpilmaz."""
    monkeypatch.setenv("SINEMA_H3_OLCUM", str(tmp_path / "yok.json"))
    film_kisa = _proje_kur(
        tmp_path,
        monkeypatch,
        slug="cx-kisa",
        shots=[{"id": "sc01_sh01", "engine": "h3", "duration_s": 3.0, "keyframe": "03_previz/keyframes/sc01_sh01.png"}],
    )

    captured = []

    async def fake_run(sub, argv, timeout=30.0):
        captured.append((sub, list(argv)))
        return 0, "- sc01_sh01__orta__s42__p1234567: planlandi\n", ""

    monkeypatch.setattr(shoot_route.runner, "run_capture", fake_run)

    r_kisa_std = client.post("/api/projects/cx-kisa/shoot/dry-run", json={"katman": "orta"})
    assert r_kisa_std.status_code == 200, r_kisa_std.text
    d_kisa_std = r_kisa_std.json()
    _, oto_kisa_std = oto._durak2_plan(film_kisa, "orta", 6)
    assert d_kisa_std["estimated_minutes"] == oto_kisa_std == pytest.approx(9.9, abs=0.1)
    assert d_kisa_std["toplam_parca_sayisi"] == 2
    assert "--guvenli-mod" not in captured[-1][1]

    # 25 sn plan: parca sayisi 11, tahmin 77.8 dk, yeniden deneme ust siniri 105.1 dk
    sl_path = film_kisa / "03_previz" / "shotlist.json"
    sl = json.loads(sl_path.read_text(encoding="utf-8"))
    sl["shots"][0]["duration_s"] = 25.0
    sl_path.write_text(json.dumps(sl), encoding="utf-8")

    r_uzun_std = client.post("/api/projects/cx-kisa/shoot/dry-run", json={"katman": "orta"})
    assert r_uzun_std.status_code == 200, r_uzun_std.text
    d_uzun_std = r_uzun_std.json()
    _, oto_uzun_std = oto._durak2_plan(film_kisa, "orta", 6)
    assert d_uzun_std["estimated_minutes"] == oto_uzun_std == pytest.approx(77.8, abs=0.1)
    assert d_uzun_std["estimated_minutes_with_retakes"] == pytest.approx(105.1, abs=0.1)
    assert d_uzun_std["toplam_parca_sayisi"] == 11

    # Film ayari onaylar.json["guvenli_mod"] = True: istekte guvenli_mod belirtilmese de etkin=True ve komuta --guvenli-mod gecer!
    pilot.olay_isle(film_kisa, "guvenli_mod_sec", {"guvenli_mod": True})
    r_uzun_guv = client.post("/api/projects/cx-kisa/shoot/dry-run", json={"katman": "orta"})
    assert r_uzun_guv.status_code == 200, r_uzun_guv.text
    d_uzun_guv = r_uzun_guv.json()
    _, oto_uzun_guv = oto._durak2_plan(film_kisa, "orta", 6)

    assert d_uzun_guv["guvenli_mod"] is True
    assert d_uzun_guv["olcum_modu"] == "guvenli"
    assert "--guvenli-mod" in captured[-1][1]
    assert d_uzun_guv["estimated_minutes"] == oto_uzun_guv
    assert d_uzun_guv["estimated_minutes"] / d_uzun_std["estimated_minutes"] == pytest.approx(1.6, abs=0.05)

    # shoot/start da film ayari onaylar.json["guvenli_mod"]=True ile ayni --guvenli-mod komutunu calistirir
    started = []

    async def fake_start_job(sub, argv, **kwargs):
        started.append((sub, list(argv)))
        return type("Job", (), {"job_id": "job-cx3"})()

    monkeypatch.setattr(shoot_route.runner, "start_job", fake_start_job)
    r_start = client.post(
        "/api/projects/cx-kisa/shoot/start",
        json={"katman": "orta", "confirm_token": d_uzun_guv["confirm_token"]},
    )
    assert r_start.status_code == 200, r_start.text
    assert "--guvenli-mod" in started[-1][1]


def test_cx3_backend_gercek_cekim_cli_dry_run_ile_oto_birebir_esit(tmp_path, monkeypatch):
    """Subprocess mock olmadan gercek `cekim --dry-run` ile `shoot/dry-run` ve `oto._durak2_plan` 3 sn vs 25 sn esitligi."""
    monkeypatch.setenv("SINEMA_H3_OLCUM", str(tmp_path / "yok.json"))
    film = _proje_kur(
        tmp_path,
        monkeypatch,
        slug="cx-real-cli",
        shots=[{"id": "sc01_sh01", "engine": "h3", "duration_s": 3.0, "action": "walks slowly",
                "keyframe": "03_previz/keyframes/sc01_sh01.png"}],
    )
    (film / "continuity.json").write_text(
        json.dumps({"characters": {}, "locations": {}, "objects": {}, "time_of_day": {}}),
        encoding="utf-8",
    )

    r3 = client.post("/api/projects/cx-real-cli/shoot/dry-run", json={"katman": "orta"})
    assert r3.status_code == 200, r3.text
    d3 = r3.json()
    _, oto_3 = oto._durak2_plan(film, "orta", 6)
    assert d3["ok"] is True
    assert d3["estimated_minutes"] == oto_3 == pytest.approx(9.9, abs=0.1)

    sl_path = film / "03_previz" / "shotlist.json"
    sl = json.loads(sl_path.read_text(encoding="utf-8"))
    sl["shots"][0]["duration_s"] = 25.0
    sl_path.write_text(json.dumps(sl), encoding="utf-8")

    r25 = client.post("/api/projects/cx-real-cli/shoot/dry-run", json={"katman": "orta"})
    assert r25.status_code == 200, r25.text
    d25 = r25.json()
    _, oto_25 = oto._durak2_plan(film, "orta", 6)
    assert d25["ok"] is True
    assert d25["estimated_minutes"] == oto_25 == pytest.approx(77.8, abs=0.1)
    assert d25["estimated_minutes_with_retakes"] == pytest.approx(105.1, abs=0.1)


def test_cx3_backend_pickup_chain_explicit_frames_ve_aspect_eslesmesi(tmp_path, monkeypatch):
    monkeypatch.setenv("SINEMA_H3_OLCUM", str(tmp_path / "yok.json"))
    film = _proje_kur(
        tmp_path,
        monkeypatch,
        slug="cx-complex",
        aspect="21:9",
        shots=[
            {"id": "sc01_sh01", "engine": "h3", "frames": 124, "chain_from": "sc00_sh01", "seeds": [42, 7]},
        ],
    )
    async def fake_run(sub, argv, timeout=30.0):
        if "--sadece" in argv:
            out = "- sc01_sh01__orta__s42__p1: plan\n- sc01_sh01__orta__s7__p1: plan\n"
        else:
            out = "- sc01_sh01__orta__s42__p1: plan\n- sc01_sh01__orta__s7__p1: plan\n- sc01_sh01_pk01__orta__s42__p2: plan\n"
        return 0, out, ""

    monkeypatch.setattr(shoot_route.runner, "run_capture", fake_run)

    # 1) Pickup haric tek plan (explicit frames=124, chain_from, 2 seed, 21:9): shoot/dry-run == oto._durak2_plan
    r_tek = client.post("/api/projects/cx-complex/shoot/dry-run", json={"katman": "orta", "sadece": "sc01_sh01"})
    assert r_tek.status_code == 200, r_tek.text
    d_tek = r_tek.json()
    _, oto_tek_dk = oto._durak2_plan(film, "orta", 6)
    assert d_tek["layer_resolution"] == "1152x480"
    assert d_tek["parca_bilgisi"][0]["gercek_kare"] == 124
    assert d_tek["parca_bilgisi"][0]["init"] is True
    assert d_tek["estimated_minutes"] == _h3_tahmin.h3_plani_tahmin(film, "orta", sadece="sc01_sh01")["toplam_dk"]

    # 2) Acik pickup dahil tam dry-run: shoot/dry-run == _h3_tahmin == oto._durak2_plan == oto._gpu_kalemleri
    _pickup.pickup_ekle(film, "sc01_sh01", "reaction", "tepki plani", hedef_sure_s=4.0)

    r = client.post("/api/projects/cx-complex/shoot/dry-run", json={"katman": "orta"})
    assert r.status_code == 200, r.text
    d = r.json()
    t_all = _h3_tahmin.h3_plani_tahmin(film, "orta")
    plan_all, oto_all_dk = oto._durak2_plan(film, "orta", 6)
    h3_args_all = next(a for ad, k, a in plan_all if ad == "h3_cekim" and k == "cekim")
    assert h3_args_all[h3_args_all.index("--sadece") + 1] == "sc01_sh01,sc01_sh01_pk01"
    kalem_all = oto._gpu_kalemleri(film, plan_all, ["sc01_sh01", "sc01_sh01_pk01"], "orta")

    assert d["layer_resolution"] == "1152x480"
    assert d["estimated_minutes"] == t_all["toplam_dk"] == oto_all_dk == kalem_all[0][1]
    assert d["estimated_minutes"] > d_tek["estimated_minutes"]
    assert oto_tek_dk == d_tek["estimated_minutes"]
    by_id = {p["shot_id"]: p for p in d["parca_bilgisi"]}
    assert set(by_id) == {"sc01_sh01", "sc01_sh01_pk01"}
    assert by_id["sc01_sh01"]["gercek_kare"] == 124
    assert by_id["sc01_sh01"]["init"] is True
    assert by_id["sc01_sh01_pk01"]["pickup"] is True
    assert by_id["sc01_sh01_pk01"]["init"] is False


def test_cx3_backend_gecersiz_frames_dry_run_hata_doner_ve_token_vermez(tmp_path, monkeypatch):
    """Subprocess mock 0 donse bile gecersiz frames sessizce atlanmaz ve confirm_token verilmez."""
    monkeypatch.setenv("SINEMA_H3_OLCUM", str(tmp_path / "yok.json"))
    _proje_kur(
        tmp_path,
        monkeypatch,
        slug="cx-bad-frames",
        shots=[{"id": "sc01_sh01", "engine": "h3", "frames": 50}],
    )
    monkeypatch.setattr(shoot_route.runner, "run_capture", AsyncMock(return_value=(0, "", "")))

    r = client.post("/api/projects/cx-bad-frames/shoot/dry-run", json={"katman": "orta"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["ok"] is False
    assert d["gates_ok"] is False
    assert d["confirm_token"] is None
    assert d["plan_hatalari"] and "sc01_sh01" in d["plan_hatalari"][0]


def test_cx3_backend_katmanlar_guvenli_yalniz_sunum_hesap_python_tablosundan(tmp_path, monkeypatch):
    """quality-policy katmanlar_guvenli sunumu ck.katman_tablosu ile uyumludur; hesap Python tablosundan yapilir."""
    olcum = tmp_path / "h3-katman-olcum.json"
    olcum.write_text(
        json.dumps({
            "surum": 1,
            "katmanlar": {
                "orta_guvenli": {"w": 960, "h": 544, "t2v": 73, "i2v": 107, "kanit": "olculdu", "olcum_modu": "guvenli"},
            },
        }),
        encoding="utf-8",
    )
    monkeypatch.setenv("SINEMA_H3_OLCUM", str(olcum))
    monkeypatch.setattr(sys_routes, "_USER_CFG_DIR", tmp_path)
    monkeypatch.setattr(sys_routes, "_QUALITY_POLICY_PATH", tmp_path / "quality_policy.json")

    r_pol = client.get("/api/system/quality-policy")
    assert r_pol.status_code == 200
    assert r_pol.json()["katmanlar_guvenli"] == ck.katman_tablosu(api_bicimi=True, guvenli_mod=True)
