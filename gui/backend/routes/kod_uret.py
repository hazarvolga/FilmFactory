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

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, field_validator

from .. import kod_sablon  # noqa: F401  (skill scripts klasörünü sys.path'e ekler)
from ..guards import film_arg, get_project_dir, validate_slug
from ..runner import runner

router = APIRouter(tags=["kod-uret"])

PLAN_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")   # _kod_denetim.PLAN_RE ile aynı
SET_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")        # S4 set_id deseni
TARIF_MAKS_BAYT = 16384
CLI_ZAMAN_ASIMI_SN = 60.0
STILLER = Literal["manga", "hologram"]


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

    gecerli, neden = _kod_denetim.denetim_gecerli_mi(film, sid, film / "03_previz" / "kod" / f"{sid}.html")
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
