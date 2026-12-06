"""Editors for brief.md, aspect ratio, and continuity.json with server-field preservation."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from fastapi import HTTPException

from ..brief_draft import _ortak
from ..config import H3_FORBIDDEN_TERRITORIES
from ..guards import get_project_dir
from ..readers import (
    ASPECT_SPECS,
    _normalize_territory,
    _read_take_log_rows,
    film_uses_h3,
)
from ._io import atomic_write_json, atomic_write_text, atomic_write_text_unlocked

import _brief_temel  # skill module (sys.path set by brief_draft)  # isort: skip
import _karakter  # skill module  # isort: skip
import _karakter_sayfa  # skill module  # isort: skip

# Nesne alanlari formun degil kendi uclarinin (kritik isareti, kaynak, yapi karti; routes/cast_realism.py) ya da pilotun sahibidir.
# Formun yukleme anindaki eski kopyasi bunlari bilmez: korunmazsa her form kaydi (ornegin "referans uret") alanlari siler
# (Kalyon canli testi, 28.11).
ORTAK_SUNUCU_ALANLARI = (
    "ref",
    "stres",
    "ref_bayat",
    "ref_bayat_neden",
    "kaynak",
    "kontrol_gerekli",
    "glb",
    "kaynak_glb",
    "glb_turetildigi",
)
NESNE_SUNUCU_ALANLARI = (
    *ORTAK_SUNUCU_ALANLARI,
    "tur",
    "kritik",
    "kritik_kaynak",
    "kaynak_secili",
    "kaynak_secim",
    "kaynak_yok",
    "yapi_karti",
    "referans_yolu",
    "iskelet_param",
)
# Karakterde ORTAK_SUNUCU_ALANLARI her zaman diskten korunur; `tur` alani ise istemci gecerli bir tur
# (insan|hayvan|yaratik) gonderirse kabul edilir, bos/gecersiz/eksik (bayat form) gelirse diskteki korunur.
KARAKTER_SUNUCU_ALANLARI = ORTAK_SUNUCU_ALANLARI
# 3B paneli mekani bir hero nesneye baglar (routes/cast.py source-object); form bu bagi bilmez (B-01).
MEKAN_SUNUCU_ALANLARI = (*ORTAK_SUNUCU_ALANLARI, "kaynak_nesne", "bolge")
SAAT_SUNUCU_ALANLARI = ORTAK_SUNUCU_ALANLARI
# Pilot kisa tarifi zenginlestirince eski tarifi ve kunyesini yazar (oto._zenginlestir_kimlik); form bunlari bilmez.
# Tarif degismediyse korunur; yonetmen tarifi yeniden yazdiysa yedek ve "otomatik" kunyesi gecersizdir.
TARIF_YEDEK_ALANLARI = ("tarif_onceki", "tarif_kaynak")


# "- **Gosterim bolgesi (...):** (yer tutucu)" ya da bos deger: zorunlu alan denetimi (_kapi.brief_eksik_alanlar) bunu bos sayar.
_BOLGE_SATIRI = re.compile(r"^(?P<bas>[ \t]*-[ \t]*\**[ \t]*G[öo]sterim b[öo]lgesi[^:\n]*:\**)[ \t]*(?:\([^\n]*\))?[ \t]*$",
                           re.IGNORECASE | re.MULTILINE)


def bolge_satirini_doldur(brief_md: str, territory: list[str]) -> str:
    """Secilen bolge kodlarini brief'teki bos (ya da yer tutuculu) 'Gosterim bolgesi' satirina yazar; dolu satira dokunmaz."""
    if not territory:
        return brief_md
    return _BOLGE_SATIRI.sub(lambda m: f"{m.group('bas')} {', '.join(territory)}", brief_md, count=1)


def save_brief(
    slug: str,
    brief_md: str,
    territory: list[str],
    h3_lisans_kabul: bool,
    remotion_lisans_kabul: bool | None = None,
) -> dict[str, Any]:
    film_dir = get_project_dir(slug)
    clean_ter = [t for t in _normalize_territory(territory) if any(c.isalnum() for c in t)]   # "," gibi ayirac kod sayilmaz
    sl_path = film_dir / "03_previz" / "shotlist.json"
    sl: dict[str, Any] = {}
    if sl_path.exists():
        sl = json.loads(sl_path.read_text(encoding="utf-8"))
    else:
        sl = {"film": slug, "fps": 24, "aspect": "16:9", "shots": []}
    # Bos liste kayitli bolgeyi silemez (B-10); bolgesi hic yazilmamis filmde otomatik doldurma ve lisans kaydi bos gonderebilir.
    if not clean_ter and _normalize_territory(sl.get("territory")):
        raise HTTPException(status_code=422, detail="Gösterim bölgesi boş bırakılamaz; en az bir bölge kodu yaz (örnek: TR).")
    # H3 lisansi yalniz H3 ciktisini baglar: hic H3 plani olmayan (yalniz kod ile uretilen) film her bolgede gosterilebilir
    forbidden = sorted(set(clean_ter) & H3_FORBIDDEN_TERRITORIES)
    if forbidden and film_uses_h3(sl):
        raise HTTPException(
            status_code=400,
            detail=f"MiniMax H3 lisans kisiti: {', '.join(forbidden)} gosterim bolgesi olarak secilemez "
                   "(filmde H3 ile uretilecek plan var; yalniz kod ile uretilen filmde bu kisit yoktur).",
        )

    brief_path = film_dir / "00_brief" / "brief.md"
    atomic_write_text(brief_path, bolge_satirini_doldur(brief_md, clean_ter))
    sl["territory"] = clean_ter
    sl["h3_lisans_kabul"] = bool(h3_lisans_kabul)
    if remotion_lisans_kabul is not None:      # gonderilmezse (eski istemci, otomatik doldurma) yonetmenin beyani korunur
        sl["remotion_lisans_kabul"] = bool(remotion_lisans_kabul)
    atomic_write_json(sl_path, sl)
    # Tur=Sosyal medya: en-boy, Platform satiri ve sure otomatik (kare/take varsa dokunmaz, nedeni doner; kilitler yukarida birakildi)
    sosyal = _brief_temel.sosyal_uygula(film_dir)
    return {"ok": True, "territory": clean_ter, "h3_lisans_kabul": bool(h3_lisans_kabul),
            "remotion_lisans_kabul": sl.get("remotion_lisans_kabul") is True,
            **({"sosyal_uygulama": sosyal} if sosyal is not None else {})}


def save_aspect(slug: str, aspect: str) -> dict[str, Any]:
    """Changes the film's aspect ratio, only while no keyframe or take exists (resolutions would stop matching)."""
    if aspect not in ASPECT_SPECS:
        raise HTTPException(status_code=422, detail=f"Gecersiz en-boy orani: {aspect}")
    film_dir = get_project_dir(slug)
    keyframes_dir = film_dir / "03_previz" / "keyframes"
    has_keyframes = keyframes_dir.is_dir() and any(keyframes_dir.glob("*.png"))
    if has_keyframes or _read_take_log_rows(film_dir):
        raise HTTPException(
            status_code=409,
            detail="Bu filmde kare veya take var; en-boy orani degistirilemez. Yeni bir film acin.",
        )
    sl_path = film_dir / "03_previz" / "shotlist.json"
    sl: dict[str, Any] = {"film": slug, "fps": 24, "shots": []}
    if sl_path.exists():
        sl = json.loads(sl_path.read_text(encoding="utf-8"))
    atomic_write_json(sl_path, {**sl, "aspect": aspect})
    return {"ok": True, "aspect": aspect}


def _grup_alanlarini_koru(
    eski_grup: Any,
    yeni_grup: Any,
    alanlar: tuple[str, ...],
    *,
    karakter_turu_koru: bool = False,
) -> Any:
    """Var olan kayitta sunucu alanlari her zaman diskten gelir (form bunlari duzenlemez); formda silinen kaydin alanlari da gider.
    `karakter_turu_koru=True` iken gecerli istemci `tur` degeri kabul edilir; bos/gecersiz/eksik gelirse diskteki korunur."""
    if not isinstance(yeni_grup, dict):
        return yeni_grup
    eski_grup = eski_grup if isinstance(eski_grup, dict) else {}
    birlesik = {}
    for nid, ham_kayit in yeni_grup.items():
        eski = eski_grup.get(nid)
        gelen_tur = ham_kayit.get("tur") if isinstance(ham_kayit, dict) else None
        kayit = dict(ham_kayit) if isinstance(ham_kayit, dict) else ham_kayit
        if isinstance(eski, dict):
            kayit = {"description": kayit} if isinstance(kayit, str) else dict(kayit) if isinstance(kayit, dict) else kayit
            if isinstance(kayit, dict):   # sunucu alanlarinda DISK kazanir: formun sayfa yuklenirken okudugu eski deger mesru degildir
                kayit = {**{k: v for k, v in kayit.items() if k not in alanlar}, **{k: eski[k] for k in alanlar if k in eski}}
                # Bayat form, pilotun zenginlestirdigi tarifi eski kisa tarifle ezmesin
                if eski.get("tarif_onceki") and kayit.get("description") == eski.get("tarif_onceki") and eski.get("description"):
                    kayit["description"] = eski["description"]
                yedek = TARIF_YEDEK_ALANLARI if kayit.get("description") == eski.get("description") else ()
                kayit = {**{k: v for k, v in kayit.items() if k not in TARIF_YEDEK_ALANLARI}, **{k: eski[k] for k in yedek if k in eski}}
        if karakter_turu_koru and isinstance(kayit, dict):
            if gelen_tur in _karakter.TURLER:
                kayit["tur"] = gelen_tur
            else:
                kayit.pop("tur", None)
                if isinstance(eski, dict) and "tur" in eski:
                    kayit["tur"] = eski["tur"]
        birlesik[nid] = kayit
    return birlesik


def _sunucu_alanlarini_koru(onceki: dict[str, Any], yeni: dict[str, Any], *, preserve_refs: bool = True) -> dict[str, Any]:
    sonuc = dict(yeni)
    drop = () if preserve_refs else ("ref", "stres", "ref_bayat", "ref_bayat_neden")
    gruplar = (
        ("objects", tuple(a for a in NESNE_SUNUCU_ALANLARI if a not in drop), False),
        ("characters", tuple(a for a in KARAKTER_SUNUCU_ALANLARI if a not in drop), True),
        ("locations", tuple(a for a in MEKAN_SUNUCU_ALANLARI if a not in drop), False),
        ("time_of_day", tuple(a for a in SAAT_SUNUCU_ALANLARI if a not in drop), False),
    )
    for grup, alanlar, tur_koru in gruplar:
        if grup in yeni:
            sonuc[grup] = _grup_alanlarini_koru(
                onceki.get(grup), yeni[grup], alanlar, karakter_turu_koru=tur_koru,
            )
    return sonuc


def _apply_reference_updates(film_dir: Path, continuity: dict[str, Any], updates: list[dict[str, str]]) -> None:
    folders = {"characters": "karakter", "locations": "mekan", "objects": "nesne", "time_of_day": "isik"}
    for update in updates:
        group, card, path = update["group"], update["card"], update["path"]
        entries = continuity.get(group)
        folder = folders.get(group)
        if not folder or not re.fullmatch(r"[a-z0-9_]{1,40}", card) or not isinstance(entries, dict) or card not in entries:
            raise HTTPException(status_code=422, detail="Referansın ait olduğu kart bulunamadı.")
        root = film_dir / "01_bible" / "referans" / folder
        candidate = (film_dir / path).resolve()
        if (candidate.parent != root or not candidate.is_file() or not candidate.name.startswith(f"{card}__")
                or "__3d_kaynak" in candidate.name or candidate.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}
                or path != candidate.relative_to(film_dir).as_posix()):
            raise HTTPException(status_code=422, detail="Aday görsel bu karta ait değil.")
        if "__sayfa__" in candidate.name:   # karakter sayfasi: kimlik eslesmeli, 10 panel klasor icinde (Faz C)
            try:
                _karakter_sayfa.kilit_denetle(film_dir, group, card, candidate)
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=f"Karakter sayfası geçersiz: {exc}") from exc
        entry = {
            k: v
            for k, v in _ortak.sureklilik_sozluk(entries[card]).items()
            if k not in ("ref_bayat", "ref_bayat_neden")
        }
        entries[card] = {**entry, "ref": path, "kaynak": "yonetmen"}


def save_continuity(slug: str, continuity: dict[str, Any], *, preserve_refs: bool = True,
                    reference_updates: list[dict[str, str]] | None = None) -> dict[str, Any]:
    film_dir = get_project_dir(slug)
    cont_path = film_dir / "continuity.json"
    with _ortak.dosya_kilidi(cont_path):
        try:
            onceki = json.loads(cont_path.read_text(encoding="utf-8")) if cont_path.exists() else {}
        except ValueError:
            onceki = {}
        merged = _sunucu_alanlarini_koru(onceki if isinstance(onceki, dict) else {}, continuity, preserve_refs=preserve_refs)
        if reference_updates:
            _apply_reference_updates(film_dir.resolve(), merged, reference_updates)
        atomic_write_text_unlocked(cont_path, json.dumps(merged, ensure_ascii=False, indent=2) + "\n")
    return {"ok": True}


def unlock_continuity_ref(slug: str, group: str, ad: str) -> dict[str, Any]:
    """Ortak continuity.json kilidi altinda tek bir kartin ref/stres/bayat kilitlerini kaldirir."""
    film_dir = get_project_dir(slug)
    cont_path = film_dir / "continuity.json"
    with _ortak.dosya_kilidi(cont_path):
        try:
            cont = json.loads(cont_path.read_text(encoding="utf-8")) if cont_path.exists() else {}
        except ValueError:
            cont = {}
        if not isinstance(cont, dict):
            cont = {}
        grup = dict(cont.get(group) or {}) if isinstance(cont.get(group), dict) else {}
        e = grup.get(ad)
        if isinstance(e, dict) and any(k in e for k in ("ref", "stres", "ref_bayat", "ref_bayat_neden")):
            grup[ad] = {k: v for k, v in e.items() if k not in ("ref", "stres", "ref_bayat", "ref_bayat_neden")}
            guncel = {**cont, group: grup}
            atomic_write_text_unlocked(cont_path, json.dumps(guncel, ensure_ascii=False, indent=2) + "\n")
    return {"ref": None}
