"""sinema-studyo _mlx_istemci.py ve doctor.mlx_yerlesik_kontrol birim testleri (sifir canli GPU/ag)."""
import fcntl
import io
import json
import sys
import threading
import urllib.error
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _mlx_istemci  # noqa: E402
import _sureklilik  # noqa: E402
import doctor  # noqa: E402
import mlx_medya  # noqa: E402


class _SahteYanit:
    def __init__(self, govde: bytes, ctype: str = "application/json"):
        self._buf = io.BytesIO(govde)
        self.headers = {"content-type": ctype}

    def read(self):
        return self._buf.read()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _http_hatasi(kod: int, govde: dict | str) -> urllib.error.HTTPError:
    ham = json.dumps(govde).encode("utf-8") if isinstance(govde, dict) else govde.encode("utf-8")
    return urllib.error.HTTPError("http://127.0.0.1:11234/v1/test", kod, "err", {}, io.BytesIO(ham))


def _sanal_saat():
    simdi = [0.0]

    def saat():
        return simdi[0]

    def bekle(sn):
        simdi[0] += float(sn)

    return saat, bekle, simdi


def test_hata_siniflandir_503_mesgul_vs_oom_vs_kalici():
    mesgul_govde = json.dumps({
        "error": {
            "type": "out_of_memory",
            "message": "Cannot load model while loads in flight (--max-resident-models 1)",
        }
    })
    assert _mlx_istemci.hata_siniflandir(503, mesgul_govde) == "gecici_mesgul"
    assert _mlx_istemci.hata_siniflandir(502, "bad gateway") == "gecici_mesgul"
    assert _mlx_istemci.hata_siniflandir(504, "gateway timeout") == "gecici_mesgul"

    oom_govde = json.dumps({
        "error": {"type": "out_of_memory", "message": "Insufficient Metal GPU memory to allocate model weights"}
    })
    assert _mlx_istemci.hata_siniflandir(503, oom_govde) == "oom_aday"
    assert _mlx_istemci.hata_siniflandir(500, oom_govde) == "oom_aday"

    assert _mlx_istemci.hata_siniflandir(400, '{"error":{"message":"bad prompt"}}') == "kalici"
    assert _mlx_istemci.hata_siniflandir(404, "not found") == "kalici"
    assert _mlx_istemci.hata_siniflandir(422, "unprocessable") == "kalici"


def test_503_loads_in_flight_bosaltir_ve_3_denemede_basarili_olur(tmp_path):
    saat, bekle, _ = _sanal_saat()
    beklemeler = []
    bosaltilanlar = []
    post_sayisi = [0]

    def fake_urlopen(req, timeout=None):
        if isinstance(req, str) and req.endswith("/v1/models"):
            return _SahteYanit(json.dumps({
                "data": [
                    {"id": "mlx-community/gemma-4-e4b-it-4bit", "loaded": True, "bytes_resident": 5_000_000_000},
                    {"id": "FLUX.2-klein-4B", "loaded": False, "bytes_resident": 0},
                ]
            }).encode("utf-8"))
        url = req.full_url
        if url.endswith("/v1/unload-model"):
            bosaltilanlar.append(json.loads(req.data.decode("utf-8"))["model"])
            return _SahteYanit(b'{"status":"ok"}')
        post_sayisi[0] += 1
        if post_sayisi[0] < 3:
            raise _http_hatasi(503, {
                "error": {
                    "type": "out_of_memory",
                    "message": "1 loads in flight; server running with --max-resident-models 1",
                }
            })
        return _SahteYanit(b'{"data":[{"b64_json":"AAAA"}]}')

    def bekle_kayit(sn):
        beklemeler.append(sn)
        bekle(sn)

    veri, ctype = _mlx_istemci.post_json(
        "/v1/images/generations",
        {"model": "FLUX.2-klein-4B", "prompt": "stormy sea"},
        kilit_yolu=tmp_path / "mlx.lock",
        urlopen_fn=fake_urlopen,
        bekle_fn=bekle_kayit,
        saat_fn=saat,
    )
    assert json.loads(veri)["data"][0]["b64_json"] == "AAAA"
    assert "application/json" in ctype
    assert post_sayisi[0] == 3
    assert beklemeler == [2.0, 4.0]
    assert bosaltilanlar == ["mlx-community/gemma-4-e4b-it-4bit", "mlx-community/gemma-4-e4b-it-4bit"]


def test_gercek_oom_baska_model_yokken_hizli_hata_verir(tmp_path):
    saat, bekle, _ = _sanal_saat()
    beklemeler = []
    post_sayisi = [0]

    def fake_urlopen(req, timeout=None):
        if isinstance(req, str) and req.endswith("/v1/models"):
            return _SahteYanit(json.dumps({"data": []}).encode("utf-8"))
        post_sayisi[0] += 1
        raise _http_hatasi(503, {"error": {"type": "out_of_memory", "message": "GPU out of memory"}})

    with pytest.raises(_mlx_istemci.MlxHatasi) as exc:
        _mlx_istemci.post_json(
            "/v1/images/generations",
            {"model": "FLUX.2-klein-4B"},
            kilit_yolu=tmp_path / "mlx.lock",
            urlopen_fn=fake_urlopen,
            bekle_fn=lambda sn: (beklemeler.append(sn), bekle(sn)),
            saat_fn=saat,
        )
    assert exc.value.tur == "oom"
    assert exc.value.kod == 503
    assert "FLUX.2-klein-4B" in exc.value.mesaj
    assert post_sayisi[0] == 1
    assert beklemeler == []


def test_gercek_oom_baska_model_varken_bir_kez_bosaltir_ve_bir_kez_dener(tmp_path):
    saat, bekle, _ = _sanal_saat()
    beklemeler = []
    bosaltilanlar = []
    post_sayisi = [0]

    def fake_urlopen(req, timeout=None):
        if isinstance(req, str) and req.endswith("/v1/models"):
            return _SahteYanit(json.dumps({
                "data": [{"id": "eski-llm", "loaded": True, "bytes_resident": 4_000_000_000}]
            }).encode("utf-8"))
        if req.full_url.endswith("/v1/unload-model"):
            bosaltilanlar.append(json.loads(req.data.decode("utf-8"))["model"])
            return _SahteYanit(b'{"status":"ok"}')
        post_sayisi[0] += 1
        raise _http_hatasi(503, {"error": {"type": "out_of_memory", "message": "insufficient memory"}})

    with pytest.raises(_mlx_istemci.MlxHatasi) as exc:
        _mlx_istemci.post_json(
            "/v1/images/generations",
            {"model": "FLUX.2-klein-4B"},
            kilit_yolu=tmp_path / "mlx.lock",
            urlopen_fn=fake_urlopen,
            bekle_fn=lambda sn: (beklemeler.append(sn), bekle(sn)),
            saat_fn=saat,
        )
    assert exc.value.tur == "oom"
    assert post_sayisi[0] == 2
    assert bosaltilanlar == ["eski-llm"]
    assert beklemeler == [2]


def test_mesgul_sure_limiti_asildiginda_acik_turkce_mesaj_doner(tmp_path):
    saat, bekle, _ = _sanal_saat()
    beklemeler = []

    def fake_urlopen(req, timeout=None):
        if isinstance(req, str) and req.endswith("/v1/models"):
            return _SahteYanit(b'{"data":[]}')
        raise _http_hatasi(503, {
            "error": {"type": "out_of_memory", "message": "loads in flight --max-resident-models 1"}
        })

    with pytest.raises(_mlx_istemci.MlxHatasi) as exc:
        _mlx_istemci.post_json(
            "/v1/images/generations",
            {"model": "FLUX.2-klein-4B"},
            toplam_bekleme_sn=12.0,
            bekleme_adimlari=(2, 4, 6, 8),
            kilit_yolu=tmp_path / "mlx.lock",
            urlopen_fn=fake_urlopen,
            bekle_fn=lambda sn: (beklemeler.append(sn), bekle(sn)),
            saat_fn=saat,
        )
    assert exc.value.kod == 503
    assert exc.value.tur == "mesgul"
    assert "--max-resident-models 1" in exc.value.mesaj
    assert "48 GB+" in exc.value.mesaj
    assert sum(beklemeler) == pytest.approx(12.0)


def test_post_multipart_503_sonrasi_basarili_olur(tmp_path):
    saat, bekle, _ = _sanal_saat()
    img = tmp_path / "kare.png"
    img.write_bytes(b"\x89PNG\r\n\x1a\nfake")
    deneme = [0]

    def fake_urlopen(req, timeout=None):
        if isinstance(req, str) and req.endswith("/v1/models"):
            return _SahteYanit(b'{"data":[]}')
        deneme[0] += 1
        assert "multipart/form-data; boundary=" in req.get_header("Content-type")
        if deneme[0] == 1:
            raise _http_hatasi(503, {"error": {"message": "server busy"}})
        return _SahteYanit(b'{"ok":true}')

    veri, _ = _mlx_istemci.post_multipart(
        "/v1/images/edits",
        {"model": "FLUX.2-klein-4B", "prompt": "edit"},
        [("image", str(img))],
        kilit_yolu=tmp_path / "mlx.lock",
        urlopen_fn=fake_urlopen,
        bekle_fn=bekle,
        saat_fn=saat,
    )
    assert json.loads(veri) == {"ok": True}
    assert deneme[0] == 2


def test_mlx_kilidi_baska_tutan_varken_zaman_asimi_verir(tmp_path):
    kilit = tmp_path / "mlx.lock"
    saat, bekle, _ = _sanal_saat()
    with open(kilit, "a+b") as tutan:
        fcntl.flock(tutan.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            with pytest.raises(_mlx_istemci.MlxHatasi) as exc:
                with _mlx_istemci.mlx_kilidi(zaman_asimi_sn=1.0, kilit_yolu=kilit, bekle_fn=bekle, saat_fn=saat):
                    pass
            assert exc.value.kod == 503
            assert exc.value.tur == "mesgul"
            assert exc.value.ham == "lock_timeout"
        finally:
            fcntl.flock(tutan.fileno(), fcntl.LOCK_UN)


def test_mlx_kilidi_serbest_kalinca_ikinci_islem_alir(tmp_path):
    kilit = tmp_path / "mlx.lock"
    olaylar = []
    alindi = threading.Event()
    birak = threading.Event()

    def ilk_islem():
        with _mlx_istemci.mlx_kilidi(zaman_asimi_sn=5.0, kilit_yolu=kilit):
            olaylar.append("ilk_aldi")
            alindi.set()
            birak.wait(timeout=2.0)
            olaylar.append("ilk_birakti")

    t = threading.Thread(target=ilk_islem)
    t.start()
    assert alindi.wait(timeout=2.0)

    def ikinci_bekle(sn):
        birak.set()
        threading.Event().wait(0.05)

    with _mlx_istemci.mlx_kilidi(zaman_asimi_sn=5.0, kilit_yolu=kilit, bekle_fn=ikinci_bekle):
        olaylar.append("ikinci_aldi")
    t.join(timeout=2.0)
    assert olaylar == ["ilk_aldi", "ilk_birakti", "ikinci_aldi"]


def test_sureklilik_oner_mlx_hatasi_mesajini_korur():
    def bozuk_gonder(_govde):
        raise _mlx_istemci.MlxHatasi(
            "MLX-Serve 45 sn boyunca mesgul kaldi (--max-resident-models 1).",
            kod=503,
            tur="mesgul",
        )

    with pytest.raises(_sureklilik.OneriHatasi) as exc:
        _sureklilik.oner("# Brief\n- Amac: test", [], gonder=bozuk_gonder)
    assert exc.value.kod == 503
    assert "--max-resident-models 1" in exc.value.mesaj
    assert "kapali olabilir" not in exc.value.mesaj


def test_mlx_medya_istek_url_ortam_degisince_dinamik_okur(monkeypatch, tmp_path):
    yakalanan = []

    def fake_urlopen(req, timeout=None):
        yakalanan.append(req.full_url)
        return _SahteYanit(b'{"ok":true}')

    monkeypatch.setenv("MLX_SERVE_URL", "http://127.0.0.1:19999")
    monkeypatch.setenv("FILMFACTORY_MLX_LOCK", str(tmp_path / "mlx.lock"))
    monkeypatch.setattr(_mlx_istemci.urllib.request, "urlopen", fake_urlopen)
    veri, _ = mlx_medya.istek("/v1/images/generations", {"model": "m"}, dry=False)
    assert json.loads(veri) == {"ok": True}
    assert yakalanan == ["http://127.0.0.1:19999/v1/images/generations"]


def test_doctor_mlx_yerlesik_kontrol():
    ps_1 = "/Applications/MLX-Serve.app/Contents/MacOS/mlx-serve --port 11234 --max-resident-models 1\n"
    ps_2 = "/Applications/MLX-Serve.app/Contents/MacOS/mlx-serve --port 11234 --max-resident-models=2\n"

    assert doctor._mlx_resident_limiti(ps_1) == 1
    assert doctor._mlx_resident_limiti(ps_2) == 2
    assert doctor._mlx_resident_limiti("python3 server.py\n") is None

    r48_1 = doctor.mlx_yerlesik_kontrol(machine={"total_mib": 49152}, ps_cikti=ps_1)
    assert r48_1 is not None
    assert r48_1[0] == "ONERILEN"
    assert r48_1[1] is False
    assert "--max-resident-models 1" in r48_1[2]
    assert "48 GB+" in r48_1[3]

    r48_2 = doctor.mlx_yerlesik_kontrol(machine={"total_mib": 49152}, ps_cikti=ps_2)
    assert r48_2 is not None
    assert r48_2[0] == "BILGI"
    assert r48_2[1] is True

    r24_1 = doctor.mlx_yerlesik_kontrol(machine={"total_mib": 24576}, ps_cikti=ps_1)
    assert r24_1 is not None
    assert r24_1[0] == "BILGI"
    assert r24_1[1] is True
