"""Paket1 G4: H3 BELLEK kapisi bos RAM esigini de olcer.

2026-12-04 olayi: MLX-Serve 11.7 GB tutarken (yuklu model yok, "bosta Metal onbellegi" istisnasi: <= 20 GB) ve bos RAM
15.2 GB iken BELLEK kapisi gecti; kapi yalniz MLX RSS'ine bakiyordu, bos RAM hic olculmuyordu. sd-cli
kIOGPUCommandBufferCallbackErrorOutOfMemory ile dustu. `--bellek-devri` acikken de kapi hic calismiyordu.
"""
import re
import sys
from pathlib import Path

import pytest

import _bellek_devri
import _kapi
import _ortak
import cekim_kuyrugu

VM_STAT = """Mach Virtual Memory Statistics: (page size of 16384 bytes)
Pages free:                              196608.
Pages active:                           1000000.
Pages inactive:                          393216.
Pages speculative:                        65536.
Pages throttled:                              0.
Pages wired down:                        500000.
Pages purgeable:                         131072.
"""


class _GpuNoktasi(Exception):
    """Kapilar gecildi, GPU denetimine gelindi: sd-cli asla calismaz."""


# ---------------------------------------------------------------- olcum ve esik
def test_esik_ayari_gui_telemetri_esigiyle_ayni():
    """GUI telemetrisi (`gui/backend/guards.py` H3_MIN_FREE_GB) ile ayni deger; skill testleri arka ucu ice aktarmaz."""
    guards = Path(__file__).resolve().parents[3] / "gui" / "backend" / "guards.py"
    gui_esik = float(re.search(r"^H3_MIN_FREE_GB\s*=\s*([\d.]+)", guards.read_text(encoding="utf-8"), re.M).group(1))
    assert _ortak.VARSAYILAN["h3_bos_ram_gb_min"] == gui_esik == 24


@pytest.mark.bos_ram_gercek
def test_bos_ram_vm_stat_ile_gui_formulunde_olculur(monkeypatch):
    sahte = type("R", (), {"stdout": VM_STAT, "returncode": 0})()
    monkeypatch.setattr(_kapi.subprocess, "run", lambda *a, **k: sahte)
    # free + inactive + speculative = 655360 sayfa * 16 KB = 10 GB; purgeable (131072) sayilmaz (Paket1 fix 3:
    # purgeable sayfalar active/inactive icinde de sayilir, eklemek cift sayimdir)
    assert _kapi.bos_ram_gb() == pytest.approx(10.0)


@pytest.mark.bos_ram_gercek
def test_bos_ram_vm_stat_satiri_yoksa_none(monkeypatch):
    sahte = type("R", (), {"stdout": "beklenmeyen cikti", "returncode": 1})()
    monkeypatch.setattr(_kapi.subprocess, "run", lambda *a, **k: sahte)
    assert _kapi.bos_ram_gb() is None


@pytest.mark.bos_ram_gercek
def test_bos_ram_olculemezse_none(monkeypatch):
    def patla(*_a, **_k):
        raise OSError("vm_stat yok")
    monkeypatch.setattr(_kapi.subprocess, "run", patla)
    assert _kapi.bos_ram_gb() is None


def test_bos_ram_esik_altinda_sorun_doner():
    sorun = _kapi.bos_ram_sorunu(15.2, 24)
    assert "15.2 GB" in sorun and "24" in sorun
    assert _kapi.bos_ram_sorunu(30.0, 24) == ""


def test_bos_ram_olculemezse_kapi_kapali():
    """Paket1 fix 3: olcum yoksa guvenli taraf: BELLEK kapisi durdurur."""
    assert _kapi.bos_ram_sorunu(None, 24) == "Boş RAM ölçülemedi; güvenlik için çekim başlatılmıyor"
    assert "ölçülemedi" in _kapi.bellek_sorunu(0.0, None)


def test_bos_ram_olculemezse_cekim_cikis_3(tmp_path, monkeypatch, capsys):
    film = _film(tmp_path)
    _kapilari_ac(monkeypatch, tmp_path, rss=0.0, bos=(None,))
    monkeypatch.setattr(sys, "argv", ["cekim_kuyrugu.py", str(film)])
    with pytest.raises(SystemExit) as e:
        cekim_kuyrugu.main()
    assert e.value.code == 3
    assert "ölçülemedi" in capsys.readouterr().err


def test_birlesik_bellek_kapisi_olay_durumunu_yakalar(monkeypatch):
    """Olay: MLX bosta-onbellek istisnasiyla gecer ama bos RAM 15.2 GB: birlesik kapi durdurur."""
    monkeypatch.setattr(_kapi, "_mlx_yuklu_model_var_mi", lambda: False)
    assert _kapi.mlx_bellek_sorunu(11.7) == ""
    sorun = _kapi.bellek_sorunu(11.7, 15.2)
    assert "15.2 GB" in sorun


# ---------------------------------------------------------------- cekim_kuyrugu entegrasyonu
def _film(tmp_path):
    from test_kapi_kademe import _h3_film
    return _h3_film(tmp_path)


@pytest.fixture(autouse=True)
def bos_ayar(tmp_path, monkeypatch):
    monkeypatch.setenv("SINEMA_CONFIG", str(tmp_path / "yok.json"))


def _kapilari_ac(monkeypatch, tmp_path, rss=0.0, bos=(40.0,)):
    """BELLEK disindaki kapilar acik; sd-cli/MLX/osascript asla calismaz."""
    sahte = tmp_path / "sahte"
    sahte.write_text("x")
    monkeypatch.setattr(cekim_kuyrugu, "SD_CLI", sahte)
    monkeypatch.setattr(cekim_kuyrugu, "MODEL", sahte)
    monkeypatch.setattr(cekim_kuyrugu, "gpu_mesgul", lambda: (_ for _ in ()).throw(_GpuNoktasi()))
    for ad in ("brief_sorunu", "storyboard_sorunu", "niyet_sorunu", "bitis_karesi_sorunu"):
        monkeypatch.setattr(_kapi, ad, lambda *a, **k: "")
    monkeypatch.setattr(_kapi, "storyboard_sorunu_kipe_gore", lambda f: ("", ""))
    monkeypatch.setattr(_kapi, "keyframe_sorunu_kademeli", lambda f, s: ("", ""))
    monkeypatch.setattr(cekim_kuyrugu, "diyalog_kapisi", lambda *a, **k: None)
    monkeypatch.setattr(cekim_kuyrugu, "bolge_kapisi", lambda sl: "")
    monkeypatch.setattr(_kapi, "zorunlu_mu", lambda *a, **k: True)
    monkeypatch.setattr(_kapi, "mlx_rss_gb", lambda: rss)
    monkeypatch.setattr(_kapi, "_mlx_yuklu_model_var_mi", lambda: False)
    olcumler = list(bos)
    monkeypatch.setattr(_kapi, "bos_ram_gb", lambda: olcumler.pop(0) if len(olcumler) > 1 else olcumler[0])


def test_bos_ram_yetmezse_cekim_cikis_3(tmp_path, monkeypatch, capsys):
    film = _film(tmp_path)
    _kapilari_ac(monkeypatch, tmp_path, rss=11.7, bos=(15.2,))
    monkeypatch.setattr(sys, "argv", ["cekim_kuyrugu.py", str(film)])
    with pytest.raises(SystemExit) as e:
        cekim_kuyrugu.main()
    assert e.value.code == 3
    assert "BELLEK KAPISI" in capsys.readouterr().err


def test_bos_ram_yeterliyse_gpu_denetimine_gecer(tmp_path, monkeypatch):
    film = _film(tmp_path)
    _kapilari_ac(monkeypatch, tmp_path, rss=0.0, bos=(30.0,))
    monkeypatch.setattr(sys, "argv", ["cekim_kuyrugu.py", str(film)])
    with pytest.raises(_GpuNoktasi):
        cekim_kuyrugu.main()


def _sahte_devir(olaylar):
    """Gercek MLX bosaltma yerine: bosaltildi kaydi, sonra is fonksiyonu."""
    def devir(is_fn, *, film, esik_gb, cikis_sonuclari=None):
        olaylar.append("bosaltildi")
        return is_fn()
    return devir


def test_bellek_devrinde_bosaltmadan_sonra_yeniden_olculur_hala_dusukse_cikis_3(tmp_path, monkeypatch, capsys):
    film = _film(tmp_path)
    # bosaltmadan once olculse 40 GB gibi gorunurdu; bosaltmadan SONRA 15.2 GB: durmali
    _kapilari_ac(monkeypatch, tmp_path, bos=(15.2,))
    olaylar = []
    monkeypatch.setattr(_bellek_devri, "devir", _sahte_devir(olaylar))
    kos_cagrildi = []
    monkeypatch.setattr(cekim_kuyrugu, "gpu_mesgul", lambda: False)
    with pytest.raises(SystemExit) as e:
        cekim_kuyrugu.devirle_calistir(lambda: kos_cagrildi.append(1), film, True, 4.0)
    assert e.value.code == 3
    assert olaylar == ["bosaltildi"] and kos_cagrildi == []
    assert "BELLEK" in capsys.readouterr().err


def test_bellek_devrinde_bosaltmadan_sonra_yeterliyse_is_calisir(tmp_path, monkeypatch):
    film = _film(tmp_path)
    _kapilari_ac(monkeypatch, tmp_path, bos=(30.0,))
    olaylar = []
    monkeypatch.setattr(_bellek_devri, "devir", _sahte_devir(olaylar))
    assert cekim_kuyrugu.devirle_calistir(lambda: "tamam", film, True, 4.0) == "tamam"
    assert olaylar == ["bosaltildi"]


def test_bellek_kapisi_hala_atlanamaz():
    assert "BELLEK" in _kapi.ATLANAMAZ_KAPILAR


def test_ayar_dosyasi_esigi_degistirebilir(tmp_path, monkeypatch):
    monkeypatch.setattr(_ortak, "ayarlar", lambda: {**_ortak.VARSAYILAN, "h3_bos_ram_gb_min": 10})
    assert _kapi.h3_bos_ram_esigi() == 10
