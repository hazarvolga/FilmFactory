"""Faz 5.3: sandbox önizleme belgesi (srcdoc + hash'li CSP) ve token'lı yerel varlık yolu.

Gerçek Chrome, GPU ya da sinema.py çağrısı yok; kod_runtime kökü skill testlerinin sahte köküdür.
"""
from __future__ import annotations

import json
import re

import pytest
from fastapi.testclient import TestClient

from gui.backend import kod_onizleme
from gui.backend.app import app
from gui.backend.tests.film_root import REPO, ROOT

client = TestClient(app)
SLUG = "kod-onizleme-film"
FILM = (ROOT / SLUG).resolve()
SAHTE_RUNTIME = REPO / "skills" / "sinema-studyo" / "tests" / "fixtures" / "kod_runtime_kok"
KOK = "http://127.0.0.1:5182"
TARIF = {"surum": 1, "katman": "3b", "sure_s": 2.0, "seed": 7, "atmosfer": {"ad": "kar_firtinasi", "yogunluk": 0.5}}
MODUL = "export const duration = 2.0;\nexport async function init(ctx) {}\nexport function renderAt(t) {}\n"


@pytest.fixture(scope="module", autouse=True)
def kod_filmi(tmp_path_factory):
    (FILM / "03_previz" / "kod" / "serbest").mkdir(parents=True, exist_ok=True)
    shots = [{"id": "sc01_sh01", "kod_sablon": "tarif", "kod_tarif": TARIF},
             {"id": "sc01_sh02", "kod_mod": "serbest", "duration_s": 2.0},
             {"id": "sc01_sh03", "kod_mod": "serbest", "duration_s": 2.0},
             {"id": "sc01_sh04"}]
    (FILM / "03_previz" / "shotlist.json").write_text(json.dumps({"fps": 24, "aspect": "16:9", "shots": shots}),
                                                      encoding="utf-8")
    for plan in ("sc01_sh02", "sc01_sh03"):
        (FILM / "03_previz" / "kod" / "serbest" / f"{plan}.mjs").write_text(MODUL, encoding="utf-8")
    (FILM / "continuity.json").write_text("{}", encoding="utf-8")
    three = tmp_path_factory.mktemp("three")
    (three / "build").mkdir()
    (three / "build" / "three.module.js").write_text("export const REVISION = 'test';\n", encoding="utf-8")
    (three / "build" / "gizli.py").write_text("print(1)\n", encoding="utf-8")
    (three / "examples" / "jsm" / "math").mkdir(parents=True)
    (three / "examples" / "jsm" / "math" / "ImprovedNoise.js").write_text("export {};\n", encoding="utf-8")
    return three


@pytest.fixture(autouse=True)
def ortam(monkeypatch, kod_filmi):
    monkeypatch.setenv("FF_KOD_RUNTIME_KOK", str(SAHTE_RUNTIME))
    monkeypatch.setattr(kod_onizleme, "three_kok", lambda: kod_filmi)


def _belge(plan: str, **params) -> dict:
    r = client.get(f"/api/projects/{SLUG}/shots/{plan}/kod-onizleme-belge", params={"kok": KOK, **params})
    assert r.status_code == 200, r.text
    return r.json()


def _csp(srcdoc: str) -> str:
    m = re.search(r'<meta http-equiv="Content-Security-Policy" content="([^"]+)">', srcdoc)
    assert m, "CSP meta yok"
    return m.group(1)


# --- belge --------------------------------------------------------------------

def test_belge_csp_default_src_none_ve_hash_eslesir():
    import _kod_runtime
    veri = _belge("sc01_sh01")
    csp = _csp(veri["srcdoc"])
    assert csp.startswith("default-src 'none';")
    asset = f"{KOK}/api/studio/kod-varlik/{veri['token']}/"
    assert veri["asset_kok"] == asset
    hashler = _kod_runtime.satir_ici_hashler(veri["srcdoc"])
    assert hashler and f"script-src {' '.join(hashler)} {asset};" in csp
    assert f"connect-src {asset};" in csp
    assert "unsafe-eval" not in csp and "'unsafe-inline'" not in csp.split("script-src")[1].split(";")[0]
    assert veri["ttl_sn"] == 600 and veri["mod"] == "tarif"
    assert veri["renderer"] == "webgpu-forcewebgl"
    assert asset + "three/build/three.webgpu.js" in veri["srcdoc"]


def test_belge_allow_same_origin_icermez():
    srcdoc = _belge("sc01_sh01")["srcdoc"]
    assert "allow-same-origin" not in srcdoc and "sandbox" not in srcdoc


def test_belge_serbest_modul_url_ve_denetim():
    veri = _belge("sc01_sh02", fps=30)
    assert veri["mod"] == "serbest" and veri["fps"] == 30
    assert f"{veri['asset_kok']}sahne/sc01_sh02.mjs" in veri["srcdoc"]
    assert veri["denetim"]["gecerli"] is False and veri["denetim"]["neden"]
    assert (veri["width"], veri["height"]) == (1280, 720)


def test_belge_kod_katmani_olmayan_plan_409():
    r = client.get(f"/api/projects/{SLUG}/shots/sc01_sh04/kod-onizleme-belge", params={"kok": KOK})
    assert r.status_code == 409


@pytest.mark.parametrize("kok", ["https://evil.example", "http://127.0.0.1:5182/", "javascript:x",
                                 "http://127.0.0.1:5182\"; script-src *", "http://10.0.0.2:5182"])
def test_belge_gecersiz_kok_422(kok):
    r = client.get(f"/api/projects/{SLUG}/shots/sc01_sh01/kod-onizleme-belge", params={"kok": kok})
    assert r.status_code == 422


def test_belge_plan_deseni_400_ve_fps_siniri():
    assert client.get(f"/api/projects/{SLUG}/shots/a..b/kod-onizleme-belge", params={"kok": KOK}).status_code == 400
    r = client.get(f"/api/projects/{SLUG}/shots/sc01_sh01/kod-onizleme-belge", params={"kok": KOK, "fps": 500})
    assert r.status_code == 422


def test_belge_dogrudan_onek_secilebilir():
    veri = _belge("sc01_sh01", onek="/api/kod-varlik/")
    assert veri["asset_kok"] == f"{KOK}/api/kod-varlik/{veri['token']}/"


# --- varlık yolu --------------------------------------------------------------

def _varlik(token: str, yol: str):
    return client.get(f"/api/kod-varlik/{token}/{yol}")


def test_varlik_cors_basliklari():
    tok = _belge("sc01_sh02")["token"]
    r = _varlik(tok, "three/build/three.module.js")
    assert r.status_code == 200 and "REVISION" in r.text
    assert r.headers["content-type"].startswith("text/javascript")
    assert r.headers["access-control-allow-origin"] == "*"
    assert r.headers["cross-origin-resource-policy"] == "cross-origin"
    assert r.headers["cache-control"] == "no-store"
    assert r.headers["x-content-type-options"] == "nosniff"
    assert _varlik(tok, "three/examples/jsm/math/ImprovedNoise.js").status_code == 200
    assert _varlik(tok, "ff/katalog.json").headers["content-type"].startswith("application/json")
    assert _varlik(tok, "ff/ornekler/kup.mjs").status_code == 200
    assert _varlik(tok, "sahne/sc01_sh02.mjs").text == MODUL


def test_varlik_token_suresi_dolunca_404(monkeypatch):
    tok = _belge("sc01_sh01")["token"]
    assert _varlik(tok, "three/build/three.module.js").status_code == 200
    simdi = kod_onizleme.TOKENLER._saat()
    monkeypatch.setattr(kod_onizleme.TOKENLER, "_saat", lambda: simdi + 601)
    assert _varlik(tok, "three/build/three.module.js").status_code == 404


@pytest.mark.parametrize("yol", ["..%2F..%2Fcontinuity.json", "ff/%2E%2E/%2E%2E/continuity.json",
                                 "three/build/..%2F..%2F..%2Fetc%2Fpasswd", "%2Fetc%2Fpasswd",
                                 "three/build/gizli.py", "ff/", "three/build/yok.js"])
def test_varlik_yol_kacisi_404(yol):
    tok = _belge("sc01_sh02")["token"]
    assert _varlik(tok, yol).status_code == 404


def test_varlik_baska_planin_modulu_404():
    tok = _belge("sc01_sh02")["token"]
    assert _varlik(tok, "sahne/sc01_sh03.mjs").status_code == 404
    tarif_tok = _belge("sc01_sh01")["token"]
    assert _varlik(tarif_tok, "sahne/sc01_sh02.mjs").status_code == 404


def test_varlik_tokensiz_ya_da_uydurma_404():
    assert _varlik("uydurma-belirtec-0000", "three/build/three.module.js").status_code == 404


# --- birim: OnizlemeTokenleri -------------------------------------------------

def test_coz_sembolik_bag_disari_cikamaz(tmp_path):
    kok = tmp_path / "kok"
    kok.mkdir()
    (tmp_path / "disari.js").write_text("x", encoding="utf-8")
    (kok / "bag.js").symlink_to(tmp_path / "disari.js")
    (kok / "ic.js").write_text("y", encoding="utf-8")
    t = kod_onizleme.OnizlemeTokenleri()
    tok = t.ver({"ff": kok})
    assert t.coz(tok, "ff/ic.js") == (kok / "ic.js").resolve()
    assert t.coz(tok, "ff/bag.js") is None
    assert t.coz(tok, "ff/.gizli.js") is None
    assert t.coz(tok, "ffx/ic.js") is None


def test_token_ttl_ve_ust_sinir(tmp_path):
    (tmp_path / "a.js").write_text("a", encoding="utf-8")
    saat = [1000.0]
    t = kod_onizleme.OnizlemeTokenleri(saat=lambda: saat[0], maks=2)
    a, b, c = (t.ver({"ff": tmp_path}) for _ in range(3))
    assert t.coz(a, "ff/a.js") is None                 # en eski düştü (üst sınır)
    assert t.coz(b, "ff/a.js") == (tmp_path / "a.js").resolve()
    saat[0] += kod_onizleme.ONIZLEME_TTL_SN + 1
    assert t.coz(c, "ff/a.js") is None
    t.iptal(b)


# --- M7: dayaniklilik --------------------------------------------------------------

def test_belge_beklenmeyen_hatada_token_iptal_ve_500(monkeypatch):
    def patlat(*a, **k):
        raise KeyError("birlesik_tarif")

    monkeypatch.setattr(kod_onizleme, "onizleme_belgesi", patlat)
    once = set(kod_onizleme.TOKENLER._kayitlar)
    r = TestClient(app, raise_server_exceptions=False).get(
        f"/api/projects/{SLUG}/shots/sc01_sh01/kod-onizleme-belge", params={"kok": KOK})
    assert r.status_code == 500
    assert "KeyError" in r.json()["detail"]
    assert set(kod_onizleme.TOKENLER._kayitlar) == once, "belirtec iptal edilmeli"


def test_token_deposu_eszamanli_ver_kayip_yok(tmp_path):
    import threading
    import time

    def yavas_saat():
        time.sleep(0.002)  # oku-degistir-yaz arasini genisletir
        return time.monotonic()

    depo = kod_onizleme.OnizlemeTokenleri(saat=yavas_saat, maks=1000)
    tokenler: list[str] = []
    kilit = threading.Lock()

    def al():
        t = depo.ver({"a": tmp_path})
        with kilit:
            tokenler.append(t)

    is_parcaciklari = [threading.Thread(target=al) for _ in range(16)]
    for i in is_parcaciklari:
        i.start()
    for i in is_parcaciklari:
        i.join(timeout=30)
    assert len(tokenler) == 16
    assert set(depo._kayitlar) == set(tokenler), "eszamanli ver belirtec kaybetmemeli"


# --- H1: sandbox iframe (Origin: null) yalniz GET/HEAD /api/kod-varlik/ alabilir ---------------------------------

NULL = {"Origin": "null"}


def test_origin_null_gecerli_belirtecli_varlik_200():
    token = _belge("sc01_sh02")["token"]
    for yol in ("ff/katalog.json", "sahne/sc01_sh02.mjs"):
        r = client.get(f"/api/kod-varlik/{token}/{yol}", headers=NULL)
        assert r.status_code == 200, (yol, r.text)
    # HEAD guard'dan gecer (403 degil); rota yalniz GET tanimladigi icin 405 doner.
    assert client.head(f"/api/kod-varlik/{token}/sahne/sc01_sh02.mjs", headers=NULL).status_code != 403


def test_origin_null_gecersiz_belirtec_404():
    r = client.get("/api/kod-varlik/uydurma-belirtec-0000/ff/katalog.json", headers=NULL)
    assert r.status_code == 404


def test_origin_null_diger_yol_ve_yontemler_403():
    token = _belge("sc01_sh02")["token"]
    assert client.post(f"/api/kod-varlik/{token}/ff/katalog.json", headers=NULL).status_code == 403
    assert client.put(f"/api/kod-varlik/{token}/ff/katalog.json", headers=NULL).status_code == 403
    assert client.get(f"/api/projects/{SLUG}/kod/denetim/sc01_sh02", headers=NULL).status_code == 403
    assert client.get("/api/studio/kod-varlik/x/ff/katalog.json", headers=NULL).status_code == 403
    assert client.get(f"/api/kod-varlik-baska/{token}/x", headers=NULL).status_code == 403
    assert client.get(f"/api/kod-varlik/{token}/ff/katalog.json",
                      headers={"Origin": "http://evil.example"}).status_code == 403
