"""Faz B / B1: vendor edilen EL4CTEO/blender-skills betiklerinin butunlugu.

Betikler hic calistirilmaz (bpy yok): yalniz sha256, lisans, yasakli desen ve ast denetimi.
Sessiz bir degisiklik (yama, yeni dosya, yeni import) bu testleri kirar.
"""
import ast
import hashlib
import re
from pathlib import Path

VENDOR = Path(__file__).resolve().parent.parent / "vendor" / "blender-skills"
COMMIT = "71f20f214239fa50b39b5a5fce7bc374899c9848"

# Karar 1 (alt plan 2026-12-04-faz-b-blender.md): beklenen sha256 listesi
BEKLENEN_SHA = {
    "_bpyx.py": "90f44d70198b199cd922e4e57f7e55c56a3041d3a498ef7d444b019f9795d2ff",
    "qa_check.py": "25622654b48111a350a5b5461c064a7437175e1bde9d2b3c56dcbac8bfcfe1d3",
    "review_shots.py": "3eccdd90612d776eb1e6656f7eba9d9536f9b2644012e7d20f3e260d1f2e553b",
    "scene_audit.py": "a7baf10fb5a25acaf87d1024e5ec5fb89aee43b7ebff0f8598c4667cef64ae5b",
    "scene_mood.py": "c82cd0a010ac657df727301a89403cc9f5c599bda84349e2e80ed3c2f6d0b134",
    "precipitation.py": "063fde91806f683b01172a1478c946a6bf8fd7b7f451f76111017766873f047b",
    "surface_weather.py": "9ab45b1e6b668d25956296595e4d617dbf553af2af1bd0523bf0cccb40baea77",
    "lightning.py": "68177d83b754e8140ea8807962c8d3c984667c32332ed6a258c15d271750854e",
    "turntable.py": "a12ee7be3fcf8bd9653f285932286dfe71f6534668d9cf3a52e63234ee972483",
    "LICENSE": "d81d0037e3a29a01ccfefaae420d5ba73e905cabf3995700e9075c7205c06cc5",
}
BEKLENEN_DOSYALAR = set(BEKLENEN_SHA) | {"UPSTREAM.md"}
IZINLI_IMPORT = {"bpy", "bmesh", "mathutils", "bpy_extras", "numpy", "math", "os", "sys", "json", "argparse",
                 "random", "collections", "tempfile", "re", "_bpyx"}
# Yerlesik exec/eval/compile cagrisi yasak; `re.compile(` gibi nitelikli cagri yasak degil (scene_audit kullanir).
# `socket`/`requests` yalniz modul kullanimi olarak: `new_socket`, `from_socket` bpy dugum API'si, "a socket reaches"
# docstring metnidir (qa_check), ag degil. Import koku ayrica test_import_izin_listesi ile kapali.
YASAKLI = re.compile(r"\bsubprocess\b|(?<![\w.])socket\.|import\s+socket\b|\burllib\b|(?<![\w.])requests\.|"
                     r"import\s+requests\b|http\.client|(?<![\w.])eval\(|"
                     r"(?<![\w.])exec\(|(?<![\w.])compile\(|__import__|\bimportlib\b")


def _py_dosyalari():
    return sorted(p for p in VENDOR.glob("*.py"))


def _upstream_tablosu():
    """UPSTREAM.md icindeki `| dosya | upstream yolu | sha256 |` satirlari -> {dosya: sha256}."""
    tablo = {}
    for satir in (VENDOR / "UPSTREAM.md").read_text(encoding="utf-8").splitlines():
        hucre = [h.strip().strip("`") for h in satir.strip().strip("|").split("|")]
        if len(hucre) == 3 and re.fullmatch(r"[0-9a-f]{64}", hucre[2]):
            tablo[hucre[0]] = hucre[2]
    return tablo


def test_vendor_dosya_kumesi_tam():
    bulunan = {p.name for p in VENDOR.iterdir() if p.name != "__pycache__"}
    assert bulunan == BEKLENEN_DOSYALAR
    assert not (VENDOR / "batch_process.py").exists() and not (VENDOR / "run_in_blender.py").exists()


def test_vendor_sha256_upstream_md_ile_ayni():
    tablo = _upstream_tablosu()
    assert tablo == BEKLENEN_SHA
    for ad, sha in BEKLENEN_SHA.items():
        assert hashlib.sha256((VENDOR / ad).read_bytes()).hexdigest() == sha, ad


def test_upstream_md_commit_ve_yama_yok():
    metin = (VENDOR / "UPSTREAM.md").read_text(encoding="utf-8")
    assert COMMIT in metin
    assert "yerel yama: yok" in metin.lower()


def test_license_mit_ve_telif():
    metin = (VENDOR / "LICENSE").read_text(encoding="utf-8")
    assert "MIT License" in metin and "EL4CTEO" in metin


def test_yasakli_desen_yok():
    for p in _py_dosyalari():
        eslesme = YASAKLI.search(p.read_text(encoding="utf-8"))
        assert eslesme is None, f"{p.name}: {eslesme.group(0) if eslesme else ''}"


def test_yasakli_desen_kendisi_calisir():
    for ornek in ("import subprocess", "eval(x)", "exec(k)", "compile(s, 'f', 'exec')", "__import__('os')",
                  "import importlib", "import socket", "socket.create_connection(a)", "requests.get(u)", "from urllib import request"):
        assert YASAKLI.search(ornek), ornek
    for temiz in ("re.compile(r'x')", "nt.interface.new_socket('a')", "lk.from_socket", "pairs a socket reaches"):
        assert not YASAKLI.search(temiz), temiz


def test_import_izin_listesi():
    for p in _py_dosyalari():
        for dugum in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if isinstance(dugum, ast.Import):
                kokler = {a.name.split(".")[0] for a in dugum.names}
            elif isinstance(dugum, ast.ImportFrom):
                kokler = {(dugum.module or "").split(".")[0]}
            else:
                continue
            assert kokler <= IZINLI_IMPORT, f"{p.name}: {kokler - IZINLI_IMPORT}"


def test_her_betik_ayristirilir_ve_run_var():
    for p in _py_dosyalari():
        agac = ast.parse(p.read_text(encoding="utf-8"))
        if p.name == "_bpyx.py":
            continue
        run = next((d for d in agac.body if isinstance(d, ast.FunctionDef) and d.name == "run"), None)
        assert run is not None, p.name
        assert run.args.kwarg is not None and run.args.kwarg.arg == "_", p.name
