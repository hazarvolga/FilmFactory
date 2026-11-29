"""Kadro (karakter + mekan) referanslari: Turkce tarif, otomatik onizleme adaylari, notla yeniden uretim, kilitleme.

Her yazma `sinema.py gorsel karakter|mekan|revize|onayla` uzerinden gider. Dil modeli ve gorsel modeli sirayla
calisir ve her adimdan sonra bellekten bosaltilir (MLX-Serve tek model tutar)."""

from __future__ import annotations

import asyncio
import contextlib
import json
import re
import tempfile
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from ..approvals import skill_error
from ..brief_draft import _yorumcu
from ..cast_ai import translate, unload_model
from ..editors import save_continuity
from ..guards import film_arg, get_project_dir, resolve_project_path, validate_slug
from ..readers import read_continuity, read_object_glb_info
from ..runner import runner
from .intent import _image_job_running

import _karakter  # skill module  # isort: skip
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


class KindRequest(BaseModel):
    tur: str


class TranslateRequest(BaseModel):
    text: str
    mode: str
    kind: str = "karakter"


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
    return {k: veri[k] for k in ("yol", "aci", "guvence") if isinstance(veri.get(k), str)} | (
        {"kontrol_gerekli": True} if veri.get("kontrol_gerekli") is True else {})


def _candidates(film: Path, folder: str, ad: str) -> list[dict[str, Any]]:
    kl = film / "01_bible" / "referans" / folder
    files = sorted((p for p in kl.glob(f"{ad}__*") if p.suffix.lower() in IMG_SUFFIX),
                   key=lambda p: p.stat().st_mtime, reverse=True) if kl.exists() else []
    return [{"rel_path": str(p.relative_to(film)), "name": p.name, "kind": _kind(p.name),
             "revize": _kind(p.name) in ("revize", "turetilmis"), **_yan_bilgi(p)} for p in files]


IMG_SUFFIX = {".png", ".jpg", ".jpeg", ".webp"}


def _kind(name: str) -> str:
    if "__foto__" in name:
        return "foto"
    if "__kare__" in name:
        return "storyboard"
    if re.search(r"__f\d+\.png$", name):   # gercek kaynaktan turetilmis nesne referansi (tek nesneli gorsel)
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
            item: dict[str, Any] = {
                "id": ad, "tr": str(e.get("tr") or ""),
                "description": str(e.get("description") or e.get("lock_tokens") or e.get("tarif") or ""),
                "tarif_onceki": str(e.get("tarif_onceki") or ""),
                "tarif_kaynak": str(e.get("tarif_kaynak") or ""),
                "kontrol_gerekli": bool(e.get("kontrol_gerekli")),
                "ref": e.get("ref") or None, "candidates": _candidates(film, folder, ad),
                "kritik": bool(e.get("kritik")),
                "tur": _karakter.karakter_turu(e) if group == "characters" else str(e.get("tur") or ""),
                "tur_acik": e.get("tur") in _karakter.TURLER if group == "characters" else None,
            }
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
            items.append(item)
        out[group] = items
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
    await _gorsel(["revize", film_arg(slug), f"--{FLAG[group]}", ad, "--dosya", str(kaynak), "--talimat", talimat])
    return {"talimat": talimat, "candidates": _candidates(film, folder, ad)}


@router.post("/projects/{slug}/cast/{group}/{ad}/lock")
async def post_lock(slug: str, group: str, ad: str, body: LockRequest) -> dict[str, Any]:
    film, _, folder = _check(slug, group, ad)
    kaynak = _inside(film, folder, ad, body.dosya)
    code, out, err = await runner.run_capture("gorsel", ["onayla", film_arg(slug), f"--{FLAG[group]}", ad, "--dosya", str(kaynak)],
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
        save_continuity(slug, {**cont, group: grup}, preserve_refs=False)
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
    _guard_gpu()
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


@router.put("/projects/{slug}/cast/characters/{ad}/kind")
async def put_character_kind(slug: str, ad: str, body: KindRequest) -> dict[str, Any]:
    """Yonetmen karari: karakter turu (insan | hayvan | yaratik). Referans istemi, negatif liste ve anatomi kurali bunu izler."""
    _check(slug, "characters", ad)
    if body.tur not in _karakter.TURLER:
        raise HTTPException(status_code=422, detail=f"Tur su degerlerden biri olmali: {', '.join(_karakter.TURLER)}.")
    yol = get_project_dir(slug) / "continuity.json"
    cont = _ortak.json_oku(yol, {}) or {}
    kayit = (cont.get("characters") or {}).get(ad)
    if kayit is None:
        raise HTTPException(status_code=404, detail="Karakter kayitli degil.")
    kayit = dict(kayit) if isinstance(kayit, dict) else {"description": str(kayit)}
    _ortak.json_yaz(yol, {**cont, "characters": {**cont["characters"], ad: {**kayit, "tur": body.tur}}})
    return {"id": ad, "tur": body.tur}


_SUGGEST_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["suggestions"],
    "properties": {
        "suggestions": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["title_tr", "desc_tr", "desc_en"],
                "properties": {
                    "title_tr": {"type": "string"},
                    "desc_tr": {"type": "string"},
                    "desc_en": {"type": "string"},
                },
            },
        },
    },
}

_SUGGEST_SYSTEM = (
    "You are a film production designer optimizing continuity specs for FLUX image generation. "
    "Return EXACTLY 3 distinct, concrete, visually rich cinematic suggestions in JSON matching the schema: "
    "title_tr (short Turkish title, 2-5 words), desc_tr (concise Turkish visual description, 15-30 words), "
    "desc_en (concrete FLUX-ready English noun-phrase specification, 25-50 words, materials/colors/proportions/textures, "
    "no camera jargon, no story spoilers). Return only the JSON."
)


def _fallback_suggestions(group: str, item_id: str, current_text: str) -> list[dict[str, str]]:
    label = item_id.replace("_", " ").strip() or "oge"
    base = current_text.strip()
    if group == "characters":
        return [
            {
                "title_tr": "Doğal Gerçekçi Portre",
                "desc_tr": f"{base or label}: belirgin yüz hatları, doğal doku, döneme uygun sade kıyafet ve dengeli duruş.",
                "desc_en": f"{label}, natural realistic anatomy and build, distinctive weathered features, muted textured plain clothing, grounded posture and authentic skin details",
            },
            {
                "title_tr": "Yıpranmış Sinematik Detay",
                "desc_tr": f"{base or label}: ince doku izleri, rüzgâr ve zamanın yıprattığı yüzeyler, güçlü karakter ifadesi.",
                "desc_en": f"{label}, cinematic lived-in details, subtle weathering and fine surface textures, focused natural expression, cohesive colour palette and true proportions",
            },
            {
                "title_tr": "Net Silüet ve Duruş",
                "desc_tr": f"{base or label}: uzaktan bile seçilen net gövde oranları, tutarlı renk blokları ve sade aksesuarlar.",
                "desc_en": f"{label}, unmistakable clean physical proportions, restrained tonal palette, consistent hair or coat markings and grounded natural stance",
            },
        ]
    if group == "locations":
        return [
            {
                "title_tr": "Derinlikli Doğal Mekân",
                "desc_tr": f"{base or label}: ön, orta ve arka plan katmanları belirgin, gerçekçi malzeme ve doğal atmosfer.",
                "desc_en": f"{label}, expansive cinematic environment with layered foreground and distant horizon, authentic weathered architectural or natural materials, realistic spatial depth",
            },
            {
                "title_tr": "Dokulu Sinematik Yüzeyler",
                "desc_tr": f"{base or label}: ıslak/mat yüzey dokuları, gerçekçi ölçek referansları ve sade mimari bütünlük.",
                "desc_en": f"{label}, tactile authentic surfaces and weathered ground textures, cohesive period-accurate structures, grounded real-world scale without clutter",
            },
            {
                "title_tr": "Geniş Aksiyon Alanı",
                "desc_tr": f"{base or label}: kamera ve özne hareketine elverişli ferah yerleşim, net perspektif çizgileri.",
                "desc_en": f"{label}, open unobstructed cinematic geography with clear leading lines, balanced architectural massing and natural environmental realism",
            },
        ]
    if group == "time_of_day":
        return [
            {
                "title_tr": "Doğal Yönlü Işık",
                "desc_tr": f"{base or label}: yumuşak yönlü ana ışık, gerçekçi gölge düşümü ve nötr renk sıcaklığı.",
                "desc_en": f"{label}, directional natural key light with realistic shadow falloff, subtle atmospheric haze and neutral filmic colour balance",
            },
            {
                "title_tr": "Yüksek Kontrast Atmosfer",
                "desc_tr": f"{base or label}: dramatik ışık-gölge ayrımı, nemli yüzeylerde doğal yansımalar ve derin gökyüzü.",
                "desc_en": f"{label}, dramatic moody atmospheric illumination, crisp specular highlights on textured surfaces, deep natural shadows and realistic sky tone",
            },
            {
                "title_tr": "Yumuşak Dağınık Gün/Gece",
                "desc_tr": f"{base or label}: sert parlama olmadan eşit dağılmış ortam ışığı, yumuşak geçişli tonlar.",
                "desc_en": f"{label}, diffused overcast or ambient illumination, gentle tonal roll-off, subtle air perspective and clean neutral exposure",
            },
        ]
    return [
        {
            "title_tr": "Mühendislik Detaylı Ana Nesne",
            "desc_tr": f"{base or label}: gerçekçi malzeme, oran, birleşim yerleri ve yıpranma izleriyle tam görsel şartname.",
            "desc_en": f"{label}, finely detailed hero object with accurate real-world proportions, authentic wood or metal craftsmanship, subtle wear and clean structural geometry",
        },
        {
            "title_tr": "Yakın Plan Doku Odaklı",
            "desc_tr": f"{base or label}: yakın çekimde bozulmayan yüzey dokusu, net kenar işçiliği ve gerçekçi renk tonu.",
            "desc_en": f"{label}, tactile close-up-ready surface finishes, realistic fasteners and seams, muted natural patina and physically grounded form",
        },
        {
            "title_tr": "Sade ve Tutarlı Form",
            "desc_tr": f"{base or label}: her açıdan tutarlı kalan temiz yapısal hatlar, abartısız renk ve sahne dışı sade tasarım.",
            "desc_en": f"{label}, clean symmetrical structural lines, consistent material palette across all viewing angles, realistic scale and zero extraneous scene clutter",
        },
    ]


def _call_suggest_llm(group: str, item_id: str, current_text: str, brief_text: str) -> list[dict[str, str]]:
    role_map = {"characters": "character", "locations": "location", "objects": "hero object", "time_of_day": "time of day and lighting"}
    user_msg = (
        f"FILM BRIEF:\n{brief_text[:3000]}\n\n"
        f"CARD ROLE: {role_map.get(group, group)}\n"
        f"ITEM ID: {item_id}\n"
        f"CURRENT TEXT: {current_text.strip() or '(empty)'}\n"
    )
    govde = {
        "model": _yorumcu._model(),
        "temperature": 0.4,
        "max_tokens": 900,
        "messages": [
            {"role": "system", "content": _SUGGEST_SYSTEM},
            {"role": "user", "content": user_msg},
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "continuity_suggestions", "strict": True, "schema": _SUGGEST_SCHEMA},
        },
    }
    raw = _yorumcu._post("/v1/chat/completions", govde, timeout=25)
    parsed = json.loads(raw["choices"][0]["message"]["content"])
    items = []
    for s in parsed.get("suggestions") or []:
        if not isinstance(s, dict):
            continue
        t_tr = str(s.get("title_tr") or "").strip()
        d_tr = str(s.get("desc_tr") or "").strip()
        d_en = str(s.get("desc_en") or "").strip()
        if t_tr and d_tr and d_en:
            items.append({"title_tr": t_tr, "desc_tr": d_tr, "desc_en": d_en})
    return items[:3]


@router.post("/projects/{slug}/continuity/suggest")
async def post_continuity_suggest(slug: str, body: ContinuitySuggestRequest) -> dict[str, Any]:
    """Filmin brief'i ve kart rolune gore 3 FLUX-optimize sinematik tarif onerir (MLX-Serve kapaliysa deterministik fallback)."""
    validate_slug(slug)
    if body.group not in GROUPS:
        raise HTTPException(status_code=422, detail="Bilinmeyen sureklilik grubu.")
    film = get_project_dir(slug)
    brief_p = film / "00_brief" / "brief.md"
    anlatim_p = film / "00_brief" / "anlatim.md"
    brief_parts = []
    if brief_p.exists():
        brief_parts.append(brief_p.read_text(encoding="utf-8", errors="replace").strip())
    if anlatim_p.exists():
        brief_parts.append(anlatim_p.read_text(encoding="utf-8", errors="replace").strip()[:1500])
    brief_text = "\n\n".join(p for p in brief_parts if p)

    fallback = _fallback_suggestions(body.group, body.item_id, body.current_text)
    suggestions: list[dict[str, str]] = []
    if not _image_job_running():
        try:
            suggestions = await asyncio.to_thread(_call_suggest_llm, body.group, body.item_id, body.current_text, brief_text)
        except (OSError, ValueError, KeyError, IndexError, TypeError, RuntimeError):
            suggestions = []
    while len(suggestions) < 3:
        suggestions.append(fallback[len(suggestions)])
    return {"ok": True, "suggestions": suggestions[:3]}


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
    _guard_gpu()
    argv = ["glb", film_arg(slug), "--nesne", body.name, "--grup", grup_cli]
    if body.image_rel_path and body.image_rel_path.strip():
        img_path = resolve_project_path(slug, body.image_rel_path.strip())
        if not img_path.is_file():
            raise HTTPException(status_code=422, detail="Verilen 2D gorsel dosyasi bulunamadi.")
        argv += ["--gorsel", str(img_path)]
    await asyncio.to_thread(_unload_image_model)
    job = await runner.start_job(
        "gorsel",
        argv,
        label=f"3D GLB ({body.name}): {slug}",
        slug=slug,
        is_gpu=True,
    )
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream"}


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
    cont = read_continuity(slug)["continuity"]
    bolum = cont.setdefault(group, {})
    cur = bolum.get(name)
    if isinstance(cur, str):
        cur = {"description": cur}
    elif not isinstance(cur, dict):
        cur = {}
    cur["glb"] = rel
    bolum[name] = cur
    save_continuity(slug, cont)
    return {"ok": True, "glb_rel_path": rel, "bytes": len(data)}
