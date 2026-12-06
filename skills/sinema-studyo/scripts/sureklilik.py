#!/usr/bin/env python3
"""Sureklilik kimlik tarifi duzeltme araci (SK-7a).

  sinema.py sureklilik duzelt <film> --id <kimlik> [--grup characters|locations|objects|time_of_day] [--onizle] [--if-match <imza>] [--json]

--onizle verildiginde salt-okunur calisir; hicbir dosya yazmaz ve onceki_imza (sha256) ile
etkilenen kilit/kare ozetini dondurur. Uygulamada ortak continuity kilidi altinda yedek alarak
yalniz tarif alanlarini gunceller ve kilitli kimlik/kareleri bayat isaretler.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ortak  # noqa: E402
import _sureklilik  # noqa: E402


def k_duzelt(a: argparse.Namespace) -> None:
    film = _ortak.film_yolu(a.film)
    try:
        sonuc = _sureklilik.kimlik_tarif_duzelt(
            film,
            a.id,
            grup=a.grup,
            onizle=bool(a.onizle),
            if_match=a.if_match,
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
    if sonuc["degisti"]:
        print(f"  Eski: {sonuc['eski']['description']}")
        print(f"  Yeni: {sonuc['yeni']['description']}")
    for d in sonuc.get("duzeltmeler") or []:
        print(f"  - {d}")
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
    d.add_argument("--onizle", action="store_true", help="Salt-okunur onizleme; diske yazmaz")
    d.add_argument("--if-match", dest="if_match", default=None, help="Onizlemeden gelen onceki_imza (sha256)")
    d.add_argument("--json", action="store_true", help="JSON cikti")
    d.set_defaults(fn=k_duzelt)
    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
