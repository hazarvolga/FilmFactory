"""KILIT 2 picture lock: yalniz yonetmenin sozuyle, kurgu imzasina bagli, danisma niteliginde (sert kapi degil)."""
import json
import subprocess
import sys

import pytest
from yardimci import SCRIPTS

import _kapi  # noqa: E402
import onay  # noqa: E402


@pytest.fixture()
def film(tmp_path):
    subprocess.run([sys.executable, str(SCRIPTS / "film_baslat.py"), "kilit-f", "--kok", str(tmp_path)],
                   check=True, capture_output=True)
    return tmp_path / "kilit-f"


def _kurgu(film, icerik=b"take-1"):
    (film / "04_cekim" / "takes").mkdir(parents=True, exist_ok=True)
    (film / "04_cekim" / "takes" / "t1.mp4").write_bytes(icerik)
    (film / "05_kurgu").mkdir(exist_ok=True)
    (film / "05_kurgu" / "edit.json").write_text(
        json.dumps({"fps": 24, "klipler": [{"take": "04_cekim/takes/t1.mp4", "giris": 0, "cikis": 1}]}),
        encoding="utf-8")


def _kayit(film):
    return json.loads((film / "onaylar.json").read_text(encoding="utf-8"))["onaylar"].get("picture_lock")


def test_klipsiz_kurgu_reddedilir(film):
    (film / "05_kurgu").mkdir(exist_ok=True)
    (film / "05_kurgu" / "edit.json").write_text(json.dumps({"klipler": []}), encoding="utf-8")
    assert onay.ver_picture_lock(film, "kurgu bitti")
    assert _kapi.picture_lock_durumu(film) == "yok"


def test_bos_not_reddedilir(film):
    _kurgu(film)
    assert onay.ver_picture_lock(film, "  ")
    assert _kayit(film) is None


def test_kilit_verilir_ve_bayatlar(film):
    _kurgu(film)
    assert onay.ver_picture_lock(film, "kurgu kilitli") == ""
    k = _kayit(film)
    assert k["kaynak"] == "yonetmen" and k["klip"] == 1 and k["not"] == "kurgu kilitli" and k["zaman"]
    assert _kapi.picture_lock_durumu(film) == "ok"
    _kurgu(film, b"take-1-yeniden")
    assert _kapi.picture_lock_durumu(film) == "bayat"


def test_otomatik_kaynak_reddedilir(film):
    _kurgu(film)
    sorun = onay.ver_picture_lock(film, "pilot", kaynak="otomatik")
    assert sorun == "picture lock yalniz yonetmenin sozuyle verilir"
    assert _kayit(film) is None


def test_cli_otomatik_cikis_kodu_sifir_degil(film):
    _kurgu(film)
    r = subprocess.run([sys.executable, str(SCRIPTS / "sinema.py"), "onay", "ver", str(film), "--kapi", "picture_lock",
                        "--kaynak", "otomatik", "--not", "pilot"], capture_output=True, text=True)
    assert r.returncode != 0
    assert _kayit(film) is None


def test_cli_ver_ve_geri_al(film):
    _kurgu(film)
    sinema = [sys.executable, str(SCRIPTS / "sinema.py"), "onay"]
    subprocess.run([*sinema, "ver", str(film), "--kapi", "picture_lock", "--not", "kilit"], check=True, capture_output=True)
    assert _kapi.picture_lock_durumu(film) == "ok"
    subprocess.run([*sinema, "geri-al", str(film), "--kapi", "picture_lock"], check=True, capture_output=True)
    assert _kapi.picture_lock_durumu(film) == "yok"


def test_kapi_satirlarina_eklenmez(film):
    _kurgu(film)
    onay.ver_picture_lock(film, "kilit")
    assert all("picture" not in ad for ad, _ in onay.kapi_satirlari(film))


def test_eksik_take_dosyasi_reddedilir(film):
    _kurgu(film)
    (film / "04_cekim" / "takes" / "t1.mp4").unlink()
    sorun = onay.ver_picture_lock(film, "kilit")
    assert "04_cekim/takes/t1.mp4" in sorun and "bulunamadı" in sorun
    assert _kayit(film) is None


def test_durum_ozeti_kurgu_imzasi_hesaplamaz(film, monkeypatch):
    """Kapi denetimi yapan her `onay liste --json` cagrisi kurgu imzasini (take ozetleri) odemesin."""
    import _miks_kaynak
    _kurgu(film)
    assert onay.ver_picture_lock(film, "kurgu kilitli") == ""
    sayac = []
    gercek = _miks_kaynak.imza
    monkeypatch.setattr(_miks_kaynak, "imza", lambda *a, **k: sayac.append(1) or gercek(*a, **k))
    ozet = onay.durum_ozeti(film)
    assert "picture_lock" not in ozet
    assert sayac == []
