from __future__ import annotations

import types

from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import system as sys_routes


def test_cloud_apis_save_mask_test_and_delete(tmp_path, monkeypatch):
    monkeypatch.setattr(sys_routes, "_USER_CFG_DIR", tmp_path)
    monkeypatch.setattr(sys_routes, "_CLOUD_APIS_PATH", tmp_path / "cloud_apis.json")
    monkeypatch.delenv("MINIMAX_API_KEY", raising=False)
    monkeypatch.setattr(
        sys_routes,
        "_import_bulut_motor",
        lambda: types.SimpleNamespace(
            test_baglanti=lambda provider: {"ok": True, "provider": provider, "message": f"{provider} HTTP 200 OK"}
        ),
    )

    client = TestClient(app)
    r0 = client.get("/api/system/cloud-apis")
    assert r0.status_code == 200
    providers = {p["id"]: p for p in r0.json()["providers"]}
    assert "minimax_h3" in providers
    assert "google_ai" in providers
    assert "colab_a100" in providers
    assert providers["minimax_h3"]["configured"] is False

    secret = "mm_test_secret_key_987654"
    r1 = client.put("/api/system/cloud-apis/minimax_h3", json={"api_key": secret})
    assert r1.status_code == 200
    body = r1.json()
    mm = next(p for p in body["providers"] if p["id"] == "minimax_h3")
    assert mm["configured"] is True
    assert mm["source"] == "saved"
    assert mm["masked_key"] == "••••7654"
    assert secret not in r1.text  # raw key must NEVER be echoed back

    r_test = client.post("/api/system/cloud-apis/minimax_h3/test")
    assert r_test.status_code == 200
    assert r_test.json()["ok"] is True
    assert secret not in r_test.text

    r_del = client.delete("/api/system/cloud-apis/minimax_h3")
    assert r_del.status_code == 200
    mm_after = next(p for p in r_del.json()["providers"] if p["id"] == "minimax_h3")
    assert mm_after["configured"] is False


def test_quality_policy_persists_and_enforces_step_guard(tmp_path, monkeypatch):
    monkeypatch.setattr(sys_routes, "_USER_CFG_DIR", tmp_path)
    monkeypatch.setattr(sys_routes, "_QUALITY_POLICY_PATH", tmp_path / "quality_policy.json")

    client = TestClient(app)
    r0 = client.get("/api/system/quality-policy")
    assert r0.status_code == 200
    body0 = r0.json()
    assert {k: body0[k] for k in ("prova_katman", "prova_adim", "final_katman", "final_adim")} == {
        "prova_katman": "kilit",
        "prova_adim": 8,
        "final_katman": "kilit",
        "final_adim": 8,
    }
    assert set(body0["katmanlar"]) == {"taslak", "orta", "kilit"}

    # 4 steps on non-taslak must auto-upgrade to 6
    r1 = client.put(
        "/api/system/quality-policy",
        json={"prova_katman": "kilit", "prova_adim": 4, "final_katman": "kilit", "final_adim": 8},
    )
    assert r1.status_code == 200
    assert r1.json()["prova_adim"] == 6
    assert client.get("/api/system/quality-policy").json()["prova_katman"] == "kilit"
