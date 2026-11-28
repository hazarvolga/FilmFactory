"""VoxCPM2 (alexturkey/voxcpm2-turkce-ses-tasarimi) TTS motorunun yeri, kurulum denetimi ve okuma komutu.

Motor ayri bir depo ve ayri bir .venv'dir (vendor/voxcpm2); alt surec olarak `python -m ses_tasarim.oku` ile cagrilir.
Kurulum: vendor/voxcpm2 icinde `bash scripts/kur.sh --kok ~/vox` (kok baska bir git deposunun icinde olmamali: yama
sessizce atlanir). Kalite sabittir (16 adim, cfg 2.0); bu modul onu degistirmez. Lisans: kod, agirlik ve hazir sesler
Apache-2.0; uretilen ses yapaydir ve izleyiciye boyle belirtilir.
"""

from __future__ import annotations

import re
from pathlib import Path

import _ortak

VARSAYILAN_SES = "hazir/belgesel_hanim"
LISANS = "Apache-2.0"
MODEL = "VoxCPM2 Q8_0 (audio.cpp, Metal)"
CUMLE_SONU = re.compile(r"(?<=[.!?…])\s+")


def kok() -> Path:
    """config tts.voxcpm2_kok > $FILMFACTORY_ROOT/vendor/voxcpm2 > <depo>/vendor/voxcpm2."""
    c = (_ortak.ayarlar().get("tts") or {}).get("voxcpm2_kok")
    if c:
        return Path(c).expanduser()
    temel = _ortak.ff_root() or _ortak.SKILL_DIR.parents[1]
    return temel / "vendor" / "voxcpm2"


def python_yolu(k: Path) -> Path:
    return k / ".venv" / "bin" / "python"


def kurulu(k: Path | None = None) -> bool:
    """Motorun .venv Python'u ve kur.sh'in yazdigi ayarlar.json var mi (motoru calistirmaz)."""
    k = k or kok()
    return python_yolu(k).exists() and (k / "ayarlar.json").exists()


def cumlelere_bol(metin: str) -> list[str]:
    """VoxCPM2 uzun tek uretimde (~30 sn ustu) kayar; motor metni satir satir (cumle cumle) okur."""
    satirlar = (s.strip() for s in metin.splitlines())
    return [c.strip() for s in satirlar if s for c in CUMLE_SONU.split(s) if c.strip()]


def argv(k: Path, ses: str, metin_dosya: Path, cikti: Path, dil: str | None) -> list[str]:
    komut = [str(python_yolu(k)), "-m", "ses_tasarim.oku", "--ses", ses, "--metin", "@" + str(metin_dosya),
             "--cikti", str(cikti)]
    return komut + (["--dil", dil] if dil else [])
