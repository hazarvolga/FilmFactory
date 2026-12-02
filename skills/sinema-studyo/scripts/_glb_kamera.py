"""Evrensel 3D GLB kamera ve Hunyuan3D-2.1-mlx (Image -> GLB) koprusu.

Her nesne icin elle Three.js semasi yazmak yerine:
1. Tek bir temiz gorselden yerel Hunyuan3D-2.1-mlx (Apple Silicon MLX) ile gercek 3D `.glb` mesh uretir.
2. Tek evrensel `_iskelet_glb.html` (Three.js GLTFLoader + headless Chrome) ile o `.glb` modeli
   her planin istedigi kamera acisindan (wide high, low 3/4, close-up, rear 3/4) sifir deformasyonla render eder.
"""
import base64
import json
import os
import subprocess
from pathlib import Path

import _iskelet

REPO_KOK = Path(__file__).resolve().parents[3]
HY3D_KOK = REPO_KOK / "vendor" / "hunyuan3d-mlx"
HY3D_PYTHON = HY3D_KOK / ".venv" / "bin" / "python"
SABLON_GLB = Path(__file__).resolve().parent / "_iskelet_glb.html"


class GlbHatasi(RuntimeError):
    """Hunyuan3D-2.1-mlx veya GLB kamera render hatasi."""


def hy3d_hazir():
    """(ok, neden): yerel Hunyuan3D-2.1-mlx ortamı kurulu mu?"""
    if not HY3D_KOK.is_dir():
        return False, f"Hunyuan3D-2.1-mlx yok ({HY3D_KOK})"
    if not HY3D_PYTHON.is_file():
        return False, f"Hunyuan3D-2.1-mlx .venv yok ({HY3D_PYTHON})"
    return True, ""


def kamera_acisi_coz(size="", angle="", sira=0):
    """Planin (size, angle) tarifini kuresel kamera parametrelerine ({az, el, dist}) cevirir."""
    metin = f"{size or ''} {angle or ''}".lower()
    # Azimuth (yatay aci): 0=on, 45=on-capraz, 90=yan, 140=arka-capraz, 180=arka
    if any(k in metin for k in ("rear", "behind", "back", "stern", "arka", "kic")):
        az = 142 if ("three-quarter" in metin or "3/4" in metin or "capraz" in metin) else 175
    elif any(k in metin for k in ("side", "profile", "broadside", "yan")):
        az = 52 if ("three-quarter" in metin or "3/4" in metin) else 88
    elif any(k in metin for k in ("front", "nose", "headlight", "on", "burun")):
        az = 22
    elif "three-quarter" in metin or "3/4" in metin:
        az = 42
    else:
        az = (38, 65, 18, 138)[sira % 4]

    # Elevation (dikey aci)
    if any(k in metin for k in ("high angle", "bird", "overhead", "yuksek", "ust")):
        el = 26
    elif any(k in metin for k in ("low angle", "worm", "alcak", "alt")):
        el = 5
    else:
        el = 13

    # Distance (kadraj olcegi)
    if "extreme wide" in metin or "cok genis" in metin:
        dist = 3.5
    elif "wide" in metin or "establishing" in metin or "genis" in metin:
        dist = 2.85
    elif "extreme close" in metin or "macro" in metin:
        dist = 1.25
    elif "close-up" in metin or "close up" in metin or "detail" in metin or "yakin" in metin:
        dist = 1.55
    elif "medium close" in metin:
        dist = 1.9
    else:
        dist = 2.35
    return {"az": az, "el": el, "dist": dist}


def _rgb_to_lab(rgb):
    """sRGB (H, W, 3) float32 [0..255] -> CIE-Lab (D65) pure numpy."""
    import numpy as np

    srgb = np.clip(rgb.astype(np.float32) / 255.0, 0.0, 1.0)
    lin = np.where(srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4)
    x = lin[..., 0] * 0.4124564 + lin[..., 1] * 0.3575761 + lin[..., 2] * 0.1804375
    y = lin[..., 0] * 0.2126729 + lin[..., 1] * 0.7151522 + lin[..., 2] * 0.0721750
    z = lin[..., 0] * 0.0193339 + lin[..., 1] * 0.1191920 + lin[..., 2] * 0.9503041
    eps = 216.0 / 24389.0
    kappa = 24389.0 / 27.0

    def _f(t):
        return np.where(t > eps, np.cbrt(np.maximum(t, 0.0)), (kappa * t + 16.0) / 116.0)

    fx, fy, fz = _f(x / 0.95047), _f(y / 1.00000), _f(z / 1.08883)
    L = 116.0 * fy - 16.0
    a = 500.0 * (fx - fy)
    b = 200.0 * (fy - fz)
    return np.stack([L, a, b], axis=-1)


def _kose_rgb_maske(arr):
    """Basit 4-kose RGB esigi yedegi."""
    import numpy as np
    from scipy import ndimage

    h, w = arr.shape[:2]
    k = min(40, max(1, w // 4))
    c = np.concatenate([arr[0, :k], arr[0, -k:], arr[-1, :k], arr[-1, -k:]], axis=0)
    bg = np.median(c, axis=0)
    dist = np.linalg.norm(arr - bg, axis=2)
    lbl, _ = ndimage.label(dist < 38.0)
    bl = (set(lbl[0, :]) | set(lbl[-1, :]) | set(lbl[:, 0]) | set(lbl[:, -1])) - {0}
    return ~np.isin(lbl, list(bl))


def _alt_golge_bandi_budama(fg):
    """Alt %10 seritteki genis yatay golge/zemin bandini (orta bolge daha darkensa) budar."""
    import numpy as np
    from scipy import ndimage

    h, w = fg.shape[:2]
    if h < 20 or w < 20:
        return fg
    mid = fg[int(h * 0.30):int(h * 0.70), :]
    bot_y0 = int(h * 0.90)
    mid_cols = np.where(mid.any(axis=0))[0]
    if len(mid_cols) == 0:
        return fg
    mid_x0, mid_x1 = int(mid_cols.min()), int(mid_cols.max())
    mid_span = (mid_x1 - mid_x0 + 1) / float(w)
    if mid_span >= 0.75:
        return fg

    # Nesnenin orta-alt (25%..85%) yatay sinirlarini referans al
    body = fg[int(h * 0.25):int(h * 0.85), :]
    body_cols = np.where(body.any(axis=0))[0]
    if len(body_cols) == 0:
        return fg
    margin = max(4, int(w * 0.05))
    keep_x0 = max(0, int(body_cols.min()) - margin)
    keep_x1 = min(w - 1, int(body_cols.max()) + margin)

    out = fg.copy()
    budandi = False
    for y in range(bot_y0, h):
        xs = np.where(out[y])[0]
        if len(xs) and ((int(xs.max()) - int(xs.min()) + 1) / float(w)) > 0.80:
            out[y, :keep_x0] = False
            out[y, keep_x1 + 1:] = False
            budandi = True
    if budandi:
        fg_lbl, n_fg = ndimage.label(out)
        if n_fg > 1:
            sizes = ndimage.sum(out, fg_lbl, range(1, n_fg + 1))
            out = fg_lbl == (int(np.argmax(sizes)) + 1)
    return out


def maske_cikar(rgb_arr):
    """Gelismis CIE-Lab 4-kenar arka plan kesimi (+ basit kose RGB yedegi). Donus: (fg_bool, yontem)."""
    import numpy as np
    from scipy import ndimage

    arr = np.asarray(rgb_arr, dtype=np.float32)
    h, w = arr.shape[:2]
    try:
        lab = _rgb_to_lab(arr)
        bw = max(2, min(h, w) // 40)
        border_lab = np.concatenate(
            [
                lab[:bw, :].reshape(-1, 3),
                lab[-bw:, :].reshape(-1, 3),
                lab[:, :bw].reshape(-1, 3),
                lab[:, -bw:].reshape(-1, 3),
            ],
            axis=0,
        )
        bg_med = np.median(border_lab, axis=0)
        border_de = np.linalg.norm(border_lab - bg_med, axis=1)
        mad = float(np.median(border_de))
        esik = float(np.clip(max(14.0, mad * 3.5 + 8.0), 14.0, 26.0))
        de = np.linalg.norm(lab - bg_med, axis=2)

        lbl, _ = ndimage.label(de < esik)
        bl = (set(lbl[0, :]) | set(lbl[-1, :]) | set(lbl[:, 0]) | set(lbl[:, -1])) - {0}
        fg = ~np.isin(lbl, list(bl)) if bl else np.ones((h, w), dtype=bool)

        fg = ndimage.binary_fill_holes(fg)
        fg_lbl, n_fg = ndimage.label(fg)
        if n_fg > 1:
            sizes = ndimage.sum(fg, fg_lbl, range(1, n_fg + 1))
            fg = fg_lbl == (int(np.argmax(sizes)) + 1)

        fg = _alt_golge_bandi_budama(fg)
        if float(fg.mean()) >= 0.005:
            return fg, "lab_4kenar"
    except Exception:
        pass
    return _kose_rgb_maske(arr), "rgb_kose_yedek"


def maske_saglik_kontrol(fg_mask):
    """On plan maskesinin saglik olcumleri ve yapilandirilmis uyarilari."""
    import numpy as np

    fg = np.asarray(fg_mask, dtype=bool)
    h, w = fg.shape[:2]
    fg_ratio = float(fg.mean()) if fg.size else 0.0
    edge_touch = int(
        bool(fg[0, :].any())
        + bool(fg[-1, :].any())
        + bool(fg[:, 0].any())
        + bool(fg[:, -1].any())
    ) if fg.size else 0

    bot_span = 0.0
    mid_span = 0.0
    if h >= 10 and w >= 10:
        bot = fg[int(h * 0.90):, :]
        mid = fg[int(h * 0.30):int(h * 0.70), :]
        bxs = np.where(bot.any(axis=0))[0]
        mxs = np.where(mid.any(axis=0))[0]
        if len(bxs):
            bot_span = (int(bxs.max()) - int(bxs.min()) + 1) / float(w)
        if len(mxs):
            mid_span = (int(mxs.max()) - int(mxs.min()) + 1) / float(w)
    bottom_shadow_band = bool(bot_span > 0.80 and mid_span < bot_span * 0.85)

    uyarilar = []
    if fg_ratio < 0.05:
        uyarilar.append(f"fg_ratio={fg_ratio:.3f} (<0.05): on plan maskesi cok kucuk, nesne kaybolmus olabilir")
    elif fg_ratio > 0.88:
        uyarilar.append(f"fg_ratio={fg_ratio:.3f} (>0.88): arka plan kesilememis olabilir")
    if edge_touch >= 3:
        uyarilar.append(f"edge_touch={edge_touch} (>=3): maske en az 3 kenara degiyor, fon/cerceve karismis olabilir")
    if bottom_shadow_band:
        uyarilar.append(
            f"bottom_shadow_band=true (alt_genislik={bot_span:.2f}, orta_genislik={mid_span:.2f}): "
            "alt %10 seritte genis golge/zemin bandi algilandi"
        )
    return {
        "fg_ratio": round(fg_ratio, 4),
        "edge_touch": edge_touch,
        "bottom_shadow_band": bottom_shadow_band,
        "uyarilar": uyarilar,
        "saglikli": len(uyarilar) == 0,
    }


def _rembg_yerel_model_bul():
    """Ag indirmesi tetiklemeden yerel ~/.rembg/models ve ~/.u2net onbelleginde tam kurulu rembg modelini bulur; yoksa None."""
    rembg_kok = Path(os.environ.get("REMBG_HOME") or (Path.home() / ".rembg")).expanduser() / "models"
    if rembg_kok.is_dir():
        for p in sorted(rembg_kok.rglob("*.onnx")):
            try:
                if p.is_file() and p.stat().st_size >= 50_000_000:
                    return p.parent.name if p.parent != rembg_kok else p.stem
            except OSError:
                continue
    u2net_kok = Path(os.environ.get("U2NET_HOME") or (Path.home() / ".u2net")).expanduser()
    if u2net_kok.is_dir():
        for p in sorted(u2net_kok.glob("*.onnx")):
            try:
                if p.is_file() and p.stat().st_size >= 50_000_000:
                    return "bria-rmbg" if p.stem.startswith("bria-rmbg") else p.stem
            except OSError:
                continue
    return None


def cutout_olustur(gorsel_yolu, cutout_yolu):
    """Gorseli seffaf 1024x1024 RGBA cutout PNG'ye cevirir, maske saglik kontrolu yapar.
    Oncelik: yerel onbellekli rembg (ag indirmesi yapmaz) -> gelismis CIE-Lab 4-kenar kesim -> basit kose RGB yedegi."""
    import numpy as np
    from PIL import Image

    src = Path(gorsel_yolu)
    cut = Path(cutout_yolu)
    cut.parent.mkdir(parents=True, exist_ok=True)
    im = Image.open(src)
    yontem = "mevcut_alfa"
    if im.mode == "RGBA" and np.asarray(im)[..., 3].min() <= 240:
        rgba = np.asarray(im, dtype=np.uint8)
        fg = rgba[..., 3] > 128
    else:
        arr = np.asarray(im.convert("RGB"), dtype=np.float32)
        rgba = None
        fg = None
        rembg_model = _rembg_yerel_model_bul()
        if rembg_model:
            try:
                from rembg import new_session as _rembg_session, remove as _rembg_remove  # type: ignore[import-not-found]
                rem_im = _rembg_remove(im.convert("RGB"), session=_rembg_session(rembg_model)).convert("RGBA")
                rgba = np.asarray(rem_im, dtype=np.uint8)
                fg = rgba[..., 3] > 128
                yontem = "rembg"
            except Exception:
                fg = None
        if fg is None:
            fg, yontem = maske_cikar(arr)
            rgba = np.dstack([arr.astype(np.uint8), (fg * 255).astype(np.uint8)])

    rapor = maske_saglik_kontrol(fg)
    for u in rapor["uyarilar"]:
        print(f"CUTOUT_UYARI: {u}", flush=True)
    print("CUTOUT_RAPOR:", json.dumps({"yontem": yontem, **rapor}, ensure_ascii=False), flush=True)

    h, w = rgba.shape[:2]
    ys, xs = np.where(fg)
    y0, y1 = (max(0, int(ys.min()) - 10), min(h, int(ys.max()) + 10)) if len(ys) else (0, h)
    x0, x1 = (max(0, int(xs.min()) - 10), min(w, int(xs.max()) + 10)) if len(xs) else (0, w)
    crop = Image.fromarray(rgba[y0:y1, x0:x1], "RGBA")
    cw, ch = crop.size
    sc = 880.0 / max(cw, ch, 1)
    crop = crop.resize((max(1, int(cw * sc)), max(1, int(ch * sc))), Image.LANCZOS)
    canv = Image.new("RGBA", (1024, 1024), (255, 255, 255, 0))
    canv.paste(crop, ((1024 - crop.width) // 2, (1024 - crop.height) // 2), crop)
    canv.save(cut)
    return cut, rapor


def glb_uret(gorsel_yolu, cikti_glb, adim=30, cozunurluk=256, zaman_asimi=1800):
    """Tek gorselden yerel Hunyuan3D-2.1-mlx (ShapePipeline) ile gercek 3D `.glb` mesh uretir."""
    ok, neden = hy3d_hazir()
    if not ok:
        raise GlbHatasi(neden)
    gorsel_yolu = Path(gorsel_yolu).resolve()
    cikti_glb = Path(cikti_glb).resolve()
    if not gorsel_yolu.is_file():
        raise GlbHatasi(f"girdi gorseli yok: {gorsel_yolu}")
    cikti_glb.parent.mkdir(parents=True, exist_ok=True)
    scripts_dir = str(Path(__file__).resolve().parent)
    kod = """
import importlib, pathlib, sys, types
import mlx.core as mx

sys.path.insert(0, sys.argv[6])
import _glb_kamera

src = pathlib.Path(sys.argv[2])
cut = pathlib.Path(sys.argv[3]).with_suffix('.cutout.png')
cut_yol, _ = _glb_kamera.cutout_olustur(src, cut)
inp = str(cut_yol)

kok = (pathlib.Path(sys.argv[1]) / 'hy3dshape' / 'hy3dshape').resolve()
pkgs = [
    ('hy3dshape', kok.parent),
    ('hy3dshape.hy3dshape', kok),
    ('hy3dshape.hy3dshape.models', kok / 'models'),
    ('hy3dshape.hy3dshape.models.denoisers', kok / 'models' / 'denoisers'),
    ('hy3dshape.hy3dshape.models.autoencoders', kok / 'models' / 'autoencoders'),
]
for n, p in pkgs:
    m = types.ModuleType(n)
    m.__path__ = [str(p)]
    sys.modules[n] = m

ShapePipeline = importlib.import_module('hy3dshape.hy3dshape.pipeline_mlx').ShapePipeline
pipe = ShapePipeline.from_pretrained('dgrauet/hunyuan3d-2.1-mlx')
orig_set = pipe.scheduler.set_timesteps

def fixed_set(n, sigmas=None):
    orig_set(n, sigmas=sigmas)
    if sigmas is not None and float(sigmas[-1]) > float(sigmas[0]):
        pipe.scheduler.sigmas = mx.concatenate([pipe.scheduler.sigmas[:-1], mx.array([float(sigmas[-1])], dtype=mx.float32)])

pipe.scheduler.set_timesteps = fixed_set
mesh = pipe(inp, num_inference_steps=int(sys.argv[4]), guidance_scale=7.5, octree_resolution=int(sys.argv[5]), seed=42)
mesh = mesh[0] if isinstance(mesh, (list, tuple)) else mesh
if len(mesh.faces) > 160000:
    try:
        mesh = mesh.simplify_quadric_decimation(face_count=120000)
    except Exception:
        pass
mesh.export(sys.argv[3])
print('GLB_OK:', sys.argv[3], len(mesh.vertices), len(mesh.faces))
"""
    env = {**os.environ, "PYTHONUNBUFFERED": "1"}
    try:
        r = subprocess.run(
            [str(HY3D_PYTHON), "-c", kod, str(HY3D_KOK), str(gorsel_yolu), str(cikti_glb), str(adim), str(cozunurluk), scripts_dir],
            capture_output=True, text=True, timeout=zaman_asimi, env=env,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise GlbHatasi(f"Hunyuan3D-2.1-mlx calismadi: {exc}") from exc
    for satir in (r.stdout or "").splitlines():
        if satir.startswith(("CUTOUT_UYARI:", "CUTOUT_RAPOR:")):
            print(satir, flush=True)
    if r.returncode != 0 or not cikti_glb.is_file():
        raise GlbHatasi("Hunyuan3D-2.1-mlx basarisiz: " + (r.stderr or r.stdout or "")[-500:].strip())
    return cikti_glb


def glb_html_olustur(glb_yolu, kameralar, width=1664, height=928):
    """`.glb` modeli icin internetsiz Three.js (+ gerekiyorsa Draco base64) HTML sayfasini uretir."""
    import _kod_sahne3d

    glb_yolu = Path(glb_yolu).resolve()
    if not glb_yolu.is_file():
        raise GlbHatasi(f"GLB dosyasi yok: {glb_yolu}")
    three = _iskelet._three_yolu()
    kok = three.resolve().parents[1]
    importmap = json.dumps({"imports": {"three": three.resolve().as_uri(), "three/addons/": (kok / "examples" / "jsm").as_uri() + "/"}})
    veri = glb_yolu.read_bytes()
    glb_b64 = base64.b64encode(veri).decode("ascii")
    draco = _kod_sahne3d.draco_cozucu() if _kod_sahne3d.glb_draco_mu(veri) else None
    cfg = json.dumps({
        "width": int(width),
        "height": int(height),
        "fov": 32,
        "arkaplan": _iskelet.ARKAPLAN,
        "kameralar": list(kameralar),
        "glb_b64": glb_b64,
        "draco": draco,
    }, ensure_ascii=False).replace("</", "<\\/")
    return SABLON_GLB.read_text(encoding="utf-8").replace("__IMPORTMAP__", importmap).replace("__CFG__", cfg)


def glb_acilar_render(glb_yolu, kameralar, cikti_dir, width=1664, height=928):
    """Verilen `.glb` modelini belirtilen kamera listesinden Headless Chrome + Three.js ile PNG olarak render eder.
    Donus: {kamera_indeksi: PNG Path}."""
    ok, neden = _iskelet.hazir()
    if not ok:
        raise GlbHatasi(neden)
    html = glb_html_olustur(glb_yolu, kameralar, width=width, height=height)

    cikti_dir = Path(cikti_dir)
    cikti_dir.mkdir(parents=True, exist_ok=True)
    sayfa = cikti_dir / "glb_kamera.html"
    sayfa.write_text(html, encoding="utf-8")
    hedef = cikti_dir / "kareler"
    kareler = list(range(len(kameralar)))
    komut = [
        "node", str(_iskelet._capture_bul()),
        "--url", str(sayfa), "--out", str(hedef),
        "--frames", ",".join(str(k) for k in kareler),
        "--format", "png", "--fresh", "--params", f"w={int(width)}&h={int(height)}",
    ]
    try:
        r = subprocess.run(komut, capture_output=True, text=True, timeout=_iskelet.RENDER_ZAMAN_ASIMI_SN)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise GlbHatasi(f"GLB kamera render calismadi: {exc}") from exc
    if r.returncode != 0:
        raise GlbHatasi("GLB kamera render basarisiz: " + (r.stderr or r.stdout or "")[-300:].strip())
    cikti = {k: hedef / f"{k:06d}.png" for k in kareler}
    eksik = [k for k, y in cikti.items() if not y.is_file()]
    if eksik:
        raise GlbHatasi(f"GLB aci karesi uretilmedi: {eksik}")
    return cikti
