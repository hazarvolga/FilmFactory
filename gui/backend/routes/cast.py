"""Kadro (karakter + mekan) referanslari: Turkce tarif, otomatik onizleme adaylari, notla yeniden uretim, kilitleme.

Her yazma `sinema.py gorsel karakter|mekan|revize|onayla` uzerinden gider. Dil modeli ve gorsel modeli sirayla
calisir ve her adimdan sonra bellekten bosaltilir (MLX-Serve tek model tutar)."""

from __future__ import annotations

import asyncio
import contextlib
import json
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from .. import cast_suggest
from ..approvals import skill_error
from ..brief_draft import _yorumcu
from ..cast_ai import structure_character, translate, unload_model
from ..editors import atomic_write_text_unlocked, unlock_continuity_ref
from ..guards import (
    dry_run_store,
    film_arg,
    get_project_dir,
    gpu_coordinator,
    resolve_project_path,
    validate_slug,
)
from ..readers import read_continuity, read_object_glb_info
from ..runner import runner
from . import cast_gate

import _karakter  # skill module  # isort: skip
import _karakter_sayfa  # skill module  # isort: skip
import _bulut_kullanim  # skill module  # isort: skip
import _kart_oner  # skill module  # isort: skip
import _kart_profil  # skill module  # isort: skip
import _kimlik_eslestir  # skill module  # isort: skip
import _ortak  # skill module  # isort: skip
import _yapi  # skill module (on sys.path via brief_draft)  # isort: skip

router = APIRouter(tags=["cast"])

# group -> (gorsel.py sub-command, folder name, file marker)
GROUPS = {"characters": ("karakter", "karakter", "kart"), "locations": ("mekan", "mekan", "plaka"),
          "objects": ("nesne", "nesne", "gorunum"), "time_of_day": ("isik", "isik", "isik")}
FLAG = {"characters": "karakter", "locations": "mekan", "objects": "nesne", "time_of_day": "saat"}  # gorsel.py id option per group
MAX_UPLOAD = 15 * 1024 * 1024
AD_RE = re.compile(r"^[a-z0-9_]{1,40}$")
SEED_START, SEED_STEP = 42, 10
IMAGE_TIMEOUT_SN = 900.0


class PreviewRequest(BaseModel):
    tr: str = ""
    en: str = ""
    aday: int = 2
    negatif: str = ""  # film-level 'never show' list (English); the skill adds its fixed list
    async_job: bool = False
    flux: bool = False
    dry_run: bool = False
    confirm_token: str | None = Field(None, max_length=64)


class ReviseRequest(BaseModel):
    dosya: str
    not_tr: str
    async_job: bool = False


class LockRequest(BaseModel):
    dosya: str


class AdoptRequest(BaseModel):
    rel_path: str


class PlansRequest(BaseModel):
    shots: list[str]


class FromPhotoRequest(BaseModel):
    dosya: str


class KindRequest(BaseModel):
    tur: str


class TranslateRequest(BaseModel):
    text: str
    mode: str
    kind: str = "karakter"
    item_id: str = ""


class ContinuitySuggestRequest(BaseModel):
    group: str
    item_id: str
    current_text: str = ""


class ObjectGlbRequest(BaseModel):
    name: str
    group: str = "objects"
    image_rel_path: str | None = None


def _check(slug: str, group: str, ad: str) -> tuple[Path, str, str]:
    validate_slug(slug)
    if group not in GROUPS:
        raise HTTPException(status_code=404, detail="Bilinmeyen kadro grubu.")
    if not AD_RE.match(ad):
        raise HTTPException(status_code=422, detail="Kisa ad yalniz kucuk harf, rakam ve alt cizgi icermeli.")
    sub, folder, _ = GROUPS[group]
    return get_project_dir(slug), sub, folder


def _yan_bilgi(p: Path) -> dict[str, Any]:
    """Adayin yan dosyasindan (<dosya>.json) uretim yolu rozeti: yol, aci, guvence, kontrol_gerekli."""
    yan = p.with_name(p.name + ".json")
    try:
        veri = json.loads(yan.read_text(encoding="utf-8")) if yan.exists() else {}
    except ValueError:
        return {}
    return {k: veri[k] for k in ("yol", "aci", "guvence", "model") if isinstance(veri.get(k), str)} | (
        {"kontrol_gerekli": True} if veri.get("kontrol_gerekli") is True else {})


def _candidates(film: Path, folder: str, ad: str) -> list[dict[str, Any]]:
    kl = film / "01_bible" / "referans" / folder
    files = sorted((p for p in kl.glob(f"{ad}__*") if p.suffix.lower() in IMG_SUFFIX and "__3d_kaynak" not in p.name
                    and not _SAYFA_KOPYA.search(p.name)),
                   key=lambda p: p.stat().st_mtime, reverse=True) if kl.exists() else []
    return [{"rel_path": str(p.relative_to(film)), "name": p.name, "kind": _kind(p.name),
             "revize": _kind(p.name) in ("revize", "turetilmis"), **_yan_bilgi(p)} for p in files]


IMG_SUFFIX = {".png", ".jpg", ".jpeg", ".webp"}
_SAYFA_KOPYA = re.compile(r"__sayfa__.*__(?:tek|yuz)\.png$")   # keyframe icin panel kopyasi/yedek kirpma: aday degil


def _kind(name: str) -> str:
    if "__sayfa__" in name:   # karakter sayfasi birlesik PNG (Faz C, routes/cast_sheet.py)
        return "sayfa"
    if "__foto__" in name:
        return "foto"
    if "__kare__" in name:
        return "storyboard"
    if "__glb_boyama__" in name or re.search(r"__f\d+\.png$", name):   # gercek kaynaktan veya 3B GLB'den turetilmis nesne referansi
        return "turetilmis"
    if "__iskelet__" in name and not re.search(r"__r\d+\.png$", name):   # kural tabanli iskeletten boyanmis referans
        return "iskeletten"
    return "revize" if re.search(r"__r\d+\.png$", name) else "aday"


def _all_candidates(film: Path, folder: str) -> dict[str, list[dict[str, Any]]]:
    """Candidates of every id in a reference folder (also ids that are not saved in continuity.json yet)."""
    kl = film / "01_bible" / "referans" / folder
    ids = {p.name.split("__")[0] for p in kl.glob("*__*") if p.suffix.lower() in IMG_SUFFIX} if kl.exists() else set()
    return {ad: _candidates(film, folder, ad) for ad in sorted(ids)}


def _entry(film_slug: str, group: str, ad: str) -> dict[str, Any]:
    raw = (read_continuity(film_slug)["continuity"].get(group) or {}).get(ad)
    if isinstance(raw, dict):
        return dict(raw)
    return {"description": raw} if isinstance(raw, str) else {}


def _structure_text(entry: dict[str, Any]) -> str:
    """Gerceklik kritik nesnenin yapi karti tek satir (bos kart: bos metin)."""
    return _yapi.kart_metni(_yapi.kart_oku(entry))


def _unload_image_model(flux: bool = False) -> None:
    with contextlib.suppress(Exception):  # best effort; the next model load frees memory anyway
        import mlx_medya
        model = mlx_medya.flux_model_sec() if flux else mlx_medya.model_sec("image")
        _yorumcu._post("/v1/unload-model", {"model": model})


async def _gorsel(args: list[str], *, already_locked: bool = False, flux: bool = False) -> str:
    async def _run() -> tuple[int, str, str]:
        try:
            return await runner.run_capture("gorsel", args, timeout=IMAGE_TIMEOUT_SN)
        finally:
            await asyncio.to_thread(_unload_image_model, flux)

    if already_locked:
        code, out, err = await _run()
    else:
        async with gpu_coordinator.lease(
            f"Kadro gorsel ({args[0] if args else 'gorsel'})",
            kind="gpu",
            wait_timeout_s=20.0,
        ):
            code, out, err = await _run()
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
            item: dict[str, Any] = {
                "id": ad, "tr": str(e.get("tr") or ""),
                "description": str(e.get("description") or e.get("lock_tokens") or e.get("tarif") or ""),
                "tarif_onceki": str(e.get("tarif_onceki") or ""),
                "tarif_kaynak": str(e.get("tarif_kaynak") or ""),
                "kontrol_gerekli": bool(e.get("kontrol_gerekli")),
                "ref": e.get("ref") or None,
                "ref_bayat": bool(e.get("ref_bayat")),
                "ref_bayat_neden": str(e.get("ref_bayat_neden") or ""),
                "candidates": _candidates(film, folder, ad),
                "kritik": bool(e.get("kritik")),
                "tur": _karakter.karakter_turu(e) if group == "characters" else str(e.get("tur") or ""),
                "tur_acik": e.get("tur") in _karakter.TURLER if group == "characters" else None,
            }
            if group == "characters":
                item["alanlar"] = _kart_profil.karakter_alanlari(e)
                raw_tr = e.get("alanlar_tr") if isinstance(e.get("alanlar_tr"), dict) else {}
                item["alanlar_tr"] = {
                    k: str(raw_tr[k]).strip()
                    for k in _kart_profil.KARAKTER_GORSEL_ALANLARI
                    if isinstance(raw_tr.get(k), str) and raw_tr[k].strip()
                }
                raw_on = e.get("onerilen_alanlar") if isinstance(e.get("onerilen_alanlar"), list) else []
                item["onerilen_alanlar"] = [
                    str(k) for k in raw_on if str(k) in _kart_profil.KARAKTER_GORSEL_ALANLARI
                ]
            if group == "objects":
                glb_rel_path, glb_previews = read_object_glb_info(film, ad, e)
                item["glb_rel_path"] = glb_rel_path
                item["glb_previews"] = glb_previews
            elif group in ("characters", "locations"):
                glb_raw = e.get("glb")
                glb_saved = (film / glb_raw) if isinstance(glb_raw, str) and glb_raw.strip() else None
                glb_a = film / "01_bible" / "referans" / folder / f"{ad}.glb"
                glb_b = film / "01_bible" / "referans" / folder / "_glb" / f"{ad}.glb"
                glb_file = (
                    glb_saved if (glb_saved and glb_saved.is_file())
                    else (glb_a if glb_a.is_file() else (glb_b if glb_b.is_file() else None))
                )
                item["glb_rel_path"] = str(glb_file.relative_to(film)).replace("\\", "/") if glb_file else None
                prev_dir = film / "01_bible" / "referans" / folder / f"{ad}__glb_onizleme" / "kareler"
                item["glb_previews"] = (
                    [str(p.relative_to(film)).replace("\\", "/") for p in sorted(prev_dir.glob("*.png"))[:3]]
                    if prev_dir.is_dir()
                    else []
                )
                if group == "locations":
                    kaynak_nesne = str(e.get("kaynak_nesne") or "").strip()
                    bolge = str(e.get("bolge") or "").strip()
                    item["kaynak_nesne"] = kaynak_nesne or None
                    item["bolge"] = bolge or None
                    if kaynak_nesne and not item["glb_rel_path"]:
                        objs = cont.get("objects") if isinstance(cont.get("objects"), dict) else {}
                        hedef_obj = objs.get(kaynak_nesne)
                        obj_dict = hedef_obj if isinstance(hedef_obj, dict) else {}
                        obj_glb_rel, obj_previews = read_object_glb_info(film, kaynak_nesne, obj_dict)
                        if obj_glb_rel:
                            item["glb_rel_path"] = obj_glb_rel
                            item["glb_previews"] = obj_previews
            if group in ("objects", "characters", "locations"):
                item["blender_cikis_var"] = (
                    film / "01_bible" / "referans" / folder / "_blender_cikis" / f"{ad}.glb"
                ).is_file()
                ref_dir = film / "01_bible" / "referans" / folder
                cutout_file = ref_dir / f"{ad}.cutout.png"
                if not cutout_file.is_file():
                    alt_cutout = ref_dir / "_glb" / f"{ad}.cutout.png"
                    cutout_file = alt_cutout if alt_cutout.is_file() else cutout_file
                if cutout_file.is_file():
                    cutout_rel = str(cutout_file.relative_to(film)).replace("\\", "/")
                    item["cutout_url"] = (
                        f"/api/media/{quote(slug, safe='')}/"
                        + "/".join(quote(p, safe="") for p in cutout_rel.split("/"))
                    )
                else:
                    item["cutout_url"] = None
            items.append(item)
        out[group] = items
    out["glb_var"] = any(
        bool(item.get("glb_rel_path"))
        for g in ("characters", "locations", "objects")
        for item in out.get(g, [])
    ) or _karakter_sayfa.filmde_glb_var(film)
    return out


@router.post("/projects/{slug}/cast/translate")
async def post_translate(slug: str, body: TranslateRequest) -> dict[str, Any]:
    validate_slug(slug)
    item_id = (body.item_id or "").strip()
    if item_id and not AD_RE.match(item_id):
        raise HTTPException(status_code=422, detail="Kısa ad yalnız küçük harf, rakam ve alt çizgi içermeli.")
    if body.mode == "tr2en" and body.kind == "karakter":
        film = get_project_dir(slug)
        async with gpu_coordinator.lease(f"Kadro yapilandirma: {slug}", kind="mlx", wait_timeout_s=15.0):
            try:
                return await asyncio.to_thread(structure_character, body.text, film_dir=film, item_id=item_id)
            finally:
                await asyncio.to_thread(unload_model)
    async with gpu_coordinator.lease(f"Kadro ceviri: {slug}", kind="mlx", wait_timeout_s=15.0):
        try:
            with _bulut_kullanim.film_baglami(slug):
                return {"text": await asyncio.to_thread(translate, body.text, body.mode, body.kind)}
        finally:
            await asyncio.to_thread(unload_model)


@router.post("/projects/{slug}/cast/{group}/{ad}/preview")
async def post_preview(slug: str, group: str, ad: str, body: PreviewRequest) -> dict[str, Any]:
    """Aday gorsel uretimi; once `dry_run` (belirtec), sonra belirtecle gercek cagri (routes/cast_gate.py)."""
    film, sub, folder = _check(slug, group, ad)
    en = body.en.strip()
    if body.flux and not (en or body.tr.strip()):
        raise HTTPException(status_code=422, detail="Görsel aday için kart tarifi gerekli.")
    adet = max(1, min(4, body.aday))
    ek = ["--negatif", body.negatif.strip()] if body.negatif.strip() else []
    if body.flux:
        ek.append("--flux")

    def _argv(tarif: str) -> list[str]:   # tohum aday sayisina bagli: arada aday olusursa belirtec gecmez
        var = sum(1 for c in _candidates(film, folder, ad) if not c["revize"])
        return [sub, film_arg(slug), "--ad", ad, "--tarif", tarif, "--aday", str(adet),
                "--seed", str(SEED_START + var * SEED_STEP), *ek]

    if body.dry_run:
        if not en:
            async with gpu_coordinator.lease(f"Kadro ceviri ({ad}): {slug}", kind="mlx", wait_timeout_s=15.0):
                try:
                    en = await asyncio.to_thread(translate, body.tr, "tr2en", sub)
                finally:
                    await asyncio.to_thread(unload_model)
        return await cast_gate.dry_run_payload(en, _argv(en), ad, adet)

    if body.async_job:
        argv = cast_gate.checked_argv(en, body.confirm_token, _argv)

        async def _on_finish(_code: int) -> None:
            await asyncio.to_thread(_unload_image_model, body.flux)

        job = await runner.start_job(
            "gorsel",
            argv,
            label=f"Kadro onizleme ({ad}): {slug}",
            slug=slug,
            is_gpu=True,
            pre_start=cast_gate.pre_start,
            on_finish=_on_finish,
            wait_timeout_s=20.0,
        )
        dry_run_store.consume(body.confirm_token)  # yalniz is baslayinca harcanir
        return {
            "job_id": job.job_id,
            "status": job.status,
            "stream_url": f"/api/jobs/{job.job_id}/stream",
            "en": en,
        }

    async with gpu_coordinator.lease(f"Kadro onizleme ({ad}): {slug}", kind="gpu", wait_timeout_s=20.0):
        argv = cast_gate.checked_argv(en, body.confirm_token, _argv)
        await cast_gate.pre_start()
        dry_run_store.consume(body.confirm_token)
        await _gorsel(argv, already_locked=True, flux=body.flux)
    return {"en": en, "candidates": _candidates(film, folder, ad)}


@router.post("/projects/{slug}/cast/{group}/{ad}/revise")
async def post_revise(slug: str, group: str, ad: str, body: ReviseRequest) -> dict[str, Any]:
    film, sub, folder = _check(slug, group, ad)
    kaynak = _inside(film, folder, ad, body.dosya)
    if "__sayfa__" in kaynak.name:   # birlesik sayfa butun halde edit'e gitmez (Faz C, routes/cast_sheet.py)
        raise HTTPException(status_code=422, detail="Karakter sayfası panelleri 'Paneli düzelt' ile düzeltilir.")
    context = str(_entry(slug, group, ad).get("description") or "")

    if body.async_job:
        async with gpu_coordinator.lease(f"Kadro ceviri ({ad}): {slug}", kind="mlx", wait_timeout_s=15.0):
            try:
                talimat = await asyncio.to_thread(translate, body.not_tr, "note2en", sub, None, context)
            finally:
                await asyncio.to_thread(unload_model)
        argv = ["revize", film_arg(slug), f"--{FLAG[group]}", ad, "--dosya", str(kaynak), "--talimat", talimat]

        async def _on_finish(_code: int) -> None:
            await asyncio.to_thread(_unload_image_model)

        job = await runner.start_job(
            "gorsel",
            argv,
            label=f"Kadro revize ({ad}): {slug}",
            slug=slug,
            is_gpu=True,
            on_finish=_on_finish,
            wait_timeout_s=20.0,
        )
        return {
            "job_id": job.job_id,
            "status": job.status,
            "stream_url": f"/api/jobs/{job.job_id}/stream",
            "talimat": talimat,
        }

    async with gpu_coordinator.lease(f"Kadro revize ({ad}): {slug}", kind="gpu", wait_timeout_s=20.0):
        try:
            talimat = await asyncio.to_thread(translate, body.not_tr, "note2en", sub, None, context)
        finally:
            await asyncio.to_thread(unload_model)
        argv = ["revize", film_arg(slug), f"--{FLAG[group]}", ad, "--dosya", str(kaynak), "--talimat", talimat]
        await _gorsel(argv, already_locked=True)
    return {"talimat": talimat, "candidates": _candidates(film, folder, ad)}


@router.post("/projects/{slug}/cast/{group}/{ad}/lock")
async def post_lock(slug: str, group: str, ad: str, body: LockRequest) -> dict[str, Any]:
    film, _, folder = _check(slug, group, ad)
    kaynak = _inside(film, folder, ad, body.dosya)
    try:
        _karakter_sayfa.kilit_denetle(film, group, ad, kaynak)   # bozuk sayfa kullanici hatasidir (422), CLI'a gitmez
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"Karakter sayfası geçersiz: {exc}") from exc
    code, out, err = await runner.run_capture("gorsel", ["onayla", film_arg(slug), f"--{FLAG[group]}", ad, "--dosya", str(kaynak)],
                                              timeout=60.0)
    if code != 0:
        raise HTTPException(status_code=500, detail=(err.strip() or out.strip() or "Kilitlenemedi.")[-600:])
    entry = _entry(slug, group, ad)
    return {"ref": entry.get("ref"), "ref_bayat": bool(entry.get("ref_bayat")), "uyari": out.strip()}


@router.post("/projects/{slug}/cast/{group}/{ad}/unlock")
async def post_unlock(slug: str, group: str, ad: str) -> dict[str, Any]:
    _check(slug, group, ad)
    return unlock_continuity_ref(slug, group, ad)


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
               else s.get("location") == ad if group == "locations" else s.get("time") == ad if group == "time_of_day"
               else ad in (s.get("props") or []))
        (linked if hit else others).extend(_shot_keyframes(s))
    return {"linked": linked, "others": others}


async def _skill(args: list[str], timeout: float = 60.0) -> str:
    """A reference-folder or shotlist write: always `sinema.py gorsel ...` (same rules as for the agents)."""
    code, out, err = await runner.run_capture("gorsel", args, timeout=timeout)
    if code != 0:
        msg = skill_error(out, err)
        raise HTTPException(status_code=404 if "plan bulunamadi" in msg else 422, detail=msg)
    return out


@router.post("/projects/{slug}/cast/{group}/{ad}/adopt")
async def post_adopt(slug: str, group: str, ad: str, body: AdoptRequest) -> dict[str, Any]:
    """Copies a storyboard keyframe into the reference folder as a candidate (the original is never touched)."""
    film, _, folder = _check(slug, group, ad)
    await _skill(["kare-al", film_arg(slug), f"--{FLAG[group]}", ad, "--kare", body.rel_path])
    return {"candidates": _candidates(film, folder, ad)}


@router.post("/projects/{slug}/cast/{group}/{ad}/upload")
async def post_upload(slug: str, group: str, ad: str, request: Request) -> dict[str, Any]:
    """A real photo of the place or object, sent as the raw request body (image/png, image/jpeg, image/webp)."""
    film, _, folder = _check(slug, group, ad)
    veri = await request.body()
    if not veri or len(veri) > MAX_UPLOAD:
        raise HTTPException(status_code=413 if veri else 422, detail="Gorsel bos ya da 15 MB'den buyuk.")
    with tempfile.NamedTemporaryFile(suffix=".upload", delete=False) as f:
        f.write(veri)
        tmp = Path(f.name)
    try:
        await _skill(["foto-ekle", film_arg(slug), f"--{FLAG[group]}", ad, "--dosya", str(tmp)])
    finally:
        tmp.unlink(missing_ok=True)
    return {"candidates": _candidates(film, folder, ad)}


@router.post("/projects/{slug}/cast/{group}/{ad}/from-photo")
async def post_from_photo(slug: str, group: str, ad: str, body: FromPhotoRequest) -> dict[str, Any]:
    """Generates from a real photo: its shape and proportions are the reference, the saved description is the brief."""
    film, _, folder = _check(slug, group, ad)
    kaynak = _inside(film, folder, ad, body.dosya)
    en = str(_entry(slug, group, ad).get("description") or "").strip()
    if not en:
        raise HTTPException(status_code=422, detail="Once Turkce tarifi yazin ve kaydedin; uretim tarife gore yapilir.")
    kart = _structure_text(_entry(slug, group, ad))
    await _gorsel(["revize", film_arg(slug), f"--{FLAG[group]}", ad, "--dosya", str(kaynak), "--talimat",
                   en + (f". Structure: {kart}" if kart else ""), "--foto"])
    return {"candidates": _candidates(film, folder, ad)}


@router.get("/projects/{slug}/cast/objects/{ad}/plans")
async def get_object_plans(slug: str, ad: str) -> dict[str, Any]:
    film, _, _ = _check(slug, "objects", ad)
    return {"shots": [{"shot": s["id"], "purpose": str(s.get("purpose") or ""), "linked": ad in (s.get("props") or [])}
                      for s in _shotlist(film)]}


@router.put("/projects/{slug}/cast/objects/{ad}/plans")
async def put_object_plans(slug: str, ad: str, body: PlansRequest) -> dict[str, Any]:
    _check(slug, "objects", ad)
    await _skill(["nesne-plan", film_arg(slug), "--nesne", ad, "--planlar", ",".join(body.shots)])
    return {"shots": body.shots}


class SourceObjectRequest(BaseModel):
    kaynak_nesne: str = ""
    bolge: str = ""


_GECERLI_BOLGELER = ("", "guverte", "alt_guverte", "ic", "dis")


@router.put("/projects/{slug}/cast/locations/{ad}/source-object")
async def put_location_source_object(slug: str, ad: str, body: SourceObjectRequest) -> dict[str, Any]:
    """Mekani bir hero nesnenin 3B .glb modeline (orn. amat_kalyonu) ve bolgesine (guverte/alt_guverte/ic/dis) baglar."""
    _check(slug, "locations", ad)
    kn = str(body.kaynak_nesne or "").strip()
    bolge = str(body.bolge or "").strip()
    if bolge not in _GECERLI_BOLGELER:
        raise HTTPException(status_code=422, detail=f"Bolge su degerlerden biri olmali: {', '.join(b for b in _GECERLI_BOLGELER if b)}.")
    yol = get_project_dir(slug) / "continuity.json"
    with _ortak.dosya_kilidi(yol):
        cont = _ortak.json_oku(yol, {}) or {}
        locs = cont.get("locations") or {}
        if ad not in locs:
            raise HTTPException(status_code=404, detail="Mekan kayitli degil.")
        if kn and kn not in (cont.get("objects") or {}):
            raise HTTPException(status_code=404, detail=f"Kaynak nesne kayitli degil: {kn}")
        kayit = dict(locs[ad]) if isinstance(locs[ad], dict) else {"description": str(locs[ad])}
        if kn:
            kayit["kaynak_nesne"] = kn
            if bolge:
                kayit["bolge"] = bolge
            else:
                kayit.pop("bolge", None)
        else:
            kayit.pop("kaynak_nesne", None)
            kayit.pop("bolge", None)
        _ortak.json_yaz(yol, {**cont, "locations": {**locs, ad: kayit}})
    return {"id": ad, "kaynak_nesne": kayit.get("kaynak_nesne") or "", "bolge": kayit.get("bolge") or ""}


@router.put("/projects/{slug}/cast/characters/{ad}/kind")
async def put_character_kind(slug: str, ad: str, body: KindRequest) -> dict[str, Any]:
    """Yonetmen karari: karakter turu (insan | hayvan | yaratik). Referans istemi, negatif liste ve anatomi kurali bunu izler."""
    _check(slug, "characters", ad)
    if body.tur not in _karakter.TURLER:
        raise HTTPException(status_code=422, detail=f"Tur su degerlerden biri olmali: {', '.join(_karakter.TURLER)}.")
    yol = get_project_dir(slug) / "continuity.json"
    with _ortak.dosya_kilidi(yol):
        cont = _ortak.json_oku(yol, {}) or {}
        kayit = (cont.get("characters") or {}).get(ad)
        if kayit is None:
            raise HTTPException(status_code=404, detail="Karakter kayitli degil.")
        kayit = dict(kayit) if isinstance(kayit, dict) else {"description": str(kayit)}
        _ortak.json_yaz(yol, {**cont, "characters": {**cont["characters"], ad: {**kayit, "tur": body.tur}}})
    return {"id": ad, "tur": body.tur}


def _llm_cagri(sistem: str, kullanici: str, sicaklik: float, sema: dict[str, Any]) -> list[dict[str, Any]]:
    """Hikaye dil modeline grubun kendi semasiyla sorar (cekirdek skill'de: `_kart_oner.yerel_llm`)."""
    return _kart_oner.yerel_llm(sistem, kullanici, sicaklik, sema)


@router.post("/projects/{slug}/continuity/suggest")
async def post_continuity_suggest(slug: str, body: ContinuitySuggestRequest) -> dict[str, Any]:
    """Kartin KENDISINE ozel en cok 3 FLUX tarifi onerir; her sekme kendi alan semasiyla ve senaryo sahnelerinden gelen
    kanitla calisir. `characters` grubunda belirlenimci oz-denetim + 1 tekrar uygulanir; hic gecerli oneri kalmazsa
    `neden` dondurulur."""
    validate_slug(slug)
    if body.group not in GROUPS:
        raise HTTPException(status_code=422, detail="Bilinmeyen sureklilik grubu.")
    film = get_project_dir(slug)
    cont = read_continuity(slug)["continuity"]
    grup_kayitlari = cont.get(body.group) if isinstance(cont.get(body.group), dict) else {}
    if body.item_id not in grup_kayitlari:
        es_id, _ = _kimlik_eslestir.eslesen_kimlik(
            body.group,
            body.item_id,
            grup_kayitlari,
            tr=body.current_text,
            description=body.current_text,
        )
        if es_id:
            return {
                "ok": True,
                "suggestions": [],
                "zaten_kayitli": True,
                "kimlik": es_id,
                "neden": f"'{body.item_id}' zaten kayıtlı '{es_id}' kimliği ile aynı varlık.",
            }
    async with gpu_coordinator.lease(f"Sureklilik onerisi ({body.item_id}): {slug}", kind="mlx", wait_timeout_s=15.0):
        try:
            suggestions, neden = await asyncio.to_thread(
                cast_suggest.oner_sonuc, film, cont, body.group, body.item_id, body.current_text, _llm_cagri
            )
            return {"ok": True, "suggestions": suggestions, **({"neden": neden} if neden else {})}
        finally:
            await asyncio.to_thread(unload_model)


_GLB_GROUP_DIR = {"characters": "karakter", "objects": "nesne", "locations": "mekan"}
_MAX_GLB_UPLOAD = 35 * 1024 * 1024


@router.post("/projects/{slug}/cast/object-glb")
async def post_object_glb(slug: str, body: ObjectGlbRequest) -> dict[str, Any]:
    """Karakter, mekan veya nesne icin yerel 3D GLB uretim isini (`sinema.py gorsel glb`) baslatir."""
    validate_slug(slug)
    if body.group not in _GLB_GROUP_DIR:
        raise HTTPException(status_code=422, detail="group yalniz characters, objects veya locations olabilir.")
    if not AD_RE.match(body.name):
        raise HTTPException(status_code=422, detail="Ad yalniz kucuk harf, rakam ve alt cizgi icermeli.")
    grup_cli = _GLB_GROUP_DIR[body.group]
    argv = ["glb", film_arg(slug), "--nesne", body.name, "--grup", grup_cli]
    if body.image_rel_path and body.image_rel_path.strip():
        img_path = resolve_project_path(slug, body.image_rel_path.strip())
        if not img_path.is_file():
            raise HTTPException(status_code=422, detail="Verilen 2D gorsel dosyasi bulunamadi.")
        argv += ["--gorsel", str(img_path)]

    async def _pre_start() -> None:
        await asyncio.to_thread(_unload_image_model)

    job = await runner.start_job(
        "gorsel",
        argv,
        label=f"3D GLB ({body.name}): {slug}",
        slug=slug,
        is_gpu=True,
        pre_start=_pre_start,
        wait_timeout_s=20.0,
    )
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream"}


async def _blender_komut(slug: str, group: str, ad: str, komut: str) -> dict[str, Any]:
    """`sinema.py blender ac|glb-al` komutunu karta uygular; cikti JSON'unu dondurur, hatada okunur mesaj verir."""
    validate_slug(slug)
    if group not in _GLB_GROUP_DIR:
        raise HTTPException(status_code=422, detail="group yalniz characters, objects veya locations olabilir.")
    if not AD_RE.match(ad):
        raise HTTPException(status_code=422, detail="Ad yalniz kucuk harf, rakam ve alt cizgi icermeli.")
    code, out, err = await runner.run_capture(
        "blender", [komut, film_arg(slug), "--grup", _GLB_GROUP_DIR[group], "--ad", ad, "--json"], timeout=120.0)
    if code != 0:
        raise HTTPException(status_code=400, detail=skill_error(out, err))
    try:
        return json.loads(out.strip().splitlines()[-1])
    except (ValueError, IndexError) as exc:
        raise HTTPException(status_code=500, detail="Blender komutunun ciktisi okunamadi.") from exc


@router.post("/projects/{slug}/cast/{group}/{ad}/blender-ac")
async def post_blender_ac(slug: str, group: str, ad: str) -> dict[str, Any]:
    """Kartin .glb'sini Blender'da acar; disa aktarilacak yol panoya kopyalanir (duzenledikten sonra oraya kaydedin)."""
    sonuc = await _blender_komut(slug, group, ad, "ac")
    tam_yol = get_project_dir(slug) / sonuc["export_yolu"]
    with contextlib.suppress(OSError, subprocess.SubprocessError):
        await asyncio.to_thread(subprocess.run, ["pbcopy"], input=str(tam_yol).encode("utf-8"), timeout=5, check=False)
    return {**sonuc, "mesaj": f"Blender açıldı. Düzenleyince Dosya > Dışa Aktar > glTF 2.0 (.glb) ile şuraya kaydedin (yol panoda): {tam_yol}"}


@router.post("/projects/{slug}/cast/{group}/{ad}/blender-al")
async def post_blender_al(slug: str, group: str, ad: str) -> dict[str, Any]:
    """Blender'dan disa aktarilan .glb'yi dogrulayip karta kilitler (eski surum .bak olur)."""
    return await _blender_komut(slug, group, ad, "glb-al")


@router.post("/projects/{slug}/cast/upload-glb")
async def upload_asset_glb(
    slug: str,
    group: str,
    name: str,
    request: Request,
) -> dict[str, Any]:
    """Meshy / Mixamo / Blender'dan gelen (rigged veya statik) .glb dosyasini projeye yukler."""
    validate_slug(slug)
    if group not in _GLB_GROUP_DIR:
        raise HTTPException(status_code=422, detail="group yalniz characters, objects veya locations olabilir.")
    if not AD_RE.match(name):
        raise HTTPException(status_code=422, detail="Ad yalniz kucuk harf, rakam ve alt cizgi icermeli.")
    data = await request.body()
    if not data or len(data) < 12:
        raise HTTPException(status_code=422, detail="Bos veya gecersiz .glb dosyasi.")
    if len(data) > _MAX_GLB_UPLOAD:
        raise HTTPException(status_code=413, detail="GLB dosyasi en fazla 35 MB olabilir.")
    if data[:4] != b"glTF":
        raise HTTPException(status_code=422, detail="Gecersiz GLB basligi (binary glTF bekleniyor).")
    film = get_project_dir(slug)
    glb_dir = film / "01_bible" / "referans" / _GLB_GROUP_DIR[group] / "_glb"
    glb_dir.mkdir(parents=True, exist_ok=True)
    target = glb_dir / f"{name}.glb"
    target.write_bytes(data)
    rel = str(target.relative_to(film)).replace("\\", "/")
    cont_yol = film / "continuity.json"
    with _ortak.dosya_kilidi(cont_yol):
        try:
            cont = json.loads(cont_yol.read_text(encoding="utf-8")) if cont_yol.exists() else {}
        except ValueError:
            cont = {}
        if not isinstance(cont, dict):
            cont = {}
        bolum = cont.setdefault(group, {})
        cur = bolum.get(name)
        if isinstance(cur, str):
            cur = {"description": cur}
        elif not isinstance(cur, dict):
            cur = {}
        cur["glb"] = rel
        cur["kaynak_glb"] = "yukleme"   # Hunyuan3D izi yuklenen dosyayla kalkar (lisans raporu)
        cur.pop("glb_turetildigi", None)
        bolum[name] = cur
        atomic_write_text_unlocked(cont_yol, json.dumps(cont, ensure_ascii=False, indent=2) + "\n")
    return {"ok": True, "glb_rel_path": rel, "bytes": len(data)}
