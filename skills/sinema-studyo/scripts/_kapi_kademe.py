"""Kapi kademeleri: sert kapilar uretimi durdurur (cikis 3), digerleri yalniz uyarir."""
from typing import Literal

SERT_KAPILAR = frozenset({"BELLEK", "BOLGE", "KEYFRAME KONTROL", "KILIT KEYFRAME", "TESLIM"})


def kademe(kapi: str) -> Literal["sert", "uyari"]:
    """Kapi adi tam ad olarak (strip + buyuk harf) sert kumede ise 'sert', degilse 'uyari'."""
    return "sert" if str(kapi).strip().upper() in SERT_KAPILAR else "uyari"
