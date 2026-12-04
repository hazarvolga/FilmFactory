"""Shared read-only helpers, aspect/territory parsers, and project state readers."""

from __future__ import annotations

import csv
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

from ..config import FILMLER_DIR, H3_FORBIDDEN_TERRITORIES, SINEMA_PY
from ..guards import get_project_dir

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


def _read_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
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
        if not s or s.startswith(("#", ">")) or s.endswith((":", ":**")):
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
            return [dict(row) for row in csv.DictReader(f) if (row.get("kapi") or "").strip().upper() != "ONIZLEME"]
    except (OSError, csv.Error):
        return []


def _find_cue_sheet(film_dir: Path) -> dict[str, Any]:
    for cand in (
        film_dir / "06_ses" / "cue_sheet.json",
        film_dir / "06_ses" / "muzik" / "cue_sheet.json",
    ):
        if cand.exists():
            return _read_json(cand, {"cues": []}) or {"cues": []}
    return {"cues": []}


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
            if s.startswith("|") and not s.startswith(("|---", "| Asama", "| #")):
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


def _cut_mix_status(film_dir: Path) -> tuple[str, str]:
    """Status of the newest `*_14LUFS.mp4` in 05_kurgu/rough: ("tamam"|"SIRADAKI", evidence), or ("", "") if there is none."""
    scripts = str(SINEMA_PY.parent)
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import _miks_kaynak  # skill module

    mp4 = _miks_kaynak.en_yeni_miks(film_dir)
    if mp4 is None:
        return "", ""
    verdict, reason = _miks_kaynak.denetle(film_dir, mp4)
    if verdict == "tamam":
        return "tamam", f"{mp4.stem}: mevcut kurguyla eslesiyor (-14 LUFS)"
    return "SIRADAKI", f"{mp4.stem}: {reason}"


def _live_stages(film_dir: Path) -> list[dict[str, str]]:
    """Stage table computed live and read-only by the skill's durum.py (no STATE.md write)."""
    scripts = str(SINEMA_PY.parent)
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import durum  # skill module

    return durum.asama_listesi(film_dir)


def _with_live_stages(film_dir: Path, state_info: dict[str, Any]) -> dict[str, Any]:
    """Overlay live stage statuses on the STATE.md parse; fall back to the parse if the live compute fails."""
    try:
        stages = _live_stages(film_dir)
    except Exception:  # noqa: BLE001 - a stale stepper beats a failing state endpoint
        return state_info
    if not stages:
        return state_info
    skipped = [s["key"] for s in stages if s["status"].upper() == "ATLANDI"]
    current = next((s["key"] for s in stages if s["status"] == "SIRADAKI"), stages[-1]["key"])
    return {**state_info, "stages": stages, "skipped_stages": skipped, "current_stage": current}


# Proje listesi onbellegi: film basina, okunan dosyalarin mtime anahtariyla (10+ film listelenirken hizli kalsin)
_STAGE_CACHE_FILES = (
    "STATE.md",
    "00_brief/brief.md",
    "03_previz/shotlist.json",
    "senaryo.json",
    "onaylar.json",
    "continuity.json",
    "04_cekim/take-log.csv",
    "05_kurgu/edit.json",
)
_STAGE_CACHE: dict[str, tuple[tuple[int, ...], dict[str, Any]]] = {}


def _stage_cache_key(film_dir: Path) -> tuple[int, ...]:
    key: list[int] = []
    for rel in _STAGE_CACHE_FILES:
        try:
            key.append((film_dir / rel).stat().st_mtime_ns)
        except OSError:
            key.append(0)
    return tuple(key)


def _live_state_cached(film_dir: Path) -> dict[str, Any]:
    """STATE.md parse overlaid with live stages, cached per film by file mtimes. Read-only; falls back to the parse."""
    key = _stage_cache_key(film_dir)
    hit = _STAGE_CACHE.get(str(film_dir))
    if hit and hit[0] == key:
        return hit[1]
    info = _with_live_stages(film_dir, _parse_state_md(film_dir))
    _STAGE_CACHE[str(film_dir)] = (key, info)
    return info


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
    return [
        {**p, "display_title": f"{p['title']} ({p['slug']})" if sayac[p["title"]] > 1 else p["title"]}
        for p in projects
    ]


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


def list_projects() -> list[dict[str, Any]]:
    if not FILMLER_DIR.exists():
        return []
    projects: list[dict[str, Any]] = []
    for entry in sorted(FILMLER_DIR.iterdir(), key=lambda p: p.name.lower()):
        if not entry.is_dir() or entry.name.startswith((".", "_")):
            continue
        shotlist = _read_json(entry / "03_previz" / "shotlist.json", {}) or {}
        state_info = _live_state_cached(entry)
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
    state_info = _with_live_stages(film_dir, _parse_state_md(film_dir))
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
    s8 = _status_for("8")   # durum.py: "8 Kilit + 4K" (7 artik Muzik; master adimi onu okuyunca muzik bitince 0 4K ile tamam gorunuyordu)

    music_done = bool(selected_cues) and (film_dir / "06_ses" / "muzik" / "MX_tam.wav").exists()
    music_status = "tamam" if music_done else ("SIRADAKI" if cues else "bekliyor")
    music_ev = (
        f"{len(selected_cues)}/{len(cues)} cue kilitli"
        if cues
        else "Henuz cue yok"
    )

    mix_plan = _read_json(film_dir / "06_ses" / "mix" / "mix.json", {}) or {}
    mix_layers = mix_plan.get("katmanlar") if isinstance(mix_plan, dict) else None
    # film_baslat writes an empty template (katmanlar: []); only a filled plan makes Ses ve Miks the next step.
    audio_status = "tamam" if mix_wavs else ("SIRADAKI" if isinstance(mix_layers, list) and mix_layers else "bekliyor")
    audio_ev = f"{len(mix_wavs)} miks surumu" if mix_wavs else "Miks bekleniyor"
    # The pilot mixes straight into the cut (`*_14LUFS.mp4`), producing no mix-v*.wav. Count that mix as done ONLY when its
    # .kaynak.json signature still matches today's edit.json and files; a stale or unsigned one is never "tamam".
    if not mix_wavs:
        mix_status, mix_ev = _cut_mix_status(film_dir)
        if mix_status:
            audio_status, audio_ev = mix_status, mix_ev

    # A license report written BEFORE the current cut was last changed describes an older film: not "tamam".
    license_status, license_meta = "bekliyor", "Rapor uretilmedi"
    if license_exists:
        report_t = (film_dir / "08_teslim" / "LICENSE_REPORT.md").stat().st_mtime
        edit_path = film_dir / "05_kurgu" / "edit.json"
        if edit_path.exists() and edit_path.stat().st_mtime > report_t:
            license_status, license_meta = "bekliyor", "Rapor eski: kurgu rapordan sonra degisti, lisans yenilenmeli"
        else:
            license_status, license_meta = "tamam", "Rapor hazir"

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
            # Sekme kimlik/gorunum asamasini (2) izler: bible asamasi (1) hikaye zinciriyle "tamam" sayilsa bile kimlik yokken yesil olmaz.
            "status": s2["status"],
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
            "status": s8["status"],
            "meta": f"{len(k4)} 4K klip · {len(masters)} master",
        },
        {
            "id": "lisans",
            "index": 10,
            "name": "Lisans ve Teslim",
            "status": license_status,
            "meta": license_meta,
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
