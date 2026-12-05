"""Plan listesi sahnelerinin bos alanlarini kayitli kimliklerle zenginlestirme: oneri, dogrulama, uygulama (dolu alana dokunmaz)."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _sahne_zengin as sz  # noqa: E402
import _senaryo  # noqa: E402

CONT = {
    "characters": {"deli_marangoz": {"description": "gaunt man in black aba", "tr": "Deli Marangoz"}},
    "locations": {"galata_sokak": {"description": "wet cobbled alley", "tr": "Galata sokakları"}},
    "time_of_day": {"gece": {"description": "deep night", "tr": "Gece"}},
    "objects": {"fener": {"description": "oil lantern", "tr": "Fener"}},
}


def _film(tmp_path, sahneler, cont=CONT, hikaye=None):
    tmp_path.mkdir(parents=True, exist_ok=True)
    film = tmp_path / "film"
    (film / "02_senaryo").mkdir(parents=True)
    (film / "02_senaryo" / "senaryo.json").write_text(json.dumps({"sahneler": sahneler}), encoding="utf-8")
    (film / "continuity.json").write_text(json.dumps(cont), encoding="utf-8")
    if hikaye is not None:
        (film / "02_senaryo" / "hikaye.json").write_text(json.dumps(hikaye), encoding="utf-8")
    return film


def _sahne(no, olay="Bir olay.", **ek):
    return {"id": f"s{no:02d}", "no": no, "baslik": f"Sahne {no}", "olay": olay, "mekan": "", "saat": "", "karakterler": [], "nesneler": [],
            "ses": {"ortam": "", "muzik": "", "efekt": ""}, "detay": True, "zenginlestirildi": False, "planlar": [f"p{no}"], **ek}


def _yanit(sahneler, bitis="stop"):
    return {"choices": [{"message": {"content": json.dumps({"sahneler": sahneler})}, "finish_reason": bitis}]}


def _oge(sid, **ek):
    return {"id": sid, "mekan": "", "saat": "", "karakterler": [], "nesneler": [], "ses": {"ortam": "", "muzik": "", "efekt": ""}, **ek}


def test_oneri_yalniz_kayitli_kimlikleri_kabul_eder(tmp_path):
    film = _film(tmp_path, [_sahne(1, "Deli Marangoz Galata sokağında yürür.")])
    gonder = lambda g: _yanit([_oge("s01", mekan="galata_sokak", saat="gece", karakterler=["deli_marangoz", "uydurma_kisi"],  # noqa: E731
                                    nesneler=["fener", "yok_nesne"], ses={"ortam": "yağmur", "muzik": "", "efekt": ""})])
    r = sz.oner(film, gonder=gonder)
    s = r["sahneler"]["s01"]
    assert (s["mekan"], s["saat"]) == ("galata_sokak", "gece")
    assert s["karakterler"] == ["deli_marangoz"] and s["nesneler"] == ["fener"]
    assert s["ses"]["ortam"] == "yağmur"
    assert any("uydurma_kisi" in u for u in r["uyarilar"])


def test_buyuk_kucuk_harf_ve_aksan_farki_kimligi_bozmaz_bos_isaretler_yok_sayilir(tmp_path):
    cont = {**CONT, "characters": {"suleyman_reis": {"description": "captain", "tr": "Süleyman Reis"}}}
    film = _film(tmp_path, [_sahne(1)], cont=cont)
    r = sz.oner(film, gonder=lambda g: _yanit([_oge("s01", mekan="[]", saat="  ", karakterler=["Süleyman_Reis"])]))
    s = r["sahneler"]["s01"]
    assert s["karakterler"] == ["suleyman_reis"] and s["mekan"] == "" and s["saat"] == ""
    assert r["uyarilar"] == []


def test_istem_kayitli_kimlikleri_ve_turkce_etiketlerini_icerir(tmp_path):
    film = _film(tmp_path, [_sahne(1)])
    govdeler = []
    sz.oner(film, gonder=lambda g: govdeler.append(g) or _yanit([_oge("s01")]))
    metin = govdeler[0]["messages"][1]["content"]
    assert "galata_sokak" in metin and "Galata sokakları" in metin and "deli_marangoz" in metin


def test_sahneler_parcalar_halinde_istenir(tmp_path, monkeypatch):
    film = _film(tmp_path, [_sahne(i) for i in range(1, 18)])
    # Yerel kucuk modelde parca boyutu 4, sahne basi token 400 (H2)
    monkeypatch.setattr(sz._yorumcu, "hikaye_modeli", lambda m=None: "mlx-community/gemma-4-e4b-it-4bit")
    cagrilar, tokenlar = [], []

    def gonder(g):
        n = json.loads(g["messages"][1]["content"].split("SAHNELER:\n", 1)[1])
        cagrilar.append(len(n))
        tokenlar.append(g["max_tokens"])
        return _yanit([_oge(x["id"]) for x in n])
    r = sz.oner(film, gonder=gonder)
    assert cagrilar == [4, 4, 4, 4, 1] and len(r["sahneler"]) == 17
    assert tokenlar[0] == 400 * 4 + 200

    # Buyuk modelde parca boyutu 8 korunur
    monkeypatch.setattr(sz._yorumcu, "hikaye_modeli", lambda m=None: "mlx-community/Qwen3-Coder-30B-A3B-Instruct-4bit")
    cagrilar2 = []

    def gonder2(g):
        n = json.loads(g["messages"][1]["content"].split("SAHNELER:\n", 1)[1])
        cagrilar2.append(len(n))
        return _yanit([_oge(x["id"]) for x in n])
    r2 = sz.oner(film, gonder=gonder2)
    assert cagrilar2 == [8, 8, 1] and len(r2["sahneler"]) == 17


def test_kesilmede_parca_yariya_inip_yeniden_dener(tmp_path, monkeypatch):
    monkeypatch.setattr(sz._yorumcu, "hikaye_modeli", lambda m=None: "mlx-community/gemma-4-e4b-it-4bit")
    film = _film(tmp_path, [_sahne(i) for i in range(1, 5)])
    cagrilar = []

    def gonder(g):
        n = json.loads(g["messages"][1]["content"].split("SAHNELER:\n", 1)[1])
        cagrilar.append(len(n))
        if len(n) > 2:
            return _yanit([], "length")
        return _yanit([_oge(x["id"], mekan="galata_sokak") for x in n])

    r = sz.oner(film, gonder=gonder)
    assert cagrilar == [4, 2, 2]
    assert sorted(r["sahneler"]) == ["s01", "s02", "s03", "s04"]
    assert all(s["mekan"] == "galata_sokak" for s in r["sahneler"].values())


def test_kesilmede_cift_bolme_ve_byok_buyuk_butce(tmp_path, monkeypatch):
    monkeypatch.setattr(sz._yorumcu, "hikaye_modeli", lambda m=None: "mlx-community/gemma-4-e4b-it-4bit")
    film = _film(tmp_path, [_sahne(i) for i in range(1, 5)])
    cagrilar = []

    def gonder(g):
        n = json.loads(g["messages"][1]["content"].split("SAHNELER:\n", 1)[1])
        cagrilar.append(len(n))
        if len(n) > 1:
            return _yanit([], "length")
        return _yanit([_oge(x["id"]) for x in n])

    r = sz.oner(film, gonder=gonder)
    assert cagrilar == [4, 2, 1, 1, 2, 1, 1] and len(r["sahneler"]) == 4

    monkeypatch.setenv("FF_PROMPT_BASE_URL", "https://ornek.invalid/v1")
    monkeypatch.setenv("FF_PROMPT_API_KEY", "sahte")
    monkeypatch.setenv("FF_PROMPT_MODEL", "ornek/buyuk")
    monkeypatch.setattr(sz._yorumcu, "hikaye_uc", lambda: sz._prompt_saglayici.ayar())
    assert sz.butce_sec() == (sz.PARCA, sz.MAX_TOKEN_SAHNE_BUYUK)


def test_kimlik_yoksa_acik_hata(tmp_path):
    film = _film(tmp_path, [_sahne(1)], cont={"characters": {}, "locations": {}, "time_of_day": {}, "objects": {}})
    with pytest.raises(sz.ZenginHatasi) as e:
        sz.oner(film, gonder=lambda g: _yanit([]))
    assert e.value.kod == 422 and e.value.mesaj == "Önce Görsel dünya > Kadro ve mekânlar bölümünde kimlikleri kabul edin; ayrıntı kayıtlı kimliklerle yazılır."


def test_kesilen_yanit_durust_hata(tmp_path):
    film = _film(tmp_path, [_sahne(1)])
    with pytest.raises(sz.ZenginHatasi) as e:
        sz.oner(film, gonder=lambda g: _yanit([], "length"))
    assert e.value.kod == 502 and "kesildi" in e.value.mesaj


def test_uygula_yalniz_bos_alanlari_doldurur_ve_isaretler(tmp_path):
    film = _film(tmp_path, [_sahne(1, mekan="elle_mekan", karakterler=["yonetmen_secti"]), _sahne(2)])
    oneri = {"s01": {"mekan": "galata_sokak", "saat": "gece", "karakterler": ["deli_marangoz"], "nesneler": ["fener"],
                     "ses": {"ortam": "yağmur", "muzik": "", "efekt": ""}}, "s02": {"mekan": "galata_sokak", "saat": "", "karakterler": [], "nesneler": [],
                                                                                    "ses": {"ortam": "", "muzik": "", "efekt": ""}}}
    r = sz.uygula(film, oneri)
    s1, s2 = _senaryo.yukle(film)["sahneler"]
    assert s1["mekan"] == "elle_mekan" and s1["karakterler"] == ["yonetmen_secti"]     # dolu alana dokunulmaz
    assert (s1["saat"], s1["nesneler"], s1["ses"]["ortam"]) == ("gece", ["fener"], "yağmur")
    assert s2["mekan"] == "galata_sokak"
    assert s1["zenginlestirildi"] is True and s2["zenginlestirildi"] is True
    assert r["guncellenen"] == ["s01", "s02"] and _senaryo.yedekler(_senaryo.yol(film))


def test_onayli_senaryoya_dokunmaz(tmp_path):
    film = _film(tmp_path, [_sahne(1)], hikaye={"senaryo": {"onay": {"not": "tamam"}}})
    with pytest.raises(sz.ZenginHatasi) as e:
        sz.uygula(film, {"s01": {"mekan": "galata_sokak", "saat": "", "karakterler": [], "nesneler": [], "ses": {"ortam": "", "muzik": "", "efekt": ""}}})
    assert e.value.kod == 409
    assert _senaryo.yukle(film)["sahneler"][0]["mekan"] == ""


def test_zaten_zenginlestirilen_sahne_atlanir(tmp_path):
    film = _film(tmp_path, [_sahne(1, zenginlestirildi=True), _sahne(2)])
    cagrilar = []
    sz.oner(film, gonder=lambda g: cagrilar.append(g) or _yanit([_oge("s02")]))
    assert "s01" not in cagrilar[0]["messages"][1]["content"].split("SAHNELER:\n", 1)[1]
