"""Otomatik surecte keyframe onizlemesinin kaynagi: FLUX, 3B (Blender blockout + FLUX boyama) ya da ikisi."""
import json

import pytest

import _ortak
import oto
import pilot

B3D_ILK = "03_previz/keyframes/sc01_sh01__b3d_ilk__s7.png"
B3D_SON = "03_previz/keyframes/sc01_sh01__b3d_son__s7.png"
FLUX_KARE = "03_previz/keyframes/sc01_sh01__flux__s1.png"


@pytest.fixture
def film(tmp_path):
    f = tmp_path / "onizleme"
    (f / "00_brief").mkdir(parents=True)
    (f / "03_previz" / "keyframes").mkdir(parents=True)
    (f / "continuity.json").write_text(json.dumps({"locations": {"liman": {}}}), encoding="utf-8")
    shots = [{"id": "sc01_sh01", "engine": "h3", "location": "liman", "action": "tekne suzulur"},
             {"id": "sc01_sh02", "engine": "kod", "action": "baslik"}]
    (f / "03_previz" / "shotlist.json").write_text(json.dumps({"aspect": "16:9", "shots": shots}), encoding="utf-8")
    return f


def _kaynak_yaz(film, deger):
    (film / "onaylar.json").write_text(json.dumps({"kip": "otomatik", "onizleme": deger}), encoding="utf-8")


def _plan(film, sid="sc01_sh01"):
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    return next(s for s in sl["shots"] if s["id"] == sid)


@pytest.fixture
def flux(monkeypatch, film):
    """_kapili_kare yerine: FLUX karesini diske yazar, cagrilari sayar."""
    cagri = []

    def sahte(f, shot, runner_fn, calistirilan, uyarilar):
        cagri.append(shot["id"])
        (f / FLUX_KARE).write_bytes(b"png")
        return str(f / FLUX_KARE), True, {"bakis": "?"}, {}

    monkeypatch.setattr(oto, "_kapili_kare", sahte)
    return cagri


def _runner(kareler_rc=0):
    komutlar = []

    def calistir(komut, args):
        komutlar.append((komut, list(args)))
        if komut == "blender" and args[0] == "kareler":
            if kareler_rc:
                return kareler_rc, "", "Blender bulunamadi"
            return 0, json.dumps({"ok": True, "keyframe": B3D_ILK, "end_keyframe": B3D_SON}), ""
        return 0, json.dumps({"ok": True}), ""

    return calistir, komutlar


def test_onizleme_kaynagi_varsayilan_flux(film):
    assert oto.onizleme_kaynagi(film) == "flux"


def test_onizleme_kaynagi_filmdeki_secimi_okur(film):
    _kaynak_yaz(film, "3b")
    assert oto.onizleme_kaynagi(film) == "3b"
    _kaynak_yaz(film, "ikisi")
    assert oto.onizleme_kaynagi(film) == "ikisi"


def test_onizleme_kaynagi_gecersiz_secimde_config_sonra_flux(monkeypatch, film):
    _kaynak_yaz(film, "hibrit")
    assert oto.onizleme_kaynagi(film) == "flux"
    monkeypatch.setattr(_ortak, "ayarlar", lambda: {"onizleme_kaynagi": "3b"})
    assert oto.onizleme_kaynagi(film) == "3b"


def test_flux_kipinde_blender_calismaz(film, flux):
    calistir, komutlar = _runner()
    oto._keyframes_yurut(film, calistir, [], [])
    assert flux == ["sc01_sh01"]
    assert not [k for k in komutlar if k[0] == "blender"]
    assert _plan(film)["keyframe"] == FLUX_KARE


def test_3b_kipinde_set_sahne_ve_kareler_kurulur_kare_baglanir(film, flux):
    _kaynak_yaz(film, "3b")
    calistir, komutlar = _runner()
    uyarilar = []
    assert oto._keyframes_yurut(film, calistir, [], uyarilar) is None
    alt = [args[0] for komut, args in komutlar if komut == "blender"]
    assert alt == ["set-kur", "sahne-kur", "kareler"]
    kareler = next(args for komut, args in komutlar if komut == "blender" and args[0] == "kareler")
    assert kareler[kareler.index("--shot") + 1] == "sc01_sh01"
    assert "--seed" in kareler
    assert flux == []
    plan = _plan(film)
    assert plan["keyframe"] == B3D_ILK
    assert plan["end_keyframe"] == B3D_SON
    assert plan["keyframe_kaynak"] == "otomatik"
    assert "sc01_sh02" not in json.dumps([args for _, args in komutlar])   # kod plani 3B'ye girmez


def test_3b_mekan_seti_varsa_yeniden_kurulmaz(film, flux):
    _kaynak_yaz(film, "3b")
    (film / "01_bible" / "referans" / "mekan").mkdir(parents=True)
    (film / "01_bible" / "referans" / "mekan" / "liman.blend").write_bytes(b"blend")
    calistir, komutlar = _runner()
    oto._keyframes_yurut(film, calistir, [], [])
    assert [args[0] for komut, args in komutlar if komut == "blender"] == ["sahne-kur", "kareler"]


def test_3b_basarisizsa_uyari_ve_flux_yedegi(film, flux):
    _kaynak_yaz(film, "3b")
    calistir, _ = _runner(kareler_rc=1)
    uyarilar = []
    assert oto._keyframes_yurut(film, calistir, [], uyarilar) is None
    assert flux == ["sc01_sh01"]
    assert _plan(film)["keyframe"] == FLUX_KARE
    assert any(u.startswith("[3b]") and "FLUX" in u for u in uyarilar)


def test_ikisi_kipinde_flux_aday_kalir_3b_kare_secilir(film, flux):
    _kaynak_yaz(film, "ikisi")
    calistir, komutlar = _runner()
    oto._keyframes_yurut(film, calistir, [], [])
    assert flux == ["sc01_sh01"]
    assert (film / FLUX_KARE).is_file()
    plan = _plan(film)
    assert plan["keyframe"] == B3D_ILK
    assert "keyframe_kontrol" not in plan       # FLUX karesinin denetimi 3B karesine tasinmaz
    assert "keyframe_denetim" not in plan


def test_ikisi_kipinde_3b_basarisizsa_flux_karesi_kalir(film, flux):
    _kaynak_yaz(film, "ikisi")
    calistir, _ = _runner(kareler_rc=1)
    uyarilar = []
    oto._keyframes_yurut(film, calistir, [], uyarilar)
    assert flux == ["sc01_sh01"]
    assert _plan(film)["keyframe"] == FLUX_KARE
    assert any(u.startswith("[3b]") for u in uyarilar)


def test_prova_3b_komutlarini_gosterir(film):
    _kaynak_yaz(film, "3b")
    prova = oto._durak1_prova_komutlari(film, "keyframes", "bekliyor")
    assert [args[0] for komut, args in prova if komut == "blender"] == ["set-kur", "sahne-kur", "kareler"]
    _kaynak_yaz(film, "ikisi")
    prova = oto._durak1_prova_komutlari(film, "keyframes", "bekliyor")
    assert [k for k, _ in prova] == ["gorsel", "blender", "blender", "blender"]


def test_pilot_onizleme_sec_olayi_yazar_ve_durumda_doner(film):
    (film / "onaylar.json").write_text(json.dumps({"kip": "otomatik", "onaylar": {"x": {"not": "ok"}}}), encoding="utf-8")
    pilot.olay_isle(film, "onizleme_sec", {"onizleme": "ikisi"})
    onaylar = json.loads((film / "onaylar.json").read_text(encoding="utf-8"))
    assert onaylar["onizleme"] == "ikisi"
    assert onaylar["kip"] == "otomatik"
    assert onaylar["onaylar"]["x"]["not"] == "ok"
    assert oto.onizleme_kaynagi(film) == "ikisi"
    assert pilot.durum(film)["onizleme"] == "ikisi"


def test_pilot_onizleme_sec_gecersiz_deger_hata(film):
    with pytest.raises(ValueError):
        pilot.olay_isle(film, "onizleme_sec", {"onizleme": "hibrit"})
    assert oto.onizleme_kaynagi(film) == "flux"
