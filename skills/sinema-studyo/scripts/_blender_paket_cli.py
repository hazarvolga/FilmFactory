"""`blender_kopru.py` icin paket alt komutlari (yalniz argparse + yonlendirme; mantik `_blender_paket.py`).

  blender qa <film> (--plan ID | --mekan ID | --grup G --ad ID) [--profil render|game|print] [--gorsel] [--audit]
  blender atmosfer <film> (--plan ID | --mekan ID) --zaman Z [--bulut 0..1] [--gorus-m N] [--yon DERECE]
                   [--uzerine-yaz] [--renk-yazma]
  blender hava <film> --plan ID --tur yagmur|kar|toz|kul|kor [--siddet S] [--islaklik 0..1] [--birikinti 0..1]
               [--kar-kati 0..1] [--simsek N] [--max-parcacik N] [--tohum N] [--kaldir] [--girdi yol] [--uzerine-yaz]
  blender turntable <film> --grup karakter|nesne --ad ID [--motor workbench|eevee] [--boyut WxH] [--fon] [--onay]
Hepsinde: [--sadece-plan] (hic yazmaz, Blender surum kapisindan muaf) [--json].
"""
from __future__ import annotations

import argparse
from pathlib import Path

import _blender_atmosfer_renk as renk
import _blender_paket as bp
import _blender_paket_hedef as hd
import _blender_paket_kurallar as kur

KOMUTLAR = ("qa", "atmosfer", "hava", "turntable")


def _ortak(p: argparse.ArgumentParser) -> None:
    p.add_argument("--sadece-plan", action="store_true", help="hic yazmadan plan JSON'u (dry-run)")
    p.add_argument("--json", action="store_true")


def parser_ekle(alt) -> None:
    p = alt.add_parser("qa", help="varlik/sahne QA (qa_check, istege bagli scene_audit ve Workbench gorseli)")
    p.add_argument("film")
    p.add_argument("--plan")
    p.add_argument("--mekan")
    p.add_argument("--grup", choices=list(hd.KART_GRUPLARI))
    p.add_argument("--ad")
    p.add_argument("--profil", choices=list(kur.QA_PROFILLERI), default="render")
    p.add_argument("--gorsel", action="store_true", help="Workbench temas levhasi (GPU kilidi)")
    p.add_argument("--audit", action="store_true", help="scene_audit salt okuma denetimi")
    _ortak(p)
    p = alt.add_parser("atmosfer", help="gun saati/atmosfer (scene_mood, LOOK=0 kilitli) yeni .blend'e")
    p.add_argument("film")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--plan")
    g.add_argument("--mekan")
    p.add_argument("--zaman", required=True, choices=list(kur.ZAMANLAR))
    p.add_argument("--bulut", type=float, default=0.0)
    p.add_argument("--gorus-m", type=float, default=None, help="sis gorus mesafesi (m)")
    p.add_argument("--yon", type=float, default=None, help="gunes yonu (derece)")
    p.add_argument("--uzerine-yaz", action="store_true")
    p.add_argument("--renk-yazma", action="store_true", help="grade.json'a oneri yazma (yan dosya yine yazilir)")
    _ortak(p)
    p = alt.add_parser("hava", help="yagis, yuzey islakligi ve simsek yeni .blend'e")
    p.add_argument("film")
    p.add_argument("--plan", required=True)
    p.add_argument("--tur", choices=list(kur.HAVA_TURLERI))
    p.add_argument("--siddet", choices=list(kur.SIDDETLER), default="moderate")
    p.add_argument("--islaklik", type=float, default=0.0)
    p.add_argument("--birikinti", type=float, default=0.0)
    p.add_argument("--kar-kati", type=float, default=0.0)
    p.add_argument("--simsek", type=int, default=0)
    p.add_argument("--max-parcacik", type=int, default=hd.MAX_PARCACIK_VARSAYILAN)
    p.add_argument("--tohum", type=int, default=0)
    p.add_argument("--kaldir", action="store_true", help="yuzey hava katmanini geri al (<shot>.hava -> <shot>.havasiz)")
    p.add_argument("--girdi", default=None, help="film icinde .blend (varsayilan: atmosfer varsa o, yoksa plan sahnesi)")
    p.add_argument("--uzerine-yaz", action="store_true")
    _ortak(p)
    p = alt.add_parser("turntable", help="kadro karti icin 4 aci render (agir GPU isi, --onay)")
    p.add_argument("film")
    p.add_argument("--grup", required=True, choices=list(hd.TURNTABLE_GRUPLARI))
    p.add_argument("--ad", required=True)
    p.add_argument("--motor", choices=list(hd.MOTORLAR), default="workbench")
    p.add_argument("--boyut", default="768x768")
    p.add_argument("--fon", action="store_true", help="18% gri cyclorama fon")
    p.add_argument("--onay", action="store_true")
    _ortak(p)


def _secenekler(a: argparse.Namespace) -> dict:
    if a.komut == "qa":
        s = {"plan": a.plan, "mekan": a.mekan, "grup": a.grup, "ad": a.ad, "profil": a.profil, "gorsel": a.gorsel,
             "audit": a.audit}
    elif a.komut == "atmosfer":
        s = {"plan": a.plan, "mekan": a.mekan, "zaman": a.zaman, "bulut": a.bulut, "gorus_m": a.gorus_m, "yon": a.yon,
             "uzerine_yaz": a.uzerine_yaz, "renk_yaz": not a.renk_yazma}
    elif a.komut == "hava":
        if not a.kaldir and not a.tur:
            raise ValueError("--tur gerekli (yagmur, kar, toz, kul, kor) ya da --kaldir verin.")
        s = {"plan": a.plan, "tur": a.tur, "siddet": a.siddet, "islaklik": a.islaklik, "birikinti": a.birikinti,
             "kar_kati": a.kar_kati, "simsek": a.simsek, "max_parcacik": a.max_parcacik, "tohum": a.tohum,
             "kaldir": a.kaldir, "girdi": a.girdi, "uzerine_yaz": a.uzerine_yaz}
    else:
        s = {"grup": a.grup, "ad": a.ad, "motor": a.motor, "boyut": a.boyut, "fon": a.fon, "onay": a.onay}
    return {k: v for k, v in s.items() if v is not None}


def calistir_islem(film: Path, islem: str, secenek: dict, sadece_plan: bool = False) -> dict:
    plan = bp.plan_kur(film, islem, sadece_plan=sadece_plan, **secenek)
    if islem == "atmosfer" and sadece_plan:
        plan["renk"] = renk.oneri_onizle(film, secenek.get("plan"), plan["zaman"], plan["bulut"], plan["renk_yaz"])
    if sadece_plan:
        return plan
    sonuc = bp.calistir_plan(plan)
    if islem == "atmosfer":
        sonuc = {**sonuc, "renk_onerisi": renk.oneri_isle(film, secenek.get("plan"), plan["zaman"], plan["bulut"],
                                                          yaz=plan["renk_yaz"], mekan=secenek.get("mekan"))}
    return sonuc


def yonlendir(a: argparse.Namespace, film: Path) -> dict:
    return calistir_islem(film, a.komut, _secenekler(a), sadece_plan=a.sadece_plan)
