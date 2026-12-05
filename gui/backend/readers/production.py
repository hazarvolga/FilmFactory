"""Read-only parsers for music, audio, dailies, edit overview, master, and queue."""

from __future__ import annotations

import csv
import hashlib
import os
import posixpath
import subprocess
import sys
from pathlib import Path
from typing import Any
from urllib.parse import quote

from fastapi import HTTPException

from ..config import HOMEBREW_BIN, QUEUE_DUR_FILE, QUEUE_FILE
from ..guards import get_project_dir, resolve_project_path
from ..telemetry import is_fsq_available
from .master_izleme import izleme_kaydi_oku, izlendi_mi
from ._core import (
    ASPECT_SPECS,
    _find_cue_sheet,
    _normalize_aspect,
    _read_json,
    _read_take_log_rows,
)

_WAVEFORM_CACHE: dict[tuple[Any, ...], dict[str, Any]] = {}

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


def _enerji_egrisi(wav_path: Path, points: int, rel_ad: str) -> tuple[list[float], float]:
    """Ses dosyasinin normalize RMS zarfi (`points` nokta) ve suresi; ffmpeg ile mono 22.05 kHz okunur."""
    import numpy as np

    env = os.environ.copy()
    if HOMEBREW_BIN not in env.get("PATH", ""):
        env["PATH"] = f"{HOMEBREW_BIN}:{env.get('PATH', '')}"

    sr = 22050
    proc = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(wav_path), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
        check=False,
        capture_output=True,
        env=env,
        timeout=20,
    )
    if not proc.stdout:
        raise RuntimeError(f"Ses dosyasi okunamadi: {rel_ad}")
    y = np.frombuffer(proc.stdout, dtype=np.float32)
    duration_s = round(len(y) / sr, 3)

    # Downsampled normalized RMS energy curve
    chunk = max(1, len(y) // points)
    trimmed = y[: chunk * points]
    rms = np.sqrt(np.mean(trimmed.reshape(points, chunk) ** 2, axis=1))
    peak = float(np.max(rms)) if len(rms) else 1.0
    if peak < 1e-6:
        peak = 1.0
    return [round(float(v / peak), 4) for v in rms], duration_s


def compute_file_waveform(slug: str, rel_path: str, points: int = 240) -> dict[str, Any]:
    """Proje icindeki tek bir ses dosyasinin dalga zarfi (cue'dan bagimsiz); Skor ve ses kanal seridi kullanir."""
    wav_path = resolve_project_path(slug, rel_path, must_exist=True)
    if not wav_path.is_file():
        raise HTTPException(status_code=404, detail=f"Dosya bulunamadi: {rel_path}")
    points = max(60, min(600, int(points)))
    cache_key = (str(wav_path), wav_path.stat().st_mtime, points, "dosya")
    cached = _WAVEFORM_CACHE.get(cache_key)
    if cached:
        return cached
    try:
        curve, duration_s = _enerji_egrisi(wav_path, points, rel_path)
    except (RuntimeError, subprocess.SubprocessError, OSError) as exc:
        raise HTTPException(status_code=422, detail=f"Ses dosyasi okunamadi: {rel_path}") from exc
    result = {"rel_path": rel_path, "duration_s": duration_s, "energy_curve": curve}
    _WAVEFORM_CACHE[cache_key] = result
    return result


def compute_waveform(slug: str, cue_id: str, rel_file: str | None = None, points: int = 240) -> dict[str, Any]:
    get_project_dir(slug)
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

    curve, duration_s = _enerji_egrisi(wav_path, points, target_rel)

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
            "rol": it.get("rol") or "effects",
            "ad": it.get("ad") or Path(rel).stem,
            "at": at,
            "sure": float(sure) if sure is not None else None,
            "gain_db": it.get("gain_db"),
            "kaynak": it.get("kaynak") or "elle",
            "var": exists,
            "rel_path": rel if exists else None,
            "not": it.get("not") or "",
        })
    ends = [x["at"] + (x["sure"] or 0.0) for x in layers]
    return {"katmanlar": layers, "toplam_sn": round(max(ends), 2) if ends else 0.0}


_STEM_BUS = {"DX": "dialogue", "MX": "music", "FX": "effects", "FOL": "foley", "AMB": "ambience"}  # mix.py BUS_STEM tersi


def media_url(slug: str, rel: str) -> str:
    """Tarayicida oynatilabilir proje dosyasi adresi (`GET /api/media/{slug}/{rel}`)."""
    return f"/api/media/{quote(slug, safe='')}/" + "/".join(quote(p, safe="") for p in rel.split("/"))


def _mix_surum(wav: Path) -> tuple[int, str]:
    """`mix-vN.wav` sürüm numarası (sayısal; `v10` > `v9`); numarasız ad 0 sayılır, eşitlikte ad."""
    digits = wav.stem[len("mix-v"):]
    return (int(digits) if digits.isdigit() else 0, wav.name)


def read_audio(slug: str) -> dict[str, Any]:
    film_dir = get_project_dir(slug)
    sound = _read_json(film_dir / "06_ses" / "sound.json", {"items": []}) or {"items": []}
    mix_plan = _read_json(film_dir / "06_ses" / "mix" / "mix.json", {"sure": 60.0, "katmanlar": []}) or {
        "sure": 60.0,
        "katmanlar": [],
    }

    mix_dir = film_dir / "06_ses" / "mix"
    mix_renders = []
    if mix_dir.exists():
        yt_mix = mix_dir / "mix_youtube_14lufs.wav"
        if yt_mix.exists():
            mix_renders.append({"name": yt_mix.name, "rel_path": f"06_ses/mix/{yt_mix.name}"})
        for wav in sorted(mix_dir.glob("mix-v*.wav"), key=_mix_surum, reverse=True):
            mix_renders.append({"name": wav.name, "rel_path": f"06_ses/mix/{wav.name}"})

    stems_dir = film_dir / "06_ses" / "stems"
    stems = []
    if stems_dir.exists():
        for wav in sorted(stems_dir.glob("*.wav")):
            rel = f"06_ses/stems/{wav.name}"
            stems.append({"name": wav.name, "rel_path": rel, "url": media_url(slug, rel), "bus": _STEM_BUS.get(wav.stem)})

    onizleme_dir = film_dir / "06_ses" / "onizleme"
    onizlemeler = [
        {"profil": wav.stem, "rel_path": f"06_ses/onizleme/{wav.name}", "url": media_url(slug, f"06_ses/onizleme/{wav.name}")}
        for wav in (sorted(onizleme_dir.glob("*.wav")) if onizleme_dir.is_dir() else [])
    ]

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
            "id": it.get("id") or out,
            "not_tr": it.get("not_tr") or "",
            "prompt": it.get("prompt") or "",
            "rol": it.get("rol") or "effects",
            "sure": it.get("sure"),
            "gain_db": it.get("gain_db"),
            "yerlesim": it.get("yerlesim") or [],
            "kaynak": it.get("kaynak") or "elle",
            "olay": it.get("olay"),
            "out": out,
            "rel_path": out if out and (film_dir / out).is_file() else None,
        })
    sfx_dir = film_dir / "06_ses" / "sfx"
    for wav in sorted(sfx_dir.glob("*.wav")) if sfx_dir.exists() else []:
        rel = f"06_ses/sfx/{wav.name}"
        if rel not in planned:
            sfx_items.append({
                "id": wav.stem,
                "not_tr": "",
                "prompt": "",
                "rol": "effects",
                "sure": None,
                "gain_db": None,
                "yerlesim": [],
                "kaynak": "dosya",
                "out": rel,
                "rel_path": rel,
            })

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
        "onizlemeler": onizlemeler,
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
    for sid in ordered_ids + [k for k in grouped if k not in ordered_ids]:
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


def _brief_kurgu_onerileri(film_dir: Path, cont: dict[str, Any], gecis_veri: dict[str, Any]) -> dict[str, Any]:
    """Brief, continuity ve gecis analizinden varsayilan kurgu/renk/gecis onerilerini cikarir."""
    scripts_dir = str(Path(__file__).resolve().parents[3] / "skills" / "sinema-studyo" / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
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

    gecisler = [g for g in (gecis_veri.get("gecisler") or []) if isinstance(g, dict)]
    sert_sayisi = sum(1 for g in gecisler if g.get("sert"))
    elle = [g.get("elle") for g in gecisler if g.get("elle")]      # yonetmenin plan basina acik gecis tercihi (olculmus skor yok)
    if sert_sayisi:
        gecis_onerisi = f"Dissolve 0.25 sn ({sert_sayisi} sert açı geçişinde otomatik uygulandı)"
    elif elle:
        gecis_onerisi = f"Elle seçildi: {', '.join(sorted(set(elle)))} ({len(elle)} geçiş; kare eşleştirmesi yapılmadı)"
    else:
        gecis_onerisi = "Kesme (Cut) — açı uyumu yüksek"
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


def _normalize_rel_path(rel_path: str) -> str:
    clean = (rel_path or "").strip().replace("\\", "/")
    if not clean:
        return ""
    return posixpath.normpath(clean)


def _safe_project_file(film_dir: Path, rel_path: str) -> Path | None:
    """Goreli yolu yalniz film_dir sinirlari icinde guvenle cozer; bos veya disari tasan yollarda None doner."""
    clean = (rel_path or "").strip()
    if not clean or clean.startswith(("/", "\\")) or "\x00" in clean:
        return None
    try:
        root = film_dir.resolve()
        candidate = (film_dir / clean).resolve()
        if not candidate.is_relative_to(root):
            return None
        return candidate
    except (OSError, ValueError):
        return None


def _secili_take_bilgisi(film_dir: Path) -> tuple[dict[str, str], dict[str, float]]:
    """take-log.csv'den plan -> guncel SECILDI goreli yolu ve take -> sure_sn haritalarini okur."""
    secili: dict[str, str] = {}
    sureler: dict[str, float] = {}
    for row in _read_take_log_rows(film_dir):
        take = (row.get("take") or "").strip()
        if take:
            sure_raw = (row.get("sure_sn") or "").strip()
            try:
                sure_val = float(sure_raw) if sure_raw else 0.0
            except ValueError:
                sure_val = 0.0
            if sure_val > 0:
                sureler[Path(take).stem] = sure_val
        if (row.get("karar") or "").strip().upper() != "SECILDI":
            continue
        sid = (row.get("shot") or "").strip()
        if not sid or not take:
            continue
        rel = take if "/" in take else f"04_cekim/takes/{take}"
        if not rel.lower().endswith((".mp4", ".mov")):
            rel = f"{rel}.mp4"
        rel_norm = _normalize_rel_path(rel)
        if _safe_project_file(film_dir, rel_norm) is None:
            continue
        secili[sid] = rel_norm
    return secili, sureler


def _ffprobe_video_frames(video_path: Path, fps: int) -> int | None:
    """ffprobe ile video dosyasinin gercek kare sayisini okur (once paket sayisi, yoksa sure * fps)."""
    env = os.environ.copy()
    if HOMEBREW_BIN not in env.get("PATH", ""):
        env["PATH"] = f"{HOMEBREW_BIN}:{env.get('PATH', '')}"
    try:
        out = subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-count_packets",
                "-show_entries",
                "stream=nb_read_packets",
                "-of",
                "csv=p=0",
                str(video_path),
            ],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=3,
            env=env,
        ).strip()
        if out.isdigit() and int(out) > 0:
            return int(out)
    except (OSError, subprocess.SubprocessError):
        return None
    try:
        dur_out = subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "csv=p=0",
                str(video_path),
            ],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=3,
            env=env,
        ).strip()
        dur_val = float(dur_out)
        if dur_val > 0:
            return max(1, round(dur_val * fps))
    except (OSError, subprocess.SubprocessError, ValueError):
        pass
    return None


def _surum_ve_miks(name: str) -> tuple[int, int]:
    """(rough surum no, -14 LUFS miks mi) sirlama anahtari; surum yoksa (-1, 0)."""
    import re
    m = re.search(r"_v(\d+)", name)
    return (int(m.group(1)) if m else -1, 1 if name.endswith("_14LUFS.mp4") else 0)


def _miks_durumu(film_dir: Path, f: Path) -> dict[str, str]:
    """Kurgu ciktisi (rough MP4) icin `.kaynak.json` imzasinin simdiki kurguyla eslesme durumu: tamam | bayat | kayitsiz."""
    if f.suffix.lower() != ".mp4" or f.parent.name != "rough":
        return {}
    scripts = str(Path(__file__).resolve().parents[3] / "skills" / "sinema-studyo" / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import _miks_kaynak  # skill module

    durum, neden = _miks_kaynak.denetle(film_dir, f)
    return {"miks_durum": durum, "miks_neden": neden}


def _edit_version(ed_path: Path) -> str:
    """edit.json dosya baytlarindan kisa SHA-256 surum ozeti (dosya yoksa 'empty')."""
    if not ed_path.is_file():
        return "empty"
    try:
        return hashlib.sha256(ed_path.read_bytes()).hexdigest()[:16]
    except OSError:
        return "empty"


def read_edit_overview(slug: str) -> dict[str, Any]:
    film_dir = get_project_dir(slug)
    ed_path = film_dir / "05_kurgu" / "edit.json"
    edit_json = _read_json(ed_path, {"fps": 24, "klipler": [], "ses": []}) or {}
    shotlist = _read_json(film_dir / "03_previz" / "shotlist.json", {"shots": []}) or {}
    cont = _read_json(film_dir / "continuity.json", {}) or {}
    gecis_veri = _read_json(film_dir / "05_kurgu" / "gecis.json", {}) or {}
    kurgu_dir = film_dir / "05_kurgu"
    fps = int(edit_json.get("fps") or shotlist.get("fps") or 24)
    shots_by_id = {s.get("id"): s for s in (shotlist.get("shots") or []) if isinstance(s, dict) and s.get("id")}
    take_kareler = _take_kare_haritasi(film_dir)
    secili_harita, take_sureler = _secili_take_bilgisi(film_dir)
    probed_frames: dict[Path, int | None] = {}

    def _probe_cached(path: Path) -> int | None:
        if path not in probed_frames:
            probed_frames[path] = _ffprobe_video_frames(path, fps)
        return probed_frames[path]

    clip_meta: list[dict[str, Any]] = []
    for k in edit_json.get("klipler") or []:
        sid = str(k.get("shot") or "")
        take_rel = str(k.get("take") or "").strip()
        take_file = _safe_project_file(film_dir, take_rel) if take_rel else None
        dosya_var = bool(take_file and take_file.is_file())
        take_norm = _normalize_rel_path(take_rel) if take_rel else ""
        take_stem = Path(take_norm).stem if take_norm else ""
        s_info = shots_by_id.get(sid) or {}
        toplam_kare = take_kareler.get(take_stem)
        if not toplam_kare and dosya_var and take_file is not None:
            toplam_kare = _probe_cached(take_file)
        if not toplam_kare:
            dur = float(s_info.get("duration") or s_info.get("sure_sn") or 3.75)
            toplam_kare = max(int(k.get("cikis") or 0), round(dur * fps), 24)

        secili_take = secili_harita.get(sid)
        secili_file = _safe_project_file(film_dir, secili_take) if secili_take else None
        secili_var = bool(secili_file and secili_file.is_file())
        secili_toplam_kare: int | None = None
        if secili_var and secili_file is not None and secili_take is not None:
            secili_stem = Path(secili_take).stem
            secili_kare = take_kareler.get(secili_stem) or _probe_cached(secili_file)
            if not secili_kare:
                secili_dur = take_sureler.get(secili_stem) or float(
                    s_info.get("duration") or s_info.get("duration_s") or s_info.get("sure_sn") or 3.75
                )
                secili_kare = max(1, round(secili_dur * fps))
            secili_toplam_kare = int(secili_kare)

        if not dosya_var:
            secim_durumu = "dosya_yok"
        elif not secili_take:
            secim_durumu = "secim_yok"
        elif take_norm == secili_take:
            secim_durumu = "uyumlu"
        else:
            secim_durumu = "degisti"

        kf = s_info.get("keyframe")
        thumb_rel = kf if (kf and (film_dir / kf).is_file()) else None
        clip_meta.append({
            "shot": sid,
            "toplam_kare": toplam_kare,
            "thumb_rel_path": thumb_rel,
            "notes_tr": str(s_info.get("notes_tr") or s_info.get("purpose") or "").strip(),
            "dosya_var": dosya_var,
            "secili_take": secili_take,
            "secili_dosya_var": secili_var,
            "secili_toplam_kare": secili_toplam_kare,
            "secim_durumu": secim_durumu,
        })

    exports: list[dict[str, Any]] = []
    if kurgu_dir.exists():
        for sub in (kurgu_dir, kurgu_dir / "rough", kurgu_dir / "export", kurgu_dir / "fragman"):
            if sub.exists():
                for f in sorted(sub.iterdir()):
                    if f.is_file() and f.suffix.lower() in (".mp4", ".edl", ".fcpxml", ".mov"):
                        rel = str(f.relative_to(film_dir))
                        exports.append({
                            "name": f.name,
                            "rel_path": rel,
                            "ext": f.suffix.lower().lstrip("."),
                            "mtime": int(f.stat().st_mtime),
                            "_mtime_f": f.stat().st_mtime,
                            **_miks_durumu(film_dir, f),
                        })
    # Newest first: the latest cut is the default preview. Same-second ties (a cut and its -14 LUFS mix are written within one
    # second) fall back to version number, then the normalized mix first, so the preview is the mixed file, never the raw cut.
    exports.sort(key=lambda e: (e["_mtime_f"], *_surum_ve_miks(e["name"])), reverse=True)
    for e in exports:
        e.pop("_mtime_f", None)
    return {
        "slug": slug,
        "version": _edit_version(ed_path),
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
    izleme = izleme_kaydi_oku(film_dir)
    for folder_rel in ("08_teslim/masters", "08_teslim", "05_kurgu"):
        folder = film_dir / folder_rel
        if folder.exists():
            for f in sorted(folder.iterdir()):
                if f.is_file() and f.suffix.lower() in (".mp4", ".mov"):
                    st = f.stat()
                    rel = f"{folder_rel}/{f.name}"
                    masters.append({
                        "name": f.name,
                        "rel_path": rel,
                        "mtime": int(st.st_mtime),
                        "size_mb": round(st.st_size / (1024 * 1024), 2),
                        "izlendi": izlendi_mi(izleme, rel, st.st_size, st.st_mtime),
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
