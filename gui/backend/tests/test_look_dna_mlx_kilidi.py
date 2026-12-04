"""Paket1 G6: look-dna/suggest yerel dil modelini MLX kilidiyle kullanir (diger senkron MLX uclarinin lease deseni)."""
from __future__ import annotations

import asyncio

import pytest
from fastapi import HTTPException

from gui.backend import guards
from gui.backend.routes import look_dna
from gui.backend.tests.film_root import NEW_FILM


@pytest.fixture
def ortam(tmp_path, monkeypatch):
    """Yalitilmis koordinator ve gecici kilit dosyasi (canli sunucunun gpu.lock'una dokunulmaz);
    gercek dil modeli ve MLX bosaltma asla cagrilmaz."""
    monkeypatch.setattr(guards, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(guards, "GPU_LOCK_FILE", tmp_path / "gpu.lock")
    coord = guards.GPUJobCoordinator()
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
    monkeypatch.setattr(coord, "_read_lockfile", lambda: None)
    monkeypatch.setattr(look_dna, "gpu_coordinator", coord)
    kayit = {"oneri": [], "bosalt": 0}

    def sahte_oneri(film, gonder=None):
        kayit["oneri"].append(coord.active_kind)
        return {"dna": {}, "uyarilar": []}

    def sahte_bosalt():
        kayit["bosalt"] += 1

    monkeypatch.setattr(look_dna, "suggest_look_dna", sahte_oneri)
    monkeypatch.setattr(look_dna, "unload_model", sahte_bosalt)
    monkeypatch.setattr(look_dna, "_load", lambda film: {})
    return coord, kayit


def test_gpu_isi_surerken_oneri_409_meşgul(ortam):
    coord, kayit = ortam

    async def _run():
        await coord.acquire("shoot-1", "MiniMax H3 Cekim: demo", kind="gpu")
        try:
            with pytest.raises(HTTPException) as exc:
                await look_dna.suggest_look_dna_route(NEW_FILM)
            return exc.value
        finally:
            coord.release("shoot-1")

    hata = asyncio.run(_run())
    assert hata.status_code == 409 and "meşgul" in hata.detail
    assert kayit["oneri"] == []


def test_bostayken_kilit_alinir_ve_birakilir(ortam):
    coord, kayit = ortam
    sonuc = asyncio.run(look_dna.suggest_look_dna_route(NEW_FILM))
    assert sonuc == {"dna": {}, "uyarilar": []}
    assert kayit["oneri"] == ["mlx"]          # oneri MLX kilidi altinda calisti
    assert coord.active_job_id is None        # kilit birakildi
    assert kayit["bosalt"] == 1               # dil modeli bellekten bosaltildi


def test_hata_durumunda_da_kilit_birakilir(ortam, monkeypatch):
    coord, kayit = ortam

    def patla(film, gonder=None):
        raise HTTPException(status_code=503, detail="model yok")

    monkeypatch.setattr(look_dna, "suggest_look_dna", patla)
    with pytest.raises(HTTPException) as exc:
        asyncio.run(look_dna.suggest_look_dna_route(NEW_FILM))
    assert exc.value.status_code == 503
    assert coord.active_job_id is None
    assert kayit["bosalt"] == 1
