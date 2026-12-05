"""Rough & Kinetic editing, 4K Rec.709 clean optical mastering (LOOK=0), QC, and License Report."""

from __future__ import annotations

import asyncio
import json
import re
import subprocess
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .. import models_scan  # noqa: F401  (puts the skill scripts on sys.path)
from ..config import FILMFACTORY_ROOT
from ..editors import sync_edit_clips_from_selected
from ..editors._io import _file_lock, atomic_write_text_unlocked
from ..editors.master_izleme import mark_master_watched
from ..guards import (
    dry_run_store,
    film_arg,
    get_project_dir,
    resolve_project_path,
    validate_slug,
)
from ..readers import _find_overlay_shots, read_edit_overview, read_master
from ..readers.production import _edit_version
from ..runner import runner

router = APIRouter(tags=["master"])


class RoughEditRequest(BaseModel):
    render_yok: bool = False
    edit_rel_path: str | None = None
    katman_bindir: bool = False
    mute_clip_audio: bool | None = None


class KineticEditRequest(BaseModel):
    mode: str = "fragman"  # hareket | anlar | fragman | ritim
    stil: str = "menke"
    oran: str | None = None
    muzik_rel_path: str | None = None
    sure: int = 60


class UpscaleRequest(BaseModel):
    in_rel_path: str
    out_rel_path: str
    size: str | None = None
    engine: str = "optical"
    codec: str = "hevc10"
    loudnorm: bool = True
    dry_run: bool = False
    confirm_token: str | None = None


SIZE_RE = re.compile(r"^\d{3,4}x\d{3,4}$")
CONFORM_MOTORLARI = ("auto", "realesrgan", "optical", "hybrid")


class ConformRequest(BaseModel):
    size: str | None = None
    engine: str = "auto"
    loudnorm: bool = True
    renk: Literal["ic", "temiz"] = "temiz"  # ic: temiz master'dan sonra ikinci gecis (_RENK); temiz master korunur


class MasterWatchedRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rel_path: str = Field(min_length=1, max_length=512)


class ExportRequest(BaseModel):
    in_rel_path: str
    out_rel_path: str
    preset: str | None = None
    loudnorm: bool = True


INTERP_FPS = (24, 30, 48, 60)
INTERP_MOTORLARI = ("auto", "rife", "ffmpeg")
INTERP_UZANTI = {"hevc10": ".mp4", "h264": ".mp4", "prores": ".mov"}


class InterpRequest(BaseModel):
    in_rel_path: str
    fps: int = 48
    engine: str = "auto"
    codec: str = "hevc10"


class QCRequest(BaseModel):
    rel_path: str
    target_lufs: float = -14.0
    master: bool = True


class LicenseReportRequest(BaseModel):
    gelir_usd: float = 0.0


class EditClipUpdate(BaseModel):
    shot: str
    take: str | None = None
    giris: int | None = None
    cikis: int | None = None
    gecis: str | None = None
    gecis_sn: float | None = None


class EditSaveRequest(BaseModel):
    klipler: list[EditClipUpdate] = Field(default_factory=list)
    ses: list[dict[str, Any]] | None = None
    klip_sesi_db: float | None = None
    update_klip_sesi_db: bool = False
    expected_version: str | None = None


def _temiz_ses_ogesi(slug: str, raw: dict[str, Any], idx: int) -> dict[str, Any]:
    """edit.json 'ses' ogesini dogrular ve izinli alanlarla temizler."""
    dosya = str(raw.get("dosya") or "").strip()
    if not dosya:
        raise HTTPException(status_code=422, detail=f"ses[{idx}]: 'dosya' bos olamaz.")
    resolve_project_path(slug, dosya, must_exist=False)
    try:
        at = float(raw.get("at") if raw.get("at") is not None else 0.0)
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=f"ses[{idx}]: gecersiz 'at' degeri.") from exc
    if at < 0:
        raise HTTPException(status_code=422, detail=f"ses[{idx}]: 'at' ({at}) 0'dan kucuk olamaz.")

    item: dict[str, Any] = {"dosya": dosya, "at": round(at, 3)}
    if raw.get("sure") is not None:
        try:
            sure = float(raw["sure"])
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=f"ses[{idx}]: gecersiz 'sure' degeri.") from exc
        if sure <= 0:
            raise HTTPException(status_code=422, detail=f"ses[{idx}]: 'sure' ({sure}) 0'dan buyuk olmalidir.")
        item["sure"] = round(sure, 3)

    for str_alan in ("rol", "ad", "not", "kaynak"):
        v = raw.get(str_alan)
        if v is not None and str(v).strip():
            item[str_alan] = str(v).strip()

    if raw.get("gain_db") is not None:
        try:
            item["gain_db"] = round(float(raw["gain_db"]), 2)
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=f"ses[{idx}]: gecersiz 'gain_db' degeri.") from exc

    for num_alan in ("fade_in", "fade_out", "trim"):
        if raw.get(num_alan) is not None:
            try:
                val = float(raw[num_alan])
            except (TypeError, ValueError) as exc:
                raise HTTPException(status_code=422, detail=f"ses[{idx}]: gecersiz '{num_alan}' degeri.") from exc
            if val < 0:
                raise HTTPException(status_code=422, detail=f"ses[{idx}]: '{num_alan}' 0'dan kucuk olamaz.")
            item[num_alan] = round(val, 3)

    if isinstance(raw.get("olay"), dict):
        item["olay"] = raw["olay"]
    if raw.get("muted"):
        item["muted"] = True
    # J/L-cut ses koprusu isareti (`_ses_gecis.hizala` yazar, bool). Dusurulurse sonraki kurguda kopru ikinci kez kaydirilir.
    kopru = raw.get("kopru")
    if kopru is not None and not isinstance(kopru, bool):
        raise HTTPException(status_code=422, detail=f"ses[{idx}]: 'kopru' true ya da false olmalidir.")
    if kopru:
        item["kopru"] = True
    return item


@router.get("/projects/{slug}/edit")
async def get_edit(slug: str) -> dict[str, Any]:
    return read_edit_overview(slug)


@router.put("/projects/{slug}/edit")
async def save_edit(slug: str, body: EditSaveRequest) -> dict[str, Any]:
    """Saves timeline clip order, trim points (giris/cikis), and transitions (gecis/gecis_sn) to 05_kurgu/edit.json."""
    validate_slug(slug)
    film_dir = get_project_dir(slug)
    ed_path = film_dir / "05_kurgu" / "edit.json"
    with _file_lock(ed_path):
        ed: dict[str, Any] = {"fps": 24, "baslik": slug, "cozunurluk": [1920, 1080], "klipler": [], "ses": []}
        if ed_path.exists():
            try:
                loaded = json.loads(ed_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                raise HTTPException(
                    status_code=409,
                    detail="Kurgu dosyasi bozuk; uzerine yazilmadi. Dosyayi kontrol edip yeniden yukleyin.",
                ) from exc
            if not isinstance(loaded, dict):
                raise HTTPException(
                    status_code=409,
                    detail="Kurgu dosyasi bozuk; uzerine yazilmadi. Dosyayi kontrol edip yeniden yukleyin.",
                )
            ed = loaded

        if body.expected_version is not None and body.expected_version != _edit_version(ed_path):
            raise HTTPException(
                status_code=409,
                detail="Kurgu baska yerde degisti; yeniden yukleyin.",
            )

        yeni_klipler: list[dict[str, Any]] = []
        for idx, c in enumerate(body.klipler):
            if c.giris is not None and c.giris < 0:
                raise HTTPException(status_code=422, detail=f"{c.shot}: giris 0'dan kucuk olamaz.")
            if c.giris is not None and c.cikis is not None and c.cikis <= c.giris:
                raise HTTPException(status_code=422, detail=f"{c.shot}: cikis ({c.cikis}) giris ({c.giris}) degerinden buyuk olmalidir.")
            item: dict[str, Any] = {"shot": c.shot}
            if c.take:
                resolve_project_path(slug, c.take, must_exist=False)
                item["take"] = c.take
            if c.giris is not None and c.giris > 0:
                item["giris"] = int(c.giris)
            elif c.giris == 0 and c.cikis is not None:
                item["giris"] = 0
            if c.cikis is not None:
                item["cikis"] = int(c.cikis)
            if idx > 0 and c.gecis in ("dissolve", "fade"):
                sn = round(min(2.0, max(0.05, float(c.gecis_sn or 0.25))), 2)
                item["gecis"] = c.gecis
                item["gecis_sn"] = sn
            yeni_klipler.append(item)

        ed["klipler"] = yeni_klipler
        if body.ses is not None:
            ed["ses"] = [_temiz_ses_ogesi(slug, s, i) for i, s in enumerate(body.ses)]
        if body.update_klip_sesi_db:
            ed["klip_sesi_db"] = body.klip_sesi_db

        atomic_write_text_unlocked(ed_path, json.dumps(ed, ensure_ascii=False, indent=2) + "\n")
    return {"ok": True, "edit": read_edit_overview(slug)}


@router.post("/projects/{slug}/edit/sync-selected")
async def sync_edit_selected(slug: str) -> dict[str, Any]:
    """Refreshes 05_kurgu/edit.json `klipler` from Dailies SECILDI takes in shotlist order."""
    validate_slug(slug)
    res = sync_edit_clips_from_selected(slug, force=True)
    return {**res, "edit": read_edit_overview(slug)}


@router.post("/projects/{slug}/edit/rough")
async def run_rough_edit(slug: str, body: RoughEditRequest) -> dict[str, Any]:
    validate_slug(slug)
    argv = [film_arg(slug)]
    if body.render_yok:
        argv.append("--render-yok")
    if body.katman_bindir:
        argv.append("--katman-bindir")
    if body.edit_rel_path:
        edit_p = resolve_project_path(slug, body.edit_rel_path, must_exist=True)
        argv.extend(["--edit", str(edit_p)])
    else:
        sync_edit_clips_from_selected(slug, force=False, mute_clip_audio=body.mute_clip_audio)
    job = await runner.start_job("kurgu", argv, label=f"Kaba Kurgu & EDL/FCPXML: {slug}", slug=slug)
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream"}


@router.post("/projects/{slug}/edit/kinetic")
async def run_kinetic_edit(slug: str, body: KineticEditRequest) -> dict[str, Any]:
    validate_slug(slug)
    if body.mode not in ("hareket", "anlar", "fragman", "ritim"):
        raise HTTPException(status_code=400, detail="Gecersiz dinamik kurgu modu.")
    argv = [body.mode, film_arg(slug)]
    if body.mode == "fragman":
        argv.extend(["--sure", str(body.sure), "--stil", body.stil])
        if body.oran:
            argv.extend(["--oran", body.oran])
    if body.muzik_rel_path and body.mode in ("fragman", "ritim"):
        wav = resolve_project_path(slug, body.muzik_rel_path, must_exist=True)
        argv.extend(["--muzik", str(wav)])
    job = await runner.start_job("dinamik", argv, label=f"Kinetik Kurgu ({body.mode}): {slug}", slug=slug)
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream"}


@router.get("/projects/{slug}/master")
async def get_master(slug: str) -> dict[str, Any]:
    return read_master(slug)


@router.post("/projects/{slug}/master/watched")
async def post_master_watched(slug: str, body: MasterWatchedRequest) -> dict[str, Any]:
    """Master izlendi kaydı: oynatma sonunda arayüz çağırır; kayıt boyut + mtime ile bayatlar."""
    validate_slug(slug)
    res = await asyncio.to_thread(mark_master_watched, slug, body.rel_path)
    return {**res, "master": read_master(slug)}


@router.post("/projects/{slug}/master/upscale")
async def run_master_upscale(slug: str, body: UpscaleRequest) -> dict[str, Any]:
    validate_slug(slug)
    master_info = read_master(slug)
    if body.size and not SIZE_RE.fullmatch(body.size.strip()):
        raise HTTPException(status_code=422, detail=f"Gecersiz boyut (orn. 3840x2160): {body.size!r}")
    target_size = (body.size or "").strip() or master_info["default_size"]
    if body.engine not in ("optical", "hybrid", "realesrgan"):
        raise HTTPException(status_code=400, detail="engine optical, hybrid veya realesrgan olmalidir.")
    if body.codec not in ("hevc10", "prores", "h264"):
        raise HTTPException(status_code=400, detail="codec hevc10, prores veya h264 olmalidir.")

    src = resolve_project_path(slug, body.in_rel_path, must_exist=True)
    dst = resolve_project_path(slug, body.out_rel_path, must_exist=False)
    dst.parent.mkdir(parents=True, exist_ok=True)
    argv = [
        "upscale",
        str(src),
        "-o",
        str(dst),
        "--size",
        target_size,
        "--engine",
        body.engine,
        "--codec",
        body.codec,
    ]
    if body.loudnorm:
        argv.append("--loudnorm")
    is_gpu = body.engine in ("hybrid", "realesrgan")
    if is_gpu and body.dry_run:
        token = dry_run_store.issue(["bitir", *argv])
        return {"dry_run": True, "size": target_size, "confirm_token": token}
    if is_gpu:
        dry_run_store.verify(body.confirm_token, ["bitir", *argv])

    job = await runner.start_job(
        "bitir",
        argv,
        label=f"4K Master Upscale ({body.engine}, LOOK=0): {slug}",
        slug=slug,
        is_gpu=is_gpu,
    )
    dry_run_store.consume(body.confirm_token)  # yalniz is baslayinca harcanir
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream"}


def _master_etiket(size: str) -> str:
    """Uzun kenara gore: 3840x1608 (21:9 4K) ve 2160x3840 (dikey 4K) '4k'; 2560x1072 '1440p'; 1920x... '1080p'."""
    uzun = max(int(x) for x in size.split("x"))
    return "4k" if uzun >= 3840 else "1440p" if uzun >= 2560 else "1080p"


def _renkli_master_hazirla(slug: str, temiz_rel: str) -> str:
    """Ic renkli master temiz master'dan sonra gelir: ayni boyut/motorun temiz master'i ve dolu renk katmani sart."""
    import _renk  # skill module, on sys.path via models_scan  # isort: skip

    film = get_project_dir(slug)
    if not (film / temiz_rel).is_file():
        raise HTTPException(status_code=409, detail=(
            f"Once temiz master uretin ({temiz_rel}); ic renkli master temiz master'dan sonra ikinci gecistir."))
    try:
        grade, _ = _renk.oku(film)
    except _renk.RenkHatasi as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if not _renk.lut_var(grade):
        raise HTTPException(status_code=409, detail=_renk.BOS_KATMAN_MESAJI)
    return temiz_rel.replace("_LOOK0", "_RENK")


@router.post("/projects/{slug}/master/conform")
async def run_master_conform(slug: str, body: ConformRequest | None = None) -> dict[str, Any]:
    """Take bazli master: AI ham take'lere, kurgu + tipografi final cozunurlukte sonra (ogrenilenler.md 19).
    Govdesiz cagri eski 4K optik conform davranisini korur."""
    validate_slug(slug)
    argv = [film_arg(slug), "--surum", "master", "--upscale-eksik"]
    is_gpu = False
    label = f"4K Conform & Relink: {slug}"
    if body is not None:
        if body.size and not SIZE_RE.fullmatch(body.size.strip()):
            raise HTTPException(status_code=422, detail=f"Gecersiz boyut (orn. 1920x1080): {body.size!r}")
        if body.engine not in CONFORM_MOTORLARI:
            raise HTTPException(status_code=400, detail="engine auto, realesrgan, optical veya hybrid olmalidir.")
        size = (body.size or read_master(slug)["default_size"]).strip()
        argv += ["--master-boyut", size, "--motor", body.engine]
        if body.loudnorm:
            argv.append("--loudnorm")
        motor_etiket = "ai" if body.engine in ("auto", "realesrgan") else body.engine
        out_rel = f"08_teslim/masters/{slug}_{_master_etiket(size)}_{motor_etiket}_LOOK0.mp4"
        if body.renk == "ic":
            out_rel = _renkli_master_hazirla(slug, out_rel)
            argv.append("--renk")
        argv += ["--cikti", str(resolve_project_path(slug, out_rel, must_exist=False))]
        is_gpu = body.engine != "optical"
        renk_etiket = ", ic renkli" if body.renk == "ic" else ""
        label = f"Cam Gibi Master ({size}, {body.engine}, take bazli{renk_etiket}): {slug}"
    if _find_overlay_shots(get_project_dir(slug)):
        argv.append("--katman-bindir")
    job = await runner.start_job("kurgu", argv, label=label, slug=slug, is_gpu=is_gpu)
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream"}


@router.post("/projects/{slug}/master/export")
async def run_master_export(slug: str, body: ExportRequest) -> dict[str, Any]:
    validate_slug(slug)
    master_info = read_master(slug)
    preset = body.preset or master_info["default_preset"]
    src = resolve_project_path(slug, body.in_rel_path, must_exist=True)
    dst = resolve_project_path(slug, body.out_rel_path, must_exist=False)
    dst.parent.mkdir(parents=True, exist_ok=True)
    argv = ["export", str(src), "-o", str(dst), "--preset", preset]
    if body.loudnorm:
        argv.append("--loudnorm")
    job = await runner.start_job(
        "bitir",
        argv,
        label=f"Teslim Export ({preset}): {slug}",
        slug=slug,
    )
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream"}


@router.post("/projects/{slug}/master/interp")
async def run_master_interp(slug: str, body: InterpRequest) -> dict[str, Any]:
    """Frame interpolation to a higher frame rate (RIFE when installed, else ffmpeg), written next to the source."""
    validate_slug(slug)
    if body.fps not in INTERP_FPS:
        raise HTTPException(status_code=400, detail=f"fps {', '.join(map(str, INTERP_FPS))} degerlerinden biri olmalidir.")
    if body.engine not in INTERP_MOTORLARI:
        raise HTTPException(status_code=400, detail="engine auto, rife veya ffmpeg olmalidir.")
    if body.codec not in INTERP_UZANTI:
        raise HTTPException(status_code=400, detail="codec hevc10, prores veya h264 olmalidir.")
    src = resolve_project_path(slug, body.in_rel_path, must_exist=True)
    film_dir = resolve_project_path(slug, "STATE.md", must_exist=False).parent
    dst = src.with_name(f"{src.stem}_{body.fps}fps{INTERP_UZANTI[body.codec]}")
    if dst == src or src.stem.endswith(f"_{body.fps}fps"):
        raise HTTPException(status_code=400, detail=f"Bu dosya zaten {body.fps} fps ciktisi; baska bir kaynak secin.")
    argv = ["interp", str(src), "-o", str(dst), "--fps", str(body.fps), "--engine", body.engine, "--codec", body.codec]
    job = await runner.start_job(
        "bitir",
        argv,
        label=f"Akicilastirma ({body.fps} fps, {body.engine}): {slug}",
        slug=slug,
        is_gpu=body.engine != "ffmpeg",
    )
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream",
            "out_rel_path": str(dst.relative_to(film_dir))}


@router.post("/projects/{slug}/master/qc")
async def run_master_qc(slug: str, body: QCRequest) -> dict[str, Any]:
    validate_slug(slug)
    target = resolve_project_path(slug, body.rel_path, must_exist=True)
    argv = ["qc", str(target), "--target-lufs", str(body.target_lufs)]
    if body.master:
        argv.append("--master")
    code, out, err = await runner.run_capture(
        "bitir",
        argv,
        timeout=90.0,
    )
    return {"ok": code == 0, "exit_code": code, "output": out.strip(), "stderr": err.strip()}


@router.post("/projects/{slug}/license/report")
async def run_license_report(slug: str, body: LicenseReportRequest) -> dict[str, Any]:
    validate_slug(slug)
    code, out, err = await runner.run_capture(
        "lisans",
        [film_arg(slug), "--gelir-usd", str(body.gelir_usd)],
        timeout=30.0,
    )
    if code not in (0, 2):
        raise HTTPException(status_code=400, detail=err.strip() or out.strip())
    await runner.run_capture("durum", [film_arg(slug)], timeout=15.0)
    return {
        "ok": True,
        "has_critical": code == 2,
        "output": out.strip(),
        "stderr": err.strip(),
        "master": read_master(slug),
    }


_COLAB_NOTEBOOK_REL = "colab/seedvr2_4k_upscale.ipynb"
_COLAB_URL = "https://colab.research.google.com/"


@router.get("/projects/{slug}/master/colab-notebook")
async def get_colab_notebook(slug: str) -> dict[str, Any]:
    """Returns Google Colab A100 SeedVR2-3B 4K notebook availability, path, and Colab launch URL."""
    validate_slug(slug)
    nb_path = FILMFACTORY_ROOT / "colab" / "seedvr2_4k_upscale.ipynb"
    return {
        "ok": True,
        "exists": nb_path.is_file(),
        "path": str(nb_path),
        "rel_path": _COLAB_NOTEBOOK_REL,
        "colab_url": _COLAB_URL,
    }


@router.post("/projects/{slug}/master/colab-reveal")
async def reveal_colab_notebook(slug: str) -> dict[str, Any]:
    """Reveals colab/seedvr2_4k_upscale.ipynb in macOS Finder."""
    validate_slug(slug)
    nb_path = FILMFACTORY_ROOT / "colab" / "seedvr2_4k_upscale.ipynb"
    if not nb_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Colab notebook bulunamadı (colab/seedvr2_4k_upscale.ipynb).",
        )
    proc = await asyncio.to_thread(
        subprocess.run,
        ["open", "-R", str(nb_path)],
        capture_output=True,
        text=True,
        timeout=5.0,
    )
    if proc.returncode != 0:
        raise HTTPException(status_code=500, detail=proc.stderr.strip() or "Finder açılamadı.")
    return {"ok": True, "path": str(nb_path), "colab_url": _COLAB_URL}
