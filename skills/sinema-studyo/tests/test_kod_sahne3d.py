import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import _kod_sahne3d as s3d
import kod


def test_sahne3d_in_kod_sablonlar():
    assert "sahne3d" in kod.SABLONLAR


def test_glb_discovery_prioritizes_shot_linked_assets(tmp_path):
    nesne = tmp_path / "01_bible" / "referans" / "nesne" / "_glb"
    kar = tmp_path / "01_bible" / "referans" / "karakter" / "_glb"
    nesne.mkdir(parents=True)
    kar.mkdir(parents=True)
    (nesne / "other_box.glb").write_bytes(b"glTF-other")
    (nesne / "white_sahin.glb").write_bytes(b"glTF-sahin")
    (kar / "zombie.glb").write_bytes(b"glTF-zombie")

    shot = {"id": "sc01_sh01", "props": ["white_sahin"], "characters": ["zombie"]}
    found = s3d.glb_varliklari_bul(tmp_path, shot)
    names = [x["ad"] for x in found]
    assert names == ["white_sahin", "zombie"]      # plan baska varliga basvurmaz: ilgisiz model yuklenmez
    assert "other_box" not in names
    # plan hicbir varliga basvurmazsa eski davranis: tum modeller
    assert {x["ad"] for x in s3d.glb_varliklari_bul(tmp_path, {"id": "x"})} == {"other_box", "white_sahin", "zombie"}


@pytest.mark.three_gerekli
def test_html_uret_embeds_glb_and_animation_mixer(tmp_path):
    glb_dir = tmp_path / "01_bible" / "referans" / "nesne" / "_glb"
    glb_dir.mkdir(parents=True)
    (glb_dir / "sahin.glb").write_bytes(b"glTF-demo-bytes")

    shot = {
        "id": "sc01_sh02",
        "purpose": "Sahin Orbit",
        "duration_s": 3.0,
        "props": ["sahin"],
        "move": "slow orbit around car",
    }
    html = kod.html_uret(shot, "demo", "sahne3d", 1920, 1080, 24, film_dir=tmp_path)
    assert "GLTFLoader" in html
    assert "AnimationMixer" in html
    assert "three-sahne3d-glb" in html
    assert '"ad": "sahin"' in html


# --- Yuksek yapi kadraji, animasyon baslangici, Draco ------------------------

import json
import struct

import pytest


def _glb(json_obj):
    """Gecerli basligi ve JSON parcasi olan en kucuk .glb."""
    ham = json.dumps(json_obj).encode("utf-8")
    ham += b" " * (-len(ham) % 4)
    govde = struct.pack("<I4s", len(ham), b"JSON") + ham
    return struct.pack("<4sII", b"glTF", 2, 12 + len(govde)) + govde


def _cfg(html):
    satir = next(s for s in html.splitlines() if s.startswith("const CFG = "))
    return json.loads(satir[len("const CFG = "):].rstrip(";"))


def _mekan_glb(tmp_path, veri, ad="kule"):
    d = tmp_path / "01_bible" / "referans" / "mekan" / "_glb"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{ad}.glb").write_bytes(veri)


def test_param_coz_varsayilanlar_eski_davranisi_korur():
    p = s3d._param_coz({"id": "sc01_sh01"})
    assert p["kadraj"] == "standart"
    assert p["anim_baslangic_s"] is None


def test_param_coz_kadraj_ve_anim_baslangic_okur():
    p = s3d._param_coz({"sahne3d": {"kadraj": "yuksek_yapi", "anim_baslangic_s": 22}})
    assert p["kadraj"] == "yuksek_yapi"
    assert p["anim_baslangic_s"] == 22.0
    assert s3d._param_coz({"sahne3d": {"anim_baslangic_s": 0}})["anim_baslangic_s"] == 0.0


@pytest.mark.parametrize("ham", [{"kadraj": "dev"}, {"anim_baslangic_s": -3}, {"anim_baslangic_s": "abc"},
                                 {"anim_baslangic_s": 99999}, {"anim_baslangic_s": True}])
def test_param_coz_gecersiz_degerde_varsayilana_duser(ham):
    p = s3d._param_coz({"sahne3d": ham})
    assert p["kadraj"] == "standart"
    assert p["anim_baslangic_s"] is None


@pytest.mark.three_gerekli
def test_html_cfg_kadraj_ve_anim_baslangic_tasir(tmp_path):
    _mekan_glb(tmp_path, _glb({"asset": {"version": "2.0"}}))
    shot = {"id": "sc01_sh03", "duration_s": 7, "location": "kule",
            "sahne3d": {"kadraj": "yuksek_yapi", "anim_baslangic_s": 15, "kamera": "crane"}}
    cfg = _cfg(kod.html_uret(shot, "demo", "sahne3d", 1920, 1080, 24, film_dir=tmp_path))
    assert cfg["kadraj"] == "yuksek_yapi"
    assert cfg["anim_baslangic_s"] == 15.0
    assert cfg["kamera"] == "crane"


def test_sablon_yuksek_yapi_ve_anim_baslangici_isler():
    html = s3d.SABLON_HTML.read_text(encoding="utf-8")
    assert "CFG.anim_baslangic_s" in html
    assert "yuksek_yapi" in html
    assert "DRACOLoader" in html


def test_glb_draco_mu():
    assert s3d.glb_draco_mu(_glb({"extensionsUsed": ["KHR_draco_mesh_compression"]})) is True
    assert s3d.glb_draco_mu(_glb({"extensionsUsed": ["KHR_materials_emissive_strength"]})) is False
    assert s3d.glb_draco_mu(_glb({"asset": {}})) is False
    assert s3d.glb_draco_mu(b"glTF-bozuk") is False
    assert s3d.glb_draco_mu(b"") is False


@pytest.mark.three_gerekli
def test_html_draco_cozucuyu_yalniz_gerekince_gomer(tmp_path):
    _mekan_glb(tmp_path, _glb({"asset": {}}))
    shot = {"id": "sc01_sh01", "duration_s": 2}
    assert _cfg(kod.html_uret(shot, "demo", "sahne3d", 640, 360, 24, film_dir=tmp_path))["draco"] is None

    _mekan_glb(tmp_path, _glb({"extensionsUsed": ["KHR_draco_mesh_compression"]}), ad="kule_draco")
    draco = _cfg(kod.html_uret(shot, "demo", "sahne3d", 640, 360, 24, film_dir=tmp_path))["draco"]
    assert draco["wasm_b64"] and draco["js_b64"]
    import base64
    assert base64.b64decode(draco["wasm_b64"])[:4] == b"\x00asm"


def test_sablon_olcegi_animasyonun_son_karesinden_olcer():
    """Kurulum animasyonunda ilk karede parcalar olcek 0'dir: kutu bitmis halden olculmeli."""
    html = s3d.SABLON_HTML.read_text(encoding="utf-8")
    assert "function bitmisPoz(" in html
    assert html.index("bitmisPoz(baseRoot") < html.index("new THREE.Box3().setFromObject(baseRoot)")


def test_sablon_yuksek_yapida_gokyuzu_gunes_ve_gece_isigi_kurar():
    """yuksek_yapi kipi kendi gokyuzunu, gunesini ve gece isik rampasini kurar; standart kip aynen kalir."""
    html = s3d.SABLON_HTML.read_text(encoding="utf-8")
    for ortam in s3d.ORTAMLAR:
        assert f"{ortam}: {{" in html, ortam          # GOK_AYAR her ortam icin tanimli
    assert "const GOK_AYAR" in html
    assert "function gokyuzuKur(" in html and "function gunesKur(" in html
    assert "function isikOrani(" in html
    # standart kipin eski sahnesi yerinde: sokak lambalari, toz parcaciklari, 140 birimlik zemin
    assert "streetLamps.push" in html and "new THREE.Points(" in html and "YUKSEK ? 3000 : 140" in html


def test_sablon_betigi_sozdizimi_gecerli(tmp_path):
    """Sablonun modul betigi node ile ayristirilabilir olmali (fazla ayrac, eksik parantez yakalanir)."""
    import re
    import shutil
    import subprocess

    node = shutil.which("node") or "/opt/homebrew/bin/node"
    if not Path(node).exists():
        pytest.skip("node yok")
    html = s3d.SABLON_HTML.read_text(encoding="utf-8")
    betik = re.search(r'<script type="module">(.*?)</script>', html, re.S).group(1).replace("__CFG__", "{}")
    dosya = tmp_path / "sablon.mjs"
    dosya.write_text(betik, encoding="utf-8")
    r = subprocess.run([node, "--check", str(dosya)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-600:]


def test_sablon_yuksek_yapida_kamera_yukselen_yapiyi_izler():
    """Kurulum surerken kadraj o an var olan yukseklige gore kurulur (bos gokyuzune bakmaz)."""
    html = s3d.SABLON_HTML.read_text(encoding="utf-8")
    assert "function guncelTepe(" in html
    assert "yuksekKamera(e, " in html


# --- Plan ici isik gecisi (ortam_son) ve yuzey dokusu ------------------------

def test_param_coz_ortam_son_okur_ve_gecersizi_atar():
    assert s3d._param_coz({"sahne3d": {"ortam": "altin_saat", "ortam_son": "gun_isigi"}})["ortam_son"] == "gun_isigi"
    assert s3d._param_coz({"sahne3d": {"ortam": "altin_saat"}})["ortam_son"] is None
    assert s3d._param_coz({"sahne3d": {"ortam_son": "ogle"}})["ortam_son"] is None
    # ayni ortama gecis gecis degildir
    assert s3d._param_coz({"sahne3d": {"ortam": "gun_isigi", "ortam_son": "gun_isigi"}})["ortam_son"] is None


@pytest.mark.three_gerekli
def test_html_cfg_ortam_son_tasir(tmp_path):
    _mekan_glb(tmp_path, _glb({"asset": {}}))
    shot = {"id": "sc01_sh06", "duration_s": 8, "sahne3d": {"ortam": "gun_isigi", "ortam_son": "gece_sis", "kadraj": "yuksek_yapi"}}
    cfg = _cfg(kod.html_uret(shot, "demo", "sahne3d", 640, 360, 24, film_dir=tmp_path))
    assert cfg["ortam"] == "gun_isigi" and cfg["ortam_son"] == "gece_sis"


def test_sablon_isik_gecisi_ve_yuzey_dokusu_isler():
    html = s3d.SABLON_HTML.read_text(encoding="utf-8")
    assert "CFG.ortam_son" in html and "function gokKaris(" in html and "function gokUygula(" in html
    assert "function yuzeyDokusuEkle(" in html


@pytest.mark.three_gerekli
def test_yazili_planda_model_yazinin_karsi_tarafina_kayar(tmp_path):
    """Yazi kenar ucte birde durur; yuksek_yapi kadrajinda model karsi tarafa kaydirilir ki ustune binmesin."""
    _mekan_glb(tmp_path, _glb({"asset": {}}))
    shot = {"id": "sc01_sh01", "duration_s": 7, "sahne3d": {"kadraj": "yuksek_yapi"},
            "yazi": {"baslik": "B I M", "konum": "sol"}}
    assert _cfg(kod.html_uret(shot, "demo", "sahne3d", 640, 360, 24, film_dir=tmp_path))["yazi_konum"] == "sol"
    shot["yazi"]["konum"] = "sag"
    assert _cfg(kod.html_uret(shot, "demo", "sahne3d", 640, 360, 24, film_dir=tmp_path))["yazi_konum"] == "sag"
    del shot["yazi"]
    assert _cfg(kod.html_uret(shot, "demo", "sahne3d", 640, 360, 24, film_dir=tmp_path))["yazi_konum"] is None
    html = s3d.SABLON_HTML.read_text(encoding="utf-8")
    assert "CFG.yazi_konum" in html and "setViewOffset" in html


def test_sahne3d_no_hardcoded_yozgat_sign(tmp_path):
    import _kod_sahne3d
    html_src = (Path(__file__).resolve().parent.parent / "scripts" / "_kod_sahne3d.html").read_text(encoding="utf-8")
    assert "YOZGAT" not in html_src
    film = tmp_path / "f"
    film.mkdir()
    html = _kod_sahne3d.html_uret(
        {"id": "sh01", "duration_s": 2.0, "purpose": "tabela sahnesi", "sahne3d": {"tabela_metin": "BOLGE 07\nKAPALI"}},
        film, 1280, 720, 24,
    )
    assert "BOLGE 07" in html


def test_sahne3d_has_shadow_texel_snapping_mie_atmosphere_and_modular_props():
    html_src = (Path(__file__).resolve().parent.parent / "scripts" / "_kod_sahne3d.html").read_text(encoding="utf-8")
    assert "snapShadowCamera" in html_src
    assert "normalBias" in html_src
    assert "miePhase" in html_src
    assert "'bariyer'" in html_src and "'sokak_lambasi'" in html_src
