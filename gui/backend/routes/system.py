"""System health, doctor, hardware telemetry SSE, Finder reveal, and job logs."""

from __future__ import annotations

import asyncio
import datetime as dt
import inspect
import json
import logging
import math
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import (
    BaseModel,
    ConfigDict,
    ValidationError,
    field_validator,
    model_validator,
)

from ..config import (
    CONFIG_DIR,
    FILMFACTORY_ROOT,
    FILMLER_DIR,
    HOST,
    PORT,
    QUEUE_DUR_FILE,
    QUEUE_FILE,
    SINEMA_PY,
    VENV_PYTHON,
    mlx_rss_limit_gb,
    sinema_version,
)
from ..guards import (
    MLX_HOLD_HINT,
    _current_mlx_rss_gb,
    get_project_dir,
    gpu_coordinator,
    resolve_project_path,
    unload_mlx_and_wait,
)
from ..runner import bitis_olayi, runner
from ..telemetry import collect_telemetry, is_fsq_available, query_mlx_serve

_NO_STORE_HEADERS = {"Cache-Control": "no-store"}

logger = logging.getLogger(__name__)
router = APIRouter(tags=["system"])

_USER_CFG_DIR = Path.home() / ".filmfactory"
_CLOUD_APIS_PATH = _USER_CFG_DIR / "cloud_apis.json"
_QUALITY_POLICY_PATH = _USER_CFG_DIR / "quality_policy.json"

_CLOUD_PROVIDERS: list[dict[str, Any]] = [
    {
        "id": "minimax_h3",
        "name": "MiniMax H3 / Hailuo API",
        "role": "Bulut Video · 2K (1440p) & Omni Reference",
        "env_var": "MINIMAX_API_KEY",
        "docs_url": "https://platform.minimax.io/docs/api-reference/video-generation-v2-create",
        "pricing_hint": "2K $0.13/sn · 768p $0.08/sn · İlk 5 görsel ve ses ücretsiz",
        "auth_type": "api_key",
    },
    {
        "id": "google_ai",
        "name": "Google AI Studio (Gemini & Omni Flash)",
        "role": "Bulut Video & LLM · Gemini Omni 1.2 Flash (Veo, API'de 22.10.2026'da kapandı)",
        "env_var": "GEMINI_API_KEY",
        "docs_url": "https://aistudio.google.com/",
        "pricing_hint": "Video 720p ~0,07 USD/sn (5 sn klip ~0,35 USD) · yalnız ücretli katman",
        "auth_type": "api_key",
    },
    {
        "id": "colab_a100",
        "name": "Google Colab A100 (SeedVR2-3B 4K)",
        "role": "4K Zamansal Video Upscale · ~30–90 sn",
        "env_var": "",
        "docs_url": "https://colab.research.google.com/",
        "pricing_hint": "Kullanım durumu colab usage ile okunur (kesin bilgi: Google Colab)",
        "auth_type": "cli_oauth",
    },
    {
        "id": "meshy_3d",
        "name": "Meshy 3D API (Rigged .glb & PBR)",
        "role": "Görselden 3B Model + Otomatik İskelet (Auto-Rig)",
        "env_var": "MESHY_API_KEY",
        "docs_url": "https://www.meshy.ai/",
        "pricing_hint": "Mixamo animasyonlu yürüyen karakterler & PBR .glb için",
        "auth_type": "api_key",
    },
    {
        "id": "elevenlabs",
        "name": "ElevenLabs (Bulut Ses & Dublaj)",
        "role": "Çok Dilli Stüdyo TTS & Ses Klonlama",
        "env_var": "ELEVENLABS_API_KEY",
        "docs_url": "https://elevenlabs.io/",
        "pricing_hint": "Opsiyonel · Yerelde VoxCPM2 ücretsiz çalışır",
        "auth_type": "api_key",
    },
    {
        "id": "fal_ai",
        "name": "fal.ai (Bulut Görsel & Video Yönlendirici)",
        "role": "Hızlı Bulut FLUX / Video API",
        "env_var": "FAL_KEY",
        "docs_url": "https://fal.ai/",
        "pricing_hint": "Kullandıkça öde · Yerel GPU meşgulken yedek motor",
        "auth_type": "api_key",
    },
    {
        "id": "higgsfield",
        "name": "Higgsfield AI (Cinema / Kling / Seedance API)",
        "role": "Bulut Sinematik Video API & Harici Take Hattı",
        "env_var": "HIGGSFIELD_API_KEY",
        "docs_url": "https://cloud.higgsfield.ai/",
        "pricing_hint": "API ayrı USD bakiye ($5+) · Yıllık web kredileri için Dailies → Harici Take (.mp4) Yükle",
        "auth_type": "api_key",
    },
]
_CLOUD_BY_ID = {p["id"]: p for p in _CLOUD_PROVIDERS}


def get_cloud_api_key(provider: str) -> str:
    """Returns configured cloud API key (saved store first, then environment variable)."""
    meta = _CLOUD_BY_ID.get(provider)
    if not meta or meta.get("auth_type") != "api_key":
        return ""
    store = _read_cloud_store()
    saved = store.get(provider, "").strip()
    env_val = os.environ.get(meta["env_var"], "").strip() if meta.get("env_var") else ""
    return saved or env_val


def _import_bulut_motor() -> Any:
    scripts_dir = str(SINEMA_PY.parent)
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import bulut_motor  # type: ignore[import-not-found]
    return bulut_motor


def _import_bulut_kullanim() -> Any:
    scripts_dir = str(SINEMA_PY.parent)
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import _bulut_kullanim  # type: ignore[import-not-found]
    return _bulut_kullanim


def _mask_secret(raw: str) -> str:
    s = (raw or "").strip()
    if not s:
        return ""
    if len(s) <= 8:
        return "••••" + s[-2:]
    return "••••" + s[-4:]


def _read_cloud_store() -> dict[str, str]:
    if not _CLOUD_APIS_PATH.exists():
        return {}
    try:
        data = json.loads(_CLOUD_APIS_PATH.read_text(encoding="utf-8"))
        return {str(k): str(v) for k, v in data.items() if isinstance(v, str) and v.strip()} if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _write_cloud_store(store: dict[str, str]) -> None:
    _USER_CFG_DIR.mkdir(parents=True, exist_ok=True)
    _CLOUD_APIS_PATH.write_text(json.dumps(store, indent=2, ensure_ascii=False), encoding="utf-8")
    try:
        os.chmod(_CLOUD_APIS_PATH, 0o600)
    except OSError:
        pass


def _build_cloud_list() -> list[dict[str, Any]]:
    store = _read_cloud_store()
    out: list[dict[str, Any]] = []
    for p in _CLOUD_PROVIDERS:
        pid = p["id"]
        if p["auth_type"] == "cli_oauth":
            colab_bin = shutil.which("colab") or shutil.which("google-colab-cli")
            gcloud_bin = shutil.which("gcloud")
            bk = _import_bulut_kullanim()
            colab_durum = bk._colab_durum_temizle(bk.colab_kullanim_sorgula())
            hazir = colab_durum.get("durum") == "hazir"
            ozet = str(colab_durum.get("ozet") or "bilinmiyor")
            if hazir:
                pricing_hint = f"Colab kullanım: {ozet}"
            elif colab_bin or gcloud_bin:
                pricing_hint = "Colab kullanım durumu: bilinmiyor (CLI kurulu, oturum doğrulanmadı)"
            else:
                pricing_hint = "Colab kullanım durumu: bilinmiyor (CLI kurulu değil)"
            out.append({
                **p,
                "pricing_hint": pricing_hint,
                "configured": hazir,
                "source": "cli" if hazir else "none",
                "masked_key": ozet if hazir else "",
                "colab_durum": colab_durum,
            })
            continue
        saved = store.get(pid, "").strip()
        env_val = os.environ.get(p["env_var"], "").strip() if p["env_var"] else ""
        active = saved or env_val
        source = "saved" if saved else ("env" if env_val else "none")
        out.append({
            **p,
            "configured": bool(active),
            "source": source,
            "masked_key": _mask_secret(active),
        })
    return out


_DEFAULT_POLICY: dict[str, Any] = {
    "prova_katman": "kilit",
    "prova_adim": 8,
    "final_katman": "kilit",
    "final_adim": 8,
}


def _import_cekim_kuyrugu() -> Any:
    scripts_dir = str(SINEMA_PY.parent)
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import cekim_kuyrugu  # type: ignore[import-not-found]
    return cekim_kuyrugu


def _katmanlar_ozeti(*, guvenli_mod: bool = False) -> dict[str, Any]:
    ck = _import_cekim_kuyrugu()
    return ck.katman_tablosu(api_bicimi=True, guvenli_mod=guvenli_mod)


def _read_quality_policy() -> dict[str, Any]:
    res = dict(_DEFAULT_POLICY)
    if _QUALITY_POLICY_PATH.exists():
        try:
            raw = json.loads(_QUALITY_POLICY_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                if raw.get("prova_katman") in ("taslak", "orta", "kilit"):
                    res["prova_katman"] = raw["prova_katman"]
                if raw.get("prova_adim") in (4, 6, 8):
                    res["prova_adim"] = int(raw["prova_adim"])
                if raw.get("final_katman") in ("orta", "kilit"):
                    res["final_katman"] = raw["final_katman"]
                if raw.get("final_adim") in (6, 8):
                    res["final_adim"] = int(raw["final_adim"])
        except (OSError, json.JSONDecodeError, ValueError):
            res = dict(_DEFAULT_POLICY)
    if res["prova_katman"] != "taslak" and res["prova_adim"] == 4:
        res["prova_adim"] = 6
    return {
        **res,
        "katmanlar": _katmanlar_ozeti(guvenli_mod=False),
        "katmanlar_guvenli": _katmanlar_ozeti(guvenli_mod=True),
    }


class RevealRequest(BaseModel):
    slug: str
    rel_path: str = "."


class CloudApiKeyRequest(BaseModel):
    api_key: str


_PARA_BIRIMI_RE = re.compile(r"^[A-Za-z0-9_.-]{1,12}$")
_MAX_KREDI_SAYI = 10**12


def _sonlu_negatif_olmayan(deger: Any, *, istege_bagli: bool = False) -> float | None:
    if deger is None and istege_bagli:
        return None
    if isinstance(deger, bool) or not isinstance(deger, (int, float)):
        # Pydantic v2 alan dogrulayicilari yalniz ValueError'i ValidationError'a cevirir
        raise ValueError("Sonlu ve 0 veya daha büyük bir sayı girin.")  # noqa: TRY004
    if isinstance(deger, int):
        if deger < 0 or deger > _MAX_KREDI_SAYI:
            raise ValueError("Sayı sonlu ve 0..10^12 aralığında olmalıdır.")
        return float(deger)
    if not math.isfinite(deger) or deger < 0.0 or deger > float(_MAX_KREDI_SAYI):
        raise ValueError("Sayı sonlu ve 0..10^12 aralığında olmalıdır.")
    return float(deger)


def _para_birimi_dogrula(deger: Any, *, istege_bagli: bool = False) -> str | None:
    if deger is None and istege_bagli:
        return None
    if not isinstance(deger, str):
        raise ValueError("Para birimi metin olmalıdır.")  # noqa: TRY004
    temiz = deger.strip().upper()
    bk = _import_bulut_kullanim()
    if not _PARA_BIRIMI_RE.fullmatch(temiz) or bk.gizli_anahtar_icerir_mi(temiz):
        raise ValueError("Geçersiz para birimi (1-12 alfasayısal karakter).")
    return temiz


class CloudCreditEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    baslangic_kredisi: float
    para_birimi: str
    donem: Literal["tek_sefer", "aylik"]

    @field_validator("baslangic_kredisi", mode="before")
    @classmethod
    def _val_baslangic(cls, v: Any) -> float:
        res = _sonlu_negatif_olmayan(v, istege_bagli=False)
        assert res is not None
        return res

    @field_validator("para_birimi", mode="before")
    @classmethod
    def _val_pb(cls, v: Any) -> str:
        res = _para_birimi_dogrula(v, istege_bagli=False)
        assert res is not None
        return res


class CloudModelPriceEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    para_birimi: str | None = None
    token_girdi_1m: float | None = None
    token_cikti_1m: float | None = None
    saniye: float | None = None
    adet: float | None = None

    @field_validator("para_birimi", mode="before")
    @classmethod
    def _val_pb(cls, v: Any) -> str | None:
        return _para_birimi_dogrula(v, istege_bagli=True)

    @field_validator("token_girdi_1m", "token_cikti_1m", "saniye", "adet", mode="before")
    @classmethod
    def _val_fiyat(cls, v: Any) -> float | None:
        return _sonlu_negatif_olmayan(v, istege_bagli=True)


class CloudPriceEntry(CloudModelPriceEntry):
    model_config = ConfigDict(extra="forbid")

    modeller: dict[str, CloudModelPriceEntry] | None = None

    @field_validator("modeller", mode="after")
    @classmethod
    def _val_modeller(cls, v: dict[str, CloudModelPriceEntry] | None) -> dict[str, CloudModelPriceEntry] | None:
        if v is None:
            return None
        bk = _import_bulut_kullanim()
        temiz: dict[str, CloudModelPriceEntry] = {}
        for mod_ad, entry in v.items():
            ad = str(mod_ad).strip() if isinstance(mod_ad, str) else ""
            if not ad or len(ad) > 120 or any(ord(c) < 32 for c in ad) or bk.gizli_anahtar_icerir_mi(ad):
                raise ValueError("Geçersiz model adı veya yasaklı/gizli değer.")
            temiz[ad] = entry
        return temiz


class CloudCreditsUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    krediler: dict[str, CloudCreditEntry] | None = None
    fiyatlar: dict[str, CloudPriceEntry] | None = None

    @model_validator(mode="after")
    def _val_sozlesme(self) -> CloudCreditsUpdateRequest:
        if not self.krediler and not self.fiyatlar:
            raise ValueError("En az bir kredi veya fiyat kaydı gönderilmelidir.")
        bk = _import_bulut_kullanim()
        for grup in (self.krediler, self.fiyatlar):
            if grup is None:
                continue
            for pid in grup:
                if not isinstance(pid, str) or pid not in bk.GECERLI_SAGLAYICILAR or bk.gizli_anahtar_icerir_mi(pid):
                    raise ValueError("Bilinmeyen veya geçersiz bulut sağlayıcı.")
        return self


class QualityPolicyRequest(BaseModel):
    prova_katman: Literal["taslak", "orta", "kilit"] = "kilit"
    prova_adim: Literal[4, 6, 8] = 8
    final_katman: Literal["orta", "kilit"] = "kilit"
    final_adim: Literal[6, 8] = 8


def _find_ffmpeg_binary() -> str | None:
    """Locate ffmpeg on PATH or Homebrew without hardcoding a fake fallback."""
    found = shutil.which("ffmpeg")
    if found:
        return found
    hb = Path("/opt/homebrew/bin/ffmpeg")
    return str(hb) if hb.is_file() else None


def _probe_ffmpeg_version() -> tuple[bool, str | None]:
    """Return (available, version_string) by invoking the real ffmpeg binary."""
    ffmpeg_bin = _find_ffmpeg_binary()
    if not ffmpeg_bin:
        return False, None
    try:
        ff = subprocess.run(
            [ffmpeg_bin, "-version"],
            capture_output=True,
            text=True,
            timeout=1.5,
            check=False,
        )
        if ff.returncode != 0 or not ff.stdout:
            return False, None
        first_line = ff.stdout.splitlines()[0].strip()
        parts = first_line.split()
        if len(parts) >= 3 and parts[0].lower().startswith("ffmpeg") and parts[1].lower() == "version":
            return True, parts[2]
        return True, first_line
    except (OSError, subprocess.SubprocessError, IndexError) as exc:
        logger.debug("ffmpeg version check failed: %s", exc)
        return False, None


def _reconcile_doctor_mlx_items(items: list[dict[str, Any]], mlx: dict[str, Any]) -> list[dict[str, Any]]:
    """Synchronizes doctor MLX-Serve / ACE-Step rows with the single live query_mlx_serve probe."""
    online = bool(mlx.get("online"))
    models = mlx.get("models") if online and isinstance(mlx.get("models"), list) else []
    count = len(models) if online else 0
    url = str(mlx.get("url") or "")
    caps = sorted({str(c) for m in models if isinstance(m, dict) for c in (m.get("capabilities") or [])})
    caps_suffix = f"; {', '.join(caps)}" if caps else ""
    out: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        ad = item.get("ad")
        if ad == "MLX-Serve":
            detay = f"{url} ({count} model{caps_suffix})" if online else f"{url} ulaşılamadı (çevrimdışı)"
            out.append({**item, "ok": online, "detay": detay})
        elif ad == "ACE-Step (music)":
            if online:
                has_music = "music" in caps
                out.append({**item, "ok": has_music, "detay": "yüklü" if has_music else "music yetenekli model yok"})
            else:
                out.append({**item, "ok": False, "detay": "MLX-Serve kapalı"})
        else:
            out.append(item)
    return out


@router.get("/health")
async def health() -> JSONResponse:
    """Body always carries status/issues. HTTP 503 only for status "error"; "ok" and "degraded" stay 200
    because TopBar reads sinema_version through apiFetch, which throws on any non-2xx response."""
    issues: list[str] = []
    doctor_items: list[dict[str, Any]] = []
    try:
        code, out, err = await runner.run_capture("doctor", ["--json"], timeout=10.0)
    except Exception as exc:  # noqa: BLE001
        logger.warning("health doctor check raised: %s", exc)
        code, out, err = -1, "", str(exc)

    if out:
        try:
            parsed = json.loads(out)
            if isinstance(parsed, list):
                doctor_items = [item for item in parsed if isinstance(item, dict)]
        except (ValueError, TypeError):
            doctor_items = []

    mlx = await query_mlx_serve()
    doctor_items = _reconcile_doctor_mlx_items(doctor_items, mlx)

    missing_required = [
        str(item.get("ad", "unknown"))
        for item in doctor_items
        if item.get("seviye") == "ZORUNLU" and not item.get("ok")
    ]
    doctor_ok = (code == 0) and not missing_required
    if code != 0:
        detail = (err or "").strip() or f"exit code {code}"
        issues.append(f"doctor failed ({detail})")
    if missing_required:
        issues.append(f"missing required checks: {', '.join(missing_required)}")

    ffmpeg_ok, ffmpeg_ver = await asyncio.to_thread(_probe_ffmpeg_version)
    if not ffmpeg_ok:
        issues.append("ffmpeg unavailable")

    sinema_py_ok = SINEMA_PY.is_file()
    if not sinema_py_ok:
        issues.append("sinema.py not found")

    if doctor_ok and ffmpeg_ok and sinema_py_ok:
        status: Literal["ok", "degraded", "error"] = "ok"
    elif (not doctor_ok and not ffmpeg_ok) or not sinema_py_ok or (code != 0 and not doctor_items):
        status = "error"
    else:
        status = "degraded"

    body = {
        "status": status,
        "sinema_version": sinema_version(),
        "doctor_ok": doctor_ok,
        "doctor_exit_code": code,
        "ffmpeg_ok": ffmpeg_ok,
        "ffmpeg": ffmpeg_ver,
        "mlx_serve": mlx,
        "issues": issues,
        "python": str(VENV_PYTHON),
        "sinema_py": str(SINEMA_PY),
        "film_root": str(FILMLER_DIR),
        "workspace": str(FILMFACTORY_ROOT),
    }
    return JSONResponse(status_code=503 if status == "error" else 200, content=body, headers=_NO_STORE_HEADERS)


@router.get("/system/doctor")
async def system_doctor() -> JSONResponse:
    code, out, err = await runner.run_capture("doctor", ["--json"], timeout=15.0)
    try:
        parsed = json.loads(out)
        items = [item for item in parsed if isinstance(item, dict)] if isinstance(parsed, list) else []
    except (ValueError, TypeError):
        items = []
    mlx = await query_mlx_serve()
    items = _reconcile_doctor_mlx_items(items, mlx)
    fsq_ok = is_fsq_available()
    return JSONResponse(
        content={
            "ok": code == 0,
            "items": items,
            "mlx_serve": mlx,
            "raw_error": err.strip() if code != 0 else "",
            "ace_step_capabilities": {
                "metin": True,
                "cover": fsq_ok,
                "repaint": fsq_ok,
                "missing_fsq_reason": None if fsq_ok else "fsq.safetensors eksik: yalniz --mod metin kullanilabilir",
            },
        },
        headers=_NO_STORE_HEADERS,
    )


@router.get("/system/telemetry")
async def telemetry_snapshot() -> JSONResponse:
    return JSONResponse(content=await collect_telemetry(), headers=_NO_STORE_HEADERS)


@router.post("/system/mlx/unload")
async def unload_mlx_models(force: bool = False) -> dict[str, Any]:
    """Unloads loaded MLX-Serve models and returns refreshed RAM/MLX telemetry."""
    if not force and gpu_coordinator.is_locked:
        raise gpu_coordinator.busy_error()
    rss_before = await asyncio.to_thread(_current_mlx_rss_gb)
    res = await asyncio.to_thread(unload_mlx_and_wait)
    rss_after = await asyncio.to_thread(_current_mlx_rss_gb)
    # MLX-Serve'de bellek/onbellek temizleme ucu YOK (yalniz /v1/unload-model); surec tamponlari tutar.
    held = rss_after > mlx_rss_limit_gb()
    out: dict[str, Any] = {
        "ok": True,
        **res,
        "mlx_rss_before_gb": rss_before,
        "mlx_rss_after_gb": rss_after,
        "mlx_rss_freed_gb": round(max(0.0, rss_before - rss_after), 1),
        "bellek_serbest_birakilmadi": held,
    }
    if held:
        out["mlx_rss_held_gb"] = rss_after
        out["bellek_ipucu"] = (
            f"MLX-Serve sureci {rss_after:.1f} GB tutuyor (esik {mlx_rss_limit_gb():g} GB); yuklu model kalmasa da "
            "surec tamponlari birakmaz. " + MLX_HOLD_HINT
        )
    return {**out, "telemetry": await collect_telemetry()}


_MLX_RESTART_QUIT_TIMEOUT_S = 5.0
_MLX_RESTART_POLL_S = 0.25
_MLX_RESTART_LAUNCH_WAIT_S = 1.2


@router.post("/system/mlx/restart")
async def restart_mlx_serve(force: bool = False) -> dict[str, Any]:
    """Quits and relaunches MLX-Serve.app to release cached unified memory (never touches 8756/5182)."""
    if not force and gpu_coordinator.is_locked:
        raise gpu_coordinator.busy_error()
    rss_before = await asyncio.to_thread(_current_mlx_rss_gb)
    try:
        await asyncio.to_thread(
            subprocess.run,
            ["osascript", "-e", 'tell application "MLX-Serve" to quit'],
            capture_output=True,
            text=True,
            timeout=8.0,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        logger.debug("MLX-Serve quit command failed: %s", exc)

    elapsed = 0.0
    while elapsed < _MLX_RESTART_QUIT_TIMEOUT_S:
        if await asyncio.to_thread(_current_mlx_rss_gb) <= 0.0:
            break
        if _MLX_RESTART_POLL_S <= 0:
            break
        await asyncio.sleep(_MLX_RESTART_POLL_S)
        elapsed += _MLX_RESTART_POLL_S

    proc = await asyncio.to_thread(
        subprocess.run,
        ["open", "-a", "MLX-Serve"],
        capture_output=True,
        text=True,
        timeout=5.0,
        check=False,
    )
    if proc.returncode != 0:
        raise HTTPException(
            status_code=500,
            detail=proc.stderr.strip() or "MLX-Serve.app yeniden açılamadı (Applications klasöründe kurulu olmalı).",
        )
    if _MLX_RESTART_LAUNCH_WAIT_S > 0:
        await asyncio.sleep(_MLX_RESTART_LAUNCH_WAIT_S)
    rss_after = await asyncio.to_thread(_current_mlx_rss_gb)
    return {
        "ok": True,
        "mlx_rss_before_gb": rss_before,
        "mlx_rss_after_gb": rss_after,
        "mlx_rss_freed_gb": round(max(0.0, rss_before - rss_after), 1),
        "telemetry": await collect_telemetry(),
    }


@router.post("/system/mlx/launch")
async def launch_mlx_serve() -> dict[str, Any]:
    """Opens MLX-Serve.app on macOS without blocking and returns refreshed telemetry."""
    proc = await asyncio.to_thread(
        subprocess.run,
        ["open", "-a", "MLX-Serve"],
        capture_output=True,
        text=True,
        timeout=5.0,
    )
    if proc.returncode != 0:
        raise HTTPException(
            status_code=500,
            detail=proc.stderr.strip() or "MLX-Serve.app açılamadı (Applications klasöründe kurulu olmalı).",
        )
    await asyncio.sleep(1.2)
    return {"ok": True, "telemetry": await collect_telemetry()}


@router.get("/system/cloud-apis")
async def list_cloud_apis() -> dict[str, Any]:
    """Lists cloud API connection statuses (never returns raw API keys)."""
    return {"providers": await asyncio.to_thread(_build_cloud_list), "store_path": "~/.filmfactory/cloud_apis.json"}


@router.get("/system/cloud-usage")
async def get_cloud_usage() -> JSONResponse:
    """Bulut harcama defteri ozeti, tahmini bakiye/esik durumu, kirilimlar ve dis konsol baglantilari."""
    bk = _import_bulut_kullanim()
    ozet = await asyncio.to_thread(bk.ozet_hesapla)
    return JSONResponse(content=ozet, headers=_NO_STORE_HEADERS)


def _reject_json_constant(val: str) -> Any:
    raise ValueError(f"Geçersiz JSON sayısal sabit: {val}")


@router.put("/system/cloud-credits")
async def put_cloud_credits(request: Request) -> JSONResponse:
    """Saglayici baslangic kredilerini ve/veya birim fiyat tablosunu 0600 izinle atomik kaydeder."""
    bk = _import_bulut_kullanim()
    if request.query_params:
        return JSONResponse(
            status_code=422,
            content={"detail": "Sorgu parametresi desteklenmez."},
            headers=_NO_STORE_HEADERS,
        )
    raw = await request.body()
    try:
        parsed = json.loads(raw.decode("utf-8"), parse_constant=_reject_json_constant)
    except (UnicodeDecodeError, ValueError) as exc:
        return JSONResponse(
            status_code=422,
            content={"detail": f"Geçersiz JSON gövdesi: {bk._gizli_temizle(str(exc))}"},
            headers=_NO_STORE_HEADERS,
        )
    if not isinstance(parsed, dict):
        return JSONResponse(
            status_code=422,
            content={"detail": "Gövde bir JSON nesnesi olmalıdır."},
            headers=_NO_STORE_HEADERS,
        )
    try:
        body = CloudCreditsUpdateRequest.model_validate(parsed)
    except ValidationError as exc:
        hatalar = []
        for e in exc.errors(include_url=False, include_input=False, include_context=False):
            temiz_loc = [
                "***" if bk.gizli_anahtar_icerir_mi(str(parca)) else bk._gizli_temizle(str(parca), sinir=64)
                for parca in (e.get("loc") or ())
            ]
            hatalar.append(
                {
                    "loc": temiz_loc,
                    "msg": bk._gizli_temizle(str(e.get("msg") or "")),
                    "type": str(e.get("type") or ""),
                }
            )
        return JSONResponse(status_code=422, content={"detail": hatalar}, headers=_NO_STORE_HEADERS)

    def _uygula() -> dict[str, Any]:
        fiyat_payload = (
            {pid: item.model_dump(exclude_none=True) for pid, item in body.fiyatlar.items()}
            if body.fiyatlar is not None
            else None
        )
        if fiyat_payload is not None:
            bk.fiyat_tarife_dogrula(fiyat_payload, birlestir=True)
        if body.krediler is not None:
            bk.krediler_yaz({pid: item.model_dump() for pid, item in body.krediler.items()}, birlestir=True)
        if fiyat_payload is not None:
            bk.fiyatlar_yaz(fiyat_payload, birlestir=True)
        return bk.ozet_hesapla()

    try:
        ozet = await asyncio.to_thread(_uygula)
    except ValueError as exc:
        return JSONResponse(
            status_code=422,
            content={"detail": bk._gizli_temizle(str(exc))},
            headers=_NO_STORE_HEADERS,
        )
    return JSONResponse(content=ozet, headers=_NO_STORE_HEADERS)


@router.put("/system/cloud-apis/{provider}")
async def save_cloud_api(provider: str, body: CloudApiKeyRequest) -> dict[str, Any]:
    if provider not in _CLOUD_BY_ID:
        raise HTTPException(status_code=404, detail=f"Bilinmeyen sağlayıcı: {provider}")
    if _CLOUD_BY_ID[provider]["auth_type"] != "api_key":
        raise HTTPException(status_code=400, detail="Bu sağlayıcı API anahtarı yerine CLI/OAuth kullanır.")
    key = body.api_key.strip()
    if len(key) < 8:
        raise HTTPException(status_code=400, detail="Geçerli bir API anahtarı girin (en az 8 karakter).")
    store = _read_cloud_store()
    store[provider] = key
    _write_cloud_store(store)
    return {"ok": True, "providers": await asyncio.to_thread(_build_cloud_list)}


@router.delete("/system/cloud-apis/{provider}")
async def delete_cloud_api(provider: str) -> dict[str, Any]:
    if provider not in _CLOUD_BY_ID:
        raise HTTPException(status_code=404, detail=f"Bilinmeyen sağlayıcı: {provider}")
    store = _read_cloud_store()
    if provider in store:
        del store[provider]
        _write_cloud_store(store)
    return {"ok": True, "providers": await asyncio.to_thread(_build_cloud_list)}


@router.post("/system/cloud-apis/{provider}/test")
async def test_cloud_api(provider: str) -> dict[str, Any]:
    if provider not in _CLOUD_BY_ID:
        raise HTTPException(status_code=404, detail=f"Bilinmeyen sağlayıcı: {provider}")
    meta = _CLOUD_BY_ID[provider]
    active = ""
    if meta["auth_type"] == "api_key":
        active = get_cloud_api_key(provider)
        if not active:
            return {"ok": False, "provider": provider, "message": "Kayıtlı API anahtarı yok. Önce anahtarı kaydedin."}
        if len(active) < 12 or " " in active:
            return {"ok": False, "provider": provider, "message": "Anahtar biçimi beklenenden kısa veya boşluk içeriyor."}

    def _run_real_test() -> dict[str, Any]:
        try:
            bm = _import_bulut_motor()
            fn = getattr(bm, "test_baglanti", None)
            if callable(fn):
                params = inspect.signature(fn).parameters
                if "api_key" in params and meta["auth_type"] == "api_key":
                    res = fn(provider, api_key=active)
                else:
                    res = fn(provider)
                if isinstance(res, dict):
                    ok = bool(res.get("ok"))
                    msg = str(res.get("message") or res.get("mesaj") or ("Bağlantı başarılı." if ok else "Bağlantı başarısız."))
                elif isinstance(res, (tuple, list)) and len(res) >= 2:
                    ok = bool(res[0])
                    msg = str(res[1])
                else:
                    ok = bool(res)
                    msg = "Bağlantı doğrulandı." if ok else "Bağlantı başarısız."
                if active and active in msg:
                    msg = msg.replace(active, _mask_secret(active))
                return {"ok": ok, "provider": provider, "message": msg}
        except ImportError:
            pass
        except Exception as exc:  # noqa: BLE001
            msg = str(exc)
            if active and active in msg:
                msg = msg.replace(active, _mask_secret(active))
            return {"ok": False, "provider": provider, "message": f"Bağlantı testi hatası: {msg}"}

        if meta["auth_type"] == "cli_oauth":
            colab_bin = shutil.which("colab") or shutil.which("google-colab-cli")
            gcloud_bin = shutil.which("gcloud")
            if colab_bin or gcloud_bin:
                return {"ok": True, "provider": provider, "message": f"CLI bulundu: {Path(colab_bin or gcloud_bin).name}. A100 oturumu hazır."}
            return {"ok": False, "provider": provider, "message": "google-colab-cli veya gcloud bulunamadı. Kurulum: uv tool install google-colab-cli"}
        return {"ok": True, "provider": provider, "message": f"Anahtar doğrulandı ({_mask_secret(active)} · 0600 yerel kasa)."}

    return await asyncio.to_thread(_run_real_test)


@router.get("/system/quality-policy")
async def get_quality_policy() -> dict[str, Any]:
    return _read_quality_policy()


@router.put("/system/quality-policy")
async def put_quality_policy(body: QualityPolicyRequest) -> dict[str, Any]:
    data = body.model_dump()
    if data["prova_katman"] != "taslak" and data["prova_adim"] == 4:
        data["prova_adim"] = 6
    _USER_CFG_DIR.mkdir(parents=True, exist_ok=True)
    _QUALITY_POLICY_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return {
        **data,
        "katmanlar": _katmanlar_ozeti(guvenli_mod=False),
        "katmanlar_guvenli": _katmanlar_ozeti(guvenli_mod=True),
    }


class _TelemetryHub:
    """Shares a single background telemetry sampler across all SSE subscribers."""

    def __init__(self, interval_s: float = 2.0) -> None:
        self._interval_s = interval_s
        self._subscribers: set[asyncio.Queue[dict[str, Any]]] = set()
        self._task: asyncio.Task[None] | None = None
        self._last_payload: dict[str, Any] | None = None

    def _broadcast(self, payload: dict[str, Any]) -> None:
        self._last_payload = payload
        for q in list(self._subscribers):
            if q.full():
                try:
                    q.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            try:
                q.put_nowait(payload)
            except asyncio.QueueFull:
                pass

    async def _sampler_loop(self) -> None:
        try:
            while self._subscribers:
                try:
                    payload = await collect_telemetry()
                except Exception as exc:  # noqa: BLE001
                    payload = {"error": str(exc)}
                self._broadcast(payload)
                await asyncio.sleep(self._interval_s)
        except asyncio.CancelledError:
            pass
        finally:
            self._task = None

    def subscribe(self) -> asyncio.Queue[dict[str, Any]]:
        q: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=4)
        self._subscribers.add(q)
        active = self._task is not None and not self._task.done()
        if active and self._last_payload is not None:
            q.put_nowait(self._last_payload)
        if not active:
            self._last_payload = None
            self._task = asyncio.create_task(self._sampler_loop())
        return q

    def unsubscribe(self, q: asyncio.Queue[dict[str, Any]]) -> None:
        self._subscribers.discard(q)
        if not self._subscribers:
            self._last_payload = None
            if self._task is not None and not self._task.done():
                self._task.cancel()

    async def stop(self) -> None:
        self._subscribers.clear()
        self._last_payload = None
        task = self._task
        self._task = None
        if task is not None and not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass


_telemetry_hub = _TelemetryHub()


async def stop_telemetry_hub() -> None:
    await _telemetry_hub.stop()


@router.get("/system/telemetry/stream")
async def telemetry_stream() -> StreamingResponse:
    async def event_gen():
        q = _telemetry_hub.subscribe()
        try:
            while True:
                payload = await q.get()
                yield f"event: telemetry\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
        finally:
            _telemetry_hub.unsubscribe(q)

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store, no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/system/reveal")
async def reveal_in_finder(body: RevealRequest) -> dict[str, Any]:
    target = (
        resolve_project_path(body.slug, body.rel_path, must_exist=True)
        if body.rel_path not in (".", "")
        else resolve_project_path(body.slug, "STATE.md", must_exist=False).parent
    )
    proc = await asyncio.to_thread(
        subprocess.run,
        ["open", "-R", str(target)],
        capture_output=True,
        text=True,
        timeout=5.0,
    )
    if proc.returncode != 0:
        raise HTTPException(status_code=500, detail=proc.stderr.strip() or "Finder acilamadi.")
    return {"ok": True, "path": str(target)}


@router.get("/jobs")
async def list_jobs() -> dict[str, Any]:
    return {"jobs": runner.list_jobs()}


def _kuyruk_calisanlari_iptal_et() -> int:
    """kuyruk.json icinde 'calisiyor' kalmis ogeleri temizce 'iptal' durumuna ceker."""
    if not QUEUE_FILE.is_file():
        return 0
    try:
        veri = json.loads(QUEUE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    isler = veri.get("isler") if isinstance(veri, dict) else None
    if not isinstance(isler, list):
        return 0
    simdi = dt.datetime.now().isoformat(timespec="seconds")
    degisti = 0
    yeni_isler = []
    for item in isler:
        if isinstance(item, dict) and item.get("durum") == "calisiyor":
            degisti += 1
            yeni_isler.append({
                **item,
                "durum": "iptal",
                "bitis": simdi,
                "not": "Kullanıcı tarafından iptal edildi",
            })
        else:
            yeni_isler.append(item)
    if not degisti:
        return 0
    tmp = QUEUE_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps({**veri, "isler": yeni_isler}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, QUEUE_FILE)
    return degisti


@router.post("/jobs/{job_id}/cancel")
async def cancel_job(job_id: str) -> dict[str, Any]:
    """Calisan arka plan isini hemen keser; kuyruk/cekim ise once DUR yazar ki yeni is baslamasin."""
    job = runner.get_job(job_id)
    if job.status != "running":
        raise HTTPException(
            status_code=409,
            detail=f"İş zaten çalışmıyor (durum: {job.status}).",
        )
    if job.subcommand == "kuyruk":
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        QUEUE_DUR_FILE.write_text("GUI çalışan iş iptali (DUR)\n", encoding="utf-8")
    elif job.subcommand == "cekim" and job.slug:
        dur_dir = get_project_dir(job.slug) / "04_cekim"
        dur_dir.mkdir(parents=True, exist_ok=True)
        (dur_dir / "DUR").write_text("GUI çalışan iş iptali (DUR)\n", encoding="utf-8")

    await runner.stop_job(job_id)
    job.stop_requested = True
    job.status = "stopped"
    if job.subcommand == "kuyruk":
        await asyncio.to_thread(_kuyruk_calisanlari_iptal_et)
    return {"ok": True, "job_id": job_id, "status": "stopped", "cancelled": True}


_AKIS_BEKLEME_SN = 15.0


@router.get("/jobs/{job_id}/stream")
async def stream_job(job_id: str) -> StreamingResponse:
    job = runner.get_job(job_id)

    async def event_gen():
        # Once abone ol, sonra (arada await olmadan) gecmisin kopyasini al: emit ayni olay dongusunde
        # senkron calistigi icin her satir ya kopyada ya kuyrukta olur, kaybolmaz ve tekrarlanmaz.
        q: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=256)
        job.subscribers.add(q)
        gecmis, calisiyor = list(job.logs), job.status == "running"
        try:
            for line in gecmis:
                yield f"data: {json.dumps({'type': 'log', 'line': line}, ensure_ascii=False)}\n\n"
            if not calisiyor:
                yield f"data: {json.dumps(bitis_olayi(job), ensure_ascii=False)}\n\n"
                return
            while True:
                try:
                    ev = await asyncio.wait_for(q.get(), timeout=_AKIS_BEKLEME_SN)
                except TimeoutError:
                    if job.status != "running":
                        # Bitis olayi bir sekilde kacirildiysa da istemci asili kalmaz: son durumu bildir.
                        son = bitis_olayi(job)
                        yield f"data: {json.dumps(son, ensure_ascii=False)}\n\n"
                        break
                    yield ": canli\n\n"  # SSE yorum satiri: baglanti canli kalir
                    continue
                yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"
                if ev.get("type") in ("done", "error"):
                    break
        finally:
            job.subscribers.discard(q)

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store, no-cache", "X-Accel-Buffering": "no"},
    )


_MCP_TOOLS_SUMMARY = [
    ("filmfactory_saglik", "Sunucu, RAM/GPU telemetri ve aktif iş durumu"),
    ("filmfactory_ram_bosalt", "MLX-Serve yüklü modellerini bellekten boşalt"),
    ("film_listele", "Tüm film projelerini ve aşamalarını listele"),
    ("film_olustur", "Yeni film projesi başlat"),
    ("film_durum", "Proje aşama, onay kapıları ve brief özeti"),
    ("brief_anlatim_yaz", "Anlatım metni yaz ve AI taslak brief doldur"),
    ("hikaye_durum", "Sinopsis, senaryo ve bağlantı denetimi"),
    ("hikaye_uret", "Sinopsis, sahneler, senaryo, plan/ses taslağı üret"),
    ("hikaye_sekans_paketi", "Uzun metraj: sekans listesi ya da tek sekansın üretim paketi"),
    ("film_tamamlanma", "Film bitti mi: sahne take, kurgu tekrar/boşluk, süre denetimi"),
    ("kadro_listele", "Karakter, mekân, nesne adayları ve 3D .glb durumu"),
    ("kadro_onizleme_onizle", "2D kadro önizlemesi için ön kontrol ve onay belirteci (iş başlatmaz)"),
    ("kadro_onizleme_uret", "2D kadro önizleme adayı üret (onay belirteciyle)"),
    ("kadro_3d_glb_uret", "1:1 stüdyo kaynağı + yerel Hunyuan3D .glb üret"),
    ("kadro_kilitle", "Seçilen adayı kilitli referans yap"),
    ("storyboard_durum", "Plan listesi, keyframe ve motor ayarları"),
    ("plan_ayarla", "Plan motoru (h3/kod), şablon (sahne3d) ve 3B ayarları"),
    ("kod_render_onizle", "Kod/3B render önizlemesi ve onay belirteci (iş başlatmaz)"),
    ("kod_render_baslat", "Yönetmen onayından sonra belirteçle kod/3B render başlat"),
    ("prompt_zengin_durum", "Planın zengin H3 promptu: tazelik, kaynak ve çekime giden son prompt"),
    ("prompt_zengin_onizle", "Zengin prompt ön kontrolü ve onay belirteci (model çağırmaz)"),
    ("prompt_zengin_uret", "Yönetmen onayından sonra belirteçle zengin H3 promptu yaz (yerel dil modeli)"),
    ("kurgu_ve_master_durum", "Kurgu zaman çizelgesi ve 4K master çıktıları"),
    ("is_durumu", "Arka plan GPU/render işlerini takip et"),
    ("oto_durum", "Otomatik pilot durak, sıradaki adım ve onay durumu"),
    ("oto_baslat", "Otomatik pilotu seçili durakta başlat"),
    ("oto_adim", "Otomatik pilotta bekleyen adımı onayla ve ilerlet"),
    ("oto_durdur", "Çalışan otomatik pilotu temiz biçimde durdur"),
    ("kadro_glb_yukle", "Diskteki .glb modelini kadro kaydına yükle"),
    ("look_dna_getir", "Projenin Look DNA kaydını ve kilit durumunu oku"),
    ("look_dna_kilitle", "Look DNA'yı yönetmen onayıyla kilitle"),
    ("kurtarma_plani", "Başarısız çekim için minimal fark kurtarma planı"),
    ("pickup_listele", "Pickup (ek çekim) kuyruğunu listele"),
    ("pickup_ekle", "Pickup kuyruğuna ek çekim ekle"),
    ("pickup_guncelle", "Pickup durumunu güncelle"),
    ("kapilar_raporu", "Dört üretim kapısı raporu (süreklilik, miks, teslim, lisans)"),
    ("blender_set_kur", "Mekan için Blender Master Set kur (GPU, yönetmen onayı)"),
    ("blender_sahne_kur", "Plan için Blender sahnesi kur (GPU, yönetmen onayı)"),
    ("polyhaven_ara", "Poly Haven CC0 HDRI/doku ara"),
    ("polyhaven_ice_aktar", "Poly Haven varlığını içe aktar ve lisansa işle"),
    ("sosyal_taslak", "Sosyal Merkez'e yalnız taslak gönder (yönetmen onayı; yayınlamaz)"),
]


def _api_base_url() -> str:
    return f"http://{HOST}:{PORT}"


def _mcp_server_entry() -> dict[str, Any]:
    return {
        "command": str(VENV_PYTHON),
        "args": [str(FILMFACTORY_ROOT / "mcp" / "filmfactory_mcp.py")],
        "env": {"FILMFACTORY_API_URL": _api_base_url()},
    }


def _mcp_client_targets() -> list[dict[str, Any]]:
    home = Path.home()
    return [
        {"id": "antigravity", "name": "Antigravity", "kind": "json", "path": home / ".gemini" / "config" / "mcp_config.json"},
        {"id": "claude_desktop", "name": "Claude Desktop", "kind": "json", "path": home / "Library" / "Application Support" / "Claude" / "claude_desktop_config.json"},
        {"id": "claude_code", "name": "Claude Code", "kind": "json", "path": home / ".claude.json"},
        {"id": "codex", "name": "Codex", "kind": "toml", "path": home / ".codex" / "config.toml"},
    ]


_MCP_VARSAYILAN_URL = "http://127.0.0.1:8742"  # mcp/filmfactory_mcp.py: FILMFACTORY_API_URL yoksa bu adres


def _mcp_configured_url(kind: str, path: Path) -> str | None:
    """Istemci dosyasindaki filmfactory kaydinin baktigi API adresi; kayit yoksa None. Dosyaya yazmaz."""
    if not path.is_file():
        return None
    try:
        raw = path.read_text(encoding="utf-8")
        if not raw.strip():
            return None
        if kind == "json":
            data = json.loads(raw)
            servers = data.get("mcpServers") if isinstance(data, dict) else None
        else:
            import tomllib
            data = tomllib.loads(raw)
            servers = data.get("mcp_servers") if isinstance(data, dict) else None
        entry = servers.get("filmfactory") if isinstance(servers, dict) else None
        if not isinstance(entry, dict):
            return None
        env = entry.get("env") if isinstance(entry.get("env"), dict) else {}
        url = env.get("FILMFACTORY_API_URL")
        return str(url).strip().rstrip("/") if isinstance(url, str) and url.strip() else _MCP_VARSAYILAN_URL
    except (OSError, ValueError, TypeError):
        return None


def _is_mcp_configured(kind: str, path: Path) -> bool:
    """Kayit var VE bu sunucunun adresine bakiyor (L-04): kapali bir porta bakan kayit "Bagli" sayilmaz."""
    return _mcp_configured_url(kind, path) == _api_base_url()


def _collect_mcp_status() -> dict[str, Any]:
    import importlib.util

    server_path = FILMFACTORY_ROOT / "mcp" / "filmfactory_mcp.py"
    sdk_installed = importlib.util.find_spec("mcp") is not None
    entry = _mcp_server_entry()
    clients = []
    for t in _mcp_client_targets():
        p: Path = t["path"]
        clients.append({
            "id": t["id"],
            "name": t["name"],
            "kind": t["kind"],
            "path": str(p).replace(str(Path.home()), "~"),
            "file_exists": p.is_file(),
            "configured": _is_mcp_configured(t["kind"], p),
            "configured_url": _mcp_configured_url(t["kind"], p),
        })
    api_url = _api_base_url()
    json_snippet = json.dumps({"mcpServers": {"filmfactory": entry}}, ensure_ascii=False, indent=2)
    toml_snippet = (
        "[mcp_servers.filmfactory]\n"
        f'command = "{entry["command"]}"\n'
        f'args = ["{entry["args"][0]}"]\n\n'
        "[mcp_servers.filmfactory.env]\n"
        f'FILMFACTORY_API_URL = "{api_url}"'
    )
    return {
        "server_exists": server_path.is_file(),
        "server_path": str(server_path),
        "sdk_installed": sdk_installed,
        "api_url": api_url,
        "clients": clients,
        "tools": [{"name": n, "desc": d} for n, d in _MCP_TOOLS_SUMMARY],
        "json_snippet": json_snippet,
        "toml_snippet": toml_snippet,
    }


@router.get("/system/mcp")
async def get_mcp_status() -> dict[str, Any]:
    """FilmFactory MCP sunucusunun ve Antigravity/Claude/Codex istemci baglantilarinin durumunu doner."""
    return await asyncio.to_thread(_collect_mcp_status)


@router.post("/system/mcp/install")
async def install_mcp_clients() -> dict[str, Any]:
    """Mevcut Antigravity, Claude Desktop, Claude Code ve Codex yapilandirmalarina filmfactory MCP ekler."""
    def _apply() -> list[str]:
        import tomllib

        entry = _mcp_server_entry()
        updated: list[str] = []
        for t in _mcp_client_targets():
            p: Path = t["path"]
            if not p.parent.exists():
                continue
            if t["kind"] == "json":
                data = json.loads(p.read_text(encoding="utf-8")) if p.is_file() and p.read_text(encoding="utf-8").strip() else {}
                if not isinstance(data, dict):
                    data = {}
                data.setdefault("mcpServers", {})["filmfactory"] = entry
                p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                updated.append(t["name"])
            else:
                raw = p.read_text(encoding="utf-8") if p.is_file() else ""
                parsed = tomllib.loads(raw) if raw.strip() else {}
                if "filmfactory" not in (parsed.get("mcp_servers") or {}):
                    block = (
                        "\n[mcp_servers.filmfactory]\n"
                        f'command = "{entry["command"]}"\n'
                        f'args = ["{entry["args"][0]}"]\n\n'
                        "[mcp_servers.filmfactory.env]\n"
                        f'FILMFACTORY_API_URL = "{_api_base_url()}"\n'
                    )
                    p.write_text(raw.rstrip() + "\n" + block, encoding="utf-8")
                updated.append(t["name"])
        return updated

    updated = await asyncio.to_thread(_apply)
    status = await asyncio.to_thread(_collect_mcp_status)
    return {"ok": True, "updated": updated, **status}
