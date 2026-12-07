"""`bulut_kip` yalniz-bulut kilidi.

Ayar `bulut_kip` (config.json): `kapali` (varsayilan; yerel ana hat degismez) | `zorunlu`.
`zorunlu` iken yerel model calistiran her bilinen giris noktasi `yerel_yol_engelle(ad)` ile acik hatayla durur:
sessiz yerel dusus yoktur (bulut yolu hata verirse is bulut hatasiyla durur, yerel modele gecmez).
Kapsam: MLX-Serve istemcisi, yerel (loopback) BYOK uc, mflux, yerel TTS motorlari, MuseTalk, whisper, H3/CLI motoru.
Bir rolun bulut alternatifi henuz yoksa (BL-1b/BL-1c) o rol `zorunlu` kipte durur ve nedenini soyler.
"""
from __future__ import annotations

import _ortak

KAPALI = "kapali"
ZORUNLU = "zorunlu"


class YerelYolEngellendi(RuntimeError):
    """`bulut_kip: zorunlu` iken yerel model yolu cagrildi."""


def kip() -> str:
    """`zorunlu` | `kapali`. Bilinmeyen/bos deger kapali sayilir (kilit yalniz acik ve gecerli degerle devreye girer)."""
    deger = str(_ortak.ayarlar().get("bulut_kip") or "").strip().lower()
    return ZORUNLU if deger == ZORUNLU else KAPALI


def zorunlu_mu() -> bool:
    return kip() == ZORUNLU


def yerel_yol_engelle(ad: str) -> None:
    """`zorunlu` kipte yerel yolu durdurur; `kapali` kipte hicbir sey yapmaz."""
    if zorunlu_mu():
        raise YerelYolEngellendi(
            f"bulut_kip=zorunlu: yerel yol kapalı ({ad}). Bu adım için bulut alternatifini seçin "
            "(Kurulum > Modeller > Bulut (Google)) ya da bulut_kip'i 'kapali' yapın; sessiz yerel geçiş yapılmaz."
        )


YEREL_KUYRUK_KOMUTLARI = ("cekim", "motor")  # kuyrukta yerel GPU/model calistiran alt komutlar


def yerel_kuyruk_komutu(komut) -> bool:
    return bool(komut) and str(komut[0]) in YEREL_KUYRUK_KOMUTLARI
