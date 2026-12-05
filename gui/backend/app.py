"""FastAPI entrypoint for FilmFactory Studio local macOS GUI."""

from __future__ import annotations

from contextlib import asynccontextmanager
from urllib.parse import urlparse

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import GUI_DIST_DIR, PORT, sinema_version
from .routes import (
    adimlar,
    akis,
    akis_sayfa,
    approvals,
    audio,
    audio_uretim,
    blender,
    blender_paket,
    cast,
    cast_realism,
    cast_sheet,
    intent,
    kamera,
    kapilar,
    kod_uret,
    kunye,
    kurtarma,
    look_dna,
    master,
    models,
    music,
    oto,
    pickup,
    pilot,
    projects,
    prompt_zengin,
    queue,
    renk,
    shoot,
    sosyal,
    story,
    storyboard,
    subtitles,
    system,
    take_split,
    teslim,
    uretim_durum,
)
from .runner import runner

ALLOWED_HOSTS = frozenset({
    f"127.0.0.1:{PORT}",
    f"localhost:{PORT}",
    "127.0.0.1",
    "localhost",
    "testserver",
})


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    try:
        yield
    finally:
        await system.stop_telemetry_hub()
        await runner.shutdown()


app = FastAPI(
    title="AffeXFILM",
    description=f"sinema-studyo v{sinema_version()} lokal yonetmen kontrol merkezi",
    version="1.0.0",
    lifespan=_lifespan,
)


# Sandbox'li onizleme iframe'i (allow-same-origin yok) modul ve fetch isteklerini `Origin: null` ile atar.
# Istisna yalniz salt okunur, belirtec kapili, no-store varlik yoluna ve yalniz GET/HEAD'e; digerleri 403 (H1).
SANDBOX_VARLIK_ONEKI = "/api/kod-varlik/"
SANDBOX_YONTEMLERI = frozenset({"GET", "HEAD"})


def _sandbox_varlik_istegi(request: Request, origin: str) -> bool:
    return (origin == "null" and request.method in SANDBOX_YONTEMLERI
            and request.url.path.startswith(SANDBOX_VARLIK_ONEKI))


@app.middleware("http")
async def loopback_security_guard(request: Request, call_next):
    """Blocks cross-origin and DNS-rebinding requests outside 127.0.0.1 / localhost."""
    host = (request.headers.get("host") or "").lower()
    if host and host not in ALLOWED_HOSTS:
        return JSONResponse(status_code=403, content={"detail": "Yalniz localhost erisimi izinlidir."})

    origin = request.headers.get("origin")
    if origin and not _sandbox_varlik_istegi(request, origin):
        parsed = urlparse(origin)
        if parsed.hostname not in ("127.0.0.1", "localhost"):
            return JSONResponse(status_code=403, content={"detail": "Cross-origin istek reddedildi."})

    return await call_next(request)


for router in (
    system.router,
    projects.router,
    storyboard.router,
    approvals.router,
    intent.router,
    music.router,
    audio.router,
    audio_uretim.router,
    shoot.router,
    blender.router,
    take_split.router,
    teslim.router,
    queue.router,
    master.router,
    subtitles.router,
    cast.router,
    cast_realism.router,
    cast_sheet.router,
    models.router,
    story.router,
    oto.router,
    pilot.router,
    look_dna.router,
    renk.router,
    blender_paket.router,
    kurtarma.router,
    pickup.router,
    kapilar.router,
    kunye.router,
    kamera.router,
    sosyal.router,
    akis.router,
    akis_sayfa.router,
    uretim_durum.router,
    adimlar.router,
    kod_uret.router,
    prompt_zengin.router,
):
    app.include_router(router, prefix="/api")


assets_dir = GUI_DIST_DIR / "assets"
if assets_dir.is_dir():
    app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")


@app.get("/{full_path:path}")
async def spa_fallback(full_path: str):
    if full_path.startswith("api/"):
        return JSONResponse(status_code=404, content={"detail": "API rotasi bulunamadi."})
    index_file = GUI_DIST_DIR / "index.html"
    if not index_file.exists():
        return JSONResponse(
            status_code=503,
            content={"detail": "Arayuz henuz derlenmedi (gui/frontend/dist/index.html eksik)."},
        )
    if full_path:
        candidate = (GUI_DIST_DIR / full_path).resolve()
        if candidate.is_relative_to(GUI_DIST_DIR.resolve()) and candidate.is_file():
            return FileResponse(candidate)
    # index.html names the hashed bundle: never cache it, or a rebuilt GUI keeps showing the old one
    return FileResponse(index_file, headers={"Cache-Control": "no-cache"})
