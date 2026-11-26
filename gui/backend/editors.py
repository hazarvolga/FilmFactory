"""Atomic (.bak + os.replace) editors strictly scoped to human-input FilmFactory files."""

from __future__ import annotations

import csv
import datetime as dt
import json
import os
import shutil
from pathlib import Path
from typing import Any

from fastapi import HTTPException

from .config import H3_FORBIDDEN_TERRITORIES
from .guards import get_project_dir, resolve_project_path
from .readers import _normalize_territory


def atomic_write_text(path: Path, content: str) -> None:
    """Writes content atomically via temp file + .bak backup of prior file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        bak = path.with_name(path.name + ".bak")
        shutil.copy2(path, bak)
    tmp = path.with_name(f".{path.name}.tmp.{os.getpid()}")
    tmp.write_text(content, encoding="utf-8")
    os.replace(tmp, path)


def atomic_write_json(path: Path, data: Any) -> None:
    atomic_write_text(path, json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def save_brief(
    slug: str,
    brief_md: str,
    territory: list[str],
    h3_lisans_kabul: bool,
) -> dict[str, Any]:
    film_dir = get_project_dir(slug)
    clean_ter = _normalize_territory(territory)
    forbidden = sorted(set(clean_ter) & H3_FORBIDDEN_TERRITORIES)
    if forbidden:
        raise HTTPException(
            status_code=400,
            detail=f"MiniMax H3 lisans kisiti: {', '.join(forbidden)} gosterim bolgesi olarak secilemez.",
        )

    brief_path = film_dir / "00_brief" / "brief.md"
    atomic_write_text(brief_path, brief_md)

    sl_path = film_dir / "03_previz" / "shotlist.json"
    sl: dict[str, Any] = {}
    if sl_path.exists():
        sl = json.loads(sl_path.read_text(encoding="utf-8"))
    else:
        sl = {"film": slug, "fps": 24, "aspect": "16:9", "shots": []}
    sl["territory"] = clean_ter
    sl["h3_lisans_kabul"] = bool(h3_lisans_kabul)
    atomic_write_json(sl_path, sl)
    return {"ok": True, "territory": clean_ter, "h3_lisans_kabul": bool(h3_lisans_kabul)}


def save_anlatim(slug: str, metin: str) -> dict[str, Any]:
    """The director's own story text (sentence to screenplay), kept next to the brief for later steps."""
    path = get_project_dir(slug) / "00_brief" / "anlatim.md"
    atomic_write_text(path, metin.strip() + "\n")
    return {"ok": True, "chars": len(metin.strip())}


def set_object_plans(slug: str, ad: str, shot_ids: list[str]) -> list[str]:
    """Sets which shots show the object `ad` (shot field `props`); other shots lose it. The object must be saved first."""
    film_dir = get_project_dir(slug)
    cont_path = film_dir / "continuity.json"
    cont = json.loads(cont_path.read_text(encoding="utf-8")) if cont_path.exists() else {}
    if ad not in (cont.get("objects") or {}):
        raise HTTPException(status_code=422, detail=f"Nesne once kaydedilmeli: {ad}")
    sl_path = film_dir / "03_previz" / "shotlist.json"
    sl = json.loads(sl_path.read_text(encoding="utf-8"))
    ids = {s.get("id") for s in sl.get("shots", [])}
    unknown = [x for x in shot_ids if x not in ids]
    if unknown:
        raise HTTPException(status_code=404, detail=f"Plan bulunamadi: {', '.join(unknown)}")
    shots = []
    for s in sl["shots"]:
        props = [p for p in (s.get("props") or []) if p != ad]
        if s.get("id") in shot_ids:
            props.append(ad)
        shots.append({**{k: v for k, v in s.items() if k != "props"}, **({"props": props} if props else {})})
    shutil.copy2(sl_path, sl_path.with_name("shotlist.json.bak"))
    atomic_write_json(sl_path, {**sl, "shots": shots})
    return list(shot_ids)


def save_continuity(slug: str, continuity: dict[str, Any]) -> dict[str, Any]:
    film_dir = get_project_dir(slug)
    cont_path = film_dir / "continuity.json"
    atomic_write_json(cont_path, continuity)
    return {"ok": True}


def update_shot_gate(
    slug: str,
    shot_id: str,
    gates: dict[str, bool] | None = None,
    keyframe_rel_path: str | None = None,
) -> dict[str, Any]:
    film_dir = get_project_dir(slug)
    if gates is not None:
        gate_path = film_dir / "03_previz" / ".gui_gates.json"
        store: dict[str, Any] = {}
        if gate_path.exists():
            try:
                store = json.loads(gate_path.read_text(encoding="utf-8"))
            except Exception:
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


def vote_take(
    slug: str,
    take_id: str,
    karar: str,
    note: str | None = None,
) -> dict[str, Any]:
    decision = karar.strip().upper()
    if decision not in ("SECILDI", "YEDEK", "RED"):
        raise HTTPException(status_code=400, detail="karar alani SECILDI, YEDEK veya RED olmalidir.")
    film_dir = get_project_dir(slug)
    csv_path = film_dir / "04_cekim" / "take-log.csv"
    if not csv_path.exists():
        raise HTTPException(status_code=404, detail="take-log.csv bulunamadi.")

    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    target_row = next((r for r in rows if r.get("take") == take_id), None)
    if not target_row:
        raise HTTPException(status_code=404, detail=f"Take bulunamadi: {take_id}")

    shot = target_row.get("shot")
    katman = target_row.get("katman")
    if decision == "SECILDI":
        for row in rows:
            if row is not target_row and row.get("shot") == shot and row.get("katman") == katman:
                if (row.get("karar") or "").upper() == "SECILDI":
                    row["karar"] = "YEDEK"
    target_row["karar"] = decision
    if note is not None:
        target_row["not"] = note

    bak = csv_path.with_name(csv_path.name + ".bak")
    shutil.copy2(csv_path, bak)
    tmp = csv_path.with_name(f".{csv_path.name}.tmp.{os.getpid()}")
    with tmp.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    os.replace(tmp, csv_path)
    return {"ok": True, "take": take_id, "karar": decision}


def save_mix_plan(slug: str, mix_plan: dict[str, Any]) -> dict[str, Any]:
    film_dir = get_project_dir(slug)
    mix_path = film_dir / "06_ses" / "mix" / "mix.json"
    atomic_write_json(mix_path, mix_plan)
    return {"ok": True}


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


# ---------------------------------------------------------------- plan sirasi (surukle-birak)
ORDER_BACKUP_GLOB = "shotlist.json.bak-*"
ORDER_BACKUP_KEEP = 10
ORDER_MARKER = ".gui_sira_degisti"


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
    return {"undo_available": bool(_order_backups(previz)),
            "order_changed_at": marker.stat().st_mtime if marker.exists() else None}


def link_shots(slug: str, links: list[dict[str, Any]]) -> list[str]:
    """Writes location/time/characters ids into shots; every id must exist in the saved continuity.json."""
    film_dir = get_project_dir(slug)
    cont = json.loads((film_dir / "continuity.json").read_text(encoding="utf-8")) \
        if (film_dir / "continuity.json").exists() else {}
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
        shutil.copy2(sl_path, sl_path.with_name("shotlist.json.bak"))
        atomic_write_json(sl_path, {**sl, "shots": [{**s, **changes.get(s.get("id"), {})} for s in sl["shots"]]})
    return sorted(changes)
