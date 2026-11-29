"""Kelime senkronlu altyazi cekirdegi: senaryo metni esastir, tanima yalniz zamani verir."""
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _altyazi  # noqa: E402


def _k(*uclu):
    return [{"k": k, "bas": b, "son": s} for k, b, s in uclu]


def test_kelime_listesi_whisper_bolumlerini_duzlestirir():
    j = {"segments": [{"words": [{"word": " Merhaba", "start": 0.1, "end": 0.5}, {"word": " dunya.", "start": 0.6, "end": 1.0}]},
                      {"words": [{"word": " ", "start": 1.0, "end": 1.0}, {"word": " Evet", "start": 2.0, "end": 2.3}]}]}
    assert _altyazi.kelime_listesi(j) == _k(("Merhaba", 0.1, 0.5), ("dunya.", 0.6, 1.0), ("Evet", 2.0, 2.3))


def test_kelime_listesi_kelime_yoksa_bos_doner():
    assert _altyazi.kelime_listesi({"segments": [{"start": 0, "end": 1, "text": "x"}]}) == []
    assert _altyazi.kelime_listesi({}) == []


def test_hizala_senaryo_yazimini_korur_tanima_zamanini_alir():
    # Tanima noktalama ve buyuk harfte farkli; cikan metin senaryonun yazimi olmali.
    tanilan = _k(("istanbul", 0.20, 0.80), ("bin", 0.90, 1.10), ("alti", 1.15, 1.50), ("yuz", 1.55, 1.90))
    s = _altyazi.hizala("İstanbul. Bin altı yüz", tanilan, 2.0)
    assert [x["k"] for x in s] == ["İstanbul.", "Bin", "altı", "yüz"]
    assert (s[0]["bas"], s[0]["son"]) == (0.20, 0.80)
    assert (s[3]["bas"], s[3]["son"]) == (1.55, 1.90)


def test_hizala_yanlis_duyulan_kelimeye_ayni_konumun_zamanini_verir():
    tanilan = _k(("kara", 0.0, 0.4), ("kalem", 0.5, 1.0), ("bekliyor", 1.1, 1.8))
    s = _altyazi.hizala("Kara kalyon bekliyor", tanilan, 2.0)
    assert s[1] == {"k": "kalyon", "bas": 0.5, "son": 1.0}


def test_hizala_taninmayan_kelimeyi_komsularin_arasina_yerlestirir():
    # "iki" ve "yuz" tanimada yok: onceki kelimenin sonu ile sonrakinin basi arasina sirayla girer.
    tanilan = _k(("gemide", 0.0, 0.5), ("ruh", 1.5, 1.9))
    s = _altyazi.hizala("Gemide iki yüz ruh", tanilan, 2.0)
    assert [x["k"] for x in s] == ["Gemide", "iki", "yüz", "ruh"]
    assert 0.5 <= s[1]["bas"] < s[1]["son"] <= s[2]["bas"] < s[2]["son"] <= 1.5


def test_hizala_zamanlar_azalmaz_ve_sureyi_asmaz():
    tanilan = _k(("bir", 0.0, 0.3), ("uc", 0.9, 1.2), ("bes", 1.6, 2.6))
    s = _altyazi.hizala("bir iki üç dört beş altı", tanilan, 2.0)
    onceki = 0.0
    for x in s:
        assert onceki <= x["bas"] <= x["son"] <= 2.0
        onceki = x["bas"]


def test_hizala_tanima_bossa_sureye_harf_agirlikli_dagitir():
    s = _altyazi.hizala("ab abcdef", [], 4.0)
    assert [x["k"] for x in s] == ["ab", "abcdef"]
    assert s[0]["bas"] == 0.0 and s[1]["son"] == 4.0
    assert s[0]["son"] == pytest.approx(1.0) and s[1]["bas"] == pytest.approx(1.0)


def test_hizala_bos_metin_bos_doner():
    assert _altyazi.hizala("  ", _k(("x", 0, 1)), 1.0) == []


def test_cue_kur_iki_satiri_ve_42_karakteri_asmaz():
    kel = [{"k": f"kelime{i:02d}", "bas": i * 0.4, "son": i * 0.4 + 0.3} for i in range(30)]
    cues = _altyazi.cue_kur(kel)
    assert len(cues) > 1
    for c in cues:
        assert 1 <= len(c["satirlar"]) <= 2
        assert all(len(s) <= 42 for s in c["satirlar"])
    assert [k["k"] for c in cues for k in c["kelimeler"]] == [k["k"] for k in kel]


def test_cue_kur_uzun_duraksamada_ve_yeni_satirda_boler():
    kel = _k(("Bir", 0.0, 0.3), ("iki", 0.35, 0.6), ("uc", 2.0, 2.3), ("dort", 2.35, 2.6))
    assert [" ".join(c["satirlar"]) for c in _altyazi.cue_kur(kel)] == ["Bir iki", "uc dort"]
    bitisik = _k(("Bir", 0.0, 0.3), ("iki", 0.35, 0.6), ("uc", 0.65, 0.9))
    bitisik[2]["yeni"] = True                                   # baska bir diyalog satirinin ilk kelimesi
    assert [" ".join(c["satirlar"]) for c in _altyazi.cue_kur(bitisik)] == ["Bir iki", "uc"]


def test_cue_kur_cumle_sonunda_boler():
    kel = _k(("Constantinople.", 0.0, 0.9), ("Sixteen", 1.0, 1.4), ("seventy.", 1.45, 2.0), ("Under", 2.1, 2.3),
             ("a", 2.32, 2.36), ("silver", 2.4, 2.8), ("moon,", 2.85, 3.2))
    metinler = [" ".join(c["satirlar"]) for c in _altyazi.cue_kur(kel)]
    assert metinler[-1] == "Under a silver moon,"
    assert "seventy." in metinler[-2]


def test_cue_kur_konusmanin_basinda_baslar_ekranda_en_az_bir_saniye_kalir_ust_uste_binmez():
    kel = _k(("Dur!", 3.20, 3.45), ("Kim", 4.20, 4.35), ("var", 4.40, 4.55), ("orada?", 4.60, 5.00))
    cues = _altyazi.cue_kur(kel)
    assert cues[0]["bas"] == 3.20
    assert cues[0]["son"] <= cues[1]["bas"] - 0.04 + 1e-9         # bir sonrakinin ustune binmez
    assert cues[-1]["son"] >= cues[-1]["bas"] + 1.0               # kisa replik en az 1 sn okunur
    tek = _altyazi.cue_kur(_k(("Evet.", 5.0, 5.2)))
    assert tek[0]["son"] == pytest.approx(6.0)


def test_srt_metni_numarali_bloklari_yazar():
    cues = _altyazi.cue_kur(_k(("Merhaba", 1.0, 1.5), ("dunya", 1.6, 2.5)))
    assert _altyazi.srt_metni(cues) == "1\n00:00:01,000 --> 00:00:02,500\nMerhaba dunya\n"


def test_hizli_cuelar_okuma_hizi_sinirini_asanlari_bildirir():
    hizli = {"bas": 0.0, "son": 1.0, "satirlar": ["otuz karakterlik uzun bir metin"], "kelimeler": []}
    yavas = {"bas": 2.0, "son": 6.0, "satirlar": ["kisa metin"], "kelimeler": []}
    assert _altyazi.hizli_cuelar([hizli, yavas], sinir=17) == [(1, 31)]


def test_ass_olaylari_kelime_basina_karaoke_etiketi_ve_satir_kirimi_yazar():
    kel = [{"k": f"kelime{i:02d}", "bas": i * 0.5, "son": i * 0.5 + 0.4} for i in range(8)]
    cue = _altyazi.cue_kur(kel)[0]
    assert len(cue["satirlar"]) == 2
    bas_ms, son_ms, metin = _altyazi.ass_olaylari([cue])[0]
    assert bas_ms == 0 and son_ms == int(round(cue["son"] * 1000))
    assert metin.count("{\\k") == len(cue["kelimeler"])
    assert metin.startswith("{\\k50}kelime00 ")                  # sonraki kelimeye kadar 0.5 sn = 50 santisaniye
    assert metin.count("\\N") == 1
    assert "{" not in metin.replace("{\\k", "").replace("}", "") # baska etiket yok


def test_ass_olaylari_metindeki_suslu_parantezi_etiket_saymaz():
    cue = _altyazi.cue_kur(_k(("{x}", 0.0, 0.5)))[0]
    assert "{x}" not in _altyazi.ass_olaylari([cue])[0][2]


def test_ass_yaz_dosyayi_pysubs2_ile_yazar_ve_geri_okunur(tmp_path):
    pysubs2 = pytest.importorskip("pysubs2")
    cues = _altyazi.cue_kur(_k(("Merhaba", 1.0, 1.5), ("dünya", 1.6, 2.5)))
    yol = tmp_path / "a.ass"
    _altyazi.ass_yaz(cues, yol, 2560, 1080)
    s = pysubs2.load(str(yol))
    assert len(s) == 1 and (s[0].start, s[0].end) == (1000, 2500)
    assert s[0].plaintext == "Merhaba dünya"
    assert (int(s.info["PlayResX"]), int(s.info["PlayResY"])) == (2560, 1080)


# --- dublaj.py baglantisi (ses tanima sahte; gercek model cagrilmaz) ---

def _film(tmp_path, satirlar, kaynak_dil="tr"):
    film = tmp_path / "ornek"
    (film / "06_ses" / "vo").mkdir(parents=True)
    for s in satirlar:
        for goreli in [s.get("kaynak"), *(s.get("dublaj") or {}).values()]:
            if goreli:
                (film / goreli).parent.mkdir(parents=True, exist_ok=True)
                (film / goreli).write_bytes(b"RIFF")
    return film, {"kaynak_dil": kaynak_dil, "satirlar": satirlar}


def _sahte_tanima(sozluk):
    def tanima(dosya, dil, kelime=False):
        assert kelime is True
        return {"segments": [{"words": [{"word": k, "start": b, "end": s} for k, b, s in sozluk[Path(dosya).name]]}]}
    return tanima


def test_kelimeli_cuelar_satirin_kurgudaki_konumuna_oteler_ve_satirlari_birlestirmez(tmp_path):
    import dublaj
    film, db = _film(tmp_path, [
        {"id": "D1", "at": 10.0, "sure": 2.0, "kaynak": "06_ses/vo/d1.wav", "metin": "Merhaba dünya"},
        {"id": "D2", "at": 12.0, "sure": 2.0, "kaynak": "06_ses/vo/d2.wav", "metin": "Evet efendim"}])
    tanima = _sahte_tanima({"d1.wav": [("merhaba", 0.3, 0.8), ("dunya", 0.9, 1.9)],
                            "d2.wav": [("evet", 0.0, 0.4), ("efendim", 0.5, 1.2)]})
    cues, tahmini = dublaj.kelimeli_cuelar(film, db, "tr", tanima=tanima, sessizlik=lambda d, s: [])
    assert tahmini == []
    assert [" ".join(c["satirlar"]) for c in cues] == ["Merhaba dünya", "Evet efendim"]
    assert cues[0]["bas"] == pytest.approx(10.3) and cues[1]["bas"] == pytest.approx(12.0)
    assert cues[0]["son"] <= cues[1]["bas"]


def test_kelimeli_cuelar_dublaj_dilinde_ceviriyi_ve_dublaj_sesini_kullanir(tmp_path):
    import dublaj
    film, db = _film(tmp_path, [{"id": "D1", "at": 4.0, "sure": 2.0, "kaynak": "06_ses/vo/d1.wav", "metin": "Merhaba",
                                 "ceviri": {"en": "Hello there"}, "dublaj": {"en": "06_ses/dublaj/en/D1.wav"}}])
    tanima = _sahte_tanima({"D1.wav": [("hello", 0.2, 0.6), ("there", 0.7, 1.1)]})
    cues, _ = dublaj.kelimeli_cuelar(film, db, "en", tanima=tanima, sessizlik=lambda d, s: [(0.0, 0.3)])
    assert cues[0]["satirlar"] == ["Hello there"] and cues[0]["bas"] == pytest.approx(4.3)   # 0.2 sessizlikte: 0.3'e yaslanir


def test_kelimeli_cuelar_sesi_olmayan_satiri_tahmini_dagitir_ve_bildirir(tmp_path):
    import dublaj
    film, db = _film(tmp_path, [{"id": "D1", "at": 1.0, "sure": 3.0, "kaynak": "06_ses/vo/yok.wav", "metin": "Bir iki"}])
    (film / "06_ses" / "vo" / "yok.wav").unlink()
    cues, tahmini = dublaj.kelimeli_cuelar(film, db, "tr", tanima=_sahte_tanima({}))
    assert tahmini == ["D1"] and cues[0]["bas"] == pytest.approx(1.0) and cues[0]["son"] == pytest.approx(4.0)


def test_srt_kelime_srt_ve_ass_dosyalarini_yazar(tmp_path, monkeypatch, capsys):
    pytest.importorskip("pysubs2")
    import dublaj
    film, db = _film(tmp_path, [{"id": "D1", "at": 2.0, "sure": 2.0, "kaynak": "06_ses/vo/d1.wav", "metin": "Merhaba dünya"}])
    dublaj.json_yaz(film / "06_ses" / "dublaj.json", db)
    (film / "05_kurgu").mkdir()
    dublaj.json_yaz(film / "05_kurgu" / "edit.json", {"cozunurluk": [2560, 1080]})
    monkeypatch.setattr(dublaj, "whisper", _sahte_tanima({"d1.wav": [("merhaba", 0.0, 0.5), ("dunya", 0.6, 1.5)]}))
    monkeypatch.setattr(dublaj, "sessizlikler", lambda d, s: [])
    monkeypatch.setattr(sys, "argv", ["dublaj.py", "srt", str(film), "--dil", "tr", "--kelime"])
    dublaj.main()
    srt = film / "08_teslim" / "altyazi" / "ornek.tr.srt"
    assert srt.read_text(encoding="utf-8") == "1\n00:00:02,000 --> 00:00:03,500\nMerhaba dünya\n"
    ass = srt.with_suffix(".ass").read_text(encoding="utf-8")
    assert "PlayResX: 2560" in ass and "{\\k60}Merhaba" in ass
    assert "kelime senkronlu" in capsys.readouterr().out


def test_srt_bayraksiz_davranis_degismez(tmp_path, monkeypatch):
    import dublaj
    film, db = _film(tmp_path, [{"id": "D1", "at": 2.0, "sure": 2.0, "kaynak": "06_ses/vo/d1.wav", "metin": "Merhaba dünya"}])
    dublaj.json_yaz(film / "06_ses" / "dublaj.json", db)
    monkeypatch.setattr(dublaj, "whisper", lambda *a, **k: pytest.fail("bayraksiz srt ses tanima cagirmamali"))
    monkeypatch.setattr(sys, "argv", ["dublaj.py", "srt", str(film), "--dil", "tr"])
    dublaj.main()
    srt = film / "08_teslim" / "altyazi" / "ornek.tr.srt"
    assert srt.read_text(encoding="utf-8") == "1\n00:00:02,000 --> 00:00:03,960\nMerhaba dünya\n"
    assert not srt.with_suffix(".ass").exists()


# --- sessizlige yaslama: tanima, duraksamadan sonraki kelimeyi sessizligin icinde baslatir ---

def test_sessizlige_yasla_sessizlikte_baslayan_kelimeyi_konusmanin_basina_ceker():
    kel = _k(("Sixteen", 1.70, 2.20), ("seventy.", 2.20, 2.80), ("Under", 3.04, 3.62), ("a", 3.62, 3.84))
    s = _altyazi.sessizlige_yasla(kel, [(0.0, 0.28), (2.93, 3.39)])
    assert s[2] == {"k": "Under", "bas": 3.39, "son": 3.62}
    assert s[0] == kel[0] and s[3] == kel[3]                    # sessizlikte baslamayanlar aynen kalir
    assert kel[2]["bas"] == 3.04                                # girdi degismez


def test_sessizlige_yasla_kelimeyi_yutacak_sessizligi_uygulamaz():
    kel = _k(("ah", 1.00, 1.20))
    assert _altyazi.sessizlige_yasla(kel, [(0.90, 1.18)]) == kel   # geriye 0.05 sn'den az kalirdi


def test_sessizlik_araliklari_ffmpeg_ciktisini_okur():
    cikti = ("[silencedetect @ 0x1] silence_start: 0\n[silencedetect @ 0x1] silence_end: 0.283458 | silence_duration: 0.283458\n"
             "[silencedetect @ 0x1] silence_start: 2.932979\n[silencedetect @ 0x1] silence_end: 3.393812 | silence_duration: 0.46\n"
             "[silencedetect @ 0x1] silence_start: 8.751708\n")
    assert _altyazi.sessizlik_araliklari(cikti, 9.3) == [(0.0, 0.283458), (2.932979, 3.393812), (8.751708, 9.3)]
