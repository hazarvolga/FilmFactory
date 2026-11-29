"""Harici bir klibi kesim (sahne) noktalarindan parcalara boler.

Higgsfield / Flow / Kling gibi kaynaklardan gelen uzun .mp4 birden cok plan icerebilir. Kesimler PySceneDetect
(BSD-3) icerik dedektoruyle bulunur, parcalar ffmpeg ile kare hassas (yeniden kodlayarak) kesilir. Hangi parcanin
hangi plana gidecegine yonetmen karar verir; bu modul atama yapmaz.

  araliklar(kesimler, sure, min_sure)         -> [(bas, son)] saf hesap
  bol(video, klasor, esik, min_sure)          -> [{"sira", "bas", "son", "sure", "dosya"}] + klasor/parcalar.json
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any, Callable

ESIK = 27.0                # PySceneDetect ContentDetector varsayilani; dusuk = daha cok kesim
MIN_SURE_SN = 0.5          # bundan kisa parca (flas, tek kare patlamasi) komsusuna katilir
CRF = 14                   # parcalar sonradan 4K'ya buyutulen kaynaklardir: gorsel kayipsiza yakin
OZET_DOSYASI = "parcalar.json"

Aralik = tuple[float, float]
Tespit = Callable[[Path, float], tuple[list[float], float]]


def araliklar(kesimler: list[float], sure: float, min_sure: float = MIN_SURE_SN) -> list[Aralik]:
    """Kesim anlarindan ardisik (bas, son) parcalari kurar; `min_sure`den kisa parca onceki parcaya
    (ilk parcaysa sonrakine) katilir."""
    if sure <= 0:
        return []
    noktalar = sorted({round(float(k), 3) for k in kesimler if 0.0 < float(k) < sure})
    sinirlar = [0.0, *noktalar, float(sure)]
    parcalar: list[Aralik] = []
    for bas, son in zip(sinirlar, sinirlar[1:]):
        if parcalar and (son - bas < min_sure or parcalar[-1][1] - parcalar[-1][0] < min_sure):
            parcalar[-1] = (parcalar[-1][0], son)
        else:
            parcalar.append((bas, son))
    return parcalar


def parca_argv(girdi: str | Path, bas: float, son: float, cikti: str | Path) -> list[str]:
    """Tek parcanin ffmpeg komutu. Akis kopyasi yalniz anahtar karede kesebildigi icin goruntu yeniden kodlanir;
    kaynak piksel bicimi ve renk etiketleri korunur (LOOK=0: renk donusumu ya da filtre yok)."""
    return ["ffmpeg", "-v", "error", "-y", "-ss", f"{bas:.3f}", "-i", str(girdi), "-t", f"{son - bas:.3f}",
            "-map", "0:v:0", "-map", "0:a?", "-c:v", "libx264", "-crf", str(CRF), "-preset", "medium",
            "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", str(cikti)]


def tespit_hazir() -> bool:
    try:
        import scenedetect  # noqa: F401
    except ImportError:
        return False
    return True


def sahneleri_bul(video: Path, esik: float = ESIK) -> tuple[list[float], float]:
    """(kesim anlari sn, toplam sure sn). Kesim = ilk sahne disindaki her sahnenin baslangici."""
    from scenedetect import ContentDetector, detect, open_video

    kaynak = open_video(str(video))
    sure = float(kaynak.duration.seconds) if kaynak.duration else 0.0
    sahneler = detect(str(video), ContentDetector(threshold=esik))
    return [float(bas.seconds) for bas, _son in sahneler[1:]], sure


def _ffmpeg(argv: list[str]) -> None:
    r = subprocess.run(argv, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("ffmpeg parcayi kesemedi: " + r.stderr[-400:])


def bol(video: str | Path, klasor: str | Path, esik: float = ESIK, min_sure: float = MIN_SURE_SN,
        tespit: Tespit | None = None, calistir: Callable[[list[str]], None] | None = None) -> list[dict[str, Any]]:
    """Videoyu parcalara boler, `klasor/parca_NN.mp4` yazar ve ozeti `klasor/parcalar.json`a kaydeder."""
    video, klasor = Path(video), Path(klasor)
    kesimler, sure = (tespit or sahneleri_bul)(video, esik)
    dilimler = araliklar(kesimler, sure, min_sure)
    if not dilimler:
        raise ValueError(f"video suresi okunamadi (sure 0): {video.name}")
    klasor.mkdir(parents=True, exist_ok=True)
    parcalar = []
    for sira, (bas, son) in enumerate(dilimler, 1):
        dosya = f"parca_{sira:02d}.mp4"
        (calistir or _ffmpeg)(parca_argv(video, bas, son, klasor / dosya))
        parcalar.append({"sira": sira, "bas": round(bas, 3), "son": round(son, 3), "sure": round(son - bas, 3),
                         "dosya": dosya})
    (klasor / OZET_DOSYASI).write_text(
        json.dumps({"kaynak": video.name, "esik": esik, "parcalar": parcalar}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    return parcalar
