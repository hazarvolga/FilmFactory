"""sahne3d ana nesne ayarlari (renk, emisyon, hareket), yalniz planli .glb ve otomatik sablon secimi."""
import json
import math
import os
import struct
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import _kod_sahne3d as s3d
import kod


def _glb_koy(film, ad, rol="nesne", veri=b"glTF-sahte"):
    d = film / "01_bible" / "referans" / rol / "_glb"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{ad}.glb").write_bytes(veri)


PLAN = {"id": "sc01_sh01", "props": ["turuncu_kure"], "location": "karanlik_studyo", "duration_s": 2.0}


# --- yalniz planin basvurdugu .glb --------------------------------------------------------------

def test_yinelenen_glb_sahneye_girmez(tmp_path):
    _glb_koy(tmp_path, "turuncu_kure")
    _glb_koy(tmp_path, "orange_sphere")
    _glb_koy(tmp_path, "karanlik_studyo", rol="mekan")
    adlar = [v["ad"] for v in s3d.glb_varliklari_bul(tmp_path, PLAN)]
    assert sorted(adlar) == ["karanlik_studyo", "turuncu_kure"]


def test_ayni_rol_ve_adla_tekrarlanan_dosya_tek_sayilir(tmp_path):
    _glb_koy(tmp_path, "turuncu_kure")
    ust = tmp_path / "01_bible" / "referans" / "nesne"
    (ust / "turuncu_kure.glb").write_bytes(b"glTF-kopya")
    assert [v["ad"] for v in s3d.glb_varliklari_bul(tmp_path, PLAN)] == ["turuncu_kure"]


def test_plan_varliga_basvurmazsa_eski_davranis(tmp_path):
    _glb_koy(tmp_path, "a")
    _glb_koy(tmp_path, "b")
    assert len(s3d.glb_varliklari_bul(tmp_path, {"id": "x"})) == 2


@pytest.mark.three_gerekli
def test_html_yalniz_planli_glb_gomer(tmp_path):
    _glb_koy(tmp_path, "turuncu_kure")
    _glb_koy(tmp_path, "orange_sphere")
    html = s3d.html_uret(PLAN, tmp_path, 320, 180, 12)
    assert '"ad": "turuncu_kure"' in html and "orange_sphere" not in html


# --- renk / emisyon / hareket ---------------------------------------------------------------------

@pytest.mark.parametrize("girdi,beklenen", [("turuncu", "#ff7a1a"), ("Orange", "#ff7a1a"), ("#FF7A1A", "#ff7a1a"),
                                            ("#f80", "#ff8800"), ("kirmizi", "#e02020"), ("mavi", "#2a6df4"), (None, None), ("", None)])
def test_renk_coz(girdi, beklenen):
    assert s3d.renk_coz(girdi) == beklenen


@pytest.mark.parametrize("kotu", ["mormavi", "#12", "#gggggg", 5])
def test_renk_coz_gecersiz(kotu):
    with pytest.raises(ValueError):
        s3d.renk_coz(kotu)


def test_nesne_ayarlari_varsayilanlar_eski_planlari_bozmaz():
    p = s3d._param_coz({"id": "x", "sahne3d": {"kamera": "orbit"}})
    assert (p["nesne_renk"], p["emisyon"], p["hareket"], p["hareket_mesafe"]) == (None, 0.0, "sabit", 1.5)
    assert p["kamera"] == "orbit"


def test_nesne_ayarlari_okunur():
    p = s3d._param_coz({"sahne3d": {"nesne_renk": "turuncu", "emisyon": "2.5", "hareket": "Yukselme", "hareket_mesafe": 3}})
    assert (p["nesne_renk"], p["emisyon"], p["hareket"], p["hareket_mesafe"]) == ("#ff7a1a", 2.5, "yukselme", 3.0)


@pytest.mark.parametrize("ham", [{"hareket": "ucma"}, {"emisyon": 9}, {"emisyon": -1}, {"emisyon": "cok"},
                                 {"hareket_mesafe": 0}, {"hareket_mesafe": 999}, {"nesne_renk": "gokkusagi"}, {"emisyon": True}])
def test_gecersiz_nesne_ayari_valueerror(ham):
    with pytest.raises(ValueError):
        s3d._param_coz({"sahne3d": ham})


@pytest.mark.three_gerekli
def test_cfg_ana_nesneyi_isaretler_ve_ayari_tasir(tmp_path):
    _glb_koy(tmp_path, "turuncu_kure")
    _glb_koy(tmp_path, "karanlik_studyo", rol="mekan")
    shot = {**PLAN, "sahne3d": {"nesne_renk": "turuncu", "emisyon": 3, "hareket": "yukselme"}}
    html = s3d.html_uret(shot, tmp_path, 320, 180, 12)
    cfg = json.loads(html.split("const CFG = ", 1)[1].split(";\nconst W", 1)[0])
    assert cfg["nesne_renk"] == "#ff7a1a" and cfg["emisyon"] == 3.0 and cfg["hareket"] == "yukselme"
    ana = {v["ad"]: v["ana"] for v in cfg["varliklar"]}
    assert ana == {"turuncu_kure": True, "karanlik_studyo": False}


# --- otomatik sablon (F18) --------------------------------------------------------------------------

def test_otomatik_sablon_glb_varsa_sahne3d(tmp_path):
    _glb_koy(tmp_path, "turuncu_kure")
    assert s3d.sablon_otomatik(PLAN, tmp_path, three_var=True) == "sahne3d"


def test_otomatik_sablon_glb_yoksa_ya_da_three_yoksa_pafta(tmp_path):
    assert s3d.sablon_otomatik(PLAN, tmp_path, three_var=True) == "pafta"
    _glb_koy(tmp_path, "turuncu_kure")
    assert s3d.sablon_otomatik(PLAN, tmp_path, three_var=False) == "pafta"


def test_otomatik_sablon_plan_varliga_basvurmazsa_pafta(tmp_path):
    _glb_koy(tmp_path, "baska")
    assert s3d.sablon_otomatik({"id": "x"}, tmp_path, three_var=True) == "pafta"


def test_acik_sablon_her_zaman_kazanir(tmp_path, monkeypatch):
    _glb_koy(tmp_path, "turuncu_kure")
    monkeypatch.setattr(s3d._kod_mimari, "three_yolu", lambda: Path("/x"))
    assert kod.sablon_sec({**PLAN, "kod_sablon": "pafta"}, tmp_path) == "pafta"
    assert kod.sablon_sec({**PLAN, "kod_sablon": "pafta"}, tmp_path, acik="baslik") == "baslik"
    assert kod.sablon_sec(PLAN, tmp_path) == "sahne3d"
    assert kod.sablon_sec({"id": "x"}, tmp_path) == "pafta"


# --- gercek headless render (yavas; FF_KOD_TESTS=1) ------------------------------------------------

def _kure_glb(bolum=16, halka=12):
    """Yaricapi 1 olan, malzemesiz minimal UV kure .glb (konum + indeks)."""
    pozlar = []
    for i in range(halka + 1):
        th = math.pi * i / halka
        for j in range(bolum + 1):
            ph = 2 * math.pi * j / bolum
            pozlar.append((math.sin(th) * math.cos(ph), math.cos(th), math.sin(th) * math.sin(ph)))
    idx = []
    for i in range(halka):
        for j in range(bolum):
            a, b = i * (bolum + 1) + j, (i + 1) * (bolum + 1) + j
            idx += [a, b, a + 1, b, b + 1, a + 1]
    pos_b = b"".join(struct.pack("<3f", *p) for p in pozlar)
    idx_b = b"".join(struct.pack("<H", i) for i in idx)
    idx_b += b"\0" * (-len(idx_b) % 4)
    govde = pos_b + idx_b
    mn = [min(p[k] for p in pozlar) for k in range(3)]
    mx = [max(p[k] for p in pozlar) for k in range(3)]
    js = {
        "asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1}]}],
        "buffers": [{"byteLength": len(govde)}],
        "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(pos_b), "target": 34962},
                        {"buffer": 0, "byteOffset": len(pos_b), "byteLength": len(idx) * 2, "target": 34963}],
        "accessors": [{"bufferView": 0, "componentType": 5126, "count": len(pozlar), "type": "VEC3", "min": mn, "max": mx},
                      {"bufferView": 1, "componentType": 5123, "count": len(idx), "type": "SCALAR"}],
    }
    jb = json.dumps(js).encode()
    jb += b" " * (-len(jb) % 4)
    toplam = 12 + 8 + len(jb) + 8 + len(govde)
    return (struct.pack("<4sII", b"glTF", 2, toplam) + struct.pack("<I4s", len(jb), b"JSON") + jb
            + struct.pack("<I4s", len(govde), b"BIN\0") + govde)


@pytest.mark.kod_render
def test_gercek_render_turuncu_emisyonlu_yukselen_kure(tmp_path):
    cv2 = pytest.importorskip("cv2")
    np = pytest.importorskip("numpy")
    _glb_koy(tmp_path, "turuncu_kure", veri=_kure_glb())
    shot = {"id": "sc01_sh01", "props": ["turuncu_kure"], "duration_s": 1.0, "kod_sablon": "sahne3d",
            "sahne3d": {"ortam": "studyo_karanlik", "kamera": "dolly", "nesne_renk": "turuncu", "emisyon": 3,
                        "hareket": "yukselme", "hareket_mesafe": 1.5}}
    html = kod.html_uret(shot, "test", "sahne3d", 320, 180, 12, film_dir=tmp_path)
    sayfa = tmp_path / "sahne.html"
    sayfa.write_text(html, encoding="utf-8")
    cikti = tmp_path / "kareler"
    r = subprocess.run([kod.node_bul(), str(kod.capture_bul()), "--url", str(sayfa), "--out", str(cikti), "--format", "png",
                        "--fresh"], capture_output=True, text=True, timeout=240, env={**os.environ})
    assert r.returncode == 0, (r.stderr or r.stdout)[-800:]
    kareler = sorted(cikti.glob("*.png"))
    assert len(kareler) == 12
    ilk, son = (cv2.imread(str(kareler[0])), cv2.imread(str(kareler[-1])))

    def turuncu_maske(bgr):
        hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
        h, sat, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
        return (h >= 5) & (h <= 22) & (sat > 120) & (v > 120)   # OpenCV H: 0..179, turuncu ~ 10..20

    def aydinlik_bolge_turuncu_orani(bgr):
        parlak = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY) > 90
        assert parlak.sum() > 50, "sahnede aydinlik bolge yok"
        return float((turuncu_maske(bgr) & parlak).sum() / parlak.sum())

    assert aydinlik_bolge_turuncu_orani(ilk) > 0.5 and aydinlik_bolge_turuncu_orani(son) > 0.5

    def dikey_agirlik(bgr):
        ys = np.nonzero(turuncu_maske(bgr))[0]
        assert len(ys) > 50
        return float(ys.mean())

    assert dikey_agirlik(son) < dikey_agirlik(ilk) - 3, "nesne yukselmedi (goruntude yukari kaymali)"
