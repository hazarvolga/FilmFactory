"""Faz B / B2: bpy'siz paket kurallari (izinli betik/anahtar, LOOK=0 denetimi, zaman -> renk onerisi)."""
import ast
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _blender_paket_kurallar as k  # noqa: E402
import _renk  # noqa: E402

VENDOR = Path(__file__).resolve().parent.parent / "vendor" / "blender-skills"


def _run_parametreleri(betik):
    agac = ast.parse((VENDOR / f"{betik}.py").read_text(encoding="utf-8"))
    run = next(d for d in agac.body if isinstance(d, ast.FunctionDef) and d.name == "run")
    return {a.arg for a in run.args.args + run.args.kwonlyargs}


def test_modul_bpy_import_etmez():
    agac = ast.parse(Path(k.__file__).read_text(encoding="utf-8"))
    kokler = set()
    for d in ast.walk(agac):
        if isinstance(d, ast.Import):
            kokler |= {a.name.split(".")[0] for a in d.names}
        elif isinstance(d, ast.ImportFrom):
            kokler.add((d.module or "").split(".")[0])
    assert not kokler & {"bpy", "bmesh", "mathutils", "_ortak", "_renk"}


def test_izinli_kw_upstream_run_imzasinin_alt_kumesi():
    assert set(k.IZINLI) == {"qa_check", "review_shots", "scene_audit", "scene_mood", "precipitation",
                             "surface_weather", "lightning", "turntable"}
    for betik, anahtarlar in k.IZINLI.items():
        assert anahtarlar <= _run_parametreleri(betik), betik
        assert "save" not in anahtarlar
    assert "fix" not in k.IZINLI["scene_audit"]
    assert "hdri" not in k.IZINLI["turntable"]


def test_kw_dogrula_bilinmeyen_anahtar_reddedilir():
    with pytest.raises(ValueError, match="izinli olmayan"):
        k.kw_dogrula("qa_check", {"profile": "render", "save": "/tmp/x.blend"})
    with pytest.raises(ValueError, match="izin listesinde"):
        k.kw_dogrula("batch_process", {})


def test_kw_dogrula_kilitli_anahtar_reddedilir():
    for anahtar, deger in (("grade", True), ("keep_view", False), ("use_exposure", True), ("mood", "horror")):
        with pytest.raises(ValueError, match="kilitli"):
            k.kw_dogrula("scene_mood", {"time": "golden", anahtar: deger})


def test_kilitli_kw_her_zaman_eklenir_girdi_degismez():
    girdi = {"time": "golden"}
    sonuc = k.kw_dogrula("scene_mood", girdi)
    assert sonuc == {"time": "golden", "keep_view": True, "grade": False, "use_exposure": False, "mood": "none"}
    assert girdi == {"time": "golden"}
    assert k.kw_dogrula("scene_mood", sonuc) == sonuc  # dagitici yeniden denetimi ayni kilitli degerleri kabul eder


def _temiz():
    return {"view_transform": "Standard", "look": "None", "exposure": 0.0, "gamma": 1.0,
            "use_compositing": False, "use_compositing_onceki": False, "adlar": ["Render Layers", "Composite"]}


def test_look0_ihlalleri():
    assert k.look0_ihlalleri(_temiz()) == []
    bozuklar = [
        {"view_transform": "AgX"}, {"look": "AgX - Punchy"}, {"exposure": 0.5}, {"gamma": 1.2},
        {"use_compositing": True}, {"adlar": ["ENV_Grade_Bloom"]}, {"adlar": ["ENV_Grade"]},
    ]
    metinler = []
    for bozuk in bozuklar:
        ihlal = k.look0_ihlalleri({**_temiz(), **bozuk})
        assert len(ihlal) == 1, bozuk
        metinler.append(ihlal[0])
    assert len(set(metinler)) >= 6
    hepsi = {**_temiz(), "view_transform": "AgX", "look": "AgX - Punchy", "exposure": 0.5}
    assert len(k.look0_ihlalleri(hepsi)) == 3


def test_look0_eksik_alan_ihlaldir():
    assert k.look0_ihlalleri({}) != []


def test_zaman_renk_extra_dogrulanir():
    assert set(k.ZAMAN_RENK) == set(k.ZAMANLAR)
    for zaman in k.ZAMANLAR:
        for bulut in (0.0, 0.3, 0.8):
            oneri = k.renk_onerisi(zaman, bulut)
            if zaman == "noon":
                assert oneri is None
                continue
            assert oneri and _renk.extra_dogrula(oneri) == oneri
            sat = _renk.extra_ayristir(oneri).get("eq", {}).get("saturation", 1.0)
            if bulut >= 0.6:
                assert sat <= 0.92
    gece = _renk.extra_ayristir(k.renk_onerisi("night", 0.0))
    assert gece["eq"]["saturation"] == 0.85
    sicak = _renk.extra_ayristir(k.renk_onerisi("golden", 0.0))["colorbalance"]
    assert sicak["rs"] > 0 > sicak["bs"]
    soguk = _renk.extra_ayristir(k.renk_onerisi("blue_hour", 0.0))["colorbalance"]
    assert soguk["bs"] > 0 > soguk["rs"]


def test_renk_onerisi_gecersiz_girdi():
    with pytest.raises(ValueError):
        k.renk_onerisi("dusk", 0.0)
    with pytest.raises(ValueError):
        k.renk_onerisi("golden", 1.5)


def test_hava_tur_esleme():
    assert k.HAVA_TURLERI == {"yagmur": "rain", "kar": "snow", "toz": "dust", "kul": "ash", "kor": "embers"}
    assert k.SIDDETLER == ("light", "moderate", "heavy", "storm")


def _job(kok, **ek):
    return {"film": str(kok), "girdi": str(kok / "a.blend"), "cikti_blend": str(kok / "a.atmosfer.blend"),
            "render": None, "adimlar": [], **ek}


def test_yazma_yollari_film_icinde_kalir(tmp_path):
    """M2: dagitici yazma yollarini (cikti, render klasoru, review_shots out) film kokune yeniden sinirlar."""
    kok = tmp_path / "film"
    kok.mkdir()
    assert k.yazma_yollari_hatasi(_job(kok), None) is None
    assert "disinda" in k.yazma_yollari_hatasi(_job(kok, cikti_blend=str(tmp_path / "x.blend")), None)
    assert "disinda" in k.yazma_yollari_hatasi(_job(kok, render={"klasor": str(tmp_path / "png")}), None)
    adim = {"betik": "review_shots", "kw": {"out": str(tmp_path / "r.png")}}
    assert "disinda" in k.yazma_yollari_hatasi(_job(kok, adimlar=[adim]), None)
    assert "film koku" in k.yazma_yollari_hatasi({**_job(kok), "film": None}, None)


def test_cikti_acik_dosyayla_ayni_olamaz(tmp_path):
    """M1: Blender'in gercekten actigi dosya (bpy.data.filepath) da karsilastirilir."""
    kok = tmp_path / "film"
    kok.mkdir()
    job = _job(kok)
    assert "kaynak ezilmez" in k.yazma_yollari_hatasi(job, job["cikti_blend"])
    assert "kaynak ezilmez" in k.yazma_yollari_hatasi({**job, "cikti_blend": job["girdi"]}, None)
    assert k.yazma_yollari_hatasi(job, job["girdi"]) is None
    assert k.yazma_yollari_hatasi(job, "") is None  # glb girdisinde acik dosya yok
