"""sinema-studyo _uretim_kapilari.py (4 Uretim Kapisi degerlendiricisi) birim testleri."""
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _kapi  # noqa: E402
import _look_dna  # noqa: E402
import _ortak  # noqa: E402
import _uretim_kapilari  # noqa: E402


def _gecerli_brief(film: Path):
    (film / "00_brief").mkdir(parents=True, exist_ok=True)
    (film / "00_brief" / "brief.md").write_text(
        "# Brief\n"
        "- Amac: Kisa sinematik fragman\n"
        "- Sure: 45 saniye\n"
        "- Platform: YouTube 4K\n"
        "- Gosterim bolgesi: TR\n"
        "- GPU butcesi: 15 dakika yerel M5 Max\n"
        "- Ton: Gercekci, dogal isik\n",
        encoding="utf-8",
    )


def _tam_hazir_film(tmp_path: Path) -> Path:
    film = tmp_path / "hazir-film"
    for d in ("00_brief", "01_bible", "02_senaryo", "03_previz/keyframes", "04_cekim", "05_kurgu", "06_ses", "08_teslim"):
        (film / d).mkdir(parents=True, exist_ok=True)

    _gecerli_brief(film)

    # Senaryo + coverage map
    (film / "02_senaryo" / "senaryo.json").write_text(
        json.dumps({"sahneler": [{"no": 1, "olay": "Kaptan guverteye cikar."}]}),
        encoding="utf-8",
    )
    (film / "03_previz" / "coverage_map.json").write_text(
        json.dumps({"kapsama_orani": 1.0, "eksik_beatler": []}),
        encoding="utf-8",
    )

    # Keyframe + eye gate approval
    kf = film / "03_previz" / "keyframes" / "sc01_sh01.png"
    kf.write_bytes(b"\x89PNG\r\n\x1a\nfake")

    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({
            "territory": "TR",
            "h3_lisans_kabul": True,
            "shots": [
                {
                    "id": "sc01_sh01",
                    "scene": 1,
                    "engine": "h3",
                    "keyframe": "03_previz/keyframes/sc01_sh01.png",
                    "duration_s": 4.0,
                }
            ],
        }),
        encoding="utf-8",
    )

    # Onaylar (keyframe goz denetimi guncel)
    (film / "onaylar.json").write_text(
        json.dumps({
            "hat_surumu": "2.9",
            "onaylar": {
                "keyframe": {
                    "sc01_sh01": {
                        "ozet": _kapi.dosya_ozeti([kf]),
                        "bakis": "ok",
                        "anatomi": "ok",
                        "fizik": "ok",
                        "kaynak": "yonetmen",
                    }
                }
            },
            "atlamalar": [],
        }),
        encoding="utf-8",
    )

    # Look DNA kilitli + continuity
    dna = _look_dna.sablon()
    dna["yonetmen_dili"]["kamera_mizaci"] = "locked architectural framing"
    _look_dna.kaydet(film, dna)
    _look_dna.kilitle(film, not_metni="Yonetmen onayladi")
    (film / "continuity.json").write_text(
        json.dumps({"characters": {}, "locations": {}, "props": {}}),
        encoding="utf-8",
    )

    # Take log (SECILDI)
    with open(film / "04_cekim" / "take-log.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["take", "shot", "karar", "seed"])
        w.writerow(["sc01_sh01_t01", "sc01_sh01", "SECILDI", "42"])

    # Edit + Mix + Lisans + Master
    (film / "05_kurgu" / "edit.json").write_text(
        json.dumps({"fps": 24, "klipler": [{"shot": "sc01_sh01", "take": "sc01_sh01_t01"}]}),
        encoding="utf-8",
    )
    (film / "06_ses" / "mix").mkdir(parents=True, exist_ok=True)
    (film / "06_ses" / "mix" / "mix.json").write_text(
        json.dumps({"hedef_lufs": -14.0, "kanallar": []}),
        encoding="utf-8",
    )
    (film / "08_teslim" / "LICENSE_REPORT.md").write_text("# License Report\nTR only.\n", encoding="utf-8")
    (film / "08_teslim" / "masters").mkdir(parents=True, exist_ok=True)
    (film / "08_teslim" / "masters" / "hazir-film_master.mp4").write_bytes(b"mp4-placeholder")
    return film


def test_bos_film_tum_kapilar_bloklu(tmp_path):
    film = tmp_path / "bos-film"
    film.mkdir()
    rapor = _uretim_kapilari.dort_kapi_raporu(film)

    assert rapor["hazir"] is False
    assert rapor["durum"] == "blok"
    for kapi in ("script_gate", "look_gate", "production_gate", "editorial_gate"):
        assert kapi in rapor
        assert rapor[kapi]["durum"] in _uretim_kapilari.GECERLI_DURUMLAR
        assert len(rapor[kapi]["maddeler"]) >= 3
    assert rapor["script_gate"]["durum"] == "blok"
    assert rapor["look_gate"]["durum"] == "blok"
    assert rapor["production_gate"]["durum"] == "blok"
    assert rapor["editorial_gate"]["durum"] == "blok"


def test_tam_hazir_film_dort_kapi_ok(tmp_path):
    film = _tam_hazir_film(tmp_path)
    rapor = _uretim_kapilari.dort_kapi_raporu(film)

    assert rapor["hazir"] is True
    assert rapor["tam_hazir"] is True
    assert rapor["durum"] == "ok"
    assert rapor["script_gate"]["durum"] == "ok"
    assert rapor["look_gate"]["durum"] == "ok"
    assert rapor["production_gate"]["durum"] == "ok"
    assert rapor["editorial_gate"]["durum"] == "ok"


def test_yasakli_bolge_production_gate_bloklar(tmp_path):
    film = _tam_hazir_film(tmp_path)
    sl_yol = film / "03_previz" / "shotlist.json"
    sl = json.loads(sl_yol.read_text(encoding="utf-8"))
    sl["territory"] = "EU"
    sl_yol.write_text(json.dumps(sl), encoding="utf-8")

    rapor = _uretim_kapilari.dort_kapi_raporu(film)
    assert rapor["production_gate"]["durum"] == "blok"
    assert rapor["hazir"] is False


def test_eksik_keyframe_goz_denetimi_look_gate_bloklar(tmp_path):
    film = _tam_hazir_film(tmp_path)
    # Keyframe degissin -> onay bayatlasin
    (film / "03_previz" / "keyframes" / "sc01_sh01.png").write_bytes(b"\x89PNG\r\n\x1a\ndegisti")

    rapor = _uretim_kapilari.dort_kapi_raporu(film)
    assert rapor["look_gate"]["durum"] == "blok"
    assert rapor["hazir"] is False


def test_uyari_durumunda_hazir_true_tam_hazir_false(tmp_path):
    film = _tam_hazir_film(tmp_path)
    # Coverage map ve master video kaldirilsin -> yalniz uyari olusur, blok degil
    (film / "03_previz" / "coverage_map.json").unlink()
    (film / "08_teslim" / "masters" / "hazir-film_master.mp4").unlink()
    (film / "06_ses" / "mix").mkdir(parents=True, exist_ok=True)
    (film / "06_ses" / "mix" / "mix.json").write_text(json.dumps({"hedef_lufs": -8.0}), encoding="utf-8")

    rapor = _uretim_kapilari.dort_kapi_raporu(film)
    assert rapor["durum"] == "uyari"
    assert rapor["hazir"] is True
    assert rapor["tam_hazir"] is False
    assert rapor["script_gate"]["durum"] == "uyari"
    assert rapor["editorial_gate"]["durum"] == "uyari"


def test_cli_kapilar_rapor_json_ve_metin(tmp_path, capsys):
    film = _tam_hazir_film(tmp_path)

    _uretim_kapilari.k_kapilar(["rapor", str(film), "--json"])
    veri = json.loads(capsys.readouterr().out)
    assert veri["hazir"] is True
    assert veri["durum"] == "ok"

    _uretim_kapilari.k_kapilar(["rapor", str(film)])
    metin = capsys.readouterr().out
    assert "HAZIR" in metin
    assert "script_gate" in metin
    assert "editorial_gate" in metin
