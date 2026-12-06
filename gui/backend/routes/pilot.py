"""Karar kuyrugu pilot uclari (`sinema.py pilot`): durum okuma ve olay gonderme."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..approvals import EKRAN_ONAY_NOTU, skill_error
from ..guards import (
    check_ram_preflight,
    film_arg,
    film_has_h3_shots,
    get_project_dir,
    h3_license_accepted,
    unload_mlx_and_wait,
    validate_slug,
)
from ..runner import runner
from ..telemetry import collect_telemetry

import _pilot_kare  # skill module (on sys.path via approvals -> brief_draft)  # isort: skip

logger = logging.getLogger(__name__)
router = APIRouter(tags=["pilot"])

OlayAdi = Literal["basla", "duraklat", "devam", "durdur", "geri_sar", "karar_ver", "kip_sec", "onizleme_sec", "guvenli_mod_sec"]
YURUT_OLAYLARI = frozenset({"basla", "devam", "geri_sar", "karar_ver"})
CEKIM_ADIMLARI = frozenset({"cekim", "take_qc", "dailies", "kurgu", "kesilemez_an", "sfx", "miks"})
MLX_ADIMLARI = frozenset({"muzik"})
GPU_ADIMLARI = CEKIM_ADIMLARI | MLX_ADIMLARI | frozenset({"master", "master_olcum", "lisans_raporu"})
# Kontrol isteyen kare `kabul` olmadan yeniden secildi (skill cikis kodu): 409, metin onay penceresinde gosterilir.
KABUL_GEREKLI_KODU = _pilot_kare.KABUL_GEREKLI_KODU


class PilotOlayRequest(BaseModel):
    ad: OlayAdi
    veri: dict[str, Any] = Field(default_factory=dict)


# Ekrandan verilen su kararlarda not istege bagli; MCP `oto_adim` (/oto/step) ve CLI notu hala ister.
NOTU_ISTEGE_BAGLI_KARARLAR = frozenset({"karar_a", "k1", "k2", "niyet", "k3", "sinopsis", "look_oneri"})


def _ekran_karar_verisi(ad: str, veri: dict[str, Any]) -> dict[str, Any]:
    """karar_ver olayinda bos notu varsayilan ekran notuyla doldurur; girdi sozlugu degistirilmez."""
    if ad != "karar_ver" or veri.get("karar") not in NOTU_ISTEGE_BAGLI_KARARLAR:
        return veri
    ek = {} if str(veri.get("not") or "").strip() else {"not": EKRAN_ONAY_NOTU}
    if veri.get("karar") == "look_oneri" and not str(veri.get("kilit_notu") or "").strip():
        ek["kilit_notu"] = EKRAN_ONAY_NOTU  # look kilidi notunu `kilit_notu` alanindan okur
    return {**veri, **ek} if ek else veri


def _parse_pilot_json(out: str) -> dict[str, Any]:
    text = out.strip()
    if text.startswith("{"):
        try:
            obj = json.loads(text)
            if isinstance(obj, dict):
                return obj
        except ValueError:
            pass
    for line in reversed(text.splitlines()):
        s = line.strip()
        if s.startswith("{"):
            try:
                obj = json.loads(s)
                if isinstance(obj, dict):
                    return obj
            except ValueError:
                pass
    raise HTTPException(status_code=502, detail="Pilot JSON ciktisi okunamadi.")


def _aktif_pilot_isi(slug: str) -> dict[str, Any] | None:
    return next(
        (
            j
            for j in runner.list_jobs()
            if j.get("subcommand") == "pilot" and j.get("slug") == slug and j.get("status") == "running"
        ),
        None,
    )


def _olay_bekleme_nedeni(out: str) -> str | None:
    """`olay basla` ciktisindaki kayit: onceki durum 'bekliyor' idiyse bekleme nedeni hala durur (basla silmez)."""
    try:
        kayit = _parse_pilot_json(out)
    except HTTPException:
        return None
    neden = kayit.get("bekleme_nedeni") if isinstance(kayit, dict) else None
    return neden.strip() if isinstance(neden, str) and neden.strip() else None


def _geri_alma_argv(slug: str, ad: str, bekleme_nedeni: str | None) -> list[str]:
    """Is baslamazsa geri alma: bekliyor'dan Yeniden dene ise bekleme geri yuklenir (Paket1 fix 5), yoksa durdur/duraklat."""
    if ad == "basla" and bekleme_nedeni:
        return ["olay", film_arg(slug), "bekle", "--json", "--veri", json.dumps({"neden": bekleme_nedeni}, ensure_ascii=False)]
    return ["olay", film_arg(slug), "durdur" if ad == "basla" else "duraklat", "--json"]


async def _pilot_durum(slug: str) -> dict[str, Any]:
    code, out, err = await runner.run_capture("pilot", ["durum", film_arg(slug), "--json"], timeout=30.0)
    if code != 0:
        raise HTTPException(status_code=400 if code == 2 else 500, detail=skill_error(out, err))
    return _parse_pilot_json(out)


@router.get("/projects/{slug}/pilot")
async def get_pilot_durum(slug: str) -> dict[str, Any]:
    validate_slug(slug)
    get_project_dir(slug)
    return await _pilot_durum(slug)


@router.post("/projects/{slug}/pilot/olay")
async def post_pilot_olay(slug: str, body: PilotOlayRequest) -> dict[str, Any]:
    validate_slug(slug)
    film_dir = get_project_dir(slug)

    aktif = _aktif_pilot_isi(slug)
    if body.ad == "basla" and aktif is not None:
        raise HTTPException(status_code=409, detail="Pilot bu film için zaten çalışıyor.")

    veri = _ekran_karar_verisi(body.ad, body.veri)
    argv = ["olay", film_arg(slug), body.ad, "--json"]
    if veri:
        argv.extend(["--veri", json.dumps(veri, ensure_ascii=False)])

    timeout = 300.0 if body.ad == "karar_ver" else 60.0
    code, out, err = await runner.run_capture("pilot", argv, timeout=timeout)
    if code == KABUL_GEREKLI_KODU:
        raise HTTPException(status_code=409, detail=skill_error(out, err))
    if code != 0:
        raise HTTPException(status_code=400 if code == 2 else 500, detail=skill_error(out, err))
    bekleme_nedeni = _olay_bekleme_nedeni(out) if body.ad == "basla" else None
    if body.ad == "durdur" and aktif is not None:
        # Faz 1.4: skill olayi yurutucu agacini kapatir; runner da isin surec grubunu kapatir (SIGTERM, 10 sn, SIGKILL).
        await runner.stop_job(str(aktif.get("job_id")))

    guncel = await _pilot_durum(slug)

    if body.ad in YURUT_OLAYLARI and aktif is None:
        siradaki = (guncel.get("omurga") or {}).get("siradaki")
        gpu_gerekli = siradaki in GPU_ADIMLARI

        async def _pre_start() -> None:
            if siradaki not in MLX_ADIMLARI:
                await asyncio.to_thread(unload_mlx_and_wait)
            telemetry = await collect_telemetry()
            # Faz 1.5a: lisans yokken bu turda H3 calismaz (yalniz kod/Blender), H3 RAM esigi yerine hafif esik.
            # DZ-10: muzik adimi MLX-Serve uzerinden calisir; MLX bosaltilmaz ve 24 GB H3 esigi istenmez.
            uses_h3 = (siradaki in CEKIM_ADIMLARI and film_has_h3_shots(film_dir)
                       and h3_license_accepted(film_dir))
            check_ram_preflight(telemetry, h3=uses_h3)

        async def _on_done(_code: int) -> None:
            await runner.run_capture("durum", [film_arg(slug)], timeout=15.0)

        try:
            await runner.start_job(
                "pilot",
                ["yurut", film_arg(slug), "--json"],
                label=f"Pilot: {slug}",
                slug=slug,
                is_gpu=gpu_gerekli,
                on_finish=_on_done,
                pre_start=_pre_start if gpu_gerekli else None,
                wait_timeout_s=35.0,
            )
        except BaseException:
            geri_argv = _geri_alma_argv(slug, body.ad, bekleme_nedeni)
            geri_olay = geri_argv[2]
            try:
                await runner.run_capture("pilot", geri_argv, timeout=15.0)
            except (HTTPException, OSError, RuntimeError) as exc:
                logger.warning("Pilot geri alma olayi basarisiz (%s, %s): %s", slug, geri_olay, exc)
            raise

    return guncel
