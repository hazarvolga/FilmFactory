"""P4 uzun metraj: kalici sekans kimligi, sekans paketi (shard), uzak sureklilik, tamamlanma denetimi."""
import csv
import json

import pytest

import _uzun_metraj as um


def _yaz(yol, veri):
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps(veri, ensure_ascii=False), encoding="utf-8")


SAHNELER = [
    {"id": "S1", "no": 1, "perde": "I", "baslik": "Liman", "sure_sn": 20, "karakterler": ["C1"], "mekan": "L1", "planlar": ["sc01_sh01"]},
    {"id": "S2", "no": 2, "perde": "I", "baslik": "Kavga", "sure_sn": 30, "karakterler": ["C1", "C2"], "mekan": "L1", "planlar": ["sc02_sh01"]},
    {"id": "S3", "no": 3, "perde": "IIA", "baslik": "Kacis", "sure_sn": 25, "karakterler": ["C2"], "mekan": "L2", "planlar": ["sc03_sh01"]},
    {"id": "S4", "no": 4, "perde": "", "baslik": "Kapanis", "sure_sn": 10, "karakterler": [], "mekan": "L2", "planlar": []},
]
CONT = {"characters": {"C1": {"ad": "Ada"}, "C2": {"ad": "Bora"}, "C3": {"ad": "Cem"}},
        "locations": {"L1": {"ad": "Liman"}, "L2": {"ad": "Tunel"}}}
SHOTS = [{"id": "sc01_sh01", "scene": 1, "duration_s": 20}, {"id": "sc02_sh01", "scene": 2, "duration_s": 30},
         {"id": "sc03_sh01", "scene": 3, "duration_s": 25}]


@pytest.fixture
def film(tmp_path):
    _yaz(tmp_path / "02_senaryo" / "senaryo.json", {"sahneler": SAHNELER})
    _yaz(tmp_path / "continuity.json", CONT)
    _yaz(tmp_path / "03_previz" / "shotlist.json", {"shots": SHOTS})
    return tmp_path


def test_sekans_kimligi_perdeden_kalici_turer():
    assert um.sekans_kimligi("IIA") == "SEQ-IIA"
    assert um.sekans_kimligi(" perde 2 ") == "SEQ-PERDE-2"
    assert um.sekans_kimligi("") == um.PERDESIZ


def test_sekanslar_perde_sirasiyla_ve_perdesiz_sonda(film):
    seq = um.sekanslar(film)
    assert [s["id"] for s in seq] == ["SEQ-I", "SEQ-IIA", um.PERDESIZ]
    assert seq[0]["sahneler"] == ["S1", "S2"] and seq[0]["sure_s"] == 50
    assert seq[0]["planlar"] == ["sc01_sh01", "sc02_sh01"]


def test_shard_yalniz_gecen_kimlikleri_ve_onceki_kapanisi_tasir(film):
    paket = um.shard(film, "SEQ-IIA")
    assert [s["id"] for s in paket["sahneler"]] == ["S3"]
    assert [p["id"] for p in paket["planlar"]] == ["sc03_sh01"]
    assert set(paket["kimlikler"]["characters"]) == {"C2"}
    assert set(paket["kimlikler"]["locations"]) == {"L2"}
    assert paket["onceki_kapanis"]["sekans"] == "SEQ-I"
    assert paket["onceki_kapanis"]["son_sahne"] == "S2"
    assert paket["onceki_kapanis"]["son_plan"] == "sc02_sh01"


def test_shard_ilk_sekansta_onceki_kapanis_yok(film):
    assert um.shard(film, "SEQ-I")["onceki_kapanis"] is None


def test_shard_bilinmeyen_sekans_hata(film):
    with pytest.raises(KeyError):
        um.shard(film, "SEQ-YOK-BOYLE")


def test_uzak_sureklilik_ayni_alanda_cakisan_durum_celiski(film):
    cont = {**CONT, "durumlar": [
        {"id": "D1", "kimlik": "characters.C1", "alan": "kostum", "durum": "kirmizi palto", "bas": 1, "bit": 2},
        {"id": "D2", "kimlik": "characters.C1", "alan": "kostum", "durum": "mavi ceket", "bas": 2, "bit": None},
        {"id": "D3", "kimlik": "characters.C1", "alan": "yara", "durum": "sol kasta kesik", "bas": 2, "bit": None},
        {"id": "D4", "kimlik": "characters.C9", "alan": "yara", "durum": "?", "bas": 1, "bit": 1},
    ]}
    _yaz(film / "continuity.json", cont)
    rapor = um.uzak_sureklilik(film)
    assert any("D1" in c and "D2" in c for c in rapor["celiskiler"])
    assert not any("D3" in c for c in rapor["celiskiler"])
    assert any("C9" in u for u in rapor["uyarilar"])


def test_shard_sekanstaki_gecerli_durumlari_tasir(film):
    _yaz(film / "continuity.json", {**CONT, "durumlar": [
        {"id": "D3", "kimlik": "characters.C2", "alan": "yara", "durum": "kolu sarili", "bas": 2, "bit": None},
        {"id": "D5", "kimlik": "characters.C2", "alan": "kostum", "durum": "islak", "bas": 1, "bit": 1},
    ]})
    assert [d["id"] for d in um.shard(film, "SEQ-IIA")["durumlar"]] == ["D3"]


def _take_log(film, satirlar):
    yol = film / "04_cekim" / "take-log.csv"
    yol.parent.mkdir(parents=True, exist_ok=True)
    with open(yol, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["shot", "take", "karar", "katman"])
        w.writeheader()
        w.writerows(satirlar)


def test_tamamlanma_secili_takesiz_sahne_ve_hedef_sure(film, monkeypatch):
    _take_log(film, [{"shot": "sc01_sh01", "take": "t1", "karar": "SECILDI", "katman": "taslak"},
                     {"shot": "sc02_sh01", "take": "t2", "karar": "SECILDI", "katman": "taslak"}])
    _yaz(film / "05_kurgu" / "edit.json", {"klipler": [{"shot": "sc01_sh01"}, {"shot": "sc02_sh01"}, {"shot": "sc01_sh01"}]})
    monkeypatch.setattr(um._ortak, "kesmeler", lambda film, ed=None: ([(0, 20, "sc01_sh01"), (20, 50, "sc02_sh01"),
                                                                         (50, 70, "sc01_sh01")], 24))
    monkeypatch.setattr(um._senaryo, "brief_hedef_sure", lambda film: 120)
    rapor = um.tamamlanma(film)
    maddeler = {m["id"]: m for m in rapor["maddeler"]}
    assert maddeler["sahne_take"]["durum"] == "uyari" and "S3" in maddeler["sahne_take"]["detay"]
    assert "S4" in maddeler["sahne_take"]["detay"]
    assert maddeler["tekrar"]["durum"] == "uyari" and "sc01_sh01" in maddeler["tekrar"]["detay"]
    assert maddeler["sure"]["durum"] == "uyari"
    assert rapor["durum"] == "uyari"


def test_tamamlanma_her_sey_yerindeyse_ok(film, monkeypatch):
    _yaz(film / "02_senaryo" / "senaryo.json", {"sahneler": SAHNELER[:3]})
    _take_log(film, [{"shot": s["id"], "take": f"t{i}", "karar": "SECILDI", "katman": "kilit"} for i, s in enumerate(SHOTS)])
    _yaz(film / "05_kurgu" / "edit.json", {"klipler": [{"shot": s["id"]} for s in SHOTS]})
    monkeypatch.setattr(um._ortak, "kesmeler", lambda film, ed=None: ([(0, 20, "sc01_sh01"), (20, 50, "sc02_sh01"),
                                                                         (50, 75, "sc03_sh01")], 24))
    monkeypatch.setattr(um._senaryo, "brief_hedef_sure", lambda film: 75)
    assert um.tamamlanma(film)["durum"] == "ok"


def test_tamamlanma_kurgu_yoksa_uyarir(film):
    rapor = um.tamamlanma(film)
    assert {m["id"]: m for m in rapor["maddeler"]}["kurgu"]["durum"] == "uyari"


# ---------------------------------------------------------------- komutlar ve kapi
def test_hikaye_shard_komutu_json_basar(film, monkeypatch, capsys):
    import hikaye
    monkeypatch.setattr(hikaye._ortak, "film_yolu", lambda arg: film)
    hikaye.main(["shard", str(film), "SEQ-IIA", "--json"])
    veri = json.loads(capsys.readouterr().out)
    assert veri["sekans"]["id"] == "SEQ-IIA"


def test_hikaye_shard_bilinmeyen_sekans_cikis_2(film, monkeypatch):
    import hikaye
    monkeypatch.setattr(hikaye._ortak, "film_yolu", lambda arg: film)
    with pytest.raises(SystemExit) as e:
        hikaye.main(["shard", str(film), "SEQ-X"])
    assert e.value.code == 2


def test_hikaye_sekanslar_ve_tamam_komutlari(film, monkeypatch, capsys):
    import hikaye
    monkeypatch.setattr(hikaye._ortak, "film_yolu", lambda arg: film)
    hikaye.main(["sekanslar", str(film), "--json"])
    assert [s["id"] for s in json.loads(capsys.readouterr().out)][0] == "SEQ-I"
    hikaye.main(["tamam", str(film), "--json"])
    assert json.loads(capsys.readouterr().out)["durum"] == "uyari"
    hikaye.main(["durumlar", str(film), "--json"])
    assert json.loads(capsys.readouterr().out)["celiskiler"] == []


def test_kurgu_kapisina_tamamlanma_maddesi_eklenir(film):
    import _uretim_kapilari
    kapi = _uretim_kapilari._editorial_gate(film)
    madde = next(m for m in kapi["maddeler"] if m["id"] == "tamamlanma")
    assert madde["durum"] == "uyari"


def test_tamamlanma_plan_kimliksiz_kaba_kurguda_cokmez(film):
    _yaz(film / "05_kurgu" / "edit.json", {"klipler": [{"take": "05_kurgu/rough/film_v1.mp4"}]})
    maddeler = {m["id"] for m in um.tamamlanma(film)["maddeler"]}
    assert "kurgu" not in maddeler and "tekrar" not in maddeler and "bosluk" not in maddeler


def test_sekans_kimligi_turkce_harfleri_katlar_ve_kisaltir():
    assert um.sekans_kimligi("Açılış") == "SEQ-ACILIS"
    assert um.sekans_kimligi("ii.a") == um.sekans_kimligi("II A") == "SEQ-II-A"
    assert len(um.sekans_kimligi("x" * 80)) <= 40


def test_ayni_kimlige_dusen_perdeler_tek_sekansta_birlesir(film):
    sahneler = [{**SAHNELER[0], "perde": "II.A"}, {**SAHNELER[1], "perde": "ii a"}]
    _yaz(film / "02_senaryo" / "senaryo.json", {"sahneler": sahneler})
    seq = um.sekanslar(film)
    assert [s["id"] for s in seq] == ["SEQ-II-A"] and seq[0]["sahneler"] == ["S1", "S2"]


def test_bozuk_durum_araligi_cokmez_uyari_verir(film):
    _yaz(film / "continuity.json", {**CONT, "durumlar": [
        {"id": "D1", "kimlik": "characters.C1", "alan": "yara", "durum": "?", "bas": "ikinci", "bit": None}]})
    rapor = um.uzak_sureklilik(film)
    assert any("D1" in u for u in rapor["uyarilar"])
    assert um.shard(film, "SEQ-I")["durumlar"] == []
