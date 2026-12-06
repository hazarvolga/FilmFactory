"""PAKET BG: Hikaye -> Storyboard kimlik baglama, nesne yedegi kaldirimi, keyframe referanslari,
ozel ad cevirisi kilidi, pilot 12-alan on-doldurma ve uydurma kimlik suzgeci testleri.

Tum testler yalniz inline / tmp_path fixture kullanir; Filmler/ klasorunu okumaz/yazmaz.
"""
from __future__ import annotations

import argparse
import base64
import json
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _karakter_yapilandir as ky  # noqa: E402
import _kart_profil as kp  # noqa: E402
import _plan_bagla as pb  # noqa: E402
import _prompt_zengin as pz  # noqa: E402
import _sureklilik as su  # noqa: E402
import _sureklilik_kalite as sk  # noqa: E402
import _tarif_denetim as td  # noqa: E402
import _yorumcu as yo  # noqa: E402
import gorsel  # noqa: E402
import hikaye  # noqa: E402
import oto  # noqa: E402

# 1x1 gecerli PNG baytlari (test sidecar / referans gorselleri icin)
_TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aRX0AAAAASUVORK5CYII="
)


def _ornek_continuity() -> dict:
    return {
        "donem": "1670 Ottoman Istanbul, period-accurate costumes, architecture and objects, no modern elements",
        "characters": {
            "deli_marangoz": {
                "description": "Lean, aging Ottoman carpenter in a tattered dark wool cloak, carrying a worn iron hammer.",
                "tr": "Deli Marangoz: yırtık koyu aba giyen zayıf yaşlı Osmanlı marangozu.",
                "tur": "insan",
            },
            "suleyman_reis": {
                "description": "Young, resolute Ottoman sailor in a salt-stained dark wool coat and trousers.",
                "tr": "Süleyman Reis: genç ve kararlı Osmanlı denizcisi.",
                "tur": "insan",
            },
            "diyavol_pasa": {
                "description": "Old, imposing Ottoman captain in a richly embroidered dark brocade kaftan, sash, and turban.",
                "tr": "Diyavol Paşa: koyu kaftanlı ve sarıklı yaşlı Osmanlı kaptanı.",
                "tur": "insan",
            },
        },
        "locations": {
            "galata_cityscape": {
                "description": "17th-century Ottoman Istanbul stone streets near Galata Tower, overhanging timber houses.",
                "tr": "Galata şehir silüeti ve ıslak taş sokaklar.",
            },
            "shipyard_wharf": {
                "description": "17th-century Ottoman wooden shipyard wharf, massive timber drydock scaffolding, ropes.",
                "tr": "Kasımpaşa tersane rıhtımı ve ahşap iskele.",
            },
            "galleon_deck": {
                "description": "Open-air main deck of a 17th-century Ottoman war galleon, wooden planking, tall masts, rigging.",
                "tr": "Kalyonun ana güvertesi ve yüksek direkler.",
            },
            "captain_cabin": {
                "description": "Enclosed timber captain cabin with a carved oak map table and oil lanterns.",
                "tr": "Kaptan kamarası, oyma harita masası ve yağ lambaları.",
            },
            "ship_hold": {
                "description": "Dark lower deck ship hold with heavy oak ribs and bronze cannons facing gunports.",
                "tr": "Geminin alt güverte ambarı ve bronz toplar.",
            },
        },
        "time_of_day": {
            "silver_full_moonlight": {
                "description": "Silver full moonlight breaking through cold coastal clouds.",
                "tr": "Gümüş dolunay ışığı.",
            },
            "deep_night": {
                "description": "Pitch black deep night with cold sea mist.",
                "tr": "Koyu zifiri gece ve sis.",
            },
        },
        "objects": {
            "galleon_amat": {
                "description": "Colossal pitch-black 58-gun three-masted 17th-century Ottoman war galleon AMAT.",
                "tr": "AMAT: 58 toplu kara Osmanlı savaş kalyonu.",
                "tur": "tasit",
            },
            "brass_hourglass": {
                "description": "17th-century brass-and-glass hourglass with fine golden sand.",
                "tr": "Pirinç kum saati.",
                "tur": "donem_esya",
            },
            "forbidden_book": {
                "description": "Heavy leather-bound forbidden occult book with yellowed parchment pages.",
                "tr": "Yasaklı deri ciltli kitap.",
                "tur": "donem_esya",
            },
            "iron_spike": {
                "description": "Heavy forged black iron shipbuilding spike.",
                "tr": "Dövme demir çivi.",
                "tur": "arac_gerec",
            },
        },
    }


def _ornek_film(tmp_path: Path, cont: dict | None = None, shots: list[dict] | None = None) -> Path:
    film = tmp_path / "ornek_film"
    (film / "00_brief").mkdir(parents=True)
    (film / "02_senaryo").mkdir(parents=True)
    (film / "03_previz").mkdir(parents=True)
    (film / "00_brief" / "brief.md").write_text(
        "# Brief\n- Amaç: 1670 Osmanlı deniz gerilimi\n- Süre hedefi: 60 sn\n- Platform: YouTube\n- Bölge: TR\n- GPU bütçesi: düşük\n",
        encoding="utf-8",
    )
    (film / "00_brief" / "anlatim.md").write_text(
        "1670 İstanbul. Galata'da dolunay altında Deli Marangoz sis içinden çıkar. "
        "Kasımpaşa tersane rıhtımında AMAT kalyonuna Süleyman Reis biner. "
        "Diyavol Paşa kaptan kamarasında pirinç kum saatine bakar, yasaklı kitabın sayfalarını açar. "
        "Karanlık ambarda dövme demir çivi çakılır. Kameraya yaklaşımı ve kameraya hücumu ile biter.\n",
        encoding="utf-8",
    )
    (film / "continuity.json").write_text(json.dumps(cont or _ornek_continuity(), ensure_ascii=False), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({"aspect": "16:9", "shots": shots or []}, ensure_ascii=False),
        encoding="utf-8",
    )
    return film


# ------------------------------------------------------------------ 1. Plan -> Kimlik 4-gruplu baglama

def test_plan_listesi_4_gruplu_baglama_mevcut_koruma_ve_uyarilar(tmp_path):
    shots = [
        {
            "id": "sc01_sh01",
            "kaynak_satir": "1. sc01_sh01 · Galata Kulesi üzerinde gümüş dolunay belirir.",
            "characters": [], "location": "", "time": "", "props": [],
        },
        {
            "id": "sc01_sh02",
            "kaynak_satir": "2. sc01_sh02 · Gece Galata taş sokağında Deli Marangoz sisten yürüyerek çıkar.",
            "characters": [], "location": "", "time": "", "props": [],
        },
        {
            "id": "sc02_sh02",
            "kaynak_satir": "3. sc02_sh02 · Kaptan kamarasında pirinç kum saati yavaşça akar.",
            "characters": [], "location": "", "time": "", "props": [],
        },
        {
            "id": "sc02_sh04",
            "kaynak_satir": "4. sc02_sh04 · Süleyman Reis yasaklı kitabın sararmış sayfasını açar.",
            "characters": [], "location": "", "time": "", "props": [],
            # Model dustugunde olusan taslak niyet dump'i diger kimlikleri yanlis baglamamali!
            "niyet": {
                "durum": "taslak",
                "kaynak": {"plan_turu": "taslak"},
                "en": {"ozne": "Deli Marangoz, Diyavol Pasa", "baslangic": "Galata Tower under silver full moonlight with brass hourglass"},
            },
            "niyet_urettigi": ["start_state"],
            "start_state": "Deli Marangoz on Galata stone street with brass hourglass",
        },
        {
            "id": "sc03_sh05",
            "kaynak_satir": "5. sc03_sh05 · Rıhtım yerine alt güverte ambarında Süleyman Reis demir çiviye bakar.",
            "characters": [], "location": "", "time": "", "props": [],
        },
        {
            "id": "sc03_sh06",
            "kaynak_satir": "6. sc03_sh06 · Elindeki pirinç boruyu üfler, karanlık suya sessizce bakar.",
            "characters": [], "location": "", "time": "", "props": [],
        },
        {
            "id": "sc04_sh01",
            "kaynak_satir": "7. sc04_sh01 · Elle bağlanmış alan korunur, eksikler eklenir: Deli Marangoz AMAT güvertesinde.",
            "characters": ["diyavol_pasa"], "location": "captain_cabin", "time": "silver_full_moonlight", "props": ["iron_spike"],
        },
    ]
    film = _ornek_film(tmp_path, shots=shots)
    sonuc = pb.planlari_bagla(film, yaz=True)

    assert sonuc["yazildi"] is True
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    by_id = {s["id"]: s for s in sl["shots"]}

    assert by_id["sc01_sh01"]["location"] == "galata_cityscape"
    assert by_id["sc01_sh01"]["time"] == "silver_full_moonlight"
    assert by_id["sc01_sh01"]["characters"] == []

    assert by_id["sc01_sh02"]["characters"] == ["deli_marangoz"]
    assert by_id["sc01_sh02"]["location"] == "galata_cityscape"
    assert by_id["sc01_sh02"]["time"] == "deep_night"

    assert by_id["sc02_sh02"]["location"] == "captain_cabin"
    assert by_id["sc02_sh02"]["props"] == ["brass_hourglass"]

    # Taslak dump yok sayildi: yalniz gercek kaynak_satir kimlikleri baglandi
    assert by_id["sc02_sh04"]["characters"] == ["suleyman_reis"]
    assert by_id["sc02_sh04"]["props"] == ["forbidden_book"]
    assert by_id["sc02_sh04"]["location"] == ""
    assert by_id["sc02_sh04"]["time"] == ""

    # "... yerine" dislamasi + "alt guverte ambari" -> ship_hold (shipyard_wharf/galleon_deck degil)
    assert by_id["sc03_sh05"]["characters"] == ["suleyman_reis"]
    assert by_id["sc03_sh05"]["location"] == "ship_hold"
    assert by_id["sc03_sh05"]["props"] == ["iron_spike"]

    # "pirinc boru" malzeme sifatiyla brass_hourglass'a baglanmaz -> bagsiz plan + acik uyari
    assert by_id["sc03_sh06"]["props"] == []
    assert "sc03_sh06" in sonuc["bagsiz_planlar"]
    assert any("sc03_sh06" in u and "plan kimliklere bagli degil" in u for u in sonuc["uyarilar"])

    # Elle bagli alanlar korunur, eksikler eklenir
    assert by_id["sc04_sh01"]["location"] == "captain_cabin"
    assert by_id["sc04_sh01"]["time"] == "silver_full_moonlight"
    assert by_id["sc04_sh01"]["characters"] == ["diyavol_pasa", "deli_marangoz"]
    assert by_id["sc04_sh01"]["props"] == ["iron_spike", "galleon_amat"]


def test_hikaye_karakter_bagla_ve_pilot_sureklilik_planlari_baglar(tmp_path, capsys):
    shots = [
        {"id": "sc01_sh01", "kaynak_satir": "1. sc01_sh01 · Galata üzerinde dolunay.", "characters": [], "location": "", "time": "", "props": []},
        {"id": "sc01_sh02", "kaynak_satir": "2. sc01_sh02 · Sadece sessiz dalga.", "characters": [], "location": "", "time": "", "props": []},
    ]
    film = _ornek_film(tmp_path, shots=shots)
    (film / "02_senaryo" / "senaryo.json").write_text(json.dumps({"sahneler": []}), encoding="utf-8")

    hikaye.k_karakter_bagla(argparse.Namespace(film=str(film), yaz=True, kaynak="yonetmen", json=True))
    out = json.loads(capsys.readouterr().out)
    assert out["plan_yazildi"] is True
    assert "sc01_sh01" in out["plan_guncellenen"]
    assert "sc01_sh02" in out["bagsiz_planlar"]
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    assert sl["shots"][0]["location"] == "galata_cityscape"
    assert sl["shots"][0]["time"] == "silver_full_moonlight"

    # Pilot sureklilik adimi da baglamayi calistirir ve eslesmeyenleri pilot uyarilarina yazar
    sl["shots"][0]["location"] = ""
    sl["shots"][0]["time"] = ""
    (film / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")
    uyarilar: list[str] = []
    rc_err = oto._durak1_adim_yurut(
        film, "sureklilik", "bekliyor",
        lambda k, a: (0, json.dumps({"oneri": {}, "uyarilar": []}), ""),
        [], uyarilar,
    )
    assert rc_err is None
    sl2 = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    assert sl2["shots"][0]["location"] == "galata_cityscape"
    assert any("sc01_sh02" in u and "plan kimliklere bagli degil" in u for u in uyarilar)


# ------------------------------------------------------------------ 2. Bagsiz planda nesne yedegi YOK + sidecar & pilot uyarisi

def test_bagsiz_planda_nesne_yedegi_eklenmez_ve_sidecar_ile_pilota_uyari_yazilir(tmp_path, monkeypatch, capsys):
    cont = _ornek_continuity()
    film = _ornek_film(tmp_path, cont=cont)
    # Birden fazla mekan ve nesne kilitli olsun (amat-v02 gercek senaryosu)
    for rel in (
        "01_bible/referans/mekan/galata_cityscape__plaka__s42.png",
        "01_bible/referans/mekan/shipyard_wharf__plaka__s42.png",
        "01_bible/referans/isik/silver_full_moonlight__isik__s42.png",
        "01_bible/referans/isik/deep_night__isik__s42.png",
        "01_bible/referans/nesne/galleon_amat__iskelet__s42.png",
        "01_bible/referans/nesne/brass_hourglass__gorunum__s42.png",
    ):
        p = film / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(_TINY_PNG)
    cont["locations"]["galata_cityscape"]["ref"] = "01_bible/referans/mekan/galata_cityscape__plaka__s42.png"
    cont["locations"]["shipyard_wharf"]["ref"] = "01_bible/referans/mekan/shipyard_wharf__plaka__s42.png"
    cont["time_of_day"]["silver_full_moonlight"]["ref"] = "01_bible/referans/isik/silver_full_moonlight__isik__s42.png"
    cont["time_of_day"]["deep_night"]["ref"] = "01_bible/referans/isik/deep_night__isik__s42.png"
    cont["objects"]["galleon_amat"]["ref"] = "01_bible/referans/nesne/galleon_amat__iskelet__s42.png"
    cont["objects"]["brass_hourglass"]["ref"] = "01_bible/referans/nesne/brass_hourglass__gorunum__s42.png"
    (film / "continuity.json").write_text(json.dumps(cont), encoding="utf-8")

    shot = {
        "id": "sc02_sh05",
        "engine": "h3",
        "size": "Medium shot",
        "angle": "eye level",
        "characters": [], "location": "", "time": "", "props": [],
        "start_state": "Dark open sea swells beneath heavy clouds",
        "notes_tr": "Karanlik dalgalar kabariyor.",
    }
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"aspect": "16:9", "shots": [shot]}), encoding="utf-8")

    # Gercek calistir_motor -> sidecar JSON yazimini dogrulamak icin yalniz mlx_medya ag katmanini sahtele
    import mlx_medya
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda _f: film)
    monkeypatch.setattr(gorsel, "gcfg", lambda: {"t2i": "mlx-serve", "edit": "mlx-serve", "argv": {}})
    monkeypatch.setattr(mlx_medya, "model_sec", lambda *_a, **_k: "flux-test")
    b64_png = base64.b64encode(_TINY_PNG).decode("ascii")
    t2i_cagrilar = []
    monkeypatch.setattr(
        mlx_medya, "istek",
        lambda uc, govde, *_a: t2i_cagrilar.append(govde) or (json.dumps({"data": [{"b64_json": b64_png}]}).encode(), "ok"),
    )
    monkeypatch.setattr(
        mlx_medya, "istek_form",
        lambda *_a, **_k: pytest.fail("Bagsiz planda nesne yedegi ile edit cagrilmamali!"),
    )

    gorsel.k_kare(argparse.Namespace(film=str(film), shot="sc02_sh05", aday=1, seed=42, mod="foto", dry_run=False, hangi="baslangic"))
    stdout = capsys.readouterr().out
    assert "plan kimliklere bagli degil" in stdout
    assert len(t2i_cagrilar) == 1

    sidecar = film / "03_previz" / "keyframes" / "sc02_sh05__ref__s42.png.json"
    assert sidecar.is_file()
    veri = json.loads(sidecar.read_text(encoding="utf-8"))
    assert veri["girdiler"] == []
    assert "plan kimliklere bagli degil" in veri.get("uyarilar", [])

    # Pilot keyframes adimi da bagsiz plan uyarisini uyarilar listesine yazar
    uyarilar: list[str] = []
    # Mevcut disk keyframe'i baglayarak runner cagrilarina gerek kalmadan kontrol et
    oto._keyframes_yurut(film, lambda k, a: (0, "", ""), [], uyarilar)
    assert any("sc02_sh05" in u and "plan kimliklere bagli degil" in u for u in uyarilar)


# ------------------------------------------------------------------ 3. Karakter sayfasi + mekan plakasi + isik ref -> keyframe girdiler

def test_bagli_planda_karakter_sayfasi_mekan_plakasi_ve_isik_referansi_girdilere_girer(tmp_path, monkeypatch):
    cont = _ornek_continuity()
    film = _ornek_film(tmp_path, cont=cont)

    # Karakter sayfasi (__sayfa__ + on.png + yuz_on.png), mekan plakasi ve bagimsiz isik referansi kur
    sayfa_png = film / "01_bible/referans/karakter/deli_marangoz__sayfa__s42.png"
    sayfa_dir = film / "01_bible/referans/karakter/deli_marangoz__sayfa__s42"
    sayfa_dir.mkdir(parents=True, exist_ok=True)
    sayfa_png.write_bytes(_TINY_PNG)
    (sayfa_dir / "on.png").write_bytes(_TINY_PNG)
    (sayfa_dir / "yuz_on.png").write_bytes(_TINY_PNG)

    mekan_png = film / "01_bible/referans/mekan/galata_cityscape__plaka__s42.png"
    mekan_png.parent.mkdir(parents=True, exist_ok=True)
    mekan_png.write_bytes(_TINY_PNG)

    isik_png = film / "01_bible/referans/isik/silver_full_moonlight__isik__s42.png"
    isik_png.parent.mkdir(parents=True, exist_ok=True)
    isik_png.write_bytes(_TINY_PNG)
    # Bagimsiz isik referansi (t2i, mekan plakasindan edit degil -> hem isik hem mekan girdiye girer)
    (isik_png.parent / "silver_full_moonlight__isik__s42.png.json").write_text(
        json.dumps({"islem": "t2i", "girdiler": []}), encoding="utf-8",
    )

    cont["characters"]["deli_marangoz"]["ref"] = "01_bible/referans/karakter/deli_marangoz__sayfa__s42.png"
    cont["locations"]["galata_cityscape"]["ref"] = "01_bible/referans/mekan/galata_cityscape__plaka__s42.png"
    cont["time_of_day"]["silver_full_moonlight"]["ref"] = "01_bible/referans/isik/silver_full_moonlight__isik__s42.png"
    (film / "continuity.json").write_text(json.dumps(cont), encoding="utf-8")

    shots = [
        {
            "id": "sc01_sh02",
            "size": "Medium shot", "angle": "eye level",
            "characters": ["deli_marangoz"],
            "location": "galata_cityscape",
            "time": "silver_full_moonlight",
            "props": [],
            "start_state": "The carpenter Deli Marangoz stands in the misty Galata stone street",
        },
        {
            "id": "sc01_sh02_cu",
            "size": "Close-up", "angle": "eye level",
            "characters": ["deli_marangoz"],
            "location": "galata_cityscape",
            "time": "silver_full_moonlight",
            "props": [],
            "start_state": "Close-up of Deli Marangoz's weathered face",
        },
    ]
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"aspect": "16:9", "shots": shots}), encoding="utf-8")
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda _f: film)

    cagrilar = []
    monkeypatch.setattr(
        gorsel, "calistir_motor",
        lambda islem, prompt, cikti, w, h, seed, gorseller, dry, negatif="":
            cagrilar.append({"islem": islem, "prompt": prompt, "gorseller": [Path(g).name for g in gorseller]}),
    )

    # 1) Orta plan: karakter sayfasi on paneli (__tek.png), isik ref ve mekan plakasi
    gorsel.k_kare(argparse.Namespace(film=str(film), shot="sc01_sh02", aday=1, seed=42, mod="foto", dry_run=True, hangi="baslangic"))
    assert cagrilar[0]["islem"] == "edit"
    assert cagrilar[0]["gorseller"] == [
        "deli_marangoz__sayfa__s42__tek.png",
        "silver_full_moonlight__isik__s42.png",
        "galata_cityscape__plaka__s42.png",
    ]

    # 2) Yakin plan: karakter sayfasi yuz paneli (__yuz.png) + bagimsiz isik ref
    gorsel.k_kare(argparse.Namespace(film=str(film), shot="sc01_sh02_cu", aday=1, seed=42, mod="foto", dry_run=True, hangi="baslangic"))
    assert cagrilar[1]["islem"] == "edit"
    assert cagrilar[1]["gorseller"] == [
        "deli_marangoz__sayfa__s42__yuz.png",
        "silver_full_moonlight__isik__s42.png",
    ]


# ------------------------------------------------------------------ 4. Ozel ad cevirisi kilidi

def test_ozel_ad_cevirisi_kilidi_mad_hatter_engellenir_ve_kimlik_korunur(tmp_path):
    film = _ornek_film(tmp_path)
    shot = {"characters": ["deli_marangoz"], "location": "galata_cityscape", "time": "deep_night", "props": []}
    baglam = yo.baglam_hazirla(film, shot)
    assert "deli_marangoz" in baglam["characters"]

    istekler = []

    def sahte_gonder(govde):
        istekler.append(govde)
        if len(istekler) == 1:
            return {"choices": [{"message": {"content": json.dumps({
                "plan_turu": "acilis",
                "asil_an": "Deli Marangoz sisin icinden cikar",
                "baslangic": "Galata sokaginda sis icinde Deli Marangoz belirir",
                "bitis": "Deli Marangoz on plana yaklasir",
                "ses_olayi": "islak tas adim sesi",
                "kesilemez": False,
            })}}]}
        # Model yanlislikla "Mad Hatter" ve "Devil Pasha" dondurse bile deterministik kilit duzeltir!
        return {"choices": [{"message": {"content": json.dumps({
            "ozne": "Mad Hatter",
            "hedef": "",
            "eylem": "walks forward through cold mist",
            "baslangic": "The Mad Hatter stands on wet stone street in Galata holding a hammer, while Mad Hatter's tattered wool cloak trails behind in dim night fog.",
            "bitis": "Mad Hatter steps closer to foreground.",
            "ses": "wet footsteps on stone",
            "staging": "The Mad Hatter centered on wet Galata alley",
            "gaze_direction": "looking straight ahead",
            "lighting": "dim moonlight through mist",
            "relative_scale": "",
            "camera_size": "Medium shot",
            "camera_angle": "eye level",
            "camera_move": "slow dolly in",
        })}}]}

    sonuc = yo.yorumla("Deli Marangoz gece Galata sokaginda sisten cikar.", gonder=sahte_gonder, baglam=baglam)

    # 1) LLM isteginde PROPER NAME LOCK kurali ve proper_name_lock alani mevcut
    en_sistem = istekler[1]["messages"][0]["content"]
    en_user = json.loads(istekler[1]["messages"][1]["content"])
    assert "PROPER NAME LOCK" in en_sistem
    assert "proper_name_lock" in en_user
    assert any(k.get("keep_name") == "Deli Marangoz" for k in en_user["proper_name_lock"])

    # 2) Ciktida "Mad Hatter" kesinlikle yok, "Deli Marangoz" korunuyor
    tum_en = " ".join(sonuc["en"].values())
    assert "mad hatter" not in tum_en.lower()
    assert "hatter" not in tum_en.lower()
    assert "Deli Marangoz" in sonuc["en"]["ozne"]
    assert "Deli Marangoz" in sonuc["en"]["baslangic"]
    assert "Deli Marangoz's" in sonuc["en"]["baslangic"]

    # 3) Zengin istem (_prompt_zengin) de PROPER_NAME_LOCK gonderir ve ciktida Mad Hatter'i duzeltir
    girdi = {
        "plan": {"action": "Deli Marangoz walks through Galata"},
        "sahne": "Deli Marangoz sokakta",
        "sure_s": 5, "aspect": "16:9", "kilitli_lens_mm": 35, "look_dna": "",
        "donem": "1670 Ottoman Istanbul",
        "kimlikler": {
            "characters": [{"id": "deli_marangoz", "tarif": "lean aging Ottoman carpenter"}],
            "location": {"id": "galata_cityscape", "tarif": "stone street"},
            "time": None, "objects": [], "asset_states": [],
        },
        "gorsel_kurallar": {}, "capture_lock": "", "kacinilacaklar": [], "yasakli_terimler": [], "koru_adlar": ["deli_marangoz"],
    }
    istem_json = json.loads(pz._istem(girdi))
    assert "PROPER_NAME_LOCK" in istem_json
    ham_zengin = {
        "kadraj": "Medium shot, 35mm lens, 16:9.",
        "subject_etiket": "Mad Hatter Entering",
        "environment_etiket": "Galata Alley",
        "subject_action": "The Mad Hatter steps forward through cold night mist. His weathered hand grips the worn iron hammer.",
        "environment": "Wet stone street of Galata with timber houses.",
        "camera_motion": "Slow dolly in as mist drifts.",
        "end_state": "Mad Hatter stops in foreground.",
        "lighting_atmosphere": "Cold pale moonlight through sea mist.",
        "image_quality": "Photorealistic natural textures.",
        "avoid": "no cartoon, no modern clothes, no extra people, no distortion, no blur, no glitch",
    }
    metin, bolumler, uyarilar = pz.birlestir(ham_zengin, girdi, insanli=True)
    assert "mad hatter" not in metin.lower()
    assert "Deli Marangoz" in bolumler["subject_action"]
    assert "Deli Marangoz" in bolumler["subject_etiket"]
    assert any("özel ad" in u.lower() for u in uyarilar)


# ------------------------------------------------------------------ 5. Pilot 12-alan on-doldurma + eylem sizintisi ayiklama

def _ornek_yapilandir_yaniti() -> dict:
    return {
        "tur": "insan",
        "yas": "aged man in his late fifties",
        "yas_tr": "ellilerinin sonunda yaşlı adam",
        "yapi": "lean wiry frame, slightly stooped shoulders",
        "yapi_tr": "ince kemikli yapı, hafif kambur omuzlar",
        "yuz": "gaunt hollow-cheeked angular face, deep brow lines",
        "yuz_tr": "zayıf çökük yanaklı köşeli yüz, derin alın çizgileri",
        "goz": "dark sunken eyes under bushy grey brows",
        "goz_tr": "gür kır kaşlar altında çukur koyu gözler",
        "sac": "tangled shoulder-length grey hair and ragged beard",
        "sac_tr": "omuz hizasında dolaşık kır saç ve dağınık sakal",
        "ten": "weathered pale olive skin with fine creases",
        "ten_tr": "rüzgârdan yıpranmış solgun buğday ten, ince kırışıklıklar",
        "kiyafet": "tattered dark charcoal wool cloak over coarse linen shirt",
        "kiyafet_tr": "kaba keten gömlek üzerine yırtık koyu yün aba",
        "ayakkabi": "worn dark brown leather Ottoman boots",
        "ayakkabi_tr": "yıpranmış koyu kahverengi deri Osmanlı çizmeleri",
        "eller": "calloused scarred carpenter hands with stained knuckles",
        "eller_tr": "nasırlı yara izli marangoz elleri",
        "tasinan": "worn iron hammer and leather pouch of forged nails",
        "tasinan_tr": "yıpranmış demir çekiç ve dövme çivi kesesi",
        "palet": "charcoal wool, ash grey, raw linen, rusted iron",
        "palet_tr": "kömür yünü, kül grisi, ham keten, paslı demir",
        "ayirt": "frayed cloak hem and chalk-dusted wool cuffs",
        "ayirt_tr": "yırtık aba eteği ve tebeşir tozlu kol uçları",
        "onerilen_alanlar": ["goz", "ayakkabi"],
        "ayiklanan": ["sisten çıkarken"],
    }


def test_tarif_temizle_sahne_eylemlerini_ayiklar():
    for kirli, yasak in (
        ("Lean, aging Ottoman carpenter in a tattered dark wool cloak, emerges from the mist.", "emerges"),
        ("Young, resolute Ottoman sailor in a salt-stained dark wool coat, ascends the gangplank to the dark deck.", "ascends"),
        ("Old, imposing Ottoman captain in a dark brocade kaftan and turban, traces a course on a parchment map.", "traces"),
    ):
        temiz, ayik = td.tarif_temizle(kirli)
        assert yasak not in temiz.lower()
        assert "mist" not in temiz.lower() and "gangplank" not in temiz.lower() and "deck" not in temiz.lower()
        assert ayik, f"Ayiklanan bos olmamali: {kirli}"
    # Masum isim ("traces of soot") yanlislikla silinmemeli
    temiz_masum, ayik_masum = td.tarif_temizle("Weathered pale skin with faint traces of soot on the cheek")
    assert "traces of soot" in temiz_masum and ayik_masum == []


@pytest.mark.karakter_ondoldur_gercek
def test_pilot_sureklilik_12_alan_ondoldurma_ve_hata_durumunda_atlama(tmp_path, monkeypatch):
    cont = {
        "donem": "1670 Ottoman Istanbul",
        "characters": {},
        "locations": {"galata_cityscape": {"description": "17th-century stone street in Galata"}},
        "time_of_day": {},
        "objects": {},
    }
    film = _ornek_film(tmp_path, cont=cont)

    def sahte_runner(komut, args):
        if komut == "hikaye" and args[0] == "sureklilik":
            c = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
            c["characters"]["deli_marangoz"] = {
                "description": "Lean, aging Ottoman carpenter in a tattered dark wool cloak, emerges from the mist.",
                "tr": "Deli Marangoz: yırtık koyu yün aba giyen yaşlı Osmanlı marangozu.",
                "tur": "insan",
            }
            c["characters"]["suleyman_reis"] = {
                "description": "Young, resolute Ottoman sailor in a salt-stained dark wool coat, ascends the gangplank to the dark deck.",
                "tr": "Süleyman Reis: genç Osmanlı denizcisi.",
                "tur": "insan",
            }
            (film / "continuity.json").write_text(json.dumps(c, ensure_ascii=False), encoding="utf-8")
            return 0, json.dumps({"oneri": {}, "uyarilar": []}), ""
        return 0, "", ""

    # Ilk karakter basarili (12 alan + onerilen_alanlar), ikinci karakter 503 hatasi -> pilot durmaz, uyari yazar!
    gercek_yapilandir = ky.yapilandir

    def sahte_yapilandir(text, *, film_dir=None, item_id="", gonder=None):
        if item_id == "suleyman_reis":
            raise ky.YapilandirmaHatasi(503, "Yerel dil modeline ulasilamadi (test 503).")
        return gercek_yapilandir(
            text, film_dir=film_dir, item_id=item_id,
            gonder=lambda _g: {"choices": [{"message": {"content": json.dumps(_ornek_yapilandir_yaniti(), ensure_ascii=False)}}]},
        )

    monkeypatch.setattr(oto._karakter_yapilandir, "yapilandir", sahte_yapilandir)
    uyarilar: list[str] = []
    hata = oto._durak1_adim_yurut(film, "sureklilik", "bekliyor", sahte_runner, [], uyarilar)
    assert hata is None

    son_cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    dm = son_cont["characters"]["deli_marangoz"]
    assert dm["tur"] == "insan"
    assert set(dm["alanlar"]) == set(kp.KARAKTER_GORSEL_ALANLARI)
    assert set(dm["alanlar_tr"]) == set(kp.KARAKTER_GORSEL_ALANLARI)
    # Tum dolu alanlar onerilen_alanlar icinde isaretli
    dolu = [a for a in kp.KARAKTER_GORSEL_ALANLARI if dm["alanlar"][a].lower() not in kp.BOS_DEGERLER]
    assert dm["onerilen_alanlar"] == dolu and len(dolu) == 12
    assert "emerges" not in dm["description"].lower()

    # Ikinci karakter 503'te atlandi, pilot durmadi, eylem sizintisi yine de temizlendi, uyari yazildi
    sr = son_cont["characters"]["suleyman_reis"]
    assert "alanlar" not in sr
    assert "ascends" not in sr["description"].lower() and "gangplank" not in sr["description"].lower()
    assert any("suleyman_reis" in u and "503" in u for u in uyarilar)


# ------------------------------------------------------------------ 6. Uydurma kimlik suzgeci

def test_uydurma_kimlik_suzgeci_donem_celiskisi_ve_bagsiz_uydurma(tmp_path, capsys):
    brief_md = "# Brief\n- Amaç: 1670 Osmanlı kalyon gerilimi\n- Dönem: 17. yüzyıl Osmanlı İstanbul\n"
    anlatim = (
        "1670 yılı İstanbul. Galata'da dolunay altında Deli Marangoz sis içinden çıkar. "
        "Kasımpaşa tersanesinde AMAT kalyonuna yavaş kamera yaklaşımı yapılır. "
        "Son planda AMAT kameraya hücum eder ve kamerayı yutar."
    )
    shots = [
        {"id": "sc01_sh01", "kaynak_satir": "1. sc01_sh01 · Galata üzerinde dolunay ve Deli Marangoz."},
        {"id": "sc04_sh01", "kaynak_satir": "2. sc04_sh01 · AMAT kalyonunun kameraya hücumu."},
    ]

    # 1) Sinematografi kamera ifadeleri tarihsel filmde smartphone_or_camera kapsama uyarisi TETIKLEMEZ
    eksik = sk.eksik_hikaye_ogeleri(
        {"donem": "1670 Ottoman Istanbul", "characters": {"deli_marangoz": "carpenter"}, "objects": {"galleon_amat": "Ottoman galleon"}},
        f"{anlatim}\n{brief_md}",
    )
    assert not any(e["id_en"] == "smartphone_or_camera" for e in eksik)

    # 2) Model yine de smartphone_or_camera ve hikayede olmayan golden_crown uydurursa:
    #    ikisi de continuity.json'a yazilmaz, yeni_oneriler'e duser ve uyari uretilir!
    ham = {
        "characters": [{"id": "deli_marangoz", "tarif": "lean aging Ottoman carpenter in tattered dark wool cloak", "tr": "Deli Marangoz", "tur": "insan"}],
        "locations": [{"id": "galata_cityscape", "tarif": "17th-century Ottoman Istanbul stone streets near Galata Tower", "tr": "Galata"}],
        "objects": [
            {"id": "galleon_amat", "tarif": "colossal pitch-black 58-gun three-masted 17th-century Ottoman war galleon AMAT", "tr": "AMAT kalyonu", "tur": "tasit"},
            {"id": "smartphone_or_camera", "tarif": "Hand-held modern digital camera, used for capturing the scene.", "tr": "telefon / kamera", "tur": "arac_gerec"},
            {"id": "golden_crown", "tarif": "Ornate golden royal crown with rubies and velvet cushion.", "tr": "altin tac", "tur": "donem_esya"},
        ],
        "time_of_day": [{"id": "silver_full_moonlight", "tarif": "silver full moonlight breaking through cold clouds", "tr": "dolunay"}],
        "capture_lock": "35mm cinematic lens",
        "grade_lock": "neutral natural contrast",
        "kacinilacaklar": "",
        "kacinilacaklar_en": "",
        "donem": "1670 Ottoman Istanbul, period-accurate costumes and objects, no modern elements",
        "gorsel_kurallar": {"bakis_yonu": "natural gaze", "anatomi": "natural posture", "fizik": "grounded ships"},
        "kurallar_tr": {k: "x" for k in su.KURALLAR_TR_ALANLARI},
        "plan_baglari": [{"shot": "sc01_sh01", "location": "galata_cityscape", "time": "silver_full_moonlight", "characters": ["deli_marangoz"]}],
    }

    film = _ornek_film(tmp_path, cont={"characters": {}, "locations": {}, "objects": {}, "time_of_day": {}}, shots=shots)
    (film / "00_brief" / "brief.md").write_text(brief_md, encoding="utf-8")
    (film / "00_brief" / "anlatim.md").write_text(anlatim, encoding="utf-8")

    hikaye.k_sureklilik(
        argparse.Namespace(film=str(film), yaz=True, kaynak="otomatik", json=True),
        gonder=lambda _g: {"choices": [{"message": {"content": json.dumps(ham, ensure_ascii=False)}}]},
    )
    out = json.loads(capsys.readouterr().out)

    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    assert "galleon_amat" in cont["objects"]
    assert "smartphone_or_camera" not in cont["objects"]
    assert "golden_crown" not in cont["objects"]

    oneri_adlari = {y["ad"] for y in out["yeni_oneriler"]}
    assert {"smartphone_or_camera", "golden_crown"} <= oneri_adlari
    assert any("smartphone_or_camera" in u for u in out["uyarilar"])
    assert any("golden_crown" in u for u in out["uyarilar"])

    # senaryo.json yeni_oneriler icine de kaydedildi
    sen = json.loads((film / "02_senaryo" / "senaryo.json").read_text(encoding="utf-8"))
    sen_adlari = {y["ad"] for y in sen.get("yeni_oneriler") or []}
    assert {"smartphone_or_camera", "golden_crown"} <= sen_adlari


def test_ozel_ad_duzelt_albanian_cobblestones_cokmez():
    import _yorumcu
    sonuc = _yorumcu.ozel_ad_duzelt("Walking on wet Albanian cobblestones at dusk", soz="Islak Arnavut kaldiriminda yuruyus")[0]
    assert "albanian" not in sonuc.lower()
    assert "cobblestone street" in sonuc


def test_ozel_ad_duzelt_the_hatter_tek_ozel_ad():
    import _yorumcu
    sonuc = _yorumcu.ozel_ad_duzelt("The Hatter holds a saw", soz="Deli Marangoz testere tutar")[0]
    assert "hatter" not in sonuc.lower()
    assert "The Deli Marangoz" not in sonuc
