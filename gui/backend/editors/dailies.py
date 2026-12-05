"""Editors for dailies takes, edit clip syncing, mix plan, and music cues."""

from __future__ import annotations

import csv
import datetime as dt
import json
import os
import re
import shutil
from pathlib import Path
from typing import Any

from fastapi import HTTPException

from ..guards import get_project_dir
from ..readers import ASPECT_SPECS, _normalize_aspect
from ..readers.production import _mix_surum
from ._io import (
    _file_lock,
    _write_take_log_atomic,
    _write_take_log_unlocked,
    atomic_write_json,
    atomic_write_text_unlocked,
)

TAKE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,120}$")

_KATMAN_RANK = {"kilit": 400.0, "blender": 380.0, "unity": 370.0, "harici": 350.0, "orta": 300.0, "kod": 250.0, "taslak": 100.0}
_KAPI_BONUS = {"GECTI": 100.0, "OK": 100.0, "UYARI": 30.0, "RED": -200.0}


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
            if (
                row is not target_row
                and row.get("shot") == shot
                and row.get("katman") == katman
                and (row.get("karar") or "").upper() == "SECILDI"
            ):
                row["karar"] = "YEDEK"
    target_row["karar"] = decision
    if note is not None:
        target_row["not"] = note

    _write_take_log_atomic(csv_path, fieldnames, rows)
    return {"ok": True, "take": take_id, "karar": decision}


def _trash_root() -> Path:
    return Path(os.environ.get("SINEMA_TRASH_DIR") or (Path.home() / ".Trash")).expanduser()


def _validate_take_id(take_id: str) -> str:
    clean = (take_id or "").strip()
    if not clean or ".." in clean or "/" in clean or "\\" in clean or not TAKE_ID_RE.fullmatch(clean):
        raise HTTPException(status_code=400, detail=f"Gecersiz take kimligi: {take_id!r}")
    return clean


def mark_take_watched(slug: str, take_id: str) -> dict[str, Any]:
    """Marks `izlendi=evet` for a take in 04_cekim/take-log.csv under an exclusive per-file lock."""
    clean_id = _validate_take_id(take_id)
    film_dir = get_project_dir(slug)
    csv_path = film_dir / "04_cekim" / "take-log.csv"
    if not csv_path.exists():
        raise HTTPException(status_code=404, detail="take-log.csv bulunamadi.")

    with _file_lock(csv_path):
        with csv_path.open("r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            fieldnames = list(reader.fieldnames or [])
            rows = list(reader)

        target_row = next((r for r in rows if (r.get("take") or "").strip() == clean_id), None)
        if target_row is None and clean_id.endswith(".mp4"):
            stem = clean_id.removesuffix(".mp4")
            target_row = next((r for r in rows if (r.get("take") or "").strip() == stem), None)
        if target_row is None:
            raise HTTPException(status_code=404, detail=f"Take bulunamadi: {clean_id}")

        if "izlendi" not in fieldnames:
            fieldnames.append("izlendi")
        target_row["izlendi"] = "evet"
        _write_take_log_unlocked(csv_path, fieldnames, rows)
        matched_id = (target_row.get("take") or clean_id).strip()

    return {"ok": True, "take": matched_id, "izlendi": "evet"}


def _move_take_files_to_trash(film_dir: Path, take_id: str, dest_dir: Path) -> list[str]:
    root_res = film_dir.resolve()
    candidates = [
        film_dir / "04_cekim" / "takes" / f"{take_id}.mp4",
        film_dir / "04_cekim" / "sheets" / f"{take_id}.jpg",
    ]
    moved: list[str] = []
    for src in candidates:
        if not src.exists():
            continue
        if not src.resolve().is_relative_to(root_res):
            raise HTTPException(status_code=403, detail="Guvenli proje klasoru disina erisim engellendi.")
        dest_dir.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dest_dir / src.name))
        moved.append(src.name)
    return moved


def delete_take(slug: str, take_id: str) -> dict[str, Any]:
    """Moves a single take's .mp4 + .jpg to Trash and removes its row from take-log.csv atomically."""
    clean_id = _validate_take_id(take_id)
    film_dir = get_project_dir(slug)
    csv_path = film_dir / "04_cekim" / "take-log.csv"
    if not csv_path.exists():
        raise HTTPException(status_code=404, detail="take-log.csv bulunamadi.")

    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    remaining = [r for r in rows if r.get("take") != clean_id]
    if len(remaining) == len(rows):
        raise HTTPException(status_code=404, detail=f"Take bulunamadi: {clean_id}")

    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    dest_dir = _trash_root() / f"{slug}_take_{clean_id}_{stamp}"
    moved = _move_take_files_to_trash(film_dir, clean_id, dest_dir)
    _write_take_log_atomic(csv_path, fieldnames, remaining)
    return {
        "ok": True,
        "deleted": clean_id,
        "moved_files": moved,
        "trash_dir": str(dest_dir) if moved else None,
    }


def purge_rejected_takes(slug: str) -> dict[str, Any]:
    """Moves all RED-voted takes' .mp4 + .jpg to Trash and removes their rows from take-log.csv."""
    film_dir = get_project_dir(slug)
    csv_path = film_dir / "04_cekim" / "take-log.csv"
    if not csv_path.exists():
        return {"ok": True, "purged_count": 0, "purged_takes": [], "trash_dir": None}

    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    red_takes: list[str] = []
    remaining: list[dict[str, str]] = []
    for row in rows:
        if (row.get("karar") or "").strip().upper() == "RED":
            tid = (row.get("take") or "").strip()
            if tid:
                red_takes.append(tid)
        else:
            remaining.append(row)

    if not red_takes:
        return {"ok": True, "purged_count": 0, "purged_takes": [], "trash_dir": None}

    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    dest_dir = _trash_root() / f"{slug}_red_{stamp}"
    moved_all: list[str] = []
    for tid in red_takes:
        if TAKE_ID_RE.fullmatch(tid) and ".." not in tid:
            moved_all.extend(_move_take_files_to_trash(film_dir, tid, dest_dir))

    _write_take_log_atomic(csv_path, fieldnames, remaining)
    return {
        "ok": True,
        "purged_count": len(red_takes),
        "purged_takes": red_takes,
        "trash_dir": str(dest_dir) if moved_all else None,
    }


def save_mix_plan(slug: str, mix_plan: dict[str, Any]) -> dict[str, Any]:
    film_dir = get_project_dir(slug)
    mix_path = film_dir / "06_ses" / "mix" / "mix.json"
    with _file_lock(mix_path):
        atomic_write_text_unlocked(mix_path, json.dumps(mix_plan, ensure_ascii=False, indent=2) + "\n")
    return {"ok": True}


MIX_BUSES = ("dialogue", "music", "effects", "ambience", "foley")
_BUS_VARSAYILAN = {"gain_db": 0.0, "mute": False, "solo": False}
MASTER_BUS = "master"  # ana cikis kanali: render sonunda uygulanir (mix.py master_ayar)
_MASTER_VARSAYILAN = {"gain_db": 0.0, "mute": False}


def save_mix_bus_state(slug: str, bus: str, degisiklik: dict[str, Any]) -> dict[str, Any]:
    """mix.json `bus_durum[bus]` icine kanal seviyesi / sessiz / solo yazar; verilmeyen alanlar ve katmanlar korunur."""
    if bus == MASTER_BUS:
        if "solo" in degisiklik:
            raise HTTPException(status_code=422, detail="Ana cikis kanalinda solo yok; yalniz seviye ve sessiz.")
        varsayilan = _MASTER_VARSAYILAN
    elif bus in MIX_BUSES:
        varsayilan = _BUS_VARSAYILAN
    else:
        raise HTTPException(status_code=404, detail=f"Bilinmeyen ses kanali: {bus}")
    film_dir = get_project_dir(slug)
    mix_path = film_dir / "06_ses" / "mix" / "mix.json"
    with _file_lock(mix_path):
        plan: dict[str, Any] = {}
        if mix_path.exists():
            try:
                okunan = json.loads(mix_path.read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                raise HTTPException(status_code=409, detail="Miks plani okunamadi; once plani duzeltin.") from exc
            plan = okunan if isinstance(okunan, dict) else {}
        tum = plan.get("bus_durum") if isinstance(plan.get("bus_durum"), dict) else {}
        onceki = tum.get(bus) if isinstance(tum.get(bus), dict) else {}
        yeni = {**varsayilan, **{k: onceki[k] for k in varsayilan if k in onceki}, **degisiklik}
        atomic_write_text_unlocked(
            mix_path,
            json.dumps({**plan, "bus_durum": {**tum, bus: yeni}}, ensure_ascii=False, indent=2) + "\n",
        )
    return {"ok": True}


def _find_best_project_audio(film_dir: Path) -> str | None:
    """Finds the best available rendered audio/music track for edit.json `ses` auto-wiring."""
    mix_dir = film_dir / "06_ses" / "mix"
    if (mix_dir / "mix_youtube_14lufs.wav").is_file():
        return "06_ses/mix/mix_youtube_14lufs.wav"
    if mix_dir.is_dir():
        mixes = sorted(mix_dir.glob("mix-v*.wav"), key=_mix_surum, reverse=True)
        if mixes:
            return f"06_ses/mix/{mixes[0].name}"
    for rel in ("06_ses/muzik/MX_tam.wav", "06_ses/muzik/MX_tam_sculpted.wav"):
        if (film_dir / rel).is_file():
            return rel
    for cand in (film_dir / "06_ses" / "cue_sheet.json", film_dir / "06_ses" / "muzik" / "cue_sheet.json"):
        if cand.is_file():
            try:
                cues = json.loads(cand.read_text(encoding="utf-8")).get("cues") or []
            except ValueError:
                cues = []
            for cue in cues:
                sel = cue.get("secili")
                if sel and (film_dir / sel).is_file():
                    return sel
    return None


def sync_edit_clips_from_selected(
    slug: str,
    force: bool = False,
    mute_clip_audio: bool | None = None,
) -> dict[str, Any]:
    """Populates 05_kurgu/edit.json `klipler` from Dailies SECILDI takes and auto-wires audio/music + clip mute."""
    film_dir = get_project_dir(slug)
    edit_path = film_dir / "05_kurgu" / "edit.json"
    sl_path = film_dir / "03_previz" / "shotlist.json"
    csv_path = film_dir / "04_cekim" / "take-log.csv"

    sl = json.loads(sl_path.read_text(encoding="utf-8")) if sl_path.exists() else {}
    fps = int(sl.get("fps") or 24)
    aspect_key = _normalize_aspect(sl.get("aspect") or sl.get("aspect_ratio"))
    preview_res = ASPECT_SPECS.get(aspect_key, ASPECT_SPECS["16:9"])["preview_res"]
    res = [int(x) for x in preview_res.split("x")]

    with _file_lock(edit_path):
        edit_data: dict[str, Any] = {}
        if edit_path.exists():
            try:
                loaded = json.loads(edit_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                raise HTTPException(
                    status_code=409,
                    detail="Kurgu dosyasi bozuk; uzerine yazilmadi. Dosyayi kontrol edip yeniden yukleyin.",
                ) from exc
            if not isinstance(loaded, dict):
                raise HTTPException(
                    status_code=409,
                    detail="Kurgu dosyasi bozuk; uzerine yazilmadi. Dosyayi kontrol edip yeniden yukleyin.",
                )
            edit_data = loaded
        if not edit_data:
            edit_data = {"fps": fps, "baslik": slug.upper(), "cozunurluk": res, "klipler": [], "ses": []}

        existing = edit_data.get("klipler") or []
        changed = False

        if not existing or force:
            selected_by_shot: dict[str, str] = {}
            if csv_path.exists():
                with csv_path.open("r", encoding="utf-8", newline="") as f:
                    for row in csv.DictReader(f):
                        if (row.get("karar") or "").strip().upper() == "SECILDI":
                            sid = (row.get("shot") or "").strip()
                            take = (row.get("take") or "").strip()
                            if sid and take:
                                selected_by_shot[sid] = take

            ordered_ids = [s.get("id") for s in sl.get("shots", []) if s.get("id")]
            for sid in selected_by_shot:
                if sid not in ordered_ids:
                    ordered_ids.append(sid)

            klipler = [
                {"shot": sid, "take": f"04_cekim/takes/{selected_by_shot[sid]}.mp4"}
                for sid in ordered_ids
                if sid in selected_by_shot
            ]
            if klipler:
                edit_data["klipler"] = klipler
                changed = True

        # Auto-wire audio/music track when `ses` is empty
        if not (edit_data.get("ses") or []):
            best_audio = _find_best_project_audio(film_dir)
            if best_audio:
                edit_data["ses"] = [{"dosya": best_audio, "at": 0.0, "rol": "music", "gain_db": 0}]
                changed = True

        # Mute AI clip audio by default when music/mix is attached, or honor explicit mute_clip_audio toggle
        if mute_clip_audio is True:
            if edit_data.get("klip_sesi_db", 0) is not None:
                edit_data["klip_sesi_db"] = None
                changed = True
        elif mute_clip_audio is False:
            if edit_data.get("klip_sesi_db") is None or "klip_sesi_db" not in edit_data:
                edit_data["klip_sesi_db"] = 0
                changed = True
        elif (edit_data.get("ses") or []) and "klip_sesi_db" not in edit_data:
            edit_data["klip_sesi_db"] = None
            changed = True

        if changed:
            edit_data.setdefault("fps", fps)
            edit_data.setdefault("baslik", slug.upper())
            edit_data.setdefault("cozunurluk", res)
            atomic_write_text_unlocked(edit_path, json.dumps(edit_data, ensure_ascii=False, indent=2) + "\n")

    return {"ok": True, "synced": changed, "clip_count": len(edit_data.get("klipler") or [])}


def recommend_dailies_takes(slug: str, force: bool = False) -> dict[str, Any]:
    """Scores takes per shot (layer > gate > lower noise) and marks top take SECILDI."""
    film_dir = get_project_dir(slug)
    csv_path = film_dir / "04_cekim" / "take-log.csv"
    if not csv_path.exists():
        return {"ok": True, "selected_count": 0, "selected": {}}

    def _score(idx: int, row: dict[str, str]) -> float:
        kat = (row.get("katman") or "").strip().lower()
        kapi = (row.get("kapi") or "").strip().upper()
        base = _KATMAN_RANK.get(kat, 50.0) + _KAPI_BONUS.get(kapi, 0.0)
        try:
            gurultu = float(row.get("gurultu") or "")
            base += max(0.0, 20.0 - gurultu)
        except ValueError:
            pass
        return base + idx * 0.01

    selected: dict[str, str] = {}
    with _file_lock(csv_path):
        if not csv_path.exists():
            return {"ok": True, "selected_count": 0, "selected": {}}
        with csv_path.open("r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            fieldnames = list(reader.fieldnames or [])
            rows = list(reader)

        by_shot: dict[str, list[tuple[int, dict[str, str]]]] = {}
        for idx, row in enumerate(rows):
            sid = (row.get("shot") or "").strip()
            if sid:
                by_shot.setdefault(sid, []).append((idx, row))

        changed = False
        for sid, items in by_shot.items():
            has_sel = any((r.get("karar") or "").strip().upper() == "SECILDI" for _, r in items)
            if has_sel and not force:
                continue
            uygun = [
                (idx, r)
                for idx, r in items
                if (r.get("kapi") or "").strip().upper() != "RED"
                and (r.get("karar") or "").strip().upper() != "RED"
            ]
            if not uygun:
                continue
            _best_idx, best_row = max(uygun, key=lambda pair: _score(pair[0], pair[1]))
            for _, r in items:
                if r is best_row:
                    if (r.get("karar") or "").strip().upper() != "SECILDI":
                        r["karar"] = "SECILDI"
                        changed = True
                    selected[sid] = r.get("take", "")
                elif (r.get("karar") or "").strip().upper() == "SECILDI":
                    r["karar"] = "YEDEK"
                    changed = True

        if changed:
            _write_take_log_unlocked(csv_path, fieldnames, rows)
    return {"ok": True, "selected_count": len(selected), "selected": selected}


def auto_plan_music(slug: str) -> dict[str, Any]:
    """Creates sensible 06_ses/score_plan.json + 06_ses/cue_sheet.json from Brief/shotlist if missing."""
    film_dir = get_project_dir(slug)
    ses_dir = film_dir / "06_ses"
    ses_dir.mkdir(parents=True, exist_ok=True)
    sl_path = film_dir / "03_previz" / "shotlist.json"
    sl = json.loads(sl_path.read_text(encoding="utf-8")) if sl_path.exists() else {}
    shots = sl.get("shots") or []
    fps = int(sl.get("fps") or 24)
    total_s = round(sum(float(s.get("duration_s") or 3.0) for s in shots) or 35.0, 1)

    brief_path = film_dir / "00_brief" / "brief.md"
    brief_txt = brief_path.read_text(encoding="utf-8", errors="replace") if brief_path.exists() else ""
    muzik_line = ""
    for ln in brief_txt.splitlines():
        if re.match(r"^-\s*m[uü]zik", ln.strip(), re.IGNORECASE):
            muzik_line = ln.split(":", 1)[1].strip().rstrip(":").strip()
            break

    created: list[str] = []
    sp_path = ses_dir / "score_plan.json"
    if not sp_path.exists():
        sp_data = {
            "film": slug,
            "felsefe": muzik_line or "Minimal modern cinematic score, clean mix with space for voiceover",
            "palet": muzik_line or "minimal modern synth pulse, warm acoustic bass, subtle percussion, clean stereo",
            "temalar": {
                "A": {
                    "ad": "Ana Tema",
                    "motif": "D4 F4 A4 G4",
                    "akorlar": "Dm - Bb - F - C",
                    "bpm": 96,
                    "ton": "D minor",
                }
            },
        }
        atomic_write_json(sp_path, sp_data)
        created.append("06_ses/score_plan.json")

    cs_path = ses_dir / "cue_sheet.json"
    if not cs_path.exists():
        cs_data = {
            "fps": fps,
            "cues": [
                {
                    "id": "1M1",
                    "tema": "A",
                    "sahne": "Tam film",
                    "gorev": muzik_line or "Ana film akisi muzigi",
                    "prompt": muzik_line or "minimal modern cinematic pulse, crisp production, no vocals, instrumental",
                    "giris": 0.0,
                    "cikis": total_s,
                    "bpm": 96,
                    "meter": "4/4",
                    "keyscale": "D minor",
                    "hit": [],
                    "vo": [],
                    "adaylar": [],
                }
            ],
        }
        atomic_write_json(cs_path, cs_data)
        created.append("06_ses/cue_sheet.json")

    return {"ok": True, "created": created}


def update_music_cue(slug: str, cue_id: str, patch: dict[str, Any]) -> dict[str, Any]:
    """Updates editable fields of a cue in 06_ses/cue_sheet.json atomically."""
    film_dir = get_project_dir(slug)
    cs_path = film_dir / "06_ses" / "cue_sheet.json"
    if not cs_path.exists():
        alt = film_dir / "06_ses" / "muzik" / "cue_sheet.json"
        if alt.exists():
            cs_path = alt
        else:
            raise HTTPException(status_code=404, detail="cue_sheet.json bulunamadi.")
    data = json.loads(cs_path.read_text(encoding="utf-8"))
    cue = next((c for c in data.get("cues", []) if c.get("id") == cue_id), None)
    if cue is None:
        raise HTTPException(status_code=404, detail=f"Cue bulunamadi: {cue_id}")

    for key in ("prompt", "bpm", "keyscale", "giris", "cikis", "palet", "gorev"):
        if key in patch and patch[key] is not None:
            cue[key] = patch[key]

    atomic_write_json(cs_path, data)
    return {"ok": True, "cue_id": cue_id}
