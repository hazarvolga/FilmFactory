"""Kurulu modeller ve motorlar, pipeline'in rollerine eslenmis, kullanicinin mevcut secimiyle (hikaye.py ile ayni sinif: GUI ve ajanlar ayni kodu kullanir).

Salt okunur tarama (MLX-Serve /v1/models, Hugging Face onbellegi, `engines/*.json`) ve izinli anahtar yazici
(config.json, .bak yedegiyle). Hicbir sey indirilmez."""

from __future__ import annotations

import contextlib
import fcntl
import json
import os
import shutil
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import _bulut_kip
import _google_bulut
import _google_gorsel
import _google_medya
import _ortak
import _prompt_saglayici
import _voxcpm2

ENGINES_DIR = _ortak.ENGINES


class ModelHatasi(ValueError):
    """Gecersiz rol ya da kurulu olmayan secim."""

# role id -> (title, help, config key path)
ROLES: dict[str, tuple[str, str, tuple[str, ...]]] = {
    "metin": ("Metin ve çeviri", "Brief taslağı, plan kartı, çeviri ve öneriler için dil modeli.", ("niyet_modeli",)),
    "hikaye": ("Hikâye yazımı", "Sinopsis, senaryo, sahne ayrıntısı ve süreklilik önerisi için dil modeli.", ("hikaye_modeli",)),
    "prompt": ("Prompt zenginleştirme", "H3 çekim promptunu plan metninden bölümlü İngilizceye zenginleştiren yerel dil modeli.",
               ("prompt_modeli",)),
    "kod": ("Kod üretimi", "Code ile Üret serbest sahne modülü için yerel kod modeli.", ("kod_modeli",)),
    "gorsel": ("Görsel üretimi", "Karakter, mekân ve keyframe için metinden görsel.", ("modeller", "image")),
    "duzenleme": ("Görsel düzenleme", "Notla yeniden üretme ve bölgesel düzeltme.", ("gorsel", "edit")),
    "video": ("Video motoru", "Planlar için varsayılan çekim motoru.", ("video_motoru",)),
    "muzik": ("Müzik", "Film müziği üretimi.", ("modeller", "music")),
    "sfx": ("Ses efekti", "Ortam sesi ve efekt üretimi.", ("modeller", "sound")),
    "konusma": ("Konuşma (TTS)", "Seslendirme motoru.", ("tts", "varsayilan")),
    "transkripsiyon": ("Transkripsiyon", "Konuşmadan metin (altyazı, dublaj).", ("whisper_model",)),
}
CAP_ROLE = {"chat": "metin", "image": "gorsel", "music": "muzik", "sound": "sfx"}
EDIT_ENGINES = [
    {"id": "mlx-serve", "label": "MLX-Serve (hızlı, indirme yok)", "note": "FLUX.2 düzenleme uç noktası"},
    {"id": "mflux-qwen-edit", "label": "Qwen-Image-Edit-2511 (mflux)", "note": "~58 GB indirme gerekir; 48 GB bellekte denenmedi"},
]
TTS = [{"id": "kokoro", "label": "Kokoro (İngilizce, hızlı)"}, {"id": "chatterbox", "label": "Chatterbox (çok dilli, Türkçe)"}]
VOXCPM2 = {"id": "voxcpm2", "label": "VoxCPM2 (Türkçe ses tasarımı, yerel)", "note": "~5,3 GB RAM; H3 çekimiyle aynı anda çalışmaz"}
ENGINE_ID = {"videoturko-h3": "h3"}  # the profile name used in shotlist "engine" fields


def fetch_server_models() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    try:
        with urllib.request.urlopen(_ortak.mlx_url() + "/v1/models", timeout=5) as r:
            d = json.load(r)
        return d.get("data", []), d.get("machine", {})
    except (urllib.error.URLError, OSError, ValueError):
        return [], {}


def hf_cache_names() -> list[str]:
    root = Path(os.environ.get("HF_HUB_CACHE") or Path(os.environ.get("HF_HOME") or Path.home() / ".cache" / "huggingface") / "hub")
    if not root.is_dir():
        return []
    return sorted(p.name[len("models--"):].replace("--", "/", 1) for p in root.iterdir() if p.name.startswith("models--"))


def read_config() -> dict[str, Any]:
    path = config_path()
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def config_path() -> Path:
    return Path(os.environ.get("SINEMA_CONFIG") or (Path.home() / ".config" / "sinema-studyo" / "config.json")).expanduser()


def _get(cfg: dict[str, Any], key: tuple[str, ...], default: Any = None) -> Any:
    cur: Any = cfg
    for k in key:
        cur = cur.get(k) if isinstance(cur, dict) else None
    return default if cur is None else cur


def _engines(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for p in sorted(ENGINES_DIR.glob("*.json")) if ENGINES_DIR.is_dir() else []:
        try:
            e = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        name = e.get("name") or p.stem
        eid = ENGINE_ID.get(name, name)
        if e.get("type") == "bulut":  # ucretli bulut motoru: kurulum yok, anahtar gerekir
            var = _google_bulut.kurulu_mu()
            out.append({"id": eid, "label": str(e.get("description") or name)[:90], "verified": bool(e.get("verified")),
                        "installed": var, "bulut": True,
                        "note": "Ücretli bulut çağrısı." + ("" if var else f" {_google_bulut.KURULUM_ISARETI}")})
            continue
        if eid == "h3":
            kok = _ortak.ff_root()
            vt = cfg.get("videoturko") or (str(kok / "vendor" / "videoturko") if kok else "")
            ready = bool(vt) and Path(vt).expanduser().is_dir()
        else:
            path = (cfg.get("motorlar") or {}).get(eid)
            ready = bool(path) and Path(str(path)).expanduser().exists()
        out.append({"id": eid, "label": str(e.get("description") or name)[:90], "verified": bool(e.get("verified")),
                    "installed": ready, "note": "" if ready else "kurulu görünmüyor"})
    return out


def tts_secenekleri() -> list[dict[str, Any]]:
    """Konusma rolu secenekleri; VoxCPM2 yalniz vendor kurulumu varsa kurulu sayilir (motoru calistirmaz)."""
    vox_var = _voxcpm2.kurulu()
    vox = {**VOXCPM2, "installed": vox_var, "note": VOXCPM2["note"] if vox_var else "kurulu değil (vendor/voxcpm2)"}
    return [{**t, "installed": True} for t in TTS] + [vox]


def _byok_secenek() -> list[dict[str, Any]]:
    """`prompt` rolundeki BYOK saglayici (FF_PROMPT_*) hazirsa secenek dondurur; anahtar ve tam URL sizdirmaz."""
    try:
        uc = _prompt_saglayici.ayar()
    except _prompt_saglayici.SaglayiciHatasi:
        return []
    if not uc:
        return []
    return [{
        "id": _prompt_saglayici.BYOK_ID,
        "label": f"{uc.model} (OpenAI uyumlu uç)",
        "loaded": True,
        "installed": True,
        "note": f"BYOK ({uc.host})",
    }]


def scan() -> dict[str, Any]:
    cfg = read_config()
    server, machine = fetch_server_models()
    free_gb = round(float(machine.get("free_mib") or 0) / 1024, 1)
    cache = hf_cache_names()
    roles: dict[str, list[dict[str, Any]]] = {r: [] for r in ROLES}
    for m in server:
        caps = set(m.get("capabilities") or [])
        role = next((CAP_ROLE[c] for c in ("music", "sound", "image", "chat") if c in caps), None)
        role = role or ("konusma_model" if "audio" in caps else None)
        if role in roles:
            roles[role].append({"id": m["id"], "label": m["id"].split("/")[-1], "size_gb": round(m.get("bytes_on_disk", 0) / 1e9, 1),
                                "loaded": m.get("state") == "ready", "installed": True,
                                "note": "görüntü okur" if "vision" in caps else ""})
    roles["hikaye"] = [dict(o) for o in roles["metin"]] + _byok_secenek()
    roles["kod"] = [dict(o) for o in roles["metin"]]  # kod modeli de bir sohbet modelidir (Qwen3-Coder)
    roles["prompt"] = [dict(o) for o in roles["metin"]]  # prompt zenginlestirme de
    for rol in ("metin", "hikaye", "prompt", "kod"):  # her metin rolune "Bulut (Google)" ikinci secenek
        roles[rol] = roles[rol] + _google_bulut.secenekler()
    roles["duzenleme"] = [{**e, "installed": True} for e in EDIT_ENGINES] + _google_gorsel.secenekler()
    roles["gorsel"] = roles["gorsel"] + _google_gorsel.secenekler()
    roles["video"] = _engines(cfg)
    roles["konusma"] = tts_secenekleri() + _google_medya.secenekler("konusma")
    roles["muzik"] = roles["muzik"] + _google_medya.secenekler("muzik")
    roles["transkripsiyon"] = [{"id": n, "label": n.split("/")[-1], "installed": True} for n in cache if "whisper" in n.lower()]
    cards = []
    for rid, (title, help_, key) in ROLES.items():
        options = roles[rid]
        current = _get(cfg, key)
        if rid == "video":
            current = current or "h3"
        elif rid == "duzenleme":
            current = current or "mlx-serve"
        elif rid == "konusma":
            current = current or "chatterbox"
        elif rid in ("kod", "prompt"):
            current = current or cfg.get("kod_modeli") or _ortak.VARSAYILAN["kod_modeli"]
        elif rid == "hikaye":
            current = current or cfg.get("niyet_modeli") or _ortak.VARSAYILAN["niyet_modeli"]
        for o in options:
            o["fits"] = (not o.get("size_gb")) or free_gb == 0 or o["size_gb"] <= free_gb
        cards.append({"role": rid, "title": title, "help": help_, "current": current, "options": options})
    return {"roles": cards, "free_gb": free_gb, "server_online": bool(server),
            "bulut": {"kip": _bulut_kip.kip(), "dusunme": _google_bulut.dusunme(), "google_anahtar_var": _google_bulut.kurulu_mu()},
            "cache_only": [n for n in cache if not any(n.split("/")[-1].lower() in m["id"].lower() for m in server)]}


@contextlib.contextmanager
def _config_kilidi():
    """Okuma-guncelle-yaz dongusunu surecler/is parcaciklari arasinda siraya koyar (kip ile model kaydi birbirini ezmesin)."""
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path.with_name(path.name + ".lock"), "a+") as kilit:
        fcntl.flock(kilit, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(kilit, fcntl.LOCK_UN)


def kaydet(choices: dict[str, str]) -> dict[str, Any]:
    cards = {c["role"]: c for c in scan()["roles"]}
    with _config_kilidi():
        _kaydet_kilitli(cards, choices)
    return scan()


def _kaydet_kilitli(cards: dict[str, Any], choices: dict[str, str]) -> None:
    cfg = read_config()
    for role, value in choices.items():
        if role not in ROLES:
            raise ModelHatasi(f"Bilinmeyen rol: {role}")
        secenekler = {o["id"]: o for o in cards[role]["options"]}
        if value not in secenekler:
            raise ModelHatasi(f"{ROLES[role][0]}: '{value}' kurulu seçenekler arasında değil.")
        if (_google_bulut.secim_mi(value) or secenekler[value].get("bulut")) and not secenekler[value].get("installed"):
            raise ModelHatasi(f"{ROLES[role][0]}: Google anahtarı yok. {_google_bulut.KURULUM_ISARETI}")
        key = ROLES[role][2]
        cur = cfg
        for k in key[:-1]:
            cur = cur.setdefault(k, {})
        cur[key[-1]] = value
    _config_yaz(cfg)


def _config_yaz(cfg: dict[str, Any]) -> None:
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        shutil.copy2(path, path.with_name(path.name + ".bak"))
    tmp = path.with_name(f".{path.name}.tmp.{os.getpid()}")
    tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def bulut_ayari_kaydet(kip: str | None = None, dusunme: str | None = None) -> dict[str, Any]:
    """`bulut_kip` (kapali|zorunlu) ve `bulut_dusunme` (minimal|low|medium|high) ayarlarini yazar; gecersiz deger reddedilir."""
    if kip is not None and kip not in (_bulut_kip.KAPALI, _bulut_kip.ZORUNLU):
        raise ModelHatasi(f"bulut_kip '{kip}' geçersiz (kapali | zorunlu).")
    if dusunme is not None and dusunme not in _google_bulut.DUSUNME_DEGERLERI:
        raise ModelHatasi(f"bulut_dusunme '{dusunme}' geçersiz ({' | '.join(_google_bulut.DUSUNME_DEGERLERI)}).")
    with _config_kilidi():
        cfg = read_config()
        if kip is not None:
            cfg["bulut_kip"] = kip
        if dusunme is not None:
            cfg["bulut_dusunme"] = dusunme
        _config_yaz(cfg)
    return scan()
