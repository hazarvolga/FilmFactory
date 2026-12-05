"""FilmFactory MCP Server birim testleri (HTTP mock + araç şema kontrolü)."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

import pytest

MCP_PATH = Path(__file__).resolve().parents[1] / "filmfactory_mcp.py"


def _load_mod():
    spec = importlib.util.spec_from_file_location("filmfactory_mcp", MCP_PATH)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_mcp_tools_registered():
    mod = _load_mod()
    tools = {t.name for t in mod.mcp._tool_manager.list_tools()}
    expected = {
        "filmfactory_saglik",
        "filmfactory_ram_bosalt",
        "film_listele",
        "film_olustur",
        "film_durum",
        "brief_anlatim_yaz",
        "hikaye_durum",
        "hikaye_uret",
        "kadro_listele",
        "kadro_onizleme_onizle",
        "kadro_onizleme_uret",
        "kadro_3d_glb_uret",
        "kadro_kilitle",
        "storyboard_durum",
        "kod_render_onizle",
        "kod_render_baslat",
        "kurgu_ve_master_durum",
        "is_durumu",
    }
    assert expected.issubset(tools)


def test_kadro_3d_glb_uret_forwards_payload(monkeypatch: pytest.MonkeyPatch):
    mod = _load_mod()
    calls: list[tuple[str, str, Any]] = []

    def fake_api(method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        calls.append((method, path, kwargs.get("json_body")))
        return {"ok": True, "job_id": "abc123"}

    monkeypatch.setattr(mod, "_api", fake_api)
    out = mod.kadro_3d_glb_uret("yozgatli-zombikler", "objects", "yozgat_saat_kulesi")
    assert out == {"ok": True, "job_id": "abc123"}
    assert calls == [
        ("POST", "/api/projects/yozgatli-zombikler/cast/object-glb", {"name": "yozgat_saat_kulesi", "group": "objects"})
    ]


def test_is_durumu_filters_by_job_id(monkeypatch: pytest.MonkeyPatch):
    mod = _load_mod()
    monkeypatch.setattr(
        mod,
        "_api",
        lambda *_a, **_k: {"jobs": [{"job_id": "j1", "status": "done"}, {"job_id": "j2", "status": "running"}]},
    )
    res = mod.is_durumu("j2")
    assert res == {"found": True, "job": {"job_id": "j2", "status": "running"}}


# --- Otomatik pilot ve GLB yukleme araclari ---------------------------------

OTO_ARACLARI = {"oto_durum", "oto_baslat", "oto_adim", "oto_durdur", "kadro_glb_yukle"}


def _kayitli_api(mod, monkeypatch: pytest.MonkeyPatch, yanit: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []

    def fake_api(method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        calls.append({"method": method, "path": path, **kwargs})
        return yanit if yanit is not None else {"ok": True}

    monkeypatch.setattr(mod, "_api", fake_api)
    return calls


def test_oto_ve_glb_araclari_kayitli():
    mod = _load_mod()
    tools = {t.name for t in mod.mcp._tool_manager.list_tools()}
    assert OTO_ARACLARI.issubset(tools)


def test_oto_durum_dogru_yolu_cagirir(monkeypatch: pytest.MonkeyPatch):
    mod = _load_mod()
    calls = _kayitli_api(mod, monkeypatch, {"durum": "hazir"})
    assert mod.oto_durum("meridian-tower-bim") == {"durum": "hazir"}
    assert calls[0]["method"] == "GET"
    assert calls[0]["path"] == "/api/projects/meridian-tower-bim/oto"


def test_oto_baslat_varsayilan_govde(monkeypatch: pytest.MonkeyPatch):
    mod = _load_mod()
    calls = _kayitli_api(mod, monkeypatch)
    mod.oto_baslat("film-x")
    assert calls[0]["method"] == "POST"
    assert calls[0]["path"] == "/api/projects/film-x/oto/start"
    assert calls[0]["json_body"] == {
        "durak": 1, "dry_run": False, "katman": "taslak", "adim": None, "boyut": "1920x1080",
    }
    assert calls[0]["timeout"] == 60.0


def test_oto_baslat_parametreleri_iletir(monkeypatch: pytest.MonkeyPatch):
    mod = _load_mod()
    calls = _kayitli_api(mod, monkeypatch)
    mod.oto_baslat("film-x", durak=2, dry_run=True, katman="kilit", adim=6, boyut="3840x2160")
    assert calls[0]["json_body"] == {
        "durak": 2, "dry_run": True, "katman": "kilit", "adim": 6, "boyut": "3840x2160",
    }


def test_oto_adim_govdesi_ve_not(monkeypatch: pytest.MonkeyPatch):
    mod = _load_mod()
    calls = _kayitli_api(mod, monkeypatch)
    mod.oto_adim("film-x")
    mod.oto_adim("film-x", onayla=False, not_="kamera daha yavas")
    assert calls[0]["method"] == "POST"
    assert calls[0]["path"] == "/api/projects/film-x/oto/step"
    # Varsayilan onay YOK: yonetmenin acik onayi olmadan oto adim onaylamaz.
    assert calls[0]["json_body"] == {"onayla": False, "not_": ""}
    assert calls[0]["timeout"] == 60.0
    assert calls[1]["json_body"] == {"onayla": False, "not_": "kamera daha yavas"}


def test_oto_durdur_dogru_yolu_cagirir(monkeypatch: pytest.MonkeyPatch):
    mod = _load_mod()
    calls = _kayitli_api(mod, monkeypatch)
    mod.oto_durdur("film-x")
    assert (calls[0]["method"], calls[0]["path"]) == ("POST", "/api/projects/film-x/oto/stop")


def test_kadro_glb_yukle_ham_bayt_gonderir(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    mod = _load_mod()
    veri = b"glTF" + b"\x02\x00\x00\x00" + b"\x00" * 32
    dosya = tmp_path / "kule.glb"
    dosya.write_bytes(veri)
    calls = _kayitli_api(mod, monkeypatch, {"ok": True, "bytes": len(veri)})
    out = mod.kadro_glb_yukle("film-x", "locations", "meridian_tower", str(dosya))
    assert out == {"ok": True, "bytes": len(veri)}
    c = calls[0]
    assert (c["method"], c["path"]) == ("POST", "/api/projects/film-x/cast/upload-glb")
    assert c["params"] == {"group": "locations", "name": "meridian_tower"}
    assert c["content"] == veri
    assert c["headers"] == {"Content-Type": "model/gltf-binary"}
    assert c["timeout"] == 120.0
    assert c.get("json_body") is None


@pytest.mark.parametrize("ad", ["Meridian", "meridian-tower", "kule 1", "", "a" * 41, "çatı"])
def test_kadro_glb_yukle_gecersiz_adi_reddeder(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, ad: str):
    mod = _load_mod()
    dosya = tmp_path / "k.glb"
    dosya.write_bytes(b"glTF" + b"\x00" * 32)
    calls = _kayitli_api(mod, monkeypatch)
    with pytest.raises(ValueError, match="Ad"):
        mod.kadro_glb_yukle("film-x", "locations", ad, str(dosya))
    assert calls == []


def test_kadro_glb_yukle_35mb_ustunu_reddeder(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    mod = _load_mod()
    dosya = tmp_path / "buyuk.glb"
    with dosya.open("wb") as f:
        f.write(b"glTF")
        f.truncate(mod.MAX_GLB_BAYT + 1)
    calls = _kayitli_api(mod, monkeypatch)
    with pytest.raises(ValueError, match="35 MB"):
        mod.kadro_glb_yukle("film-x", "locations", "kule", str(dosya))
    assert calls == []


def test_kadro_glb_yukle_tam_35mb_kabul(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    mod = _load_mod()
    dosya = tmp_path / "sinir.glb"
    with dosya.open("wb") as f:
        f.write(b"glTF")
        f.truncate(mod.MAX_GLB_BAYT)
    calls = _kayitli_api(mod, monkeypatch)
    mod.kadro_glb_yukle("film-x", "objects", "kule", str(dosya))
    assert len(calls[0]["content"]) == 35 * 1024 * 1024


def test_kadro_glb_yukle_eksik_dosya_ve_bozuk_baslik(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    mod = _load_mod()
    calls = _kayitli_api(mod, monkeypatch)
    with pytest.raises(ValueError, match="bulunamadı"):
        mod.kadro_glb_yukle("film-x", "locations", "kule", str(tmp_path / "yok.glb"))
    bozuk = tmp_path / "bozuk.glb"
    bozuk.write_bytes(b"NOPE" + b"\x00" * 32)
    with pytest.raises(ValueError, match="glTF"):
        mod.kadro_glb_yukle("film-x", "locations", "kule", str(bozuk))
    assert calls == []


class _SahteYanit:
    status_code = 200

    def json(self) -> dict[str, Any]:
        return {"ok": True}


def _sahte_istemci(kayit: list[dict[str, Any]]):
    class _Istemci:
        def __init__(self, **_kw: Any) -> None:
            pass

        def __enter__(self) -> _Istemci:  # noqa: PYI034
            return self

        def __exit__(self, *_a: object) -> None:
            return None

        def request(self, method: str, url: str, **kwargs: Any) -> _SahteYanit:
            kayit.append({"method": method, "url": url, **kwargs})
            return _SahteYanit()

    return _Istemci


def test_api_content_ve_headers_iletir(monkeypatch: pytest.MonkeyPatch):
    mod = _load_mod()
    kayit: list[dict[str, Any]] = []
    monkeypatch.setattr(mod.httpx, "Client", _sahte_istemci(kayit))
    mod._api("POST", "/api/x", params={"a": 1}, content=b"abc", headers={"Content-Type": "model/gltf-binary"})
    assert kayit[0]["content"] == b"abc"
    assert kayit[0]["headers"] == {"Content-Type": "model/gltf-binary"}
    assert kayit[0]["params"] == {"a": 1}
    assert kayit[0]["json"] is None


def test_api_eski_cagrilar_bozulmaz(monkeypatch: pytest.MonkeyPatch):
    mod = _load_mod()
    kayit: list[dict[str, Any]] = []
    monkeypatch.setattr(mod.httpx, "Client", _sahte_istemci(kayit))
    assert mod._api("POST", "/api/x", json_body={"k": 1}) == {"ok": True}
    assert kayit[0]["json"] == {"k": 1}
    assert kayit[0]["content"] is None
    assert kayit[0]["headers"] is None


# --- Kod sablon adlari sunucuyla ayni olmali ---------------------------------

GERCEK_SABLONLAR = {"pafta", "baslik", "veri", "jenerik", "mimari", "sahne3d"}


def _arac_enum(mod, arac: str, alan: str) -> set[str]:
    t = next(t for t in mod.mcp._tool_manager.list_tools() if t.name == arac)
    sema = t.parameters["properties"][alan]
    secenekler = sema.get("enum") or next(s["enum"] for s in sema["anyOf"] if "enum" in s)
    return set(secenekler)


def test_kod_sablon_adlari_sunucunun_kabul_ettikleriyle_ayni():
    mod = _load_mod()
    assert _arac_enum(mod, "plan_ayarla", "kod_sablon") == GERCEK_SABLONLAR
    assert _arac_enum(mod, "kod_render_baslat", "sablon") == GERCEK_SABLONLAR


# --- Kod render: tek plan ve yazi bindirmesi ---------------------------------

def test_kod_render_onizle_dry_run_gonderir_ve_belirteci_dondurur(monkeypatch: pytest.MonkeyPatch):
    mod = _load_mod()
    yanit = {"dry_run": True, "ok": True, "confirm_token": "tok-1", "estimate": "CPU", "plan": "sc01_sh01",
             "stdout": "uzun cikti", "stderr": ""}
    calls = _kayitli_api(mod, monkeypatch, yanit)
    sonuc = mod.kod_render_onizle("film-x", "sc01_sh01")
    assert calls[0]["method"] == "POST" and calls[0]["path"] == "/api/projects/film-x/kod/render"
    govde = calls[0]["json_body"]
    assert govde["dry_run"] is True and "confirm_token" not in govde
    assert govde["plan"] == "sc01_sh01"
    assert "shot_id" not in govde          # sunucu bu alani yok sayip TUM planlari render ediyordu
    assert govde["sablon"] == "sahne3d" and govde["seviye"] == "1080p"
    assert sonuc["confirm_token"] == "tok-1" and sonuc["estimate"] == "CPU"


def test_kod_render_baslat_govdesi_onizlemeyle_birebir_ayni(monkeypatch: pytest.MonkeyPatch):
    mod = _load_mod()
    for kw in ({}, {"yazi": True}, {"sablon": "pafta", "seviye": "4k"}):
        calls = _kayitli_api(mod, monkeypatch, {"ok": True, "confirm_token": "tok-1", "estimate": "x"})
        mod.kod_render_onizle("film-x", "sc01_sh01", **kw)
        mod.kod_render_baslat("film-x", "sc01_sh01", confirm_token="tok-1", **kw)
        onizleme, gercek = calls[0]["json_body"], calls[1]["json_body"]
        assert gercek["dry_run"] is False and gercek["confirm_token"] == "tok-1"
        ortak = {k: v for k, v in gercek.items() if k not in ("dry_run", "confirm_token")}
        assert ortak == {k: v for k, v in onizleme.items() if k not in ("dry_run", "confirm_token")}
        assert set(gercek) == set(onizleme) | {"confirm_token"}


def test_kod_render_baslat_belirtecsiz_cagri_yapmaz(monkeypatch: pytest.MonkeyPatch):
    mod = _load_mod()
    calls = _kayitli_api(mod, monkeypatch)
    for bos in ("", "   "):
        with pytest.raises(ValueError):
            mod.kod_render_baslat("film-x", "sc01_sh01", confirm_token=bos)
    assert calls == []
    import inspect
    assert inspect.signature(mod.kod_render_baslat).parameters["confirm_token"].default is inspect.Parameter.empty


def test_kod_render_baslat_yazi_bindirmesi(monkeypatch: pytest.MonkeyPatch):
    mod = _load_mod()
    calls = _kayitli_api(mod, monkeypatch)
    mod.kod_render_baslat("film-x", "sc01_sh01", confirm_token="tok-1", yazi=True)
    govde = calls[0]["json_body"]
    assert govde["plan"] == "sc01_sh01" and govde["yazi"] is True
    assert "sablon" not in govde           # yazi bindirmesi kendi yerlesimini kullanir


def test_kod_render_araclari_onayi_ajana_birakmaz():
    mod = _load_mod()
    for fn in (mod.kod_render_onizle, mod.kod_render_baslat):
        assert "onayı ajan vermez" in fn.__doc__


def test_plan_ayarla_yazi_gonderir(monkeypatch: pytest.MonkeyPatch):
    mod = _load_mod()
    calls = _kayitli_api(mod, monkeypatch)
    mod.plan_ayarla("film-x", "sc01_sh01", yazi={"baslik": "4D", "alt": "Zaman", "konum": "sag"})
    assert calls[0]["json_body"] == {"yazi": {"baslik": "4D", "alt": "Zaman", "konum": "sag"}}


def test_plan_ayarla_sure_gonderir(monkeypatch: pytest.MonkeyPatch):
    mod = _load_mod()
    calls = _kayitli_api(mod, monkeypatch)
    mod.plan_ayarla("film-x", "sc01_sh01", sure_s=7)
    assert calls[0]["json_body"] == {"duration_s": 7}


def test_hikaye_uret_sahneler_yaz_cue_uygula_ve_senaryo_timeout(monkeypatch: pytest.MonkeyPatch):
    mod = _load_mod()
    calls = _kayitli_api(mod, monkeypatch)

    mod.hikaye_uret("film-x", "sahneler", yeniden=True)
    mod.hikaye_uret("film-x", "senaryo", yeniden=False)
    mod.hikaye_uret("film-x", "plan-taslagi", yaz=False)
    mod.hikaye_uret("film-x", "ses-taslagi", yaz=True, cue_uygula=True)

    assert calls[0]["path"] == "/api/projects/film-x/story/sahneler"
    assert calls[0]["json_body"] == {"yeniden": True}
    assert calls[0]["timeout"] == 240.0

    assert calls[1]["path"] == "/api/projects/film-x/story/senaryo"
    assert calls[1]["json_body"] == {"yeniden": False}
    assert calls[1]["timeout"] == 1200.0

    assert calls[2]["path"] == "/api/projects/film-x/story/plan-taslagi"
    assert calls[2]["json_body"] == {"yaz": False}

    assert calls[3]["path"] == "/api/projects/film-x/story/ses-taslagi"
    assert calls[3]["json_body"] == {"yaz": True, "cue_uygula": True}



# --- Dalga B10 araclari ------------------------------------------------------

B10_ARACLARI = {
    "look_dna_getir", "look_dna_kilitle", "kurtarma_plani", "pickup_listele", "pickup_ekle",
    "pickup_guncelle", "kapilar_raporu", "blender_set_kur", "blender_sahne_kur",
    "polyhaven_ara", "polyhaven_ice_aktar",
}


def test_b10_araclari_kayitli():
    mod = _load_mod()
    tools = {t.name for t in mod.mcp._tool_manager.list_tools()}
    assert B10_ARACLARI.issubset(tools)


def test_b10_gpu_araclari_onay_ve_ram_uyarir():
    mod = _load_mod()
    for fn in (mod.blender_set_kur, mod.blender_sahne_kur):
        assert "yönetmenden onay" in fn.__doc__
        assert "RAM" in fn.__doc__


def test_look_dna_getir_ve_kilitle(monkeypatch: pytest.MonkeyPatch):
    mod = _load_mod()
    calls = _kayitli_api(mod, monkeypatch)
    mod.look_dna_getir("f")
    mod.look_dna_kilitle("f", "tamam")
    assert (calls[0]["method"], calls[0]["path"]) == ("GET", "/api/projects/f/look-dna")
    assert (calls[1]["method"], calls[1]["path"]) == ("POST", "/api/projects/f/look-dna/lock")
    assert calls[1]["json_body"] == {"not_": "tamam"}


def test_kurtarma_plani_govde(monkeypatch: pytest.MonkeyPatch):
    mod = _load_mod()
    calls = _kayitli_api(mod, monkeypatch)
    mod.kurtarma_plani("f", "P01", "anatomi", 2)
    assert calls[0]["path"] == "/api/projects/f/kurtarma/plan"
    assert calls[0]["json_body"] == {"shot_id": "P01", "hata_sinifi": "anatomi", "deneme_no": 2}


def test_pickup_araclari(monkeypatch: pytest.MonkeyPatch):
    mod = _load_mod()
    calls = _kayitli_api(mod, monkeypatch)
    mod.pickup_listele("f")
    mod.pickup_listele("f", "bekliyor")
    mod.pickup_ekle("f", "P01", "cutaway", "ritim")
    mod.pickup_guncelle("f", "pk1", "cekildi")
    assert (calls[0]["method"], calls[0]["path"], calls[0]["params"]) == ("GET", "/api/projects/f/pickup", None)
    assert calls[1]["params"] == {"durum": "bekliyor"}
    assert calls[2]["method"] == "POST"
    assert calls[2]["json_body"] == {
        "kaynak_shot": "P01", "coverage_turu": "cutaway", "gerekce": "ritim",
        "oncelik": "onemli", "hedef_sure_s": 3.0,
    }
    assert (calls[3]["method"], calls[3]["path"]) == ("PUT", "/api/projects/f/pickup/pk1")
    assert calls[3]["json_body"] == {"durum": "cekildi"}


def test_kapilar_raporu(monkeypatch: pytest.MonkeyPatch):
    mod = _load_mod()
    calls = _kayitli_api(mod, monkeypatch)
    mod.kapilar_raporu("f")
    assert (calls[0]["method"], calls[0]["path"]) == ("GET", "/api/projects/f/kapilar")


def test_blender_araclari_yollar(monkeypatch: pytest.MonkeyPatch):
    mod = _load_mod()
    calls = _kayitli_api(mod, monkeypatch)
    mod.blender_set_kur("f", "loc1")
    mod.blender_sahne_kur("f", "P02")
    assert (calls[0]["method"], calls[0]["path"]) == ("POST", "/api/projects/f/locations/loc1/blender-set")
    assert (calls[1]["method"], calls[1]["path"]) == ("POST", "/api/projects/f/shots/P02/blender-scene")


def test_polyhaven_ara_ve_ice_aktar(monkeypatch: pytest.MonkeyPatch):
    mod = _load_mod()
    calls = _kayitli_api(mod, monkeypatch)
    mod.polyhaven_ara("texture", "wood", limit=5)
    mod.polyhaven_ice_aktar("f", "kloofendal", cozunurluk="4k")
    assert (calls[0]["method"], calls[0]["path"]) == ("GET", "/api/polyhaven/search")
    assert calls[0]["params"] == {"tur": "texture", "sorgu": "wood", "kategori": "", "limit": 5}
    assert (calls[1]["method"], calls[1]["path"]) == ("POST", "/api/projects/f/polyhaven/import")
    assert calls[1]["json_body"] == {"asset_id": "kloofendal", "tur": "hdri", "cozunurluk": "4k"}


def test_plan_ayarla_gecis_gonderir(monkeypatch: pytest.MonkeyPatch):
    mod = _load_mod()
    calls = _kayitli_api(mod, monkeypatch)
    mod.plan_ayarla("film-x", "sc01_sh02", gecis="kesme")
    assert calls[0]["json_body"] == {"gecis": "kesme"}


def test_oto_adim_onayla_notsuz_notu_oldugu_gibi_iletir(monkeypatch: pytest.MonkeyPatch):
    # Arac not UYDURMAZ: bos not oldugu gibi gider; reddi sunucu/CLI yapar (bkz. gui test_oto_step_notsuz_onay_ekran_notu_almaz).
    mod = _load_mod()
    calls = _kayitli_api(mod, monkeypatch)
    mod.oto_adim("film-x", onayla=True)
    assert calls[0]["json_body"] == {"onayla": True, "not_": ""}


def test_hikaye_sekans_paketi_lists_or_fetches_shard(monkeypatch: pytest.MonkeyPatch):
    mod = _load_mod()
    calls: list[tuple[str, str]] = []

    def fake_api(method: str, path: str, **kwargs: Any) -> Any:
        calls.append((method, path))
        return {"ok": True}

    monkeypatch.setattr(mod, "_api", fake_api)
    mod.hikaye_sekans_paketi("amat")
    mod.hikaye_sekans_paketi("amat", "SEQ-IIA")
    mod.film_tamamlanma("amat")
    assert calls == [
        ("GET", "/api/projects/amat/story/sequences"),
        ("GET", "/api/projects/amat/story/sequences/SEQ-IIA/shard"),
        ("GET", "/api/projects/amat/story/completion"),
    ]


def test_hikaye_sekans_paketi_rejects_bad_sequence_id(monkeypatch: pytest.MonkeyPatch):
    mod = _load_mod()
    monkeypatch.setattr(mod, "_api", lambda *a, **k: pytest.fail("API cagrilmamali"))
    with pytest.raises(ValueError):
        mod.hikaye_sekans_paketi("amat", "../../system/doctor")


# --- Kadro onizleme: dry-run + belirtec (Faz E4) -----------------------------

def test_kadro_onizleme_onizle_dry_run_gonderir(monkeypatch: pytest.MonkeyPatch):
    mod = _load_mod()
    yanit = {"dry_run": True, "ok": True, "en": "old captain", "confirm_token": "tok-1", "estimate": "2 x 30-60 sn",
             "estimated_minutes": 2, "argv_ozeti": {"aday": 2}, "ram_preflight": {"available_gb": 30}}
    calls = _kayitli_api(mod, monkeypatch, yanit)
    sonuc = mod.kadro_onizleme_onizle("film-x", "characters", "kaptan", tr="yasli kaptan", aday=9)
    assert calls[0]["method"] == "POST" and calls[0]["path"] == "/api/projects/film-x/cast/characters/kaptan/preview"
    govde = calls[0]["json_body"]
    assert govde["dry_run"] is True and "confirm_token" not in govde
    assert govde["tr"] == "yasli kaptan" and govde["aday"] == 4
    assert sonuc["confirm_token"] == "tok-1" and sonuc["en"] == "old captain"


def test_kadro_onizleme_uret_belirtecsiz_reddeder(monkeypatch: pytest.MonkeyPatch):
    mod = _load_mod()
    calls = _kayitli_api(mod, monkeypatch)
    for bos in ("", "   "):
        with pytest.raises(ValueError):
            mod.kadro_onizleme_uret("film-x", "characters", "kaptan", en="old captain", confirm_token=bos)
    with pytest.raises(ValueError):
        mod.kadro_onizleme_uret("film-x", "characters", "kaptan", en="  ", confirm_token="tok-1")
    assert calls == []
    import inspect
    assert inspect.signature(mod.kadro_onizleme_uret).parameters["confirm_token"].default is inspect.Parameter.empty


def test_kadro_onizleme_uret_belirteci_ve_en_gonderir(monkeypatch: pytest.MonkeyPatch):
    mod = _load_mod()
    calls = _kayitli_api(mod, monkeypatch)
    mod.kadro_onizleme_uret("film-x", "locations", "oda", en="small room", confirm_token="tok-1", aday=2)
    govde = calls[0]["json_body"]
    assert govde == {"en": "small room", "aday": 2, "confirm_token": "tok-1", "dry_run": False}
    for fn in (mod.kadro_onizleme_onizle, mod.kadro_onizleme_uret):
        assert "onayı ajan vermez" in fn.__doc__


def test_kadro_kilitle_sayfa_reddeder(monkeypatch: pytest.MonkeyPatch):
    """Faz C M10: birlesik karakter sayfasi MCP ile kilitlenmez (yonetmen studyo ekranindan kilitler)."""
    mod = _load_mod()
    calls = _kayitli_api(mod, monkeypatch)
    with pytest.raises(ValueError, match="yönetmen onayıyla"):
        mod.kadro_kilitle("film-x", "characters", "ayse", "01_bible/referans/karakter/_sayfa/ayse__sayfa__s42.png")
    assert calls == []
    mod.kadro_kilitle("film-x", "characters", "ayse", "01_bible/referans/karakter/ayse__kart__s42.png")
    assert calls[0]["path"] == "/api/projects/film-x/cast/characters/ayse/lock"


def test_prompt_zengin_durum_salt_okur(monkeypatch: pytest.MonkeyPatch):
    mod = _load_mod()
    calls = _kayitli_api(mod, monkeypatch, {"plan": "sc01_sh01", "tazelik": "taze"})
    assert mod.prompt_zengin_durum("film-x", "sc01_sh01")["tazelik"] == "taze"
    assert calls[0]["method"] == "GET" and calls[0]["path"] == "/api/projects/film-x/shots/sc01_sh01/prompt-zengin"


def test_prompt_zengin_onizle_ve_uret_belirtecle(monkeypatch: pytest.MonkeyPatch):
    mod = _load_mod()
    calls = _kayitli_api(mod, monkeypatch, {"ok": True, "confirm_token": "tok-1", "estimate": "GPU"})
    on = mod.prompt_zengin_onizle("film-x", "sc01_sh01")
    mod.prompt_zengin_uret("film-x", "sc01_sh01", confirm_token=on["confirm_token"])
    assert calls[0]["json_body"] == {"yeniden": False, "dry_run": True}
    assert calls[1]["json_body"] == {"yeniden": False, "dry_run": False, "confirm_token": "tok-1"}
    for fn in (mod.prompt_zengin_onizle, mod.prompt_zengin_uret):
        assert "onayı ajan vermez" in fn.__doc__


def test_prompt_zengin_uret_belirtecsiz_cagri_yapmaz(monkeypatch: pytest.MonkeyPatch):
    mod = _load_mod()
    calls = _kayitli_api(mod, monkeypatch)
    with pytest.raises(ValueError):
        mod.prompt_zengin_uret("film-x", "sc01_sh01", confirm_token=" ")
    assert calls == []
