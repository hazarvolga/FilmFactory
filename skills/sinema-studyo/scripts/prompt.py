#!/usr/bin/env python3
"""sinema-studyo H3 prompt zenginlestirme (yerel dil modeli, bolumlu Ingilizce prompt).

  sinema.py prompt zenginlestir <film> --plan ID | --hepsi [--bayat] [--yaz] [--yeniden] [--on-kontrol] [--json]
  sinema.py prompt durum <film> [--plan ID] [--json]
  sinema.py prompt kaydet <film> --plan ID --metin "..." [--json]      # yonetmenin elle duzenlemesi (kaynak: elle)

Varsayilan kuru calismadir: metni gosterir, yazmaz. `--yaz` plana `prompt_zengin` yazar (once v1 yedegi);
var olan kayit yalniz `--yeniden` ile ezilir. `--bayat` yalniz kaydi olmayan ya da bayat MODEL kaydi olan H3
planlarini secer (elle kayit atlanir); pilot `--hepsi --bayat --yaz --yeniden` kullanir. `prompt_override`
yonetmenindir, buraya hic yazilmaz. `--kayitli-yanit` yalniz test/karsilastirma icindir (model cagrilmaz).
Cikis: 0 tamam, 1 en az bir planda model/yazma hatasi, 2 girdi hatasi.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ortak  # noqa: E402
import _prompt_saglayici  # noqa: E402
import _prompt_zengin as pz  # noqa: E402

DAKIKA_PLAN = 1.0   # [denenmedi] Qwen3-Coder-30B-A3B ~2600 cikti belirteci + soguk yukleme payi, plan basina


SON_DENEME_SINIRI = 200      # duz ciktida bolum basina karakter


def _kayitli_gonder(yol: str | None):
    if not yol:
        return None
    icerik = Path(yol).read_text(encoding="utf-8")
    veri = json.loads(icerik)
    if isinstance(veri, dict) and "choices" in veri:
        return lambda _g: veri
    return lambda _g: {"choices": [{"message": {"content": json.dumps(veri, ensure_ascii=False)}, "finish_reason": "stop"}]}


def _zenginlestir_tek(film: Path, shot: dict[str, Any], a, gonder) -> dict[str, Any]:
    sid = shot["id"]
    if shot.get("prompt_zengin") and not a.yeniden and a.yaz:
        return {"plan": sid, "durum": "var", "yazildi": False, "tazelik": pz.tazelik(film, shot),
                "metin": shot["prompt_zengin"].get("metin", ""), "uyarilar": ["Zengin prompt zaten var; ezmek için --yeniden."]}
    try:
        kayit = pz.uret(film, sid, gonder=gonder, model="kayitli-yanit" if a.kayitli_yanit else None)
        if a.yaz:
            pz.kaydet(film, sid, kayit, yeniden=a.yeniden, var_olani_koru=True, elle_koru=bool(a.bayat))
    except pz.ElleKorunduHatasi as e:
        return {"plan": sid, "durum": "var", "yazildi": False, "tazelik": "taze", "uyarilar": [e.mesaj]}
    except pz.ZenginPromptHatasi as e:
        sonuc = {"plan": sid, "durum": "hata", "yazildi": False, "hata": e.mesaj, "kod": e.kod}
        son = getattr(e, "son_deneme", None)
        return {**sonuc, "son_deneme": son} if son else sonuc
    return {"plan": sid, "durum": "uretildi", "yazildi": bool(a.yaz), "metin": kayit["metin"], "model": kayit["model"],
            "uyarilar": kayit["uyarilar"], "karakter": len(kayit["metin"])}


def _on_kontrol_tek(film: Path, shot: dict[str, Any], a) -> dict[str, Any]:
    sid = shot["id"]
    if shot.get("prompt_zengin") and a.yaz and not a.yeniden:
        return {"plan": sid, "durum": "var", "tazelik": pz.tazelik(film, shot)}
    if not shot.get("action") and not shot.get("slices"):
        return {"plan": sid, "durum": "hata", "hata": "'action' ya da 'slices' boş; zenginleştirilecek plan metni yok."}
    try:
        pz.girdi_kur(film, shot)
    except pz.ZenginPromptHatasi as e:
        return {"plan": sid, "durum": "hata", "hata": e.mesaj}
    return {"plan": sid, "durum": "uretilecek", "tazelik": pz.tazelik(film, shot)}


def k_on_kontrol(a, film: Path, hedef: list[dict[str, Any]], atlanan: list[str]) -> int:
    """Modeli cagirmadan: hedef planlar, kimlik denetimi, model ve sure tahmini. Hicbir sey yazmaz."""
    planlar = [_on_kontrol_tek(film, s, a) for s in hedef]
    uretilecek = [p for p in planlar if p["durum"] == "uretilecek"]
    model, hazir = pz.model_durumu()
    mesaj = ""
    if not uretilecek:
        mesaj = ("Zengin prompt zaten var; ezmek için --yeniden." if any(p["durum"] == "var" for p in planlar)
                 else "Zenginleştirilecek plan yok.")
    uyari = _prompt_saglayici.eksik_uyarisi()
    veri = {"durum": "on-kontrol", "film": film.name, "model": model, "model_hazir": hazir,
            "saglayici": pz.saglayici_adi(), "planlar": planlar, "atlanan": atlanan,
            "tahmin_dk": round(DAKIKA_PLAN * len(uretilecek), 1), "mesaj": " ".join(x for x in (mesaj, uyari) if x)}
    print(json.dumps(veri, ensure_ascii=False, indent=1) if a.json else
          f"on kontrol: {len(uretilecek)} plan uretilecek, model {model} ({'hazir' if hazir else 'sunucuda yok'}) {mesaj}")
    return 0 if uretilecek else 2


def k_zenginlestir(a) -> int:
    film = _ortak.film_yolu(a.film)
    try:
        hedef, atlanan = pz.hedefler(film, plan=a.plan, hepsi=a.hepsi, bayat=a.bayat)
    except pz.ZenginPromptHatasi as e:
        return _hata(a, e)
    if a.on_kontrol:
        return k_on_kontrol(a, film, hedef, atlanan)
    gonder = _kayitli_gonder(a.kayitli_yanit)
    sonuc = [_zenginlestir_tek(film, s, a, gonder) for s in hedef]
    veri = {"film": film.name, "yaz": bool(a.yaz), "planlar": sonuc, "atlanan": atlanan}
    if a.json:
        print(json.dumps(veri, ensure_ascii=False, indent=1))
    else:
        for p in sonuc:
            print(f"== {p['plan']} [{p['durum']}{', yazildi' if p['yazildi'] else ''}]")
            print(p.get("metin") or p.get("hata", ""))
            for u in p.get("uyarilar") or []:
                print(f"  uyari: {u}")
            for k, v in (p.get("son_deneme") or {}).items():
                print(f"  son deneme {k}: {pz.kisalt(v, SON_DENEME_SINIRI)}")
        for u in atlanan:
            print(f"atlandi: {u}")
        if not a.yaz:
            print("(kuru calisma: yazmak icin --yaz)")
    if any(p["durum"] == "hata" for p in sonuc):
        return 2 if all(p.get("kod") == 2 for p in sonuc if p["durum"] == "hata") else 1
    return 0


def plan_durumu(film: Path, shot: dict[str, Any], cont: dict[str, Any]) -> dict[str, Any]:
    import cekim_kuyrugu
    kayit = shot.get("prompt_zengin") if isinstance(shot.get("prompt_zengin"), dict) else None
    taze = pz.tazelik(film, shot, cont)
    son_kaynak = "override" if shot.get("prompt_override") else ("zengin" if taze == "taze" else "kurucu")
    try:
        son, hata = cekim_kuyrugu.prompt_kur(shot, cont, film=film), None
    except SystemExit:
        son, hata = None, "Mevcut kurucu bu planda prompt kuramadı (kayıtsız kimlik ya da boş eylem)."
    return {"plan": shot["id"], "tazelik": taze, "kaynak": (kayit or {}).get("kaynak"), "kayit": kayit,
            "son_prompt": son, "son_kaynak": son_kaynak, "hata": hata}


def k_durum(a) -> int:
    film = _ortak.film_yolu(a.film)
    cont = _ortak.json_oku(film / "continuity.json", {}) or {}
    try:
        shots = [pz.plan_bul(film, a.plan)] if a.plan else [s for s in pz._shotlist(film).get("shots") or [] if pz.h3_plani_mi(s)]
    except pz.ZenginPromptHatasi as e:
        return _hata(a, e)
    planlar = [plan_durumu(film, s, cont) for s in shots]
    ozet = {d: sum(1 for p in planlar if p["tazelik"] == d) for d in ("yok", "taze", "bayat")}
    if a.json:
        print(json.dumps({"film": film.name, "ozet": ozet, "planlar": planlar}, ensure_ascii=False, indent=1))
    else:
        print(f"zengin prompt: {ozet['taze']} taze, {ozet['bayat']} bayat, {ozet['yok']} yok")
        for p in planlar:
            print(f"  {p['plan']}: {p['tazelik']} (cekime giden: {p['son_kaynak']})")
    return 0


def k_kaydet(a) -> int:
    film = _ortak.film_yolu(a.film)
    try:
        kayit = pz.elle_kaydet(film, a.plan, a.metin)
    except pz.ZenginPromptHatasi as e:
        return _hata(a, e)
    if a.json:
        print(json.dumps({"film": film.name, "plan": a.plan, "kayit": kayit}, ensure_ascii=False, indent=1))
    else:
        print(f"{a.plan}: elle duzenlenen zengin prompt kaydedildi ({len(kayit['metin'])} karakter)")
    return 0


def _hata(a, e: pz.ZenginPromptHatasi) -> int:
    if getattr(a, "json", False):
        print(json.dumps({"hata": e.mesaj, "kod": e.kod}, ensure_ascii=False))
    print("HATA: " + e.mesaj, file=sys.stderr)
    return 2 if e.kod in (2, 409, 422) else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="komut", required=True)
    z = alt.add_parser("zenginlestir")
    z.add_argument("film")
    secim = z.add_mutually_exclusive_group(required=True)
    secim.add_argument("--plan")
    secim.add_argument("--hepsi", action="store_true")
    z.add_argument("--bayat", action="store_true", help="yalniz kaydi olmayan ya da bayat model kaydi olan planlar")
    z.add_argument("--yaz", action="store_true")
    z.add_argument("--yeniden", action="store_true")
    z.add_argument("--json", action="store_true")
    z.add_argument("--on-kontrol", action="store_true", help="modeli cagirmadan hedef, kimlik ve sure denetimi (GUI ön kontrolü)")
    z.add_argument("--kayitli-yanit", help=argparse.SUPPRESS)
    d = alt.add_parser("durum")
    d.add_argument("film")
    d.add_argument("--plan")
    d.add_argument("--json", action="store_true")
    k = alt.add_parser("kaydet")
    k.add_argument("film")
    k.add_argument("--plan", required=True)
    k.add_argument("--metin", required=True)
    k.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    return {"zenginlestir": k_zenginlestir, "durum": k_durum, "kaydet": k_kaydet}[a.komut](a)


if __name__ == "__main__":
    sys.exit(main())
