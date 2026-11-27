"""Keyframe referanslarinin yapisal duzeltmesi (ogrenilenler.md 20).

  tek_gorunum(yol)  karakter (`__kart__`) ve nesne (`__gorunum__`) panolarinin YALNIZ ilk gorunusunu kirpar.
                    Duzenleme modeli 3 gorunumlu panoyu "birkac kisi" / "buyuk nesne" olarak okuyordu: gercek
                    denemede 8/8 karede ayni kisi ikilendi. Pano galeride aynen kalir; kirpilmis kopya
                    `<ad>__tek.png` olarak yanina yazilir ve kaynaktan eskiyse yeniden uretilir.
  kisi_say(yol)     yerel goru modeliyle (MLX-Serve, 'vision' yetenekli) karedeki kisi sayisi.
                    Etiketli 11 karede 11/11 dogru, kare basina ~0,3-1 sn [olculdu 2026-11-27].
"""
import base64
import json
from pathlib import Path

import _yorumcu

PANO_ISARETLERI = ("__kart__", "__gorunum__")
PANO_EN_BOY = 1.4        # bundan dar gorsel tek gorunumludur (foto, elle yuklenen referans)
ZEMIN_FARKI = 30         # zeminden bu kadar farkli piksel figurdur (0-255)
SUTUN_DOLULUK = 0.02     # bir sutunun figur sayilmasi icin dolu oran
KUCUK_PARCA = 0.03       # genisligin bu oranindan dar parcalar gurultudur
BIRLESTIR = 0.02         # bu kadar dar bosluklar ayni figurun parcasidir
PAY = 0.25               # figur genisliginin bu orani kadar yan bosluk birakilir


def _parcalar(dolu, w):
    """Dolu sutun dizisinden (bas, son) parcalari; yakin parcalar birlesir, gurultu elenir."""
    parcalar, bas = [], None
    for x, d in enumerate([*dolu, False]):
        if d and bas is None:
            bas = x
        elif not d and bas is not None:
            parcalar.append([bas, x])
            bas = None
    birlesik = []
    for p in parcalar:
        if birlesik and p[0] - birlesik[-1][1] < w * BIRLESTIR:
            birlesik[-1][1] = p[1]
        else:
            birlesik.append(p)
    return [p for p in birlesik if p[1] - p[0] >= w * KUCUK_PARCA]


def _ilk_figur(img):
    """(x0, x1): ilk figurun pay dahil yatay araligi; ikinci figure tasmaz. Figur bulunamazsa ilk ucte bir."""
    import numpy as np
    h, w = img.shape[:2]
    kenar = max(2, int(min(h, w) * 0.04))
    cerceve = np.concatenate([img[:kenar].reshape(-1, 3), img[-kenar:].reshape(-1, 3),
                              img[:, :kenar].reshape(-1, 3), img[:, -kenar:].reshape(-1, 3)])
    zemin = np.median(cerceve, axis=0)
    figur = np.abs(img.astype(np.int16) - zemin.astype(np.int16)).max(axis=2) > ZEMIN_FARKI
    parcalar = _parcalar(list(figur.mean(axis=0) > SUTUN_DOLULUK), w)
    if not parcalar:
        return 0, w // 3
    a, b = parcalar[0]
    pay = int((b - a) * PAY)
    sag_sinir = (b + parcalar[1][0]) // 2 if len(parcalar) > 1 else w
    return max(0, a - pay), min(sag_sinir, b + pay)


def tek_gorunum(yol):
    """Pano ise ilk gorunusun kirpilmis kopyasinin yolunu, degilse girdiyi aynen doner."""
    yol = Path(yol)
    if not any(i in yol.name for i in PANO_ISARETLERI) or yol.stem.endswith("__tek"):
        return yol
    import gorsel
    img = gorsel.oku(yol)
    h, w = img.shape[:2]
    if w / max(1, h) < PANO_EN_BOY:
        return yol
    hedef = yol.with_name(f"{yol.stem}__tek.png")
    if hedef.exists() and hedef.stat().st_mtime >= yol.stat().st_mtime:
        return hedef
    x0, x1 = _ilk_figur(img)
    gorsel.yaz(img[:, x0:x1], hedef)
    return hedef


SAYIM_SEMA = {"type": "object", "additionalProperties": False, "required": ["kisi"],
              "properties": {"kisi": {"type": "integer"}}}
SAYIM_ISTEM = ("Count the distinct human beings visible in this image (count every person, including duplicates "
               "who look identical). Reply as JSON.")


def _goru_modeli():
    import mlx_medya
    return mlx_medya.model_sec("vision")


def kisi_say(yol, gonder=None):
    """Karedeki kisi sayisi (yerel goru modeli). Model yoksa / yanit bozuksa ValueError ya da OSError yukselir."""
    veri = base64.b64encode(Path(yol).read_bytes()).decode()
    govde = {
        "model": _goru_modeli() if gonder is None else "test", "temperature": 0, "max_tokens": 50,
        "messages": [{"role": "user", "content": [
            {"type": "text", "text": SAYIM_ISTEM},
            {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{veri}"}}]}],
        "response_format": {"type": "json_schema", "json_schema": {"name": "sayim", "strict": True, "schema": SAYIM_SEMA}},
    }
    gonder = gonder or (lambda g: _yorumcu._post("/v1/chat/completions", g))
    yanit = gonder(govde)
    return int(json.loads(yanit["choices"][0]["message"]["content"])["kisi"])
