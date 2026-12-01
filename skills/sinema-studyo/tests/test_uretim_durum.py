"""_uretim_durum: salt okunur uretim durumu (spec 8), muzik modu ve kilit gecmisi. GPU, model, ag yok."""
import json
import subprocess
import sys

import pytest
from yardimci import SCRIPTS

import _uretim_durum  # noqa: E402


@pytest.fixture()
def film(tmp_path):
    subprocess.run([sys.executable, str(SCRIPTS / "film_baslat.py"), "durum-f", "--kok", str(tmp_path)],
                   check=True, capture_output=True)
    return tmp_path / "durum-f"


def _anlik(film):
    return {p: (p.stat().st_mtime_ns, p.stat().st_size) for p in film.rglob("*")}


def _storyboard_kaydi(film, kaynak):
    import _kapi
    tahta = film / "03_previz" / "storyboard_p1.png"
    tahta.write_bytes(b"tahta-1")
    yol = film / "onaylar.json"
    veri = json.loads(yol.read_text(encoding="utf-8"))
    veri["onaylar"]["storyboard"] = {"ozet": _kapi.dosya_ozeti([tahta]), "sayfa": 1, "not": "tamam",
                                     "kaynak": kaynak, "zaman": "2026-12-01T10:00:00"}
    yol.write_text(json.dumps(veri), encoding="utf-8")
    return tahta


def test_yeni_film_varsayilanlari(film):
    d = _uretim_durum.hesapla(film)
    assert d["muzik_modu"] == "music_first"
    assert d["muzik_modu_kayitli"] is False
    assert d["kilit_1"]["durum"] == "yok"
    assert d["kilit_2"]["durum"] == "yok"
    assert d["hatalar"] == []
    beklenen = {"muzik_modu", "muzik_modu_kayitli", "kilit_1", "kilit_2", "look_dna", "niyet_bayat", "tahta_sayisi",
                "animatik_sayisi", "maketli_cue_sayisi", "take_sayisi", "klip_sayisi", "tema_bayat", "miks", "lisans",
                "hatalar"}
    assert beklenen <= set(d)
    assert d["miks"] == "yok" and d["lisans"] == "yok"


def test_hesapla_dosya_yazmaz(film):
    _storyboard_kaydi(film, "yonetmen")
    once = _anlik(film)
    _uretim_durum.hesapla(film)
    assert _anlik(film) == once


def test_kilit_1_otomatik_kaynak(film):
    _storyboard_kaydi(film, "otomatik")
    d = _uretim_durum.hesapla(film)
    assert d["kilit_1"]["durum"] == "otomatik"
    assert d["kilit_1"]["not"] == "tamam"


def test_kilit_1_tahta_degisince_bayat(film):
    tahta = _storyboard_kaydi(film, "otomatik")
    tahta.write_bytes(b"tahta-2-degisti")
    assert _uretim_durum.hesapla(film)["kilit_1"]["durum"] == "bayat"


def test_kilit_1_kaldirildi(film):
    _uretim_durum.kilit_gecmisi_yaz(film, "kilit_1", True)
    d = _uretim_durum.hesapla(film)
    assert d["kilit_1"]["durum"] == "kaldirildi"
    assert d["kilit_1"]["zaman"]
    _uretim_durum.kilit_gecmisi_yaz(film, "kilit_1", False)
    assert _uretim_durum.hesapla(film)["kilit_1"]["durum"] == "yok"


def test_kilit_gecmisi_gecersiz_anahtar(film):
    with pytest.raises(ValueError):
        _uretim_durum.kilit_gecmisi_yaz(film, "kilit_3", True)


def test_bozuk_look_dna_alani_none(film):
    yol = film / "01_bible" / "look_dna.json"
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text("{bozuk", encoding="utf-8")
    d = _uretim_durum.hesapla(film)
    assert d["look_dna"] is None
    assert len(d["hatalar"]) == 1
    assert d["kilit_1"]["durum"] == "yok"


def test_muzik_modu_yaz_ve_oku(film):
    with pytest.raises(ValueError):
        _uretim_durum.muzik_modu_yaz(film, "x")
    kayit = _uretim_durum.muzik_modu_yaz(film, "picture_first")
    assert kayit["mod"] == "picture_first" and kayit["kaynak"] == "yonetmen"
    assert _uretim_durum.muzik_modu_oku(film) == ("picture_first", True)
    d = _uretim_durum.hesapla(film)
    assert d["muzik_modu"] == "picture_first" and d["muzik_modu_kayitli"] is True


def test_sayimlar(film):
    (film / "03_previz" / "storyboard_p1.png").write_bytes(b"a")
    (film / "03_previz" / "storyboard_p2.png").write_bytes(b"b")
    (film / "05_kurgu").mkdir(exist_ok=True)
    (film / "05_kurgu" / "x_animatic_v1.mp4").write_bytes(b"m")
    (film / "05_kurgu" / "edit.json").write_text(json.dumps({"klipler": [{"take": "t1.mp4"}, {"take": "t2.mp4"}]}),
                                                 encoding="utf-8")
    d = _uretim_durum.hesapla(film)
    assert d["tahta_sayisi"] == 2
    assert d["animatik_sayisi"] == 1
    assert d["klip_sayisi"] == 2
