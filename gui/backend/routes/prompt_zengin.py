"""H3 prompt zenginleştirme uçları (`sinema.py prompt`).

Bütün yazma ve üretim işleri `sinema.py prompt <alt komut>` tek hattından geçer; bu modül yalnız gövdeyi doğrular,
kanonik argv kurar ve CLI JSON çıktısını geçirir. Üretim bir LLM işidir: ön kontrol (`--on-kontrol`, model
çağrılmaz) + argv'ye bağlı onay belirteci + 8 GB hafif RAM kapısı + GPU kirası (`is_gpu=True`).
`prompt_override` yönetmenindir; bu uçlar ona hiç yazmaz. `--kayitli-yanit` (test seçeneği) asla geçirilmez.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, field_validator

from ..guards import check_ram_preflight, dry_run_store, film_arg, validate_slug
from ..runner import runner
from ..telemetry import collect_telemetry
from .kod_uret import cli_hata_metni, cli_json, plan_dogrula

router = APIRouter(tags=["prompt-zengin"])

CLI_ZAMAN_ASIMI_SN = 60.0
METIN_MAKS = 7000            # _prompt_zengin.MAKS_KARAKTER ile aynı
TOKENSIZ = "Önce ön kontrol yapın (dry_run) ve dönen onay belirteciyle yeniden isteyin."


class PromptZenginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    yeniden: bool = False
    dry_run: bool = False
    confirm_token: str | None = None


class PromptZenginHepsiRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sadece_bayat: bool = True
    yeniden: bool = False
    dry_run: bool = False
    confirm_token: str | None = None


class PromptElleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    metin: str

    @field_validator("metin")
    @classmethod
    def _metin(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Prompt metni boş olamaz.")
        if len(v) > METIN_MAKS:
            raise ValueError(f"Prompt en fazla {METIN_MAKS} karakter olabilir.")
        if "\x00" in v:
            raise ValueError("Prompt metni boş karakter içeremez.")
        return v


async def _prompt_calistir(argv: list[str], hata_kodu: int = 422) -> dict[str, Any]:
    code, out, err = await runner.run_capture("prompt", argv, timeout=CLI_ZAMAN_ASIMI_SN)
    veri = cli_json(out)
    if code != 0:
        mesaj = (veri or {}).get("hata") or cli_hata_metni(veri, err)
        raise HTTPException(status_code=hata_kodu, detail=str(mesaj))
    if veri is None:
        raise HTTPException(status_code=502, detail="sinema.py prompt JSON çıktısı okunamadı.")
    return veri


def _tahmin(veri: dict[str, Any] | None) -> str:
    v = veri or {}
    dk = v.get("tahmin_dk")
    sure = f"~{dk:g} dk" if isinstance(dk, (int, float)) and not isinstance(dk, bool) else "süre bilinmiyor"
    model = v.get("model") or "yerel dil modeli"
    if v.get("saglayici") == "openai_uyumlu":          # FF_PROMPT_* (BYOK): adres ve anahtar CLI çıktısında yok
        return f"OpenAI uyumlu uç {model} · yerel GPU kullanmaz · {sure}"
    hazir = "" if v.get("model_hazir", True) else " (sunucuda bulunamadı)"
    return f"Yerel dil modeli {model}{hazir} · GPU kullanır · {sure}"


async def _hafif_ram_kapisi() -> None:
    """LLM işi: 8 GB hafif kural (sahne-uret ile aynı)."""
    check_ram_preflight(await collect_telemetry(), h3=False)


async def _uretim(slug: str, argv: list[str], dry_run: bool, token: str | None, etiket: str) -> dict[str, Any]:
    if dry_run:
        code, out, err = await runner.run_capture("prompt", [*argv, "--on-kontrol", "--json"], timeout=CLI_ZAMAN_ASIMI_SN)
        veri = cli_json(out)
        return {"dry_run": True, "ok": code == 0, "exit_code": code,
                "confirm_token": dry_run_store.issue(["prompt", *argv]) if code == 0 else None,
                "estimate": _tahmin(veri), "data": veri, "stdout": out, "stderr": err}
    if not token:
        raise HTTPException(status_code=422, detail=TOKENSIZ)
    dry_run_store.verify(token, ["prompt", *argv])
    job = await runner.start_job("prompt", [*argv, "--json"], label=etiket, slug=slug, is_gpu=True,
                                 pre_start=_hafif_ram_kapisi)
    dry_run_store.consume(token)
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream"}


@router.get("/projects/{slug}/shots/{shot_id}/prompt-zengin")
async def get_prompt_zengin(slug: str, shot_id: str) -> dict[str, Any]:
    """Plan kaydı, tazelik (yok|taze|bayat), şu an çekime gidecek son prompt ve kaynağı (override|zengin|kurucu)."""
    validate_slug(slug)
    sid = plan_dogrula(shot_id)
    veri = await _prompt_calistir(["durum", film_arg(slug), "--plan", sid, "--json"], hata_kodu=404)
    planlar = veri.get("planlar") or []
    if not planlar:
        raise HTTPException(status_code=404, detail=f"Plan bulunamadı: {sid}")
    return planlar[0]


@router.post("/projects/{slug}/shots/{shot_id}/prompt-zengin")
async def post_prompt_zengin(slug: str, shot_id: str, body: PromptZenginRequest) -> dict[str, Any]:
    """Tek plan: `sinema.py prompt zenginlestir --plan X --yaz [--yeniden]` (LLM işi, belirteçli)."""
    validate_slug(slug)
    sid = plan_dogrula(shot_id)
    argv = ["zenginlestir", film_arg(slug), "--plan", sid, "--yaz", *(["--yeniden"] if body.yeniden else [])]
    return await _uretim(slug, argv, body.dry_run, body.confirm_token, f"Prompt zenginleştir: {slug} / {sid}")


@router.post("/projects/{slug}/prompt-zengin/hepsi")
async def post_prompt_zengin_hepsi(slug: str, body: PromptZenginHepsiRequest) -> dict[str, Any]:
    """Toplu: H3 planları (`sadece_bayat`: yalnız kaydı olmayan ya da bayat model kaydı olanlar; elle kayıt atlanır)."""
    validate_slug(slug)
    argv = ["zenginlestir", film_arg(slug), "--hepsi", *(["--bayat"] if body.sadece_bayat else []), "--yaz",
            *(["--yeniden"] if body.yeniden else [])]
    return await _uretim(slug, argv, body.dry_run, body.confirm_token, f"Prompt zenginleştir: {slug} (toplu)")


@router.put("/projects/{slug}/shots/{shot_id}/prompt-zengin")
async def put_prompt_zengin(slug: str, shot_id: str, body: PromptElleRequest) -> dict[str, Any]:
    """Yönetmenin elle düzenlemesi: kaynak 'elle', girdi imzası güncellenir; pilot ezmez. Model ve GPU yok."""
    validate_slug(slug)
    sid = plan_dogrula(shot_id)
    veri = await _prompt_calistir(["kaydet", film_arg(slug), "--plan", sid, "--metin", body.metin, "--json"])
    return {"ok": True, "plan": sid, "kayit": veri.get("kayit")}
