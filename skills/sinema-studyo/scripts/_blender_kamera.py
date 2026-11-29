"""Blender kamera plani: plan alanlari (size, angle, move) -> mesafe, yukseklik ve yorunge. Saf Python (bpy gerektirmez),
bu yuzden birim testlenir; `_blender_render.py` sonucu job.json icinde okur."""

# (anahtar sozcuk, taban mesafe): ilk eslesen kazanir, bu yuzden ozel olanlar once
_BOYUT_MESAFE = (
    ("extreme wide", 16.0), ("extreme close", 1.8), ("detail", 1.8), ("close", 3.0), ("medium", 6.0), ("wide", 10.0),
)
VARSAYILAN_MESAFE = 8.0
# kamera yuksekligi: nesne merkezine gore derece (negatif = nesneye alttan bakar)
_ACI_YUKSELME = (("bird", 60.0), ("top", 60.0), ("high", 28.0), ("low", -12.0))
VARSAYILAN_YUKSELME = 4.0
YORUNGE_DERECE = 60.0


def _ilk_eslesen(metin, tablo, varsayilan):
    m = str(metin or "").lower()
    return next((deger for anahtar, deger in tablo if anahtar in m), varsayilan)


def kamera_plani(size, angle, move, frame_count):
    """Planin kamera sozcuklerinden deterministik bir kamera yolu cikarir."""
    taban = _ilk_eslesen(size, _BOYUT_MESAFE, VARSAYILAN_MESAFE)
    yukselme = _ilk_eslesen(angle, _ACI_YUKSELME, VARSAYILAN_YUKSELME)
    hareket = str(move or "").lower()
    yavas = 0.8 if "slow" in hareket else 0.65
    bitis, yorunge = taban, 0.0
    if any(k in hareket for k in ("push", "dolly in", "zoom in")):
        bitis = taban * yavas
    elif any(k in hareket for k in ("pull", "dolly out", "zoom out")):
        bitis = taban * (2.0 - yavas)
    elif any(k in hareket for k in ("orbit", "arc", "circle")):
        yorunge = YORUNGE_DERECE
    return {"baslangic_mesafe": taban, "bitis_mesafe": bitis, "yukselme_derece": yukselme,
            "yorunge_derece": yorunge, "frame_count": int(frame_count)}
