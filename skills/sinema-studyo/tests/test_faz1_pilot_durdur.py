"""Faz 1.4 (Gece Limani): SPA 'Durdur' pilot.json'u bosta yapti ama `pilot yurut` -> `sinema.py cekim` -> `sd-cli`
calismaya devam etti. Durdur artik yurutucu surecin agacini (SIGTERM, 10 sn sonra SIGKILL) kapatir; yarim take
`.yarim` uzantisiyla birakilir, take-log'a `hata_sinifi=durduruldu` yazilir."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

import _ortak  # noqa: E402
import _pilot_kayit  # noqa: E402
import _surec_agaci  # noqa: E402
import cekim_kuyrugu as ck  # noqa: E402
import pilot  # noqa: E402

# Sahte yurutucu: bir alt surec, o da bir torun baslatir (pilot yurut -> sinema.py cekim -> sd-cli gibi);
# PID'leri dosyaya yazar ve uyur. SIGTERM'i yok sayan torun SIGKILL ister.
SAHTE = r'''
import os, signal, subprocess, sys, time
kayit, derinlik, inat = sys.argv[1], int(sys.argv[2]), sys.argv[3] == "1"
if inat and derinlik == 0:
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
if derinlik > 0:
    subprocess.Popen([sys.executable, __file__, kayit, str(derinlik - 1), sys.argv[3], "pilot", "yurut"])
with open(kayit, "a") as f:
    f.write(f"{os.getpid()}\n")
time.sleep(120)
'''


def _baslat(tmp_path, yeni_oturum, inat=False, film_yolu=None):
    betik = tmp_path / "sahte_yurutucu.py"
    betik.write_text(SAHTE, encoding="utf-8")
    kayit = tmp_path / "pidler.txt"
    film_yolu = film_yolu if film_yolu is not None else tmp_path / "film"
    proc = subprocess.Popen([sys.executable, str(betik), str(kayit), "2", "1" if inat else "0", "pilot", "yurut",
                             str(film_yolu)], start_new_session=yeni_oturum)
    for _ in range(100):
        if kayit.exists() and len(kayit.read_text().split()) == 3:
            break
        time.sleep(0.05)
    pidler = [int(x) for x in kayit.read_text().split()]
    assert len(pidler) == 3
    return proc, pidler


def _hepsi_oldu(pidler, sure=15.0):
    son = time.time() + sure
    while time.time() < son:
        if not any(_surec_agaci.yasiyor_mu(p) for p in pidler):
            return True
        time.sleep(0.1)
    return False


@pytest.fixture
def film(tmp_path):
    f = tmp_path / "film"
    f.mkdir()
    return f


@pytest.mark.parametrize("yeni_oturum", [True, False])
def test_durdur_yurutucu_agacinin_tamamini_kapatir(tmp_path, film, yeni_oturum):
    proc, pidler = _baslat(tmp_path, yeni_oturum)
    try:
        _pilot_kayit.yaz(film, {**_pilot_kayit.VARSAYILAN, "durum": "calisiyor", "yurutucu_pid": proc.pid})
        kayit = pilot.olay_isle(film, "durdur", {})
        proc.wait(timeout=15)
        assert _hepsi_oldu(pidler)
        assert kayit["durum"] == "bosta" and kayit["yurutucu_pid"] is None
        assert _pilot_kayit.oku(film)["yurutucu_pid"] is None
    finally:
        _surec_agaci.agaci_durdur(proc.pid, bekle_sn=1)


def test_sigtermi_yok_sayan_surec_sigkill_ile_kapanir(tmp_path, monkeypatch):
    monkeypatch.setattr(_surec_agaci, "BEKLE_SN", 1.0)
    proc, pidler = _baslat(tmp_path, True, inat=True)
    try:
        sonuc = _surec_agaci.agaci_durdur(proc.pid, isaret="pilot")
        proc.wait(timeout=15)
        assert _hepsi_oldu(pidler)
        assert sonuc["zorla"]                                    # en az biri SIGKILL istedi
    finally:
        _surec_agaci.agaci_durdur(proc.pid, bekle_sn=1)


def test_baska_surece_ait_pid_oldurulmez(tmp_path):
    proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        sonuc = _surec_agaci.agaci_durdur(proc.pid, isaret="pilot")   # komut satirinda 'pilot' yok
        assert sonuc["atlandi"] and proc.poll() is None
    finally:
        proc.kill()
        proc.wait()


def test_kendi_surecini_ve_atalarini_oldurmez():
    assert _surec_agaci.agaci_durdur(os.getpid())["atlandi"]
    assert _surec_agaci.agaci_durdur(os.getppid())["atlandi"]


def test_yurut_kendi_pidini_kaydeder_ve_bitince_temizler(film, monkeypatch):
    gorulen = {}

    def sahte_ic(f, calistir=None, en_fazla=200):
        gorulen["pid"] = _pilot_kayit.oku(f).get("yurutucu_pid")
        return {"pilot": _pilot_kayit.oku(f)}

    monkeypatch.setattr(pilot, "_yurut_ic", sahte_ic)
    pilot.yurut(film)
    assert gorulen["pid"] == os.getpid()
    assert _pilot_kayit.oku(film)["yurutucu_pid"] is None


# ---------------------------------------------------------------- yarim take

def test_yarim_take_dosyalari_yarim_uzantisi_alir(tmp_path):
    raw = tmp_path / "raw" / "t1.avi"
    mp4 = tmp_path / "takes" / "t1.mp4"
    for p in (raw, mp4):
        p.parent.mkdir(parents=True)
        p.write_bytes(b"yarim")
    tasinan = ck.yarim_birak([raw, mp4, tmp_path / "yok.mp4"])
    assert not raw.exists() and not mp4.exists()
    assert (tmp_path / "raw" / "t1.avi.yarim").exists() and (tmp_path / "takes" / "t1.mp4.yarim").exists()
    assert len(tasinan) == 2


def test_durdurulan_take_loga_durduruldu_yazilir(tmp_path):
    ck.durduruldu_yaz(tmp_path, {"shot": "a", "take": "t1", "kare": 56})
    satir = _ortak.take_log(tmp_path)[-1]
    assert satir["hata_sinifi"] == "durduruldu" and satir["kapi"] == "HATA" and satir["take"] == "t1"


def test_sigterm_isleyicisi_durduruldu_istisnasi_firlatir():
    eski = ck.durdurma_isleyicisi_kur()
    try:
        with pytest.raises(ck.Durduruldu):
            os.kill(os.getpid(), __import__("signal").SIGTERM)
            time.sleep(1)
    finally:
        __import__("signal").signal(__import__("signal").SIGTERM, eski)


def test_pilot_kayit_varsayilani_yurutucu_alani_tasir():
    assert "yurutucu_pid" in _pilot_kayit.VARSAYILAN
    assert json.loads(json.dumps(_pilot_kayit.VARSAYILAN))["yurutucu_pid"] is None


def test_baska_filmin_pilot_yurutucusu_oldurulmez(tmp_path, film):
    """Inceleme minor: eski PID ayni anda baska filmin `pilot yurut` surecine gecmisse oldurulmez."""
    proc, pidler = _baslat(tmp_path, True, film_yolu=tmp_path / "baska-film")
    try:
        _pilot_kayit.yaz(film, {**_pilot_kayit.VARSAYILAN, "durum": "calisiyor", "yurutucu_pid": proc.pid})
        pilot.olay_isle(film, "durdur", {})
        time.sleep(0.3)
        assert proc.poll() is None and all(_surec_agaci.yasiyor_mu(p) for p in pidler)
    finally:
        _surec_agaci.agaci_durdur(proc.pid, bekle_sn=1)
        proc.wait(timeout=15)


def test_yurutucu_eslesmesi_pilot_yurut_ve_film_yolunu_ister(film):
    eslesir = pilot._yurutucu_eslesmesi(film)
    assert eslesir(f"/usr/bin/python3 sinema.py pilot yurut {film} --json")
    assert eslesir(f"python pilot.py yurut {film.resolve()} --json")
    assert not eslesir(f"python sinema.py pilot yurut {film.parent / 'baska'} --json")
    assert not eslesir(f"python sinema.py pilot durum {film}")
    assert not eslesir(f"python sinema.py cekim {film}")


def test_durdurma_mesaji_take_ortasinda_kesilmediyse_yarim_take_demez():
    """Inceleme minor: take arasinda gelen SIGTERM'de yarim take yoktur."""
    bos = ck.durdurma_mesaji([])
    assert "yarım take" not in bos and "take arasında" in bos
    m = ck.durdurma_mesaji(["sc01_sh01__taslak__s42"])
    assert "yarım" in m and "sc01_sh01__taslak__s42" in m and "durduruldu" in m
