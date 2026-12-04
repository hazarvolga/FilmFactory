"""Secmeli kod motorlari (_kod_motor.py): cinecode ana motor, HyperFrames ve Remotion secmeli."""
import json
import re
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _kod_motor  # noqa: E402
import kod  # noqa: E402


def _bin_kur(kok: Path, ad: str) -> Path:
    yol = kok / ad / "node_modules" / ".bin" / ad
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text("#!/bin/sh\n", encoding="utf-8")
    return yol


def _tarayici_kur(kok: Path) -> Path:
    yol = kok / "remotion" / "node_modules" / ".remotion" / "chrome-headless-shell"
    yol.mkdir(parents=True, exist_ok=True)
    return yol


def _film(tmp_path: Path, **kok_alanlari) -> Path:
    film = tmp_path / "film"
    (film / "03_previz").mkdir(parents=True)
    sl = {"film": "film", "shots": [], **kok_alanlari}
    (film / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")
    return film


def test_motor_listesi_ve_varsayilan():
    assert _kod_motor.KOD_MOTORLARI == ("cinecode", "hyperframes", "remotion")
    assert _kod_motor.VARSAYILAN_MOTOR == "cinecode"


def test_motor_sec_oncelik_cli_plan_proje_varsayilan():
    shot = {"kod_motoru": "hyperframes"}
    proje = {"kod_motoru": "remotion"}
    assert _kod_motor.motor_sec(shot, "cinecode", proje) == "cinecode"
    assert _kod_motor.motor_sec(shot, None, proje) == "hyperframes"
    assert _kod_motor.motor_sec({}, None, proje) == "remotion"
    assert _kod_motor.motor_sec({}, None, {}) == "cinecode"
    assert _kod_motor.motor_sec({"kod_motoru": ""}, None, None) == "cinecode"


@pytest.mark.parametrize("cli,shot,proje", [
    ("blender", {}, {}),
    (None, {"kod_motoru": "h3"}, {}),
    (None, {}, {"kod_motoru": "gsap"}),
])
def test_motor_sec_gecersiz_deger_hata(cli, shot, proje):
    with pytest.raises(ValueError):
        _kod_motor.motor_sec(shot, cli, proje)


def test_motor_hazir_cinecode_node_ve_capture(monkeypatch, tmp_path):
    monkeypatch.setattr(kod, "node_bul", lambda: "/usr/bin/node")
    monkeypatch.setattr(kod, "capture_bul", lambda: tmp_path / "capture.mjs")
    assert _kod_motor.motor_hazir("cinecode") == (True, "")
    monkeypatch.setattr(kod, "capture_bul", lambda: None)
    ok, neden = _kod_motor.motor_hazir("cinecode")
    assert ok is False and "capture.mjs" in neden
    monkeypatch.setattr(kod, "node_bul", lambda: None)
    ok, neden = _kod_motor.motor_hazir("cinecode")
    assert ok is False and "node" in neden.lower()


def test_motor_hazir_hyperframes_cli_varligi(monkeypatch, tmp_path):
    monkeypatch.setattr(_kod_motor, "MOTOR_KOK", tmp_path)
    ok, neden = _kod_motor.motor_hazir("hyperframes")
    assert ok is False and "HyperFrames" in neden
    _bin_kur(tmp_path, "hyperframes")
    assert _kod_motor.motor_hazir("hyperframes") == (True, "")


def test_motor_hazir_remotion_cli_ve_lisans(monkeypatch, tmp_path):
    monkeypatch.setattr(_kod_motor, "MOTOR_KOK", tmp_path)
    ok, neden = _kod_motor.motor_hazir("remotion")
    assert ok is False and "Remotion" in neden
    _bin_kur(tmp_path, "remotion")
    ok, neden = _kod_motor.motor_hazir("remotion")
    assert ok is False
    assert neden == "Remotion tarayıcısı kurulu değil: motorlar/remotion içinde npx remotion browser ensure"
    _tarayici_kur(tmp_path)
    assert _kod_motor.motor_hazir("remotion") == (True, "")      # film yoksa yalniz CLI ve tarayici denetlenir

    film = _film(tmp_path)
    ok, neden = _kod_motor.motor_hazir("remotion", film)
    assert ok is False
    assert neden == "Remotion lisansını yönetmen kabul etmeli (4+ çalışanlı şirketler için ücretli)"

    film_kabul = _film(tmp_path / "b", remotion_lisans_kabul=True)
    assert _kod_motor.motor_hazir("remotion", film_kabul) == (True, "")
    film_metin = _film(tmp_path / "c", remotion_lisans_kabul="true")   # yalniz gercek True kabul
    assert _kod_motor.motor_hazir("remotion", film_metin)[0] is False


def test_motor_hazir_bilinmeyen_motor():
    ok, neden = _kod_motor.motor_hazir("gsap")
    assert ok is False and "gsap" in neden


def test_sablon_destegi():
    assert _kod_motor.remotion_sablon_destekli("baslik") is True
    assert _kod_motor.remotion_sablon_destekli("jenerik") is True
    for s in ("pafta", "veri", "mimari", "sahne3d", None):
        assert _kod_motor.remotion_sablon_destekli(s) is False
    for s in ("pafta", "baslik", "veri", "jenerik"):
        assert _kod_motor.hyperframes_sablon_destekli(s) is True
    for s in ("mimari", "sahne3d"):
        assert _kod_motor.hyperframes_sablon_destekli(s) is False


def test_sarmala_hyperframes_kok_kompozisyon_ve_seek_koprusu():
    html = kod.html_uret({"id": "sc01_sh01", "purpose": "Acilis", "duration_s": 4}, "film", "baslik", 1920, 1080, 24)
    sarili = _kod_motor.sarmala_hyperframes(html, 1920, 1080, 24, 4.0)
    kok = re.search(r"<div[^>]*data-composition-id=[^>]*>", sarili)
    assert kok, "kok kompozisyon div'i yok"
    etiket = kok.group(0)
    for parca in ('data-width="1920"', 'data-height="1080"', 'data-duration="4"', 'data-fps="24"', 'data-start="0"'):
        assert parca in etiket
    # kanvas kok kompozisyonun icinde, kod.py sozlesmesi korunur
    assert sarili.index(etiket) < sarili.index('<canvas id="c">') < sarili.rindex("</div>")
    assert "window.captureFrame" in sarili and "window.READY" in sarili
    # hf-seek (saniye) -> kod.py seek mesaji (kare)
    assert "addEventListener('hf-seek'" in sarili
    assert "e.detail.time" in sarili
    assert "type: 'seek'" in sarili and "frame" in sarili
    assert "waitUntil" in sarili
    assert sarili.count("<body") == 1 and sarili.count("</body>") == 1


def test_sarmala_hyperframes_body_yoksa_hata():
    with pytest.raises(ValueError):
        _kod_motor.sarmala_hyperframes("<canvas></canvas>", 1920, 1080, 24, 2.0)


def test_komut_uret_hyperframes(monkeypatch, tmp_path):
    monkeypatch.setattr(_kod_motor, "MOTOR_KOK", tmp_path)
    bin_yol = _bin_kur(tmp_path, "hyperframes")
    komut, cwd = _kod_motor.komut_uret(
        "hyperframes", html_yol=tmp_path / "kod" / "_hf_sc01.html", cikti=tmp_path / "t.mp4", fps=24,
    )
    assert komut[:3] == [str(bin_yol), "render", str(tmp_path / "kod")]
    assert komut[komut.index("-c") + 1] == "_hf_sc01.html"
    assert komut[komut.index("-o") + 1] == str(tmp_path / "t.mp4")
    assert komut[komut.index("--fps") + 1] == "24"
    assert komut[komut.index("--format") + 1] == "mp4"
    assert komut[komut.index("--crf") + 1] == "17"
    assert cwd == tmp_path / "kod"


def test_komut_uret_remotion(monkeypatch, tmp_path):
    monkeypatch.setattr(_kod_motor, "MOTOR_KOK", tmp_path)
    bin_yol = _bin_kur(tmp_path, "remotion")
    props = tmp_path / "p.json"
    komut, cwd = _kod_motor.komut_uret("remotion", sablon="jenerik", cikti=tmp_path / "t.mp4", props_yol=props)
    assert komut[:5] == [str(bin_yol), "render", str(tmp_path / "remotion" / "src" / "index.ts"),
                         "Jenerik", str(tmp_path / "t.mp4")]
    assert f"--props={props}" in komut
    assert "--codec=h264" in komut
    assert cwd == tmp_path / "remotion"
    with pytest.raises(ValueError):
        _kod_motor.komut_uret("remotion", sablon="pafta", cikti=tmp_path / "t.mp4", props_yol=props)
    with pytest.raises(ValueError):
        _kod_motor.komut_uret("cinecode", cikti=tmp_path / "t.mp4")


def test_remotion_props_plan_metni_ve_kare_bilgisi():
    shot = {"id": "sc02_sh01", "scene": 2, "purpose": "Kapanis", "duration_s": 3.0,
            "niyet": {"soz": "Lacivert #0B1220 uzerinde amber #F59E0B yazi."}}
    p = _kod_motor.remotion_props(shot, "film", "baslik", 1920, 804, 24)
    assert p["baslik"] == "Kapanis"
    assert p["aciklama"].startswith("Lacivert")
    assert (p["width"], p["height"], p["fps"], p["frames"]) == (1920, 804, 24, 72)
    assert p["colors"]["bg"] == "#0B1220" and p["colors"]["accent"] == "#F59E0B"


def test_remotion_iskeleti_depoda():
    kok = Path(_kod_motor.__file__).resolve().parent.parent / "motorlar" / "remotion"
    index = (kok / "src" / "index.ts").read_text(encoding="utf-8")
    root = (kok / "src" / "Root.tsx").read_text(encoding="utf-8")
    assert "registerRoot" in index
    assert 'id="Baslik"' in root and 'id="Jenerik"' in root
    assert "calculateMetadata" in root
    assert (kok / "remotion.config.ts").is_file()


def test_doctor_satirlari_opsiyonel(monkeypatch, tmp_path):
    monkeypatch.setattr(_kod_motor, "MOTOR_KOK", tmp_path)
    _bin_kur(tmp_path, "hyperframes")
    satirlar = _kod_motor.doctor_satirlari()
    adlar = {s["ad"]: s for s in satirlar}
    assert set(adlar) == {"HyperFrames CLI", "Remotion CLI"}
    assert all(s["seviye"] == "OPSIYONEL" for s in satirlar)
    assert adlar["HyperFrames CLI"]["ok"] is True
    assert adlar["Remotion CLI"]["ok"] is False


def test_doctor_remotion_tarayici_yoksa_indirme_uyarisi(monkeypatch, tmp_path):
    monkeypatch.setattr(_kod_motor, "MOTOR_KOK", tmp_path)
    _bin_kur(tmp_path, "remotion")
    satir = {s["ad"]: s for s in _kod_motor.doctor_satirlari()}["Remotion CLI"]
    assert satir["ok"] is False
    assert "ilk render'da internetten tarayıcı indirir" in satir["detay"]
    assert "npx remotion browser ensure" in satir["detay"]
    _tarayici_kur(tmp_path)
    satir = {s["ad"]: s for s in _kod_motor.doctor_satirlari()}["Remotion CLI"]
    assert satir["ok"] is True and "internetten" not in satir["detay"]


def test_ajan_ve_pilot_remotion_lisansini_yazmaz():
    """Remotion lisans beyani yalniz yonetmenin arayuzden isaretledigi alandir; hicbir betik onu True yazmaz."""
    yazma = re.compile(r"remotion_lisans_kabul['\"]\s*\]\s*=|['\"]remotion_lisans_kabul['\"]\s*:\s*True")
    for py in SCRIPTS_DIR.glob("*.py"):
        assert not yazma.search(py.read_text(encoding="utf-8", errors="replace")), py.name
    for ad in ("oto.py", "_pilot_uretici.py"):
        assert "remotion_lisans_kabul" not in (SCRIPTS_DIR / ad).read_text(encoding="utf-8")


# --- kod.py --motor entegrasyonu ---

def _kod_film(tmp_path: Path, shots=None, **kok) -> Path:
    film = tmp_path / "kod-film"
    (film / "03_previz").mkdir(parents=True)
    shots = shots or [{"id": "sc01_sh01", "scene": 1, "engine": "kod", "purpose": "Acilis", "duration_s": 2.0,
                       "kod_sablon": "baslik"}]
    sl = {"film": "kod-film", "fps": 24, "territory": ["TR"], "shots": shots, **kok}
    (film / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")
    return film


@pytest.fixture
def motorlar_kurulu(monkeypatch, tmp_path):
    kok = tmp_path / "motorlar"
    monkeypatch.setattr(_kod_motor, "MOTOR_KOK", kok)
    _bin_kur(kok, "hyperframes")
    _bin_kur(kok, "remotion")
    _tarayici_kur(kok)
    cap = tmp_path / "capture.mjs"
    cap.write_text("// sahte", encoding="utf-8")
    monkeypatch.setenv("CINECODE_CAPTURE", str(cap))
    monkeypatch.setattr(kod, "node_bul", lambda: "/usr/bin/node")
    return kok


def test_kod_dry_run_varsayilan_motor_cinecode(tmp_path, motorlar_kurulu, capsys):
    film = _kod_film(tmp_path)
    assert kod.calistir([str(film), "--dry-run", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["motor"] == "cinecode" and out["motor_hazir"] is True
    p = out["planlar"][0]
    assert p["motor"] == "cinecode" and p["motor_hazir"] is True
    assert "--url" in p["komut"]          # cinecode komutu degismedi


def test_kod_dry_run_hyperframes_motoru(tmp_path, motorlar_kurulu, capsys):
    film = _kod_film(tmp_path)
    assert kod.calistir([str(film), "--dry-run", "--json", "--motor", "hyperframes"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["motor"] == "hyperframes" and out["motor_hazir"] is True
    p = out["planlar"][0]
    assert p["motor"] == "hyperframes"
    assert p["komut"][1] == "render"
    assert p["html"] == "03_previz/kod/_hf_sc01_sh01.html"
    assert p["cikti_mp4"] == "04_cekim/takes/sc01_sh01__kod__s1.mp4"
    assert not (film / "03_previz" / "kod").exists()


def test_kod_plan_ve_proje_kod_motoru_okunur(tmp_path, motorlar_kurulu, capsys):
    shots = [
        {"id": "sc01_sh01", "engine": "kod", "duration_s": 2.0, "kod_sablon": "baslik", "kod_motoru": "hyperframes"},
        {"id": "sc01_sh02", "engine": "kod", "duration_s": 2.0, "kod_sablon": "jenerik"},
    ]
    film = _kod_film(tmp_path, shots, kod_motoru="remotion", remotion_lisans_kabul=True)
    assert kod.calistir([str(film), "--dry-run", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["motor"] == "remotion"
    assert [p["motor"] for p in out["planlar"]] == ["hyperframes", "remotion"]
    assert out["planlar"][1]["komut"][3] == "Jenerik"


def test_kod_remotion_desteklenmeyen_sablon_hata(tmp_path, motorlar_kurulu, capsys):
    film = _kod_film(tmp_path, remotion_lisans_kabul=True)
    rc = kod.calistir([str(film), "--dry-run", "--json", "--motor", "remotion", "--sablon", "pafta"])
    assert rc == 2
    hata = capsys.readouterr().err
    assert "Remotion" in hata and "baslik" in hata and "jenerik" in hata


def test_kod_hyperframes_3b_sablon_hata(tmp_path, motorlar_kurulu, capsys):
    film = _kod_film(tmp_path)
    rc = kod.calistir([str(film), "--dry-run", "--json", "--motor", "hyperframes", "--sablon", "mimari"])
    assert rc == 2
    assert "HyperFrames" in capsys.readouterr().err


def test_kod_overlay_yalniz_cinecode(tmp_path, motorlar_kurulu, capsys):
    film = _kod_film(tmp_path)
    rc = kod.calistir([str(film), "--dry-run", "--json", "--motor", "hyperframes", "--overlay"])
    assert rc == 2
    assert "cinecode" in capsys.readouterr().err


def test_kod_gecersiz_motor_argparse(tmp_path):
    film = _kod_film(tmp_path)
    with pytest.raises(SystemExit) as e:
        kod.calistir([str(film), "--dry-run", "--motor", "gsap"])
    assert e.value.code == 2


def test_kod_plandaki_gecersiz_motor_hata(tmp_path, motorlar_kurulu, capsys):
    shots = [{"id": "sc01_sh01", "engine": "kod", "duration_s": 2.0, "kod_motoru": "gsap"}]
    film = _kod_film(tmp_path, shots)
    assert kod.calistir([str(film), "--dry-run", "--json"]) == 2
    assert "gsap" in capsys.readouterr().err


def test_kod_remotion_lisanssiz_dry_run_uyarir_render_durur(tmp_path, motorlar_kurulu, capsys, monkeypatch):
    film = _kod_film(tmp_path)
    assert kod.calistir([str(film), "--dry-run", "--json", "--motor", "remotion"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["motor_hazir"] is False
    assert out["planlar"][0]["motor_hazir"] is False
    assert any("Remotion lisansını" in u for u in out["uyarilar"])

    cagri = []
    monkeypatch.setattr(kod.subprocess, "run", lambda *a, **k: cagri.append(a))
    rc = kod.calistir([str(film), "--json", "--motor", "remotion"])
    assert rc == 2
    out = json.loads(capsys.readouterr().out)
    assert out["durum"] == "eksik_arac"
    assert "Remotion lisansını" in out["mesaj"]
    assert cagri == []
    assert not (film / "04_cekim").exists()


def test_kod_hyperframes_render_sarili_html_ve_take(tmp_path, motorlar_kurulu, capsys, monkeypatch):
    film = _kod_film(tmp_path)
    cagrilar = []

    def sahte_run(cmd, capture_output=True, text=True, check=False, cwd=None):
        cagrilar.append((cmd, cwd))
        if "-o" in cmd:
            hedef = Path(cmd[cmd.index("-o") + 1])
            hedef.parent.mkdir(parents=True, exist_ok=True)
            hedef.write_bytes(b"\x00\x00\x00\x18ftypmp42")
        return type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})()

    monkeypatch.setattr(kod.subprocess, "run", sahte_run)
    monkeypatch.setattr(kod, "pafta_uret", lambda *a, **k: None)
    rc = kod.calistir([str(film), "--json", "--motor", "hyperframes"])
    assert rc == 0, capsys.readouterr()
    out = json.loads(capsys.readouterr().out)
    assert out["planlar"][0]["durum"] == "tamam"
    html = (film / "03_previz" / "kod" / "_hf_sc01_sh01.html").read_text(encoding="utf-8")
    assert "data-composition-id" in html and "hf-seek" in html
    assert cagrilar[0][1] == str(film / "03_previz" / "kod")
    assert (film / "04_cekim" / "takes" / "sc01_sh01__kod__s1.mp4").exists()
    log = (film / "04_cekim" / "take-log.csv").read_text(encoding="utf-8")
    assert "kod_motoru=hyperframes" in log


def test_kod_remotion_render_props_dosyasi(tmp_path, motorlar_kurulu, capsys, monkeypatch):
    film = _kod_film(tmp_path, remotion_lisans_kabul=True)
    cagrilar = []

    def sahte_run(cmd, capture_output=True, text=True, check=False, cwd=None):
        cagrilar.append((cmd, cwd))
        if len(cmd) > 4 and cmd[1] == "render":
            Path(cmd[4]).parent.mkdir(parents=True, exist_ok=True)
            Path(cmd[4]).write_bytes(b"\x00\x00\x00\x18ftypmp42")
        return type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})()

    monkeypatch.setattr(kod.subprocess, "run", sahte_run)
    monkeypatch.setattr(kod, "pafta_uret", lambda *a, **k: None)
    rc = kod.calistir([str(film), "--json", "--motor", "remotion"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    p = out["planlar"][0]
    assert p["durum"] == "tamam" and p["motor"] == "remotion"
    props = json.loads((film / p["props"]).read_text(encoding="utf-8"))
    assert props["baslik"] == "Acilis" and props["frames"] == 48
    assert cagrilar[0][1] == str(motorlar_kurulu / "remotion")
    assert cagrilar[0][0][3] == "Baslik"
