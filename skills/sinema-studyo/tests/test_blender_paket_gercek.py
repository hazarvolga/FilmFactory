"""Faz B / B9: istege bagli gercek headless Blender duman testleri (paket dagiticisi uctan uca).
Yalniz `FF_BLENDER_TESTS=1` ve Blender 5.2+ varsa kosar (conftest `blender` isareti); fazda kosturulmadi."""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import pytest

import _blender_paket as bp
import _blender_sahne_kur as bsk

KUP_KUR = ("import bpy; bpy.ops.wm.read_factory_settings(use_empty=False); "
           "bpy.context.scene.camera = bpy.data.objects.get('Camera'); "
           "bpy.ops.wm.save_as_mainfile(filepath={yol!r})")
LOOK_OKU = ("import bpy, json; vs = bpy.context.scene.view_settings; "
            "print('LOOK=' + json.dumps({'vt': vs.view_transform, 'look': vs.look, 'exp': vs.exposure, "
            "'koll': sorted(c.name for c in bpy.data.collections), "
            "'mat': sorted(m.name for m in bpy.data.materials if m.get('env_weather'))}))")
# LOOK_OKU .format() ile kullanilmaz: suslu parantez tek olmali (cift parantez Blender'da {dict} kumesi -> TypeError).


@pytest.fixture
def blender():
    yol = bsk.blender_bul()
    surum = bp._surum_sor(yol)
    if not bp.surum_uygun(surum):
        pytest.skip(f"Blender 5.2+ gerekli (bulunan {surum})")
    return yol


def _film(tmp_path, blender) -> Path:
    film = tmp_path / "gercek-film"
    (film / "03_previz" / "blender").mkdir(parents=True)
    (film / "01_bible" / "referans" / "nesne").mkdir(parents=True)
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [{"id": "sh01", "scene": 1}]}), encoding="utf-8")
    kaynak = film / "03_previz" / "blender" / "sh01.blend"
    subprocess.run([blender, "--background", "--factory-startup", "--python-expr", KUP_KUR.format(yol=str(kaynak))],
                   check=True, capture_output=True, timeout=180)
    return film.resolve()


def _durum(blender, blend: Path) -> dict:
    out = subprocess.run([blender, "--background", "--factory-startup", str(blend), "--python-expr", LOOK_OKU],
                         check=True, capture_output=True, text=True, timeout=180).stdout
    return json.loads(next(s for s in out.splitlines() if s.startswith("LOOK="))[5:])


def _sha(yol: Path) -> str:
    return hashlib.sha256(yol.read_bytes()).hexdigest()


@pytest.mark.blender
def test_gercek_qa_kup(tmp_path, blender):
    film = _film(tmp_path, blender)
    sonuc = bp.calistir_plan(bp.plan_kur(film, "qa", plan="sh01"), blender=blender)
    rapor = json.loads((film / sonuc["rapor"]).read_text(encoding="utf-8"))
    assert rapor["ok"] is True and rapor["adimlar"][0]["sonuc"]["pass"] is True


@pytest.mark.blender
def test_gercek_atmosfer_golden_look0(tmp_path, blender):
    film = _film(tmp_path, blender)
    kaynak = film / "03_previz" / "blender" / "sh01.blend"
    once = _sha(kaynak)
    sonuc = bp.calistir_plan(bp.plan_kur(film, "atmosfer", plan="sh01", zaman="golden"), blender=blender)
    durum = _durum(blender, film / sonuc["cikti_blend"])
    assert durum["vt"] == "Standard" and durum["look"] == "None" and durum["exp"] == 0
    assert "ENV_Mood" in durum["koll"]
    assert _sha(kaynak) == once


@pytest.mark.blender
def test_gercek_hava_kaldir_geri_alir(tmp_path, blender):
    film = _film(tmp_path, blender)
    bp.calistir_plan(bp.plan_kur(film, "hava", plan="sh01", tur="yagmur", islaklik=0.6, max_parcacik=2000),
                     blender=blender)
    hava = film / "03_previz" / "blender" / "sh01.hava.blend"
    assert _durum(blender, hava)["mat"]
    sonuc = bp.calistir_plan(bp.plan_kur(film, "hava", plan="sh01", kaldir=True), blender=blender)
    assert _durum(blender, film / sonuc["cikti_blend"])["mat"] == []


@pytest.mark.blender
def test_gercek_turntable_dort_png_256px(tmp_path, blender):
    film = _film(tmp_path, blender)
    glb = film / "01_bible" / "referans" / "nesne" / "kup.glb"
    subprocess.run([blender, "--background", "--factory-startup", "--python-expr",
                    f"import bpy; bpy.ops.export_scene.gltf(filepath={str(glb)!r}, use_selection=False)"],
                   check=True, capture_output=True, timeout=180)
    (film / "continuity.json").write_text(json.dumps({"objects": {"kup": {"glb": "01_bible/referans/nesne/kup.glb"}}}),
                                          encoding="utf-8")
    plan = bp.plan_kur(film, "turntable", grup="nesne", ad="kup", boyut="256x256", onay=True)
    sonuc = bp.calistir_plan(plan, blender=blender, bellek=lambda: [])  # testte MLX modellerine dokunulmaz
    assert [Path(p).name for p in sonuc["gorseller"]] == ["on.png", "uc_ceyrek.png", "profil.png", "arka.png"]
    for p in sonuc["gorseller"]:
        assert (film / p).stat().st_size > 0


GRADE_EKLE = ("import bpy; g = bpy.data.node_groups.new('ENV_Grade_eski', 'CompositorNodeTree'); "
              "g.use_fake_user = True; bpy.ops.wm.save_mainfile()")


@pytest.mark.blender
def test_gercek_look0_ihlalinde_cikti_kaydedilmez(tmp_path, blender):
    """M7: girdi .blend'de ENV_Grade kompozitor grubu varsa dagitici ok:false doner, cikti .blend yazilmaz."""
    film = _film(tmp_path, blender)
    kaynak = film / "03_previz" / "blender" / "sh01.blend"
    subprocess.run([blender, "--background", "--factory-startup", str(kaynak), "--python-expr", GRADE_EKLE],
                   check=True, capture_output=True, timeout=180)
    once = _sha(kaynak)
    plan = bp.plan_kur(film, "atmosfer", plan="sh01", zaman="golden")
    with pytest.raises(RuntimeError, match="LOOK=0 ihlali"):
        bp.calistir_plan(plan, blender=blender)
    assert not (film / plan["cikti_blend"]).exists()
    assert _sha(kaynak) == once
