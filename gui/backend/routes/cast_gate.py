"""Kadro önizleme kapısı (Faz E4): dry-run, argv'ye bağlı onay belirteci, MLX boşaltma ve RAM ön kontrolü.

Akış (`cast_sheet.post_sheet` kalıbı):
- `dry_run: true`  -> çeviri (gerekirse), argv kurulur; yanıtta tahmin, RAM ve GPU durumu, `confirm_token`.
                      GPU kirası alınmaz, iş başlamaz.
- gerçek çağrı     -> `en` boşsa 422; argv yeniden kurulur ve belirteç doğrulanır (uymazsa 428: aday sayısı
                      değiştiyse tohum değişir, belirteç geçmez). MLX boşaltma + RAM ön kontrolü işten hemen önce;
                      belirteç yalnız iş başlayınca harcanır (`dry_run_store.consume`).
Çağıranlar: codex-gui-spa kimlik kartı (FLUX adayı), eski gui/frontend CastGallery, MCP `kadro_onizleme_uret`.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Any

from fastapi import HTTPException

from ..guards import check_ram_preflight, dry_run_store, unload_mlx_and_wait
from ..telemetry import collect_telemetry

SN_ADAY = (30, 60)  # tek aday görsel üretimi, saniye (alt-üst; karakter sayfası paneliyle aynı ölçek)
EN_EKSIK = "Önce ön kontrol yapın."


def preview_estimate(adet: int) -> dict[str, Any]:
    return {"tahmin": f"{adet} x {SN_ADAY[0]}-{SN_ADAY[1]} sn", "tahmini_dk": max(1, -(-adet * SN_ADAY[1] // 60))}


def argv_summary(argv: list[str], ad: str) -> dict[str, Any]:
    """Yönetmene gösterilecek kısa özet; film yolu ve tarif metni dışarıda kalır."""
    def deger(bayrak: str) -> str | None:
        return argv[argv.index(bayrak) + 1] if bayrak in argv and argv.index(bayrak) + 1 < len(argv) else None

    return {"komut": argv[0] if argv else "", "ad": ad, "aday": int(deger("--aday") or 1),
            "tohum": int(deger("--seed") or 0), "flux": "--flux" in argv, "negatif": deger("--negatif") is not None}


async def dry_run_payload(en: str, argv: list[str], ad: str, adet: int) -> dict[str, Any]:
    telemetry = await collect_telemetry()
    estimate = preview_estimate(adet)
    return {"dry_run": True, "ok": True, "en": en, "argv_ozeti": argv_summary(argv, ad),
            "estimate": estimate["tahmin"], "estimated_minutes": estimate["tahmini_dk"],
            "ram_preflight": telemetry["ram"], "gpu_status": telemetry["gpu"],
            "confirm_token": dry_run_store.issue(["gorsel", *argv])}


def checked_argv(en: str, token: str | None, build: Callable[[str], list[str]]) -> list[str]:
    """Gerçek çağrı: `en` dolu olmalı, argv dry-run'dakiyle aynı olmalı (belirteç doğrulanır, harcanmaz)."""
    if not en:
        raise HTTPException(status_code=422, detail=EN_EKSIK)
    argv = build(en)
    dry_run_store.verify(token, ["gorsel", *argv])
    return argv


async def pre_start() -> None:
    """MLX modellerini boşaltır, sonra hafif RAM kuralını uygular (yetersizse 412, iş başlamaz)."""
    await asyncio.to_thread(unload_mlx_and_wait)
    check_ram_preflight(await collect_telemetry(), h3=False)
