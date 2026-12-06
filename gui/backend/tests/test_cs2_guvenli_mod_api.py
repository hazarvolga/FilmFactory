"""paket-cs2 backend API TDD testleri: --guvenli-mod, olcum_modu ve katmanlar_guvenli."""
from __future__ import annotations

import json

from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import queue as queue_route
from gui.backend.routes import shoot as shoot_route
from gui.backend.routes import system as sys_routes
from gui.backend.tests.film_root import NEW_FILM, ROOT

client = TestClient(app)


def test_queue_cekim_komutunda_guvenli_mod_bayragina_izin_verir():
    cleaned = queue_route._validate_queue_command(
        ["cekim", NEW_FILM, "--katman", "orta", "--guvenli-mod"]
    )
    assert "--guvenli-mod" in cleaned


def test_shoot_build_argv_guvenli_mod_bayragini_yalniz_istendiginde_ekler():
    argv_std = shoot_route._build_shoot_argv(NEW_FILM, shoot_route.ShootRequest(katman="orta"))
    assert "--guvenli-mod" not in argv_std

    argv_guv = shoot_route._build_shoot_argv(NEW_FILM, shoot_route.ShootRequest(katman="orta", guvenli_mod=True))
    assert "--guvenli-mod" in argv_guv


def test_quality_policy_olcum_modu_ve_guvenli_katmanlari_gosterir(tmp_path, monkeypatch):
    monkeypatch.setattr(sys_routes, "_USER_CFG_DIR", tmp_path)
    monkeypatch.setattr(sys_routes, "_QUALITY_POLICY_PATH", tmp_path / "quality_policy.json")
    olcum = tmp_path / "h3-katman-olcum.json"
    olcum.write_text(
        json.dumps({
            "surum": 1,
            "katmanlar": {
                "orta": {"w": 960, "h": 544, "t2v": 73, "i2v": 56, "kanit": "olculdu", "olcum_modu": "standart"},
                "orta_guvenli": {"w": 960, "h": 544, "t2v": 107, "i2v": 90, "kanit": "olculdu", "olcum_modu": "guvenli"},
            },
        }),
        encoding="utf-8",
    )
    monkeypatch.setenv("SINEMA_H3_OLCUM", str(olcum))

    r = client.get("/api/system/quality-policy")
    assert r.status_code == 200
    body = r.json()
    assert set(body["katmanlar"]) == {"taslak", "orta", "kilit"}
    assert body["katmanlar"]["orta"] == {
        "w": 960,
        "h": 544,
        "t2v": 73,
        "i2v": 56,
        "kanit": "olculdu",
        "olcum_modu": "standart",
    }
    assert body["katmanlar_guvenli"]["orta"] == {
        "w": 960,
        "h": 544,
        "t2v": 107,
        "i2v": 90,
        "kanit": "olculdu",
        "olcum_modu": "guvenli",
    }
    assert body["katmanlar_guvenli"]["taslak"]["olcum_modu"] == "guvenli"
    assert body["katmanlar_guvenli"]["taslak"]["kanit"] == "olculmedi"


def test_shoot_dry_run_guvenli_mod_ayri_tavan_ve_olcum_modu_dondurur(tmp_path, monkeypatch):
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
    sl_path = ROOT / NEW_FILM / "03_previz" / "shotlist.json"
    eski = sl_path.read_text(encoding="utf-8")
    veri = json.loads(eski)
    veri["shots"][0]["duration_s"] = 4.0  # 96 kare: standart orta (73) -> 2 parca; guvenli orta (107) -> 1 parca!
    try:
        sl_path.write_text(json.dumps(veri), encoding="utf-8")

        r_std = client.post(
            f"/api/projects/{NEW_FILM}/shoot/dry-run",
            json={"katman": "orta", "sadece": "sc01_sh01", "guvenli_mod": False},
        )
        assert r_std.status_code == 200, r_std.text
        d_std = r_std.json()
        assert d_std["guvenli_mod"] is False
        assert d_std["olcum_modu"] == "standart"
        assert d_std["katman_kanit"] == "olculdu"
        assert d_std["parca_bilgisi"][0]["tavan_kare"] == 73
        assert d_std["parca_bilgisi"][0]["parca_sayisi"] == 2
        assert d_std["parca_bilgisi"][0]["olcum_modu"] == "standart"

        r_guv = client.post(
            f"/api/projects/{NEW_FILM}/shoot/dry-run",
            json={"katman": "orta", "sadece": "sc01_sh01", "guvenli_mod": True},
        )
        assert r_guv.status_code == 200, r_guv.text
        d_guv = r_guv.json()
        assert d_guv["guvenli_mod"] is True
        assert d_guv["olcum_modu"] == "guvenli"
        assert d_guv["katman_kanit"] == "olculdu"
        assert d_guv["estimate_measured"] is True
        assert d_guv["parca_bilgisi"][0]["tavan_kare"] == 107
        assert d_guv["parca_bilgisi"][0]["parca_sayisi"] == 1
        assert d_guv["parca_bilgisi"][0]["olcum_modu"] == "guvenli"
    finally:
        sl_path.write_text(eski, encoding="utf-8")
