#!/usr/bin/env python3
"""sinema-studyo Rough-Cut -> Pickup dongusu yoneticisi (05_kurgu/pickup_kuyrugu.json).

Kaba kurgu sirasinda tespit edilen eksikleri (insert, reaction, cutaway, alternate_angle,
wild_line, ambience) kaynak plani bozmadan ayri bir pickup kimligi (<kaynak_shot>_pk01, ...)
ile kuyruga ekler, listeler ve durum gecislerini takip eder.

CLI:
  sinema.py pickup ekle <film> --kaynak <shot_id> --tur <tur> --gerekce "<metin>" [--oncelik onemli] [--sure 3.0] [--json]
  sinema.py pickup liste <film> [--durum <durum>] [--json]
  sinema.py pickup durum <film> <pickup_id> <yeni_durum> [--json]
"""
import argparse
import datetime
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ortak  # noqa: E402

SCHEMA_VERSION = "1.0"
KUYRUK_REL = Path("05_kurgu") / "pickup_kuyrugu.json"

GECERLI_COVERAGE_TURLERI = (
    "insert",
    "reaction",
    "cutaway",
    "alternate_angle",
    "wild_line",
    "ambience",
)

GECERLI_ONCELIKLER = (
    "blocker",
    "onemli",
    "polish",
)

GECERLI_DURUMLAR = (
    "acik",
    "planlandi",
    "uretildi",
    "eklendi",
    "kabul",
)


def _simdi_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat()


def _kuyruk_yolu(film) -> Path:
    return Path(film) / KUYRUK_REL


def _kuyruk_oku(film) -> dict:
    veri = _ortak.json_oku(
        _kuyruk_yolu(film),
        {"schema_version": SCHEMA_VERSION, "pickups": []},
    )
    if not isinstance(veri, dict):
        veri = {"schema_version": SCHEMA_VERSION, "pickups": []}
    if not isinstance(veri.get("pickups"), list):
        veri["pickups"] = []
    veri.setdefault("schema_version", SCHEMA_VERSION)
    return veri


def _yeni_pickup_id(kaynak_shot: str, mevcutlar: list) -> str:
    """Kaynak plani ezmeden siradaki benzersiz <kaynak_shot>_pkNN kimligini uretir."""
    desen = re.compile(rf"^{re.escape(kaynak_shot)}_pk(\d+)$")
    en_buyuk = 0
    mevcut_idler = set()
    for oge in mevcutlar:
        if not isinstance(oge, dict):
            continue
        pid = str(oge.get("pickup_id") or "")
        mevcut_idler.add(pid)
        m = desen.match(pid)
        if m:
            en_buyuk = max(en_buyuk, int(m.group(1)))
    aday_no = en_buyuk + 1
    aday = f"{kaynak_shot}_pk{aday_no:02d}"
    while aday in mevcut_idler:
        aday_no += 1
        aday = f"{kaynak_shot}_pk{aday_no:02d}"
    return aday


def pickup_ekle(
    film,
    kaynak_shot: str,
    coverage_turu: str,
    gerekce: str,
    oncelik: str = "onemli",
    hedef_sure_s: float = 3.0,
) -> dict:
    """Kaynak plani degistirmeden yeni bir pickup kaydi olusturur ve kuyruga ekler."""
    kaynak = str(kaynak_shot or "").strip()
    if not kaynak:
        raise ValueError("kaynak_shot bos olamaz")
    if "/" in kaynak or "\\" in kaynak or ".." in kaynak:
        raise ValueError(f"gecersiz kaynak_shot: {kaynak!r}")

    tur = str(coverage_turu or "").strip()
    if tur not in GECERLI_COVERAGE_TURLERI:
        raise ValueError(
            f"gecersiz coverage_turu: {tur!r}; gecerli degerler: {', '.join(GECERLI_COVERAGE_TURLERI)}"
        )

    neden = str(gerekce or "").strip()
    if not neden:
        raise ValueError("gerekce bos olamaz")

    onc = str(oncelik or "").strip()
    if onc not in GECERLI_ONCELIKLER:
        raise ValueError(
            f"gecersiz oncelik: {onc!r}; gecerli degerler: {', '.join(GECERLI_ONCELIKLER)}"
        )

    try:
        sure = float(hedef_sure_s)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"hedef_sure_s sayisal olmalidir: {hedef_sure_s!r}") from exc
    if sure <= 0:
        raise ValueError(f"hedef_sure_s 0'dan buyuk olmalidir: {sure}")

    with _ortak.dosya_kilidi(_kuyruk_yolu(film)):
        veri = _kuyruk_oku(film)
        pid = _yeni_pickup_id(kaynak, veri["pickups"])
        zaman = _simdi_iso()
        kayit = {
            "pickup_id": pid,
            "kaynak_shot": kaynak,
            "coverage_turu": tur,
            "gerekce": neden,
            "oncelik": onc,
            "hedef_sure_s": sure,
            "durum": "acik",
            "olusturma_zamani": zaman,
            "guncelleme_zamani": zaman,
        }
        veri["pickups"].append(kayit)
        _ortak.json_yaz(_kuyruk_yolu(film), veri)
    return dict(kayit)


def pickup_listele(film, durum: str | None = None) -> list[dict]:
    """Pickup kuyrugundaki kayitlari listeler; durum verilirse ona gore filtreler."""
    if durum is not None:
        durum_temiz = str(durum).strip()
        if durum_temiz not in GECERLI_DURUMLAR:
            raise ValueError(
                f"gecersiz durum filtresi: {durum_temiz!r}; gecerli degerler: {', '.join(GECERLI_DURUMLAR)}"
            )
    else:
        durum_temiz = None

    veri = _kuyruk_oku(film)
    sonuc = []
    for oge in veri["pickups"]:
        if not isinstance(oge, dict):
            continue
        if durum_temiz is not None and oge.get("durum") != durum_temiz:
            continue
        sonuc.append(dict(oge))
    return sonuc


def pickup_durum_guncelle(film, pickup_id: str, yeni_durum: str) -> dict:
    """Belirtilen pickup kaydinin durumunu gunceller (acik|planlandi|uretildi|eklendi|kabul)."""
    pid = str(pickup_id or "").strip()
    if not pid:
        raise ValueError("pickup_id bos olamaz")

    durum_temiz = str(yeni_durum or "").strip()
    if durum_temiz not in GECERLI_DURUMLAR:
        raise ValueError(
            f"gecersiz yeni_durum: {durum_temiz!r}; gecerli degerler: {', '.join(GECERLI_DURUMLAR)}"
        )

    with _ortak.dosya_kilidi(_kuyruk_yolu(film)):
        veri = _kuyruk_oku(film)
        for oge in veri["pickups"]:
            if isinstance(oge, dict) and oge.get("pickup_id") == pid:
                oge["durum"] = durum_temiz
                oge["guncelleme_zamani"] = _simdi_iso()
                _ortak.json_yaz(_kuyruk_yolu(film), veri)
                return dict(oge)

    raise ValueError(f"pickup bulunamadi: {pid!r}")


def _parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="sinema.py pickup",
        description="Rough-Cut -> Pickup kuyrugu: kaynak plani ezmeden ek cekim yonetimi.",
    )
    alt = ap.add_subparsers(dest="komut", required=True)

    p_ekle = alt.add_parser("ekle", help="Yeni pickup kaydi ekle")
    p_ekle.add_argument("film", help="Film klasoru veya slug")
    p_ekle.add_argument("--kaynak", "--shot", dest="kaynak_shot", required=True, help="Kaynak plan kimligi (orn. s04)")
    p_ekle.add_argument(
        "--tur",
        dest="coverage_turu",
        required=True,
        choices=GECERLI_COVERAGE_TURLERI,
        help="Ek cekim turu",
    )
    p_ekle.add_argument("--gerekce", required=True, help="Pickup gereksinimi gerekcesi")
    p_ekle.add_argument(
        "--oncelik",
        default="onemli",
        choices=GECERLI_ONCELIKLER,
        help="Oncelik duzeyi (varsayilan: onemli)",
    )
    p_ekle.add_argument("--sure", dest="hedef_sure_s", type=float, default=3.0, help="Hedef sure (saniye)")
    p_ekle.add_argument("--json", action="store_true", help="JSON cikti")

    p_liste = alt.add_parser("liste", help="Pickup kuyrugunu listele")
    p_liste.add_argument("film", help="Film klasoru veya slug")
    p_liste.add_argument("--durum", default=None, choices=GECERLI_DURUMLAR, help="Duruma gore filtrele")
    p_liste.add_argument("--json", action="store_true", help="JSON cikti")

    p_durum = alt.add_parser("durum", help="Pickup durumunu guncelle")
    p_durum.add_argument("film", help="Film klasoru veya slug")
    p_durum.add_argument("pickup_id", help="Pickup kimligi (orn. s04_pk01)")
    p_durum.add_argument("yeni_durum", choices=GECERLI_DURUMLAR, help="Yeni durum")
    p_durum.add_argument("--json", action="store_true", help="JSON cikti")

    return ap


def k_pickup(args=None) -> None:
    """CLI handler: ekle, liste, durum."""
    if isinstance(args, argparse.Namespace):
        a = args
    else:
        a = _parser().parse_args(args)

    film = _ortak.film_yolu(a.film)

    try:
        if a.komut == "ekle":
            kayit = pickup_ekle(
                film,
                kaynak_shot=a.kaynak_shot,
                coverage_turu=a.coverage_turu,
                gerekce=a.gerekce,
                oncelik=a.oncelik,
                hedef_sure_s=a.hedef_sure_s,
            )
            if getattr(a, "json", False):
                print(json.dumps(kayit, ensure_ascii=False, indent=2))
            else:
                print(
                    f"[pickup] eklendi: {kayit['pickup_id']} "
                    f"({kayit['coverage_turu']}, {kayit['oncelik']}, {kayit['hedef_sure_s']}s) -> {kayit['durum']}"
                )
        elif a.komut == "liste":
            liste = pickup_listele(film, durum=a.durum)
            if getattr(a, "json", False):
                print(json.dumps({"film": str(film), "toplam": len(liste), "pickups": liste}, ensure_ascii=False, indent=2))
            else:
                if not liste:
                    print("[pickup] kuyruk bos.")
                else:
                    for oge in liste:
                        print(
                            f"- {oge['pickup_id']} [{oge['durum']}] ({oge['oncelik']} / {oge['coverage_turu']}, "
                            f"{oge['hedef_sure_s']}s) <- {oge['kaynak_shot']}: {oge['gerekce']}"
                        )
        elif a.komut == "durum":
            kayit = pickup_durum_guncelle(film, a.pickup_id, a.yeni_durum)
            if getattr(a, "json", False):
                print(json.dumps(kayit, ensure_ascii=False, indent=2))
            else:
                print(f"[pickup] guncellendi: {kayit['pickup_id']} -> {kayit['durum']}")
    except ValueError as exc:
        _ortak.hata(str(exc), 2)


if __name__ == "__main__":
    k_pickup()
