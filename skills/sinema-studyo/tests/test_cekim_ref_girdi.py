"""Plan alanlari ref_video / ref_image -> MiniMax H3 Ref2VA (sd-cli --ref-video / -r). Model calismaz."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import cekim_kuyrugu  # noqa: E402


def test_ref_alani_olmayan_plan_bos_ozet_verir(tmp_path):
    assert cekim_kuyrugu.ref_girdi_ozeti({"id": "s1"}, tmp_path) == {"video": None, "gorseller": []}


def test_ref_video_ve_gorsel_filmin_icinden_cozulur(tmp_path):
    (tmp_path / "03_previz").mkdir()
    (tmp_path / "03_previz" / "blok.mp4").write_bytes(b"x")
    (tmp_path / "03_previz" / "kalyon.png").write_bytes(b"x")
    ozet = cekim_kuyrugu.ref_girdi_ozeti(
        {"id": "s1", "ref_video": "03_previz/blok.mp4", "ref_image": ["03_previz/kalyon.png"]}, tmp_path)
    assert ozet["video"] == str((tmp_path / "03_previz" / "blok.mp4").resolve())
    assert ozet["gorseller"] == [str((tmp_path / "03_previz" / "kalyon.png").resolve())]


def test_ref_image_tek_metin_olarak_da_verilebilir(tmp_path):
    (tmp_path / "a.png").write_bytes(b"x")
    ozet = cekim_kuyrugu.ref_girdi_ozeti({"id": "s1", "ref_image": "a.png"}, tmp_path)
    assert ozet["gorseller"] == [str((tmp_path / "a.png").resolve())]


def test_film_disina_cikan_yol_reddedilir(tmp_path):
    with pytest.raises(SystemExit):
        cekim_kuyrugu.ref_girdi_ozeti({"id": "s1", "ref_video": "../baska/blok.mp4"}, tmp_path)


def test_olmayan_ref_dosyasi_gercek_cekimde_hata_verir(tmp_path):
    with pytest.raises(SystemExit):
        cekim_kuyrugu.ref_girdi_ozeti({"id": "s1", "ref_image": ["yok.png"]}, tmp_path)


def test_olmayan_ref_dosyasi_dry_run_da_uyarir_ama_durmaz(tmp_path):
    ozet = cekim_kuyrugu.ref_girdi_ozeti({"id": "s1", "ref_image": ["yok.png"]}, tmp_path, dry_run=True)
    assert ozet["gorseller"] == [str((tmp_path / "yok.png").resolve())]


def test_ref_argv_bayraklari_sirayla_kurar():
    argv = cekim_kuyrugu.ref_argv("/t/refvideo", ["/t/a.png", "/t/b.png"])
    assert argv == ["--ref-video", "/t/refvideo", "-r", "/t/a.png", "-r", "/t/b.png"]


def test_ref_argv_bos_girdide_bos_liste():
    assert cekim_kuyrugu.ref_argv(None, []) == []


def test_ref_girdi_prompt_hashine_katilir():
    bos = cekim_kuyrugu.hash_kaynak_kur("p", None, {"video": None, "gorseller": []})
    var = cekim_kuyrugu.hash_kaynak_kur("p", None, {"video": "/t/v.mp4", "gorseller": ["/t/a.png"]})
    assert bos == "p"            # referanssiz planin eski hash'i degismez (mevcut take'ler ezilmez)
    assert var != bos
    assert var != cekim_kuyrugu.hash_kaynak_kur("p", None, {"video": "/t/baska.mp4", "gorseller": ["/t/a.png"]})
