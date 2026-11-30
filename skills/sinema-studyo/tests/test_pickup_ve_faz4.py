"""Faz 4: _pickup.py (Rough-Cut -> Pickup dongusu) ve sinema.py CLI yonlendirme testleri."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import _ortak  # noqa: E402
import _pickup  # noqa: E402
import sinema  # noqa: E402


def _ornek_film(tmp_path: Path) -> Path:
    film = tmp_path / "test-film"
    (film / "03_previz").mkdir(parents=True)
    (film / "05_kurgu").mkdir(parents=True)
    shotlist = {
        "film": "test-film",
        "shots": [
            {
                "id": "s01",
                "scene": 1,
                "action": "Hero opens the heavy steel door slowly.",
                "movement": "slow push-in",
                "duration": 4.0,
            },
            {
                "id": "s02",
                "scene": 1,
                "action": "Close-up of the glowing keycard on the scanner.",
                "movement": "static",
                "duration": 2.5,
            },
        ],
    }
    _ortak.json_yaz(film / "03_previz" / "shotlist.json", shotlist)
    return film


def _run_sinema(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / "sinema.py"), *args],
        capture_output=True,
        text=True,
        check=False,
    )


class TestPickupLifecycle:
    def test_pickup_ekle_non_destructive_sequential_ids(self, tmp_path):
        film = _ornek_film(tmp_path)
        orijinal_shotlist = (film / "03_previz" / "shotlist.json").read_text(encoding="utf-8")

        p1 = _pickup.pickup_ekle(
            film,
            kaynak_shot="s01",
            coverage_turu="insert",
            gerekce="Kapi kolunun donusu kaba kurguda eksik",
            oncelik="blocker",
            hedef_sure_s=2.0,
        )
        p2 = _pickup.pickup_ekle(
            film,
            kaynak_shot="s01",
            coverage_turu="reaction",
            gerekce="Karakterin tereddut tepkisi gerekli",
        )
        p3 = _pickup.pickup_ekle(
            film,
            kaynak_shot="s02",
            coverage_turu="ambience",
            gerekce="Koridor ugultusu koprusu",
            oncelik="polish",
            hedef_sure_s=4.5,
        )

        assert p1["pickup_id"] == "s01_pk01"
        assert p2["pickup_id"] == "s01_pk02"
        assert p3["pickup_id"] == "s02_pk01"
        assert p1["durum"] == "acik"
        assert p2["oncelik"] == "onemli"
        assert p2["hedef_sure_s"] == 3.0
        assert p3["hedef_sure_s"] == 4.5

        # Kaynak shotlist.json asla degistirilmez
        assert (film / "03_previz" / "shotlist.json").read_text(encoding="utf-8") == orijinal_shotlist

        # Dosya 05_kurgu/pickup_kuyrugu.json konumunda saklanir
        kuyruk_dosyasi = film / "05_kurgu" / "pickup_kuyrugu.json"
        assert kuyruk_dosyasi.exists()
        veri = json.loads(kuyruk_dosyasi.read_text(encoding="utf-8"))
        assert len(veri["pickups"]) == 3

    def test_pickup_listele_and_filter(self, tmp_path):
        film = _ornek_film(tmp_path)
        assert _pickup.pickup_listele(film) == []

        p1 = _pickup.pickup_ekle(film, "s01", "cutaway", "Saat detayi")
        p2 = _pickup.pickup_ekle(film, "s01", "wild_line", "Fisiiltili replik")
        _pickup.pickup_durum_guncelle(film, p1["pickup_id"], "planlandi")

        tumu = _pickup.pickup_listele(film)
        assert len(tumu) == 2
        assert [x["pickup_id"] for x in _pickup.pickup_listele(film, durum="planlandi")] == [p1["pickup_id"]]
        assert [x["pickup_id"] for x in _pickup.pickup_listele(film, durum="acik")] == [p2["pickup_id"]]
        assert _pickup.pickup_listele(film, durum="kabul") == []

    def test_pickup_durum_transitions(self, tmp_path):
        film = _ornek_film(tmp_path)
        p1 = _pickup.pickup_ekle(film, "s01", "alternate_angle", "Yan profil alternatif")
        for durum in ("planlandi", "uretildi", "eklendi", "kabul"):
            guncel = _pickup.pickup_durum_guncelle(film, p1["pickup_id"], durum)
            assert guncel["durum"] == durum

        son = _pickup.pickup_listele(film, durum="kabul")
        assert len(son) == 1
        assert son[0]["pickup_id"] == "s01_pk01"

    def test_pickup_invalid_inputs_rejected(self, tmp_path):
        film = _ornek_film(tmp_path)

        with pytest.raises(ValueError):
            _pickup.pickup_ekle(film, "", "insert", "gerekce")
        with pytest.raises(ValueError):
            _pickup.pickup_ekle(film, "../s01", "insert", "gerekce")
        with pytest.raises(ValueError):
            _pickup.pickup_ekle(film, "s01", "drone_shot", "gerekce")
        with pytest.raises(ValueError):
            _pickup.pickup_ekle(film, "s01", "insert", "   ")
        with pytest.raises(ValueError):
            _pickup.pickup_ekle(film, "s01", "insert", "gerekce", oncelik="acil")
        with pytest.raises(ValueError):
            _pickup.pickup_ekle(film, "s01", "insert", "gerekce", hedef_sure_s=0)
        with pytest.raises(ValueError):
            _pickup.pickup_ekle(film, "s01", "insert", "gerekce", hedef_sure_s=-1.5)
        with pytest.raises(ValueError):
            _pickup.pickup_listele(film, durum="gecersiz")
        with pytest.raises(ValueError):
            _pickup.pickup_durum_guncelle(film, "s01_pk99", "planlandi")

        p1 = _pickup.pickup_ekle(film, "s01", "insert", "gecerli")
        with pytest.raises(ValueError):
            _pickup.pickup_durum_guncelle(film, p1["pickup_id"], "iptal")


class TestSinemaFaz4Dispatch:
    def test_sinema_komut_registry_contains_faz4(self):
        assert sinema.KOMUT["kurtarma"] == "_kurtarma.py"
        assert sinema.KOMUT["pickup"] == "_pickup.py"
        assert sinema.KOMUT["kapilar"] == "_uretim_kapilari.py"

    def test_cli_pickup_roundtrip(self, tmp_path):
        film = _ornek_film(tmp_path)

        r_ekle = _run_sinema(
            "pickup", "ekle", str(film),
            "--kaynak", "s01",
            "--tur", "insert",
            "--gerekce", "El detayi gerekli",
            "--oncelik", "blocker",
            "--sure", "2.5",
            "--json",
        )
        assert r_ekle.returncode == 0, r_ekle.stderr
        eklenen = json.loads(r_ekle.stdout)
        assert eklenen["pickup_id"] == "s01_pk01"
        assert eklenen["durum"] == "acik"

        r_durum = _run_sinema("pickup", "durum", str(film), "s01_pk01", "uretildi", "--json")
        assert r_durum.returncode == 0, r_durum.stderr
        guncel = json.loads(r_durum.stdout)
        assert guncel["durum"] == "uretildi"

        r_liste = _run_sinema("pickup", "liste", str(film), "--durum", "uretildi", "--json")
        assert r_liste.returncode == 0, r_liste.stderr
        liste = json.loads(r_liste.stdout)
        assert liste["toplam"] == 1
        assert liste["pickups"][0]["pickup_id"] == "s01_pk01"

    def test_cli_kurtarma_dispatch(self, tmp_path):
        film = _ornek_film(tmp_path)
        r = _run_sinema(
            "kurtarma", "oner", str(film),
            "--shot", "s01",
            "--hata", "kimlik_kaymasi",
            "--deneme", "4",
            "--json",
        )
        assert r.returncode == 0, r.stderr
        veri = json.loads(r.stdout)
        assert veri["shot_id"] == "s01"
        assert veri["minimal_diff"]["limit_asildi"] is True
        assert veri["kurtarma_plani"]["recovery_of"] == "s01"

    def test_cli_kapilar_dispatch(self, tmp_path):
        film = _ornek_film(tmp_path)
        r = _run_sinema("kapilar", "rapor", str(film), "--json")
        assert r.returncode == 0, r.stderr
        veri = json.loads(r.stdout)
        for anahtar in ("script_gate", "look_gate", "production_gate", "editorial_gate"):
            assert anahtar in veri
            assert veri[anahtar]["durum"] in ("ok", "uyari", "blok")
        assert isinstance(veri["hazir"], bool)
