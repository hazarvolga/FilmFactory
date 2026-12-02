"""B5: gecmisten canli akisa geciste araya giren satir tam bir kez ulasir, bitis olayi en sonda gelir."""

from __future__ import annotations

import asyncio
import json

from gui.backend.routes import system as system_route
from gui.backend.runner import JobRecord, bitis_olayi


def _coz(parca: str | bytes) -> dict | None:
    metin = parca.decode() if isinstance(parca, bytes) else parca
    if not metin.startswith("data: "):
        return None
    return json.loads(metin.removeprefix("data: ").strip())


def test_gecis_aninda_gelen_satir_kaybolmaz_ve_tekrarlanmaz(monkeypatch):
    job = JobRecord(job_id="akis-1", subcommand="kod", command_label="kod", argv=[], is_gpu=False)
    job.emit({"type": "log", "line": "satir-1"})
    monkeypatch.setattr(system_route.runner, "_jobs", {"akis-1": job})
    monkeypatch.setattr(system_route, "_AKIS_BEKLEME_SN", 0.2)

    async def _akis() -> list[dict]:
        yanit = await system_route.stream_job("akis-1")
        it = yanit.body_iterator
        olaylar = [_coz(await it.__anext__())]  # gecmisteki ilk satir istemciye ulasti
        job.emit({"type": "log", "line": "satir-2"})  # gecmis gonderildikten hemen sonra gelen satir
        job.status, job.exit_code = "done", 0
        job.emit({**bitis_olayi(job), "line": "[bitti · cikis=0]"})
        async for parca in it:
            olaylar.append(_coz(parca))
        return [o for o in olaylar if o is not None]

    olaylar = asyncio.run(_akis())
    satirlar = [o["line"] for o in olaylar if o["type"] == "log"]
    assert satirlar.count("satir-1") == 1
    assert satirlar.count("satir-2") == 1
    assert satirlar.index("satir-1") < satirlar.index("satir-2")
    assert olaylar[-1]["type"] == "done"
    assert sum(1 for o in olaylar if o["type"] in ("done", "error")) == 1


def test_bitmis_is_gecmis_ve_tek_bitis_olayi_verir(monkeypatch):
    job = JobRecord(job_id="akis-2", subcommand="kod", command_label="kod", argv=[], is_gpu=False,
                    status="error", exit_code=2, hata="plan bulunamadi")
    job.logs = ["HATA: plan bulunamadi"]
    monkeypatch.setattr(system_route.runner, "_jobs", {"akis-2": job})

    async def _akis() -> list[dict]:
        yanit = await system_route.stream_job("akis-2")
        return [o for o in [_coz(p) async for p in yanit.body_iterator] if o is not None]

    olaylar = asyncio.run(_akis())
    assert [o["type"] for o in olaylar] == ["log", "error"]
    assert olaylar[-1]["hata"] == "plan bulunamadi"
