"""Gerceklik kritik nesne: GUI uclari (kritik isareti, kaynak arama/secme, yapi karti) ve storyboard denetim bayraklari.

Skill komutlari (`gorsel kaynak`, `gorsel kaynak-sec`) taklit edilir; kunyeler ve continuity.json gercek dosyalardir.
"""
import json

import pytest
from fastapi.testclient import TestClient

from gui.backend import cast_ai, guards
from gui.backend.app import app
from gui.backend.routes import cast, cast_realism
from gui.backend.tests.film_root import LEGACY_FILM, ROOT

client = TestClient(app)
BASE = f"/api/projects/{LEGACY_FILM}/cast/objects/galyon"
FILM = ROOT / LEGACY_FILM
CONT = FILM / "continuity.json"
SHOTLIST = FILM / "03_previz" / "shotlist.json"
NESNE = FILM / "01_bible" / "referans" / "nesne"
FOTO = "01_bible/referans/nesne/galyon__foto__1.jpg"
OGELER = [{"ad": "masts", "deger": "three masts"}, {"ad": "hull", "deger": "high stern castle"}]


@pytest.fixture(autouse=True)
def kurulum(monkeypatch):
    onceki = CONT.read_text(encoding="utf-8") if CONT.exists() else None
    onceki_sl = SHOTLIST.read_text(encoding="utf-8") if SHOTLIST.exists() else None
    CONT.write_text(json.dumps({"objects": {"galyon": {"description": "ottoman galleon", "tur": "tasit", "kritik": True,
                                                       "kritik_kaynak": "model"},
                                            "tablet": {"description": "tablet"}}}), encoding="utf-8")
    NESNE.mkdir(parents=True, exist_ok=True)
    (NESNE / "galyon__foto__1.jpg").write_bytes(b"\xff\xd8\xff\xe0jpg")
    (NESNE / "galyon__foto__1.jpg.kaynak.json").write_text(json.dumps({
        "baslik": "Galleon.jpg", "sayfa_url": "https://commons.wikimedia.org/wiki/File:Galleon.jpg", "yazar": "A. Painter",
        "lisans": "Public domain", "lisans_url": "", "puan": 8, "gerekce": "net gemi resmi", "durum": "aday", "aciklama": "", "sorgu": "q"}),
        encoding="utf-8")
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
    monkeypatch.setattr(cast, "unload_model", lambda: None)
    monkeypatch.setattr(cast_ai, "unload_model", lambda: None)
    yield
    for p in NESNE.glob("galyon__*"):
        p.unlink()
    if onceki is None:
        CONT.unlink(missing_ok=True)
    else:
        CONT.write_text(onceki, encoding="utf-8")
    if onceki_sl is not None:
        SHOTLIST.write_text(onceki_sl, encoding="utf-8")


def _obj():
    return json.loads(CONT.read_text(encoding="utf-8"))["objects"]["galyon"]


def test_realism_okur():
    r = client.get(f"{BASE}/realism").json()
    assert r["kritik"] is True and r["tur"] == "tasit" and r["kritik_kaynak"] == "model" and r["yapi_karti"]["ogeler"] == []
    assert r["kaynaklar"][0]["dosya"] == FOTO and r["kaynaklar"][0]["lisans"] == "Public domain"
    assert client.get(f"/api/projects/{LEGACY_FILM}/cast/objects/yok/realism").status_code == 404
    assert client.get(f"/api/projects/{LEGACY_FILM}/cast/locations/galyon/realism").status_code == 404


def test_get_cast_nesne_rozet_alanlari():
    o = next(x for x in client.get(f"/api/projects/{LEGACY_FILM}/cast").json()["objects"] if x["id"] == "galyon")
    assert o["kritik"] is True and o["tur"] == "tasit"


def test_kritik_isaret_yonetmen_karari(monkeypatch):
    r = client.put(f"{BASE}/critical", json={"kritik": False})
    assert r.status_code == 200 and r.json()["kritik"] is False
    assert _obj()["kritik"] is False and _obj()["kritik_kaynak"] == "yonetmen"
    client.put(f"/api/projects/{LEGACY_FILM}/cast/objects/tablet/critical", json={"kritik": True})
    o = json.loads(CONT.read_text(encoding="utf-8"))["objects"]["tablet"]
    assert o["kritik"] is True and o["kritik_kaynak"] == "yonetmen"


def _runner(monkeypatch, kod=0, out="{}", err=""):
    cagrilar = []

    async def sahte(sub, args, timeout=120.0, **kw):
        if kw.get("gpu_label"):
            async with guards.gpu_coordinator.lease(
                kw["gpu_label"],
                kind=kw.get("gpu_kind", "mlx"),
                wait_timeout_s=kw.get("wait_timeout_s", 0.0),
            ):
                cagrilar.append((sub, list(args)))
                return kod, out, err
        cagrilar.append((sub, list(args)))
        return kod, out, err

    monkeypatch.setattr(cast_realism.runner, "run_capture", sahte)
    return cagrilar


def test_kaynak_ara_komutu_ve_gpu_korumasi(monkeypatch):
    cagrilar = _runner(monkeypatch)
    r = client.post(f"{BASE}/sources/search", json={"sorgu": "galleon ship painting"})
    assert r.status_code == 200 and r.json()["kaynaklar"][0]["dosya"] == FOTO
    sub, args = cagrilar[0]
    assert sub == "gorsel" and args[0] == "kaynak" and "--nesne" in args and args[args.index("--sorgu") + 1] == "galleon ship painting"
    assert "--json" in args
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: "sd-cli (PID 123)")
    assert client.post(f"{BASE}/sources/search", json={}).status_code == 409


def test_kaynak_ara_ag_hatasi_503(monkeypatch):
    _runner(monkeypatch, kod=3, err="HATA: Commons erisilemedi: offline\nUYARI: model bosaltilamadi (x)")
    r = client.post(f"{BASE}/sources/search", json={})
    assert r.status_code == 503 and r.json()["detail"] == "Commons erisilemedi: offline"      # ham HATA/UYARI satirlari kullaniciya gitmez
    _runner(monkeypatch, kod=1, err="bilinmeyen")
    assert client.post(f"{BASE}/sources/search", json={}).status_code == 500
    assert client.post(f"{BASE}/sources/search", json={"sorgu": "x\ny"}).status_code == 422


def test_kaynak_sec_yonetmen_ve_dosya_dogrulama(monkeypatch):
    cagrilar = _runner(monkeypatch)
    assert client.post(f"{BASE}/sources/select", json={"dosya": FOTO}).status_code == 200
    _, args = cagrilar[0]
    assert args[0] == "kaynak-sec" and args[args.index("--dosya") + 1] == FOTO and args[args.index("--kaynak") + 1] == "yonetmen"
    for kotu in ("01_bible/referans/nesne/baska__foto__1.jpg", "../../etc/passwd", "01_bible/referans/karakter/galyon__foto__1.jpg"):
        assert client.post(f"{BASE}/sources/select", json={"dosya": kotu}).status_code == 422


def test_yapi_karti_yaz_yonetmen_ve_dogrulama():
    r = client.put(f"{BASE}/structure", json={"ogeler": OGELER})
    assert r.status_code == 200 and r.json()["yapi_karti"] == {"ogeler": OGELER, "kaynak": "yonetmen"}
    assert _obj()["yapi_karti"]["kaynak"] == "yonetmen"
    assert client.put(f"{BASE}/structure", json={"ogeler": [{"ad": "masts", "deger": "üç direk"}]}).status_code == 422   # Turkce sessizce atilmaz
    assert client.put(f"{BASE}/structure", json={"ogeler": []}).status_code == 422
    assert client.put(f"{BASE}/structure", json={"ogeler": [{"ad": "a", "deger": "x"}] * 2}).status_code == 422          # tekrar


def test_fotograftan_uretim_yapi_kartini_talimata_ekler(monkeypatch):
    client.put(f"{BASE}/structure", json={"ogeler": OGELER})
    cagrilar = []

    async def sahte(sub, args, timeout=120.0):
        cagrilar.append((sub, list(args)))
        return 0, "ok", ""

    monkeypatch.setattr(cast.runner, "run_capture", sahte)
    monkeypatch.setattr(cast, "_unload_image_model", lambda flux=False: None)
    r = client.post(f"/api/projects/{LEGACY_FILM}/cast/objects/galyon/from-photo", json={"dosya": FOTO})
    assert r.status_code == 200
    args = cagrilar[0][1]
    assert "Structure: masts: three masts; hull: high stern castle" in args[args.index("--talimat") + 1]


def test_aday_turu_kaynaktan_turetilmis():
    from gui.backend.routes.cast import _kind
    assert _kind("galyon__gorunum__f1.png") == "turetilmis" and _kind("galyon__gorunum__r1.png") == "revize"


def test_storyboard_denetim_bayraklari():
    sl = json.loads(SHOTLIST.read_text(encoding="utf-8")) if SHOTLIST.exists() else {"shots": []}
    ilk = sl["shots"][0]["id"]
    sl["shots"][0].update(keyframe_kontrol="gerekli", keyframe_denetim={"galyon": {"gecti": False, "uyum": 0.33, "maddeler": [
        {"ad": "masts", "uygun": False, "gozlem": "one mast"}]}})
    SHOTLIST.write_text(json.dumps(sl), encoding="utf-8")
    sb = client.get(f"/api/projects/{LEGACY_FILM}/storyboard").json()
    shot = next(s for s in sb["shots"] if s["id"] == ilk)
    assert shot["keyframe_kontrol"] == "gerekli" and shot["keyframe_denetim"]["galyon"]["maddeler"][0]["ad"] == "masts"


# ------------------------------------------------------------------ Kalyon canli testi (28.11): form kaydi panel alanlarini siliyordu
def _put_cont(nesneler):
    return client.put(f"/api/projects/{LEGACY_FILM}/continuity", json={"continuity": {"objects": nesneler}})


def test_form_kaydi_panel_alanlarini_silmez():
    client.put(f"{BASE}/structure", json={"ogeler": OGELER})
    _obj_once = _obj()
    assert _obj_once["yapi_karti"]["kaynak"] == "yonetmen" and _obj_once["kritik"] is True
    # formun eski kopyasi: tarif degismis, panel alanlari yok
    assert _put_cont({"galyon": {"description": "ottoman galleon, edited", "tr": "kalyon"}, "tablet": {"description": "tablet"}}).status_code == 200
    o = _obj()
    assert o["description"] == "ottoman galleon, edited" and o["tr"] == "kalyon"                 # formun degisikligi kazanir
    assert o["yapi_karti"] == _obj_once["yapi_karti"] and o["kritik"] is True and o["tur"] == "tasit"   # panel alanlari korunur
    assert o["kritik_kaynak"] == "model"


def test_form_kaydi_yonetmen_kararini_geri_almaz():
    client.put(f"{BASE}/critical", json={"kritik": False})
    _put_cont({"galyon": {"description": "ottoman galleon"}})                                    # eski kopya kritik'i bilmiyor
    assert _obj()["kritik"] is False and _obj()["kritik_kaynak"] == "yonetmen"


def test_form_nesneyi_silerse_alanlar_da_gider():
    assert _put_cont({"tablet": {"description": "tablet"}}).status_code == 200
    assert "galyon" not in json.loads(CONT.read_text(encoding="utf-8"))["objects"]


def test_form_eski_sunucu_alani_degerini_geri_yazamaz():
    # Kalyon canli testi: form sayfa yuklenirken kritik:false'i okudu; sonra panel true yapti; form kaydi false'u geri yazdi
    client.put(f"{BASE}/critical", json={"kritik": True})
    _put_cont({"galyon": {"description": "d", "kritik": False, "kritik_kaynak": "model", "tur": "diger",
                          "kaynak_yok": "eski neden", "yapi_karti": {"ogeler": [], "kaynak": ""}}})
    o = _obj()
    assert o["kritik"] is True and o["kritik_kaynak"] == "yonetmen" and o["tur"] == "tasit"
    assert "kaynak_yok" not in o and "yapi_karti" not in o        # diskte olmayan alan, eski formdan geri gelmez


def test_yeni_nesnede_form_alanlari_kabul_edilir():
    _put_cont({"galyon": {"description": "d"}, "yeni": {"description": "n", "tur": "yapi", "kritik": True}})
    assert json.loads(CONT.read_text(encoding="utf-8"))["objects"]["yeni"]["kritik"] is True


# ------------------------------------------------------------------ tarif zenginlestirme (kayit yapmaz, yonetmen onaylar)
ZENGIN = ("colossal pitch-black three-masted 17th-century galleon with 58 gun ports, tall straight wooden masts, clean symmetrical "
          "square rigging, billowed dark reefed sails and a high carved stern castle with warm glowing lanterns")


def test_realism_tarif_kelime_sayisi_doner():
    assert client.get(f"{BASE}/realism").json()["tarif_kelime"] == 2            # "ottoman galleon"


def test_zenginlestir_oneri_doner_ve_kaydetmez(monkeypatch):
    cagrilar = []

    def sahte(nesne, tarif, tur="", yapi=None, gonder=None):
        cagrilar.append((nesne, tarif, tur))
        return ZENGIN

    monkeypatch.setattr(cast_realism._sureklilik, "zenginlestir", sahte)
    monkeypatch.setattr(cast_realism._yorumcu, "bosalt", lambda *a, **k: None)
    once = CONT.read_text(encoding="utf-8")
    r = client.post(f"{BASE}/enrich")
    assert r.status_code == 200
    j = r.json()
    assert j["oneri"] == ZENGIN and j["kelime"] >= 25 and j["onceki_kelime"] == 2
    assert cagrilar == [("galyon", "ottoman galleon", "tasit")]
    assert CONT.read_text(encoding="utf-8") == once                              # onay beklenir: diske yazilmaz


def test_zenginlestir_hatalari(monkeypatch):
    monkeypatch.setattr(cast_realism._yorumcu, "bosalt", lambda *a, **k: None)

    def kapali(*a, **k):
        raise cast_realism._sureklilik.OneriHatasi(503, "Yerel dil modeline ulasilamadi.")

    monkeypatch.setattr(cast_realism._sureklilik, "zenginlestir", kapali)
    r = client.post(f"{BASE}/enrich")
    assert r.status_code == 503 and "ulasilamadi" in r.json()["detail"]
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: "sd-cli (PID 123)")
    assert client.post(f"{BASE}/enrich").status_code == 409
    assert client.post(f"/api/projects/{LEGACY_FILM}/cast/objects/yok/enrich").status_code == 404


def test_zenginlestir_byok_gecersiz_url_422_ve_saglayici_hatalari(tmp_path, monkeypatch):
    import urllib.error
    import _prompt_saglayici as ps

    cfg = tmp_path / "config.json"
    cfg.write_text(json.dumps({"niyet_modeli": "m/gemma-4b", "hikaye_modeli": ps.BYOK_ID}), encoding="utf-8")
    monkeypatch.setenv("SINEMA_CONFIG", str(cfg))
    monkeypatch.setenv("FF_PROMPT_BASE_URL", "ftp://ornek.invalid/v1")
    monkeypatch.setenv("FF_PROMPT_API_KEY", "sahte-anahtar-gizli")
    monkeypatch.setenv("FF_PROMPT_MODEL", "ornek/buyuk")
    monkeypatch.setattr(cast_realism._yorumcu, "bosalt", lambda *a, **k: None)

    r_url = client.post(f"{BASE}/enrich")
    assert r_url.status_code == 422
    assert "http" in r_url.json()["detail"] and "sahte-anahtar-gizli" not in r_url.json()["detail"]

    monkeypatch.setenv("FF_PROMPT_BASE_URL", "https://ornek.invalid/v1")
    monkeypatch.setattr(ps, "_ac", lambda _req, _t: (_ for _ in ()).throw(
        urllib.error.HTTPError("https://ornek.invalid/v1/chat/completions", 401, "Unauthorized", {}, None)
    ))
    assert client.post(f"{BASE}/enrich").status_code == 502

    monkeypatch.setattr(ps, "_ac", lambda _req, _t: (_ for _ in ()).throw(urllib.error.URLError("offline")))
    assert client.post(f"{BASE}/enrich").status_code == 503


def test_zenginlestir_yerel_hikaye_modelinde_hikaye_bosalt_cagirir(tmp_path, monkeypatch):
    cfg = tmp_path / "config.json"
    cfg.write_text(json.dumps({"niyet_modeli": "m/gemma-4b", "hikaye_modeli": "m/qwen-30b"}), encoding="utf-8")
    monkeypatch.setenv("SINEMA_CONFIG", str(cfg))
    for ad in ("FF_PROMPT_BASE_URL", "FF_PROMPT_API_KEY", "FF_PROMPT_MODEL"):
        monkeypatch.delenv(ad, raising=False)

    hikaye_bosalt_cagri = []
    bosaltilan_modeller = []
    gercek_hikaye_bosalt = cast_realism._yorumcu.hikaye_bosalt

    def izle_hikaye_bosalt(model=None):
        hikaye_bosalt_cagri.append(model)
        return gercek_hikaye_bosalt(model)

    monkeypatch.setattr(cast_realism._yorumcu, "hikaye_bosalt", izle_hikaye_bosalt)
    monkeypatch.setattr(
        cast_realism._yorumcu._mlx_istemci,
        "model_bosalt",
        lambda m, **kw: bosaltilan_modeller.append(m) or True,
    )
    monkeypatch.setattr(cast_realism._sureklilik, "zenginlestir", lambda *a, **k: ZENGIN)

    r_ok = client.post(f"{BASE}/enrich")
    assert r_ok.status_code == 200
    assert hikaye_bosalt_cagri == [None]
    assert bosaltilan_modeller == ["m/qwen-30b"]

    def patlat(*a, **k):
        raise cast_realism._sureklilik.OneriHatasi(502, "bozuk yanit")

    monkeypatch.setattr(cast_realism._sureklilik, "zenginlestir", patlat)
    r_err = client.post(f"{BASE}/enrich")
    assert r_err.status_code == 502
    assert len(hikaye_bosalt_cagri) == 2
    assert bosaltilan_modeller == ["m/qwen-30b", "m/qwen-30b"]


def test_zenginlestir_byok_seciliyken_mlx_serve_bosaltma_istegi_gitmez(tmp_path, monkeypatch):
    import _prompt_saglayici as ps

    cfg = tmp_path / "config.json"
    cfg.write_text(json.dumps({"niyet_modeli": "m/gemma-4b", "hikaye_modeli": ps.BYOK_ID}), encoding="utf-8")
    monkeypatch.setenv("SINEMA_CONFIG", str(cfg))
    monkeypatch.setenv("FF_PROMPT_BASE_URL", "https://ornek.invalid/v1")
    monkeypatch.setenv("FF_PROMPT_API_KEY", "sahte-anahtar-gizli")
    monkeypatch.setenv("FF_PROMPT_MODEL", "ornek/buyuk")

    mlx_cagri = []
    bosalt_cagri = []
    monkeypatch.setattr(
        cast_realism._yorumcu._mlx_istemci,
        "model_bosalt",
        lambda m, **kw: mlx_cagri.append(m) or True,
    )
    gercek_bosalt = cast_realism._yorumcu.bosalt
    monkeypatch.setattr(
        cast_realism._yorumcu,
        "bosalt",
        lambda m=None: bosalt_cagri.append(m) or gercek_bosalt(m),
    )
    monkeypatch.setattr(cast_realism._sureklilik, "zenginlestir", lambda *a, **k: ZENGIN)

    r_ok = client.post(f"{BASE}/enrich")
    assert r_ok.status_code == 200
    assert mlx_cagri == []
    assert bosalt_cagri == []

    def patlat(*a, **k):
        raise cast_realism._sureklilik.OneriHatasi(503, "erisim yok")

    monkeypatch.setattr(cast_realism._sureklilik, "zenginlestir", patlat)
    r_err = client.post(f"{BASE}/enrich")
    assert r_err.status_code == 503
    assert mlx_cagri == []
    assert bosalt_cagri == []


def test_tarif_yaz_yonetmen_onayi_ile_description_degisir():
    r = client.put(f"{BASE}/description", json={"en": ZENGIN})
    assert r.status_code == 200 and r.json()["tarif_kelime"] >= 25
    o = _obj()
    assert o["description"] == ZENGIN and o["kritik"] is True and o["tur"] == "tasit"        # diger alanlar korunur


def test_tarif_yaz_dogrulama():
    assert client.put(f"{BASE}/description", json={"en": "üç direkli büyük kalyon ve yelkenler burada"}).status_code == 422   # Turkce harf
    assert client.put(f"{BASE}/description", json={"en": "ship"}).status_code == 422                                          # cok kisa
    assert client.put(f"{BASE}/description", json={"en": "x " * 200}).status_code == 422                                      # cok uzun
    assert client.put(f"/api/projects/{LEGACY_FILM}/cast/objects/yok/description", json={"en": ZENGIN}).status_code == 404


def test_realism_muhendislik_alanlari_eksikleri_isaretler():
    m = client.get(f"{BASE}/realism").json()["muhendislik"]
    assert m["alt_tur"] == "gemi_yelkenli" and {a["id"] for a in m["alanlar"]} >= {"masts", "stern", "lanterns", "gunports"}
    assert all(a["var"] is False for a in m["alanlar"])                     # kart henuz yok
    assert client.put(f"{BASE}/structure", json={"ogeler": [{"ad": "masts", "deger": "three masts"}]}).status_code == 200
    var = {a["id"]: a["var"] for a in client.get(f"{BASE}/realism").json()["muhendislik"]["alanlar"]}
    assert var["masts"] is True and var["stern"] is False


def test_realism_muhendislik_tablo_disi_nesnede_bos():
    r = client.get(f"/api/projects/{LEGACY_FILM}/cast/objects/tablet/realism").json()
    assert r["muhendislik"] is None


def test_realism_panel_alt_turu_lock_tokens_ve_kartla_belirler():
    cont = json.loads(CONT.read_text(encoding="utf-8"))
    cont["objects"]["eski"] = {"lock_tokens": "black galleon, 58 guns", "kritik": True}              # tur bos, aciklama yok
    CONT.write_text(json.dumps(cont), encoding="utf-8")
    r = client.get(f"/api/projects/{LEGACY_FILM}/cast/objects/eski/realism").json()
    assert r["muhendislik"]["alt_tur"] == "gemi_yelkenli"


def test_realism_bozuk_tablo_500_vermez(monkeypatch, tmp_path):
    import _muhendislik
    bozuk = tmp_path / "t.json"
    bozuk.write_text("{bozuk", encoding="utf-8")
    monkeypatch.setattr(_muhendislik, "VARSAYILAN", bozuk)
    r = client.get(f"{BASE}/realism")
    assert r.status_code == 200 and r.json()["muhendislik"] is None


# ------------------------------------------------------------------ iskelet hatti (referans yolu, parametreler, aday rozetleri)
def test_realism_iskelet_bilgisi_ailesi_olan_nesnede_var():
    i = client.get(f"{BASE}/realism").json()["iskelet"]
    assert i["aile"] == "sailing ship" and i["referans_yolu"] == "otomatik"
    assert i["param"]["direk_sayisi"] == 3 and i["sinirlar"]["direk_sayisi"] == [2, 4] and isinstance(i["hazir"]["ok"], bool)
    assert client.get(f"/api/projects/{LEGACY_FILM}/cast/objects/tablet/realism").json()["iskelet"] is None


def test_referans_yolu_yazilir_ve_dogrulanir():
    r = client.put(f"{BASE}/reference-path", json={"yol": "sahne"})
    assert r.status_code == 200 and r.json()["iskelet"]["referans_yolu"] == "sahne" and _obj()["referans_yolu"] == "sahne"
    assert client.put(f"{BASE}/reference-path", json={"yol": "otomatik"}).status_code == 200
    assert client.put(f"{BASE}/reference-path", json={"yol": "uydurma"}).status_code == 422


def test_iskelet_parametreleri_sinira_kirpilip_yazilir_ailesiz_nesnede_422():
    r = client.put(f"{BASE}/skeleton", json={"param": {"direk_sayisi": 4, "top_sirasi": 99, "bilinmeyen": 1}})
    assert r.status_code == 200 and r.json()["iskelet"]["param"]["top_sirasi"] == 3
    kayit = _obj()["iskelet_param"]
    assert kayit["direk_sayisi"] == 4 and kayit["top_sirasi"] == 3 and "bilinmeyen" not in kayit
    assert client.put(f"/api/projects/{LEGACY_FILM}/cast/objects/tablet/skeleton", json={"param": {"direk_sayisi": 3}}).status_code == 422


def test_form_kaydi_iskelet_alanlarini_silmez():
    client.put(f"{BASE}/reference-path", json={"yol": "iskelet"})
    client.put(f"{BASE}/skeleton", json={"param": {"kic_fener": 4}})
    assert _put_cont({"galyon": {"description": "ottoman galleon, edited"}, "tablet": {"description": "tablet"}}).status_code == 200
    o = _obj()
    assert o["referans_yolu"] == "iskelet" and o["iskelet_param"]["kic_fener"] == 4


def test_iskelet_adayi_rozet_alanlariyla_listelenir():
    from gui.backend.routes.cast import _candidates, _kind
    assert _kind("galyon__iskelet__s42.png") == "iskeletten" and _kind("galyon__iskelet__r1.png") == "revize"
    (NESNE / "galyon__iskelet__s42.png").write_bytes(b"png")
    (NESNE / "galyon__iskelet__s42.png.json").write_text(json.dumps({"yol": "iskelet", "aci": "kic_ceyregi", "guvence": "yuksek"}), encoding="utf-8")
    try:
        c = next(x for x in _candidates(FILM, "nesne", "galyon") if x["name"] == "galyon__iskelet__s42.png")
        assert (c["kind"], c["guvence"], c["aci"]) == ("iskeletten", "yuksek", "kic_ceyregi")
    finally:
        (NESNE / "galyon__iskelet__s42.png").unlink(missing_ok=True)
        (NESNE / "galyon__iskelet__s42.png.json").unlink(missing_ok=True)


# ------------------------------------------------------------------ karakter turu (insan | hayvan | yaratik)
def _karakterli(ek=None):
    cont = json.loads(CONT.read_text(encoding="utf-8"))
    cont["characters"] = {"kitten": {"description": "Small, agitated kitten"}, "woman": {"description": "a tired woman"}, **(ek or {})}
    CONT.write_text(json.dumps(cont), encoding="utf-8")


def test_cast_karakter_turu_tariften_cikarilir_acik_tur_kazanir():
    _karakterli({"wolfman": {"description": "a werewolf", "tur": "yaratik"}})
    items = {i["id"]: i for i in client.get(f"/api/projects/{LEGACY_FILM}/cast").json()["characters"]}
    assert (items["kitten"]["tur"], items["kitten"]["tur_acik"]) == ("hayvan", False)
    assert (items["woman"]["tur"], items["wolfman"]["tur"], items["wolfman"]["tur_acik"]) == ("insan", "yaratik", True)


def test_karakter_turu_yazilir_dogrulanir_ve_form_kaydi_silmez():
    _karakterli()
    base = f"/api/projects/{LEGACY_FILM}/cast/characters"
    assert client.put(f"{base}/woman/kind", json={"tur": "hayvan"}).status_code == 200
    assert json.loads(CONT.read_text(encoding="utf-8"))["characters"]["woman"]["tur"] == "hayvan"
    assert client.put(f"{base}/woman/kind", json={"tur": "uydurma"}).status_code == 422
    assert client.put(f"{base}/yok/kind", json={"tur": "insan"}).status_code == 404
    r = client.put(f"/api/projects/{LEGACY_FILM}/continuity", json={"continuity": {"characters": {
        "woman": {"description": "a tired woman, edited"}, "kitten": {"description": "Small kitten"}}}})
    assert r.status_code == 200
    c = json.loads(CONT.read_text(encoding="utf-8"))["characters"]
    assert c["woman"]["tur"] == "hayvan" and c["woman"]["description"] == "a tired woman, edited"        # form degisikligi kazanir, tur korunur


def test_form_kaydi_pilotun_tarif_yedegini_silmez_tarif_degisirse_yedek_gecersizdir():
    """Pilot kisa tarifi zenginlestirince `tarif_onceki` / `tarif_kaynak` yazar; formun eski kopyasi bunlari bilmez."""
    cont = json.loads(CONT.read_text(encoding="utf-8"))
    cont["characters"] = {"kitten": {"description": "a young orange tabby kitten", "tarif_onceki": "Small kitten", "tarif_kaynak": "otomatik"},
                          "rat": {"description": "a grey rat", "tarif_onceki": "Rat", "tarif_kaynak": "otomatik"}}
    cont["locations"] = {"forest": {"description": "a dense old forest", "tarif_onceki": "Woods", "tarif_kaynak": "otomatik"}}
    CONT.write_text(json.dumps(cont), encoding="utf-8")
    r = client.put(f"/api/projects/{LEGACY_FILM}/continuity", json={"continuity": {
        "characters": {"kitten": {"description": "a young orange tabby kitten"}, "rat": {"description": "a huge black rat"}},
        "locations": {"forest": "a dense old forest"}}})
    assert r.status_code == 200
    c = json.loads(CONT.read_text(encoding="utf-8"))
    assert (c["characters"]["kitten"]["tarif_onceki"], c["characters"]["kitten"]["tarif_kaynak"]) == ("Small kitten", "otomatik")
    assert (c["locations"]["forest"]["tarif_onceki"], c["locations"]["forest"]["tarif_kaynak"]) == ("Woods", "otomatik")
    assert c["characters"]["rat"] == {"description": "a huge black rat"}      # yonetmen tarifi yeniden yazdi: 'otomatik' kunyesi kalmaz
