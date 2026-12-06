"""CS-2c TDD testleri: wired+sikistirici+takas bellek kapisi ve POST /api/system/mlx/restart."""
from __future__ import annotations

import asyncio
import subprocess
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from gui.backend import guards, telemetry
from gui.backend.app import app
from gui.backend.routes import system as sys_routes

client = TestClient(app)

VM_STAT_SAGLIKLI = """Mach Virtual Memory Statistics: (page size of 16384 bytes)
Pages free:                              1200000.
Pages active:                             400000.
Pages inactive:                           700000.
Pages speculative:                        100000.
Pages wired down:                         500000.
Pages occupied by compressor:              65536.
"""

VM_STAT_BASKILI = """Mach Virtual Memory Statistics: (page size of 16384 bytes)
Pages free:                              1200000.
Pages active:                             200000.
Pages inactive:                           700000.
Pages speculative:                        100000.
Pages wired down:                        1200000.
Pages occupied by compressor:             400000.
"""


def _sahte_sys_run(vm_stat: str, swapusage: str):
    def run(argv, **_k):
        if argv[0] == "sysctl" and "hw.memsize" in argv:
            return subprocess.CompletedProcess(argv, 0, stdout=str(48 * 1024 ** 3), stderr="")
        if argv[0] == "sysctl" and "vm.swapusage" in argv:
            return subprocess.CompletedProcess(argv, 0, stdout=swapusage, stderr="")
        if argv[0] == "vm_stat":
            return subprocess.CompletedProcess(argv, 0, stdout=vm_stat, stderr="")
        if argv[0] == "ps":
            return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")
        raise AssertionError(f"beklenmeyen komut: {argv}")
    return run


def test_telemetri_wired_compressed_ve_swap_alanlarini_okur(monkeypatch):
    monkeypatch.setattr(
        telemetry.subprocess,
        "run",
        _sahte_sys_run(
            VM_STAT_SAGLIKLI,
            "vm.swapusage: total = 4096.00M  used = 1024.00M  free = 3072.00M  (encrypted)\n",
        ),
    )
    ram = telemetry.read_macos_ram()
    assert ram["available_measured"] is True
    assert ram["available_gb"] > 24.0
    assert ram["wired_gb"] == pytest.approx((500000 * 16384) / (1024 ** 3), abs=0.1)
    assert ram["compressed_gb"] == pytest.approx(1.0, abs=0.1)
    assert ram["swap_total_gb"] == pytest.approx(4.0, abs=0.1)
    assert ram["swap_used_gb"] == pytest.approx(1.0, abs=0.1)
    assert ram["h3_preflight_ok"] is True


def test_yuksek_wired_ve_sikistirici_bos_ram_yeterli_olsa_da_h3_engeller(monkeypatch):
    monkeypatch.setattr(
        telemetry.subprocess,
        "run",
        _sahte_sys_run(
            VM_STAT_BASKILI,
            "vm.swapusage: total = 4096.00M  used = 1024.00M  free = 3072.00M  (encrypted)\n",
        ),
    )
    ram = telemetry.read_macos_ram()
    assert ram["available_gb"] >= guards.H3_MIN_FREE_GB
    assert ram["wired_gb"] + ram["compressed_gb"] > guards.H3_MAX_WIRED_COMPRESSED_GB
    assert ram["h3_preflight_ok"] is False
    assert ram["h3_warning"] and "wired" in ram["h3_warning"].lower()
    assert "sıkıştırıcı" in ram["h3_warning"].lower()
    assert "—" not in ram["h3_warning"]

    with pytest.raises(HTTPException) as exc:
        guards.check_ram_preflight({"ram": ram}, h3=True)
    assert exc.value.status_code == 412
    assert "wired" in exc.value.detail.lower()
    assert "sıkıştırıcı" in exc.value.detail.lower()
    assert "takas" in exc.value.detail.lower()


def test_yuksek_takas_h3_on_kontrolunu_engeller(monkeypatch):
    monkeypatch.setattr(
        telemetry.subprocess,
        "run",
        _sahte_sys_run(
            VM_STAT_SAGLIKLI,
            "vm.swapusage: total = 12.00G  used = 9.50G  free = 2.50G  (encrypted)\n",
        ),
    )
    ram = telemetry.read_macos_ram()
    assert ram["swap_used_gb"] == pytest.approx(9.5, abs=0.1)
    assert ram["swap_total_gb"] == pytest.approx(12.0, abs=0.1)
    assert ram["h3_preflight_ok"] is False
    with pytest.raises(HTTPException) as exc:
        guards.check_ram_preflight({"ram": ram}, h3=True)
    assert exc.value.status_code == 412
    assert "9.5" in exc.value.detail
    assert "takas" in exc.value.detail.lower()


def test_mlx_restart_kilit_kurali_ve_yeniden_baslatma_akisi(monkeypatch):
    coord = guards.GPUJobCoordinator()
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
    monkeypatch.setattr(coord, "_read_lockfile", lambda: None)
    monkeypatch.setattr(sys_routes, "gpu_coordinator", coord)
    monkeypatch.setattr(sys_routes, "_MLX_RESTART_LAUNCH_WAIT_S", 0.0)
    monkeypatch.setattr(sys_routes, "_MLX_RESTART_POLL_S", 0.0)

    komutlar: list[list[str]] = []

    def _sahte_run(cmd, **_k):
        komutlar.append(list(cmd))
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    monkeypatch.setattr(sys_routes.subprocess, "run", _sahte_run)
    rss_degerleri = iter([18.4, 0.0, 1.2, 1.2])
    monkeypatch.setattr(sys_routes, "_current_mlx_rss_gb", lambda: next(rss_degerleri, 1.2))
    monkeypatch.setattr(
        sys_routes,
        "collect_telemetry",
        AsyncMock(return_value={
            "ram": {
                "available_gb": 34.0,
                "wired_gb": 9.0,
                "compressed_gb": 0.5,
                "swap_used_gb": 0.4,
                "swap_total_gb": 4.0,
                "mlx_serve_rss_gb": 1.2,
            }
        }),
    )

    asyncio.run(coord.acquire("gpu-1", "Cekim: test", kind="gpu"))
    try:
        # Kilitliyken force=false -> 409, hicbir komut calismaz
        r409 = client.post("/api/system/mlx/restart", json={})
        assert r409.status_code == 409
        assert komutlar == []

        # force=true -> quit + open -a MLX-Serve
        r200 = client.post("/api/system/mlx/restart", params={"force": "true"}, json={})
        assert r200.status_code == 200, r200.text
        veri = r200.json()
        assert veri["ok"] is True
        assert veri["mlx_rss_before_gb"] == 18.4
        assert veri["mlx_rss_after_gb"] == 1.2
        assert "telemetry" in veri
        assert komutlar[0][:2] == ["osascript", "-e"]
        assert "MLX-Serve" in komutlar[0][2] and "quit" in komutlar[0][2]
        assert komutlar[1] == ["open", "-a", "MLX-Serve"]
        # 8756 ve 5182 asla dokunulmaz
        tum_metin = " ".join(" ".join(c) for c in komutlar)
        assert "8756" not in tum_metin and "5182" not in tum_metin
    finally:
        coord.release("gpu-1")
