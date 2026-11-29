"""Atomic (.bak + os.replace) editors strictly scoped to human-input FilmFactory files."""

from __future__ import annotations

import contextlib
import csv
import datetime as dt
import fcntl
import json
import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any, Iterator

from fastapi import HTTPException

from .config import H3_FORBIDDEN_TERRITORIES
from .guards import get_project_dir, resolve_project_path
from .readers import ASPECT_SPECS, _normalize_aspect, _normalize_territory, _read_take_log_rows, film_uses_h3


@contextlib.contextmanager
def _file_lock(path: Path) -> Iterator[None]:
    """Per-file advisory exclusive lock (<file>.lock) to serialize concurrent writes."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = path.with_name(f"{path.name}.lock")
    with lock_path.open("a+", encoding="utf-8") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def atomic_write_text(path: Path, content: str) -> None:
    """Writes content atomically under a per-file flock via NamedTemporaryFile + .bak + os.replace."""
    with _file_lock(path):
        if path.exists():
            bak = path.with_name(path.name + ".bak")
            shutil.copy2(path, bak)
        tmp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=path.parent,
                prefix=f".{path.name}.",
                suffix=".tmp",
                delete=False,
            ) as tmp:
                tmp_path = Path(tmp.name)
                tmp.write(content)
                tmp.flush()
                os.fsync(tmp.fileno())
            os.replace(tmp_path, path)
            tmp_path = None
        finally:
            if tmp_path is not None:
                tmp_path.unlink(missing_ok=True)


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
    sl_path = film_dir / "03_previz" / "shotlist.json"
    sl: dict[str, Any] = {}
    if sl_path.exists():
        sl = json.loads(sl_path.read_text(encoding="utf-8"))
    else:
        sl = {"film": slug, "fps": 24, "aspect": "16:9", "shots": []}
    # H3 lisansi yalniz H3 ciktisini baglar: hic H3 plani olmayan (yalniz kod ile uretilen) film her bolgede gosterilebilir
    forbidden = sorted(set(clean_ter) & H3_FORBIDDEN_TERRITORIES)
    if forbidden and film_uses_h3(sl):
        raise HTTPException(
            status_code=400,
            detail=f"MiniMax H3 lisans kisiti: {', '.join(forbidden)} gosterim bolgesi olarak secilemez "
                   "(filmde H3 ile uretilecek plan var; yalniz kod ile uretilen filmde bu kisit yoktur).",
        )

    brief_path = film_dir / "00_brief" / "brief.md"
    atomic_write_text(brief_path, brief_md)
    sl["territory"] = clean_ter
    sl["h3_lisans_kabul"] = bool(h3_lisans_kabul)
    atomic_write_json(sl_path, sl)
    return {"ok": True, "territory": clean_ter, "h3_lisans_kabul": bool(h3_lisans_kabul)}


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


# Nesne alanlari formun degil kendi uclarinin (kritik isareti, kaynak, yapi karti; routes/cast_realism.py) ya da pilotun sahibidir.
# Formun yukleme anindaki eski kopyasi bunlari bilmez: korunmazsa her form kaydi (ornegin "referans uret") alanlari siler
# (Kalyon canli testi, 28.11).
ORTAK_SUNUCU_ALANLARI = ("ref", "stres", "kaynak", "kontrol_gerekli", "glb")
NESNE_SUNUCU_ALANLARI = (*ORTAK_SUNUCU_ALANLARI, "tur", "kritik", "kritik_kaynak", "kaynak_secili", "kaynak_secim",
                         "kaynak_yok", "yapi_karti", "referans_yolu", "iskelet_param")
KARAKTER_SUNUCU_ALANLARI = (*ORTAK_SUNUCU_ALANLARI, "tur")
MEKAN_SUNUCU_ALANLARI = ORTAK_SUNUCU_ALANLARI
SAAT_SUNUCU_ALANLARI = ORTAK_SUNUCU_ALANLARI
# Pilot kisa tarifi zenginlestirince eski tarifi ve kunyesini yazar (oto._zenginlestir_kimlik); form bunlari bilmez.
# Tarif degismediyse korunur; yonetmen tarifi yeniden yazdiysa yedek ve "otomatik" kunyesi gecersizdir.
TARIF_YEDEK_ALANLARI = ("tarif_onceki", "tarif_kaynak")


def _grup_alanlarini_koru(eski_grup: Any, yeni_grup: Any, alanlar: tuple[str, ...]) -> Any:
    """Var olan kayitta sunucu alanlari her zaman diskten gelir (form bunlari duzenlemez); formda silinen kaydin alanlari da gider."""
    if not isinstance(yeni_grup, dict):
        return yeni_grup
    eski_grup = eski_grup if isinstance(eski_grup, dict) else {}
    birlesik = {}
    for nid, kayit in yeni_grup.items():
        eski = eski_grup.get(nid)
        if isinstance(eski, dict):
            kayit = {"description": kayit} if isinstance(kayit, str) else dict(kayit) if isinstance(kayit, dict) else kayit
            if isinstance(kayit, dict):   # sunucu alanlarinda DISK kazanir: formun sayfa yuklenirken okudugu eski deger mesru degildir
                kayit = {**{k: v for k, v in kayit.items() if k not in alanlar}, **{k: eski[k] for k in alanlar if k in eski}}
                # Bayat form, pilotun zenginlestirdigi tarifi eski kisa tarifle ezmesin
                if eski.get("tarif_onceki") and kayit.get("description") == eski.get("tarif_onceki") and eski.get("description"):
                    kayit["description"] = eski["description"]
                yedek = TARIF_YEDEK_ALANLARI if kayit.get("description") == eski.get("description") else ()
                kayit = {**{k: v for k, v in kayit.items() if k not in TARIF_YEDEK_ALANLARI}, **{k: eski[k] for k in yedek if k in eski}}
        birlesik[nid] = kayit
    return birlesik


def _sunucu_alanlarini_koru(onceki: dict[str, Any], yeni: dict[str, Any], *, preserve_refs: bool = True) -> dict[str, Any]:
    sonuc = dict(yeni)
    drop = () if preserve_refs else ("ref", "stres")
    gruplar = (
        ("objects", tuple(a for a in NESNE_SUNUCU_ALANLARI if a not in drop)),
        ("characters", tuple(a for a in KARAKTER_SUNUCU_ALANLARI if a not in drop)),
        ("locations", tuple(a for a in MEKAN_SUNUCU_ALANLARI if a not in drop)),
        ("time_of_day", tuple(a for a in SAAT_SUNUCU_ALANLARI if a not in drop)),
    )
    for grup, alanlar in gruplar:
        if grup in yeni:
            sonuc[grup] = _grup_alanlarini_koru(onceki.get(grup), yeni[grup], alanlar)
    return sonuc


def save_continuity(slug: str, continuity: dict[str, Any], *, preserve_refs: bool = True) -> dict[str, Any]:
    film_dir = get_project_dir(slug)
    cont_path = film_dir / "continuity.json"
    try:
        onceki = json.loads(cont_path.read_text(encoding="utf-8")) if cont_path.exists() else {}
    except ValueError:
        onceki = {}
    atomic_write_json(cont_path, _sunucu_alanlarini_koru(onceki if isinstance(onceki, dict) else {}, continuity, preserve_refs=preserve_refs))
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
                s["keyframe_kaynak"] = "yonetmen"
                s.pop("keyframe_kontrol", None)
                s.pop("keyframe_denetim", None)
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

    _write_take_log_atomic(csv_path, fieldnames, rows)
    return {"ok": True, "take": take_id, "karar": decision}


TAKE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,120}$")


def _trash_root() -> Path:
    return Path(os.environ.get("SINEMA_TRASH_DIR") or (Path.home() / ".Trash")).expanduser()


def _validate_take_id(take_id: str) -> str:
    clean = (take_id or "").strip()
    if not clean or ".." in clean or "/" in clean or "\\" in clean or not TAKE_ID_RE.fullmatch(clean):
        raise HTTPException(status_code=400, detail=f"Gecersiz take kimligi: {take_id!r}")
    return clean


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


def _write_take_log_unlocked(csv_path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    """Atomically writes take-log.csv; caller must hold `_file_lock(csv_path)`."""
    if csv_path.exists():
        shutil.copy2(csv_path, csv_path.with_name(csv_path.name + ".bak"))
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            dir=csv_path.parent,
            prefix=f".{csv_path.name}.",
            suffix=".tmp",
            delete=False,
        ) as tmp:
            tmp_path = Path(tmp.name)
            writer = csv.DictWriter(tmp, fieldnames=fieldnames, extrasaction="ignore", restval="")
            writer.writeheader()
            writer.writerows(rows)
            tmp.flush()
            os.fsync(tmp.fileno())
        os.replace(tmp_path, csv_path)
        tmp_path = None
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)


def _write_take_log_atomic(csv_path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    with _file_lock(csv_path):
        _write_take_log_unlocked(csv_path, fieldnames, rows)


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


VALID_ENGINES = ("h3", "kod")
VALID_KOD_SABLONLAR = ("pafta", "baslik", "veri", "jenerik", "mimari", "sahne3d")
SAHNE3D_SECIM = {
    "kamera": ("orbit", "dolly", "crane", "push_in", "low_angle"),
    "ortam": ("gece_sis", "studyo_karanlik", "altin_saat", "gun_isigi"),
    "anim_klip": ("auto", "walk", "run", "idle"),
    "kadraj": ("standart", "yuksek_yapi"),
    "ortam_son": ("gece_sis", "studyo_karanlik", "altin_saat", "gun_isigi"),
}
SAHNE3D_ANIM_BASLANGIC_MAKS_S = 3600.0  # skills/sinema-studyo/scripts/_kod_sahne3d.py ile ayni sinir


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
                raise ValueError
            saniye = float(ham_s)
        except (TypeError, ValueError):
            raise HTTPException(status_code=422, detail="sahne3d.anim_baslangic_s sayi olmali.") from None
        if not 0.0 <= saniye <= SAHNE3D_ANIM_BASLANGIC_MAKS_S:
            raise HTTPException(status_code=422, detail="sahne3d.anim_baslangic_s 0..3600 araliginda olmali.")
        temiz["anim_baslangic_s"] = saniye
    return temiz
# Plan yazi bindirmesi (kinetik tipografi): skills/sinema-studyo/scripts/kod.py `yazi_coz` ile ayni alanlar
YAZI_KONUMLAR = ("sol", "sag")
YAZI_BASLIK_MAKS, YAZI_ALT_MAKS = 80, 140
UZUN_TIRE = "\u2014"
PLAN_SURE_MIN_S, PLAN_SURE_MAKS_S = 0.5, 120.0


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
        raise HTTPException(status_code=422, detail=f"yazi.baslik en cok {YAZI_BASLIK_MAKS}, yazi.alt en cok {YAZI_ALT_MAKS} karakter olabilir.")
    if konum not in YAZI_KONUMLAR:
        raise HTTPException(status_code=422, detail="yazi.konum sol ya da sag olmali.")
    if UZUN_TIRE in baslik or UZUN_TIRE in alt:
        raise HTTPException(status_code=422, detail="Yazi metninde uzun tire kullanilmaz.")
    return {"baslik": baslik, "alt": alt, "konum": konum}


# kod 'mimari' (three.js) plan parametreleri: skills/sinema-studyo/scripts/_kod_mimari.py ile ayni sinirlar
MIMARI_SAYI = {"kat": (3, 120, int), "kat_yuksekligi": (2.8, 6.0, float), "genislik": (8.0, 120.0, float),
               "derinlik": (8.0, 120.0, float), "modul": (0.8, 6.0, float)}
MIMARI_SECIM = {"plan": ("kare", "dikdortgen", "L"), "hareket": ("crane", "orbit", "dolly", "sabit")}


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
    mimari: dict[str, Any] | None = None,
    sahne3d: dict[str, Any] | None = None,
    yazi: dict[str, Any] | None = None,
    duration_s: float | None = None,
    kamera: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Updates per-shot engine (h3|kod), kod_sablon, and/or continuity links (location, props, characters) atomically in shotlist.json."""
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

    if engine is not None:
        if engine not in VALID_ENGINES:
            raise HTTPException(status_code=422, detail=f"Gecersiz motor: {engine!r} (h3 veya kod olmali).")
        yasak_bolge = sorted(set(_normalize_territory(sl.get("territory"))) & H3_FORBIDDEN_TERRITORIES)
        if engine == "h3" and yasak_bolge:
            raise HTTPException(
                status_code=400,
                detail=f"Gosterim bolgesi MiniMax H3 lisansi disinda ({', '.join(yasak_bolge)}): bu filmde plan H3 ile uretilemez.",
            )
        target["engine"] = engine

    if kod_sablon is not None:
        if kod_sablon not in VALID_KOD_SABLONLAR:
            raise HTTPException(status_code=422, detail=f"Gecersiz kod sablonu: {kod_sablon!r}.")
        target["kod_sablon"] = kod_sablon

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
            target[alan] = " ".join(str(deger).split())

    atomic_write_json(sl_path, sl)
    return {
        "ok": True,
        "shot_id": shot_id,
        "engine": target.get("engine", "h3"),
        "kod_sablon": target.get("kod_sablon") or "pafta",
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
    }


def _find_best_project_audio(film_dir: Path) -> str | None:
    """Finds the best available rendered audio/music track for edit.json `ses` auto-wiring."""
    mix_dir = film_dir / "06_ses" / "mix"
    if (mix_dir / "mix_youtube_14lufs.wav").is_file():
        return "06_ses/mix/mix_youtube_14lufs.wav"
    if mix_dir.is_dir():
        mixes = sorted(mix_dir.glob("mix-v*.wav"), reverse=True)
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

    edit_data: dict[str, Any] = {}
    if edit_path.exists():
        try:
            edit_data = json.loads(edit_path.read_text(encoding="utf-8")) or {}
        except ValueError:
            edit_data = {}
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
        atomic_write_json(edit_path, edit_data)

    return {"ok": True, "synced": changed, "clip_count": len(edit_data.get("klipler") or [])}


_KATMAN_RANK = {"kilit": 400.0, "harici": 350.0, "orta": 300.0, "kod": 250.0, "taslak": 100.0}
_KAPI_BONUS = {"GECTI": 100.0, "UYARI": 30.0, "RED": -200.0}


def recommend_dailies_takes(slug: str, force: bool = False) -> dict[str, Any]:
    """Scores takes per shot (layer > gate > lower noise) and marks top take SECILDI."""
    film_dir = get_project_dir(slug)
    csv_path = film_dir / "04_cekim" / "take-log.csv"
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
    changed = False
    for sid, items in by_shot.items():
        has_sel = any((r.get("karar") or "").strip().upper() == "SECILDI" for _, r in items)
        if has_sel and not force:
            continue
        best_idx, best_row = max(items, key=lambda pair: _score(pair[0], pair[1]))
        for _, r in items:
            if r is best_row:
                if (r.get("karar") or "").strip().upper() != "SECILDI":
                    r["karar"] = "SECILDI"
                    changed = True
                if (r.get("kapi") or "").strip().upper() == "RED" and not (r.get("not") or "").strip():
                    r["not"] = "Otomatik oneri secimi"
                    changed = True
                selected[sid] = r.get("take", "")
            elif (r.get("karar") or "").strip().upper() == "SECILDI":
                r["karar"] = "YEDEK"
                changed = True

    if changed:
        _write_take_log_atomic(csv_path, fieldnames, rows)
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
        if re.match(r"^-\s*m[uü]zik", ln.strip(), re.I):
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
        rest = {k: v for k, v in s.items() if k != "chain_from"}
        return {**rest, "chain_from": chain_from} if chain_from else rest

    atomic_write_json(sl_path, {**sl, "shots": [guncel(s) for s in sl["shots"]]})
