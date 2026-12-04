"""Paket1 fix 3: RAM olculemezse telemetri H3'u "guvenli" gostermez; formul skill BELLEK kapisiyla ayni."""
from __future__ import annotations

import subprocess

import pytest
from fastapi import HTTPException

from gui.backend import guards, telemetry
from gui.backend.routes import shoot

VM_STAT = """Mach Virtual Memory Statistics: (page size of 16384 bytes)
Pages free:                              196608.
Pages active:                           1000000.
Pages inactive:                          393216.
Pages speculative:                        65536.
Pages wired down:                        500000.
Pages purgeable:                         131072.
"""


def _sahte_run(vm_stat: str | None):
    """sysctl/vm_stat/ps yerine sahte; bilinmeyen komut testi dusurur (gercek surec asla calismaz)."""
    def run(argv, **_k):
        ad = argv[0]
        if ad == "sysctl":
            return subprocess.CompletedProcess(argv, 0, stdout=str(48 * 1024 ** 3), stderr="")
        if ad == "vm_stat":
            if vm_stat is None:
                raise OSError("vm_stat yok")
            return subprocess.CompletedProcess(argv, 0, stdout=vm_stat, stderr="")
        if ad == "ps":
            return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")
        raise AssertionError(f"beklenmeyen komut: {argv}")
    return run


def test_formul_purgeable_saymaz(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(telemetry.subprocess, "run", _sahte_run(VM_STAT))
    ram = telemetry.read_macos_ram()
    assert ram["available_gb"] == pytest.approx(10.0)   # free + inactive + speculative
    assert ram["available_measured"] is True


@pytest.mark.parametrize("vm", [None, "beklenmeyen cikti"])
def test_olculemezse_h3_guvenli_gorunmez(monkeypatch: pytest.MonkeyPatch, vm):
    monkeypatch.setattr(telemetry.subprocess, "run", _sahte_run(vm))
    ram = telemetry.read_macos_ram()
    assert ram["available_measured"] is False
    assert ram["available_gb"] < guards.H3_MIN_FREE_GB
    assert ram["h3_preflight_ok"] is False
    assert "ölçülemedi" in ram["h3_warning"]
    with pytest.raises(HTTPException) as e:
        guards.check_ram_preflight({"ram": ram}, h3=True)
    assert e.value.status_code == 412


def test_olculemezse_bellek_devri_mlx_ekleyerek_esigi_gecirmez(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(telemetry.subprocess, "run", _sahte_run(None))
    ram = {**telemetry.read_macos_ram(), "mlx_serve_rss_gb": 30.0}
    after = shoot._preflight_after_handoff({"ram": ram})
    with pytest.raises(HTTPException):
        guards.check_ram_preflight(after, h3=True)
