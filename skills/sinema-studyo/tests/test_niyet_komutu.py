"""niyet komutu testleri (niyet.py). Gercek model cagrisi yok: her test yorumla ikizi verir."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _yorumcu  # noqa: E402
import niyet  # noqa: E402
import sinema  # noqa: E402
from yardimci import DARBE, DURAGAN, _film, _shot  # noqa: E402


def _darbe(s, mevcut=None):
    return DARBE


def _model_yok(*a, **k):
    pytest.fail("model cagrilmamali")


def _yaz_darbe(film, soz="çekiç çiviye iner"):
    return niyet.yaz(film, "a", soz, yorumla=_darbe)


def test_yaz_karti_ve_ingilizce_plan_alanlarini_kaydeder(tmp_path):
    film = _film(tmp_path, shots=["a"])
    r = _yaz_darbe(film, "çekiç çiviye iner")
    shot = _shot(film, "a")
    assert r["durum"] == "tamam"
    assert shot["niyet"]["soz"] == "çekiç çiviye iner"
    assert "nail head" in shot["end_prompt"]


def test_eksik_alanda_durum_eksik_ve_tek_soru(tmp_path):
    film = _film(tmp_path, shots=["a"])
    r = niyet.yaz(film, "a", "çekiç iner", yorumla=lambda s, mevcut=None: {**DARBE, "ses_olayi": ""})
    assert r["durum"] == "eksik"
    assert r["soru"].count("?") == 1
    assert _shot(film, "a")["niyet"]["durum"] == "eksik"


def test_duragan_plan_sorusuz_tamamlanir(tmp_path):
    film = _film(tmp_path, shots=["a"])
    r = niyet.yaz(film, "a", "dolunay altında kule", yorumla=lambda s, mevcut=None: DURAGAN)
    assert r["durum"] == "tamam" and r["soru"] == ""


def test_kart_dosyasi_modeli_atlar(tmp_path):
    kd = tmp_path / "k.json"
    kd.write_text(json.dumps(DARBE), encoding="utf-8")
    film = _film(tmp_path, shots=["a"])
    niyet.yaz(film, "a", "çekiç çiviye iner", kart_dosyasi=kd, yorumla=_model_yok)
    assert _shot(film, "a")["niyet"]["kaynak"]["plan_turu"] == "yonetmen"


def test_model_kaynagi_modelle_isaretlenir(tmp_path):
    film = _film(tmp_path, shots=["a"])
    _yaz_darbe(film)
    assert _shot(film, "a")["niyet"]["kaynak"]["plan_turu"] == "model"


def test_model_hatasinda_deterministik_taslak_kart_kurulur(tmp_path):
    film = _film(tmp_path, shots=["a"])

    def patla(s, mevcut=None):
        raise _yorumcu.YorumHatasi("kapali")

    r = niyet.yaz(film, "a", "polis arabasi kovalamacasi", yorumla=patla, yedek_taslak=True)
    assert r["durum"] == "taslak" and "uyari" in r
    shot = _shot(film, "a")
    assert shot["niyet"]["kaynak"]["plan_turu"] == "taslak"
    assert shot["start_state"] and "establish the place" not in shot["start_state"].lower()


def test_var_olan_kart_yeniden_olmadan_ezilmez(tmp_path):
    film = _film(tmp_path, shots=["a"])
    _yaz_darbe(film, "ilk söz")
    with pytest.raises(SystemExit):
        niyet.yaz(film, "a", "ikinci söz", yorumla=_darbe)
    assert _shot(film, "a")["niyet"]["soz"] == "ilk söz"
    niyet.yaz(film, "a", "ikinci söz", yorumla=_darbe, yeniden=True)
    assert _shot(film, "a")["niyet"]["soz"] == "ikinci söz"


def test_alan_duzeltmesi_modelsiz_ve_kaynak_yonetmen(tmp_path):
    film = _film(tmp_path, shots=["a"])
    niyet.yaz(film, "a", "x y", yorumla=lambda s, mevcut=None: {**DARBE, "plan_turu": "takip"})
    niyet.duzelt(film, "a", alan="plan_turu", deger="darbe", yorumla=_model_yok)
    k = _shot(film, "a")["niyet"]
    assert k["plan_turu"] == "darbe" and k["kaynak"]["plan_turu"] == "yonetmen"


def test_kesilemez_evet_hayir_kabul_edilir(tmp_path):
    film = _film(tmp_path, shots=["a"])
    _yaz_darbe(film)
    niyet.duzelt(film, "a", alan="kesilemez", deger="hayir", yorumla=_model_yok)
    assert _shot(film, "a")["niyet"]["kesilemez"] is False


def test_bilinmeyen_alan_duzeltmesi_reddedilir(tmp_path):
    film = _film(tmp_path, shots=["a"])
    _yaz_darbe(film)
    once = (film / "03_previz/shotlist.json").read_text()
    with pytest.raises(SystemExit):
        niyet.duzelt(film, "a", alan="renk", deger="mavi", yorumla=_model_yok)
    assert (film / "03_previz/shotlist.json").read_text() == once


def test_soz_duzeltmesi_ilk_sozu_korur_ve_listeye_eklenir(tmp_path):
    film = _film(tmp_path, shots=["a"])
    _yaz_darbe(film, "ilk söz")
    niyet.duzelt(film, "a", soz="çekiç daha yukarıdan",
                 yorumla=lambda s, mevcut=None: {**DARBE, "baslangic": "çekiç tepede"})
    k = _shot(film, "a")["niyet"]
    assert k["soz"] == "ilk söz"
    assert k["duzeltmeler"][0]["soz"] == "çekiç daha yukarıdan"
    assert k["baslangic"] == "çekiç tepede" and k["kaynak"]["baslangic"] == "yonetmen"
    assert k["kaynak"]["bitis"] == "model"


def test_an_olmayan_take_icin_sorun_doner(tmp_path):
    film = _film(tmp_path, shots=["a"])
    _yaz_darbe(film)
    assert "take" in niyet.an_isaretle(film, "a", "yok_take", 12)


def test_an_isaretle_mevcut_klipte_take_kare_sn_saklar(tmp_path):
    film = _film(tmp_path, shots=["a"])
    _yaz_darbe(film)
    takes = film / "04_cekim" / "takes"
    takes.mkdir(parents=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=64x64:r=24:d=1",
                    "-pix_fmt", "yuv420p", str(takes / "t1.mp4")], check=True)
    assert niyet.an_isaretle(film, "a", "t1", 12) == ""
    an = _shot(film, "a")["niyet"]["an"]
    assert an["take"] == "t1" and an["kare"] == 12 and abs(an["sn"] - 0.5) < 0.05
    assert "kare" in niyet.an_isaretle(film, "a", "t1", 999)


def test_sinema_niyet_komutunu_tanir():
    assert sinema.KOMUT["niyet"] == "niyet.py"


# ---- CLI katmani: niyet.main, yorumla ve bosalt ikizleriyle (sunucuya dokunmaz) ----

@pytest.fixture
def cli(tmp_path, monkeypatch, capsys):
    """(calistir, bosalt_sayaci, film): main'i argv ile surer; yorumla DARBE doner, bosalt sayilir."""
    film = _film(tmp_path, shots=["a"])
    bosalt = []
    monkeypatch.setattr(_yorumcu, "yorumla", lambda s, mevcut=None: DARBE)
    monkeypatch.setattr(_yorumcu, "bosalt", lambda model=None: bosalt.append(1))

    def calistir(*arglar):
        monkeypatch.setattr(sys, "argv", ["niyet.py", *arglar])
        capsys.readouterr()
        kod = 0
        try:
            niyet.main()
        except SystemExit as e:
            kod = e.code
        out = capsys.readouterr()
        return kod, out.out, out.err

    return calistir, bosalt, film


def test_cli_yaz_json_tek_satir_ve_bosalt_bir_kez(cli):
    calistir, bosalt, film = cli
    kod, out, _ = calistir("yaz", str(film), "a", "çekiç çiviye iner", "--json")
    assert kod == 0 and len(out.strip().splitlines()) == 1
    assert json.loads(out)["durum"] == "tamam"
    assert len(bosalt) == 1


def test_cli_eksik_durumda_cikis_sifir_ve_soru_basilir(cli, monkeypatch):
    calistir, _, film = cli
    monkeypatch.setattr(_yorumcu, "yorumla", lambda s, mevcut=None: {**DARBE, "ses_olayi": ""})
    kod, out, _ = calistir("yaz", str(film), "a", "çekiç iner")
    assert kod == 0 and "SORU:" in out and "durum     eksik" in out


def test_cli_model_hatasinda_yedek_kart_kurar_uyarir_ve_bosalt_bir_kez(cli, monkeypatch):
    calistir, bosalt, film = cli

    def patla(s, mevcut=None):
        raise _yorumcu.YorumHatasi("kapali")

    monkeypatch.setattr(_yorumcu, "yorumla", patla)
    kod, _, err = calistir("yaz", str(film), "a", "x y", "--yedek-taslak")
    assert kod == 0 and "kapali" in err and "UYARI" in err
    assert _shot(film, "a")["niyet"]["durum"] == "taslak"
    assert len(bosalt) == 1


def test_cli_kart_dosyasi_bosaltmaz(cli, tmp_path):
    calistir, bosalt, film = cli
    kd = tmp_path / "k.json"
    kd.write_text(json.dumps(DARBE), encoding="utf-8")
    kod, _, _ = calistir("yaz", str(film), "a", "çekiç çiviye iner", "--kart", str(kd))
    assert kod == 0 and bosalt == []


def test_cli_alan_duzeltmesi_bosaltmaz_ve_yonetmen_isareti(cli):
    calistir, bosalt, film = cli
    calistir("yaz", str(film), "a", "çekiç çiviye iner")
    assert len(bosalt) == 1
    kod, out, _ = calistir("duzelt", str(film), "a", "--alan", "ses_olayi", "--deger", "tok bir ses")
    assert kod == 0 and len(bosalt) == 1
    assert "ses       tok bir ses  [yonetmen]" in out


def test_cli_ozet_model_alanlarini_model_isaretiyle_gosterir(cli):
    calistir, _, film = cli
    _, out, _ = calistir("yaz", str(film), "a", "çekiç çiviye iner")
    assert "[model]" in out and "[yonetmen]" not in out


def test_cli_soz_duzeltmesi_bir_kez_bosaltir(cli, monkeypatch):
    calistir, bosalt, film = cli
    calistir("yaz", str(film), "a", "çekiç çiviye iner")
    monkeypatch.setattr(_yorumcu, "yorumla", lambda s, mevcut=None: {**DARBE, "baslangic": "çekiç tepede"})
    kod, out, _ = calistir("duzelt", str(film), "a", "çekiç daha yukarıdan")
    assert kod == 0 and len(bosalt) == 2
    assert "çekiç tepede  [yonetmen]" in out


def test_an_isaretle_okunamayan_klipte_isaretlemez(tmp_path):
    film = _film(tmp_path, shots=["a"])
    _yaz_darbe(film)
    takes = film / "04_cekim" / "takes"
    takes.mkdir(parents=True)
    (takes / "bozuk.mp4").write_bytes(b"video degil")
    assert "okunamadi" in niyet.an_isaretle(film, "a", "bozuk", 3)
    assert "an" not in _shot(film, "a")["niyet"]
