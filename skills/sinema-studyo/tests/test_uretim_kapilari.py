"""sinema-studyo _uretim_kapilari.py (4 Uretim Kapisi degerlendiricisi) birim testleri."""
import csv
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _kapi  # noqa: E402
import _look_dna  # noqa: E402
import hikaye  # noqa: E402
import mix  # noqa: E402
import _miks_kaynak  # noqa: E402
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


def _wav_uret(yol):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                    "sine=frequency=800:duration=1", "-af", "loudnorm=I=-14:TP=-1:LRA=11",
                    "-ar", "48000", str(yol)], check=True)


def _master_uret(yol, wav, codec="libx265", pix_fmt="yuv420p10le", ses=True, tag="hvc1"):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                    "color=size=64x64:rate=4:duration=1", "-i", str(wav), "-c:v", codec,
                    "-pix_fmt", pix_fmt, *(["-x265-params", "log-level=error:pools=1", "-tag:v", tag]
                                          if codec == "libx265" else []),
                    *(["-c:a", "aac"] if ses else ["-an"]), str(yol)], check=True)


def _tam_hazir_film(tmp_path: Path) -> Path:
    film = tmp_path / "hazir-film"
    for d in ("00_brief", "01_bible", "02_senaryo", "03_previz/keyframes", "04_cekim", "05_kurgu", "06_ses", "08_teslim"):
        (film / d).mkdir(parents=True, exist_ok=True)

    _gecerli_brief(film)

    # Senaryo + coverage map
    anlatim, sinopsis = "Kaptan gemiye doner.", "Kaptan guverteye cikar."
    senaryo = {"son_gecis": 2, "sahneler": [{"id": "s01", "no": 1, "detay": sinopsis, "kimlik_kilitli": True}]}
    (film / "00_brief/anlatim.md").write_text(anlatim)
    (film / "02_senaryo/sinopsis.md").write_text(sinopsis)
    (film / "02_senaryo/senaryo.json").write_text(json.dumps(senaryo))
    onay = {"kaynak": "yonetmen", "not": "test verisi"}
    (film / "02_senaryo/hikaye.json").write_text(json.dumps({
        "sinopsis": {"durum": "onayli", "metin_ozet": hikaye.ozet(sinopsis), "ust_ozet": hikaye.ozet(anlatim), "onay": onay},
        "senaryo": {"durum": "onayli", "icerik_ozet": hikaye._icerik_ozet(senaryo), "ust_ozet": hikaye.ozet(sinopsis), "onay": onay},
    }))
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
        w.writerow(["take", "shot", "karar", "seed", "izlendi"])
        w.writerow(["sc01_sh01_t01", "sc01_sh01", "SECILDI", "42", "evet"])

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
    wav = film / "06_ses/mix/mix_youtube_14lufs.wav"
    _wav_uret(wav)
    mix.cmd_measure(SimpleNamespace(file=str(wav)))
    _master_uret(film / "08_teslim/masters/hazir-film_master.mp4", wav)
    return film


def test_bos_film_tum_kapilar_uyarili_engel_yok(tmp_path):
    film = tmp_path / "bos-film"
    film.mkdir()
    rapor = _uretim_kapilari.dort_kapi_raporu(film)

    assert rapor["hazir"] is True
    assert rapor["durum"] == "uyari"
    for kapi in ("script_gate", "look_gate", "production_gate", "editorial_gate"):
        assert kapi in rapor
        assert rapor[kapi]["durum"] in _uretim_kapilari.GECERLI_DURUMLAR
        assert len(rapor[kapi]["maddeler"]) >= 3
    assert rapor["script_gate"]["durum"] == "uyari"
    assert rapor["look_gate"]["durum"] == "uyari"
    assert rapor["production_gate"]["durum"] == "uyari"
    assert rapor["editorial_gate"]["durum"] == "uyari"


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


def test_bayat_keyframe_goz_kaydi_look_gate_uyarir_engellemez(tmp_path):
    film = _tam_hazir_film(tmp_path)
    # Keyframe degissin -> onay bayatlasin
    (film / "03_previz" / "keyframes" / "sc01_sh01.png").write_bytes(b"\x89PNG\r\n\x1a\ndegisti")

    rapor = _uretim_kapilari.dort_kapi_raporu(film)
    assert rapor["look_gate"]["durum"] == "uyari"
    assert rapor["hazir"] is True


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
    capsys.readouterr()

    _uretim_kapilari.k_kapilar(["rapor", str(film), "--json"])
    veri = json.loads(capsys.readouterr().out)
    assert veri["hazir"] is True
    assert veri["durum"] == "ok"

    _uretim_kapilari.k_kapilar(["rapor", str(film)])
    metin = capsys.readouterr().out
    assert "HAZIR" in metin
    assert "script_gate" in metin
    assert "editorial_gate" in metin

@pytest.mark.parametrize(("sorun", "kapi", "madde", "neden"), [
    ("bayat", "script_gate", "senaryo", "bayat"),
    ("gecis", "script_gate", "senaryo", "gecis"),
    ("eksik_kayit", "script_gate", "senaryo", "eksik kayit"),
    ("otomatik", "script_gate", "senaryo", "yonetmen"),
    ("izlenmedi", "production_gate", "take_secimi", "izlenme"),
    ("pickup", "editorial_gate", "pickup", "pk01"),
    ("bozuk_mp4", "editorial_gate", "teslim_master", "ffprobe"),
    ("h264", "editorial_gate", "teslim_master", "hevc"),
    ("hev1", "editorial_gate", "teslim_master", "hvc1"),
    ("8bit", "editorial_gate", "teslim_master", "10-bit"),
    ("sessiz", "editorial_gate", "teslim_master", "ses"),
    ("wav_yok", "editorial_gate", "ses_miks", "miks"),
    ("olcumsuz", "editorial_gate", "ses_miks", "olcum"),
    ("bayat_olcum", "editorial_gate", "ses_miks", "olcum"),
    ("dusuk_lufs", "editorial_gate", "ses_miks", "lufs"),
])
def test_teslim_kaniti_eksikse_tam_hazir_olmaz(tmp_path, sorun, kapi, madde, neden):
    film = _tam_hazir_film(tmp_path)
    wav = film / "06_ses/mix/mix_youtube_14lufs.wav"
    master = film / "08_teslim/masters/hazir-film_master.mp4"
    if sorun == "bayat":
        (film / "00_brief/anlatim.md").write_text("Yeni anlatim")
    elif sorun in ("gecis", "eksik_kayit"):
        path = film / "02_senaryo/senaryo.json"
        data = json.loads(path.read_text())
        if sorun == "gecis":
            data.pop("son_gecis")
        else:
            data["sahneler"][0]["yeni_oneriler"] = [{"tur": "nesne", "ad": "fener"}]
        path.write_text(json.dumps(data))
    elif sorun == "otomatik":
        path = film / "02_senaryo/hikaye.json"
        data = json.loads(path.read_text())
        data["sinopsis"]["onay"]["kaynak"] = "otomatik"
        path.write_text(json.dumps(data))
    elif sorun == "izlenmedi":
        path = film / "04_cekim/take-log.csv"
        path.write_text(path.read_text().replace(",evet", ",hayir"))
    elif sorun == "pickup":
        (film / "05_kurgu/pickup_kuyrugu.json").write_text(json.dumps({"pickups": [{"pickup_id": "pk01", "durum": "acik"}]}))
    elif sorun == "bozuk_mp4":
        master.write_bytes(b"mp4-placeholder")
    elif sorun in ("h264", "hev1", "8bit", "sessiz"):
        _master_uret(master, wav, "libx264" if sorun == "h264" else "libx265",
                     "yuv420p" if sorun == "8bit" else "yuv420p10le", sorun != "sessiz",
                     "hev1" if sorun == "hev1" else "hvc1")
    elif sorun == "wav_yok":
        wav.unlink()
    elif sorun == "olcumsuz":
        wav.rename(wav.with_name("mix-v2.wav"))
    elif sorun == "bayat_olcum":
        wav.write_bytes(b"degisti")
    elif sorun == "dusuk_lufs":
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                        "sine=duration=1", "-af", "volume=-12dB", str(wav)], check=True)
        mix.cmd_measure(SimpleNamespace(file=str(wav)))

    rapor = _uretim_kapilari.dort_kapi_raporu(film)
    assert rapor["tam_hazir"] is False
    satir = next(m for m in rapor[kapi]["maddeler"] if m["id"] == madde)
    assert satir["durum"] != "ok" and neden in satir["detay"].lower()
    if madde == "teslim_master":
        assert satir["durum"] == "blok"


def test_pilot_miksi_wav_olmadan_guncel_imza_ve_olcum_ister(tmp_path):
    film = _tam_hazir_film(tmp_path)
    (film / "06_ses/mix/mix_youtube_14lufs.wav").unlink()
    rough_dir = film / "05_kurgu/rough"
    rough_dir.mkdir()
    rough = rough_dir / "film_v1.mp4"
    rough.write_bytes((film / "08_teslim/masters/hazir-film_master.mp4").read_bytes())
    (film / "05_kurgu/edit.json").write_text(json.dumps({"klipler": [{"take": str(rough.relative_to(film))}]}))
    _miks_kaynak.yaz(rough, film)
    pilot = rough_dir / "film_v1_14LUFS.mp4"
    mix.cmd_master(SimpleNamespace(input=str(rough), o=str(pilot), target="youtube", audio_only=False))
    _miks_kaynak.yaz_miks(pilot, rough)
    assert _uretim_kapilari.dort_kapi_raporu(film)["tam_hazir"] is True
    (film / "05_kurgu/edit.json").write_text(json.dumps({"klipler": [{"take": "degisti.mp4"}]}))
    assert _uretim_kapilari.dort_kapi_raporu(film)["tam_hazir"] is False


def test_dogrudan_plan_listesi_onayli_senaryoyla_gecer(tmp_path):
    film = _tam_hazir_film(tmp_path)
    anlatim = "1. sc01_sh01 · Galata: Dolunay altinda kule.\n2. sc01_sh02 · Marangoz: Yuruyus."
    (film / "00_brief/anlatim.md").write_text(anlatim)
    (film / "02_senaryo/sinopsis.md").unlink()
    yol = film / "02_senaryo/hikaye.json"
    durum = json.loads(yol.read_text())
    durum["anlatim_tur"] = {"tur": "plan_listesi"}
    durum["senaryo"]["ust_ozet"] = hikaye.ozet(anlatim)
    yol.write_text(json.dumps(durum))
    yol = film / "02_senaryo/senaryo.json"
    data = json.loads(yol.read_text())
    data.pop("son_gecis")
    yol.write_text(json.dumps(data))
    assert _uretim_kapilari.dort_kapi_raporu(film)["tam_hazir"] is True


def test_tekil_4k_take_ve_sosyal_kesim_master_sayilmaz(tmp_path):
    film = _tam_hazir_film(tmp_path)
    master = film / "08_teslim/masters/hazir-film_master.mp4"
    for klasor in ("4k", "sosyal"):
        (film / "08_teslim" / klasor).mkdir()
        (film / "08_teslim" / klasor / "sc01_sh01.mp4").write_bytes(master.read_bytes())
    master.unlink()
    assert _uretim_kapilari.dort_kapi_raporu(film)["tam_hazir"] is False


def test_izlendi_sutunu_olmayan_eski_take_log_uyari_verir(tmp_path):
    """Eski take-log (izlendi sutunu yok) blok degil uyari; sutun varken izlenmemis take blok kalir."""
    film = _tam_hazir_film(tmp_path)
    path = film / "04_cekim" / "take-log.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["take", "shot", "karar", "seed"])
        w.writerow(["sc01_sh01_t01", "sc01_sh01", "SECILDI", "42"])
    rapor = _uretim_kapilari.dort_kapi_raporu(film)
    madde = next(m for m in rapor["production_gate"]["maddeler"] if m["id"] == "take_secimi")
    assert madde["durum"] == "uyari"
    assert "izlendi sutunu yok" in madde["detay"]
    assert rapor["tam_hazir"] is False
