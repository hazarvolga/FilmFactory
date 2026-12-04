"""Code ile Üret arka uç uçları (serbest motion Faz 5).

Bütün yazma ve üretim işleri `sinema.py kod <alt komut>` tek hattından geçer; bu modül yalnız gövdeyi
doğrular, kanonik argv kurar ve CLI JSON çıktısını geçirir. Denetim özeti salt okunur.
Ajan onay yazmaz; `--kayitli-yanit` (test seçeneği) arka uçtan asla geçirilmez.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, field_validator

from .. import (
    kod_onizleme,
    kod_sablon,  # noqa: F401  (skill scripts klasörünü sys.path'e ekler)
)
from ..guards import (
    check_ram_preflight,
    dry_run_store,
    film_arg,
    get_project_dir,
    validate_slug,
)
from ..runner import runner
from ..telemetry import collect_telemetry

router = APIRouter(tags=["kod-uret"])

PLAN_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")   # _kod_denetim.PLAN_RE ile aynı
SET_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")        # S4 set_id deseni
TARIF_MAKS_BAYT = 16384
CLI_ZAMAN_ASIMI_SN = 60.0
STILLER = Literal["manga", "hologram"]
DUZELTME_MAKS = 500
KONTROL_KARAKTERI_RE = re.compile(r"[\x00-\x1f\x7f]")
SPA_KOKU_RE = re.compile(r"^http://(?:127\.0\.0\.1|localhost)(?::[0-9]{1,5})?$")
VARLIK_ONEKLERI = Literal["/api/studio/kod-varlik/", "/api/kod-varlik/"]
VARLIK_BASLIKLARI = {
    "Access-Control-Allow-Origin": "*",
    "Cross-Origin-Resource-Policy": "cross-origin",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
}
TOKENSIZ = "Önce ön kontrol yapın (dry_run) ve dönen onay belirteciyle yeniden isteyin."


def plan_dogrula(plan: str | None) -> str:
    sid = (plan or "").strip()
    if not PLAN_RE.fullmatch(sid):
        raise HTTPException(status_code=400, detail=f"Geçersiz plan kimliği: {sid!r}")
    return sid


def kanonik_json(veri: Any) -> str:
    return json.dumps(veri, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def cli_json(out: str) -> dict[str, Any] | None:
    """CLI stdout'undan JSON nesnesi: önce bütün metin, sonra sondan başlayarak `{` ile başlayan satırlar."""
    metin = (out or "").strip()
    adaylar = [metin] + [s.strip() for s in reversed(metin.splitlines())]
    for aday in adaylar:
        if not aday.startswith("{"):
            continue
        try:
            veri = json.loads(aday)
        except ValueError:
            continue
        if isinstance(veri, dict):
            return veri
    return None


def cli_hata_metni(veri: dict[str, Any] | None, err: str) -> str:
    if veri:
        hatalar = veri.get("hatalar")
        if isinstance(hatalar, list) and hatalar:
            return "; ".join(str(h) for h in hatalar)
        if veri.get("mesaj"):
            return str(veri["mesaj"])
    kuyruk = (err or "").strip()[-300:]
    return kuyruk or "sinema.py kod komutu başarısız oldu."


async def kod_calistir(argv: list[str], hata_kodu: int = 422) -> dict[str, Any]:
    """Hızlı `sinema.py kod ...` çağrısı; çıkış 0 değilse Türkçe ayrıntıyla HTTP hatası."""
    code, out, err = await runner.run_capture("kod", argv, timeout=CLI_ZAMAN_ASIMI_SN)
    veri = cli_json(out)
    if code != 0:
        raise HTTPException(status_code=hata_kodu, detail=cli_hata_metni(veri, err))
    if veri is None:
        raise HTTPException(status_code=502, detail="sinema.py kod JSON çıktısı okunamadı.")
    return veri


class KodTarifRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mod: Literal["sablon", "serbest"]
    tarif: dict[str, Any] | None = None
    set_id: str | None = None
    stil: STILLER | None = None

    @field_validator("tarif")
    @classmethod
    def _tarif_boyutu(cls, v: dict[str, Any] | None) -> dict[str, Any] | None:
        if v is not None and len(kanonik_json(v).encode("utf-8")) > TARIF_MAKS_BAYT:
            raise ValueError(f"Tarif en fazla {TARIF_MAKS_BAYT} bayt olabilir.")
        return v

    @field_validator("set_id")
    @classmethod
    def _set_deseni(cls, v: str | None) -> str | None:
        if v is not None and not SET_ID_RE.fullmatch(v):
            raise ValueError("Set kimliği küçük harf, rakam, '-' ve '_' ile en fazla 32 karakter olabilir.")
        return v


def tarif_argv(slug: str, sid: str, body: KodTarifRequest) -> list[str]:
    argv = ["tarif", film_arg(slug), "--plan", sid, "--mod", body.mod]
    if body.tarif is not None:
        argv += ["--tarif-json", kanonik_json(body.tarif)]
    if body.set_id is not None:
        argv += ["--set", body.set_id]
    if body.stil is not None:
        argv += ["--stil", body.stil]
    return [*argv, "--json"]


@router.get("/kod/katalog")
async def get_kod_katalog() -> dict[str, Any]:
    """Parça kataloğu, stil paketleri ve renderer seçenekleri (`sinema.py kod katalog --json`)."""
    return await kod_calistir(["katalog", "--json"], hata_kodu=503)


@router.get("/projects/{slug}/kod/yonlendir")
async def get_kod_yonlendir(slug: str, plan: str | None = None) -> dict[str, Any]:
    """Salt okunur motor katmanı önerisi (2B/3B şablon, 2B/3B serbest, Blender)."""
    validate_slug(slug)
    argv = ["yonlendir", film_arg(slug)]
    if plan is not None:
        argv += ["--plan", plan_dogrula(plan)]
    return await kod_calistir([*argv, "--json"])


@router.put("/projects/{slug}/shots/{shot_id}/kod-tarif")
async def put_kod_tarif(slug: str, shot_id: str, body: KodTarifRequest) -> dict[str, Any]:
    """Plan sahne tarifini, kod modunu, seti ve stili yazar (`sinema.py kod tarif`). GPU kullanmaz."""
    validate_slug(slug)
    sid = plan_dogrula(shot_id)
    return await kod_calistir(tarif_argv(slug, sid, body))


def _tur_ozeti(tur: Any) -> dict[str, Any]:
    t = tur if isinstance(tur, dict) else {}
    ihlaller = t.get("ihlaller")
    return {"tur": t.get("tur"), "durum": t.get("durum"), "ihlaller": ihlaller if isinstance(ihlaller, list) else []}


def denetim_ozeti(film: Path, sid: str, koken: dict[str, Any]) -> dict[str, Any]:
    import _kod_denetim

    gecerli, neden = _kod_denetim.denetim_gecerli_mi(film, sid)
    denetim = koken.get("denetim") if isinstance(koken.get("denetim"), dict) else None
    ham_turlar = koken.get("turlar") if isinstance(koken.get("turlar"), list) else []
    turlar = [_tur_ozeti(t) for t in ham_turlar]
    return {
        "plan": sid, "durum": (denetim or {}).get("durum"), "gecerli": gecerli, "neden": neden or None,
        "turlar": turlar, "ihlaller": turlar[-1]["ihlaller"] if turlar else [],
        "model": koken.get("model"), "stil": koken.get("stil"), "seed": koken.get("seed"), "denetim": denetim,
        "taslak_var": (film / "03_previz" / "kod" / "serbest" / f"{sid}.taslak.mjs").is_file(),
    }


@router.get("/projects/{slug}/kod/denetim/{shot_id}")
def get_kod_denetim(slug: str, shot_id: str) -> dict[str, Any]:
    """`03_previz/kod/serbest/<plan>.json` özetini okur; hiçbir dosya yazmaz."""
    validate_slug(slug)
    sid = plan_dogrula(shot_id)
    film = get_project_dir(slug)
    yol = film / "03_previz" / "kod" / "serbest" / f"{sid}.json"
    if not yol.is_file():
        raise HTTPException(status_code=404, detail=f"Bu planın serbest sahne kaydı yok: {sid}")
    try:
        koken = json.loads(yol.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=f"Denetim kaydı okunamadı: {type(exc).__name__}") from exc
    if not isinstance(koken, dict):
        raise HTTPException(status_code=422, detail="Denetim kaydı bir nesne değil.")
    return denetim_ozeti(film, sid, koken)


class SahneUretRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    plan: str
    stil: STILLER | None = None
    duzeltme: str | None = None
    dry_run: bool = False
    confirm_token: str | None = None

    @field_validator("duzeltme")
    @classmethod
    def _duzeltme(cls, v: str | None) -> str | None:
        if v is None:
            return None
        if not v.strip():
            raise ValueError("Düzeltme metni boş olamaz.")
        if len(v) > DUZELTME_MAKS:
            raise ValueError(f"Düzeltme metni en fazla {DUZELTME_MAKS} karakter olabilir.")
        if KONTROL_KARAKTERI_RE.search(v):
            raise ValueError("Düzeltme metni satır sonu ya da kontrol karakteri içeremez.")
        return v


class SablonaDonRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    plan: str


def sahne_uret_argv(slug: str, body: SahneUretRequest) -> list[str]:
    """Kanonik argv. `--kayitli-yanit` (yalnız test) burada asla yer almaz."""
    argv = ["sahne-uret", film_arg(slug), "--plan", plan_dogrula(body.plan)]
    if body.stil is not None:
        argv += ["--stil", body.stil]
    if body.duzeltme is not None:
        argv += ["--duzeltme", body.duzeltme]
    return argv


def sahne_tahmini(veri: dict[str, Any] | None) -> str:
    dk = (veri or {}).get("tahmin_dk")
    sure = f"~{dk:g} dk" if isinstance(dk, (int, float)) and not isinstance(dk, bool) else "süre bilinmiyor"
    return f"Yerel kod modeli · GPU kullanır · {sure}"


async def _hafif_ram_kapisi() -> None:
    """LLM işi: 8 GB hafif kural (FLUX işleriyle aynı). Kod modeli MLX-Serve'de kalmalı, boşaltılmaz."""
    check_ram_preflight(await collect_telemetry(), h3=False)


@router.post("/projects/{slug}/kod/sahne-uret")
async def post_sahne_uret(slug: str, body: SahneUretRequest) -> dict[str, Any]:
    """Serbest sahne modülü üretir ya da metinle düzeltir (`sinema.py kod sahne-uret`).

    dry_run: true -> CLI ön kontrolü, tahmin ve argv'ye bağlı onay belirteci; iş başlamaz.
    gerçek istek -> belirteç yoksa 422, kötü/süresi dolmuş/harcanmışsa 428; GPU kirası alınır, RAM yetersizse 412.
    Belirteç yalnız iş başlayınca harcanır.
    """
    validate_slug(slug)
    argv = sahne_uret_argv(slug, body)
    if body.dry_run:
        code, out, err = await runner.run_capture("kod", [*argv, "--dry-run", "--json"], timeout=CLI_ZAMAN_ASIMI_SN)
        veri = cli_json(out)
        return {
            "dry_run": True, "ok": code == 0, "exit_code": code,
            "confirm_token": dry_run_store.issue(["kod", *argv]) if code == 0 else None,
            "plan": body.plan, "estimate": sahne_tahmini(veri), "data": veri, "stdout": out, "stderr": err,
        }
    if not body.confirm_token:
        raise HTTPException(status_code=422, detail=TOKENSIZ)
    dry_run_store.verify(body.confirm_token, ["kod", *argv])
    etiket = f"Sahne üret: {slug} / {body.plan}" + (" (düzeltme)" if body.duzeltme else "")
    job = await runner.start_job("kod", argv, label=etiket, slug=slug, is_gpu=True, pre_start=_hafif_ram_kapisi)
    dry_run_store.consume(body.confirm_token)
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream"}


@router.post("/projects/{slug}/kod/sablona-don")
async def post_sablona_don(slug: str, body: SablonaDonRequest) -> dict[str, Any]:
    """Serbest sahneyi arşive taşır (silmez) ve planı şablon moduna döndürür. Geri alınabilir; belirteç istemez."""
    validate_slug(slug)
    return await kod_calistir(["sablona-don", film_arg(slug), "--plan", plan_dogrula(body.plan), "--json"])


@router.get("/projects/{slug}/shots/{shot_id}/kod-onizleme-belge")
def get_kod_onizleme_belge(
    slug: str,
    shot_id: str,
    kok: str = Query(..., description="SPA kökeni, ör. http://127.0.0.1:5182 (yalnız loopback http)"),
    fps: int = Query(24, ge=12, le=60),
    onek: VARLIK_ONEKLERI = "/api/studio/kod-varlik/",
) -> dict[str, Any]:
    """Sandbox iframe için srcdoc (hash'li CSP) ve 600 sn ömürlü varlık belirteci. Hiçbir dosya yazmaz.

    Eski `shots/{id}/kod-onizleme` (HTMLResponse) değişmez; SPA bu ucu kullanır.
    """
    validate_slug(slug)
    sid = plan_dogrula(shot_id)
    if not SPA_KOKU_RE.fullmatch(kok):
        raise HTTPException(status_code=422, detail="Önizleme kökü yalnız http://127.0.0.1 ya da http://localhost olabilir.")
    film = get_project_dir(slug)
    try:
        sl, shot = kod_onizleme.shotlist_ve_plan(film, sid)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="shotlist.json bulunamadı") from exc
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=f"shotlist.json okunamadı: {type(exc).__name__}") from exc
    if shot is None:
        raise HTTPException(status_code=404, detail=f"Plan bulunamadı: {sid}")
    try:
        mod = kod_onizleme.onizleme_modu(film, shot)
    except kod_onizleme.OnizlemeKatmaniYok as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    token = kod_onizleme.TOKENLER.ver(kod_onizleme.onizleme_kokleri(film, shot, mod))
    asset_kok = f"{kok}{onek}{token}/"
    try:
        srcdoc = kod_onizleme.onizleme_belgesi(film, shot, sl, mod, asset_kok, fps)
    except FileNotFoundError as exc:
        kod_onizleme.TOKENLER.iptal(token)
        raise HTTPException(status_code=503, detail=f"Kod çalışma zamanı eksik: {exc}") from exc
    except ValueError as exc:
        kod_onizleme.TOKENLER.iptal(token)
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001 - beklenmeyen her hatada belirtec acik kalmasin
        kod_onizleme.TOKENLER.iptal(token)
        raise HTTPException(status_code=500, detail=f"Önizleme belgesi kurulamadı: {type(exc).__name__}") from exc
    w, h = kod_onizleme.onizleme_boyutu(sl)
    return {
        "srcdoc": srcdoc, "token": token, "ttl_sn": kod_onizleme.ONIZLEME_TTL_SN, "asset_kok": asset_kok,
        "renderer": kod_onizleme.renderer_sec(shot), "mod": mod, "width": w, "height": h, "fps": fps,
        "denetim": kod_onizleme.denetim_durumu(film, sid) if mod == "serbest" else None,
    }


@router.get("/kod-varlik/{token}/{yol:path}")
def get_kod_varlik(token: str, yol: str) -> FileResponse:
    """Token'lı yerel varlık: yalnız belirtecin beyaz liste köklerinin altı. Her ret 404 (ayrıntı sızdırmaz)."""
    dosya = kod_onizleme.TOKENLER.coz(token, yol)
    if dosya is None:
        raise HTTPException(status_code=404, detail="Bulunamadı")
    return FileResponse(dosya, media_type=kod_onizleme.icerik_turu(dosya), headers=VARLIK_BASLIKLARI)
