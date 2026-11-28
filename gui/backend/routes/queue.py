"""Night GPU queue (kuyruk.py) routes with confirmation token and DUR clean stop."""

from __future__ import annotations

import asyncio
import re
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..config import ALLOWED_SUBCOMMANDS, CONFIG_DIR, QUEUE_DUR_FILE
from ..guards import check_ram_preflight, dry_run_store, unload_mlx_and_wait
from ..readers import read_queue
from ..runner import runner
from ..telemetry import collect_telemetry

router = APIRouter(tags=["queue"])

TIME_RE = re.compile(r"^\d{2}:\d{2}$")


class QueueAddRequest(BaseModel):
    ad: str
    tahmin_dk: float = 30.0
    komut: list[str]


class QueueStartRequest(BaseModel):
    bitis: str | None = None
    hata_durdur: bool = False
    dry_run: bool = True
    confirm_token: str | None = None


@router.get("/queue")
async def get_queue() -> dict[str, Any]:
    return read_queue()


@router.post("/queue/items")
async def add_queue_item(body: QueueAddRequest) -> dict[str, Any]:
    if not body.komut or body.komut[0] not in ALLOWED_SUBCOMMANDS:
        raise HTTPException(status_code=400, detail="Kuyruga yalniz izinli sinema.py alt komutlari eklenebilir.")
    argv = [
        "ekle",
        "--tahmin",
        str(max(1, int(round(body.tahmin_dk)))),
        "--ad",
        body.ad.strip() or body.komut[0],
        "--",
        *body.komut,
    ]
    code, out, err = await runner.run_capture("kuyruk", argv, timeout=15.0)
    if code != 0:
        raise HTTPException(status_code=400, detail=err.strip() or out.strip())
    return {"ok": True, "output": out.strip(), "queue": read_queue()}


@router.delete("/queue/items/{item_id}")
async def delete_queue_item(item_id: int) -> dict[str, Any]:
    q = read_queue()
    item = next((i for i in q["items"] if i.get("id") == item_id), None)
    if not item:
        raise HTTPException(status_code=404, detail=f"Kuyruk ogesi bulunamadi: #{item_id}")
    if item.get("durum") == "calisiyor":
        raise HTTPException(status_code=409, detail="Calisan kuyruk ogesi silinemez; once DUR ile durdurun.")
    code, out, err = await runner.run_capture("kuyruk", ["sil", "--id", str(item_id)], timeout=15.0)
    if code != 0:
        raise HTTPException(status_code=400, detail=err.strip() or out.strip())
    return {"ok": True, "queue": read_queue()}


@router.post("/queue/clean")
async def clean_queue() -> dict[str, Any]:
    code, out, err = await runner.run_capture("kuyruk", ["temizle"], timeout=15.0)
    if code != 0:
        raise HTTPException(status_code=400, detail=err.strip() or out.strip())
    return {"ok": True, "queue": read_queue()}


@router.post("/queue/start")
async def start_queue(body: QueueStartRequest) -> dict[str, Any]:
    argv = ["calistir"]
    if body.bitis and body.bitis.strip():
        if not TIME_RE.match(body.bitis.strip()):
            raise HTTPException(status_code=400, detail="bitis saati HH:MM biciminde olmalidir.")
        argv.extend(["--bitis", body.bitis.strip()])
    if body.hata_durdur:
        argv.append("--hata-durdur")

    if body.dry_run:
        code, out, err = await runner.run_capture("kuyruk", [*argv, "--dry-run"], timeout=20.0)
        telemetry = await collect_telemetry()
        token = dry_run_store.issue(["kuyruk", *argv])
        return {
            "dry_run": True,
            "ok": code == 0,
            "stdout": out,
            "stderr": err,
            "ram_preflight": telemetry["ram"],
            "confirm_token": token,
        }

    dry_run_store.verify_and_consume(body.confirm_token, ["kuyruk", *argv])
    await asyncio.to_thread(unload_mlx_and_wait)
    telemetry = await collect_telemetry()
    check_ram_preflight(telemetry)
    if QUEUE_DUR_FILE.exists():
        QUEUE_DUR_FILE.unlink(missing_ok=True)

    job = await runner.start_job(
        "kuyruk",
        argv,
        label="Gece GPU Kuyrugu",
        is_gpu=True,
    )
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream"}


@router.post("/queue/stop")
async def stop_queue() -> dict[str, Any]:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    QUEUE_DUR_FILE.write_text("GUI gece kuyrugu DUR istegi\n", encoding="utf-8")
    return {"ok": True, "dur_path": str(QUEUE_DUR_FILE)}
