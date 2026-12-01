"""Plan gecislerinde kamera/acı atlamasi: kare benzerligiyle eslesen kesme ve giris noktasi."""
import sys
from pathlib import Path

import numpy as np

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _gecis  # noqa: E402


def _kare(deger):
    return np.full((36, 64), deger, dtype=np.float32)


def test_en_iyi_gecis_benzer_kareleri_bulur():
    # A klibi 0.0'dan 0.4'e yukselir (kamera uzaklasir). B klibi 0.3'ten baslar ve 0.0'a iner.
    a = [_kare(0.4 * i / 39) for i in range(40)]
    b = [_kare(0.3 - 0.3 * j / 40) for j in range(40)]
    s = _gecis.en_iyi_gecis(a, b, fps=24, min_kalan_sn=1.0)
    assert s["cikis"] >= 24 and s["skor"] < 1e-4             # A'nin 0.3'e en yakin karesi (~29), 1 sn kuralini saglar
    assert abs(a[s["cikis"] - 1][0, 0] - b[s["giris"]][0, 0]) < 0.02
    assert s["onceki_skor"] > 0.005 > s["skor"]


def test_uygun_gecis_degismez_ve_sert_gecis_isaretlenir():
    ayni = [_kare(0.5)] * 30
    plan = _gecis.karar(_gecis.en_iyi_gecis(ayni, ayni, fps=24), n_a=30)
    assert plan["uygulandi"] is False and plan["sert"] is False   # zaten kesintisiz
    siyah, beyaz = [_kare(0.0)] * 30, [_kare(1.0)] * 30
    plan = _gecis.karar(_gecis.en_iyi_gecis(siyah, beyaz, fps=24), n_a=30)
    assert plan["uygulandi"] is False and plan["sert"] is True    # iyilestirilemez: uyari


def test_min_kalan_sure_asilmaz():
    a = [_kare(i / 60) for i in range(60)]
    b = [_kare(0.0)] * 60
    s = _gecis.en_iyi_gecis(a, b, fps=24, min_kalan_sn=1.0)
    assert s["cikis"] >= 24


def _video(yol, degerler):
    import cv2
    w = cv2.VideoWriter(str(yol), cv2.VideoWriter_fourcc(*"mp4v"), 24, (128, 72))
    for d in degerler:
        w.write(np.full((72, 128, 3), int(d * 255), dtype=np.uint8))
    w.release()


def test_planla_ve_uygula_klip_giris_cikisini_yazar_ve_rapor_verir(tmp_path):
    _video(tmp_path / "a.mp4", [0.4 * i / 39 for i in range(40)])
    _video(tmp_path / "b.mp4", [0.3 - 0.3 * j / 40 for j in range(40)])
    _video(tmp_path / "c.mp4", [0.0075] * 40)
    klipler = [{"shot": "a", "take": "a.mp4"}, {"shot": "b", "take": "b.mp4"}, {"shot": "c", "take": "c.mp4"}]
    yeni, rapor = _gecis.planla_ve_uygula(tmp_path, klipler, 24)
    assert yeni[0]["cikis"] < 40 and yeni[1].get("giris", 0) >= 0
    assert rapor[0]["uygulandi"] is True and rapor[0]["skor"] < rapor[0]["onceki_skor"]
    assert rapor[1]["uygulandi"] is False and rapor[1]["sert"] is False   # b'nin sonu c'nin basiyla ayni
    assert klipler[0] == {"shot": "a", "take": "a.mp4"}                    # girdi degismez


# ---- Plan basina gecis secimi (kesme / dissolve / otomatik): acik tercih otomatik kirpma ve eslestirmeyi DEVRE DISI birakir ----
def _gecis_filmi(tmp_path, ikinci_gecis=None, ucuncu=False):
    import json

    import oto
    film = tmp_path / "film"
    (film / "04_cekim" / "takes").mkdir(parents=True)
    (film / "03_previz").mkdir(parents=True)
    a = [0.4 * i / 39 for i in range(40)]                  # A: 0 -> 0.4 yukselir (kamera uzaklasir)
    b = [0.3 - 0.3 * j / 40 for j in range(40)]            # B: 0.3'ten baslar; A'nin sonuyla eslesme ARANIRSA kirpilir
    _video(film / "04_cekim" / "takes" / "a.mp4", a)
    _video(film / "04_cekim" / "takes" / "b.mp4", b)
    shots = [{"id": "s1", "engine": "blender"}, {"id": "s2", "engine": "blender", **({"gecis": ikinci_gecis} if ikinci_gecis else {})}]
    klipler = [{"shot": "s1", "take": "04_cekim/takes/a.mp4"}, {"shot": "s2", "take": "04_cekim/takes/b.mp4"}]
    if ucuncu:
        _video(film / "04_cekim" / "takes" / "c.mp4", [0.4 * i / 39 for i in range(40)])
        shots.append({"id": "s3", "engine": "blender", "gecis": "kesme"})
        klipler.append({"shot": "s3", "take": "04_cekim/takes/c.mp4"})
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"fps": 24, "shots": shots}), encoding="utf-8")
    return oto, film, klipler


def _toplam_kare(klipler, tam=40):
    return sum(int(k.get("cikis", tam)) - int(k.get("giris", 0)) for k in klipler)


def test_otomatik_gecis_eslesen_kareye_gore_kirpar_koruma_testinin_yanlis_yesil_olmadigini_kanitlar(tmp_path):
    oto, film, klipler = _gecis_filmi(tmp_path)
    yeni = oto._gecisleri_esle(film, klipler, 24)
    assert _toplam_kare(yeni) < 80                          # otomatik eslestirme gercekten kirpiyor


def test_acik_kesme_secimi_otomatik_kirpma_yapmaz_sureyi_korur(tmp_path):
    oto, film, klipler = _gecis_filmi(tmp_path, ikinci_gecis="kesme")
    yeni = oto._gecisleri_esle(film, klipler, 24)
    assert _toplam_kare(yeni) == 80
    assert all("giris" not in k and "cikis" not in k for k in yeni)
    assert "gecis" not in yeni[1]
    import json
    rapor = json.loads((film / "05_kurgu" / "gecis.json").read_text(encoding="utf-8"))["gecisler"]
    assert rapor[0]["elle"] == "kesme" and rapor[0]["uygulandi"] is False and rapor[0]["sert"] is False
    # olculmeyen alanlar sahte 0 degil null: "skor 0, kesme karesi 0" diye yanlis olcum raporlanmaz
    assert rapor[0]["skor"] is None and rapor[0]["onceki_skor"] is None
    assert rapor[0]["kesme_kare"] is None and rapor[0]["giris_kare"] is None


def test_acik_dissolve_secimi_de_kirpmaz_ve_yumusak_gecis_ekler(tmp_path):
    oto, film, klipler = _gecis_filmi(tmp_path, ikinci_gecis="dissolve")
    yeni = oto._gecisleri_esle(film, klipler, 24)
    assert _toplam_kare(yeni) == 80
    assert yeni[1]["gecis"] == "dissolve" and yeni[1]["gecis_sn"] == 0.25


def test_gecis_secimi_cift_basina_uygulanir_karma_filmde_otomatik_cift_kirpilmaya_devam_eder(tmp_path):
    oto, film, klipler = _gecis_filmi(tmp_path, ikinci_gecis=None, ucuncu=True)
    yeni = oto._gecisleri_esle(film, klipler, 24)
    assert _toplam_kare(yeni) < 120                         # s1->s2 otomatik: kirpildi
    assert "giris" not in yeni[2] and "cikis" not in yeni[2]   # s2->s3 acik kesme: s3 dokunulmadi


def test_kesme_secilen_planda_gorunum_atlamasi_uyarisi_yazilmaz(tmp_path):
    oto, film, klipler = _gecis_filmi(tmp_path, ikinci_gecis="kesme")
    oto._gecisleri_esle(film, klipler, 24)
    uyarilar = []
    oto._gecis_uyarilari(film, uyarilar)
    assert uyarilar == []


def test_olculmeyen_alanlar_diske_json_null_olarak_yazilir_ve_tuketiciler_null_ile_calisir(tmp_path):
    import json
    oto, film, klipler = _gecis_filmi(tmp_path, ikinci_gecis="kesme", ucuncu=True)
    oto._gecisleri_esle(film, klipler, 24)
    ham = (film / "05_kurgu" / "gecis.json").read_text(encoding="utf-8")
    assert '"skor": null' in ham and '"kesme_kare": null' in ham
    uyarilar = []
    oto._gecis_uyarilari(film, uyarilar)                         # null skorlu kayitlarla hata vermez
    assert uyarilar == []
    # karma rapor: olculmus sert gecis uyari verir, null'lu acik tercih vermez
    yol = film / "05_kurgu" / "gecis.json"
    veri = json.loads(ham)
    veri["gecisler"].append({"kimden": "s2", "kime": "s3", "skor": 0.05, "onceki_skor": 0.05, "uygulandi": False, "sert": True})
    yol.write_text(json.dumps(veri), encoding="utf-8")
    uyarilar = []
    oto._gecis_uyarilari(film, uyarilar)
    assert len(uyarilar) == 1 and "s2 -> s3" in uyarilar[0]


def _okuyucu(tmp_path, gecisler):
    """GUI kurgu ozeti okuyucusu (`_brief_kurgu_onerileri`) gecis.json null'lu kayitlarla."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
    from gui.backend.readers.production import _brief_kurgu_onerileri
    (tmp_path / "00_brief").mkdir(exist_ok=True)
    (tmp_path / "00_brief" / "brief.md").write_text("- Sure hedefi: 10 sn\n- Ton / duygu: sakin\n", encoding="utf-8")
    return _brief_kurgu_onerileri(tmp_path, {}, {"gecisler": gecisler})


def test_gui_ozeti_null_skorlu_acik_kesme_kaydini_sert_saymaz_ve_elle_secimi_soyler(tmp_path):
    oz = _okuyucu(tmp_path, [{"kimden": "a", "kime": "b", "skor": None, "onceki_skor": None, "uygulandi": False, "sert": False, "elle": "kesme"}])
    assert oz["sert_gecis_sayisi"] == 0
    assert "elle" in oz["gecis_onerisi"].lower() and "kesme" in oz["gecis_onerisi"].lower()
    assert "uyumu yuksek" not in oz["gecis_onerisi"].lower() and "uyumu yüksek" not in oz["gecis_onerisi"].lower()


def test_gui_ozeti_olculmus_sert_gecisi_sayar_otomatik_dissolve_yazar(tmp_path):
    oz = _okuyucu(tmp_path, [{"kimden": "a", "kime": "b", "skor": 0.04, "onceki_skor": 0.04, "uygulandi": False, "sert": True}])
    assert oz["sert_gecis_sayisi"] == 1 and "Dissolve" in oz["gecis_onerisi"]


def test_gui_ozeti_hic_gecis_yoksa_eski_metin_korunur(tmp_path):
    assert "açı uyumu yüksek" in _okuyucu(tmp_path, [])["gecis_onerisi"]
