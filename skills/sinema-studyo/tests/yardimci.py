"""Ortak test yardimcilari (GPU, model ve ag gerektirmez). Testler `from yardimci import ...` ile kullanir."""
import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

DARBE = {
    "plan_turu": "darbe",
    "asil_an": "çekiç çivinin başına iner",
    "baslangic": "çekiç omuz hizasında",
    "bitis": "çekiç çivinin üstünde",
    "ses_olayi": "metal darbe sesi",
    "kesilemez": True,
    "en": {"ozne": "the carpenter", "hedef": "the nail", "eylem": "drives the hammer down",
           "baslangic": "hammer raised at shoulder height", "bitis": "hammer resting on the nail head",
           "ses": "a sharp metallic strike"},
}
DURAGAN = {
    "plan_turu": "duragan",
    "asil_an": "",
    "baslangic": "boş bir oda",
    "bitis": "boş bir oda",
    "ses_olayi": "",
    "kesilemez": False,
    "en": {"ozne": "the room", "hedef": "", "eylem": "stays still",
           "baslangic": "an empty room", "bitis": "an empty room", "ses": ""},
}
GECERLI = {
    "plan_turu": "darbe",
    "asil_an": "kapı çarpar",
    "baslangic": "kapı aralık",
    "bitis": "kapı kapalı",
    "ses_olayi": "kapı çarpma sesi",
    "kesilemez": True,
    "en": {"ozne": "the wind", "hedef": "the door", "eylem": "slams the door shut",
           "baslangic": "door ajar", "bitis": "door closed", "ses": "a loud slam"},
}


def _film_kur(tmp_path, shots, surum):
    film = Path(tmp_path) / "film"
    (film / "03_previz").mkdir(parents=True, exist_ok=True)
    liste = [{"id": i, "scene": 1} for i in shots]
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({"shots": liste}, ensure_ascii=False, indent=2), encoding="utf-8")
    if surum is not None:
        (film / "onaylar.json").write_text(
            json.dumps({"hat_surumu": surum, "onaylar": {}, "atlamalar": []}), encoding="utf-8")
    return film


def _film(tmp_path, shots=(), surum="2.4.0"):
    return _film_kur(tmp_path, shots, surum)


def _film26(tmp_path, shots=()):
    return _film_kur(tmp_path, shots, "2.6.0")


def _shot(film, id):
    veri = json.loads((Path(film) / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    return next(s for s in veri["shots"] if s["id"] == id)


def _kart(**ustune):
    kart = {
        "soz": "Çekiç çivinin başına iner.",
        "plan_turu": "darbe",
        "asil_an": "çekiç çivinin başına iner",
        "baslangic": "çekiç omuz hizasında",
        "bitis": "çekiç çivinin üstünde",
        "ses_olayi": "metal darbe sesi",
        "kesilemez": True,
        "en": dict(DARBE["en"]),
        "kaynak": {a: "yonetmen" for a in
                   ("plan_turu", "asil_an", "baslangic", "bitis", "ses_olayi", "kesilemez")},
        "duzeltmeler": [],
    }
    return {**kart, **ustune}


def _kartla(film, shot_id, alanlar):
    """Karti kurar, tarifi plana uygular; plan alanlarini ve karti shotlist.json'a yazar."""
    import _niyet
    import _ortak
    import _tarif

    kart = _niyet.yeni_kart(alanlar.get("soz", "yönetmenin sözü"), alanlar, "yonetmen")
    for ekstra in ("an", "duzeltmeler", "ses_kaynagi"):
        if ekstra in alanlar:
            kart[ekstra] = alanlar[ekstra]
    yol = _niyet.shotlist_yolu(film)
    veri = _ortak.json_oku(yol)
    veri["shots"] = [
        {**_tarif.plana_uygula(s, kart), "niyet": kart} if s.get("id") == shot_id else s
        for s in veri["shots"]
    ]
    _ortak.json_yaz(yol, veri)
