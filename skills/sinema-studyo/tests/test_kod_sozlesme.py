"""Python (_kod_runtime, _kod_tarif) ile JS (kod_runtime) arasindaki sozlesme: importmap, cfg, bake kipi, sinirlar.

Gercek kod_runtime koku kullanilir (sahte kok degil). JS tarafi `node` ile okunur; node yoksa atlanir.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _kod_runtime  # noqa: E402
import _kod_tarif  # noqa: E402

GERCEK_KOK = Path(__file__).resolve().parent.parent / "kod_runtime"
SAHTE_KOK = Path(__file__).resolve().parent / "fixtures" / "kod_runtime_kok"
ASSET = "http://127.0.0.1:5182/api/studio/kod-varlik/tok123/"
NODE = shutil.which("node")

pytestmark = pytest.mark.skipif(NODE is None or not (GERCEK_KOK / "host" / "cfg.js").is_file(),
                                reason="node ya da kod_runtime yok")


@pytest.fixture(autouse=True)
def gercek_kok(monkeypatch):
    monkeypatch.delenv("FF_KOD_RUNTIME_KOK", raising=False)


def _node(betik: str) -> object:
    """kod_runtime icinden ES modulu calistirir; son satiri JSON olarak dondurur."""
    r = subprocess.run([NODE, "--input-type=module", "-e", betik], cwd=GERCEK_KOK, capture_output=True,
                       text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout.strip().splitlines()[-1])


def _yol(uri: str) -> str:
    """file:// URI'yi sembolik baglari cozulmus yola cevirir (sonda / korunur)."""
    p = urlparse(uri)
    if p.scheme != "file":
        return uri
    return str(Path(unquote(p.path)).resolve()) + ("/" if uri.endswith("/") else "")


def test_importmap_onizleme_python_ve_js_ayni():
    js = _node(f"import {{ importmap }} from './araclar/html_kur.mjs'; console.log(JSON.stringify(importmap({ASSET!r})));")
    assert _kod_runtime.importmap(ASSET) == js


def test_importmap_capture_python_ve_js_ayni():
    js = _node("import { importmap } from './araclar/html_kur.mjs'; console.log(JSON.stringify(importmap()));")
    py = _kod_runtime.importmap(None)
    assert {k: _yol(v) for k, v in py["imports"].items()} == {k: _yol(v) for k, v in js["imports"].items()}


def test_three_adi_webgpu_derlemesine_gider():
    im = _kod_runtime.importmap(ASSET)["imports"]
    assert im["three"] == im["three/webgpu"] == ASSET + "three/build/three.webgpu.js"
    assert im["three/tsl"] == ASSET + "three/build/three.tsl.js"


def test_cfg_alanlari_python_ve_js_ayni(tmp_path):
    film = tmp_path / "film"
    (film / "03_previz").mkdir(parents=True)
    shot = {"id": "p1", "duration_s": 1.0, "kod_sablon": "tarif",
            "kod_tarif": {"atmosfer": {"ad": "sis"}, "ozne": {"tur": "prosedurel", "ad": "heykel"}}}
    html = _kod_runtime.tarif_html(shot, film, 320, 180, 24, overlay=True)
    cfg = json.loads(html.split('id="ff-cfg">', 1)[1].split("</script>", 1)[0])
    js = _node("import { cfgYap } from './araclar/html_kur.mjs'; import { cfgDogrula } from './host/cfg.js';"
               f"const c = cfgDogrula({json.dumps(cfg)});"
               "console.log(JSON.stringify({anahtar: Object.keys(cfgYap()).sort(), overlay: c.overlay, mod: c.mod}));")
    assert sorted(cfg) == js["anahtar"]
    assert js["overlay"] is True and js["mod"] == "tarif"


def test_host_cfg_okuma_yolu_ayni():
    sablon = (GERCEK_KOK / "host" / "sahne.html").read_text(encoding="utf-8")
    assert '<script type="application/json" id="ff-cfg">__FF_CFG__</script>' in sablon
    assert 'getElementById("ff-cfg")' in sablon
    assert (SAHTE_KOK / "host" / "sahne.html").read_text(encoding="utf-8") == sablon


def test_bake_kipi_parametresi_ayni():
    js = _node("import { bakeKipiMi } from './host/cfg.js';"
               f"console.log(JSON.stringify(bakeKipiMi('?' + {_kod_runtime.BAKE_PARAMETRE!r})));")
    assert js is True


def test_ruzgar_siniri_katalog_python_ve_calisma_zamani_ayni():
    js = _node("import { RUZGAR_SINIR } from './atmosfer/ortak.js'; console.log(JSON.stringify(RUZGAR_SINIR));")
    alt, ust, _ = _kod_tarif._SINIR["atmosfer.ruzgar"]
    assert [alt, ust] == js == [-5, 5]
    katalog = _kod_tarif.katalog_yukle(GERCEK_KOK)
    ruzgarlilar = {ad: g["parametreler"]["ruzgar"] for ad, g in katalog["atmosfer"].items()
                   if "ruzgar" in g.get("parametreler", {})}
    assert len(ruzgarlilar) >= 9
    for ad, p in ruzgarlilar.items():
        assert [p["min"], p["max"]] == [alt, ust], ad


def test_statik_kural_kimlikleri_python_aciklamalariyla_ayni():
    import _kod_serbest
    js = _node("import { KURAL_KIMLIKLERI } from './denetim/statik.mjs';"
               "console.log(JSON.stringify([...KURAL_KIMLIKLERI].sort()));")
    assert sorted(k for k, _ in _kod_serbest.KURALLAR) == js


def test_katalog_sayisal_sinirlari_python_ile_ayni():
    katalog = _kod_tarif.katalog_yukle(GERCEK_KOK)
    for grup in ("atmosfer", "donusum", "ozne"):
        for kimlik, girdi in katalog[grup].items():
            for ad, p in girdi["parametreler"].items():
                if p["tur"] == "secim":
                    continue
                alt, ust, _ = _kod_tarif._SINIR[f"{grup}.{ad}"]
                assert [p["min"], p["max"]] == [alt, ust], f"{grup}.{kimlik}.{ad}"


def test_cfg_gommede_kucuktur_isareti_kacirilir_python_ve_js_ayni(tmp_path):
    """M6: `<!--<script` gibi serbest metin betik verisini bozmasin; `<` her yerde \\u003c olarak gomulur."""
    metin = "sicak <!--<script> ana yon </script> son"
    py = _kod_runtime._json_kacis({"look": {"ana_yon": metin}})
    assert "<" not in py
    assert json.loads(py) == {"look": {"ana_yon": metin}}
    js = _node("import { hostHtml, cfgYap } from './araclar/html_kur.mjs';"
               f"const h = hostHtml(cfgYap({{ look: {{ ana_yon: {json.dumps(metin)} }} }}));"
               "const ic = h.split('id=\"ff-cfg\">')[1].split('</script>')[0];"
               "console.log(JSON.stringify({ kucuk: ic.includes('<'), deger: JSON.parse(ic).look.ana_yon }));")
    assert js == {"kucuk": False, "deger": metin}
