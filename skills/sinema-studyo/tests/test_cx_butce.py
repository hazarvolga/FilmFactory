"""Paket CX / Dilim 3 (CX-3 + CX-5) skill TDD testleri.

Canli MLX-Serve / GPU / Filmler/ dizinine ASLA dokunmaz; tum senaryolar tmp_path ve mock runner ile kosar.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

import _adim_durumu
import _h3_tahmin
import _pickup
import _pilot_kayit
import _pilot_uretici
import cekim_kuyrugu as ck
import oto
import pilot
from yardimci import gecerli_minik_mp4

BRIEF_SABLON = """# Brief: CX Butce Test

- Amac (bu film ne ise yarayacak): deneme
- Sure hedefi: 30 sn
- Platform ve en-boy orani: YouTube 16:9
- **Gosterim bolgesi (ulkeler, ISO kodu):** TR
- GPU bütçesi (en fazla kaç saat üretim): {butce}
"""

TAN = _adim_durumu.tanim()
SIRA = [a["id"] for a in TAN["adimlar"]]


def _film_kur(
    tmp_path: Path,
    *,
    shots: list[dict],
    butce: str = "4 saat",
    aspect: str = "16:9",
    guvenli_mod: bool | None = None,
    ad: str = "cx_film",
) -> Path:
    film = tmp_path / ad
    (film / "00_brief").mkdir(parents=True)
    (film / "00_brief" / "brief.md").write_text(BRIEF_SABLON.format(butce=butce), encoding="utf-8")
    (film / "03_previz" / "keyframes").mkdir(parents=True)
    for s in shots:
        kf = s.get("keyframe")
        if kf:
            p = film / kf
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"png")
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({"aspect": aspect, "territory": "TR", "h3_lisans_kabul": True, "shots": shots}),
        encoding="utf-8",
    )
    onay = {"kip": "otomatik", "onaylar": {}}
    if guvenli_mod is not None:
        onay["guvenli_mod"] = guvenli_mod
    (film / "onaylar.json").write_text(json.dumps(onay), encoding="utf-8")
    return film


def _take_log_yaz(
    film: Path,
    satirlar: list[tuple[str, str, str] | tuple[str, str, str, str] | tuple[str, str, str, str, bytes]],
) -> None:
    d = film / "04_cekim"
    takes_dir = d / "takes"
    takes_dir.mkdir(parents=True, exist_ok=True)
    satir_metinleri = []
    for idx, oge in enumerate(satirlar, 1):
        shot, katman, kapi = oge[0], oge[1], oge[2]
        karar = oge[3] if len(oge) >= 4 else ""
        icerik = oge[4] if len(oge) >= 5 else gecerli_minik_mp4()
        take = f"{shot}__{katman}__s{40 + idx}__p1234567"
        satir_metinleri.append(f"{shot},{katman},{kapi},{karar},{take}\n")
        if kapi not in ("HATA", "ONIZLEME") and icerik is not None:
            (takes_dir / f"{take}.mp4").write_bytes(icerik)
    (d / "take-log.csv").write_text("shot,katman,kapi,karar,take\n" + "".join(satir_metinleri), encoding="utf-8")


# ================================================================ CX-3


def test_cx3_3sn_vs_25sn_standart_ve_guvenli_mod_parca_sayisi_ile_buyur_ve_16x_cift_carpilmaz(tmp_path, monkeypatch):
    """Orta katmanda 3 sn (9.9 dk) vs 25 sn (77.8 dk); 1.6x guvenli mod carpani asla iki kez uygulanmaz."""
    monkeypatch.setenv("SINEMA_H3_OLCUM", str(tmp_path / "yok.json"))
    film_kisa = _film_kur(
        tmp_path,
        ad="kisa",
        shots=[{"id": "sc01_sh01", "engine": "h3", "duration_s": 3.0, "keyframe": "03_previz/keyframes/sc01_sh01.png"}],
    )
    film_uzun = _film_kur(
        tmp_path,
        ad="uzun",
        shots=[{"id": "sc01_sh01", "engine": "h3", "duration_s": 25.0, "keyframe": "03_previz/keyframes/sc01_sh01.png"}],
    )

    t_kisa_std = _h3_tahmin.h3_plani_tahmin(film_kisa, "orta")
    t_uzun_std = _h3_tahmin.h3_plani_tahmin(film_uzun, "orta")
    _, oto_kisa_std = oto._durak2_plan(film_kisa, "orta", 6)
    _, oto_uzun_std = oto._durak2_plan(film_uzun, "orta", 6)

    assert t_kisa_std["toplam_parca_sayisi"] == 2
    assert t_uzun_std["toplam_parca_sayisi"] == 11
    assert t_kisa_std["toplam_dk"] == pytest.approx(9.9, abs=0.1)
    assert t_uzun_std["toplam_dk"] == pytest.approx(77.8, abs=0.1)
    assert oto_kisa_std == t_kisa_std["toplam_dk"]
    assert oto_uzun_std == t_uzun_std["toplam_dk"]
    assert oto_uzun_std > oto_kisa_std * 5

    # Guvenli mod (olcum yok -> tavan ayni, sure tam 1.6x; ASLA 1.6*1.6=2.56x degil!)
    pilot.olay_isle(film_kisa, "guvenli_mod_sec", {"guvenli_mod": True})
    pilot.olay_isle(film_uzun, "guvenli_mod_sec", {"guvenli_mod": True})

    t_kisa_guv = _h3_tahmin.h3_plani_tahmin(film_kisa, "orta")
    t_uzun_guv = _h3_tahmin.h3_plani_tahmin(film_uzun, "orta")
    plan_kisa_guv, oto_kisa_guv = oto._durak2_plan(film_kisa, "orta", 6)
    plan_uzun_guv, oto_uzun_guv = oto._durak2_plan(film_uzun, "orta", 6)

    assert oto_kisa_guv == t_kisa_guv["toplam_dk"]
    assert oto_uzun_guv == t_uzun_guv["toplam_dk"]
    assert t_kisa_guv["toplam_sn"] == pytest.approx(t_kisa_std["toplam_sn"] * ck.GUVENLI_MOD_SURE_CARPANI, rel=1e-4)
    assert t_uzun_guv["toplam_sn"] == pytest.approx(t_uzun_std["toplam_sn"] * ck.GUVENLI_MOD_SURE_CARPANI, rel=1e-4)
    assert t_uzun_guv["toplam_dk"] / t_uzun_std["toplam_dk"] == pytest.approx(1.6, abs=0.05)

    # Ayni etkin guvenli mod komuta --guvenli-mod olarak gecer
    h3_args_kisa = next(args for ad, k, args in plan_kisa_guv if ad == "h3_cekim" and k == "cekim")
    h3_args_uzun = next(args for ad, k, args in plan_uzun_guv if ad == "h3_cekim" and k == "cekim")
    assert "--guvenli-mod" in h3_args_kisa and "--guvenli-mod" in h3_args_uzun


def test_cx3_olculmus_guvenli_tavan_parca_sayisini_azaltir_ve_16x_tek_kez_uygulanir(tmp_path, monkeypatch):
    olcum = tmp_path / "h3-katman-olcum.json"
    olcum.write_text(
        json.dumps({
            "surum": 1,
            "katmanlar": {
                "orta": {"w": 960, "h": 544, "t2v": 56, "i2v": 56, "kanit": "olculmedi", "olcum_modu": "standart"},
                "orta_guvenli": {"w": 960, "h": 544, "t2v": 56, "i2v": 107, "kanit": "olculdu", "olcum_modu": "guvenli"},
            },
        }),
        encoding="utf-8",
    )
    monkeypatch.setenv("SINEMA_H3_OLCUM", str(olcum))
    film = _film_kur(
        tmp_path,
        guvenli_mod=True,
        shots=[{"id": "sc01_sh01", "engine": "h3", "duration_s": 4.0, "keyframe": "03_previz/keyframes/sc01_sh01.png"}],
    )

    t = _h3_tahmin.h3_plani_tahmin(film, "orta")
    _, oto_dk = oto._durak2_plan(film, "orta", 6)

    assert t["guvenli_mod"] is True
    assert t["katman_kanit"] == "olculdu"
    assert t["olcum_modu"] == "guvenli"
    assert t["parca_bilgisi"][0]["tavan_kare"] == 107
    assert t["parca_bilgisi"][0]["parca_sayisi"] == 1
    beklenen_sn = ck.parca_sure_tahmini("orta", [90], ilk_init=True, guvenli_mod=True)
    assert t["toplam_sn"] == pytest.approx(beklenen_sn, rel=1e-4)
    assert oto_dk == round(beklenen_sn / 60.0, 1)


def test_cx3_chain_from_ve_pickup_init_ve_plan_kumesi_eslesir(tmp_path, monkeypatch):
    """chain_from keyframe olmasa da init=True (1.5x); acik pickup tahmin ve oto planina dahil edilir."""
    monkeypatch.setenv("SINEMA_H3_OLCUM", str(tmp_path / "yok.json"))
    film_t2v = _film_kur(
        tmp_path,
        ad="t2v",
        shots=[{"id": "sc01_sh01", "engine": "h3", "duration_s": 2.33}],
    )
    film_chain = _film_kur(
        tmp_path,
        ad="chain",
        shots=[
            {"id": "sc01_sh01", "engine": "h3", "duration_s": 2.33},
            {"id": "sc01_sh02", "engine": "h3", "duration_s": 2.33, "chain_from": "sc01_sh01"},
        ],
    )
    # sc01_sh01 orta katmanda zaten cekilmis olsun -> yalniz sc01_sh02 (chain_from) kalir
    _take_log_yaz(film_chain, [("sc01_sh01", "orta", "GECTI")])

    t_t2v = _h3_tahmin.h3_plani_tahmin(film_t2v, "orta")
    t_chain = _h3_tahmin.h3_plani_tahmin(film_chain, "orta", sadece=oto.cekilecek_h3(film_chain, "orta"))
    _, oto_chain_dk = oto._durak2_plan(film_chain, "orta", 6)

    assert oto.cekilecek_h3(film_chain, "orta") == ["sc01_sh02"]
    assert t_chain["parca_bilgisi"][0]["init"] is True
    assert t_chain["toplam_sn"] == pytest.approx(t_t2v["toplam_sn"] * 1.5, rel=1e-4)
    assert oto_chain_dk == t_chain["toplam_dk"]

    # Acik pickup ekle (6.0 sn, kaynak sc01_sh02 -> keyframe/chain_from devralinmaz, init=False)
    _pickup.pickup_ekle(film_chain, "sc01_sh02", "insert", "yakin detay", hedef_sure_s=6.0)
    t_with_pk = _h3_tahmin.h3_plani_tahmin(film_chain, "orta", sadece=["sc01_sh02", "sc01_sh02_pk01"])
    plan_pk, oto_pk_dk = oto._durak2_plan(film_chain, "orta", 6)
    h3_args_pk = next(a for ad, k, a in plan_pk if ad == "h3_cekim" and k == "cekim")

    by_id = {p["shot_id"]: p for p in t_with_pk["parca_bilgisi"]}
    assert "sc01_sh02_pk01" in by_id
    assert by_id["sc01_sh02_pk01"]["pickup"] is True
    assert by_id["sc01_sh02_pk01"]["init"] is False
    assert by_id["sc01_sh02_pk01"]["parca_sayisi"] == 3
    assert "--sadece" in h3_args_pk
    sadece_yurutme = [x.strip() for x in h3_args_pk[h3_args_pk.index("--sadece") + 1].split(",") if x.strip()]
    assert sadece_yurutme == ["sc01_sh02", "sc01_sh02_pk01"]
    assert oto.cekilecek_h3(film_chain, "orta") == ["sc01_sh02", "sc01_sh02_pk01"]
    assert oto_pk_dk == t_with_pk["toplam_dk"]
    assert oto_pk_dk > oto_chain_dk


def test_cx3_pickup_uc_senaryo_tek_kume_tek_siniflandirici_ve_cekim_cli(tmp_path, monkeypatch):
    """P1 pickup entegrasyon sozlesmesi:
    (a) Eksik kaynak + acik pickup -> ikisi de eksik/--sadece kumesinde, sure = kaynak + pickup.
    (b) Gecerli kaynak MP4 (GECTI/SECILDI) + acik pickup -> yalniz pickup --sadece'de, H3 komutu var, sure > 0.
    (c) Bozuk pickup MP4 + GECTI/SECILDI -> pickup hala eksik/--sadece kumesinde (eksik_pickup_idleri bos donmez).
    """
    import subprocess
    import sys

    monkeypatch.setenv("SINEMA_H3_OLCUM", str(tmp_path / "yok.json"))
    film = _film_kur(
        tmp_path,
        ad="pk_tek_kume",
        butce="4 saat",
        shots=[{"id": "sc01_sh01", "engine": "h3", "duration_s": 2.33, "action": "walks slowly"}],
    )
    (film / "continuity.json").write_text(
        json.dumps({"characters": {}, "locations": {}, "objects": {}, "time_of_day": {}}),
        encoding="utf-8",
    )
    _pickup.pickup_ekle(film, "sc01_sh01", "insert", "yakin el plani", hedef_sure_s=4.0)
    monkeypatch.setattr(oto, "durum_hesapla", lambda f: {"h3_lisans_gerekli": False})
    monkeypatch.setattr(pilot, "_bellek_engeli", lambda f: None)
    monkeypatch.setattr(oto, "_h3_ram_sorunu", lambda: "")
    monkeypatch.setattr(oto, "_prompt_zengin_yurut", lambda *a, **k: None)

    t_kaynak = _h3_tahmin.h3_plani_tahmin(film, "orta", sadece="sc01_sh01")
    t_pickup = _h3_tahmin.h3_plani_tahmin(film, "orta", sadece="sc01_sh01_pk01")
    t_ikisi = _h3_tahmin.h3_plani_tahmin(film, "orta")
    assert t_ikisi["toplam_dk"] > t_kaynak["toplam_dk"] > 0
    assert t_pickup["toplam_dk"] > 0

    def _sadece_cikar(args: list[str]) -> list[str]:
        assert "--sadece" in args
        return [x.strip() for x in args[args.index("--sadece") + 1].split(",") if x.strip()]

    # --- (a) Eksik kaynak + acik pickup
    assert oto.h3_siniflandir(film, "orta")["eksik"] == ["sc01_sh01", "sc01_sh01_pk01"]
    assert oto.cekilecek_h3(film, "orta") == ["sc01_sh01", "sc01_sh01_pk01"]
    plan_a, dk_a = oto._durak2_plan(film, "orta", 6)
    rc_dry_a, r_dry_a = oto.baslat(film, durak=2, dry_run=True, katman="orta")
    assert rc_dry_a == 0
    h3_args_a = next(args for ad, k, args in plan_a if ad == "h3_cekim" and k == "cekim")
    assert _sadece_cikar(h3_args_a) == ["sc01_sh01", "sc01_sh01_pk01"]
    assert dk_a == r_dry_a["gpu_tahmin_dk"] == t_ikisi["toplam_dk"]

    # Pilot butcesi yalniz kaynak suresini karsiliyorsa (kaynak < butce < kaynak+pickup) engeller!
    ara_butce_dk = int(t_kaynak["toplam_dk"]) + 1
    assert ara_butce_dk < t_ikisi["toplam_dk"]
    (film / "00_brief" / "brief.md").write_text(BRIEF_SABLON.format(butce=f"{ara_butce_dk} dk"), encoding="utf-8")
    engel_a = pilot._cekim_butce_engeli(film)
    assert engel_a is not None and "GPU bütçesi yetmiyor" in engel_a
    (film / "00_brief" / "brief.md").write_text(BRIEF_SABLON.format(butce="4 saat"), encoding="utf-8")

    # Gercek cekim_kuyrugu.py --dry-run --sadece sc01_sh01,sc01_sh01_pk01 her ikisini de planlar
    ck_yol = Path(ck.__file__).resolve()
    proc_a = subprocess.run(
        [sys.executable, str(ck_yol), str(film), "--katman", "orta", "--sadece", "sc01_sh01,sc01_sh01_pk01", "--dry-run"],
        capture_output=True, text=True, check=False,
    )
    assert proc_a.returncode == 0, proc_a.stderr
    assert "sc01_sh01__orta__" in proc_a.stdout and "sc01_sh01_pk01__orta__" in proc_a.stdout

    # --- (b) Gecerli kaynak MP4 (GECTI + SECILDI) + acik pickup tek basina
    _take_log_yaz(film, [("sc01_sh01", "orta", "GECTI", "SECILDI", gecerli_minik_mp4())])
    sinif_b = oto.h3_siniflandir(film, "orta")
    assert sinif_b["hazir"] == ["sc01_sh01"]
    assert sinif_b["eksik"] == ["sc01_sh01_pk01"]
    assert oto.cekilecek_h3(film, "orta") == ["sc01_sh01_pk01"]

    plan_b, dk_b = oto._durak2_plan(film, "orta", 6)
    rc_dry_b, r_dry_b = oto.baslat(film, durak=2, dry_run=True, katman="orta")
    assert rc_dry_b == 0
    h3_args_b = next((args for ad, k, args in plan_b if ad == "h3_cekim" and k == "cekim"), None)
    assert h3_args_b is not None
    assert _sadece_cikar(h3_args_b) == ["sc01_sh01_pk01"]
    assert dk_b == r_dry_b["gpu_tahmin_dk"] == t_pickup["toplam_dk"] > 0

    # Gercek Durak 2 yurutmesinde de --sadece yalniz pickup olarak gecer
    cagrilar_b = []

    def sahte_runner_b(komut, args):
        cagrilar_b.append((komut, list(args)))
        if komut == "cekim":
            return 1, "", "test durdurma"
        return 0, "", ""

    rc_b, _ = oto.baslat(film, durak=2, katman="orta", calistir=sahte_runner_b, mlx_bosalt_fn=lambda: None)
    assert rc_b == 1
    cekim_cagri_b = [a for k, a in cagrilar_b if k == "cekim"]
    assert len(cekim_cagri_b) == 1 and _sadece_cikar(cekim_cagri_b[0]) == ["sc01_sh01_pk01"]

    # Pilot butcesi pickup suresinden dusukse engeller
    (film / "00_brief" / "brief.md").write_text(BRIEF_SABLON.format(butce="2 dk"), encoding="utf-8")
    assert pilot._cekim_butce_engeli(film) is not None
    (film / "00_brief" / "brief.md").write_text(BRIEF_SABLON.format(butce="4 saat"), encoding="utf-8")

    # Gercek cekim_kuyrugu.py --dry-run --sadece sc01_sh01_pk01 yalniz pickup'i planlar
    proc_b = subprocess.run(
        [sys.executable, str(ck_yol), str(film), "--katman", "orta", "--sadece", "sc01_sh01_pk01", "--dry-run"],
        capture_output=True, text=True, check=False,
    )
    assert proc_b.returncode == 0, proc_b.stderr
    assert "sc01_sh01_pk01__orta__" in proc_b.stdout and "sc01_sh01__orta__" not in proc_b.stdout

    # --- (c) Bozuk pickup dosyasi (b"bozuk") + GECTI/SECILDI -> pickup hala eksik!
    _take_log_yaz(
        film,
        [
            ("sc01_sh01", "orta", "GECTI", "SECILDI", gecerli_minik_mp4()),
            ("sc01_sh01_pk01", "orta", "GECTI", "SECILDI", b"bozuk"),
        ],
    )
    raw_shots = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))["shots"]
    log_c = oto._take_log_satirlari(film)
    assert _h3_tahmin.eksik_pickup_idleri(film, raw_shots, log_c, "orta") == ["sc01_sh01_pk01"]
    assert oto.h3_siniflandir(film, "orta")["eksik"] == ["sc01_sh01_pk01"]
    assert oto.cekilecek_h3(film, "orta") == ["sc01_sh01_pk01"]
    plan_c, dk_c = oto._durak2_plan(film, "orta", 6)
    h3_args_c = next((args for ad, k, args in plan_c if ad == "h3_cekim" and k == "cekim"), None)
    assert h3_args_c is not None and _sadece_cikar(h3_args_c) == ["sc01_sh01_pk01"]
    assert dk_c == t_pickup["toplam_dk"] > 0

    # Kontrol: pickup gecerli minik MP4 alinca her iki yol da [] ve 0.0 dk doner
    _take_log_yaz(
        film,
        [
            ("sc01_sh01", "orta", "GECTI", "SECILDI", gecerli_minik_mp4()),
            ("sc01_sh01_pk01", "orta", "GECTI", "SECILDI", gecerli_minik_mp4()),
        ],
    )
    assert _h3_tahmin.eksik_pickup_idleri(film, raw_shots, oto._take_log_satirlari(film), "orta") == []
    assert oto.cekilecek_h3(film, "orta") == []
    plan_ok, dk_ok = oto._durak2_plan(film, "orta", 6)
    assert not any(ad == "h3_cekim" for ad, _, _ in plan_ok)
    assert dk_ok == 0.0


def test_cx3_explicit_frames_coklu_seed_ve_farkli_aspect_dogru_hesaplanir(tmp_path, monkeypatch):
    monkeypatch.setenv("SINEMA_H3_OLCUM", str(tmp_path / "yok.json"))
    film_21 = _film_kur(
        tmp_path,
        ad="widescreen",
        aspect="21:9",
        shots=[{"id": "sc01_sh01", "engine": "h3", "duration_s": 2.0, "frames": 124, "seeds": [42, 7, 1234]}],
    )
    film_916 = _film_kur(
        tmp_path,
        ad="vertical",
        aspect="9:16",
        shots=[{"id": "sc01_sh01", "engine": "h3", "duration_s": 2.0, "frames": 124, "seeds": [42]}],
    )

    t_21 = _h3_tahmin.h3_plani_tahmin(film_21, "orta")
    t_916 = _h3_tahmin.h3_plani_tahmin(film_916, "orta")
    _, oto_21_dk = oto._durak2_plan(film_21, "orta", 6)
    _, oto_916_dk = oto._durak2_plan(film_916, "orta", 6)

    assert (t_21["w"], t_21["h"], t_21["cozunurluk"]) == (1152, 480, "1152x480")
    assert (t_916["w"], t_916["h"], t_916["cozunurluk"]) == (544, 960, "544x960")
    # Explicit frames=124 (duration_s=2.0 yerine) -> orta tavan 56 -> 3 parca ([56, 56, 22])
    assert t_21["parca_bilgisi"][0]["gercek_kare"] == 124
    assert t_21["parca_bilgisi"][0]["parca_sayisi"] == 3
    assert t_21["parca_bilgisi"][0]["seed_sayisi"] == 3
    # 3 seed tam olarak 1 seed suresinin 3 kati
    assert t_21["toplam_sn"] == pytest.approx(t_916["toplam_sn"] * 3.0, rel=1e-4)
    assert oto_21_dk == t_21["toplam_dk"]
    assert oto_916_dk == t_916["toplam_dk"]


@pytest.mark.parametrize("bad_frames", [50, 0, -5, "abc", 56.5, True])
def test_cx3_gecersiz_frames_sessizce_gecmez_ve_pilotu_engeller(tmp_path, monkeypatch, bad_frames):
    monkeypatch.setenv("SINEMA_H3_OLCUM", str(tmp_path / "yok.json"))
    film = _film_kur(
        tmp_path,
        shots=[{"id": "sc01_sh01", "engine": "h3", "duration_s": 3.0, "frames": bad_frames}],
    )
    monkeypatch.setattr(oto, "durum_hesapla", lambda f: {"h3_lisans_gerekli": False})
    monkeypatch.setattr(pilot, "_bellek_engeli", lambda f: None)

    t = _h3_tahmin.h3_plani_tahmin(film, "orta", hata_firlat=False)
    assert t["hatalar"] and "sc01_sh01" in t["hatalar"][0] and "frames" in t["hatalar"][0].lower()

    with pytest.raises(_h3_tahmin.H3TahminHatasi):
        _h3_tahmin.h3_plani_tahmin(film, "orta", hata_firlat=True)

    with pytest.raises(_h3_tahmin.H3TahminHatasi):
        oto._durak2_plan(film, "orta", 6)

    engel = pilot._cekim_engeli(film)
    assert engel is not None
    assert "sc01_sh01" in engel and "frames" in engel.lower()


def test_cx3_yeniden_deneme_payi_gorunur_ve_butce_esigi_ile_anlik_girdi_korunur(tmp_path, monkeypatch):
    """25 sn uzun is: 60 dk butceyi asar (hata + yeniden deneme payi metni); 90 dk tabana sigar ama pay uyarisi verir."""
    monkeypatch.setenv("SINEMA_H3_OLCUM", str(tmp_path / "yok.json"))
    shots = [{"id": "sc01_sh01", "engine": "h3", "duration_s": 25.0, "keyframe": "03_previz/keyframes/sc01_sh01.png"}]
    film = _film_kur(tmp_path, shots=shots, butce="1 saat")
    monkeypatch.setattr(oto, "durum_hesapla", lambda f: {"h3_lisans_gerekli": False})
    monkeypatch.setattr(pilot, "_bellek_engeli", lambda f: None)

    # 1) oto dry-run gpu_kalemleri parca sayisi + yeniden deneme payi araligini gosterir
    rc_dry, r_dry = oto.baslat(film, durak=2, dry_run=True, katman="orta")
    assert rc_dry == 0
    assert r_dry["gpu_tahmin_dk"] == pytest.approx(77.8, abs=0.1)
    assert any("11 parça" in k and "105.1" in k for k in r_dry["gpu_kalemleri"])

    # 2) 60 dk (1 saat) butce: 77.8 dk > 60 dk -> pilot._cekim_engeli engeller ve yeniden deneme payini gosterir
    engel = pilot._cekim_engeli(film)
    assert engel is not None
    assert "GPU bütçesi yetmiyor" in engel
    assert "77.8" in engel and "105.1" in engel

    # 3) 90 dk (1.5 saat) butce: 77.8 dk <= 90 dk (taban gecer), 105.1 dk > 90 dk (yeniden deneme payi uyarisi)
    (film / "00_brief" / "brief.md").write_text(BRIEF_SABLON.format(butce="90 dk"), encoding="utf-8")
    assert pilot._cekim_engeli(film) is None
    uyari = pilot._cekim_yeniden_deneme_uyarisi(film)
    assert uyari is not None and "105.1" in uyari and "90" in uyari

    # 4) Pilot kapisi gecildikten sonra onaylar.json guvenli_mod=True olursa (77.8*1.6=124.5 > 90 dk),
    #    cekim komutu baslamadan butce ihlali yakalanir (ayni anlik girdiler).
    cagrilar = []

    def gercek_olmayan_cekim(komut, args):
        cagrilar.append((komut, list(args)))
        return 0, "", ""

    def sahte_calistir(f, adim, runner_fn):
        # Kapi gectikten sonra film ayari degisiyor
        pilot.olay_isle(f, "guvenli_mod_sec", {"guvenli_mod": True})
        rc, out, err = runner_fn("cekim", [str(f), "--katman", "orta", "--adim", "6", "--guvenli-mod"])
        return rc, [err] if err else []

    monkeypatch.setattr(_pilot_uretici, "calistir", sahte_calistir)
    kayit = {**_pilot_kayit.VARSAYILAN, "durum": "calisiyor", "adim": "cekim"}
    sonuc, yeni = pilot._calistir_adimi(film, kayit, "cekim", "Çekim", SIRA, gercek_olmayan_cekim)
    assert sonuc == "dur"
    assert yeni["durum"] == "hata"
    assert "GPU bütçesi yetmiyor" in (yeni.get("son_hata") or "")
    assert cagrilar == []  # butceyi asan cekim komutu ASLA calistirilmadi

    # 5) 90 dk butcede guvenli_mod kapaliyken cekim calisir ve yeniden deneme payi uyarisi pilot uyarilarina yazilir
    pilot.olay_isle(film, "guvenli_mod_sec", {"guvenli_mod": False})
    monkeypatch.setattr(_pilot_uretici, "calistir", lambda f, adim, r: (0, []))
    kayit2 = {**_pilot_kayit.VARSAYILAN, "durum": "calisiyor", "adim": "cekim"}
    sonuc2, yeni2 = pilot._calistir_adimi(film, kayit2, "cekim", "Çekim", SIRA, gercek_olmayan_cekim)
    assert sonuc2 == "devam"
    assert any("105.1" in u["metin"] and "yeniden deneme payıyla" in u["metin"] for u in yeni2["uyarilar"])


# ================================================================ CX-5


def _omurga_tek_adim(adim: str = "cekim", durum: str = "sirada") -> dict:
    adimlar = []
    for a in TAN["adimlar"]:
        aid = a["id"]
        if SIRA.index(aid) < SIRA.index(adim):
            d = "gecti"
        elif aid == adim:
            d = durum
        else:
            d = "bekliyor"
        adimlar.append({
            "id": aid, "ad": a["ad"], "no": a.get("no"), "ekran": a.get("ekran"),
            "tur": a.get("tur", "adim"), "durum": d, "neden": "", "karar": a.get("karar"),
            "dogrulandi": d == "gecti", "sira_disi": False, "oneri": None, "dogrulayicilar": [],
        })
    return {
        "film": "cx_film", "kararlar": TAN["kararlar"], "adimlar": adimlar,
        "siradaki": adim, "kosu": {"hedef_karar": None, "kalan": 0},
        "bitti": False, "ozet": "", "kip": "otomatik", "hatalar": [],
    }


def _cx5_hazirla(tmp_path: Path, monkeypatch, adim: str = "cekim") -> Path:
    film = _film_kur(
        tmp_path,
        shots=[{"id": "sc01_sh01", "engine": "h3", "duration_s": 3.0}],
    )
    monkeypatch.setattr(_adim_durumu, "hesapla", lambda f, gecilmis=frozenset(): _omurga_tek_adim(adim))
    monkeypatch.setattr(pilot, "_cekim_engeli", lambda f: None)
    return film


def test_cx5_rc_nonzero_sirasinda_duraklat_ezilmez_ve_tani_saklanir(tmp_path, monkeypatch):
    film = _cx5_hazirla(tmp_path, monkeypatch, "cekim")

    def sahte_calistir(f, adim, runner):
        pilot.olay_isle(f, "duraklat", {})
        return 1, ["sd-cli bellek hatasi"]

    monkeypatch.setattr(_pilot_uretici, "calistir", sahte_calistir)
    sonuc = pilot.yurut(film)
    p = sonuc["pilot"]

    assert p["durum"] == "duraklatildi"
    assert p["is"] is None
    assert p["son_hata"] is None
    assert p["yurutucu_pid"] is None
    assert p.get("yurutum_id") is None
    assert any("sd-cli bellek hatasi" in u["metin"] for u in p["uyarilar"])
    assert p.get("hata_ayrinti") and "sd-cli bellek hatasi" in p["hata_ayrinti"]


def test_cx5_exception_sirasinda_duraklat_ezilmez_ve_tani_saklanir(tmp_path, monkeypatch):
    film = _cx5_hazirla(tmp_path, monkeypatch, "cekim")

    def sahte_calistir(f, adim, runner):
        pilot.olay_isle(f, "duraklat", {})
        raise RuntimeError("beklenmeyen patlama")

    monkeypatch.setattr(_pilot_uretici, "calistir", sahte_calistir)
    sonuc = pilot.yurut(film)
    p = sonuc["pilot"]

    assert p["durum"] == "duraklatildi"
    assert p["is"] is None
    assert p["son_hata"] is None
    assert any("beklenmeyen patlama" in u["metin"] for u in p["uyarilar"])
    assert p.get("hata_ayrinti") and "beklenmeyen patlama" in p["hata_ayrinti"]


@pytest.mark.parametrize("yol", ["rc", "exception", "lisans"])
def test_cx5_durdur_bosta_karari_rc_ve_exception_ile_ezilmez(tmp_path, monkeypatch, yol):
    film = _cx5_hazirla(tmp_path, monkeypatch, "cekim")

    def sahte_calistir(f, adim, runner):
        pilot.olay_isle(f, "durdur", {})
        if yol == "rc":
            return 143, ["SIGTERM ile kesildi"]
        if yol == "exception":
            raise RuntimeError("durdurulurken hata")
        raise _pilot_uretici.LisansBekliyor(["lisans"])

    monkeypatch.setattr(_pilot_uretici, "calistir", sahte_calistir)
    sonuc = pilot.yurut(film)
    p = sonuc["pilot"]

    assert p["durum"] == "bosta"
    assert p["is"] is None
    assert p["son_hata"] is None
    assert p["bekleme_nedeni"] is None
    assert p["bekleyen_geri_sar"] is None
    assert p["yurutucu_pid"] is None
    assert p.get("yurutum_id") is None


@pytest.mark.parametrize("yol", ["rc_calisiyor", "exception_calisiyor", "rc_duraklat", "exception_duraklat", "ok_duraklat"])
def test_cx5_bekleyen_geri_sar_hata_ve_duraklatma_yollarinda_korunur(tmp_path, monkeypatch, yol):
    film = _cx5_hazirla(tmp_path, monkeypatch, "cekim")

    def sahte_calistir(f, adim, runner):
        assert _pilot_kayit.oku(f)["is"]["gpu"] is True
        pilot.olay_isle(f, "geri_sar", {"adim": "keyframes"})
        assert _pilot_kayit.oku(f)["bekleyen_geri_sar"] == "keyframes"
        if "duraklat" in yol:
            pilot.olay_isle(f, "duraklat", {})
        if yol.startswith("rc_"):
            return 1, ["cekim hatasi"]
        if yol.startswith("exception_"):
            raise RuntimeError("cekim patladi")
        return 0, []

    monkeypatch.setattr(_pilot_uretici, "calistir", sahte_calistir)
    sonuc = pilot.yurut(film)
    p = sonuc["pilot"]

    assert p["bekleyen_geri_sar"] == "keyframes"
    if "duraklat" in yol:
        assert p["durum"] == "duraklatildi"
    else:
        assert p["durum"] == "hata"


@pytest.mark.parametrize("senaryo", ["baska_pid", "ayni_pid_yeni_yurutum_id"])
@pytest.mark.parametrize("sonuc_turu", ["ok", "rc", "exception"])
def test_cx5_eski_pid_veya_yurutum_id_yeni_kaydi_asla_ezmez(tmp_path, monkeypatch, senaryo, sonuc_turu):
    film = _cx5_hazirla(tmp_path, monkeypatch, "cekim")
    yeni_pid = os.getpid() + 50000 if senaryo == "baska_pid" else os.getpid()
    yeni_yurutum_id = "yeni-kosu-belirteci-999"

    def sahte_calistir(f, adim, runner):
        # Calisma sirasinda baska bir surec (veya yeni yurutum) disk kaydini devraliyor
        _pilot_kayit.yaz(
            f,
            {
                **_pilot_kayit.oku(f),
                "durum": "calisiyor",
                "adim": "kurgu",
                "is": {"adim": "kurgu", "gpu": True},
                "son_hata": None,
                "bekleyen_geri_sar": "dailies",
                "yurutucu_pid": yeni_pid,
                "yurutum_id": yeni_yurutum_id,
            },
        )
        if sonuc_turu == "rc":
            return 1, ["eski surec hatasi"]
        if sonuc_turu == "exception":
            raise RuntimeError("eski surec istisnasi")
        return 0, []

    monkeypatch.setattr(_pilot_uretici, "calistir", sahte_calistir)
    pilot.yurut(film)

    disk = _pilot_kayit.oku(film)
    assert disk["durum"] == "calisiyor"
    assert disk["adim"] == "kurgu"
    assert disk["is"] == {"adim": "kurgu", "gpu": True}
    assert disk["son_hata"] is None
    assert disk["bekleyen_geri_sar"] == "dailies"
    assert disk["yurutucu_pid"] == yeni_pid
    assert disk["yurutum_id"] == yeni_yurutum_id


@pytest.mark.parametrize("olay_adi,beklenen_durum", [("duraklat", "duraklatildi"), ("durdur", "bosta")])
def test_cx5_oto_karar_exception_sirasinda_duraklat_ve_durdur_ezilmez(tmp_path, monkeypatch, olay_adi, beklenen_durum):
    film = _film_kur(
        tmp_path,
        shots=[{"id": "sc01_sh01", "engine": "h3", "duration_s": 3.0}],
    )
    monkeypatch.setattr(
        _adim_durumu, "hesapla", lambda f, gecilmis=frozenset(): _omurga_tek_adim("karar_a", durum="onay_bekliyor")
    )

    def sahte_oto_karar(f, adim, runner):
        pilot.olay_isle(f, olay_adi, {})
        raise RuntimeError("oto karar hatasi")

    monkeypatch.setattr(_pilot_uretici, "oto_karar", sahte_oto_karar)
    sonuc = pilot.yurut(film)
    p = sonuc["pilot"]

    assert p["durum"] == beklenen_durum
    assert p["son_hata"] is None
    assert p["yurutucu_pid"] is None
    assert p.get("yurutum_id") is None
