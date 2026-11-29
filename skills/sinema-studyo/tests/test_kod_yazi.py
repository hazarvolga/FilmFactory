"""Yazi bindirmesi (kinetik tipografi): plan `yazi` alani, kenar yerlesimi, `kod --yazi`, pilot adimi."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import kod  # noqa: E402
import oto  # noqa: E402


def _film(tmp_path, shots):
    film = tmp_path / "yazi-film"
    (film / "03_previz").mkdir(parents=True)
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({"film": "yazi-film", "fps": 24, "shots": shots}, ensure_ascii=False), encoding="utf-8")
    (film / "continuity.json").write_text("{}", encoding="utf-8")
    return film


def _cfg(html):
    satir = next(s for s in html.splitlines() if "const CFG = " in s)
    return json.loads(satir.split("const CFG = ", 1)[1].rstrip().rstrip(";"))


SHOTS = [
    {"id": "sc01_sh01", "engine": "kod", "kod_sablon": "sahne3d", "duration_s": 7,
     "yazi": {"baslik": "B I M", "alt": "Building Information Modeling", "konum": "sol"}},
    {"id": "sc01_sh02", "engine": "kod", "kod_sablon": "sahne3d", "duration_s": 8},
    {"id": "sc01_sh03", "engine": "h3", "duration_s": 3},
]


def test_yazi_coz_temizler_ve_varsayilan_konum_sol():
    assert kod.yazi_coz({"yazi": {"baslik": "  4D ", "alt": " Zaman "}}) == {"baslik": "4D", "alt": "Zaman", "konum": "sol"}
    assert kod.yazi_coz({"yazi": {"baslik": "3D", "konum": "sag"}}) == {"baslik": "3D", "alt": "", "konum": "sag"}
    assert kod.yazi_coz({"yazi": {"baslik": "3D", "konum": "orta"}})["konum"] == "sol"


@pytest.mark.parametrize("shot", [{}, {"yazi": None}, {"yazi": "BIM"}, {"yazi": {"alt": "yalniz alt"}}, {"yazi": {"baslik": "   "}}])
def test_yazi_coz_basliksiz_plan_yazisizdir(shot):
    assert kod.yazi_coz(shot) is None


def test_yazi_html_kenarda_etiketsiz_ve_yazi_tipli():
    html = kod.html_uret(SHOTS[0], "yazi-film", "yazi", 1920, 1080, 24, overlay=True)
    cfg = _cfg(html)
    assert cfg["sablon"] == "yazi" and cfg["overlay"] is True
    assert cfg["yazi"] == {"baslik": "B I M", "alt": "Building Information Modeling", "konum": "sol"}
    assert "function drawYazi(" in html
    assert html.count("@font-face") == 2
    assert "Space Grotesk" in html and "IBM Plex Mono" in html
    assert "—" not in html          # uzun tire yok


def test_yazi_sablonu_kod_sablon_olarak_secilemez():
    assert "yazi" not in kod.SABLONLAR


def test_yazi_kipi_yalniz_yazili_planlari_bindirme_olarak_uretir(tmp_path, capsys):
    film = _film(tmp_path, SHOTS)
    rc = kod.calistir([str(film), "--yazi", "--dry-run", "--json"])
    assert rc == 0
    rapor = json.loads(capsys.readouterr().out)
    assert rapor["overlay"] is True
    assert [p["shot_id"] for p in rapor["planlar"]] == ["sc01_sh01"]
    p = rapor["planlar"][0]
    assert p["sablon"] == "yazi" and p["overlay"] is True
    assert p["cikti_klasor"] == "03_previz/kod/overlays/sc01_sh01"


def test_yazi_kipi_yazili_plan_yoksa_bos_doner(tmp_path, capsys):
    film = _film(tmp_path, [SHOTS[1]])
    assert kod.calistir([str(film), "--yazi", "--dry-run", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["durum"] == "bos"


def test_normal_cekim_yazidan_etkilenmez(tmp_path, capsys):
    film = _film(tmp_path, SHOTS)
    assert kod.calistir([str(film), "--dry-run", "--json"]) == 0
    rapor = json.loads(capsys.readouterr().out)
    assert [(p["shot_id"], p["sablon"], p["overlay"]) for p in rapor["planlar"]] == [
        ("sc01_sh01", "sahne3d", False), ("sc01_sh02", "sahne3d", False)]


def test_kod_sablonunun_betigi_sozdizimi_gecerli(tmp_path):
    node = shutil.which("node") or "/opt/homebrew/bin/node"
    if not Path(node).exists():
        pytest.skip("node yok")
    html = kod.html_uret(SHOTS[0], "yazi-film", "yazi", 1920, 1080, 24, overlay=True)
    betik = re.search(r"<script>(.*?)</script>", html, re.S).group(1)
    dosya = tmp_path / "kod.js"
    dosya.write_text(betik, encoding="utf-8")
    r = subprocess.run([node, "--check", str(dosya)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-600:]


def test_pilot_yazili_kod_plani_varsa_yazi_adimini_planlar(tmp_path):
    film = _film(tmp_path, SHOTS)
    plan, _dk = oto._durak2_plan(film, "taslak", 4)
    adimlar = [(ad, alt, args) for ad, alt, args in plan if alt == "kod"]
    assert ("kod_cekim", "kod", [str(film), "--json"]) in adimlar
    assert ("kod_yazi", "kod", [str(film), "--yazi", "--json"]) in adimlar
    assert adimlar.index(("kod_cekim", "kod", [str(film), "--json"])) < adimlar.index(("kod_yazi", "kod", [str(film), "--yazi", "--json"]))


def test_pilot_yazi_yoksa_yazi_adimi_planlamaz(tmp_path):
    film = _film(tmp_path, [SHOTS[1]])
    plan, _dk = oto._durak2_plan(film, "taslak", 4)
    assert not [1 for ad, _alt, _args in plan if ad == "kod_yazi"]
