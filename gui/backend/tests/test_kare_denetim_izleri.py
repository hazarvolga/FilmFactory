"""Faz D4: kare secimi (PATCH shots/{id}/gate {keyframe}) uc denetim izini birlikte siler, keyframe_kisi dahil."""
import json

import _kapi

from gui.backend.editors import shots as shots_editor
from gui.backend.tests.film_root import ORDER_FILM, ROOT

FILM_DIR = ROOT / ORDER_FILM
PNG = b"\x89PNG\r\n\x1a\n"


def test_kare_denetim_izleri_skill_ile_ayni():
    assert shots_editor.KARE_DENETIM_IZLERI == _kapi.KARE_DENETIM_IZLERI
    assert "keyframe_kisi" in shots_editor.KARE_DENETIM_IZLERI


def _hazirla(**alanlar):
    sl_path = FILM_DIR / "03_previz" / "shotlist.json"
    kf_dir = FILM_DIR / "03_previz" / "keyframes"
    kf_dir.mkdir(parents=True, exist_ok=True)
    orig = sl_path.read_text(encoding="utf-8")
    sl = json.loads(orig)
    sid = sl["shots"][0]["id"]
    kare = kf_dir / f"{sid}__d4_yeni.png"
    kare.write_bytes(PNG)
    sl["shots"][0] = {**sl["shots"][0], **alanlar}
    sl_path.write_text(json.dumps(sl), encoding="utf-8")
    return sl_path, orig, sid, kare


def _plan(sl_path, sid):
    return next(s for s in json.loads(sl_path.read_text(encoding="utf-8"))["shots"] if s["id"] == sid)


IZLER = {"keyframe_kontrol": "gerekli", "keyframe_denetim": {"x": {"gecti": False, "maddeler": []}},
         "keyframe_kisi": {"durum": "uyusmuyor", "bulunan": 1, "belirsiz": 0, "beklenen": 0}}


def test_gate_yeni_kare_kisi_izini_siler():
    sl_path, orig, sid, kare = _hazirla(**IZLER)
    try:
        shots_editor.update_shot_gate(ORDER_FILM, sid, keyframe_rel_path=f"03_previz/keyframes/{kare.name}")
        sh = _plan(sl_path, sid)
        assert sh["keyframe"].endswith(kare.name) and sh["keyframe_kaynak"] == "yonetmen"
        assert not any(k in sh for k in IZLER)
    finally:
        sl_path.write_text(orig, encoding="utf-8")
        kare.unlink(missing_ok=True)


def test_bolgesel_duzeltme_izleri_korur():
    sl_path, orig, sid, kare = _hazirla(**IZLER)
    try:
        shots_editor.update_shot_gate(ORDER_FILM, sid, keyframe_rel_path=f"03_previz/keyframes/{kare.name}",
                                      keep_review=True)
        sh = _plan(sl_path, sid)
        assert all(sh[k] == v for k, v in IZLER.items())
    finally:
        sl_path.write_text(orig, encoding="utf-8")
        kare.unlink(missing_ok=True)
