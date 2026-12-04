"""Blender paketi rotalari (vendor blender-skills, `sinema.py blender qa|atmosfer|hava|turntable`).

- qa, atmosfer, hava: hafif is, belirtec yok. `dry_run` -> `--sadece-plan` (hic yazmaz) plan JSON'u; degilse is.
  qa `gorsel` (Workbench) GPU kilidi alir.
- turntable: agir GPU isi. `dry_run` -> plan + tahmin + `confirm_token` (argv'ye bagli); baslatma yalniz belirtecle,
  MLX bosaltma ve RAM on kontrolu (hafif kural) GPU kilidi icinde; belirtec yalniz is baslayinca harcanir.
  Blender yok ya da 5.2 altiysa dry-run `blocked_reason` doner (belirtec yok), baslatma MLX'e dokunmadan 409.
- Hata ve neden metinleri GUI dilinde (CLI bayragi gostermez).
LOOK=0 kilidi CLI'da: bu rotalar scene_mood grade/look/exposure anahtari tasimaz (bilinmeyen anahtar 422).
Cagirani codex-gui-spa (B8): Storyboard `ShotBlenderTools`, kadro karti `TurntableAction`.
"""

from __future__ import annotations

import asyncio
import re
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..guards import (
    check_ram_preflight,
    dry_run_store,
    film_arg,
    unload_mlx_and_wait,
    validate_slug,
)
from ..runner import runner
from ..telemetry import collect_telemetry
from .blender import SHOT_ID_RE, _parse_json_output

router = APIRouter(tags=["blender-paket"])

KART_AD_RE = re.compile(r"^[a-z0-9_]{1,40}$")
BOYUT_RE = re.compile(r"^([0-9]{2,4})x([0-9]{2,4})$")
CAST_GRUPLARI = {"characters": "karakter", "objects": "nesne"}
PLAN_ZAMAN_ASIMI_S = 30.0
DURUM_ZAMAN_ASIMI_S = 30.0
# CLI metinleri bayrak gosterir; GUI kullanicisina arayuzdeki kutu ve dugme adlariyla soylenir (CLI metni CLI'da kalir).
_CIKTI_VAR_RE = re.compile(r"Cikti zaten var: (\S+?)\.? Ezmek icin --uzerine-yaz verin[^\n]*")
_GUI_METINLERI = (
    (re.compile(r"Onaylarsaniz --onay ile tekrar calistirin\.?"), "Ön kontrolü yapıp onaylayın."),
    (re.compile(r"--renk-yazma: "), "Renk önerisi yazma kapalı: "),
)
Zaman = Literal["noon", "morning", "afternoon", "golden", "sunrise", "sunset", "blue_hour", "night", "moonless"]
Oran = Field(default=0.0, ge=0.0, le=1.0)


class _Siki(BaseModel):
    model_config = ConfigDict(extra="forbid")


class QaRequest(_Siki):
    profil: Literal["render", "game", "print"] = "render"
    gorsel: bool = False
    dry_run: bool = False


class AtmosferRequest(_Siki):
    zaman: Zaman
    bulut: float = Oran
    gorus_m: float | None = Field(default=None, ge=1.0, le=100000.0)
    yon: float | None = Field(default=None, ge=0.0, le=360.0)
    uzerine_yaz: bool = False
    renk_yaz: bool = True
    dry_run: bool = False


class HavaRequest(_Siki):
    tur: Literal["yagmur", "kar", "toz", "kul", "kor"] | None = None
    siddet: Literal["light", "moderate", "heavy", "storm"] = "moderate"
    islaklik: float = Oran
    birikinti: float = Oran
    kar_kati: float = Oran
    simsek: int = Field(default=0, ge=0, le=10)
    max_parcacik: int = Field(default=150000, ge=1, le=400000)
    kaldir: bool = False
    uzerine_yaz: bool = False
    dry_run: bool = False

    @model_validator(mode="after")
    def _tur_ya_da_kaldir(self) -> HavaRequest:
        if not self.kaldir and self.tur is None:
            raise ValueError("tur gerekli (yagmur, kar, toz, kul, kor) ya da kaldir verin.")
        return self


class TurntableRequest(_Siki):
    motor: Literal["workbench", "eevee"] = "workbench"
    boyut: str = "768x768"
    fon: bool = False
    dry_run: bool = False
    confirm_token: str | None = Field(default=None, max_length=64)

    @field_validator("boyut")
    @classmethod
    def _boyut(cls, v: str) -> str:
        m = BOYUT_RE.fullmatch(v.strip().lower())
        if not m or not all(64 <= int(x) <= 4096 for x in m.groups()):
            raise ValueError("boyut WxH olmali, 64..4096 (orn. 768x768).")
        return v.strip().lower()


def _plan_id(shot_id: str) -> str:
    if shot_id != shot_id.strip() or ".." in shot_id or not SHOT_ID_RE.fullmatch(shot_id):
        raise HTTPException(status_code=400, detail=f"Gecersiz plan kimligi: {shot_id!r}")
    return shot_id


def _gui_metni(metin: str) -> str:
    """CLI bayragi iceren bilinen metinleri GUI diline cevirir (M8)."""
    metin = _CIKTI_VAR_RE.sub(lambda m: f"Çıktı zaten var: {m.group(1)}. Var olan çıktının üzerine yaz kutusunu "
                              "işaretleyip yeniden ön kontrol yapın (önce yedek alınır).", metin)
    for desen, yeni in _GUI_METINLERI:
        metin = desen.sub(yeni, metin)
    return metin


async def _plan(argv: list[str]) -> dict[str, Any]:
    """`--sadece-plan --json` ile plan alir; CLI hatasi 400 (GUI diline cevrilmis metin)."""
    code, out, err = await runner.run_capture("blender", [*argv, "--sadece-plan", "--json"], timeout=PLAN_ZAMAN_ASIMI_S)
    parsed = _parse_json_output(out)
    if code != 0 or parsed is None:
        raise HTTPException(status_code=400, detail=_gui_metni((err or out).strip()) or "Blender paket plani kurulamadi.")
    renk = parsed.get("renk")
    if isinstance(renk, dict) and isinstance(renk.get("neden"), str):
        parsed = {**parsed, "renk": {**renk, "neden": _gui_metni(renk["neden"])}}
    return parsed


async def _blender_hazir() -> dict[str, Any]:
    """`blender durum`: kurulu mu, surum 5.2+ mi. Engel varsa `engel` Turkce neden (M4: MLX bosaltmadan once)."""
    code, out, _ = await runner.run_capture("blender", ["durum", "--json"], timeout=DURUM_ZAMAN_ASIMI_S)
    veri = _parse_json_output(out) if code == 0 else None
    veri = veri if isinstance(veri, dict) else {}
    yol, surum = veri.get("blender_path"), veri.get("surum")
    engel = None
    if not yol:
        engel = "Blender bulunamadı: Blender 5.2 veya üstünü kurun."
    elif not veri.get("surum_uygun"):
        engel = f"Blender sürümü eski (bulunan {surum or 'bilinmiyor'}): 5.2 veya üstü gerekli."
    return {"hazir": engel is None, "blender_path": yol, "surum": surum, "engel": engel}


async def _hafif(slug: str, argv: list[str], dry_run: bool, label: str, is_gpu: bool = False) -> dict[str, Any]:
    if dry_run:
        return {"dry_run": True, "ok": True, "plan": await _plan(argv)}
    job = await runner.start_job("blender", [*argv, "--json"], label=label, slug=slug, is_gpu=is_gpu,
                                 wait_timeout_s=20.0 if is_gpu else 0.0)
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream"}


@router.post("/projects/{slug}/shots/{shot_id}/blender-qa")
async def blender_qa(slug: str, shot_id: str, body: QaRequest) -> dict[str, Any]:
    validate_slug(slug)
    sid = _plan_id(shot_id)
    argv = ["qa", film_arg(slug), "--plan", sid, "--profil", body.profil, *(["--gorsel"] if body.gorsel else [])]
    return await _hafif(slug, argv, body.dry_run, f"Blender QA: {slug} / {sid}", is_gpu=body.gorsel)


@router.post("/projects/{slug}/shots/{shot_id}/blender-atmosfer")
async def blender_atmosfer(slug: str, shot_id: str, body: AtmosferRequest) -> dict[str, Any]:
    validate_slug(slug)
    sid = _plan_id(shot_id)
    argv = ["atmosfer", film_arg(slug), "--plan", sid, "--zaman", body.zaman, "--bulut", str(body.bulut)]
    if body.gorus_m is not None:
        argv += ["--gorus-m", str(body.gorus_m)]
    if body.yon is not None:
        argv += ["--yon", str(body.yon)]
    argv += [*(["--uzerine-yaz"] if body.uzerine_yaz else []), *([] if body.renk_yaz else ["--renk-yazma"])]
    return await _hafif(slug, argv, body.dry_run, f"Blender Atmosfer: {slug} / {sid} ({body.zaman})")


@router.post("/projects/{slug}/shots/{shot_id}/blender-hava")
async def blender_hava(slug: str, shot_id: str, body: HavaRequest) -> dict[str, Any]:
    validate_slug(slug)
    sid = _plan_id(shot_id)
    argv = ["hava", film_arg(slug), "--plan", sid]
    if body.kaldir:
        argv.append("--kaldir")
    else:
        argv += ["--tur", str(body.tur), "--siddet", body.siddet, "--islaklik", str(body.islaklik),
                 "--birikinti", str(body.birikinti), "--kar-kati", str(body.kar_kati), "--simsek", str(body.simsek),
                 "--max-parcacik", str(body.max_parcacik)]
    if body.uzerine_yaz:
        argv.append("--uzerine-yaz")
    return await _hafif(slug, argv, body.dry_run, f"Blender Hava: {slug} / {sid}")


@router.post("/projects/{slug}/cast/{group}/{ad}/blender-turntable")
async def blender_turntable(slug: str, group: str, ad: str, body: TurntableRequest) -> dict[str, Any]:
    validate_slug(slug)
    if group not in CAST_GRUPLARI or not KART_AD_RE.fullmatch(ad):
        raise HTTPException(status_code=400, detail=f"Gecersiz kart: {group}/{ad}")
    argv = ["turntable", film_arg(slug), "--grup", CAST_GRUPLARI[group], "--ad", ad, "--motor", body.motor,
            "--boyut", body.boyut, *(["--fon"] if body.fon else [])]
    if body.dry_run:
        plan = await _plan(argv)
        hazir = await _blender_hazir()
        telemetry = await collect_telemetry()
        return {"dry_run": True, "ok": True, "plan": plan, "estimated_minutes": plan.get("tahmin_dk"),
                "ram_preflight": telemetry["ram"], "gpu_status": telemetry["gpu"],
                "blender": {k: hazir[k] for k in ("hazir", "blender_path", "surum")}, "blocked_reason": hazir["engel"],
                "confirm_token": dry_run_store.issue(["blender", *argv]) if hazir["hazir"] else None}

    dry_run_store.verify(body.confirm_token, ["blender", *argv])
    hazir = await _blender_hazir()
    if not hazir["hazir"]:  # MLX bosaltilmadan ve GPU kilidi alinmadan once
        raise HTTPException(status_code=409, detail=hazir["engel"])

    async def _pre_start() -> None:
        await asyncio.to_thread(unload_mlx_and_wait)
        check_ram_preflight(await collect_telemetry(), h3=False)

    job = await runner.start_job(
        "blender", [*argv, "--onay", "--json"], label=f"Blender Turntable: {slug} / {ad} ({body.motor})", slug=slug,
        is_gpu=True, pre_start=_pre_start, wait_timeout_s=20.0)
    dry_run_store.consume(body.confirm_token)  # yalniz is baslayinca harcanir
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream"}
