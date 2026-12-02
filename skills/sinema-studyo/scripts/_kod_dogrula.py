"""Otomatik gorsel ve temporal flicker dogrulama kapisi (`threejs-visual-validation` / `threejs-temporal-stability`).

Rendered kareler veya MP4 uzerinde:
- bos/duz renk kare tespiti (std < 1.5),
- beklenen cozunurluk sozlesmesi,
- asiri patlama/clipping orani (>= 254),
- 2. derece zamansal titresim (flicker: |f[t+1] - 2*f[t] + f[t-1]|) olcumu yapar.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np


def kareleri_dogrula(
    kareler: list[np.ndarray],
    beklenen_boyut: tuple[int, int] | None = None,
    max_flicker: float = 18.0,
    max_patlama: float = 0.35,
) -> dict[str, Any]:
    """RGB/BGR uint8 kare dizisi uzerinde nicel gorsel kalite ve zamansal kararlılık raporu uretir."""
    if not kareler:
        return {"ok": False, "kare_sayisi": 0, "hatalar": ["Hic kare okunamadi."], "metrikler": {}}

    hatalar: list[str] = []
    h0, w0 = kareler[0].shape[:2]
    if beklenen_boyut and (w0, h0) != (int(beklenen_boyut[0]), int(beklenen_boyut[1])):
        hatalar.append(f"Cozunurluk uyusmazligi: {w0}x{h0} != {beklenen_boyut[0]}x{beklenen_boyut[1]}")

    std_list: list[float] = []
    patlama_list: list[float] = []
    gri_list: list[np.ndarray] = []
    for k in kareler:
        f = k.astype(np.float32)
        gri = f.mean(axis=2) if f.ndim == 3 else f
        gri_list.append(gri)
        std_list.append(float(gri.std()))
        patlama_list.append(float((gri >= 254.0).mean()))

    min_std = min(std_list)
    max_clip = max(patlama_list)
    if min_std < 1.5:
        hatalar.append(f"Bos/duz kare tespit edildi (min std={min_std:.2f} < 1.5)")
    if max_clip > max_patlama:
        hatalar.append(f"Asiri beyaz patlama/clipping ({max_clip:.2%} > {max_patlama:.0%})")

    flicker_skor = 0.0
    if len(gri_list) >= 3:
        # 2. derece fark: duzgun lineer pan hareketinde ~0, tek-kare titresimde yuksek
        farklar = [
            float(np.abs(gri_list[i + 1] - 2.0 * gri_list[i] + gri_list[i - 1]).mean())
            for i in range(1, len(gri_list) - 1)
        ]
        flicker_skor = max(farklar) if farklar else 0.0
        if flicker_skor > max_flicker:
            hatalar.append(f"Yuksek temporal flicker tespit edildi (skor={flicker_skor:.2f} > {max_flicker})")

    return {
        "ok": len(hatalar) == 0,
        "kare_sayisi": len(kareler),
        "boyut": f"{w0}x{h0}",
        "hatalar": hatalar,
        "metrikler": {
            "min_std": round(min_std, 3),
            "max_patlama_orani": round(max_clip, 4),
            "max_flicker": round(flicker_skor, 3),
        },
    }


def video_dogrula(mp4_yol: Path | str, beklenen_boyut: tuple[int, int] | None = None, max_kare: int = 60) -> dict[str, Any]:
    """MP4/MOV dosyasindan orneklenen kareler uzerinde `kareleri_dogrula` calistirir."""
    import cv2

    yol = Path(mp4_yol)
    if not yol.is_file():
        return {"ok": False, "kare_sayisi": 0, "hatalar": [f"Video bulunamadi: {yol}"], "metrikler": {}}
    cap = cv2.VideoCapture(str(yol))
    kareler: list[np.ndarray] = []
    try:
        while len(kareler) < max_kare:
            ok, frm = cap.read()
            if not ok or frm is None:
                break
            kareler.append(frm)
    finally:
        cap.release()
    return kareleri_dogrula(kareler, beklenen_boyut=beklenen_boyut)
