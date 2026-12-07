"""Otomatik bellek devri (P1): GPU isinden once MLX-Serve modellerini bosaltir, bitince geri getirir.

Sira: yuklu modelleri listele -> bosalt -> MLX RSS esigin altina inene kadar bekle -> isi calistir ->
`finally` icinde ayni modelleri geri yukle -> `00_proje/bellek_devri.json` kaydi.

MLX-Serve'de yukleme ucu yok; model ilk istekte yuklenir. Bu yuzden "geri yukleme" sohbet yetenekli
modellere 1 token'lik isindirma istegidir. Gorsel/ses modelleri isindirilmez, ilk kullanimda yuklenir
(kayitta `ilk_istekte_yuklenecek`). Devir yaratici karar vermez; yalniz bellek tasir.
"""
import datetime
import json
import os
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Mapping
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _kapi  # noqa: E402
import _mlx_istemci  # noqa: E402
import _bulut_kip  # noqa: E402
import _ortak  # noqa: E402

MAX_BEKLE_S = 30.0
ARALIK_S = 1.0
ISITMA_ZAMAN_ASIMI_S = 180.0
KAYIT_SINIRI = 50


class BellekDevriHatasi(RuntimeError):
    """Bosaltmadan sonra bellek esigin altina inmedi; is baslatilmadi."""


def _sohbet_mi(model):
    return "chat" in [str(x).lower() for x in (model.get("capabilities") or [])]


def isit(model_id, timeout=ISITMA_ZAMAN_ASIMI_S):
    """Modeli 1 token'lik sohbet istegiyle yukletir (MLX-Serve yukleme ucu yok)."""
    _bulut_kip.yerel_yol_engelle("MLX-Serve model isitma")
    govde = {"model": model_id, "messages": [{"role": "user", "content": "ok"}], "max_tokens": 1}
    req = urllib.request.Request(
        f"{_ortak.mlx_url().rstrip('/')}/v1/chat/completions",
        data=json.dumps(govde).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout):
        return True


def _kaydet(film, satir):
    yol = Path(film) / "00_proje" / "bellek_devri.json"
    yol.parent.mkdir(parents=True, exist_ok=True)
    try:
        eski = json.loads(yol.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        eski = {}
    devirler = [*(eski.get("devirler") or []), satir][-KAYIT_SINIRI:]
    yol.write_text(json.dumps({"devirler": devirler}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _bellegi_bekle(rss_fn, bekle_fn, esik_gb, max_bekle_s, aralik_s):
    """RSS esigin altina inerse son olcumu, inmezse None doner."""
    gecen = 0.0
    while True:
        rss = rss_fn()
        if rss <= esik_gb:
            return rss
        if gecen >= max_bekle_s:
            return None
        bekle_fn(aralik_s)
        gecen += aralik_s


def _geri_yukle(modeller, isit_fn):
    if _bulut_kip.zorunlu_mu():  # yalniz-bulut kipinde yerel model geri yuklenmez
        return [], [], []
    yuklenen, yuklenemeyen, ilk_istekte = [], [], []
    for m in modeller:
        if not _sohbet_mi(m):
            ilk_istekte.append(m["id"])
            continue
        try:
            isit_fn(m["id"])
            yuklenen.append(m["id"])
        except (urllib.error.URLError, OSError, ValueError):
            yuklenemeyen.append(m["id"])
    return yuklenen, yuklenemeyen, ilk_istekte


def _cikis_etiketi(satir, code, cikis_sonuclari):
    """SystemExit kodunu kayda yazar; 0/None "tamam", bilinen kod kendi etiketi, digerleri "hata"."""
    satir["cikis_kodu"] = code
    if code in (None, 0):
        satir["is_sonucu"] = "tamam"
    elif code in (cikis_sonuclari or {}):
        satir["is_sonucu"] = cikis_sonuclari[code]
    else:
        satir["is_sonucu"] = "hata"
        satir["hata"] = f"SystemExit: {code}"


def devir(is_fn, *, film, esik_gb=_kapi.MLX_RSS_GB_MAX, max_bekle_s=MAX_BEKLE_S, aralik_s=ARALIK_S,
          listele_fn=None, bosalt_fn=None, isit_fn=None, rss_fn=None, bekle_fn=time.sleep,
          cikis_sonuclari: Mapping[int, str] | None = None):
    """`is_fn`'i bellek devri icinde calistirir ve sonucunu doner; hata/SystemExit yukari gecer.
    `cikis_sonuclari`: hata sayilmayan SystemExit kodlarinin kayit etiketi (or. {5: "tamam_red"})."""
    _bulut_kip.yerel_yol_engelle("yerel H3 çekimi (bellek devri)")  # modeller boşaltılmadan önce reddet
    listele_fn = listele_fn or _mlx_istemci.modeller_listele
    bosalt_fn = bosalt_fn or _mlx_istemci.model_bosalt
    isit_fn = isit_fn or isit
    rss_fn = rss_fn or _kapi.mlx_rss_gb
    try:
        modeller = [m for m in (listele_fn() or []) if isinstance(m, dict) and m.get("id") and _mlx_istemci._yuklu_mu(m)]
    except (_mlx_istemci.MlxHatasi, OSError):
        modeller = []
    satir = {"baslangic": datetime.datetime.now().isoformat(timespec="seconds"),
             "bosaltilan": [m["id"] for m in modeller if bosalt_fn(m["id"])], "is_sonucu": "baslamadi"}
    try:
        rss = _bellegi_bekle(rss_fn, bekle_fn, esik_gb, max_bekle_s, aralik_s)
        satir["rss_gb_sonra"] = None if rss is None else round(rss, 2)
        if rss is None:
            raise BellekDevriHatasi(f"modeller bosaltildi ama MLX bellegi {max_bekle_s:g} sn icinde "
                                    f"{esik_gb:g} GB altina inmedi; MLX-Serve'i yeniden baslatin.")
        sonuc = is_fn()
        satir["is_sonucu"] = "tamam"
        return sonuc
    except SystemExit as exc:
        _cikis_etiketi(satir, exc.code, cikis_sonuclari)
        raise
    except BaseException as exc:
        if not isinstance(exc, BellekDevriHatasi):
            satir["is_sonucu"] = "hata"
        satir["hata"] = f"{type(exc).__name__}: {exc}"
        raise
    finally:
        yuklenen, yuklenemeyen, ilk_istekte = _geri_yukle(modeller, isit_fn)
        satir.update(geri_yuklenen=yuklenen, geri_yuklenemeyen=yuklenemeyen, ilk_istekte_yuklenecek=ilk_istekte,
                     bitis=datetime.datetime.now().isoformat(timespec="seconds"))
        _kaydet(film, satir)
