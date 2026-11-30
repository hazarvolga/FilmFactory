"""sinema-studyo _kurtarma.py (3-Deneme Minimal-Diff ve 6 Kurtarma Sablonu) birim testleri."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _kurtarma  # noqa: E402


def _ornek_shot(**ek):
    base = {
        "id": "sc01_sh02",
        "scene": 1,
        "size": "medium shot",
        "movement": "slow tracking dolly left",
        "action": "Hero picks up the lantern and then walks across the wet deck while looking back.",
        "seed": 4242,
        "duration_s": 5.0,
        "location": "deck",
        "time_of_day": "night",
        "lighting": "oil lantern key",
        "beat": "B1",
    }
    base.update(ek)
    return base


def _degisen_anahtarlar(eski: dict, yeni: dict) -> set[str]:
    tum = set(eski.keys()) | set(yeni.keys())
    return {k for k in tum if eski.get(k) != yeni.get(k)}


# ---- 3-Deneme Minimal-Diff ----
def test_sabitler_ve_sablon_sayisi():
    assert _kurtarma.MAX_DENEME == 3
    assert _kurtarma.RECOVERY_TURLERI == (
        "silhouette",
        "over_shoulder",
        "reaction",
        "insert",
        "atmosphere",
        "pov",
    )


def test_deneme_1_yalnizca_seed_degistirir():
    shot = _ornek_shot()
    res = _kurtarma.minimal_diff_plan(shot, "anatomy", 1)

    assert res["deneme_no"] == 1
    assert res["limit_asildi"] is False
    assert res["degisen_alan"] == "seed"
    assert res["eski"] == 4242
    assert isinstance(res["yeni"], int) and res["yeni"] != 4242
    assert _degisen_anahtarlar(shot, res["guncel_shot"]) == {"seed"}
    # Girdi sozlugu mutasyona ugramamali
    assert shot["seed"] == 4242


def test_deneme_2_yalnizca_aksiyonu_sadelestirir():
    shot = _ornek_shot()
    res = _kurtarma.minimal_diff_plan(shot, "prop-physics", 2)

    assert res["deneme_no"] == 2
    assert res["limit_asildi"] is False
    assert res["degisen_alan"] == "action"
    assert res["eski"] == shot["action"]
    assert res["yeni"] != shot["action"]
    assert "simplified" in res["yeni"] or "restrained" in res["yeni"]
    assert _degisen_anahtarlar(shot, res["guncel_shot"]) == {"action"}


def test_deneme_2_aksiyon_yoksa_hareketi_sadelestirir():
    shot = _ornek_shot(action="")
    res = _kurtarma.minimal_diff_plan(shot, "unwanted-camera", 2)

    assert res["degisen_alan"] == "movement"
    assert res["limit_asildi"] is False
    assert _degisen_anahtarlar(shot, res["guncel_shot"]) == {"movement"}


def test_deneme_3_kamerayi_kilitler_veya_sabitte_ref_lock_acar():
    shot_hareketli = _ornek_shot(movement="handheld pan right")
    res_cam = _kurtarma.minimal_diff_plan(shot_hareketli, "unwanted-camera", 3)
    assert res_cam["degisen_alan"] == "movement"
    assert res_cam["yeni"] == "static locked-off"
    assert res_cam["limit_asildi"] is False
    assert _degisen_anahtarlar(shot_hareketli, res_cam["guncel_shot"]) == {"movement"}

    shot_sabit = _ornek_shot(movement="static locked-off")
    res_ref = _kurtarma.minimal_diff_plan(shot_sabit, "identity-drift", 3)
    assert res_ref["degisen_alan"] == "ref_lock"
    assert res_ref["yeni"] is True
    assert res_ref["limit_asildi"] is False
    assert _degisen_anahtarlar(shot_sabit, res_ref["guncel_shot"]) == {"ref_lock"}


def test_deneme_4_limit_asildi_ve_kurtarma_onerir():
    shot = _ornek_shot()
    res = _kurtarma.minimal_diff_plan(shot, "anatomy", 4)

    assert res["deneme_no"] == 4
    assert res["limit_asildi"] is True
    assert res["degisen_alan"] is None
    assert res["eski"] is None and res["yeni"] is None
    assert "onerilen_kurtarma" in res
    assert res["onerilen_kurtarma"]["tur"] == "silhouette"
    assert _degisen_anahtarlar(shot, res["guncel_shot"]) == set()


@pytest.mark.parametrize("gecersiz", [0, -2, True])
def test_gecersiz_deneme_no_hata_firlatir(gecersiz):
    with pytest.raises(ValueError):
        _kurtarma.minimal_diff_plan(_ornek_shot(), "anatomy", gecersiz)


# ---- 6 Kurtarma Plani Sablonu ----
@pytest.mark.parametrize(
    "hata_sinifi,beklenen_tur",
    [
        ("anatomy", "silhouette"),
        ("identity-drift", "over_shoulder"),
        ("prop-physics", "insert"),
        ("unwanted-camera", "atmosphere"),
        ("lip-sync", "reaction"),
        ("blocking", "pov"),
        ("bilinmeyen-hata", "atmosphere"),
    ],
)
def test_kurtarma_plani_oner_hata_eslesmeleri(hata_sinifi, beklenen_tur):
    shot = _ornek_shot()
    res = _kurtarma.kurtarma_plani_oner(shot, hata_sinifi)

    assert res["tur"] == beklenen_tur
    assert res["tur"] in _kurtarma.RECOVERY_TURLERI
    assert res["recovery_of"] == "sc01_sh02"
    plan = res["kurtarma_plani"]
    assert plan["recovery_of"] == "sc01_sh02"
    assert plan["recovery_type"] == beklenen_tur
    assert plan["id"] == f"sc01_sh02_rec_{beklenen_tur}"
    assert plan["movement"] == "static locked-off"
    assert plan["scene"] == 1
    assert plan["location"] == "deck"
    assert 1.5 <= plan["duration_s"] <= 4.0


# ---- CLI k_kurtarma ----
def test_cli_kurtarma_oner_json_ve_metin(tmp_path, capsys):
    film = tmp_path / "test-film"
    (film / "03_previz").mkdir(parents=True)
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({"shots": [_ornek_shot()]}, ensure_ascii=False),
        encoding="utf-8",
    )

    _kurtarma.k_kurtarma(["oner", str(film), "--shot", "sc01_sh02", "--hata", "prop-physics", "--deneme", "1", "--json"])
    out = json.loads(capsys.readouterr().out)
    assert out["shot_id"] == "sc01_sh02"
    assert out["minimal_diff"]["degisen_alan"] == "seed"
    assert out["minimal_diff"]["limit_asildi"] is False
    assert out["kurtarma_plani"]["tur"] == "insert"

    _kurtarma.k_kurtarma(["oner", str(film), "--shot", "sc01_sh02", "--hata", "identity-drift", "--deneme", "4"])
    metin = capsys.readouterr().out
    assert "over_shoulder" in metin
    assert "recovery_of=sc01_sh02" in metin


def test_cli_kurtarma_olmayan_plan_cikis_2(tmp_path):
    film = tmp_path / "bos-film"
    (film / "03_previz").mkdir(parents=True)
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": []}), encoding="utf-8")

    with pytest.raises(SystemExit) as exc:
        _kurtarma.k_kurtarma(["oner", str(film), "--shot", "yok_99", "--hata", "anatomy"])
    assert exc.value.code == 2
