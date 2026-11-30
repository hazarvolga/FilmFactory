#!/usr/bin/env python3
"""sinema-studyo sahne sirali varlik durumu ve mekansal yerlesim yoneticisi.

continuity.json icindeki iki istege bagli bolumu yonetir:
  - asset_states: {"<asset_id>": [{"sahne_no": int, "durum": str, "tarif_en": str, "not_tr": str}]}
    Karakter, nesne ve mekanlarin film boyunca degisen gorsel durumlarini (islak, yarali,
    hasarli, yanik vb.) sahne sirasina gore takip eder.
  - spatial_layouts: {"<location_id>": str | dict | list}
    Mekanlarin 180 derece aks ve sabit gorsel cografya kilidini (pencere solda, kapi sagda vb.)
    kisa Ingilizce kilit satirina donusturur.

Geriye donuk uyumluluk:
  - continuity.json yoksa, asset_states/spatial_layouts alani yoksa ya da eski duz-metin
    asset_states bicimi kullaniliyorsa hicbir hata uretmez ve bos string ("") / None doner.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ortak  # noqa: E402

_SPATIAL_ONCELIKLI_ANAHTARLAR = (
    "tarif_en",
    "summary_en",
    "layout_en",
    "lock_en",
    "description",
    "axis",
    "eksen",
    "camera_side",
    "kamera_tarafi",
    "light_direction",
    "isik_yonu",
    "anchor_points",
    "referans_noktalari",
    "landmarks",
    "elements",
    "ogeler",
)
_SPATIAL_ATLA_ANAHTARLAR = frozenset({"not_tr", "tr", "aciklama_tr", "not", "id", "location_id"})


def _int_sahne(deger) -> int | None:
    if deger is None or isinstance(deger, bool):
        return None
    try:
        return int(deger)
    except (TypeError, ValueError):
        return None


def _cont_yolu(film) -> Path:
    return Path(film) / "continuity.json"


def _cont_oku_guvenli(film) -> dict:
    if film is None:
        return {}
    yol = _cont_yolu(film)
    if not yol.exists():
        return {}
    veri = _ortak.json_oku(yol, {})
    return veri if isinstance(veri, dict) else {}


def aktif_durum_bul(cont: dict, asset_id: str, sahne_no: int) -> dict | None:
    """Verilen varligin sahne_no ve oncesindeki en guncel durum kaydini dondurur; yoksa None."""
    if not isinstance(cont, dict) or not asset_id:
        return None
    hedef = _int_sahne(sahne_no)
    if hedef is None:
        return None

    as_map = cont.get("asset_states")
    if not isinstance(as_map, dict):
        return None

    kayitlar = as_map.get(asset_id)
    if not isinstance(kayitlar, list) or not kayitlar:
        return None

    en_iyi = None
    en_iyi_anahtar = None
    for idx, kayit in enumerate(kayitlar):
        if not isinstance(kayit, dict):
            continue
        sno = _int_sahne(kayit.get("sahne_no"))
        if sno is None or sno > hedef:
            continue
        anahtar = (sno, idx)
        if en_iyi_anahtar is None or anahtar >= en_iyi_anahtar:
            en_iyi_anahtar = anahtar
            en_iyi = kayit

    return dict(en_iyi) if en_iyi is not None else None


def durum_ekle(
    film,
    asset_id: str,
    sahne_no: int,
    durum: str,
    tarif_en: str,
    not_tr: str = "",
) -> dict:
    """continuity.json icindeki asset_states listesine sahne sirali durum ekler/gunceller."""
    aid = str(asset_id or "").strip()
    if not aid:
        raise ValueError("asset_id bos olamaz")
    sno = _int_sahne(sahne_no)
    if sno is None or sno < 0:
        raise ValueError(f"gecersiz sahne_no: {sahne_no!r}")
    durum_temiz = str(durum or "").strip()
    if not durum_temiz:
        raise ValueError("durum bos olamaz")
    tarif_temiz = str(tarif_en or "").strip()
    if not tarif_temiz:
        raise ValueError("tarif_en bos olamaz")

    yol = _cont_yolu(film)
    with _ortak.dosya_kilidi(yol):
        cont = _ortak.json_oku(yol, {}) if yol.exists() else {}
        if not isinstance(cont, dict):
            cont = {}

        as_map = cont.get("asset_states")
        if not isinstance(as_map, dict):
            as_map = {}
            cont["asset_states"] = as_map

        mevcut = as_map.get(aid)
        liste = [dict(x) for x in mevcut if isinstance(x, dict)] if isinstance(mevcut, list) else []

        yeni = {
            "sahne_no": sno,
            "durum": durum_temiz,
            "tarif_en": tarif_temiz,
            "not_tr": str(not_tr or "").strip(),
        }

        guncellendi = False
        for idx, kayit in enumerate(liste):
            if _int_sahne(kayit.get("sahne_no")) == sno:
                liste[idx] = yeni
                guncellendi = True
                break
        if not guncellendi:
            liste.append(yeni)

        liste.sort(key=lambda x: (_int_sahne(x.get("sahne_no")) or 0))
        as_map[aid] = liste
        _ortak.json_yaz(yol, cont)
    return dict(yeni)


def _varlik_kimlikleri(shot: dict) -> list[str]:
    """Plan icindeki aktif karakter, nesne/prop ve mekan kimliklerini tekil sirada toplar."""
    sirali: list[str] = []
    gorulen: set[str] = set()

    def _ekle(deger):
        if isinstance(deger, str):
            k = deger.strip()
            if k and k not in gorulen:
                gorulen.add(k)
                sirali.append(k)
        elif isinstance(deger, (list, tuple)):
            for oge in deger:
                _ekle(oge)

    _ekle(shot.get("characters"))
    _ekle(shot.get("props"))
    _ekle(shot.get("objects"))
    _ekle(shot.get("location"))
    return sirali


def durum_ozeti(film, shot: dict, cont: dict | None = None) -> str:
    """Planin sahnesindeki aktif karakter/nesne/mekan durumlarini kisa Ingilizce degistirici olarak dondurur.

    Eski filmlerde veya eslesen asset_states kaydi yoksa '' doner (tam no-op).
    """
    if not isinstance(shot, dict):
        return ""
    veri = cont if isinstance(cont, dict) else _cont_oku_guvenli(film)
    if not veri or not isinstance(veri.get("asset_states"), dict) or not veri["asset_states"]:
        return ""

    sahne_no = _int_sahne(shot.get("scene"))
    if sahne_no is None:
        return ""

    parcalar: list[str] = []
    gorulen: set[str] = set()
    for asset_id in _varlik_kimlikleri(shot):
        aktif = aktif_durum_bul(veri, asset_id, sahne_no)
        if not aktif:
            continue
        tarif = str(aktif.get("tarif_en") or "").strip().rstrip(".")
        if tarif and tarif not in gorulen:
            gorulen.add(tarif)
            parcalar.append(tarif)

    return "; ".join(parcalar)


def _deger_duzlestir(deger) -> list[str]:
    if isinstance(deger, str):
        t = deger.strip().rstrip(".")
        return [t] if t else []
    if isinstance(deger, (list, tuple)):
        out: list[str] = []
        for x in deger:
            out.extend(_deger_duzlestir(x))
        return out
    if isinstance(deger, dict):
        out = []
        for k, v in deger.items():
            if str(k) in _SPATIAL_ATLA_ANAHTARLAR:
                continue
            parca = _deger_duzlestir(v)
            if parca:
                out.append(f"{k}: {', '.join(parca)}")
        return out
    return []


def spatial_layout_ozeti(cont: dict, location_id: str) -> str:
    """continuity.json spatial_layouts icinden mekanin kisa Ingilizce cografya kilidini dondurur."""
    if not isinstance(cont, dict) or not location_id:
        return ""
    layouts = cont.get("spatial_layouts")
    if not isinstance(layouts, dict):
        return ""
    kayit = layouts.get(location_id)
    if not kayit:
        return ""

    if isinstance(kayit, str):
        return kayit.strip()
    if isinstance(kayit, (list, tuple)):
        return "; ".join(_deger_duzlestir(kayit))
    if isinstance(kayit, dict):
        parcalar: list[str] = []
        islenen: set[str] = set()
        for k in _SPATIAL_ONCELIKLI_ANAHTARLAR:
            if k in kayit:
                islenen.add(k)
                parcalar.extend(_deger_duzlestir(kayit[k]))
        for k, v in kayit.items():
            if k in islenen or k in _SPATIAL_ATLA_ANAHTARLAR:
                continue
            parcalar.extend(_deger_duzlestir(v))
        tekil: list[str] = []
        gorulen: set[str] = set()
        for p in parcalar:
            if p and p not in gorulen:
                gorulen.add(p)
                tekil.append(p)
        return "; ".join(tekil)
    return ""


def _cli(argv=None) -> int:
    import argparse
    import json

    p = argparse.ArgumentParser(prog="sinema.py durum-ekle", description="continuity.json asset_states kaydi ekler/gunceller")
    p.add_argument("film", help="film klasoru")
    p.add_argument("asset_id")
    p.add_argument("sahne_no", help="sahne numarasi (tam sayi)")
    p.add_argument("durum")
    p.add_argument("--tarif-en", required=True, help="Ingilizce gorsel tarif")
    p.add_argument("--not-tr", default="")
    a = p.parse_args(argv)
    try:
        sonuc = durum_ekle(a.film, a.asset_id, a.sahne_no, a.durum, a.tarif_en, a.not_tr)
    except ValueError as e:
        print(f"HATA: {e}", file=sys.stderr)
        return 2
    print(json.dumps(sonuc, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(_cli())
