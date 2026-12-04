#!/usr/bin/env python3
"""sinema-studyo kod: HTML Canvas 2D sahnelerini Rec.709 1080p MP4 take olarak uretir.

  sinema.py kod Filmler/<slug> [--plan sc01_sh01] [--dry-run] [--size 1920x1080]
                               [--fps 24] [--sablon pafta|baslik|veri|jenerik] [--json]
                               [--motor cinecode|hyperframes|remotion]

shotlist.json'da "engine": "kod" olan (veya --plan ile secilen) planlari render eder.
Ozel HTML varsa <film>/03_previz/kod/<shot_id>.html kullanilir; yoksa secilen sablondan
internetsiz, sifir dis bagimlilikli Canvas 2D HTML sahnesi uretilir.
Dis arac: cinecode capture.mjs (CINECODE_CAPTURE veya ~/.claude/skills/cinecode/scripts/capture.mjs).
Ana motor cinecode'dur; HyperFrames ve Remotion secmelidir (--motor > plan kod_motoru > proje kod_motoru).
Ciktilar 04_cekim/takes/<shot_id>__kod__s<N>.mp4 ve 04_cekim/take-log.csv'ye yazilir.
"""
import argparse
import base64
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ortak  # noqa: E402
import _kod_asset_sunucu  # noqa: E402
import _kod_denetim  # noqa: E402
import _kod_dogrula  # noqa: E402
import _kod_mimari  # noqa: E402
import _kod_motor  # noqa: E402
import _kod_runtime  # noqa: E402
import _kod_sahne3d  # noqa: E402
import cekim_kuyrugu as ck  # noqa: E402

SABLONLAR = ("pafta", "baslik", "veri", "jenerik", "mimari", "sahne3d", "tarif")  # mimari/sahne3d/tarif: three.js
# `sinema.py kod <alt komut>`: Code ile Uret alt komutlari (_kod_alt); eski `kod <film>` cagrisi aynen kalir.
ALT_KOMUTLAR = ("katalog", "tarif", "set", "denetle", "yonlendir", "sahne-uret", "sablona-don", "bake")
DENETIM_GEREKLI_MESAJ = "Sahne denetimden geçmedi; önce sahneyi yeniden üretin."
HEX_RE = re.compile(r"#(?:[0-9a-fA-F]{6})\b")
BOYUT_RE = re.compile(r"^(\d+)x(\d+)$")


ORAN_BOYUT = {
    "16:9": "1920x1080",
    "9:16": "1080x1920",
    "1:1": "1080x1080",
    "21:9": "1920x804",
    "2.39:1": "1920x804",
    "4:5": "1080x1350",
}


def capture_bul():
    """capture.mjs yolunu bulur: once CINECODE_CAPTURE, sonra ajan skill klasorleri."""
    env_yol = os.environ.get("CINECODE_CAPTURE")
    if env_yol is not None:
        p = Path(env_yol).expanduser()
        return p if p.is_file() else None
    home = Path.home()
    for kok in (
        home / ".claude" / "skills",
        home / ".agents" / "skills",
        home / ".gemini" / "config" / "skills",
        home / ".codex" / "skills",
    ):
        aday = kok / "cinecode" / "scripts" / "capture.mjs"
        if aday.is_file():
            return aday
    return None


def node_bul():
    return shutil.which("node")


def boyut_coz(size_str):
    m = BOYUT_RE.match(str(size_str or "").strip().lower())
    if not m:
        raise ValueError(f"gecersiz --size bicimi: {size_str!r} (ornek: 1920x1080)")
    w, h = int(m.group(1)), int(m.group(2))
    if w < 16 or h < 16 or w % 2 != 0 or h % 2 != 0:
        raise ValueError(f"--size cift sayi ve en az 16x16 olmali: {w}x{h}")
    return w, h


def _hex_parlaklik(hex_renk):
    r = int(hex_renk[1:3], 16) / 255.0
    g = int(hex_renk[3:5], 16) / 255.0
    b = int(hex_renk[5:7], 16) / 255.0
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def renkleri_cikar(shot, cont=None):
    """Plan niyeti/notlari ve continuity metinlerinden hex renkleri cikarir."""
    metinler = []
    niyet = shot.get("niyet") or {}
    if isinstance(niyet, dict):
        metinler.extend([str(niyet.get("soz") or ""), str(niyet.get("asil_an") or "")])
    for k in ("notes_tr", "purpose", "lighting", "mood", "action"):
        if shot.get(k):
            metinler.append(str(shot[k]))
    if isinstance(cont, dict):
        for k in ("grade_lock", "capture_lock", "gorsel_kurallar"):
            v = cont.get(k)
            if isinstance(v, str):
                metinler.append(v)
            elif isinstance(v, dict):
                metinler.extend(str(x) for x in v.values())

    bulunan = []
    for m in HEX_RE.findall(" ".join(metinler)):
        u = m.upper()
        if u not in bulunan:
            bulunan.append(u)

    bg = "#0F1115"
    accent = "#38BDF8"
    for h in bulunan:
        if _hex_parlaklik(h) < 0.22:
            bg = h
            break
    for h in bulunan:
        if h != bg and _hex_parlaklik(h) >= 0.22:
            accent = h
            break

    return {
        "bg": bg,
        "accent": accent,
        "fg": "#F1F5F9",
        "muted": "#94A3B8",
        "bulunan": bulunan,
    }


def plan_metni(shot, film_ad):
    """Plandan Turkce baslik, aciklama ve etiket cikarir."""
    niyet = shot.get("niyet") or {}
    if not isinstance(niyet, dict):
        niyet = {}
    baslik = (
        str(shot.get("purpose") or "").strip()
        or str(niyet.get("asil_an") or "").strip()
        or str(shot.get("id") or "PLAN").strip()
    )
    aciklama = (
        str(niyet.get("soz") or "").strip()
        or str(shot.get("notes_tr") or "").strip()
        or str(shot.get("action") or "").strip()
    )
    sahne = shot.get("scene")
    sahne_str = f"SAHNE {int(sahne):02d}" if isinstance(sahne, int) else "SAHNE"
    etiket = f"{sahne_str} · {str(shot.get('id') or '').upper()}"
    return {
        "film": str(film_ad or "FilmFactory"),
        "shot_id": str(shot.get("id") or "shot"),
        "baslik": baslik,
        "aciklama": aciklama,
        "etiket": etiket,
    }


def siradaki_take(takes_dir, shot_id):
    """Mevcut take'leri ezmeden <shot_id>__kod__s<N> adini ve seed numarasini dondurur."""
    n = 1
    while (takes_dir / f"{shot_id}__kod__s{n}.mp4").exists():
        n += 1
    return f"{shot_id}__kod__s{n}", n


# Yazi bindirmesi (kinetik tipografi): plan sablonu degil, plandaki `yazi` alanindan uretilen saydam katman.
# Kurgu `03_previz/kod/overlays/<plan>/` altindaki kareleri planin videosuna bindirir.
YAZI_SABLON = "yazi"
YAZI_KONUMLAR = ("sol", "sag")
FONT_KOK = Path(__file__).resolve().parent.parent / "templates" / "fonts"
YAZI_FONTLAR = (("Space Grotesk", "100 900", "SpaceGrotesk-Variable.ttf"), ("IBM Plex Mono", "500", "IBMPlexMono-Medium.ttf"))


def yazi_coz(shot):
    """Plandaki yazi bindirmesini temizler: {baslik, alt, konum}; baslik yoksa plan yazisizdir (None)."""
    ham = shot.get("yazi") if isinstance(shot, dict) else None
    if not isinstance(ham, dict):
        return None
    baslik = str(ham.get("baslik") or "").strip()
    if not baslik:
        return None
    konum = str(ham.get("konum") or "").strip().lower()
    return {"baslik": baslik, "alt": str(ham.get("alt") or "").strip(),
            "konum": konum if konum in YAZI_KONUMLAR else YAZI_KONUMLAR[0]}


def _font_css():
    """Yazi tiplerini sayfaya gomulecek @font-face kurallari olarak dondurur (sayfa file:// ile acilir)."""
    kurallar = []
    for aile, agirlik, dosya in YAZI_FONTLAR:
        yol = FONT_KOK / dosya
        if not yol.is_file():
            raise FileNotFoundError(f"yazi tipi bulunamadi: {yol}")
        b64 = base64.b64encode(yol.read_bytes()).decode("ascii")
        kurallar.append(
            f"@font-face {{ font-family: '{aile}'; font-weight: {agirlik}; font-style: normal; "
            f"src: url(data:font/ttf;base64,{b64}) format('truetype'); }}")
    return "\n".join(kurallar)


def sablon_sec(shot, film_dir, acik=None):
    """Plan icin kod sablonu: acik secim (CLI --sablon, sonra plandaki kod_sablon) her zaman kazanir.

    Acik secim yoksa: plan bir varliga basvuruyor, o varligin .glb'si var ve three.js kuruluysa `sahne3d`,
    aksi halde `pafta` (eski varsayilan).
    """
    for aday in (acik, shot.get("kod_sablon")):
        if aday and str(aday) in SABLONLAR:
            return str(aday)
    return _kod_sahne3d.sablon_otomatik(shot, film_dir)


_GPU_SABLONLAR = frozenset({"sahne3d", "mimari", "tarif"})
KOD_CODECLER = ("h264", "hevc10", "prores4444")


def codec_ffmpeg_args(codec: str, girdi, cikti, fps: int = 24) -> list[str]:
    """Yayın standardı 10-bit HEVC (LOOK=0, hvc1) veya saydam ProRes 4444 (alpha) FFmpeg argümanlarını üretir."""
    if codec not in KOD_CODECLER:
        raise ValueError(f"Gecersiz codec: {codec!r} (secenekler: {', '.join(KOD_CODECLER)})")
    ffmpeg = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    if codec == "hevc10":
        return [
            ffmpeg, "-y", "-i", str(girdi),
            *_ortak.rec709_hevc10(16, "medium"),
            "-movflags", "+faststart", str(cikti),
        ]
    if codec == "prores4444":
        return [
            ffmpeg, "-y", "-framerate", str(int(fps)), "-i", str(girdi),
            "-vf", f"scale=iw:ih:{_ortak.REC709_DONUSUM},format=yuva444p10le",
            "-c:v", "prores_ks", "-profile:v", "4", "-pix_fmt", "yuva444p10le",
            "-vendor", "apl0", *_ortak.REC709_ETIKET,
            str(cikti),
        ]
    return [
        ffmpeg, "-y", "-i", str(girdi),
        *_ortak.rec709_h264(17, "fast"),
        "-movflags", "+faststart", str(cikti),
    ]


def beats_yukle(film_dir):
    """02_muzik/beats.json varsa bpm ve vurus zamanlarini (sn) dondurur; yoksa veya bozuksa bos doner."""
    bos = {"bpm": None, "beats": []}
    if not film_dir:
        return bos
    yol = Path(film_dir) / "02_muzik" / "beats.json"
    if not yol.is_file():
        return bos
    try:
        veri = json.loads(yol.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return bos
    if not isinstance(veri, dict):
        return bos
    ham_bpm = veri.get("bpm")
    bpm = float(ham_bpm) if isinstance(ham_bpm, (int, float)) and not isinstance(ham_bpm, bool) else None
    ham_beats = veri.get("beats")
    beats = [
        round(float(x), 4)
        for x in (ham_beats if isinstance(ham_beats, list) else [])
        if isinstance(x, (int, float)) and not isinstance(x, bool)
    ]
    return {"bpm": bpm, "beats": beats}


VERI_TURLER = ("bar", "cizgi", "kpi", "zaman")


def _veri_tur_coz(shot):
    ham = str(shot.get("veri_tur") or "bar").strip().lower() if isinstance(shot, dict) else "bar"
    return ham if ham in VERI_TURLER else "bar"


def _veri_coz(shot):
    """`veri` sablonu icin shot['veri'] listesini normalize eder; yoksa notr ornek metrikler doner."""
    ham = shot.get("veri") if isinstance(shot, dict) else None
    cikti = []
    if isinstance(ham, list):
        for oge in ham[:8]:
            if not isinstance(oge, dict):
                continue
            etiket = str(oge.get("etiket") or "").strip()[:36]
            ham_d = oge.get("deger")
            if not etiket or not isinstance(ham_d, (int, float)) or isinstance(ham_d, bool):
                continue
            deger = max(0.0, min(1.0, float(ham_d) / 100.0 if float(ham_d) > 1.0 else float(ham_d)))
            birim = str(oge.get("birim") or "").strip()[:16]
            cikti.append({"etiket": etiket, "deger": round(deger, 4), "birim": birim})
    if cikti:
        return cikti
    return [
        {"etiket": "METRIK 01", "deger": 0.82, "birim": ""},
        {"etiket": "METRIK 02", "deger": 0.68, "birim": ""},
        {"etiket": "METRIK 03", "deger": 0.91, "birim": ""},
    ]


def html_uret(shot, film_ad, sablon, width, height, fps, cont=None, overlay=False, film_dir=None, asset_sunucu=None):
    """Internetsiz, deterministik, capture.mjs sozlesmesine uygun Canvas 2D / Three.js HTML sahnesi uretir."""
    if sablon not in SABLONLAR and sablon != YAZI_SABLON:
        raise ValueError(f"bilinmeyen sablon: {sablon} (secenekler: {', '.join(SABLONLAR)})")
    sure = max(0.5, float(shot.get("duration_s") or 4.0))
    frames = max(1, round(sure * fps))
    renk = renkleri_cikar(shot, cont)
    if sablon == "mimari":
        return _kod_mimari.html_uret(shot, width, height, fps, renk, overlay=overlay)
    if sablon == "tarif":
        return _kod_runtime.tarif_html(shot, film_dir or Path("."), width, height, fps, overlay=overlay)
    if sablon == "sahne3d":
        return _kod_sahne3d.html_uret(
            shot, film_dir or Path("."), width, height, fps, renk, overlay=overlay, asset_sunucu=asset_sunucu,
        )
    metin = plan_metni(shot, film_ad)
    ritim = beats_yukle(film_dir)
    cfg = {
        "width": width,
        "height": height,
        "fps": fps,
        "frames": frames,
        "duration_s": round(sure, 3),
        "sablon": sablon,
        "overlay": bool(overlay),
        "film": metin["film"],
        "shot_id": metin["shot_id"],
        "etiket": metin["etiket"],
        "baslik": metin["baslik"],
        "aciklama": metin["aciklama"],
        "bpm": ritim["bpm"],
        "beats": ritim["beats"],
        "veri": _veri_coz(shot) if sablon == "veri" else None,
        "veri_tur": _veri_tur_coz(shot) if sablon == "veri" else None,
        "yazi": yazi_coz(shot) if sablon == YAZI_SABLON else None,
        "colors": {
            "bg": renk["bg"],
            "accent": renk["accent"],
            "fg": renk["fg"],
            "muted": renk["muted"],
        },
    }
    cfg_json = json.dumps(cfg, ensure_ascii=False).replace("</", "<\\/")
    font_css = _font_css() if sablon == YAZI_SABLON else ""
    return (
        _HTML_SABLON
        .replace("/*__SINEMA_FONT__*/", font_css)
        .replace("__SINEMA_CFG__", cfg_json)
    )


_HTML_SABLON = """<!doctype html>
<html lang="tr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sinema Kod Sahnesi</title>
<style>
/*__SINEMA_FONT__*/
  html, body { margin: 0; padding: 0; width: 100%; height: 100%; overflow: hidden; background: transparent; }
  canvas { display: block; width: 100vw; height: 100vh; object-fit: contain; }
</style>
</head>
<body>
<canvas id="c"></canvas>
<script>
(() => {
  const CFG = __SINEMA_CFG__;
  const W = CFG.width;
  const H = CFG.height;
  const FPS = CFG.fps;
  const FRAMES = CFG.frames;
  const IS_OVERLAY = Boolean(CFG.overlay);
  const S = Math.min(W / 1920, H / 1080);

  const canvas = document.getElementById('c');
  canvas.width = W;
  canvas.height = H;
  const ctx = canvas.getContext('2d', { alpha: IS_OVERLAY });

  function clearBg() {
    if (IS_OVERLAY) {
      ctx.clearRect(0, 0, W, H);
    } else {
      ctx.fillStyle = CFG.colors.bg;
      ctx.fillRect(0, 0, W, H);
    }
  }

  const SANS = "system-ui, -apple-system, 'SF Pro Display', 'Helvetica Neue', Arial, sans-serif";
  const MONO = "'SF Mono', 'Menlo', 'Consolas', ui-monospace, monospace";

  const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
  const easeOutCubic = (x) => 1 - Math.pow(1 - clamp(x), 3);
  const easeInOutCubic = (x) => {
    const t = clamp(x);
    return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
  };
  // Deterministik yay (spring) + vurus (beatPulse) yardimcilari (GSAP yoksa da birebir calisir)
  const springProgress = (x, stiffness = 12, damping = 0.72) => {
    const t = clamp(x);
    if (t <= 0) return 0;
    if (t >= 1) return 1;
    const decay = Math.exp(-damping * stiffness * t);
    const omega = stiffness * Math.sqrt(Math.max(0.05, 1 - damping * damping));
    return clamp(1 - decay * Math.cos(omega * t), 0, 1.12);
  };
  const beatPulse = (timeSec, beats = CFG.beats || [], windowSec = 0.16) => {
    if (!Array.isArray(beats) || !beats.length) return 0;
    let peak = 0;
    for (let i = 0; i < beats.length; i++) {
      const dt = timeSec - beats[i];
      if (dt >= 0 && dt <= windowSec) {
        const v = 1 - dt / windowSec;
        if (v > peak) peak = v;
      }
    }
    return peak * peak;
  };

  function wrapLines(text, maxWidth, font, maxLines = 4) {
    if (!text) return [];
    ctx.font = font;
    const words = String(text).split(/\\s+/).filter(Boolean);
    const lines = [];
    let cur = '';
    for (const w of words) {
      const test = cur ? cur + ' ' + w : w;
      if (ctx.measureText(test).width <= maxWidth) {
        cur = test;
      } else {
        if (cur) lines.push(cur);
        cur = w;
        if (lines.length >= maxLines - 1) break;
      }
    }
    if (cur && lines.length < maxLines) lines.push(cur);
    return lines;
  }

  function hexToRgba(hex, a) {
    const h = hex.replace('#', '');
    const r = parseInt(h.slice(0, 2), 16) || 0;
    const g = parseInt(h.slice(2, 4), 16) || 0;
    const b = parseInt(h.slice(4, 6), 16) || 0;
    return `rgba(${r},${g},${b},${a})`;
  }

  function formatTC(frame) {
    const totalSec = Math.floor(frame / FPS);
    const f = frame % FPS;
    const s = totalSec % 60;
    const m = Math.floor(totalSec / 60) % 60;
    const p2 = (n) => String(n).padStart(2, '0');
    return `${p2(m)}:${p2(s)}:${p2(f)}`;
  }

  function drawGrid(step, alpha) {
    ctx.save();
    ctx.strokeStyle = hexToRgba(CFG.colors.muted, alpha);
    ctx.lineWidth = Math.max(1, 1 * S);
    ctx.beginPath();
    for (let x = 0; x <= W; x += step) { ctx.moveTo(x + 0.5, 0); ctx.lineTo(x + 0.5, H); }
    for (let y = 0; y <= H; y += step) { ctx.moveTo(0, y + 0.5); ctx.lineTo(W, y + 0.5); }
    ctx.stroke();
    ctx.restore();
  }

  function drawCornerMarks(pad, len, alpha) {
    ctx.save();
    ctx.strokeStyle = hexToRgba(CFG.colors.accent, alpha);
    ctx.lineWidth = Math.max(1, 1.5 * S);
    const corners = [
      [pad, pad, 1, 1], [W - pad, pad, -1, 1],
      [pad, H - pad, 1, -1], [W - pad, H - pad, -1, -1],
    ];
    for (const [x, y, dx, dy] of corners) {
      ctx.beginPath();
      ctx.moveTo(x, y + dy * len);
      ctx.lineTo(x, y);
      ctx.lineTo(x + dx * len, y);
      ctx.stroke();
    }
    ctx.restore();
  }

  function drawPafta(frame, p) {
    const { accent, fg, muted } = CFG.colors;
    clearBg();

    if (!IS_OVERLAY) {
      drawGrid(40 * S, 0.05);
      drawGrid(160 * S, 0.11);
    }

    const pad = 72 * S;
    drawCornerMarks(pad, 24 * S, 0.75 * easeOutCubic(p * 4));

    // Animated isometric drafting wireframe on the right
    const isoReveal = easeOutCubic(clamp((p - 0.08) / 0.45));
    const cx = W * 0.74;
    const cy = H * 0.50;
    const r = 210 * S;
    ctx.save();
    ctx.translate(cx, cy);
    const drift = Math.sin(p * Math.PI * 2) * 8 * S;
    ctx.translate(0, drift);
    for (let layer = 0; layer < 3; layer++) {
      const ly = (layer - 1) * 70 * S * isoReveal;
      const a = clamp(isoReveal * 1.4 - layer * 0.25, 0, 1);
      ctx.strokeStyle = layer === 1 ? hexToRgba(accent, 0.9 * a) : hexToRgba(muted, 0.45 * a);
      ctx.fillStyle = layer === 1 ? hexToRgba(accent, 0.08 * a) : 'transparent';
      ctx.lineWidth = (layer === 1 ? 2 : 1.2) * S;
      ctx.beginPath();
      ctx.moveTo(0, ly - r * 0.52);
      ctx.lineTo(r * 0.9, ly);
      ctx.lineTo(0, ly + r * 0.52);
      ctx.lineTo(-r * 0.9, ly);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
    }
    // Vertical structural axes
    ctx.strokeStyle = hexToRgba(accent, 0.35 * isoReveal);
    ctx.setLineDash([6 * S, 6 * S]);
    for (const [vx, vy] of [[0, -r * 0.52], [r * 0.9, 0], [0, r * 0.52], [-r * 0.9, 0]]) {
      ctx.beginPath();
      ctx.moveTo(vx, vy - 70 * S * isoReveal);
      ctx.lineTo(vx, vy + 70 * S * isoReveal);
      ctx.stroke();
    }
    ctx.setLineDash([]);
    ctx.restore();

    // Left typographic column
    const leftX = pad + 24 * S;
    const maxW = W * 0.50;
    const e1 = easeOutCubic(clamp(p / 0.22));
    const e2 = easeOutCubic(clamp((p - 0.12) / 0.28));

    ctx.fillStyle = accent;
    ctx.font = `600 ${Math.round(18 * S)}px ${MONO}`;
    ctx.fillText(CFG.etiket, leftX, pad + 72 * S);

    ctx.fillStyle = accent;
    ctx.fillRect(leftX, pad + 92 * S, 120 * S * e1, 3 * S);

    ctx.save();
    ctx.globalAlpha = e1;
    ctx.fillStyle = fg;
    const titleFont = `700 ${Math.round(64 * S)}px ${SANS}`;
    const titleLines = wrapLines(CFG.baslik, maxW, titleFont, 3);
    ctx.font = titleFont;
    let ty = pad + 178 * S + (1 - e1) * 24 * S;
    for (const line of titleLines) {
      ctx.fillText(line, leftX, ty);
      ty += 76 * S;
    }
    ctx.restore();

    ctx.save();
    ctx.globalAlpha = e2;
    ctx.fillStyle = muted;
    const bodyFont = `400 ${Math.round(28 * S)}px ${SANS}`;
    const bodyLines = wrapLines(CFG.aciklama, maxW, bodyFont, 4);
    ctx.font = bodyFont;
    let by = ty + 24 * S + (1 - e2) * 18 * S;
    for (const line of bodyLines) {
      ctx.fillText(line, leftX, by);
      by += 40 * S;
    }
    ctx.restore();

    // Bottom technical status bar
    const barY = H - pad - 24 * S;
    ctx.fillStyle = hexToRgba(muted, 0.2);
    ctx.fillRect(leftX, barY, W - pad * 2 - 48 * S, 3 * S);
    ctx.fillStyle = accent;
    ctx.fillRect(leftX, barY, (W - pad * 2 - 48 * S) * p, 3 * S);

    ctx.fillStyle = muted;
    ctx.font = `500 ${Math.round(16 * S)}px ${MONO}`;
    ctx.fillText(`${CFG.film.toUpperCase()}  |  PAFTA  |  ${W}x${H} @ ${FPS}FPS  |  REC.709`, leftX, barY - 14 * S);
    const tc = `${formatTC(frame)}  [${String(frame + 1).padStart(4, '0')}/${String(FRAMES).padStart(4, '0')}]`;
    const tcW = ctx.measureText(tc).width;
    ctx.fillText(tc, W - pad - 24 * S - tcW, barY - 14 * S);
  }

  function drawBaslik(frame, p) {
    const { accent, fg, muted } = CFG.colors;
    clearBg();
    if (!IS_OVERLAY) drawGrid(120 * S, 0.04);

    const fade = p < 0.12 ? easeOutCubic(p / 0.12) : (p > 0.88 ? easeOutCubic((1 - p) / 0.12) : 1);
    const rule = easeInOutCubic(clamp(p / 0.35));

    ctx.save();
    ctx.globalAlpha = fade;
    ctx.textAlign = 'center';

    ctx.fillStyle = accent;
    ctx.font = `600 ${Math.round(20 * S)}px ${MONO}`;
    ctx.fillText(CFG.etiket, W / 2, H * 0.38);

    const titleFont = `700 ${Math.round(82 * S)}px ${SANS}`;
    const titleLines = wrapLines(CFG.baslik, W * 0.78, titleFont, 2);
    ctx.font = titleFont;
    ctx.fillStyle = fg;
    let y = H * 0.49;
    for (const line of titleLines) {
      ctx.fillText(line, W / 2, y);
      y += 94 * S;
    }

    const rw = 260 * S * rule;
    ctx.fillStyle = accent;
    ctx.fillRect(W / 2 - rw / 2, y - 48 * S, rw, 3 * S);

    const subFont = `400 ${Math.round(28 * S)}px ${SANS}`;
    const subLines = wrapLines(CFG.aciklama, W * 0.70, subFont, 3);
    ctx.font = subFont;
    ctx.fillStyle = muted;
    let sy = y + 8 * S;
    for (const line of subLines) {
      ctx.fillText(line, W / 2, sy);
      sy += 40 * S;
    }
    ctx.restore();
  }

  // Yazi bindirmesi: sol ya da sag ucte birde, etiketsiz; baslik harf harf oturur, amber cizgi uzar,
  // alt satir daktilo gibi yazilir, plan sonunda solar. Yapinin ustune binmez (orta bos kalir).
  function drawYazi(frame) {
    const y = CFG.yazi || { baslik: CFG.baslik, alt: CFG.aciklama, konum: 'sol' };
    const t = frame / FPS;
    const sure = FRAMES / FPS;
    const sag = y.konum === 'sag';
    const x0 = sag ? W * 0.935 : W * 0.065;
    const maxW = W * 0.27;
    const BASLIK_FONT = "'Space Grotesk', " + SANS;
    const ALT_FONT = "'IBM Plex Mono', " + MONO;
    ctx.clearRect(0, 0, W, H);

    // Baslik boyutu: en uzun sozcuk kenar genisligine sigana kadar kuculur
    let boy = 96 * S;
    let satirlar = [];
    for (; boy >= 40 * S; boy -= 4 * S) {
      const f = `700 ${Math.round(boy)}px ${BASLIK_FONT}`;
      satirlar = wrapLines(y.baslik, maxW, f, 4);
      ctx.font = f;
      if (satirlar.length <= 3 && satirlar.every((s) => ctx.measureText(s).width <= maxW)) break;
    }
    const baslikFont = `700 ${Math.round(boy)}px ${BASLIK_FONT}`;
    const satirH = boy * 1.08;
    const altFont = `500 ${Math.round(27 * S)}px ${ALT_FONT}`;
    const altSatirlar = y.alt ? wrapLines(y.alt, maxW, altFont, 4) : [];
    const altH = 40 * S;
    const blokH = satirlar.length * satirH + (altSatirlar.length ? 46 * S + altSatirlar.length * altH : 0);
    let yy = H * 0.5 - blokH / 2 + boy * 0.82;

    const cikis = 1 - easeInOutCubic(clamp((t - (sure - 0.55)) / 0.5));
    ctx.save();
    ctx.globalAlpha = cikis;
    ctx.textAlign = 'left';
    ctx.textBaseline = 'alphabetic';
    ctx.shadowColor = 'rgba(4, 10, 18, 0.55)';   // okunurluk icin koyu golge (parlama degil)
    ctx.shadowBlur = 10 * S;
    ctx.shadowOffsetY = 2 * S;

    const HARF_ARA = 0.035, HARF_SURE = 0.45, BASLA = 0.25;
    let harfNo = 0;
    ctx.font = baslikFont;
    for (const satir of satirlar) {
      const genis = ctx.measureText(satir).width;
      const sx = sag ? x0 - genis : x0;
      for (let i = 0; i < satir.length; i++) {
        const ch = satir[i];
        if (ch !== ' ') {
          const e = easeOutCubic((t - (BASLA + harfNo * HARF_ARA)) / HARF_SURE);
          if (e > 0) {
            ctx.globalAlpha = cikis * e;
            ctx.fillStyle = '#F3F6F9';
            ctx.fillText(ch, sx + ctx.measureText(satir.slice(0, i)).width, yy + (1 - e) * 26 * S);
          }
        }
        harfNo++;
      }
      yy += satirH;
    }
    ctx.globalAlpha = cikis;

    // Amber cizgi
    const cizgiT = BASLA + harfNo * HARF_ARA * 0.5;
    const cizgi = easeInOutCubic((t - cizgiT) / 0.6) * 132 * S;
    const cy = yy - satirH + boy * 0.42;
    ctx.shadowColor = 'rgba(4, 10, 18, 0.35)';
    ctx.fillStyle = '#E9A13B';
    ctx.fillRect(sag ? x0 - cizgi : x0, cy, cizgi, 3 * S);

    // Alt satir: daktilo
    if (altSatirlar.length) {
      const altT = BASLA + harfNo * HARF_ARA + 0.25;
      let gorunen = Math.floor((t - altT) / 0.024);
      ctx.font = altFont;
      ctx.fillStyle = '#CFDCE8';
      ctx.shadowColor = 'rgba(4, 10, 18, 0.55)';
      let ay = cy + 46 * S;
      for (const satir of altSatirlar) {
        if (gorunen <= 0) break;
        const parca = satir.slice(0, gorunen);
        const sx = sag ? x0 - ctx.measureText(satir).width : x0;
        ctx.fillText(parca, sx, ay);
        gorunen -= satir.length + 1;
        ay += altH;
      }
    }
    ctx.restore();
  }

  function drawVeri(frame, p) {
    const { accent, fg, muted } = CFG.colors;
    clearBg();
    if (!IS_OVERLAY) drawGrid(80 * S, 0.06);

    const pad = 96 * S;
    ctx.fillStyle = accent;
    ctx.font = `600 ${Math.round(18 * S)}px ${MONO}`;
    ctx.fillText(`${CFG.etiket}  ·  VERI AKISI`, pad, pad);

    const titleFont = `700 ${Math.round(52 * S)}px ${SANS}`;
    const tLines = wrapLines(CFG.baslik, W - pad * 2, titleFont, 2);
    ctx.font = titleFont;
    ctx.fillStyle = fg;
    let y = pad + 72 * S;
    for (const l of tLines) { ctx.fillText(l, pad, y); y += 62 * S; }

    // Deterministic charts (JSON-driven via CFG.veri & CFG.veri_tur)
    const rows = Array.isArray(CFG.veri) && CFG.veri.length
      ? CFG.veri
      : [
          { etiket: 'METRIK 01', deger: 0.82, birim: '' },
          { etiket: 'METRIK 02', deger: 0.68, birim: '' },
          { etiket: 'METRIK 03', deger: 0.91, birim: '' },
        ];
    const pulse = beatPulse(frame / FPS);
    const chartTop = y + 48 * S;
    const chartH = Math.max(200 * S, H - chartTop - pad - 96 * S);
    const chartW = W - pad * 2;
    const veriTur = CFG.veri_tur || 'bar';

    function drawVeriCizgi() {
      const denom = Math.max(1, rows.length - 1);
      const pts = rows.map((row, idx) => ({
        x: pad + (rows.length === 1 ? chartW * 0.5 : (idx / denom) * chartW),
        y: chartTop + chartH - clamp(Number(row.deger) || 0) * chartH * 0.85,
        row,
      }));
      const vis = clamp(springProgress(p * 1.15), 0, 1);
      const maxX = pad + chartW * vis;
      ctx.save();
      ctx.beginPath();
      ctx.rect(pad - 20 * S, chartTop - 20 * S, chartW * vis + 40 * S, chartH + 80 * S);
      ctx.clip();
      ctx.beginPath();
      pts.forEach((pt, idx) => { if (idx === 0) ctx.moveTo(pt.x, pt.y); else ctx.lineTo(pt.x, pt.y); });
      ctx.strokeStyle = accent;
      ctx.lineWidth = (4 + pulse * 2) * S;
      ctx.stroke();
      pts.forEach((pt) => {
        if (pt.x > maxX + 4 * S) return;
        ctx.fillStyle = accent;
        ctx.beginPath();
        ctx.arc(pt.x, pt.y, (6 + pulse * 3) * S, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = muted;
        ctx.font = `600 ${Math.round(18 * S)}px ${MONO}`;
        ctx.fillText(String(pt.row.etiket || ''), pt.x - 24 * S, chartTop + chartH + 34 * S);
      });
      ctx.restore();
    }

    function drawVeriKpi() {
      const cols = Math.min(4, Math.max(1, rows.length));
      const gap = 24 * S;
      const cardW = (chartW - gap * (cols - 1)) / cols;
      const cardH = Math.min(260 * S, chartH);
      for (let idx = 0; idx < cols; idx++) {
        const row = rows[idx];
        const prog = clamp(springProgress((p - idx * 0.08) / 0.5), 0, 1);
        const cx = pad + idx * (cardW + gap);
        ctx.fillStyle = hexToRgba(muted, 0.12);
        ctx.fillRect(cx, chartTop, cardW, cardH);
        ctx.fillStyle = accent;
        ctx.fillRect(cx, chartTop, cardW * prog, 4 * S);
        ctx.fillStyle = fg;
        ctx.font = `700 ${Math.round((56 + pulse * 4) * S)}px ${SANS}`;
        const valText = row.birim && prog >= 0.98 ? String(row.birim) : `${Math.round(clamp(Number(row.deger) || 0) * prog * 100)}%`;
        ctx.fillText(valText, cx + 24 * S, chartTop + 120 * S);
        ctx.fillStyle = muted;
        ctx.font = `600 ${Math.round(18 * S)}px ${MONO}`;
        ctx.fillText(String(row.etiket || ''), cx + 24 * S, chartTop + 175 * S);
      }
    }

    function drawVeriZaman() {
      const cy = chartTop + chartH * 0.48;
      const prog = clamp(springProgress(p * 1.1), 0, 1);
      ctx.strokeStyle = hexToRgba(muted, 0.35);
      ctx.lineWidth = 3 * S;
      ctx.beginPath();
      ctx.moveTo(pad, cy);
      ctx.lineTo(pad + chartW, cy);
      ctx.stroke();
      ctx.strokeStyle = accent;
      ctx.beginPath();
      ctx.moveTo(pad, cy);
      ctx.lineTo(pad + chartW * prog, cy);
      ctx.stroke();
      const denom = Math.max(1, rows.length - 1);
      rows.forEach((row, idx) => {
        const nx = pad + (rows.length === 1 ? chartW * 0.5 : (idx / denom) * chartW);
        if (nx > pad + chartW * prog + 2 * S) return;
        ctx.fillStyle = accent;
        ctx.beginPath();
        ctx.arc(nx, cy, (9 + pulse * 3) * S, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = fg;
        ctx.font = `700 ${Math.round(20 * S)}px ${MONO}`;
        ctx.fillText(String(row.etiket || ''), nx - 32 * S, cy - 28 * S);
        ctx.fillStyle = muted;
        ctx.font = `500 ${Math.round(18 * S)}px ${SANS}`;
        ctx.fillText(String(row.birim || `${Math.round(clamp(Number(row.deger) || 0) * 100)}%`), nx - 32 * S, cy + 40 * S);
      });
    }

    if (veriTur === 'cizgi') {
      drawVeriCizgi();
    } else if (veriTur === 'kpi') {
      drawVeriKpi();
    } else if (veriTur === 'zaman') {
      drawVeriZaman();
    } else {
      const barW = W - pad * 2 - 220 * S;
      const baseY = y + 54 * S;
      const stepY = Math.min(96, Math.floor(420 / Math.max(1, rows.length))) * S;
      let peakIdx = 0;
      for (let i = 1; i < rows.length; i++) {
        if ((rows[i].deger || 0) > (rows[peakIdx].deger || 0)) peakIdx = i;
      }
      for (let idx = 0; idx < rows.length; idx++) {
        const row = rows[idx];
        const rowY = baseY + idx * stepY;
        const prog = clamp(springProgress((p - idx * 0.09) / 0.45), 0, 1);
        const val = clamp(Number(row.deger) || 0) * prog;

        ctx.fillStyle = muted;
        ctx.font = `600 ${Math.round(20 * S)}px ${MONO}`;
        ctx.fillText(String(row.etiket || ''), pad, rowY);

        const bx = pad + 210 * S;
        ctx.fillStyle = hexToRgba(muted, 0.16);
        ctx.fillRect(bx, rowY - 22 * S, barW, 28 * S);
        ctx.fillStyle = idx === peakIdx ? accent : hexToRgba(accent, 0.72);
        ctx.fillRect(bx, rowY - 22 * S, barW * val, 28 * S);

        ctx.fillStyle = fg;
        ctx.font = `700 ${Math.round(20 * S)}px ${MONO}`;
        const valText = row.birim && prog >= 0.99 ? String(row.birim) : `${Math.round(val * 100)}%`;
        ctx.fillText(valText, bx + barW * val + 14 * S, rowY);
      }
    }

    const capFont = `400 ${Math.round(24 * S)}px ${SANS}`;
    const capLines = wrapLines(CFG.aciklama, W - pad * 2, capFont, 2);
    ctx.font = capFont;
    ctx.fillStyle = muted;
    let cy = H - pad - 44 * S;
    for (const l of capLines) { ctx.fillText(l, pad, cy); cy += 34 * S; }
  }

  function drawJenerik(frame, p) {
    const { accent, fg, muted } = CFG.colors;
    clearBg();

    const fade = p < 0.1 ? easeOutCubic(p / 0.1) : (p > 0.9 ? easeOutCubic((1 - p) / 0.1) : 1);
    const scroll = H * 0.68 - p * H * 0.36;

    ctx.save();
    ctx.globalAlpha = fade;
    ctx.textAlign = 'center';

    ctx.fillStyle = accent;
    ctx.font = `600 ${Math.round(20 * S)}px ${MONO}`;
    ctx.fillText(CFG.film.toUpperCase(), W / 2, scroll - 64 * S);

    const titleFont = `700 ${Math.round(64 * S)}px ${SANS}`;
    const tLines = wrapLines(CFG.baslik, W * 0.75, titleFont, 2);
    ctx.font = titleFont;
    ctx.fillStyle = fg;
    let y = scroll;
    for (const l of tLines) { ctx.fillText(l, W / 2, y); y += 76 * S; }

    ctx.fillStyle = hexToRgba(accent, 0.65);
    ctx.fillRect(W / 2 - 90 * S, y - 34 * S, 180 * S, 2 * S);

    const subFont = `400 ${Math.round(26 * S)}px ${SANS}`;
    const sLines = wrapLines(CFG.aciklama, W * 0.68, subFont, 4);
    ctx.font = subFont;
    ctx.fillStyle = muted;
    let sy = y + 18 * S;
    for (const l of sLines) { ctx.fillText(l, W / 2, sy); sy += 38 * S; }
    ctx.restore();
  }

  function render(frameIndex) {
    const f = clamp(Math.round(frameIndex), 0, Math.max(0, FRAMES - 1));
    const p = FRAMES > 1 ? f / (FRAMES - 1) : 1;
    if (CFG.sablon === 'yazi') drawYazi(f);
    else if (CFG.sablon === 'baslik') drawBaslik(f, p);
    else if (CFG.sablon === 'veri') drawVeri(f, p);
    else if (CFG.sablon === 'jenerik') drawJenerik(f, p);
    else drawPafta(f, p);
  }

  // Yazi bindirmesinde gomulu yazi tipleri yuklenmeden kare cizilmez (yoksa sistem yazi tipiyle cikar)
  const fontlar = (CFG.sablon === 'yazi' && document.fonts)
    ? Promise.all([document.fonts.load("700 80px 'Space Grotesk'"), document.fonts.load("500 28px 'IBM Plex Mono'")]).catch(() => null)
    : Promise.resolve();

  window.READY = fontlar.then(() => {
    render(0);
    return {
      frames: FRAMES,
      fps: FPS,
      width: W,
      height: H,
      renderer: 'canvas2d-sinema-kod',
    };
  });

  window.captureFrame = function (i, mime, quality) {
    render(i);
    return canvas.toDataURL(mime || 'image/png', quality ?? 0.95);
  };

  window.addEventListener('message', (e) => {
    if (e && e.data && e.data.type === 'seek' && typeof e.data.frame === 'number') {
      render(e.data.frame);
    }
  });
})();
</script>
</body>
</html>
"""


def pafta_uret(mp4_yol, jpg_yol, kare):
    """Dailies icin 4x2 kontakt paftasi uretir (hata olursa akisi durdurmaz)."""
    adim = max(1, kare // 8)
    jpg_yol.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-v", "error", "-y", "-i", str(mp4_yol),
            "-vf", f"select='not(mod(n\\,{adim}))',scale=320:-2,tile=4x2",
            "-frames:v", "1", "-q:v", "3", str(jpg_yol),
        ],
        capture_output=True,
        check=False,
    )


def planlari_sec(sl, plan_arg=None):
    tum = sl.get("shots", [])
    if plan_arg:
        ids = [x.strip() for x in str(plan_arg).split(",") if x.strip()]
        by_id = {s.get("id"): s for s in tum}
        eksik = [i for i in ids if i not in by_id]
        if eksik:
            raise ValueError(f"shotlist.json'da bulunamayan plan(lar): {', '.join(eksik)}")
        return [by_id[i] for i in ids]
    return [s for s in tum if str(s.get("engine") or "").strip().lower() == "kod"]


def _motor_sablon_denetle(shots, motorlar, film, a):
    """Secmeli motorlarin sinirlari: bindirme yalniz cinecode; HyperFrames 2B, Remotion baslik/jenerik."""
    secmeli = sorted({m for m in motorlar.values() if m != "cinecode"})
    if secmeli and a.overlay:
        raise ValueError(f"Bindirme (--overlay / --yazi) yalnız cinecode motoruyla üretilir; seçilen: {', '.join(secmeli)}")
    for s in shots:
        motor = motorlar[s["id"]]
        sablon = sablon_sec(s, film, a.sablon)
        if motor == "hyperframes" and not _kod_motor.hyperframes_sablon_destekli(sablon):
            raise ValueError(
                f"{s['id']}: HyperFrames köprüsü yalnız 2B şablonlarda çalışır "
                f"({', '.join(_kod_motor.HYPERFRAMES_SABLONLAR)}); {sablon} için cinecode kullanın."
            )
        if motor == "remotion" and not _kod_motor.remotion_sablon_destekli(sablon):
            raise ValueError(
                f"{s['id']}: Remotion yalnız baslik ve jenerik şablonlarını destekler; {sablon} için cinecode kullanın."
            )


def _secmeli_is(s, kayit, motor, film, kod_dir, mp4_yol, fps):
    """HyperFrames/Remotion icin kayit alanlarini ve komutu doldurur; (girdi yolu, calisma klasoru) doner."""
    sid = s["id"]
    if motor == "hyperframes":
        girdi = kod_dir / f"_hf_{sid}.html"
        komut, cwd = _kod_motor.komut_uret("hyperframes", html_yol=girdi, cikti=mp4_yol, fps=fps)
        kayit["html"] = str(girdi.relative_to(film))
    else:
        girdi = kod_dir / f"_remotion_{sid}.json"
        komut, cwd = _kod_motor.komut_uret("remotion", sablon=kayit["sablon"], cikti=mp4_yol, props_yol=girdi)
        kayit["html"] = None
        kayit["props"] = str(girdi.relative_to(film))
    kayit["komut"] = komut
    kayit["calisma_klasoru"] = str(cwd)
    return girdi


def _secmeli_girdi_yaz(s, kayit, girdi, ozel_html, film_ad, w, h, fps, cont, film):
    """Secmeli motorun girdisini (sarili HTML ya da props JSON) yazar ve icerigi doner."""
    if kayit["motor"] == "remotion":
        props = _kod_motor.remotion_props(s, film_ad, kayit["sablon"], w, h, fps, cont)
        icerik = json.dumps(props, ensure_ascii=False, indent=1)
    else:
        if kayit["kaynak"] == "ozel":
            ham = ozel_html.read_text(encoding="utf-8", errors="replace")
        else:
            ham = html_uret(s, film_ad, kayit["sablon"], w, h, fps, cont, film_dir=film)
        sure = max(0.5, float(s.get("duration_s") or 4.0))
        icerik = _kod_motor.sarmala_hyperframes(ham, w, h, fps, sure, kimlik=f"kod-{s['id']}")
    girdi.write_text(icerik, encoding="utf-8")
    return icerik


def _sonuc_yaz(rapor, as_json):
    if as_json:
        print(json.dumps(rapor, ensure_ascii=False, indent=2))
        return
    print(
        f"Film: {rapor['film']} | motor: kod ({rapor['motor']}) | boyut: {rapor['boyut']} @ {rapor['fps']} fps "
        f"| sablon: {rapor['sablon']} | durum: {rapor['durum']}"
    )
    for u in rapor.get("uyarilar") or []:
        print(f"UYARI: {u}", file=sys.stderr)
    if rapor.get("mesaj"):
        print(rapor["mesaj"])
    for p in rapor.get("planlar") or []:
        print(
            f"- {p['shot_id']} -> {p['take']} ({p['kare']} kare, {p['sure_sn']} sn, "
            f"kaynak={p['kaynak']}, sablon={p['sablon']}) [{p['durum']}]"
        )
        if rapor["dry_run"] and p.get("komut"):
            print("    $ " + " ".join(p["komut"]))


def serbest_kayitli_mi(kod_dir, sid):
    """Plan serbest katmandan mi (03_previz/kod/serbest/<plan>.json koken kaydi var mi)?"""
    return (Path(kod_dir) / "serbest" / f"{sid}.json").is_file()


def serbest_plani_mi(kod_dir, shot):
    """Serbest plan: koken kaydi ya da modul var, ya da shotlist `kod_mod: serbest` diyor (M2: kayit silinse de).
    Serbest planin HTML'i her render'da denetlenmis modulden kurulur; elle konmus HTML kullanilmaz."""
    sid = shot["id"]
    serbest = Path(kod_dir) / "serbest"
    return serbest_kayitli_mi(kod_dir, sid) or (serbest / f"{sid}.mjs").is_file() or shot.get("kod_mod") == "serbest"


def calistir(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv and argv[0] in ALT_KOMUTLAR:
        import _kod_alt
        return _kod_alt.calistir(argv)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("film", help="film klasoru (Filmler/<slug>)")
    ap.add_argument("--plan", help="belirli plan id'si (virgulle birden fazla verilebilir)")
    ap.add_argument("--dry-run", action="store_true", help="Chrome/FFmpeg calistirmadan plani goster")
    ap.add_argument("--size", default=None, help="cikti boyutu (varsayilan shotlist oranina gore: 16:9->1920x1080, 9:16->1080x1920)")
    ap.add_argument("--fps", type=int, default=24, help="kare hizi (varsayilan 24)")
    ap.add_argument("--sablon", choices=SABLONLAR, default=None, help="hazir Canvas 2D sablonu (varsayilan pafta)")
    ap.add_argument("--overlay", action="store_true",
                    help="saydam RGBA PNG sekansi uret (03_previz/kod/overlays/<shot_id>/%%06d.png)")
    ap.add_argument("--yazi", action="store_true",
                    help="yalniz `yazi` alani olan planlar icin kinetik yazi bindirmesi uret (--overlay'i de acar)")
    ap.add_argument("--workers", type=int, default=0,
                    help="capture.mjs paralel isci sayisi (0=otomatik: 2D->2, 3B WebGL2->1)")
    ap.add_argument("--verify", action="store_true",
                    help="capture.mjs determinizm dogrulamasini ac (--verify)")
    ap.add_argument("--codec", choices=KOD_CODECLER, default="h264",
                    help="cikti kodegi (h264 | hevc10 10-bit LOOK=0 | prores4444 saydam alpha)")
    ap.add_argument("--gorsel-dogrula", action="store_true",
                    help="uretilen video uzerinde bos kare / patlama / temporal flicker QA kapisi calistir")
    ap.add_argument("--motor", choices=_kod_motor.KOD_MOTORLARI, default=None,
                    help="kod motoru (varsayilan: plan/proje kod_motoru, yoksa cinecode). "
                         "hyperframes ve remotion secmelidir; remotion yalniz baslik/jenerik ve yonetmen lisans onayiyla")
    ap.add_argument("--json", dest="as_json", action="store_true", help="JSON cikti")
    a = ap.parse_args(argv)
    if a.yazi:
        a.overlay = True

    if a.fps <= 0:
        print(f"HATA: --fps pozitif tam sayi olmali: {a.fps}", file=sys.stderr)
        return 2

    film = _ortak.film_yolu(a.film)
    sl_yol = film / "03_previz" / "shotlist.json"
    if not sl_yol.exists():
        print(f"HATA: shotlist.json bulunamadi: {sl_yol}", file=sys.stderr)
        return 2
    sl = json.loads(sl_yol.read_text(encoding="utf-8"))
    oran = str(sl.get("aspect") or sl.get("aspect_ratio") or "16:9").strip()
    varsayilan_boyut = ORAN_BOYUT.get(oran, "1920x1080")
    try:
        width, height = boyut_coz(a.size or varsayilan_boyut)
    except ValueError as e:
        print(f"HATA: {e}", file=sys.stderr)
        return 2
    cont_yol = film / "continuity.json"
    cont = json.loads(cont_yol.read_text(encoding="utf-8")) if cont_yol.exists() else {}

    try:
        shots = planlari_sec(sl, a.plan)
    except ValueError as e:
        print(f"HATA: {e}", file=sys.stderr)
        return 2

    if a.yazi:
        shots = [s for s in shots if yazi_coz(s)]

    try:
        motor_genel = _kod_motor.motor_sec({}, a.motor, sl)
        motorlar = {s["id"]: _kod_motor.motor_sec(s, a.motor, sl) for s in shots}
        _motor_sablon_denetle(shots, motorlar, film, a)
    except ValueError as e:
        print(f"HATA: {e}", file=sys.stderr)
        return 2
    hazirlik = {m: _kod_motor.motor_hazir(m, film) for m in {motor_genel, *motorlar.values()}}

    cap = capture_bul()
    node = node_bul()
    varsayilan_sablon = YAZI_SABLON if a.yazi else (a.sablon or "pafta")
    uyarilar = []
    if not cap:
        uyarilar.append(
            "cinecode capture.mjs bulunamadi (CINECODE_CAPTURE veya ~/.claude/skills/cinecode/scripts/capture.mjs). "
            "Kod motoru istege baglidir; kurulumdan sonra tekrar deneyin."
        )
    if not node:
        uyarilar.append("node bulunamadi (Node 22+ gerekir).")
    if ({"mimari", "sahne3d", "tarif"} & {a.sablon, *(sablon_sec(s, film, a.sablon) for s in shots)}) and not _kod_mimari.three_yolu():
        uyarilar.append(f"three.js sablonu icin three.js yok: {_kod_mimari.THREE_KOK} (depo kokunde npm install).")
    for m in sorted({*motorlar.values()} - {"cinecode"}):
        if not hazirlik[m][0]:
            uyarilar.append(hazirlik[m][1])

    rapor = {
        "film": sl.get("film") or film.name,
        "durum": "dry-run" if a.dry_run else "tamam",
        "dry_run": bool(a.dry_run),
        "overlay": bool(a.overlay),
        "boyut": f"{width}x{height}",
        "genislik": width,
        "yukseklik": height,
        "fps": a.fps,
        "codec": a.codec,
        "sablon": varsayilan_sablon,
        "capture_bulundu": bool(cap),
        "capture_yolu": str(cap) if cap else None,
        "motor": motor_genel,
        "motor_hazir": hazirlik[motor_genel][0],
        "motor_neden": hazirlik[motor_genel][1],
        "uyarilar": uyarilar,
        "planlar": [],
    }

    if not shots:
        rapor["durum"] = "bos"
        rapor["mesaj"] = ("`yazi` alani olan plan bulunamadi." if a.yazi else
                          "engine='kod' olan plan bulunamadi. Belirli bir plan icin --plan <shot_id> kullanin.")
        _sonuc_yaz(rapor, a.as_json)
        return 0

    kod_dir = film / "03_previz" / "kod"
    overlays_dir = kod_dir / "overlays"
    takes_dir = film / "04_cekim" / "takes"
    sheets_dir = film / "04_cekim" / "sheets"

    is_listesi = []
    for s in shots:
        sid = s["id"]
        motor = motorlar[sid]
        sablon = sablon_sec(s, film, a.sablon)
        if a.yazi:
            sablon = YAZI_SABLON
        sure = max(0.5, float(s.get("duration_s") or 4.0))
        kare = max(1, round(sure * a.fps))

        serbest_kayit = serbest_plani_mi(kod_dir, s)
        three_is = sablon in _GPU_SABLONLAR or serbest_kayit
        isci = a.workers if a.workers > 0 else (1 if three_is else 2)
        ek_bayrak = ["--workers", str(isci)] + (["--verify"] if a.verify else [])
        if (serbest_kayit or sablon == "tarif") and _kod_runtime.CHROME_EK_BAYRAK:
            ek_bayrak += ["--flags", _kod_runtime.CHROME_EK_BAYRAK]

        if a.overlay:
            ozel_html = kod_dir / f"{sid}_overlay.html"
            if serbest_kayit:
                # Serbest planin bindirmesi denetlenmis modulden overlay=True host HTML'iyle kurulur.
                kaynak = "serbest"
                html_yol = kod_dir / f"_oto_{sid}_overlay.html"
            elif ozel_html.is_file():
                kaynak = "ozel"
                html_yol = ozel_html
            else:
                kaynak = "sablon"
                html_yol = kod_dir / f"_oto_{sid}_overlay.html"
            ov_dir = overlays_dir / sid
            komut = [
                node or "node",
                str(cap) if cap else "<capture.mjs>",
                "--url", str(html_yol),
                "--out", str(ov_dir),
                "--format", "png",
                "--fresh",
                *ek_bayrak,
            ]
            kayit = {
                "shot_id": sid,
                "take": f"{sid}__overlay",
                "overlay": True,
                "motor": motor,
                "motor_hazir": hazirlik[motor][0],
                "codec": a.codec,
                "sablon": sablon,
                "kaynak": kaynak,
                "html": str(html_yol.relative_to(film)),
                "cikti_klasor": str(ov_dir.relative_to(film)),
                "cikti_mp4": None,
                "pafta_jpg": None,
                "sure_sn": round(sure, 3),
                "kare": kare,
                "komut": komut,
                "durum": "planlandi",
            }
            rapor["planlar"].append(kayit)
            is_listesi.append((s, kayit, html_yol, ov_dir, None, 0))
        else:
            ozel_html = kod_dir / f"{sid}.html"
            if serbest_kayit:
                # I4: istenen boyut/fps ile her render'da yeniden kurulur ve bir sonraki sefer icin yazilir.
                kaynak = "serbest"
                html_yol = ozel_html
            elif ozel_html.is_file():
                kaynak = "ozel"
                html_yol = ozel_html
            else:
                kaynak = "sablon"
                html_yol = kod_dir / f"_oto_{sid}.html"

            take_ad, seed_no = siradaki_take(takes_dir, sid)
            mp4_yol = takes_dir / f"{take_ad}.mp4"
            jpg_yol = sheets_dir / f"{take_ad}.jpg"
            komut = [
                node or "node",
                str(cap) if cap else "<capture.mjs>",
                "--url", str(html_yol),
                "--video", str(mp4_yol),
                "--crf", "17",
                "--maxrate", "0",
                *ek_bayrak,
            ]
            kayit = {
                "shot_id": sid,
                "take": take_ad,
                "overlay": False,
                "motor": motor,
                "motor_hazir": hazirlik[motor][0],
                "codec": a.codec,
                "sablon": sablon,
                "kaynak": kaynak,
                "html": str(html_yol.relative_to(film)),
                "cikti_mp4": str(mp4_yol.relative_to(film)),
                "pafta_jpg": str(jpg_yol.relative_to(film)),
                "sure_sn": round(sure, 3),
                "kare": kare,
                "komut": komut,
                "durum": "planlandi",
            }
            if motor != "cinecode":
                html_yol = _secmeli_is(s, kayit, motor, film, kod_dir, mp4_yol, a.fps)
            rapor["planlar"].append(kayit)
            is_listesi.append((s, kayit, html_yol, mp4_yol, jpg_yol, seed_no))

    if a.dry_run:
        _sonuc_yaz(rapor, a.as_json)
        return 0

    eksik = []
    if "cinecode" in motorlar.values() and (not cap or not node):
        eksik.extend(uyarilar)
    eksik.extend(hazirlik[m][1] for m in sorted(set(motorlar.values()) - {"cinecode"}) if not hazirlik[m][0])
    if eksik:
        rapor["durum"] = "eksik_arac"
        rapor["mesaj"] = " ".join(dict.fromkeys(eksik))
        _sonuc_yaz(rapor, a.as_json)
        return 2

    kod_dir.mkdir(parents=True, exist_ok=True)
    if a.overlay:
        overlays_dir.mkdir(parents=True, exist_ok=True)
    else:
        takes_dir.mkdir(parents=True, exist_ok=True)
        sheets_dir.mkdir(parents=True, exist_ok=True)

    hatali = False
    sunucu = None
    if any(k["sablon"] == "sahne3d" and k["kaynak"] == "sablon" for _, k, _, _, _, _ in is_listesi):
        sunucu = _kod_asset_sunucu.YerelAssetSunucu().baslat()
    try:
        for s, kayit, html_yol, hedef_yol, jpg_yol, seed_no in is_listesi:
            if kayit["kaynak"] == "serbest" and not _kod_denetim.denetim_gecerli_mi(film, s["id"])[0]:
                kayit["durum"] = "denetim_gerekli"
                kayit["hata"] = DENETIM_GEREKLI_MESAJ
                hatali = True
                continue
            if kayit["kaynak"] == "serbest":
                icerik = _kod_runtime.serbest_html(s, film, kod_dir / "serbest" / f"{s['id']}.mjs", width, height, a.fps,
                                                   overlay=a.overlay)
                html_yol.write_text(icerik, encoding="utf-8")
            elif kayit["motor"] != "cinecode":
                icerik = _secmeli_girdi_yaz(
                    s, kayit, html_yol, kod_dir / f"{s['id']}.html", rapor["film"], width, height, a.fps, cont, film,
                )
            elif kayit["kaynak"] == "sablon":
                try:
                    icerik = html_uret(
                        s, rapor["film"], kayit["sablon"], width, height, a.fps, cont,
                        overlay=a.overlay, film_dir=film, asset_sunucu=sunucu,
                    )
                except (ValueError, FileNotFoundError) as e:
                    if kayit["sablon"] != "tarif":
                        raise
                    kayit["durum"] = "hata"
                    kayit["hata"] = str(e)[-500:]
                    hatali = True
                    continue
                html_yol.write_text(icerik, encoding="utf-8")
            else:
                icerik = html_yol.read_text(encoding="utf-8", errors="replace")
            ph = hashlib.sha1(icerik.encode("utf-8")).hexdigest()[:7]

            t0 = time.time()
            if kayit["motor"] == "cinecode":
                r = subprocess.run(kayit["komut"], capture_output=True, text=True)
            else:
                r = subprocess.run(kayit["komut"], capture_output=True, text=True, cwd=kayit["calisma_klasoru"])
            gecen = time.time() - t0
            if a.overlay:
                pngler = list(hedef_yol.glob("*.png")) if hedef_yol.is_dir() else []
                if r.returncode != 0 or not pngler:
                    kayit["durum"] = "hata"
                    kayit["hata"] = (r.stderr or r.stdout or f"capture.mjs cikis {r.returncode}")[-500:].strip()
                    hatali = True
                    continue
                kayit["kare_uretilen"] = len(pngler)
                if a.codec == "prores4444":
                    mov_yol = hedef_yol.with_suffix(".mov")
                    pr = subprocess.run(
                        codec_ffmpeg_args("prores4444", hedef_yol / "%06d.png", mov_yol, a.fps),
                        capture_output=True, text=True,
                    )
                    if pr.returncode != 0 or not mov_yol.is_file():
                        kayit["durum"] = "hata"
                        kayit["hata"] = (pr.stderr or pr.stdout or "prores4444 ffmpeg hatasi")[-500:].strip()
                        hatali = True
                        continue
                    kayit["cikti_mov"] = str(mov_yol.relative_to(film))
                kayit["durum"] = "tamam"
                continue

            if r.returncode != 0 or not hedef_yol.exists() or hedef_yol.stat().st_size == 0:
                kayit["durum"] = "hata"
                kayit["hata"] = (r.stderr or r.stdout or f"{kayit['motor']} cikis {r.returncode}")[-500:].strip()
                hatali = True
                continue

            if a.codec == "hevc10":
                tmp_hevc = hedef_yol.with_suffix(".hevc10.mp4")
                tr = subprocess.run(codec_ffmpeg_args("hevc10", hedef_yol, tmp_hevc, a.fps), capture_output=True, text=True)
                if tr.returncode != 0 or not tmp_hevc.is_file() or tmp_hevc.stat().st_size == 0:
                    tmp_hevc.unlink(missing_ok=True)
                    kayit["durum"] = "hata"
                    kayit["hata"] = (tr.stderr or tr.stdout or "hevc10 ffmpeg hatasi")[-500:].strip()
                    hatali = True
                    continue
                tmp_hevc.replace(hedef_yol)

            kapi_durum = "GECTI"
            if a.gorsel_dogrula:
                qa = _kod_dogrula.video_dogrula(hedef_yol, beklenen_boyut=(width, height))
                kayit["gorsel_qa"] = qa
                if not qa.get("ok"):
                    kapi_durum = "UYARI"

            pafta_uret(hedef_yol, jpg_yol, kayit["kare"])
            ck.take_log_yaz(
                film,
                {
                    "zaman": datetime.datetime.now().isoformat(timespec="seconds"),
                    "shot": kayit["shot_id"],
                    "katman": "kod",
                    "genislik": width,
                    "yukseklik": height,
                    "kare": kayit["kare"],
                    "seed": seed_no,
                    "prompt_hash": ph,
                    "baslangic_karesi": "",
                    "sure_sn": f"{gecen:.1f}",
                    "kapi": kapi_durum,
                    "gurultu": "0.00",
                    "orta_akis": "",
                    "take": kayit["take"],
                    "karar": "",
                    "not": f"motor=kod; sablon={kayit['sablon']}; kaynak={kayit['kaynak']}; codec={a.codec}"
                           + ("" if kayit["motor"] == "cinecode" else f"; kod_motoru={kayit['motor']}"),
                },
            )
            kayit["durum"] = "tamam"
    finally:
        if sunucu is not None:
            sunucu.kapat()

    if hatali:
        rapor["durum"] = "hata"
    _sonuc_yaz(rapor, a.as_json)
    return 1 if hatali else 0


def main():
    sys.exit(calistir())


if __name__ == "__main__":
    main()
