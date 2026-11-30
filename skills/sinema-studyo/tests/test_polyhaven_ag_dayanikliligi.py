"""_polyhaven.py ag dayanikliligi: yeniden deneme, akisli indirme, kismi dosya temizligi (ag yok)."""
from __future__ import annotations

import sys
from pathlib import Path
import urllib.error
import urllib.request

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _polyhaven  # noqa: E402

URL = "https://dl.polyhaven.org/file/x/sky_8k.exr"


class _Resp:
    def __init__(self, parcalar, sonra_hata=None):
        self._parcalar = list(parcalar)
        self._hata = sonra_hata
        self.okuma_boyutlari = []

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self, n=-1):
        self.okuma_boyutlari.append(n)
        if self._parcalar:
            return self._parcalar.pop(0)
        if self._hata:
            raise self._hata
        return b""


@pytest.fixture(autouse=True)
def _uykusuz(monkeypatch):
    uykular = []
    monkeypatch.setattr(_polyhaven, "_uyku", uykular.append)
    return uykular


def test_getir_bayt_ikinci_denemede_basarir(monkeypatch, _uykusuz):
    cagri = []

    def urlopen(req, timeout=None):
        cagri.append(1)
        if len(cagri) == 1:
            raise urllib.error.URLError("gecici")
        return _OkuResp(b"abc")

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    assert _polyhaven._getir_bayt(URL) == b"abc"
    assert len(cagri) == 2 and len(_uykusuz) == 1


class _OkuResp(_Resp):
    def __init__(self, veri):
        super().__init__([])
        self._veri = veri

    def read(self, n=-1):
        return self._veri


def test_getir_bayt_uc_denemeden_sonra_hata(monkeypatch):
    cagri = []

    def urlopen(req, timeout=None):
        cagri.append(1)
        raise urllib.error.URLError("hep")

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    with pytest.raises(_polyhaven.PolyHavenHatasi):
        _polyhaven._getir_bayt(URL)
    assert len(cagri) == 3


def test_kalici_404_yeniden_denenmez(monkeypatch):
    cagri = []

    def urlopen(req, timeout=None):
        cagri.append(1)
        raise urllib.error.HTTPError(URL, 404, "yok", {}, None)

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    with pytest.raises(_polyhaven.PolyHavenHatasi):
        _polyhaven._getir_bayt(URL)
    assert len(cagri) == 1


def test_indir_dosyaya_parca_parca_yazar(monkeypatch, tmp_path):
    resp = _Resp([b"a" * 10, b"b" * 10, b"c" * 5])
    monkeypatch.setattr(urllib.request, "urlopen", lambda req, timeout=None: resp)
    hedef = tmp_path / "x" / "sky.exr"
    n = _polyhaven._indir_dosyaya(URL, hedef)
    assert n == 25
    assert hedef.read_bytes() == b"a" * 10 + b"b" * 10 + b"c" * 5
    # tamamini tek read() ile degil, sinirli parca boyutuyla okur
    assert all(b == _polyhaven.PARCA_BOYUTU for b in resp.okuma_boyutlari)
    assert len(resp.okuma_boyutlari) == 4
    assert [p.name for p in hedef.parent.iterdir()] == ["sky.exr"]


def test_indir_dosyaya_yeniden_dener_ve_kismi_temizler(monkeypatch, tmp_path):
    cagri = []

    def urlopen(req, timeout=None):
        cagri.append(1)
        if len(cagri) == 1:
            return _Resp([b"yarim"], sonra_hata=ConnectionResetError("kesildi"))
        return _Resp([b"tam", b"veri"])

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    hedef = tmp_path / "sky.exr"
    assert _polyhaven._indir_dosyaya(URL, hedef) == 7
    assert hedef.read_bytes() == b"tamveri"
    assert [p.name for p in tmp_path.iterdir()] == ["sky.exr"]
    assert len(cagri) == 2


def test_indir_dosyaya_basarisizlikta_kismi_dosya_kalmaz(monkeypatch, tmp_path):
    monkeypatch.setattr(
        urllib.request,
        "urlopen",
        lambda req, timeout=None: _Resp([b"yarim"], sonra_hata=ConnectionResetError("kesildi")),
    )
    hedef = tmp_path / "sky.exr"
    with pytest.raises(_polyhaven.PolyHavenHatasi):
        _polyhaven._indir_dosyaya(URL, hedef)
    assert list(tmp_path.iterdir()) == []


def test_indir_akisli_yolu_kullanir_ve_hak_kaydeder(monkeypatch, tmp_path):
    files = {"hdri": {"2k": {"exr": {"url": URL, "size": 5, "md5": "m"}}}}
    monkeypatch.setattr(urllib.request, "urlopen", lambda req, timeout=None: _Resp([b"12", b"345"]))
    film = tmp_path / "film"
    film.mkdir()
    s = _polyhaven.indir(film, "sky", tur="hdri", fetch=lambda _u: files)
    assert s["boyut"] == 5
    assert Path(s["dosya_yolu"]).read_bytes() == b"12345"
