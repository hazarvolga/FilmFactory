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
    kod = """
import importlib, pathlib, sys, types
import mlx.core as mx, numpy as np
from PIL import Image
from scipy import ndimage

src = pathlib.Path(sys.argv[2])
im = Image.open(src)
inp = str(src)
if im.mode != 'RGBA' or np.asarray(im)[..., 3].min() > 240:
    arr = np.asarray(im.convert('RGB'), dtype=np.float32)
    h, w = arr.shape[:2]
    c = np.concatenate([arr[0, :40], arr[0, -40:], arr[-1, :40], arr[-1, -40:]], axis=0)
    bg = np.median(c, axis=0)
    dist = np.linalg.norm(arr - bg, axis=2)
    lbl, _ = ndimage.label(dist < 38.0)
    bl = (set(lbl[0, :]) | set(lbl[-1, :]) | set(lbl[:, 0]) | set(lbl[:, -1])) - {0}
    fg = ~np.isin(lbl, list(bl))
    ys, xs = np.where(fg)
    y0, y1 = (max(0, int(ys.min()) - 10), min(h, int(ys.max()) + 10)) if len(ys) else (0, h)
    x0, x1 = (max(0, int(xs.min()) - 10), min(w, int(xs.max()) + 10)) if len(xs) else (0, w)
    rgba = np.dstack([arr.astype(np.uint8), (fg * 255).astype(np.uint8)])
    crop = Image.fromarray(rgba[y0:y1, x0:x1], 'RGBA')
    cw, ch = crop.size
    sc = 880.0 / max(cw, ch, 1)
    crop = crop.resize((max(1, int(cw * sc)), max(1, int(ch * sc))), Image.LANCZOS)
    canv = Image.new('RGBA', (1024, 1024), (255, 255, 255, 0))
    canv.paste(crop, ((1024 - crop.width) // 2, (1024 - crop.height) // 2), crop)
    cut = pathlib.Path(sys.argv[3]).with_suffix('.cutout.png')
    canv.save(cut)
    inp = str(cut)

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
            [str(HY3D_PYTHON), "-c", kod, str(HY3D_KOK), str(gorsel_yolu), str(cikti_glb), str(adim), str(cozunurluk)],
            capture_output=True, text=True, timeout=zaman_asimi, env=env,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise GlbHatasi(f"Hunyuan3D-2.1-mlx calismadi: {exc}") from exc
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
