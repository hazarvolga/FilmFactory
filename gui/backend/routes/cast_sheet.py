"""Karakter sayfasi rotalari (Faz C4): liste, dry-run + belirtecli uretim, tek panel duzeltme.

- GET  .../sheets        dogrulanan sayfalar (+ `.yarim` olanlar `eksik: true`, kilitlenemez); bayat = tarif degisti (uyari).
- POST .../sheet         10 FLUX cagrisi (agir GPU): `dry_run` -> plan + tahmin + `confirm_token` (argv'ye bagli; tohum
                         sunucuda 42 + 10 x sayfa sayisi, arada sayfa olusursa belirtec gecmez). Baslatma yalniz belirtecle;
                         MLX bosaltma ve RAM on kontrolu (hafif kural) GPU kilidi icinde; belirtec yalniz is baslayinca harcanir.
- POST .../sheet/panel   tek FLUX cagrisi, `revise` gibi istemci onayli (Turkce not sunucuda cevrilir, ceviri belirlenimsiz
                         oldugu icin argv belirteci kararli tutulamaz). Yeni surum `_r<n>`; kaynak sayfa degismez, t2i yok.
Kilit burada yok: birlesik sayfa kadro adaylarinda gorunur, yonetmen mevcut Kilitle dugmesiyle kilitler (gorsel onayla dogrular).
Cagirani codex-gui-spa (C5): kadro karti `CharacterSheet` (components/character-sheet.tsx).
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any, Literal
from urllib.parse import quote

from fastapi import APIRouter, HTTPException
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    field_validator,
    model_validator,
)

from ..approvals import skill_error
from ..cast_ai import translate, unload_model
from ..guards import (
    check_ram_preflight,
    dry_run_store,
    film_arg,
    get_project_dir,
    gpu_coordinator,
    unload_mlx_and_wait,
    validate_slug,
)
from ..runner import runner
from ..telemetry import collect_telemetry
from .cast import _unload_image_model

import _karakter_sayfa as ks  # skill module  # isort: skip
import _ortak  # skill module  # isort: skip

router = APIRouter(tags=["cast-sheet"])

Panel = Literal["on", "uc_ceyrek", "profil", "arka", "yuz_on", "goz", "yuz_profil", "eller", "prop", "ayakkabi"]
PLAN_ZAMAN_ASIMI_S = 60.0
PROP_MAX, NOT_MAX = 160, 600


class _Siki(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SheetRequest(_Siki):
    yol: Literal["otomatik", "flux", "3b"] = "otomatik"
    prop: str = Field(default="", max_length=PROP_MAX)
    dry_run: StrictBool = False
    confirm_token: str | None = Field(default=None, max_length=64)

    @field_validator("prop")
    @classmethod
    def _tek_satir(cls, v: str) -> str:
        return " ".join(v.split())


class PanelRequest(_Siki):
    sayfa: str = Field(max_length=64)
    panel: Panel
    not_tr: str = Field(max_length=NOT_MAX)
    bolge: list[StrictInt] | None = Field(default=None, min_length=4, max_length=4)
    temel: Literal["panel", "on"] = "panel"

    @field_validator("not_tr")
    @classmethod
    def _dolu(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("not bos olamaz")
        return v.strip()

    @field_validator("bolge")
    @classmethod
    def _bolge(cls, v: list[int] | None) -> list[int] | None:
        if v is not None and (min(v[:2]) < 0 or min(v[2:]) < 1):
            raise ValueError("bolge [x, y, w, h]: x, y >= 0; w, h >= 1")
        return v

    @model_validator(mode="after")
    def _bolge_panelde(self) -> PanelRequest:
        if self.bolge is None:
            return self
        if self.temel == "on":
            raise ValueError("bölge ile temel=on birlikte verilemez: bölgesel düzeltme panelin kendisinde yapılır")
        w, h = ks.BOYUT["tam" if self.panel in ks.UST else "detay"]
        x, y, bw, bh = self.bolge
        if x + bw > w or y + bh > h:
            raise ValueError(f"bölge panel dışına taşıyor (panel {w}x{h})")
        return self


def _film(slug: str, ad: str) -> Path:
    validate_slug(slug)
    if not ks.AD_RE.fullmatch(ad):
        raise HTTPException(status_code=422, detail="Kısa ad yalnız küçük harf, rakam ve alt çizgi içermeli.")
    return get_project_dir(slug)


def _kayit(film: Path, ad: str) -> dict[str, Any]:
    cont = _ortak.json_oku(film / "continuity.json", {}) or {}
    kayit = (cont.get("characters") or {}).get(ad) if isinstance(cont, dict) else None
    return _ortak.sureklilik_sozluk(kayit) if kayit is not None else {}


def _tarif(film: Path, ad: str) -> str:
    tarif = str(_ortak.sureklilik_tarifi(_kayit(film, ad)) or "").strip()
    if not tarif:
        raise HTTPException(status_code=422, detail="Önce karakter tarifini yazıp kaydedin; sayfa tarife göre üretilir.")
    return tarif


def _media(slug: str, rel: str) -> str:
    return f"/api/media/{quote(slug, safe='')}/" + "/".join(quote(p, safe="") for p in rel.split("/"))


def _sayfa_ozeti(slug: str, film: Path, klasor: Path, veri: dict[str, Any], tarif: str, ref: str | None) -> dict[str, Any]:
    png = klasor.with_name(klasor.name + ".png")
    png_rel = png.relative_to(film).as_posix() if png.is_file() else None
    panels = []
    for p in ks.PANELLER:
        rel = (klasor / veri["paneller"][p]["dosya"]).relative_to(film).as_posix()
        panels.append({"id": p, "rel": rel, "kaynak": str(veri["paneller"][p].get("kaynak") or ""), "url": _media(slug, rel)})
    kod, temiz_neden = ks.yol_neden_siniflandir(veri.get("yol_neden"))
    yol_neden_kod = veri.get("yol_neden_kod") or kod
    yol_neden = temiz_neden if yol_neden_kod == "glb_yok" else veri.get("yol_neden")
    return {"name": klasor.name, "png": png_rel, "png_url": _media(slug, png_rel) if png_rel else None,
            "yol": veri.get("yol"), "yol_neden": yol_neden, "yol_neden_kod": yol_neden_kod, "seed": veri.get("seed"),
            "kaynak_sayfa": veri.get("kaynak_sayfa"), "prop_kaynak": veri.get("prop_kaynak"),
            "bayat": bool(tarif) and veri.get("tarif_sha") != ks.tarif_sha(tarif),
            "kilitli": bool(png_rel) and ref == png_rel, "eksik": png_rel is None, "panels": panels}


def _yarim_ozeti(slug: str, film: Path, klasor: Path) -> dict[str, Any]:
    ad = klasor.name.removesuffix(".yarim")
    panels = [{"id": p, "rel": (klasor / f"{p}.png").relative_to(film).as_posix(), "kaynak": "",
               "url": _media(slug, (klasor / f"{p}.png").relative_to(film).as_posix())}
              for p in ks.PANELLER if (klasor / f"{p}.png").is_file()]
    return {"name": ad, "png": None, "png_url": None, "yol": None, "yol_neden": None, "yol_neden_kod": None,
            "seed": None, "kaynak_sayfa": None,
            "prop_kaynak": None, "bayat": False, "kilitli": False, "eksik": True, "panels": panels}


@router.get("/projects/{slug}/cast/characters/{ad}/sheets")
async def get_sheets(slug: str, ad: str) -> dict[str, Any]:
    film = _film(slug, ad)
    kok = ks.sayfa_kok(film)
    kayit = _kayit(film, ad)
    tarif = str(_ortak.sureklilik_tarifi(kayit) or "").strip() if kayit else ""
    ref = kayit.get("ref") if isinstance(kayit.get("ref"), str) else None
    adaylar = sorted((p for p in (kok.iterdir() if kok.is_dir() else []) if p.is_dir() and not p.is_symlink()
                      and p.name.startswith(f"{ad}__sayfa__")), key=lambda p: p.stat().st_mtime, reverse=True)
    sheets = []
    for klasor in adaylar:
        if klasor.name.endswith(".yarim"):
            if ks.sayfa_adi_gecerli(klasor.name.removesuffix(".yarim"), ad):
                sheets.append(_yarim_ozeti(slug, film, klasor))
            continue
        try:
            veri = ks.sayfa_dogrula(film, klasor, ad)
        except ValueError:
            continue
        sheets.append(_sayfa_ozeti(slug, film, klasor, veri, tarif, ref))
    return {"sheets": sheets, "glb_var": ks.filmde_glb_var(film)}


def _son_json(out: str) -> dict[str, Any] | None:
    for satir in reversed((out or "").strip().splitlines()):
        try:
            veri = json.loads(satir)
        except ValueError:
            continue
        if isinstance(veri, dict):
            return veri
    return None


@router.post("/projects/{slug}/cast/characters/{ad}/sheet")
async def post_sheet(slug: str, ad: str, body: SheetRequest) -> dict[str, Any]:
    film = _film(slug, ad)
    _tarif(film, ad)
    seed = ks.sonraki_tohum(ks.sayfa_kok(film), ad)
    argv = ["sayfa", film_arg(slug), "--ad", ad, "--yol", body.yol, "--seed", str(seed),
            *([f"--prop={body.prop}"] if body.prop else []), "--flux"]   # --x=deger: '-' ile baslayan deger secenek sanilmaz
    if body.dry_run:
        code, out, err = await runner.run_capture("gorsel", [*argv, "--dry-run", "--json"], timeout=PLAN_ZAMAN_ASIMI_S)
        plan = _son_json(out) if code == 0 else None
        if plan is None:
            raise HTTPException(status_code=422, detail=skill_error(out, err) or "Sayfa planı kurulamadı.")
        telemetry = await collect_telemetry()
        return {"dry_run": True, "ok": True, "plan": plan, "estimated_minutes": plan.get("tahmin_dk"),
                "estimate": plan.get("tahmin"), "ram_preflight": telemetry["ram"], "gpu_status": telemetry["gpu"],
                "confirm_token": dry_run_store.issue(["gorsel", *argv])}

    dry_run_store.verify(body.confirm_token, ["gorsel", *argv])

    async def _pre_start() -> None:
        await asyncio.to_thread(unload_mlx_and_wait)
        check_ram_preflight(await collect_telemetry(), h3=False)

    async def _on_finish(_code: int) -> None:
        await asyncio.to_thread(_unload_image_model, True)

    job = await runner.start_job("gorsel", [*argv, "--json"], label=f"Karakter sayfası ({ad}): {slug}", slug=slug,
                                 is_gpu=True, pre_start=_pre_start, on_finish=_on_finish, wait_timeout_s=20.0)
    dry_run_store.consume(body.confirm_token)  # yalniz is baslayinca harcanir
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream", "seed": seed}


@router.post("/projects/{slug}/cast/characters/{ad}/sheet/panel")
async def post_sheet_panel(slug: str, ad: str, body: PanelRequest) -> dict[str, Any]:
    film = _film(slug, ad)
    if not ks.sayfa_adi_gecerli(body.sayfa, ad):
        raise HTTPException(status_code=422, detail="Sayfa bu karaktere ait değil.")
    try:
        ks.sayfa_dogrula(film, ks.sayfa_kok(film) / body.sayfa, ad)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"Sayfa geçersiz: {exc}") from exc
    tarif = _tarif(film, ad)
    async with gpu_coordinator.lease(f"Sayfa paneli çeviri ({ad}): {slug}", kind="mlx", wait_timeout_s=15.0):
        try:
            talimat = await asyncio.to_thread(translate, body.not_tr, "note2en", "karakter", None, tarif)
        finally:
            await asyncio.to_thread(unload_model)
    argv = ["sayfa-panel", film_arg(slug), "--ad", ad, "--sayfa", body.sayfa, "--panel", body.panel,
            f"--talimat={talimat}", "--temel", body.temel,
            *(["--bolge", ",".join(str(v) for v in body.bolge)] if body.bolge else []), "--flux", "--json"]

    async def _on_finish(_code: int) -> None:
        await asyncio.to_thread(_unload_image_model, True)

    job = await runner.start_job("gorsel", argv, label=f"Sayfa paneli ({ad} / {body.panel}): {slug}", slug=slug,
                                 is_gpu=True, on_finish=_on_finish, wait_timeout_s=20.0)
    return {"job_id": job.job_id, "status": job.status, "stream_url": f"/api/jobs/{job.job_id}/stream", "talimat": talimat}

