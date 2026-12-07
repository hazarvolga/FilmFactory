"""Editors for shotlist.json: shot metadata, keyframes, gates, ordering, chaining, and continuity links."""

from __future__ import annotations

import datetime as dt
import json
import shutil
from pathlib import Path
from typing import Any

import _kapi
import _senaryo
from fastapi import HTTPException

from ..brief_draft import _yorumcu  # noqa: F401  (puts the skill scripts on sys.path)
from ..config import H3_FORBIDDEN_TERRITORIES
from ..guards import get_project_dir, resolve_project_path
from ..kod_sablon import nesne_ayarlari_dogrula, sablon_bilgisi
from ..readers import _normalize_territory
from ._io import atomic_write_json
from .kuyruk import KUYRUK_ALANLARI, kuyruk_alanlarini_uygula, kuyruk_bilgisi

# Otomatik denetimin plana yazdigi izler (skill `_kapi` ile tek liste): yeni kare secilince birlikte silinir.
KARE_DENETIM_IZLERI: tuple[str, ...] = tuple(_kapi.KARE_DENETIM_IZLERI)

# ---------------------------------------------------------------- plan sirasi (surukle-birak)
ORDER_BACKUP_GLOB = "shotlist.json.bak-*"
ORDER_BACKUP_KEEP = 10
ORDER_MARKER = ".gui_sira_degisti"

VALID_ENGINES = ("h3", "kod", "blender")
VALID_KOD_SABLONLAR = ("pafta", "baslik", "veri", "jenerik", "mimari", "sahne3d")
VALID_KOD_MOTORLARI = ("cinecode", "hyperframes", "remotion")   # skill _kod_motor.KOD_MOTORLARI ile ayni (test)
SAHNE3D_SECIM = {
    "kamera": ("orbit", "dolly", "crane", "push_in", "low_angle"),
    "ortam": ("gece_sis", "studyo_karanlik", "altin_saat", "gun_isigi"),
    "anim_klip": ("auto", "walk", "run", "idle"),
    "kadraj": ("standart", "yuksek_yapi"),
    "ortam_son": ("gece_sis", "studyo_karanlik", "altin_saat", "gun_isigi"),
}
SAHNE3D_ANIM_BASLANGIC_MAKS_S = 3600.0  # skills/sinema-studyo/scripts/_kod_sahne3d.py ile ayni sinir

# Plan yazi bindirmesi (kinetik tipografi): skills/sinema-studyo/scripts/kod.py `yazi_coz` ile ayni alanlar
YAZI_KONUMLAR = ("sol", "sag")
YAZI_BASLIK_MAKS, YAZI_ALT_MAKS = 80, 140
UZUN_TIRE = "\u2014"
PLAN_SURE_MIN_S, PLAN_SURE_MAKS_S = 0.5, 120.0

# kod 'mimari' (three.js) plan parametreleri: skills/sinema-studyo/scripts/_kod_mimari.py ile ayni sinirlar
MIMARI_SAYI = {
    "kat": (3, 120, int),
    "kat_yuksekligi": (2.8, 6.0, float),
    "genislik": (8.0, 120.0, float),
    "derinlik": (8.0, 120.0, float),
    "modul": (0.8, 6.0, float),
}
MIMARI_SECIM = {"plan": ("kare", "dikdortgen", "L"), "hareket": ("crane", "orbit", "dolly", "sabit")}


def update_shot_gate(
    slug: str,
    shot_id: str,
    gates: dict[str, bool] | None = None,
    keyframe_rel_path: str | None = None,
    keep_review: bool = False,
) -> dict[str, Any]:
    """Goz kapilarini ve/veya planin ilk karesini yazar. Yeni kare secimi denetim izlerini
    (`KARE_DENETIM_IZLERI`: kontrol, denetim, kisi) kaldirir; `keep_review` (bolgesel duzeltme) ise kare yeniden denetlenene kadar korur."""
    film_dir = get_project_dir(slug)
    if gates is not None:
        gate_path = film_dir / "03_previz" / ".gui_gates.json"
        store: dict[str, Any] = {}
        if gate_path.exists():
            try:
                store = json.loads(gate_path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                store = {}
        cur = store.get(shot_id, {})
        for key in ("bakis_yonu", "anatomi", "fizik"):
            if key in gates:
                cur[key] = bool(gates[key])
        store[shot_id] = cur
        atomic_write_json(gate_path, store)

    if keyframe_rel_path is not None:
        resolve_project_path(slug, keyframe_rel_path, must_exist=True)
        sl_path = film_dir / "03_previz" / "shotlist.json"
        if not sl_path.exists():
            raise HTTPException(status_code=404, detail="shotlist.json bulunamadi.")
        sl = json.loads(sl_path.read_text(encoding="utf-8"))
        matched = False
        for s in sl.get("shots", []):
            if s.get("id") == shot_id:
                s["keyframe"] = keyframe_rel_path
                s["keyframe_kaynak"] = "yonetmen"
                if not keep_review:
                    for alan in KARE_DENETIM_IZLERI:
                        s.pop(alan, None)
                matched = True
                break
        if not matched:
            raise HTTPException(status_code=404, detail=f"Plan bulunamadi: {shot_id}")
        atomic_write_json(sl_path, sl)

    return {"ok": True, "shot_id": shot_id}


def archive_keyframe_version(slug: str, source_rel_path: str) -> str:
    """Copies current keyframe into 03_previz/keyframes/_eski_vN/ before regional edit."""
    film_dir = get_project_dir(slug)
    src = resolve_project_path(slug, source_rel_path, must_exist=True)
    kf_root = film_dir / "03_previz" / "keyframes"
    idx = 1
    while (kf_root / f"_eski_v{idx}").exists() and (kf_root / f"_eski_v{idx}" / src.name).exists():
        idx += 1
    dest_dir = kf_root / f"_eski_v{idx}"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / src.name
    shutil.copy2(src, dest)
    return str(dest.relative_to(film_dir))


def set_end_keyframe(slug: str, shot_id: str, rel_path: str) -> None:
    """Writes the chosen end frame of a two-frame shot into shotlist.json (`end_keyframe`)."""
    resolve_project_path(slug, rel_path, must_exist=True)
    sl_path = get_project_dir(slug) / "03_previz" / "shotlist.json"
    if not sl_path.exists():
        raise HTTPException(status_code=404, detail="shotlist.json bulunamadi.")
    sl = json.loads(sl_path.read_text(encoding="utf-8"))
    if not any(s.get("id") == shot_id for s in sl.get("shots", [])):
        raise HTTPException(status_code=404, detail=f"Plan bulunamadi: {shot_id}")
    sl["shots"] = [{**s, "end_keyframe": rel_path} if s.get("id") == shot_id else s for s in sl["shots"]]
    atomic_write_json(sl_path, sl)


def _order_backups(previz: Path) -> list[Path]:
    return sorted(previz.glob(ORDER_BACKUP_GLOB))


def reorder_shots(slug: str, order: list[str]) -> None:
    """Rewrites only the order of shotlist.json `shots`; ids and every field stay. Backs up first."""
    previz = get_project_dir(slug) / "03_previz"
    sl_path = previz / "shotlist.json"
    if not sl_path.exists():
        raise HTTPException(status_code=404, detail="shotlist.json bulunamadi.")
    sl = json.loads(sl_path.read_text(encoding="utf-8"))
    shots = sl.get("shots", [])
    current = [s.get("id") for s in shots]
    if len(order) != len(set(order)) or sorted(order) != sorted(current):
        raise HTTPException(status_code=422, detail="Yeni sira mevcut planlarin tamamini bir kez icermeli.")
    if order == current:
        return
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    shutil.copy2(sl_path, previz / f"shotlist.json.bak-{stamp}")
    for old in _order_backups(previz)[:-ORDER_BACKUP_KEEP]:
        old.unlink(missing_ok=True)
    by_id = {s.get("id"): s for s in shots}
    atomic_write_json(sl_path, {**sl, "shots": [by_id[i] for i in order]})
    (previz / ORDER_MARKER).write_text(stamp, encoding="utf-8")


def undo_reorder(slug: str) -> None:
    """Restores the shot order from the newest backup (fields are taken from the current file)."""
    previz = get_project_dir(slug) / "03_previz"
    backups = _order_backups(previz)
    if not backups:
        raise HTTPException(status_code=409, detail="Geri alinacak sira degisikligi yok.")
    latest = backups[-1]
    old_order = [s.get("id") for s in json.loads(latest.read_text(encoding="utf-8")).get("shots", [])]
    sl_path = previz / "shotlist.json"
    sl = json.loads(sl_path.read_text(encoding="utf-8"))
    by_id = {s.get("id"): s for s in sl.get("shots", [])}
    if sorted(old_order) != sorted(by_id):
        raise HTTPException(status_code=409, detail="Yedekteki planlar simdikiyle ayni degil; sira geri alinamadi.")
    atomic_write_json(sl_path, {**sl, "shots": [by_id[i] for i in old_order]})
    latest.unlink(missing_ok=True)
    marker = previz / ORDER_MARKER
    if _order_backups(previz):
        marker.write_text(dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f"), encoding="utf-8")
    else:
        marker.unlink(missing_ok=True)  # back at the order the film had before any GUI change


def order_state(slug: str) -> dict[str, Any]:
    """Whether an undo exists and when the order last changed (epoch seconds, or None)."""
    previz = get_project_dir(slug) / "03_previz"
    marker = previz / ORDER_MARKER
    return {
        "undo_available": bool(_order_backups(previz)),
        "order_changed_at": marker.stat().st_mtime if marker.exists() else None,
    }


def link_shots(slug: str, links: list[dict[str, Any]]) -> list[str]:
    """Writes location/time/characters ids into shots; every id must exist in the saved continuity.json."""
    film_dir = get_project_dir(slug)
    cont = (
        json.loads((film_dir / "continuity.json").read_text(encoding="utf-8"))
        if (film_dir / "continuity.json").exists()
        else {}
    )
    known = {g: set((cont.get(g) or {}).keys()) for g in ("characters", "locations", "time_of_day")}
    sl_path = film_dir / "03_previz" / "shotlist.json"
    sl = json.loads(sl_path.read_text(encoding="utf-8"))
    by_id = {s.get("id"): s for s in sl.get("shots", [])}
    changes: dict[str, dict[str, Any]] = {}
    for link in links:
        sid = link.get("shot")
        if sid not in by_id:
            raise HTTPException(status_code=404, detail=f"Plan bulunamadi: {sid}")
        upd: dict[str, Any] = {}
        if link.get("location"):
            if link["location"] not in known["locations"]:
                raise HTTPException(status_code=422, detail=f"Mekan once kaydedilmeli: {link['location']}")
            upd["location"] = link["location"]
        if link.get("time"):
            if link["time"] not in known["time_of_day"]:
                raise HTTPException(status_code=422, detail=f"Gunun saati once kaydedilmeli: {link['time']}")
            upd["time"] = link["time"]
        if link.get("characters") is not None:
            unknown = [c for c in link["characters"] if c not in known["characters"]]
            if unknown:
                raise HTTPException(status_code=422, detail=f"Karakter once kaydedilmeli: {', '.join(unknown)}")
            upd["characters"] = list(link["characters"])
        if upd:
            changes[sid] = upd
    if changes:
        import _plan_bagla

        yeni_shots: list[dict[str, Any]] = []
        for s in sl["shots"]:
            upd = changes.get(s.get("id"))
            if not upd:
                yeni_shots.append(s)
                continue
            eski_imza = _plan_bagla.prompt_zengin_girdi_imzasi(s, cont)
            guncel = {**s, **upd}
            yeni_imza = _plan_bagla.prompt_zengin_girdi_imzasi(guncel, cont)
            guncel, _ = _plan_bagla.prompt_zengin_bayat_isaretle(
                guncel,
                eski_imza=eski_imza,
                yeni_imza=yeni_imza,
                neden="plan baglari degisti",
            )
            yeni_shots.append(guncel)
        shutil.copy2(sl_path, sl_path.with_name("shotlist.json.bak"))
        atomic_write_json(sl_path, {**sl, "shots": yeni_shots})
        # Plan listesi girdisinde sahne kartlari bos kimlik tasir: baglanan kimlikleri bos alanlara yay (dolu alana dokunmaz).
        _senaryo.kimlikleri_sahnelere_yay(film_dir, [{"shot": sid, **upd} for sid, upd in changes.items()])
    return sorted(changes)


def sahne3d_dogrula(ham: dict[str, Any]) -> dict[str, Any]:
    """3B Sahne (.glb + Three.js) plan parametrelerini dogrular."""
    temiz: dict[str, Any] = {}
    for k, opts in SAHNE3D_SECIM.items():
        if k in ham:
            v = str(ham[k]).strip().lower()
            if v not in opts:
                raise HTTPException(status_code=422, detail=f"sahne3d.{k} gecersiz: {v}")
            temiz[k] = v
    if "suru_sayisi" in ham:
        try:
            n = int(ham["suru_sayisi"])
        except (TypeError, ValueError):
            raise HTTPException(status_code=422, detail="sahne3d.suru_sayisi tamsayi olmali.") from None
        if not 1 <= n <= 24:
            raise HTTPException(status_code=422, detail="sahne3d.suru_sayisi 1..24 araliginda olmali.")
        temiz["suru_sayisi"] = n
    if "anim_baslangic_s" in ham:
        ham_s = ham["anim_baslangic_s"]
        try:
            if isinstance(ham_s, bool):
                raise TypeError
            saniye = float(ham_s)
        except (TypeError, ValueError):
            raise HTTPException(status_code=422, detail="sahne3d.anim_baslangic_s sayi olmali.") from None
        if not 0.0 <= saniye <= SAHNE3D_ANIM_BASLANGIC_MAKS_S:
            raise HTTPException(status_code=422, detail="sahne3d.anim_baslangic_s 0..3600 araliginda olmali.")
        temiz["anim_baslangic_s"] = saniye
    # Ana nesne: renk, emisyon, hareket (yalniz verilen anahtarlar yazilir; eski planlar degismez)
    if any(k in ham for k in ("nesne_renk", "emisyon", "hareket", "hareket_mesafe")):
        try:
            cozulen = nesne_ayarlari_dogrula(ham)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        if "nesne_renk" in ham and cozulen["nesne_renk"]:
            temiz["nesne_renk"] = str(ham["nesne_renk"]).strip().lower()
        if "emisyon" in ham and ham["emisyon"] not in (None, ""):
            temiz["emisyon"] = cozulen["emisyon"]
        if "hareket" in ham and ham["hareket"] not in (None, ""):
            temiz["hareket"] = cozulen["hareket"]
        if "hareket_mesafe" in ham and ham["hareket_mesafe"] not in (None, ""):
            temiz["hareket_mesafe"] = cozulen["hareket_mesafe"]
    return temiz


def yazi_dogrula(ham: dict[str, Any]) -> dict[str, str] | None:
    """Planin yazi bindirmesini dogrular; bos sozluk yaziyi kaldirir (None)."""
    if not ham:
        return None
    baslik = str(ham.get("baslik") or "").strip()
    alt = str(ham.get("alt") or "").strip()
    konum = str(ham.get("konum") or YAZI_KONUMLAR[0]).strip().lower()
    if not baslik:
        raise HTTPException(status_code=422, detail="yazi.baslik bos olamaz.")
    if len(baslik) > YAZI_BASLIK_MAKS or len(alt) > YAZI_ALT_MAKS:
        raise HTTPException(
            status_code=422,
            detail=f"yazi.baslik en cok {YAZI_BASLIK_MAKS}, yazi.alt en cok {YAZI_ALT_MAKS} karakter olabilir.",
        )
    if konum not in YAZI_KONUMLAR:
        raise HTTPException(status_code=422, detail="yazi.konum sol ya da sag olmali.")
    if UZUN_TIRE in baslik or UZUN_TIRE in alt:
        raise HTTPException(status_code=422, detail="Yazi metninde uzun tire kullanilmaz.")
    return {"baslik": baslik, "alt": alt, "konum": konum}


def mimari_dogrula(ham: dict[str, Any]) -> dict[str, Any]:
    """Mimari plan parametrelerini dogrular; gecersizde 422, gecerliyse yeni (temiz) dict doner."""
    bilinmeyen = sorted(set(ham) - set(MIMARI_SAYI) - set(MIMARI_SECIM) - {"gecis"})
    if bilinmeyen:
        raise HTTPException(status_code=422, detail=f"Bilinmeyen mimari alan(lar): {', '.join(bilinmeyen)}")
    temiz: dict[str, Any] = {}
    for ad, deger in ham.items():
        if ad in MIMARI_SAYI:
            alt, ust, tip = MIMARI_SAYI[ad]
            try:
                v = tip(deger)
            except (TypeError, ValueError):
                raise HTTPException(status_code=422, detail=f"mimari.{ad} sayi olmali: {deger!r}") from None
            if not alt <= v <= ust:
                raise HTTPException(status_code=422, detail=f"mimari.{ad} {alt}..{ust} araliginda olmali: {v}")
            temiz[ad] = v
        elif ad in MIMARI_SECIM:
            if deger not in MIMARI_SECIM[ad]:
                raise HTTPException(status_code=422, detail=f"mimari.{ad} su degerlerden biri olmali: {', '.join(MIMARI_SECIM[ad])}")
            temiz[ad] = deger
        else:
            temiz[ad] = bool(deger)
    return temiz


def update_shot_meta(
    slug: str,
    shot_id: str,
    *,
    engine: str | None = None,
    location: str | None = None,
    props: list[str] | None = None,
    characters: list[str] | None = None,
    kod_sablon: str | None = None,
    kod_motoru: str | None = None,
    mimari: dict[str, Any] | None = None,
    sahne3d: dict[str, Any] | None = None,
    yazi: dict[str, Any] | None = None,
    duration_s: float | None = None,
    kamera: dict[str, str] | None = None,
    gecis: str | None = None,
    chain_tail_s: float | None = None,
    chain_tail_ref: bool | None = None,
    ref_video: str | None = None,
) -> dict[str, Any]:
    """Updates per-shot engine (h3|kod|blender), kod_sablon, and/or continuity links (location, props, characters) atomically in shotlist.json."""
    film_dir = get_project_dir(slug)
    sl_path = film_dir / "03_previz" / "shotlist.json"
    if not sl_path.exists():
        raise HTTPException(status_code=404, detail="shotlist.json bulunamadi.")

    sl = json.loads(sl_path.read_text(encoding="utf-8"))
    target = next((s for s in sl.get("shots", []) if s.get("id") == shot_id), None)
    if target is None:
        raise HTTPException(status_code=404, detail=f"Plan bulunamadi: {shot_id}")

    cont_path = film_dir / "continuity.json"
    cont = json.loads(cont_path.read_text(encoding="utf-8")) if cont_path.exists() else {}
    known_locations = set((cont.get("locations") or {}).keys())
    known_objects = set((cont.get("objects") or {}).keys())
    import _plan_bagla

    eski_pz_imza = _plan_bagla.prompt_zengin_girdi_imzasi(target, cont)

    if engine is not None:
        if engine not in VALID_ENGINES:
            raise HTTPException(status_code=422, detail=f"Gecersiz motor: {engine!r} (h3, kod veya blender olmali).")
        yasak_bolge = sorted(set(_normalize_territory(sl.get("territory"))) & H3_FORBIDDEN_TERRITORIES)
        if engine == "h3" and yasak_bolge:
            raise HTTPException(
                status_code=400,
                detail=f"Gosterim bolgesi MiniMax H3 lisansi disinda ({', '.join(yasak_bolge)}): bu filmde plan H3 ile uretilemez.",
            )
        target["engine"] = engine
        target["engine_kaynak"] = "yonetmen"     # Faz 1.5b: pilotun brief H3 siniri yonetmen secimini ezmez

    if kod_sablon is not None:
        if kod_sablon not in VALID_KOD_SABLONLAR:
            raise HTTPException(status_code=422, detail=f"Gecersiz kod sablonu: {kod_sablon!r}.")
        target["kod_sablon"] = kod_sablon

    if kod_motoru is not None:     # "" alani kaldirir: plan proje ya da varsayilan (cinecode) motoruna doner
        if kod_motoru == "":
            target.pop("kod_motoru", None)
        elif kod_motoru in VALID_KOD_MOTORLARI:
            target["kod_motoru"] = kod_motoru
        else:
            raise HTTPException(status_code=422, detail=f"Gecersiz kod motoru: {kod_motoru!r}.")

    if mimari is not None:
        target["mimari"] = mimari_dogrula(mimari)

    if sahne3d is not None:
        target["sahne3d"] = sahne3d_dogrula(sahne3d)

    if duration_s is not None:
        if not PLAN_SURE_MIN_S <= float(duration_s) <= PLAN_SURE_MAKS_S:
            raise HTTPException(status_code=422, detail=f"duration_s {PLAN_SURE_MIN_S}..{PLAN_SURE_MAKS_S} saniye araliginda olmali.")
        target["duration_s"] = round(float(duration_s), 3)

    if yazi is not None:
        temiz_yazi = yazi_dogrula(yazi)
        if temiz_yazi is None:
            target.pop("yazi", None)
        else:
            target["yazi"] = temiz_yazi

    if location is not None:
        loc_clean = location.strip()
        if loc_clean and loc_clean not in known_locations:
            raise HTTPException(status_code=422, detail=f"Mekan once continuity.json icinde kaydedilmeli: {loc_clean}")
        target["location"] = loc_clean

    if props is not None:
        clean_props = list(dict.fromkeys(p.strip() for p in props if p and p.strip()))
        unknown = [p for p in clean_props if p not in known_objects]
        if unknown:
            raise HTTPException(status_code=422, detail=f"Nesne once continuity.json icinde kaydedilmeli: {', '.join(unknown)}")
        target["props"] = clean_props

    if characters is not None:      # yeni liste yalniz kayitli kimliklerden olusur: karti silinmis kimlik planda asili kalmaz
        clean_chars = list(dict.fromkeys(c.strip() for c in characters if c and c.strip()))
        unknown = [c for c in clean_chars if c not in set((cont.get("characters") or {}).keys())]
        if unknown:
            raise HTTPException(status_code=422, detail=f"Karakter once continuity.json icinde kaydedilmeli: {', '.join(unknown)}")
        target["characters"] = clean_chars

    for alan, deger in (kamera or {}).items():   # olcek / aci / kamera hareketi (Ingilizce istem alanlari)
        if alan in ("size", "angle", "move"):
            temiz = " ".join(str(deger).split())
            if temiz != target.get(alan, ""):
                # pilot taslagi yalniz bu alanda yonetmen karariyla degisti (alan duzeyi kilit; digerleri hizalanir)
                secili = [a for a in (target.get("kamera_yonetmen") or []) if a in ("size", "angle", "move")]
                target["kamera_yonetmen"] = secili if alan in secili else [*secili, alan]
            target[alan] = temiz

    if gecis is not None:     # onceki plana gecis: "kesme" | "dissolve" | "otomatik" (alan kalkar, pilot kare eslestirir)
        if gecis not in ("kesme", "dissolve", "otomatik"):
            raise HTTPException(status_code=422, detail=f"Gecersiz gecis: {gecis!r} (otomatik, kesme veya dissolve olmali).")
        if gecis == "otomatik":
            target.pop("gecis", None)
        else:
            target["gecis"] = gecis

    kuyruk_alanlarini_uygula(target, film_dir, chain_tail_s=chain_tail_s, chain_tail_ref=chain_tail_ref, ref_video=ref_video)

    yeni_pz_imza = _plan_bagla.prompt_zengin_girdi_imzasi(target, cont)
    guncel_hedef, pz_bayatladi = _plan_bagla.prompt_zengin_bayat_isaretle(
        target,
        eski_imza=eski_pz_imza,
        yeni_imza=yeni_pz_imza,
        neden="plan baglari veya meta degisti",
    )
    if pz_bayatladi:
        target["prompt_zengin"] = guncel_hedef["prompt_zengin"]

    atomic_write_json(sl_path, sl)
    return {
        "ok": True,
        "shot_id": shot_id,
        "engine": target.get("engine", "h3"),
        **({"engine_kaynak": target["engine_kaynak"]} if target.get("engine_kaynak") else {}),
        **sablon_bilgisi(target, film_dir),
        "kod_motoru": target.get("kod_motoru", ""),
        "mimari": dict(target.get("mimari") or {}),
        "sahne3d": dict(target.get("sahne3d") or {}),
        "yazi": dict(target["yazi"]) if isinstance(target.get("yazi"), dict) else None,
        "duration_s": target.get("duration_s"),
        "location": target.get("location") or "",
        "props": list(target.get("props") or []),
        "characters": list(target.get("characters") or []),
        "size": target.get("size", ""),
        "angle": target.get("angle", ""),
        "move": target.get("move", ""),
        "gecis": target.get("gecis", ""),
        **kuyruk_bilgisi(target),
    }


def set_chain_from(slug: str, shot_id: str, chain_from: str | None) -> None:
    """Writes `chain_from` (an EARLIER shot id) or removes it; ids and every other field stay."""
    sl_path = get_project_dir(slug) / "03_previz" / "shotlist.json"
    if not sl_path.exists():
        raise HTTPException(status_code=404, detail="shotlist.json bulunamadi.")
    sl = json.loads(sl_path.read_text(encoding="utf-8"))
    ids = [s.get("id") for s in sl.get("shots", [])]
    if shot_id not in ids:
        raise HTTPException(status_code=404, detail=f"Plan bulunamadi: {shot_id}")
    if chain_from is not None and (chain_from not in ids or ids.index(chain_from) >= ids.index(shot_id)):
        raise HTTPException(status_code=422, detail="Zincir yalniz bu plandan ONCEKI bir plana baglanabilir.")

    def guncel(s: dict[str, Any]) -> dict[str, Any]:
        if s.get("id") != shot_id:
            return s
        if chain_from:
            return {**{k: v for k, v in s.items() if k != "chain_from"}, "chain_from": chain_from}
        # Zincir kalkinca hareket kuyrugu da kalkar: zincirsiz planda gecersizdir, cekimi durdururdu.
        return {k: v for k, v in s.items() if k not in ("chain_from", *KUYRUK_ALANLARI)}

    atomic_write_json(sl_path, {**sl, "shots": [guncel(s) for s in sl["shots"]]})
