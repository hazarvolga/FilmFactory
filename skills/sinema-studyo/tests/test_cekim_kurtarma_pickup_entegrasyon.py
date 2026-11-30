"""B8: _pickup kuyrugu cekim listesine akar; basarisiz cekim _kurtarma ile en cok 3 kez yeniden denenir."""
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import _pickup  # noqa: E402
import _kurtarma  # noqa: E402
import cekim_kuyrugu as ck  # noqa: E402


def _shots():
    return [{"id": "s01", "action": "Hero opens door. Then walks in.", "movement": "slow push-in",
             "duration_s": 4.0, "seeds": [7], "chain_from": "s00", "keyframe": "a.png", "engine": "h3"}]


def test_pickup_girdisi_cekim_listesinde_gorunur(tmp_path):
    film = tmp_path / "f"
    (film / "05_kurgu").mkdir(parents=True)
    kayit = _pickup.pickup_ekle(film, "s01", "insert", "kapi kolu detayi", hedef_sure_s=2.0)
    shots = _shots()
    yeni = ck.pickup_planlari(film, shots)
    assert [s["id"] for s in yeni] == [kayit["pickup_id"]]
    pk = yeni[0]
    assert pk["pickup_of"] == "s01" and pk["duration_s"] == 2.0
    assert "chain_from" not in pk and "keyframe" not in pk
    assert "kapi kolu detayi" in pk["action"]
    assert shots[0]["chain_from"] == "s00"  # kaynak ezilmedi


def test_pickup_uretildi_ve_kaynaksiz_atlanir(tmp_path):
    film = tmp_path / "f"
    (film / "05_kurgu").mkdir(parents=True)
    k1 = _pickup.pickup_ekle(film, "s01", "insert", "a")
    _pickup.pickup_ekle(film, "yok", "insert", "b")
    _pickup.pickup_durum_guncelle(film, k1["pickup_id"], "uretildi")
    assert ck.pickup_planlari(film, _shots()) == []


def test_basarisiz_cekim_kurtarma_ile_yeniden_denenir_ve_3te_durur():
    cagrilar = []

    def cek(shot, n):
        cagrilar.append((n, dict(shot)))
        return False

    shot = _shots()[0]
    kur = ck.yeniden_dene(shot, "anatomy", cek, max_deneme=10)
    assert len(cagrilar) == _kurtarma.MAX_DENEME == 3
    assert not kur["basarili"] and kur["limit_asildi"]
    assert cagrilar[0][1]["seed"] != shot.get("seed")          # 1: seed
    assert cagrilar[1][1]["action"] != shot["action"]          # 2: aksiyon sadelesti
    assert cagrilar[2][1]["movement"] == "static locked-off"   # 3: kamera kilidi
    assert "seed" not in shot                                  # girdi degismedi


def test_basarili_denemede_durur():
    n_cagri = []

    def cek(shot, n):
        n_cagri.append(n)
        return n == 2

    kur = ck.yeniden_dene(_shots()[0], "hand", cek)
    assert kur["basarili"] and n_cagri == [1, 2]


def test_plan_yeniden_kur_yeni_seed_ve_take():
    shot = _shots()[0]
    diff = _kurtarma.minimal_diff_plan(shot, "anatomy", 1)
    p = {"shot": shot, "seed": 7, "take": "s01__taslak__s7__pabc1234", "end": None, "ref": None}
    yp = ck.plan_yeniden_kur(p, diff["guncel_shot"], {})
    assert yp["seed"] == diff["guncel_shot"]["seed"] != 7
    assert yp["take"].startswith("s01__taslak__s") and yp["take"] != p["take"]
