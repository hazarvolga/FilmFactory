"""Plan intent (niyet) routes: the director's sentence, the card, its one question, approval,
end keyframe and the marked moment. Every write goes through `sinema.py niyet|onay|gorsel`."""

from __future__ import annotations

import json
import re
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..approvals import ekran_notu, read_approvals, skill_error
from ..config import SINEMA_PY
from ..editors import set_chain_from, set_end_keyframe
from ..guards import dry_run_store, film_arg, get_project_dir, validate_slug
from ..readers.storyboard import _pilot_niyet_uyarilari, niyet_taslak_bilgisi
from ..runner import runner

router = APIRouter(tags=["intent"])

ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,80}$")
MODEL_TIMEOUT_SN = 240.0
TARIF_YOLU = SINEMA_PY.parent.parent / "references" / "tarifler.json"
VARSAYILAN_FPS = 24


class IntentWriteRequest(BaseModel):
    soz: str
    yeniden: bool = False


class IntentCorrectRequest(BaseModel):
    soz: str | None = None
    alan: str | None = None
    deger: str | None = None


class MomentRequest(BaseModel):
    take: str
    kare: int


class IntentApprovalRequest(BaseModel):
    shot_id: str
    note: str = ""


class IntentApproveAllRequest(BaseModel):
    note: str = "Toplu onay"


class EndKeyframeGenerateRequest(BaseModel):
    aday: int = 2
    seed: int = 42
    dry_run: bool = True
    confirm_token: str | None = None
    zorla: bool = False


class EndKeyframeSelectRequest(BaseModel):
    rel_path: str


def _check_id(value: str, what: str) -> str:
    if not ID_RE.match(value or ""):
        raise HTTPException(status_code=400, detail=f"Gecersiz {what}: {value!r}")
    return value


async def _niyet_json(
    args: list[str],
    timeout: float = 30.0,
    *,
    gpu_label: str | None = None,
    wait_timeout_s: float = 0.0,
) -> Any:
    kwargs: dict[str, Any] = {"timeout": timeout}
    if gpu_label is not None:
        kwargs["gpu_label"] = gpu_label
        kwargs["gpu_kind"] = "mlx"
        kwargs["wait_timeout_s"] = wait_timeout_s
    code, out, err = await runner.run_capture("niyet", [*args, "--json"], **kwargs)
    if code != 0:
        raise HTTPException(status_code=409, detail=skill_error(out, err))
    try:
        return json.loads(out.strip().splitlines()[-1])
    except (ValueError, IndexError) as exc:
        raise HTTPException(status_code=502, detail="niyet cikisi cozumlenemedi.") from exc


def _end_candidates(slug: str, shot_id: str) -> list[str]:
    folder = get_project_dir(slug) / "03_previz" / "keyframes"
    if not folder.is_dir():
        return []
    # new films write *__bitis.png; older ones (AMAT) keep *_end.png next to the start frame
    found = {p.name for pat in (f"{shot_id}__*__bitis.png", f"{shot_id}__*_end.png") for p in folder.glob(pat)}
    return sorted(f"03_previz/keyframes/{n}" for n in found)


def _shotlist(slug: str) -> dict[str, Any]:
    path = get_project_dir(slug) / "03_previz" / "shotlist.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _two_frame_types() -> set[str]:
    """Plan types whose recipe needs a start and an end frame (`iki_kare`)."""
    try:
        recipes = json.loads(TARIF_YOLU.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    return {name for name, r in recipes.items() if isinstance(r, dict) and r.get("iki_kare")}


async def intent_overview(slug: str) -> dict[str, Any]:
    validate_slug(slug)
    cards = {c["id"]: c for c in await _niyet_json(["goster", film_arg(slug)])}
    approvals = await read_approvals(slug)
    # H3 olmayan planlarin istege bagli niyet onayi yalniz gosterim icindir; kapi durumunu etkilemez.
    states = {**(approvals.get("niyet_istege_bagli", {}) or {}), **(approvals.get("niyet", {}) or {})}
    shotlist, two_frame = _shotlist(slug), _two_frame_types()
    pilot_uyarilari = _pilot_niyet_uyarilari(get_project_dir(slug))
    shots = []
    sirali = [s for s in shotlist.get("shots", []) if s.get("id")]
    for i, shot in enumerate(sirali):
        sid, card = shot["id"], cards.get(shot["id"])
        niyet_kaynak, niyet_neden = niyet_taslak_bilgisi(shot, pilot_uyarilari=pilot_uyarilari)
        if card and card.get("niyet_kaynak"):
            niyet_kaynak = card["niyet_kaynak"]
        if card and card.get("niyet_neden") and niyet_kaynak == "taslak":
            niyet_neden = card["niyet_neden"]
        shots.append({
            "id": sid,
            "card": card["kart"] if card else None,
            "question": card["soru"] if card else "",
            "state": states.get(sid, "yok" if approvals.get("zorunlu") else ""),
            "niyet_kaynak": niyet_kaynak,
            "niyet_neden": niyet_neden,
            "niyet_hata": niyet_neden,
            "end_keyframe": shot.get("end_keyframe"),
            "end_prompt": shot.get("end_prompt", ""),
            "end_candidates": _end_candidates(slug, sid),
            "two_frame": (bool(card) and card["kart"].get("plan_turu") in two_frame) or bool(shot.get("end_keyframe")),
            "fps": shot.get("fps") or shotlist.get("fps") or VARSAYILAN_FPS,
            "chain_from": shot.get("chain_from"),
            "chain_tail_s": shot.get("chain_tail_s"),          # hareket kuyrugu (0.5-1 sn), yalniz zincirli planda
            "chain_tail_ref": bool(shot.get("chain_tail_ref")),  # kuyruk --ref-video olarak da verilir [denenmedi]
            "prev_id": sirali[i - 1]["id"] if i > 0 else None,
        })
    return {"zorunlu": bool(approvals.get("zorunlu")), "shots": shots,
            "niyet_gate": next((g for g in approvals.get("kapilar", []) if g["ad"] == "niyet"), None)}


@router.get("/projects/{slug}/intent")
async def get_intent(slug: str) -> dict[str, Any]:
    return await intent_overview(slug)


@router.post("/projects/{slug}/shots/{shot_id}/intent")
async def write_intent(slug: str, shot_id: str, body: IntentWriteRequest) -> dict[str, Any]:
    validate_slug(slug)
    _check_id(shot_id, "plan")
    if not body.soz.strip():
        raise HTTPException(status_code=422, detail="Planin tarifi bos olamaz: yonetmenin cumlesini yazin.")
    args = ["yaz", film_arg(slug), shot_id, body.soz.strip(), *(["--yeniden"] if body.yeniden else [])]
    result = await _niyet_json(
        args,
        timeout=MODEL_TIMEOUT_SN,
        gpu_label=f"Niyet yaz ({shot_id}): {slug}",
        wait_timeout_s=15.0,
    )
    return {"result": result, "intent": await intent_overview(slug)}


@router.post("/projects/{slug}/shots/{shot_id}/intent/correct")
async def correct_intent(slug: str, shot_id: str, body: IntentCorrectRequest) -> dict[str, Any]:
    validate_slug(slug)
    _check_id(shot_id, "plan")
    gpu_label: str | None = None
    if body.alan:
        args = ["duzelt", film_arg(slug), shot_id, "--alan", body.alan, "--deger", body.deger or ""]
    elif body.soz and body.soz.strip():
        args = ["duzelt", film_arg(slug), shot_id, body.soz.strip()]
        gpu_label = f"Niyet duzelt ({shot_id}): {slug}"
    else:
        raise HTTPException(status_code=422, detail="Duzeltme cumlesi ya da alan/deger gerekli.")
    result = await _niyet_json(
        args,
        timeout=MODEL_TIMEOUT_SN,
        gpu_label=gpu_label,
        wait_timeout_s=15.0 if gpu_label else 0.0,
    )
    return {"result": result, "intent": await intent_overview(slug)}


@router.post("/projects/{slug}/shots/{shot_id}/intent/moment")
async def mark_moment(slug: str, shot_id: str, body: MomentRequest) -> dict[str, Any]:
    validate_slug(slug)
    _check_id(shot_id, "plan")
    _check_id(body.take, "take")
    if body.kare < 0:
        raise HTTPException(status_code=422, detail="Kare numarasi negatif olamaz.")
    result = await _niyet_json(["an", film_arg(slug), shot_id, "--take", body.take, "--kare", str(body.kare)])
    return {"result": result, "intent": await intent_overview(slug)}


@router.post("/projects/{slug}/approvals/niyet")
async def approve_intent(slug: str, body: IntentApprovalRequest) -> dict[str, Any]:
    validate_slug(slug)
    _check_id(body.shot_id, "plan")
    code, out, err = await runner.run_capture(
        "onay", ["ver", film_arg(slug), "--kapi", "niyet", "--shot", body.shot_id, "--not", ekran_notu(body.note)],
        timeout=20.0)
    if code != 0:
        raise HTTPException(status_code=409, detail=skill_error(out, err))
    return await intent_overview(slug)


@router.post("/projects/{slug}/approvals/niyet/all")
async def approve_all_intents(slug: str, body: IntentApproveAllRequest | None = None) -> dict[str, Any]:
    """Batch-approves every shot that has a populated, complete niyet card and is not yet approved."""
    validate_slug(slug)
    note = (body.note if body else "Toplu onay").strip() or "Toplu onay"
    overview = await intent_overview(slug)
    approved: list[str] = []
    for shot in overview.get("shots") or []:
        if not shot.get("card") or shot.get("question") or shot.get("state") == "ok":
            continue
        code, out, err = await runner.run_capture(
            "onay",
            ["ver", film_arg(slug), "--kapi", "niyet", "--shot", shot["id"], "--not", note],
            timeout=20.0,
        )
        if code != 0:
            raise HTTPException(status_code=409, detail=skill_error(out, err))
        approved.append(shot["id"])
    return {"ok": True, "approved": approved, "intent": await intent_overview(slug)}


@router.delete("/projects/{slug}/approvals/niyet/{shot_id}")
async def revoke_intent(slug: str, shot_id: str) -> dict[str, Any]:
    validate_slug(slug)
    _check_id(shot_id, "plan")
    code, out, err = await runner.run_capture(
        "onay", ["geri-al", film_arg(slug), "--kapi", "niyet", "--shot", shot_id], timeout=20.0)
    if code != 0:
        raise HTTPException(status_code=409, detail=skill_error(out, err))
    return await intent_overview(slug)


@router.post("/projects/{slug}/shots/{shot_id}/end-keyframe/generate")
async def generate_end_keyframe(slug: str, shot_id: str, body: EndKeyframeGenerateRequest) -> dict[str, Any]:
    validate_slug(slug)
    _check_id(shot_id, "plan")
    import _plan_bagla

    from .storyboard import _plan_bayatlik_oku

    bayat = _plan_bayatlik_oku(slug, shot_id)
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
                "bayat_engeli": True,
                "prompt_bayat": bayat["prompt_bayat"],
                "prompt_bayat_neden": bayat["prompt_bayat_neden"],
                "ref_bayat": bayat["ref_bayat"],
                "ref_bayat_neden": bayat["ref_bayat_neden"],
                "bayat_refler": bayat["bayat_refler"],
            }
        raise HTTPException(status_code=409, detail=mesaj)

    aday = max(1, min(4, body.aday))
    argv = [
        "kare",
        film_arg(slug),
        "--shot",
        shot_id,
        "--hangi",
        "bitis",
        "--aday",
        str(aday),
        "--seed",
        str(body.seed),
        *(["--zorla"] if body.zorla else []),
    ]
    if body.dry_run:
        code, out, err = await runner.run_capture("gorsel", [*argv, "--dry-run"], timeout=30.0)
        if code != 0:
            raise HTTPException(status_code=409, detail=skill_error(out, err))
        yanit: dict[str, Any] = {
            "dry_run": True,
            "ok": True,
            "stdout": out,
            "confirm_token": dry_run_store.issue(["gorsel", *argv]),
            "estimate": f"{aday} bitis karesi adayi; gorsel modeliyle aday basina yaklasik 30-60 sn",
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
    dry_run_store.verify(body.confirm_token, ["gorsel", *argv])
    job = await runner.start_job("gorsel", argv, label=f"Bitis karesi: {slug} / {shot_id}", slug=slug, is_gpu=True)
    dry_run_store.consume(body.confirm_token)  # yalniz is baslayinca harcanir
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream"}


@router.patch("/projects/{slug}/shots/{shot_id}/end-keyframe")
async def select_end_keyframe(slug: str, shot_id: str, body: EndKeyframeSelectRequest) -> dict[str, Any]:
    validate_slug(slug)
    _check_id(shot_id, "plan")
    if not re.fullmatch(r"03_previz/keyframes/[A-Za-z0-9_.-]+\.png", body.rel_path):
        raise HTTPException(status_code=400, detail="Bitis karesi 03_previz/keyframes altindaki bir PNG olmali.")
    set_end_keyframe(slug, shot_id, body.rel_path)
    return await intent_overview(slug)


class ChainRequest(BaseModel):
    chain_from: str | None = None


@router.patch("/projects/{slug}/shots/{shot_id}/chain")
async def set_chain(slug: str, shot_id: str, body: ChainRequest) -> dict[str, Any]:
    """Zincir: bu plan, onceki planin secili take'inin son karesinden baslar (cekim `chain_from`). None kapatir."""
    validate_slug(slug)
    _check_id(shot_id, "plan")
    if body.chain_from is not None:
        _check_id(body.chain_from, "plan")
    set_chain_from(slug, shot_id, body.chain_from)
    return await intent_overview(slug)
