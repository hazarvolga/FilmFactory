"""CS-1d API sozlesmesi: GET /api/system/quality-policy katmanlar tablosu ve h3-katman-olcum.json entegrasyonu."""
from __future__ import annotations

import json

from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import system as sys_routes

client = TestClient(app)


def test_quality_policy_katmanlar_varsayilan_sozlesme(tmp_path, monkeypatch):
    monkeypatch.setattr(sys_routes, "_USER_CFG_DIR", tmp_path)
    monkeypatch.setattr(sys_routes, "_QUALITY_POLICY_PATH", tmp_path / "quality_policy.json")
    monkeypatch.setenv("SINEMA_H3_OLCUM", str(tmp_path / "yok.json"))

    r = client.get("/api/system/quality-policy")
    assert r.status_code == 200
    body = r.json()
    assert body["prova_katman"] == "kilit"
    assert body["prova_adim"] == 8
    assert body["final_katman"] == "kilit"
    assert body["final_adim"] == 8
    assert body["katmanlar"] == {
        "taslak": {"w": 640, "h": 384, "t2v": 209, "i2v": 192, "kanit": "olculdu", "olcum_modu": "standart"},
        "orta": {"w": 960, "h": 544, "t2v": 56, "i2v": 56, "kanit": "olculmedi", "olcum_modu": "standart"},
        "kilit": {"w": 1344, "h": 768, "t2v": 56, "i2v": 56, "kanit": "olculdu", "olcum_modu": "standart"},
    }


def test_quality_policy_katmanlar_olcum_dosyasini_yansitir(tmp_path, monkeypatch):
    monkeypatch.setattr(sys_routes, "_USER_CFG_DIR", tmp_path)
    monkeypatch.setattr(sys_routes, "_QUALITY_POLICY_PATH", tmp_path / "quality_policy.json")
    olcum = tmp_path / "h3-katman-olcum.json"
    olcum.write_text(
        json.dumps({
            "surum": 1,
            "katmanlar": {
                "orta": {"w": 960, "h": 544, "t2v": 107, "i2v": 90, "kanit": "olculdu"},
            },
        }),
        encoding="utf-8",
    )
    monkeypatch.setenv("SINEMA_H3_OLCUM", str(olcum))

    r = client.get("/api/system/quality-policy")
    assert r.status_code == 200
    katmanlar = r.json()["katmanlar"]
    assert katmanlar["orta"] == {"w": 960, "h": 544, "t2v": 107, "i2v": 90, "kanit": "olculdu", "olcum_modu": "standart"}
    assert katmanlar["taslak"]["kanit"] == "olculdu"
    assert katmanlar["kilit"]["kanit"] == "olculdu"
