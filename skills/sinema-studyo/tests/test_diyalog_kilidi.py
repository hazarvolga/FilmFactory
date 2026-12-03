"""P2 diyalog ses kilidi + zamanlama on kontrolu."""
import json

import pytest

import _diyalog_kilidi as dk


def _film(tmp_path, vo, shots, sureler):
    (tmp_path / "06_ses" / "vo").mkdir(parents=True)
    (tmp_path / "03_previz").mkdir()
    for it in vo:
        (tmp_path / it["out"]).write_bytes(it["id"].encode() * 10)
    (tmp_path / "06_ses" / "sound.json").write_text(json.dumps({"items": vo}), encoding="utf-8")
    (tmp_path / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": shots}), encoding="utf-8")
    return tmp_path, (lambda yol: sureler[yol.name])


def _vo(vid, plan="sc01_sh01", konusan="C1"):
    return {"id": vid, "tur": "vo", "metin": "Merhaba.", "out": f"06_ses/vo/{vid}.wav", "plan": plan, "konusan": konusan}


def test_kilit_hash_ve_sureyi_yazar(tmp_path):
    film, sure = _film(tmp_path, [_vo("VO1")], [{"id": "sc01_sh01", "duration_s": 5, "characters": ["C1"]}], {"VO1.wav": 2.0})
    dk.kilitle(film, kaynak="yonetmen", sure_fn=sure)
    kayit = json.loads((film / "06_ses" / "diyalog_kilidi.json").read_text(encoding="utf-8"))
    vo1 = kayit["kilitler"]["VO1"]
    assert vo1["dosya"] == "06_ses/vo/VO1.wav"
    assert len(vo1["sha256"]) == 64
    assert (vo1["sure_s"], vo1["konusan"], vo1["plan"], vo1["onay_kaynagi"]) == (2.0, "C1", "sc01_sh01", "yonetmen")


def test_kilit_durumu_dosya_degisince_degisti_der(tmp_path):
    film, sure = _film(tmp_path, [_vo("VO1"), _vo("VO2")], [{"id": "sc01_sh01", "duration_s": 5}], {"VO1.wav": 1.0, "VO2.wav": 1.0})
    dk.kilitle(film, kaynak="yonetmen", sure_fn=sure, ids=["VO1"])
    assert dk.kilit_durumu(film) == {"VO1": "kilitli", "VO2": "kilitsiz"}
    (film / "06_ses" / "vo" / "VO1.wav").write_bytes(b"yeni kayit")
    assert dk.kilit_durumu(film)["VO1"] == "degisti"


def test_kaynaksiz_kilit_reddedilir(tmp_path):
    film, sure = _film(tmp_path, [_vo("VO1")], [], {"VO1.wav": 1.0})
    with pytest.raises(ValueError):
        dk.kilitle(film, kaynak="", sure_fn=sure)


@pytest.mark.parametrize("vo_sure,plan_sure,durum", [
    (3.0, 5.0, "sigar"),
    (5.1, 5.0, "sikisik"),
    (6.0, 5.0, "sigmaz"),
    (11.0, 12.0, "h3_tavani"),
])
def test_zamanlama_siniflari(tmp_path, vo_sure, plan_sure, durum):
    film, sure = _film(tmp_path, [_vo("VO1")], [{"id": "sc01_sh01", "duration_s": plan_sure, "characters": ["C1"]}],
                       {"VO1.wav": vo_sure})
    satir = dk.zamanlama(film, sure_fn=sure)["sc01_sh01"]
    assert satir["durum"] == durum
    if durum == "sikisik":
        assert satir["atempo"] == pytest.approx(5.1 / 5.0, abs=0.001)


def test_zamanlama_konusan_ve_arkadan_bakis_uyarir(tmp_path):
    film, sure = _film(tmp_path, [_vo("VO1", konusan="C9")],
                       [{"id": "sc01_sh01", "duration_s": 5, "characters": ["C1"], "gaze_direction": "seen from behind"}],
                       {"VO1.wav": 1.0})
    uyarilar = " ".join(dk.zamanlama(film, sure_fn=sure)["sc01_sh01"]["uyarilar"])
    assert "C9" in uyarilar
    assert "dudak senkronu gerekmez" in uyarilar


def test_on_kontrol_yalniz_sigmayan_secili_plani_engeller(tmp_path):
    film, sure = _film(tmp_path, [_vo("VO1"), _vo("VO2", plan="sc01_sh02")],
                       [{"id": "sc01_sh01", "duration_s": 2}, {"id": "sc01_sh02", "duration_s": 5}],
                       {"VO1.wav": 4.0, "VO2.wav": 1.0})
    assert "sc01_sh01" in dk.cekim_on_kontrol_sorunu(film, {"sc01_sh01", "sc01_sh02"}, sure_fn=sure)
    assert dk.cekim_on_kontrol_sorunu(film, {"sc01_sh02"}, sure_fn=sure) == ""


def test_vo_yoksa_on_kontrol_ve_kapi_bos(tmp_path):
    film, sure = _film(tmp_path, [], [{"id": "sc01_sh01", "duration_s": 2}], {})
    assert dk.cekim_on_kontrol_sorunu(film, {"sc01_sh01"}, sure_fn=sure) == ""
    assert dk.kapi_maddesi(film) is None


def test_kapi_maddesi_kilitsizde_uyari_kilitlide_ok(tmp_path):
    film, sure = _film(tmp_path, [_vo("VO1")], [{"id": "sc01_sh01", "duration_s": 5}], {"VO1.wav": 1.0})
    assert dk.kapi_maddesi(film)["durum"] == "uyari"
    dk.kilitle(film, kaynak="yonetmen", sure_fn=sure)
    assert dk.kapi_maddesi(film)["durum"] == "ok"


def test_dudak_degisen_kilitli_seste_engellenir(tmp_path):
    film, sure = _film(tmp_path, [_vo("VO1")], [], {"VO1.wav": 1.0})
    dk.kilitle(film, kaynak="yonetmen", sure_fn=sure)
    ses = film / "06_ses" / "vo" / "VO1.wav"
    assert dk.dudak_sorunu(film, ses) == ""
    ses.write_bytes(b"degisti")
    assert "VO1" in dk.dudak_sorunu(film, ses)
    assert dk.dudak_sorunu(film, film / "06_ses" / "baska.wav") == ""


# ---------------------------------------------------------------- baglantilar
def test_uretim_kapisina_diyalog_maddesi_eklenir(tmp_path):
    import _uretim_kapilari
    film, _ = _film(tmp_path, [_vo("VO1")], [{"id": "sc01_sh01", "duration_s": 5}], {"VO1.wav": 1.0})
    kapi = _uretim_kapilari._production_gate(film, {"shots": [{"id": "sc01_sh01", "engine": "kod"}]})
    madde = next(m for m in kapi["maddeler"] if m["id"] == "diyalog_kilidi")
    assert madde["durum"] == "uyari"


def test_uretim_kapisinda_vo_yoksa_diyalog_maddesi_yok(tmp_path):
    import _uretim_kapilari
    film, _ = _film(tmp_path, [], [{"id": "sc01_sh01", "duration_s": 5}], {})
    kapi = _uretim_kapilari._production_gate(film, {"shots": [{"id": "sc01_sh01", "engine": "kod"}]})
    assert all(m["id"] != "diyalog_kilidi" for m in kapi["maddeler"])


def test_cekim_diyalog_kapisi_sigmayan_planda_cikis_3(tmp_path, monkeypatch):
    import cekim_kuyrugu
    monkeypatch.setattr(dk, "cekim_on_kontrol_sorunu", lambda film, secili: "diyalog plana sigmiyor: sc01_sh01")
    with pytest.raises(SystemExit) as e:
        cekim_kuyrugu.diyalog_kapisi(tmp_path, {"sc01_sh01"}, dry_run=False, atla=None)
    assert e.value.code == 3


def test_cekim_diyalog_kapisi_gerekceyle_gecilir_ve_kaydedilir(tmp_path, monkeypatch, capsys):
    import cekim_kuyrugu
    monkeypatch.setattr(dk, "cekim_on_kontrol_sorunu", lambda film, secili: "diyalog plana sigmiyor: sc01_sh01")
    cekim_kuyrugu.diyalog_kapisi(tmp_path, {"sc01_sh01"}, dry_run=False, atla="sahnede ses sonra kisaltilacak")
    kayit = json.loads((tmp_path / "06_ses" / "diyalog_kilidi.json").read_text(encoding="utf-8"))
    assert kayit["atlamalar"][-1]["gerekce"] == "sahnede ses sonra kisaltilacak"
    assert "sc01_sh01" in kayit["atlamalar"][-1]["sorun"]


def test_cekim_diyalog_kapisi_dry_run_yalniz_uyarir(tmp_path, monkeypatch, capsys):
    import cekim_kuyrugu
    monkeypatch.setattr(dk, "cekim_on_kontrol_sorunu", lambda film, secili: "diyalog plana sigmiyor: sc01_sh01")
    cekim_kuyrugu.diyalog_kapisi(tmp_path, {"sc01_sh01"}, dry_run=True, atla=None)
    assert "DIYALOG" in capsys.readouterr().err


def test_ses_kilitle_komutu_kaynak_ister_ve_yazar(tmp_path, monkeypatch):
    import ses
    film, sure = _film(tmp_path, [_vo("VO1")], [], {"VO1.wav": 1.5})
    monkeypatch.setattr(dk._ortak, "ffprobe_sure", sure)
    with pytest.raises(SystemExit):
        ses.main_args(["kilitle", str(film)])
    ses.main_args(["kilitle", str(film), "--kaynak", "yonetmen"])
    assert dk.kilit_durumu(film) == {"VO1": "kilitli"}


def test_ses_dudak_degisen_kilitli_seste_durur(tmp_path):
    import ses
    film, sure = _film(tmp_path, [_vo("VO1")], [], {"VO1.wav": 1.0})
    dk.kilitle(film, kaynak="yonetmen", sure_fn=sure)
    vo = film / "06_ses" / "vo" / "VO1.wav"
    vo.write_bytes(b"degisti")
    with pytest.raises(SystemExit):
        ses.main_args(["dudak", str(film / "v.mp4"), "--ses", str(vo), "-o", str(film / "o.mp4"), "--dry-run"])


def test_dublaj_dudak_kilitli_kaynak_degistiyse_durur(tmp_path, monkeypatch):
    import dublaj
    film, sure = _film(tmp_path, [_vo("VO1")], [], {"VO1.wav": 1.0})
    dk.kilitle(film, kaynak="yonetmen", sure_fn=sure)
    (film / "06_ses" / "vo" / "VO1.wav").write_bytes(b"degisti")
    monkeypatch.setattr(dublaj._ortak, "film_yolu", lambda arg: film)
    with pytest.raises(SystemExit) as e:
        dublaj.k_dudak(type("A", (), {"film": str(film), "dil": "en", "dry_run": True})())
    assert e.value.code == 3


def test_kimliksiz_kilit_degismis_vo_yu_yeniden_kilitlemez(tmp_path):
    film, sure = _film(tmp_path, [_vo("VO1"), _vo("VO2")], [{"id": "sc01_sh01", "duration_s": 5}], {"VO1.wav": 1.0, "VO2.wav": 1.0})
    dk.kilitle(film, kaynak="yonetmen", sure_fn=sure, ids=["VO1"])
    (film / "06_ses" / "vo" / "VO1.wav").write_bytes(b"yeni kayit")
    assert dk.kilitle(film, kaynak="yonetmen", sure_fn=sure) == ["VO2"]
    assert dk.kilit_durumu(film)["VO1"] == "degisti"
    assert dk.kilitle(film, kaynak="yonetmen", sure_fn=sure, ids=["VO1"]) == ["VO1"]
