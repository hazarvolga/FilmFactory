"""Renk katmani: .cube ayristirma ve guc gomulu LUT onbellegi (07_renk/luts/.onbellek). `_renk` bunu disa verir."""
from __future__ import annotations

import hashlib
import os
import tempfile
from pathlib import Path

import _renk


def _uclu(parca: list[str], ad: str) -> list[float]:
    if len(parca) not in (2, 4):
        raise ValueError(f"{ad} 1 ya da 3 deger almali")
    v = [float(x) for x in parca[1:]]
    return v * 3 if len(v) == 1 else v


def _cube_oku(yol: Path) -> tuple[list[str], int, list[list[float]], tuple[list[float], list[float]]]:
    """3B .cube ayristirir; bozuk dosya _renk.RenkHatasi. DOMAIN_MIN/MAX kanal basina, LUT_3D_INPUT_RANGE desteklenir."""
    try:
        metin = yol.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise _renk.RenkHatasi(f"LUT okunamadi ({yol.name}): {e}") from e
    baslik, veri, n, alt, ust = [], [], 0, [0.0] * 3, [1.0] * 3
    try:
        for satir in metin.splitlines():
            parca = satir.split()
            if not parca or parca[0].startswith("#"):
                continue
            anahtar = parca[0]
            if anahtar == "LUT_1D_SIZE":
                raise _renk.RenkHatasi(f"1B LUT desteklenmez: {yol.name}")
            if anahtar[:1].isalpha():
                if anahtar == "LUT_3D_SIZE":
                    n = int(parca[1])
                elif anahtar == "DOMAIN_MIN":
                    alt = _uclu(parca, anahtar)
                elif anahtar == "DOMAIN_MAX":
                    ust = _uclu(parca, anahtar)
                elif anahtar == "LUT_3D_INPUT_RANGE":
                    alt, ust = [float(parca[1])] * 3, [float(parca[2])] * 3
                baslik.append(satir)
                continue
            if len(parca) != 3:
                raise ValueError(f"veri satiri 3 deger almali: {satir!r}")
            veri.append([float(x) for x in parca])
    except (ValueError, IndexError) as e:
        raise _renk.RenkHatasi(f"LUT okunamadi ({yol.name}): {e}") from e
    if n < 2 or len(veri) != n ** 3:
        raise _renk.RenkHatasi(f"LUT okunamadi (LUT_3D_SIZE ve veri sayisi uyusmuyor): {yol.name}")
    return baslik, n, veri, (alt, ust)


def karisik_lut_yolu(film: Path, lut_rel: str, strength: float) -> Path:
    """Guc gomulu LUT'un yolunu hesaplar (diske YAZMAZ). Ad: <ad>_s<guc>_<icerik sha1[:8]>.cube;
    strength >= 0.999 ise asil dosya. Kaynak icerigi degisince ad da degisir (mtime'a guvenilmez)."""
    film = Path(film)
    lut_rel = _renk.lut_yolu_dogrula(lut_rel)
    kaynak = film / lut_rel
    if not kaynak.is_file():
        raise _renk.RenkHatasi(f"LUT dosyasi yok: {lut_rel}")
    if strength >= 0.999:
        return kaynak
    s = max(0.0, float(strength))
    ozet = hashlib.sha1(kaynak.read_bytes()).hexdigest()[:8]
    ad = Path(lut_rel[len(_renk.LUT_REL) + 1:]).with_suffix("").as_posix().replace("/", "__")
    guc = f"{s:.4f}".replace(".", "p")
    return film / _renk.ONBELLEK_REL / f"{ad}_s{guc}_{ozet}.cube"


def karisik_lut(film: Path, lut_rel: str, strength: float) -> Path:
    """Gucu LUT'a gomer: cikti = s*LUT + (1-s)*ozdeslik -> 07_renk/luts/.onbellek/. strength >= 0.999 ise asil dosya.
    Ad icerik ozeti tasidigi icin var olan dosya gecerlidir; yazim benzersiz gecici dosya + atomik yer degistirme."""
    film = Path(film)
    hedef = karisik_lut_yolu(film, lut_rel, strength)
    if hedef.parent.name != ".onbellek" or hedef.is_file():
        return hedef
    s = max(0.0, float(strength))
    baslik, n, veri, (alt, ust) = _cube_oku(film / _renk.lut_yolu_dogrula(lut_rel))
    satirlar = list(baslik)
    for i, rgb in enumerate(veri):
        idx = (i % n, (i // n) % n, i // (n * n))
        oz = [alt[c] + (ust[c] - alt[c]) * idx[c] / (n - 1) for c in range(3)]
        satirlar.append(" ".join(f"{s * v + (1 - s) * o:.6f}" for v, o in zip(rgb, oz)))
    hedef.parent.mkdir(parents=True, exist_ok=True)
    fd, gecici = tempfile.mkstemp(dir=hedef.parent, prefix=f".{hedef.stem}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write("\n".join(satirlar) + "\n")
        os.replace(gecici, hedef)
    except BaseException:
        if os.path.exists(gecici):
            os.unlink(gecici)
        raise
    return hedef
