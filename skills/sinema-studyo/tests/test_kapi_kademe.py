"""Kapi kademeleri: yalniz sert kapilar durdurur, digerleri uyarir (GPU/ag gerektirmez)."""
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

import _kapi  # noqa: E402
import _kapi_kademe  # noqa: E402
from test_kapilar import _film  # noqa: E402,F401


@pytest.fixture(autouse=True)
def bos_ayar(tmp_path, monkeypatch):
    monkeypatch.setenv("SINEMA_CONFIG", str(tmp_path / "yok.json"))


def test_sert_kume_tam():
    assert _kapi_kademe.SERT_KAPILAR == {"BELLEK", "BOLGE", "KEYFRAME KONTROL", "KILIT KEYFRAME", "TESLIM"}


@pytest.mark.parametrize("ad", ["BELLEK", "bolge", " Teslim ", "keyframe kontrol", "KILIT KEYFRAME"])
def test_sert_kapilar(ad):
    assert _kapi_kademe.kademe(ad) == "sert"


@pytest.mark.parametrize("ad", ["STORYBOARD", "NIYET", "BITIS KARESI", "KEYFRAME", "RED TAKE",
                                "KESILEMEZ AN", "TEMA", "tema A", "BRIEF", "YENI BILINMEYEN"])
def test_uyari_kapilari(ad):
    assert _kapi_kademe.kademe(ad) == "uyari"


def test_yeni_hatta_uyari_kapisi_durdurmaz(tmp_path, capsys):
    _kapi.uygula(_film(tmp_path), "STORYBOARD", "onay yok")
    err = capsys.readouterr().err
    assert "STORYBOARD KAPISI: onay yok." in err and "engel degil" in err


# ---------------------------------------------------------------- cagri yerleri: BRIEF ve KEYFRAME ayrimi
import json  # noqa: E402

import cekim_kuyrugu  # noqa: E402
import motor  # noqa: E402


class _GpuNoktasi(Exception):
    """Kapilar gecildi; GPU'ya gitmeden kosuyu durdurur."""


def _h3_film(tmp_path, kontrol=False, kip=None):
    film = _film(tmp_path)
    kf = film / "03_previz" / "keyframes" / "k1.png"
    kf.write_bytes(b"kare")
    shot = {"id": "sc01_sh01", "engine": "h3", "keyframe": "03_previz/keyframes/k1.png",
            **({"keyframe_kontrol": "gerekli"} if kontrol else {})}
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [shot]}), encoding="utf-8")
    (film / "continuity.json").write_text("{}", encoding="utf-8")
    veri = json.loads((film / "onaylar.json").read_text())
    (film / "onaylar.json").write_text(json.dumps({**veri, **({"kip": kip} if kip else {})}), encoding="utf-8")
    return film


def _cekim_calistir(film, monkeypatch, tmp_path, brief_yamala=True):
    sahte = tmp_path / "sahte"
    sahte.write_text("x")
    monkeypatch.setattr(cekim_kuyrugu, "SD_CLI", sahte)
    monkeypatch.setattr(cekim_kuyrugu, "MODEL", sahte)
    monkeypatch.setattr(cekim_kuyrugu, "bolge_kapisi", lambda sl: "")
    monkeypatch.setattr(cekim_kuyrugu, "gpu_mesgul", lambda: (_ for _ in ()).throw(_GpuNoktasi()))
    monkeypatch.setattr(_kapi, "mlx_rss_gb", lambda: 0.0)
    if brief_yamala:
        monkeypatch.setattr(_kapi, "brief_sorunu", lambda f: "")
    monkeypatch.setattr(sys, "argv", ["cekim_kuyrugu.py", str(film)])
    cekim_kuyrugu.main()


def test_cekim_bayat_storyboard_ile_durmaz(tmp_path, monkeypatch, capsys):
    film = _h3_film(tmp_path)
    (film / "03_previz" / "storyboard_p1.png").write_bytes(b"tahta")
    _kapi.onay_oku(film)
    veri = json.loads((film / "onaylar.json").read_text())
    veri["onaylar"]["storyboard"] = {"ozet": "eski", "not": "tamam"}
    (film / "onaylar.json").write_text(json.dumps(veri), encoding="utf-8")
    with pytest.raises(_GpuNoktasi):
        _cekim_calistir(film, monkeypatch, tmp_path)
    err = capsys.readouterr().err
    assert "STORYBOARD KAPISI" in err and "engel degil" in err


def test_kontrol_gerekli_keyframe_otomatik_kipte_de_durdurur(tmp_path, monkeypatch, capsys):
    film = _h3_film(tmp_path, kontrol=True, kip="otomatik")
    with pytest.raises(SystemExit) as e:
        _cekim_calistir(film, monkeypatch, tmp_path)
    assert e.value.code == 3
    assert "KEYFRAME KONTROL KAPISI" in capsys.readouterr().err


def test_eksik_goz_kaydi_cekimi_durdurmaz(tmp_path, monkeypatch, capsys):
    film = _h3_film(tmp_path)
    with pytest.raises(_GpuNoktasi):
        _cekim_calistir(film, monkeypatch, tmp_path)
    err = capsys.readouterr().err
    assert "KEYFRAME KAPISI" in err and "goz denetimi kaydi yok" in err and "engel degil" in err
    assert "KEYFRAME UYARISI" not in err


def test_kademeli_keyframe_ayrimi_her_kipte(tmp_path):
    film = _h3_film(tmp_path, kontrol=True)
    for kip in ("yonetmen", "otomatik"):
        veri = json.loads((film / "onaylar.json").read_text())
        (film / "onaylar.json").write_text(json.dumps({**veri, "kip": kip}), encoding="utf-8")
        kontrol, kayit = _kapi.keyframe_sorunu_kademeli(film)
        assert "kontrol gerekli" in kontrol and "sc01_sh01" in kontrol
        assert "goz denetimi kaydi yok" in kayit and "kontrol gerekli" not in kayit


def test_brief_eksikken_cekim_uyarir_ve_devam_eder(tmp_path, monkeypatch, capsys):
    film = _h3_film(tmp_path)
    (film / "00_brief" / "brief.md").write_text("", encoding="utf-8")
    with pytest.raises(_GpuNoktasi):
        _cekim_calistir(film, monkeypatch, tmp_path, brief_yamala=False)
    err = capsys.readouterr().err
    assert "BRIEF KAPISI" in err and "engel degil" in err


def test_brief_eksikken_motor_uyarir_ve_devam_eder(tmp_path, monkeypatch, capsys):
    film = _film(tmp_path)
    (film / "00_brief" / "brief.md").write_text("", encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": []}), encoding="utf-8")
    (film / "continuity.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(motor, "profiller", lambda: {"x": {}})
    monkeypatch.setattr(sys, "argv", ["motor.py", str(film), "--motor", "x"])
    motor.main()
    err = capsys.readouterr().err
    assert "BRIEF KAPISI" in err and "engel degil" in err


# ---------------------------------------------------------------- liste ve dort kapi raporu
import onay  # noqa: E402
import _uretim_kapilari  # noqa: E402
from test_kapilar import _skor, _tahta  # noqa: E402,F401


def test_liste_json_kademe_alanini_verir(tmp_path):
    film = _film(tmp_path)
    _tahta(film)
    _skor(film)
    kapilar = {k["ad"]: k for k in onay.durum_ozeti(film)["kapilar"]}
    assert kapilar["storyboard"]["kademe"] == "uyari" and kapilar["storyboard"]["sorun"]
    assert kapilar["tema A"]["kademe"] == "uyari" and kapilar["tema A"]["sorun"]
    assert kapilar["keyframe"]["kademe"] == "uyari"
    assert kapilar["keyframe kontrol"]["kademe"] == "sert"
    assert {"keyframe kontrol", "keyframe", "storyboard"} <= set(kapilar)
    assert {u["ad"] for u in onay.durum_ozeti(film)["uyarilar"]} >= {"storyboard", "tema A"}


def test_rapor_yalniz_uyari_varken_bolum_engel_demez(tmp_path):
    film = tmp_path / "eksik-film"
    (film / "00_brief").mkdir(parents=True)
    (film / "00_brief" / "brief.md").write_text("", encoding="utf-8")
    rapor = _uretim_kapilari.dort_kapi_raporu(film)
    kapi = rapor["script_gate"]
    assert kapi["durum"] != "blok" and kapi["blok_sayisi"] == 0
    assert kapi["uyari_sayisi"] >= 1
    assert rapor["hazir"] is True
    for ad in ("look_gate", "editorial_gate"):
        assert rapor[ad]["blok_sayisi"] == 0 or all(
            m["id"] in ("h3_lisans", "lisans", "teslim_master", "keyframe_goz")
            for m in rapor[ad]["maddeler"] if m["durum"] == "blok")


def test_kontrol_gerekli_keyframe_raporda_blok_kalir(tmp_path):
    film = _h3_film(tmp_path, kontrol=True)
    rapor = _uretim_kapilari.dort_kapi_raporu(film)
    m = next(m for m in rapor["look_gate"]["maddeler"] if m["id"] == "keyframe_goz")
    assert m["durum"] == "blok" and rapor["hazir"] is False


def test_uyari_kapisi_atla_ile_atlama_kaydi_yazmaz(tmp_path, capsys):
    film = _film(tmp_path)
    _kapi.uygula(film, "STORYBOARD", "onay yok", atla="onizleme", komut="cekim")
    assert "engel degil" in capsys.readouterr().err
    assert _kapi.onay_oku(film)["atlamalar"] == []


def test_sert_kapi_atla_ile_hala_kaydedilir(tmp_path):
    film = _film(tmp_path)
    _kapi.uygula(film, "TESLIM", "master yok", atla="yonetmen izin verdi", komut="teslim")
    assert [a["kapi"] for a in _kapi.onay_oku(film)["atlamalar"]] == ["TESLIM"]


def test_kontrol_gerekli_ipucu_kareyi_yeniden_secmeyi_soyler(tmp_path):
    film = _h3_film(tmp_path, kontrol=True)
    kontrol, kayit = _kapi.keyframe_sorunu_kademeli(film)
    assert "yeniden sec" in kontrol and "onay ver --kapi keyframe" not in kontrol
    assert "onay ver --kapi keyframe" in kayit
    blok, _ = _kapi.keyframe_sorunu_kipe_gore(film)
    assert "yeniden sec" in blok


# ---------------------------------------------------------------- I1: KEYFRAME KONTROL yalniz cekilecek planlara bakar
def _iki_planli_h3_film(tmp_path):
    film = _film(tmp_path)
    for ad in ("k1.png", "k2.png"):
        (film / "03_previz" / "keyframes" / ad).write_bytes(ad.encode())
    shots = [{"id": "sc01_sh01", "engine": "h3", "keyframe": "03_previz/keyframes/k1.png"},
             {"id": "sc01_sh02", "engine": "h3", "keyframe": "03_previz/keyframes/k2.png", "keyframe_kontrol": "gerekli"}]
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": shots}), encoding="utf-8")
    (film / "continuity.json").write_text("{}", encoding="utf-8")
    return film


def test_kademeli_keyframe_secili_planlarla_sinirlanir(tmp_path):
    film = _iki_planli_h3_film(tmp_path)
    kontrol, _ = _kapi.keyframe_sorunu_kademeli(film, {"sc01_sh01"})
    assert kontrol == ""
    kontrol, _ = _kapi.keyframe_sorunu_kademeli(film, {"sc01_sh02"})
    assert "sc01_sh02" in kontrol
    kontrol, _ = _kapi.keyframe_sorunu_kademeli(film)
    assert "sc01_sh02" in kontrol


def test_baska_planin_kontrol_isareti_secili_cekimi_durdurmaz(tmp_path, monkeypatch, capsys):
    film = _iki_planli_h3_film(tmp_path)
    monkeypatch.setattr(sys, "argv", ["cekim_kuyrugu.py", str(film), "--sadece", "sc01_sh01"])
    sahte = tmp_path / "sahte"
    sahte.write_text("x")
    monkeypatch.setattr(cekim_kuyrugu, "SD_CLI", sahte)
    monkeypatch.setattr(cekim_kuyrugu, "MODEL", sahte)
    monkeypatch.setattr(cekim_kuyrugu, "bolge_kapisi", lambda sl: "")
    monkeypatch.setattr(cekim_kuyrugu, "gpu_mesgul", lambda: (_ for _ in ()).throw(_GpuNoktasi()))
    monkeypatch.setattr(_kapi, "mlx_rss_gb", lambda: 0.0)
    monkeypatch.setattr(_kapi, "brief_sorunu", lambda f: "")
    with pytest.raises(_GpuNoktasi):
        cekim_kuyrugu.main()
    assert "KEYFRAME KONTROL KAPISI" not in capsys.readouterr().err


def test_secili_planin_kontrol_isareti_cekimi_durdurur(tmp_path, monkeypatch):
    film = _iki_planli_h3_film(tmp_path)
    sahte = tmp_path / "sahte"
    sahte.write_text("x")
    monkeypatch.setattr(cekim_kuyrugu, "SD_CLI", sahte)
    monkeypatch.setattr(cekim_kuyrugu, "MODEL", sahte)
    monkeypatch.setattr(cekim_kuyrugu, "bolge_kapisi", lambda sl: "")
    monkeypatch.setattr(cekim_kuyrugu, "gpu_mesgul", lambda: (_ for _ in ()).throw(_GpuNoktasi()))
    monkeypatch.setattr(_kapi, "mlx_rss_gb", lambda: 0.0)
    monkeypatch.setattr(_kapi, "brief_sorunu", lambda f: "")
    monkeypatch.setattr(sys, "argv", ["cekim_kuyrugu.py", str(film), "--sadece", "sc01_sh02"])
    with pytest.raises(SystemExit) as e:
        cekim_kuyrugu.main()
    assert e.value.code == 3
