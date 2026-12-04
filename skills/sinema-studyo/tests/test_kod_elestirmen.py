"""Serbest sahne elestirmeni (_kod_elestirmen): SSIM benzerligi ve VLM karari; gercek VLM cagrisi yok."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _kod_elestirmen  # noqa: E402


def _gorsel(yol: Path, desen: str, boyut=(360, 640)):
    import cv2
    h, w = boyut
    img = np.zeros((h, w, 3), np.uint8)
    if desen == "kup":
        img[h // 4: 3 * h // 4, w // 3: 2 * w // 3] = 200
    elif desen == "serit":
        for x in range(0, w, 16):
            img[:, x:x + 8] = 255
    elif desen == "gurultu":
        img = np.random.default_rng(3).integers(0, 255, (h, w, 3)).astype(np.uint8)
    yol.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(yol), img)
    return yol


def _film(tmp_path, keyframe=None):
    film = tmp_path / "film"
    (film / "03_previz").mkdir(parents=True)
    shot = {"id": "p1", "purpose": "Dönen küp"}
    if keyframe:
        _gorsel(film / keyframe, "kup", (720, 1280))
        shot = {**shot, "keyframe": keyframe}
    return film, shot


def _vlm_yaniti(karar, notlar):
    return lambda govde: {"choices": [{"message": {"content": json.dumps({"karar": karar, "notlar": notlar})}}]}


def test_benzerlik_ayni_gorsel_1(tmp_path):
    a = _gorsel(tmp_path / "a.png", "kup")
    assert _kod_elestirmen.benzerlik(a, a) == pytest.approx(1.0, abs=1e-6)


def test_benzerlik_farkli_boyutta_ayni_desen_yuksek(tmp_path):
    a = _gorsel(tmp_path / "a.png", "kup")
    b = _gorsel(tmp_path / "b.png", "kup", (720, 1280))
    assert _kod_elestirmen.benzerlik(a, b) > 0.9


def test_benzerlik_farkli_dusuk(tmp_path):
    a = _gorsel(tmp_path / "a.png", "kup")
    b = _gorsel(tmp_path / "b.png", "gurultu")
    assert _kod_elestirmen.benzerlik(a, b) < _kod_elestirmen.SSIM_ESIK


def test_hedef_keyframe_yol_kacisi_ve_yok(tmp_path):
    film, shot = _film(tmp_path, "02_storyboard/p1.png")
    assert _kod_elestirmen.hedef_keyframe(film, shot) == (film / "02_storyboard/p1.png").resolve()
    assert _kod_elestirmen.hedef_keyframe(film, {"keyframe": "../../etc/passwd"}) is None
    assert _kod_elestirmen.hedef_keyframe(film, {"keyframe": "yok.png"}) is None
    assert _kod_elestirmen.hedef_keyframe(film, {}) is None


def test_keyframe_yoksa_yalniz_vlm(tmp_path):
    film, shot = _film(tmp_path)
    kare = _gorsel(tmp_path / "k.png", "kup")
    r = _kod_elestirmen.elestir([kare], film, shot, None, gonder=_vlm_yaniti("uygun", []))
    assert r["benzerlik"] is None
    assert r["vlm"]["karar"] == "uygun"
    assert r["gecti"] is True


def test_dusuk_benzerlik_gecmez(tmp_path):
    film, shot = _film(tmp_path, "kf.png")
    kare = _gorsel(tmp_path / "k.png", "gurultu")
    r = _kod_elestirmen.elestir([kare], film, shot, None, gonder=_vlm_yaniti("uygun", []))
    assert r["benzerlik"] < _kod_elestirmen.SSIM_ESIK
    assert r["gecti"] is False


def test_vlm_ulasilamaz_vlm_yok_engellemez(tmp_path):
    film, shot = _film(tmp_path)
    kare = _gorsel(tmp_path / "k.png", "kup")

    def kopuk(govde):
        raise OSError("baglanti reddedildi")

    r = _kod_elestirmen.elestir([kare], film, shot, None, gonder=kopuk)
    assert r["vlm"]["karar"] == "vlm_yok"
    assert r["gecti"] is True
    assert r["uyarilar"]


def test_vlm_duzelt_notlari_doner(tmp_path):
    film, shot = _film(tmp_path)
    kare = _gorsel(tmp_path / "k.png", "kup")
    alinan = {}

    def gonder(govde):
        alinan.update(govde)
        return _vlm_yaniti("duzelt", ["Küp kadrajın dışında"])(govde)

    r = _kod_elestirmen.elestir([kare], film, shot, "manga", gonder=gonder)
    assert r["vlm"] == {"karar": "duzelt", "notlar": ["Küp kadrajın dışında"]}
    assert r["gecti"] is False
    icerik = alinan["messages"][0]["content"]
    assert any(p.get("type") == "image_url" and p["image_url"]["url"].startswith("data:image/png;base64,")
               for p in icerik)
    assert "manga" in icerik[0]["text"] and "Dönen küp" in icerik[0]["text"]


def test_vlm_hedef_kare_ikinci_gorsel_olarak_gider(tmp_path):
    film, shot = _film(tmp_path, "kf.png")
    kare = _gorsel(tmp_path / "k.png", "kup")
    alinan = {}

    def gonder(govde):
        alinan.update(govde)
        return _vlm_yaniti("uygun", [])(govde)

    _kod_elestirmen.vlm_karar(kare, "Dönen küp", film / "kf.png", None, gonder=gonder)
    assert sum(1 for p in alinan["messages"][0]["content"] if p.get("type") == "image_url") == 2


def test_vlm_bozuk_yanit_vlm_yok(tmp_path):
    kare = _gorsel(tmp_path / "k.png", "kup")
    r = _kod_elestirmen.vlm_karar(kare, "x", None, None,
                                  gonder=lambda g: {"choices": [{"message": {"content": '{"karar":"belki"}'}}]})
    assert r["karar"] == "vlm_yok"


def test_kare_yoksa_gecmez(tmp_path):
    film, shot = _film(tmp_path)
    r = _kod_elestirmen.elestir([], film, shot, None, gonder=_vlm_yaniti("uygun", []))
    assert r["gecti"] is False
