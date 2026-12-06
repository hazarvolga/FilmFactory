"""Paket PT (PT-3, PT-1) skill TDD testleri.

Canli MLX-Serve / GPU / Filmler/ dizinine ASLA dokunmaz; tum senaryolar tmp_path ve mock runner ile kosar.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

import _adim_durumu
import _kuyruk
import _look_dna
import _pilot_kayit
import _pilot_uretici
import cekim_kuyrugu as ck
import oto
import pilot

BRIEF_H3 = """# Brief: PT Test

- Amac (bu film ne ise yarayacak): deneme
- Sure hedefi: 30 sn
- Platform ve en-boy orani: YouTube 16:9
- **Gosterim bolgesi (ulkeler, ISO kodu):** TR
- GPU bütçesi (en fazla kaç saat üretim): 4 saat
"""


def _h3_film_kur(tmp_path: Path, *, guvenli_mod=None, shots=None) -> Path:
    film = tmp_path / "pt_film"
    (film / "00_brief").mkdir(parents=True)
    (film / "00_brief" / "brief.md").write_text(BRIEF_H3, encoding="utf-8")
    (film / "03_previz").mkdir(parents=True)
    if shots is None:
        shots = [
            {"id": "sc01_sh01", "engine": "h3", "duration_s": 3.0, "action": "walks slowly"},
            {"id": "sc01_sh02", "engine": "h3", "duration_s": 3.0, "action": "looks up"},
        ]
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({"aspect": "16:9", "territory": "TR", "h3_lisans_kabul": True, "shots": shots}),
        encoding="utf-8",
    )
    onay_veri = {"kip": "otomatik", "onaylar": {}}
    if guvenli_mod is not None:
        onay_veri["guvenli_mod"] = guvenli_mod
    (film / "onaylar.json").write_text(json.dumps(onay_veri), encoding="utf-8")
    return film


# ================================================================ PT-3


def test_pt3_cekim_guvenli_mod_varsayilan_ve_bool_okuma(tmp_path):
    film = _h3_film_kur(tmp_path)
    assert oto.cekim_guvenli_mod(film) is False

    (film / "onaylar.json").write_text(json.dumps({"guvenli_mod": True}), encoding="utf-8")
    assert oto.cekim_guvenli_mod(film) is True

    # Bool olmayan degerler sessizce True sayilmaz (varsayilan False)
    (film / "onaylar.json").write_text(json.dumps({"guvenli_mod": "true"}), encoding="utf-8")
    assert oto.cekim_guvenli_mod(film) is False


def test_pt3_pilot_guvenli_mod_sec_atomik_yazar_ve_durumda_doner(tmp_path):
    film = _h3_film_kur(tmp_path)
    assert pilot.durum(film)["guvenli_mod"] is False

    kayit_acik = pilot.olay_isle(film, "guvenli_mod_sec", {"guvenli_mod": True})
    assert kayit_acik["durum"] == "bosta"  # yurut baslatmaz, durumu degistirmez
    onaylar = json.loads((film / "onaylar.json").read_text(encoding="utf-8"))
    assert onaylar["guvenli_mod"] is True
    assert onaylar["kip"] == "otomatik"
    assert pilot.durum(film)["guvenli_mod"] is True

    pilot.olay_isle(film, "guvenli_mod_sec", {"guvenli_mod": False})
    assert pilot.durum(film)["guvenli_mod"] is False


@pytest.mark.parametrize("bad_veri", [{}, {"guvenli_mod": "true"}, {"guvenli_mod": 1}, {"guvenli_mod": None}])
def test_pt3_pilot_guvenli_mod_sec_bool_degilse_value_error(tmp_path, bad_veri):
    film = _h3_film_kur(tmp_path)
    with pytest.raises(ValueError):
        pilot.olay_isle(film, "guvenli_mod_sec", bad_veri)


def test_pt3_durak2_plan_ve_sure_tahmini_guvenli_mod_ile_degisir(tmp_path):
    film = _h3_film_kur(tmp_path)

    plan_std, dk_std = oto._durak2_plan(film, "orta", 6)
    h3_std = next(args for ad, komut, args in plan_std if ad == "h3_cekim" and komut == "cekim")
    assert "--guvenli-mod" not in h3_std

    # 1) Film ayari onaylar.json["guvenli_mod"] = True iken --guvenli-mod eklenir ve sure ~1.6x artar
    pilot.olay_isle(film, "guvenli_mod_sec", {"guvenli_mod": True})
    plan_film, dk_film = oto._durak2_plan(film, "orta", 6)
    h3_film = next(args for ad, komut, args in plan_film if ad == "h3_cekim" and komut == "cekim")
    assert "--guvenli-mod" in h3_film
    assert dk_film > dk_std
    assert round(dk_film / dk_std, 1) == pytest.approx(1.6, abs=0.2)

    # 2) Film ayari False iken CLI guvenli_mod=True bayragi da --guvenli-mod ekler
    pilot.olay_isle(film, "guvenli_mod_sec", {"guvenli_mod": False})
    plan_cli, dk_cli = oto._durak2_plan(film, "orta", 6, guvenli_mod=True)
    h3_cli = next(args for ad, komut, args in plan_cli if ad == "h3_cekim" and komut == "cekim")
    assert "--guvenli-mod" in h3_cli
    assert dk_cli == dk_film


def test_pt3_oto_baslat_durak2_guvenli_mod_bayragini_cekim_komutuna_gecirir(tmp_path, monkeypatch):
    film = _h3_film_kur(tmp_path, guvenli_mod=True)
    cagrilar = []

    def sahte_runner(komut, args):
        cagrilar.append((komut, list(args)))
        if komut == "cekim":
            return 1, "", "sahte durdurma"
        return 0, "", ""

    monkeypatch.setattr(oto, "_h3_ram_sorunu", lambda: "")
    monkeypatch.setattr(oto, "_prompt_zengin_yurut", lambda *a, **k: None)
    rc, _ = oto.baslat(film, durak=2, katman="orta", calistir=sahte_runner, mlx_bosalt_fn=lambda: None)
    assert rc == 1
    cekim_args = [args for komut, args in cagrilar if komut == "cekim"]
    assert len(cekim_args) == 1
    assert "--guvenli-mod" in cekim_args[0]

    # Varsayilan (guvenli_mod=False) iken --guvenli-mod ASLA eklenmez
    cagrilar.clear()
    pilot.olay_isle(film, "guvenli_mod_sec", {"guvenli_mod": False})
    rc2, _ = oto.baslat(film, durak=2, katman="orta", calistir=sahte_runner, mlx_bosalt_fn=lambda: None)
    assert rc2 == 1
    cekim_args2 = [args for komut, args in cagrilar if komut == "cekim"]
    assert len(cekim_args2) == 1
    assert "--guvenli-mod" not in cekim_args2[0]


def test_pt3_parca_sure_tahmini_guvenli_mod_carpani():
    std_sn = ck.parca_sure_tahmini("orta", [56], ilk_init=False, guvenli_mod=False)
    guv_sn = ck.parca_sure_tahmini("orta", [56], ilk_init=False, guvenli_mod=True)
    assert guv_sn == pytest.approx(std_sn * ck.GUVENLI_MOD_SURE_CARPANI, rel=1e-6)
    assert guv_sn > std_sn


def test_pt3_pilot_uretici_ve_cekim_engeli_guvenli_mod_ayari_kullanir(tmp_path, monkeypatch):
    # 2 plan * 6 dk = 12 dk (standart butce 15 dk'ya sigar); guvenli mod 12 * 1.6 = 19.2 dk > 15 dk -> butce engeli!
    film = _h3_film_kur(tmp_path)
    (film / "00_brief" / "brief.md").write_text(
        BRIEF_H3.replace("4 saat", "15 dk"),
        encoding="utf-8",
    )
    monkeypatch.setattr(oto, "durum_hesapla", lambda f: {"h3_lisans_gerekli": False})
    monkeypatch.setattr(pilot, "_bellek_engeli", lambda f: None)
    assert pilot._cekim_engeli(film) is None

    pilot.olay_isle(film, "guvenli_mod_sec", {"guvenli_mod": True})
    engel = pilot._cekim_engeli(film)
    assert engel and "bütçesi yetmiyor" in engel.lower()


# ================================================================ PT-1


def _amat_v02_benzeri_kaynaklar():
    """amat-v02 canli kanitinin birebir durumu: karar_a..k1 onay_bekliyor, cekim..k2 bekliyor,
    ama eski kodla muzik/sfx 'tamam' ve miks kapisi 'Olculecek final miks ciktisi yok.' uyarisinda."""
    tan = _adim_durumu.tanim()
    sira = [a["id"] for a in tan["adimlar"]]
    oto_k, akis_k, kapi_k = {}, {}, {}
    for a in tan["adimlar"]:
        k = a.get("kaynak") or ""
        tur, _, ad = k.partition(":")
        idx = sira.index(a["id"])
        if idx < sira.index("cekim"):
            if tur == "oto":
                if a["id"] == "niyet":
                    oto_k[ad] = {"durum": "tamam", "kaynak": "otomatik", "ozet": "Onayli"}
                else:
                    oto_k[ad] = {"durum": "tamam", "kaynak": "yonetmen", "ozet": "ok"}
            elif tur == "akis":
                akis_k[ad] = {"durum": "yapildi", "ozet": "ok", "onay": True}
            elif tur == "kapi":
                if a["id"] == "goz_denetimi":
                    kapi_k[ad] = {"durum": "uyari", "detay": "Otomatik kip: goz kaydi yok", "otomatik": True}
                else:
                    kapi_k[ad] = {"durum": "ok", "detay": "ok"}
    # Cekim yapilmadi, ama asagi-akista bayat muzik/sfx/kurgu + miks uyarisi var
    oto_k["cekim"] = {"durum": "bekliyor", "kaynak": None, "ozet": "0 take"}
    oto_k["muzik"] = {"durum": "tamam", "kaynak": "otomatik", "ozet": "muzik tamam"}
    oto_k["sfx"] = {"durum": "tamam", "kaynak": None, "ozet": "sfx tamam"}
    oto_k["kurgu"] = {"durum": "tamam", "kaynak": None, "ozet": "bayat kurgu"}
    kapi_k["editorial_gate/ses_miks"] = {"durum": "uyari", "detay": "Olculecek final miks ciktisi yok."}
    kilit_k = {"kilit_1": {"durum": "otomatik"}, "kilit_2": {"durum": "yok"}}
    dogrulama = {
        "look_belirli": {"durum": "gecti", "neden": "ok", "oneri": None, "olcum": {}},
        "look_tutarli": {"durum": "gecti", "neden": "ok", "oneri": None, "olcum": {}},
        "tek_kimlik": {"durum": "gecti", "neden": "ok", "oneri": None, "olcum": {}},
        "gercek_boy": {"durum": "uygulanmaz", "neden": "yok", "oneri": None, "olcum": {}},
        "motor_secili": {"durum": "gecti", "neden": "ok", "oneri": None, "olcum": {}},
        "animatik_var": {"durum": "gecti", "neden": "ok", "oneri": None, "olcum": {}},
        "take_gorunur": {"durum": "eksik", "neden": "Secili take yok.", "oneri": None, "olcum": {}},
        "kesilemez_an": {"durum": "eksik", "neden": "Secili take yok.", "oneri": None, "olcum": {}},
        "master_olcum": {"durum": "eksik", "neden": "Master yok.", "oneri": None, "olcum": {}},
    }
    return {
        "oto": oto_k,
        "akis": akis_k,
        "kapi": kapi_k,
        "kilit": kilit_k,
        "dogrulama": dogrulama,
        "karar": {"karar_a": {"durum": None}, "k3": {"durum": None}, "_kipi": "engelle"},
    }


def _amat_v02_tmp_film_kur(tmp_path: Path) -> Path:
    """amat-v02'nin disk durumunu (pilot.json hata|miks, oto.json muzik_tamam/sfx_tamam, onaylar.json otomatik)
    yalniz tmp_path altinda kurar."""
    film = tmp_path / "amat_replica"
    for d in ("00_brief", "01_bible", "02_senaryo", "03_previz/keyframes", "03_previz/animatic",
              "04_cekim", "05_kurgu", "06_ses/muzik", "06_ses/sfx"):
        (film / d).mkdir(parents=True, exist_ok=True)
    (film / "00_brief" / "brief.md").write_text(BRIEF_H3, encoding="utf-8")
    (film / "00_brief" / "anlatim.md").write_text("Gece sehirde kisa bir yolculuk.", encoding="utf-8")
    (film / "02_senaryo" / "sinopsis.md").write_text("Kisa bir yolculuk.", encoding="utf-8")
    (film / "02_senaryo" / "hikaye.json").write_text(
        json.dumps({
            "sinopsis": {"durum": "onayli", "onay": {"kaynak": "yonetmen", "not": "ok"}},
            "senaryo": {"durum": "onayli", "onay": {"kaynak": "yonetmen", "not": "ok"}},
        }),
        encoding="utf-8",
    )
    (film / "02_senaryo" / "senaryo.json").write_text(
        json.dumps({"gecis": 2, "sahneler": [{"id": "sc01", "baslik": "Giris", "aksiyon": "Yurur", "detay": True}]}),
        encoding="utf-8",
    )
    dna = _look_dna.sablon()
    dna["yonetmen_dili"]["kamera_mizaci"] = "sabit kadraj"
    dna["isik_profili"]["sicaklik_tanim"] = "soguk gece"
    _look_dna.kaydet(film, dna)
    (film / "continuity.json").write_text(
        json.dumps({
            "characters": {"kahraman": {"tr": "Kahraman", "description": "Koyu palto", "ref": "01_bible/ref.png"}},
            "locations": {},
            "objects": {},
            "time_of_day": {},
        }),
        encoding="utf-8",
    )
    (film / "01_bible" / "ref.png").write_bytes(b"png")
    (film / "03_previz" / "keyframes" / "sc01_sh01__s1.png").write_bytes(b"png")
    (film / "03_previz" / "storyboard_p1.png").write_bytes(b"png")
    (film / "03_previz" / "animatic" / "animatic-v1.mp4").write_bytes(b"mp4")
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({
            "aspect": "16:9",
            "territory": "TR",
            "h3_lisans_kabul": True,
            "shots": [{
                "id": "sc01_sh01",
                "engine": "h3",
                "duration_s": 3.0,
                "action": "walks",
                "keyframe": "03_previz/keyframes/sc01_sh01__s1.png",
                "keyframe_kaynak": "otomatik",
                "niyet": {"plan_turu": "duragan", "asil_an": "Yurur", "kaynak": "otomatik"},
            }],
        }),
        encoding="utf-8",
    )
    (film / "06_ses" / "cue_sheet.json").write_text(
        json.dumps({"cues": [{"id": "1M1", "tema": "A", "giris": 0, "cikis": 3, "secili": "06_ses/muzik/1M1.wav"}]}),
        encoding="utf-8",
    )
    (film / "06_ses" / "muzik" / "1M1.wav").write_bytes(b"RIFF")
    (film / "06_ses" / "sound.json").write_text(json.dumps({"items": []}), encoding="utf-8")
    import _kapi

    sb_ozet = _kapi.dosya_ozeti(_kapi.storyboard_dosyalari(film))
    (film / "onaylar.json").write_text(
        json.dumps({
            "hat_surumu": "2.9.0",
            "omurga_kapi": "engelle",
            "kip": "otomatik",
            "onaylar": {
                "storyboard": {"ozet": sb_ozet, "kaynak": "otomatik", "not": "Otomatik pilot"},
                "tema": {"A": {"ozet": "xyz", "kaynak": "otomatik", "not": "Otomatik pilot"}},
            },
            "atlamalar": [],
        }),
        encoding="utf-8",
    )
    (film / "oto.json").write_text(
        json.dumps({
            "durum": "duraklatildi",
            "aktif_durak": 2,
            "durdur_istendi": False,
            "baglanti_tamam": True,
            "sureklilik_tamam": True,
            "referanslar_tamam": True,
            "niyet_tamam": True,
            "keyframes_tamam": True,
            "muzik_tamam": True,
            "sfx_tamam": True,
            "blender_cekim_bekliyor": True,
            "son_hata": "miks: Olculecek final miks ciktisi yok.",
        }),
        encoding="utf-8",
    )
    (film / "pilot.json").write_text(
        json.dumps({
            "durum": "hata",
            "adim": "miks",
            "karar": None,
            "is": None,
            "sor": [],
            "gecmis": [],
            "uyarilar": [],
            "teslim": None,
            "son_hata": "Olculecek final miks ciktisi yok.",
            "bekleyen_geri_sar": None,
            "bekleme_nedeni": None,
            "yurutucu_pid": None,
            "hata_ayrinti": None,
        }),
        encoding="utf-8",
    )
    return film


def test_pt1_d_pv2_cekim_bekliyorken_asagi_akis_gecti_veya_kaldi_olmaz():
    tan = _adim_durumu.tanim()
    sonuc = _adim_durumu.birlestir(tan, _amat_v02_benzeri_kaynaklar())
    by_id = {a["id"]: a for a in sonuc["adimlar"]}

    assert sonuc["siradaki"] == "karar_a"
    assert by_id["cekim"]["durum"] == "bekliyor"
    # Cekim tamamlanmamisken kurgu/sfx/muzik 'gecti' sayilmaz, sira_disi isaretlenir
    for aid in ("kurgu", "sfx", "muzik"):
        assert by_id[aid]["durum"] == "sira_disi", aid
        assert by_id[aid]["sira_disi"] is True, aid
        assert by_id[aid]["dogrulandi"] is False, aid
    # Miks 'kaldi' sayilip ozeti/pilotu kilitlemez
    assert by_id["miks"]["durum"] != "kaldi"
    assert by_id["miks"]["dogrulandi"] is False
    assert "Miks" not in sonuc["ozet"]
    assert "kaldı" not in sonuc["ozet"]
    assert sonuc["kosu"] == {"hedef_karar": "karar_a", "kalan": 1}


def test_pt1_a_kuyruk_bayat_asagi_akis_kaldi_ile_kilitlenmez():
    """Ust adim (karar_a veya cekim) siradayken asagi-akista kaldi gorunen miks pilotu kilitlemez."""
    tan = _adim_durumu.tanim()
    omurga = {
        "adimlar": [
            {"id": "karar_a", "durum": "onay_bekliyor", "neden": "Karar A bekliyor"},
            {"id": "cekim", "durum": "bekliyor", "neden": ""},
            {"id": "miks", "durum": "kaldi", "neden": "Olculecek final miks ciktisi yok."},
        ],
        "siradaki": "karar_a",
        "bitti": False,
        "kip": "otomatik",
    }
    eylem = _kuyruk.sonraki_eylem(omurga, {"durum": "calisiyor", "sor": [], "teslim": None}, tan)
    assert eylem["tur"] == "oto_karar"
    assert eylem["adim"] == "karar_a"

    # Cekim siradayken asagi-akistaki miks kaldi olsa bile cekim calisir
    omurga2 = {
        "adimlar": [
            {"id": "cekim", "durum": "sirada", "neden": ""},
            {"id": "miks", "durum": "kaldi", "neden": "Olculecek final miks ciktisi yok."},
        ],
        "siradaki": "cekim",
        "bitti": False,
        "kip": "otomatik",
    }
    eylem2 = _kuyruk.sonraki_eylem(omurga2, {"durum": "calisiyor", "sor": [], "teslim": None}, tan)
    assert eylem2["tur"] == "calistir"
    assert eylem2["adim"] == "cekim"


def test_pt1_b_yeniden_dene_amat_v02_bayat_miks_hatasindan_kurtulup_ilerler(tmp_path, monkeypatch):
    """'Yeniden dene' (basla + pilot yurut) 0 sn'de hata|miks'te kalmaz; karar_a -> ... -> cekim yurur."""
    film = _amat_v02_tmp_film_kur(tmp_path)
    monkeypatch.setattr(_adim_durumu, "kaynaklari_oku", lambda f: (_amat_v02_benzeri_kaynaklar(), []))
    monkeypatch.setattr(pilot, "_cekim_engeli", lambda f: None)

    oto_adimlar = []
    calistirilan = []

    def sahte_oto_karar(f, adim, runner):
        oto_adimlar.append(adim)
        return adim, f"otomatik:{adim}"

    def sahte_calistir(f, adim, runner):
        calistirilan.append(adim)
        # Cekim adimina ulastigimizi kanitlayip temiz durduralim
        raise _pilot_uretici.LisansBekliyor([])

    monkeypatch.setattr(_pilot_uretici, "oto_karar", sahte_oto_karar)
    monkeypatch.setattr(_pilot_uretici, "calistir", sahte_calistir)

    # Kullanici GUI'den "Yeniden dene" -> basla + yurut
    k_basla = pilot.olay_isle(film, "basla", {})
    assert k_basla["durum"] == "calisiyor"
    assert k_basla["son_hata"] is None
    assert k_basla["adim"] != "miks"

    sonuc = pilot.yurut(film)
    assert oto_adimlar == ["karar_a", "niyet", "goz_denetimi", "k1"]
    assert calistirilan == ["cekim"]
    assert sonuc["pilot"]["adim"] == "cekim"
    assert sonuc["pilot"]["durum"] == "bekliyor"
    assert sonuc["pilot"]["son_hata"] is None


def test_pt1_c_geri_sar_ve_bekleyen_geri_sar_asagi_akis_pilot_ve_oto_kayitlarini_sifirlar(tmp_path, monkeypatch):
    """'Karar A asamasindan yeniden ilerle' (geri_sar + bekleyen_geri_sar) hem pilot.json hem oto.json
    bayat asagi-akis bayraklarini sifirlar ve karar_a'dan gercekten ilerler."""
    film = _amat_v02_tmp_film_kur(tmp_path)
    # Gecmis ve sor icinde asagi-akis kayitlari da olsun
    _pilot_kayit.yaz(
        film,
        {
            **_pilot_kayit.oku(film),
            "sor": ["dailies"],
            "gecmis": [
                {"adim": "sinopsis", "ad": "Sinopsis", "soz": "ok", "kaynak": "yonetmen", "zaman": "t"},
                {"adim": "k1", "ad": "K1", "soz": "oto", "kaynak": "otomatik", "zaman": "t"},
            ],
            "bekleme_nedeni": "Eski bekleme",
        },
    )
    monkeypatch.setattr(_adim_durumu, "kaynaklari_oku", lambda f: (_amat_v02_benzeri_kaynaklar(), []))

    k = pilot.olay_isle(film, "geri_sar", {"adim": "karar_a"})
    assert k["durum"] == "calisiyor"
    assert k["adim"] == "karar_a"
    assert k["son_hata"] is None
    assert k["hata_ayrinti"] is None
    assert k["bekleme_nedeni"] is None
    assert [g["adim"] for g in k["gecmis"]] == ["sinopsis"]
    assert "dailies" not in k["sor"]

    oto_sonra = json.loads((film / "oto.json").read_text(encoding="utf-8"))
    assert oto_sonra["durum"] == "hazir"
    assert oto_sonra["son_hata"] is None
    for bayrak in ("niyet_tamam", "keyframes_tamam", "muzik_tamam", "sfx_tamam", "blender_cekim_bekliyor"):
        assert bayrak not in oto_sonra, f"bayat bayrak temizlenmedi: {bayrak}"
    # Karar A oncesi bayraklar korunur
    assert oto_sonra["sureklilik_tamam"] is True
    assert oto_sonra["baglanti_tamam"] is True

    # Ayni temizlik _bekleyen_geri_sar_uygula yolunda da calisir
    (film / "oto.json").write_text(
        json.dumps({"durum": "hata", "son_hata": "eski", "muzik_tamam": True, "sfx_tamam": True, "baglanti_tamam": True}),
        encoding="utf-8",
    )
    sira = [a["id"] for a in _adim_durumu.tanim()["adimlar"]]
    kayit_gpu = {**_pilot_kayit.oku(film), "durum": "hata", "adim": "miks", "son_hata": "eski", "bekleyen_geri_sar": "karar_a"}
    k_bek = pilot._bekleyen_geri_sar_uygula(film, kayit_gpu, sira)
    assert k_bek["adim"] == "karar_a"
    assert k_bek["son_hata"] is None
    assert k_bek["bekleyen_geri_sar"] is None
    oto_bek = json.loads((film / "oto.json").read_text(encoding="utf-8"))
    assert "muzik_tamam" not in oto_bek and "sfx_tamam" not in oto_bek
    assert oto_bek["durum"] == "hazir" and oto_bek["baglanti_tamam"] is True


def test_pt1_gercek_hesapla_amat_v02_tmp_kopyasinda_geri_sar_ve_yurut(tmp_path, monkeypatch):
    """kaynaklari_oku mocklamadan gercek _adim_durumu.hesapla ile amat-v02 disk kopyasinda:
    1) PV-2: cekim yokken muzik/sfx sira_disi, miks bekliyor, ozette Miks yok.
    2) geri_sar('karar_a') + yurut: karar_a -> niyet -> goz_denetimi -> k1 -> cekim ilerler."""
    import _dogrulayici

    film = _amat_v02_tmp_film_kur(tmp_path)
    monkeypatch.setattr(_dogrulayici, "sure_olc", lambda _v: 3.0)
    monkeypatch.setattr(pilot, "_cekim_engeli", lambda _f: None)

    d0 = pilot.durum(film)
    by_id = {a["id"]: a for a in d0["omurga"]["adimlar"]}
    assert d0["omurga"]["siradaki"] == "karar_a"
    assert by_id["cekim"]["durum"] == "bekliyor"
    assert by_id["muzik"]["durum"] == "sira_disi" and by_id["muzik"]["sira_disi"] is True
    assert by_id["sfx"]["durum"] == "sira_disi" and by_id["sfx"]["sira_disi"] is True
    assert by_id["miks"]["durum"] == "bekliyor" and by_id["miks"]["dogrulandi"] is False
    assert "Miks" not in d0["omurga"]["ozet"]

    # Geri sar + yurut (yalniz cekim adiminda sahte duraklat)
    calistirilan = []

    def sahte_calistir(f, adim, runner):
        calistirilan.append(adim)
        raise _pilot_uretici.LisansBekliyor([])

    def sahte_runner(komut, args):
        return 0, "", ""

    monkeypatch.setattr(_pilot_uretici, "calistir", sahte_calistir)
    pilot.olay_isle(film, "geri_sar", {"adim": "karar_a"}, calistir=sahte_runner)
    d1 = pilot.yurut(film, calistir=sahte_runner)
    assert calistirilan == ["cekim"]
    assert d1["pilot"]["adim"] == "cekim"
    assert d1["pilot"]["durum"] == "bekliyor"
    assert d1["pilot"]["son_hata"] is None
    assert "karar_a" in [g["adim"] for g in d1["pilot"]["gecmis"]]


def test_pt1_d_cekim_tamamlaninca_muzik_dz10_normal_degerlendirilir():
    """PV-2 kapisi yalniz cekim eksik/bekliyorken devrededir; cekim gecti + k2 gecilince muzik normal 'gecti' olur."""
    tan = _adim_durumu.tanim()
    k = _amat_v02_benzeri_kaynaklar()
    k["oto"]["cekim"] = {"durum": "tamam", "kaynak": None, "ozet": "1 take"}
    k["dogrulama"]["take_gorunur"] = {"durum": "gecti", "neden": "ok", "oneri": None, "olcum": {}}
    k["kapi"]["production_gate/take_secimi"] = {"durum": "ok", "detay": "ok"}
    k["dogrulama"]["kesilemez_an"] = {"durum": "uygulanmaz", "neden": "yok", "oneri": None, "olcum": {}}
    k["kilit"]["kilit_2"] = {"durum": "ok"}
    k["karar"]["karar_a"] = {"durum": "ok", "not": "ok"}
    k["oto"]["niyet"] = {"durum": "tamam", "kaynak": "yonetmen", "ozet": "ok"}
    k["kapi"]["look_gate/keyframe_goz"] = {"durum": "ok", "detay": "ok"}
    k["kilit"]["kilit_1"] = {"durum": "ok"}
    sonuc = _adim_durumu.birlestir(tan, k)
    by_id = {a["id"]: a for a in sonuc["adimlar"]}
    assert by_id["cekim"]["durum"] == "gecti"
    assert by_id["muzik"]["durum"] == "gecti" and by_id["muzik"]["sira_disi"] is False
    assert by_id["sfx"]["durum"] == "gecti" and by_id["sfx"]["sira_disi"] is False
    assert by_id["miks"]["durum"] == "kaldi"
    assert sonuc["siradaki"] == "miks"


