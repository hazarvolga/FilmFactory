"""Code ile Uret host HTML kurucu: `kod_runtime/host/sahne.html` yer tutucularini (S2) doldurur.

Iki kip: capture (file:// importmap, CSP yok) ve onizleme (token'li asset koku, hash'li CSP meta).
Iki katman: tarif (S4, `_kod_tarif.birlesik_tarif`) ve serbest (denetlenmis `.mjs` modulu).
Renderer ve Chrome bayragi Faz 0 kararindan gelir (docs/superpowers/kararlar/2026-12-serbest-motion-faz0.md).
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any

import _kod_mimari
import _kod_tarif

RENDERER_VARSAYILAN = "webgpu-forcewebgl"   # Faz 0: Dal F, RT + async okuma 5/5 belirlenimci
RENDERER_YEDEK = "webgl"
RENDERER_SECENEKLERI = ("webgpu", "webgpu-forcewebgl", "webgl")
CHROME_EK_BAYRAK = ""                       # Faz 0: ek bayrak gerekmedi
BAKE_PARAMETRE = "bake=1"                   # host/cfg.js bakeKipiMi ile ayni (capture.mjs --params)
MODUL_MAKS_BAYT = 65536
CFG_SURUM = 1
VARSAYILAN_SEED = 42
ISIK_ALANLARI = ("ana_yon", "kontrast_duzeyi", "sicaklik_tanim", "golge_sertligi", "pratik_kaynaklar")

_SCRIPT_RE = re.compile(r"<script(?![^>]*\bsrc\s*=)[^>]*>(.*?)</script>", re.S | re.I)
_ASSET_RE = re.compile(r"^https?://[A-Za-z0-9.\-]+(?::\d{1,5})?(?:/[A-Za-z0-9._~\-]*)*/$")


def runtime_kok() -> Path:
    """kod_runtime koku: FF_KOD_RUNTIME_KOK (testler) ya da skill ici `kod_runtime/`."""
    env = os.environ.get("FF_KOD_RUNTIME_KOK")
    return Path(env).expanduser() if env else Path(__file__).resolve().parents[1] / "kod_runtime"


_SURUM_UZANTILARI = frozenset({".js", ".mjs", ".json", ".html"})
_SURUM_DISI = frozenset({"test", "node_modules"})


def runtime_surumu() -> str:
    """Calisma zamani surumu: kod_runtime kokundeki .js/.mjs/.json/.html dosyalarinin (test/ ve node_modules/ haric)
    goreli yol + icerik ozeti. Serbest denetim kaydi buna baglanir; host ya da kurallar degisince kayit bayatlar."""
    kok = runtime_kok()
    h = hashlib.sha256()
    for yol in sorted(kok.rglob("*")):
        goreli = yol.relative_to(kok)
        if yol.suffix not in _SURUM_UZANTILARI or not yol.is_file() or _SURUM_DISI & set(goreli.parts):
            continue
        h.update(goreli.as_posix().encode("utf-8") + b"\0")
        h.update(hashlib.sha256(yol.read_bytes()).digest())
    return h.hexdigest()


def importmap(asset_kok: str | None) -> dict[str, Any]:
    """Capture kipinde file:// URI'ler, onizleme kipinde asset koku onekli URL'ler.

    `three` ve `three/webgpu` ayni derlemeye (three.webgpu.js) gider: addon'lar ve modul yazari `three`'den node
    malzemelerini de bulur. JS tarafi `kod_runtime/araclar/html_kur.mjs` ile birebir aynidir (test_kod_sozlesme)."""
    if asset_kok is None:
        three = _kod_mimari.THREE_KOK.resolve()
        yollar = {
            "three": (three / "build" / "three.webgpu.js").as_uri(),
            "three/webgpu": (three / "build" / "three.webgpu.js").as_uri(),
            "three/tsl": (three / "build" / "three.tsl.js").as_uri(),
            "three/addons/": (three / "examples" / "jsm").as_uri() + "/",
            "ff/": runtime_kok().resolve().as_uri() + "/",
        }
    else:
        yollar = {
            "three": asset_kok + "three/build/three.webgpu.js",
            "three/webgpu": asset_kok + "three/build/three.webgpu.js",
            "three/tsl": asset_kok + "three/build/three.tsl.js",
            "three/addons/": asset_kok + "three/examples/jsm/",
            "ff/": asset_kok + "ff/",
        }
    return {"imports": yollar}


def _json_kacis(veri: Any) -> str:
    return json.dumps(veri, ensure_ascii=False).replace("<", "\\u003c")


def satir_ici_hashler(html: str) -> list[str]:
    """Satir ici (src'siz) betiklerin CSP hash kaynaklari: 'sha256-<b64>', gorunus sirasiyla, tekrarsiz."""
    sonuc: list[str] = []
    for icerik in _SCRIPT_RE.findall(html):
        h = "'sha256-" + base64.b64encode(hashlib.sha256(icerik.encode("utf-8")).digest()).decode("ascii") + "'"
        if h not in sonuc:
            sonuc.append(h)
    return sonuc


def onizleme_csp(asset_kok: str, betik_hashleri: list[str]) -> str:
    """Faz 0.3 Dal A ilkesi, sabit sira. Asset koku yalniz http(s) ve '/' ile biten temiz bir URL olabilir."""
    if not isinstance(asset_kok, str) or not _ASSET_RE.match(asset_kok):
        raise ValueError(f"Geçersiz önizleme varlık kökü: {asset_kok!r}")
    for h in betik_hashleri:
        if not re.fullmatch(r"'sha256-[A-Za-z0-9+/=]+'", h):
            raise ValueError(f"Geçersiz betik özeti: {h!r}")
    betik = " ".join([*betik_hashleri, asset_kok])
    return (
        f"default-src 'none'; script-src {betik}; connect-src {asset_kok}; "
        f"img-src {asset_kok} data: blob:; style-src 'unsafe-inline'; worker-src blob:; "
        "base-uri 'none'; form-action 'none'"
    )


def _sablon() -> str:
    yol = runtime_kok() / "host" / "sahne.html"
    if not yol.is_file():
        raise FileNotFoundError(f"Host şablonu bulunamadı: {yol}")
    return yol.read_text(encoding="utf-8")


def host_html(cfg: dict[str, Any], asset_kok: str | None = None, csp: str | None = None) -> str:
    """S2 yer tutucularini doldurur. Onizleme kipinde (asset_kok) csp verilmezse satir ici hash'lerden kurulur."""
    govde = (
        _sablon()
        .replace("__FF_IMPORTMAP__", _json_kacis(importmap(asset_kok)))
        .replace("__FF_CFG__", _json_kacis(cfg))
    )
    if asset_kok is not None and csp is None:
        csp = onizleme_csp(asset_kok, satir_ici_hashler(govde.replace("__FF_CSP__", "")))
    meta = "" if csp is None else f'<meta http-equiv="Content-Security-Policy" content="{csp.replace(chr(34), "")}">'
    return govde.replace("__FF_CSP__", meta)


def look_isik(film: Path) -> dict[str, Any]:
    """Look DNA'dan yalniz isik alanlari (renk, palet, grade, grain sahneye gitmez; LOOK=0)."""
    import _look_dna
    try:
        profil = (_look_dna.yukle(film) or {}).get("isik_profili") or {}
    except (OSError, ValueError):
        return {}
    return {k: profil[k] for k in ISIK_ALANLARI if isinstance(profil, dict) and profil.get(k)}


def _renderer(shot: dict[str, Any]) -> str:
    secim = shot.get("kod_renderer")
    return secim if secim in RENDERER_SECENEKLERI else RENDERER_VARSAYILAN


def _varliklar(shot: dict[str, Any], film: Path, asset_kok: str | None) -> list[dict[str, str]]:
    import _kod_sahne3d
    sonuc = []
    for v in _kod_sahne3d.glb_varliklari_bul(film, shot):
        url = Path(v["path"]).resolve().as_uri() if asset_kok is None else f"{asset_kok}varlik/{v['ad']}.glb"
        sonuc.append({"id": str(v["ad"]), "url": url})
    return sonuc


def bake_dosyasi(film: Path, plan: str) -> Path | None:
    """Gecerli bake: `bake/<plan>.bin` var ve koken kaydindaki `bake_modul_sha256` bugunku modulle ayni (M4).
    Modul yeniden uretilince eski bake ne denetimde ne render'da ctx.bake olarak verilir."""
    kd = Path(film) / "03_previz" / "kod"
    yol = kd / "bake" / f"{plan}.bin"
    modul = kd / "serbest" / f"{plan}.mjs"
    if not yol.is_file() or not modul.is_file():
        return None
    try:
        koken = json.loads((kd / "serbest" / f"{plan}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    beklenen = koken.get("bake_modul_sha256") if isinstance(koken, dict) else None
    if not beklenen or hashlib.sha256(modul.read_bytes()).hexdigest() != beklenen:
        return None
    return yol


def _bake_url(shot: dict[str, Any], film: Path, asset_kok: str | None) -> str | None:
    yol = bake_dosyasi(film, str(shot.get("id")))
    if yol is None:
        return None
    return yol.resolve().as_uri() if asset_kok is None else f"{asset_kok}bake/{yol.name}"


def _cfg(mod: str, shot: dict[str, Any], film: Path, boyut: tuple[int, int, int], sure: float, seed: int,
         overlay: bool, asset_kok: str | None, **ek: Any) -> dict[str, Any]:
    width, height, fps = boyut
    taban = {
        "surum": CFG_SURUM, "mod": mod, "width": int(width), "height": int(height), "fps": int(fps),
        "frames": max(1, round(float(sure) * fps)), "seed": int(seed), "renderer": _renderer(shot),
        "overlay": bool(overlay), "onizleme": asset_kok is not None, "modul_url": None, "tarif": None,
        "set": None, "kamera": None, "zaman": {"baslangic_s": 0.0}, "look": look_isik(film),
        "varliklar": _varliklar(shot, film, asset_kok), "bake_url": _bake_url(shot, film, asset_kok),
    }
    return {**taban, **ek}


def tarif_html(shot: dict[str, Any], film: Path, width: int, height: int, fps: int, overlay: bool = False,
               asset_kok: str | None = None) -> str:
    """Sablon katmani: birlesik tarifle (plan + set) host HTML. Gecersiz tarif ValueError."""
    tarif = _kod_tarif.birlesik_tarif(shot, film, _kod_tarif.katalog_yukle(runtime_kok()))
    set_veri = _kod_tarif.set_oku(film, tarif["set_id"]) if tarif.get("set_id") else None
    cfg = _cfg("tarif", shot, film, (width, height, fps), tarif["sure_s"], tarif["seed"], overlay, asset_kok,
               tarif=tarif, set=set_veri, kamera=tarif["kamera"], zaman=tarif["zaman"])
    return host_html(cfg, asset_kok=asset_kok)


def plan_seed(shot: dict[str, Any]) -> int:
    v = shot.get("seed")
    if isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 2147483647:
        return v
    return VARSAYILAN_SEED


def serbest_html(shot: dict[str, Any], film: Path, modul_yol: Path, width: int, height: int, fps: int,
                 overlay: bool = False, asset_kok: str | None = None) -> str:
    """Serbest katman: modul URL'li host HTML. Modul 64 KB'yi asarsa ValueError.

    Set modulu (`kod_set` dolu) ise plan kamerasi host'ta uygulanir (kameraHost)."""
    modul = Path(modul_yol)
    boyut = modul.stat().st_size
    if boyut > MODUL_MAKS_BAYT:
        raise ValueError(f"Sahne modülü çok büyük: {boyut} bayt (en fazla {MODUL_MAKS_BAYT}).")
    sure = max(0.5, float(shot.get("duration_s") or 4.0))
    url = modul.resolve().as_uri() if asset_kok is None else f"{asset_kok}sahne/{modul.name}"
    set_id = shot.get("kod_set")
    set_veri = _kod_tarif.set_oku(film, set_id) if set_id else None
    kamera = _kod_tarif.kamera_varsayilan(shot, max(1, round(sure * fps))) if set_id else None
    if set_id and isinstance(shot.get("kod_tarif"), dict) and isinstance(shot["kod_tarif"].get("kamera"), dict):
        kamera = {**kamera, **shot["kod_tarif"]["kamera"]}
    cfg = _cfg("serbest", shot, film, (width, height, fps), sure, plan_seed(shot), overlay, asset_kok,
               modul_url=url, set=set_veri, kamera=kamera)
    return host_html(cfg, asset_kok=asset_kok)
