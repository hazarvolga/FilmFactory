"""Blender paketi: yol siniri, hedef cozumu ve secenek dogrulamasi (dosya yazmaz).

Tum girdi/cikti yollari film klasoru altinda kalir (`Path.resolve()` + `is_relative_to`): `..`, mutlak dis yol ve
disari cikan sembolik bag reddedilir. Kimlikler (plan, mekan, kart adi) tek yol parcasidir.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

import _blender_paket_kurallar as kur

KIMLIK_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,95}$")
# Plan kimligi GUI SHOT_ID_RE ile ayni: nokta yok (`foo.atmosfer` baska planin turev ciktisi olamaz).
PLAN_KIMLIK_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
BOYUT_RE = re.compile(r"^([0-9]{2,4})x([0-9]{2,4})$")
KART_GRUPLARI = {"nesne": ("objects", "nesne"), "karakter": ("characters", "karakter"), "mekan": ("locations", "mekan")}
TURNTABLE_GRUPLARI = ("karakter", "nesne")
MOTORLAR = ("workbench", "eevee")
MAX_PARCACIK_VARSAYILAN = 150000
MAX_PARCACIK_UST = 400000
TOHUM_UST = 2**31 - 1
PLAN_BLEND = "03_previz/blender"
MEKAN_BLEND = "01_bible/referans/mekan"


def film_ici(film: Path | str, yol: Path | str) -> Path:
    """Yolu film klasoru icinde cozer; disari cikan her yol ValueError."""
    kok = Path(film).resolve()
    p = Path(yol)
    gercek = (p if p.is_absolute() else kok / p).resolve()
    if not gercek.is_relative_to(kok):
        raise ValueError(f"Yol film klasoru disina cikamaz: {yol}")
    return gercek


def goreli(film: Path, yol: Path | None) -> str | None:
    return None if yol is None else Path(yol).relative_to(Path(film).resolve()).as_posix()


def kimlik(deger: Any, ad: str) -> str:
    metin = str(deger or "").strip()
    if not KIMLIK_RE.fullmatch(metin) or ".." in metin:
        raise ValueError(f"Gecersiz {ad}: {deger!r}")
    return metin


def plan_kimlik(deger: Any) -> str:
    metin = str(deger or "").strip()
    if not PLAN_KIMLIK_RE.fullmatch(metin):
        raise ValueError(f"Gecersiz plan kimligi: {deger!r} (harf, rakam, _ ve -; nokta yok)")
    return metin


def cikti_yolu(film: Path | str, rel: str) -> Path:
    """Yazilacak cikti yolu: film icinde ve sembolik bag degil (bag baska bir kaynagi ezdirebilir)."""
    if (Path(film).resolve() / rel).is_symlink():
        raise ValueError(f"Cikti yolu sembolik bag olamaz: {rel}")
    return film_ici(film, rel)


def oran(deger: Any, ad: str, alt: float = 0.0, ust: float = 1.0) -> float:
    if isinstance(deger, bool) or not isinstance(deger, (int, float)) or not math.isfinite(float(deger)):
        raise ValueError(f"{ad} sayi olmali.")
    if not alt <= float(deger) <= ust:
        raise ValueError(f"{ad} {alt:g} ile {ust:g} arasinda olmali (verilen {deger}).")
    return float(deger)


def tamsayi(deger: Any, ad: str, alt: int, ust: int) -> int:
    if isinstance(deger, bool) or not isinstance(deger, int) or not alt <= deger <= ust:
        raise ValueError(f"{ad} {alt} ile {ust} arasinda tam sayi olmali (verilen {deger!r}).")
    return deger


def secim(deger: Any, ad: str, secenekler) -> str:
    if deger not in secenekler:
        raise ValueError(f"Gecersiz {ad}: {deger!r} (beklenen: {', '.join(secenekler)})")
    return deger


def boyut(deger: Any) -> tuple[int, int]:
    m = BOYUT_RE.fullmatch(str(deger or "").strip().lower())
    if not m or not all(64 <= int(v) <= 4096 for v in m.groups()):
        raise ValueError(f"Gecersiz boyut: {deger!r} (beklenen WxH, 64..4096, orn. 768x768)")
    return int(m.group(1)), int(m.group(2))


def _shotlist(film: Path) -> list[dict]:
    try:
        veri = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    shots = veri.get("shots") if isinstance(veri, dict) else None
    return [s for s in shots or [] if isinstance(s, dict)]


def sahne_no(film: Path, shot_id: str) -> str | None:
    """Planin shotlist sahne numarasi (metin) ya da None."""
    for s in _shotlist(film):
        if s.get("id") == shot_id and s.get("scene") is not None and re.fullmatch(r"[0-9]{1,4}", str(s["scene"])):
            return str(s["scene"])
    return None


def _var_olan(yol: Path, ne: str) -> Path:
    if not yol.is_file():
        raise ValueError(f"{ne} bulunamadi: {yol.name}. Once ilgili Blender sahnesini kurun.")
    return yol


def plan_blend(film: Path, shot_id: str, ek: str = "", cikti: bool = False) -> Path:
    sid = plan_kimlik(shot_id)
    return (cikti_yolu if cikti else film_ici)(film, f"{PLAN_BLEND}/{sid}{ek}.blend")


def mekan_blend(film: Path, mekan: str, ek: str = "", cikti: bool = False) -> Path:
    mid = kimlik(mekan, "mekan kimligi")
    return (cikti_yolu if cikti else film_ici)(film, f"{MEKAN_BLEND}/{mid}{ek}.blend")


def kart(film: Path, grup: str, ad: str) -> tuple[str, Path]:
    """(referans klasoru, kartin .glb yolu). Kart ya da .glb yoksa ValueError."""
    secim(grup, "grup", tuple(KART_GRUPLARI))
    ad = kimlik(ad, "kart adi")
    cont_grup, klasor = KART_GRUPLARI[grup]
    try:
        cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cont = {}
    kayit = ((cont.get(cont_grup) if isinstance(cont, dict) else None) or {}).get(ad)
    if kayit is None:
        raise ValueError(f"Kart bulunamadi: {cont_grup}.{ad}")
    rel = kayit.get("glb") if isinstance(kayit, dict) else None
    if not rel:
        raise ValueError(f"{ad} kartinin .glb dosyasi yok: once 3B model ekleyin.")
    return klasor, _var_olan(film_ici(film, rel), f"{ad} kartinin .glb dosyasi")


def qa_hedefi(film: Path, plan=None, mekan=None, grup=None, ad=None) -> tuple[str, Path, str]:
    """(etiket, girdi, girdi_tur). Tam bir hedef: --plan, --mekan ya da --grup + --ad."""
    secili = [bool(plan), bool(mekan), bool(grup or ad)]
    if sum(secili) != 1:
        raise ValueError("QA icin tam bir hedef verin: --plan, --mekan ya da --grup ile --ad.")
    if plan:
        return plan_kimlik(plan), _var_olan(plan_blend(film, plan), "Plan sahnesi"), "blend"
    if mekan:
        return f"mekan_{kimlik(mekan, 'mekan kimligi')}", _var_olan(mekan_blend(film, mekan), "Mekan seti"), "blend"
    if not (grup and ad):
        raise ValueError("--grup ile --ad birlikte verilmeli.")
    klasor, glb = kart(film, grup, ad)
    return f"{klasor}_{ad}", glb, "glb"


def atmosfer_hedefi(film: Path, plan=None, mekan=None) -> tuple[str, Path, Path, str | None]:
    """(etiket, girdi, cikti, sahne_no). Mekan hedefinde sahne yok (grade.json'a yazilmaz)."""
    if bool(plan) == bool(mekan):
        raise ValueError("Atmosfer icin --plan ya da --mekan (yalniz biri) verin.")
    if plan:
        sid = plan_kimlik(plan)
        return (sid, _var_olan(plan_blend(film, sid), "Plan sahnesi"), plan_blend(film, sid, ".atmosfer", cikti=True),
                sahne_no(film, sid))
    mid = kimlik(mekan, "mekan kimligi")
    return f"mekan_{mid}", _var_olan(mekan_blend(film, mid), "Mekan seti"), mekan_blend(film, mid, ".atmosfer", cikti=True), None


def hava_girdisi(film: Path, plan: str, girdi=None, kaldir: bool = False) -> tuple[Path, Path]:
    """(girdi, cikti). Varsayilan girdi: <shot>.atmosfer.blend varsa o, yoksa <shot>.blend.
    --kaldir varsayilani <shot>.hava.blend -> <shot>.havasiz.blend (kaynak yine ezilmez)."""
    sid = plan_kimlik(plan)
    cikti = plan_blend(film, sid, ".havasiz" if kaldir else ".hava", cikti=True)
    if girdi:
        yol = film_ici(film, girdi)
        if yol.suffix != ".blend":
            raise ValueError("Hava girdisi .blend olmali.")
    elif kaldir:
        yol = plan_blend(film, sid, ".hava")
    else:
        atm = plan_blend(film, sid, ".atmosfer")
        yol = atm if atm.is_file() else plan_blend(film, sid)
    if yol == cikti:
        raise ValueError(f"Cikti .blend girdi ile ayni olamaz: {cikti.name}")
    return _var_olan(yol, "Hava girdisi"), cikti


def turntable_hedefi(film: Path, grup: str, ad: str) -> tuple[str, Path, Path, Path]:
    """(etiket, glb, cikti .blend, PNG klasoru) kartin `_blender_cikis/turntable/` altinda."""
    secim(grup, "grup", TURNTABLE_GRUPLARI)
    klasor, glb = kart(film, grup, ad)
    rel = f"01_bible/referans/{klasor}/_blender_cikis/turntable"
    return f"{klasor}_{ad}", glb, cikti_yolu(film, f"{rel}/{ad}.turntable.blend"), cikti_yolu(film, f"{rel}/{ad}")


def kur_secenekleri_kontrol(secenek: dict, izinli: set[str]) -> None:
    kilitli = sorted(set(secenek) & set(kur.KILITLI_KW["scene_mood"]))
    if kilitli:
        raise ValueError(f"LOOK=0: {kilitli} kilitli; disaridan verilemez.")
    fazla = sorted(set(secenek) - izinli)
    if fazla:
        raise ValueError(f"bilinmeyen secenek: {fazla}")
