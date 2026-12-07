#!/usr/bin/env python3
"""sinema-studyo 7/7 bulut motoru (bulut_motor.py): resmi bulut API'leri ile video, 3D GLB, ses ve baglanti testi.

  bulut_motor.py test  <provider> [--json]
  bulut_motor.py cekim <film> --motor <provider> [--shot <id>] [--sure 6] [--json]
  bulut_motor.py glb   <film> --nesne <ad> [--grup objects|characters|locations] [--gorsel <yol>] [--json]
  bulut_motor.py ses   <film> --metin "..." [--cikti vo_01] [--ses-id <id>] [--json]

Anahtarlar `~/.filmfactory/cloud_apis.json` veya ortam degiskenlerinden okunur; asla loglanmaz.
"""
import argparse
import base64
import datetime as dt
import inspect
import json
import logging
import math
import mimetypes
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _bulut_kullanim  # noqa: E402
import _ortak  # noqa: E402
import _prompt_zengin  # noqa: E402

logger = logging.getLogger(__name__)

CLOUD_APIS_PATH = Path.home() / ".filmfactory" / "cloud_apis.json"
_BASLANGIC_CLOUD_APIS_PATH = CLOUD_APIS_PATH
REPO_ROOT = Path(__file__).resolve().parents[3]
COLAB_NOTEBOOK = REPO_ROOT / "colab" / "seedvr2_4k_upscale.ipynb"

ENV_MAP = {
    "google_ai": "GEMINI_API_KEY",
    "minimax_h3": "MINIMAX_API_KEY",
    "meshy_3d": "MESHY_API_KEY",
    "elevenlabs": "ELEVENLABS_API_KEY",
    "fal_ai": "FAL_KEY",
    "higgsfield": "HIGGSFIELD_API_KEY",
    "colab_a100": "",
}
VIDEO_PROVIDERS = ("google_ai", "minimax_h3", "fal_ai", "higgsfield")
ALL_PROVIDERS = tuple(ENV_MAP.keys())
GRUP_KLASOR = {"objects": "nesne", "characters": "karakter", "locations": "mekan"}
TAKE_LOG_BASLIK = ["shot", "take", "katman", "seed", "karar", "not", "izlendi", "kapi"]
_bekle = time.sleep


def _bulut_deposu_oku():
    yol = (Path.home() / ".filmfactory" / "cloud_apis.json") if CLOUD_APIS_PATH == _BASLANGIC_CLOUD_APIS_PATH else CLOUD_APIS_PATH
    if not yol.is_file():
        return {}
    try:
        veri = json.loads(yol.read_text(encoding="utf-8"))
        return veri if isinstance(veri, dict) else {}
    except (OSError, ValueError):
        return {}


def _kullanim_kaydet(**kwargs):
    """Defter yazim hatasi bulut isini asla bozmaz; yalniz uyari loglar."""
    try:
        _bulut_kullanim.kaydet(**kwargs)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Bulut kullanim kaydi yazilamadi: %s", exc)


def anahtar_oku(provider):
    """Saglayicinin API anahtarini dosyadan veya env var'dan okur (asla loglamaz)."""
    if provider not in ENV_MAP:
        return ""
    depo = _bulut_deposu_oku()
    val = str(depo.get(provider) or "").strip()
    if val:
        return val
    env_ad = ENV_MAP[provider]
    return os.environ.get(env_ad, "").strip() if env_ad else ""


def _http_istek(url, method="GET", headers=None, body=None, timeout=30):
    """(status_code, body_bytes) doner; HTTPError'da status ve govdeyi dondurur."""
    veri = None
    hdr = dict(headers or {})
    if body is not None:
        if isinstance(body, (dict, list)):
            veri = json.dumps(body).encode("utf-8")
            hdr.setdefault("Content-Type", "application/json")
        elif isinstance(body, str):
            veri = body.encode("utf-8")
        else:
            veri = bytes(body)
    req = urllib.request.Request(url, data=veri, headers=hdr, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return int(getattr(resp, "status", 200)), resp.read()
    except urllib.error.HTTPError as exc:
        try:
            err_body = exc.read()
        except OSError:
            err_body = b""
        return int(exc.code), err_body


def _http_json(url, method="GET", headers=None, body=None, timeout=30):
    kod, raw = _http_istek(url, method=method, headers=headers, body=body, timeout=timeout)
    try:
        veri = json.loads(raw.decode("utf-8", errors="replace")) if raw else {}
    except ValueError:
        veri = {}
    return kod, veri


def test_baglanti(provider):
    """7 bulut saglayici icin gercek hafif HTTP/CLI baglanti dogrulamasi."""
    if provider not in ALL_PROVIDERS:
        return {"ok": False, "provider": provider, "message": f"Bilinmeyen bulut saglayici: {provider}"}

    if provider == "colab_a100":
        nb_var = COLAB_NOTEBOOK.is_file()
        cli_yol = shutil.which("colab") or shutil.which("google-colab-cli") or shutil.which("gcloud")
        if nb_var and cli_yol:
            return {"ok": True, "provider": provider,
                    "message": f"Colab A100 notebook hazir ve CLI bulundu ({Path(cli_yol).name})."}
        if nb_var:
            return {"ok": True, "provider": provider,
                    "message": "colab/seedvr2_4k_upscale.ipynb hazir (tarayicida Google Colab ile acilabilir; CLI opsiyonel)."}
        return {"ok": False, "provider": provider,
                "message": "colab/seedvr2_4k_upscale.ipynb bulunamadi."}

    key = anahtar_oku(provider)
    if not key:
        env_ad = ENV_MAP[provider]
        return {"ok": False, "provider": provider,
                "message": f"Kayitli API anahtari yok (~/.filmfactory/cloud_apis.json veya {env_ad})."}

    try:
        if provider == "google_ai":
            q = urllib.parse.urlencode({"key": key, "pageSize": 5})
            kod, _ = _http_json(f"https://generativelanguage.googleapis.com/v1beta/models?{q}", timeout=15)
            if 200 <= kod < 300:
                return {"ok": True, "provider": provider, "message": "Google AI Studio (Gemini / Veo 3) anahtari dogrulandi."}
            return {"ok": False, "provider": provider, "message": f"Google AI anahtari reddedildi (HTTP {kod})."}

        if provider == "elevenlabs":
            kod, _ = _http_json("https://api.elevenlabs.io/v1/user", headers={"xi-api-key": key}, timeout=15)
            if 200 <= kod < 300:
                return {"ok": True, "provider": provider, "message": "ElevenLabs API anahtari dogrulandi."}
            return {"ok": False, "provider": provider, "message": f"ElevenLabs anahtari reddedildi (HTTP {kod})."}

        if provider == "meshy_3d":
            kod, _ = _http_json("https://api.meshy.ai/openapi/v1/image-to-3d?pageSize=1",
                                headers={"Authorization": f"Bearer {key}"}, timeout=15)
            if 200 <= kod < 300:
                return {"ok": True, "provider": provider, "message": "Meshy 3D API anahtari dogrulandi."}
            return {"ok": False, "provider": provider, "message": f"Meshy 3D anahtari reddedildi (HTTP {kod})."}

        if provider == "minimax_h3":
            kod, _ = _http_json("https://api.minimax.io/v1/files/list?purpose=file",
                                headers={"Authorization": f"Bearer {key}"}, timeout=15)
            if 200 <= kod < 300:
                return {"ok": True, "provider": provider, "message": "MiniMax H3 API anahtari dogrulandi."}
            return {"ok": False, "provider": provider, "message": f"MiniMax H3 anahtari reddedildi (HTTP {kod})."}

        if provider == "fal_ai":
            kod, _ = _http_json("https://queue.fal.run/", headers={"Authorization": f"Key {key}"}, timeout=15)
            if 200 <= kod < 300:
                return {"ok": True, "provider": provider, "message": "fal.ai API anahtari dogrulandi."}
            return {"ok": False, "provider": provider, "message": f"fal.ai anahtari reddedildi (HTTP {kod})."}

        if provider == "higgsfield":
            kod, _ = _http_json(
                "https://platform.higgsfield.ai/v1/models",
                headers={"Authorization": f"Bearer {key}", "hf-api-key": key},
                timeout=15,
            )
            if 200 <= kod < 300:
                return {"ok": True, "provider": provider, "message": "Higgsfield API anahtari dogrulandi."}
            return {"ok": False, "provider": provider, "message": f"Higgsfield anahtari reddedildi (HTTP {kod})."}
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        return {"ok": False, "provider": provider, "message": f"Ag baglanti hatasi: {exc}"}

    return {"ok": False, "provider": provider, "message": "Test tamamlanamadi."}


def _gorsel_base64(yol):
    p = Path(yol)
    mime = mimetypes.guess_type(str(p))[0] or "image/png"
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    return mime, b64


def _plan_istemi(shot, cont, film=None):
    """Oncelik: prompt_override (yonetmen) > taze prompt_zengin metni > kayitlardan ham birlestirme.
    Tazelik cekim_kuyrugu.prompt_kur ile ayni denetimden gelir (_prompt_zengin.taze_kayit)."""
    override = str(shot.get("prompt_override") or "").strip()
    if override:
        return override
    zengin = _prompt_zengin.taze_kayit(film, shot, cont)
    zengin_metin = str((zengin or {}).get("metin") or "").strip()
    if zengin_metin:
        return zengin_metin
    parcalar = [
        ", ".join(x for x in (shot.get("size"), shot.get("angle"), shot.get("move")) if x),
        str(shot.get("action") or "").strip(),
        str(shot.get("start_state") or "").strip(),
        _ortak.sureklilik_tarifi((cont.get("locations") or {}).get(shot.get("location") or "")),
        _ortak.sureklilik_tarifi((cont.get("time_of_day") or {}).get(shot.get("time") or "")),
        str(cont.get("capture_lock") or "").strip(),
        str(cont.get("grade_lock") or "").strip(),
    ]
    metin = ". ".join(p.rstrip(".") for p in parcalar if p)
    return metin or str(shot.get("notes_tr") or shot.get("purpose") or shot.get("id") or "Cinematic film shot")


def _take_log_ekle(film, shot_id, take_stem, katman, not_=""):
    _ortak.take_log_yaz(film, {
        "zaman": dt.datetime.now().isoformat(timespec="seconds"),
        "shot": shot_id,
        "take": take_stem,
        "katman": katman,
        "seed": "0",
        "karar": "",
        "not": not_ or f"bulut:{katman}",
        "izlendi": "",
        "kapi": "OK",
    })


OMNI_MODEL = "gemini-omni-1.2-flash"      # Veo, Gemini API'de 22.10.2026'da kapandi; yerine Gemini Omni Flash (Interactions API)
OMNI_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
OMNI_EN_BOY = ("16:9", "9:16")              # baska oran (21:9 ...) desteklenmez: 16:9 uretilir, kurgu kirpar
OMNI_SURE_SN = (3, 15)
OMNI_ZAMAN_ASIMI_SN = 600                   # es zamanli uretim: klip hazir olana kadar tek istek acik kalir


def _omni_cek(key, prompt, aspect, sure_sn, kf_yol, poll_aralik, max_poll):
    """Google Gemini Omni Flash ile klip uretir. Anahtar baslikta gider (URL'de degil: hata mesajina ve loglara sizmaz).
    Keyframe varsa ilk kare olarak verilir. [fiyat, 29.11.2026] 720p ciktida saniyesi ~0,07 USD, yalniz ucretli katman."""
    sure = int(max(OMNI_SURE_SN[0], min(OMNI_SURE_SN[1], round(sure_sn))))
    metin = prompt
    girdi = [{"type": "text", "text": metin}]
    if kf_yol and Path(kf_yol).is_file():
        mime, b64 = _gorsel_base64(kf_yol)
        metin = f"Use the image as the first frame of the video and continue the action from it. {prompt}"
        girdi = [{"type": "image", "data": b64, "mime_type": mime}, {"type": "text", "text": metin}]
    govde = {
        "model": OMNI_MODEL, "input": girdi, "background": False, "store": False, "stream": False,
        "response_format": {"type": "video", "aspect_ratio": aspect if aspect in OMNI_EN_BOY else OMNI_EN_BOY[0],
                            "duration": f"{sure}s", "resolution": "720p"},
    }
    kod, yanit = _http_json(OMNI_URL, method="POST", headers={"x-goog-api-key": key}, body=govde, timeout=OMNI_ZAMAN_ASIMI_SN)
    hata = yanit.get("error") if isinstance(yanit, dict) else None
    if kod not in (200, 201) or hata:
        ayrinti = (hata.get("message") if isinstance(hata, dict) else hata) or ""
        ayrinti_temiz = _bulut_kullanim._gizli_temizle(str(ayrinti), gizliler=(key,)) if ayrinti else ""
        raise RuntimeError(f"Gemini Omni baslatilamadi (HTTP {kod}){': ' + ayrinti_temiz if ayrinti_temiz else ''}")
    for adim in yanit.get("steps") or []:
        if adim.get("type") != "model_output":
            continue
        for parca in adim.get("content") or []:
            if parca.get("type") != "video":
                continue
            if parca.get("data"):
                return base64.b64decode(parca["data"])
            if parca.get("uri"):
                dl_kod, mp4_bytes = _http_istek(parca["uri"], method="GET", headers={"x-goog-api-key": key}, timeout=180)
                if dl_kod != 200 or not mp4_bytes:
                    raise RuntimeError(f"Gemini Omni video indirilemedi (HTTP {dl_kod})")
                return mp4_bytes
    raise RuntimeError(f"Gemini Omni yanitinda video yok (durum: {yanit.get('status')})")


def _minimax_cek(key, prompt, sure_sn, kf_yol, poll_aralik, max_poll):
    hdr = {"Authorization": f"Bearer {key}"}
    govde = {"model": "MiniMax-Hailuo-02", "prompt": prompt, "duration": int(max(6, min(10, round(sure_sn))))}
    if kf_yol and Path(kf_yol).is_file():
        mime, b64 = _gorsel_base64(kf_yol)
        govde["first_frame_image"] = f"data:{mime};base64,{b64}"
    kod, yanit = _http_json("https://api.minimax.io/v1/video_generation", method="POST", headers=hdr, body=govde, timeout=60)
    task_id = yanit.get("task_id")
    if kod not in (200, 201, 202) or not task_id:
        raise RuntimeError(f"MiniMax H3 baslatilamadi (HTTP {kod})")
    file_id = None
    for _ in range(max_poll):
        kod, st = _http_json(f"https://api.minimax.io/v1/query/video_generation?task_id={task_id}", headers=hdr, timeout=30)
        if kod != 200:
            raise RuntimeError(f"MiniMax H3 durum sorgusu basarisiz (HTTP {kod})")
        durum = str(st.get("status") or "").lower()
        if durum in ("success", "succeeded", "completed"):
            file_id = st.get("file_id")
            break
        if durum in ("fail", "failed", "error"):
            raise RuntimeError(f"MiniMax H3 uretimi basarisiz: {st.get('error') or durum}")
        _bekle(poll_aralik)
    if not file_id:
        raise RuntimeError("MiniMax H3 file_id alinamadi")
    kod, fi = _http_json(f"https://api.minimax.io/v1/files/retrieve?file_id={file_id}", headers=hdr, timeout=30)
    dl_url = (fi.get("file") or {}).get("download_url") or fi.get("download_url")
    if kod != 200 or not dl_url:
        raise RuntimeError(f"MiniMax H3 indirme baglantisi alinamadi (HTTP {kod})")
    dl_kod, mp4_bytes = _http_istek(dl_url, timeout=120)
    if dl_kod != 200 or not mp4_bytes:
        raise RuntimeError(f"MiniMax H3 video indirilemedi (HTTP {dl_kod})")
    return mp4_bytes


_FFPROBE_NOTU = "ffprobe ölçülemedi; istenen süre kullanıldı"


def _mp4_sure_olc(mp4_bytes, timeout=5.0):
    """Indirilen MP4 baytlarindan ffprobe ile gercek sureyi (saniye) olcer; olculemezse None."""
    if not mp4_bytes:
        return None
    hb = Path("/opt/homebrew/bin/ffprobe")
    ffprobe_bin = str(hb) if hb.is_file() else shutil.which("ffprobe")
    if not ffprobe_bin:
        return None
    tmp_yol = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as f:
            tmp_yol = f.name
            f.write(mp4_bytes)
        proc = subprocess.run(
            [ffprobe_bin, "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", tmp_yol],
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            timeout=min(max(float(timeout), 0.2), 5.0),
            check=False,
        )
        if proc.returncode != 0:
            return None
        ham = (proc.stdout or "").strip()
        if not ham:
            return None
        val = float(ham)
        return round(val, 3) if math.isfinite(val) and 0.0 < val <= 10**6 else None
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    finally:
        if tmp_yol and os.path.exists(tmp_yol):
            try:
                os.unlink(tmp_yol)
            except OSError:
                pass


def _fal_sure_oku(res):
    """fal.ai yanitinda gercek video suresi varsa pozitif float doner, yoksa None (uydurma sure yok)."""
    if not isinstance(res, dict):
        return None
    for aday in ((res.get("video") or {}).get("duration") if isinstance(res.get("video"), dict) else None, res.get("duration")):
        if isinstance(aday, bool) or not isinstance(aday, (int, float)):
            continue
        if isinstance(aday, int):
            if 0 < aday <= 10**6:
                return round(float(aday), 3)
            continue
        if math.isfinite(aday) and 0.0 < aday <= 10**6:
            return round(float(aday), 3)
    return None


def _fal_cek(key, prompt, kf_yol, poll_aralik, max_poll, *, sure_cikti=None):
    hdr = {"Authorization": f"Key {key}"}
    govde = {"prompt": prompt}
    if kf_yol and Path(kf_yol).is_file():
        mime, b64 = _gorsel_base64(kf_yol)
        govde["image_url"] = f"data:{mime};base64,{b64}"
        endpoint = "https://queue.fal.run/fal-ai/minimax/hailuo-02/standard/image-to-video"
    else:
        endpoint = "https://queue.fal.run/fal-ai/minimax/hailuo-02/standard/text-to-video"
    kod, yanit = _http_json(endpoint, method="POST", headers=hdr, body=govde, timeout=60)
    status_url = yanit.get("status_url")
    response_url = yanit.get("response_url")
    if kod not in (200, 201, 202) or not status_url or not response_url:
        raise RuntimeError(f"fal.ai baslatilamadi (HTTP {kod})")
    tamam = False
    for _ in range(max_poll):
        kod, st = _http_json(status_url, headers=hdr, timeout=30)
        if kod != 200:
            raise RuntimeError(f"fal.ai durum sorgusu basarisiz (HTTP {kod})")
        durum = str(st.get("status") or "").upper()
        if durum == "COMPLETED":
            tamam = True
            break
        if durum in ("FAILED", "ERROR"):
            raise RuntimeError(f"fal.ai uretimi basarisiz: {st}")
        _bekle(poll_aralik)
    if not tamam:
        raise RuntimeError("fal.ai zaman asimina ugradi")
    kod, res = _http_json(response_url, headers=hdr, timeout=30)
    v_url = (res.get("video") or {}).get("url") or res.get("video_url")
    if kod != 200 or not v_url:
        raise RuntimeError(f"fal.ai video URL alinamadi (HTTP {kod})")
    dl_kod, mp4_bytes = _http_istek(v_url, timeout=120)
    if dl_kod != 200 or not mp4_bytes:
        raise RuntimeError(f"fal.ai video indirilemedi (HTTP {dl_kod})")
    if sure_cikti is not None:
        gercek_sure = _fal_sure_oku(res)
        if gercek_sure is not None:
            sure_cikti.append(gercek_sure)
    return mp4_bytes


def _higgsfield_cek(key, prompt, aspect, sure_sn, kf_yol, poll_aralik, max_poll):
    hdr = {"Authorization": f"Bearer {key}", "hf-api-key": key}
    govde = {"prompt": prompt, "aspect_ratio": aspect, "duration": int(max(4, min(10, round(sure_sn))))}
    if kf_yol and Path(kf_yol).is_file():
        mime, b64 = _gorsel_base64(kf_yol)
        govde["image_url"] = f"data:{mime};base64,{b64}"
    kod, yanit = _http_json("https://platform.higgsfield.ai/v1/video/generations", method="POST", headers=hdr, body=govde, timeout=60)
    job_id = yanit.get("id") or yanit.get("job_id")
    status_url = yanit.get("status_url") or (f"https://platform.higgsfield.ai/v1/video/generations/{job_id}" if job_id else "")
    if kod not in (200, 201, 202) or not status_url:
        raise RuntimeError(f"Higgsfield baslatilamadi (HTTP {kod})")
    v_url = None
    for _ in range(max_poll):
        kod, st = _http_json(status_url, headers=hdr, timeout=30)
        if kod != 200:
            raise RuntimeError(f"Higgsfield durum sorgusu basarisiz (HTTP {kod})")
        durum = str(st.get("status") or "").lower()
        if durum in ("completed", "succeeded", "done"):
            v_url = (st.get("video") or {}).get("url") or st.get("video_url")
            break
        if durum in ("failed", "error"):
            raise RuntimeError(f"Higgsfield uretimi basarisiz: {st}")
        _bekle(poll_aralik)
    if not v_url:
        raise RuntimeError("Higgsfield video URL alinamadi")
    dl_kod, mp4_bytes = _http_istek(v_url, timeout=120)
    if dl_kod != 200 or not mp4_bytes:
        raise RuntimeError(f"Higgsfield video indirilemedi (HTTP {dl_kod})")
    return mp4_bytes


def video_cek(film, shot_id, provider, sure_sn=6, poll_aralik=5, max_poll=60):
    """Tek plan icin bulut video ceker, 04_cekim/takes/ + take-log.csv'ye kaydeder."""
    if provider not in VIDEO_PROVIDERS:
        raise ValueError(f"Desteklenmeyen bulut video motoru: {provider}")
    key = anahtar_oku(provider)
    if not key:
        raise RuntimeError(f"{provider} icin API anahtari kayitli degil.")
    film = Path(film)
    sl = _ortak.json_oku(film / "03_previz" / "shotlist.json", {"shots": []}) or {"shots": []}
    cont = _ortak.json_oku(film / "continuity.json", {}) or {}
    shot = next((s for s in sl.get("shots") or [] if s.get("id") == shot_id), None)
    if not shot:
        raise ValueError(f"Plan bulunamadi: {shot_id}")
    prompt = _plan_istemi(shot, cont, film)
    aspect = str(sl.get("aspect") or "16:9")
    kf_rel = shot.get("keyframe")
    kf_yol = (film / kf_rel) if kf_rel else None

    if provider == "minimax_h3":
        engel = _ortak.h3_bolge_sorunu(sl)
        if engel:
            raise RuntimeError(f"BOLGE/LISANS KAPISI (minimax_h3): {engel}")

    efektif_sure = None
    if provider == "google_ai":
        model_ad = OMNI_MODEL
        efektif_sure = float(int(max(OMNI_SURE_SN[0], min(OMNI_SURE_SN[1], round(sure_sn)))))
        katman = "omni"
    elif provider == "minimax_h3":
        model_ad = "MiniMax-Hailuo-02"
        efektif_sure = float(int(max(6, min(10, round(sure_sn)))))
        katman = "minimax_h3"
    elif provider == "fal_ai":
        model_ad = "fal-ai/minimax/hailuo-02"
        katman = "fal_ai"
    else:
        model_ad = "higgsfield-video"
        efektif_sure = float(int(max(4, min(10, round(sure_sn)))))
        katman = "higgsfield"

    fal_sureler = []
    try:
        if provider == "google_ai":
            mp4_bytes = _omni_cek(key, prompt, aspect, sure_sn, kf_yol, poll_aralik, max_poll)
        elif provider == "minimax_h3":
            mp4_bytes = _minimax_cek(key, prompt, sure_sn, kf_yol, poll_aralik, max_poll)
        elif provider == "fal_ai":
            if "sure_cikti" in inspect.signature(_fal_cek).parameters:
                mp4_bytes = _fal_cek(key, prompt, kf_yol, poll_aralik, max_poll, sure_cikti=fal_sureler)
            else:
                mp4_bytes = _fal_cek(key, prompt, kf_yol, poll_aralik, max_poll)
            efektif_sure = fal_sureler[0] if fal_sureler else None
        else:
            mp4_bytes = _higgsfield_cek(key, prompt, aspect, sure_sn, kf_yol, poll_aralik, max_poll)
    except Exception as exc:
        _kullanim_kaydet(
            saglayici=provider,
            model=model_ad,
            is_turu="video",
            film=film.name,
            birim={"adet": 0},
            kaynak="tahmin",
            basarili=False,
            hata=exc,
            gizliler=(key,),
        )
        raise

    # Tamamlanan bulut isini yerel cikti/take-log yazimindan ONCE ve ondan bagimsiz kaydet.
    # Yanitta sure yoksa indirilen MP4'ten ffprobe ile olc; olculemezse istenen sure + tahmini_notu kullan.
    tahmini_notu = ""
    if efektif_sure is None:
        olculen = _mp4_sure_olc(mp4_bytes)
        if olculen is not None:
            efektif_sure = olculen
        elif (
            not isinstance(sure_sn, bool)
            and isinstance(sure_sn, (int, float))
            and (
                (isinstance(sure_sn, int) and 0 < sure_sn <= 10**6)
                or (isinstance(sure_sn, float) and math.isfinite(sure_sn) and 0.0 < sure_sn <= 10**6)
            )
        ):
            efektif_sure = round(float(sure_sn), 3)
            tahmini_notu = _FFPROBE_NOTU

    birim_basarili = {"adet": 1}
    if efektif_sure is not None:
        birim_basarili["saniye"] = efektif_sure
    _kullanim_kaydet(
        saglayici=provider,
        model=model_ad,
        is_turu="video",
        film=film.name,
        birim=birim_basarili,
        kaynak="tahmin",
        basarili=True,
        tahmini_notu=tahmini_notu,
        gizliler=(key,),
    )

    ts = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    take_stem = f"{shot_id}__{katman}__{ts}"
    out_mp4 = film / "04_cekim" / "takes" / f"{take_stem}.mp4"
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    out_mp4.write_bytes(mp4_bytes)
    _take_log_ekle(film, shot_id, take_stem, katman)
    return {
        "ok": True,
        "shot": shot_id,
        "provider": provider,
        "katman": katman,
        "take": take_stem,
        "rel_path": out_mp4.relative_to(film).as_posix(),
        "bytes": len(mp4_bytes),
    }


def glb_uret_meshy(film, ad, grup="objects", kaynak_gorsel=None, poll_aralik=5, max_poll=60):
    """Meshy 3D image-to-3d API ile GLB uretip continuity.json[grup][ad]['glb'] alanina baglar."""
    key = anahtar_oku("meshy_3d")
    if not key:
        raise RuntimeError("meshy_3d icin API anahtari kayitli degil.")
    if grup not in GRUP_KLASOR:
        raise ValueError(f"Gecersiz grup: {grup}")
    film = Path(film)
    cont_yol = film / "continuity.json"
    cont = _ortak.json_oku(cont_yol, {}) or {}
    kayit = (cont.get(grup) or {}).get(ad)
    if kaynak_gorsel:
        src = Path(kaynak_gorsel)
    elif isinstance(kayit, dict) and kayit.get("ref"):
        src = film / kayit["ref"]
    else:
        raise ValueError(f"{grup}.{ad} icin kaynak 2D gorsel bulunamadi.")
    if not src.is_file():
        raise ValueError(f"Kaynak gorsel yok: {src}")
    if not kaynak_gorsel:
        import _referans
        if _referans.pano_mi(src.name):   # kart/sayfa butun halde gitmez: yalniz ilk (onden) gorunum
            src = Path(_referans.tek_gorunum(src))

    mime, b64 = _gorsel_base64(src)
    hdr = {"Authorization": f"Bearer {key}"}
    try:
        kod, yanit = _http_json(
            "https://api.meshy.ai/openapi/v1/image-to-3d",
            method="POST", headers=hdr,
            body={"image_url": f"data:{mime};base64,{b64}", "enable_pbr": True},
            timeout=60,
        )
        task_id = yanit.get("result") or yanit.get("id")
        if kod not in (200, 201, 202) or not task_id:
            raise RuntimeError(f"Meshy 3D baslatilamadi (HTTP {kod})")

        glb_url = None
        for _ in range(max_poll):
            kod, st = _http_json(f"https://api.meshy.ai/openapi/v1/image-to-3d/{task_id}", headers=hdr, timeout=30)
            if kod != 200:
                raise RuntimeError(f"Meshy 3D durum sorgusu basarisiz (HTTP {kod})")
            durum = str(st.get("status") or "").upper()
            if durum == "SUCCEEDED":
                glb_url = (st.get("model_urls") or {}).get("glb")
                break
            if durum in ("FAILED", "EXPIRED"):
                raise RuntimeError(f"Meshy 3D basarisiz: {st}")
            _bekle(poll_aralik)
        if not glb_url:
            raise RuntimeError("Meshy 3D GLB URL alinamadi")

        dl_kod, glb_bytes = _http_istek(glb_url, timeout=120)
        if dl_kod != 200 or not glb_bytes:
            raise RuntimeError(f"Meshy 3D GLB indirilemedi (HTTP {dl_kod})")
    except Exception as exc:
        _kullanim_kaydet(
            saglayici="meshy_3d",
            model="meshy-image-to-3d",
            is_turu="gorsel",
            film=film.name,
            birim={"adet": 0},
            kaynak="tahmin",
            basarili=False,
            hata=exc,
            gizliler=(key,),
        )
        raise

    _kullanim_kaydet(
        saglayici="meshy_3d",
        model="meshy-image-to-3d",
        is_turu="gorsel",
        film=film.name,
        birim={"adet": 1},
        kaynak="tahmin",
        basarili=True,
        gizliler=(key,),
    )

    hedef = film / "01_bible" / "referans" / GRUP_KLASOR[grup] / f"{ad}.glb"
    hedef.parent.mkdir(parents=True, exist_ok=True)
    hedef.write_bytes(glb_bytes)
    grup_map = dict(cont.get(grup) or {})
    guncel_kayit = dict(kayit) if isinstance(kayit, dict) else {"description": str(kayit or "")}
    guncel_kayit["glb"] = hedef.relative_to(film).as_posix()
    guncel_kayit["kaynak_glb"] = "meshy"
    guncel_kayit.pop("glb_turetildigi", None)
    grup_map[ad] = guncel_kayit
    cont[grup] = grup_map
    _ortak.json_yaz(cont_yol, cont)
    return {"ok": True, "provider": "meshy_3d", "ad": ad, "grup": grup, "glb": guncel_kayit["glb"], "bytes": len(glb_bytes)}


def ses_uret_elevenlabs(film, metin, cikti_ad="vo_01", voice_id="21m00Tcm4TlvDq8ikWAM"):
    """ElevenLabs TTS API ile 06_ses/vo/<cikti_ad>.mp3 uretir."""
    key = anahtar_oku("elevenlabs")
    if not key:
        raise RuntimeError("elevenlabs icin API anahtari kayitli degil.")
    if not str(metin or "").strip():
        raise ValueError("Seslendirilecek metin bos olamaz.")
    film = Path(film)
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    try:
        kod, audio_bytes = _http_istek(
            url, method="POST",
            headers={"xi-api-key": key, "Accept": "audio/mpeg"},
            body={"text": metin.strip(), "model_id": "eleven_multilingual_v2"},
            timeout=60,
        )
        if kod != 200 or not audio_bytes:
            raise RuntimeError(f"ElevenLabs ses uretilemedi (HTTP {kod})")
    except Exception as exc:
        _kullanim_kaydet(
            saglayici="elevenlabs",
            model="eleven_multilingual_v2",
            is_turu="ses",
            film=film.name,
            birim={"adet": 0},
            kaynak="tahmin",
            basarili=False,
            hata=exc,
            gizliler=(key,),
        )
        raise
    _kullanim_kaydet(
        saglayici="elevenlabs",
        model="eleven_multilingual_v2",
        is_turu="ses",
        film=film.name,
        birim={"adet": 1},
        kaynak="tahmin",
        basarili=True,
        gizliler=(key,),
    )
    temiz_ad = Path(cikti_ad).stem or "vo_01"
    hedef = film / "06_ses" / "vo" / f"{temiz_ad}.mp3"
    hedef.parent.mkdir(parents=True, exist_ok=True)
    hedef.write_bytes(audio_bytes)
    return {"ok": True, "provider": "elevenlabs", "rel_path": hedef.relative_to(film).as_posix(), "bytes": len(audio_bytes)}


def _yazdir(veri, as_json):
    if as_json:
        print(json.dumps(veri, ensure_ascii=False))
    else:
        print(json.dumps(veri, ensure_ascii=False, indent=2))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="komut", required=True)

    p = alt.add_parser("test")
    p.add_argument("provider", choices=ALL_PROVIDERS)
    p.add_argument("--json", action="store_true")

    p = alt.add_parser("cekim")
    p.add_argument("film")
    p.add_argument("--motor", required=True, choices=VIDEO_PROVIDERS)
    p.add_argument("--shot", default=None)
    p.add_argument("--sure", type=float, default=6.0)
    p.add_argument("--json", action="store_true")

    p = alt.add_parser("glb")
    p.add_argument("film")
    p.add_argument("--nesne", required=True)
    p.add_argument("--grup", default="objects", choices=list(GRUP_KLASOR))
    p.add_argument("--gorsel", default=None)
    p.add_argument("--json", action="store_true")

    p = alt.add_parser("ses")
    p.add_argument("film")
    p.add_argument("--metin", required=True)
    p.add_argument("--cikti", default="vo_01")
    p.add_argument("--ses-id", dest="ses_id", default="21m00Tcm4TlvDq8ikWAM")
    p.add_argument("--json", action="store_true")

    a = ap.parse_args(argv)
    try:
        if a.komut == "test":
            res = test_baglanti(a.provider)
            _yazdir(res, a.json)
            sys.exit(0 if res["ok"] else 1)
        if a.komut == "cekim":
            film = _ortak.film_yolu(a.film)
            sl = _ortak.json_oku(film / "03_previz" / "shotlist.json", {"shots": []}) or {"shots": []}
            hedefler = [a.shot] if a.shot else [s["id"] for s in sl.get("shots") or [] if s.get("id")]
            if not hedefler:
                _ortak.hata("Cekilecek plan bulunamadi.", 2)
            sonuclar = []
            hatalar = []
            for sid in hedefler:
                try:
                    sonuclar.append(video_cek(film, sid, a.motor, sure_sn=a.sure))
                except (urllib.error.URLError, TimeoutError, OSError, RuntimeError, ValueError) as exc:
                    hatalar.append({"shot": sid, "error": str(exc)})
            if len(hedefler) == 1 and hatalar:
                _ortak.hata(hatalar[0]["error"], 1)
            _yazdir({"ok": not hatalar, "provider": a.motor, "sonuclar": sonuclar, "hatalar": hatalar}, a.json)
            if hatalar:
                sys.exit(1)
            return
        if a.komut == "glb":
            film = _ortak.film_yolu(a.film)
            res = glb_uret_meshy(film, a.nesne, grup=a.grup, kaynak_gorsel=a.gorsel)
            _yazdir(res, a.json)
            return
        if a.komut == "ses":
            film = _ortak.film_yolu(a.film)
            res = ses_uret_elevenlabs(film, a.metin, cikti_ad=a.cikti, voice_id=a.ses_id)
            _yazdir(res, a.json)
            return
    except (ValueError, RuntimeError) as exc:
        _ortak.hata(str(exc), 1)


if __name__ == "__main__":
    main()
