"""Paket DZ-B (8 madde) TDD dogrulama testleri:
DZ-2, DZ-5, DZ-10, DZ-B1, DZ-B2, DZ-B3, DZ-B4, DZ-B5.

Tum testler sahte/mock runner ve gecici tmp_path uzerinde calisir; GPU, sd-cli veya canli MLX-Serve cagrisi yoktur.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _karakter_sayfa as ks  # noqa: E402
import _karakter_sayfa_komut as kk  # noqa: E402
import _karakter_yapilandir as ky  # noqa: E402
import _kart_oner as ko  # noqa: E402
import _kart_profil as kp  # noqa: E402
import _pilot_kayit  # noqa: E402
import _pilot_uretici  # noqa: E402
import _plan_bagla as pb  # noqa: E402
import _senaryo  # noqa: E402
import _sureklilik as su  # noqa: E402
import _sureklilik_kalite as sk  # noqa: E402
import _tarif_denetim as td  # noqa: E402
import gorsel  # noqa: E402
import hikaye  # noqa: E402
import oto  # noqa: E402
import pilot  # noqa: E402

PLAN_LISTESI_ANLATIM = (
    "1. sc01_sh01 (4 sn) · Galata Gece: Dolunay altında Deli Marangoz Galata sokaklarında sis içinden çıkar.\n"
    "2. sc01_sh02 (4 sn) · Tersane Rıhtımı: Gece yarısı tersane rıhtımında AMAT kalyonu karanlıkta bekler.\n"
    "3. sc02_sh01 (4 sn) · Kaptan Kamarası: Süleyman Reis harita masasında pirinç kum saatini çevirir.\n"
)

MINIMAL_BRIEF = (
    "# Brief: Test Filmi\n"
    "- Amaç: 1670 Osmanlı gece gerilim kısa filmi\n"
    "- Süre hedefi: 30 sn\n"
    "- Platform ve en-boy oranı: YouTube 16:9\n"
    "- Gösterim bölgesi (ülkeler, ISO kodu): TR\n"
    "- GPU bütçesi (en fazla kaç saat üretim): 4 saat\n"
)


def _yaz_json(p: Path, veri: dict) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(veri, ensure_ascii=False, indent=2), encoding="utf-8")


def _oku_json(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def _baz_film(tmp_path: Path, ad: str = "dzb_film", brief: str = MINIMAL_BRIEF, anlatim: str = "") -> Path:
    film = tmp_path / ad
    for alt in ("00_brief", "01_bible", "02_senaryo", "03_previz", "04_cekim", "05_kurgu", "06_ses"):
        (film / alt).mkdir(parents=True, exist_ok=True)
    (film / "00_brief" / "brief.md").write_text(brief, encoding="utf-8")
    if anlatim:
        (film / "00_brief" / "anlatim.md").write_text(anlatim, encoding="utf-8")
    _yaz_json(film / "continuity.json", {"characters": {}, "locations": {}, "objects": {}, "time_of_day": {}})
    _yaz_json(film / "03_previz" / "shotlist.json", {"aspect": "16:9", "fps": 24, "territory": "TR", "h3_lisans_kabul": True, "shots": []})
    return film


def _tam_insan_alanlari(**degisen: str) -> dict[str, str]:
    baz = {
        "yas": "aged man in his late fifties",
        "yapi": "average weathered frame, slightly stooped shoulders",
        "yuz": "angular hollow-cheeked face, old cheek scar",
        "goz": "pale grey deep-set eyes, heavy brows",
        "sac": "long tangled iron-grey hair, rough grey beard",
        "ten": "weathered pale skin, sun-creased pores",
        "kiyafet": "tattered black wool cloak over patched linen tunic",
        "ayakkabi": "barefoot with calloused dirt-dusted weathered feet",
        "eller": "calloused carpenter hands, thick knuckles",
        "tasinan": "iron hammer tucked in rope belt",
        "palet": "charcoal black wool, faded grey, iron",
        "ayirt": "diagonal left cheek scar and frayed cloak hem",
    }
    baz.update(degisen)
    return baz


def _ham_yapilandir(**degisen) -> dict:
    en = _tam_insan_alanlari()
    tr = {
        "yas_tr": "ellilerinin sonunda yaşlı adam",
        "yapi_tr": "yıpranmış orta yapı, hafif düşük omuzlar",
        "yuz_tr": "köşeli çökük yanaklı yüz, derin alın kırışıklıkları, yanakta eski yara izi",
        "goz_tr": "soluk gri çukur gözler, kalın çatık kaşlar",
        "sac_tr": "uzun dağınık kır saç, bakımsız gri sakal",
        "ten_tr": "yıpranmış solgun ten, gözenekli yanaklar",
        "kiyafet_tr": "yırtık kara kalın yün aba, yamalı koyu keten gömlek",
        "ayakkabi_tr": "yalınayak, nasırlı ve tozlu yıpranmış ayaklar",
        "eller_tr": "nasırlı marangoz elleri, kalın eklemler, çatlak tırnaklar",
        "tasinan_tr": "ip kemere sıkıştırılmış ağır demir çekiç",
        "palet_tr": "kömür siyahı yün, soluk is grisi, kararmış demir",
        "ayirt_tr": "sol yanakta çapraz derin yara izi ve saçaklanmış kara aba eteği",
    }
    ham = {"tur": "insan", **en, **tr, "onerilen_alanlar": ["goz", "ten", "palet"], "ayiklanan": []}
    ham.update(degisen)
    return ham


# =============================================================================
# DZ-2: Pilot hikaye zinciri (sinopsis atlandi kaydi + senaryo.model bos degil)
# =============================================================================


def test_dz2_plan_listesi_sinopsis_atlandi_kaydi_yazar_ve_mevcut_sinopsisi_ezmez(tmp_path):
    film = _baz_film(tmp_path, "dz2_sinopsis", anlatim=PLAN_LISTESI_ANLATIM)
    hikaye.anlatim_tur_yaz(film, "plan_listesi")

    # oto._durak1_adim_yurut sinopsis adimi sessiz bos gecmek yerine hikaye.json["sinopsis"] yazar
    uyarilar: list[str] = []
    hata = oto._durak1_adim_yurut(film, "sinopsis", "bekliyor", lambda k, a: (0, "", ""), [], uyarilar)
    assert hata is None
    hk = _oku_json(film / "02_senaryo" / "hikaye.json")
    sin = hk.get("sinopsis") or {}
    assert sin.get("durum") == "atlandi"
    assert sin.get("neden") and "plan_listesi" in sin.get("neden", "")

    # baslat(durak=1) taze zincirde de sinopsis atlandi kaydini korur/yazar (sinopsis.md yoksa)
    film2 = _baz_film(tmp_path, "dz2_baslat", anlatim=PLAN_LISTESI_ANLATIM)
    rc, _ = oto.baslat(film2, durak=1, dry_run=False, calistir=lambda k, a: (1, "", "stop"))
    assert rc == 1
    hk2 = _oku_json(film2 / "02_senaryo" / "hikaye.json")
    assert (hk2.get("sinopsis") or {}).get("durum") == "atlandi"
    assert (hk2.get("sinopsis") or {}).get("neden")

    # Mevcut sinopsis.md dosyasi varsa asla ezilmez
    film3 = _baz_film(tmp_path, "dz2_sinopsis_var", anlatim=PLAN_LISTESI_ANLATIM)
    hikaye.anlatim_tur_yaz(film3, "plan_listesi")
    sin_p = film3 / "02_senaryo" / "sinopsis.md"
    sin_p.write_text("Yönetmenin elle yazdığı sinopsis metni.\n", encoding="utf-8")
    _yaz_json(
        film3 / "02_senaryo" / "hikaye.json",
        {**_oku_json(film3 / "02_senaryo" / "hikaye.json"), "sinopsis": {"durum": "onayli", "model": "elle"}},
    )
    oto._durak1_adim_yurut(film3, "sinopsis", "tamam", lambda k, a: (0, "", ""), [], [])
    assert sin_p.read_text(encoding="utf-8").strip() == "Yönetmenin elle yazdığı sinopsis metni."
    assert _oku_json(film3 / "02_senaryo" / "hikaye.json")["sinopsis"]["durum"] == "onayli"


def test_dz2_senaryo_model_plan_listesi_ve_normal_yolda_asla_bos_degil(tmp_path, monkeypatch, capsys):
    # 1) Plan listesi yolu: plan-ice-aktar + kaydet + onayla
    film = _baz_film(tmp_path, "dz2_model_plan", anlatim=PLAN_LISTESI_ANLATIM)
    monkeypatch.setattr(hikaye._ortak, "film_yolu", lambda _f: film)
    hikaye.k_plan_ice_aktar(argparse.Namespace(film=str(film), yaz=True, yeniden=False, json=True))
    capsys.readouterr()

    sen_disk = _oku_json(film / "02_senaryo" / "senaryo.json")
    hk_disk = _oku_json(film / "02_senaryo" / "hikaye.json")
    assert sen_disk.get("model") == "plan_listesi"
    assert hk_disk["senaryo"].get("model") == "plan_listesi"

    # senaryo.json model bosaltilsa bile kaydet/onayla bos model yazmaz
    sen_disk["model"] = ""
    _yaz_json(film / "02_senaryo" / "senaryo.json", sen_disk)
    hk_disk["senaryo"]["model"] = ""
    _yaz_json(film / "02_senaryo" / "hikaye.json", hk_disk)

    kaydet_dosya = tmp_path / "kaydet.json"
    _yaz_json(kaydet_dosya, {"sahneler": sen_disk["sahneler"]})
    hikaye.k_kaydet_senaryo(argparse.Namespace(film=str(film), dosya=str(kaydet_dosya), json=True))
    capsys.readouterr()
    assert _oku_json(film / "02_senaryo" / "senaryo.json").get("model") == "plan_listesi"
    assert _oku_json(film / "02_senaryo" / "hikaye.json")["senaryo"].get("model") == "plan_listesi"

    # k_senaryo hedef bos (plan_listesi sahneleri zaten detayli) iken de model plan_listesi kalir
    hikaye.k_senaryo(argparse.Namespace(film=str(film), sahne=None, not_="", yeniden=False, json=True, gecis=2))
    capsys.readouterr()
    assert _oku_json(film / "02_senaryo" / "senaryo.json").get("model") == "plan_listesi"
    assert _oku_json(film / "02_senaryo" / "hikaye.json")["senaryo"].get("model") == "plan_listesi"

    # 2) Normal uretim yolu: _senaryo_yaz bos model ile cagrilirsa bile bos birakmaz
    film2 = _baz_film(tmp_path, "dz2_model_normal", anlatim="Kısa bir drama.")
    monkeypatch.setattr(hikaye._yorumcu, "hikaye_modeli", lambda: "test/hikaye-llm")
    hikaye._senaryo_yaz(film2, {"sahneler": [{"id": "s01", "no": 1, "baslik": "Giris", "detay": True}]})
    hikaye._senaryo_durum_yaz(film2, "taslak", model="", ust="u1", kaynak="uretim")
    assert _oku_json(film2 / "02_senaryo" / "senaryo.json").get("model") == "test/hikaye-llm"
    assert _oku_json(film2 / "02_senaryo" / "hikaye.json")["senaryo"].get("model") == "test/hikaye-llm"


# =============================================================================
# DZ-5: Sahne baglari (4 grup) + genisletilmis TR/EN saat eslestirme
# =============================================================================


def test_dz5_saat_esles_tr_en_esanlamlilar_ve_pv5_korunur():
    tek_gece = {"deep_night": {"description": "deep pitch night with cold mist", "tr": "gece"}}
    for metin in (
        "Gece yarısı rıhtımda fener yanar.",
        "Dolunay altında siluet görünür.",
        "Ay ışığı suya vurur.",
        "Mehtap altında kalyon süzülür.",
        "Karanlıkta iskelede bekler.",
        "Zifiri karanlık çöker.",
        "Midnight harbor under full moon and moonlight.",
        "In total darkness at night on the dock.",
    ):
        bilgi = pb.plan_metinleri({"id": "sh", "action": metin})
        assert pb._saat_esles(bilgi, tek_gece) == "deep_night", metin

    # PV-5 / BG korunumu: 'karanlik su' ve 'karanlik sessiz dalga' fiziksel sifat olarak gece saati sayilmaz, alacakaranlik celiskisi gecmez
    su_bilgi = pb.plan_metinleri({"id": "sc03_sh06", "action": "Elindeki pirinç boruyu üfler, karanlık suya sessizce bakar."})
    assert pb._saat_esles(su_bilgi, tek_gece) == ""
    dalga_bilgi = pb.plan_metinleri({"id": "sc01_sh02", "action": "Karanlık sessiz dalga."})
    assert pb._saat_esles(dalga_bilgi, tek_gece) == ""
    alaca_bilgi = pb.plan_metinleri({"id": "sh_alaca", "action": "Alacakaranlıkta gökyüzü kızarır."})
    assert pb._saat_esles(alaca_bilgi, tek_gece) == ""

    # Safak / tan / gun dogumu / alacakaranlik / gun batimi / aksam / gunduz / oglen
    tum_saatler = {
        "gece_sis": {"description": "deep foggy night", "tr": "gece"},
        "safak_vakti": {"description": "cold grey dawn at sunrise", "tr": "şafak"},
        "alacakaranlik_saat": {"description": "violet dusk twilight after sunset", "tr": "alacakaranlık"},
        "aksam_vakti": {"description": "warm evening light", "tr": "akşam"},
        "gunduz_acik": {"description": "bright daytime midday sun", "tr": "gündüz"},
    }
    ornekler = [
        ("Tan yeri ağarırken gün doğumu başlar.", "safak_vakti"),
        ("Dawn mist over the harbor.", "safak_vakti"),
        ("Gün batımı sonrası alacakaranlık çöker.", "alacakaranlik_saat"),
        ("Dusk and twilight over the sea.", "alacakaranlik_saat"),
        ("Akşam vakti dükkân kapanır.", "aksam_vakti"),
        ("Öğlen güneşinde gündüz kalabalığı.", "gunduz_acik"),
    ]
    for metin, beklenen in ornekler:
        bilgi = pb.plan_metinleri({"id": "sh", "action": metin})
        assert pb._saat_esles(bilgi, tum_saatler) == beklenen, (metin, beklenen)


def test_dz5_baglanti_ve_sahne_baglama_dort_grubu_baglar_ve_onayliya_dokunmaz(tmp_path, monkeypatch, capsys):
    cont = {
        "characters": {
            "deli_marangoz": {"description": "old Ottoman carpenter", "tr": "Deli Marangoz", "tur": "insan"},
            "suleyman_reis": {"description": "Ottoman captain", "tr": "Süleyman Reis", "tur": "insan"},
        },
        "locations": {
            "galata_sokak": {"description": "stone street near Galata Tower", "tr": "Galata sokağı"},
            "kaptan_kamara": {"description": "wooden captain cabin with map table", "tr": "kaptan kamarası"},
        },
        "time_of_day": {
            "gece_dolunay": {"description": "silver full moonlight at night", "tr": "dolunaylı gece"},
            "safak_vakti": {"description": "cold misty dawn", "tr": "şafak"},
        },
        "objects": {
            "galleon_amat": {"description": "black Ottoman war galleon AMAT", "tr": "AMAT kalyonu", "tur": "tasit"},
            "brass_hourglass": {"description": "brass hourglass with golden sand", "tr": "pirinç kum saati", "tur": "donem_esya"},
        },
    }
    sahneler = [
        {
            "id": "s01", "no": 1, "baslik": "Galata Gecesi", "slugline": "DIŞ. GALATA SOKAĞI - AY IŞIĞI",
            "ozet": "Ay ışığında Deli Marangoz Galata sokağında AMAT kalyonuna bakar.",
            "olay": "Deli Marangoz dolunay altında Galata taş sokağında durur, uzakta AMAT kalyonu görünür.",
            "karakterler": [], "mekan": "", "saat": "", "nesneler": [],
            "planlar": ["sc01_sh01"], "detay": True, "yeni_oneriler": [],
        },
        {
            "id": "s02", "no": 2, "baslik": "Kamara Şafak", "slugline": "İÇ. KAPTAN KAMARASI - TAN VAKTİ",
            "ozet": "Süleyman Reis tan vaktinde kaptan kamarasında kum saatini çevirir.",
            "olay": "Şafak sökerken Süleyman Reis kaptan kamarasındaki masada pirinç kum saatini ters çevirir.",
            "karakterler": [], "mekan": "", "saat": "", "nesneler": [],
            "planlar": ["sc02_sh01"], "detay": True, "yeni_oneriler": [],
        },
    ]
    shots = [
        {"id": "sc01_sh01", "action": "Dolunay altında Deli Marangoz Galata sokağında AMAT kalyonunu izler.",
         "characters": [], "location": "", "time": "", "props": []},
        {"id": "sc02_sh01", "action": "Şafak vakti Süleyman Reis kaptan kamarasında kum saatini çevirir.",
         "characters": [], "location": "", "time": "", "props": []},
    ]
    film = _baz_film(tmp_path, "dz5_sahneler")
    _yaz_json(film / "continuity.json", cont)
    _yaz_json(film / "02_senaryo" / "senaryo.json", {"model": "plan_listesi", "sahneler": sahneler})
    _yaz_json(film / "03_previz" / "shotlist.json", {"aspect": "16:9", "fps": 24, "shots": shots})
    monkeypatch.setattr(hikaye._ortak, "film_yolu", lambda _f: film)

    # Salt-okunur k_baglanti dosyayi degistirmeden 4-grup oneri raporlar
    hikaye.k_baglanti(argparse.Namespace(film=str(film), json=True))
    oniz = json.loads(capsys.readouterr().out)
    assert "sahne_bag_onerileri" in oniz
    assert _oku_json(film / "02_senaryo" / "senaryo.json")["sahneler"][0]["mekan"] == ""

    # k_baglanti --yaz hem planlari hem sahneleri 4 grupta baglar
    hikaye.k_baglanti(argparse.Namespace(film=str(film), yaz=True, kaynak="yonetmen", json=True))
    capsys.readouterr()
    s1, s2 = _oku_json(film / "02_senaryo" / "senaryo.json")["sahneler"]
    assert s1["karakterler"] == ["deli_marangoz"]
    assert s1["mekan"] == "galata_sokak"
    assert s1["saat"] == "gece_dolunay"
    assert "galleon_amat" in s1["nesneler"]

    assert s2["karakterler"] == ["suleyman_reis"]
    assert s2["mekan"] == "kaptan_kamara"
    assert s2["saat"] == "safak_vakti"
    assert "brass_hourglass" in s2["nesneler"]

    # _senaryo.kimlikleri_sahnelere_yay da props -> nesneler yayar
    film_yay = _baz_film(tmp_path, "dz5_yay")
    _yaz_json(film_yay / "continuity.json", cont)
    _yaz_json(film_yay / "02_senaryo" / "senaryo.json", {"model": "plan_listesi", "sahneler": [
        {"id": "s01", "no": 1, "baslik": "A", "mekan": "", "saat": "", "karakterler": [], "nesneler": [], "planlar": ["sc01_sh01"]},
    ]})
    deg = _senaryo.kimlikleri_sahnelere_yay(film_yay, [
        {"shot": "sc01_sh01", "location": "kaptan_kamara", "time": "safak_vakti", "characters": ["suleyman_reis"], "props": ["brass_hourglass"]},
    ])
    assert deg == ["s01"]
    assert _oku_json(film_yay / "02_senaryo" / "senaryo.json")["sahneler"][0]["nesneler"] == ["brass_hourglass"]


# =============================================================================
# DZ-10: Pilot muzik sirasi ve MLX bekleme kapisi
# =============================================================================


def test_dz10_durak2_cekim_once_calisir_ve_mlx_kapaliyken_muzik_bekliyor_kapisi(tmp_path):
    film = _baz_film(tmp_path, "dz10_durak2")
    _yaz_json(
        film / "03_previz" / "shotlist.json",
        {
            "aspect": "16:9", "fps": 24, "territory": "TR", "h3_lisans_kabul": True,
            "shots": [
                {"id": "sc01_sh01", "engine": "kod", "duration_s": 3.0},
                {"id": "sc01_sh02", "engine": "h3", "duration_s": 4.0},
            ],
        },
    )
    _yaz_json(
        film / "06_ses" / "cue_sheet.json",
        {"cues": [{"id": "1M1", "tema": "A", "giris": 0, "cikis": 7, "adaylar": [], "secili": None}]},
    )

    calls: list[tuple[str, list[str]]] = []
    mlx_acik = {"ok": False}

    def sahte_runner(komut, args):
        calls.append((komut, list(args)))
        if komut == "kod":
            p = film / "04_cekim" / "take-log.csv"
            p.write_text(
                "shot,katman,kapi,gurultu,take,karar,not\n"
                "sc01_sh01,kod,GECTI,0.0,sc01_sh01__kod__s1,,\n",
                encoding="utf-8",
            )
            return 0, "ok", ""
        if komut == "cekim":
            p = film / "04_cekim" / "take-log.csv"
            with p.open("a", encoding="utf-8") as fh:
                fh.write("sc01_sh02,taslak,GECTI,0.3,sc01_sh02__taslak__s42,,\n")
            takes = film / "04_cekim" / "takes"
            takes.mkdir(parents=True, exist_ok=True)
            (takes / "sc01_sh02__taslak__s42.mp4").write_bytes(__import__("yardimci").gecerli_minik_mp4())
            return 0, "ok", ""
        if komut == "besteci" and args[0] == "uret":
            if not mlx_acik["ok"]:
                return 3, "", "HATA: MLX-Serve'e ulasilamadi (127.0.0.1:11234). Acik mi?"
            cdir = film / "06_ses" / "muzik" / "cues" / "1M1"
            cdir.mkdir(parents=True, exist_ok=True)
            (cdir / "aday_s42.wav").write_bytes(b"RIFF")
            return 0, "ok", ""
        if komut == "besteci" and args[0] == "qc":
            cdir = film / "06_ses" / "muzik" / "cues" / "1M1"
            _yaz_json(cdir / "qc.json", [{"dosya": "06_ses/muzik/cues/1M1/aday_s42.wav", "puan": 90.0}])
            return 0, "ok", ""
        if komut == "besteci" and args[0] == "birlestir":
            (film / "06_ses" / "muzik" / "MX_tam.wav").write_bytes(b"RIFF")
            return 0, "ok", ""
        if komut == "kurgu":
            (film / "05_kurgu" / "rough").mkdir(parents=True, exist_ok=True)
            __import__("yardimci").imzali_kaba_kurgu(film, "dz10_durak2_rough_v1.mp4")
            return 0, "ok", ""
        return 0, "ok", ""

    rc, rapor = oto.baslat(film, durak=2, calistir=sahte_runner, katman="taslak", mlx_bosalt_fn=lambda: None)
    komut_sirasi = [k for k, _ in calls]
    # H3 cekimi muzik (besteci) oncesinde calisir; MLX kapaliyken cekim sert dusmez!
    assert "kod" in komut_sirasi and "cekim" in komut_sirasi
    assert komut_sirasi.index("cekim") < komut_sirasi.index("besteci")
    # MLX kapali oldugu icin hata (rc=1) yerine acik bekleme kapisi (muzik_bekliyor) ile durur
    assert rc == 0
    assert rapor["durum"] == oto.MUZIK_BEKLIYOR
    assert rapor.get("son_hata") is None
    nedeni = rapor.get("bekleme_nedeni") or ""
    assert nedeni.startswith("Müzik bekliyor:")
    assert "MLX-Serve" in nedeni
    assert "kurgu" not in komut_sirasi

    # MLX acilinca devam eder, cekim tekrar etmeden muzik + kurgu + miks tamamlanir
    calls.clear()
    mlx_acik["ok"] = True
    rc2, rapor2 = oto.devam(film, durak=2, calistir=sahte_runner, katman="taslak", mlx_bosalt_fn=lambda: None)
    assert rc2 == 0
    assert rapor2["durum"] == "tamam"
    assert not any(k == "cekim" for k, _ in calls)
    assert any(k == "besteci" and a[0] == "birlestir" for k, a in calls)
    assert any(k == "kurgu" for k, _ in calls)


def test_dz10_pilot_muzik_bagimsiz_adim_ve_bekleme_kapisi(tmp_path):
    film = _baz_film(tmp_path, "dz10_pilot")
    _yaz_json(
        film / "06_ses" / "cue_sheet.json",
        {"cues": [{"id": "1M1", "tema": "A", "giris": 0, "cikis": 5, "adaylar": [], "secili": None}]},
    )

    calls: list[tuple[str, list[str]]] = []

    def mlx_kapali(komut, args):
        calls.append((komut, list(args)))
        if komut == "besteci" and args[0] == "uret":
            return 3, "", "MLX-Serve'e ulasilamadi (Connection refused)"
        return 0, "ok", ""

    # _pilot_uretici.calistir(film, "muzik", ...) bagimsiz calisir (cekim/kurgu cagirmaz) ve MuzikBekliyor firlatir
    with pytest.raises(_pilot_uretici.MuzikBekliyor) as exc:
        _pilot_uretici.calistir(film, "muzik", mlx_kapali)
    assert "Müzik bekliyor:" in str(exc.value)
    assert not any(k in ("cekim", "kurgu") for k, _ in calls)

    # pilot._calistir_adimi bunu hata degil durum="bekliyor" olarak kaydeder
    kayit = _pilot_kayit.oku(film)
    sira = ["cekim", "muzik", "miks"]
    durum_son, yeni = pilot._calistir_adimi(film, kayit, "muzik", "Müzik", sira, mlx_kapali)
    assert durum_son == "dur"
    assert yeni["durum"] == "bekliyor"
    assert yeni["son_hata"] is None
    assert "Müzik bekliyor:" in (yeni.get("bekleme_nedeni") or "")
    assert "MLX-Serve" in (yeni.get("bekleme_nedeni") or "")


# =============================================================================
# DZ-B1: Karakter tarif sizintilari (eylem, poz, ten/yuz mecaz/obje)
# =============================================================================


def test_dz_b1_eylem_poz_mecaz_ve_ten_obje_sizintisi_denetim_ve_temizleyici():
    # 1) Eylem + poz + ten/yuz mecaz/obje sizintisi denetle() tarafindan yakalanir
    sizintili_alanlar = _tam_insan_alanlari(
        yapi="average weathered frame, seated posture, kneeling on wooden planks",
        yuz="angular face with a map of command and faint ink stains",
        ten="weathered parchment skin with faded tattoo marks",
        ayirt="emerges from the mist and traces a course on a parchment map",
    )
    der = kp.derle_karakter(
        {**_ham_yapilandir(), **sizintili_alanlar},
        varsayilan_tur="insan",
        baslik_gerekli=False,
        esnek=True,
    )
    sonuc = td.denetle(
        der,
        tur="insan",
        donem="1670 Ottoman Istanbul",
        kaynak_tarif="Deli Marangoz: yalınayak, yırtık kara yün aba giyen, yanakta yara izi ve kır sakallı yaşlı marangoz.",
    )
    assert sonuc["gecti"] is False
    kurallar = {s["kural"] for s in sonuc["sorunlar"]}
    assert "mekan_eylem_hava" in kurallar
    assert "poz_sizintisi" in kurallar
    assert "mecaz_obje_sizintisi" in kurallar

    # 2) Deterministik temizleyici poz, eylem, mecaz ve ten/yuz obje sizintilarini ayiklar
    temiz_alan, ayik = td.alanlari_temizle(
        sizintili_alanlar,
        kaynak_tarif="Deli Marangoz: yalınayak, yırtık kara yün aba giyen yaşlı marangoz.",
    )
    assert "seated" not in temiz_alan["yapi"].lower() and "kneeling" not in temiz_alan["yapi"].lower()
    assert "map of command" not in temiz_alan["yuz"].lower() and "ink" not in temiz_alan["yuz"].lower()
    assert "parchment" not in temiz_alan["ten"].lower() and "tattoo" not in temiz_alan["ten"].lower()
    assert "emerges" not in temiz_alan["ayirt"].lower() and "traces" not in temiz_alan["ayirt"].lower()
    assert ayik

    # 3) Sistem istemi poz ve mecaz/obje yasagini acikca tasir; yapilandir sizintida tekrar sorup duzeltir
    sis_low = ky.KARAKTER_YAPILANDIR_SISTEM.lower()
    assert "seated" in sis_low and "kneeling" in sis_low
    assert "map of command" in sis_low or "metaphor" in sis_low

    cevaplar = iter([
        {**_ham_yapilandir(), "yapi": "average frame, seated posture", "yuz": "angular face, map of command"},
        _ham_yapilandir(),
    ])
    cagri_sayisi = []

    def sahte_gonder(_govde):
        cagri_sayisi.append(1)
        return {"choices": [{"message": {"content": json.dumps(next(cevaplar), ensure_ascii=False)}}]}

    sonuc_yap = ky.yapilandir(
        "Deli Marangoz: yalınayak, yırtık kara yün aba giyen, sol yanağında yara izi ve kır sakallı yaşlı marangoz.",
        gonder=sahte_gonder,
    )
    assert len(cagri_sayisi) == 2
    assert "seated" not in sonuc_yap["text"].lower()
    assert "map of command" not in sonuc_yap["text"].lower()


# =============================================================================
# DZ-B2: Detay kaybi ve uydurma nitelik denetimi
# =============================================================================


def test_dz_b2_kaynak_detay_kaybi_ve_uydurma_nitelik_yakalanir():
    kaynak = "Deli Marangoz: yalınayak, yırtık kara yün aba giyen, sol yanağında yara izi olan kır sakallı yaşlı Osmanlı marangozu."

    # 1) Somut kaynak ayrintilari (yalinayak -> bot uydurmasi, yirtik kara aba, yara izi, sakal) kaybolursa duser
    kayip_alanlar = _tam_insan_alanlari(
        yas="lean, middle-aged man in his early forties",
        yapi="lean wiry frame, broad athletic build",
        yuz="smooth oval face with calm serious expression",
        sac="short neat dark brown hair, clean-shaven chin",
        kiyafet="tidy olive silk tunic with clean braided belt",
        ayakkabi="polished brown leather boots with stitched soles",
        ayirt="brass buckle on belt",
    )
    der_kayip = kp.derle_karakter(
        {**_ham_yapilandir(), **kayip_alanlar},
        varsayilan_tur="insan",
        baslik_gerekli=False,
        esnek=True,
    )
    sonuc_kayip = td.denetle(der_kayip, tur="insan", donem="1670 Ottoman Istanbul", kaynak_tarif=kaynak)
    assert sonuc_kayip["gecti"] is False
    kurallar = {s["kural"] for s in sonuc_kayip["sorunlar"]}
    assert "kaynak_detay_kaybi" in kurallar
    assert "uydurma_nitelik" in kurallar

    # 2) Uydurma "lean, middle-aged" tek basina da yakalanir (kaynakta yas/zayiflik yokken)
    uydurma_alanlar = _tam_insan_alanlari(
        yas="lean, middle-aged man",
        yapi="lean narrow frame, upright shoulders",
    )
    der_uydurma = kp.derle_karakter(
        {**_ham_yapilandir(), **uydurma_alanlar},
        varsayilan_tur="insan",
        baslik_gerekli=False,
        esnek=True,
    )
    sonuc_uydurma = td.denetle(
        der_uydurma,
        tur="insan",
        donem="1670 Ottoman Istanbul",
        kaynak_tarif="Diyavol Paşa: kara yün aba giyen, yalınayak, yara izli ve sakallı Osmanlı kaptanı.",
    )
    assert sonuc_uydurma["gecti"] is False
    assert any(s["kural"] == "uydurma_nitelik" for s in sonuc_uydurma["sorunlar"])

    # 3) Kaynaga sadik ve uydurmasiz tarif gecer; 'bare calloused dusty feet' da yalinayak sayilir
    der_sadik = kp.derle_karakter(_ham_yapilandir(), varsayilan_tur="insan", baslik_gerekli=False, esnek=True)
    sonuc_sadik = td.denetle(der_sadik, tur="insan", donem="1670 Ottoman Istanbul", kaynak_tarif=kaynak)
    assert sonuc_sadik["gecti"] is True, sonuc_sadik["sorunlar"]

    der_bare_sifat = kp.derle_karakter(
        {**_ham_yapilandir(), "ayakkabi": "bare calloused dusty feet, cracked heels"},
        varsayilan_tur="insan", baslik_gerekli=False, esnek=True,
    )
    sonuc_bare = td.denetle(der_bare_sifat, tur="insan", donem="1670 Ottoman Istanbul", kaynak_tarif=kaynak)
    assert sonuc_bare["gecti"] is True, sonuc_bare["sorunlar"]
    assert ks._yalinayak_mi("", {"ayakkabi": "bare calloused dusty feet, cracked heels"}) is True

    # 4) Kaynak 'iri yari / yapili' iken 'lean' celiskisi hala yakalanir
    der_celiski = kp.derle_karakter(
        {**_ham_yapilandir(), "yapi": "lean narrow frame, light shoulders"},
        varsayilan_tur="insan", baslik_gerekli=False, esnek=True,
    )
    sonuc_celiski = td.denetle(
        der_celiski,
        tur="insan",
        donem="1670 Ottoman Istanbul",
        kaynak_tarif="Yaşlı, iri yarı, yalınayak, yırtık kara yün aba giyen, yara izli ve kır sakallı kaptan.",
    )
    assert sonuc_celiski["gecti"] is False
    assert any(s["kural"] == "uydurma_nitelik" for s in sonuc_celiski["sorunlar"])


# =============================================================================
# DZ-B3: Karakter sayfasi panelleri ve yakin kaynak kostum surekliligi
# =============================================================================


def test_dz_b3_goz_ayakkabi_eller_ve_yuz_kostum_surekliligi():
    alanlar = _tam_insan_alanlari()
    tarif = (
        "aged man in his late fifties, tattered black coarse wool cloak over patched dark linen tunic, "
        "barefoot with calloused feet, grey beard"
    )

    # 1) goz: tek goz/iris/kirpik makro, el/parmak/yan figur yasak
    goz = ks.panel_istemi("goz", tarif, "insan", alanlar=alanlar).lower()
    assert "single eye" in goz and "iris" in goz and "eyelash" in goz
    assert "no nose or mouth visible" in goz
    assert "no fingers" in goz and "no hands" in goz
    goz_neg = ks.panel_negatif("goz", "insan", tarif, alanlar).lower()
    assert "fingers" in goz_neg and "hands" in goz_neg

    # 2) ayakkabi (yalinayak): diz/bilek altindan ciplak ayak, govde/bel/gogus yasak, ayakkabi uydurmaz
    ayak_yalin = ks.panel_istemi("ayakkabi", tarif, "insan", alanlar=alanlar).lower()
    assert "from mid-shin down only" in ayak_yalin
    assert "barefoot" in ayak_yalin or "bare feet" in ayak_yalin
    assert "no shoes" in ayak_yalin and "no boots" in ayak_yalin
    assert "no torso" in ayak_yalin and "no waist" in ayak_yalin and "no chest" in ayak_yalin
    assert "same footwear" not in ayak_yalin
    ayak_neg = ks.panel_negatif("ayakkabi", "insan", tarif, alanlar).lower()
    assert "boots" in ayak_neg and "shoes" in ayak_neg and "torso" in ayak_neg

    # 2b) ayakkabi (botlu): hala diz/bilek altindan, govde/bel/gogus yasak
    botlu_alan = _tam_insan_alanlari(ayakkabi="scuffed dark leather boots")
    ayak_bot = ks.panel_istemi("ayakkabi", "aged man in dark wool cloak, scuffed dark leather boots", "insan", alanlar=botlu_alan).lower()
    assert "from mid-shin down only" in ayak_bot
    assert "same person, same footwear and lower garment" in ayak_bot
    assert "no torso" in ayak_bot and "no waist" in ayak_bot

    # 3) eller: duz notr zemin/masa ustunde yalniz eller, diz/kucak/yer/govde yasak
    eller = ks.panel_istemi("eller", tarif, "insan", alanlar=alanlar).lower()
    assert "palms down on a plain grey surface" in eller
    assert "no lap" in eller and "no knees" in eller and "no floor" in eller and "no torso" in eller
    eller_neg = ks.panel_negatif("eller", "insan", tarif, alanlar).lower()
    assert "lap" in eller_neg and "knees" in eller_neg

    # 4) yuz_on ve yuz_profil: ayni yaka/omuz kostum rengi ve kumasi kilitli, yakin kaynak zinciri korunur
    yuz_on = ks.panel_istemi("yuz_on", tarif, "insan", alanlar=alanlar).lower()
    yuz_prof = ks.panel_istemi("yuz_profil", tarif, "insan", alanlar=alanlar).lower()
    for p in (yuz_on, yuz_prof):
        assert "collar" in p and "shoulder" in p
        assert "wool" in p or "black" in p or "charcoal" in p
        assert "no different or invented clothing" in p
    assert ks.kaynak_paneli("yuz_on") == "on"
    assert ks.kaynak_paneli("yuz_profil") == "yuz_on"
    assert "different clothing" in ks.panel_negatif("yuz_profil", "insan", tarif, alanlar).lower()


# =============================================================================
# DZ-B4: Mekan plakalari zaman/isik uyumu (gece/sis/chiaroscuro vs gunduz)
# =============================================================================


def test_dz_b4_gece_sis_briefinde_mekan_plakasi_gunduz_cikmaz_ve_gunduz_bozulmaz(tmp_path, monkeypatch):
    gece_brief = (
        "# Brief: Gece Filmi\n"
        "- Amaç: 1670 Osmanlı gece gerilimi\n"
        "- Ton / duygu: karanlık, sisli gece, yüksek kontrastlı chiaroscuro\n"
    )
    cont_gece = {
        "donem": "1670 Ottoman Istanbul",
        "capture_lock": "low-key chiaroscuro night cinematography, heavy sea fog",
        "locations": {
            "galata_sokak": {"description": "17th-century steep stone alleyway near Galata Tower", "tr": "Galata sokağı"},
            "gunesli_avlu": {"description": "sunlit stone courtyard in bright morning daylight", "tr": "güneşli sabah avlusu"},
        },
        "time_of_day": {
            "gece_sis": {"description": "deep pitch night with thick silver mist and cold shadows", "tr": "sisli gece"},
        },
    }
    film = _baz_film(tmp_path, "dz_b4_gece", brief=gece_brief)
    _yaz_json(film / "continuity.json", cont_gece)
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda _f: film)
    monkeypatch.setattr(gorsel._ortak, "ayarlar", lambda: {})
    cagrilar: list[dict] = []
    monkeypatch.setattr(
        gorsel,
        "calistir_motor",
        lambda islem, prompt, cikti, w, h, seed, g, dry, negatif="": cagrilar.append(
            {"islem": islem, "prompt": prompt, "negatif": negatif}
        ),
    )

    # 1) Shotlist bossa bile gece/sis/chiaroscuro brief + continuity.json plaka zamanini ve negatifini besler
    gorsel.k_mekan(argparse.Namespace(film=str(film), ad="galata_sokak", tarif=None, aday=1, seed=42, dry_run=False, negatif=""))
    plaka_gece = cagrilar[-1]
    assert "Time and weather:" in plaka_gece["prompt"]
    assert any(w in plaka_gece["prompt"].lower() for w in ("night", "mist", "fog", "chiaroscuro"))
    assert "bright daylight" in plaka_gece["negatif"].lower()
    assert "sunny blue sky" in plaka_gece["negatif"].lower()

    # 2) Gercekten gunduz olan mekan bozulmaz (gece dayatilmaz, gunduz negatiflenmez)
    gorsel.k_mekan(argparse.Namespace(film=str(film), ad="gunesli_avlu", tarif=None, aday=1, seed=42, dry_run=False, negatif=""))
    plaka_gunduz = cagrilar[-1]
    assert "bright daylight" not in plaka_gunduz["negatif"].lower()
    assert "sunny blue sky" not in plaka_gunduz["negatif"].lower()
    assert "deep pitch night" not in plaka_gunduz["prompt"].lower()

    # 3) _kart_oner locations kullanici mesaji gece/sis baglamini tasir ve sunny daylight uydurmasini duzeltir
    b = ko.baglam_topla(film, cont_gece, "locations", "galata_sokak")
    msg = ko.kullanici_mesaji("locations", "galata_sokak", b)
    assert "chiaroscuro" in msg.lower() or "deep pitch night" in msg.lower()
    ham_gunesli = {
        "title_tr": "Galata sokağı",
        "ortam": "exterior historic stone street", "ortam_tr": "dış mekan taş sokak",
        "mimari": "steep narrow Ottoman timber houses", "mimari_tr": "dik dar Osmanlı evleri",
        "malzeme": "worn grey paving stones", "malzeme_tr": "aşınmış gri taş zemin",
        "olcek": "twenty metres long, four metres wide", "olcek_tr": "yirmi metre uzun, dört metre geniş",
        "atmosfer": "bright daylight under a sunny blue sky", "atmosfer_tr": "parlak güneşli mavi gökyüzü",
        "ayirt": "Galata stone tower rising ahead", "ayirt_tr": "ilerde yükselen Galata Kulesi",
    }
    oneriler = ko.tasarimlar(film, cont_gece, "locations", "galata_sokak", "", llm=lambda *a: [ham_gunesli], adet=1)
    assert len(oneriler) == 1
    assert "sunny blue sky" not in oneriler[0]["desc_en"].lower()
    assert "bright daylight" not in oneriler[0]["desc_en"].lower()


# =============================================================================
# DZ-B5: Nesne coklu gorunum tutarliligi + uydurma modern nesne kacak denetimi
# =============================================================================


def test_dz_b5_coklu_nesne_gorunumu_birincilden_image_edit_ile_uretilir(tmp_path, monkeypatch):
    film = _baz_film(tmp_path, "dz_b5_nesne")
    _yaz_json(
        film / "continuity.json",
        {
            "donem": "1670 Ottoman Istanbul",
            "objects": {"brass_hourglass": {"description": "ornate 17th-century brass and blown-glass hourglass with fine golden sand"}},
        },
    )
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda _f: film)
    monkeypatch.setattr(gorsel._ortak, "ayarlar", lambda: {})
    cagrilar: list[dict] = []

    def sahte_motor(islem, prompt, cikti, w, h, seed, gorseller, dry, negatif=""):
        cagrilar.append({
            "islem": islem,
            "prompt": prompt,
            "cikti": Path(cikti),
            "gorseller": [Path(g) for g in gorseller],
            "seed": seed,
            "negatif": negatif,
        })
        Path(cikti).parent.mkdir(parents=True, exist_ok=True)
        Path(cikti).write_bytes(b"png")

    monkeypatch.setattr(gorsel, "calistir_motor", sahte_motor)

    gorsel.k_nesne(argparse.Namespace(film=str(film), ad="brass_hourglass", tarif=None, aday=3, seed=42, dry_run=False, negatif="", yol="otomatik"))
    assert len(cagrilar) == 3
    # Ilk gorunum t2i, sonraki 2 gorunum birincil gorselden image-edit!
    assert cagrilar[0]["islem"] == "t2i"
    assert cagrilar[0]["gorseller"] == []
    birincil = cagrilar[0]["cikti"]
    for idx in (1, 2):
        assert cagrilar[idx]["islem"] == "edit", idx
        assert cagrilar[idx]["gorseller"] == [birincil], idx
        assert "image 1" in cagrilar[idx]["prompt"].lower()
        assert "same single object" in cagrilar[idx]["prompt"].lower() or "exact same" in cagrilar[idx]["prompt"].lower()


def test_dz_b5_uydurma_modern_nesne_tum_yollarda_engellenir(tmp_path):
    # 1) Sinematografi kamera ifadeleri (zarfli bile olsa, donem bosken bile) smartphone_or_camera tetiklemez
    sinema_metni = (
        "Kamera yavaşça döner ve geri çekilir. Kamera yukarı yükselir, karanlık sokağı gösterir. "
        "Camera slowly pulls back and reveals the wooden harbor."
    )
    eksik = sk.eksik_hikaye_ogeleri({"characters": {}, "objects": {}}, sinema_metni, donem="")
    assert not any(e["id_en"] == "smartphone_or_camera" for e in eksik)

    # 2) onerileri_terfi_et: sureklilik_suzgec kaynakli veya tarihsel donemdeki modern nesneyi ASLA terfi etmez
    film = _baz_film(
        tmp_path,
        "dz_b5_terfi",
        brief="# Brief\n- Amaç: 1670 Osmanlı kalyonu\n- Stil: fotoğraf gerçekçiliğinde sinematik görüntü\n",
        anlatim="1670 yılı İstanbul. Kamera yavaşça kalyona yaklaşır.",
    )
    _yaz_json(film / "continuity.json", {"donem": "1670 Ottoman Istanbul", "characters": {}, "locations": {}, "objects": {}, "time_of_day": {}})
    _yaz_json(
        film / "02_senaryo" / "senaryo.json",
        {
            "sahneler": [],
            "yeni_oneriler": [
                {"tur": "nesne", "ad": "smartphone_or_camera", "neden": "suzuldu", "kaynak": "sureklilik_suzgec"},
                {"tur": "nesne", "ad": "digital_camera", "neden": "kamera", "kaynak": "senaryo"},
                {"tur": "nesne", "ad": "pirinç fener", "neden": "sahnede gecer", "kaynak": "senaryo"},
            ],
        },
    )
    terfi = su.onerileri_terfi_et(film, yaz=True)
    cont = _oku_json(film / "continuity.json")
    assert "smartphone_or_camera" not in cont["objects"]
    assert "digital_camera" not in cont["objects"]
    assert any("fener" in k for k in cont["objects"])
    assert any(a["id"] == "smartphone_or_camera" for a in terfi["atlanan"])

    # 3) _sureklilik.yaz_ayrintili otomatik yolda tarihsel doneme modern cihaz yazmaz
    eklenen, _ = su.yaz_ayrintili(
        film,
        {
            "donem": "1670 Ottoman Istanbul",
            "objects": {
                "smartphone_or_camera": "Hand-held modern smartphone camera",
                "brass_compass": "17th-century brass maritime compass",
            },
            "nesne_turleri": {"smartphone_or_camera": "arac_gerec", "brass_compass": "donem_esya"},
        },
        kaynak="otomatik",
    )
    cont2 = _oku_json(film / "continuity.json")
    assert "smartphone_or_camera" not in cont2["objects"]
    assert "brass_compass" in cont2["objects"]
    assert ("objects", "smartphone_or_camera") not in eklenen

    # 4) _kart_oner objects onerisi tarihsel donemde modern cihaz icerirse elenir
    modern_oneri = {
        "title_tr": "Modern kamera",
        "bicim": "compact handheld digital camera body", "bicim_tr": "kompakt dijital kamera gövdesi",
        "malzeme": "black plastic and glass lens", "malzeme_tr": "siyah plastik ve cam mercek",
        "renk": "matte black finish", "renk_tr": "mat siyah kaplama",
        "parcalar": "one lens, two buttons", "parcalar_tr": "bir mercek, iki düğme",
        "durum": "clean modern device", "durum_tr": "temiz modern cihaz",
        "olcek": "twelve centimetres wide", "olcek_tr": "on iki santimetre geniş",
    }
    donem_oneri = {
        "title_tr": "Pirinç pusula",
        "bicim": "round brass maritime pocket compass", "bicim_tr": "yuvarlak pirinç deniz pusulası",
        "malzeme": "aged hammered brass and bevelled glass", "malzeme_tr": "eskitilmiş dövme pirinç ve cam",
        "renk": "tarnished warm brass", "renk_tr": "kararmış sıcak pirinç",
        "parcalar": "one magnetized needle, one hinged lid", "parcalar_tr": "bir mıknatıslı iğne, bir menteşeli kapak",
        "durum": "salt-weathered edges", "durum_tr": "tuzdan aşınmış kenarlar",
        "olcek": "eight centimetres diameter", "olcek_tr": "sekiz santimetre çap",
    }
    sonuc_obj = ko.tasarimlar(
        film,
        {"donem": "1670 Ottoman Istanbul", "objects": {"brass_compass": {"description": "17th-century brass compass"}}},
        "objects",
        "brass_compass",
        "",
        llm=lambda *a: [modern_oneri, donem_oneri],
    )
    assert [s["title_tr"] for s in sonuc_obj] == ["Pirinç pusula"]

    # 5) _plan_bagla: "fotograf gercekciligi" veya "kamera yavasca doner" smartphone_or_camera baglamaz
    assert pb.kimlik_metinde_geciyor_mu(
        "objects",
        "smartphone_or_camera",
        {"description": "modern smartphone or camera", "tr": "telefon / kamera"},
        "Fotoğraf gerçekçiliğinde 1670 İstanbul. Kamera yavaşça döner ve geri çekilir.",
    ) is False
    bag = pb.plani_bagla(
        {"id": "sc01_sh01", "action": "Kamera yavaşça döner, fotoğraf gerçekçiliğinde kalyon görünür.", "props": []},
        {"donem": "1670 Ottoman Istanbul", "objects": {"smartphone_or_camera": {"description": "modern smartphone camera", "tr": "telefon / kamera"}}},
        ipucu={"props": ["smartphone_or_camera"]},
    )
    assert "smartphone_or_camera" not in bag["props"]


# =============================================================================
# Denetim Turu 2 (P2 + P3): tan rengi/safak, olumsuz gunduz, dovme/negatif/kaynak
# =============================================================================


def test_dz5_ingilizce_tan_rengi_safak_sayilmaz_ama_turkce_tan_yeri_eslesir():
    cont = {
        "time_of_day": {
            "gece_dolunay": {"tr": "Gece dolunay", "description": "moonlit night over the sea"},
            "safak": {"tr": "Şafak vakti", "description": "cold pale dawn light on the horizon"},
        },
    }
    # 1) Ingilizce renk ifadeleri ("tan sails", "tan tunic", "tan stone", "warm tan walls") safak tetiklemez
    renk_plan = pb.plani_bagla(
        {
            "id": "sc01_sh01",
            "action": "Sailor in a tan tunic walks along the tan stone quay beside warm tan walls and tan canvas.",
        },
        cont,
    )
    assert renk_plan["time"] == ""

    # 2) Acik gece planinda "tan sails" celiski korumasini asip safak baglamaz; gece baglanir
    gece_plan = pb.plani_bagla(
        {"id": "sc01_sh02", "action": "Night harbor with tan sails drifting across dark water."},
        cont,
    )
    assert gece_plan["time"] == "gece_dolunay"

    # 3) Yalniz safak karti varken bile "Night harbor with tan sails" safak'a baglanmaz
    sadece_safak = {"time_of_day": {"safak": cont["time_of_day"]["safak"]}}
    celiski_plan = pb.plani_bagla(
        {"id": "sc01_sh03", "action": "Night harbor with tan sails and olive tan rope."},
        sadece_safak,
    )
    assert celiski_plan["time"] == ""

    # 4) Acik Turkce safak kaliplari ("tan yeri", "tanda", "tan isigi", "tan sokerken") eslesir
    for idx, metin in enumerate(
        (
            "Tan yeri ağarırken iskelede fenerler söner.",
            "Tanda limana giren ahşap sandal.",
            "Tan ışığı rıhtım taşlarına vurur.",
            "Tan sökerken gemi demir alır.",
        ),
        start=1,
    ):
        bag = pb.plani_bagla({"id": f"sc02_sh0{idx}", "action": metin}, sadece_safak)
        assert bag["time"] == "safak", metin


def test_dz_b4_olumsuz_gunduz_ifadeleri_gunduz_sayilmaz(tmp_path):
    import _mekan_denetim as md

    film = tmp_path / "olumsuz_gunduz_film"
    (film / "00_brief").mkdir(parents=True)
    brief = (
        "# Brief\n"
        "- **Görsel ton:** Gece, sisli, yüksek kontrastlı chiaroscuro atmosfer; gündüz değil.\n"
    )
    (film / "00_brief" / "brief.md").write_text(brief, encoding="utf-8")
    cont = {
        "locations": {
            "tas_rihtim": {
                "tr": "Gündüz değil, sisli taş rıhtım",
                "description": "Not sunny, no bright daylight, misty wet stone quay with iron bollards.",
            },
            "liman_gecidi": {
                "tr": "Güneşli değil, gündüz yok, taş geçit",
                "description": "Not daytime, without bright daylight, damp stone harbor passage.",
            },
            "gunduz_avlu": {
                "tr": "Gündüz avluda kimse yok",
                "description": "No people in sunlit stone courtyard with fountain.",
            },
        },
        "time_of_day": {},
    }
    _yaz_json(film / "continuity.json", cont)

    # 1) Olumsuz gunduz ifadeleri gunduz mekan sayilmaz; gece/sis isigi ve GECE_PLAKA_NEGATIF korunur
    for mid in ("tas_rihtim", "liman_gecidi"):
        kayit = cont["locations"][mid]
        assert gorsel._mekan_gunduz_mu(mid, kayit, kayit["description"]) is False
        zaman = gorsel._mekan_zamani(film, cont, mid, tarif=kayit["description"], brief_metin=brief)
        assert "night" in zaman.lower() or "nocturnal" in zaman.lower()
        assert gorsel._mekan_gece_negatif_gerekli(film, cont, mid, kayit["description"], zaman, brief_metin=brief) is True

    # 2) Gercekten gunduz mekan ("Gündüz avluda kimse yok" / "No people in sunlit courtyard") korunur
    avlu = cont["locations"]["gunduz_avlu"]
    assert gorsel._mekan_gunduz_mu("gunduz_avlu", avlu, avlu["description"]) is True
    assert gorsel._mekan_gece_negatif_gerekli(film, cont, "gunduz_avlu", avlu["description"], "", brief_metin=brief) is False

    # 3) _mekan_denetim: "gündüz değil, gece sisli" ve "no bright daylight" istisna sayilip duzeltmeyi atlamaz
    duz1, not1 = md.mekan_duzelt(
        "Stone quay in bright daylight under a sunny blue sky",
        kaynak_metin="Gündüz değil, gece sisli taş rıhtım",
    )
    assert "bright daylight" not in duz1.lower() and "sunny blue sky" not in duz1.lower()
    assert not1

    duz2, not2 = md.mekan_duzelt(
        "Harbor pier in bright daylight under a sunny blue sky",
        kaynak_metin="No bright daylight, nocturnal foggy harbor",
    )
    assert "bright daylight" not in duz2.lower() and "sunny blue sky" not in duz2.lower()
    assert not2

    # 4) Kaynakta gercekten olumlu gunduz varsa duzeltme yapilmaz
    duz3, _ = md.mekan_duzelt(
        "Courtyard in bright daylight under a sunny blue sky",
        kaynak_metin="Gündüz taş avlu ve gece nöbeti",
    )
    assert "bright daylight" in duz3.lower()


@pytest.mark.karakter_ondoldur_gercek
def test_p3_bilincli_dovme_kaynakta_varsa_sayfa_ve_oto_korur(tmp_path):
    # 1) _karakter_sayfa.tarif_ve_alan_temizle: kaynak/tarifte tattoo/ink varsa ten/yuz icinde korur
    tarif_dovmeli = "aged sailor with faded black ink anchor tattoo on cheek, dark wool coat"
    alanlar_dovmeli = {
        "ten": "weathered olive skin with faded black ink anchor tattoo",
        "yuz": "angular face with dark ink cheek tattoo",
    }
    _, temiz_dovmeli, _ = ks.tarif_ve_alan_temizle(tarif_dovmeli, alanlar_dovmeli)
    assert temiz_dovmeli is not None
    assert "tattoo" in temiz_dovmeli["ten"].lower()
    assert "tattoo" in temiz_dovmeli["yuz"].lower()

    # 2) Kaynak/tarifte dovme/murekkep yoksa sizinti hala temizlenir
    tarif_sade = "aged Ottoman captain in dark wool cloak"
    alanlar_sizinti = {
        "ten": "weathered olive skin, ink-stained parchment skin",
        "yuz": "gaunt angular face, dark ink markings",
    }
    _, temiz_sizinti, _ = ks.tarif_ve_alan_temizle(tarif_sade, alanlar_sizinti)
    assert temiz_sizinti is not None
    assert "ink" not in temiz_sizinti["ten"].lower()
    assert "parchment" not in temiz_sizinti["ten"].lower()

    # 3) oto._karakter_alanlarini_on_doldur kaynakta "dövme/mürekkep" varken ten/yuz dovmesini korur
    film = tmp_path / "dovme_film"
    (film / "00_brief").mkdir(parents=True)
    (film / "00_brief" / "brief.md").write_text("# Brief\n- **Dönem / yer:** 1670 İstanbul\n", encoding="utf-8")
    _yaz_json(
        film / "continuity.json",
        {
            "donem": "1670 Ottoman Istanbul",
            "characters": {
                "korsan": {
                    "tr": "Yüzünde siyah mürekkepli eski denizci dövmesi olan yaşlı kaptan",
                    "description": "aged sailor captain with black ink facial tattoo",
                }
            },
        },
    )
    sahte_yanit = {
        "tur": "insan",
        "yas": "aged sailor in his late fifties", "yas_tr": "ellili yaşların sonunda yaşlı denizci",
        "yapi": "sturdy broad-shouldered build", "yapi_tr": "geniş omuzlu yapılı beden",
        "yuz": "angular weathered face with black ink facial tattoo", "yuz_tr": "yüzünde siyah mürekkepli dövme",
        "goz": "deep-set dark brown eyes", "goz_tr": "çukur koyu kahverengi gözler",
        "sac": "coarse grey hair and short beard", "sac_tr": "kır saç ve kısa sakal",
        "ten": "sun-weathered olive skin with faded black ink tattoo", "ten_tr": "solmuş siyah dövmeli esmer ten",
        "kiyafet": "dark coarse wool coat over linen shirt", "kiyafet_tr": "keten gömlek üstü koyu yün ceket",
        "ayakkabi": "scuffed dark leather boots", "ayakkabi_tr": "yıpranmış koyu deri çizme",
        "eller": "calloused sailor hands", "eller_tr": "nasırlı denizci elleri",
        "tasinan": "none", "tasinan_tr": "yok",
        "ayirt": "black ink anchor tattoo on left cheek", "ayirt_tr": "sol yanakta siyah çapa dövmesi",
        "palet": "charcoal wool, olive skin, aged brass", "palet_tr": "kömür yünü, esmer ten, pirinç",
        "hayvan_ozel": "", "hayvan_ozel_tr": "",
    }
    uyarilar = []
    doldurulan = oto._karakter_alan_on_doldur(
        film,
        ["korsan"],
        uyarilar=uyarilar,
        gonder=lambda *_a, **_k: {"choices": [{"message": {"content": json.dumps(sahte_yanit, ensure_ascii=False)}}]},
    )
    assert doldurulan == ["korsan"], uyarilar
    cont = _oku_json(film / "continuity.json")
    assert "tattoo" in cont["characters"]["korsan"]["alanlar"]["ten"].lower()
    assert "tattoo" in cont["characters"]["korsan"]["alanlar"]["yuz"].lower()


def test_p3_panel_duzelt_panel_negatif_iletir(tmp_path, monkeypatch):
    import _karakter_sayfa_komut as kk

    yarim = tmp_path / "sayfa.yarim"
    yarim.mkdir()
    for ad in ("on", "yuz_on", "goz", "ayakkabi", "eller"):
        (yarim / f"{ad}.png").write_bytes(b"PNG-DATA")

    cagrilar = []

    def sahte_motor(islem, prompt, cikti, w=1344, h=768, seed=42, gorseller=(), dry=False, negatif=""):
        cagrilar.append({"islem": islem, "negatif": negatif, "gorseller": [Path(g).name for g in gorseller]})
        Path(cikti).write_bytes(b"NEW-PNG")
        return cikti

    monkeypatch.setattr(gorsel, "calistir_motor", sahte_motor)
    alanlar = _tam_insan_alanlari()
    tarif = "aged man in tattered black wool cloak, barefoot"

    for panel in ("goz", "ayakkabi", "eller"):
        cagrilar.clear()
        a = argparse.Namespace(panel=panel, talimat="sharpen natural texture", temel="on")
        kk._panel_duzelt(a, yarim, tarif, "insan", "1670 Ottoman", "", 142, None, alanlar=alanlar)
        assert len(cagrilar) == 1
        assert cagrilar[0]["islem"] == "edit"
        beklenen_neg = ks.panel_negatif(panel, "insan", tarif, alanlar)
        assert beklenen_neg and cagrilar[0]["negatif"] == beklenen_neg


def test_p3_k_nesne_eksik_kaynak_dosyasinda_acik_hata_verir(tmp_path, monkeypatch, capsys):
    import _ortak

    film = tmp_path / "eksik_kaynak_film"
    (film / "01_bible" / "referans" / "nesne").mkdir(parents=True)
    _yaz_json(
        film / "continuity.json",
        {"objects": {"brass_lantern": {"description": "17th-century brass maritime oil lantern"}}},
    )
    monkeypatch.setattr(_ortak, "film_yolu", lambda _f: film)
    cagrildi = []
    monkeypatch.setattr(gorsel, "calistir_motor", lambda *a, **k: cagrildi.append(a))

    a = argparse.Namespace(
        film=str(film), ad="brass_lantern", tarif=None, aday=2, seed=42, dry_run=False,
        negatif="", yol="pano", kaynak=str(tmp_path / "olmayan_gorsel.png"),
    )
    with pytest.raises(SystemExit) as exc:
        gorsel.k_nesne(a)
    assert exc.value.code != 0
    assert not cagrildi
    err = capsys.readouterr().err.lower()
    assert "kaynak" in err and "bulunamadi" in err

