"""Tarif ve serbest host HTML kurucu (_kod_runtime): importmap, cfg kacisi, onizleme CSP'si."""
import base64
import hashlib
import json
import re
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _kod_runtime  # noqa: E402

SAHTE_KOK = Path(__file__).resolve().parent / "fixtures" / "kod_runtime_kok"
ASSET = "http://127.0.0.1:5182/api/studio/kod-varlik/tok123/"


@pytest.fixture(autouse=True)
def sahte_kok(monkeypatch):
    monkeypatch.setenv("FF_KOD_RUNTIME_KOK", str(SAHTE_KOK))


def _cfg(**ek):
    taban = {"surum": 1, "mod": "serbest", "width": 640, "height": 360, "fps": 24, "frames": 48, "seed": 1,
             "renderer": _kod_runtime.RENDERER_VARSAYILAN, "overlay": False, "onizleme": False, "modul_url": None,
             "tarif": None, "set": None, "kamera": None, "zaman": {"baslangic_s": 0.0}, "look": {},
             "varliklar": [], "bake_url": None}
    return {**taban, **ek}


def _cfg_oku(html):
    m = re.search(r'<script type="application/json" id="ff-cfg">(.*?)</script>', html, re.S)
    return json.loads(m.group(1))


def _film(tmp_path, shot):
    film = tmp_path / "film"
    (film / "03_previz").mkdir(parents=True)
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [shot]}), encoding="utf-8")
    return film


def test_runtime_kok_env():
    assert _kod_runtime.runtime_kok() == SAHTE_KOK


def test_importmap_capture_kipinde_file_uri():
    im = _kod_runtime.importmap(None)["imports"]
    for anahtar in ("three", "three/webgpu", "three/tsl", "three/addons/", "ff/"):
        assert im[anahtar].startswith("file://"), anahtar
    assert im["ff/"].endswith("/")
    assert im["three/addons/"].endswith("/")
    assert im["ff/"] == SAHTE_KOK.resolve().as_uri() + "/"


def test_importmap_onizleme_kipinde_asset_kok_onekli():
    im = _kod_runtime.importmap(ASSET)["imports"]
    assert all(v.startswith(ASSET) for v in im.values())
    assert im["three"] == ASSET + "three/build/three.module.js"
    assert im["ff/"] == ASSET + "ff/"


def test_host_html_cfg_kacisli_ve_yer_tutucu_kalmaz():
    html = _kod_runtime.host_html(_cfg(tarif={"not": "</script><script>alert(1)</script>"}))
    assert "__FF_" not in html
    assert "</script><script>alert(1)" not in html
    assert _cfg_oku(html)["tarif"]["not"] == "</script><script>alert(1)</script>"
    assert "Content-Security-Policy" not in html


def test_host_html_onizleme_csp_meta_ekler():
    html = _kod_runtime.host_html(_cfg(onizleme=True), asset_kok=ASSET)
    assert 'http-equiv="Content-Security-Policy"' in html
    assert ASSET + "three/build/three.module.js" in html


def test_onizleme_csp_default_src_none_ve_frame_yok():
    csp = _kod_runtime.onizleme_csp(ASSET, ["'sha256-AAA='"])
    assert csp.startswith("default-src 'none';")
    assert "unsafe-eval" not in csp
    assert "frame-src" not in csp and "frame-ancestors" not in csp
    assert "script-src 'sha256-AAA=' " + ASSET in csp
    assert "base-uri 'none'" in csp and "form-action 'none'" in csp
    assert csp == _kod_runtime.onizleme_csp(ASSET, ["'sha256-AAA='"])


@pytest.mark.parametrize("kotu", ["javascript:alert(1)/", "http://x/; script-src *", "http://x", "http://x/ y/",
                                  "http://x/'"])
def test_onizleme_csp_kotu_asset_reddeder(kotu):
    with pytest.raises(ValueError):
        _kod_runtime.onizleme_csp(kotu, [])


def test_satir_ici_hash_csp_ile_eslesir():
    html = _kod_runtime.host_html(_cfg(onizleme=True), asset_kok=ASSET)
    importmap = re.search(r'<script type="importmap">(.*?)</script>', html, re.S).group(1)
    beklenen = "'sha256-" + base64.b64encode(hashlib.sha256(importmap.encode("utf-8")).digest()).decode() + "'"
    hashler = _kod_runtime.satir_ici_hashler(html)
    assert beklenen in hashler
    assert len(hashler) == 3
    csp = re.search(r'content="([^"]*)"', html).group(1)
    for h in hashler:
        assert h in csp


def test_serbest_html_modul_boyutu_siniri(tmp_path):
    shot = {"id": "p1", "duration_s": 2.0}
    film = _film(tmp_path, shot)
    modul = tmp_path / "buyuk.mjs"
    modul.write_bytes(b"x" * (_kod_runtime.MODUL_MAKS_BAYT + 1))
    with pytest.raises(ValueError):
        _kod_runtime.serbest_html(shot, film, modul, 640, 360, 24)


def test_serbest_html_cfg(tmp_path):
    shot = {"id": "p1", "duration_s": 2.0, "seed": 9}
    film = _film(tmp_path, shot)
    modul = film / "03_previz" / "kod" / "serbest" / "p1.mjs"
    modul.parent.mkdir(parents=True)
    modul.write_text("export const duration = 2.0;", encoding="utf-8")
    cfg = _cfg_oku(_kod_runtime.serbest_html(shot, film, modul, 640, 360, 24))
    assert cfg["mod"] == "serbest"
    assert cfg["frames"] == 48
    assert cfg["seed"] == 9
    assert cfg["modul_url"] == modul.resolve().as_uri()
    assert cfg["renderer"] == "webgpu-forcewebgl"
    assert cfg["onizleme"] is False
    cfg2 = _cfg_oku(_kod_runtime.serbest_html(shot, film, modul, 640, 360, 24, asset_kok=ASSET))
    assert cfg2["modul_url"] == ASSET + "sahne/p1.mjs"
    assert cfg2["onizleme"] is True


def test_tarif_html_cfg(tmp_path):
    shot = {"id": "p1", "duration_s": 3.0, "kod_tarif": {"atmosfer": {"ad": "sis"}, "seed": 5}}
    film = _film(tmp_path, shot)
    cfg = _cfg_oku(_kod_runtime.tarif_html(shot, film, 640, 360, 24))
    assert cfg["mod"] == "tarif"
    assert cfg["tarif"]["atmosfer"]["ad"] == "sis"
    assert cfg["seed"] == 5
    assert cfg["frames"] == 72
    assert cfg["kamera"] == cfg["tarif"]["kamera"]


def test_look_yalniz_isik_alanlari(tmp_path):
    shot = {"id": "p1"}
    film = _film(tmp_path, shot)
    (film / "01_bible").mkdir()
    (film / "01_bible" / "look_dna.json").write_text(json.dumps({
        "isik_profili": {"ana_yon": "sol", "kontrast_duzeyi": "yuksek"},
        "dp_lens_kilidi": {"renk_notrlugu": "sicak"}, "palet": "turuncu",
    }), encoding="utf-8")
    look = _kod_runtime.look_isik(film)
    assert look.get("ana_yon") == "sol"
    assert "renk_notrlugu" not in json.dumps(look) and "palet" not in json.dumps(look)


def test_renderer_varsayilan_faz0_secenegi():
    assert _kod_runtime.RENDERER_VARSAYILAN in _kod_runtime.RENDERER_SECENEKLERI
    assert _kod_runtime.RENDERER_VARSAYILAN == "webgpu-forcewebgl"
    assert _kod_runtime.RENDERER_YEDEK == "webgl"
    assert _kod_runtime.CHROME_EK_BAYRAK == ""
