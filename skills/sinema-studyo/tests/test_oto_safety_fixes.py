"""Regression tests for Phase 3 autopilot safety fixes (C6, C7, H3) in oto.py and _kapi.py."""
import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import _kapi  # noqa: E402
import oto  # noqa: E402


def _make_film(tmp_path: Path) -> Path:
    film = tmp_path / "test_film"
    (film / "00_brief").mkdir(parents=True)
    (film / "02_senaryo").mkdir(parents=True)
    (film / "03_previz" / "keyframes").mkdir(parents=True)
    (film / "01_bible" / "referans" / "karakter").mkdir(parents=True)
    (film / "00_brief" / "brief.md").write_text(
        "- Amac: test\n- Sure: 15s\n- Platform: YouTube\n- Gosterim bolgesi: TR\n- GPU butcesi: 1h\n",
        encoding="utf-8",
    )
    (film / "00_brief" / "anlatim.md").write_text("Siyah bir kedi sokakta yuruyor.", encoding="utf-8")
    (film / "continuity.json").write_text(
        json.dumps({
            "characters": {
                "kara_kedi": {
                    "tur": "hayvan",
                    "description": "Sleek black alley cat with amber eyes and torn left ear, realistic fur texture",
                }
            },
            "locations": {
                "sokak": {"description": "Rain-slicked cobblestone narrow Istanbul alley at dusk, warm streetlamps"}
            },
            "objects": {},
            "time_of_day": {},
        }),
        encoding="utf-8",
    )
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({
            "film": "test_film",
            "fps": 24,
            "aspect": "16:9",
            "shots": [
                {
                    "id": "sc01_sh01",
                    "engine": "h3",
                    "characters": ["kara_kedi"],
                    "location": "sokak",
                    "purpose": "Cat walks",
                    "notes_tr": "Kedi yurur.",
                    "niyet": {"soz": "Kedi yurur", "baslangic": "Cat on cobblestones"},
                }
            ],
        }),
        encoding="utf-8",
    )
    return film


def test_tur_kapisi_fail_closed_does_not_auto_lock_when_vlm_fails_or_offline(tmp_path):
    film = _make_film(tmp_path)
    aday = film / "01_bible" / "referans" / "karakter" / "kara_kedi__aday1.png"
    aday.write_bytes(b"png")

    calls = []

    def fake_runner_wrong_species(komut, args):
        calls.append((komut, args))
        if komut == "gorsel" and args[0] == "karakter":
            return 0, f"aday: {aday}\n", ""
        if komut == "gorsel" and args[0] == "denetle":
            return 0, json.dumps({"tur": "insan", "giysi": True}), ""
        if komut == "gorsel" and args[0] == "mekan":
            loc_aday = film / "01_bible" / "referans" / "karakter" / "sokak.png"
            loc_aday.write_bytes(b"png")
            return 0, f"aday: {loc_aday}\n", ""
        return 0, "ok\n", ""

    calistirilan, uyarilar = [], []
    oto._referanslar_yurut(film, fake_runner_wrong_species, calistirilan, uyarilar)

    onayla_karakter = [c for c in calls if c[0] == "gorsel" and c[1][0] == "onayla" and "--karakter" in c[1]]
    assert onayla_karakter == [], "Failed character ref must NOT be auto-locked"
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    assert cont["characters"]["kara_kedi"].get("kontrol_gerekli") is True
    assert any("otomatik kilitlenmedi" in u for u in uyarilar)

    # Also test VLM offline (rc != 0 on denetle) -> fail-closed, no auto-lock
    film2 = _make_film(tmp_path / "offline")
    aday2 = film2 / "01_bible" / "referans" / "karakter" / "kara_kedi__aday1.png"
    aday2.write_bytes(b"png")
    calls2 = []

    def fake_runner_vlm_offline(komut, args):
        calls2.append((komut, args))
        if komut == "gorsel" and args[0] == "karakter":
            return 0, f"aday: {aday2}\n", ""
        if komut == "gorsel" and args[0] == "denetle":
            return 3, "", "VLM offline"
        return 0, "", ""

    uyarilar2 = []
    oto._referanslar_yurut(film2, fake_runner_vlm_offline, [], uyarilar2)
    assert not [c for c in calls2 if c[0] == "gorsel" and c[1][0] == "onayla" and "--karakter" in c[1]]
    assert any("Görü modeli yanıt vermedi" in u for u in uyarilar2)


def test_kapili_kare_checks_zero_expected_humans_and_fails_closed_on_vlm_none(tmp_path):
    film = _make_film(tmp_path)
    kf = film / "03_previz" / "keyframes" / "sc01_sh01__01.png"
    kf.write_bytes(b"png")
    shot = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))["shots"][0]

    # Case 1: beklenen == 0 (animal-only shot), VLM detects 1 hallucinated human -> kontrol=True
    denetle_called = []

    def fake_runner_hallucinated_human(komut, args):
        if komut == "gorsel" and args[0] == "kare":
            return 0, f"keyframe adayi: {kf}\n", ""
        if komut == "gorsel" and args[0] == "denetle":
            denetle_called.append(args)
            return 0, json.dumps({"kisi": 1}), ""
        return 0, "", ""

    uyarilar = []
    kare, kontrol, _, _ = oto._kapili_kare(film, shot, fake_runner_hallucinated_human, [], uyarilar)
    assert kare == str(kf)
    assert len(denetle_called) == 2
    assert kontrol is True
    assert any("1 kisi var, beklenen 0" in u for u in uyarilar)

    # Case 2: VLM offline (returns None) -> fail-closed kontrol=True with explicit warning
    def fake_runner_vlm_none(komut, args):
        if komut == "gorsel" and args[0] == "kare":
            return 0, f"keyframe adayi: {kf}\n", ""
        if komut == "gorsel" and args[0] == "denetle":
            return 3, "", "offline"
        return 0, "", ""

    uyarilar2 = []
    kare2, kontrol2, _, _ = oto._kapili_kare(film, shot, fake_runner_vlm_none, [], uyarilar2)
    assert kare2 == str(kf)
    assert kontrol2 is True
    assert any("Görü modeli yanıt vermedi" in u for u in uyarilar2)


def test_baglanti_yurut_does_not_mark_tamam_with_unresolved_yeni_oneriler(tmp_path):
    film = _make_film(tmp_path)

    def fake_runner(komut, args):
        if komut == "hikaye" and args[0] == "baglanti":
            return 0, json.dumps({"temiz": False, "yeni_oneriler": [{"ad": "kayitsiz_kopek", "tur": "karakter"}]}), ""
        if komut == "hikaye" and args[0] == "sureklilik":
            return 0, json.dumps({"ok": True}), ""
        return 0, "", ""

    uyarilar = []
    err = oto._baglanti_yurut(film, fake_runner, [], uyarilar)
    assert err is None
    assert any("kayitsiz_kopek" in u for u in uyarilar)
    assert oto._oto_oku(film)["baglanti_tamam"] is False


def test_kapi_keyframe_sorunu_blocks_keyframe_kontrol_gerekli(tmp_path):
    film = _make_film(tmp_path)
    kf = film / "03_previz" / "keyframes" / "sc01_sh01.png"
    kf.write_bytes(b"png")
    sl_path = film / "03_previz" / "shotlist.json"
    sl = json.loads(sl_path.read_text(encoding="utf-8"))
    sl["shots"][0]["keyframe"] = "03_previz/keyframes/sc01_sh01.png"
    sl["shots"][0]["keyframe_kontrol"] = "gerekli"
    sl_path.write_text(json.dumps(sl), encoding="utf-8")
    (film / "onaylar.json").write_text(
        json.dumps({
            "hat_surumu": "2.9.0",
            "onaylar": {
                "keyframe": {"sc01_sh01": {"ozet": _kapi.dosya_ozeti([kf]), "not": "ok"}},
            },
        }),
        encoding="utf-8",
    )

    sorun = _kapi.keyframe_sorunu(film)
    assert "kontrol gerekli" in sorun
    assert "sc01_sh01" in sorun


def test_uyarilar_persisted_in_oto_json_and_returned_by_durum_hesapla(tmp_path):
    film = _make_film(tmp_path)
    oto._hata_kaydet(film, "keyframes", "ornek hata", [], uyarilar=["uyari 1", "uyari 2"])
    rapor = oto.durum_hesapla(film)
    assert rapor["uyarilar"] == ["uyari 1", "uyari 2"]


def test_sticky_oto_booleans_do_not_hide_missing_disk_items(tmp_path):
    film = _make_film(tmp_path)
    # Mark all sticky booleans True in oto.json even though refs & keyframes are missing on disk
    oto._oto_bayrak(
        film,
        sureklilik_tamam=True,
        referanslar_tamam=True,
        niyet_tamam=True,
        keyframes_tamam=True,
    )
    rapor = oto.durum_hesapla(film)
    by_id = {a["id"]: a["durum"] for a in rapor["adimlar"]}
    assert by_id["referanslar"] == "bekliyor"
    assert by_id["keyframes"] == "bekliyor"
