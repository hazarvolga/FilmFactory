"""Top-Button UX & `senaryo` Reliability Fixes (Track 1) regresyon testleri.

Kapsam:
1. _sureklilik: gorsel_kurallar.fizik standardizasyonu (prop_fizik alias uyumlu),
   continuity.json['kurallar_tr'] otomatik dolumu, varliklara `tr` gosterim metni eklenmesi.
2. _yorumcu._post(): HTTP 502/503/504, RemoteDisconnected, ConnectionResetError, TimeoutError
   durumlarinda kisa bekleme ile yeniden dener; gercek ConnectionRefusedError'da hemen cikar.
3. _senaryo._model(): gecici kopmalarda _yorumcu._post uzerinden toparlanir, kalici kopmada kod 3 verir.
"""
import http.client
import io
import json
import sys
import urllib.error
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _senaryo  # noqa: E402
import _sureklilik as su  # noqa: E402
import _yorumcu  # noqa: E402


def test_sureklilik_kurallar_tr_fizik_ve_varlik_tr_alanlarini_yazar(tmp_path):
    assert "fizik" in su._OGE_KURALLAR["properties"]
    assert "tr" in su._OGE["required"] and "tr" in su._OGE_KARAKTER["required"] and "tr" in su._OGE_NESNE["required"]
    assert "kurallar_tr" in su.SEMA["properties"]
    film = tmp_path / "kalyon"
    film.mkdir()
    (film / "continuity.json").write_text(json.dumps({
        "capture_lock": "Shot on a large-format digital cinema camera, 35mm lens feel, natural motion blur, realistic natural light",
        "grade_lock": "neutral natural color, soft contrast, no stylized color grade",
        "audio_default": "natural ambience only, no music.",
        "characters": {}, "locations": {}, "objects": {}, "time_of_day": {},
        "gorsel_kurallar": {
            "bakis_yonu": "Characters always face their physical task",
            "anatomi": "Lock character posture",
            "fizik": "All doors, wheels, vehicles and props",
        },
    }), encoding="utf-8")

    ham = {
        "characters": [],
        "locations": [{"id": "stormy_sea", "tarif": "vast dark ocean swells in a fierce storm", "tr": "Fırtınalı karanlık deniz"}],
        "objects": [{"id": "ottoman_galleon", "tarif": "17th-century three-masted Ottoman wooden war galleon", "tr": "17. yüzyıl Osmanlı kalyonu", "tur": "tasit"}],
        "time_of_day": [{"id": "stormy_night", "tarif": "midnight thunderstorm with lightning"}],
        "capture_lock": "sea-level 35mm camera with natural swell",
        "grade_lock": "neutral cool storm tones",
        "kacinilacaklar": "insan yok",
        "kacinilacaklar_en": "no people, no humans",
        "gorsel_kurallar": {
            "bakis_yonu": "low sea-level perspective",
            "anatomi": "",
            "fizik": "wooden hull grounded deep in ocean swells",
        },
        "kurallar_tr": {
            "capture_lock": "Deniz seviyesinden 35mm doğal yalpalı kamera",
            "grade_lock": "Nötr soğuk fırtına renkleri",
            "audio_default": "Yalnız doğal fırtına ve ahşap sesleri",
            "bakis_yonu": "Deniz hizasından kalyona bakış",
            "anatomi": "",
            "fizik": "Ahşap gövde dalgaların içine oturur",
        },
        "plan_baglari": [],
    }
    sonuc = su.temizle(ham, "# Brief\n- Amac: kalyon", set(), anlatim="İnsan yok.")
    su.yaz(film, sonuc["oneri"], kaynak="otomatik")
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    assert cont["gorsel_kurallar"]["fizik"] == "wooden hull grounded deep in ocean swells"
    assert cont["kurallar_tr"]["capture_lock"] == "Deniz seviyesinden 35mm doğal yalpalı kamera"
    assert cont["kurallar_tr"]["fizik"] == "Ahşap gövde dalgaların içine oturur"
    assert cont["locations"]["stormy_sea"]["tr"] == "Fırtınalı karanlık deniz"
    assert cont["objects"]["ottoman_galleon"]["tr"] == "17. yüzyıl Osmanlı kalyonu"


def test_sureklilik_kurallar_tr_yoksa_ingilizce_kilitlerden_bos_birakmaz(tmp_path):
    film = tmp_path / "f"
    film.mkdir()
    (film / "continuity.json").write_text(json.dumps({"characters": {}, "locations": {}, "objects": {}, "time_of_day": {}}), encoding="utf-8")
    oneri = {
        "characters": {}, "locations": {}, "objects": {}, "time_of_day": {},
        "capture_lock": "35mm natural light",
        "grade_lock": "neutral color",
        "gorsel_kurallar": {"prop_fizik": "grounded wooden hull"},
    }
    su.yaz(film, oneri, kaynak="otomatik")
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    assert cont["gorsel_kurallar"]["fizik"] == "grounded wooden hull"
    assert cont["kurallar_tr"]["capture_lock"] == "35mm natural light"
    assert cont["kurallar_tr"]["fizik"] == "grounded wooden hull"


def test_yorumcu_post_gecici_503_ve_remote_disconnected_sonrasi_toparlanir(monkeypatch, tmp_path):
    monkeypatch.setenv("FILMFACTORY_MLX_LOCK", str(tmp_path / "mlx.lock"))
    beklemeler = []
    monkeypatch.setattr(_yorumcu, "_bekle", lambda sn: beklemeler.append(sn))
    olaylar = iter([
        urllib.error.HTTPError("http://x", 503, "Loading", {}, None),
        http.client.RemoteDisconnected("closed"),
        TimeoutError("read timed out"),
        io.BytesIO(json.dumps({"choices": [{"message": {"content": "{}"}}]}).encode("utf-8")),
    ])

    class _Resp:
        def __init__(self, buf):
            self.buf = buf
        def __enter__(self):
            return self.buf
        def __exit__(self, *a):
            return False

    def sahte_urlopen(_req, timeout=None):
        assert timeout >= 120
        item = next(olaylar)
        if isinstance(item, Exception):
            raise item
        return _Resp(item)

    monkeypatch.setattr(_yorumcu.urllib.request, "urlopen", sahte_urlopen)
    sonuc = _yorumcu._post("/v1/chat/completions", {"model": "m"})
    assert "choices" in sonuc
    assert len(beklemeler) == 3
    assert beklemeler == [2.0, 4.0, 6.0]


def test_yorumcu_post_dis_mlx_kilidi_tutuluyorken_sahte_urlopen_bekleme_sayacini_sisirmez(monkeypatch, tmp_path):
    """DZ-14 kok neden testi: baska surec mlx.lock tutarken sahte urlopen beklemeler sayacini sisirmemeli."""
    import fcntl
    import threading

    kilit = tmp_path / "mlx.lock"
    kilit.write_bytes(b"")
    monkeypatch.setenv("FILMFACTORY_MLX_LOCK", str(kilit))

    tutuldu = threading.Event()
    birak = threading.Event()

    def _kilitle():
        with open(kilit, "a+b") as kf:
            fcntl.flock(kf.fileno(), fcntl.LOCK_EX)
            tutuldu.set()
            birak.wait(timeout=0.15)
            fcntl.flock(kf.fileno(), fcntl.LOCK_UN)

    t = threading.Thread(target=_kilitle, daemon=True)
    t.start()
    assert tutuldu.wait(timeout=2.0)

    beklemeler = []
    monkeypatch.setattr(_yorumcu, "_bekle", lambda sn: beklemeler.append(sn))
    olaylar = iter([
        urllib.error.HTTPError("http://x", 503, "Loading", {}, None),
        http.client.RemoteDisconnected("closed"),
        TimeoutError("read timed out"),
        io.BytesIO(json.dumps({"choices": [{"message": {"content": "{}"}}]}).encode("utf-8")),
    ])

    class _Resp:
        def __init__(self, buf):
            self.buf = buf
        def __enter__(self):
            return self.buf
        def __exit__(self, *a):
            return False

    def sahte_urlopen(_req, timeout=None):
        item = next(olaylar)
        if isinstance(item, Exception):
            raise item
        return _Resp(item)

    monkeypatch.setattr(_yorumcu.urllib.request, "urlopen", sahte_urlopen)
    try:
        sonuc = _yorumcu._post("/v1/chat/completions", {"model": "m"})
    finally:
        birak.set()
        t.join(timeout=2.0)
    assert "choices" in sonuc
    assert beklemeler == [2.0, 4.0, 6.0]


def test_yorumcu_post_connection_refused_hemen_hata_verir_beklemez(monkeypatch, tmp_path):
    import _mlx_istemci

    monkeypatch.setenv("FILMFACTORY_MLX_LOCK", str(tmp_path / "mlx.lock"))

    beklemeler = []
    monkeypatch.setattr(_yorumcu, "_bekle", lambda sn: beklemeler.append(sn))

    def reddet(_req, timeout=None):
        raise urllib.error.URLError(ConnectionRefusedError("refused"))

    monkeypatch.setattr(_yorumcu.urllib.request, "urlopen", reddet)
    with pytest.raises(_mlx_istemci.MlxHatasi) as exc:
        _yorumcu._post("/v1/chat/completions", {"model": "m"})
    assert exc.value.tur == "ag"
    assert beklemeler == []


def test_senaryo_model_http_exception_kod_3_verir():
    def kop(_g):
        raise http.client.RemoteDisconnected("gone")

    with pytest.raises(SystemExit) as e:
        _senaryo._model([], {}, "test", kop, 100)
    assert e.value.code == 3
