"""Faz B / B4: Blender ici dagitici (`_blender_paket_ic.py`) statik denetimi. Blender calistirilmaz; yalniz ast."""
import ast
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _blender_paket_kurallar as kur  # noqa: E402

DOSYA = Path(__file__).resolve().parent.parent / "scripts" / "_blender_paket_ic.py"
AGAC = ast.parse(DOSYA.read_text(encoding="utf-8"))
STDLIB_IZINLI = {"json", "os", "sys", "pathlib", "bpy", "_blender_paket_kurallar"}


def _cagri_adi(dugum):
    f = dugum.func
    return f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else ""


def _cagrilar(kok, ad):
    return [d for d in ast.walk(kok) if isinstance(d, ast.Call) and _cagri_adi(d) == ad]


def _fonksiyon(ad):
    return next(d for d in AGAC.body if isinstance(d, ast.FunctionDef) and d.name == ad)


def test_dagitici_upstream_save_kullanmaz():
    for d in ast.walk(AGAC):
        assert not (isinstance(d, ast.Attribute) and d.attr == "cli"), "upstream _bpyx.cli kullanilmaz"
        assert not (isinstance(d, ast.Constant) and d.value == "save"), "upstream save anahtari gecmez"
        assert not (isinstance(d, ast.keyword) and d.arg == "save")
    assert len(_cagrilar(AGAC, "save_as_mainfile")) == 1


def test_her_adimdan_sonra_look0_cagrilir():
    main = _fonksiyon("main")
    donguler = [d for d in ast.walk(main) if isinstance(d, ast.For) and "adimlar" in ast.unparse(d.iter)]
    assert len(donguler) == 1
    govde = donguler[0]
    run = [c for c in _cagrilar(govde, "run")]
    look0 = _cagrilar(govde, "look0_ihlalleri")
    assert run and look0 and min(c.lineno for c in look0) > max(c.lineno for c in run)
    kayit = _cagrilar(main, "save_as_mainfile")[0]
    assert kayit.lineno > govde.end_lineno
    assert any(k.arg == "copy" and ast.unparse(k.value) == "True" for k in kayit.keywords)
    # ihlal varsa kayittan once hata atilir: dongu icinde raise var
    assert any(isinstance(d, ast.Raise) for d in ast.walk(govde))


def test_betik_adi_izin_listesinden():
    yasak = {"importlib", "exec", "eval", "__import__", "compile", "getattr", "subprocess"}
    for d in ast.walk(AGAC):
        if isinstance(d, ast.Name):
            assert d.id not in yasak, d.id
        if isinstance(d, ast.Import):
            for a in d.names:
                assert a.name in STDLIB_IZINLI | set(kur.IZINLI), a.name
        if isinstance(d, ast.ImportFrom):
            assert d.module in STDLIB_IZINLI, d.module
    yukle = _fonksiyon("_yukle")
    yuklenen = {a.name for d in ast.walk(yukle) if isinstance(d, ast.Import) for a in d.names}
    assert yuklenen == set(kur.IZINLI)


def test_vendor_klasoru_sabit():
    metin = DOSYA.read_text(encoding="utf-8")
    assert "vendor_dir" in metin and "VENDOR_DIR" in metin


def test_kayit_girdi_yoluna_yapilamaz():
    main = _fonksiyon("main")
    kayit = _cagrilar(main, "save_as_mainfile")[0]
    karsilastirmalar = [d for d in ast.walk(main) if isinstance(d, ast.Compare)
                        and {"cikti", "girdi"} <= {n.id for n in ast.walk(d) if isinstance(n, ast.Name)}]
    assert karsilastirmalar and min(c.lineno for c in karsilastirmalar) < kayit.lineno


def test_kw_dagiticida_yeniden_dogrulanir():
    main = _fonksiyon("main")
    assert _cagrilar(main, "kw_dogrula")
    assert any(isinstance(d, ast.Compare) and "surum" in ast.unparse(d) for d in ast.walk(main))


def test_kayittan_once_acik_dosya_ve_yol_siniri_denetlenir():
    """M1/M2: save_as_mainfile'dan once yazma_yollari_hatasi(job, bpy.data.filepath) cagrilir."""
    main = _fonksiyon("main")
    kayit = _cagrilar(main, "save_as_mainfile")[0]
    denetim = _cagrilar(main, "yazma_yollari_hatasi")
    assert denetim and min(c.lineno for c in denetim) < kayit.lineno
    assert any("bpy.data.filepath" in ast.unparse(c) for c in denetim if c.lineno < kayit.lineno)
