"""Code ile Üret sandbox önizlemesi (Faz 0 kararı: Dal A, srcdoc).

- `OnizlemeTokenleri`: süreç içi, 600 sn ömürlü belirteçler. Her belirteç bir beyaz liste kök haritası taşır;
  varlık yolu yalnız bu köklerin altındaki izinli uzantılı dosyaları çözer. `..`, mutlak yol, gizli dosya ve
  dışarı çıkan sembolik bağ reddedilir.
- `onizleme_kokleri`: `_kod_runtime` önizleme URL düzeniyle (three/build, three/examples/jsm, ff/, sahne/<plan>.mjs,
  varlik/<id>.glb, bake/<plan>.bin) aynı anahtarlar.
- `onizleme_belgesi`: `_kod_runtime.tarif_html|serbest_html(..., asset_kok=...)` ile hash'li CSP meta taşıyan
  srcdoc. iframe `sandbox="allow-scripts"` özniteliği SPA'dadır; belge kendisi sandbox içermez.
"""

from __future__ import annotations

import json
import re
import secrets
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any

from . import kod_sablon  # noqa: F401  (skill scripts klasörünü sys.path'e ekler)

ONIZLEME_TTL_SN = 600
MAKS_TOKEN = 256
ONIZLEME_UZUN_KENAR = 1280
TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{16,64}$")
ICERIK_TURLERI: Mapping[str, str] = MappingProxyType({
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".json": "application/json",
    ".glb": "model/gltf-binary",
    ".bin": "application/octet-stream",
    ".wasm": "application/wasm",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".ktx2": "image/ktx2",
})


class OnizlemeKatmaniYok(ValueError):
    """Plan Code ile Üret katmanında değil (tarif ya da serbest modül yok)."""


@dataclass(frozen=True)
class _Kayit:
    kokler: Mapping[str, Path]
    bitis: float


def icerik_turu(yol: Path) -> str | None:
    return ICERIK_TURLERI.get(yol.suffix.lower())


def _segmentler_temiz(yol: str) -> bool:
    if not yol or yol.startswith("/") or "\\" in yol or "\x00" in yol:
        return False
    return all(s and s not in (".", "..") and not s.startswith(".") for s in yol.split("/"))


def _dosya_coz(kok: Path, kalan: str | None) -> Path | None:
    try:
        kok_gercek = kok.resolve(strict=True)
        aday = kok_gercek if kalan is None else (kok_gercek / kalan).resolve(strict=True)
    except (OSError, RuntimeError):
        return None
    if kalan is not None and not aday.is_relative_to(kok_gercek):
        return None
    if not aday.is_file() or icerik_turu(aday) is None:
        return None
    return aday


class OnizlemeTokenleri:
    """Süreç içi önizleme belirteçleri; zaman kaynağı testler için enjekte edilir."""

    def __init__(self, ttl_sn: float = ONIZLEME_TTL_SN, saat: Callable[[], float] = time.monotonic,
                 maks: int = MAKS_TOKEN) -> None:
        self._ttl = ttl_sn
        self._saat = saat
        self._maks = maks
        self._kayitlar: dict[str, _Kayit] = {}
        # def uclar is parcacigi havuzunda calisir: oku-degistir-yaz adimlari kilit altinda (belirtec kaybolmaz).
        self._kilit = threading.Lock()

    def _buda(self) -> None:
        simdi = self._saat()
        canli = {k: v for k, v in self._kayitlar.items() if v.bitis >= simdi}
        fazla = max(0, len(canli) - self._maks + 1)
        self._kayitlar = dict(list(canli.items())[fazla:])

    def ver(self, kokler: dict[str, Path]) -> str:
        token = secrets.token_urlsafe(16)
        donuk = MappingProxyType({str(k).strip("/"): Path(v) for k, v in kokler.items()})
        with self._kilit:
            self._buda()
            self._kayitlar = {**self._kayitlar, token: _Kayit(donuk, self._saat() + self._ttl)}
        return token

    def iptal(self, token: str) -> None:
        with self._kilit:
            self._kayitlar = {k: v for k, v in self._kayitlar.items() if k != token}

    def coz(self, token: str, yol: str) -> Path | None:
        """Yalnız kayıtlı köklerin altı; süresi geçmiş, bilinmeyen ya da dışarı çıkan yolda None."""
        kayit = self._kayitlar.get(token) if TOKEN_RE.fullmatch(token or "") else None
        if kayit is None or kayit.bitis < self._saat() or not _segmentler_temiz(yol):
            return None
        for anahtar in sorted(kayit.kokler, key=len, reverse=True):
            kok = kayit.kokler[anahtar]
            if yol == anahtar and kok.is_file():
                return _dosya_coz(kok, None)
            if yol.startswith(anahtar + "/") and kok.is_dir():
                return _dosya_coz(kok, yol[len(anahtar) + 1:])
        return None


TOKENLER = OnizlemeTokenleri()


def three_kok() -> Path:
    import _kod_mimari
    return Path(_kod_mimari.THREE_KOK)


def serbest_modul(film: Path, plan: str) -> Path:
    return Path(film) / "03_previz" / "kod" / "serbest" / f"{plan}.mjs"


def onizleme_modu(film: Path, shot: dict[str, Any]) -> str:
    """'serbest' (modül varsa) ya da 'tarif'; ikisi de yoksa OnizlemeKatmaniYok."""
    plan = str(shot.get("id") or "")
    if shot.get("kod_mod") == "serbest" and serbest_modul(film, plan).is_file():
        return "serbest"
    if shot.get("kod_sablon") == "tarif" or isinstance(shot.get("kod_tarif"), dict):
        return "tarif"
    raise OnizlemeKatmaniYok("Bu planda sahne tarifi ya da serbest sahne modülü yok; önce Code ile Üret alanını doldurun.")


def onizleme_kokleri(film: Path, shot: dict[str, Any], mod: str) -> dict[str, Path]:
    import _kod_runtime
    import _kod_sahne3d

    plan = str(shot.get("id") or "")
    three = three_kok()
    kokler: dict[str, Path] = {
        "three/build": three / "build",
        "three/examples/jsm": three / "examples" / "jsm",
        "ff": _kod_runtime.runtime_kok(),
    }
    if mod == "serbest":
        kokler[f"sahne/{plan}.mjs"] = serbest_modul(film, plan)
    for v in _kod_sahne3d.glb_varliklari_bul(film, shot):
        kokler[f"varlik/{v['ad']}.glb"] = Path(v["path"])
    bake = Path(film) / "03_previz" / "kod" / "bake" / f"{plan}.bin"
    if bake.is_file():
        kokler[f"bake/{plan}.bin"] = bake
    return kokler


def onizleme_boyutu(sl: dict[str, Any]) -> tuple[int, int]:
    import _kod_alt

    w, h, _ = _kod_alt.plan_boyutu(sl)
    oran = min(1.0, ONIZLEME_UZUN_KENAR / max(w, h))
    return max(2, round(w * oran / 2) * 2), max(2, round(h * oran / 2) * 2)


def renderer_sec(shot: dict[str, Any]) -> str:
    import _kod_runtime

    secim = shot.get("kod_renderer")
    return secim if secim in _kod_runtime.RENDERER_SECENEKLERI else _kod_runtime.RENDERER_VARSAYILAN


def denetim_durumu(film: Path, plan: str) -> dict[str, Any]:
    import _kod_denetim

    gecerli, neden = _kod_denetim.denetim_gecerli_mi(film, plan)
    return {"gecerli": gecerli, "neden": neden or None}


def onizleme_belgesi(film: Path, shot: dict[str, Any], sl: dict[str, Any], mod: str, asset_kok: str,
                     fps: int) -> str:
    """Hash'li CSP meta taşıyan host HTML (srcdoc). Geçersiz tarif ValueError, eksik runtime FileNotFoundError."""
    import _kod_runtime

    w, h = onizleme_boyutu(sl)
    if mod == "serbest":
        modul = serbest_modul(film, str(shot.get("id") or ""))
        return _kod_runtime.serbest_html(shot, film, modul, w, h, fps, asset_kok=asset_kok)
    return _kod_runtime.tarif_html(shot, film, w, h, fps, asset_kok=asset_kok)


def shotlist_ve_plan(film: Path, plan: str) -> tuple[dict[str, Any], dict[str, Any] | None]:
    yol = Path(film) / "03_previz" / "shotlist.json"
    sl = json.loads(yol.read_text(encoding="utf-8"))
    if not isinstance(sl, dict):
        raise ValueError("shotlist.json bir nesne değil")  # noqa: TRY004  (uç 422 olarak eşler)
    shots = sl.get("shots") if isinstance(sl.get("shots"), list) else []
    return sl, next((s for s in shots if isinstance(s, dict) and str(s.get("id") or "") == plan), None)
