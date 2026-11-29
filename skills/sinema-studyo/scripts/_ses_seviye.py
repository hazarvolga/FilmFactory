#!/usr/bin/env python3
"""Kurgu ses seviyesi: olay efektlerini ortak tepeye normalize eder, efekt aninda muzigi kisar (ducking).

Neden (2026-11-27, v03): olay efektleri karisimda muzikten ~13 dB kisik kaldi (olay01 tepe -13,5 dB, -6 dB kazancla
~-32 dB; muzik -17 dB). Efekt dosyalari farkli seviyede uretildigi icin sabit kazanc yetmiyor; once tepe olculur.
"""
import re
import subprocess

EFEKT_TEPE_DB = -3.0      # efektin kurguya girmeden onceki tepe hedefi (dBFS)
MUZIK_KISMA_DB = 5.0      # efekt suresince muzik bu kadar kisilir (0 = kapali)
DIYALOG_KISMA_DB = 8.0    # diyalog suresince muzik bu kadar kisilir (0 = kapali)
RAMPA_SN = 0.08           # kisma giris/cikis yumusamasi (tik sesi olmasin)
NORM_ALT, NORM_UST = -12.0, 24.0   # normalize kazanc siniri: bos/bozuk dosya asiri yukseltilmez


def tepe_db(yol):
    """ffmpeg volumedetect ile tepe seviye (dBFS); okunamazsa None."""
    r = subprocess.run(["ffmpeg", "-v", "info", "-nostats", "-i", str(yol), "-af", "volumedetect", "-f", "null", "-"],
                       capture_output=True, text=True, check=False)
    m = re.search(r"max_volume:\s*(-?[\d.]+|-inf) dB", r.stderr)
    if not m or m.group(1) == "-inf":
        return None
    return float(m.group(1))


def normalize_db(tepe, hedef=EFEKT_TEPE_DB):
    """Tepeyi hedefe tasiyan kazanc (dB), sinirli. Tepe bilinmiyorsa 0."""
    if tepe is None:
        return 0.0
    return round(max(NORM_ALT, min(NORM_UST, hedef - tepe)), 2)


def kisma_ifadesi(pencereler, db=MUZIK_KISMA_DB, rampa=RAMPA_SN):
    """ffmpeg `volume` ifadesi (eval=frame): pencerelerde dogrusal oran db kadar duser, kenarlarda rampa.
    pencereler: [(bas_sn, bit_sn)]. Pencere yoksa ya da db <= 0 ise None."""
    pencereler = [(float(a), float(b)) for a, b in pencereler if float(b) > float(a)]
    if not pencereler or db <= 0:
        return None
    k = round(10 ** (-db / 20), 4)
    r = max(0.001, float(rampa))
    agirlik = [f"clip(min((t-{a - r:.3f})/{r:.3f},({b + r:.3f}-t)/{r:.3f}),0,1)" for a, b in pencereler]
    en_buyuk = agirlik[0]
    for w in agirlik[1:]:
        en_buyuk = f"max({en_buyuk},{w})"
    return f"1-{1 - k:.4f}*{en_buyuk}"


def seviyele(sesler, fps, tepe_olc=tepe_db, efekt_tepe=EFEKT_TEPE_DB, kisma_db=MUZIK_KISMA_DB,
             diyalog_kisma_db=DIYALOG_KISMA_DB):
    """Ses seritlerini YENI listeyle doner: efektlere `norm_db`, muzige efekt ve diyalog anlari icin `kisma` eklenir.
    `kisma_db <= 0` ise muzik kisma tamamen kapatilir (muzik_kisma_db: 0 uyumlulugu)."""
    kisma = None
    if kisma_db > 0:
        ef_pencereler = [(float(s["at"]), float(s["at"]) + float(s.get("sure") or s["kare"] / fps))
                         for s in sesler if s.get("rol") == "effects"]
        diy_pencereler = [(float(s["at"]), float(s["at"]) + float(s.get("sure") or s["kare"] / fps))
                          for s in sesler if s.get("rol") == "dialogue"]
        ef_ifade = kisma_ifadesi(ef_pencereler, kisma_db)
        diy_ifade = kisma_ifadesi(diy_pencereler, diyalog_kisma_db) if diyalog_kisma_db > 0 else None
        if ef_ifade and diy_ifade:
            kisma = f"min({ef_ifade},{diy_ifade})"
        else:
            kisma = ef_ifade or diy_ifade
    sonuc = []
    for s in sesler:
        if s.get("rol") == "effects":
            sonuc.append({**s, "norm_db": normalize_db(tepe_olc(s["yol"]), efekt_tepe)})
        elif s.get("rol") == "music" and kisma:
            sonuc.append({**s, "kisma": kisma})
        else:
            sonuc.append(dict(s))
    return sonuc
