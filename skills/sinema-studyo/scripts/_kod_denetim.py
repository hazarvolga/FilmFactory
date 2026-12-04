"""Code ile Uret render oncesi denetim: statik (S7, node + statik.mjs) ve dinamik (capture.mjs).

Kapali kapi: node, denetleyici betigi ya da capture yoksa sonuc her zaman `ok: False` olur.
Dinamik denetim (Faz 0 karari): kare 0/orta/son iki AYRI surecte render edilip bayt bayt karsilastirilir
ve ayrica `--verify` calistirilir; ikisi birlikte zorunludur (tek surec bayat kareyi kacirabilir).
Denetim gecerliligi: `serbest/<plan>.json` icindeki `denetim.durum == "gecti"` ve HTML/modul ozetleri.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path
from collections.abc import Callable
from typing import Any

import _kod_runtime
import _ortak

GRAIN_ESIK = 0.015
SIYAH_STD_ESIK = 1.5
STATIK_ZAMAN_ASIMI_SN = 60
DINAMIK_ZAMAN_ASIMI_SN = 300
PLAN_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
KONSOL_IZLERI = ("FF konsol hatasi", "page error")

Calistir = Callable[..., subprocess.CompletedProcess]


def _node_yolu() -> str | None:
    return shutil.which("node")


def _capture_yolu() -> Path | None:
    import kod
    return kod.capture_bul()


def _ihlal(kural: str, mesaj: str, **ek: Any) -> dict[str, Any]:
    return {"kural": kural, "mesaj": mesaj, **ek}


def _kapali(kural: str, mesaj: str) -> dict[str, Any]:
    return {"ok": False, "ihlaller": [_ihlal(kural, mesaj, satir=0, sutun=0)]}


def statik_denetle(kaynak: str, mod: str = "serbest", calistir: Calistir = subprocess.run) -> dict[str, Any]:
    """S7 statik denetleyicisini calistirir: {"ok", "ihlaller":[{kural, satir, sutun, mesaj}]}."""
    if mod not in ("serbest", "set"):
        raise ValueError(f"Bilinmeyen denetim kipi: {mod}")
    boyut = len(kaynak.encode("utf-8"))
    if boyut > _kod_runtime.MODUL_MAKS_BAYT:
        return _kapali("boyut", f"Modül {boyut} bayt; en fazla {_kod_runtime.MODUL_MAKS_BAYT}.")
    node = _node_yolu()
    betik = _kod_runtime.runtime_kok() / "denetim" / "statik.mjs"
    if not node or not betik.is_file():
        return _kapali("denetleyici_yok", "Statik denetleyici çalıştırılamadı (node ya da statik.mjs yok).")
    try:
        r = calistir([node, str(betik), "--mod", mod], input=kaynak, capture_output=True, text=True,
                     timeout=STATIK_ZAMAN_ASIMI_SN)
        veri = json.loads(r.stdout or "")
    except (OSError, subprocess.TimeoutExpired, ValueError) as e:
        return _kapali("denetleyici_hata", f"Statik denetleyici yanıtı okunamadı: {type(e).__name__}")
    ihlaller = veri.get("ihlaller") if isinstance(veri, dict) else None
    if not isinstance(ihlaller, list):
        return _kapali("denetleyici_hata", "Statik denetleyici yanıtı beklenen biçimde değil.")
    if r.returncode == 2 and not ihlaller:
        ihlaller = [_ihlal("ayristirma", "Modül ayrıştırılamadı.", satir=0, sutun=0)]
    ok = r.returncode == 0 and veri.get("ok") is True and not ihlaller
    if not ok and not ihlaller:
        ihlaller = [_ihlal("denetleyici_hata", f"Statik denetleyici çıkış kodu {r.returncode}.", satir=0, sutun=0)]
    return {"ok": ok, "ihlaller": ihlaller}


def _kare_listesi(frames: int) -> list[int]:
    son = max(0, int(frames) - 1)
    return sorted({0, min(son, int(frames) // 2), son})


def _bayrak() -> list[str]:
    return ["--flags", _kod_runtime.CHROME_EK_BAYRAK] if _kod_runtime.CHROME_EK_BAYRAK else []


def _konsol_var(r: subprocess.CompletedProcess) -> str | None:
    metin = f"{r.stdout or ''}\n{r.stderr or ''}"
    for iz in KONSOL_IZLERI:
        i = metin.find(iz)
        if i >= 0:
            return metin[i:i + 300].strip()
    return None


def _kare_std(yol: Path) -> float | None:
    import cv2
    img = cv2.imread(str(yol), cv2.IMREAD_COLOR)
    if img is None:
        return None
    import _kod_dogrula
    return float(_kod_dogrula.kareleri_dogrula([img])["metrikler"]["min_std"])


def _surec_calistir(komut: list[str], calistir: Calistir, ihlaller: list[dict[str, Any]]) -> bool:
    try:
        r = calistir(komut, capture_output=True, text=True, timeout=DINAMIK_ZAMAN_ASIMI_SN)
    except (OSError, subprocess.TimeoutExpired) as e:
        ihlaller.append(_ihlal("capture_hata", f"Yakalama çalışmadı: {type(e).__name__}"))
        return False
    konsol = _konsol_var(r)
    if konsol:
        ihlaller.append(_ihlal("konsol", f"Sahne konsola hata yazdı: {konsol}"))
        return False
    if "--verify" in komut:
        if r.returncode != 0 or "deterministic: yes" not in (r.stdout or ""):
            ihlaller.append(_ihlal("belirlenimci_degil", "Aynı kare iki kez render edilince farklı çıktı."))
            return False
        return True
    if r.returncode != 0:
        ihlaller.append(_ihlal("capture_hata", ((r.stderr or r.stdout or "")[-300:]).strip()
                               or f"Yakalama çıkış kodu {r.returncode}."))
        return False
    return True


def dinamik_denetle(html_yol: Path, tmp: Path, frames: int, calistir: Calistir = subprocess.run) -> dict[str, Any]:
    """Kare 0/orta/son iki ayri surecte + `--verify`; bos/siyah kare ve konsol hatasi da ihlaldir."""
    node, cap = _node_yolu(), _capture_yolu()
    if not node or not cap:
        return {"ok": False, "ihlaller": [_ihlal("capture_hata", "capture.mjs ya da node bulunamadı.")],
                "kareler": []}
    kareler = _kare_listesi(frames)
    liste = ",".join(str(k) for k in kareler)
    ihlaller: list[dict[str, Any]] = []
    klasorler = [Path(tmp) / "a", Path(tmp) / "b"]
    taban = [node, str(cap), "--url", str(html_yol)]
    sonuclar = [
        _surec_calistir([*taban, "--frames", liste, "--out", str(k), "--format", "png", "--fresh", *_bayrak()],
                        calistir, ihlaller)
        for k in klasorler
    ]
    tamam = all(sonuclar)
    if tamam:
        _surec_calistir([*taban, "--verify", *_bayrak()], calistir, ihlaller)
    a_yollari = [klasorler[0] / f"{k:06d}.png" for k in kareler]
    if tamam:
        for k, a in zip(kareler, a_yollari):
            b = klasorler[1] / a.name
            if not a.is_file() or not b.is_file():
                ihlaller.append(_ihlal("capture_hata", "Beklenen kare yazılmadı.", kare=k))
                continue
            if a.read_bytes() != b.read_bytes():
                ihlaller.append(_ihlal("belirlenimci_degil", "İki ayrı render bayt bayt farklı.", kare=k))
            std = _kare_std(a)
            if std is None or std < SIYAH_STD_ESIK:
                ihlaller.append(_ihlal("siyah_kare", "Kare boş ya da düz renk.", kare=k))
    return {"ok": not ihlaller, "ihlaller": ihlaller, "kareler": [str(p) for p in a_yollari if p.is_file()]}


def look0_dinamik_uyari(kareler: list[Path]) -> list[str]:
    """Yalniz uyari: ardisik karelerin farkinda yuksek frekansli gurultu enerjisi (grain izi) esigi asarsa."""
    import cv2
    import numpy as np
    griler = [cv2.imread(str(p), cv2.IMREAD_GRAYSCALE) for p in kareler]
    griler = [g.astype(np.float32) / 255.0 for g in griler if g is not None]
    enerji = 0.0
    for a, b in zip(griler, griler[1:]):
        if a.shape != b.shape:
            continue
        fark = a - b
        yuksek = fark - cv2.GaussianBlur(fark, (5, 5), 0)
        enerji = max(enerji, float(np.abs(yuksek).mean()))
    if enerji > GRAIN_ESIK:
        return [f"Ardışık karelerde ince taneli gürültü var (enerji {enerji:.3f}); sahne grain basıyor olabilir."]
    return []


def _plan_dogrula(plan: str) -> str:
    if not isinstance(plan, str) or not PLAN_RE.fullmatch(plan):
        raise ValueError(f"Geçersiz plan kimliği: {plan!r}")
    return plan


def denetim_yaz(film: Path, plan: str, rapor: dict[str, Any]) -> Path:
    """Denetim raporunu `03_previz/kod/denetim/<plan>.json`'a yazar."""
    yol = Path(film) / "03_previz" / "kod" / "denetim" / f"{_plan_dogrula(plan)}.json"
    _ortak.json_yaz(yol, rapor)
    return yol


def dosya_sha256(yol: Path) -> str:
    return hashlib.sha256(Path(yol).read_bytes()).hexdigest()


def zaman_damgasi() -> str:
    return datetime.datetime.now().isoformat(timespec="seconds")


def koken_yolu(film: Path, plan: str) -> Path:
    return Path(film) / "03_previz" / "kod" / "serbest" / f"{_plan_dogrula(plan)}.json"


def denetim_muhru(film: Path, plan: str, modul_sha256: str, zaman: str) -> dict[str, Any]:
    """'gecti' kaydi: denetlenen modul ozeti + calisma zamani surumu + bake ozeti. HTML ozeti tutulmaz; render
    HTML'i her seferinde istenen boyut, fps ve bindirme kipiyle bu modulden yeniden kurar."""
    return {"durum": "gecti", "modul_sha256": modul_sha256, "runtime_surum": _kod_runtime.runtime_surumu(),
            "bake_sha256": bake_ozeti(film, plan), "zaman": zaman}


def denetim_gecerli_mi(film: Path, plan: str, html_yol: Path | None = None) -> tuple[bool, str]:
    """Kaynak JSON'da denetim gecti mi; modul, calisma zamani ve bake ozetleri hala eslesiyor mu?

    `html_yol` geriye uyumluluk icin kabul edilir ve kullanilmaz (I4: gecerlilik HTML'e bagli degil).
    """
    del html_yol
    yol = koken_yolu(film, plan)
    try:
        koken = json.loads(yol.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False, "Denetim kaydı yok ya da okunamadı."
    d = koken.get("denetim") if isinstance(koken, dict) else None
    if not isinstance(d, dict) or d.get("durum") != "gecti":
        return False, "Sahne denetimden geçmedi."
    modul = yol.with_suffix(".mjs")
    if not d.get("modul_sha256") or not modul.is_file() or d["modul_sha256"] != dosya_sha256(modul):
        return False, "Denetim bayat: sahne modülü denetimden sonra değişti."
    if d.get("runtime_surum") != _kod_runtime.runtime_surumu():
        return False, "Denetim bayat: kod runtime denetimden sonra değişti."
    if d.get("bake_sha256") != bake_ozeti(film, plan):
        return False, "Denetim bayat: bake verisi denetimden sonra değişti."
    return True, ""


def bake_yolu(film: Path, plan: str) -> Path:
    return Path(film) / "03_previz" / "kod" / "bake" / f"{_plan_dogrula(plan)}.bin"


def bake_ozeti(film: Path, plan: str) -> str | None:
    """Gecerli bake dosyasinin (bugunku modulle uretilmis) sha256si, yoksa None; denetimde kaydedilir."""
    yol = _kod_runtime.bake_dosyasi(film, _plan_dogrula(plan))
    return dosya_sha256(yol) if yol is not None else None
