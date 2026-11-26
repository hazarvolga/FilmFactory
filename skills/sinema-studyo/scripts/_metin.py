#!/usr/bin/env python3
"""sinema-studyo metin katmani: ffmpeg `drawtext` gerektirmeden yazi bindirme.

Homebrew FFmpeg 9 derlemesinde `drawtext` (libfreetype) yok. Bu modul metni seffaf PNG olarak
uretir ve cagiran betik onu ffmpeg `overlay` filtresiyle bindirir. Boylece storyboard, animatic,
jenerik, AI etiketi, afis ve fragman kartlari her FFmpeg derlemesinde ayni gorunur.

Uretim sirasi (ilk calisan kazanir):
  1. Headless Chrome / Chromium  (tam Unicode: Turkce karakterler, CSS tipografi)
  2. OpenCV putText              (yedek; Hershey yazisi yalniz ASCII, Turkce harfler sadelesir)

Chrome yolu: $SINEMA_CHROME > config.chrome > bilinen macOS/Linux yollari > PATH.
"""
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import _ortak

CHROME_ADAY = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
]
CHROME_PATH_ADLARI = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")
VARSAYILAN_AILE = '"Helvetica Neue", Helvetica, Arial, "DejaVu Sans", sans-serif'
TR_ASCII = str.maketrans("şŞğĞıİçÇöÖüÜâÂîÎûÛ", "sSgGiIcCoOuUaAiIuU")
CHROME_ZAMAN_ASIMI_SN = 60


def chrome_yolu():
    env = os.environ.get("SINEMA_CHROME")
    if env and Path(env).exists():
        return env
    c = _ortak.ayarlar().get("chrome")
    if c and Path(c).expanduser().exists():
        return str(Path(c).expanduser())
    for aday in CHROME_ADAY:
        if Path(aday).exists():
            return aday
    return next((shutil.which(ad) for ad in CHROME_PATH_ADLARI if shutil.which(ad)), None)


def _renk_css(renk):
    """ffmpeg tarzi renkleri ('white', 'white@0.85', '0x888888') CSS'e cevirir."""
    r = str(renk or "white").strip()
    alfa = None
    if "@" in r:
        r, a = r.split("@", 1)
        alfa = float(a)
    if r.lower().startswith("0x"):
        r = "#" + r[2:]
    if alfa is None:
        return r
    if r.startswith("#") and len(r) == 7:
        rr, gg, bb = (int(r[i:i + 2], 16) for i in (1, 3, 5))
        return f"rgba({rr},{gg},{bb},{alfa})"
    return f"color-mix(in srgb, {r} {alfa * 100:.0f}%, transparent)"


def _font_face(font_dosyasi):
    if not font_dosyasi or not Path(font_dosyasi).exists():
        return "", None
    uri = Path(font_dosyasi).resolve().as_uri()
    return f'@font-face{{font-family:"SinemaFont";src:url("{uri}")}}', '"SinemaFont", ' + VARSAYILAN_AILE


def _html(metin, w, h, boy, renk, hiza, dikey, aile, satir, kutu, pad, harf_araligi, kalin, font_dosyasi=None,
          golge=False):
    yuz, dosya_ailesi = _font_face(font_dosyasi)
    aile = dosya_ailesi or aile
    satirlar = "<br>".join(html.escape(s) for s in str(metin).split("\n"))
    ana = {"left": "flex-start", "center": "center", "right": "flex-end"}[hiza]
    yan = {"top": "flex-start", "center": "center", "bottom": "flex-end"}[dikey]
    golge_css = f"text-shadow:{max(2, boy // 24)}px {max(2, boy // 24)}px {max(2, boy // 16)}px rgba(0,0,0,0.6);" if golge else ""
    kutu_css = f"background:{_renk_css(kutu)};padding:{max(4, boy // 3)}px {max(6, boy // 2)}px;" if kutu else ""
    return (
        '<!DOCTYPE html><html><head><meta charset="utf-8"><style>' + yuz +
        f"html,body{{margin:0;width:{w}px;height:{h}px;background:transparent;overflow:hidden}}"
        f"body{{display:flex;justify-content:{ana};align-items:{yan};box-sizing:border-box;padding:{pad}px}}"
        f"div{{color:{_renk_css(renk)};font-family:{aile or VARSAYILAN_AILE};font-size:{boy}px;"
        f"font-weight:{700 if kalin else 400};line-height:{satir};letter-spacing:{harf_araligi}em;"
        f"text-align:{hiza};white-space:pre-wrap;{kutu_css}{golge_css}}}"
        f"</style></head><body><div>{satirlar}</div></body></html>"
    )


def _chrome_png(chrome, belge, w, h, out):
    with tempfile.TemporaryDirectory(prefix="sinema_metin_") as d:
        sayfa = Path(d) / "m.html"
        sayfa.write_text(belge, encoding="utf-8")
        out = Path(out).resolve()
        out.unlink(missing_ok=True)  # eski bir dosya basari sanilmasin
        # Linux (CI, Ubuntu 24.04 AppArmor) Chrome sandbox'ini engeller; yalniz yerel statik HTML render edilir.
        sandbox = ["--no-sandbox"] if sys.platform.startswith("linux") else []
        try:
            r = subprocess.run(
                [chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", *sandbox,
                 "--default-background-color=00000000", f"--user-data-dir={d}/profil",
                 f"--window-size={w},{h}", f"--screenshot={out}", sayfa.as_uri()],
                capture_output=True, text=True, timeout=CHROME_ZAMAN_ASIMI_SN)
        except subprocess.TimeoutExpired:
            return False
    return r.returncode == 0 and out.exists()


def _opencv_png(metin, w, h, boy, renk, hiza, dikey, kutu, pad, out):
    import cv2
    import numpy as np

    img = np.zeros((h, w, 4), dtype=np.uint8)
    satirlar = str(metin).translate(TR_ASCII).encode("ascii", "replace").decode().split("\n")
    olcek = max(0.35, boy / 30.0)
    kalinlik = max(1, round(olcek * 1.6))
    adim = int(boy * 1.3)
    toplam = adim * len(satirlar)
    y0 = {"top": pad, "center": (h - toplam) // 2, "bottom": h - pad - toplam}[dikey]
    rgb = _renk_rgb(renk)
    for i, s in enumerate(satirlar):
        (tw, th), _ = cv2.getTextSize(s, cv2.FONT_HERSHEY_SIMPLEX, olcek, kalinlik)
        x = {"left": pad, "center": (w - tw) // 2, "right": w - pad - tw}[hiza]
        y = y0 + i * adim + th
        if kutu:
            cv2.rectangle(img, (x - 6, y - th - 6), (x + tw + 6, y + 8), (*_renk_rgb(kutu)[::-1], 140), -1)
        cv2.putText(img, s, (x, y), cv2.FONT_HERSHEY_SIMPLEX, olcek, (*rgb[::-1], 255), kalinlik, cv2.LINE_AA)
    cv2.imwrite(str(out), img)
    return Path(out).exists()


def _renk_rgb(renk):
    adlar = {"white": (255, 255, 255), "black": (0, 0, 0), "yellow": (255, 255, 0), "red": (255, 0, 0)}
    r = str(renk or "white").split("@", 1)[0].strip().lower()
    if r.startswith("0x") or r.startswith("#"):
        h = r.lstrip("#")[2:] if r.startswith("0x") else r.lstrip("#")
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    return adlar.get(r, (255, 255, 255))


def png(metin, out, w, h, boy=24, renk="white", hiza="left", dikey="top", aile=None, satir=1.3,
        kutu=None, pad=0, harf_araligi=0.0, kalin=False, font_dosyasi=None, golge=False):
    """Seffaf w x h PNG uretir; yolu dondurur. Basarisizsa hata verir (sessiz bos kare yok)."""
    w, h, boy = int(w), int(h), int(boy)
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    chrome = chrome_yolu()
    if chrome:
        belge = _html(metin, w, h, boy, renk, hiza, dikey, aile, satir, kutu, pad, harf_araligi, kalin, font_dosyasi, golge)
        if _chrome_png(chrome, belge, w, h, out):
            return out
        print(f"UYARI: Chrome metin katmani basarisiz ({out.name}); OpenCV yedegine dusuluyor, "
              "Turkce harfler sadelesir.", file=sys.stderr)
    try:
        if _opencv_png(metin, w, h, boy, renk, hiza, dikey, kutu, pad, out):
            return out
    except ImportError:
        pass
    _ortak.hata("metin katmani uretilemedi: Chrome/Chromium bulunamadi ve OpenCV yok "
                "(SINEMA_CHROME ayarla veya 'pip install opencv-python numpy')")
    return out


def srt_oku(yol):
    """SRT -> [(baslangic_sn, bitis_sn, metin)]."""
    zaman = re.compile(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)")
    out = []
    for blok in re.split(r"\n\s*\n", Path(yol).read_text(encoding="utf-8-sig").replace("\r\n", "\n").strip()):
        satirlar = [x for x in blok.split("\n") if x.strip()]
        for k, satir in enumerate(satirlar):
            m = zaman.search(satir)
            if m:
                g = [int(x) for x in m.groups()]
                bas = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000
                son = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
                metin = "\n".join(re.sub(r"<[^>]+>", "", x) for x in satirlar[k + 1:])
                if metin.strip():
                    out.append((bas, son, metin))
                break
    return out
