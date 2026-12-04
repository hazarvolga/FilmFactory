"""TDD regression tests for agent/pilot audit fixes across oto, hikaye, niyet, _niyet, _sureklilik, _kapi, gorsel."""
import argparse
import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import _kapi  # noqa: E402
import _niyet  # noqa: E402
import _referans  # noqa: E402
import _senaryo  # noqa: E402
import _sureklilik  # noqa: E402
import _yorumcu  # noqa: E402
import gorsel  # noqa: E402
import hikaye  # noqa: E402
import mlx_medya  # noqa: E402
import niyet  # noqa: E402
import oto  # noqa: E402


# --------------------------------------------------------------------------- 1. oto.py contracts & dead unload
def test_baglanti_sorunu_var_and_yeni_oneriler_read_real_senaryo_keys():
    payload_eksik = json.dumps({
        "sayilar": {"sahne": 2, "plan": 0},
        "eksik_kayit": [{"tur": "nesne", "ad": "pusula", "neden": "kayitli degil", "sahneler": [1]}],
        "planlar_sahnesiz": [],
        "sahne_planisiz": ["s01", "s02"],
        "detaysiz": [],
    })
    assert oto._yeni_oneriler(payload_eksik) == [
        {"tur": "nesne", "ad": "pusula", "neden": "kayitli degil", "sahneler": [1]}
    ]
    # Before plan_taslagi (plan == 0), sahne_planisiz is expected and not an error
    assert oto._baglanti_sorunu_var(payload_eksik) is None

    # detaysiz, planlar_sahnesiz, and sahne_planisiz (when plans exist) are real errors
    assert oto._baglanti_sorunu_var(json.dumps({"detaysiz": ["s02"]})) is not None
    assert oto._baglanti_sorunu_var(json.dumps({"planlar_sahnesiz": ["sc99_sh01"]})) is not None
    assert oto._baglanti_sorunu_var(json.dumps({
        "sayilar": {"sahne": 2, "plan": 1},
        "sahne_planisiz": ["s02"],
    })) is not None


def test_otomatik_onay_sayisi_and_storyboard_kaynak_read_real_onaylar_schema(tmp_path):
    hikaye_meta = {
        "sinopsis": {"durum": "onayli", "onay": {"kaynak": "otomatik"}},
        "senaryo": {"durum": "onayli", "onay": {"kaynak": "yonetmen"}},
    }
    onaylar_json = {
        "hat_surumu": "2.9.0",
        "onaylar": {
            "storyboard": {"ozet": "abc", "kaynak": "otomatik"},
            "keyframe": {
                "sc01_sh01": {"ozet": "111", "kaynak": "otomatik"},
                "sc01_sh02": {"ozet": "222", "kaynak": "yonetmen"},
            },
            "niyet": {"sc01_sh01": {"ozet": "333", "kaynak": "otomatik"}},
            "tema": {"A": {"ozet": "444", "kaynak": "otomatik"}},
        },
        "atlamalar": [],
    }
    # 1 (sinopsis) + 1 (storyboard) + 1 (keyframe) + 1 (niyet) + 1 (tema) = 5
    assert oto._otomatik_onay_sayisi(hikaye_meta, onaylar_json) == 5

    film = tmp_path / "f"
    (film / "03_previz").mkdir(parents=True)
    (film / "03_previz" / "storyboard_p01.png").write_bytes(b"png")
    (film / "onaylar.json").write_text(json.dumps(onaylar_json), encoding="utf-8")
    rapor = oto.durum_hesapla(film)
    sb_step = next(x for x in rapor["adimlar"] if x["id"] == "storyboard_tahta")
    assert sb_step["kaynak"] == "otomatik"
    assert rapor["otomatik_onay_sayisi"] == 4  # hikaye.json absent here, 4 from onaylar.json


def test_kesilemez_anlari_isaretle_reads_klipler_and_take(tmp_path):
    film = tmp_path / "f"
    (film / "03_previz").mkdir(parents=True)
    (film / "05_kurgu").mkdir(parents=True)
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({
        "shots": [{"id": "sc01_sh02", "engine": "h3", "niyet": {"plan_turu": "darbe", "kesilemez": True}}],
    }), encoding="utf-8")
    (film / "05_kurgu" / "edit.json").write_text(json.dumps({
        "fps": 24,
        "klipler": [{"shot": "sc01_sh02", "take": "04_cekim/takes/sc01_sh02__taslak__s42.mp4"}],
    }), encoding="utf-8")
    (film / "05_kurgu" / "hareket.json").write_text(json.dumps({
        "04_cekim/takes/sc01_sh02__taslak__s42.mp4": {"shot": "sc01_sh02", "tepe_sn": 0.5},
    }), encoding="utf-8")
    calls = []
    oto._kesilemez_anlari_isaretle(film, lambda cmd, args: (calls.append((cmd, args)) or (0, "", "")), [])
    assert len(calls) == 1
    assert calls[0][0] == "niyet" and "--take" in calls[0][1] and "sc01_sh02__taslak__s42" in calls[0][1]


def test_varsayilan_niyet_karti_and_niyet_kaynak_schema_parity(tmp_path):
    shot = {"id": "sc01_sh01", "engine": "h3", "notes_tr": "Kalyon firtinada ilerler.", "location": "sea"}
    cont = {"locations": {"sea": {"description": "stormy dark ocean at midnight"}}}
    kart = oto._varsayilan_niyet_karti(shot, cont)
    assert _niyet.kart_sorunu(kart) == ""
    assert kart["durum"] == "taslak"
    for key in _yorumcu.EN_ANAHTARLARI:
        assert key in kart["en"]
    assert "start_state" not in kart["en"]

    film = tmp_path / "f"
    (film / "03_previz").mkdir(parents=True)
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({
        "shots": [{**shot, "niyet": kart}],
    }), encoding="utf-8")
    rapor = oto.durum_hesapla(film)
    niyet_step = next(x for x in rapor["adimlar"] if x["id"] == "niyet")
    assert niyet_step["kaynak"] == "otomatik"


def test_mlx_dil_modellerini_bosalt_fires_for_default_runner(tmp_path, monkeypatch):
    film = tmp_path / "f"
    (film / "01_bible").mkdir(parents=True)
    (film / "continuity.json").write_text(json.dumps({
        "locations": {"sea": {"description": "Vast stormy dark ocean with towering waves under midnight thunderclouds and rain"}},
    }), encoding="utf-8")
    unloaded = []
    monkeypatch.setattr(oto, "_mlx_dil_modellerini_bosalt", lambda bekle_sn=1.5: unloaded.append(True) or [])
    monkeypatch.setattr(oto, "_sinema_calistir", lambda komut, args: (0, "aday: /tmp/x.png\n", ""))

    oto._referanslar_yurut(film, oto._sinema_calistir, [], [])
    assert unloaded == [True]

    unloaded.clear()
    oto._referanslar_yurut(film, lambda komut, args: (0, "aday: /tmp/x.png\n", ""), [], [])
    assert unloaded == []


# --------------------------------------------------------------------------- 2. Approval & gate bypasses
def test_oto_does_not_swallow_cekim_rc5(tmp_path):
    film = tmp_path / "f"
    (film / "03_previz").mkdir(parents=True)
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({
        "film": "f", "fps": 24, "h3_lisans_kabul": True,
        "shots": [{"id": "sc01_sh01", "engine": "h3", "purpose": "p"}],
    }), encoding="utf-8")

    def fake_runner(komut, args):
        if komut == "cekim":
            return 5, "", "RED takes found"
        return 0, "ok", ""

    rc, rapor = oto.baslat(film, durak=2, calistir=fake_runner, mlx_bosalt_fn=lambda: [])
    assert rc != 0
    assert rapor["durum"] == "hata"
    assert "RED" in (rapor["son_hata"] or "")


def test_dailies_oto_sec_never_selects_red_takes_or_fabricates_notes(tmp_path):
    film = tmp_path / "f"
    (film / "04_cekim").mkdir(parents=True)
    log_path = film / "04_cekim" / "take-log.csv"
    log_path.write_text(
        "shot,katman,take,kapi,karar,not\n"
        "sc01_sh01,kilit,t1,RED,,\n"
        "sc01_sh02,kilit,t2,RED,,\n"
        "sc01_sh02,taslak,t3,GECTI,,\n",
        encoding="utf-8",
    )
    degisti = oto._dailies_oto_sec(film)
    assert degisti == 1
    rows = oto._take_log_satirlari(film)
    by_take = {r["take"]: r for r in rows}
    assert by_take["t1"]["karar"] == "" and by_take["t1"]["not"] == ""
    assert by_take["t2"]["karar"] == "" and by_take["t2"]["not"] == ""
    assert by_take["t3"]["karar"] == "SECILDI"


def test_durak2_onaylari_hazirla_no_fabricated_keyframe_axes_and_checks_sb_rc(tmp_path):
    film = tmp_path / "f"
    (film / "03_previz" / "keyframes").mkdir(parents=True)
    kf = film / "03_previz" / "keyframes" / "sc01_sh01__ref__s42.png"
    kf.write_bytes(b"png")
    (film / "03_previz" / "storyboard_p01.png").write_bytes(b"sb")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({
        "shots": [{"id": "sc01_sh01", "engine": "h3", "keyframe": "03_previz/keyframes/sc01_sh01__ref__s42.png"}],
    }), encoding="utf-8")
    calls = []

    def fail_sb(komut, args):
        calls.append((komut, args))
        if komut == "onay" and "storyboard" in args:
            return 2, "", "once keyframe goz denetimi"
        return 0, "", ""

    err = oto._durak2_onaylari_hazirla(film, fail_sb, [], [])
    assert not any(c == "onay" and "keyframe" in a for c, a in calls)
    assert err is not None and "keyframe" in err


def test_durak1_storyboard_tahta_checks_approval_rc(tmp_path):
    film = tmp_path / "f"
    (film / "03_previz").mkdir(parents=True)

    def runner(komut, args):
        if komut == "storyboard":
            (film / "03_previz" / "storyboard_p01.png").write_bytes(b"sb")
            return 0, "ok", ""
        if komut == "onay":
            return 2, "", "once keyframe goz denetimi"
        return 0, "", ""

    err = oto._durak1_adim_yurut(film, "storyboard_tahta", "bekliyor", runner, [], [])
    assert err is not None and "keyframe" in err


def test_durak3_lisans_rc2_is_hard_error_exit2(tmp_path):
    film = tmp_path / "f"
    (film / "05_kurgu" / "rough").mkdir(parents=True)
    (film / "05_kurgu" / "rough" / "rough.mp4").write_bytes(b"mp4")

    def runner(komut, args):
        if komut == "lisans":
            return 2, "", "Kritik lisans eksikligi"
        return 0, "ok", ""

    rc, rapor = oto.baslat(film, durak=3, calistir=runner)
    assert rc == 2
    assert rapor["durum"] == "hata"
    assert "lisans" in (rapor["son_hata"] or "").lower()


def test_hikaye_plan_taslagi_no_otomatik_niyet_approval(tmp_path, monkeypatch):
    film = tmp_path / "f"
    (film / "02_senaryo").mkdir(parents=True)
    (film / "03_previz").mkdir(parents=True)
    (film / "continuity.json").write_text(json.dumps({
        "characters": {}, "locations": {"sea": {"description": "stormy sea"}},
        "objects": {}, "time_of_day": {"night": {"description": "midnight"}},
    }), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"film": "f", "fps": 24, "shots": []}), encoding="utf-8")
    (film / "onaylar.json").write_text(json.dumps({"hat_surumu": "2.9.0", "onaylar": {}, "atlamalar": []}), encoding="utf-8")
    _senaryo.kaydet(film, {"sahneler": [{
        "id": "s01", "no": 1, "baslik": "Giris", "ozet": "Deniz", "mekan": "sea", "saat": "night",
        "karakterler": [], "nesneler": [], "olay": "Dalgalar.", "replik": [],
        "ses": {"ortam": "ruzgar", "muzik": "", "efekt": ""}, "sure_sn": 4.0, "planlar": [], "detay": True,
    }]})
    monkeypatch.setattr(hikaye._ortak, "film_yolu", lambda _f: film)
    hikaye._senaryo_durum_yaz(film, "onayli", onay={"not": "ok", "zaman": "2026-11-29T00:00:00", "kaynak": "yonetmen"})

    hikaye.k_plan_taslagi(argparse.Namespace(film="f", yaz=True, json=False))
    onaylar = json.loads((film / "onaylar.json").read_text(encoding="utf-8"))
    assert onaylar["onaylar"].get("niyet", {}) == {}


def test_hikaye_kaydet_senaryo_preserves_sanitized_form_transition(tmp_path, monkeypatch):
    film = tmp_path / "f"
    (film / "02_senaryo").mkdir(parents=True)
    (film / "continuity.json").write_text(json.dumps({
        "characters": {"cat": {"description": "cat"}, "wolf": {"description": "wolf"}},
        "locations": {"alley": {"description": "alley"}},
        "objects": {}, "time_of_day": {"night": {"description": "night"}},
    }), encoding="utf-8")
    dosya = tmp_path / "in.json"
    dosya.write_text(json.dumps({"sahneler": [{
        "id": "s01", "no": 1, "baslik": "Donusum", "mekan": "alley", "saat": "night",
        "karakterler": ["cat"], "nesneler": [], "olay": "Kedi donusur.", "detay": True,
        "form_transition": [
            {"from_id": "cat", "to_id": "wolf"},
            {"from_id": "cat", "to_id": "nonexistent_ghost"},
            {"from_id": "cat", "to_id": "cat"},
        ],
    }]}), encoding="utf-8")
    monkeypatch.setattr(hikaye._ortak, "film_yolu", lambda _f: film)
    hikaye.k_kaydet_senaryo(argparse.Namespace(film="f", dosya=str(dosya), json=False))
    kaydedilen = _senaryo.yukle(film)["sahneler"][0]
    assert kaydedilen["form_transition"] == [{"from_id": "cat", "to_id": "wolf"}]


def test_hikaye_k_senaryo_persists_incrementally_after_each_scene(tmp_path, monkeypatch):
    film = tmp_path / "f"
    (film / "00_brief").mkdir(parents=True)
    (film / "02_senaryo").mkdir(parents=True)
    (film / "00_brief" / "anlatim.md").write_text("Anlatim.", encoding="utf-8")
    (film / "02_senaryo" / "sinopsis.md").write_text("Sinopsis.", encoding="utf-8")
    hikaye._yaz_durum(film, "Sinopsis.", "onayli", onay={"not": "ok", "zaman": "2026-11-29T00:00:00", "kaynak": "yonetmen"})
    (film / "continuity.json").write_text(json.dumps({
        "characters": {}, "locations": {"sea": {"description": "sea"}},
        "objects": {}, "time_of_day": {"night": {"description": "night"}},
    }), encoding="utf-8")
    _senaryo.kaydet(film, {"sahneler": [
        {"id": "s01", "no": 1, "baslik": "S1", "ozet": "O1", "detay": False, "planlar": [], "yeni_oneriler": []},
        {"id": "s02", "no": 2, "baslik": "S2", "ozet": "O2", "detay": False, "planlar": [], "yeni_oneriler": []},
    ]})
    monkeypatch.setattr(hikaye._ortak, "film_yolu", lambda _f: film)

    call_n = {"n": 0}

    def flaky_gonder(_govde):
        call_n["n"] += 1
        if call_n["n"] == 1:
            return {"choices": [{"message": {"content": json.dumps({
                "slugline": "DIS. DENIZ - GECE", "mekan": "sea", "saat": "night",
                "karakterler": [], "nesneler": [], "olay": "Ilk sahne.",
                "replik": [], "ses": {"ortam": "dalga", "muzik": "", "efekt": ""},
                "sure_sn": 4, "yeni_oneriler": [], "form_transition": [],
            })}}]}
        raise OSError("MLX-Serve crashed mid-run")

    with pytest.raises(SystemExit):
        hikaye.k_senaryo(argparse.Namespace(film="f", sahne=None, not_="", yeniden=False, json=False), gonder=flaky_gonder)

    saved = _senaryo.yukle(film)["sahneler"]
    assert saved[0]["detay"] is True and saved[0]["olay"] == "Ilk sahne."
    assert saved[1]["detay"] is False


def test_gorsel_vlm_unloaded_in_finally_and_onayla_defaults_yonetmen(tmp_path, monkeypatch):
    png = tmp_path / "img.png"
    png.write_bytes(b"\x89PNG\r\n\x1a\n")
    unloaded = []
    monkeypatch.setattr(mlx_medya, "model_sec", lambda rol, *_a, **_kw: "vision-model-test")
    monkeypatch.setattr(_yorumcu, "bosalt", lambda m=None: unloaded.append(m))
    monkeypatch.setattr(_referans, "kisi_tespit", lambda _p: (_ for _ in ()).throw(OSError("vlm error")))

    with pytest.raises(SystemExit):
        gorsel.k_denetle(argparse.Namespace(goruntu=str(png), kisi=1, karakter_tur=False, kart=None, film=None, json=True))
    assert unloaded == ["vision-model-test"]

    # k_onayla without --kaynak supersedes stale "otomatik" with "yonetmen"
    film = tmp_path / "film"
    film.mkdir()
    ref = film / "ref.png"
    ref.write_bytes(b"png")
    (film / "continuity.json").write_text(json.dumps({
        "objects": {"gemi": {"description": "ship", "ref": "old.png", "kaynak": "otomatik"}},
    }), encoding="utf-8")
    gorsel.k_onayla(argparse.Namespace(
        film=str(film), dosya=str(ref), karakter=None, mekan=None, nesne="gemi", saat=None, stres=None, kaynak=None,
    ))
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    assert cont["objects"]["gemi"]["kaynak"] == "yonetmen"


def test_kapi_atla_cannot_bypass_bellek(tmp_path):
    film = tmp_path / "f"
    film.mkdir()
    (film / "onaylar.json").write_text(json.dumps({"hat_surumu": "2.9.0", "onaylar": {}, "atlamalar": []}), encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        _kapi.uygula(film, "BELLEK", "MLX-Serve 30.0 GB bellek tutuyor", atla="override denemesi", komut="cekim")
    assert exc.value.code == 3
    onaylar = json.loads((film / "onaylar.json").read_text(encoding="utf-8"))
    assert onaylar["atlamalar"] == []


# --------------------------------------------------------------------------- 3. Hidden/silent mutations
def test_niyet_yaz_fails_closed_on_yorum_hatasi_unless_yedek_taslak(tmp_path):
    film = tmp_path / "f"
    (film / "03_previz").mkdir(parents=True)
    sl_path = film / "03_previz" / "shotlist.json"
    initial = {"shots": [{"id": "sc01_sh01", "notes_tr": "Kalyon ilerler."}]}
    sl_path.write_text(json.dumps(initial), encoding="utf-8")

    def boom(_soz, mevcut=None):
        raise _yorumcu.YorumHatasi("MLX-Serve kapali")

    with pytest.raises(SystemExit) as exc:
        niyet.yaz(film, "sc01_sh01", "Kalyon ilerler.", yorumla=boom)
    assert exc.value.code == 3
    assert json.loads(sl_path.read_text(encoding="utf-8")) == initial

    r = niyet.yaz(film, "sc01_sh01", "Kalyon ilerler.", yorumla=boom, yedek_taslak=True)
    assert r["durum"] == "taslak"
    saved = json.loads(sl_path.read_text(encoding="utf-8"))["shots"][0]
    assert saved["niyet"]["durum"] == "taslak"


def test_niyet_duzelt_alan_marks_en_bayat_and_icerik_ozeti_includes_en(tmp_path):
    film = tmp_path / "f"
    (film / "03_previz").mkdir(parents=True)
    kart_in = {
        "plan_turu": "darbe", "asil_an": "cekic iner", "baslangic": "cekic yukarida",
        "bitis": "civi gomulur", "ses_olayi": "tok vurma", "kesilemez": True,
        "en": {"ozne": "hammer", "hedef": "nail", "eylem": "strikes", "baslangic": "hammer raised", "bitis": "nail driven", "ses": "thud"},
    }
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [{"id": "a"}]}), encoding="utf-8")
    niyet.yaz(film, "a", "Cekic civiye iner.", yorumla=lambda s, mevcut=None: kart_in)
    k0 = _niyet.kart_oku(film, "a")
    h0 = _niyet.icerik_ozeti(k0)
    assert h0 != _niyet.icerik_ozeti({**k0, "en": {**k0["en"], "eylem": "smashes"}})

    niyet.duzelt(film, "a", alan="baslangic", deger="cekic cok yukarida")
    k1 = _niyet.kart_oku(film, "a")
    assert k1.get("en_bayat") is True


def test_sureklilik_negation_guards_and_no_kapsa_phantom_injection():
    assert _sureklilik.eksik_yaratiklar({"characters": {}}, "Bu filmde yaratık yok, canavar yok.") == []
    assert _sureklilik.eksik_yaratiklar({"characters": {}}, "Realistic drama: no monster/creature, no ghost.") == []
    assert _sureklilik.eksik_yaratiklar({"characters": {}}, "No monster or creature appears.") == []
    assert _sureklilik.eksik_yaratiklar({"characters": {}}, "Ormanda bir kurtadam belirir.") == ["werewolf"]

    ham = {
        "characters": [{"id": "hero", "tarif": "young man in dark wool coat", "tur": "insan"}],
        "locations": [{"id": "forest", "tarif": "misty pine forest at night"}],
        "objects": [], "time_of_day": [{"id": "night", "tarif": "moonlit night"}],
        "capture_lock": "35mm", "grade_lock": "neutral", "kacinilacaklar": "", "kacinilacaklar_en": "", "donem": "",
        "gorsel_kurallar": {"bakis_yonu": "", "anatomi": "", "fizik": ""},
        "kurallar_tr": {k: "" for k in _sureklilik.KURALLAR_TR_ALANLARI},
        "plan_baglari": [],
    }
    res = _sureklilik.oner(
        "# Brief\n- Amac: kurtadam filmi", [],
        gonder=lambda _g: {"choices": [{"message": {"content": json.dumps(ham)}}]},
        anlatim="Ormanda bir kurtadam gorunur.",
    )
    assert "werewolf" not in res["oneri"]["characters"]
    assert any("werewolf" in u for u in res["uyarilar"])


def test_sureklilik_aksiyon_mekan_single_word_never_rewrites_narrow_street():
    oneri1 = {"locations": {"old_street": "narrow cobblestone Ottoman street at dusk"}, "objects": {}, "characters": {}}
    assert _sureklilik.aksiyon_mekan_uyumu_duzelt(oneri1, "Bir polis dar sokakta yavasca yurur.", []) == []
    assert "narrow cobblestone" in oneri1["locations"]["old_street"]

    oneri2 = {"locations": {"old_street": "narrow cobblestone street in 1960s Istanbul"}, "objects": {}, "characters": {}}
    assert _sureklilik.aksiyon_mekan_uyumu_duzelt(oneri2, "Eski bir araba sokak kenarinda park halinde durur.", []) == []
    assert "narrow cobblestone" in oneri2["locations"]["old_street"]


def test_sureklilik_tur_kural_insan_era_accurate():
    assert "period-neutral" not in _sureklilik.TUR_KURAL["insan"].lower()
    assert "era" in _sureklilik.TUR_KURAL["insan"].lower()
