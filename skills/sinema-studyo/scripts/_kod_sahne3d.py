"""sinema-studyo kod --sablon sahne3d: projenin gercek .glb 3B modellerini Three.js GLTFLoader ile render eder.

Hunyuan3D-2.1-mlx ile uretilen (veya proje klasorune eklenen) .glb dosyalari
01_bible/referans/{nesne,karakter,mekan}/_glb/*.glb altindan otomatik bulunur.
Iskelet animasyonlu (rigged) .glb dosyalari THREE.AnimationMixer ile otomatik oynatilir.
"""

from __future__ import annotations

import base64
import json
from pathlib import Path

import _kod_mimari

SABLON_HTML = Path(__file__).resolve().parent / "_kod_sahne3d.html"
KAMERALAR = ("orbit", "dolly", "crane", "push_in", "low_angle")
ORTAMLAR = ("gece_sis", "studyo_karanlik", "altin_saat", "gun_isigi")
ANIM_KLIPLER = ("auto", "walk", "run", "idle")

# Her sahne icin en fazla 6 .glb gomulur (HTML bellek guvenligi; GUI upload limiti ile esit: 35 MB)
MAX_GLB = 6
MAX_GLB_BYTES = 35 * 1024 * 1024


def glb_varliklari_bul(film_dir, shot=None):
    """Film klasorundeki .glb 3B modelleri oncelik sirasina gore listeler.

    Planda gecen props/characters/location adlariyla eslesen .glb'ler one alinir.
    """
    film = Path(film_dir)
    ref_kok = film / "01_bible" / "referans"
    if not ref_kok.is_dir():
        return []
    hedef_adlar = set()
    if isinstance(shot, dict):
        for k in ("props", "characters"):
            for v in (shot.get(k) or []):
                hedef_adlar.add(str(v).strip().lower())
        if shot.get("location"):
            hedef_adlar.add(str(shot["location"]).strip().lower())

    bulunan = []
    gorulen = set()
    gruplar = [("nesne", "object"), ("karakter", "character"), ("mekan", "location")]
    for klasor, rol in gruplar:
        for glb_dir in (ref_kok / klasor / "_glb", ref_kok / klasor):
            if not glb_dir.is_dir():
                continue
            for p in sorted(glb_dir.glob("*.glb")):
                if p.resolve() in gorulen or not p.is_file() or p.stat().st_size == 0 or p.stat().st_size > MAX_GLB_BYTES:
                    continue
                gorulen.add(p.resolve())
                stem_low = p.stem.lower()
                eslesti = any(h and (h in stem_low or stem_low in h) for h in hedef_adlar)
                bulunan.append({
                    "ad": p.stem,
                    "rol": rol,
                    "path": p,
                    "eslesti": eslesti,
                })
    # Once planla eslesenler, sonra mekan -> nesne -> karakter sirasi
    rol_sira = {"location": 0, "object": 1, "character": 2}
    bulunan.sort(key=lambda x: (0 if x["eslesti"] else 1, rol_sira.get(x["rol"], 9), x["ad"]))
    return bulunan[:MAX_GLB]


def _param_coz(shot):
    ham = shot.get("sahne3d") if isinstance(shot.get("sahne3d"), dict) else {}
    kamera = str(ham.get("kamera") or "").strip().lower()
    if kamera not in KAMERALAR:
        move = str(shot.get("move") or "").lower()
        if "crane" in move or "aerial" in move:
            kamera = "crane"
        elif "push" in move or "zoom" in move:
            kamera = "push_in"
        elif "dolly" in move or "track" in move:
            kamera = "dolly"
        elif "low" in str(shot.get("angle") or "").lower():
            kamera = "low_angle"
        else:
            kamera = "orbit"
    ortam = str(ham.get("ortam") or "gece_sis").strip().lower()
    if ortam not in ORTAMLAR:
        ortam = "gece_sis"
    try:
        suru = max(1, min(24, int(ham.get("suru_sayisi") or 1)))
    except (TypeError, ValueError):
        suru = 1
    anim_klip = str(ham.get("anim_klip") or "auto").strip().lower()
    if anim_klip not in ANIM_KLIPLER:
        anim_klip = "auto"
    return {"kamera": kamera, "ortam": ortam, "suru_sayisi": suru, "anim_klip": anim_klip}


def html_uret(shot, film_dir, width, height, fps, renk=None, overlay=False):
    """capture.mjs sozlesmesine uygun, internetsiz Three.js GLTFLoader sahnesi uretir."""
    three = _kod_mimari.three_yolu()
    if not three:
        raise FileNotFoundError(f"three.js bulunamadi: {_kod_mimari.THREE_KOK} (depo kokunde `npm install` calistirin)")
    sure = max(1.0, float(shot.get("duration_s") or 3.5))
    frames = max(2, int(round(sure * fps)))
    p = _param_coz(shot)

    varliklar = glb_varliklari_bul(film_dir, shot)
    glb_items = []
    for idx, v in enumerate(varliklar):
        b64 = base64.b64encode(v["path"].read_bytes()).decode("ascii")
        glb_items.append({
            "ad": v["ad"],
            "rol": v["rol"],
            "index": idx,
            "glb_b64": b64,
        })

    importmap = json.dumps({
        "imports": {
            "three": three.resolve().as_uri(),
            "three/addons/": (_kod_mimari.THREE_KOK / "examples" / "jsm").resolve().as_uri() + "/",
        }
    })
    metin = " ".join(
        str(shot.get(k) or "") for k in ("purpose", "notes_tr", "action", "slugline")
    ).lower()
    prosedurel_proplar = []
    if any(k in metin for k in ("karantina", "quarantine", "tabela")):
        prosedurel_proplar.append("karantina_tabelasi")

    cfg = {
        "width": width,
        "height": height,
        "fps": fps,
        "frames": frames,
        "overlay": bool(overlay),
        "kamera": p["kamera"],
        "ortam": p["ortam"],
        "suru_sayisi": p["suru_sayisi"],
        "anim_klip": p["anim_klip"],
        "baslik": str(shot.get("purpose") or shot.get("id") or "3B Sahne"),
        "prosedurel_proplar": prosedurel_proplar,
        "varliklar": glb_items,
    }
    cfg_json = json.dumps(cfg, ensure_ascii=False).replace("</", "<\\/")
    return SABLON_HTML.read_text(encoding="utf-8").replace("__IMPORTMAP__", importmap).replace("__CFG__", cfg_json)
