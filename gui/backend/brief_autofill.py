"""Pilot Durak 1 baslarken bos brief'i filmin anlatimindan doldurur ("Brief'i doldur" + kaydet'in sunucu tarafi).

Yalniz BOS satirlar doldurulur (yonetmenin yazdigi ezilmez); gosterim bolgesi ve H3 lisansi hukuki karardir, asla doldurulmaz.
Dil modeli kapaliysa sessizce atlanir: pilot eski, acik hata mesajiyla durur.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from fastapi import HTTPException

from .brief_draft import draft_brief
from .editors import save_brief
from .guards import get_project_dir

import _ortak  # skill module (on sys.path via brief_draft)  # isort: skip

SATIR = re.compile(r"^(- \*{0,2}[^:]+?:\*{0,2}\s*)(.*)$")
ALANLAR = ("amac", "izleyici", "sure", "platform", "ton", "yasaklar", "ses", "muzik", "teslim", "gpu")
_ASCII = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")


def _alan(satir: str) -> str | None:
    etiket = satir[2:].split(":", 1)[0].replace("*", "").lower().translate(_ASCII).split("(")[0].strip()
    return next((a for a in ALANLAR if etiket.startswith(a)), None)


def _bos(deger: str) -> bool:
    d = deger.strip()
    return d == "" or d.endswith(":") or (d.startswith("(") and d.endswith(")"))       # sablon ipucu da bos sayilir


def doldur(brief_md: str, taslak: dict[str, str]) -> tuple[str, list[str]]:
    """Bos satirlara taslak degerlerini yazar: (yeni metin, doldurulan alanlar)."""
    doldurulan, cikti = [], []
    for satir in brief_md.splitlines():
        m = SATIR.match(satir)
        alan = _alan(satir) if m else None
        if m and alan and _bos(m.group(2)) and (taslak.get(alan) or "").strip() and alan not in doldurulan:
            satir = m.group(1).rstrip() + " " + taslak[alan].strip()
            doldurulan.append(alan)
        cikti.append(satir)
    return "\n".join(cikti) + ("\n" if brief_md.endswith("\n") else ""), doldurulan


def autofill(slug: str) -> list[str]:
    """Brief yetersizse ve anlatim varsa doldurur; doldurulan alanlari doner (yapilmadiysa bos liste)."""
    film = get_project_dir(slug)
    brief = film / "00_brief" / "brief.md"
    anlatim = film / "00_brief" / "anlatim.md"
    if not brief.exists() or not anlatim.exists() or _ortak.brief_dolu_satir(brief) >= _ortak.BRIEF_MIN_ALAN:
        return []
    metin = anlatim.read_text(encoding="utf-8").strip()
    if not metin:
        return []
    try:
        taslak = draft_brief(metin)
    except HTTPException:
        return []
    yeni, doldurulan = doldur(brief.read_text(encoding="utf-8"), taslak)
    if not doldurulan:
        return []
    sl_yol = Path(film) / "03_previz" / "shotlist.json"
    sl = json.loads(sl_yol.read_text(encoding="utf-8")) if sl_yol.exists() else {}
    save_brief(slug, yeni, sl.get("territory") or [], bool(sl.get("h3_lisans_kabul")))
    return doldurulan
