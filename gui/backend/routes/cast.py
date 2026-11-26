"""Kadro (karakter + mekan) referanslari: Turkce tarif, otomatik onizleme adaylari, notla yeniden uretim, kilitleme.

Her yazma `sinema.py gorsel karakter|mekan|revize|onayla` uzerinden gider. Dil modeli ve gorsel modeli sirayla
calisir ve her adimdan sonra bellekten bosaltilir (MLX-Serve tek model tutar)."""

from __future__ import annotations

import asyncio
import contextlib
import json
import re
import shutil
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from ..brief_draft import _yorumcu
from ..cast_ai import translate, unload_model
from ..editors import save_continuity, set_object_plans
from ..guards import film_arg, get_project_dir, validate_slug
from ..readers import read_continuity
from ..runner import runner
from .intent import _image_job_running

router = APIRouter(tags=["cast"])

# group -> (gorsel.py sub-command, folder name, file marker)
GROUPS = {"characters": ("karakter", "karakter", "kart"), "locations": ("mekan", "mekan", "plaka"),
          "objects": ("nesne", "nesne", "gorunum")}
IMG_EXT = {b"\x89PNG": "png", b"\xff\xd8\xff": "jpg", b"RIFF": "webp"}  # magic bytes -> extension
MAX_UPLOAD = 15 * 1024 * 1024
AD_RE = re.compile(r"^[a-z0-9_]{1,40}$")
SEED_START, SEED_STEP = 42, 10
IMAGE_TIMEOUT_SN = 900.0


class PreviewRequest(BaseModel):
    tr: str = ""
    en: str = ""
    aday: int = 2
    negatif: str = ""  # film-level 'never show' list (English); the skill adds its fixed list


class ReviseRequest(BaseModel):
    dosya: str
    not_tr: str


class LockRequest(BaseModel):
    dosya: str


class AdoptRequest(BaseModel):
    rel_path: str


class PlansRequest(BaseModel):
    shots: list[str]


class FromPhotoRequest(BaseModel):
    dosya: str


class TranslateRequest(BaseModel):
    text: str
    mode: str
    kind: str = "karakter"


def _check(slug: str, group: str, ad: str) -> tuple[Path, str, str]:
    validate_slug(slug)
    if group not in GROUPS:
        raise HTTPException(status_code=404, detail="Bilinmeyen kadro grubu.")
    if not AD_RE.match(ad):
        raise HTTPException(status_code=422, detail="Kisa ad yalniz kucuk harf, rakam ve alt cizgi icermeli.")
    sub, folder, _ = GROUPS[group]
    return get_project_dir(slug), sub, folder


def _candidates(film: Path, folder: str, ad: str) -> list[dict[str, str]]:
    kl = film / "01_bible" / "referans" / folder
    files = sorted((p for p in kl.glob(f"{ad}__*") if p.suffix.lower() in IMG_SUFFIX),
                   key=lambda p: p.stat().st_mtime, reverse=True) if kl.exists() else []
    return [{"rel_path": str(p.relative_to(film)), "name": p.name, "kind": _kind(p.name),
             "revize": _kind(p.name) == "revize"} for p in files]


IMG_SUFFIX = {".png", ".jpg", ".jpeg", ".webp"}


def _kind(name: str) -> str:
    if "__foto__" in name:
        return "foto"
    if "__kare__" in name:
        return "storyboard"
    return "revize" if re.search(r"__r\d+\.png$", name) else "aday"


def _all_candidates(film: Path, folder: str) -> dict[str, list[dict[str, str]]]:
    """Candidates of every id in a reference folder (also ids that are not saved in continuity.json yet)."""
    kl = film / "01_bible" / "referans" / folder
    ids = {p.name.split("__")[0] for p in kl.glob("*__*") if p.suffix.lower() in IMG_SUFFIX} if kl.exists() else set()
    return {ad: _candidates(film, folder, ad) for ad in sorted(ids)}


def _entry(film_slug: str, group: str, ad: str) -> dict[str, Any]:
    raw = (read_continuity(film_slug)["continuity"].get(group) or {}).get(ad)
    if isinstance(raw, dict):
        return dict(raw)
    return {"description": raw} if isinstance(raw, str) else {}


def _guard_gpu() -> None:
    if _image_job_running():
        raise HTTPException(status_code=409, detail="Bir cekim isi (sd-cli) calisiyor; bitince tekrar deneyin.")


def _unload_image_model() -> None:
    with contextlib.suppress(Exception):  # best effort; the next model load frees memory anyway
        import mlx_medya
        _yorumcu._post("/v1/unload-model", {"model": mlx_medya.model_sec("image")})


async def _gorsel(args: list[str]) -> str:
    try:
        code, out, err = await runner.run_capture("gorsel", args, timeout=IMAGE_TIMEOUT_SN)
    finally:
        await asyncio.to_thread(_unload_image_model)
    if code != 0:
        raise HTTPException(status_code=500, detail=(err.strip() or out.strip() or "Gorsel uretilemedi.")[-600:])
    return out


def _inside(film: Path, folder: str, ad: str, dosya: str) -> Path:
    p = (film / dosya).resolve()
    kok = (film / "01_bible" / "referans" / folder).resolve()
    if kok not in p.parents or not p.name.startswith(f"{ad}__") or not p.exists():
        raise HTTPException(status_code=422, detail="Aday dosyasi bu kayda ait degil.")
    return p


@router.get("/projects/{slug}/cast")
async def get_cast(slug: str) -> dict[str, Any]:
    validate_slug(slug)
    film = get_project_dir(slug)
    cont = read_continuity(slug)["continuity"]
    out: dict[str, Any] = {"adaylar": {g: _all_candidates(film, f) for g, (_, f, _m) in GROUPS.items()}}
    for group, (_, folder, _m) in GROUPS.items():
        items = []
        for ad, raw in (cont.get(group) or {}).items():
            e = raw if isinstance(raw, dict) else {"description": raw if isinstance(raw, str) else ""}
            items.append({"id": ad, "tr": str(e.get("tr") or ""),
                          "description": str(e.get("description") or e.get("lock_tokens") or e.get("tarif") or ""),
                          "ref": e.get("ref") or None, "candidates": _candidates(film, folder, ad)})
        out[group] = items
    out["objects"] = [{"id": ad, "tr": str((raw or {}).get("tr") or "") if isinstance(raw, dict) else "",
                       "description": str((raw or {}).get("description") or "") if isinstance(raw, dict) else str(raw or ""),
                       "ref": (raw or {}).get("ref") if isinstance(raw, dict) else None,
                       "candidates": _candidates(film, "nesne", ad)} for ad, raw in (cont.get("objects") or {}).items()]
    out["time_of_day"] = [{"id": ad, "tr": str((raw or {}).get("tr") or "") if isinstance(raw, dict) else "",
                           "description": str(raw.get("description") or "") if isinstance(raw, dict) else str(raw or "")}
                          for ad, raw in (cont.get("time_of_day") or {}).items()]
    return out


@router.post("/projects/{slug}/cast/translate")
async def post_translate(slug: str, body: TranslateRequest) -> dict[str, str]:
    validate_slug(slug)
    _guard_gpu()
    try:
        return {"text": await asyncio.to_thread(translate, body.text, body.mode, body.kind)}
    finally:
        await asyncio.to_thread(unload_model)


@router.post("/projects/{slug}/cast/{group}/{ad}/preview")
async def post_preview(slug: str, group: str, ad: str, body: PreviewRequest) -> dict[str, Any]:
    film, sub, folder = _check(slug, group, ad)
    _guard_gpu()
    en = body.en.strip()
    if not en:
        try:
            en = await asyncio.to_thread(translate, body.tr, "tr2en", sub)
        finally:
            await asyncio.to_thread(unload_model)
    adet = max(1, min(4, body.aday))
    var = sum(1 for c in _candidates(film, folder, ad) if not c["revize"])
    ek = ["--negatif", body.negatif.strip()] if body.negatif.strip() else []
    await _gorsel([sub, film_arg(slug), "--ad", ad, "--tarif", en, "--aday", str(adet),
                   "--seed", str(SEED_START + var * SEED_STEP), *ek])
    return {"en": en, "candidates": _candidates(film, folder, ad)}


@router.post("/projects/{slug}/cast/{group}/{ad}/revise")
async def post_revise(slug: str, group: str, ad: str, body: ReviseRequest) -> dict[str, Any]:
    film, sub, folder = _check(slug, group, ad)
    _guard_gpu()
    kaynak = _inside(film, folder, ad, body.dosya)
    try:
        context = str(_entry(slug, group, ad).get("description") or "")
        talimat = await asyncio.to_thread(translate, body.not_tr, "note2en", sub, None, context)
    finally:
        await asyncio.to_thread(unload_model)
    await _gorsel(["revize", film_arg(slug), f"--{sub}", ad, "--dosya", str(kaynak), "--talimat", talimat])
    return {"talimat": talimat, "candidates": _candidates(film, folder, ad)}


@router.post("/projects/{slug}/cast/{group}/{ad}/lock")
async def post_lock(slug: str, group: str, ad: str, body: LockRequest) -> dict[str, Any]:
    film, sub, folder = _check(slug, group, ad)
    kaynak = _inside(film, folder, ad, body.dosya)
    code, out, err = await runner.run_capture("gorsel", ["onayla", film_arg(slug), f"--{sub}", ad, "--dosya", str(kaynak)],
                                              timeout=60.0)
    if code != 0:
        raise HTTPException(status_code=500, detail=(err.strip() or out.strip() or "Kilitlenemedi.")[-600:])
    return {"ref": _entry(slug, group, ad).get("ref"), "uyari": out.strip()}


@router.post("/projects/{slug}/cast/{group}/{ad}/unlock")
async def post_unlock(slug: str, group: str, ad: str) -> dict[str, Any]:
    _check(slug, group, ad)
    cont = dict(read_continuity(slug)["continuity"])
    grup = dict(cont.get(group) or {})
    e = grup.get(ad)
    if isinstance(e, dict) and "ref" in e:
        grup[ad] = {k: v for k, v in e.items() if k not in ("ref", "stres")}
        save_continuity(slug, {**cont, group: grup})
    return {"ref": None}


def _shotlist(film: Path) -> list[dict[str, Any]]:
    p = film / "03_previz" / "shotlist.json"
    return json.loads(p.read_text(encoding="utf-8")).get("shots", []) if p.exists() else []


def _shot_keyframes(s: dict[str, Any]) -> list[dict[str, str]]:
    out = []
    for key, label in (("keyframe", ""), ("end_keyframe", " (son kare)")):
        if s.get(key):
            out.append({"shot": s["id"], "purpose": str(s.get("purpose") or "") + label, "rel_path": s[key]})
    return out


@router.get("/projects/{slug}/cast/{group}/{ad}/keyframes")
async def get_keyframes(slug: str, group: str, ad: str) -> dict[str, Any]:
    """Approved storyboard frames: shots that already show this id first, then the rest."""
    film, _, _ = _check(slug, group, ad)
    linked, others = [], []
    for s in _shotlist(film):
        hit = (ad in (s.get("characters") or []) if group == "characters"
               else s.get("location") == ad if group == "locations" else ad in (s.get("props") or []))
        (linked if hit else others).extend(_shot_keyframes(s))
    return {"linked": linked, "others": others}


@router.post("/projects/{slug}/cast/{group}/{ad}/adopt")
async def post_adopt(slug: str, group: str, ad: str, body: AdoptRequest) -> dict[str, Any]:
    """Copies a storyboard keyframe into the reference folder as a candidate (the original is never touched)."""
    film, _, folder = _check(slug, group, ad)
    src = (film / body.rel_path).resolve()
    kok = (film / "03_previz" / "keyframes").resolve()
    if kok not in src.parents or src.suffix.lower() not in IMG_SUFFIX or not src.exists():
        raise HTTPException(status_code=422, detail="Yalniz storyboard keyframe'leri alinabilir.")
    hedef = film / "01_bible" / "referans" / folder / f"{ad}__kare__{src.stem}{src.suffix.lower()}"
    hedef.parent.mkdir(parents=True, exist_ok=True)
    if not hedef.exists():
        shutil.copy2(src, hedef)
    return {"candidates": _candidates(film, folder, ad)}


@router.post("/projects/{slug}/cast/{group}/{ad}/upload")
async def post_upload(slug: str, group: str, ad: str, request: Request) -> dict[str, Any]:
    """A real photo of the place or object, sent as the raw request body (image/png, image/jpeg, image/webp)."""
    film, _, folder = _check(slug, group, ad)
    veri = await request.body()
    if not veri or len(veri) > MAX_UPLOAD:
        raise HTTPException(status_code=413 if veri else 422, detail="Gorsel bos ya da 15 MB'den buyuk.")
    ext = next((e for magic, e in IMG_EXT.items() if veri.startswith(magic)), None)
    if ext is None or (ext == "webp" and veri[8:12] != b"WEBP"):
        raise HTTPException(status_code=422, detail="Yalniz PNG, JPEG veya WebP gorsel yuklenebilir.")
    kl = film / "01_bible" / "referans" / folder
    kl.mkdir(parents=True, exist_ok=True)
    n = 1
    while (kl / f"{ad}__foto__{n}.{ext}").exists():
        n += 1
    (kl / f"{ad}__foto__{n}.{ext}").write_bytes(veri)
    return {"candidates": _candidates(film, folder, ad)}


@router.post("/projects/{slug}/cast/{group}/{ad}/from-photo")
async def post_from_photo(slug: str, group: str, ad: str, body: FromPhotoRequest) -> dict[str, Any]:
    """Generates from a real photo: its shape and proportions are the reference, the saved description is the brief."""
    film, sub, folder = _check(slug, group, ad)
    _guard_gpu()
    kaynak = _inside(film, folder, ad, body.dosya)
    en = str(_entry(slug, group, ad).get("description") or "").strip()
    if not en:
        raise HTTPException(status_code=422, detail="Once Turkce tarifi yazin ve kaydedin; uretim tarife gore yapilir.")
    await _gorsel(["revize", film_arg(slug), f"--{sub}", ad, "--dosya", str(kaynak), "--talimat", en, "--foto"])
    return {"candidates": _candidates(film, folder, ad)}


@router.get("/projects/{slug}/cast/objects/{ad}/plans")
async def get_object_plans(slug: str, ad: str) -> dict[str, Any]:
    film, _, _ = _check(slug, "objects", ad)
    return {"shots": [{"shot": s["id"], "purpose": str(s.get("purpose") or ""), "linked": ad in (s.get("props") or [])}
                      for s in _shotlist(film)]}


@router.put("/projects/{slug}/cast/objects/{ad}/plans")
async def put_object_plans(slug: str, ad: str, body: PlansRequest) -> dict[str, Any]:
    _check(slug, "objects", ad)
    return {"shots": set_object_plans(slug, ad, body.shots)}
