#!/usr/bin/env python3
"""sinema-studyo ayar: kurulu modelleri listele ve rol bazinda sec (GUI 'Modeller' karti ile ayni kod).

  ayar.py modeller [--json]                                  roller, kurulu secenekler, mevcut secim, bos bellek
  ayar.py modeller --sec metin=<model-id> --sec gorsel=<id>   secimi config.json'a yazar (yedek: config.json.bak)

Roller: metin, hikaye, prompt, kod, gorsel, duzenleme, video, muzik, sfx, konusma, transkripsiyon. Yalniz taranan kurulu secenekler yazilir.
Secim yapilmayan rolde ilk hazir model kullanilir (bugunku davranis).
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _modeller  # noqa: E402
import _ortak  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="komut", required=True)
    p = alt.add_parser("modeller")
    p.add_argument("--sec", action="append", default=[], metavar="ROL=DEGER")
    p.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.sec:
            secimler = dict(x.split("=", 1) for x in a.sec if "=" in x)
            if len(secimler) != len(a.sec):
                _ortak.hata("--sec ROL=DEGER biciminde olmali", 2)
            veri = _modeller.kaydet(secimler)
        else:
            veri = _modeller.scan()
    except _modeller.ModelHatasi as e:
        _ortak.hata(str(e), 2)
    if a.json:
        print(json.dumps(veri, ensure_ascii=False))
        return
    for r in veri["roles"]:
        secenekler = ", ".join(o["id"].split("/")[-1] for o in r["options"]) or "(kurulu secenek yok)"
        print(f"{r['title']}: {r['current'] or '(otomatik)'}  | {secenekler}")
    print(f"bos bellek: {veri['free_gb']} GB | MLX-Serve: {'acik' if veri['server_online'] else 'kapali'}")


if __name__ == "__main__":
    main()
