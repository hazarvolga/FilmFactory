"""F7 Temel Bilgiler: Tur/Yayin hedefi/Tahmini plan sayisi satirlari, paket turetme, olcek, bayat hash, F6 tuzagi."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _brief_temel  # noqa: E402
import _dramaturji_yuvasi  # noqa: E402
import _kapi  # noqa: E402
import _ortak  # noqa: E402
import _senaryo  # noqa: E402
import hikaye  # noqa: E402
from _ornek_anlatim import ORNEK_ANLATIM  # noqa: E402

SABLON = SCRIPTS_DIR.parent / "templates" / "brief.md"
ESKI = "# Brief\n- Amac: tanitim\n- Sure hedefi: 1 dk\n- Platform: YouTube 16:9\n- Bolge: TR\n- Ton: teknik\n- Muzik: elektronik\n"


def _film(tmp_path, brief=ESKI, sureler=()):
    film = tmp_path / "f"
    for d in ("00_brief", "02_senaryo", "03_previz"):
        (film / d).mkdir(parents=True)
    (film / "00_brief" / "brief.md").write_text(brief, encoding="utf-8")
    shots = [{"id": f"sc01_sh{i:02d}", "scene": 1, "duration_s": s} for i, s in enumerate(sureler, 1)]
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"fps": 24, "shots": shots}), encoding="utf-8")
    return film


# ---------------------------------------------------------------- sablon ve kapi
def test_sablon_uc_satir_icerir_ve_sayilmaz(tmp_path):
    metin = SABLON.read_text(encoding="utf-8")
    assert "- Tür: Kısa film" in metin and "- Yayın hedefi:" in metin and "- Tahmini plan sayısı:" in metin
    assert metin.index("- Tür:") < metin.index("- Amaç")
    film = _film(tmp_path, metin)
    assert _ortak.brief_dolu_satir(film / "00_brief" / "brief.md") == 0
    assert _kapi.brief_eksik_alanlar(film / "00_brief" / "brief.md") == list(_kapi.BRIEF_ZORUNLU)


def test_yeni_alanlar_dolu_olsa_da_sayim_degismez(tmp_path):
    ek = "- Tür: Reklam\n- Yayın hedefi: TikTok\n- Tahmini plan sayısı: 12\n"
    a = _film(tmp_path, ESKI)
    n = _ortak.brief_dolu_satir(a / "00_brief" / "brief.md")
    (a / "00_brief" / "brief.md").write_text(ESKI + ek, encoding="utf-8")
    assert _ortak.brief_dolu_satir(a / "00_brief" / "brief.md") == n == 6
    assert _kapi.brief_eksik_alanlar(a / "00_brief" / "brief.md") == ["GPU butcesi"]


def test_film_baslat_yeni_film_satirlari_yazar(tmp_path):
    subprocess.run([sys.executable, str(SCRIPTS_DIR / "film_baslat.py"), "yeni-f", "--kok", str(tmp_path)], check=True, capture_output=True)
    b = tmp_path / "yeni-f" / "00_brief" / "brief.md"
    assert _brief_temel.brief_tur(tmp_path / "yeni-f") == "Kısa film"
    assert _ortak.brief_dolu_satir(b) == 0


def test_hedef_sure_yeni_sablonda_calisir(tmp_path):
    film = _film(tmp_path, SABLON.read_text(encoding="utf-8").replace("- Süre hedefi:", "- Süre hedefi: 2 dk"))
    assert _senaryo.brief_hedef_sure(film) == 120.0


# ---------------------------------------------------------------- paket
@pytest.mark.parametrize("tur,paket", [("Fragman", "film-3-perde"), ("Kısa film", "film-3-perde"), ("Belgesel", "film-3-perde"),
                                       ("Klip", "film-3-perde"), ("Reklam", "reklam-av"), ("Sosyal medya", "dikey-9-16"),
                                       ("", "film-3-perde"), ("Bilinmez", "film-3-perde"), (None, "film-3-perde")])
def test_paket_icin_tur(tur, paket):
    assert _dramaturji_yuvasi.paket_icin_tur(tur) == paket


def test_tur_paketi_turetir_yazmaz(tmp_path):
    film = _film(tmp_path, ESKI + "- Tür: Reklam\n")
    veri = {"sahneler": []}
    assert _dramaturji_yuvasi.secili(_brief_temel.etkin_veri(film, veri)) == ["reklam-av"]
    assert "dramaturji_paket" not in veri and not (film / "02_senaryo" / "senaryo.json").exists()


def test_acik_secim_kazanir(tmp_path):
    film = _film(tmp_path, ESKI + "- Tür: Reklam\n")
    veri = {"dramaturji_paket": ["dikey-9-16"]}
    assert _dramaturji_yuvasi.secili(_brief_temel.etkin_veri(film, veri)) == ["dikey-9-16"]


def test_eski_film_paket_turetmez(tmp_path):
    film = _film(tmp_path, ESKI)
    assert _dramaturji_yuvasi.secili(_brief_temel.etkin_veri(film, {})) == []
    assert "dramaturji_uyarilari" not in _senaryo.baglanti(film)


def test_denetle_ve_baglanti_turetilmis_paketi_kullanir(tmp_path, capsys):
    film = _film(tmp_path, ESKI + "- Tür: Reklam\n")
    (film / "02_senaryo" / "senaryo.json").write_text(json.dumps({"sahneler": [
        {"id": "s01", "no": 1, "baslik": "a", "sure_sn": 10, "replik": [{"soz": "kelime " * 80}]}]}), encoding="utf-8")
    hikaye.main(["denetle", str(film), "--json"])
    cikti = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert cikti["paketler"][0] == "reklam-av"
    assert "dramaturji_uyarilari" in _senaryo.baglanti(film)
    assert "dramaturji_paket" not in json.loads((film / "02_senaryo" / "senaryo.json").read_text(encoding="utf-8"))


# ---------------------------------------------------------------- olcek
def test_olcek_tutarli_17_plan_uyari_yok(tmp_path):
    sureler = [3.75] + [4.0] * 15 + [4.0]          # toplam 67.75
    sureler[-1] = 4.0
    sureler[0] = 3.75
    assert round(sum(sureler), 2) == 67.75 and len(sureler) == 17
    film = _film(tmp_path, ESKI, sureler)
    o = _brief_temel.olcek(film)
    assert o["sure_hedef_sn"] == 60.0 and o["plan_sayisi"] == 17 and o["toplam_sn"] == 67.75
    assert o["ortalama_sn"] == pytest.approx(3.99, abs=0.01) and o["sapma_yuzde"] == pytest.approx(12.9, abs=0.1)
    assert o["uyari"] is None
    b = _senaryo.baglanti(film)
    assert b["olcek"] == o and "olcek_uyarilari" not in b


def test_olcek_sapma_uyarir(tmp_path):
    film = _film(tmp_path, ESKI, [5.0] * 20)       # toplam 100 sn, hedef 60
    o = _brief_temel.olcek(film)
    assert o["uyari"].startswith("OLCEK_SAPMASI") and o["sapma_yuzde"] == pytest.approx(66.7, abs=0.1)
    assert _senaryo.baglanti(film)["olcek_uyarilari"] == [o["uyari"]]


def test_olcek_ortalama_disi_uyarir():
    o = _brief_temel.olcek_hesapla([10.0] * 6, 60.0)       # toplam 60 ama ortalama 10 sn
    assert o["sapma_yuzde"] == 0.0 and "ortalama plan 10" in o["uyari"]
    assert _brief_temel.olcek_hesapla([1.0] * 60, 60.0)["uyari"].startswith("OLCEK_SAPMASI")


def test_olcek_hedef_yok_cokmez(tmp_path):
    film = _film(tmp_path, "# Brief\n- Amac: x\n", [4.0, 4.0])
    o = _brief_temel.olcek(film)
    assert o["uyari"] is None and o["sure_hedef_sn"] is None and o["sapma_yuzde"] is None and o["toplam_sn"] == 8.0
    assert _brief_temel.olcek_hesapla([], None)["ortalama_sn"] is None


def test_olcek_plan_yokken_tahmini_plan_sayisi(tmp_path):
    film = _film(tmp_path, ESKI + "- Tahmini plan sayısı: 60\n")
    o = _brief_temel.olcek(film)
    assert o["plan_sayisi"] == 60 and o["ortalama_sn"] == 1.0 and o["uyari"].startswith("OLCEK_SAPMASI")


# ---------------------------------------------------------------- hash
def test_hash_sureyle_degisir_bosluk_buyukluge_degismez(tmp_path):
    film = _film(tmp_path, ESKI + "- Tür: Reklam\n")
    h = _brief_temel.temel_hash(film)
    p = film / "00_brief" / "brief.md"
    p.write_text(ESKI.replace("1 dk", "  1   DK ") .replace("YouTube", "youtube") + "- Tür:   reklam \n", encoding="utf-8")
    assert _brief_temel.temel_hash(film) == h
    p.write_text(ESKI.replace("1 dk", "2 dk") + "- Tür: Reklam\n", encoding="utf-8")
    assert _brief_temel.temel_hash(film) != h


def test_temel_kaynak_yazilir_sahne_kurulunca(tmp_path, capsys):
    film = _film(tmp_path, ESKI)
    (film / "00_brief" / "anlatim.md").write_text(ORNEK_ANLATIM, encoding="utf-8")
    assert _brief_temel.temel_kaynak_oku(film) is None
    hikaye.main(["plan-ice-aktar", str(film), "--yaz", "--json"])
    assert _brief_temel.temel_kaynak_oku(film) == _brief_temel.temel_hash(film)
    (film / "00_brief" / "brief.md").write_text(ESKI.replace("1 dk", "5 dk"), encoding="utf-8")
    assert _brief_temel.temel_kaynak_oku(film) != _brief_temel.temel_hash(film)


# ---------------------------------------------------------------- F6 tuzagi
def test_kayitsiz_tur_taze_zincirde_kaydedilir(tmp_path):
    from test_oto import _seed_film
    import oto
    film = _seed_film(tmp_path)
    (film / "00_brief" / "anlatim.md").write_text(ORNEK_ANLATIM, encoding="utf-8")
    assert hikaye.anlatim_tur_kaydi(film) is None and hikaye.dogrudan_mi(film) is False
    oto.baslat(film, durak=1, dry_run=True)                 # dry-run yazmaz
    assert hikaye.anlatim_tur_kaydi(film) is None
    oto.baslat(film, durak=1, calistir=lambda k, a: (1, "", "durdu"))
    kayit = hikaye.anlatim_tur_kaydi(film)
    assert kayit["tur"] == "plan_listesi" and kayit["otomatik"] is True
    assert hikaye.dogrudan_mi(film) is True


def test_tuzak_ilerlemis_zincire_ve_kayitli_ture_dokunmaz(tmp_path):
    import _girdi_turu
    from test_oto import _seed_film
    film = _seed_film(tmp_path)
    (film / "00_brief" / "anlatim.md").write_text(ORNEK_ANLATIM, encoding="utf-8")
    (film / "02_senaryo" / "hikaye.json").write_text(json.dumps({"sinopsis": {"durum": "onayli"}}), encoding="utf-8")
    assert _girdi_turu.taze_zincirde_kaydet(film) is None and hikaye.anlatim_tur_kaydi(film) is None
    (film / "02_senaryo" / "hikaye.json").write_text("{}", encoding="utf-8")
    (film / "02_senaryo" / "senaryo.json").write_text(json.dumps({"sahneler": [{"id": "s01"}]}), encoding="utf-8")
    assert _girdi_turu.taze_zincirde_kaydet(film) is None
    (film / "02_senaryo" / "senaryo.json").unlink()
    hikaye.anlatim_tur_yaz(film, "fikir")                   # yonetmen secimi
    assert _girdi_turu.taze_zincirde_kaydet(film) is None
    assert hikaye.anlatim_tur_kaydi(film)["tur"] == "fikir"


def test_tuzak_plan_ice_aktar_taze_zincirde_kaydeder(tmp_path, capsys):
    film = _film(tmp_path, ESKI)
    (film / "00_brief" / "anlatim.md").write_text(ORNEK_ANLATIM, encoding="utf-8")
    hikaye.main(["plan-ice-aktar", str(film), "--yaz", "--json"])
    k = hikaye.anlatim_tur_kaydi(film)
    assert k["tur"] == "plan_listesi" and k["otomatik"] is True


def test_brief_alan_birlesik_format_ve_sure_etiketini_okur(tmp_path):
    import _akis
    md = ("# AMAT\n- **Format & Süre:** 1 dk\n- Platform ve en-boy oranı: Sinema 21:9\n"
          "- Tür: Fragman\n- Amaç: Sinema fragmanı\n")
    film = _film(tmp_path, md)
    assert _brief_temel.brief_alan(film, "sure") == "1 dk"
    tamam, ozet = _akis._temel(film)
    assert tamam is True and "1 dk" in ozet and "Eksik:" not in ozet
