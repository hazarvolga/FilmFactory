"""Duzenleme motoru: model onbellekte tam degilse sessiz indirme yok, zaman siniri, 4 bit. Gercek model calismaz."""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import gorsel  # noqa: E402

MODEL = "Qwen/Qwen-Image-Edit-2511"


def _onbellek(tmp_path, monkeypatch, durum):
    monkeypatch.setenv("HF_HUB_CACHE", str(tmp_path / "hub"))
    d = tmp_path / "hub" / f"models--{MODEL.replace('/', '--')}"
    if durum == "yok":
        return
    (d / "blobs").mkdir(parents=True)
    (d / "snapshots" / "abc").mkdir(parents=True)
    (d / "snapshots" / "abc" / "model_index.json").write_text("{}")
    if durum == "yarim":
        (d / "blobs" / "x.incomplete").write_bytes(b"0")


@pytest.mark.parametrize("durum", ["yok", "yarim", "tam"])
def test_onbellek_durumu(tmp_path, monkeypatch, durum):
    _onbellek(tmp_path, monkeypatch, durum)
    assert gorsel.hf_onbellek_durumu(MODEL) == durum


def _hazir(monkeypatch):
    monkeypatch.setattr(gorsel.shutil, "which", lambda x: "/bin/" + x)
    monkeypatch.setattr(gorsel._ortak, "ayarlar", lambda: {"gorsel": {"edit": "mflux-qwen-edit"}})


def test_yarim_modelde_indirme_yapilmaz_acik_hata(tmp_path, monkeypatch, capsys):
    _onbellek(tmp_path, monkeypatch, "yarim")
    _hazir(monkeypatch)
    monkeypatch.setattr(gorsel.subprocess, "run", lambda *a, **k: pytest.fail("motor calistirildi"))
    with pytest.raises(SystemExit) as e:
        gorsel.calistir_motor("edit", "x", tmp_path / "o.png", gorseller=[tmp_path / "g.png"])
    assert e.value.code == 4
    err = capsys.readouterr().err
    assert "yarim" in err and "58 GB" in err and "huggingface-cli download" in err


def test_tam_modelde_dort_bit_ve_zaman_siniri(tmp_path, monkeypatch):
    _onbellek(tmp_path, monkeypatch, "tam")
    _hazir(monkeypatch)
    yakala = {}

    def run(argv, **k):
        yakala.update(argv=argv, timeout=k.get("timeout"))
        Path(argv[argv.index("--output") + 1]).write_bytes(b"png")
        return subprocess.CompletedProcess(argv, 0, "", "")

    monkeypatch.setattr(gorsel.subprocess, "run", run)
    gorsel.calistir_motor("edit", "x", tmp_path / "o.png", gorseller=[tmp_path / "g.png"])
    assert yakala["argv"][yakala["argv"].index("--quantize") + 1] == "4"
    assert yakala["timeout"] == 1200


def test_zaman_asiminda_acik_hata(tmp_path, monkeypatch, capsys):
    _onbellek(tmp_path, monkeypatch, "tam")
    _hazir(monkeypatch)

    def run(argv, **k):
        raise subprocess.TimeoutExpired(argv, k.get("timeout"))

    monkeypatch.setattr(gorsel.subprocess, "run", run)
    with pytest.raises(SystemExit):
        gorsel.calistir_motor("edit", "x", tmp_path / "o.png", gorseller=[tmp_path / "g.png"])
    assert "bitmedi" in capsys.readouterr().err


# --- MLX-Serve duzenleme dali (/v1/images/edits, multipart) ---
def test_varsayilan_duzenleme_motoru_mlx_serve():
    assert gorsel.VARSAYILAN_MOTOR["edit"] == "mlx-serve"


def test_mlx_serve_duzenleme_dry_run_istek_yazar(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(gorsel._ortak, "ayarlar", lambda: {})
    gorsel.calistir_motor("edit", "sharpen city", tmp_path / "o.png", 640, 384, 7, [tmp_path / "g.png"], dry=True)
    out = capsys.readouterr().out
    assert "/v1/images/edits" in out and "image[]=1" in out and not (tmp_path / "o.png").exists()


def test_mlx_serve_duzenleme_kaynaksiz_hata(tmp_path, monkeypatch):
    monkeypatch.setattr(gorsel._ortak, "ayarlar", lambda: {})
    with pytest.raises(SystemExit):
        gorsel.calistir_motor("edit", "x", tmp_path / "o.png", gorseller=[])


def test_mlx_serve_duzenleme_multipart_gonderir_ve_yazar(tmp_path, monkeypatch):
    import base64
    import mlx_medya
    monkeypatch.setattr(gorsel._ortak, "ayarlar", lambda: {})
    monkeypatch.setattr(mlx_medya, "model_sec", lambda *a, **k: "Runpod/FLUX.2-klein-4B-mflux-4bit")
    kaynak = tmp_path / "g.png"
    kaynak.write_bytes(b"\x89PNGkaynak")
    yakala = {}

    class Yanit:
        def __init__(self, b): self.b = b
        def read(self): return self.b
        headers = {"content-type": "application/json"}
        def __enter__(self): return self
        def __exit__(self, *a): return False

    def acik(req, timeout=None):
        yakala["req"] = req
        return Yanit(('{"data":[{"b64_json":"' + base64.b64encode(b"SONUC").decode() + '"}]}').encode())

    monkeypatch.setattr(mlx_medya.urllib.request, "urlopen", acik)
    cikti = tmp_path / "o.png"
    gorsel.calistir_motor("edit", "sharpen city", cikti, 640, 384, 7, [kaynak])
    req = yakala["req"]
    assert req.full_url.endswith("/v1/images/edits")
    assert req.get_header("Content-type").startswith("multipart/form-data; boundary=")
    assert b'name="image[]"' in req.data and b"kaynak" in req.data and b'name="prompt"' in req.data
    assert cikti.read_bytes() == b"SONUC"
