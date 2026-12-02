#!/usr/bin/env python3
"""sinema-studyo 2B SVG + 3B Blender Floor Plan ureticisi (_blender_floorplan.py).

Saf Python (dis bagimlilik yok):
  - continuity.json (`spatial_layouts`) ve 03_previz/shotlist.json verisini okur.
  - Sahne icin ustten 2B SVG kus bakisi plan (`03_previz/floorplans/<sahne>_floorplan.svg`) uretir:
      * Mekan/set sinirlari ve olcek izgarasi
      * Isimli nesneler / referans noktalari (`ogeler` / `landmarks`)
      * Kamera konumlari + FOV frustum konileri
      * 180 derece aks cizgisi
  - `blender_job_kur(film, sahne)` ile istege bagli headless Blender `.blend` / `.png`
    ortografik ustten cizim is tanimi hazirlar (`--blend`).

Headless Blender icinden `--python _blender_floorplan.py -- <job.json>` ile de calisabilir.
"""
from __future__ import annotations

import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path
from xml.sax.saxutils import escape as _xml_escape

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ortak  # noqa: E402

_SAHNE_NO_RE = re.compile(r"(\d+)")
_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")

# 8 kademeli shot olcegi -> yaklasik yatay FOV (derece)
_OLCEK_FOV = {
    "EWS": 76.0,
    "WS": 64.0,
    "FS": 54.0,
    "MLS": 46.0,
    "MS": 40.0,
    "MCU": 32.0,
    "CU": 24.0,
    "ECU": 16.0,
}
_VARSAYILAN_FOV = 46.0
_KAMERA_RENKLERI = ("#f59e0b", "#22d3ee", "#a78bfa", "#34d399", "#fb7185", "#60a5fa")


def _sahne_no(sahne) -> int | None:
    if isinstance(sahne, bool) or sahne is None:
        return None
    if isinstance(sahne, int):
        return sahne if sahne >= 0 else None
    m = _SAHNE_NO_RE.search(str(sahne).strip())
    return int(m.group(1)) if m else None


def sahne_kimlik_norm(sahne) -> str:
    """Sahne parametresini guvenli dosya/kimlik adina cevirir (orn. 1 / 'sc1' -> 'sc01')."""
    if isinstance(sahne, int) and not isinstance(sahne, bool):
        if sahne < 0:
            raise ValueError(f"Gecersiz sahne numarasi: {sahne}")
        return f"sc{sahne:02d}"
    ham = str(sahne or "").strip()
    if not ham or ".." in ham or "/" in ham or "\\" in ham:
        raise ValueError(f"Gecersiz sahne kimligi: {sahne!r}")
    m_num = re.fullmatch(r"(?:sc|scene|sahne)?[-_]?(\d+)", ham, re.IGNORECASE)
    if m_num:
        return f"sc{int(m_num.group(1)):02d}"
    if not _SAFE_ID_RE.fullmatch(ham):
        raise ValueError(f"Gecersiz sahne kimligi: {sahne!r}")
    return ham


def _float_al(val, varsayilan: float = 0.0) -> float:
    try:
        return float(val)
    except (TypeError, ValueError):
        return float(varsayilan)


def _olcek_fov(size) -> float:
    s = str(size or "").strip().upper()
    if s in _OLCEK_FOV:
        return _OLCEK_FOV[s]
    low = s.lower()
    if "extreme wide" in low:
        return _OLCEK_FOV["EWS"]
    if "extreme close" in low or "detail" in low:
        return _OLCEK_FOV["ECU"]
    if "medium close" in low:
        return _OLCEK_FOV["MCU"]
    if "medium long" in low:
        return _OLCEK_FOV["MLS"]
    if "close" in low:
        return _OLCEK_FOV["CU"]
    if "medium" in low:
        return _OLCEK_FOV["MS"]
    if "full" in low:
        return _OLCEK_FOV["FS"]
    if "wide" in low:
        return _OLCEK_FOV["WS"]
    return _VARSAYILAN_FOV


def _sahne_planlari(shotlist: dict, sahne_id: str, sno: int | None) -> list[dict]:
    shots = shotlist.get("shots") if isinstance(shotlist, dict) else []
    if not isinstance(shots, list):
        return []
    sid_low = sahne_id.lower()
    eslesen = []
    for shot in shots:
        if not isinstance(shot, dict):
            continue
        shot_id = str(shot.get("id") or "").strip().lower()
        shot_sc_id = str(shot.get("scene_id") or "").strip().lower()
        shot_sno = _sahne_no(shot.get("scene"))
        if shot_sc_id and shot_sc_id == sid_low:
            eslesen.append(shot)
        elif shot_id.startswith(f"{sid_low}_") or shot_id == sid_low:
            eslesen.append(shot)
        elif sno is not None and shot_sno is not None and shot_sno == sno:
            eslesen.append(shot)
    return eslesen


def _mekan_ve_yerlesim_bul(film: Path, cont: dict, planlar: list[dict], sahne_id: str, sno: int | None) -> tuple[str, dict | str | list | None]:
    layouts = cont.get("spatial_layouts") if isinstance(cont, dict) else {}
    if not isinstance(layouts, dict):
        layouts = {}

    loc_id = ""
    for shot in planlar:
        loc = str(shot.get("location") or "").strip()
        if loc:
            loc_id = loc
            break

    if not loc_id:
        senaryo = _ortak.json_oku(film / "02_senaryo" / "senaryo.json", {}) or {}
        sahneler = senaryo.get("sahneler") if isinstance(senaryo, dict) else []
        if isinstance(sahneler, list):
            for sc in sahneler:
                if not isinstance(sc, dict):
                    continue
                if str(sc.get("id") or "").strip().lower() == sahne_id.lower() or (
                    sno is not None and _sahne_no(sc.get("no") or sc.get("sahne_no")) == sno
                ):
                    loc_id = str(sc.get("mekan") or sc.get("location") or "").strip()
                    if loc_id:
                        break

    if loc_id and loc_id in layouts:
        return loc_id, layouts[loc_id]
    if sahne_id in layouts:
        return loc_id or sahne_id, layouts[sahne_id]
    if len(layouts) == 1:
        k = next(iter(layouts))
        return loc_id or k, layouts[k]
    return loc_id, None


def _ogeleri_coz(layout, planlar: list[dict]) -> list[dict]:
    ogeler: list[dict] = []
    if isinstance(layout, dict):
        ham_liste = (
            layout.get("ogeler")
            or layout.get("elements")
            or layout.get("landmarks")
            or layout.get("anchor_points")
            or layout.get("referans_noktalari")
            or []
        )
        if isinstance(ham_liste, list):
            for idx, item in enumerate(ham_liste):
                if isinstance(item, dict):
                    oid = str(item.get("id") or item.get("ad") or item.get("name") or f"oge_{idx + 1}").strip()
                    ogeler.append({
                        "id": oid,
                        "label": str(item.get("label") or item.get("ad") or oid),
                        "x": _float_al(item.get("x"), 0.0),
                        "y": _float_al(item.get("y"), 0.0),
                        "z": _float_al(item.get("z"), 0.0),
                        "yon_deg": _float_al(item.get("yon_deg") if "yon_deg" in item else item.get("rot_deg"), 0.0),
                        "tur": str(item.get("tur") or item.get("type") or "nesne"),
                    })
                elif isinstance(item, str) and item.strip():
                    aci = (idx / max(1, len(ham_liste))) * 2.0 * math.pi
                    ogeler.append({
                        "id": item.strip(),
                        "label": item.strip(),
                        "x": round(math.cos(aci) * 3.0, 2),
                        "y": round(math.sin(aci) * 2.0, 2),
                        "z": 0.0,
                        "yon_deg": 0.0,
                        "tur": "referans",
                    })
    if not ogeler and planlar:
        gorulen: list[str] = []
        for s in planlar:
            for k in ("characters", "props"):
                for v in (s.get(k) or []):
                    ad = str(v or "").strip()
                    if ad and ad not in gorulen:
                        gorulen.append(ad)
        n = len(gorulen)
        for idx, ad in enumerate(gorulen):
            x = (idx - (n - 1) / 2.0) * 2.4
            ogeler.append({"id": ad, "label": ad, "x": round(x, 2), "y": 1.0, "z": 0.0, "yon_deg": 0.0, "tur": "varlik"})
    return ogeler


def _hedef_koordinat(hedef, oge_harita: dict[str, dict]) -> tuple[float, float]:
    if isinstance(hedef, (list, tuple)) and len(hedef) >= 2:
        return _float_al(hedef[0], 0.0), _float_al(hedef[1], 0.0)
    if isinstance(hedef, dict):
        return _float_al(hedef.get("x"), 0.0), _float_al(hedef.get("y"), 0.0)
    if isinstance(hedef, str) and hedef.strip() in oge_harita:
        o = oge_harita[hedef.strip()]
        return o["x"], o["y"]
    return 0.0, 0.0


def _kameralari_coz(layout, ogeler: list[dict], planlar: list[dict], eksen_deg: float) -> list[dict]:
    oge_harita = {o["id"]: o for o in ogeler}
    shot_by_cam: dict[str, list[dict]] = {}
    for s in planlar:
        cid = str(s.get("floorplan_cam_id") or "").strip()
        if cid:
            shot_by_cam.setdefault(cid, []).append(s)

    kameralar: list[dict] = []
    ham_kams = []
    if isinstance(layout, dict):
        ham_kams = layout.get("kamera_noktalari") or layout.get("cameras") or []
    if isinstance(ham_kams, list) and ham_kams:
        for idx, cam in enumerate(ham_kams):
            if not isinstance(cam, dict):
                continue
            cid = str(cam.get("id") or f"cam_{idx + 1}").strip()
            cx = _float_al(cam.get("x"), 0.0)
            cy = _float_al(cam.get("y"), -5.0)
            cz = _float_al(cam.get("z"), 1.6)
            if "hedef" in cam or "target" in cam:
                tx, ty = _hedef_koordinat(cam.get("hedef") if "hedef" in cam else cam.get("target"), oge_harita)
                aim_deg = math.degrees(math.atan2(ty - cy, tx - cx))
            elif "yon_deg" in cam:
                aim_deg = _float_al(cam.get("yon_deg"), 90.0)
                tx = cx + math.cos(math.radians(aim_deg)) * 4.0
                ty = cy + math.sin(math.radians(aim_deg)) * 4.0
            else:
                tx, ty = 0.0, 0.0
                aim_deg = math.degrees(math.atan2(ty - cy, tx - cx))
            bagli = shot_by_cam.get(cid, [])
            size = str(cam.get("size") or (bagli[0].get("size") if bagli else "") or "")
            fov = _float_al(cam.get("fov_deg"), _olcek_fov(size))
            kameralar.append({
                "id": cid,
                "x": cx,
                "y": cy,
                "z": cz,
                "hedef_x": round(tx, 3),
                "hedef_y": round(ty, 3),
                "aim_deg": round(aim_deg, 2),
                "fov_deg": round(fov, 1),
                "size": size,
                "shot_ids": [str(s.get("id") or "") for s in bagli if s.get("id")],
            })
        return kameralar

    # Acik kamera_noktalari yoksa shotlist planlarindan 180 derece aksin kamera tarafina sentezle
    if planlar:
        eksen_rad = math.radians(eksen_deg)
        # Kamera tarafi: aksin normali (varsayilan -Y tarafi)
        nx = math.sin(eksen_rad)
        ny = -math.cos(eksen_rad)
        tx_axis = math.cos(eksen_rad)
        ty_axis = math.sin(eksen_rad)
        n = len(planlar)
        for idx, shot in enumerate(planlar):
            sid = str(shot.get("id") or f"cam_{idx + 1}").strip()
            size = str(shot.get("size") or "").strip()
            fov = _olcek_fov(size)
            # Yakindan uzağa mesafe: kucuk FOV daha yakinda veya telede; okunabilir yerlesim
            mesafe = 3.5 + (fov / 76.0) * 4.5
            yay = (idx - (n - 1) / 2.0) * 2.6
            cx = round(nx * mesafe + tx_axis * yay, 2)
            cy = round(ny * mesafe + ty_axis * yay, 2)
            aim_deg = math.degrees(math.atan2(-cy, -cx))
            kameralar.append({
                "id": str(shot.get("floorplan_cam_id") or sid),
                "x": cx,
                "y": cy,
                "z": 1.6,
                "hedef_x": 0.0,
                "hedef_y": 0.0,
                "aim_deg": round(aim_deg, 2),
                "fov_deg": round(fov, 1),
                "size": size,
                "shot_ids": [sid],
            })
    return kameralar


def frustum_poligon(cam: dict, uzunluk: float = 4.0) -> list[tuple[float, float]]:
    """Kameranin ustten 2B FOV frustum ucgenini (tepe, sol, sag) dunya koordinatlarinda hesaplar."""
    cx = _float_al(cam.get("x"), 0.0)
    cy = _float_al(cam.get("y"), 0.0)
    aim_rad = math.radians(_float_al(cam.get("aim_deg"), 90.0))
    half_fov = math.radians(max(8.0, min(140.0, _float_al(cam.get("fov_deg"), _VARSAYILAN_FOV))) / 2.0)
    dist = math.hypot(_float_al(cam.get("hedef_x"), 0.0) - cx, _float_al(cam.get("hedef_y"), 0.0) - cy)
    boy = max(1.8, min(uzunluk, dist * 0.75 if dist > 0.5 else uzunluk))
    sol = (cx + math.cos(aim_rad - half_fov) * boy, cy + math.sin(aim_rad - half_fov) * boy)
    sag = (cx + math.cos(aim_rad + half_fov) * boy, cy + math.sin(aim_rad + half_fov) * boy)
    return [(cx, cy), sol, sag]


def blender_job_kur(film, sahne) -> dict:
    """continuity.json + shotlist.json verisinden Floor Plan is tanimini kurar (saf Python)."""
    film_p = Path(film)
    sahne_id = sahne_kimlik_norm(sahne)
    sno = _sahne_no(sahne_id)

    cont = _ortak.json_oku(film_p / "continuity.json", {}) or {}
    sl = _ortak.json_oku(film_p / "03_previz" / "shotlist.json", {"shots": []}) or {"shots": []}
    planlar = _sahne_planlari(sl, sahne_id, sno)
    loc_id, layout = _mekan_ve_yerlesim_bul(film_p, cont, planlar, sahne_id, sno)

    eksen_deg = 0.0
    en_m = 0.0
    boy_m = 0.0
    not_metin = ""
    if isinstance(layout, dict):
        eksen_deg = _float_al(layout.get("eksen_180_deg") if "eksen_180_deg" in layout else layout.get("axis_deg"), 0.0)
        en_m = _float_al(layout.get("en_m") or layout.get("width_m"), 0.0)
        boy_m = _float_al(layout.get("boy_m") or layout.get("depth_m") or layout.get("length_m"), 0.0)
        not_metin = str(layout.get("tarif_en") or layout.get("summary_en") or layout.get("description") or "").strip()
    elif isinstance(layout, str):
        not_metin = layout.strip()

    ogeler = _ogeleri_coz(layout, planlar)
    kameralar = _kameralari_coz(layout, ogeler, planlar, eksen_deg)

    # Mekan sinirlari verilmediyse ogeler ve kameralardan otomatik hesapla
    tum_x = [o["x"] for o in ogeler] + [c["x"] for c in kameralar]
    tum_y = [o["y"] for o in ogeler] + [c["y"] for c in kameralar]
    if en_m <= 0:
        max_abs_x = max((abs(x) for x in tum_x), default=6.0)
        en_m = max(12.0, math.ceil((max_abs_x + 3.0) * 2.0))
    if boy_m <= 0:
        max_abs_y = max((abs(y) for y in tum_y), default=6.0)
        boy_m = max(12.0, math.ceil((max_abs_y + 3.0) * 2.0))

    cikti_dizin = film_p / "03_previz" / "floorplans"
    svg_yol = cikti_dizin / f"{sahne_id}_floorplan.svg"
    blend_yol = cikti_dizin / f"{sahne_id}_floorplan.blend"
    png_yol = cikti_dizin / f"{sahne_id}_floorplan.png"

    return {
        "sahne": sahne_id,
        "sahne_no": sno,
        "location_id": loc_id,
        "not": not_metin,
        "bounds": {"en_m": round(en_m, 2), "boy_m": round(boy_m, 2)},
        "eksen_180_deg": round(eksen_deg, 2),
        "ogeler": ogeler,
        "kameralar": kameralar,
        "plan_sayisi": len(planlar),
        "output_dir": str(cikti_dizin),
        "svg_path": str(svg_yol),
        "blend_path": str(blend_yol),
        "png_path": str(png_yol),
        "ortho_camera": {
            "x": 0.0,
            "y": 0.0,
            "z": round(max(en_m, boy_m) * 1.4, 2),
            "ortho_scale": round(max(en_m, boy_m) * 1.25, 2),
        },
        "width": 1600,
        "height": 1200,
    }


def svg_olustur(job: dict) -> str:
    """Floor Plan is tanimindan saf Python 2B SVG metni uretir."""
    w, h = 1000, 760
    pad_l, pad_r, pad_t, pad_b = 70, 70, 90, 90
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b

    en_m = max(4.0, _float_al((job.get("bounds") or {}).get("en_m"), 20.0))
    boy_m = max(4.0, _float_al((job.get("bounds") or {}).get("boy_m"), 20.0))
    ogeler = job.get("ogeler") or []
    kameralar = job.get("kameralar") or []
    eksen_deg = _float_al(job.get("eksen_180_deg"), 0.0)

    # Dunya sinirlari: oda siniri + tasabilen oge/kameralar
    half_x = max([en_m / 2.0, *(abs(_float_al(p.get("x"), 0.0)) + 2.0 for p in [*ogeler, *kameralar])])
    half_y = max([boy_m / 2.0, *(abs(_float_al(p.get("y"), 0.0)) + 2.0 for p in [*ogeler, *kameralar])])
    scale = min(plot_w / (2.0 * half_x), plot_h / (2.0 * half_y))
    cx_svg = pad_l + plot_w / 2.0
    cy_svg = pad_t + plot_h / 2.0

    def to_svg(wx: float, wy: float) -> tuple[float, float]:
        return cx_svg + wx * scale, cy_svg - wy * scale

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">',
        '<defs>',
        '  <style>',
        '    .bg { fill: #0f172a; }',
        '    .grid { stroke: #1e293b; stroke-width: 1; }',
        '    .room { fill: #132038; stroke: #38bdf8; stroke-width: 2.2; }',
        '    .axis { stroke: #ef4444; stroke-width: 2; stroke-dasharray: 9 6; }',
        '    .title { fill: #f8fafc; font: 700 18px -apple-system, BlinkMacSystemFont, sans-serif; }',
        '    .sub { fill: #94a3b8; font: 400 12px -apple-system, BlinkMacSystemFont, sans-serif; }',
        '    .lbl { fill: #e2e8f0; font: 600 11px -apple-system, BlinkMacSystemFont, sans-serif; }',
        '    .axis-lbl { fill: #fca5a5; font: 700 11px -apple-system, BlinkMacSystemFont, sans-serif; }',
        '  </style>',
        '</defs>',
        f'<rect class="bg" x="0" y="0" width="{w}" height="{h}" />',
    ]

    # Baslik
    sahne_ad = _xml_escape(str(job.get("sahne") or ""))
    loc_ad = _xml_escape(str(job.get("location_id") or "genel"))
    parts.append(f'<text class="title" x="{pad_l}" y="38">FLOOR PLAN — {sahne_ad.upper()} ({loc_ad})</text>')
    alt_metin = f"Set: {en_m:.1f}m × {boy_m:.1f}m | 180° Aks: {eksen_deg:.0f}° | Kamera: {len(kameralar)} | Oge: {len(ogeler)}"
    parts.append(f'<text class="sub" x="{pad_l}" y="58">{_xml_escape(alt_metin)}</text>')
    if job.get("not"):
        parts.append(f'<text class="sub" x="{pad_l}" y="74">{_xml_escape(str(job["not"])[:115])}</text>')

    # Izgara (2m aralikla)
    grid_step = 2.0 if max(half_x, half_y) <= 20 else 5.0
    gx = -math.floor(half_x / grid_step) * grid_step
    while gx <= half_x + 1e-6:
        sx, _ = to_svg(gx, 0.0)
        parts.append(f'<line class="grid" x1="{sx:.1f}" y1="{pad_t}" x2="{sx:.1f}" y2="{h - pad_b}" />')
        gx += grid_step
    gy = -math.floor(half_y / grid_step) * grid_step
    while gy <= half_y + 1e-6:
        _, sy = to_svg(0.0, gy)
        parts.append(f'<line class="grid" x1="{pad_l}" y1="{sy:.1f}" x2="{w - pad_r}" y2="{sy:.1f}" />')
        gy += grid_step

    # Oda / set siniri
    rx1, ry1 = to_svg(-en_m / 2.0, boy_m / 2.0)
    rx2, ry2 = to_svg(en_m / 2.0, -boy_m / 2.0)
    parts.append(
        f'<rect class="room" x="{rx1:.1f}" y="{ry1:.1f}" width="{(rx2 - rx1):.1f}" height="{(ry2 - ry1):.1f}" rx="4" />'
    )

    # 180 derece aks cizgisi
    eksen_rad = math.radians(eksen_deg)
    aks_len = max(en_m, boy_m) * 0.56
    ax1, ay1 = to_svg(-math.cos(eksen_rad) * aks_len, -math.sin(eksen_rad) * aks_len)
    ax2, ay2 = to_svg(math.cos(eksen_rad) * aks_len, math.sin(eksen_rad) * aks_len)
    parts.append(f'<line class="axis" data-role="axis-180" x1="{ax1:.1f}" y1="{ay1:.1f}" x2="{ax2:.1f}" y2="{ay2:.1f}" />')
    parts.append(f'<text class="axis-lbl" x="{ax2 - 64:.1f}" y="{ay2 - 8:.1f}">180° AKS</text>')

    # Nesneler / referans noktalari
    for o in ogeler:
        ox, oy = to_svg(_float_al(o.get("x"), 0.0), _float_al(o.get("y"), 0.0))
        yon_rad = math.radians(_float_al(o.get("yon_deg"), 0.0))
        tx = ox + math.cos(yon_rad) * 14.0
        ty = oy - math.sin(yon_rad) * 14.0
        lbl = _xml_escape(str(o.get("label") or o.get("id") or "oge"))
        parts.append(
            f'<g data-role="object" data-id="{_xml_escape(str(o.get("id") or ""))}">'
            f'<rect x="{ox - 9:.1f}" y="{oy - 9:.1f}" width="18" height="18" rx="3" fill="#1e3a5f" stroke="#38bdf8" stroke-width="1.6" />'
            f'<line x1="{ox:.1f}" y1="{oy:.1f}" x2="{tx:.1f}" y2="{ty:.1f}" stroke="#7dd3fc" stroke-width="1.8" />'
            f'<text class="lbl" x="{ox + 13:.1f}" y="{oy + 4:.1f}">{lbl}</text>'
            f'</g>'
        )

    # Kameralar + FOV frustum konileri
    frustum_max = max(3.0, min(en_m, boy_m) * 0.35)
    for idx, cam in enumerate(kameralar):
        renk = _KAMERA_RENKLERI[idx % len(_KAMERA_RENKLERI)]
        poly_w = frustum_poligon(cam, uzunluk=frustum_max)
        poly_s = [to_svg(px, py) for px, py in poly_w]
        pts_str = " ".join(f"{sx:.1f},{sy:.1f}" for sx, sy in poly_s)
        cx_s, cy_s = poly_s[0]
        cid = str(cam.get("id") or f"cam_{idx + 1}")
        size = str(cam.get("size") or "").strip()
        etiket = f"{cid} ({size})" if size else cid
        parts.append(
            f'<g data-role="camera" data-id="{_xml_escape(cid)}">'
            f'<polygon points="{pts_str}" fill="{renk}" fill-opacity="0.22" stroke="{renk}" stroke-width="1.5" />'
            f'<circle cx="{cx_s:.1f}" cy="{cy_s:.1f}" r="6.5" fill="{renk}" stroke="#0f172a" stroke-width="1.5" />'
            f'<text class="lbl" x="{cx_s + 10:.1f}" y="{cy_s + 4:.1f}">{_xml_escape(etiket)}</text>'
            f'</g>'
        )

    # Alt lejant ve olcek cubugu
    ly = h - 34
    parts.append(
        f'<g data-role="legend">'
        f'<rect x="{pad_l}" y="{ly - 10}" width="12" height="12" rx="2" fill="#1e3a5f" stroke="#38bdf8" stroke-width="1.4" />'
        f'<text class="sub" x="{pad_l + 18}" y="{ly}">Nesne / Referans</text>'
        f'<circle cx="{pad_l + 150}" cy="{ly - 4}" r="5.5" fill="#f59e0b" />'
        f'<text class="sub" x="{pad_l + 162}" y="{ly}">Kamera + FOV Frustum</text>'
        f'<line class="axis" x1="{pad_l + 320}" y1="{ly - 4}" x2="{pad_l + 356}" y2="{ly - 4}" />'
        f'<text class="sub" x="{pad_l + 364}" y="{ly}">180° Aks Cizgisi</text>'
        f'</g>'
    )
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def floorplan_uret(film, sahne, svg: bool = True, blend: bool = False, blender=None, calistir=None) -> dict:
    """Sahne icin 2B SVG (ve istenirse headless Blender .blend/.png) floor plan uretir."""
    film_p = Path(film)
    job = blender_job_kur(film_p, sahne)
    cikti_dizin = Path(job["output_dir"])
    cikti_dizin.mkdir(parents=True, exist_ok=True)

    sonuc: dict = {
        "ok": True,
        "sahne": job["sahne"],
        "location_id": job["location_id"],
        "bounds": job["bounds"],
        "eksen_180_deg": job["eksen_180_deg"],
        "oge_sayisi": len(job["ogeler"]),
        "kamera_sayisi": len(job["kameralar"]),
        "svg_path": None,
        "blend_path": None,
        "png_path": None,
        "job_path": None,
    }

    if svg or not blend:
        svg_yol = Path(job["svg_path"])
        svg_yol.write_text(svg_olustur(job), encoding="utf-8")
        sonuc["svg_path"] = svg_yol.relative_to(film_p).as_posix()

    if blend:
        job_yol = cikti_dizin / f"{job['sahne']}_floorplan_job.json"
        _ortak.json_yaz(job_yol, job)
        sonuc["job_path"] = job_yol.relative_to(film_p).as_posix()
        script_yol = Path(__file__).resolve()
        cmd = [
            blender or "Blender",
            "--background",
            "--factory-startup",
            "--python-exit-code",
            "1",
            "--python",
            str(script_yol),
            "--",
            str(job_yol),
        ]
        if calistir is not None:
            rc, out, err = calistir(cmd, job)
        else:
            if not blender:
                raise RuntimeError("Blender bulunamadi (/Applications/Blender*.app veya BLENDER_PATH).")
            p = subprocess.run(cmd, capture_output=True, text=True)
            rc, out, err = p.returncode, p.stdout, p.stderr
        if rc != 0:
            raise RuntimeError(f"Blender floor plan cizimi basarisiz (cikis {rc}): {(err or out)[-600:]}")
        blend_yol = Path(job["blend_path"])
        png_yol = Path(job["png_path"])
        if blend_yol.is_file():
            sonuc["blend_path"] = blend_yol.relative_to(film_p).as_posix()
        if png_yol.is_file():
            sonuc["png_path"] = png_yol.relative_to(film_p).as_posix()

    return sonuc


def _bpy_floorplan_calistir(job_path: str) -> None:
    """Headless Blender icinde ustten ortografik 3B floor plan sahnesi kurar ve .blend/.png kaydeder."""
    import bpy  # type: ignore[import-not-found]

    job = json.loads(Path(job_path).read_text(encoding="utf-8"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    en_m = _float_al((job.get("bounds") or {}).get("en_m"), 20.0)
    boy_m = _float_al((job.get("bounds") or {}).get("boy_m"), 20.0)

    # Zemin duzlemi
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, 0.0, 0.0))
    zemin = bpy.context.active_object
    zemin.name = "SetBounds"
    zemin.scale = (en_m, boy_m, 1.0)

    # Ogeler
    for o in job.get("ogeler") or []:
        bpy.ops.mesh.primitive_cube_add(
            size=1.0,
            location=(_float_al(o.get("x"), 0.0), _float_al(o.get("y"), 0.0), _float_al(o.get("z"), 0.5)),
        )
        obj = bpy.context.active_object
        obj.name = str(o.get("id") or "Oge")

    # Kameralar
    for c in job.get("kameralar") or []:
        bpy.ops.mesh.primitive_cone_add(
            vertices=4,
            radius1=0.6,
            depth=1.4,
            location=(_float_al(c.get("x"), 0.0), _float_al(c.get("y"), 0.0), _float_al(c.get("z"), 1.6)),
        )
        cam_obj = bpy.context.active_object
        cam_obj.name = f"Cam_{c.get('id', 'A')}"

    # Ustten ortografik kamera
    ortho = job.get("ortho_camera") or {}
    cam_data = bpy.data.cameras.new("FloorPlanOrthoCam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = _float_al(ortho.get("ortho_scale"), max(en_m, boy_m) * 1.25)
    cam_ob = bpy.data.objects.new("FloorPlanOrthoCam", cam_data)
    scene.collection.objects.link(cam_ob)
    cam_ob.location = (
        _float_al(ortho.get("x"), 0.0),
        _float_al(ortho.get("y"), 0.0),
        _float_al(ortho.get("z"), max(en_m, boy_m) * 1.4),
    )
    scene.camera = cam_ob

    # Isik
    light_data = bpy.data.lights.new("TopSun", type="SUN")
    light_data.energy = 3.0
    light_ob = bpy.data.objects.new("TopSun", light_data)
    scene.collection.objects.link(light_ob)

    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = int(job.get("width") or 1600)
    scene.render.resolution_y = int(job.get("height") or 1200)
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"

    blend_yol = Path(job["blend_path"])
    blend_yol.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_yol))

    scene.render.filepath = str(job["png_path"])
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    if "--" in sys.argv:
        idx = sys.argv.index("--")
        if idx + 1 < len(sys.argv):
            _bpy_floorplan_calistir(sys.argv[idx + 1])
