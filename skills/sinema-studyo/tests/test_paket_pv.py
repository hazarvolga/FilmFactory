"""PAKET PV (Backend + Skill): Pilot butunlugu (PV-1..PV-3), gorsel/donem dogrulugu (PV-4..PV-5)
ve adim uretilemedi neden ozeti (PV-6) testleri.

Tum testler yalniz inline / tmp_path fixture kullanir; Filmler/ klasorunu okumaz/yazmaz.
"""
from __future__ import annotations

import argparse
import base64
import csv
import json
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _karakter_yapilandir as ky  # noqa: E402
import _kart_oner as ko  # noqa: E402
import _kart_profil as kp  # noqa: E402
import _plan_bagla as pb  # noqa: E402
import _sureklilik as su  # noqa: E402
import _tarif_denetim as td  # noqa: E402
import gorsel  # noqa: E402
import oto  # noqa: E402
import pilot  # noqa: E402

_TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aRX0AAAAASUVORK5CYII="
)


def _yaz_json(yol: Path, veri: object) -> Path:
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps(veri, ensure_ascii=False, indent=2), encoding="utf-8")
    return yol


def _yaz_png(yol: Path) -> Path:
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_bytes(_TINY_PNG)
    return yol


def _baz_film(tmp_path: Path, ad: str = "pv_film") -> Path:
    film = tmp_path / ad
    (film / "00_brief").mkdir(parents=True, exist_ok=True)
    (film / "00_brief" / "brief.md").write_text(
        "- **Amac:** 1670 Osmanli Istanbul kisa film\n"
        "- **Sure:** 60 sn\n"
        "- **Platform:** YouTube\n"
        "- **Gosterim bolgesi:** TR\n"
        "- **GPU butcesi:** 20 dk\n",
        encoding="utf-8",
    )
    (film / "00_brief" / "anlatim.md").write_text(
        "1670 yilinda Galata sokaklarinda Deli Marangoz gece dolunay altinda yurur.\n",
        encoding="utf-8",
    )
    _yaz_json(film / "onaylar.json", {"hat_surumu": "2.6", "onaylar": {}, "atlamalar": []})
    return film


# =============================================================================
# PV-1: Sureklilik sonrasi otomatik plan baglama, bayat keyframe ve yonetmen kilidi
# =============================================================================


def test_pv1_baglanti_sureklilik_sonrasi_otomatik_plan_baglar_yonetmen_onayi_yazmaz(tmp_path):
    """_baglanti_yurut icinde sureklilik calistiktan hemen sonra planlari_bagla otomatik calisir;
    onaylar.json'a yonetmen onayi ASLA yazilmaz."""
    film = _baz_film(tmp_path, "pv1_baglanti")
    _yaz_json(film / "continuity.json", {"characters": {}, "locations": {}, "time_of_day": {}, "objects": {}})
    _yaz_json(
        film / "03_previz" / "shotlist.json",
        {
            "shots": [
                {
                    "id": "sc01_sh01",
                    "engine": "h3",
                    "purpose": "Galata gece acilisi",
                    "notes_tr": "Deli Marangoz Galata tas sokaklarinda dolunay altinda yurur.",
                    "characters": [],
                    "location": "",
                    "time": "",
                    "props": [],
                }
            ]
        },
    )

    baglanti_cagri = {"n": 0}

    def fake_runner(komut, args):
        if komut == "hikaye" and args[0] == "baglanti":
            baglanti_cagri["n"] += 1
            if baglanti_cagri["n"] == 1:
                return 0, json.dumps({"temiz": False, "yeni_oneriler": [{"ad": "Deli Marangoz"}]}), ""
            return 0, json.dumps({"temiz": True, "yeni_oneriler": []}), ""
        if komut == "hikaye" and args[0] == "sureklilik":
            _yaz_json(
                film / "continuity.json",
                {
                    "characters": {
                        "deli_marangoz": {"description": "Aging Ottoman carpenter", "tr": "Deli Marangoz", "kaynak": "otomatik"}
                    },
                    "locations": {
                        "galata_sokak": {"description": "Galata stone street", "tr": "Galata tas sokagi", "kaynak": "otomatik"}
                    },
                    "time_of_day": {
                        "dolunay_gece": {"description": "Full moonlight night", "tr": "Dolunay gecesi", "kaynak": "otomatik"}
                    },
                    "objects": {},
                },
            )
            return 0, json.dumps({"eklenen": ["deli_marangoz"], "oneri": {}}), ""
        if komut == "hikaye" and args[0] == "lining":
            return 0, "ok", ""
        return 0, "", ""

    calistirilan = []
    uyarilar = []
    hata = oto._baglanti_yurut(film, fake_runner, calistirilan, uyarilar)
    assert hata is None

    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    shot = sl["shots"][0]
    assert "deli_marangoz" in shot["characters"]
    assert shot["location"] == "galata_sokak"
    assert shot["time"] == "dolunay_gece"
    assert shot.get("bag_kaynak") == "otomatik"

    onaylar = json.loads((film / "onaylar.json").read_text(encoding="utf-8"))
    assert onaylar["onaylar"] == {}


def test_pv1_baglama_degisince_mevcut_keyframe_bayat_isaretlenir_ve_yenilenir(tmp_path):
    """Mevcut otomatik keyframe'i olan bir planin baglari veya girdi imzasi degisince
    keyframe 'bayat' isaretlenir ve _keyframes_yurut bayat plani yeniden uretir."""
    film = _baz_film(tmp_path, "pv1_bayat")
    eski_kf = _yaz_png(film / "03_previz" / "keyframes" / "sc01_sh01__ref__s100.png")
    cont = {
        "donem": "1670 Ottoman Istanbul",
        "characters": {
            "deli_marangoz": {"description": "Aging Ottoman carpenter in tattered dark wool cloak.", "tr": "Deli Marangoz", "tur": "insan"}
        },
        "locations": {
            "galata_sokak": {"description": "Wet cobblestone street in Galata.", "tr": "Galata tas sokagi"}
        },
        "time_of_day": {
            "dolunay_gece": {"description": "Cold silver moonlight at night.", "tr": "Dolunay gecesi"}
        },
        "objects": {},
    }
    _yaz_json(film / "continuity.json", cont)
    _yaz_json(
        film / "03_previz" / "shotlist.json",
        {
            "shots": [
                {
                    "id": "sc01_sh01",
                    "engine": "h3",
                    "purpose": "Galata acilis",
                    "notes_tr": "Deli Marangoz Galata sokaklarinda dolunay altinda yurur.",
                    "action": "Carpenter walks down the wet street",
                    "start_state": "Wide shot of wet stone street",
                    "characters": [],
                    "location": "",
                    "time": "",
                    "props": [],
                    "keyframe": eski_kf.relative_to(film).as_posix(),
                    "keyframe_kaynak": "otomatik",
                }
            ]
        },
    )

    sonuc = pb.planlari_bagla(film, yaz=True, kaynak="otomatik")
    assert "sc01_sh01" in sonuc["guncellenen"]
    assert "sc01_sh01" in sonuc["bayatlanan"]

    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    shot = sl["shots"][0]
    assert shot["keyframe_bayat"] is True
    assert shot["keyframe_durum"] == "bayat"

    # durum_hesapla keyframes adimini bekliyor gostermeli
    durum = oto.durum_hesapla(film)
    kf_adim = next(a for a in durum["adimlar"] if a["id"] == "keyframes")
    assert kf_adim["durum"] == "bekliyor"
    assert "sc01_sh01" in durum["bayat_keyframe_planlari"]

    # _keyframes_yurut bayat plani yeniden uretip taze isaretlemeli
    yeni_kf = _yaz_png(film / "03_previz" / "keyframes" / "sc01_sh01__ref__s200.png")
    cagrilar = []

    def fake_runner(komut, args):
        cagrilar.append((komut, args))
        if komut == "gorsel" and args[0] == "kare":
            return 0, f"keyframe adayi: {yeni_kf}\n", ""
        if komut == "gorsel" and args[0] == "denetle":
            return 0, json.dumps({"kisi": 1, "belirsiz": 0}), ""
        return 0, "{}", ""

    calistirilan = []
    uyarilar = []
    oto._keyframes_yurut(film, fake_runner, calistirilan, uyarilar)

    assert any(k == "gorsel" and a[0] == "kare" for k, a in cagrilar)
    sl2 = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    shot2 = sl2["shots"][0]
    assert shot2["keyframe"] == yeni_kf.relative_to(film).as_posix()
    assert shot2.get("keyframe_durum") == "taze"
    assert not shot2.get("keyframe_bayat")
    assert shot2.get("keyframe_girdi_imzasi") == pb.keyframe_girdi_imzasi(shot2, cont)

    # Simdi continuity.json donem veya kimlik tarifi degissin -> imza uyusmaz -> yeniden bayat!
    cont["donem"] = "1670 Ottoman Istanbul, winter fog"
    _yaz_json(film / "continuity.json", cont)
    durum2 = oto.durum_hesapla(film)
    kf_adim2 = next(a for a in durum2["adimlar"] if a["id"] == "keyframes")
    assert kf_adim2["durum"] == "bekliyor"
    assert "sc01_sh01" in durum2["bayat_keyframe_planlari"]


def test_pv1_yonetmen_korumali_bayat_keyframe_asla_ezilmez(tmp_path):
    """keyframe_kaynak=='yonetmen', kilitli veya onaylar.json yonetmen onayli kareler
    bayat olsa bile _keyframes_yurut tarafindan ASLA ezilmez, yalniz acik uyari yazilir."""
    film = _baz_film(tmp_path, "pv1_koruma")
    kf1 = _yaz_png(film / "03_previz" / "keyframes" / "sc01_sh01__ref__s10.png")
    kf2 = _yaz_png(film / "03_previz" / "keyframes" / "sc01_sh02__ref__s11.png")
    kf3 = _yaz_png(film / "03_previz" / "keyframes" / "sc01_sh03__ref__s12.png")
    cont = {
        "donem": "1670 Ottoman Istanbul",
        "characters": {
            "deli_marangoz": {"description": "Aging Ottoman carpenter", "tr": "Deli Marangoz", "tur": "insan"}
        },
        "locations": {},
        "time_of_day": {},
        "objects": {},
    }
    _yaz_json(film / "continuity.json", cont)
    _yaz_json(
        film / "onaylar.json",
        {
            "hat_surumu": "2.6",
            "onaylar": {
                "keyframe": {
                    "sc01_sh03": {"kaynak": "yonetmen", "bakis": "ok", "anatomi": "ok", "fizik": "ok"}
                }
            },
            "atlamalar": [],
        },
    )
    _yaz_json(
        film / "03_previz" / "shotlist.json",
        {
            "shots": [
                {
                    "id": "sc01_sh01",
                    "engine": "h3",
                    "characters": ["deli_marangoz"],
                    "action": "Updated action text",
                    "keyframe": kf1.relative_to(film).as_posix(),
                    "keyframe_kaynak": "yonetmen",
                    "keyframe_girdi_imzasi": "eski_imza_0001",
                },
                {
                    "id": "sc01_sh02",
                    "engine": "h3",
                    "characters": ["deli_marangoz"],
                    "action": "Updated action text",
                    "keyframe": kf2.relative_to(film).as_posix(),
                    "keyframe_kaynak": "otomatik",
                    "keyframe_kilitli": True,
                    "keyframe_girdi_imzasi": "eski_imza_0002",
                },
                {
                    "id": "sc01_sh03",
                    "engine": "h3",
                    "characters": ["deli_marangoz"],
                    "action": "Updated action text",
                    "keyframe": kf3.relative_to(film).as_posix(),
                    "keyframe_kaynak": "otomatik",
                    "keyframe_girdi_imzasi": "eski_imza_0003",
                },
            ]
        },
    )

    kare_cagrilari = []

    def fake_runner(komut, args):
        if komut == "gorsel" and args[0] == "kare":
            kare_cagrilari.append(args)
        return 0, "{}", ""

    uyarilar = []
    oto._keyframes_yurut(film, fake_runner, [], uyarilar)

    assert kare_cagrilari == [], "Yonetmen korumali kareler asla yeniden uretilmemeli"
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    assert sl["shots"][0]["keyframe"] == kf1.relative_to(film).as_posix()
    assert sl["shots"][1]["keyframe"] == kf2.relative_to(film).as_posix()
    assert sl["shots"][2]["keyframe"] == kf3.relative_to(film).as_posix()
    for sid in ("sc01_sh01", "sc01_sh02", "sc01_sh03"):
        assert any(sid in u and "ezilmedi" in u.lower() for u in uyarilar), f"{sid} icin koruma uyarisi yok: {uyarilar}"

    # Yonetmen korumali bayat kare pilotu sonsuz donguye sokmamali (keyframes_tamam True)
    durum = oto.durum_hesapla(film)
    kf_adim = next(a for a in durum["adimlar"] if a["id"] == "keyframes")
    assert kf_adim["durum"] == "tamam"
    assert set(durum["bayat_keyframe_planlari"]) == {"sc01_sh01", "sc01_sh02", "sc01_sh03"}


def test_pv1_gorsel_kare_yan_jsona_girdi_imzasi_yazar(tmp_path, monkeypatch):
    """gorsel.k_kare urettigi keyframe'in yan .json dosyasina girdi_imzasi yazar."""
    film = _baz_film(tmp_path, "pv1_gorsel_imza")
    ref_k = _yaz_png(film / "01_mimari" / "karakter" / "deli__s42.png")
    cont = {
        "donem": "1670 Ottoman Istanbul",
        "characters": {
            "deli_marangoz": {
                "description": "Aging Ottoman carpenter in tattered dark wool cloak.",
                "ref": ref_k.relative_to(film).as_posix(),
                "tur": "insan",
            }
        },
        "locations": {},
        "time_of_day": {},
        "objects": {},
    }
    shot = {
        "id": "sc01_sh01",
        "engine": "h3",
        "characters": ["deli_marangoz"],
        "action": "Carpenter walks in alley",
        "start_state": "Medium shot of Ottoman carpenter",
    }
    _yaz_json(film / "continuity.json", cont)
    _yaz_json(film / "03_previz" / "shotlist.json", {"shots": [shot]})

    def fake_motor(islem, prompt, cikti, w=1344, h=768, seed=42, gorseller=(), dry=False, negatif=""):
        _yaz_png(Path(cikti))
        _yaz_json(Path(str(cikti) + ".json"), {"islem": islem, "prompt": prompt, "girdiler": [str(g) for g in gorseller]})
        return cikti

    monkeypatch.setattr(gorsel, "calistir_motor", fake_motor)
    args = argparse.Namespace(
        film=str(film),
        shot="sc01_sh01",
        aday=1,
        mod="ref",
        hangi="baslangic",
        seed=42,
        dry_run=False,
    )
    gorsel.k_kare(args)

    yan_files = list((film / "03_previz" / "keyframes").glob("sc01_sh01__*.png.json"))
    assert len(yan_files) == 1
    yan = json.loads(yan_files[0].read_text(encoding="utf-8"))
    assert yan.get("girdi_imzasi") == pb.keyframe_girdi_imzasi(shot, cont)


# =============================================================================
# PV-2: Pilot H3 kapilari, take olmadan kurgu/miks yasagi ve bayat Blender bayragi
# =============================================================================


def _pv2_film(tmp_path: Path, ad: str, *, h3_ok: bool = True, territory: str = "TR", motorlar=("h3",)) -> Path:
    film = _baz_film(tmp_path, ad)
    _yaz_json(film / "continuity.json", {"characters": {}, "locations": {}, "time_of_day": {}, "objects": {}})
    _yaz_json(film / "06_ses" / "cue_sheet.json", {"cues": []})
    _yaz_json(
        film / "03_previz" / "shotlist.json",
        {
            "h3_lisans_kabul": h3_ok,
            "territory": territory,
            "shots": [
                {"id": f"sc01_sh{i + 1:02d}", "engine": m, "duration_s": 4.0, "purpose": f"Plan {i + 1}"}
                for i, m in enumerate(motorlar)
            ],
        },
    )
    return film


def test_pv2_h3_take_yoksa_kurgu_ve_miks_asla_calismaz(tmp_path):
    """cekim 0 take veya yalniz RED/YEDEK take uretirse kurgu/miks'e ASLA gecilmez;
    pilot 'H3 cekimi bekliyor: take yok' nedeni ile acik kapida durur."""
    film = _pv2_film(tmp_path, "pv2_take_yok", h3_ok=True, territory="TR", motorlar=("h3",))
    calls = []

    def fake_runner(komut, args):
        calls.append((komut, list(args)))
        if komut == "cekim":
            # Take-log'a yalniz RED satir yazilsin (usable SECILDI take yok)
            (film / "04_cekim").mkdir(exist_ok=True)
            (film / "04_cekim" / "take-log.csv").write_text(
                "shot,katman,kapi,gurultu,take,karar,not\n"
                "sc01_sh01,kilit,RED,4.2,sc01_sh01__kilit__s42,YEDEK,\n",
                encoding="utf-8",
            )
        return 0, "ok", ""

    rc, rapor = oto.baslat(film, durak=2, calistir=fake_runner, mlx_bosalt_fn=lambda: None)
    komutlar = [k for k, _ in calls]
    assert rc == 0
    assert "cekim" in komutlar
    assert "kurgu" not in komutlar, "Take olmadan kurgu asla calismamali"
    assert "bitir" not in komutlar, "Take olmadan miks/bitir asla calismamali"
    assert "H3 çekimi bekliyor:" in (rapor.get("bekleme_nedeni") or rapor.get("ozet") or "")
    assert "take yok" in (rapor.get("bekleme_nedeni") or rapor.get("ozet") or "").lower()
    assert "--kapi-atla" not in " ".join(" ".join(a) for _, a in calls)


def test_pv2_h3_yasak_bolgede_cekim_ve_kurgu_baslamaz(tmp_path):
    """Yasakli bolgede (US) H3 cekimi ve kurgu/miks ASLA baslamaz, acik kapida durur."""
    film = _pv2_film(tmp_path, "pv2_yasak_bolge", h3_ok=True, territory="US", motorlar=("h3",))
    calls = []

    def fake_runner(komut, args):
        calls.append((komut, list(args)))
        return 0, "ok", ""

    rc, rapor = oto.baslat(film, durak=2, calistir=fake_runner, mlx_bosalt_fn=lambda: None)
    komutlar = [k for k, _ in calls]
    assert rc == 0
    assert "cekim" not in komutlar
    assert "kurgu" not in komutlar
    nedeni = rapor.get("bekleme_nedeni") or rapor.get("ozet") or ""
    assert "H3 çekimi bekliyor:" in nedeni and "US" in nedeni


def test_pv2_h3_bellek_engeli_varken_cekim_ve_kurgu_baslamaz(tmp_path, monkeypatch):
    """Bos RAM H3 esiginin altindaysa H3 cekimi ve kurgu/miks baslamaz, acik kapida durur."""
    film = _pv2_film(tmp_path, "pv2_ram_engel", h3_ok=True, territory="TR", motorlar=("h3",))
    monkeypatch.setattr(oto._kapi, "bos_ram_gb", lambda: 10.0)
    calls = []

    def fake_runner(komut, args):
        calls.append((komut, list(args)))
        return 0, "ok", ""

    rc, rapor = oto.baslat(film, durak=2, calistir=fake_runner, mlx_bosalt_fn=lambda: None)
    komutlar = [k for k, _ in calls]
    assert rc == 0
    assert "cekim" not in komutlar
    assert "kurgu" not in komutlar
    nedeni = rapor.get("bekleme_nedeni") or rapor.get("ozet") or ""
    assert "H3 çekimi bekliyor:" in nedeni and "bellek" in nedeni.lower()


def test_pv2_h3_lisans_kabul_kapaliysa_bekleme_nedeni_acik_ve_otomatik_gecmez(tmp_path):
    """yalniz_h3_disi=True iken lisans kapaliysa kod cekilir, H3/kurgu/miks CALISMAZ ve
    bekleme nedeni 'H3 cekimi bekliyor:' + 'h3_lisans_kabul' icerir; lisans False kalir."""
    film = _pv2_film(tmp_path, "pv2_lisans_kapali", h3_ok=False, territory="TR", motorlar=("kod", "h3"))
    calls = []

    def fake_runner(komut, args):
        calls.append((komut, list(args)))
        if komut == "kod":
            (film / "04_cekim").mkdir(exist_ok=True)
            (film / "04_cekim" / "take-log.csv").write_text(
                "shot,katman,kapi,gurultu,take,karar,not\n"
                "sc01_sh01,kod,GECTI,0.0,sc01_sh01__kod__s1,,\n",
                encoding="utf-8",
            )
        return 0, "ok", ""

    rc, rapor = oto.baslat(film, durak=2, calistir=fake_runner, mlx_bosalt_fn=lambda: None, yalniz_h3_disi=True)
    komutlar = [k for k, _ in calls]
    assert rc == 0
    assert "kod" in komutlar
    assert "cekim" not in komutlar and "kurgu" not in komutlar
    assert rapor["durum"] == oto.LISANS_BEKLIYOR
    nedeni = rapor.get("bekleme_nedeni") or ""
    assert "H3 çekimi bekliyor:" in nedeni
    assert "H3 lisansı kabul edilmedi" in nedeni
    assert "h3_lisans_kabul" in nedeni
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    assert sl["h3_lisans_kabul"] is False


def test_pv2_bayat_blender_cekim_bekliyor_bayragi_motor_h3e_donunce_temizlenir(tmp_path):
    """oto.json'da bayat blender_cekim_bekliyor=True kalmisken filmde bekleyen Blender plani
    kalmadiginda (motor H3'e dondugunde) bayrak, duraklatma ve bayat uyari otomatik temizlenir."""
    film = _pv2_film(tmp_path, "pv2_blender_bayat", h3_ok=True, territory="TR", motorlar=("h3",))
    _yaz_json(
        film / "oto.json",
        {
            "durum": "duraklatildi",
            "aktif_durak": 2,
            "blender_cekim_bekliyor": True,
            "uyarilar": [
                "Blender cekimi onay bekliyor: 1 plan, tahmini ~2.0 dk (EEVEE, 1280x720). Agir is...",
                "Baska bir kalici uyari",
            ],
        },
    )

    rapor = oto.durum_hesapla(film)
    assert rapor["durum"] != "duraklatildi"
    assert not any("Blender cekimi onay bekliyor" in u for u in rapor["uyarilar"])
    assert "Baska bir kalici uyari" in rapor["uyarilar"]

    oto_disk = json.loads((film / "oto.json").read_text(encoding="utf-8"))
    assert "blender_cekim_bekliyor" not in oto_disk
    assert oto_disk["durum"] == "hazir"


# =============================================================================
# PV-3: Eksik kimlik onerisi (yeni_oneriler) + bagsiz planda kisi-sayisi denetimi
# =============================================================================


def test_pv3_eksik_kimlikler_yeni_onerilere_eklenir_continuityye_otomatik_yazilmaz(tmp_path):
    """Mico, kara fareler, hayalet kalyon ve tekinsiz gozlu figur plan/senaryoda gecip
    continuity.json'da yoksa yeni_oneriler'e eklenir; continuity.json'a OTOMATIK YAZILMAZ!"""
    film = _baz_film(tmp_path, "pv3_eksik")
    cont = {
        "donem": "1670 Ottoman Istanbul",
        "characters": {
            "suleyman_reis": {"description": "Young Ottoman sailor", "tr": "Suleyman Reis", "tur": "insan"},
        },
        "locations": {
            "galleon_deck": {"description": "Open deck of an Ottoman galleon", "tr": "Kalyon guvertesi"},
        },
        "time_of_day": {
            "deep_night": {"description": "Pitch black night", "tr": "Zifiri gece"},
        },
        "objects": {
            "galleon_amat": {"description": "Black 58-gun Ottoman war galleon", "tr": "Amat kalyonu", "tur": "tasit"},
        },
    }
    _yaz_json(film / "continuity.json", cont)
    _yaz_json(film / "02_senaryo" / "senaryo.json", {"sahneler": [], "yeni_oneriler": []})
    _yaz_json(
        film / "03_previz" / "shotlist.json",
        {
            "shots": [
                {
                    "id": "sc02_sh05",
                    "engine": "h3",
                    "purpose": "Tekinsiz gozlu figur",
                    "notes_tr": "Karanlikta tekinsiz gozlu golgeli bir figur gemiye bakar.",
                    "characters": [],
                    "location": "",
                    "time": "",
                    "props": [],
                },
                {
                    "id": "sc03_sh01",
                    "engine": "h3",
                    "purpose": "Hayalet kalyon",
                    "notes_tr": "Sisin icinden urkutucu bir hayalet kalyon belirir.",
                    "characters": [],
                    "location": "",
                    "time": "",
                    "props": [],
                },
                {
                    "id": "sc03_sh02",
                    "engine": "h3",
                    "purpose": "Kara fareler",
                    "notes_tr": "Kara fareler halatlardan denize dogru kacar.",
                    "characters": [],
                    "location": "",
                    "time": "",
                    "props": [],
                },
                {
                    "id": "sc03_sh06",
                    "engine": "h3",
                    "purpose": "Mico pirinc borudan bagirir",
                    "notes_tr": "Genc mico pirinc haberlesme borusundan kaptana bagirir.",
                    "characters": [],
                    "location": "",
                    "time": "",
                    "props": [],
                },
            ]
        },
    )

    sonuc = pb.planlari_bagla(film, yaz=True, kaynak="otomatik")
    oneriler = sonuc.get("yeni_oneriler") or []
    oneri_adlar = " | ".join(f"{o.get('tur')}:{o.get('ad')}" for o in oneriler).lower()

    assert "miço" in oneri_adlar or "mico" in oneri_adlar, oneriler
    assert "fare" in oneri_adlar, oneriler
    assert "hayalet kalyon" in oneri_adlar, oneriler
    assert "figür" in oneri_adlar or "figur" in oneri_adlar, oneriler
    assert any(o.get("tur") == "nesne" and "hayalet" in str(o.get("ad", "")).lower() for o in oneriler)

    # continuity.json ASLA otomatik buyumemeli!
    cont_son = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    assert cont_son == cont

    # senaryo.json yeni_oneriler listesine kaydedilmeli
    sen_son = json.loads((film / "02_senaryo" / "senaryo.json").read_text(encoding="utf-8"))
    assert len(sen_son.get("yeni_oneriler") or []) >= 4


def test_pv3_bagsiz_planda_sahte_kisi_sayisi_hatasi_yerine_kimlik_eksik_uyarisi(tmp_path, monkeypatch, capsys):
    """characters=[] olan bagsiz planda ne oto._kapili_kare ne de gorsel.k_denetle
    sahte '1 kisi var, beklenen 0' alarmi verir; acikca 'kimlik eksik' uyarisi verir."""
    film = _baz_film(tmp_path, "pv3_kisi_uyari")
    _yaz_json(
        film / "continuity.json",
        {
            "donem": "1670 Ottoman Istanbul",
            "characters": {"suleyman_reis": {"description": "Ottoman sailor", "tur": "insan"}},
            "locations": {},
            "time_of_day": {},
            "objects": {},
        },
    )
    shot = {
        "id": "sc03_sh06",
        "engine": "h3",
        "purpose": "Mico bagirir",
        "notes_tr": "Mico pirinc borudan bagirir.",
        "characters": [],
        "location": "",
        "time": "",
        "props": [],
    }
    _yaz_json(film / "03_previz" / "shotlist.json", {"shots": [shot]})

    # 1. oto._flux_kare yolu: denetle 1 kisi gorse bile sahte alarm vermemeli, 2. seed denememeli
    kare_cagrisi = []
    denetle_cagrisi = []

    def fake_runner(komut, args):
        if komut == "gorsel" and args[0] == "kare":
            seed = args[args.index("--seed") + 1]
            p = _yaz_png(film / "03_previz" / "keyframes" / f"sc03_sh06__ref__s{seed}.png")
            kare_cagrisi.append(seed)
            return 0, f"keyframe adayi: {p}\n", ""
        if komut == "gorsel" and args[0] == "denetle":
            denetle_cagrisi.append(args)
            return 0, json.dumps({"kisi": 1, "belirsiz": 0}), ""
        return 0, "{}", ""

    uyarilar = []
    ok = oto._flux_kare(film, shot, fake_runner, [], uyarilar)
    assert ok is True
    assert len(kare_cagrisi) == 1, "Bagsiz planda sahte kisi uyusmazligi yuzunden 2. seed denenmemeli"
    assert any("kimlik eksik" in u.lower() for u in uyarilar), uyarilar
    assert not any("beklenen 0" in u.lower() for u in uyarilar), uyarilar

    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    sh_son = sl["shots"][0]
    assert (sh_son.get("keyframe_kisi") or {}).get("durum") != "uyusmuyor"

    # 2. gorsel.k_denetle(--film, --shot) yolu: VLM cagirmadan kimlik_eksik uyarisi donmeli
    png = _yaz_png(film / "03_previz" / "keyframes" / "sc03_sh06__ref__s42.png")
    ns = argparse.Namespace(
        goruntu=str(png),
        kisi=0,
        film=str(film),
        shot="sc03_sh06",
        kart=None,
        karakter_tur=False,
        json=True,
    )
    gorsel.k_denetle(ns)
    out = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert out["gecti"] is True
    assert out["durum"] == "kimlik_eksik"
    assert "kimlik eksik" in (out.get("uyari") or "").lower()


# =============================================================================
# PV-4: Donem + kultur baglami cikarimi, Tarif Motoru v2 akisi ve anakronizm suzgeci
# =============================================================================


def test_pv4_donem_cikar_ve_bos_continuity_donemini_doldurur_doluyu_ezmez(tmp_path):
    """brief.md / anlatim.md icinden '1670 Ottoman Istanbul' donem + kultur cikarilir;
    continuity.json'da donem bossa doldurulur, doluysa asla ezilmez; cagdas hikayede bos doner."""
    d1 = su.donem_cikar(
        "- Amac: 1670 yilinda Osmanli Istanbul Galata sokaklarinda gecen kisa film",
        "Kasimpasa tersanesinde 17. yuzyil kalyonu insa edilir.",
    )
    assert "1670" in d1 and "Ottoman" in d1 and "Istanbul" in d1
    assert "period-accurate costumes" in d1

    d2 = su.donem_cikar(
        "- Amac: 17. yuzyil Osmanli denizcileri hakkinda fragman",
        "Karanlik denizde kalyon ilerler.",
    )
    assert "17th-century" in d2 and "Ottoman" in d2

    # Cagdas / donemsiz film (2026 veya 1920x1080 cozunurlugu donem sanilmamali!)
    d_mod = su.donem_cikar(
        "- Amac: 2026 yilinda modern ofis tanitimi (1920x1080, 24fps)",
        "Galata'da bir kafede laptop ile calisan yazilimci.",
    )
    assert d_mod == ""

    film = _baz_film(tmp_path, "pv4_donem")
    _yaz_json(film / "continuity.json", {"donem": "", "characters": {}, "locations": {}, "time_of_day": {}, "objects": {}})
    cikarilan = su.donem_doldur(film, yaz=True)
    assert "1670" in cikarilan and "Ottoman" in cikarilan and "Istanbul" in cikarilan
    cont_son = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    assert cont_son["donem"] == cikarilan

    # Dolu yonetmen donemi asla ezilmemeli
    cont_son["donem"] = "1890 Victorian London, fog and gaslight"
    _yaz_json(film / "continuity.json", cont_son)
    korunan = su.donem_doldur(film, yaz=True)
    assert korunan == "1890 Victorian London, fog and gaslight"
    assert json.loads((film / "continuity.json").read_text(encoding="utf-8"))["donem"] == "1890 Victorian London, fog and gaslight"


def test_pv4_donem_karakter_yapilandirma_ve_keyframe_istemine_girer(tmp_path, monkeypatch):
    """continuity.json'da donem bos kalsa bile brief/anlatimdan cikan donem + kultur
    hem Tarif Motoru v2 (_karakter_yapilandir) istemine hem de gorsel.k_kare istemine girer."""
    film = _baz_film(tmp_path, "pv4_akis")
    _yaz_json(
        film / "continuity.json",
        {
            "donem": "",
            "characters": {
                "deli_marangoz": {"description": "Aging carpenter in tattered dark wool cloak.", "tr": "Deli Marangoz", "tur": "insan"}
            },
            "locations": {},
            "time_of_day": {},
            "objects": {},
        },
    )
    _yaz_json(
        film / "03_previz" / "shotlist.json",
        {
            "shots": [
                {
                    "id": "sc01_sh01",
                    "engine": "h3",
                    "characters": ["deli_marangoz"],
                    "start_state": "Medium shot of aging carpenter walking in stone alley",
                }
            ]
        },
    )

    # 1. _karakter_yapilandir.proje_baglami + kullanici mesaji (Tarif Motoru v2 yolu)
    baglam = ky.proje_baglami(film, "deli_marangoz")
    assert "1670" in baglam["donem"] and "Ottoman" in baglam["donem"]
    msg = ky.yapilandir_kullanici_mesaji("Deli Marangoz yirtik koyu aba giyer", "deli_marangoz", baglam)
    assert "FILM ERA" in msg and "1670" in msg and "Ottoman" in msg

    # 2. gorsel.k_kare isteminde donem + kostum baglami
    prompts = []
    monkeypatch.setattr(gorsel, "calistir_motor", lambda islem, prompt, *a, **kw: prompts.append(prompt))
    gorsel.k_kare(
        argparse.Namespace(
            film=str(film),
            shot="sc01_sh01",
            aday=1,
            seed=42,
            mod="foto",
            dry_run=True,
            hangi="baslangic",
        )
    )
    assert prompts and "1670" in prompts[0] and "Ottoman" in prompts[0]


@pytest.mark.parametrize(
    "anakronizm",
    [
        "long dark wool overcoat with wide lapels",
        "weathered khaki trench coat with belt",
        "tailored dark business coat over white shirt",
        "heavy modern coat with buttons",
        "charcoal tailored suit jacket and vest",
        "navy wool blazer with brass buttons",
        "worn brown leather cowboy hat",
        "dark grey felt fedora tilted low",
        "dusty wide-brimmed western hat",
        "carrying a vintage camera on strap",
        "holding a compact digital camera",
        "checking a dark smartphone in palm",
    ],
)
def test_pv4_tarif_denetim_osmanli_tarihsel_anakronizmleri_reddeder(anakronizm):
    """Tarihsel / Osmanli donemde modern palto, kovboy sapkasi, fedora, blazer, kamera vb.
    anakronizmler _tarif_denetim.denetle tarafindan reddedilir; altin modern ornek bozulmaz."""
    baz = {
        "title_tr": "Osmanli denizcisi",
        "tur": "insan",
        "yas": "man in his late forties",
        "yas_tr": "kirkli yaslarinin sonunda adam",
        "yapi": "tall broad-shouldered sturdy frame",
        "yapi_tr": "uzun boylu genis omuzlu yapili govde",
        "yuz": "angular weathered face, stern brow, deep forehead creases",
        "yuz_tr": "koseli yipranmis yuz, sert kaslar, derin alin cizgileri",
        "goz": "dark brown deep-set eyes, heavy brows",
        "goz_tr": "cukurda koyu kahverengi gozler, gur kaslar",
        "sac": "short dark graying hair, thick waxed mustache",
        "sac_tr": "kisa kirlasmis koyu sac, gur biyik",
        "ten": "sun-weathered olive skin, coarse cheek pores",
        "ten_tr": "gunesten yanmis bugday ten",
        "kiyafet": "heavy dark wool kaftan, crimson wool sash, linen tunic",
        "kiyafet_tr": "koyu yun kaftan, kizil kusak, keten gomlek",
        "ayakkabi": "scuffed dark brown curved-toe leather boots",
        "ayakkabi_tr": "koyu kahverengi deri cizmeler",
        "eller": "calloused sun-darkened hands, scarred knuckles",
        "eller_tr": "nasirli gunes yanigi eller",
        "tasinan": "none",
        "tasinan_tr": "yok",
        "palet": "charcoal wool, deep crimson, weathered brown leather",
        "palet_tr": "komur yunu, koyu kizil, kahverengi deri",
        "ayirt": "plain crimson felt fez with dark silk wrap",
        "ayirt_tr": "koyu ipek sarili kizil kece fes",
    }
    alan = "tasinan" if any(w in anakronizm for w in ("camera", "smartphone")) else ("ayirt" if any(w in anakronizm for w in ("hat", "fedora")) else "kiyafet")
    baz[alan] = anakronizm
    der = kp.derle_karakter(baz, baslik_gerekli=False, esnek=True)
    res = td.denetle(der, donem="1670 Ottoman Istanbul, period-accurate costumes")
    assert res["gecti"] is False, (anakronizm, res)
    assert any(s["kural"] == "donem_celiskisi" for s in res["sorunlar"]), (anakronizm, res)

    # Cagdas / donemsiz projede bu sozcukler donem_celiskisi uretmemeli
    res_cagdas = td.denetle(der, donem="")
    assert not any(s["kural"] == "donem_celiskisi" for s in res_cagdas["sorunlar"])


# =============================================================================
# PV-5: Mekan plakasi referansi, saf isik karti ve _film_kilitli_yedek sizinti engeli
# =============================================================================


def test_pv5_isik_karti_saf_isik_ve_kart_oner_mekan_sizintisini_reddeder(tmp_path, monkeypatch):
    """gorsel.k_isik (mekansiz) yalniz isik/renk/kontrast karti ister (bina/peyzaj/ay diski yasak);
    _kart_profil ve _kart_oner de time_of_day kartlarinda bina/kasaba/ay diski sizintisini engeller."""
    film = _baz_film(tmp_path, "pv5_isik")
    _yaz_json(
        film / "continuity.json",
        {
            "time_of_day": {
                "silver_moonlight": {"description": "Cold silver moonlight with blue-grey shadow contrast and sea haze"}
            }
        },
    )
    calls = []
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda _f: film)
    monkeypatch.setattr(
        gorsel,
        "calistir_motor",
        lambda islem, prompt, out, w, h, seed, gorseller, dry, negatif="": calls.append(
            {"islem": islem, "prompt": prompt, "negatif": negatif}
        ),
    )
    gorsel.k_isik(
        argparse.Namespace(
            film=str(film),
            ad="silver_moonlight",
            tarif=None,
            mekan=None,
            aday=1,
            seed=42,
            dry_run=False,
            negatif="",
        )
    )
    assert len(calls) == 1
    p_low = calls[0]["prompt"].lower()
    neg_low = calls[0]["negatif"].lower()
    assert "lighting and atmosphere reference plate" in p_low
    assert "no buildings" in p_low and "no landscape" in p_low and "no architecture" in p_low and "no moon disc" in p_low
    assert "light color and mood swatch only" in p_low
    assert "buildings" in neg_low and "moon disc" in neg_low

    # _kart_profil time_of_day kurali
    td_analiz = kp.PROFILLER["time_of_day"].analiz.lower()
    assert "landscape" in td_analiz or "moon disc" in td_analiz

    # _kart_oner: bina/kasaba/ay diski sizdiran time_of_day adayini reddetmeli, saf isigi kabul etmeli
    kirli_isik = {
        "title_tr": "Kasaba uzerinde dolunay",
        "kaynak": "bright full moon disc hanging over stone towers",
        "kaynak_tr": "tas kuleler uzerinde parlak ay diski",
        "yon": "high side light across town buildings",
        "yon_tr": "kasaba binalarina yuksek yan isik",
        "renk": "cold silver blue contrast",
        "renk_tr": "soguk gumus mavi kontrast",
        "gokyuzu": "cloudy night sky over village skyline",
        "gokyuzu_tr": "koy silueti uzerinde bulutlu gece",
        "golge": "deep crisp shadows",
        "golge_tr": "derin keskin golgeler",
        "atmosfer": "thin coastal mist",
        "atmosfer_tr": "ince kiyi sisi",
    }
    temiz_isik = {
        "title_tr": "Soguk gumus isik tonu",
        "kaynak": "diffuse cold silvery-blue top illumination",
        "kaynak_tr": "daginik soguk gumus-mavi ust aydinlatma",
        "yon": "high oblique angle with soft falloff",
        "yon_tr": "yumusak gecisli yuksek egik aci",
        "renk": "cool desaturated cyan-silver with deep charcoal contrast",
        "renk_tr": "soguk soluk camgobegi-gumus ve koyu komur kontrast",
        "gokyuzu": "overcast indigo ambient wash",
        "gokyuzu_tr": "kapali cini mavi ortam tonu",
        "golge": "soft deep indigo shadows",
        "golge_tr": "yumusak derin lacivert golgeler",
        "atmosfer": "fine translucent sea mist diffusing highlights",
        "atmosfer_tr": "pariltilari dagitan ince saydam deniz sisi",
    }
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    sonuc = ko.tasarimlar(film, cont, "time_of_day", "silver_moonlight", llm=lambda *a: [kirli_isik, temiz_isik], adet=3)
    assert len(sonuc) == 1
    assert sonuc[0]["title_tr"] == "Soguk gumus isik tonu"


def test_pv5_coklu_mekanda_isik_mekani_none_ve_yabanci_isik_mekana_sizmaz(tmp_path, monkeypatch):
    """Coklu mekanli filmde oto._isik_mekani None doner; baska bir mekandan (Galata) turetilmis
    eski isik plakasi varsa bile gorsel.k_kare onu tersaneye veya acik denize ASLA sizdirmaz,
    bagli mekanin kendi plakasini (shipyard_wharf.ref) girdilere alir."""
    film = _baz_film(tmp_path, "pv5_mekan_isik")
    galata_png = _yaz_png(film / "01_bible" / "referans" / "mekan" / "galata_cityscape__plaka__s42.png")
    wharf_png = _yaz_png(film / "01_bible" / "referans" / "mekan" / "shipyard_wharf__plaka__s42.png")
    isik_png = _yaz_png(film / "01_bible" / "referans" / "isik" / "deep_night__isik__s42.png")
    # Galata'dan edit ile uretilmis kirli isik yan JSON'i
    _yaz_json(
        Path(str(isik_png) + ".json"),
        {"islem": "edit", "girdiler": [str(galata_png)]},
    )
    cont = {
        "donem": "1670 Ottoman Istanbul",
        "characters": {},
        "locations": {
            "galata_cityscape": {"description": "17th-century Galata stone street", "ref": galata_png.relative_to(film).as_posix()},
            "shipyard_wharf": {"description": "17th-century Ottoman wooden shipyard wharf", "ref": wharf_png.relative_to(film).as_posix()},
        },
        "time_of_day": {
            "deep_night": {"description": "Cold pitch night", "ref": isik_png.relative_to(film).as_posix()},
        },
        "objects": {},
    }
    _yaz_json(film / "continuity.json", cont)
    _yaz_json(
        film / "03_previz" / "shotlist.json",
        {
            "shots": [
                {
                    "id": "sc01_sh03",
                    "engine": "h3",
                    "size": "Wide shot",
                    "location": "shipyard_wharf",
                    "time": "deep_night",
                    "characters": [],
                    "props": [],
                    "start_state": "Wide shot of wooden shipyard wharf at night",
                }
            ]
        },
    )

    # 1. Coklu mekanli filmde _isik_mekani None donmeli (Galata'yi isiga gommemeli)
    assert oto._isik_mekani(film, "deep_night") is None

    # 2. k_kare: shipyard_wharf__plaka__s42.png girdilere girmeli, Galata'dan turemis deep_night__isik girmemeli!
    calls = []
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda _f: film)
    monkeypatch.setattr(gorsel._referans, "tek_gorunum", lambda p: p)
    monkeypatch.setattr(
        gorsel,
        "calistir_motor",
        lambda islem, prompt, out, w, h, seed, gorseller, dry, negatif="": calls.append(
            {"islem": islem, "prompt": prompt, "gorseller": [Path(g).name for g in gorseller]}
        ),
    )
    gorsel.k_kare(
        argparse.Namespace(film=str(film), shot="sc01_sh03", aday=1, seed=42, mod="foto", dry_run=True, hangi="baslangic")
    )
    assert calls[0]["islem"] == "edit"
    assert "shipyard_wharf__plaka__s42.png" in calls[0]["gorseller"]
    assert "deep_night__isik__s42.png" not in calls[0]["gorseller"]


def test_pv5_bagsiz_acik_deniz_planina_alakasiz_kilitli_mekan_ve_nesne_sizmaz(tmp_path, monkeypatch):
    """Bagsiz bir acik deniz planinda ne coklu mekanli (tek kilitli) filmdeki Galata,
    ne tek kilitli ic mekan (captain_cabin), ne de kilitli nesneler (cannon/hourglass)
    _film_kilitli_yedek veya _varsayilan_niyet_karti uzerinden denize sizmaz."""
    film = _baz_film(tmp_path, "pv5_sizinti")
    cabin_png = _yaz_png(film / "01_bible" / "referans" / "mekan" / "captain_cabin__plaka__s42.png")
    cannon_png = _yaz_png(film / "01_bible" / "referans" / "nesne" / "bronze_cannon__gorunum__s42.png")
    cont = {
        "donem": "1670 Ottoman Istanbul",
        "characters": {"diyavol_pasa": {"description": "Ottoman captain in dark kaftan", "tur": "insan"}},
        "locations": {
            "captain_cabin": {"description": "Enclosed oak captain cabin interior with map table", "ref": cabin_png.relative_to(film).as_posix()},
        },
        "time_of_day": {},
        "objects": {
            "bronze_cannon": {"description": "17th-century cast bronze naval cannon", "ref": cannon_png.relative_to(film).as_posix()},
        },
    }
    shot = {
        "id": "sc03_sh04",
        "engine": "h3",
        "size": "Wide shot",
        "purpose": "Acik deniz firtinasi",
        "notes_tr": "Uçsuz bucaksız açık denizde karanlık dalgalar arasında sisli ufuk.",
        "start_state": "Wide shot of vast open sea waves in dark fog",
        "characters": [],
        "location": "",
        "time": "",
        "props": [],
    }
    _yaz_json(film / "continuity.json", cont)
    _yaz_json(film / "03_previz" / "shotlist.json", {"shots": [shot]})

    calls = []
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda _f: film)
    monkeypatch.setattr(gorsel._referans, "tek_gorunum", lambda p: p)
    monkeypatch.setattr(
        gorsel,
        "calistir_motor",
        lambda islem, prompt, out, w, h, seed, gorseller, dry, negatif="": calls.append(
            {"islem": islem, "prompt": prompt, "gorseller": [Path(g).name for g in gorseller]}
        ),
    )
    gorsel.k_kare(
        argparse.Namespace(film=str(film), shot="sc03_sh04", aday=1, seed=42, mod="foto", dry_run=True, hangi="baslangic")
    )
    assert calls[0]["gorseller"] == [], f"Alakasiz kilitli ref denize sizdi: {calls[0]['gorseller']}"
    assert "captain cabin" not in calls[0]["prompt"].lower()
    assert "bronze cannon" not in calls[0]["prompt"].lower()

    # _varsayilan_niyet_karti de bagsiz acik deniz planina alakasiz kamara/top/kaptan basmamali
    kart = oto._varsayilan_niyet_karti(shot, cont)
    en_metin = " ".join(str(v) for v in (kart.get("en") or {}).values()).lower()
    assert "captain cabin" not in en_metin and "bronze cannon" not in en_metin and "kaftan" not in en_metin


# =============================================================================
# PV-6: "adim uretilemedi" alt surec stderr ozeti, gizlilik ve hata_ayrinti
# =============================================================================


def test_pv6_stderr_ozetle_gizli_anahtarlari_maskeler_ve_300_karakteri_asmaz():
    """oto.stderr_ozetle gizli anahtarlari/tokenlari/ortam degiskenlerini temizler ve max 300 karakter doner."""
    ham = (
        "Traceback (most recent call last):\n"
        '  File "/opt/app/runner.py", line 42, in run\n'
        "    raise RuntimeError('fail')\n"
        "OPENAI_API_KEY=sk-1234567890abcdef1234567890\n"
        "Authorization: Bearer super_secret_bearer_token_9999\n"
        "https://admin:mySecretPass@api.example.com/v1?api_key=AIzaSyDummyKey1234567890123456\n"
        "RuntimeError: MLX-Serve 503 model yuklenemedi " + ("uzun detay " * 60) + "\n"
    )
    ozet = oto.stderr_ozetle(ham)
    assert ozet
    assert len(ozet) <= 300
    assert "sk-1234567890" not in ozet
    assert "super_secret_bearer_token_9999" not in ozet
    assert "mySecretPass" not in ozet
    assert "AIzaSyDummyKey" not in ozet
    assert "MLX-Serve 503" in ozet


def test_pv6_pilot_adim_uretilemedi_stderr_ozetini_son_hata_ve_hata_ayrintiya_yazar(tmp_path, monkeypatch):
    """pilot.yurut icinde 'adim uretilemedi' hatasi olustugunda alt surec stderr ozeti
    hem son_hata ('<Adim>: adım üretilemedi (<neden>)') hem de pilot.json['hata_ayrinti'] alanina yazilir."""
    import _adim_durumu
    import _pilot_uretici

    film = _baz_film(tmp_path, "pv6_stderr")
    adimlar = [{"id": a["id"], "ad": a["ad"], "tur": a.get("tur", "adim"), "durum": "bekliyor", "neden": ""}
               for a in _adim_durumu.tanim()["adimlar"]]
    sabit_omurga = {"adimlar": adimlar, "bitti": False, "siradaki": "sinopsis", "kip": "otomatik", "ozet": ""}
    monkeypatch.setattr(_adim_durumu, "hesapla", lambda f, gecilmis=frozenset(): sabit_omurga)

    def sahte_calistir(f, adim, runner_fn):
        # Alt surec stderr uretir ama cikis 0 donup omurgayi ilerletmez (satir 481 senaryosu)
        runner_fn(
            "hikaye",
            ["sinopsis", str(f)],
        )
        return 0, []

    monkeypatch.setattr(_pilot_uretici, "calistir", sahte_calistir)

    def sahte_runner(komut, args):
        return (
            0,
            "",
            "Traceback (most recent call last):\n"
            "  File \"hikaye.py\", line 99, in main\n"
            "ANTHROPIC_API_KEY=sk-ant-gizli999999999\n"
            "RuntimeError: MLX-Serve yanit vermedi (baglanti reddedildi)\n",
        )

    res = pilot.yurut(film, calistir=sahte_runner)
    p = res["pilot"]
    assert p["durum"] == "hata"
    assert "adım üretilemedi (" in p["son_hata"]
    assert "MLX-Serve yanit vermedi" in p["son_hata"]
    assert "sk-ant-gizli999999999" not in p["son_hata"]
    assert p.get("hata_ayrinti")
    assert len(p["hata_ayrinti"]) <= 300
    assert "MLX-Serve yanit vermedi" in p["hata_ayrinti"]
    assert "sk-ant-gizli999999999" not in p["hata_ayrinti"]

    # pilot.json disk kaydinda da hata_ayrinti bulunmali
    disk = json.loads((film / "pilot.json").read_text(encoding="utf-8"))
    assert disk.get("hata_ayrinti") == p["hata_ayrinti"]


def test_pv6_hata_kaydet_ve_pilot_hata_yaz_son_hatayi_maskeler(tmp_path):
    """rc != 0 hata yollarinda hem son_hata hem hata_ayrinti gizli anahtar sizdirmaz."""
    film = _baz_film(tmp_path, "pv6_mask_son")
    oto._hata_kaydet(
        film,
        "sinopsis",
        "OPENAI_API_KEY=sk-secret99999999999999999999 failed",
        [],
        stderr="Authorization: Bearer tok_secret_abc1234567890",
    )
    oto_disk = json.loads((film / "oto.json").read_text(encoding="utf-8"))
    assert "sk-secret99999999999999999999" not in oto_disk["son_hata"]
    assert "tok_secret_abc1234567890" not in (oto_disk.get("hata_ayrinti") or "")

    kayit = pilot._hata_yaz(
        film,
        {"durum": "calisiyor", "uyarilar": []},
        "sinopsis",
        "Sinopsis hatasi: OPENAI_API_KEY=sk-pilotsecret12345678901234",
        hata_ayrinti="Authorization: Bearer pilot_secret_xyz987654321",
    )
    assert "sk-pilotsecret12345678901234" not in kayit["son_hata"]
    assert "pilot_secret_xyz987654321" not in (kayit.get("hata_ayrinti") or "")






