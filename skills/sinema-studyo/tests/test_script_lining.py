"""sinema-studyo _lining.py (Script Lining ve Coverage Map motoru) birim testleri."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _lining  # noqa: E402
import _ortak  # noqa: E402


def _film_kur(tmp_path: Path, senaryo: dict | None = None, shotlist: dict | None = None) -> Path:
    film = tmp_path / "ornek-film"
    (film / "02_senaryo").mkdir(parents=True, exist_ok=True)
    (film / "03_previz").mkdir(parents=True, exist_ok=True)
    if senaryo is not None:
        _ortak.json_yaz(film / "02_senaryo" / "senaryo.json", senaryo)
    if shotlist is not None:
        _ortak.json_yaz(film / "03_previz" / "shotlist.json", shotlist)
    return film


def test_bos_filmde_guvenli_sifir_ozet_doner(tmp_path):
    film = _film_kur(tmp_path)
    sonuc = _lining.lining_hesapla(film)
    assert sonuc["film"] == "ornek-film"
    assert sonuc["toplam_beat"] == 0
    assert sonuc["ortulu_beat"] == 0
    assert sonuc["eksik_beat_sayisi"] == 0
    assert sonuc["kapsama_orani"] == 0.0
    assert sonuc["sahneler"] == []
    assert sonuc["uyarilar"] == []


def test_olay_ve_replik_beat_cikarimi_ve_acik_beat_eslesmesi(tmp_path):
    senaryo = {
        "sahneler": [
            {
                "id": "s01",
                "no": 1,
                "baslik": "Kalkis",
                "olay": "Kaptan guverteye cikar. Halatlar cozulur.",
                "replik": [
                    {"kim": "kaptan", "soz": "Yelkenler fora!"},
                    {"kim": "mico", "soz": "Emredersiniz!"},
                ],
            }
        ]
    }
    shotlist = {
        "film": "kalyon-test",
        "shots": [
            {"id": "sc01_sh01", "scene": 1, "coverage": "wide", "priority": "HERO", "beat": "s01_b01", "keyframe": "kf1.png"},
            {"id": "sc01_sh02", "scene": 1, "coverage": "close-up", "priority": "ESSENTIAL", "beat": "s01_b03"},
        ],
    }
    film = _film_kur(tmp_path, senaryo, shotlist)
    sonuc = _lining.lining_hesapla(film)

    assert sonuc["film"] == "kalyon-test"
    assert sonuc["toplam_beat"] == 4
    assert sonuc["ortulu_beat"] == 2
    assert sonuc["eksik_beat_sayisi"] == 2
    assert sonuc["kapsama_orani"] == 0.5

    s1 = sonuc["sahneler"][0]
    assert s1["sahne_id"] == "s01"
    assert [b["id"] for b in s1["beatler"]] == ["s01_b01", "s01_b02", "s01_b03", "s01_b04"]
    assert [b["tur"] for b in s1["beatler"]] == ["aksiyon", "aksiyon", "diyalog", "diyalog"]
    assert s1["beatler"][0]["ortulu"] is True and s1["beatler"][0]["durum"] == "previz_hazir"
    assert s1["beatler"][1]["ortulu"] is False and s1["beatler"][1]["durum"] == "eksik"
    assert s1["beatler"][2]["ortulu"] is True and s1["beatler"][2]["durum"] == "planlandi"
    assert s1["beatler"][3]["ortulu"] is False
    # 2 eksik beat uyarisi olmali; close-up oldugu icin reaction uyarisi olmamali
    assert len(sonuc["uyarilar"]) == 2
    assert any("s01_b02" in u for u in sonuc["uyarilar"])
    assert any("s01_b04" in u for u in sonuc["uyarilar"])


def test_master_coverage_sahnedeki_tum_beatleri_orter_ve_diyalog_reaction_uyarisi_verir(tmp_path):
    senaryo = {
        "sahneler": [
            {
                "id": "s01",
                "no": 1,
                "baslik": "Kamara",
                "olay": "Kaptan haritaya bakar.",
                "replik": [{"kim": "kaptan", "soz": "Rota kuzey."}],
            }
        ]
    }
    shotlist = {
        "film": "kamara-test",
        "shots": [
            {"id": "sc01_sh01", "scene": 1, "coverage": "master", "beat": ""},
        ],
    }
    film = _film_kur(tmp_path, senaryo, shotlist)
    sonuc = _lining.lining_hesapla(film)

    assert sonuc["toplam_beat"] == 2
    assert sonuc["ortulu_beat"] == 2
    assert sonuc["eksik_beat_sayisi"] == 0
    assert sonuc["kapsama_orani"] == 1.0
    # Diyalog var ama yalnizca master var -> §10 reaction coverage uyarisi
    assert len(sonuc["uyarilar"]) == 1
    assert "reaction" in sonuc["uyarilar"][0].lower()

    # Reaction plani eklenince uyari kalkmali
    shotlist["shots"].append({"id": "sc01_sh02", "scene": 1, "coverage": "reaction", "beat": "s01_b02"})
    _ortak.json_yaz(film / "03_previz" / "shotlist.json", shotlist)
    sonuc2 = _lining.lining_hesapla(film)
    assert sonuc2["uyarilar"] == []


def test_planlar_listesi_ile_eslestirme_ve_plansiz_sahne_uyarisi(tmp_path):
    senaryo = {
        "sahneler": [
            {"id": "s01", "no": 1, "baslik": "Giris", "olay": "Fener yanar.", "planlar": ["p_ozel"]},
            {"id": "s02", "no": 2, "baslik": "Firtina", "olay": "Dalgalar guverteyi dover."},
        ]
    }
    shotlist = {
        "film": "planlar-test",
        "shots": [
            {"id": "p_ozel", "scene": 99},  # sahne no farkli olsa da planlar listesi ile bagli
        ],
    }
    film = _film_kur(tmp_path, senaryo, shotlist)
    sonuc = _lining.lining_hesapla(film)

    assert sonuc["toplam_beat"] == 2
    assert sonuc["ortulu_beat"] == 1
    assert sonuc["eksik_beat_sayisi"] == 1
    assert sonuc["kapsama_orani"] == 0.5
    assert sonuc["sahneler"][0]["ortulu_beat"] == 1
    assert sonuc["sahneler"][1]["eksik_beat_sayisi"] == 1
    assert any("s02_b01" in u for u in sonuc["uyarilar"])


def test_kabul_gerekcesi_uyariyi_susturur_ama_eksik_sayisini_korur(tmp_path):
    senaryo = {
        "sahneler": [
            {
                "id": "s01",
                "no": 1,
                "baslik": "Sessiz Gecis",
                "olay": "Karanlikta yalnizca ses duyulur.",
                "kabul_gerekcesi": "Yonetmen tercihi: siyah ekranda ses gecisi",
            }
        ]
    }
    film = _film_kur(tmp_path, senaryo, {"film": "kabul-test", "shots": []})
    sonuc = _lining.lining_hesapla(film)

    assert sonuc["eksik_beat_sayisi"] == 1
    assert sonuc["sahneler"][0]["kabul_gerekcesi"] == "Yonetmen tercihi: siyah ekranda ses gecisi"
    assert sonuc["uyarilar"] == []


def test_lining_yaz_coverage_map_json_dosyasini_yazar(tmp_path):
    senaryo = {
        "sahneler": [
            {"id": "s01", "no": 1, "baslik": "Acilis", "olay": "Gemi limandan ayrilir."}
        ]
    }
    shotlist = {
        "film": "yaz-test",
        "shots": [{"id": "sc01_sh01", "scene": 1, "coverage": "master"}],
    }
    film = _film_kur(tmp_path, senaryo, shotlist)
    yol, veri = _lining.lining_yaz(film)

    assert yol == film / "03_previz" / "coverage_map.json"
    assert yol.exists()
    diskteki = json.loads(yol.read_text(encoding="utf-8"))
    assert diskteki == veri
    assert diskteki["kapsama_orani"] == 1.0
    assert diskteki["toplam_beat"] == 1
