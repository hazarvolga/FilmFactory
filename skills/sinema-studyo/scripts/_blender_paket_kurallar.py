"""Blender paketi saf kurallari (bpy'siz): ana makine (`_blender_paket.py`) ve Blender ici dagitici
(`_blender_paket_ic.py`) ayni tabloyu okur.

- IZINLI: vendor betigi -> run(**kw) icin izinli anahtarlar (upstream `save`, `scene_audit.fix`, `turntable.hdri` yok).
- KILITLI_KW: LOOK=0 kilidi. scene_mood her zaman keep_view, grade yok, exposure yok, mood none.
- look0_ihlalleri: sahne renk durumunun LOOK=0 denetimi (Standard, None, exposure 0, gamma 1, compositing degismemis,
  ENV_Grade* dugum/grup yok).
- renk_onerisi: zaman/bulut -> grade.json `extra` metni (eq/colorbalance; `_renk.extra_dogrula` sinirlari icinde).
Bu modul yalniz standart kutuphane kullanir; Blender'in kendi Python'unda da ice aktarilir.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

IZINLI: dict[str, frozenset[str]] = {
    "qa_check": frozenset({"objects", "profile", "eps", "tol", "no_modifiers", "max_tris", "uv"}),
    "review_shots": frozenset({"objects", "out", "views", "mode", "res"}),
    "scene_audit": frozenset({"objects"}),
    "scene_mood": frozenset({"time", "mood", "elevation", "heading", "overcast", "fog_visibility", "fog_height",
                             "fog_color", "fog_anisotropy", "grade", "use_exposure", "keep_view", "moon_elevation",
                             "city_glow", "stars"}),
    "precipitation": frozenset({"type", "intensity", "density", "wind", "ground", "distance", "loop_frames", "seed",
                                "splash", "max_count"}),
    "surface_weather": frozenset({"objects", "wetness", "puddles", "ripples", "streaks", "snow", "snow_depth",
                                  "porosity", "scale", "remove"}),
    "lightning": frozenset({"flashes", "frames", "strokes", "at", "distance", "height", "strength", "bolt", "sky",
                            "seed"}),
    "turntable": frozenset({"objects", "rig", "frames", "lens", "backdrop", "elevation"}),
}
KILITLI_KW: dict[str, dict[str, Any]] = {
    "scene_mood": {"keep_view": True, "grade": False, "use_exposure": False, "mood": "none"},
    "turntable": {"rig": "studio"},
}

ZAMANLAR = ("noon", "morning", "afternoon", "golden", "sunrise", "sunset", "blue_hour", "night", "moonless")
HAVA_TURLERI = {"yagmur": "rain", "kar": "snow", "toz": "dust", "kul": "ash", "kor": "embers"}
SIDDETLER = ("light", "moderate", "heavy", "storm")
QA_PROFILLERI = ("render", "game", "print")
TURNTABLE_ACILARI = (("on", 0), ("uc_ceyrek", 45), ("profil", 90), ("arka", 180))

# zaman -> {filtre: {ayar: deger}}; sira korunur. noon: oneri yok (notr gun isigi).
ZAMAN_RENK: dict[str, dict[str, dict[str, float]] | None] = {
    "noon": None,
    "morning": {"colorbalance": {"rm": 0.02, "bm": -0.02}},
    "afternoon": {"colorbalance": {"rm": 0.02, "bm": -0.01}},
    "golden": {"colorbalance": {"rs": 0.06, "bs": -0.06, "rm": 0.04, "bm": -0.04}, "eq": {"saturation": 1.05}},
    "sunrise": {"colorbalance": {"rs": 0.05, "bs": -0.05, "rm": 0.03, "bm": -0.03}, "eq": {"saturation": 1.04}},
    "sunset": {"colorbalance": {"rs": 0.07, "bs": -0.06, "rm": 0.05, "bm": -0.04}, "eq": {"saturation": 1.06}},
    "blue_hour": {"colorbalance": {"rs": -0.03, "bs": 0.05, "bm": 0.03}},
    "night": {"colorbalance": {"rs": -0.04, "bs": 0.06, "bm": 0.03}, "eq": {"saturation": 0.85}},
    "moonless": {"colorbalance": {"rs": -0.03, "bs": 0.05}, "eq": {"saturation": 0.85}},
}
BULUTLU_ESIK = 0.6
BULUTLU_DOYGUNLUK = 0.92
GRADE_ONEKI = "ENV_Grade"


def kw_dogrula(betik: str, kw: dict) -> dict:
    """Izinli anahtar denetimi + kilitli anahtarlar. Yeni sozluk doner; girdi degismez.
    Kilitli anahtar farkli degerle gelirse ValueError (ayni deger kabul: dagitici yeniden denetimi)."""
    if betik not in IZINLI:
        raise ValueError(f"Betik izin listesinde yok: {betik!r}")
    if not isinstance(kw, dict):
        raise ValueError(f"{betik} anahtarlari sozluk olmali.")
    fazla = sorted(a for a in kw if a not in IZINLI[betik])
    if fazla:
        raise ValueError(f"{betik} icin izinli olmayan anahtar: {fazla}")
    kilit = KILITLI_KW.get(betik, {})
    for anahtar, deger in kilit.items():
        if anahtar in kw and kw[anahtar] != deger:
            raise ValueError(f"{betik}.{anahtar} kilitli (LOOK=0): yalniz {deger!r} olabilir.")
    return {**kw, **kilit}


def look0_ihlalleri(durum: dict) -> list[str]:
    """LOOK=0 denetimi. durum: view_transform, look, exposure, gamma (istege bagli), use_compositing,
    use_compositing_onceki, adlar (kompozitor dugum ve dugum grubu adlari). Bos liste = temiz."""
    ihlal = []
    if durum.get("view_transform") != "Standard":
        ihlal.append(f"view_transform Standard degil ({durum.get('view_transform')!r})")
    if durum.get("look") != "None":
        ihlal.append(f"look None degil ({durum.get('look')!r})")
    pozlama = durum.get("exposure")
    if not isinstance(pozlama, (int, float)) or abs(float(pozlama)) > 1e-6:
        ihlal.append(f"exposure 0 degil ({pozlama!r})")
    if "gamma" in durum and abs(float(durum["gamma"]) - 1.0) > 1e-6:
        ihlal.append(f"gamma 1 degil ({durum['gamma']!r})")
    if "use_compositing" not in durum or durum.get("use_compositing") != durum.get("use_compositing_onceki"):
        ihlal.append("use_compositing degisti")
    grade = [a for a in durum.get("adlar") or [] if str(a).startswith(GRADE_ONEKI)]
    if grade:
        ihlal.append(f"ENV_Grade kompozitor dugumu var: {grade}")
    return ihlal


def _yazma_yollari(job: dict) -> list[str]:
    yollar = [job["cikti_blend"]] if job.get("cikti_blend") else []
    if job.get("render"):
        yollar.append(job["render"]["klasor"])
    yollar += [a["kw"]["out"] for a in job.get("adimlar") or [] if (a.get("kw") or {}).get("out")]
    return yollar


def yazma_yollari_hatasi(job: dict, acik_dosya: str | None) -> str | None:
    """Dagitici kayit oncesi: tum yazma yollari film kokunde mi, cikti girdi/acik dosyayla ayni mi (bpy'siz).

    acik_dosya: Blender'in gercekten actigi .blend (bpy.data.filepath); bos ise (glb) yalniz job girdisi karsilastirilir.
    """
    if not job.get("film"):
        return "job film koku yok."
    kok = Path(job["film"]).resolve()
    for yol in _yazma_yollari(job):
        if not Path(yol).resolve().is_relative_to(kok):
            return f"Yazma yolu film klasoru disinda: {yol}"
    if not job.get("cikti_blend"):
        return None
    cikti = Path(job["cikti_blend"]).resolve()
    kaynaklar = {Path(job["girdi"]).resolve(), *([Path(acik_dosya).resolve()] if acik_dosya else [])}
    if cikti in kaynaklar:
        return "Cikti .blend acik kaynak dosyayla ayni olamaz (kaynak ezilmez)."
    return None


def _sayi(v: float) -> str:
    metin = f"{float(v):.6f}".rstrip("0").rstrip(".")
    return "0" if metin in ("", "-0") else metin


def renk_onerisi(zaman: str, bulut: float = 0.0) -> str | None:
    """Zaman ve bulut orani -> grade.json extra metni (deterministik). noon: None.
    bulut >= 0.6 doygunlugu 0.92 ile sinirlar (eq yoksa eklenir)."""
    if zaman not in ZAMAN_RENK:
        raise ValueError(f"Gecersiz zaman: {zaman!r} (beklenen: {', '.join(ZAMANLAR)})")
    if isinstance(bulut, bool) or not isinstance(bulut, (int, float)) or not 0.0 <= float(bulut) <= 1.0:
        raise ValueError("bulut 0 ile 1 arasinda olmali.")
    taban = ZAMAN_RENK[zaman]
    if taban is None:
        return None
    filtreler = {ad: dict(ayar) for ad, ayar in taban.items()}
    if float(bulut) >= BULUTLU_ESIK:
        eq = filtreler.setdefault("eq", {})
        eq["saturation"] = min(eq.get("saturation", 1.0), BULUTLU_DOYGUNLUK)
    return ",".join(f"{ad}=" + ":".join(f"{a}={_sayi(v)}" for a, v in ayar.items()) for ad, ayar in filtreler.items())
