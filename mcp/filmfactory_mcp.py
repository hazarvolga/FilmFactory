"""FilmFactory MCP Server (stdio): Claude, Codex ve Antigravity için ortak stüdyo köprüsü.

Tüm iş mantığı mevcut FilmFactory GUI FastAPI sunucusu (`http://127.0.0.1:8756/api/...`) ve
`sinema.py` tek hattı üzerinden çalışır; böylece herhangi bir AI ajanından verilen komutlar
doğrudan tarayıcıdaki FilmFactory arayüzüyle canlı senkronize olur.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlparse

import httpx

try:
    from mcp.server.mcpserver import MCPServer as _MCPServer
except ImportError:  # mcp 1.x uyumlulugu
    from mcp.server.fastmcp import FastMCP as _MCPServer

DEFAULT_API_BASE = "http://127.0.0.1:8756"
API_BASE = (os.environ.get("FILMFACTORY_API_URL") or "").strip().rstrip("/") or DEFAULT_API_BASE
DEFAULT_TIMEOUT = float(os.environ.get("FILMFACTORY_MCP_TIMEOUT", "180"))

mcp = _MCPServer(
    "filmfactory",
    instructions=(
        "FilmFactory Studio kontrol aracı. Tüm çağrılar yerel FilmFactory GUI sunucusu "
        f"({API_BASE}) ve sinema.py tek hattı üzerinden yürür. GPU yoğun çekim veya 4K master "
        "başlatmadan önce mutlaka yönetmenden onay alın ve `filmfactory_saglik` ile RAM durumunu kontrol edin. "
        "Onay yönetmenindir, akışı kilitlemez: yalnız sert kapılar işi durdurur, diğer eksik onaylar uyarıdır. "
        "Ajan onay yazmaz, not uydurmaz, `--kapi-atla` kullanmaz; `h3_lisans_kabul` asla otomatik geçmez."
    ),
)


def _baglanti_hatasi_mesaji(api_base: str) -> str:
    """Etkin API_BASE adresine göre dinamik bağlantı hatası ve başlatma yönlendirmesi üretir."""
    hedef = (api_base or DEFAULT_API_BASE).strip().rstrip("/") or DEFAULT_API_BASE
    parsed = urlparse(hedef)
    host = parsed.hostname or "127.0.0.1"
    try:
        port = parsed.port
    except ValueError:
        port = None
    if port is None:
        if parsed.scheme == "https":
            port = 443
        elif parsed.scheme == "http":
            port = 80
        else:
            port = 8756
    return (
        f"FilmFactory GUI sunucusuna bağlanılamadı ({hedef}). "
        "Önce sunucuyu başlatın: "
        f"vendor/videoturko/.venv/bin/python -m uvicorn gui.backend.app:app --host {host} --port {port}"
    )


def _api(
    method: str,
    path: str,
    *,
    json_body: dict[str, Any] | None = None,
    params: dict[str, Any] | None = None,
    timeout: float = DEFAULT_TIMEOUT,
    content: bytes | None = None,
    headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    """FilmFactory FastAPI sunucusuna güvenli HTTP çağrısı yapar (`content`: ham bayt gövde)."""
    url = f"{API_BASE}{path}"
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.request(method, url, json=json_body, params=params, content=content, headers=headers)
    except httpx.ConnectError as exc:
        raise RuntimeError(_baglanti_hatasi_mesaji(API_BASE)) from exc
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
def hikaye_sekans_paketi(slug: str, sekans: str | None = None) -> Any:
    """Uzun metraj: sekans verilmezse perdeden tureyen sekans listesini (SEQ-I, SEQ-IIA ...), verilirse o sekansin
    baglam paketini (sahneler, planlar, gecen kimlikler, gecerli kalici durumlar, onceki sekansin kapanisi) dondurur.
    Uzun filmde bir sekans uzerinde calisirken tum senaryo yerine bunu oku."""
    if not sekans:
        return _api("GET", f"/api/projects/{slug}/story/sequences", timeout=20.0)
    if not re.fullmatch(r"SEQ-[A-Z0-9-]{1,36}", sekans):
        raise ValueError("Sekans kimligi SEQ-... biciminde olmali (ornek: SEQ-IIA).")
    return _api("GET", f"/api/projects/{slug}/story/sequences/{sekans}/shard", timeout=20.0)


@mcp.tool()
def film_tamamlanma(slug: str) -> dict[str, Any]:
    """Film bitti mi: her sahnenin secili take'i, kurguda tekrar/bosluk, toplam sure ~ brief hedefi (uyari dili)."""
    return _api("GET", f"/api/projects/{slug}/story/completion", timeout=30.0)


@mcp.tool()
def hikaye_uret(
    slug: str,
    adim: Literal["sinopsis", "sahneler", "senaryo", "plan-taslagi", "ses-taslagi"],
    yeniden: bool = False,
    yaz: bool = True,
    cue_uygula: bool = False,
) -> dict[str, Any]:
    """Hikâye zincirinin seçili adımını (`sinopsis`, `sahneler`, `senaryo`, `plan-taslagi`, `ses-taslagi`) üretir."""
    if adim in ("sinopsis", "sahneler", "senaryo"):
        body: dict[str, Any] = {"yeniden": yeniden}
    elif adim == "plan-taslagi":
        body = {"yaz": yaz}
    else:
        body = {"yaz": yaz, "cue_uygula": cue_uygula}
    timeout = 1200.0 if adim == "senaryo" else 240.0
    return _api("POST", f"/api/projects/{slug}/story/{adim}", json_body=body, timeout=timeout)


@mcp.tool()
def kadro_listele(slug: str) -> dict[str, Any]:
    """Filmin tüm karakter, mekân, nesne ve saat kayıtlarını, 2D adaylarını ve 3D `.glb` durumlarını döndürür."""
    return _api("GET", f"/api/projects/{slug}/cast", timeout=20.0)


@mcp.tool()
def kadro_onizleme_onizle(
    slug: str,
    group: Literal["characters", "locations", "objects", "time_of_day"],
    ad: str,
    tr: str = "",
    en: str = "",
    aday: int = 2,
) -> dict[str, Any]:
    """2D kadro önizlemesi için ön kontrol (dry-run) ister; iş başlatmaz, GPU kullanmaz.

    Türkçe tarif gerekirse İngilizceye çevrilir; `en`, `estimate`, RAM durumu ve `confirm_token` döner.
    Önizlemeyi yönetmene gösterin. Belirteci yalnız yönetmen açıkça onayladıktan sonra dönen `en` ve aynı
    `aday` ile `kadro_onizleme_uret`'e gönderin; onayı ajan vermez.
    """
    govde = {"tr": tr, "en": en, "aday": max(1, min(4, aday)), "dry_run": True}
    res = _api("POST", f"/api/projects/{slug}/cast/{group}/{ad}/preview", json_body=govde, timeout=120.0)
    return {key: res.get(key) for key in ("ok", "en", "estimate", "estimated_minutes", "argv_ozeti",
                                          "ram_preflight", "gpu_status", "confirm_token")}


@mcp.tool()
def kadro_onizleme_uret(
    slug: str,
    group: Literal["characters", "locations", "objects", "time_of_day"],
    ad: str,
    en: str,
    confirm_token: str,
    aday: int = 2,
) -> dict[str, Any]:
    """Bir karakter, mekân, nesne veya saat için 2D önizleme adayları üretir (GPU).

    Önce `kadro_onizleme_onizle` ile ön kontrol alın; dönen `en`, aynı `aday` ve belirteci yalnız yönetmen
    önizlemeyi görüp açıkça onayladıktan sonra gönderin; onayı ajan vermez. Sunucu işten hemen önce MLX
    modellerini boşaltır ve RAM ön kontrolü yapar.
    """
    token = (confirm_token or "").strip()
    if not token:
        raise ValueError("confirm_token zorunlu: önce kadro_onizleme_onizle çağrılmalı ve yönetmen onaylamalı.")
    if not (en or "").strip():
        raise ValueError("en zorunlu: kadro_onizleme_onizle yanıtındaki `en` metnini gönderin.")
    govde = {"en": en.strip(), "aday": max(1, min(4, aday)), "confirm_token": token, "dry_run": False}
    return _api("POST", f"/api/projects/{slug}/cast/{group}/{ad}/preview", json_body=govde, timeout=300.0)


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
    """Seçilen 2D aday dosyasını (`01_bible/referans/...`) o kaydın kilitli referansı yapar.

    Birleşik karakter sayfası (`__sayfa__`) bu araçla kilitlenmez; yönetmen stüdyo ekranından kilitler.
    """
    if "__sayfa__" in dosya:   # sayfa PNG ya da sayfa klasorundeki panel
        raise ValueError("Karakter sayfası yalnız stüdyo ekranından yönetmen onayıyla kilitlenir.")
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


# Sunucunun kabul ettigi kod sablonlari (skills/sinema-studyo/scripts/kod.py SABLONLAR ile ayni)
KodSablon = Literal["pafta", "baslik", "veri", "jenerik", "mimari", "sahne3d"]


@mcp.tool()
def plan_ayarla(
    slug: str,
    shot_id: str,
    engine: Literal["h3", "kod", "blender"] | None = None,
    kod_sablon: KodSablon | None = None,
    sahne3d: dict[str, Any] | None = None,
    yazi: dict[str, Any] | None = None,
    sure_s: float | None = None,
    gecis: Literal["otomatik", "kesme", "dissolve"] | None = None,
) -> dict[str, Any]:
    """Bir planın üretim motorunu (`h3` AI, `kod` HTML Canvas veya `blender` headless Blender), kod şablonunu (`sahne3d` vb.) ve 3B sahne ayarlarını kaydeder.

    `sahne3d` sözlüğü planın 3B ayarlarının TAMAMINI değiştirir (verilmeyen alan silinir). Alanlar:
    `kamera` (orbit, dolly, crane, push_in, low_angle), `ortam` (gece_sis, studyo_karanlik, altin_saat,
    gun_isigi), `kadraj` (standart, yuksek_yapi: kule gibi yüksek mekân modeli kadraja sığar),
    `anim_baslangic_s` (GLB animasyonunun plan başındaki saniyesi; verilmezse animasyon 0'dan döner),
    `anim_klip` (auto, walk, run, idle), `suru_sayisi` (1-24), `ortam_son` (plan boyunca ışığın
    geçeceği ortam; yalnız yuksek_yapi kadrajında).
    Ana nesne (planın ilk nesnesi) için: `nesne_renk` (`#ff7a1a` ya da turuncu/orange, kirmizi/red, mavi/blue,
    yesil/green, sari/yellow, mor/purple, pembe/pink, beyaz/white, siyah/black, gri/gray, turkuaz/cyan, altin/gold),
    `emisyon` (0-5: nesne ışır ve çevresine nokta ışık verir), `hareket` (sabit, yukselme, alcalma, yorunge) ve
    `hareket_mesafe` (metre, varsayılan 1,5; hareket plan süresince yumuşak geçişle uygulanır). Geçersiz değer 422 verir.

    Sahne yalnız planın başvurduğu (props/characters/location) varlıkların .glb dosyasını yükler. `kod_sablon`
    verilmezse motor `kod` iken şablon otomatik seçilir (planlı varlığın .glb'si varsa `sahne3d`, yoksa `pafta`);
    yanıtta `kod_sablon` (geçerli), `kod_sablon_acik`, `kod_sablon_otomatik` ve `kod_sablonlar` döner.

    `yazi` planın kinetik yazı bindirmesidir: `{"baslik": ..., "alt": ..., "konum": "sol"|"sag"}`.
    Yazı kenar üçte bire oturur, modelin üstüne binmez; boş sözlük `{}` yazıyı kaldırır. Metinde uzun tire olmaz.

    `sure_s` planın süresini saniye olarak ayarlar (0,5-120).

    `gecis` ÖNCEKİ plana geçiştir: `kesme` (gerçek kesme, otomatik kırpma yok), `dissolve` (0,25 sn yumuşak geçiş) ya da
    `otomatik` (varsayılan: kare benzerliğiyle eşleştirme; sert atlamada yumuşak geçiş).
    """
    payload: dict[str, Any] = {}
    if engine is not None:
        payload["engine"] = engine
    if kod_sablon is not None:
        payload["kod_sablon"] = kod_sablon
    if sahne3d is not None:
        payload["sahne3d"] = sahne3d
    if yazi is not None:
        payload["yazi"] = yazi
    if sure_s is not None:
        payload["duration_s"] = sure_s
    if gecis is not None:
        payload["gecis"] = gecis
    if not payload:
        raise ValueError("En az bir alan (engine, kod_sablon, sahne3d, yazi, sure_s veya gecis) verilmelidir.")
    return _api("PATCH", f"/api/projects/{slug}/shots/{shot_id}/meta", json_body=payload, timeout=20.0)


def _kod_render_govde(shot_id: str, sablon: str, seviye: str, yazi: bool) -> dict[str, Any]:
    """Önizleme ve başlatma için ortak gövde: belirteç ikisinde birebir aynı gövdeye bağlıdır."""
    govde: dict[str, Any] = {"plan": shot_id, "seviye": seviye}
    if yazi:
        govde["yazi"] = True
    else:
        govde["sablon"] = sablon
    return govde


@mcp.tool()
def kod_render_onizle(
    slug: str,
    shot_id: str,
    sablon: KodSablon = "sahne3d",
    seviye: Literal["1080p", "1440p", "4k"] = "1080p",
    yazi: bool = False,
) -> dict[str, Any]:
    """Kod/3B render için önizleme (dry-run) ister; iş başlatmaz. `estimate` ve `confirm_token` döndürür.

    Önizlemeyi yönetmene gösterin. Belirteci yalnız yönetmen önizlemeyi görüp açıkça onayladıktan sonra
    `kod_render_baslat`'a gönderin; onayı ajan vermez. Parametreler başlatmada birebir aynı olmalıdır.
    """
    govde = {**_kod_render_govde(shot_id, sablon, seviye, yazi), "dry_run": True}
    res = _api("POST", f"/api/projects/{slug}/kod/render", json_body=govde, timeout=40.0)
    return {
        "ok": res.get("ok"),
        "plan": res.get("plan", shot_id),
        "estimate": res.get("estimate"),
        "confirm_token": res.get("confirm_token"),
        "data": res.get("data"),
        "stderr": res.get("stderr") or None,
    }


@mcp.tool()
def kod_render_baslat(
    slug: str,
    shot_id: str,
    confirm_token: str,
    sablon: KodSablon = "sahne3d",
    seviye: Literal["1080p", "1440p", "4k"] = "1080p",
    yazi: bool = False,
) -> dict[str, Any]:
    """Yalnız verilen plan için deterministik kod/3B (`sahne3d` vb.) video render işini başlatır.

    Önce `kod_render_onizle` ile aynı parametrelerle önizleme alın. Belirteci yalnız yönetmen önizlemeyi
    görüp açıkça onayladıktan sonra gönderin; onayı ajan vermez. `yazi=True` video yerine o planın kinetik
    yazı bindirmesini (saydam kareler) üretir; kurgu bunları planın videosuna bindirir.
    """
    token = (confirm_token or "").strip()
    if not token:
        raise ValueError("confirm_token zorunlu: önce kod_render_onizle çağrılmalı ve yönetmen onaylamalı.")
    govde = {**_kod_render_govde(shot_id, sablon, seviye, yazi), "dry_run": False, "confirm_token": token}
    return _api("POST", f"/api/projects/{slug}/kod/render", json_body=govde, timeout=30.0)


@mcp.tool()
def prompt_zengin_durum(slug: str, shot_id: str) -> dict[str, Any]:
    """Bir planın zengin H3 promptu: tazelik (yok/taze/bayat), kaynak (model/elle) ve çekime giden son prompt."""
    return _api("GET", f"/api/projects/{slug}/shots/{shot_id}/prompt-zengin")


@mcp.tool()
def prompt_zengin_onizle(slug: str, shot_id: str, yeniden: bool = False) -> dict[str, Any]:
    """Zengin prompt üretimi için ön kontrol (dry-run) ister; model çağırmaz, iş başlatmaz.

    `estimate` ve `confirm_token` döner. Yerel dil modeli GPU kullanır; belirteci yalnız yönetmen önizlemeyi
    görüp açıkça onayladıktan sonra `prompt_zengin_uret`'e gönderin; onayı ajan vermez.
    """
    res = _api("POST", f"/api/projects/{slug}/shots/{shot_id}/prompt-zengin",
               json_body={"yeniden": yeniden, "dry_run": True}, timeout=40.0)
    return {"ok": res.get("ok"), "estimate": res.get("estimate"), "confirm_token": res.get("confirm_token"),
            "data": res.get("data"), "stderr": res.get("stderr") or None}


@mcp.tool()
def prompt_zengin_uret(slug: str, shot_id: str, confirm_token: str, yeniden: bool = False) -> dict[str, Any]:
    """Planın zengin H3 promptunu yerel dil modeliyle yazar (iş kuyruğu, GPU). Film onayı değildir.

    Önce `prompt_zengin_onizle` ile aynı `yeniden` değeriyle önizleme alın. Belirteci yalnız yönetmen
    önizlemeyi görüp açıkça onayladıktan sonra gönderin; onayı ajan vermez.
    """
    token = (confirm_token or "").strip()
    if not token:
        raise ValueError("confirm_token zorunlu: önce prompt_zengin_onizle çağrılmalı ve yönetmen onaylamalı.")
    return _api("POST", f"/api/projects/{slug}/shots/{shot_id}/prompt-zengin",
                json_body={"yeniden": yeniden, "dry_run": False, "confirm_token": token}, timeout=30.0)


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


@mcp.tool()
def oto_durum(slug: str) -> dict[str, Any]:
    """Otomatik pilotun (`sinema.py oto`) durumunu döndürür: durak, sıradaki adım, bekleyen onay ve son hata."""
    return _api("GET", f"/api/projects/{slug}/oto", timeout=30.0)


@mcp.tool()
def oto_baslat(
    slug: str,
    durak: Literal[1, 2, 3] = 1,
    dry_run: bool = False,
    katman: Literal["taslak", "orta", "kilit"] = "taslak",
    adim: Literal[4, 6, 8] | None = None,
    boyut: Literal[
        "1920x1080", "2560x1440", "3840x2160", "1080x1920", "1440x2560", "2160x3840"
    ] = "1920x1080",
) -> dict[str, Any]:
    """Otomatik pilotu seçili durakta başlatır (arka plan işi; `is_durumu` ile izlenir).

    `dry_run=True` hiçbir şey üretmeden planı gösterir. `katman` ve `adim` yalnız Durak 2'de,
    `boyut` yalnız Durak 3'te kullanılır. Gerçek başlatma GPU yoğun olabilir: önce yönetmenden onay alın.
    """
    return _api(
        "POST",
        f"/api/projects/{slug}/oto/start",
        json_body={"durak": durak, "dry_run": dry_run, "katman": katman, "adim": adim, "boyut": boyut},
        timeout=60.0,
    )


@mcp.tool()
def oto_adim(slug: str, onayla: bool = False, not_: str = "") -> dict[str, Any]:
    """Otomatik pilotta bekleyen adımı onaylayıp sıradakine geçer (arka plan işi).

    `not_` yönetmenin kendi sözleridir: yönetmen söylemeden not uydurulmaz, boş bırakılır.
    Bu araç yalnız yönetmen açıkça onay verdikten sonra çağrılır.
    """
    return _api(
        "POST",
        f"/api/projects/{slug}/oto/step",
        json_body={"onayla": onayla, "not_": not_},
        timeout=60.0,
    )


@mcp.tool()
def oto_durdur(slug: str) -> dict[str, Any]:
    """Çalışan otomatik pilotu temiz biçimde durdurur."""
    return _api("POST", f"/api/projects/{slug}/oto/stop", timeout=30.0)


MAX_GLB_BAYT = 35 * 1024 * 1024
GLB_AD_RE = re.compile(r"[a-z0-9_]{1,40}")
GLB_BASLIK = b"glTF"


@mcp.tool()
def kadro_glb_yukle(
    slug: str,
    group: Literal["characters", "objects", "locations"],
    ad: str,
    dosya_yolu: str,
) -> dict[str, Any]:
    """Diskteki bir `.glb` dosyasını (Blender, Meshy, Mixamo) filmin kadro kaydına yükler.

    Dosya `01_bible/referans/<grup>/_glb/<ad>.glb` olur ve kaydın `glb` alanına yazılır; aynı adlı
    dosya varsa üzerine yazılır. `ad` yalnız küçük harf, rakam ve alt çizgi (en fazla 40 karakter),
    dosya en fazla 35 MB.
    """
    if not GLB_AD_RE.fullmatch(ad or ""):
        raise ValueError("Ad yalnız küçük harf, rakam ve alt çizgi içermeli (1-40 karakter).")
    yol = Path(dosya_yolu).expanduser()
    if not yol.is_file():
        raise ValueError(f"GLB dosyası bulunamadı: {yol}")
    boyut = yol.stat().st_size
    if boyut > MAX_GLB_BAYT:
        raise ValueError(f"GLB dosyası en fazla 35 MB olabilir (bu dosya {boyut / 1024 / 1024:.1f} MB).")
    veri = yol.read_bytes()
    if veri[:4] != GLB_BASLIK:
        raise ValueError("Geçersiz GLB başlığı (binary glTF bekleniyor).")
    return _api(
        "POST",
        f"/api/projects/{slug}/cast/upload-glb",
        params={"group": group, "name": ad},
        content=veri,
        headers={"Content-Type": "model/gltf-binary"},
        timeout=120.0,
    )


# --- Dalga B10: look-dna, kurtarma, pickup, kapilar, blender, polyhaven -------

PolyHavenTur = Literal["hdri", "texture", "model"]


@mcp.tool()
def look_dna_getir(slug: str) -> dict[str, Any]:
    """Filmin Look DNA kaydını (`01_bible/look_dna.json`), doğrulama uyarılarını ve kilit durumunu döndürür."""
    return _api("GET", f"/api/projects/{slug}/look-dna", timeout=20.0)


@mcp.tool()
def look_dna_kilitle(slug: str, not_: str = "") -> dict[str, Any]:
    """Look DNA'yı kilitler. Yalnız yönetmen açıkça onay verdikten sonra çağrılır; `not_` yönetmenin sözleridir, uydurulmaz."""
    return _api("POST", f"/api/projects/{slug}/look-dna/lock", json_body={"not_": not_}, timeout=20.0)


@mcp.tool()
def kurtarma_plani(slug: str, shot_id: str, hata_sinifi: str = "genel", deneme_no: int = 1) -> dict[str, Any]:
    """Başarısız bir plan için asgari farklı yeniden deneme (kurtarma) önerisi üretir. Salt okunur; çekim başlatmaz."""
    return _api(
        "POST",
        f"/api/projects/{slug}/kurtarma/plan",
        json_body={"shot_id": shot_id, "hata_sinifi": hata_sinifi, "deneme_no": deneme_no},
        timeout=20.0,
    )


@mcp.tool()
def pickup_listele(slug: str, durum: str | None = None) -> dict[str, Any]:
    """Pickup (ek çekim) kuyruğunu listeler; `durum` verilirse yalnız o durumdakiler gelir."""
    params = {"durum": durum} if durum else None
    return _api("GET", f"/api/projects/{slug}/pickup", params=params, timeout=20.0)


@mcp.tool()
def pickup_ekle(
    slug: str,
    kaynak_shot: str,
    coverage_turu: str,
    gerekce: str,
    oncelik: str = "onemli",
    hedef_sure_s: float = 3.0,
) -> dict[str, Any]:
    """Pickup kuyruğuna ek çekim kaydı ekler (çekimi başlatmaz). Geçerli türler için `pickup_listele` yanıtına bakın."""
    return _api(
        "POST",
        f"/api/projects/{slug}/pickup",
        json_body={
            "kaynak_shot": kaynak_shot,
            "coverage_turu": coverage_turu,
            "gerekce": gerekce,
            "oncelik": oncelik,
            "hedef_sure_s": hedef_sure_s,
        },
        timeout=20.0,
    )


@mcp.tool()
def pickup_guncelle(slug: str, pickup_id: str, durum: str) -> dict[str, Any]:
    """Bir pickup kaydının durumunu günceller (geçerli durumlar `pickup_listele` yanıtındaki `gecerli_durumlar`)."""
    return _api("PUT", f"/api/projects/{slug}/pickup/{pickup_id}", json_body={"durum": durum}, timeout=20.0)


@mcp.tool()
def kapilar_raporu(slug: str) -> dict[str, Any]:
    """Dört üretim kapısı (senaryo, look, üretim, kurgu) raporunu döndürür. Salt okunur."""
    return _api("GET", f"/api/projects/{slug}/kapilar", timeout=30.0)


@mcp.tool()
def blender_set_kur(slug: str, location_id: str) -> dict[str, Any]:
    """Mekân için Blender master set kurar (GPU/RAM yoğun, arka plan işi; `is_durumu` ile izlenir).

    Çağırmadan önce yönetmenden onay alın ve `filmfactory_saglik` ile RAM durumunu kontrol edin.
    """
    return _api("POST", f"/api/projects/{slug}/locations/{location_id}/blender-set", timeout=60.0)


@mcp.tool()
def blender_sahne_kur(slug: str, shot_id: str) -> dict[str, Any]:
    """Plan için Blender sahnesini kurar (GPU/RAM yoğun, arka plan işi; `is_durumu` ile izlenir).

    Çağırmadan önce yönetmenden onay alın ve `filmfactory_saglik` ile RAM durumunu kontrol edin.
    """
    return _api("POST", f"/api/projects/{slug}/shots/{shot_id}/blender-scene", timeout=60.0)


@mcp.tool()
def polyhaven_ara(tur: PolyHavenTur = "hdri", sorgu: str = "", kategori: str = "", limit: int = 20) -> dict[str, Any]:
    """Poly Haven CC0 varlıklarını (HDRI, doku, model) arar. Salt okunur."""
    return _api(
        "GET",
        "/api/polyhaven/search",
        params={"tur": tur, "sorgu": sorgu, "kategori": kategori, "limit": limit},
        timeout=60.0,
    )


@mcp.tool()
def polyhaven_ice_aktar(
    slug: str, asset_id: str, tur: PolyHavenTur = "hdri", cozunurluk: str = "2k"
) -> dict[str, Any]:
    """Poly Haven CC0 varlığını filme indirir ve `rights.json`a kaydeder. İndirme yapar: yönetmenden onay alın."""
    return _api(
        "POST",
        f"/api/projects/{slug}/polyhaven/import",
        json_body={"asset_id": asset_id, "tur": tur, "cozunurluk": cozunurluk},
        timeout=300.0,
    )


@mcp.tool()
def sosyal_taslak(
    slug: str,
    hesap_id: int,
    kind: Literal["post", "video", "reel", "short"] = "video",
    govde: str = "",
    planli_zaman: str = "",
    dry_run: bool = True,
    onay: bool = False,
) -> dict[str, Any]:
    """Sosyal Merkez'e yalnız TASLAK gönderir; yayınlamaz, zamanlamaz, onaylamaz.

    Dış sisteme yazar: yönetmenin onayı gerekir. Varsayılan `dry_run=True` (önizleme, hiçbir şey yazılmaz).
    Gerçek taslak için `dry_run=False` VE `onay=True` birlikte gerekir; `onay` yalnız yönetmen açıkça evet dedikten sonra verilir.
    Boş `govde` ise filmin varsayılan açıklaması kullanılır. Ön koşullar (master, lisans raporu, AI/telif beyanı) yoksa 412 döner.
    """
    govde = govde.strip() or _api("GET", f"/api/projects/{slug}/sosyal/hazirlik", timeout=30.0).get("govde", "")
    body: dict[str, Any] = {"hesap_id": hesap_id, "kind": kind, "govde": govde, "dry_run": dry_run, "onay": onay}
    if planli_zaman:
        body["planli_zaman"] = planli_zaman
    return _api("POST", f"/api/projects/{slug}/sosyal/taslak", json_body=body, timeout=60.0)


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
