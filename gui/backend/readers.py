"""Read-only parsers for Filmler/<slug>/ files and sinema-studyo queue/state metadata."""

from __future__ import annotations

import csv
import json
import os
import re
import struct
import subprocess
from pathlib import Path
from typing import Any

from .config import (
    FILMLER_DIR,
    H3_FORBIDDEN_TERRITORIES,
    HOMEBREW_BIN,
    QUEUE_DUR_FILE,
    QUEUE_FILE,
)
from .guards import get_project_dir, resolve_project_path
from .telemetry import is_fsq_available

ASPECT_SPECS = {
    "21:9": {
        "keyframe_res": "1344x576",
        "keyframe_taslak_res": "768x320",
        "keyframe_orta_res": "1152x480",
        "master_res": "3840x1608",
        "master_preset": "youtube_4k_21x9",
        "preview_res": "1920x804",
    },
    "16:9": {
        "keyframe_res": "1344x768",
        "keyframe_taslak_res": "640x384",
        "keyframe_orta_res": "960x544",
        "master_res": "3840x2160",
        "master_preset": "youtube_4k",
        "preview_res": "1920x1080",
    },
    "9:16": {
        "keyframe_res": "768x1344",
        "keyframe_taslak_res": "384x640",
        "keyframe_orta_res": "544x960",
        "master_res": "2160x3840",
        "master_preset": "youtube_4k_9x16",
        "preview_res": "1080x1920",
    },
}

_WAVEFORM_CACHE: dict[tuple[str, float, int], dict[str, Any]] = {}


def _read_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _normalize_aspect(raw: str | None) -> str:
    s = str(raw or "").strip()
    if "21" in s:
        return "21:9"
    if "9:16" in s or "9x16" in s.lower():
        return "9:16"
    return "16:9"


def _normalize_territory(raw: Any) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, str):
        parts = re.split(r"[,;/\s]+", raw)
    elif isinstance(raw, (list, tuple, set)):
        parts = [str(x) for x in raw]
    else:
        parts = [str(raw)]
    return [p.strip().upper() for p in parts if p and p.strip()]


def _count_brief_lines(brief_path: Path) -> int:
    if not brief_path.exists():
        return 0
    count = 0
    for line in brief_path.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or s.startswith(">") or s.endswith(":") or s.endswith(":**"):
            continue
        if "{{" in s:
            continue
        val = s.split(":", 1)[1].strip().strip("*").strip() if ":" in s else s
        if not val or (val.startswith("(") and val.endswith(")")):
            continue
        count += 1
    return count


def _read_take_log_rows(film_dir: Path) -> list[dict[str, str]]:
    csv_path = film_dir / "04_cekim" / "take-log.csv"
    if not csv_path.exists():
        return []
    try:
        with csv_path.open("r", encoding="utf-8", newline="") as f:
            return [dict(row) for row in csv.DictReader(f)]
    except Exception:
        return []


def _parse_state_md(film_dir: Path) -> dict[str, Any]:
    state_path = film_dir / "STATE.md"
    stages: list[dict[str, str]] = []
    skipped: list[str] = []
    gpu_hours = 0.0
    title = film_dir.name.upper()
    h3_gate_msg = ""

    if state_path.exists():
        txt = state_path.read_text(encoding="utf-8", errors="replace")
        m_title = re.search(r"^#\s*STATE:\s*(.+)$", txt, re.MULTILINE)
        if m_title:
            title = m_title.group(1).strip()
        m_auto = re.search(
            r"<!-- otomatik:baslangic -->(.*?)<!-- otomatik:bitis -->",
            txt,
            re.DOTALL,
        )
        block = m_auto.group(1) if m_auto else txt
        for line in block.splitlines():
            s = line.strip()
            if s.startswith("|") and not s.startswith("|---") and not s.startswith("| Asama") and not s.startswith("| #"):
                cols = [c.strip() for c in s.strip("|").split("|")]
                if len(cols) >= 3 and re.match(r"^\d+\s", cols[0]):
                    stages.append({
                        "key": cols[0],
                        "status": cols[1],
                        "evidence": cols[2],
                    })
                    if cols[1].upper() == "ATLANDI":
                        skipped.append(cols[0])
            m_gpu = re.search(r"Toplam olculen GPU suresi.*?:\s*([\d.]+)", s)
            if m_gpu:
                gpu_hours = float(m_gpu.group(1))
            m_h3 = re.search(r"\*\*H3 KAPISI:\s*(.+?)\*\*", s)
            if m_h3:
                h3_gate_msg = m_h3.group(1).strip()

    current_stage = next((s["key"] for s in stages if s["status"] == "SIRADAKI"), None)
    if not current_stage and stages:
        current_stage = stages[-1]["key"]

    return {
        "title": title,
        "stages": stages,
        "skipped_stages": skipped,
        "current_stage": current_stage or "0 Brief",
        "gpu_hours_total": gpu_hours,
        "h3_gate_msg": h3_gate_msg,
    }


def film_uses_h3(shotlist: dict[str, Any]) -> bool:
    """Filmde MiniMax H3 ile uretilecek plan var mi (plani olmayan yeni film varsayilan olarak H3 sayilir)."""
    shots = shotlist.get("shots", [])
    return any(s.get("engine", "h3") == "h3" for s in shots) if shots else True


def _check_gates(film_dir: Path, shotlist: dict[str, Any]) -> tuple[str, str]:
    brief_path = film_dir / "00_brief" / "brief.md"
    brief_lines = _count_brief_lines(brief_path)
    brief_err = ""
    if brief_lines < 5:
        brief_err = f"Brief eksik ({brief_lines}/5 satir); cekim oncesi doldurulmali."

    uses_h3 = film_uses_h3(shotlist)
    h3_err = ""
    if uses_h3:
        territories = _normalize_territory(shotlist.get("territory"))
        forbidden = sorted(set(territories) & H3_FORBIDDEN_TERRITORIES)
        if not territories:
            h3_err = "Gosterim bolgesi (territory) bos: H3 icin TR vb. izinli bolge tanimlanmali."
        elif forbidden:
            h3_err = f"Yasakli H3 bolgesi: {', '.join(forbidden)} (AB, UK, KR, ABD yasakli)."
        elif shotlist.get("h3_lisans_kabul") is not True:
            h3_err = "MiniMax H3 Community License V.4 kullanici tarafindan onaylanmali."
    return brief_err, h3_err


def _dir_size_bytes(root: Path) -> int:
    """Fast recursive file size sum (skips symlinks, ignores transient OSError)."""
    total = 0
    stack = [root]
    while stack:
        cur = stack.pop()
        try:
            with os.scandir(cur) as it:
                for entry in it:
                    try:
                        if entry.is_symlink():
                            continue
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(Path(entry.path))
                        else:
                            total += entry.stat(follow_symlinks=False).st_size
                    except OSError:
                        continue
        except OSError:
            continue
    return total


def _with_display_titles(projects: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Ayni baslikli filmlere (kopya/versiyon) slug eklenir; benzersiz basliklar oldugu gibi kalir."""
    sayac: dict[str, int] = {}
    for p in projects:
        sayac[p["title"]] = sayac.get(p["title"], 0) + 1
    return [{**p, "display_title": f"{p['title']} ({p['slug']})" if sayac[p["title"]] > 1 else p["title"]} for p in projects]


def _project_updated_at(film_dir: Path) -> int:
    """Proje klasoru ve ana durum/uretim dosyalarinin en yeni mtime degeri (epoch sn)."""
    candidates = (
        film_dir,
        film_dir / "STATE.md",
        film_dir / "00_brief" / "brief.md",
        film_dir / "continuity.json",
        film_dir / "03_previz" / "shotlist.json",
        film_dir / "05_kurgu" / "edit.json",
    )
    latest = 0.0
    for p in candidates:
        try:
            if p.exists():
                latest = max(latest, p.stat().st_mtime)
        except OSError:
            continue
    return int(latest)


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


def list_projects() -> list[dict[str, Any]]:
    if not FILMLER_DIR.exists():
        return []
    projects: list[dict[str, Any]] = []
    for entry in sorted(FILMLER_DIR.iterdir(), key=lambda p: p.name.lower()):
        if not entry.is_dir() or entry.name.startswith(".") or entry.name.startswith("_"):
            continue
        shotlist = _read_json(entry / "03_previz" / "shotlist.json", {}) or {}
        state_info = _parse_state_md(entry)
        takes = _read_take_log_rows(entry)
        selected_shots = {r.get("shot") for r in takes if (r.get("karar") or "").upper() == "SECILDI"}
        aspect = _normalize_aspect(shotlist.get("aspect"))
        brief_err, h3_err = _check_gates(entry, shotlist)
        projects.append({
            "slug": entry.name,
            "title": state_info["title"] or entry.name.upper(),
            "aspect": aspect,
            "aspect_specs": ASPECT_SPECS[aspect],
            "fps": int(shotlist.get("fps") or 24),
            "territory": _normalize_territory(shotlist.get("territory")),
            "h3_lisans_kabul": shotlist.get("h3_lisans_kabul") is True,
            "shot_count": len(shotlist.get("shots", [])),
            "take_count": len(takes),
            "selected_takes_count": len(selected_shots),
            "current_stage": state_info["current_stage"],
            "skipped_stages": state_info["skipped_stages"],
            "gpu_hours_total": state_info["gpu_hours_total"],
            "brief_gate_error": brief_err,
            "h3_gate_error": h3_err,
            "disk_bytes": _dir_size_bytes(entry),
            "updated_at": _project_updated_at(entry),
        })
    projects.sort(key=lambda p: (-p["updated_at"], p["slug"].lower()))
    return _with_display_titles(projects)


def read_project_state(slug: str) -> dict[str, Any]:
    film_dir = get_project_dir(slug)
    shotlist = _read_json(film_dir / "03_previz" / "shotlist.json", {}) or {}
    state_info = _parse_state_md(film_dir)
    brief_err, h3_err = _check_gates(film_dir, shotlist)
    aspect = _normalize_aspect(shotlist.get("aspect"))
    takes = _read_take_log_rows(film_dir)
    cue_sheet = _find_cue_sheet(film_dir)
    cues = cue_sheet.get("cues", [])
    k4 = list((film_dir / "08_teslim" / "4k").glob("*.mp4")) if (film_dir / "08_teslim" / "4k").exists() else []
    masters = list((film_dir / "08_teslim" / "masters").glob("*")) if (film_dir / "08_teslim" / "masters").exists() else []
    edit_json = _read_json(film_dir / "05_kurgu" / "edit.json", {}) or {}
    mix_dir = film_dir / "06_ses" / "mix"
    mix_wavs = sorted(mix_dir.glob("mix-v*.wav")) if mix_dir.exists() else []
    selected_cues = [c for c in cues if c.get("secili")]
    license_exists = (film_dir / "08_teslim" / "LICENSE_REPORT.md").exists()

    backend_map = {s["key"].split(" ", 1)[0]: s for s in state_info["stages"]}

    def _status_for(idx_key: str, fallback: str = "bekliyor") -> dict[str, str]:
        row = backend_map.get(idx_key)
        if row:
            return {"status": row["status"], "evidence": row["evidence"]}
        return {"status": fallback, "evidence": ""}

    # Map backend stages + domain reality into the 10-stage director stepper
    s0 = _status_for("0")
    s1 = _status_for("1")
    s2 = _status_for("2")
    s4 = _status_for("4")
    s5 = _status_for("5")
    s6 = _status_for("6")
    s7 = _status_for("7")

    music_done = bool(selected_cues) and (film_dir / "06_ses" / "muzik" / "MX_tam.wav").exists()
    music_status = "tamam" if music_done else ("SIRADAKI" if cues else "bekliyor")
    music_ev = (
        f"{len(selected_cues)}/{len(cues)} cue kilitli"
        if cues
        else "Henuz cue yok"
    )

    audio_done = bool(mix_wavs)
    audio_status = "tamam" if audio_done else ("SIRADAKI" if (film_dir / "06_ses" / "mix" / "mix.json").exists() else "bekliyor")
    audio_ev = f"{len(mix_wavs)} miks surumu" if mix_wavs else "Miks bekleniyor"

    gui_stages = [
        {
            "id": "brief",
            "index": 1,
            "name": "Brief ve Lisans",
            "status": s0["status"],
            "meta": s0["evidence"] or "Proje amaci ve bolge",
        },
        {
            "id": "mimari",
            "index": 2,
            "name": "Mimari ve Gorunum",
            "status": s2["status"] if s2["status"] == "tamam" else s1["status"],
            "meta": s2["evidence"] or s1["evidence"] or "Karakter ve mekan kilidi",
        },
        {
            "id": "storyboard",
            "index": 3,
            "name": "Storyboard ve Kareler",
            "status": s4["status"],
            "meta": s4["evidence"] or f"{len(shotlist.get('shots', []))} plan",
        },
        {
            "id": "besteci",
            "index": 4,
            "name": "Besteci (Music-First)",
            "status": music_status,
            "meta": music_ev,
        },
        {
            "id": "ses",
            "index": 5,
            "name": "Ses ve Miks (-14 LUFS)",
            "status": audio_status,
            "meta": audio_ev,
        },
        {
            "id": "cekim",
            "index": 6,
            "name": "Cekim ve Gece Kuyrugu",
            "status": s5["status"],
            "meta": s5["evidence"] or f"{len(takes)} take",
        },
        {
            "id": "dailies",
            "index": 7,
            "name": "Dailies ve Secim",
            "status": "tamam" if any((r.get("karar") or "").upper() == "SECILDI" for r in takes) else ("SIRADAKI" if takes else "bekliyor"),
            "meta": f"{len(takes)} kayit" if takes else "Henuz cekim yok",
        },
        {
            "id": "kurgu",
            "index": 8,
            "name": "Kurgu ve Kinetik",
            "status": s6["status"],
            "meta": s6["evidence"] or f"{len(edit_json.get('klipler', []))} klip",
        },
        {
            "id": "master",
            "index": 9,
            "name": "4K Rec.709 Master",
            "status": s7["status"],
            "meta": f"{len(k4)} 4K klip · {len(masters)} master",
        },
        {
            "id": "lisans",
            "index": 10,
            "name": "Lisans ve Teslim",
            "status": "tamam" if license_exists else "bekliyor",
            "meta": "Rapor hazir" if license_exists else "Rapor uretilmedi",
        },
    ]

    onaylar_raw = (_read_json(film_dir / "onaylar.json", {}) or {}).get("onaylar") or {}
    hikaye_raw = _read_json(film_dir / "02_senaryo" / "hikaye.json", {}) or {}
    approval_kaynak: dict[str, str] = {}
    if isinstance(onaylar_raw.get("storyboard"), dict):
        approval_kaynak["storyboard"] = onaylar_raw["storyboard"].get("kaynak") or "yonetmen"
    for h_key in ("sinopsis", "senaryo"):
        onay_obj = (hikaye_raw.get(h_key) or {}).get("onay")
        if isinstance(onay_obj, dict):
            approval_kaynak[h_key] = onay_obj.get("kaynak") or "yonetmen"

    return {
        "slug": slug,
        "title": state_info["title"],
        "aspect": aspect,
        "aspect_specs": ASPECT_SPECS[aspect],
        "fps": int(shotlist.get("fps") or 24),
        "territory": _normalize_territory(shotlist.get("territory")),
        "h3_lisans_kabul": shotlist.get("h3_lisans_kabul") is True,
        "backend_stages": state_info["stages"],
        "gui_stages": gui_stages,
        "skipped_stages": state_info["skipped_stages"],
        "gpu_hours_total": state_info["gpu_hours_total"],
        "brief_gate_error": brief_err,
        "h3_gate_error": h3_err or state_info["h3_gate_msg"],
        "approval_kaynak": approval_kaynak,
    }


def read_brief(slug: str) -> dict[str, Any]:
    film_dir = get_project_dir(slug)
    brief_path = film_dir / "00_brief" / "brief.md"
    shotlist = _read_json(film_dir / "03_previz" / "shotlist.json", {}) or {}
    content = brief_path.read_text(encoding="utf-8", errors="replace") if brief_path.exists() else ""
    brief_err, h3_err = _check_gates(film_dir, shotlist)
    anlatim_path = film_dir / "00_brief" / "anlatim.md"
    return {
        "slug": slug,
        "brief_md": content,
        "anlatim": anlatim_path.read_text(encoding="utf-8", errors="replace") if anlatim_path.exists() else "",
        "content_line_count": _count_brief_lines(brief_path),
        "territory": _normalize_territory(shotlist.get("territory")),
        "h3_lisans_kabul": shotlist.get("h3_lisans_kabul") is True,
        "h3_gerekli": film_uses_h3(shotlist),
        "aspect": _normalize_aspect(shotlist.get("aspect")),
        "fps": int(shotlist.get("fps") or 24),
        "brief_gate_error": brief_err,
        "h3_gate_error": h3_err,
    }


def read_continuity(slug: str) -> dict[str, Any]:
    film_dir = get_project_dir(slug)
    cont_path = film_dir / "continuity.json"
    data = _read_json(cont_path, {}) or {}
    return {
        "slug": slug,
        "continuity": data,
    }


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


def read_storyboard(slug: str) -> dict[str, Any]:
    film_dir = get_project_dir(slug)
    shotlist = _read_json(film_dir / "03_previz" / "shotlist.json", {"shots": []}) or {"shots": []}
    gates_store = _read_json(film_dir / "03_previz" / ".gui_gates.json", {}) or {}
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
        kontrol_gerekli = shot.get("keyframe_kontrol") == "gerekli"
        default_gate = has_kf and not kontrol_gerekli
        gates = {
            "bakis_yonu": False if kontrol_gerekli else bool(saved_gate.get("bakis_yonu", default_gate)),
            "anatomi": False if kontrol_gerekli else bool(saved_gate.get("anatomi", default_gate)),
            "fizik": False if kontrol_gerekli else bool(saved_gate.get("fizik", default_gate)),
        }
        takes_dir = film_dir / "04_cekim" / "takes"
        kod_mp4s = sorted(
            takes_dir.glob(f"{sid}__kod__*.mp4"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        ) if takes_dir.is_dir() else []
        latest_kod_mp4 = str(kod_mp4s[0].relative_to(film_dir)).replace("\\", "/") if kod_mp4s else None
        shots_out.append({
            "id": sid,
            "scene": shot.get("scene"),
            "priority": shot.get("priority", "ESSENTIAL"),
            "engine": shot.get("engine", "h3"),
            "kod_sablon": shot.get("kod_sablon") or shot.get("sablon") or "pafta",
            "mimari": dict(shot.get("mimari") or {}),
            "sahne3d": dict(shot.get("sahne3d") or {}),
            "yazi": dict(shot.get("yazi") or {}),
            "latest_kod_mp4": latest_kod_mp4,
            "kod_take_count": len(kod_mp4s),
            "keyframe_kontrol": shot.get("keyframe_kontrol") or "",
            "keyframe_denetim": dict(shot.get("keyframe_denetim") or {}),
            "size": shot.get("size", ""),
            "angle": shot.get("angle", ""),
            "move": shot.get("move", ""),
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


def _find_cue_sheet(film_dir: Path) -> dict[str, Any]:
    for cand in (
        film_dir / "06_ses" / "cue_sheet.json",
        film_dir / "06_ses" / "muzik" / "cue_sheet.json",
    ):
        if cand.exists():
            return _read_json(cand, {"cues": []}) or {"cues": []}
    return {"cues": []}


def read_music(slug: str) -> dict[str, Any]:
    film_dir = get_project_dir(slug)
    cue_sheet = _find_cue_sheet(film_dir)
    score_plan = _read_json(film_dir / "06_ses" / "score_plan.json", {}) or {}
    mx_tam = film_dir / "06_ses" / "muzik" / "MX_tam.wav"
    mx_sculpted = film_dir / "06_ses" / "muzik" / "MX_tam_sculpted.wav"

    cues_out: list[dict[str, Any]] = []
    for cue in cue_sheet.get("cues", []):
        cid = cue.get("id", "1M1")
        qc_path = film_dir / "06_ses" / "muzik" / "cues" / cid / "qc.json"
        qc_list = _read_json(qc_path, []) or []
        qc_by_file = {row.get("dosya"): row for row in qc_list if isinstance(row, dict)}

        adaylar_out: list[dict[str, Any]] = []
        seen_files: set[str] = set()
        raw_cands = list(cue.get("adaylar") or [])
        cue_dir = film_dir / "06_ses" / "muzik" / "cues" / cid
        if cue_dir.exists():
            wav_files = sorted(
                {p for pat in ("aday.wav", "aday_*.wav") for p in cue_dir.glob(pat)},
                key=lambda p: p.name,
            )
            for wav in wav_files:
                rel = f"06_ses/muzik/cues/{cid}/{wav.name}"
                if rel not in raw_cands:
                    raw_cands.append(rel)

        for rel in raw_cands:
            if rel in seen_files:
                continue
            seen_files.add(rel)
            exists = (film_dir / rel).exists()
            qc = qc_by_file.get(rel, {})
            meta = _read_json(film_dir / (rel + ".json"), {}) or {}
            adaylar_out.append({
                "rel_path": rel,
                "name": Path(rel).name,
                "exists": exists,
                "selected": cue.get("secili") == rel,
                "puan": qc.get("puan"),
                "sure": qc.get("sure"),
                "bpm": qc.get("bpm"),
                "tempo_sapma_pct": qc.get("tempo_sapma_%"),
                "hit_hata_ms": qc.get("hit_hata_ms"),
                "ton": qc.get("ton"),
                "ton_uyumu": qc.get("ton_uyumu"),
                "lufs": qc.get("lufs"),
                "lra": qc.get("lra"),
                "tp": qc.get("tp"),
                "vo_band_orani": qc.get("vo_band_orani"),
                "seed": meta.get("seed"),
            })

        cues_out.append({
            "id": cid,
            "sahne": cue.get("sahne", ""),
            "gorev": cue.get("gorev", ""),
            "prompt": cue.get("prompt", ""),
            "palet": cue.get("palet", ""),
            "tema": cue.get("tema") or "A",
            "giris": cue.get("giris", 0.0),
            "cikis": cue.get("cikis", 60.0),
            "bpm": cue.get("bpm"),
            "meter": cue.get("meter", "4/4"),
            "keyscale": cue.get("keyscale", ""),
            "dinamik": cue.get("dinamik", []),
            "hit": cue.get("hit", []),
            "vo": cue.get("vo", []),
            "secili": cue.get("secili"),
            "maket": cue.get("maket"),
            "adaylar": adaylar_out,
        })

    return {
        "slug": slug,
        "fsq_available": is_fsq_available(),
        "mx_tam_rel": "06_ses/muzik/MX_tam.wav" if mx_tam.exists() else None,
        "mx_sculpted_rel": "06_ses/muzik/MX_tam_sculpted.wav" if mx_sculpted.exists() else None,
        "score_plan_present": bool(score_plan),
        "cues": cues_out,
    }


def compute_waveform(slug: str, cue_id: str, rel_file: str | None = None, points: int = 240) -> dict[str, Any]:
    film_dir = get_project_dir(slug)
    music = read_music(slug)
    cue = next((c for c in music["cues"] if c["id"] == cue_id), None)

    target_rel = rel_file
    if not target_rel and cue:
        target_rel = cue.get("secili") or (cue["adaylar"][0]["rel_path"] if cue["adaylar"] else None)
    if not target_rel:
        return {
            "rel_path": None,
            "duration_s": float(cue.get("cikis", 60.0) if cue else 60.0),
            "bpm": float(cue.get("bpm") or 72.0) if cue else 72.0,
            "beats_s": [],
            "bars_s": [],
            "energy_curve": [],
            "sections": [],
            "hit_points": cue.get("hit", []) if cue else [],
            "vo_windows": cue.get("vo", []) if cue else [],
        }

    wav_path = resolve_project_path(slug, target_rel, must_exist=True)
    points = max(60, min(600, int(points)))
    mtime = wav_path.stat().st_mtime
    cache_key = (str(wav_path), mtime, points)
    cached = _WAVEFORM_CACHE.get(cache_key)
    if cached:
        return {
            **cached,
            "hit_points": cue.get("hit", []) if cue else [],
            "vo_windows": cue.get("vo", []) if cue else [],
        }

    import numpy as np

    env = os.environ.copy()
    if HOMEBREW_BIN not in env.get("PATH", ""):
        env["PATH"] = f"{HOMEBREW_BIN}:{env.get('PATH', '')}"

    sr = 22050
    proc = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(wav_path), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
        capture_output=True,
        env=env,
        timeout=20,
    )
    if not proc.stdout:
        raise RuntimeError(f"Ses dosyasi okunamadi: {target_rel}")
    y = np.frombuffer(proc.stdout, dtype=np.float32)
    duration_s = round(len(y) / sr, 3)

    # Downsampled normalized RMS energy curve
    chunk = max(1, len(y) // points)
    trimmed = y[: chunk * points]
    rms = np.sqrt(np.mean(trimmed.reshape(points, chunk) ** 2, axis=1))
    peak = float(np.max(rms)) if len(rms) else 1.0
    if peak < 1e-6:
        peak = 1.0
    curve = [round(float(v / peak), 4) for v in rms]

    # Check cached beats JSON first to stay fast & exact
    beats_json_path = wav_path.with_name(wav_path.stem + "_beats.json")
    beats_data = _read_json(beats_json_path)
    if beats_data and "beats" in beats_data:
        bpm = float(beats_data.get("bpm", 72.0))
        beats_s = [float(b) for b in beats_data.get("beats", [])]
        bars_s = [float(b) for b in beats_data.get("bars", [])]
        sections = beats_data.get("sections", [])
    else:
        bpm = float((cue or {}).get("bpm") or 72.0)
        beat_step = 60.0 / max(30.0, bpm)
        beats_s = [round(i * beat_step, 3) for i in range(int(duration_s / beat_step) + 1)]
        bars_s = beats_s[::4]
        sections = []

    result = {
        "rel_path": target_rel,
        "duration_s": duration_s,
        "bpm": round(bpm, 2),
        "beats_s": beats_s,
        "bars_s": bars_s,
        "energy_curve": curve,
        "sections": sections,
    }
    _WAVEFORM_CACHE[cache_key] = result
    return {
        **result,
        "hit_points": cue.get("hit", []) if cue else [],
        "vo_windows": cue.get("vo", []) if cue else [],
    }


def _sound_timeline(film_dir: Path) -> dict[str, Any]:
    """Kurgu zaman cizelgesindeki ses seridi (edit.json 'ses'): muzik, efekt ve ortam yerlesimleri."""
    edit = _read_json(film_dir / "05_kurgu" / "edit.json", {}) or {}
    layers: list[dict[str, Any]] = []
    for it in edit.get("ses") or []:
        rel = str(it.get("dosya") or "")
        at = float(it.get("at") or 0.0)
        sure = it.get("sure")
        exists = bool(rel) and (film_dir / rel).is_file()
        layers.append({
            "rol": it.get("rol") or "effects", "ad": it.get("ad") or Path(rel).stem, "at": at,
            "sure": float(sure) if sure is not None else None, "gain_db": it.get("gain_db"),
            "kaynak": it.get("kaynak") or "elle", "var": exists, "rel_path": rel if exists else None, "not": it.get("not") or "",
        })
    ends = [x["at"] + (x["sure"] or 0.0) for x in layers]
    return {"katmanlar": layers, "toplam_sn": round(max(ends), 2) if ends else 0.0}


def read_audio(slug: str) -> dict[str, Any]:
    film_dir = get_project_dir(slug)
    sound = _read_json(film_dir / "06_ses" / "sound.json", {"items": []}) or {"items": []}
    mix_plan = _read_json(film_dir / "06_ses" / "mix" / "mix.json", {"sure": 60.0, "katmanlar": []}) or {"sure": 60.0, "katmanlar": []}

    mix_dir = film_dir / "06_ses" / "mix"
    mix_renders = []
    if mix_dir.exists():
        yt_mix = mix_dir / "mix_youtube_14lufs.wav"
        if yt_mix.exists():
            mix_renders.append({"name": yt_mix.name, "rel_path": f"06_ses/mix/{yt_mix.name}"})
        for wav in sorted(mix_dir.glob("mix-v*.wav"), reverse=True):
            mix_renders.append({"name": wav.name, "rel_path": f"06_ses/mix/{wav.name}"})

    stems_dir = film_dir / "06_ses" / "stems"
    stems = []
    if stems_dir.exists():
        for wav in sorted(stems_dir.glob("*.wav")):
            stems.append({"name": wav.name, "rel_path": f"06_ses/stems/{wav.name}"})

    vo_files = []
    for folder_name in ("vo", "vo-t", "vo_v3_t"):
        vdir = film_dir / "06_ses" / folder_name
        if vdir.exists():
            for wav in sorted(vdir.glob("*.wav")):
                vo_files.append({"name": f"{folder_name}/{wav.name}", "rel_path": f"06_ses/{folder_name}/{wav.name}"})

    # Planned effects and ambience (sound.json) with the produced file when it exists, plus wav files nobody planned.
    sfx_items: list[dict[str, Any]] = []
    planned: set[str] = set()
    for it in sound.get("items") or []:
        out = str(it.get("out") or "")
        planned.add(out)
        sfx_items.append({
            "id": it.get("id") or out, "not_tr": it.get("not_tr") or "", "prompt": it.get("prompt") or "", "rol": it.get("rol") or "effects",
            "sure": it.get("sure"), "gain_db": it.get("gain_db"), "yerlesim": it.get("yerlesim") or [], "kaynak": it.get("kaynak") or "elle",
            "olay": it.get("olay"),
            "out": out, "rel_path": out if out and (film_dir / out).is_file() else None,
        })
    sfx_dir = film_dir / "06_ses" / "sfx"
    for wav in sorted(sfx_dir.glob("*.wav")) if sfx_dir.exists() else []:
        rel = f"06_ses/sfx/{wav.name}"
        if rel not in planned:
            sfx_items.append({"id": wav.stem, "not_tr": "", "prompt": "", "rol": "effects", "sure": None, "gain_db": None, "yerlesim": [],
                              "kaynak": "dosya", "out": rel, "rel_path": rel})

    return {
        "slug": slug,
        "sound": sound,
        "sfx_items": sfx_items,
        "mix_plan": mix_plan,
        "timeline": _sound_timeline(film_dir),
        "mix_renders": mix_renders,
        "latest_mix_rel": mix_renders[0]["rel_path"] if mix_renders else None,
        "stems": stems,
        "vo_files": vo_files,
    }


def read_dailies(slug: str) -> dict[str, Any]:
    film_dir = get_project_dir(slug)
    shotlist = _read_json(film_dir / "03_previz" / "shotlist.json", {"shots": []}) or {"shots": []}
    shots_meta = {s["id"]: s for s in shotlist.get("shots", [])}
    rows = _read_take_log_rows(film_dir)

    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        sid = row.get("shot", "")
        take_name = row.get("take", "")
        mp4_rel = f"04_cekim/takes/{take_name}.mp4"
        sheet_rel = f"04_cekim/sheets/{take_name}.jpg"
        item = {
            **row,
            "mp4_rel": mp4_rel if (film_dir / mp4_rel).exists() else None,
            "sheet_rel": sheet_rel if (film_dir / sheet_rel).exists() else None,
        }
        grouped.setdefault(sid, []).append(item)

    groups_out = []
    ordered_ids = [s["id"] for s in shotlist.get("shots", [])]
    for sid in ordered_ids + [k for k in grouped.keys() if k not in ordered_ids]:
        takes = grouped.get(sid, [])
        if not takes and sid not in shots_meta:
            continue
        selected = next((t["take"] for t in takes if (t.get("karar") or "").upper() == "SECILDI"), None)
        groups_out.append({
            "shot_id": sid,
            "purpose": (shots_meta.get(sid) or {}).get("purpose", ""),
            "priority": (shots_meta.get(sid) or {}).get("priority", ""),
            "selected_take": selected,
            "takes": list(reversed(takes)),
        })

    dur_active = (film_dir / "04_cekim" / "DUR").exists()
    return {
        "slug": slug,
        "total_takes": len(rows),
        "dur_active": dur_active,
        "groups": groups_out,
    }


def _find_overlay_shots(film_dir: Path) -> list[str]:
    """Finds shot IDs from shotlist.json that have a PNG sequence dir or PNG file under 03_previz/kod/overlays/."""
    overlays_dir = film_dir / "03_previz" / "kod" / "overlays"
    if not overlays_dir.is_dir():
        return []
    shotlist = _read_json(film_dir / "03_previz" / "shotlist.json", {"shots": []}) or {"shots": []}
    matched: list[str] = []
    for shot in shotlist.get("shots", []):
        sid = str(shot.get("id") or "").strip()
        if not sid:
            continue
        short = sid.split("_")[-1]
        candidates = [sid] if short == sid else [sid, short]
        found = False
        for cand in candidates:
            png_file = overlays_dir / f"{cand}.png"
            seq_dir = overlays_dir / cand
            if png_file.is_file() or (seq_dir.is_dir() and any(seq_dir.glob("*.png"))):
                found = True
                break
        if found:
            matched.append(sid)
    return matched


_STIL_ETIKETLER: dict[str, str] = {
    "fragman-evi": "Fragman Evi (hızlı vurucu)",
    "murch": "Walter Murch (duygusal, nefesli)",
    "schoonmaker": "Thelma Schoonmaker (enerjik ritim)",
    "kahn": "Michael Kahn (klasik akıcı)",
    "menke": "Sally Menke (gerilim ve durak)",
    "lee-smith": "Lee Smith (karanlık gerilim)",
    "sixel": "Margaret Sixel (yüksek aksiyon)",
    "walker": "Joe Walker (geniş, meditatif)",
    "machliss": "Paul Machliss (müzikle kilitli)",
    "allen": "Dede Allen (keskin şok kesme)",
    "eisenstein": "Eisenstein (çarpışan montaj)",
    "godard": "Godard (sıçramalı kesme)",
    "tarkovsky": "Tarkovsky (uzun tek plan)",
    "kurosawa": "Kurosawa (hareket üstü kesme)",
}


def _brief_kurgu_onerileri(film_dir: Path, cont: dict[str, Any], gecis_veri: dict[str, Any]) -> dict[str, Any]:
    """Brief, continuity ve gecis analizinden varsayilan kurgu/renk/gecis onerilerini cikarir."""
    import sys as _sys
    scripts_dir = str(Path(__file__).resolve().parents[2] / "skills" / "sinema-studyo" / "scripts")
    if scripts_dir not in _sys.path:
        _sys.path.insert(0, scripts_dir)
    import _stil

    secili = _stil.brief_stil(film_dir)
    nedeni = "Brief'te seçili stil"
    if not secili:
        brief_p = film_dir / "00_brief" / "brief.md"
        satirlar = brief_p.read_text(encoding="utf-8").splitlines() if brief_p.is_file() else []
        ton = _stil._deger(satirlar, "ton")
        sure = _stil._deger(satirlar, "sure")
        secili = _stil.stil_oner(ton, sure)
        nedeni = f"Brief tonu/süresine göre önerildi ({ton or sure or 'varsayılan'})"

    sert_sayisi = sum(1 for g in (gecis_veri.get("gecisler") or []) if g.get("sert"))
    gecis_onerisi = (
        f"Dissolve 0.25 sn ({sert_sayisi} sert açı geçişinde otomatik uygulandı)"
        if sert_sayisi
        else "Kesme (Cut) — açı uyumu yüksek"
    )
    grade = str(cont.get("grade_lock") or "").strip()
    capture = str(cont.get("capture_lock") or "").strip()
    renk_notu = grade or capture or "Temiz Rec.709 (LOOK=0 — DaVinci Resolve renk düzenlemesine hazır)"
    return {
        "stil": secili,
        "stil_nedeni": nedeni,
        "stil_secenekleri": [
            {"id": sid, "ad": _STIL_ETIKETLER.get(sid, sid)}
            for sid in _stil.STIL_ADLARI
        ],
        "renk_notu": renk_notu,
        "gecis_onerisi": gecis_onerisi,
        "sert_gecis_sayisi": sert_sayisi,
    }


def _take_kare_haritasi(film_dir: Path) -> dict[str, int]:
    """take-log.csv icindeki take -> kare sayisi haritasi (ffprobe cagirmadan hizli okuma)."""
    sonuc: dict[str, int] = {}
    log_p = film_dir / "04_cekim" / "take-log.csv"
    if not log_p.is_file():
        return sonuc
    try:
        with log_p.open(newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                t = (row.get("take") or "").strip()
                k = (row.get("kare") or row.get("frames") or "").strip()
                if t and k.isdigit():
                    sonuc[t] = int(k)
    except OSError:
        pass
    return sonuc


def read_edit_overview(slug: str) -> dict[str, Any]:
    film_dir = get_project_dir(slug)
    edit_json = _read_json(film_dir / "05_kurgu" / "edit.json", {"fps": 24, "klipler": [], "ses": []}) or {}
    shotlist = _read_json(film_dir / "03_previz" / "shotlist.json", {"shots": []}) or {}
    cont = _read_json(film_dir / "continuity.json", {}) or {}
    gecis_veri = _read_json(film_dir / "05_kurgu" / "gecis.json", {}) or {}
    kurgu_dir = film_dir / "05_kurgu"
    fps = int(edit_json.get("fps") or shotlist.get("fps") or 24)
    shots_by_id = {s.get("id"): s for s in (shotlist.get("shots") or []) if isinstance(s, dict) and s.get("id")}
    take_kareler = _take_kare_haritasi(film_dir)

    clip_meta: list[dict[str, Any]] = []
    for k in edit_json.get("klipler") or []:
        sid = str(k.get("shot") or "")
        take_rel = str(k.get("take") or "")
        take_stem = Path(take_rel).stem if take_rel else ""
        s_info = shots_by_id.get(sid) or {}
        toplam_kare = take_kareler.get(take_stem)
        if not toplam_kare and take_rel and (film_dir / take_rel).is_file():
            try:
                import subprocess as _sp
                out = _sp.check_output(
                    ["ffprobe", "-v", "error", "-select_streams", "v:0",
                     "-count_packets", "-show_entries", "stream=nb_read_packets",
                     "-of", "csv=p=0", str(film_dir / take_rel)],
                    text=True, timeout=3,
                ).strip()
                if out.isdigit() and int(out) > 0:
                    toplam_kare = int(out)
            except (OSError, _sp.SubprocessError):
                toplam_kare = None
        if not toplam_kare:
            dur = float(s_info.get("duration") or s_info.get("sure_sn") or 3.75)
            toplam_kare = max(int(k.get("cikis") or 0), round(dur * fps), 24)
        kf = s_info.get("keyframe")
        thumb_rel = kf if (kf and (film_dir / kf).is_file()) else None
        clip_meta.append({
            "shot": sid,
            "toplam_kare": toplam_kare,
            "thumb_rel_path": thumb_rel,
            "notes_tr": str(s_info.get("notes_tr") or s_info.get("purpose") or "").strip(),
        })

    exports: list[dict[str, str]] = []
    if kurgu_dir.exists():
        for sub in (kurgu_dir, kurgu_dir / "rough", kurgu_dir / "export", kurgu_dir / "fragman"):
            if sub.exists():
                for f in sorted(sub.iterdir()):
                    if f.is_file() and f.suffix.lower() in (".mp4", ".edl", ".fcpxml", ".mov"):
                        rel = str(f.relative_to(film_dir))
                        exports.append({"name": f.name, "rel_path": rel, "ext": f.suffix.lower().lstrip("."),
                                        "mtime": int(f.stat().st_mtime)})
    exports.sort(key=lambda e: e["mtime"], reverse=True)  # newest first: the latest cut is the default preview
    return {
        "slug": slug,
        "edit_json": edit_json,
        "clip_meta": clip_meta,
        "oneriler": _brief_kurgu_onerileri(film_dir, cont, gecis_veri),
        "hareket_ready": (kurgu_dir / "hareket.json").exists(),
        "anlar_ready": (kurgu_dir / "anlar.json").exists(),
        "overlay_shots": _find_overlay_shots(film_dir),
        "exports": exports,
    }


def read_master(slug: str) -> dict[str, Any]:
    film_dir = get_project_dir(slug)
    shotlist = _read_json(film_dir / "03_previz" / "shotlist.json", {}) or {}
    aspect = _normalize_aspect(shotlist.get("aspect"))
    specs = ASPECT_SPECS[aspect]

    clips_4k: list[dict[str, Any]] = []
    dir_4k = film_dir / "08_teslim" / "4k"
    if dir_4k.exists():
        for mp4 in sorted(dir_4k.glob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True):
            st = mp4.stat()
            clips_4k.append({
                "name": mp4.name,
                "rel_path": f"08_teslim/4k/{mp4.name}",
                "mtime": int(st.st_mtime),
                "size_mb": round(st.st_size / (1024 * 1024), 2),
            })

    masters: list[dict[str, Any]] = []
    for folder_rel in ("08_teslim/masters", "08_teslim", "05_kurgu"):
        folder = film_dir / folder_rel
        if folder.exists():
            for f in sorted(folder.iterdir()):
                if f.is_file() and f.suffix.lower() in (".mp4", ".mov"):
                    st = f.stat()
                    masters.append({
                        "name": f.name,
                        "rel_path": f"{folder_rel}/{f.name}",
                        "mtime": int(st.st_mtime),
                        "size_mb": round(st.st_size / (1024 * 1024), 2),
                    })
    masters.sort(key=lambda m: m["mtime"], reverse=True)

    rough_cuts: list[dict[str, Any]] = []
    rough_dir = film_dir / "05_kurgu" / "rough"
    if rough_dir.exists():
        for f in sorted(rough_dir.iterdir()):
            if f.is_file() and f.suffix.lower() in (".mp4", ".mov"):
                st = f.stat()
                rough_cuts.append({
                    "name": f.name,
                    "rel_path": f"05_kurgu/rough/{f.name}",
                    "mtime": int(st.st_mtime),
                    "size_mb": round(st.st_size / (1024 * 1024), 2),
                })
    rough_cuts.sort(key=lambda r: r["mtime"], reverse=True)

    lic_path = film_dir / "08_teslim" / "LICENSE_REPORT.md"
    lic_md = lic_path.read_text(encoding="utf-8", errors="replace") if lic_path.exists() else ""

    selected_by_shot: dict[str, list[dict[str, str]]] = {}
    for row in _read_take_log_rows(film_dir):
        if (row.get("karar") or "").strip().upper() != "SECILDI":
            continue
        shot_key = (row.get("shot") or row.get("take") or "").strip()
        if not shot_key:
            continue
        selected_by_shot.setdefault(shot_key, []).append(row)

    def _is_draft_take(r: dict[str, str]) -> bool:
        katman = (r.get("katman") or "").strip().lower()
        take_name = (r.get("take") or "").strip().lower()
        return katman == "taslak" or "__a4" in take_name

    draft_take_count = 0
    for shot_rows in selected_by_shot.values():
        has_non_draft = any(not _is_draft_take(r) for r in shot_rows)
        if not has_non_draft:
            draft_take_count += 1

    draft_takes_warning = (
        f"Seçili {draft_take_count} plan Taslak (640×384, 4 adım) çekim — gerçek 2K/4K detay farkı için önce Çekim sekmesinden Kilit (1344×768, 6 adım) katmanında çekin."
        if draft_take_count > 0
        else None
    )

    return {
        "slug": slug,
        "aspect": aspect,
        "default_size": specs["master_res"],
        "default_preset": specs["master_preset"],
        "default_engine": "auto",
        "default_codec": "hevc10",
        "look": 0,
        "color_standard": "Rec.709 (bt709 / tv · limited range)",
        "target_lufs": -14.0,
        "clips_4k": clips_4k,
        "masters": masters,
        "rough_cuts": rough_cuts,
        "license_report_exists": lic_path.exists(),
        "license_report_md": lic_md,
        "draft_take_count": draft_take_count,
        "draft_takes_warning": draft_takes_warning,
    }


def read_queue() -> dict[str, Any]:
    q = _read_json(QUEUE_FILE, {"isler": []}) or {"isler": []}
    items = q.get("isler", [])
    pending_min = sum(float(i.get("tahmin_dk") or 0) for i in items if i.get("durum") == "bekliyor")
    reports = sorted(QUEUE_FILE.parent.glob("sabah-raporu-*.md"), reverse=True) if QUEUE_FILE.parent.exists() else []
    latest_report = reports[0].read_text(encoding="utf-8", errors="replace") if reports else ""
    return {
        "items": items,
        "pending_minutes": round(pending_min, 1),
        "dur_flag_active": QUEUE_DUR_FILE.exists(),
        "latest_report_name": reports[0].name if reports else None,
        "latest_report_md": latest_report,
    }
