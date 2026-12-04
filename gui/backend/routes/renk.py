"""Renk katmani (07_renk/grade.json): oku, dogrulayip yaz, Look DNA baslangici, skop, plan esleme, onizleme ve DaVinci paketi.

Kaynak temiz kalir (LOOK=0); renk yalniz 07_renk/ altinda durur. Dogrulama tek yerde: skill `_renk`.
Uretim `sinema.py renk ...` tek hattindan gecer (run_capture / start_job).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .. import models_scan  # noqa: F401  (puts the skill scripts on sys.path)
from ..guards import film_arg, get_project_dir
from ..runner import runner

import _renk  # skill module, on sys.path via models_scan  # isort: skip
import color  # skill module (hazir ayar listesi)  # isort: skip

router = APIRouter(tags=["renk"])

TAKE_RE = re.compile(r"^[A-Za-z0-9_.-]{1,160}$")
PLAN_RE = re.compile(r"^[A-Za-z0-9_.-]{1,80}$")
CIKIS_DEFAULT_DOLU = 3
KISA_SURE_S = 120.0


class _Siki(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RenkKaydetRequest(_Siki):
    grade: dict[str, Any]


class BaslangicRequest(_Siki):
    yeniden: bool = False


class ScopesRequest(_Siki):
    take: str
    at: float = Field(default=1.0, ge=0.0, le=36000.0)


class EsleRequest(_Siki):
    referans_take: str
    plan: str
    yaz: bool = False
    filtre: str | None = None  # yaz ile: penceredeki onerilen filtre aynen (dogrulanarak) yazilir, yeniden hesaplanmaz


class TeslimRequest(_Siki):
    teslim: Literal["ic", "davinci"]


class BosRequest(_Siki):
    pass


def _grade_oku(film: Path) -> tuple[dict | None, list[str]]:
    try:
        return _renk.oku(film)
    except _renk.RenkHatasi as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _lutlar(film: Path) -> list[str]:
    kok = film / _renk.LUT_REL
    if not kok.is_dir():
        return []
    return sorted(p.relative_to(film).as_posix() for p in kok.rglob("*.cube")
                  if p.is_file() and _gecerli_lut(p.relative_to(film).as_posix()))


def _gecerli_lut(rel: str) -> bool:
    """Listede yalniz dogrulamadan gececek adlar (gizli klasor, tirnak vb. disarida)."""
    try:
        _renk.lut_yolu_dogrula(rel)
    except _renk.RenkHatasi:
        return False
    return True


def _durum(film: Path, grade: dict | None, uyarilar: list[str]) -> dict[str, Any]:
    return {
        "grade": grade,
        "var": grade is not None,
        "uyarilar": uyarilar,
        "teslim": _renk.teslim_coz(grade),
        "lut_var": _renk.lut_var(grade),
        "lutlar": _lutlar(film),
        "hazir_ayarlar": list(color.PRESETS),
        "baslangic_onerisi": _renk.baslangic_oner(film),
        "planlar": _renk.planlar(film, grade),
    }


def _take_yolu(film: Path, take: str) -> str:
    if not TAKE_RE.fullmatch(take) or take.startswith("."):
        raise HTTPException(status_code=422, detail=f"Gecersiz take adi: {take!r}")
    if not (film / "04_cekim" / "takes" / f"{take}.mp4").is_file():
        raise HTTPException(status_code=404, detail=f"Take bulunamadi: 04_cekim/takes/{take}.mp4")
    return take


def _json_cikti(code: int, out: str, err: str, komut: str) -> dict[str, Any]:
    if code != 0:
        mesaj = (err or out or f"renk {komut} cikis {code}").strip()[-600:]
        raise HTTPException(status_code=422, detail=mesaj)
    try:
        return json.loads(out)
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=f"renk {komut} ciktisi okunamadi.") from exc


@router.get("/projects/{slug}/renk")
async def get_renk(slug: str) -> dict[str, Any]:
    film = get_project_dir(slug)
    grade, uyarilar = _grade_oku(film)
    return _durum(film, grade, uyarilar)


@router.put("/projects/{slug}/renk")
async def save_renk(slug: str, req: RenkKaydetRequest) -> dict[str, Any]:
    """Tam grade yazar (ayni dogrulama, .bak alinir). Ekrandan kayit yonetmen kaynagidir."""
    film = get_project_dir(slug)
    try:
        grade, uyarilar = _renk.yaz(film, {**req.grade, "kaynak": "yonetmen"})
    except _renk.RenkHatasi as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _durum(film, grade, uyarilar)


@router.post("/projects/{slug}/renk/baslangic")
async def renk_baslangic(slug: str, body: BaslangicRequest | None = None) -> dict[str, Any]:
    """Look DNA'dan baslangic LUT'u ve default yazar. Dolu default yalniz yeniden=true ile ezilir (aksi 409)."""
    film = get_project_dir(slug)
    _grade_oku(film)
    argv = ["baslangic", film_arg(slug), "--yaz"] + (["--yeniden"] if body and body.yeniden else [])
    code, out, err = await runner.run_capture("renk", argv, timeout=KISA_SURE_S)
    if code == CIKIS_DEFAULT_DOLU:
        raise HTTPException(status_code=409, detail="Renk katmaninda dolu bir varsayilan var; uzerine yazmak icin onaylayin.")
    sonuc = _json_cikti(code, out, err, "baslangic")
    grade, uyarilar = _grade_oku(film)
    return {**_durum(film, grade, uyarilar), "oneri": sonuc.get("oneri")}


@router.post("/projects/{slug}/renk/scopes")
async def renk_scopes(slug: str, body: ScopesRequest) -> dict[str, Any]:
    film = get_project_dir(slug)
    take = _take_yolu(film, body.take)
    argv = ["scopes", take, "--film", film_arg(slug), "--at", f"{body.at:g}"]
    sonuc = _json_cikti(*await runner.run_capture("renk", argv, timeout=KISA_SURE_S), "scopes")
    return {"png": sonuc["scopes"], "duzen": sonuc.get("layout")}


@router.post("/projects/{slug}/renk/esle")
async def renk_esle(slug: str, body: EsleRequest) -> dict[str, Any]:
    """Referans take'e gore planin SECILDI take'i icin eq/colorbalance onerir; yaz=true ise shots.<plan>.extra yazilir."""
    film = get_project_dir(slug)
    ref = _take_yolu(film, body.referans_take)
    if not PLAN_RE.fullmatch(body.plan) or body.plan.startswith("."):
        raise HTTPException(status_code=422, detail=f"Gecersiz plan kimligi: {body.plan!r}")
    if body.filtre is not None:
        return _esle_filtre_yaz(film, body)
    if body.yaz:
        _grade_oku(film)
    argv = ["match", ref, "--film", film_arg(slug), "--plan", body.plan] + (["--yaz"] if body.yaz else [])
    sonuc = _json_cikti(*await runner.run_capture("renk", argv, timeout=KISA_SURE_S), "match")
    return {"onerilen_filtre": sonuc["suggested_filter"], "yazildi": bool(sonuc.get("yazildi")),
            "kirpilan": sonuc.get("kirpilan") or [], "uyarilar": sonuc.get("uyarilar") or []}


def _esle_filtre_yaz(film: Path, body: EsleRequest) -> dict[str, Any]:
    if not body.yaz:
        raise HTTPException(status_code=422, detail="filtre yalniz yaz=true ile gonderilir.")
    _grade_oku(film)

    def fn(g: dict) -> None:
        shots = dict(g.get("shots") or {})
        shots[body.plan] = {**(shots.get(body.plan) or {}), "extra": body.filtre}
        g["shots"] = shots

    try:
        grade, uyarilar = _renk.guncelle(film, fn)
    except _renk.RenkHatasi as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"onerilen_filtre": grade["shots"][body.plan].get("extra", ""), "yazildi": True, "kirpilan": [],
            "uyarilar": uyarilar}


@router.post("/projects/{slug}/renk/onizleme")
async def renk_onizleme(slug: str, body: BosRequest | None = None) -> dict[str, Any]:
    """SECILDI take'lerin LUT onizlemesi (07_renk/graded/*.mov): CPU isi, GPU kilidi almaz."""
    film = get_project_dir(slug)
    grade, _ = _grade_oku(film)
    if not _renk.lut_var(grade):
        raise HTTPException(status_code=409, detail=_renk.BOS_KATMAN_MESAJI)
    job = await runner.start_job("renk", ["grade", film_arg(slug), "--force"],
                                 label=f"Renk onizlemesi: {slug}", slug=slug, is_gpu=False)
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream"}


@router.post("/projects/{slug}/renk/davinci-paket")
async def renk_davinci_paket(slug: str, body: BosRequest | None = None) -> dict[str, Any]:
    film = get_project_dir(slug)
    grade, _ = _grade_oku(film)
    if not _renk.lut_var(grade):
        raise HTTPException(status_code=409, detail=_renk.BOS_KATMAN_MESAJI)
    code, out, err = await runner.run_capture("renk", ["davinci-paket", film_arg(slug)], timeout=KISA_SURE_S)
    return _json_cikti(code, out, err, "davinci-paket")


@router.post("/projects/{slug}/renk/teslim")
async def renk_teslim(slug: str, body: TeslimRequest) -> dict[str, Any]:
    """Teslim bicimi: ic renkli master (varsayilan) ya da DaVinci icin temiz master + LUT."""
    film = get_project_dir(slug)
    _grade_oku(film)
    try:
        grade, uyarilar = _renk.guncelle(film, lambda g: g.update(teslim=body.teslim))
    except _renk.RenkHatasi as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _durum(film, grade, uyarilar)
