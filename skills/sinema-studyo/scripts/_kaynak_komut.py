"""`gorsel kaynak` ve `gorsel kaynak-sec` komut govdeleri (gerceklik kritik nesne; bkz. _kaynak.py, _yapi.py)."""
import json
from pathlib import Path

import _kaynak
import _ortak
import _sureklilik
import _yapi
import _yorumcu


def _nesne(a):
    film = _ortak.film_yolu(a.film)
    cont = _ortak.json_oku(film / "continuity.json", {}) or {}
    kayit = (cont.get("objects") or {}).get(a.nesne)
    if kayit is None:
        _ortak.hata(f"nesne kayitli degil: {a.nesne}")
    return film, kayit


def _yaz(a, veri, satir):
    print(json.dumps(veri, ensure_ascii=False) if getattr(a, "json", False) else satir)


def k_kaynak(a):
    """Commons'ta gercek kaynak gorsel arar; adaylar `<nesne>__foto__N` + kunye olarak yazilir, en iyisi raporda."""
    film, kayit = _nesne(a)
    tarif = a.tarif or _ortak.sureklilik_tarifi(kayit)
    if not tarif:
        _ortak.hata(f"nesne tarifi yok: --tarif ya da continuity.json objects.{a.nesne}.description")
    try:
        kayitlar = _kaynak.kaynak_bul(film, a.nesne, tarif, sorgu=a.sorgu)
    except _kaynak.KaynakHatasi as exc:
        _ortak.hata(str(exc), 3)
    finally:
        _yorumcu.bosalt()   # dil/goru modeli bellekten cikar: sonraki adim gorsel uretimi (48 GB)
    iyi = _kaynak.en_iyi(kayitlar)
    _yaz(a, {"nesne": a.nesne, "adaylar": kayitlar, "en_iyi": iyi["dosya"] if iyi else None},
         f"{a.nesne}: {len(kayitlar)} kaynak adayi" + (f"; en iyi {iyi['dosya']} ({iyi['puan']}/10, {iyi['lisans']})" if iyi else "; uygun aday yok"))


def k_kaynak_sec(a):
    """Secilen kaynagi surekliligine yazar ve (yonetmen karti yoksa) kaynaktan yapi karti uretir."""
    film, kayit = _nesne(a)
    try:
        kunye = _kaynak.kaynak_sec(film, a.nesne, a.dosya, a.kaynak)
    except ValueError as exc:
        _ortak.hata(str(exc))
    kart, uyari = _yapi.kart_oku(kayit), None
    elle = isinstance(kayit, dict) and (kayit.get("yapi_karti") or {}).get("kaynak") == "yonetmen"
    if not elle:
        try:
            tarif = _ortak.sureklilik_tarifi(kayit)
            alt = _sureklilik.alt_tur(str((kayit or {}).get("tur") or "") if isinstance(kayit, dict) else "", a.nesne, tarif)
            alanlar = [{"id": x["id"], "soru": x["soru"]} for x in alt["alanlar"]] if alt else None
            kart = _yapi.kart_yaz(film, a.nesne, _yapi.kart_uret(a.nesne, tarif, kunye, Path(film) / kunye["dosya"], alanlar=alanlar), "kaynak")
        except (OSError, ValueError, KeyError) as exc:
            uyari = f"yapi karti uretilemedi: {exc}"
        finally:
            _yorumcu.bosalt()
    _yaz(a, {"nesne": a.nesne, "kaynak": kunye, "yapi_karti": kart, "uyari": uyari},
         f"{a.nesne}: kaynak secildi ({kunye['baslik']}, {kunye['lisans']}); yapi karti {len(kart)} madde" + (f"\nUYARI: {uyari}" if uyari else ""))
