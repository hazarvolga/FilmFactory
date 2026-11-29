"""sinema-studyo 2.5.0 yaratici gramer uyarilari ve belge tutarliligi (GPU, model ve ag gerektirmez).

Gramer uyarilari (olcek merdiveni, coverage, izlenmemis secim, stres testi, deger degisimi) komut
durdurmaz; yalniz liste doner. Belge testleri: belgede gecen her `sinema.py <komut>` gercekten var.
"""
import csv
import re
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

import _gramer  # noqa: E402
import _ortak  # noqa: E402
import cekim_kuyrugu  # noqa: E402
import sinema  # noqa: E402

PAKET = SCRIPTS.parent


@pytest.fixture(autouse=True)
def bos_ayar(tmp_path, monkeypatch):
    monkeypatch.setenv("SINEMA_CONFIG", str(tmp_path / "yok.json"))


def _plan(pid, size, scene=1, **ek):
    return {"id": pid, "scene": scene, "size": size, **ek}


# ---------------------------------------------------------------- C1 olcek merdiveni
@pytest.mark.parametrize("metin, kademe", [
    ("Extreme close-up", 1), ("ECU", 1), ("Close-up", 2), ("CU", 2), ("Medium close-up", 3), ("MCU", 3),
    ("Medium shot", 4), ("MS", 4), ("Medium long shot", 5), ("cowboy shot", 5), ("Full shot", 6),
    ("Wide shot", 7), ("WS", 7), ("Extreme wide shot", 8), ("EWS", 8),
])
def test_olcek_metni_kademeye_cevrilir(metin, kademe):
    assert _gramer.olcek_kademesi(metin) == kademe


@pytest.mark.parametrize("metin", ["Insert", "Over-the-shoulder", "OTS medium", "Two-shot", "drone something", "", None])
def test_merdiven_disi_veya_bilinmeyen_olcek_sayilmaz(metin):
    assert _gramer.olcek_kademesi(metin) is None


def test_bir_kademelik_kesme_uyari_verir():
    uyari = _gramer.olcek_uyarilari([_plan("a", "Medium shot"), _plan("b", "Medium close-up")])
    assert len(uyari) == 1 and "a" in uyari[0] and "b" in uyari[0]


def test_iki_kademelik_kesme_gecer():
    assert _gramer.olcek_uyarilari([_plan("a", "Medium shot"), _plan("b", "Close-up")]) == []


def test_ayni_olcek_ardisik_planlar_uyari_verir():
    assert _gramer.olcek_uyarilari([_plan("a", "Wide shot"), _plan("b", "WS")])


def test_sahne_degisiminde_olcek_karsilastirilmaz():
    assert _gramer.olcek_uyarilari([_plan("a", "Medium shot", 1), _plan("b", "Medium shot", 2)]) == []


def test_merdiven_disi_plan_karsilastirmayi_bozmaz():
    planlar = [_plan("a", "Medium shot"), _plan("x", "Insert"), _plan("b", "Close-up")]
    assert _gramer.olcek_uyarilari(planlar) == []


def test_gerekceli_olcek_kabulu_uyariyi_susturur():
    planlar = [_plan("a", "Medium shot"), _plan("b", "Medium shot", olcek_kabul="bilincli jump cut")]
    assert _gramer.olcek_uyarilari(planlar) == []


# ---------------------------------------------------------------- C2 coverage
def test_cok_karakterli_sahnede_tepki_plani_yoksa_uyari():
    planlar = [_plan("a", "Wide shot", characters=["ayse", "ali"], coverage="master", beat="1"),
               _plan("b", "Medium shot", characters=["ayse"], coverage="two-shot", beat="1")]
    assert any("tepki" in u for u in _gramer.coverage_uyarilari(planlar))


def test_yakin_plan_coverage_uyariyi_giderir():
    planlar = [_plan("a", "Wide shot", characters=["ayse", "ali"], coverage="master", beat="1"),
               _plan("b", "Close-up", characters=["ali"], coverage="reaction", beat="2")]
    assert _gramer.coverage_uyarilari(planlar) == []


def test_bos_beat_alani_uyari_verir():
    assert any("beat" in u for u in _gramer.coverage_uyarilari([_plan("a", "Wide shot", coverage="master", beat="")]))


def test_coverage_alani_olmayan_eski_shotlist_uyari_almaz():
    assert _gramer.coverage_uyarilari([_plan("a", "Wide shot", characters=["ayse", "ali"])]) == []


def test_gerekceli_coverage_kabulu_uyariyi_susturur():
    planlar = [_plan("a", "Wide shot", characters=["ayse", "ali"], coverage="master", beat="1",
                     coverage_kabul="tek plan sahne")]
    assert _gramer.coverage_uyarilari(planlar) == []


# ---------------------------------------------------------------- C3 take kaydi
def test_yeni_take_log_izlendi_ve_hata_sinifi_sutunuyla_acilir(tmp_path):
    (tmp_path / "04_cekim").mkdir()
    cekim_kuyrugu.take_log_yaz(tmp_path, {"shot": "sc01_sh01", "take": "t1"})
    satir = _ortak.take_log(tmp_path)[0]
    assert "izlendi" in satir and "hata_sinifi" in satir


def test_eski_take_log_basligi_korunur_ve_satir_hizali_eklenir(tmp_path):
    (tmp_path / "04_cekim").mkdir()
    eski = ["zaman", "shot", "take", "karar", "not"]
    with open(tmp_path / "04_cekim" / "take-log.csv", "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([eski, ["z", "sc01_sh01", "t0", "SECILDI", ""]])
    cekim_kuyrugu.take_log_yaz(tmp_path, {"shot": "sc01_sh02", "take": "t1", "izlendi": "evet", "karar": ""})
    log = _ortak.take_log(tmp_path)
    assert list(log[1].keys()) == _ortak.LOG_SUTUN
    assert log[0]["shot"] == "sc01_sh01" and log[0]["take"] == "t0" and log[0]["karar"] == "SECILDI"
    assert log[1]["take"] == "t1" and log[1]["izlendi"] == "evet"


def test_izlenmeden_secilen_take_uyari_verir():
    assert _gramer.izlenmemis_secim_uyarilari([{"shot": "a", "take": "t", "karar": "SECILDI", "izlendi": ""}])


def test_izlenip_secilen_take_gecer():
    assert _gramer.izlenmemis_secim_uyarilari([{"shot": "a", "take": "t", "karar": "SECILDI", "izlendi": "evet"}]) == []


def test_izlendi_sutunu_olmayan_eski_kayit_uyari_almaz():
    assert _gramer.izlenmemis_secim_uyarilari([{"shot": "a", "take": "t", "karar": "SECILDI"}]) == []


# ---------------------------------------------------------------- C4 stres testi
def test_stres_testsiz_kilit_uyari_verir():
    assert any("ayse" in u for u in _gramer.stres_uyarilari({"characters": {"ayse": {"ref": "a.png"}}}))


def test_iki_stres_karesiyle_kilit_gecer():
    cont = {"characters": {"ayse": {"ref": "a.png", "stres": ["s1.png", "s2.png"]}}, "locations": {}}
    assert _gramer.stres_uyarilari(cont) == []


def test_referansi_olmayan_kayit_stres_uyarisi_almaz():
    assert _gramer.stres_uyarilari({"characters": {"ayse": {"lock": "tarif"}}}) == []


# ---------------------------------------------------------------- C5 deger degisimi
SAHNE = "- Scene number: {no}\n- Slugline: INT. ODA\n- Entering value: {giris}\n- Turn: x\n- Exiting value: {cikis}\n"


def test_deger_degisimi_bos_sahne_uyari_verir():
    uyari = _gramer.deger_degisimi_uyarilari(SAHNE.format(no=1, giris="umut", cikis=""))
    assert len(uyari) == 1 and "1" in uyari[0]


def test_giris_ve_cikis_degeri_ayni_sahne_uyari_verir():
    assert _gramer.deger_degisimi_uyarilari(SAHNE.format(no=2, giris="korku", cikis="Korku"))


def test_degeri_degisen_sahneler_gecer():
    metin = SAHNE.format(no=1, giris="umut", cikis="kayip") + "\n" + SAHNE.format(no=2, giris="kayip", cikis="karar")
    assert _gramer.deger_degisimi_uyarilari(metin) == []


def test_bos_sablon_sahnesi_uyari_almaz():
    assert _gramer.deger_degisimi_uyarilari("- Scene number:\n- Entering value:\n- Exiting value:\n") == []


# ---------------------------------------------------------------- belge tutarliligi (B grubu)
def _belgeler():
    yollar = [PAKET / "SKILL.md", PAKET / "README.md", *sorted((PAKET / "references").glob("*.md"))]
    kok = PAKET.parent.parent
    yollar += [p for p in (kok / "CLAUDE.md", kok / "AGENTS.md", kok / "README.md") if p.exists()]
    return yollar


@pytest.mark.parametrize("belge", _belgeler(), ids=lambda p: p.name)
def test_belgede_gecen_sinema_komutlari_gercekten_var(belge):
    metin = belge.read_text(encoding="utf-8")
    gecen = set(re.findall(r"sinema\.py\"?[ \t]+([a-z_]+)\b", metin))
    bilinmeyen = gecen - set(sinema.KOMUT) - {"yardim", "surum"}
    assert not bilinmeyen, f"{belge.name}: olmayan komut(lar): {sorted(bilinmeyen)}"


@pytest.mark.parametrize("belge", _belgeler(), ids=lambda p: p.name)
def test_belgeler_olmayan_image_generator_aracini_anmaz(belge):
    assert "image-generator" not in belge.read_text(encoding="utf-8")


def test_kilit_cozunurluk_tablosu_kodla_ayni():
    metin = (PAKET / "references" / "ogrenilenler.md").read_text(encoding="utf-8")
    for oran in ("16:9", "21:9", "9:16"):
        w, h = cekim_kuyrugu.katman_coz("kilit", oran)["w"], cekim_kuyrugu.katman_coz("kilit", oran)["h"]
        assert f"{w}x{h}" in metin, f"ogrenilenler.md kilit {oran} = {w}x{h} yazmali"


# ---------------------------------------------------------------- 2.6 ses baglantisi ve karmasiklik
def _darbe_filmi(tmp_path, katmanlar, ses_kaynagi=None):
    """2.6 film: 'a' plani darbe karti (an sn 2.0), 24 fps tek klip; mix.json verilen katmanlarla."""
    from yardimci import DARBE, _film26, _kartla
    film = _film26(tmp_path, ["a"])
    alanlar = {**DARBE, "an": {"take": "t1", "kare": 48, "sn": 2.0}}
    if ses_kaynagi:
        alanlar["ses_kaynagi"] = ses_kaynagi
    _kartla(film, "a", alanlar)
    _ortak.json_yaz(film / "05_kurgu" / "edit.json", {"fps": 24, "klipler": [{"shot": "a", "giris": 0, "cikis": 96}]})
    _ortak.json_yaz(film / "06_ses" / "mix" / "mix.json", {"katmanlar": katmanlar})
    return film


def _asil_an_katmani(at):
    return {"file": "x.wav", "at": at, "shot": "a", "olay": "asil_an"}


def test_ses_olayi_katmani_olmayan_plan_uyari_alir(tmp_path):
    assert any("a" in u for u in _gramer.ses_olayi_uyarilari(_darbe_filmi(tmp_path, katmanlar=[])))


def test_ana_oturan_ses_gecer(tmp_path):
    film = _darbe_filmi(tmp_path, katmanlar=[_asil_an_katmani(1.75)])
    assert _gramer.ses_olayi_uyarilari(film) == []


def test_uc_kare_kayan_ses_uyari_alir(tmp_path):
    film = _darbe_filmi(tmp_path, katmanlar=[_asil_an_katmani(1.90)])
    uyari = _gramer.ses_olayi_uyarilari(film)
    assert uyari and "1.75" in uyari[0] and "1.90" in uyari[0]


def test_klibin_kendi_sesini_kullanan_plan_uyari_almaz(tmp_path):
    assert _gramer.ses_olayi_uyarilari(_darbe_filmi(tmp_path, katmanlar=[], ses_kaynagi="klip")) == []


def test_mix_json_yoksa_ses_uyarisi_yok(tmp_path):
    film = _darbe_filmi(tmp_path, katmanlar=[])
    (film / "06_ses" / "mix" / "mix.json").unlink()
    assert _gramer.ses_olayi_uyarilari(film) == []


def test_edit_json_yoksa_yalniz_varlik_denetlenir(tmp_path):
    film = _darbe_filmi(tmp_path, katmanlar=[_asil_an_katmani(9.0)])
    (film / "05_kurgu" / "edit.json").unlink()
    assert _gramer.ses_olayi_uyarilari(film) == []


def test_klip_giris_kadrajini_beklenen_zamana_katar(tmp_path):
    film = _darbe_filmi(tmp_path, katmanlar=[_asil_an_katmani(0.75)])
    _ortak.json_yaz(film / "05_kurgu" / "edit.json", {"fps": 24, "klipler": [{"shot": "a", "giris": 24, "cikis": 120}]})
    assert _gramer.ses_olayi_uyarilari(film) == []   # 0 + 2.0 - 1.0 - 0.25


def test_bilinmeyen_plan_turu_cokmez(tmp_path):
    film = _darbe_filmi(tmp_path, katmanlar=[_asil_an_katmani(2.0)])
    yol = film / "03_previz" / "shotlist.json"
    veri = _ortak.json_oku(yol)
    veri["shots"][0]["niyet"]["plan_turu"] = "yok_boyle_bir_tur"
    _ortak.json_yaz(yol, veri)
    assert _gramer.ses_olayi_uyarilari(film) == []   # jcut 0


def test_film_uyarilari_ses_ve_karmasikligi_toplar(tmp_path):
    film = _darbe_filmi(tmp_path, katmanlar=[])
    yol = film / "03_previz" / "shotlist.json"
    veri = _ortak.json_oku(yol)
    veri["shots"][0]["move"] = "slow orbit while craning down"
    _ortak.json_yaz(yol, veri)
    metin = "\n".join(_gramer.film_uyarilari(film, stres=False))
    assert "ses" in metin and "kamera hareketi" in metin


def test_iki_kamera_hareketi_uyari_verir():
    uyari = _gramer.karmasiklik_uyarilari([{"id": "a", "move": "slow orbit while craning down"}])
    assert len(uyari) == 1 and "a" in uyari[0] and "orbit" in uyari[0] and "cran" in uyari[0]


def test_tek_kamera_hareketi_gecer():
    assert _gramer.karmasiklik_uyarilari([{"id": "a", "move": "slow dolly in"}]) == []


def test_ayni_gruptan_iki_kok_tek_hareket_sayilir():
    assert _gramer.karmasiklik_uyarilari([{"id": "a", "move": "slow dolly push in"}]) == []


def test_kelime_icinde_gecen_kok_sayilmaz():
    assert _gramer.karmasiklik_uyarilari([{"id": "a", "move": "camera slowly expanding the view while we march"}]) == []


def test_tek_pan_bir_grup_sayilir():
    assert _gramer.karmasiklik_uyarilari([{"id": "a", "move": "slow pan right"}]) == []
    assert _gramer.karmasiklik_uyarilari([{"id": "a", "move": "slow panning right then tilt up"}])


def test_karmasiklik_kabul_uyariyi_susturur():
    plan = {"id": "a", "move": "orbit and crane", "karmasiklik_kabul": "bilincli"}
    assert _gramer.karmasiklik_uyarilari([plan]) == []
