"""Ortak test yardimcilari (GPU, model ve ag gerektirmez). Testler `from yardimci import ...` ile kullanir."""
import functools
import json
import os
import subprocess
import sys
import tempfile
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


def imzali_kaba_kurgu(film, ad):
    """Gercek kurgu_cikar gibi: edit.json'un bagli dosyalari (yoksa bos olusturulur) + kaba kurgu MP4 + .kaynak.json imzasi."""
    import json
    from pathlib import Path

    import _miks_kaynak

    film = Path(film)
    ed_yol = film / "05_kurgu" / "edit.json"
    ed = json.loads(ed_yol.read_text(encoding="utf-8")) if ed_yol.is_file() else {}
    for rel in [k["take"] for k in ed.get("klipler") or [] if k.get("take")] + [s["dosya"] for s in ed.get("ses") or [] if s.get("dosya")]:
        yol = film / rel
        if not yol.is_file():
            yol.parent.mkdir(parents=True, exist_ok=True)
            yol.write_bytes(b"x")
    mp4 = film / "05_kurgu" / "rough" / ad
    mp4.parent.mkdir(parents=True, exist_ok=True)
    mp4.write_bytes(b"mp4")
    _miks_kaynak.yaz(mp4, film)
    return mp4


@functools.lru_cache(maxsize=4)
def gecerli_minik_mp4(sure_sn: float = 1.0) -> bytes:
    """Test sureci boyunca sure basina tek seferde uretilen minik gecerli +faststart H.264/AAC MP4 baytlari."""
    env = os.environ.copy()
    env["PATH"] = "/opt/homebrew/bin:" + env.get("PATH", "")
    kare = max(1, int(round(float(sure_sn) * 24)))
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "minik.mp4"
        subprocess.run(
            [
                "ffmpeg", "-v", "error", "-y",
                "-f", "lavfi", "-i", "color=c=steelblue:s=64x36:r=24",
                "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000",
                "-frames:v", str(kare), "-fps_mode", "passthrough",
                "-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-shortest",
                "-movflags", "+faststart",
                str(out),
            ],
            env=env,
            check=True,
        )
        return out.read_bytes()
