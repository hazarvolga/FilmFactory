#!/usr/bin/env python3
"""Sureklilik kimlik tarifi duzeltme araci (SK-7a).

  sinema.py sureklilik duzelt <film> --id <kimlik> [--grup characters|locations|objects|time_of_day] [--onizle] [--aday-token <token>] [--if-match <imza>] [--json]

--onizle verildiginde continuity.json/shotlist.json/onaylar.json/yedeklere dokunmaz; adayi
`01_bible/.duzeltme_adaylari/` altinda saklayip 64-hex `aday_token` + `onceki_imza` dondurur.
Uygulamada `--aday-token` zorunludur, ikinci dil modeli cagrisi yapilmaz ve ortak continuity
kilidi altinda saklanan aday birebir diske yazilip tuketilir.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _bulut_kullanim  # noqa: E402
import _ortak  # noqa: E402
import _sureklilik  # noqa: E402


def k_duzelt(a: argparse.Namespace) -> None:
    film = _ortak.film_yolu(a.film)
    try:
        with _bulut_kullanim.film_baglami(film):
            sonuc = _sureklilik.kimlik_tarif_duzelt(
                film,
                a.id,
                grup=a.grup,
                onizle=bool(a.onizle),
                if_match=a.if_match,
                aday_token=a.aday_token,
            )
    except _sureklilik.OneriHatasi as exc:
        kod = 3 if exc.kod == 409 else (2 if exc.kod == 422 else 1)
        _ortak.hata(exc.mesaj, kod=kod)
    sonuc.pop("_llm_kullanildi", None)
    if a.json:
        print(json.dumps(sonuc, ensure_ascii=False, indent=2))
        return
    durum = "ONIZLEME" if sonuc["onizleme"] else ("UYGULANDI" if sonuc["yazildi"] else "DEGISIKLIK YOK")
    print(f"[{durum}] {sonuc['grup']}/{sonuc['kimlik']} (imza={sonuc['onceki_imza'][:12]})")
    if sonuc.get("aday_token"):
        print(f"  Aday token: {sonuc['aday_token']}")
    if sonuc["degisti"]:
        print(f"  Eski: {sonuc['eski']['description']}")
        print(f"  Yeni: {sonuc['yeni']['description']}")
    for d in sonuc.get("duzeltmeler") or []:
        print(f"  - {d}")
    if sonuc.get("elle_duzenle_mesaji"):
        print(f"  BILGI: {sonuc['elle_duzenle_mesaji']}")
    if sonuc.get("uyari"):
        print(f"  UYARI: {sonuc['uyari']}")
    if sonuc.get("yedek"):
        print(f"  Yedek: {sonuc['yedek']}")


def main() -> None:
    p = argparse.ArgumentParser(prog="sinema.py sureklilik", description="Sureklilik kimlik tarifi islemleri")
    alt = p.add_subparsers(dest="alt", required=True)
    d = alt.add_parser("duzelt", help="Mevcut bir continuity kimliginin tarifini duzelt veya onizle")
    d.add_argument("film", help="Film klasoru veya kisa adi")
    d.add_argument("--id", required=True, help="Duzeltilecek kimlik ID'si")
    d.add_argument("--grup", choices=list(_sureklilik.GRUPLAR), default=None, help="Sureklilik grubu (istege bagli)")
    d.add_argument("--onizle", action="store_true", help="Onizleme adayi olusturur; continuity/shotlist yazmaz")
    d.add_argument("--aday-token", dest="aday_token", default=None, help="Onizlemeden gelen aday_token (uygulama icin zorunlu)")
    d.add_argument("--if-match", dest="if_match", default=None, help="Onizlemeden gelen onceki_imza (sha256)")
    d.add_argument("--json", action="store_true", help="JSON cikti")
    d.set_defaults(fn=k_duzelt)
    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
