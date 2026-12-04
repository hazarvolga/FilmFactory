"""kod.py alt komut dagitimi (_kod_alt) ve denetim kapili render."""
import hashlib
import io
import json
import runpy
import subprocess
import sys
from contextlib import redirect_stdout
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _kod_alt  # noqa: E402
import kod  # noqa: E402

SAHTE_KOK = Path(__file__).resolve().parent / "fixtures" / "kod_runtime_kok"
ESKI_UST_ANAHTARLAR = {
    "film", "durum", "dry_run", "overlay", "boyut", "genislik", "yukseklik", "fps", "codec", "sablon",
    "capture_bulundu", "capture_yolu", "motor", "motor_hazir", "motor_neden", "uyarilar", "planlar",
}
ESKI_PLAN_ANAHTARLARI = {
    "shot_id", "take", "overlay", "motor", "motor_hazir", "codec", "sablon", "kaynak", "html", "cikti_mp4",
    "pafta_jpg", "sure_sn", "kare", "komut", "durum",
}


@pytest.fixture(autouse=True)
def sahte_kok(monkeypatch, tmp_path):
    monkeypatch.setenv("FF_KOD_RUNTIME_KOK", str(SAHTE_KOK))
    cap = tmp_path / "capture.mjs"
    cap.write_text("// sahte", encoding="utf-8")
    monkeypatch.setenv("CINECODE_CAPTURE", str(cap))


def _film(tmp_path, shots=None):
    film = tmp_path / "film"
    (film / "03_previz").mkdir(parents=True)
    shots = shots if shots is not None else [
        {"id": "sc01_sh01", "scene": 1, "engine": "kod", "purpose": "Kar fırtınası", "duration_s": 2.0},
        {"id": "sc01_sh02", "scene": 1, "engine": "h3", "purpose": "H3", "duration_s": 3.0},
    ]
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"film": "f", "shots": shots}), encoding="utf-8")
    return film


def _shot(film, sid):
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    return next(s for s in sl["shots"] if s["id"] == sid)


def _json_cikti(capsys):
    return json.loads(capsys.readouterr().out)


def test_eski_cagri_degismez_dry_run(tmp_path, capsys):
    film = _film(tmp_path)
    rc = kod.calistir([str(film), "--dry-run", "--json"])
    assert rc == 0
    out = _json_cikti(capsys)
    assert set(out) == ESKI_UST_ANAHTARLAR
    assert out["sablon"] == "pafta"
    assert set(out["planlar"][0]) == ESKI_PLAN_ANAHTARLARI
    assert out["planlar"][0]["komut"][out["planlar"][0]["komut"].index("--workers") + 1] == "2"
    assert not (film / "03_previz" / "kod").exists()


def test_alt_komut_katalog_json(capsys):
    rc = kod.calistir(["katalog", "--json"])
    assert rc == 0
    out = _json_cikti(capsys)
    assert "kar_firtinasi" in out["katalog"]["atmosfer"]
    assert {s["id"] for s in out["stiller"]} == {"manga", "hologram"}
    assert out["renderer_varsayilan"] == "webgpu-forcewebgl"
    assert "webgl" in out["rendererler"]


def test_katalog_yoksa_hata(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("FF_KOD_RUNTIME_KOK", str(tmp_path / "yok"))
    assert kod.calistir(["katalog", "--json"]) == 2


def test_tarif_yaz_shotlista_alanlari_ekler(tmp_path, capsys):
    film = _film(tmp_path)
    tarif = {"atmosfer": {"ad": "kar_firtinasi", "yogunluk": 0.8}}
    rc = kod.calistir(["tarif", str(film), "--plan", "sc01_sh01", "--tarif-json", json.dumps(tarif),
                       "--stil", "manga", "--json"])
    assert rc == 0, capsys.readouterr()
    out = _json_cikti(capsys)
    assert out["durum"] == "yazildi"
    s = _shot(film, "sc01_sh01")
    assert s["kod_sablon"] == "tarif"
    assert s["kod_mod"] == "sablon"
    assert s["kod_stil"] == "manga"
    assert s["kod_tarif"] == tarif
    assert _shot(film, "sc01_sh02").get("kod_tarif") is None


def test_tarif_gecersiz_yazmaz(tmp_path, capsys):
    film = _film(tmp_path)
    once = (film / "03_previz" / "shotlist.json").read_text(encoding="utf-8")
    rc = kod.calistir(["tarif", str(film), "--plan", "sc01_sh01", "--tarif-json", '{"atmosfer":{"ad":"duman"}}',
                       "--json"])
    assert rc == 2
    out = _json_cikti(capsys)
    assert out["durum"] == "gecersiz" and out["hatalar"]
    assert (film / "03_previz" / "shotlist.json").read_text(encoding="utf-8") == once


def test_tarif_goster_yazmaz(tmp_path, capsys):
    film = _film(tmp_path, [{"id": "p1", "engine": "kod", "kod_tarif": {"atmosfer": {"ad": "sis"}}}])
    once = (film / "03_previz" / "shotlist.json").read_text(encoding="utf-8")
    assert kod.calistir(["tarif", str(film), "--plan", "p1", "--goster", "--json"]) == 0
    out = _json_cikti(capsys)
    assert out["tarif"]["atmosfer"]["ad"] == "sis"
    assert (film / "03_previz" / "shotlist.json").read_text(encoding="utf-8") == once


def test_tarif_json_boyut_siniri_reddeder(tmp_path, capsys):
    film = _film(tmp_path)
    buyuk = json.dumps({"atmosfer": {"ad": "sis"}, "x": "a" * 16400})
    rc = kod.calistir(["tarif", str(film), "--plan", "sc01_sh01", "--tarif-json", buyuk, "--json"])
    assert rc == 2
    assert "kod_tarif" not in _shot(film, "sc01_sh01")


def test_tarif_bilinmeyen_plan(tmp_path, capsys):
    film = _film(tmp_path)
    assert kod.calistir(["tarif", str(film), "--plan", "yok", "--goster", "--json"]) == 2


def test_set_yaz_ve_goster(tmp_path, capsys):
    film = _film(tmp_path)
    rc = kod.calistir(["set", str(film), "--set", "vadi", "--set-json",
                       json.dumps({"atmosfer": {"ad": "kar_firtinasi"}, "katman": "3b"}), "--json"])
    assert rc == 0
    out = _json_cikti(capsys)
    assert out["set"]["set_id"] == "vadi"
    assert (film / "03_previz" / "kod" / "setler" / "vadi.json").is_file()
    assert kod.calistir(["set", str(film), "--set", "vadi", "--goster", "--json"]) == 0
    assert _json_cikti(capsys)["set"]["atmosfer"]["ad"] == "kar_firtinasi"


def test_set_kimligi_uyusmazsa_reddeder(tmp_path, capsys):
    film = _film(tmp_path)
    rc = kod.calistir(["set", str(film), "--set", "vadi", "--set-json", '{"set_id":"baska"}', "--json"])
    assert rc == 2


def test_set_yol_kacisi_reddeder(tmp_path, capsys):
    film = _film(tmp_path)
    assert kod.calistir(["set", str(film), "--set", "../x", "--goster", "--json"]) == 2


def _serbest(film, sid, durum="kaldi", html="<html>eski</html>"):
    kd = film / "03_previz" / "kod"
    (kd / "serbest").mkdir(parents=True, exist_ok=True)
    (kd / f"{sid}.html").write_text(html, encoding="utf-8")
    (kd / "serbest" / f"{sid}.mjs").write_text("export const duration = 2.0;", encoding="utf-8")
    koken = {"surum": 1, "denetim": {"durum": durum,
                                     "modul_sha256": None, "zaman": "x"}}
    (kd / "serbest" / f"{sid}.json").write_text(json.dumps(koken), encoding="utf-8")


def test_denetimsiz_serbest_plan_render_edilmez(tmp_path, monkeypatch, capsys):
    film = _film(tmp_path)
    _serbest(film, "sc01_sh01")
    monkeypatch.setattr(kod, "node_bul", lambda: "/usr/bin/node")

    def patlat(*a, **k):
        raise AssertionError("capture cagrilmamali")

    monkeypatch.setattr(kod.subprocess, "run", patlat)
    rc = kod.calistir([str(film), "--plan", "sc01_sh01", "--json"])
    assert rc == 1
    p = _json_cikti(capsys)["planlar"][0]
    assert p["durum"] == "denetim_gerekli"
    assert p["kaynak"] == "serbest"
    assert "denetim" in p["hata"].lower()


def test_serbest_plan_tek_isci(tmp_path, capsys):
    film = _film(tmp_path)
    _serbest(film, "sc01_sh01", durum="gecti")
    assert kod.calistir([str(film), "--plan", "sc01_sh01", "--dry-run", "--json"]) == 0
    komut = _json_cikti(capsys)["planlar"][0]["komut"]
    assert komut[komut.index("--workers") + 1] == "1"


def test_tarif_sablonu_gpu_tek_isci(tmp_path, capsys):
    film = _film(tmp_path, [{"id": "p1", "engine": "kod", "duration_s": 1.0, "kod_sablon": "tarif",
                             "kod_tarif": {"atmosfer": {"ad": "sis"}}}])
    assert kod.calistir([str(film), "--dry-run", "--json"]) == 0
    p = _json_cikti(capsys)["planlar"][0]
    assert p["sablon"] == "tarif"
    assert p["komut"][p["komut"].index("--workers") + 1] == "1"


def test_html_uret_tarif_sablonu(tmp_path):
    film = _film(tmp_path)
    shot = {"id": "p1", "duration_s": 1.0, "kod_tarif": {"atmosfer": {"ad": "uzay"}}}
    html = kod.html_uret(shot, "f", "tarif", 320, 180, 24, film_dir=film)
    assert '"mod": "tarif"' in html and "uzay" in html


def test_tarif_render_gecersiz_tarif_hata_kaydi(tmp_path, monkeypatch, capsys):
    film = _film(tmp_path, [{"id": "p1", "engine": "kod", "kod_sablon": "tarif",
                             "kod_tarif": {"atmosfer": {"ad": "duman"}}}])
    monkeypatch.setattr(kod, "node_bul", lambda: "/usr/bin/node")
    monkeypatch.setattr(kod.subprocess, "run", lambda *a, **k: pytest.fail("cagrilmamali"))
    assert kod.calistir([str(film), "--json"]) == 1
    p = _json_cikti(capsys)["planlar"][0]
    assert p["durum"] == "hata" and "duman" in p["hata"]


def test_denetle_modul_yoksa_hata(tmp_path, capsys):
    film = _film(tmp_path)
    assert kod.calistir(["denetle", str(film), "--plan", "sc01_sh01", "--json"]) == 2


def test_denetle_statik_ihlal_kaldi_yazar(tmp_path, monkeypatch, capsys):
    film = _film(tmp_path)
    _serbest(film, "sc01_sh01", durum="gecti")
    monkeypatch.setattr(_kod_alt._kod_denetim, "statik_denetle", lambda kaynak, mod="serbest": {
        "ok": False, "ihlaller": [{"kural": "math_random", "satir": 1, "sutun": 1, "mesaj": "yasak"}]})
    rc = kod.calistir(["denetle", str(film), "--plan", "sc01_sh01", "--json"])
    assert rc == 1
    out = _json_cikti(capsys)
    assert out["durum"] == "kaldi"
    koken = json.loads((film / "03_previz" / "kod" / "serbest" / "sc01_sh01.json").read_text())
    assert koken["denetim"]["durum"] == "kaldi"
    assert (film / "03_previz" / "kod" / "denetim" / "sc01_sh01.json").is_file()


def test_denetle_dinamik_gecerse_html_ve_ozet_yazar(tmp_path, monkeypatch, capsys):
    film = _film(tmp_path)
    _serbest(film, "sc01_sh01")
    monkeypatch.setattr(_kod_alt._kod_denetim, "statik_denetle", lambda kaynak, mod="serbest": {"ok": True, "ihlaller": []})
    monkeypatch.setattr(_kod_alt._kod_denetim, "dinamik_denetle",
                        lambda html, tmp, frames: {"ok": True, "ihlaller": [], "kareler": []})
    rc = kod.calistir(["denetle", str(film), "--plan", "sc01_sh01", "--dinamik", "--json"])
    assert rc == 0, capsys.readouterr()
    assert _json_cikti(capsys)["durum"] == "gecti"
    import _kod_denetim
    html = film / "03_previz" / "kod" / "sc01_sh01.html"
    assert "eski" not in html.read_text()
    assert _kod_denetim.denetim_gecerli_mi(film, "sc01_sh01", html) == (True, "")


def test_denetle_dinamiksiz_gecti_saymaz(tmp_path, monkeypatch, capsys):
    film = _film(tmp_path)
    _serbest(film, "sc01_sh01")
    monkeypatch.setattr(_kod_alt._kod_denetim, "statik_denetle", lambda kaynak, mod="serbest": {"ok": True, "ihlaller": []})
    rc = kod.calistir(["denetle", str(film), "--plan", "sc01_sh01", "--json"])
    assert rc == 1
    assert _json_cikti(capsys)["durum"] == "kaldi"


def test_sinema_py_kod_katalog_alt_komutu(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["sinema.py", "kod", "katalog", "--json"])
    tampon = io.StringIO()
    with redirect_stdout(tampon), pytest.raises(SystemExit) as cikis:
        runpy.run_path(str(SCRIPTS_DIR / "sinema.py"), run_name="__main__")
    assert cikis.value.code == 0
    assert json.loads(tampon.getvalue())["renderer_varsayilan"] == "webgpu-forcewebgl"


def test_sinema_py_kod_help_hala_calisir():
    r = subprocess.run([sys.executable, str(SCRIPTS_DIR / "sinema.py"), "kod", "--help"], capture_output=True, text=True)
    assert r.returncode == 0 and "--plan" in r.stdout


# ---------------------------------------------------------------- 4.6 bake
BAKE_MODUL = """export const duration = 2.0;
export function bake(ctx) { return new Float32Array(4); }
export async function init(ctx) {}
export function renderAt(t) {}
"""


def _gecerli_serbest(film, monkeypatch, modul=BAKE_MODUL):
    """Denetimden gecmis serbest plan kurar (statik/dinamik sahte)."""
    kd = film / "03_previz" / "kod" / "serbest"
    kd.mkdir(parents=True, exist_ok=True)
    (kd / "sc01_sh01.mjs").write_text(modul, encoding="utf-8")
    monkeypatch.setattr(_kod_alt._kod_denetim, "statik_denetle", lambda kaynak, mod="serbest": {"ok": True, "ihlaller": []})
    monkeypatch.setattr(_kod_alt._kod_denetim, "dinamik_denetle",
                        lambda html, tmp, frames: {"ok": True, "ihlaller": [], "kareler": []})
    assert kod.calistir(["denetle", str(film), "--plan", "sc01_sh01", "--dinamik", "--json"]) == 0


class SahteBake:
    def __init__(self, veri: bytes):
        self.veri, self.cagrilar = veri, []

    def __call__(self, komut, **kw):
        self.cagrilar.append(list(komut))
        out = Path(komut[komut.index("--out") + 1])
        out.mkdir(parents=True, exist_ok=True)
        (out / "000000.png").write_bytes(self.veri)
        return subprocess.CompletedProcess(komut, 0, "[capture] ok", "")


def test_bake_yoksa_atlanir(tmp_path, monkeypatch, capsys):
    film = _film(tmp_path)
    _gecerli_serbest(film, monkeypatch, modul="export const duration = 2.0;\nexport async function init(ctx) {}\n"
                                              "export function renderAt(t) {}\n")
    capsys.readouterr()
    monkeypatch.setattr(_kod_alt, "_bake_calistir", lambda *a, **k: pytest.fail("cagrilmamali"))
    assert kod.calistir(["bake", str(film), "--plan", "sc01_sh01", "--json"]) == 0
    assert _json_cikti(capsys)["durum"] == "atlandi"
    assert not (film / "03_previz" / "kod" / "bake").exists()


def test_bake_sha_denetimi_bayatlatir(tmp_path, monkeypatch, capsys):
    import _kod_denetim
    film = _film(tmp_path)
    _gecerli_serbest(film, monkeypatch)
    html = film / "03_previz" / "kod" / "sc01_sh01.html"
    assert _kod_denetim.denetim_gecerli_mi(film, "sc01_sh01", html)[0] is True
    capsys.readouterr()
    sahte = SahteBake(bytes(16))
    monkeypatch.setattr(kod, "node_bul", lambda: "/usr/bin/node")
    monkeypatch.setattr(_kod_alt.subprocess, "run", sahte)
    assert kod.calistir(["bake", str(film), "--plan", "sc01_sh01", "--json"]) == 0
    out = _json_cikti(capsys)
    assert out["durum"] == "tamam" and out["bayt"] == 16
    assert sahte.cagrilar[0][sahte.cagrilar[0].index("--params") + 1] == "bake=1"
    bin_yol = film / "03_previz" / "kod" / "bake" / "sc01_sh01.bin"
    assert bin_yol.read_bytes() == bytes(16)
    koken = json.loads((film / "03_previz" / "kod" / "serbest" / "sc01_sh01.json").read_text())
    assert koken["bake_sha256"] == hashlib.sha256(bytes(16)).hexdigest()
    ok, neden = _kod_denetim.denetim_gecerli_mi(film, "sc01_sh01", html)
    assert ok is False and "bake" in neden
    # yeniden denetim bake'i icerir ve gecerli olur; bake degisince yine bayatlar
    assert kod.calistir(["denetle", str(film), "--plan", "sc01_sh01", "--dinamik", "--json"]) == 0
    assert "bake_url" in html.read_text() and "sc01_sh01.bin" in html.read_text()
    assert _kod_denetim.denetim_gecerli_mi(film, "sc01_sh01", html)[0] is True
    bin_yol.write_bytes(bytes(8))
    assert _kod_denetim.denetim_gecerli_mi(film, "sc01_sh01", html)[0] is False


def test_bake_bozuk_veri_reddeder(tmp_path, monkeypatch, capsys):
    film = _film(tmp_path)
    _gecerli_serbest(film, monkeypatch)
    capsys.readouterr()
    monkeypatch.setattr(kod, "node_bul", lambda: "/usr/bin/node")
    monkeypatch.setattr(_kod_alt.subprocess, "run", SahteBake(b"abc"))
    assert kod.calistir(["bake", str(film), "--plan", "sc01_sh01", "--json"]) == 1
    assert not (film / "03_previz" / "kod" / "bake" / "sc01_sh01.bin").exists()


def test_bake_statik_ihlalde_calismaz(tmp_path, monkeypatch, capsys):
    film = _film(tmp_path)
    _gecerli_serbest(film, monkeypatch)
    capsys.readouterr()
    monkeypatch.setattr(_kod_alt._kod_denetim, "statik_denetle", lambda kaynak, mod="serbest": {
        "ok": False, "ihlaller": [{"kural": "math_random", "satir": 1, "sutun": 1, "mesaj": "x"}]})
    monkeypatch.setattr(_kod_alt, "_bake_calistir", lambda *a, **k: pytest.fail("cagrilmamali"))
    assert kod.calistir(["bake", str(film), "--plan", "sc01_sh01", "--json"]) == 1


def test_denetim_suresince_degisen_modul_muhurlenmez(tmp_path, monkeypatch):
    """M3: kayit denetimin basinda okunan modul baytlarinin ozetini tasir; denetim surerken modul degisirse bayat."""
    import shutil as sh

    import _kod_alt
    import _kod_denetim
    film = _film(tmp_path, [{"id": "p1", "engine": "kod", "duration_s": 1.0, "kod_mod": "serbest"}])
    modul = film / "03_previz" / "kod" / "serbest" / "p1.mjs"
    modul.parent.mkdir(parents=True)
    sh.copy(Path(__file__).resolve().parent.parent / "kod_runtime" / "ornekler" / "kup.mjs", modul)
    asil = hashlib.sha256(modul.read_bytes()).hexdigest()
    monkeypatch.delenv("FF_KOD_RUNTIME_KOK")  # gercek statik denetleyici (node) gerekir

    def degistiren_dinamik(html, tmp, frames):
        modul.write_text(modul.read_text(encoding="utf-8") + "\n// denetim sirasinda degisti\n", encoding="utf-8")
        return {"ok": True, "ihlaller": [], "kareler": []}

    shot = {"id": "p1", "duration_s": 1.0}
    rapor = _kod_alt.serbest_denetle(film, shot, modul, True, dinamik_fn=degistiren_dinamik)
    _kod_alt.denetim_kaydet(film, "p1", rapor, modul)
    kayit = json.loads((modul.with_suffix(".json")).read_text(encoding="utf-8"))["denetim"]
    assert kayit["durum"] == "gecti" and kayit["modul_sha256"] == asil, rapor
    assert _kod_denetim.denetim_gecerli_mi(film, "p1")[0] is False


def _bake_al(film, monkeypatch, capsys, veri=bytes(16)):
    capsys.readouterr()
    monkeypatch.setattr(kod, "node_bul", lambda: "/usr/bin/node")
    monkeypatch.setattr(_kod_alt.subprocess, "run", SahteBake(veri))
    assert kod.calistir(["bake", str(film), "--plan", "sc01_sh01", "--json"]) == 0
    capsys.readouterr()


def test_bake_baska_modulun_ise_gecersiz_sayilir(tmp_path, monkeypatch, capsys):
    """M4: bake, uretildigi modulun ozetine baglidir; modul yeniden uretilince eski bake ctx.bake'e verilmez."""
    import _kod_denetim
    import _kod_runtime
    film = _film(tmp_path)
    _gecerli_serbest(film, monkeypatch)
    _bake_al(film, monkeypatch, capsys)
    koken = json.loads((film / "03_previz" / "kod" / "serbest" / "sc01_sh01.json").read_text())
    modul = film / "03_previz" / "kod" / "serbest" / "sc01_sh01.mjs"
    assert koken["bake_modul_sha256"] == hashlib.sha256(modul.read_bytes()).hexdigest()
    shot = {"id": "sc01_sh01", "duration_s": 2.0}
    assert '"bake_url": "file:' in _kod_runtime.serbest_html(shot, film, modul, 64, 36, 24)
    assert _kod_denetim.bake_ozeti(film, "sc01_sh01") == hashlib.sha256(bytes(16)).hexdigest()

    modul.write_text(BAKE_MODUL.replace("Float32Array(4)", "Float32Array(8)"), encoding="utf-8")
    assert '"bake_url": null' in _kod_runtime.serbest_html(shot, film, modul, 64, 36, 24)
    assert _kod_denetim.bake_ozeti(film, "sc01_sh01") is None
    # yeni modul denetlenince kayit bake'siz muhurlenir ve render'da da bake verilmez (tutarli)
    assert kod.calistir(["denetle", str(film), "--plan", "sc01_sh01", "--dinamik", "--json"]) == 0
    assert _kod_denetim.denetim_gecerli_mi(film, "sc01_sh01") == (True, "")


def test_sablona_don_bake_dosyasini_da_arsivler(tmp_path, monkeypatch, capsys):
    film = _film(tmp_path)
    _gecerli_serbest(film, monkeypatch)
    _bake_al(film, monkeypatch, capsys)
    bake = film / "03_previz" / "kod" / "bake" / "sc01_sh01.bin"
    assert bake.is_file()
    assert kod.calistir(["sablona-don", str(film), "--plan", "sc01_sh01", "--json"]) == 0
    out = _json_cikti(capsys)
    assert not bake.exists()
    arsiv = film / "03_previz" / "kod" / "serbest" / "arsiv"
    assert [p.name for p in arsiv.rglob("*.bin")] == ["sc01_sh01.bin"]
    assert any(t.endswith("sc01_sh01.bin") for t in out["tasinan"])
