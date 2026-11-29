"""FilmFactory MCP Server (stdio) — Claude, Codex ve Antigravity için ortak stüdyo köprüsü.

Tüm iş mantığı mevcut FilmFactory GUI FastAPI sunucusu (`http://127.0.0.1:8742/api/...`) ve
`sinema.py` tek hattı üzerinden çalışır; böylece herhangi bir AI ajanından verilen komutlar
doğrudan tarayıcıdaki FilmFactory arayüzüyle canlı senkronize olur.
"""

from __future__ import annotations

import os
from typing import Any, Literal

import httpx
try:
    from mcp.server.mcpserver import MCPServer as _MCPServer
except ImportError:  # mcp 1.x uyumlulugu
    from mcp.server.fastmcp import FastMCP as _MCPServer

API_BASE = os.environ.get("FILMFACTORY_API_URL", "http://127.0.0.1:8742").rstrip("/")
DEFAULT_TIMEOUT = float(os.environ.get("FILMFACTORY_MCP_TIMEOUT", "180"))

mcp = _MCPServer(
    "filmfactory",
    instructions=(
        "FilmFactory Studio kontrol aracı. Tüm çağrılar yerel FilmFactory GUI sunucusu "
        f"({API_BASE}) ve sinema.py tek hattı üzerinden yürür. GPU yoğun çekim veya 4K master "
        "başlatmadan önce mutlaka yönetmenden onay alın ve `filmfactory_saglik` ile RAM durumunu kontrol edin."
    ),
)


def _api(
    method: str,
    path: str,
    *,
    json_body: dict[str, Any] | None = None,
    params: dict[str, Any] | None = None,
    timeout: float = DEFAULT_TIMEOUT,
) -> dict[str, Any]:
    """FilmFactory FastAPI sunucusuna güvenli HTTP çağrısı yapar."""
    url = f"{API_BASE}{path}"
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.request(method, url, json=json_body, params=params)
    except httpx.ConnectError as exc:
        raise RuntimeError(
            f"FilmFactory GUI sunucusuna bağlanılamadı ({API_BASE}). "
            "Önce sunucuyu başlatın: "
            "vendor/videoturko/.venv/bin/python -m uvicorn gui.backend.app:app --host 127.0.0.1 --port 8742"
        ) from exc
    except httpx.TimeoutException as exc:
        raise RuntimeError(f"FilmFactory API zaman aşımına uğradı ({method} {path}).") from exc

    if resp.status_code >= 400:
        detail = ""
        try:
            payload = resp.json()
            if isinstance(payload, dict):
                detail = str(payload.get("detail") or payload)
            else:
                detail = str(payload)
        except ValueError:
            detail = resp.text[:400]
        raise RuntimeError(f"FilmFactory API hatası ({resp.status_code} {path}): {detail}")

    try:
        data = resp.json()
    except ValueError:
        return {"ok": True, "text": resp.text}
    return data if isinstance(data, dict) else {"ok": True, "data": data}


@mcp.tool()
def filmfactory_saglik() -> dict[str, Any]:
    """FilmFactory sunucusunun sağlık, RAM/GPU telemetri ve aktif iş durumunu döndürür."""
    health = _api("GET", "/api/health", timeout=15.0)
    telemetry = _api("GET", "/api/system/telemetry", timeout=15.0)
    jobs = _api("GET", "/api/jobs", timeout=15.0)
    return {
        "api_base": API_BASE,
        "health": health,
        "telemetry": telemetry,
        "active_jobs": [j for j in jobs.get("jobs", []) if j.get("status") == "running"],
        "recent_jobs_count": len(jobs.get("jobs", [])),
    }


@mcp.tool()
def filmfactory_ram_bosalt() -> dict[str, Any]:
    """48 GB Unified Memory güvenliği için MLX-Serve üzerindeki yüklü modelleri boşaltır."""
    return _api("POST", "/api/system/mlx/unload", timeout=30.0)


@mcp.tool()
def film_listele() -> dict[str, Any]:
    """FilmFactory içindeki tüm film projelerini, aşamalarını ve özet metriklerini listeler."""
    return _api("GET", "/api/projects", timeout=20.0)


def _slugify_tr(text: str) -> str:
    tr_map = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    s = (text or "").translate(tr_map).lower()
    out = []
    prev_dash = False
    for ch in s:
        if ch.isalnum():
            out.append(ch)
            prev_dash = False
        elif not prev_dash and out:
            out.append("-")
            prev_dash = True
    return "".join(out).strip("-") or "yeni-film"


@mcp.tool()
def film_olustur(
    ad: str,
    slug: str = "",
) -> dict[str, Any]:
    """Yeni bir film projesi başlatır (`sinema.py baslat` üzerinden)."""
    kisa = _slugify_tr(slug or ad)
    return _api("POST", "/api/projects", json_body={"slug": kisa, "title": ad.strip() or kisa}, timeout=30.0)


@mcp.tool()
def film_durum(slug: str) -> dict[str, Any]:
    """Verilen film projesinin (`slug`) mevcut aşama, onay kapıları ve brief özetini getirir."""
    state = _api("GET", f"/api/projects/{slug}/state", timeout=20.0)
    brief = _api("GET", f"/api/projects/{slug}/brief", timeout=20.0)
    return {"slug": slug, "state": state, "brief": brief}


@mcp.tool()
def brief_anlatim_yaz(
    slug: str,
    metin: str,
    taslak_doldur: bool = False,
) -> dict[str, Any]:
    """Filmin anlatım metnini (`00_brief/anlatim.md`) kaydeder; `taslak_doldur=True` ise AI ile brief alanlarını doldurur."""
    saved = _api("PUT", f"/api/projects/{slug}/brief/anlatim", json_body={"metin": metin}, timeout=20.0)
    if not taslak_doldur:
        return {"ok": True, "saved": saved}
    draft = _api(
        "POST",
        f"/api/projects/{slug}/brief/draft",
        json_body={"cumle": metin, "kaydet": True},
        timeout=180.0,
    )
    return {"ok": True, "saved": saved, "draft": draft}


@mcp.tool()
def hikaye_durum(slug: str) -> dict[str, Any]:
    """Filmin sinopsis, senaryo ve süreklilik bağlantı denetimi durumunu döndürür."""
    story = _api("GET", f"/api/projects/{slug}/story", timeout=20.0)
    baglanti = _api("GET", f"/api/projects/{slug}/story/baglanti", timeout=20.0)
    return {"slug": slug, "story": story, "baglanti": baglanti}


@mcp.tool()
def hikaye_uret(
    slug: str,
    adim: Literal["sinopsis", "senaryo", "plan-taslagi", "ses-taslagi"],
    yeniden: bool = False,
) -> dict[str, Any]:
    """Hikâye zincirinin seçili adımını (`sinopsis`, `senaryo`, `plan-taslagi`, `ses-taslagi`) üretir."""
    body: dict[str, Any] = {"yeniden": yeniden} if adim in ("sinopsis", "senaryo") else {}
    return _api("POST", f"/api/projects/{slug}/story/{adim}", json_body=body, timeout=240.0)


@mcp.tool()
def kadro_listele(slug: str) -> dict[str, Any]:
    """Filmin tüm karakter, mekân, nesne ve saat kayıtlarını, 2D adaylarını ve 3D `.glb` durumlarını döndürür."""
    return _api("GET", f"/api/projects/{slug}/cast", timeout=20.0)


@mcp.tool()
def kadro_onizleme_uret(
    slug: str,
    group: Literal["characters", "locations", "objects", "time_of_day"],
    ad: str,
    tr: str = "",
    en: str = "",
    aday: int = 2,
) -> dict[str, Any]:
    """Bir karakter, mekân, nesne veya saat için 2D önizleme adayları üretir."""
    return _api(
        "POST",
        f"/api/projects/{slug}/cast/{group}/{ad}/preview",
        json_body={"tr": tr, "en": en, "aday": max(1, min(4, aday))},
        timeout=300.0,
    )


@mcp.tool()
def kadro_3d_glb_uret(
    slug: str,
    group: Literal["objects", "characters", "locations"],
    ad: str,
    image_rel_path: str | None = None,
) -> dict[str, Any]:
    """Yerel Hunyuan3D-2.1-mlx ile 1:1 temiz stüdyo kaynağı + 3D `.glb` üretim işini başlatır (arka plan işi)."""
    payload: dict[str, Any] = {"name": ad, "group": group}
    if image_rel_path:
        payload["image_rel_path"] = image_rel_path
    return _api("POST", f"/api/projects/{slug}/cast/object-glb", json_body=payload, timeout=30.0)


@mcp.tool()
def kadro_kilitle(
    slug: str,
    group: Literal["characters", "locations", "objects", "time_of_day"],
    ad: str,
    dosya: str,
) -> dict[str, Any]:
    """Seçilen 2D aday dosyasını (`01_bible/referans/...`) o kaydın kilitli referansı yapar."""
    return _api(
        "POST",
        f"/api/projects/{slug}/cast/{group}/{ad}/lock",
        json_body={"dosya": dosya},
        timeout=60.0,
    )


@mcp.tool()
def storyboard_durum(slug: str) -> dict[str, Any]:
    """Filmin plan listesi, keyframe'leri, motor ayarları ve kapı durumlarını getirir."""
    return _api("GET", f"/api/projects/{slug}/storyboard", timeout=20.0)


@mcp.tool()
def plan_ayarla(
    slug: str,
    shot_id: str,
    engine: Literal["h3", "kod"] | None = None,
    kod_sablon: Literal["pafta", "sahne3d", "mimari", "veri", "tipografi", "hud", "harita", "diyagram"] | None = None,
    sahne3d: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Bir planın üretim motorunu (`h3` AI veya `kod`), kod şablonunu (`sahne3d` vb.) ve 3B sahne ayarlarını kaydeder."""
    payload: dict[str, Any] = {}
    if engine is not None:
        payload["engine"] = engine
    if kod_sablon is not None:
        payload["kod_sablon"] = kod_sablon
    if sahne3d is not None:
        payload["sahne3d"] = sahne3d
    if not payload:
        raise ValueError("En az bir alan (engine, kod_sablon veya sahne3d) verilmelidir.")
    return _api("PATCH", f"/api/projects/{slug}/shots/{shot_id}/meta", json_body=payload, timeout=20.0)


@mcp.tool()
def kod_render_baslat(
    slug: str,
    shot_id: str,
    sablon: Literal["sahne3d", "mimari", "veri", "tipografi", "hud", "harita", "diyagram"] = "sahne3d",
    seviye: Literal["1080p", "1440p", "4k"] = "1080p",
) -> dict[str, Any]:
    """Bir plan için deterministik kod/3B (`sahne3d` vb.) video render işini başlatır."""
    return _api(
        "POST",
        f"/api/projects/{slug}/kod/render",
        json_body={"shot_id": shot_id, "sablon": sablon, "seviye": seviye},
        timeout=30.0,
    )


@mcp.tool()
def kurgu_ve_master_durum(slug: str) -> dict[str, Any]:
    """Filmin kurgu zaman çizelgesi, seçili take'ler ve 4K master çıktı durumunu döndürür."""
    edit = _api("GET", f"/api/projects/{slug}/edit", timeout=20.0)
    master = _api("GET", f"/api/projects/{slug}/master", timeout=20.0)
    return {"slug": slug, "edit": edit, "master": master}


@mcp.tool()
def is_durumu(job_id: str | None = None) -> dict[str, Any]:
    """FilmFactory arka plan işlerini listeler; `job_id` verilirse yalnızca o işi döndürür."""
    res = _api("GET", "/api/jobs", timeout=15.0)
    jobs = res.get("jobs", [])
    if job_id:
        match = next((j for j in jobs if j.get("job_id") == job_id), None)
        return {"found": match is not None, "job": match}
    return {"total": len(jobs), "jobs": jobs[-15:]}


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
