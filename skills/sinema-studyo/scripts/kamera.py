#!/usr/bin/env python3
"""sinema-studyo kamera: kamera hareketi katalogu (92 hareket, 8 kategori). Salt okunur, dosya yazmaz.

  kamera.py liste [--kategori <kimlik>] [--json]   kategorilere gore hareketler
  kamera.py ara <metin> [--kategori <kimlik>] [--json]   Turkce ya da Ingilizce ad, kok, kullanim
  kamera.py goster <id> [--json]                    tek hareket: istem, ne zaman, tuzak, H3 uyumu

Istem satiri planin `move` alanina yazilacak kisa Ingilizce ifadedir; tek planda tek kamera hareketi kurali
gecerlidir. H3 uyumu: guclu / riskli / denenmedi (yalniz kanitli olan isaretlidir).
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _kamera  # noqa: E402
import _ortak  # noqa: E402


def _kategori_denetle(kategori: str) -> None:
    if kategori and kategori not in _kamera.kategoriler():
        _ortak.hata(f"kategori yok: {kategori!r}. Secenekler: {', '.join(_kamera.kategoriler())}", 2)


def _satir(h: dict) -> str:
    return f"  {h['id']:<32} {h['ad_tr']}  [{h['h3_uyum']}]\n      {h['istem']}"


def _liste_bas(hareketler: list) -> None:
    for kimlik, baslik in _kamera.kategoriler().items():
        grup = [h for h in hareketler if h["kategori"] == kimlik]
        if grup:
            print(f"{baslik} ({kimlik}, {len(grup)})")
            print("\n".join(_satir(h) for h in grup))
    print(f"toplam: {len(hareketler)} hareket")


def _goster_bas(h: dict) -> None:
    print(f"{h['ad_tr']} ({h['ad_en']})  id: {h['id']}")
    print(f"kategori : {_kamera.kategoriler()[h['kategori']]}")
    print(f"istem    : {h['istem']}")
    print(f"ne zaman : {h['ne_zaman']}")
    print(f"tuzak    : {h['tuzak']}")
    print(f"H3 uyumu : {h['h3_uyum']}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="komut", required=True)
    p = alt.add_parser("liste")
    p.add_argument("--kategori", default="")
    p.add_argument("--json", action="store_true")
    p = alt.add_parser("ara")
    p.add_argument("metin")
    p.add_argument("--kategori", default="")
    p.add_argument("--json", action="store_true")
    p = alt.add_parser("goster")
    p.add_argument("id")
    p.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)

    if a.komut == "goster":
        h = _kamera.bul(a.id)
        if h is None:
            yakin = ", ".join(x["id"] for x in _kamera.ara(a.id.replace("-", " "))[:5])
            _ortak.hata(f"hareket yok: {a.id!r}" + (f". Yakin olanlar: {yakin}" if yakin else ""), 2)
        if a.json:
            print(json.dumps(h, ensure_ascii=False))
        else:
            _goster_bas(h)
        return

    _kategori_denetle(a.kategori)
    sonuc = _kamera.ara(a.metin if a.komut == "ara" else "", a.kategori)
    if a.json:
        print(json.dumps(sonuc, ensure_ascii=False))
    elif sonuc:
        _liste_bas(sonuc)
    else:
        print("eslesen hareket yok")


if __name__ == "__main__":
    main()
