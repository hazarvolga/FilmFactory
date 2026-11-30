"""B16 dramaturji yuvasi: paket listesi, lint uyarilari, baglanti entegrasyonu, paket yokken sifir degisiklik."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _dramaturji_yuvasi as dy  # noqa: E402
import _gramer  # noqa: E402
import _senaryo  # noqa: E402
import hikaye  # noqa: E402


def _s(no, sure, olay="Kahve dokulur.", soz="", karakter=True, **ek):
    return {"id": f"s{no:02d}", "no": no, "sure_sn": sure, "olay": olay, "ozet": olay,
            "replik": [{"kim": "a", "soz": soz}] if soz else [], "karakterler": ["ayse"] if karakter else [],
            "ses": {"ortam": "cafe", "muzik": "", "efekt": ""}, **ek}


def _kodlar(u):
    return {x.split(":")[0] for x in u}


def test_paket_listesi_ve_bilinmeyen_ayiklanir():
    ids = {p["id"] for p in dy.paketler()}
    assert {"film-3-perde", "reklam-av", "dikey-9-16", "ai-seffaflik"} <= ids
    assert dy.secili({"dramaturji_paket": ["reklam-av", "yok", "reklam-av"]}) == ["reklam-av"]
    assert dy.coz(["reklam-av"]) == ["reklam-av", "ai-seffaflik"]


def test_saniye_kelime_ihlali_uyarir():
    soz = " ".join(["kelime"] * 40)   # 10 sn icin tavan 28
    v = {"dramaturji_paket": ["reklam-av"], "sahneler": [_s(1, 10, soz=soz)]}
    assert "REKLAM_SURE_KELIME" in _kodlar(_gramer.ek_dramaturji_uyarilari(v))
    v["sahneler"][0]["replik"][0]["soz"] = "kisa soz"
    assert "REKLAM_SURE_KELIME" not in _kodlar(_gramer.ek_dramaturji_uyarilari(v))


def test_abcd_eksik_reklam_modunda():
    v = {"dramaturji_paket": ["reklam-av"], "dramaturji_ayar": {"marka": "Kahvem"},
         "sahneler": [_s(1, 6), _s(2, 6, karakter=False)]}
    m = " ".join(_gramer.ek_dramaturji_uyarilari(v))
    assert "B (Branding)" in m and "D (Direction)" in m
    v2 = {"dramaturji_paket": ["reklam-av"], "dramaturji_ayar": {"marka": "Kahvem", "cta": "kahvem.com"},
          "sahneler": [_s(1, 4, olay="Kahvem fincani dolar."), _s(2, 6)]}
    assert "REKLAM_ABCD_EKSIK" not in _kodlar(_gramer.ek_dramaturji_uyarilari(v2))


def test_dikey_9_16_kurallari():
    v = {"dramaturji_paket": ["dikey-9-16"], "dramaturji_ayar": {"format": "16:9"},
         "sahneler": [_s(1, 10, soz="merhaba"), _s(2, 60)]}
    k = _kodlar(_gramer.ek_dramaturji_uyarilari(v))
    assert {"DIKEY_ORAN", "DIKEY_KANCA", "DIKEY_SURE", "DIKEY_ALTYAZI", "DIKEY_GUVENLI_ALAN"} <= k


def test_ai_kapisi_hicbir_seyi_otomatik_gecmez():
    v = {"dramaturji_paket": ["reklam-av"], "sahneler": [_s(1, 5)]}
    assert "AI_BEYAN_YOK" in _kodlar(_gramer.ek_dramaturji_uyarilari(v))
    v["dramaturji_ayar"] = {"ai_kullanimi": True}
    k = _kodlar(_gramer.ek_dramaturji_uyarilari(v))
    assert {"AI_ETIKET_ONAYSIZ", "AI_TELIF_ONAYSIZ"} <= k
    assert "dramaturji_ayar" in v and "ai_etiket_onay" not in v["dramaturji_ayar"]   # modul onay yazmaz
    v["dramaturji_ayar"].update(ai_etiket_onay=True, telif_onay=True)
    assert not _kodlar(_gramer.ek_dramaturji_uyarilari(v)) & {"AI_ETIKET_ONAYSIZ", "AI_TELIF_ONAYSIZ"}


def _film(tmp_path, monkeypatch, veri):
    film = tmp_path / "film"
    (film / "02_senaryo").mkdir(parents=True, exist_ok=True)
    (film / "02_senaryo" / "senaryo.json").write_text(json.dumps(veri), encoding="utf-8")
    monkeypatch.setattr(hikaye._ortak, "film_yolu", lambda f: film)
    return film


def test_baglanti_entegrasyonu_ve_paket_yoksa_degisim_yok(tmp_path, monkeypatch):
    sahneler = [_s(1, 10, soz=" ".join(["k"] * 60))]
    film = _film(tmp_path, monkeypatch, {"sahneler": sahneler})
    assert "dramaturji_uyarilari" not in _senaryo.baglanti(film)
    film = _film(tmp_path, monkeypatch, {"sahneler": sahneler, "dramaturji_paket": ["reklam-av"]})
    b = _senaryo.baglanti(film)
    assert any(u.startswith("REKLAM_SURE_KELIME") for u in b["dramaturji_uyarilari"])


def test_cli_paketler_ve_denetle_kaydet(tmp_path, monkeypatch, capsys):
    film = _film(tmp_path, monkeypatch, {"sahneler": [_s(1, 5)]})
    hikaye.main(["paketler", "--json"])
    assert any(p["id"] == "reklam-av" for p in json.loads(capsys.readouterr().out))
    hikaye.main(["denetle", "f", "--paket", "reklam-av", "--ayar", "marka=Kahvem", "--kaydet", "--json"])
    cikti = json.loads(capsys.readouterr().out)
    assert cikti["uyarilar"] and "ai-seffaflik" in cikti["paketler"]
    kayit = json.loads((film / "02_senaryo" / "senaryo.json").read_text())
    assert kayit["dramaturji_paket"] == ["reklam-av"] and kayit["dramaturji_ayar"]["marka"] == "Kahvem"
    assert "ai_etiket_onay" not in kayit["dramaturji_ayar"]


def test_prompt_eki_ve_sahne_ek():
    assert dy.sahne_ek({}) == {} and dy.prompt_eki({}) == ""
    ek = dy.sahne_ek({"dramaturji_paket": ["reklam-av"]})
    assert ek["paket"] == ["reklam-av"] and "ABCD" in dy.prompt_eki(ek)


def test_sahne_detay_promptuna_paket_girer_paket_yokken_ayni(monkeypatch):
    yakalanan = []

    def sahte(mesajlar, sema, ad, gonder, n):
        yakalanan.append(mesajlar[-1]["content"])
        return {"yeni_oneriler": []}, "m"
    monkeypatch.setattr(_senaryo, "_model", sahte)
    monkeypatch.setattr(_senaryo, "temizle_sahne", lambda d, ids, gecis=2: {"detay": True, "yeni_oneriler": []})
    monkeypatch.setattr(_senaryo._gramer, "sahne_derinlik_eksikleri", lambda s: [])
    ids = {"mekan": [], "saat": [], "karakterler": [], "nesneler": []}
    s = {"no": 1, "baslik": "b", "ozet": "o"}
    _senaryo.sahne_detay_uret(s, [s], "sin", "", ids, "")
    _senaryo.sahne_detay_uret({**s, "dramaturji_ek": dy.sahne_ek({"dramaturji_paket": ["dikey-9-16"]})}, [s], "sin", "", ids, "")
    assert "DRAMATURJI" not in yakalanan[0] and "Dikey 9:16" in yakalanan[1]
    assert yakalanan[1].startswith(yakalanan[0])
