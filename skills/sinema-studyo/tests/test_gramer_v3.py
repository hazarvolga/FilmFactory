"""sinema-studyo 3.0 yaratici gramer v3 lint testleri (GPU, model ve ag gerektirmez).

Faz 3 §3.3 kurallari:
  - olcek_uyarilari: 8 kademe merdiveni + ayni olcek grubunda 3+ ardisik plan monotonluk uyarisi (olcek_kabul)
  - motivasyon_uyarilari: statik olmayan kamera hareketinde bos camera_motivation (motivasyon_kabul)
  - eksen_180_uyarilari: ayni sahnede L2R<->R2L ekran yonu ve ayni taraf eyeline_dir kirilimi (eksen_kabul)
  - z_ekseni_uyarilari: genis planlarda (MLS/FS/WS/EWS) bos z_layers / flat staging (z_kabul)
  - denetle_v3: yapilandirilmis [{'kod', 'mesaj'}] raporu + film_uyarilari geriye donuk uyumluluk
"""
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

import _gramer  # noqa: E402
import _ortak  # noqa: E402


def _plan(pid, size="MS", scene=1, **ek):
    return {"id": pid, "scene": scene, "size": size, **ek}


# ---------------------------------------------------------------- 1. olcek monotonluk (v3)
@pytest.mark.parametrize("kademe, beklenen", [
    (1, "yakin"), (2, "yakin"), (3, "yakin"),
    (4, "orta"), (5, "orta"),
    (6, "genis"), (7, "genis"), (8, "genis"),
    (None, None),
])
def test_olcek_grubu_siniflandirmasi(kademe, beklenen):
    assert _gramer.olcek_grubu(kademe) == beklenen


def test_ayni_grupta_uc_ardisik_plan_monotonluk_uyarisi_verir():
    # ECU(1) -> MCU(3) -> ECU(1): her kesme 2 kademe (sicrama yok) ama 3'u de 'yakin' grubunda
    planlar = [_plan("s1", "ECU"), _plan("s2", "MCU"), _plan("s3", "ECU")]
    uyari = _gramer.olcek_uyarilari(planlar)
    assert len(uyari) == 1
    assert "monotonluk" in uyari[0] and "yakin" in uyari[0]
    assert "s1" in uyari[0] and "s2" in uyari[0] and "s3" in uyari[0]


def test_genis_grupta_dort_ardisik_plan_tek_monotonluk_uyarisi_verir():
    planlar = [_plan("a", "FS"), _plan("b", "EWS"), _plan("c", "FS"), _plan("d", "EWS")]
    uyari = _gramer.olcek_uyarilari(planlar)
    assert len(uyari) == 1
    assert "4 plan" in uyari[0] and "genis" in uyari[0]


def test_iki_ardisik_ayni_grup_plan_monotonluk_vermez():
    planlar = [_plan("s1", "ECU"), _plan("s2", "MCU")]
    assert _gramer.olcek_uyarilari(planlar) == []


def test_farkli_sahnelerde_uc_ayni_grup_plan_monotonluk_vermez():
    planlar = [_plan("s1", "ECU", scene=1), _plan("s2", "MCU", scene=1), _plan("s3", "ECU", scene=2)]
    assert _gramer.olcek_uyarilari(planlar) == []


def test_olcek_kabul_monotonluk_uyarisini_susturur():
    planlar = [_plan("s1", "ECU"), _plan("s2", "MCU"), _plan("s3", "ECU", olcek_kabul="klostrofobik gerilim")]
    assert _gramer.olcek_uyarilari(planlar) == []


def test_olcek_uyarilari_shotlist_sozlugu_kabul_eder():
    sl = {"shots": [_plan("s1", "ECU"), _plan("s2", "MCU"), _plan("s3", "ECU")]}
    assert len(_gramer.olcek_uyarilari(sl)) == 1


# ---------------------------------------------------------------- 2. kamera motivasyonu
@pytest.mark.parametrize("move", ["slow dolly in", "pan right", "handheld follow", "crane up", "static then push in"])
def test_motivasyonsuz_hareketli_plan_uyari_verir(move):
    uyari = _gramer.motivasyon_uyarilari([_plan("sh01", move=move)])
    assert len(uyari) == 1
    assert uyari[0].startswith("motivasyon:") and "sh01" in uyari[0]


@pytest.mark.parametrize("move", ["", None, "static", "Static", "locked", "locked-off", "lock-off", "tripod", "sabit", "kilitli", "static / locked-off"])
def test_statik_veya_bos_hareket_motivasyon_uyarisi_almaz(move):
    assert _gramer.motivasyon_uyarilari([_plan("sh01", move=move)]) == []


def test_motivasyon_doluysa_uyari_vermez():
    plan = _plan("sh01", move="slow dolly in", camera_motivation="karakterin tehdidi fark etmesi")
    assert _gramer.motivasyon_uyarilari([plan]) == []


def test_motivasyon_kabul_uyariyi_susturur():
    plan = _plan("sh01", move="slow orbit", motivasyon_kabul="stilize muzik videosu ritmi")
    assert _gramer.motivasyon_uyarilari([plan]) == []


def test_motivasyon_uyarilari_shotlist_sozlugu_kabul_eder():
    sl = {"shots": [_plan("sh01", move="pan left", camera_motivation="")]}
    assert len(_gramer.motivasyon_uyarilari(sl)) == 1


# ---------------------------------------------------------------- 3. 180 derece aksi ve eyeline
@pytest.mark.parametrize("d1, d2", [("L2R", "R2L"), ("R2L", "L2R"), ("l2r", "r2l")])
def test_ekran_yonu_tersine_donunce_uyari_verir(d1, d2):
    planlar = [_plan("a", screen_direction=d1), _plan("b", screen_direction=d2)]
    uyari = _gramer.eksen_180_uyarilari(planlar)
    assert len(uyari) == 1
    assert uyari[0].startswith("eksen_180:") and "a" in uyari[0] and "b" in uyari[0]


def test_neutral_kopru_ekran_yonu_degisimini_gecerli_kilar():
    planlar = [
        _plan("a", screen_direction="L2R"),
        _plan("b", screen_direction="neutral"),
        _plan("c", screen_direction="R2L"),
    ]
    assert _gramer.eksen_180_uyarilari(planlar) == []


def test_farkli_sahnede_ekran_yonu_degisimi_uyari_vermez():
    planlar = [_plan("a", scene=1, screen_direction="L2R"), _plan("b", scene=2, screen_direction="R2L")]
    assert _gramer.eksen_180_uyarilari(planlar) == []


@pytest.mark.parametrize("e1, e2", [
    ("right", "right"),
    ("left", "left"),
    ("offscreen_right", "right"),
    ("left", "offscreen_left"),
])
def test_ayni_tarafa_bakan_eyeline_cifti_uyari_verir(e1, e2):
    planlar = [
        _plan("a", characters=["ayse"], eyeline_dir=e1),
        _plan("b", characters=["ali"], eyeline_dir=e2),
    ]
    uyari = _gramer.eksen_180_uyarilari(planlar)
    assert len(uyari) == 1
    assert uyari[0].startswith("eksen_180:") and "bakis yonu" in uyari[0]


def test_karakter_belirtilmeden_ayni_eyeline_uyari_verir():
    planlar = [_plan("a", eyeline_dir="right"), _plan("b", eyeline_dir="right")]
    assert len(_gramer.eksen_180_uyarilari(planlar)) == 1


def test_karsilikli_eyeline_ve_center_uyari_vermez():
    planlar = [
        _plan("a", characters=["ayse"], eyeline_dir="right"),
        _plan("b", characters=["ali"], eyeline_dir="left"),
        _plan("c", eyeline_dir="center"),
        _plan("d", eyeline_dir="center"),
    ]
    assert _gramer.eksen_180_uyarilari(planlar) == []


def test_ayni_tek_karakterin_devam_eden_bakisi_uyari_vermez():
    planlar = [
        _plan("a", characters=["ali"], eyeline_dir="right"),
        _plan("b", characters=["ali"], eyeline_dir="right"),
    ]
    assert _gramer.eksen_180_uyarilari(planlar) == []


def test_eksen_kabul_ekran_yonu_ve_eyeline_uyarisini_susturur():
    planlar = [
        _plan("a", screen_direction="L2R", eyeline_dir="right"),
        _plan("b", screen_direction="R2L", eyeline_dir="right", eksen_kabul="bilincli 180 kirilimi: ihanet ani"),
    ]
    assert _gramer.eksen_180_uyarilari(planlar) == []


# ---------------------------------------------------------------- 4. Z-ekseni derinligi
@pytest.mark.parametrize("size", ["MLS", "Medium long shot", "FS", "Full shot", "WS", "Wide shot", "EWS", "Extreme wide shot"])
def test_genis_planda_bos_z_layers_uyari_verir(size):
    uyari = _gramer.z_ekseni_uyarilari([_plan("w1", size=size)])
    assert len(uyari) == 1
    assert uyari[0].startswith("z_ekseni:") and "w1" in uyari[0]


@pytest.mark.parametrize("z_layers", [None, {}, {"foreground": "", "midground": "  ", "background": ""}, ""])
def test_bos_z_layers_varyantlari_uyari_verir(z_layers):
    assert len(_gramer.z_ekseni_uyarilari([_plan("w1", size="WS", z_layers=z_layers)])) == 1


def test_dolu_z_layers_uyari_vermez():
    plan = _plan(
        "w1",
        size="WS",
        z_layers={"foreground": "yagmur damlali pencere", "midground": "kaptan", "background": "liman feneri"},
    )
    assert _gramer.z_ekseni_uyarilari([plan]) == []


@pytest.mark.parametrize("size", ["ECU", "CU", "Close-up", "MCU", "MS", "Medium shot", "Insert", "OTS"])
def test_yakin_ve_orta_planlar_z_ekseni_uyarisi_almaz(size):
    assert _gramer.z_ekseni_uyarilari([_plan("c1", size=size)]) == []


def test_z_kabul_uyariyi_susturur():
    plan = _plan("w1", size="EWS", z_kabul="minimalist bos ufuk kompozisyonu")
    assert _gramer.z_ekseni_uyarilari([plan]) == []


# ---------------------------------------------------------------- 5. denetle_v3 ve geriye donuk uyumluluk
def test_denetle_v3_shotlist_tum_v3_kodlarini_raporlar():
    sl = {
        "shots": [
            _plan("s1", size="WS", move="slow dolly in", screen_direction="L2R", eyeline_dir="right"),
            _plan("s2", size="FS", move="static", screen_direction="R2L", eyeline_dir="right"),
            _plan("s3", size="EWS", move="static"),
        ]
    }
    bulgular = _gramer.denetle_v3(sl)
    kodlar = {b["kod"] for b in bulgular}
    assert {"olcek", "motivasyon", "eksen_180", "z_ekseni"}.issubset(kodlar)
    assert all(isinstance(b["mesaj"], str) and b["mesaj"] for b in bulgular)


def test_denetle_v3_film_klasorunden_calisir(tmp_path):
    film = tmp_path / "demo"
    (film / "03_previz").mkdir(parents=True)
    _ortak.json_yaz(
        film / "03_previz" / "shotlist.json",
        {"shots": [_plan("s1", size="WS", move="pan right")]},
    )
    bulgular = _gramer.denetle_v3(film, stres=False)
    kodlar = {b["kod"] for b in bulgular}
    assert "motivasyon" in kodlar and "z_ekseni" in kodlar


def test_film_uyarilari_eski_shotlistte_v3_alanlari_yoksa_geriye_donuk_uyumlu(tmp_path):
    film = tmp_path / "eski"
    (film / "03_previz").mkdir(parents=True)
    _ortak.json_yaz(
        film / "03_previz" / "shotlist.json",
        {"shots": [_plan("s1", size="WS", move="slow dolly in")]},
    )
    uyarilar = _gramer.film_uyarilari(film, stres=False)
    assert not any(u.startswith("motivasyon:") for u in uyarilar)
    assert not any(u.startswith("z_ekseni:") for u in uyarilar)


def test_film_uyarilari_v3_alanlari_varken_yeni_uyarilari_dahil_eder(tmp_path):
    film = tmp_path / "yeni"
    (film / "03_previz").mkdir(parents=True)
    _ortak.json_yaz(
        film / "03_previz" / "shotlist.json",
        {"shots": [_plan("s1", size="WS", move="slow dolly in", camera_motivation="", z_layers={})]},
    )
    uyarilar = _gramer.film_uyarilari(film, stres=False)
    assert any(u.startswith("motivasyon:") for u in uyarilar)
    assert any(u.startswith("z_ekseni:") for u in uyarilar)
