"""Storyboard karti: engine=blender planinin gercek take'i varsa kart 'cekim yok' DEMEZ (oto'nun gecerli-take olcutuyle ayni)."""
import json

from gui.backend.readers.storyboard import read_storyboard
from gui.backend.tests.film_root import ORDER_FILM, ROOT

FILM = ROOT / ORDER_FILM
SHOTLIST = FILM / "03_previz" / "shotlist.json"
TAKES = FILM / "04_cekim" / "takes"


def _sb(engine, dosyalar):
    orig = SHOTLIST.read_text(encoding="utf-8")
    sl = json.loads(orig)
    sl["shots"][0]["engine"] = engine
    sid = sl["shots"][0]["id"]
    SHOTLIST.write_text(json.dumps(sl), encoding="utf-8")
    TAKES.mkdir(parents=True, exist_ok=True)
    yazilan = []
    try:
        for ad, veri in dosyalar:
            p = TAKES / ad.format(sid=sid)
            p.write_bytes(veri)
            yazilan.append(p)
        shot = next(s for s in read_storyboard(ORDER_FILM)["shots"] if s["id"] == sid)
        return shot
    finally:
        SHOTLIST.write_text(orig, encoding="utf-8")
        for p in yazilan:
            p.unlink(missing_ok=True)


def test_blender_plani_gecerli_take_varsa_kart_bunu_gosterir():
    shot = _sb("blender", [("{sid}__blender__20261201_010101.mp4", b"mp4"), ("{sid}__blender__20261201_020202.mp4", b"mp4mp4")])
    assert shot["blender_take_count"] == 2
    assert shot["latest_blender_mp4"].endswith(".mp4") and "__blender__" in shot["latest_blender_mp4"]


def test_bos_take_dosyasi_sayilmaz():
    shot = _sb("blender", [("{sid}__blender__20261201_030303.mp4", b"")])
    assert shot["blender_take_count"] == 0 and shot["latest_blender_mp4"] is None


def test_blender_olmayan_planda_alan_bos_kalir():
    shot = _sb("h3", [("{sid}__blender__20261201_040404.mp4", b"mp4")])
    assert shot["blender_take_count"] == 0 and shot["latest_blender_mp4"] is None
