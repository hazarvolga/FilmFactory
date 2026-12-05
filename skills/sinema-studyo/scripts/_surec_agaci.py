"""Surec agaci durdurma (Faz 1.4): pilot yurutucusu ve alt surecleri (sinema.py cekim, sd-cli) birlikte kapanir.

`ps` ile soy agaci bulunur (psutil yok). Once SIGTERM, BEKLE_SN sonra hala yasayan SIGKILL. Kendi sureci ve
atalari asla hedef olmaz; `isaret` verilirse kok surecin komut satirinda gecmesi gerekir (eski PID yeniden
kullanildiysa baska bir surec oldurulmez).
"""
from __future__ import annotations

import os
import signal
import subprocess
import time
from typing import Callable

BEKLE_SN = 10.0
YOKLAMA_SN = 0.1


def _ps(*args: str) -> str:
    try:
        r = subprocess.run(["ps", *args], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return ""
    return r.stdout if r.returncode == 0 else ""


def _ebeveynler() -> dict[int, int]:
    harita: dict[int, int] = {}
    for satir in _ps("-A", "-o", "pid=", "-o", "ppid=").splitlines():
        parca = satir.split()
        if len(parca) == 2 and parca[0].isdigit() and parca[1].isdigit():
            harita[int(parca[0])] = int(parca[1])
    return harita


def soy(pid: int) -> list[int]:
    """pid'in tum torunlari (pid haric), ust duzeyden alta."""
    harita = _ebeveynler()
    cocuklar: dict[int, list[int]] = {}
    for c, e in harita.items():
        cocuklar.setdefault(e, []).append(c)
    sonuc, kuyruk = [], list(cocuklar.get(pid, []))
    while kuyruk:
        c = kuyruk.pop(0)
        if c in sonuc or c == pid:
            continue
        sonuc.append(c)
        kuyruk.extend(cocuklar.get(c, []))
    return sonuc


def yasiyor_mu(pid: int) -> bool:
    """Surec var ve zombi degil."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    durum = _ps("-o", "stat=", "-p", str(pid)).strip()
    return bool(durum) and not durum.startswith("Z")


def komut_satiri(pid: int) -> str:
    return _ps("-o", "command=", "-p", str(pid)).strip()


def _korunan() -> set[int]:
    """Kendi surecimiz ve atalarimiz."""
    harita = _ebeveynler()
    korunan, p = set(), os.getpid()
    while p and p not in korunan:
        korunan.add(p)
        p = harita.get(p, 0)
    return korunan | {0, 1}


def _sinyal(pid: int, sig: int) -> None:
    try:
        os.kill(pid, sig)
    except (ProcessLookupError, PermissionError):
        pass


def _grup_sinyali(pid: int, sig: int) -> None:
    """Kok kendi grubunun lideriyse (start_new_session) ve bizim grubumuz degilse grubun tamami."""
    try:
        pgid = os.getpgid(pid)
        if pgid == pid and pgid != os.getpgid(0):
            os.killpg(pgid, sig)
    except (ProcessLookupError, PermissionError):
        pass


def _isaret_uyar(isaret: str | Callable[[str], bool], komut: str) -> bool:
    return bool(isaret(komut)) if callable(isaret) else isaret in komut


def agaci_durdur(pid: int | None, isaret: str | Callable[[str], bool] = "", bekle_sn: float | None = None) -> dict:
    """pid ve torunlarini SIGTERM ile, bekle_sn sonra yasayanlari SIGKILL ile kapatir.

    isaret: kok surecin komut satirinda gecmesi gereken metin ya da komut satirini dogrulayan islev.

    Donus: {'atlandi': neden ya da '', 'durduruldu': [pid], 'zorla': [SIGKILL alan pid]}."""
    bos = {"atlandi": "", "durduruldu": [], "zorla": []}
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 1:
        return {**bos, "atlandi": "gecersiz pid"}
    if pid in _korunan():
        return {**bos, "atlandi": "kendi sureci ya da atasi"}
    if not yasiyor_mu(pid):
        return {**bos, "atlandi": "surec yok"}
    if isaret and not _isaret_uyar(isaret, komut_satiri(pid)):
        return {**bos, "atlandi": "komut satiri isaretle uyusmuyor (PID baska surece ait)"}
    korunan = _korunan()
    hedefler = [p for p in [pid, *soy(pid)] if p not in korunan]
    _grup_sinyali(pid, signal.SIGTERM)
    for p in hedefler:
        _sinyal(p, signal.SIGTERM)
    son = time.time() + (BEKLE_SN if bekle_sn is None else bekle_sn)
    while time.time() < son and any(yasiyor_mu(p) for p in hedefler):
        time.sleep(YOKLAMA_SN)
    # bekleme sirasinda dogan torunlar da kapanir
    yasayan = [p for p in dict.fromkeys([*hedefler, *(c for h in hedefler for c in soy(h))])
               if p not in korunan and yasiyor_mu(p)]
    if yasayan:
        _grup_sinyali(pid, signal.SIGKILL)
    for p in yasayan:
        _sinyal(p, signal.SIGKILL)
    return {**bos, "durduruldu": hedefler, "zorla": yasayan}
