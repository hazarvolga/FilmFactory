"""Read-only parsers for storyboard shots, keyframes, and cast/object references."""

from __future__ import annotations

import struct
from pathlib import Path
from typing import Any

from ..guards import get_project_dir
from ..kod_sablon import sablon_bilgisi
from ._core import ASPECT_SPECS, _normalize_aspect, _read_json


def _blender_plan(film: Path, shot: dict, cont: dict) -> dict:
    from _blender_sahne_kur import _guvenli_film_ici_yol, plan_sahnesi_spec_kur

    varliklar = []
    kaynaklar = []
    for grup, alan in (("locations", "location"), ("characters", "characters"), ("objects", "props")):
        ids = shot.get(alan) or []
        for ad in ([ids] if isinstance(ids, str) else ids):
            kayit = (cont.get(grup) or {}).get(ad)
            rel = kayit.get("glb") if isinstance(kayit, dict) else None
            yol = _guvenli_film_ici_yol(film, rel)
            var = yol is not None
            varliklar.append({"ad": ad, "glb": var})
            if var:
                kaynaklar.append(yol)
    sid = str(shot.get("id") or "")
    klasor = film / "03_previz" / "blender"
    blend = klasor / f"{sid}.blend"
    durum = "yok"
    if sid and sid == Path(sid).name and blend.resolve().is_relative_to(film.resolve()) and blend.is_file():
        kayit = _read_json(klasor / f"{sid}__scene_job.json", None)
        durum = "harici"
        if isinstance(kayit, dict):
            try:
                spec = plan_sahnesi_spec_kur(film, sid)
                for key in ("master_blend_path", "hdri_path"):
                    if spec.get(key):
                        kaynaklar.append(Path(spec[key]))
                eski = kayit != spec or any(p.stat().st_mtime_ns > blend.stat().st_mtime_ns for p in kaynaklar)
                durum = "eskimiş" if eski else "hazır"
            except (OSError, ValueError, TypeError):
                durum = "denetlenemedi"
    raw = film / "04_cekim" / "blender" / sid / "kf_ham"
    previews = []
    if sid and sid == Path(sid).name and raw.resolve().is_relative_to(film.resolve()):
        for name in ("frame_00001.png", "frame_00002.png"):
            frame = raw / name
            if frame.is_file():
                previews.append(frame.relative_to(film).as_posix())
    return {"durum": durum, "varliklar": varliklar, "onizleme": previews,
            "kare_uygun": durum in ("hazır", "harici") or (durum == "yok" and bool(kaynaklar))}


def read_object_glb_info(film_dir: Path, obj_id: str, entry: dict[str, Any]) -> tuple[str | None, list[str]]:
    """Nesnenin diskte mevcut GLB yolunu ve 3D onizleme karelerini (goreli yol) dondurur."""
    glb_raw = entry.get("glb") if isinstance(entry, dict) else None
    glb_rel_path: str | None = (
        str(glb_raw)
        if isinstance(glb_raw, str) and glb_raw.strip() and (film_dir / glb_raw).is_file()
        else None
    )
    if glb_rel_path is None:
        ref_nesne = film_dir / "01_bible" / "referans" / "nesne"
        for cand in (ref_nesne / f"{obj_id}.glb", ref_nesne / "_glb" / f"{obj_id}.glb"):
            if cand.is_file():
                glb_rel_path = cand.relative_to(film_dir).as_posix()
                break
    prev_dir = film_dir / "01_bible" / "referans" / "nesne" / f"{obj_id}__glb_onizleme" / "kareler"
    glb_previews = (
        [p.relative_to(film_dir).as_posix() for p in sorted(prev_dir.glob("*.png"))]
        if prev_dir.is_dir()
        else []
    )
    return glb_rel_path, glb_previews


def _find_shot_candidates(film_dir: Path, shot_id: str, active_rel: str | None) -> list[dict[str, Any]]:
    kf_dir = film_dir / "03_previz" / "keyframes"
    candidates: list[dict[str, Any]] = []
    seen: set[str] = set()
    if active_rel:
        seen.add(active_rel)
        p = film_dir / active_rel
        if p.exists():
            candidates.append({
                "rel_path": active_rel,
                "name": p.name,
                "active": True,
            })
    if kf_dir.exists():
        for png in sorted(kf_dir.glob(f"{shot_id}__*.png")):
            rel = f"03_previz/keyframes/{png.name}"
            if rel in seen:
                continue
            seen.add(rel)
            candidates.append({
                "rel_path": rel,
                "name": png.name,
                "active": False,
            })
    return candidates


def _keyframe_meta(film_dir: Path, rel_path: str | None, specs: dict[str, str]) -> tuple[str | None, str | None]:
    """Reads actual PNG width x height from header and infers layer (taslak|orta|kilit) from filename."""
    if not rel_path:
        return None, None
    p = film_dir / rel_path
    if not p.exists():
        return None, None
    name = p.name.lower()
    layer: str | None = None
    if "__taslak__" in name:
        layer = "taslak"
    elif "__orta__" in name:
        layer = "orta"
    elif "__kilit__" in name:
        layer = "kilit"

    size_str: str | None = None
    try:
        with p.open("rb") as f:
            head = f.read(24)
        if len(head) >= 24 and head[:8] == b"\x89PNG\r\n\x1a\n":
            w, h = struct.unpack(">II", head[16:24])
            if w > 0 and h > 0:
                size_str = f"{w}x{h}"
    except OSError:
        pass

    if not size_str and layer:
        key = {"taslak": "keyframe_taslak_res", "orta": "keyframe_orta_res", "kilit": "keyframe_res"}[layer]
        size_str = specs.get(key)
    return size_str, layer


def _yonetmen_kamera(shot: dict[str, Any]) -> list[str]:
    """Yonetmenin elle sectigi kamera alanlari; eski plan duzeyi `kamera_kaynak == "yonetmen"` uc alani da sayar."""
    if shot.get("kamera_kaynak") == "yonetmen":
        return ["size", "angle", "move"]
    secili = shot.get("kamera_yonetmen") or []
    return [a for a in ("size", "angle", "move") if isinstance(secili, list) and a in secili]


VARSAYILAN_NIYET_TASLAK_NEDEN = "Dil modeli niyet kartını yazamadı; otomatik taslak kullanıldı."


def _pilot_niyet_uyarilari(film_dir: Path) -> list[str]:
    uyarilar: list[str] = []
    for rel in ("oto.json", "pilot.json"):
        veri = _read_json(film_dir / rel, {})
        if not isinstance(veri, dict):
            continue
        for u in veri.get("uyarilar") or []:
            if isinstance(u, str) and u.strip():
                uyarilar.append(u.strip())
        for g in veri.get("gecmis") or []:
            if isinstance(g, dict):
                for u in g.get("uyarilar") or []:
                    if isinstance(u, str) and u.strip():
                        uyarilar.append(u.strip())
    return uyarilar


def niyet_taslak_bilgisi(shot: dict[str, Any], *, pilot_uyarilari: list[str] | None = None) -> tuple[str, str]:
    """(niyet_kaynak, niyet_neden): 'taslak' | 'yonetmen' | 'model' | '' ve taslak ise okunur Turkce neden."""
    kart = shot.get("niyet") if isinstance(shot.get("niyet"), dict) else None
    if not kart:
        if shot.get("niyet_kaynak") == "taslak":
            neden = str(shot.get("niyet_neden") or shot.get("niyet_hata") or "").strip() or VARSAYILAN_NIYET_TASLAK_NEDEN
            return "taslak", neden
        return "", ""
    kaynak_harita = kart.get("kaynak") if isinstance(kart.get("kaynak"), dict) else {}
    degerler = {str(v).strip().lower() for v in kaynak_harita.values() if v}
    taslak_mi = (
        str(kart.get("durum") or "").strip().lower() == "taslak"
        or "taslak" in degerler
        or str(shot.get("niyet_kaynak") or "").strip().lower() == "taslak"
    )
    if taslak_mi:
        for aday in (
            kart.get("taslak_neden"),
            kart.get("niyet_neden"),
            kart.get("niyet_hata"),
            shot.get("niyet_neden"),
            shot.get("niyet_hata"),
        ):
            if isinstance(aday, str) and aday.strip():
                return "taslak", aday.strip()
        sid = str(shot.get("id") or "")
        if sid and pilot_uyarilari:
            for u in pilot_uyarilari:
                if sid in u and ("niyet" in u.lower() or "taslak" in u.lower() or "model" in u.lower()):
                    return "taslak", u
        return "taslak", VARSAYILAN_NIYET_TASLAK_NEDEN
    if "yonetmen" in degerler:
        return "yonetmen", ""
    return "model", ""


def read_storyboard(slug: str) -> dict[str, Any]:
    film_dir = get_project_dir(slug)
    shotlist = _read_json(film_dir / "03_previz" / "shotlist.json", {"shots": []}) or {"shots": []}
    gates_store = _read_json(film_dir / "03_previz" / ".gui_gates.json", {}) or {}
    onay_data = _read_json(film_dir / "onaylar.json", {}) or {}
    kf_onaylar = (onay_data.get("onaylar") or {}).get("keyframe") if isinstance(onay_data, dict) else {}
    kf_onaylar = kf_onaylar if isinstance(kf_onaylar, dict) else {}
    pilot_uyarilari = _pilot_niyet_uyarilari(film_dir)
    cont = _read_json(film_dir / "continuity.json", {}) or {}
    aspect = _normalize_aspect(shotlist.get("aspect"))
    specs = ASPECT_SPECS[aspect]

    shots_out: list[dict[str, Any]] = []
    for shot in shotlist.get("shots", []):
        sid = shot.get("id", "")
        active_rel = shot.get("keyframe")
        if not active_rel:
            kf_dir = film_dir / "03_previz" / "keyframes"
            if kf_dir.exists():
                matches = sorted(kf_dir.glob(f"{sid}__*.png"))
                if matches:
                    active_rel = f"03_previz/keyframes/{matches[-1].name}"
        has_kf = bool(active_rel and (film_dir / active_rel).exists())
        cands = _find_shot_candidates(film_dir, sid, active_rel if has_kf else None)
        kf_size, kf_layer = _keyframe_meta(film_dir, active_rel if has_kf else None, specs)
        saved_gate = gates_store.get(sid, {})
        saved_gate = saved_gate if isinstance(saved_gate, dict) else {}
        kontrol_gerekli = shot.get("keyframe_kontrol") == "gerekli"
        gates_kayitli = any(key in saved_gate for key in ("bakis_yonu", "anatomi", "fizik"))
        kf_rec = kf_onaylar.get(sid) if isinstance(kf_onaylar.get(sid), dict) else None
        gates_kaynak: str | None = (
            str(kf_rec.get("kaynak") or "yonetmen")
            if kf_rec is not None
            else ("yonetmen" if gates_kayitli else None)
        )
        # Yonetmen denetlemediyse veya otomatik on-kayit ise kare "gecti" sayilmaz: her kapi False.
        gates = {
            key: False if (kontrol_gerekli or not gates_kayitli or gates_kaynak == "otomatik") else bool(saved_gate.get(key, False))
            for key in ("bakis_yonu", "anatomi", "fizik")
        }
        niyet_kaynak, niyet_neden = niyet_taslak_bilgisi(shot, pilot_uyarilari=pilot_uyarilari)
        takes_dir = film_dir / "04_cekim" / "takes"
        kod_mp4s = sorted(
            takes_dir.glob(f"{sid}__kod__*.mp4"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        ) if takes_dir.is_dir() else []
        latest_kod_mp4 = str(kod_mp4s[0].relative_to(film_dir)).replace("\\", "/") if kod_mp4s else None
        blender_mp4s = sorted(
            (p for p in takes_dir.glob(f"{sid}__blender__*.mp4") if p.stat().st_size > 0),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        ) if takes_dir.is_dir() and str(shot.get("engine") or "").lower() == "blender" else []
        latest_blender_mp4 = str(blender_mp4s[0].relative_to(film_dir)).replace("\\", "/") if blender_mp4s else None
        import _plan_bagla

        bayat_durum = _plan_bagla.plan_bayatlik_durumu(film_dir, shot, cont)
        shots_out.append({
            "id": sid,
            "scene": shot.get("scene"),
            "priority": shot.get("priority", "ESSENTIAL"),
            "engine": shot.get("engine", "h3"),
            **sablon_bilgisi(shot, film_dir),
            "kod_motoru": shot.get("kod_motoru", ""),
            "mimari": dict(shot.get("mimari") or {}),
            "sahne3d": dict(shot.get("sahne3d") or {}),
            "yazi": dict(shot.get("yazi") or {}),
            "latest_kod_mp4": latest_kod_mp4,
            "kod_take_count": len(kod_mp4s),
            "latest_blender_mp4": latest_blender_mp4,
            "blender_plan": _blender_plan(film_dir, shot, cont),
            "blender_take_count": len(blender_mp4s),
            "gates_kayitli": gates_kayitli,
            "gates_kaynak": gates_kaynak,
            "niyet_kaynak": niyet_kaynak,
            "niyet_neden": niyet_neden,
            "niyet_hata": niyet_neden,
            "keyframe_kontrol": shot.get("keyframe_kontrol") or "",
            "keyframe_denetim": dict(shot.get("keyframe_denetim") or {}),
            "size": shot.get("size", ""),
            "angle": shot.get("angle", ""),
            "move": shot.get("move", ""),
            "kamera_kaynak": shot.get("kamera_kaynak", ""),
            "kamera_yonetmen": _yonetmen_kamera(shot),
            "gecis": shot.get("gecis", ""),
            "duration_s": shot.get("duration_s", 2.33),
            "purpose": shot.get("purpose", ""),
            "emotion": shot.get("emotion", ""),
            "start_state": shot.get("start_state", ""),
            "action": shot.get("action", ""),
            "lighting": shot.get("lighting", ""),
            "location": shot.get("location") or "",
            "props": list(shot.get("props") or []),
            "characters": list(shot.get("characters") or []),
            "time": shot.get("time") or "",
            "keyframe": active_rel if has_kf else None,
            "keyframe_size": kf_size,
            "keyframe_layer": kf_layer,
            "candidates": cands,
            "gates": gates,
            "prompt_bayat": bayat_durum["prompt_bayat"],
            "prompt_bayat_neden": bayat_durum["prompt_bayat_neden"],
            "ref_bayat": bayat_durum["ref_bayat"],
            "ref_bayat_neden": bayat_durum["ref_bayat_neden"],
            "bayat_refler": bayat_durum["bayat_refler"],
        })

    previz_dir = film_dir / "03_previz"
    boards = []
    if previz_dir.exists():
        for img in sorted(previz_dir.glob("storyboard*.png")):
            boards.append({"name": img.name, "rel_path": f"03_previz/{img.name}"})

    animatics = []
    for folder_rel in ("03_previz/animatic", "05_kurgu"):
        folder = film_dir / folder_rel
        if folder.exists():
            for mp4 in sorted(folder.glob("*animatic*.mp4"), reverse=True):
                animatics.append({"name": mp4.name, "rel_path": f"{folder_rel}/{mp4.name}", "mtime": mp4.stat().st_mtime})

    return {
        "slug": slug,
        "aspect": aspect,
        "aspect_specs": specs,
        "fps": int(shotlist.get("fps") or 24),
        "shots": shots_out,
        "continuity_options": {
            "locations": sorted((cont.get("locations") or {}).keys()),
            "objects": sorted((cont.get("objects") or {}).keys()),
            "characters": sorted((cont.get("characters") or {}).keys()),
        },
        "boards": boards,
        "animatics": animatics,
    }
