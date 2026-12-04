"""`sinema.py kod --overlay` tarif ve serbest planlarda: saydam RGBA sekans `03_previz/kod/overlays/<plan>/`.

Birim testleri capture'i taklit eder. `kod_render` isaretli test gercek headless Chrome ile tmp klasorde render eder
(FF_KOD_TESTS=1), kurgu bindirme yardimcisiyla sentetik renk videosunun ustune bindirir.
"""
import hashlib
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

import _kod_denetim  # noqa: E402
import _kod_runtime  # noqa: E402
import kod  # noqa: E402

GERCEK_KOK = Path(__file__).resolve().parent.parent / "kod_runtime"
TARIF_KAR = {"atmosfer": {"ad": "kar_firtinasi", "yogunluk": 0.7},
             "ozne": {"tur": "prosedurel", "ad": "kedi_siluet"}}
TARIF_HOLOGRAM = {"atmosfer": {"ad": "yok"}, "ozne": {"tur": "prosedurel", "ad": "heykel"},
                  "donusum": {"ad": "nokta_bulutu", "baslangic_s": 0.0, "bitis_s": 0.5}, "stil": "hologram"}


@pytest.fixture(autouse=True)
def gercek_kok(monkeypatch):
    monkeypatch.delenv("FF_KOD_RUNTIME_KOK", raising=False)


def _film(tmp_path, shots):
    film = tmp_path / "film"
    (film / "03_previz").mkdir(parents=True)
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"film": "f", "fps": 24, "shots": shots}),
                                                      encoding="utf-8")
    return film


def _cikti(capsys):
    return json.loads(capsys.readouterr().out)


def _cfg(html):
    return json.loads(re.search(r'id="ff-cfg">(.*?)</script>', html, re.S).group(1))


def _serbest_kur(film, sid, gecti=True):
    """Denetimden gecmis (ya da gecmemis) serbest plan: modul, opak HTML ve koken kaydi."""
    kd = film / "03_previz" / "kod"
    (kd / "serbest").mkdir(parents=True, exist_ok=True)
    modul = kd / "serbest" / f"{sid}.mjs"
    shutil.copy(GERCEK_KOK / "ornekler" / "kup.mjs", modul)
    shot = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))["shots"][0]
    html = kd / f"{sid}.html"
    html.write_text(_kod_runtime.serbest_html(shot, film, modul, 320, 180, 24), encoding="utf-8")
    denetim = {"durum": "gecti" if gecti else "kaldi", "html_sha256": _kod_denetim.dosya_sha256(html),
               "modul_sha256": hashlib.sha256(modul.read_bytes()).hexdigest(), "bake_sha256": None, "zaman": "x"}
    (kd / "serbest" / f"{sid}.json").write_text(json.dumps({"surum": 1, "denetim": denetim}), encoding="utf-8")
    return modul


def _sahte_capture(monkeypatch, cagrilar):
    """capture.mjs yerine: komutu kaydeder, --out klasorune tek PNG yazar."""
    monkeypatch.setattr(kod, "node_bul", lambda: "/usr/bin/node")
    cap = Path(kod.__file__).parent / "kod.py"  # var olan bir dosya; capture_bul yalniz varligina bakar
    monkeypatch.setenv("CINECODE_CAPTURE", str(cap))

    def calis(komut, *a, **k):
        cagrilar.append(komut)
        out = Path(komut[komut.index("--out") + 1])
        out.mkdir(parents=True, exist_ok=True)
        (out / "000000.png").write_bytes(b"png")
        return subprocess.CompletedProcess(komut, 0, "", "")

    monkeypatch.setattr(kod.subprocess, "run", calis)


def test_tarif_plani_bindirme_html_overlay_ile_yazilir(tmp_path, monkeypatch, capsys):
    film = _film(tmp_path, [{"id": "p1", "engine": "kod", "duration_s": 1.0, "kod_sablon": "tarif",
                             "kod_tarif": TARIF_KAR}])
    cagrilar = []
    _sahte_capture(monkeypatch, cagrilar)
    assert kod.calistir([str(film), "--plan", "p1", "--overlay", "--size", "320x180", "--json"]) == 0
    p = _cikti(capsys)["planlar"][0]
    assert p["durum"] == "tamam" and p["overlay"] is True
    assert p["cikti_klasor"] == "03_previz/kod/overlays/p1"
    cfg = _cfg((film / p["html"]).read_text(encoding="utf-8"))
    assert cfg["overlay"] is True and cfg["mod"] == "tarif"
    assert cagrilar[0][cagrilar[0].index("--workers") + 1] == "1"


def test_serbest_plan_bindirme_dry_run_serbest_kaynak_tek_isci(tmp_path, capsys):
    film = _film(tmp_path, [{"id": "p1", "engine": "kod", "duration_s": 1.0, "kod_mod": "serbest"}])
    _serbest_kur(film, "p1")
    assert kod.calistir([str(film), "--plan", "p1", "--overlay", "--dry-run", "--json"]) == 0
    p = _cikti(capsys)["planlar"][0]
    assert p["kaynak"] == "serbest"
    assert p["html"] == "03_previz/kod/_oto_p1_overlay.html"
    assert p["komut"][p["komut"].index("--workers") + 1] == "1"


def test_serbest_plan_bindirme_modulu_overlay_ile_kurar(tmp_path, monkeypatch, capsys):
    film = _film(tmp_path, [{"id": "p1", "engine": "kod", "duration_s": 1.0, "kod_mod": "serbest"}])
    _serbest_kur(film, "p1")
    cagrilar = []
    _sahte_capture(monkeypatch, cagrilar)
    assert kod.calistir([str(film), "--plan", "p1", "--overlay", "--size", "320x180", "--json"]) == 0
    p = _cikti(capsys)["planlar"][0]
    assert p["durum"] == "tamam", p
    cfg = _cfg((film / "03_previz" / "kod" / "_oto_p1_overlay.html").read_text(encoding="utf-8"))
    assert cfg["overlay"] is True and cfg["mod"] == "serbest"
    assert cfg["modul_url"].endswith("/serbest/p1.mjs")
    assert (film / "03_previz" / "kod" / "overlays" / "p1" / "000000.png").is_file()


def test_denetimsiz_serbest_plan_bindirilmez(tmp_path, monkeypatch, capsys):
    film = _film(tmp_path, [{"id": "p1", "engine": "kod", "duration_s": 1.0, "kod_mod": "serbest"}])
    _serbest_kur(film, "p1", gecti=False)
    cagrilar = []
    _sahte_capture(monkeypatch, cagrilar)
    assert kod.calistir([str(film), "--plan", "p1", "--overlay", "--json"]) == 1
    p = _cikti(capsys)["planlar"][0]
    assert p["durum"] == "denetim_gerekli"
    assert cagrilar == []
    assert not (film / "03_previz" / "kod" / "_oto_p1_overlay.html").exists()


# --- gercek render (FF_KOD_TESTS=1, yalniz tmp) --------------------------------------------------------------

W, H, KARE = 320, 180, 12


def _rgba(png):
    import cv2
    im = cv2.imread(str(png), cv2.IMREAD_UNCHANGED)
    assert im is not None and im.ndim == 3 and im.shape[2] == 4, f"RGBA degil: {png}"
    return im


def _bindir_render(film, sid):
    r = subprocess.run([sys.executable, str(SCRIPTS_DIR / "sinema.py"), "kod", str(film), "--plan", sid, "--overlay",
                        "--size", f"{W}x{H}", "--json"], capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, (r.stdout[-1500:], r.stderr[-1500:])
    ov = film / "03_previz" / "kod" / "overlays" / sid
    return sorted(ov.glob("*.png"))


@pytest.mark.kod_render
@pytest.mark.parametrize("ad,tarif", [("kar", TARIF_KAR), ("hologram", TARIF_HOLOGRAM)])
def test_gercek_bindirme_saydam_belirlenimci_ve_kurguda_bindirilir(tmp_path, ad, tarif):
    import numpy as np
    shots = [{"id": "sc01_sh01", "engine": "kod", "duration_s": KARE / 24, "kod_sablon": "tarif", "kod_tarif": tarif}]
    film = _film(tmp_path / "a", shots)
    kareler = _bindir_render(film, "sc01_sh01")
    assert len(kareler) == KARE

    ilk = _rgba(kareler[0])
    # Kose: 5x5 bloklarin ortanca alfasi 0 (kar tanesi tam koseye dusebilir; fon ise hic kalmamali).
    for blok in (ilk[:5, :5, 3], ilk[:5, -5:, 3], ilk[-5:, :5, 3], ilk[-5:, -5:, 3]):
        assert int(np.median(blok)) == 0, f"{ad}: kosede fon var {blok.tolist()}"
    assert float((ilk[:, :, 3] == 0).mean()) > 0.5, f"{ad}: karenin yarisindan azi saydam"
    son = _rgba(kareler[-1])
    orta = son[H // 4: 3 * H // 4, W // 4: 3 * W // 4, 3]
    assert int(orta.max()) > 0, f"{ad}: parcacik bolgesinde alfa yok"
    yari = (son[:, :, 3] > 0) & (son[:, :, 3] < 255)
    if yari.any():  # on-carpilmis alfa hatasi kenarlarda koyu hale yapar: yari saydam renk koyu olmamali
        assert float(son[:, :, :3].max(axis=2)[yari].mean()) > 96, f"{ad}: yari saydam pikseller koyu (hale)"

    film_b = _film(tmp_path / "b", shots)
    ikinci = _bindir_render(film_b, "sc01_sh01")
    assert [p.read_bytes() for p in kareler] == [p.read_bytes() for p in ikinci], f"{ad}: iki render farkli"

    sonuc = _kurguda_bindir(film, tmp_path / f"{ad}_bindirilmis.png")
    # Bindirilmis karede fon videonun rengi (0x3a5a7a) kosede gorunur: saydam alan videoyu ortmez.
    kose = sonuc[2, 2].astype(int)  # BGR
    assert np.allclose(kose, [0x7a, 0x5a, 0x3a], atol=12), kose


def _kurguda_bindir(film, ornek_kare):
    """Sentetik renk videosu + overlays/<plan> -> sinema.py kurgu --katman-bindir; sonuc hatasiz, kare sayisi tam."""
    import kurgu_cikar as kc
    take = film / "04_cekim" / "takes" / "sc01_sh01__taslak__s1.mp4"
    take.parent.mkdir(parents=True)
    ffmpeg = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    subprocess.run([ffmpeg, "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=0x3a5a7a:s={W}x{H}:r=24:d={KARE / 24}",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(take)], check=True, timeout=120)
    (film / "05_kurgu").mkdir(parents=True)
    (film / "05_kurgu" / "edit.json").write_text(json.dumps({
        "fps": 24, "baslik": "Bindirme", "cozunurluk": [W, H],
        "klipler": [{"shot": "sc01_sh01", "take": "04_cekim/takes/sc01_sh01__taslak__s1.mp4"}]}), encoding="utf-8")
    r = subprocess.run([sys.executable, str(SCRIPTS_DIR / "sinema.py"), "kurgu", str(film), "--katman-bindir"],
                       capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[-1500:]
    assert "+ katman: 03_previz/kod/overlays/sc01_sh01" in r.stdout
    rough = next((film / "05_kurgu" / "rough").glob("*_rough_v*.mp4"))
    assert kc.probe(rough)["kare"] == KARE
    subprocess.run([ffmpeg, "-v", "error", "-y", "-sseof", "-0.05", "-i", str(rough), "-frames:v", "1", str(ornek_kare)],
                   check=True, timeout=60)
    import cv2
    kare = cv2.imread(str(ornek_kare))
    assert kare is not None and kare.shape[:2] == (H, W)
    return kare
