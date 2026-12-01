"""Yonetmen KILIT 1'i (storyboard onayini) kaldirinca pilot `--kaynak otomatik` ile onayi geri YAZMAZ ve cekime gecmez.
Kayit: 00_brief/kilit_gecmisi.json (Studio DELETE /approvals/storyboard yazar; yeniden onay anahtari siler)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import oto  # noqa: E402
from test_oto import _seed_film  # noqa: E402
from test_oto_adim_onay_korumasi import _storyboard_kosusu  # noqa: E402


def _kaldir(film):
    (film / "00_brief").mkdir(parents=True, exist_ok=True)
    (film / "00_brief" / "kilit_gecmisi.json").write_text(
        json.dumps({"kilit_1": {"kaldirildi": "2026-12-01T10:00:00"}}), encoding="utf-8")


def _otomatik_onaylar(calls):
    return [a for k, a in calls if k == "onay" and a and a[0] == "ver" and "storyboard" in a and "otomatik" in a]


def _durak2_filmi(tmp_path):
    film = _seed_film(tmp_path, h3_ok=True)
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    sl["shots"] = [{"id": "sc01_sh01", "engine": "h3", "duration_s": 4.0}]
    (film / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")
    (film / "03_previz" / "storyboard_p1.png").write_bytes(b"tahta")
    return film


def _kos(film):
    calls = []

    def run(komut, args):
        calls.append((komut, list(args)))
        return 0, "ok", ""

    rc, rapor = oto.baslat(film, durak=2, calistir=run, katman="taslak", mlx_bosalt_fn=lambda: None)
    return rc, rapor, calls


def test_durak2_kaldirilan_kilit_onay_yazmaz_cekim_yapmaz(tmp_path):
    film = _durak2_filmi(tmp_path)
    _kaldir(film)
    rc, rapor, calls = _kos(film)
    assert rc == 0
    assert _otomatik_onaylar(calls) == []
    assert not [k for k, _ in calls if k == "cekim"]
    assert oto.KILIT1_UYARI in rapor["uyarilar"]
    assert oto._oto_oku(film)["durum"] == "duraklatildi"


def test_durak2_ikinci_baslatma_onay_sayilmaz(tmp_path):
    film = _durak2_filmi(tmp_path)
    _kaldir(film)
    _kos(film)
    _, _, calls = _kos(film)
    assert _otomatik_onaylar(calls) == [] and not [k for k, _ in calls if k == "cekim"]


def test_durak2_kaldirilmamis_kilit_eski_davranis(tmp_path):
    film = _durak2_filmi(tmp_path)
    rc, rapor, calls = _kos(film)
    assert len(_otomatik_onaylar(calls)) == 1
    assert [k for k, _ in calls if k == "cekim"]
    assert oto.KILIT1_UYARI not in rapor.get("uyarilar", [])


def test_durak2_yeniden_onaylaninca_ilerler(tmp_path):
    film = _durak2_filmi(tmp_path)
    (film / "00_brief").mkdir(parents=True, exist_ok=True)
    (film / "00_brief" / "kilit_gecmisi.json").write_text("{}", encoding="utf-8")      # yeniden onay anahtari sildi
    (film / "onaylar.json").write_text(json.dumps({"onaylar": {"storyboard": {"ozet": "x", "kaynak": "yonetmen"}}}),
                                       encoding="utf-8")
    rc, rapor, calls = _kos(film)
    assert _otomatik_onaylar(calls) == []
    assert [k for k, _ in calls if k == "cekim"]


def test_durak1_storyboard_adimi_kaldirilan_kilidi_geri_yazmaz(tmp_path):
    from test_top_button_oto_fixes import _make_durak1_complete_film
    film = _make_durak1_complete_film(tmp_path)
    (film / "03_previz" / "storyboard_p01.png").unlink()
    _kaldir(film)
    calls, uyarilar = [], []

    def run(komut, args):
        calls.append((komut, list(args)))
        if komut == "storyboard" and args[0] == "tahta":
            (film / "03_previz" / "storyboard_p01.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        return 0, "ok", ""

    err = oto._durak1_adim_yurut(film, "storyboard_tahta", "bekliyor", run, [], uyarilar, otomatik_onay=True)
    assert err is None
    assert _otomatik_onaylar(calls) == []
    assert oto.KILIT1_UYARI in uyarilar


def test_durak1_kaldirilmamis_kilit_eski_davranis(tmp_path):
    err, calls = _storyboard_kosusu(tmp_path, otomatik_onay=True)
    assert err is None and len(_otomatik_onaylar(calls)) == 1


def test_durak1_baslat_storyboard_sonrasi_durur(tmp_path):
    from test_top_button_oto_fixes import _make_durak1_complete_film
    film = _make_durak1_complete_film(tmp_path)
    (film / "03_previz" / "storyboard_p01.png").unlink()
    _kaldir(film)
    calls = []

    def run(komut, args):
        calls.append((komut, list(args)))
        if komut == "storyboard" and args[0] == "tahta":
            (film / "03_previz" / "storyboard_p01.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        return 0, "ok", ""

    hedef = next(x for x in oto.durum_hesapla(film)["adimlar"] if x["durum"] != "tamam")
    assert hedef["id"] == "storyboard_tahta", hedef
    rc, rapor = oto.baslat(film, durak=1, calistir=run, referans_duraklat=False)
    assert rc == 0
    assert _otomatik_onaylar(calls) == []
    assert oto.KILIT1_UYARI in rapor["uyarilar"]
    assert oto._oto_oku(film)["durum"] == "duraklatildi"


# ---------------------------------------------------------------- tur 2: bozuk gecmis guvenli tarafta, durak 2 cekim oncesi her yol
def test_bozuk_gecmis_kaldirilmis_sayilir(tmp_path):
    film = _durak2_filmi(tmp_path)
    (film / "00_brief").mkdir(parents=True, exist_ok=True)
    (film / "00_brief" / "kilit_gecmisi.json").write_text("{bozuk", encoding="utf-8")
    rc, rapor, calls = _kos(film)
    assert rc == 0
    assert _otomatik_onaylar(calls) == [] and not [k for k, _ in calls if k == "cekim"]
    assert oto.KILIT1_BOZUK_UYARI in rapor["uyarilar"]
    assert oto._oto_oku(film)["durum"] == "duraklatildi"


def test_bicimi_bozuk_gecmis_de_kaldirilmis_sayilir(tmp_path):
    film = _durak2_filmi(tmp_path)
    (film / "00_brief").mkdir(parents=True, exist_ok=True)
    (film / "00_brief" / "kilit_gecmisi.json").write_text(json.dumps({"kilit_1": "evet"}), encoding="utf-8")
    _, rapor, calls = _kos(film)
    assert _otomatik_onaylar(calls) == [] and oto.KILIT1_BOZUK_UYARI in rapor["uyarilar"]


def test_kaldirilan_kilitte_kod_blender_ve_bitis_karesi_calismaz(tmp_path):
    film = _durak2_filmi(tmp_path)
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    sl["shots"] += [{"id": "sc01_sh02", "engine": "kod", "duration_s": 3.0},
                    {"id": "sc01_sh03", "engine": "blender", "duration_s": 3.0}]
    (film / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")
    _kaldir(film)
    rc, rapor, calls = _kos(film)
    assert rc == 0
    assert not [k for k, _ in calls if k in ("kod", "blender", "gorsel", "cekim")]
    assert oto.KILIT1_UYARI in rapor["uyarilar"]


def test_adim_otomatik_onay_kaldirilan_kilidi_geri_yazmaz(tmp_path):
    from test_oto_adim_onay_korumasi import _storyboard_adim_filmi
    film, runner, calls = _storyboard_adim_filmi(tmp_path)
    _kaldir(film)
    rc, rapor = oto.adim(film, onayla=True, otomatik_onay=True, calistir=runner)
    assert rc == 0
    assert any(k == "storyboard" and a[0] == "tahta" for k, a in calls)
    assert _otomatik_onaylar(calls) == []
    assert oto.KILIT1_UYARI in rapor["uyarilar"]


def test_kod_sirasinda_kaldirilan_kilit_h3_oncesi_yakalanir(tmp_path):
    film = _durak2_filmi(tmp_path)
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    sl["shots"].append({"id": "sc01_sh02", "engine": "kod", "duration_s": 3.0})
    (film / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")
    (film / "onaylar.json").write_text(json.dumps({"onaylar": {"storyboard": {"ozet": "x", "kaynak": "yonetmen"}}}),
                                       encoding="utf-8")
    calls = []

    def run(komut, args):
        calls.append((komut, list(args)))
        if komut == "kod" and "--yazi" not in args:          # yonetmen kod cekimi surerken KILIT 1'i kaldirdi
            (film / "onaylar.json").write_text(json.dumps({"onaylar": {}}), encoding="utf-8")
            _kaldir(film)
        return 0, "ok", ""

    rc, rapor = oto.baslat(film, durak=2, calistir=run, katman="taslak", mlx_bosalt_fn=lambda: None)
    assert rc == 0
    assert [k for k, _ in calls if k == "kod"]
    assert not [k for k, _ in calls if k == "cekim"] and _otomatik_onaylar(calls) == []
    assert oto.KILIT1_UYARI in rapor["uyarilar"]
