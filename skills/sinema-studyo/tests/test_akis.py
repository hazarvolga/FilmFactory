"""Yonlendirici akis: workflow.json gecerli, adim durumlari gercek dosyalardan hesaplanir ve hicbir sey yazilmaz."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _akis  # noqa: E402

BRIEF = ("# Brief: T\n\n- Tür: Fragman\n- Amaç (bu film ne işe yarayacak): Atmosfer fragmanı\n- Süre hedefi: 2 dk\n"
         "- Platform ve en-boy oranı: Sinema 21:9\n- Gösterim bölgesi: TR\n- GPU bütçesi: 4 saat\n")
ANLATIM = "AMAT\n\n1. sc01_sh01 · Galata: Dolunay altında kule.\n2. sc01_sh02 · Marangoz: Islak sokakta yürüyüş.\n"


def _film(tmp_path, *, brief=BRIEF, anlatim=ANLATIM, sahne=0, kimlik=None, kilitler=None):
    film = tmp_path / "film"
    for d in ("00_brief", "02_senaryo", "03_previz"):
        (film / d).mkdir(parents=True)
    (film / "00_brief" / "brief.md").write_text(brief, encoding="utf-8")
    if anlatim:
        (film / "00_brief" / "anlatim.md").write_text(anlatim, encoding="utf-8")
        (film / "02_senaryo" / "hikaye.json").write_text(json.dumps({"anlatim_tur": {"tur": "plan_listesi", "otomatik": True}}), encoding="utf-8")
    sahneler = [{"id": f"s{i:02d}", "mekan": "", "planlar": [f"sc01_sh0{i}"]} for i in range(1, sahne + 1)]
    (film / "02_senaryo" / "senaryo.json").write_text(json.dumps({"sahneler": sahneler}), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [], "territory": ["TR"]}), encoding="utf-8")
    cont = {"characters": {}, "locations": {}, "objects": {}, "time_of_day": {}, **(kimlik or {}), **(kilitler or {})}
    (film / "continuity.json").write_text(json.dumps(cont), encoding="utf-8")
    return film


def _onayla(film, adim="gorsel_kurallar"):
    _akis.onay_ver(film, adim, "tamam")
    return film


def _durumlar(sonuc):
    return {a["id"]: a["durum"] for a in sonuc["adimlar"]}


def test_workflow_json_gecerli_ve_sekiz_adim():
    tan = _akis.tanim()
    # Yonetmenin sirasi: ozet -> ton ve stil -> kadro ve mekanlar -> senaryo; onizleme ve kapilar uretim hazirligi.
    assert [a["id"] for a in tan["adimlar"]] == ["temel", "anlatim", "gorsel_kurallar", "sahneler", "kimlikler", "senaryo", "gorsel_kimlik", "kapilar"]
    assert [a["ad"] for a in tan["adimlar"]][2:5] == ["Ton ve stil", "Sinopsis", "Kadro ve mekânlar"]
    assert {a["grup"] for a in tan["adimlar"]} == {"Hikâye", "Görsel dünya", "Senaryo", "Çekim öncesi"}


def test_bos_film_temel_bilgilerden_baslar(tmp_path):
    film = _film(tmp_path, brief="# Brief: T\n\n- Tür:\n- Amaç (bu film ne işe yarayacak):\n", anlatim="")
    r = _akis.hesapla(film)
    assert r["simdi"] == "temel" and r["sonra"] == "anlatim" and not r["bitti"]
    assert _durumlar(r)["anlatim"] == "kilitli"
    assert next(a for a in r["adimlar"] if a["id"] == "anlatim")["kilit_nedeni"] == "Önce: Temel bilgiler"


def test_plan_listesi_filmi_ton_ve_stil_adiminda_bekler(tmp_path):
    r = _akis.hesapla(_film(tmp_path, sahne=2))
    assert _durumlar(r)["temel"] == _durumlar(r)["anlatim"] == "yapildi"
    assert r["simdi"] == "gorsel_kurallar" and r["sonra"] == "sahneler"
    assert _durumlar(r)["sahneler"] == "kilitli"      # sahneler hazir olsa da ton ve stil onayindan once gorunmez
    assert next(a for a in r["adimlar"] if a["id"] == "sahneler")["ozet"] == "2 sahne"
    assert r["ilerleme"] == {"yapildi": 2, "toplam": 8}
    assert _durumlar(r)["kapilar"] == "kilitli"      # kapilar dosyalari hazir olsa da sira bozulmaz


def test_ton_ve_stil_bitince_siradaki_kadro_ve_mekanlar(tmp_path):
    kilit = {"capture_lock": "handheld 35mm, swell", "grade_lock": "teal shadows"}
    r = _akis.hesapla(_onayla(_film(tmp_path, sahne=2, kilitler=kilit)))
    assert r["simdi"] == "kimlikler"


def test_kimlik_varsa_siradaki_senaryo(tmp_path):
    kimlik = {"characters": {"marangoz": {"description": "gaunt carpenter in a black cloak"}}, "locations": {"galata": "wet stone street"}}
    kilit = {"capture_lock": "handheld 35mm, swell", "grade_lock": "teal shadows"}
    r = _akis.hesapla(_onayla(_film(tmp_path, sahne=2, kimlik=kimlik, kilitler=kilit)))
    assert r["simdi"] == "senaryo"
    assert next(a for a in r["adimlar"] if a["id"] == "kimlikler")["ozet"] == "1 karakter, 1 mekân"


def test_senaryo_adimi_ayrintisiz_sahneleri_soyler(tmp_path):
    film = _film(tmp_path, sahne=3, kimlik={"characters": {"m": "carpenter"}})
    senaryo = json.loads((film / "02_senaryo" / "senaryo.json").read_text(encoding="utf-8"))
    for sahne in senaryo["sahneler"]:
        sahne["zenginlestirildi"] = False
    (film / "02_senaryo" / "senaryo.json").write_text(json.dumps(senaryo), encoding="utf-8")
    ozet = next(a for a in _akis.hesapla(film)["adimlar"] if a["id"] == "senaryo")["ozet"]
    assert "3/3 sahnenin ayrıntısı yok" in ozet and "Sahne ayrıntılarını yaz" in ozet


def test_onayli_senaryodan_sonra_gorsel_kurallar(tmp_path, monkeypatch):
    film = _film(tmp_path, sahne=2, kimlik={"characters": {"m": "carpenter"}})
    gercek = _akis.hikaye.durum_hesapla
    monkeypatch.setattr(_akis.hikaye, "durum_hesapla", lambda f: {**gercek(f), "senaryo": {**gercek(f)["senaryo"], "durum": "onayli"}})
    assert _akis.hesapla(film)["simdi"] == "gorsel_kurallar"


def test_ozel_kilitler_gorsel_kuralları_bitirir_referanssiz_kimlik_siradaki(tmp_path, monkeypatch):
    kilit = {"capture_lock": "handheld 35mm, sea-level swell", "grade_lock": "desaturated teal shadows", "donem": "1670 Ottoman Istanbul"}
    film = _onayla(_film(tmp_path, sahne=2, kimlik={"characters": {"m": "carpenter"}}, kilitler=kilit))
    gercek = _akis.hikaye.durum_hesapla
    monkeypatch.setattr(_akis.hikaye, "durum_hesapla", lambda f: {**gercek(f), "senaryo": {**gercek(f)["senaryo"], "durum": "onayli"}})
    r = _akis.hesapla(film)
    assert r["simdi"] == "gorsel_kimlik"
    assert next(a for a in r["adimlar"] if a["id"] == "gorsel_kurallar")["ozet"] == "Onaylandı: 1670 Ottoman Istanbul"
    assert next(a for a in r["adimlar"] if a["id"] == "gorsel_kimlik")["ozet"] == "0/1 kimlik kilitli"


def test_tum_adimlar_bitince_bitti_ve_sonraki_ekran(tmp_path, monkeypatch):
    kilit = {"capture_lock": "handheld 35mm", "grade_lock": "teal shadows"}
    film = _onayla(_film(tmp_path, sahne=1, kimlik={"characters": {"m": {"description": "carpenter", "ref": "a.png"}}}, kilitler=kilit))
    gercek = _akis.hikaye.durum_hesapla
    monkeypatch.setattr(_akis.hikaye, "durum_hesapla", lambda f: {**gercek(f), "senaryo": {**gercek(f)["senaryo"], "durum": "onayli"}})
    monkeypatch.setattr(_akis._kapi, "brief_sorunu", lambda f: "")
    r = _akis.hesapla(film)
    assert r["bitti"] and r["simdi"] is None and r["sonra"] is None
    assert r["sonraki_ekran"]["sekme"] == "storyboard"


def test_temel_bilgiler_degisince_temele_bagli_biten_adimlar_bayat(tmp_path, monkeypatch):
    film = _film(tmp_path, sahne=2)
    _onayla(film)
    monkeypatch.setattr(_akis._brief_temel, "temel_kaynak_oku", lambda f: "eski-ozet")
    r = _akis.hesapla(film)
    bayat = {a["id"] for a in r["adimlar"] if a["bayat"]}
    assert bayat == {"sahneler"}      # senaryo henuz bitmedi; anlatim temele bagli degil


def test_hesaplama_dosya_yazmaz(tmp_path):
    film = _film(tmp_path, sahne=2)
    once = {p: p.stat().st_mtime_ns for p in film.rglob("*") if p.is_file()}
    _akis.hesapla(film)
    assert {p: p.stat().st_mtime_ns for p in film.rglob("*") if p.is_file()} == once


def test_bozuk_workflow_reddedilir(tmp_path, monkeypatch):
    kotu = tmp_path / "w.json"
    kotu.write_text(json.dumps({"adimlar": [{"id": "a", "ad": "A"}]}), encoding="utf-8")
    monkeypatch.setattr(_akis, "WORKFLOW_YOLU", kotu)
    with pytest.raises(ValueError):
        _akis.tanim()


def test_ton_ve_stil_acik_onay_ister_kilitler_degisse_de_onaysiz_tamam_olmaz(tmp_path):
    kilit = {"capture_lock": "handheld 35mm, swell", "grade_lock": "teal shadows"}
    r = _akis.hesapla(_film(tmp_path, sahne=2, kilitler=kilit))
    adim = next(a for a in r["adimlar"] if a["id"] == "gorsel_kurallar")
    assert r["simdi"] == "gorsel_kurallar" and adim["onay"] is True and "onayınızı bekliyor" in adim["ozet"]


def test_onay_sonrasi_tamam_ve_kurallar_degisirse_bayat(tmp_path):
    kilit = {"capture_lock": "handheld 35mm, swell", "grade_lock": "teal shadows"}
    film = _onayla(_film(tmp_path, sahne=2, kilitler=kilit))
    assert _durumlar(_akis.hesapla(film))["gorsel_kurallar"] == "yapildi"
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    (film / "continuity.json").write_text(json.dumps({**cont, "grade_lock": "warm amber, low contrast"}), encoding="utf-8")
    r = _akis.hesapla(film)
    adim = next(a for a in r["adimlar"] if a["id"] == "gorsel_kurallar")
    assert r["simdi"] == "gorsel_kurallar" and adim["bayat"] is True and "yeniden onaylayın" in adim["ozet"]


def test_brief_ton_degisince_de_onay_bayatlar(tmp_path):
    kilit = {"capture_lock": "handheld 35mm, swell", "grade_lock": "teal shadows"}
    film = _onayla(_film(tmp_path, sahne=2, kilitler=kilit))
    (film / "00_brief" / "brief.md").write_text(BRIEF + "- Ton / duygu: karanlık, gerilim dolu\n", encoding="utf-8")
    assert _akis.hesapla(film)["simdi"] == "gorsel_kurallar"


def test_onay_yalniz_onay_isteyen_adimlara_verilir_ve_geri_alinabilir(tmp_path):
    film = _film(tmp_path, sahne=2)
    with pytest.raises(ValueError):
        _akis.onay_ver(film, "sahneler", "x")
    kayit = _akis.onay_ver(film, "gorsel_kurallar", "yönetmen onayı")
    assert kayit["not"] == "yönetmen onayı" and kayit["zaman"]
    _akis.onay_geri_al(film, "gorsel_kurallar")
    assert "gorsel_kurallar" not in _akis.onay_oku(film)["onaylar"]


def test_onay_dosya_olarak_00_brief_altinda_ve_hesap_yazmaz(tmp_path):
    film = _onayla(_film(tmp_path, sahne=1))
    assert (film / "00_brief" / "akis_onay.json").is_file()
    once = {p: p.stat().st_mtime_ns for p in film.rglob("*") if p.is_file()}
    _akis.hesapla(film)
    assert {p: p.stat().st_mtime_ns for p in film.rglob("*") if p.is_file()} == once


def _tur(film, tur, sinopsis=None):
    js = {"anlatim_tur": {"tur": tur, "otomatik": False}}
    (film / "02_senaryo" / "hikaye.json").write_text(json.dumps(js), encoding="utf-8")
    if sinopsis:
        (film / "02_senaryo" / "sinopsis.md").write_text(sinopsis, encoding="utf-8")


def test_fikir_sinopsis_yokken_ton_ve_stil_beklemez_once_sahneler(tmp_path):
    film = _film(tmp_path, anlatim="Bir kule ve bir marangoz.")
    _tur(film, "fikir")
    r = _akis.hesapla(film)
    assert [a["id"] for a in r["adimlar"]][2:4] == ["sahneler", "gorsel_kurallar"]   # sinopsis once: sira kendiliginden doner
    assert r["simdi"] == "sahneler" and _durumlar(r)["gorsel_kurallar"] == "kilitli"


@pytest.mark.parametrize("durum,ozet", [("taslak", "Sinopsis taslağı onayınızı bekliyor"),
                                         ("bayat", "Sinopsis eskidi: anlatım değişti, yeniden yazın")])
def test_fikirde_sinopsis_onaysizken_ton_ve_stile_atlanmaz(tmp_path, monkeypatch, durum, ozet):
    film = _film(tmp_path, anlatim="Bir kule ve bir marangoz.")
    _tur(film, "fikir", sinopsis="Kule ve marangoz arasinda bir gece.")
    gercek = _akis.hikaye.durum_hesapla
    monkeypatch.setattr(_akis.hikaye, "durum_hesapla",
                        lambda f: {**gercek(f), "sinopsis": {**gercek(f)["sinopsis"], "durum": durum}})
    r = _akis.hesapla(film)
    assert [a["id"] for a in r["adimlar"]][2:4] == ["sahneler", "gorsel_kurallar"]
    assert r["simdi"] == "sahneler"
    sahneler = next(a for a in r["adimlar"] if a["id"] == "sahneler")
    assert sahneler["ozet"] == ozet


def test_fikirde_sinopsis_onaylaninca_ton_ve_stil_acilir(tmp_path, monkeypatch):
    film = _film(tmp_path, anlatim="Bir kule ve bir marangoz.")
    _tur(film, "fikir", sinopsis="Kule ve marangoz arasinda bir gece.")
    gercek = _akis.hikaye.durum_hesapla
    monkeypatch.setattr(_akis.hikaye, "durum_hesapla",
                        lambda f: {**gercek(f), "sinopsis": {**gercek(f)["sinopsis"], "durum": "onayli"}})
    r = _akis.hesapla(film)
    assert [a["id"] for a in r["adimlar"]][2:4] == ["gorsel_kurallar", "sahneler"]
    assert r["simdi"] == "gorsel_kurallar"
    sahneler = next(a for a in r["adimlar"] if a["id"] == "sahneler")
    assert sahneler["ozet"] == "Sinopsis onaylı, sahne listesi bekleniyor"


@pytest.mark.parametrize("durum", ["taslak", "bayat"])
def test_sinopsis_anlatiminda_onay_bekleyen_sinopsis_taslagi_once_gelir(tmp_path, monkeypatch, durum):
    """Anlatimdan turetilmis sinopsis taslagi onay bekliyorsa sira Sinopsis'te kalir (13 adim: Senaryo, Look'tan once)."""
    film = _film(tmp_path, anlatim="Bir kule ve bir marangoz.")
    _tur(film, "sinopsis", sinopsis="Kule ve marangoz arasinda bir gece.")
    gercek = _akis.hikaye.durum_hesapla
    monkeypatch.setattr(_akis.hikaye, "durum_hesapla",
                        lambda f: {**gercek(f), "sinopsis": {**gercek(f)["sinopsis"], "durum": durum}})
    r = _akis.hesapla(film)
    assert [a["id"] for a in r["adimlar"]][2:4] == ["sahneler", "gorsel_kurallar"]
    assert r["simdi"] == "sahneler" and _durumlar(r)["gorsel_kurallar"] == "kilitli"


@pytest.mark.parametrize("tur", ["plan_listesi", "tam_senaryo"])
def test_dogrudan_anlatimda_sinopsis_dosyasi_olsa_da_ton_ve_stil_hemen_acilir(tmp_path, tur):
    """Plan listesi/tam senaryoda arayuz sinopsis onay dugmesi gostermez: sinopsis bayat/taslak gorunse de sira kilitlenmez."""
    film = _film(tmp_path, anlatim="Bir kule ve bir marangoz.")
    _tur(film, tur, sinopsis="Kule ve marangoz arasinda bir gece.")
    assert _akis.hikaye.durum_hesapla(film)["sinopsis"]["durum"] in ("taslak", "bayat")
    assert _akis.hesapla(film)["simdi"] == "gorsel_kurallar"


def test_yapilandirilmis_anlatimda_sinopsis_onaylaninca_ton_ve_stil_acilir(tmp_path, monkeypatch):
    film = _film(tmp_path, anlatim="Bir kule ve bir marangoz.")
    _tur(film, "sinopsis", sinopsis="Kule ve marangoz arasinda bir gece.")
    gercek = _akis.hikaye.durum_hesapla
    monkeypatch.setattr(_akis.hikaye, "durum_hesapla",
                        lambda f: {**gercek(f), "sinopsis": {**gercek(f)["sinopsis"], "durum": "onayli"}})
    r = _akis.hesapla(film)
    assert [a["id"] for a in r["adimlar"]][2:4] == ["gorsel_kurallar", "sahneler"]
    assert r["simdi"] == "gorsel_kurallar"


@pytest.mark.parametrize("tur", ["sinopsis", "plan_listesi", "tam_senaryo"])
def test_yapilandirilmis_anlatimda_ton_ve_stil_hemen_acilir(tmp_path, tur):
    film = _film(tmp_path)
    _tur(film, tur)
    assert _akis.hesapla(film)["simdi"] == "gorsel_kurallar"


def _planlar(film, motorlar):
    yol = film / "03_previz" / "shotlist.json"
    sl = json.loads(yol.read_text(encoding="utf-8"))
    sl["shots"] = [{"id": f"sc01_sh0{i + 1}", "engine": m, "duration_s": 5.0} for i, m in enumerate(motorlar)]
    yol.write_text(json.dumps(sl), encoding="utf-8")


def _kimlikli_film(tmp_path, monkeypatch):
    film = _film(tmp_path, sahne=2, kimlik={"locations": {"stüdyo": {"tr": "Stüdyo", "description": "studio"}}},
                 kilitler={"capture_lock": "Slow push-in.", "grade_lock": "Neutral grade."})
    _onayla(film)
    gercek = _akis.hikaye.durum_hesapla
    monkeypatch.setattr(_akis.hikaye, "durum_hesapla", lambda f: {**gercek(f), "senaryo": {**gercek(f)["senaryo"], "durum": "onayli"}})
    return film


def test_yalniz_blender_planlari_olan_filmde_onizleme_ve_kilit_referans_istemez(tmp_path, monkeypatch):
    film = _kimlikli_film(tmp_path, monkeypatch)
    _planlar(film, ["blender", "blender"])
    adim = next(a for a in _akis.hesapla(film)["adimlar"] if a["id"] == "gorsel_kimlik")
    assert adim["durum"] == "yapildi" and "gerekmez" in adim["ozet"]


def test_h3_plani_varsa_onizleme_ve_kilit_hala_referans_ister(tmp_path, monkeypatch):
    film = _kimlikli_film(tmp_path, monkeypatch)
    _planlar(film, ["blender", "h3"])
    r = _akis.hesapla(film)
    assert r["simdi"] == "gorsel_kimlik" and "0/1" in next(a for a in r["adimlar"] if a["id"] == "gorsel_kimlik")["ozet"]


def test_plan_yokken_onizleme_ve_kilit_eski_davranisi_korur(tmp_path, monkeypatch):
    film = _kimlikli_film(tmp_path, monkeypatch)
    assert _akis.hesapla(film)["simdi"] == "gorsel_kimlik"


def test_workflow_bagliliklari_gecerli_ve_dongusuz():
    adimlar = _akis.tanim()["adimlar"]
    sira = {a["id"]: i for i, a in enumerate(adimlar)}
    for a in adimlar:
        assert isinstance(a.get("bagli_oldugu"), list), a["id"]
        assert a["id"] not in a["bagli_oldugu"], f"{a['id']} kendine bagli"
        for ust in a["bagli_oldugu"]:
            assert ust in sira, f"{a['id']} -> bilinmeyen {ust}"
            assert sira[ust] < sira[a["id"]], f"{a['id']} -> {ust} sirada daha sonra (topolojik degil)"
    assert next(a for a in adimlar if a["id"] == "temel")["bagli_oldugu"] == []


def test_yalniz_kapilar_sert_kapi():
    adimlar = _akis.tanim()["adimlar"]
    assert all(isinstance(a.get("sert_kapi"), bool) for a in adimlar)
    assert [a["id"] for a in adimlar if a["sert_kapi"]] == ["kapilar"]
