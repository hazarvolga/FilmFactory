"""sinema-studyo kod --sablon mimari: three.js ile dalgalanmasiz mimari plan (ogrenilenler.md 19).

H3 gibi video modelleri her kareyi yeniden tahmin eder; cephe izgarasi ve dikey hatlar kareden kareye egrilir.
Bu sablon binayi gercek 3B geometri olarak cizer:
  - cizgiler LineSegments2 (piksel kalinlikli, antialiasli) ile cizilir, 2x supersample sonra kucultulur;
  - kamera hep yatay tutulur, cerceveleme lens kaydirmayla yapilir (iki nokta perspektif: dikeyler dik kalir);
  - her kare yalniz kare numarasinin saf fonksiyonudur (capture.mjs --verify ile ayni cikar).
three.js yerel node_modules/three'den yuklenir (internetsiz). Shotlist plan alani:
  "mimari": {"kat": 32, "kat_yuksekligi": 3.6, "plan": "kare|dikdortgen|L", "genislik": 28, "derinlik": 22,
             "modul": 1.8, "hareket": "crane|orbit|dolly|sabit", "gecis": true}
"""
import json
import os
from pathlib import Path


def _three_kok_bul():
    """$FILMFACTORY_ROOT, depo ici calisma, sonra calisma klasoru (senkron kopyalar icin)."""
    adaylar = []
    if os.environ.get("FILMFACTORY_ROOT"):
        adaylar.append(Path(os.environ["FILMFACTORY_ROOT"]).expanduser())
    adaylar.append(Path(__file__).resolve().parents[3])
    adaylar.append(Path.cwd())
    for kok in adaylar:
        if (kok / "node_modules" / "three" / "build" / "three.module.js").is_file():
            return kok / "node_modules" / "three"
    return adaylar[0] / "node_modules" / "three"


THREE_KOK = _three_kok_bul()
SABLON_HTML = Path(__file__).with_name("_kod_mimari.html")
MAKS_DOKU = 8192  # WebGL cizim tamponu icin guvenli ust sinir (piksel, uzun kenar)

VARSAYILAN = {
    "kat": 32,
    "kat_yuksekligi": 3.6,
    "plan": "kare",
    "genislik": 28.0,
    "derinlik": 22.0,
    "modul": 1.8,
    "hareket": "crane",
    "gecis": True,
}
SINIR = {
    "kat": (3, 120),
    "kat_yuksekligi": (2.8, 6.0),
    "genislik": (8.0, 120.0),
    "derinlik": (8.0, 120.0),
    "modul": (0.8, 6.0),
}
PLANLAR = ("kare", "dikdortgen", "L")
HAREKETLER = ("crane", "orbit", "dolly", "sabit")


def _kis(deger, alt, ust, tip):
    try:
        v = tip(deger)
    except (TypeError, ValueError):
        return None
    return min(ust, max(alt, v))


def mimari_coz(shot):
    """Plan 'mimari' alanini varsayilanlarla birlestirip sinirlar; girdiyi degistirmez, yeni dict doner."""
    ham = dict((shot or {}).get("mimari") or {})
    sonuc = dict(VARSAYILAN)
    for anahtar, (alt, ust) in SINIR.items():
        if anahtar in ham:
            tip = int if anahtar == "kat" else float
            v = _kis(ham[anahtar], alt, ust, tip)
            if v is not None:
                sonuc[anahtar] = v
    if ham.get("plan") in PLANLAR:
        sonuc["plan"] = ham["plan"]
    if ham.get("hareket") in HAREKETLER:
        sonuc["hareket"] = ham["hareket"]
    if "gecis" in ham:
        sonuc["gecis"] = bool(ham["gecis"])
    return sonuc


def ssaa_coz(w, h):
    """Supersample carpani: 2x, cizim tamponu MAKS_DOKU'yu asarsa 1x."""
    return 2 if max(w, h) * 2 <= MAKS_DOKU else 1


def three_yolu():
    yol = THREE_KOK / "build" / "three.module.js"
    return yol if yol.is_file() else None


def html_uret(shot, width, height, fps, renk, overlay=False):
    """capture.mjs sozlesmesine uygun, internetsiz three.js mimari sahnesi."""
    three = three_yolu()
    if not three:
        raise FileNotFoundError(f"three.js bulunamadi: {THREE_KOK} (depo kokunde `npm install` calistirin)")
    sure = max(0.5, float(shot.get("duration_s") or 4.0))
    cfg = {
        "width": int(width),
        "height": int(height),
        "fps": int(fps),
        "frames": max(1, round(sure * fps)),
        "ssaa": ssaa_coz(width, height),
        "overlay": bool(overlay),
        "shot_id": shot.get("id", ""),
        "mimari": mimari_coz(shot),
        "colors": {k: renk[k] for k in ("bg", "accent", "fg", "muted")},
    }
    importmap = json.dumps({"imports": {
        "three": three.resolve().as_uri(),
        "three/addons/": (THREE_KOK / "examples" / "jsm").resolve().as_uri() + "/",
    }})
    cfg_json = json.dumps(cfg, ensure_ascii=False).replace("</", "<\\/")
    return SABLON_HTML.read_text(encoding="utf-8").replace("__IMPORTMAP__", importmap).replace("__CFG__", cfg_json)
