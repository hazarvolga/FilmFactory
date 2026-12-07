"""Storyboard, 3-point keyframe gate, Fotokopi Yasagi regional edit, and animatic routes."""

from __future__ import annotations

import hashlib
import json
import math
import re
import time
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..approvals import apply_to_storyboard, read_approvals, set_keyframe_gate
from ..editors import (
    archive_keyframe_version,
    atomic_write_json,
    order_state,
    reorder_shots,
    set_end_keyframe,
    undo_reorder,
    update_shot_gate,
    update_shot_meta,
)
from ..guards import (
    dry_run_store,
    film_arg,
    get_project_dir,
    resolve_project_path,
    validate_slug,
)
from ..readers import read_storyboard
from ..runner import runner

router = APIRouter(tags=["storyboard"])
SHOT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")


def _validate_shot_id(shot_id: str) -> str:
    clean = (shot_id or "").strip()
    if not clean or not SHOT_ID_RE.fullmatch(clean):
        raise HTTPException(status_code=422, detail=f"Gecersiz plan kimligi: {shot_id!r}")
    return clean


class GatePatchRequest(BaseModel):
    gates: dict[str, bool] | None = None
    keyframe: str | None = None
    note: str | None = None   # yonetmenin istege bagli goz denetimi notu; bossa kayda not yazilmaz


class ShotMetaPatchRequest(BaseModel):
    engine: Literal["h3", "kod", "blender"] | None = None
    kod_sablon: Literal["pafta", "baslik", "veri", "jenerik", "mimari", "sahne3d"] | None = None
    kod_motoru: Literal["", "cinecode", "hyperframes", "remotion"] | None = None   # "" kaldirir (proje/varsayilan)
    mimari: dict[str, Any] | None = None
    sahne3d: dict[str, Any] | None = None
    yazi: dict[str, Any] | None = None
    duration_s: float | None = None
    location: str | None = None
    props: list[str] | None = None
    characters: list[str] | None = None
    size: str | None = Field(default=None, max_length=80)
    angle: str | None = Field(default=None, max_length=80)
    move: str | None = Field(default=None, max_length=120)
    gecis: Literal["otomatik", "kesme", "dissolve"] | None = None    # onceki plana gecis: otomatik (kare eslestirme) | kesme | dissolve
    chain_tail_s: float | None = Field(default=None, ge=0, le=60, allow_inf_nan=False)   # hareket kuyrugu 0.5-1 sn; 0 kaldirir
    chain_tail_ref: bool | None = None      # kuyrugu --ref-video olarak da ver [denenmedi]
    ref_video: str | None = Field(default=None, max_length=300)    # film klasoru icinde video ya da kare klasoru; "" kaldirir


class KeyframeGenerateRequest(BaseModel):
    shot_id: str
    katman: str = "taslak"
    seed: int | None = None
    dry_run: bool = True
    confirm_token: str | None = None
    zorla: bool = False


class BoxModel(BaseModel):
    x: int
    y: int
    w: int
    h: int


class RegionalEditRequest(BaseModel):
    shot_id: str
    source_rel_path: str
    mode: str = "duzelt"  # duzelt | detay
    box: BoxModel
    instruction_en: str
    feather_px: int = 12
    dry_run: bool = False
    confirm_token: str | None = None


class AnimaticRequest(BaseModel):
    muzik_rel_path: str | None = None
    muzik_baslangic_s: float | None = Field(default=None, ge=0, le=86400, allow_inf_nan=False)
    zoom: float = 1.06


class AnimaticMusicRequest(BaseModel):
    muzik_rel_path: str | None = None
    baslangic_s: float = Field(default=0, ge=0, le=86400, allow_inf_nan=False)


def _animatik_yerlesim_yolu(slug: str) -> Path:
    return get_project_dir(slug) / "03_previz" / "animatik_yerlesim.json"


def _animatik_yerlesim(slug: str) -> dict[str, Any] | None:
    try:
        veri = json.loads(_animatik_yerlesim_yolu(slug).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(veri, dict) or not veri.get("muzik_rel_path"):
        return None
    baslangic = veri.get("baslangic_s")
    if not isinstance(baslangic, (float, int)) or not math.isfinite(baslangic) or not 0 <= baslangic <= 86400:
        return None
    return veri


@router.put("/projects/{slug}/storyboard/animatic/music")
async def put_animatic_music(slug: str, body: AnimaticMusicRequest) -> dict[str, Any]:
    validate_slug(slug)
    path = body.muzik_rel_path
    if path is not None:
        asset = resolve_project_path(slug, path, must_exist=True)
        if not asset.is_file() or asset.suffix.lower() not in (".wav", ".flac", ".mp3", ".m4a", ".aac", ".ogg"):
            raise HTTPException(status_code=422, detail="Animatik için bir ses dosyası seçin.")
    placement = {"muzik_rel_path": path, "baslangic_s": round(body.baslangic_s, 3)} if path else None
    atomic_write_json(_animatik_yerlesim_yolu(slug), placement or {})
    return {"animatik_muzik": placement}


async def _storyboard(slug: str) -> dict[str, Any]:
    data = apply_to_storyboard(slug, read_storyboard(slug), await read_approvals(slug))
    return {**data, **order_state(slug), "animatik_muzik": _animatik_yerlesim(slug)}


@router.get("/projects/{slug}/storyboard")
async def get_storyboard(slug: str) -> dict[str, Any]:
    return await _storyboard(slug)


class OrderRequest(BaseModel):
    order: list[str]


@router.put("/projects/{slug}/shots/order")
async def put_shot_order(slug: str, body: OrderRequest) -> dict[str, Any]:
    """Drag-and-drop: new shot order, backed up first; ids never change."""
    validate_slug(slug)
    reorder_shots(slug, body.order)
    return await _storyboard(slug)


@router.post("/projects/{slug}/shots/order/undo")
async def undo_shot_order(slug: str) -> dict[str, Any]:
    validate_slug(slug)
    undo_reorder(slug)
    return await _storyboard(slug)


@router.patch("/projects/{slug}/shots/{shot_id}/gate")
async def patch_shot_gate(slug: str, shot_id: str, body: GatePatchRequest) -> dict[str, Any]:
    shot_id = _validate_shot_id(shot_id)
    res = {"ok": True, "shot_id": shot_id}
    if body.keyframe is not None:
        res = update_shot_gate(slug, shot_id, keyframe_rel_path=body.keyframe)
    if body.gates is not None:
        await set_keyframe_gate(slug, shot_id, body.gates, note=body.note)
    # Siralama durumu (can_undo_order) da donsun: GET /storyboard ile ayni sekil.
    return {**res, "storyboard": await _storyboard(slug)}


def _clear_stale_blender_wait(slug: str) -> None:
    """When no pending engine=blender shots remain, clear stale blender_cekim_bekliyor from oto.json."""
    film_dir = get_project_dir(slug)
    oto_path = film_dir / "oto.json"
    if not oto_path.is_file():
        return
    try:
        oto_data = json.loads(oto_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    if not isinstance(oto_data, dict) or (not oto_data.get("blender_cekim_bekliyor") and not oto_data.get("blender_cekim_onay")):
        return
    sl_path = film_dir / "03_previz" / "shotlist.json"
    try:
        sl = json.loads(sl_path.read_text(encoding="utf-8")) if sl_path.is_file() else {}
    except (OSError, ValueError):
        sl = {}
    shots = sl.get("shots") if isinstance(sl.get("shots"), list) else []
    has_blender = any(isinstance(s, dict) and str(s.get("engine") or "").lower() == "blender" for s in shots)
    if has_blender:
        return
    was_waiting = bool(oto_data.get("blender_cekim_bekliyor"))
    oto_data.pop("blender_cekim_bekliyor", None)
    oto_data.pop("blender_cekim_onay", None)
    uyarilar = [u for u in (oto_data.get("uyarilar") or []) if not str(u).startswith("Blender cekimi onay bekliyor")]
    oto_data["uyarilar"] = uyarilar
    if (was_waiting and oto_data.get("durum") == "duraklatildi"
            and not oto_data.get("durdur_istendi")
            and not oto_data.get("referans_bekliyor")
            and not oto_data.get("blender_sahne_bekliyor")
            and not oto_data.get("h3_bekleme_nedeni")):
        oto_data["durum"] = "hazir"
    atomic_write_json(oto_path, oto_data)


@router.patch("/projects/{slug}/shots/{shot_id}/meta")
async def patch_shot_meta(slug: str, shot_id: str, body: ShotMetaPatchRequest) -> dict[str, Any]:
    """Updates a shot's engine (h3|kod|blender), kod_sablon, and/or continuity links (location, props, characters) in shotlist.json."""
    validate_slug(slug)
    shot_id = _validate_shot_id(shot_id)
    res = update_shot_meta(
        slug,
        shot_id,
        engine=body.engine,
        kod_sablon=body.kod_sablon,
        kod_motoru=body.kod_motoru,
        mimari=body.mimari,
        sahne3d=body.sahne3d,
        yazi=body.yazi,
        duration_s=body.duration_s,
        location=body.location,
        props=body.props,
        characters=body.characters,
        kamera={k: v for k, v in (("size", body.size), ("angle", body.angle), ("move", body.move)) if v is not None},
        gecis=body.gecis,
        chain_tail_s=body.chain_tail_s,
        chain_tail_ref=body.chain_tail_ref,
        ref_video=body.ref_video,
    )
    if body.engine is not None:
        _clear_stale_blender_wait(slug)
    return {**res, "storyboard": await _storyboard(slug)}


def _shot_has_locked_refs(slug: str, shot_id: str) -> bool:
    """True when the shot references at least one character, location, or object with an existing locked ref image."""
    film_dir = get_project_dir(slug)
    sl_path = film_dir / "03_previz" / "shotlist.json"
    cont_path = film_dir / "continuity.json"
    if not sl_path.exists() or not cont_path.exists():
        return False
    try:
        sl = json.loads(sl_path.read_text(encoding="utf-8"))
        cont = json.loads(cont_path.read_text(encoding="utf-8"))
    except ValueError:
        return False
    shot = next((s for s in sl.get("shots", []) if s.get("id") == shot_id), None)
    if not shot:
        return False
    checks = [
        ("locations", [shot.get("location")] if shot.get("location") else []),
        ("characters", list(shot.get("characters") or [])),
        ("objects", list(shot.get("props") or [])),
        ("time_of_day", [shot.get("time")] if shot.get("time") else []),
    ]
    for group, ids in checks:
        table = cont.get(group) or {}
        for eid in ids:
            entry = table.get(eid)
            ref = entry.get("ref") if isinstance(entry, dict) else None
            if ref and (film_dir / ref).is_file():
                return True
    return False


PLACEHOLDER_START_STATES = frozenset({
    "",
    "establish the place and the scale",
    "establish the place and scale",
})


def _default_shot_seed(slug: str, shot_id: str) -> int:
    """Deterministic per-shot seed from slug + shot_id (avoids duplicate 101 across all shots)."""
    digest = hashlib.sha256(f"{slug}:{shot_id}".encode()).digest()
    return 1000 + (int.from_bytes(digest[:4], "big") % 990000)


def _continuity_desc(entry: Any) -> str:
    if isinstance(entry, str):
        return entry.strip()
    if isinstance(entry, dict):
        return str(entry.get("description") or entry.get("lock_tokens") or entry.get("tarif") or "").strip()
    return ""


def _ensure_shot_scene_context(slug: str, shot_id: str) -> None:
    """Populates concrete scene-grounded start_state/action/niyet from senaryo.json + continuity.json
    whenever a shot has an empty or placeholder start_state so FLUX never renders an unrelated stock scene."""
    film_dir = get_project_dir(slug)
    sl_path = film_dir / "03_previz" / "shotlist.json"
    if not sl_path.exists():
        return
    try:
        sl = json.loads(sl_path.read_text(encoding="utf-8"))
    except ValueError:
        return
    shot = next((s for s in sl.get("shots", []) if s.get("id") == shot_id), None)
    if not shot:
        return

    cur_start = str(shot.get("start_state") or "").strip().lower()
    needs_start = cur_start in PLACEHOLDER_START_STATES
    needs_niyet = not shot.get("niyet")
    if not needs_start and not needs_niyet:
        return

    cont_path = film_dir / "continuity.json"
    cont = json.loads(cont_path.read_text(encoding="utf-8")) if cont_path.exists() else {}
    sen_path = film_dir / "02_senaryo" / "senaryo.json"
    sahneler = (json.loads(sen_path.read_text(encoding="utf-8")).get("sahneler") or []) if sen_path.exists() else []
    sahne = next(
        (sc for sc in sahneler if shot_id in (sc.get("planlar") or []) or sc.get("no") == shot.get("scene")),
        {},
    )

    import _plan_bagla  # skill module (on sys.path via approvals)

    eslesme = _plan_bagla.plani_bagla(shot, cont) if isinstance(cont, dict) else {}
    en_parts: list[str] = []
    for grp, key in (("characters", "characters"), ("objects", "props")):
        tbl = cont.get(grp) or {}
        ids = list(shot.get(key) or []) or list(eslesme.get(key) or [])
        for eid in ids:
            d = _continuity_desc(tbl.get(eid))
            if d:
                en_parts.append(d.rstrip("."))
    for grp, key in (("locations", "location"), ("time_of_day", "time")):
        tbl = cont.get(grp) or {}
        eid = str(shot.get(key) or eslesme.get(key) or "").strip()
        if eid and eid in tbl:
            d = _continuity_desc(tbl.get(eid))
            if d:
                en_parts.append(d.rstrip("."))

    cam = ", ".join(x for x in (str(shot.get("size") or "").strip(), str(shot.get("angle") or "").strip(), str(shot.get("move") or "").strip()) if x)
    scene_tr = str(shot.get("notes_tr") or sahne.get("olay") or shot.get("purpose") or sahne.get("baslik") or shot_id).strip()
    en_ctx = ", ".join(dict.fromkeys(en_parts))
    concrete_start = f"{cam}, {en_ctx}".strip(", ") if en_ctx else (cam or scene_tr)
    concrete_action = en_ctx or scene_tr

    if needs_start:
        shot["start_state"] = concrete_start
        if not str(shot.get("action") or "").strip():
            shot["action"] = concrete_action
    if needs_niyet:
        shot["niyet"] = {
            "soz": scene_tr,
            "plan_turu": "takip" if "track" in cam.lower() else "duragan",
            "asil_an": scene_tr,
            "baslangic": scene_tr,
            "bitis": scene_tr,
            "ses_olayi": str(shot.get("audio_tr") or shot.get("audio") or "ortam sesi"),
            "kesilemez": False,
            "en": {"start_state": concrete_start, "action": concrete_action, "end_state": concrete_start, "ses": "natural ambience only"},
            "kaynak": {a: "tarif" for a in ("plan_turu", "asil_an", "baslangic", "bitis", "ses_olayi", "kesilemez")},
            "duzeltmeler": [],
            "durum": "tamam",
        }
    atomic_write_json(sl_path, sl)


def _plan_bayatlik_oku(slug: str, shot_id: str) -> dict[str, Any]:
    """SK-9 EK: Tek bir plan icin ortak prompt + kilitli referans bayatlik durumunu okur."""
    import _plan_bagla

    bos = {
        "prompt_bayat": False,
        "prompt_bayat_neden": "",
        "ref_bayat": False,
        "ref_bayat_neden": "",
        "bayat_refler": [],
    }
    film_dir = get_project_dir(slug)
    sl_path = film_dir / "03_previz" / "shotlist.json"
    if not sl_path.is_file():
        return bos
    try:
        sl = json.loads(sl_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return bos
    shot = next((s for s in (sl.get("shots") or []) if isinstance(s, dict) and s.get("id") == shot_id), None)
    if not shot:
        return bos
    cont_path = film_dir / "continuity.json"
    try:
        cont = json.loads(cont_path.read_text(encoding="utf-8")) if cont_path.is_file() else {}
    except (OSError, ValueError):
        cont = {}
    return _plan_bagla.plan_bayatlik_durumu(film_dir, shot, cont if isinstance(cont, dict) else {})


@router.post("/projects/{slug}/keyframes/generate")
async def generate_keyframe(slug: str, body: KeyframeGenerateRequest) -> dict[str, Any]:
    validate_slug(slug)
    shot_id = _validate_shot_id(body.shot_id)
    if body.katman not in ("taslak", "orta", "kilit"):
        raise HTTPException(status_code=400, detail="katman taslak, orta veya kilit olmalidir.")

    eff_seed = body.seed if body.seed is not None else _default_shot_seed(slug, shot_id)
    import _plan_bagla

    bayat = _plan_bayatlik_oku(slug, body.shot_id)
    engel_var = bool(bayat["prompt_bayat"] or bayat["ref_bayat"])
    if engel_var and not body.zorla:
        mesaj = _plan_bagla.bayat_engel_mesaji(bayat)
        if body.dry_run:
            return {
                "dry_run": True,
                "ok": False,
                "stdout": "",
                "stderr": mesaj,
                "hata": mesaj,
                "confirm_token": None,
                "seed": eff_seed,
                "bayat_engeli": True,
                "prompt_bayat": bayat["prompt_bayat"],
                "prompt_bayat_neden": bayat["prompt_bayat_neden"],
                "ref_bayat": bayat["ref_bayat"],
                "ref_bayat_neden": bayat["ref_bayat_neden"],
                "bayat_refler": bayat["bayat_refler"],
            }
        raise HTTPException(status_code=409, detail=mesaj)

    if _shot_has_locked_refs(slug, body.shot_id):
        subcmd = "gorsel"
        argv = [
            "kare",
            film_arg(slug),
            "--shot",
            body.shot_id,
            "--hangi",
            "baslangic",
            "--aday",
            "1",
            "--seed",
            str(eff_seed),
            *(["--zorla"] if body.zorla else []),
        ]
    else:
        subcmd = "medya"
        argv = [
            "gorsel",
            "--film",
            film_arg(slug),
            "--shot",
            body.shot_id,
            "--katman",
            body.katman,
            "--seed",
            str(eff_seed),
        ]

    token_argv = [subcmd, *argv, *(["--zorla"] if (body.zorla and subcmd != "gorsel") else [])]

    if body.dry_run:
        code, out, err = await runner.run_capture(subcmd, [*argv, "--dry-run"], timeout=30.0)
        token = dry_run_store.issue(token_argv) if code == 0 else None
        yanit: dict[str, Any] = {
            "dry_run": True,
            "ok": code == 0,
            "stdout": out,
            "stderr": err,
            "confirm_token": token,
            "seed": eff_seed,
        }
        if body.zorla or engel_var:
            yanit.update({
                "bayat_uyarilar": _plan_bagla.bayat_uyari_listesi(bayat),
                "prompt_bayat": bayat["prompt_bayat"],
                "prompt_bayat_neden": bayat["prompt_bayat_neden"],
                "ref_bayat": bayat["ref_bayat"],
                "ref_bayat_neden": bayat["ref_bayat_neden"],
                "bayat_refler": bayat["bayat_refler"],
            })
        return yanit

    dry_run_store.verify(body.confirm_token, token_argv)
    _ensure_shot_scene_context(slug, body.shot_id)
    started_at = time.time()

    async def _on_done(exit_code: int) -> None:
        if exit_code != 0:
            return
        film_dir = get_project_dir(slug)
        kf_dir = film_dir / "03_previz" / "keyframes"
        if not kf_dir.is_dir():
            return
        matches = sorted(kf_dir.glob(f"{body.shot_id}__*.png"), key=lambda p: p.stat().st_mtime)
        fresh = [p for p in matches if p.stat().st_mtime >= started_at - 1.0]
        picked = (fresh or matches)[-1] if matches else None
        if picked is not None:
            rel = picked.relative_to(film_dir).as_posix()
            update_shot_gate(slug, body.shot_id, keyframe_rel_path=rel)
            await runner.run_capture("durum", [film_arg(slug)], timeout=15.0)

    job = await runner.start_job(
        subcmd,
        argv,
        label=f"Keyframe uretimi: {slug} / {body.shot_id}",
        slug=slug,
        is_gpu=True,
        on_finish=_on_done,
    )
    dry_run_store.consume(body.confirm_token)  # yalniz is baslayinca harcanir
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream", "seed": eff_seed}


def _shot_record(slug: str, shot_id: str) -> dict[str, Any]:
    shotlist = get_project_dir(slug) / "03_previz" / "shotlist.json"
    try:
        shots = json.loads(shotlist.read_text(encoding="utf-8")).get("shots", [])
    except (OSError, ValueError):
        return {}
    return next((s for s in shots if isinstance(s, dict) and s.get("id") == shot_id), {})


def _is_end_keyframe(slug: str, shot_id: str, rel_path: str) -> bool:
    """True when rel_path is the shot's chosen end frame (FLF2V); its edit must not replace the start frame."""
    shot = _shot_record(slug, shot_id)
    return bool(shot.get("end_keyframe")) and Path(shot["end_keyframe"]) == Path(rel_path)


def _target_still_source(slug: str, shot_id: str, field: str, source_rel: str, before: str) -> bool:
    """Duzeltme bitince hedef alan hala duzeltilen kareyi mi gosteriyor? Alan bastan bos idi ve hala bossa
    (okuyucu kareyi dosyadan buldu) da yazilir; yonetmen is surerken baska kare sectiyse yazilmaz."""
    current = str(_shot_record(slug, shot_id).get(field) or "")
    if not current:
        return not before
    return Path(current) == Path(source_rel)


@router.post("/projects/{slug}/keyframes/regional-edit")
async def regional_edit_keyframe(slug: str, body: RegionalEditRequest) -> dict[str, Any]:
    """Enforces Fotokopi Yasagi: edits strictly within user bounding box and archives prior PNG."""
    validate_slug(slug)
    _validate_shot_id(body.shot_id)
    src = resolve_project_path(slug, body.source_rel_path, must_exist=True)
    if body.box.w <= 4 or body.box.h <= 4:
        raise HTTPException(status_code=400, detail="Secili duzeltme bolgesi cok kucuk.")
    if not body.instruction_en.strip():
        raise HTTPException(status_code=400, detail="Ingilizce duzeltme talimati bos olamaz.")

    sub = "detay" if body.mode == "detay" else "duzelt"
    bolge = f"{max(0, body.box.x)},{max(0, body.box.y)},{body.box.w},{body.box.h}"
    # Preserve canonical output path; archive original into _eski_vN before executing
    stem = src.stem
    out_path = src.with_name(f"{stem}_edit.png")
    out_rel = str(out_path.relative_to(resolve_project_path(slug, ".", must_exist=False))) if False else (
        str(Path(body.source_rel_path).parent / f"{stem}_edit.png")
    )

    if sub == "detay":
        argv = [
            "detay",
            str(src),
            "--bolge",
            bolge,
            "--talimat",
            body.instruction_en.strip(),
            "-o",
            str(src.parent / f"{stem}_edit.png"),
        ]
    else:
        argv = [
            "duzelt",
            str(src),
            "--bolge",
            bolge,
            "--talimat",
            body.instruction_en.strip(),
            "--yumusak",
            str(max(0, min(64, body.feather_px))),
            "-o",
            str(src.parent / f"{stem}_edit.png"),
        ]

    if body.dry_run:
        token = dry_run_store.issue(["gorsel", *argv])
        return {
            "dry_run": True,
            "bolge": bolge,
            "out_rel": out_rel,
            "confirm_token": token,
        }

    dry_run_store.verify(body.confirm_token, ["gorsel", *argv])
    archived_rel = archive_keyframe_version(slug, body.source_rel_path)

    edits_end_frame = _is_end_keyframe(slug, body.shot_id, body.source_rel_path)
    target_field = "end_keyframe" if edits_end_frame else "keyframe"
    target_before = str(_shot_record(slug, body.shot_id).get(target_field) or "")
    started: dict[str, Any] = {}

    async def _on_done(exit_code: int) -> None:
        if exit_code != 0 or not (src.parent / f"{stem}_edit.png").exists():
            return
        if not _target_still_source(slug, body.shot_id, target_field, body.source_rel_path, target_before):
            job_ref = started.get("job")
            if job_ref is not None:
                job_ref.emit({"type": "log", "line": (
                    f"UYARI: {body.shot_id} {target_field} is surerken degisti; duzeltme ({out_rel}) plana yazilmadi, "
                    "dosya diskte duruyor.")})
            return
        if edits_end_frame:
            set_end_keyframe(slug, body.shot_id, out_rel)
        else:
            # Duzeltilen karede otomatik denetim isareti yeniden denetim gelene kadar korunur.
            update_shot_gate(slug, body.shot_id, keyframe_rel_path=out_rel, keep_review=True)
        await runner.run_capture("durum", [film_arg(slug)], timeout=15.0)

    job = await runner.start_job(
        "gorsel",
        argv,
        label=f"Bolgesel duzeltme: {body.shot_id} ({bolge})",
        slug=slug,
        is_gpu=True,
        on_finish=_on_done,
    )
    started["job"] = job
    dry_run_store.consume(body.confirm_token)  # yalniz is baslayinca harcanir
    return {
        "ok": True,
        "archived_rel": archived_rel,
        "out_rel": out_rel,
        "job_id": job.job_id,
        "stream_url": f"/api/jobs/{job.job_id}/stream",
    }


@router.post("/projects/{slug}/storyboard/board")
async def build_storyboard_board(slug: str) -> dict[str, Any]:
    validate_slug(slug)
    job = await runner.start_job(
        "storyboard",
        ["tahta", film_arg(slug), "--sutun", "3", "--sayfa", "9"],
        label=f"Storyboard paftasi: {slug}",
        slug=slug,
        is_gpu=False,
    )
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream"}


@router.post("/projects/{slug}/storyboard/animatic")
async def build_storyboard_animatic(slug: str, body: AnimaticRequest) -> dict[str, Any]:
    validate_slug(slug)
    argv = ["animatic", film_arg(slug), "--zoom", str(body.zoom)]
    if body.muzik_rel_path:
        wav = resolve_project_path(slug, body.muzik_rel_path, must_exist=True)
        argv.extend(["--muzik", str(wav)])
        if body.muzik_baslangic_s is not None:
            argv.extend(["--muzik-baslangic", str(body.muzik_baslangic_s)])
    job = await runner.start_job(
        "storyboard",
        argv,
        label=f"Animatik olusturma: {slug}",
        slug=slug,
        is_gpu=False,
    )
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream"}
