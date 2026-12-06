"""CS-1d + DZ-16: POST /api/projects/{slug}/shoot/dry-run parca_bilgisi, katman_kanit ve parca bazli sure tahmini."""
from __future__ import annotations

import json
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import shoot as shoot_route
from gui.backend.tests.film_root import NEW_FILM, ROOT

client = TestClient(app)


def test_shoot_dry_run_parca_bilgisi_katman_kanit_ve_dz16_sure_araligi(tmp_path, monkeypatch):
    monkeypatch.setenv("SINEMA_H3_OLCUM", str(tmp_path / "yok.json"))
    sl_path = ROOT / NEW_FILM / "03_previz" / "shotlist.json"
    eski = sl_path.read_text(encoding="utf-8")
    veri = json.loads(eski)
    # 4.0 sn -> orta katmanda (tavan 56) 2 parca; 2.0 sn -> tek parca
    veri["shots"][0]["duration_s"] = 4.0
    veri["shots"][1]["duration_s"] = 2.0
    try:
        sl_path.write_text(json.dumps(veri), encoding="utf-8")
        r = client.post(f"/api/projects/{NEW_FILM}/shoot/dry-run", json={"katman": "orta"})
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["katman_kanit"] == "olculmedi"
        assert isinstance(data["parca_bilgisi"], list) and len(data["parca_bilgisi"]) == 2
        by_id = {p["shot_id"]: p for p in data["parca_bilgisi"]}

        s1 = by_id["sc01_sh01"]
        for k in ("shot_id", "duration_s", "gercek_sure_sn", "gercek_kare", "tavan_kare",
                  "parca_sayisi", "parca_sure_sn", "kirpildi", "parcalandi", "kanit"):
            assert k in s1
        assert s1["duration_s"] == 4.0
        assert s1["parca_sayisi"] == 2
        assert s1["parcalandi"] is True
        assert s1["kirpildi"] is False
        assert s1["tavan_kare"] == 56
        assert s1["gercek_kare"] == 96
        assert s1["kanit"] == "olculmedi"

        s2 = by_id["sc01_sh02"]
        assert s2["parca_sayisi"] == 1
        assert s2["parcalandi"] is False

        # DZ-16: toplam parca sayisi 3, sure araligi (min_dk < max_dk) doner
        assert data["toplam_parca_sayisi"] == 3
        assert data["estimated_minutes"] > 0
        assert data["estimated_minutes_with_retakes"] > data["estimated_minutes"]
        assert data["estimated_range_minutes"] == {
            "min_dk": data["estimated_minutes"],
            "max_dk": data["estimated_minutes_with_retakes"],
        }
    finally:
        sl_path.write_text(eski, encoding="utf-8")


def test_shoot_dry_run_olculmus_katmanda_kanit_olculdu_ve_tavan_yansitilir(tmp_path, monkeypatch):
    olcum = tmp_path / "h3-katman-olcum.json"
    olcum.write_text(
        json.dumps({
            "surum": 1,
            "katmanlar": {
                "orta": {"w": 960, "h": 544, "t2v": 107, "i2v": 107, "kanit": "olculdu"},
            },
        }),
        encoding="utf-8",
    )
    monkeypatch.setenv("SINEMA_H3_OLCUM", str(olcum))
    sl_path = ROOT / NEW_FILM / "03_previz" / "shotlist.json"
    eski = sl_path.read_text(encoding="utf-8")
    veri = json.loads(eski)
    veri["shots"][0]["duration_s"] = 4.0  # 96 kare <= 107 tavan -> tek parca!
    try:
        sl_path.write_text(json.dumps(veri), encoding="utf-8")
        r = client.post(f"/api/projects/{NEW_FILM}/shoot/dry-run", json={"katman": "orta", "sadece": "sc01_sh01"})
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["katman_kanit"] == "olculdu"
        assert data["estimate_measured"] is True
        assert len(data["parca_bilgisi"]) == 1
        s1 = data["parca_bilgisi"][0]
        assert s1["tavan_kare"] == 107
        assert s1["parca_sayisi"] == 1
        assert s1["parcalandi"] is False
        assert s1["kanit"] == "olculdu"
    finally:
        sl_path.write_text(eski, encoding="utf-8")


def test_shoot_dry_run_dz16_sabit_6_dk_yerine_parca_sayisindan_tahmin_yapar(tmp_path, monkeypatch):
    """Subprocess cikisinda tahmini satiri olmasa bile sabit plan*6 dk yerine parca sayisi kullanilir."""
    monkeypatch.setenv("SINEMA_H3_OLCUM", str(tmp_path / "yok.json"))
    sl_path = ROOT / NEW_FILM / "03_previz" / "shotlist.json"
    eski = sl_path.read_text(encoding="utf-8")
    veri = json.loads(eski)
    veri["shots"][0]["duration_s"] = 4.0  # orta katmanda 2 parca (56 + 56 i2v)
    try:
        sl_path.write_text(json.dumps(veri), encoding="utf-8")
        orig_run = shoot_route.runner.run_capture

        async def _run(subcommand, args, **kw):
            if subcommand == "cekim":
                return (0, "- sc01_sh01__orta__s42__p1234567: 96 kare\n", "")
            return await orig_run(subcommand, args, **kw)

        monkeypatch.setattr(shoot_route.runner, "run_capture", _run)
        r = client.post(f"/api/projects/{NEW_FILM}/shoot/dry-run", json={"katman": "orta", "sadece": "sc01_sh01"})
        assert r.status_code == 200, r.text
        data = r.json()
        # Eski sabit 1 * 6.0 = 6.0 dk yerine 2 parca tahmini (> 10 dk)
        assert data["estimated_minutes"] > 10.0
        assert data["estimated_minutes_with_retakes"] > data["estimated_minutes"]
    finally:
        sl_path.write_text(eski, encoding="utf-8")


def test_shoot_dry_run_red_tohumunu_otomatik_haric_tutar(tmp_path, monkeypatch):
    """CS-2d: take-log.csv'de RED/takildi gecmisi olan tohum elle --seed verilmedikce tekrar secilmez."""
    monkeypatch.setenv("SINEMA_H3_OLCUM", str(tmp_path / "yok.json"))
    film_dir = ROOT / NEW_FILM
    sl_path = film_dir / "03_previz" / "shotlist.json"
    log_path = film_dir / "04_cekim" / "take-log.csv"
    eski_sl = sl_path.read_text(encoding="utf-8")
    eski_log = log_path.read_text(encoding="utf-8") if log_path.exists() else None
    veri = json.loads(eski_sl)
    veri["shots"][0]["seeds"] = [433297]
    try:
        sl_path.write_text(json.dumps(veri), encoding="utf-8")
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_text(
            "zaman,shot,katman,genislik,yukseklik,kare,seed,prompt_hash,baslangic_karesi,sure_sn,kapi,gurultu,orta_akis,take,karar,not,hata_sinifi,izlendi\n"
            "2026-12-06T12:00:00,sc01_sh01,taslak,640,384,56,433297,abc1234,,60,RED,2.1,0.01,sc01_sh01__taslak__s433297__pabc1234,RED,,donuk,\n",
            encoding="utf-8",
        )
        r = client.post(f"/api/projects/{NEW_FILM}/shoot/dry-run", json={"katman": "taslak", "sadece": "sc01_sh01"})
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["takes_planned"]
        assert "__s433297__" not in data["takes_planned"][0]["take"]
        assert 433297 in data["parca_bilgisi"][0]["haric_tohumlar"]
        assert 433297 not in data["parca_bilgisi"][0]["secilen_tohumlar"]

        # Kullanici elle --seed verirse saygi duyulur
        r_elle = client.post(
            f"/api/projects/{NEW_FILM}/shoot/dry-run",
            json={"katman": "taslak", "sadece": "sc01_sh01", "seed": "433297"},
        )
        assert r_elle.status_code == 200, r_elle.text
        assert "__s433297__" in r_elle.json()["takes_planned"][0]["take"]
    finally:
        sl_path.write_text(eski_sl, encoding="utf-8")
        if eski_log is None:
            log_path.unlink(missing_ok=True)
        else:
            log_path.write_text(eski_log, encoding="utf-8")
