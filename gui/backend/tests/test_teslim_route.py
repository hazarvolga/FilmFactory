"""Teslim paketi uclari: GET liste (gercek `sinema.py teslim liste`), POST paket engel varsa 409, yoksa is kuyruguna."""

from __future__ import annotations

import functools
import json
import subprocess
import tempfile
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from gui.backend import guards
from gui.backend.app import app
from gui.backend.routes import teslim as teslim_route

client = TestClient(app)
SLUG = "teslim-film"
API = f"/api/projects/{SLUG}/teslim/paket"


@pytest.fixture
def film(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    f = tmp_path / "Filmler" / SLUG
    (f / "03_previz").mkdir(parents=True)
    (f / "08_teslim" / "masters").mkdir(parents=True)
    (f / "03_previz" / "shotlist.json").write_text(
        json.dumps({"film": SLUG, "territory": ["TR"], "h3_lisans_kabul": True, "shots": [{"id": "sc01_sh01", "engine": "kod"}]}),
        encoding="utf-8")
    monkeypatch.setattr(guards, "FILMLER_DIR", tmp_path / "Filmler")
    return f


@functools.lru_cache(maxsize=1)
def _gecerli_mp4_baytlari() -> bytes:
    """Gercek sinema.py teslim liste alt sureci icin tek seferlik minik gecerli HEVC10+AAC MP4."""
    hb = Path("/opt/homebrew/bin/ffmpeg")
    ff = str(hb) if hb.is_file() else "ffmpeg"
    with tempfile.TemporaryDirectory() as d:
        kok = Path(d)
        wav = kok / "ses.wav"
        mp4 = kok / "master.mp4"
        subprocess.run(
            [ff, "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=0.5", "-ar", "48000", str(wav)],
            check=True,
        )
        subprocess.run(
            [
                ff,
                "-v",
                "error",
                "-y",
                "-f",
                "lavfi",
                "-i",
                "color=size=64x64:rate=4:duration=0.5",
                "-i",
                str(wav),
                "-c:v",
                "libx265",
                "-pix_fmt",
                "yuv420p10le",
                "-tag:v",
                "hvc1",
                "-x265-params",
                "log-level=error:pools=1",
                "-c:a",
                "aac",
                str(mp4),
            ],
            check=True,
        )
        return mp4.read_bytes()


def _hazirla(film: Path) -> None:
    (film / "08_teslim" / "masters" / "m.mp4").write_bytes(_gecerli_mp4_baytlari())
    (film / "08_teslim" / "LICENSE_REPORT.md").write_text("# L\n- Kritik lisans engeli gorulmedi.\n", encoding="utf-8")


@pytest.fixture
def isler(monkeypatch: pytest.MonkeyPatch) -> list[dict]:
    kayit: list[dict] = []

    async def start_job(komut, argv, **kw):
        kayit.append({"komut": komut, "argv": list(argv), **kw})
        return SimpleNamespace(job_id="t1")
    monkeypatch.setattr(teslim_route.runner, "start_job", start_job)
    return kayit


def test_get_liste_gercek_skill_ile_eksik_zorunlu(film):
    r = client.get(API)
    assert r.status_code == 200, r.text
    d = r.json()
    ogeler = {o["id"]: o for o in d["ogeler"]}
    assert ogeler["master"]["zorunlu"] is True and ogeler["master"]["var"] is False
    assert d["hazir"] is False and set(d["eksik_zorunlu"]) == {"master", "lisans_raporu"}


def test_post_engel_varsa_409_ve_is_yok(film, isler):
    r = client.post(API, json={"ogeler": ["stemler"]})
    assert r.status_code == 409
    assert any("master" in e for e in r.json()["detail"]["engeller"])
    assert isler == []


def test_post_hazirsa_teslim_paket_kuyrukta(film, isler):
    _hazirla(film)
    r = client.post(API, json={"ogeler": ["stemler", "afis", "stemler"]})
    assert r.status_code == 200, r.text
    assert isler[0]["komut"] == "teslim" and not isler[0].get("is_gpu")
    assert isler[0]["argv"] == ["paket", str(film.resolve()), "--oge", "stemler", "--oge", "afis"]


def test_post_bilinmeyen_oge_422(film, isler):
    _hazirla(film)
    assert client.post(API, json={"ogeler": ["../x"]}).status_code == 422
    assert isler == []


def test_post_lisans_kapisi_409(film, isler):
    _hazirla(film)
    sl = film / "03_previz" / "shotlist.json"
    sl.write_text(json.dumps({"territory": ["TR"], "h3_lisans_kabul": False, "shots": [{"id": "a", "engine": "h3"}]}), encoding="utf-8")
    r = client.post(API, json={})
    assert r.status_code == 409 and any("h3_lisans_kabul" in e for e in r.json()["detail"]["engeller"])
    assert isler == []


def test_get_master_adaylari_ve_onerilen(film):
    _hazirla(film)
    (film / "08_teslim" / "masters" / "teslim-film_2160p_ai_RENK.mp4").write_bytes(b"rr")
    d = client.get(API).json()
    assert d["master_onerilen"] == "08_teslim/masters/teslim-film_2160p_ai_RENK.mp4"
    aday = next(a for a in d["master_adaylari"] if a["onerilen"])
    assert aday["renk"] == "renk" and aday["cozunurluk"] == 2160 and aday["boyut"] == 2


def test_post_acik_master_argv(film, isler):
    _hazirla(film)
    r = client.post(API, json={"ogeler": [], "master": "08_teslim/masters/m.mp4"})
    assert r.status_code == 200, r.text
    assert isler[0]["argv"] == ["paket", str(film.resolve()), "--master", "08_teslim/masters/m.mp4"]


def test_post_gecersiz_master_yolu(film, isler):
    _hazirla(film)
    assert client.post(API, json={"master": "08_teslim/LICENSE_REPORT.md"}).status_code == 422
    assert client.post(API, json={"master": "08_teslim/masters/yok.mp4"}).status_code == 404
    assert client.post(API, json={"master": "../../disari.mp4"}).status_code == 403
    assert isler == []


@pytest.mark.parametrize("icerik", [b"", b"bozuk-mp4-verisi"])
def test_post_sifir_bayt_veya_bozuk_master_409(film, isler, icerik):
    _hazirla(film)
    (film / "08_teslim" / "masters" / "m.mp4").write_bytes(icerik)
    g = client.get(API)
    assert g.status_code == 200 and g.json()["hazir"] is False
    r = client.post(API, json={"ogeler": []})
    assert r.status_code == 409
    assert any("master" in e.lower() for e in r.json()["detail"]["engeller"])
    assert isler == []


def test_post_acik_master_ikinci_aday_http_dogrulama(film, isler):
    _hazirla(film)
    # 1. Varsayilan onerilen bozuk (0 bayt), acik master gecerli ikinci aday -> GET/POST basarili
    bozuk_varsayilan = film / "08_teslim" / "masters" / "teslim-film_2160p_ai_RENK.mp4"
    bozuk_varsayilan.write_bytes(b"")
    assert client.post(API, json={"ogeler": []}).status_code == 409
    g_acik = client.get(API, params={"master": "08_teslim/masters/m.mp4"})
    assert g_acik.status_code == 200 and g_acik.json()["hazir"] is True
    r_ok = client.post(API, json={"ogeler": [], "master": "08_teslim/masters/m.mp4"})
    assert r_ok.status_code == 200, r_ok.text
    assert isler[-1]["argv"] == ["paket", str(film.resolve()), "--master", "08_teslim/masters/m.mp4"]

    # 2. Varsayilan gecerli, acik master bozuk ikinci aday -> 409 ve yeni is yok
    bozuk_varsayilan.write_bytes(_gecerli_mp4_baytlari())
    (film / "08_teslim" / "masters" / "bozuk2.mp4").write_bytes(b"")
    onceki_is = len(isler)
    r_red = client.post(API, json={"ogeler": [], "master": "08_teslim/masters/bozuk2.mp4"})
    assert r_red.status_code == 409
    assert any("bozuk2.mp4" in e for e in r_red.json()["detail"]["engeller"])
    assert len(isler) == onceki_is
