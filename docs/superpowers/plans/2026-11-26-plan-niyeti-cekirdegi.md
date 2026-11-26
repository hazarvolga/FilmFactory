# Plan Niyeti Çekirdeği Uygulama Planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Yönetmen bir planı bir kez, kendi cümlesiyle yazar; sistem bunu plan niyeti kartına çevirir ve çekim, ses, kurgu karta uyar.

**Architecture:** Kart `shotlist.json` içinde planın `niyet` alanıdır. Yerel dil modeli (MLX-Serve) yalnız türü seçer, yönetmenin sözünü alanlara taşır ve kısa İngilizce karşılık verir; cümle yapısını ve tekniği veri dosyası olan tarif defteri kurar ve mevcut `action` / `start_state` / `audio` alanlarını yazar, böylece mevcut istem kurucu değişmez. Engelleyen kontroller `_kapi.py`, uyaranlar `_gramer.py` içindedir.

**Tech Stack:** Python 3.12 (`vendor/videoturko/.venv/bin/python`), yalnız standart kütüphane, pytest, ruff, MLX-Serve OpenAI uyumlu uç (`http://127.0.0.1:11234`).

**Spec:** `docs/superpowers/specs/2026-11-26-plan-niyeti-cekirdegi-design.md`

## Global Constraints

- Tüm yollar `skills/sinema-studyo/` altındadır. Testler: `cd skills/sinema-studyo && ../../vendor/videoturko/.venv/bin/python -m pytest -q -p no:cacheprovider tests`.
- Depo git altında değil. "Commit" yerine her görev sonunda tam test + `ruff check .` koşulur. İşe başlamadan `skills/sinema-studyo` `_archive/pre-2.6.0-2026-11-26/` altına yedeklenir.
- `Filmler/`, `vendor/`, `cinema-make/`, `gui/` altına yazılmaz. Testler `tmp_path` kullanır.
- Yeni bağımlılık yok. Yeni dosyalar 400 satırın altında, fonksiyonlar 50 satırın altında.
- Tek hat: yeni işlevler `sinema.py` alt komutudur.
- Sorun fonksiyonları sorun yoksa `""` (ya da boş liste) döner, kendileri çıkmaz. Engelleme tek yerde: `_kapi.uygula`. Çıkış kodu 3. `--dry-run` engellemez. `--kapi-atla "gerekçe"` kayda geçer.
- Niyet kapıları yalnız `hat_surumu >= 2.6` filmde engeller; daha eski filmde uyarır.
- Kart ve yönetmenin sözü Türkçe; `niyet.en` ve üretilen `action` / `start_state` / `audio` İngilizce.
- `soz` alanı harfi harfine saklanır, hiçbir kod yolu onu değiştirmez.
- Model çağrısı: sıcaklık 0, `json_schema`, varsayılan model `mlx-community/gemma-4-e4b-it-4bit` (ayar anahtarı `niyet_modeli`), iş bitince `POST /v1/unload-model`.
- Plan türleri tam olarak: `duragan`, `takip`, `yaklasma`, `acilis`, `darbe`, `zirve`, `kalabalik`.
- Sürüm 2.6.0; `CHANGELOG.md` aynı sürümü içermeli (mevcut test denetler).
- GPU işi (video çekimi, 4K) bu planın hiçbir adımında çalıştırılmaz.
- Test yardımcıları tek dosyada: `tests/yardimci.py`. İçeriği: `_film(tmp_path, shots=(), surum="2.4.0")`, `_film26(tmp_path, shots=())` (hat sürümü 2.6.0), `_shot(film, id)`, `_kart(**ustune)` (geçerli tam kart), `_kartla(film, id, alanlar)` (kartı ve tarif alanlarını yazar), sabitler `DARBE`, `DURAGAN`, `GECERLI` (yorumlayıcının döndürdüğü alan sözlükleri; `en` dahil). Görev 1 bu dosyayı kurar, sonraki görevler ekler.

## Review Focus

1. **MLX-Serve kapalı, zaman aşımı ya da bozuk JSON:** `niyet yaz` anlaşılır hata vermeli, `shotlist.json`'a yarım kart yazmamalı, `--kart` yolunu hatırlatmalı. → Görev 3.
2. **Model şema dışı ya da uydurma alan döndürür** (tanımsız tür, `soz`'de geçmeyen ses): kart reddedilmeli ya da alan `kaynak: model` olarak işaretlenip onaya kadar çekimi açmamalı. → Görev 1, 3.
3. **Eski film (`hat_surumu` yok ya da < 2.6):** `niyet` komutları çalışmalı, hiçbir kapı engellememeli; AMAT'ın `shotlist.json`'ı okunurken `niyet` alanı olmaması hata vermemeli. → Görev 5.
4. **Kart ile elle düzenlenen `action` uyuşmuyor:** yönetmen `action`'ı elle değiştirdiyse tarif bir sonraki uygulamada üstüne yazmamalı; `kaynak` bunu ayırt etmeli. → Görev 2.
5. **`an` işaretli take silinmiş, yeniden adlandırılmış ya da kurguda başka take var:** `kurgu` çökmeden "an bayat" diye durmalı. → Görev 7.

---

### Task 1: Kart modeli (`_niyet.py`)

**Files:**
- Create: `scripts/_niyet.py`
- Test: `tests/test_niyet.py`

**Interfaces:**
- Produces:
  - `PLAN_TURLERI: tuple[str, ...]`
  - `KART_ALANLARI = ("plan_turu", "asil_an", "baslangic", "bitis", "ses_olayi", "kesilemez")`
  - `kart_sorunu(kart: dict) -> str` : şema denetimi; sorun yoksa `""`
  - `kart_oku(film, shot_id) -> dict | None`
  - `kart_yaz(film, shot_id, kart: dict) -> None` : `shotlist.json`'da yalnız o planın `niyet` alanını değiştirir
  - `yeni_kart(soz: str, alanlar: dict, kaynak: str) -> dict` : `soz`, alanlar, `en`, `kaynak` haritası, boş `duzeltmeler`
  - `icerik_ozeti(kart: dict) -> str` : `KART_ALANLARI` + `soz` üzerinden 16 haneli özet (`kaynak`, `duzeltmeler`, `an`, `en` hariç)
  - `duzeltme_ekle(kart, soz, degisen: dict, kaynak: str) -> dict` : yeni kart döner, girdiyi değiştirmez

- [ ] **Step 1: Testleri yaz**

```python
def test_gecerli_kart_sorunsuz():
    assert _niyet.kart_sorunu(_kart(plan_turu="darbe")) == ""

@pytest.mark.parametrize("alan, deger", [("plan_turu", "patlama"), ("kesilemez", "evet"), ("soz", "  ")])
def test_sema_disi_kart_reddedilir(alan, deger):
    assert alan in _niyet.kart_sorunu({**_kart(), alan: deger})

def test_kart_yaz_yalniz_o_planin_niyetini_degistirir(tmp_path):
    film = _film(tmp_path, shots=["a", "b"])
    once = json.loads((film / "03_previz/shotlist.json").read_text())
    _niyet.kart_yaz(film, "a", _kart())
    sonra = json.loads((film / "03_previz/shotlist.json").read_text())
    assert sonra["shots"][1] == once["shots"][1] and sonra["shots"][0]["niyet"]["soz"] == _kart()["soz"]

def test_olmayan_plana_kart_yazilmaz(tmp_path):
    with pytest.raises(SystemExit):
        _niyet.kart_yaz(_film(tmp_path, shots=["a"]), "yok", _kart())

def test_niyeti_olmayan_plan_none_doner(tmp_path):
    assert _niyet.kart_oku(_film(tmp_path, shots=["a"]), "a") is None

def test_ozet_kaynak_ve_duzeltmeden_etkilenmez():
    k = _kart()
    assert _niyet.icerik_ozeti(k) == _niyet.icerik_ozeti({**k, "kaynak": {}, "duzeltmeler": ["x"], "an": {"sn": 1}})

def test_ozet_icerik_degisince_degisir():
    assert _niyet.icerik_ozeti(_kart()) != _niyet.icerik_ozeti(_kart(asil_an="baska"))

def test_duzeltme_sozu_korur_ve_girdiyi_degistirmez():
    k = _kart(); y = _niyet.duzeltme_ekle(k, "çekiç daha yukarıdan", {"baslangic": "çekiç tepede"}, "yonetmen")
    assert y["soz"] == k["soz"] and k["duzeltmeler"] == [] and y["kaynak"]["baslangic"] == "yonetmen"
```

- [ ] **Step 2: Kırmızı gör** : `pytest tests/test_niyet.py -q` → `ModuleNotFoundError: _niyet`
- [ ] **Step 3: `_niyet.py`'yi yaz.** `kart_yaz` `_ortak.json_oku` / `json_yaz` kullanır; plan yoksa `_ortak.hata`.
- [ ] **Step 4: Yeşil gör** : aynı komut, hepsi geçer.
- [ ] **Step 5: Tam test + `ruff check .`**

### Task 2: Tarif defteri (`tarifler.json` + `_tarif.py`)

**Files:**
- Create: `references/tarifler.json`, `scripts/_tarif.py`
- Test: `tests/test_tarif.py`

**Interfaces:**
- Consumes: `_niyet.PLAN_TURLERI`, kart sözlüğü.
- Produces:
  - `tarif(plan_turu: str) -> dict` : anahtarlar `zorunlu`, `soru`, `iki_kare: bool`, `baslangic_kalip`, `bitis_kalip`, `eylem_kalip`, `pencere_sn: float`, `jcut_kare: int`, `tuzaklar: list[str]`, `kamera: list[str]`
  - `eksik_soru(kart: dict) -> str` : zorunlu alan boşsa tarifin sabit sorusu, yoksa `""`
  - `plana_uygula(shot: dict, kart: dict) -> dict` : yeni plan sözlüğü; `action`, `start_state`, `audio`, `end_prompt` alanlarını kartın `en` karşılıklarından doldurur ve `niyet_urettigi: [...]` listesine yazar. Listede olmayan dolu alanın üstüne yazmaz.
  - `kesilemez_penceresi(kart: dict) -> tuple[float, float] | None`

Tarif içeriği şu kaynaklardan derlenir: `references/ogrenilenler.md` 2, 4, 7, 10, 13, 14, 15, 16. maddeler ve `cinema-make/Seedance-2-5 ... Rehberi.pdf` içindeki yöntem kuralları (özne → eylem → kamera → stil sırası; soyut sıfat yerine fiziksel eylem; kamera sözlüğü: dolly in, truck, pan/tilt, orbit, rack focus, handheld; hız belirleyici). Pinlenen değerler:

| Tür | `iki_kare` | `zorunlu` | `pencere_sn` | `jcut_kare` |
|---|---|---|---|---|
| `duragan` | false | (yok) | 0 | 0 |
| `takip` | false | (yok) | 0 | 0 |
| `yaklasma` | false | (yok) | 0 | 0 |
| `acilis` | true | `baslangic`, `bitis` | 0.5 | 0 |
| `darbe` | true | `asil_an`, `ses_olayi` | 0.5 | 6 |
| `zirve` | true | `asil_an` | 0.75 | 6 |
| `kalabalik` | false | (yok) | 0 | 0 |

`darbe` kalıpları tam metin: başlangıç `"{ozne} raised at the peak of the swing, not yet touching {hedef}"`, bitiş `"{ozne} in firm contact with {hedef}"`.

- [ ] **Step 1: Testleri yaz**

```python
def test_her_plan_turunun_tarifi_var():
    assert all(_tarif.tarif(t)["tuzaklar"] is not None for t in _niyet.PLAN_TURLERI)

def test_duragan_plana_soru_sorulmaz():
    assert _tarif.eksik_soru(_kart(plan_turu="duragan", asil_an="", ses_olayi="")) == ""

def test_darbe_planinda_ses_eksikse_tek_soru_gelir():
    assert "ses" in _tarif.eksik_soru(_kart(plan_turu="darbe", ses_olayi="")).lower()

def test_darbe_karti_iki_kare_kalibini_ingilizce_doldurur():
    p = _tarif.plana_uygula({"id": "a"}, _kart(plan_turu="darbe", en={"ozne": "the hammer", "hedef": "the iron nail"}))
    assert "raised at the peak of the swing" in p["start_state"] and "firm contact" in p["end_prompt"]

def test_yonetmenin_elle_yazdigi_action_ezilmez():
    p = _tarif.plana_uygula({"id": "a", "action": "hand written"}, _kart(plan_turu="takip"))
    assert p["action"] == "hand written"

def test_tarifin_urettigi_alan_yeniden_uygulamada_guncellenir():
    p1 = _tarif.plana_uygula({"id": "a"}, _kart(plan_turu="takip", en={"eylem": "walks"}))
    p2 = _tarif.plana_uygula(p1, _kart(plan_turu="takip", en={"eylem": "runs"}))
    assert "runs" in p2["action"] and "walks" not in p2["action"]

def test_kesilemez_penceresi_an_cevresinde():
    assert _tarif.kesilemez_penceresi(_kart(plan_turu="zirve", kesilemez=True, an={"sn": 2.0})) == (1.25, 2.75)

def test_ani_isaretlenmemis_kartin_penceresi_yok():
    assert _tarif.kesilemez_penceresi(_kart(plan_turu="zirve", kesilemez=True)) is None

def test_uretilen_istem_grain_ya_da_negatif_icermez():
    for t in _niyet.PLAN_TURLERI:
        metin = json.dumps(_tarif.tarif(t)).lower()
        assert "grain" not in metin and "no music" not in metin
```

- [ ] **Step 2: Kırmızı gör.**
- [ ] **Step 3: `tarifler.json` ve `_tarif.py`'yi yaz.** Kalıp doldurmada eksik `en` anahtarı için `KeyError` yerine boş dize; `plana_uygula` girdiyi değiştirmez.
- [ ] **Step 4: Yeşil gör.**
- [ ] **Step 5: Tam test + ruff.**

### Task 3: Yorumlayıcı (`_yorumcu.py`)

**Files:**
- Create: `scripts/_yorumcu.py`
- Modify: `scripts/_ortak.py` (`VARSAYILAN` içine `"niyet_modeli": "mlx-community/gemma-4-e4b-it-4bit"`)
- Test: `tests/test_yorumcu.py`, `tests/eval_niyet.py` (olağan koşuya girmez: dosya adı `test_` ile başlamaz)

**Interfaces:**
- Consumes: `_niyet.kart_sorunu`, `_niyet.yeni_kart`, `_ortak.mlx_url`, `_ortak.ayarlar`.
- Produces:
  - `SEMA: dict` : `json_schema` gövdesi; alanlar `plan_turu`, `asil_an`, `baslangic`, `bitis`, `ses_olayi`, `kesilemez`, `en` (`ozne`, `hedef`, `eylem`, `baslangic`, `bitis`, `ses`)
  - `yorumla(soz: str, mevcut: dict | None = None, gonder=None) -> dict` : alan sözlüğü döner. `gonder(govde: dict) -> dict` enjekte edilebilir (test); varsayılan MLX-Serve'e POST eder.
  - `bosalt(model: str | None = None) -> None` : `POST /v1/unload-model`; hata yutulur ama uyarı basılır
  - `class YorumHatasi(Exception)`

Sistem talimatı: düz, numaralı, kısa (yerel model kuralı). Deneme betiğindeki talimat başlangıç noktasıdır: `/private/tmp/claude-501/.../scratchpad/spike_niyet/spike.py` kalıcı değildir; talimat metni ve 19 örnek `tests/eval_niyet.py`'ye taşınır. Talimata eklenecek kurallar: soru üretme; `en` alanlarında yalnız kısa ad ve eylem öbeği yaz, cümle kurma, kamera ya da stil terimi ekleme; yönetmenin söylemediği sesi yazma.

- [ ] **Step 1: Testleri yaz**

```python
def _sahte(yanit):                       # gonder yerine gecer
    return lambda govde: {"choices": [{"message": {"content": json.dumps(yanit)}}]}

def test_gecerli_yanit_alan_sozlugu_doner():
    assert _yorumcu.yorumla("çekiç çiviye iner", gonder=_sahte(GECERLI))["plan_turu"] == "darbe"

def test_istek_sicaklik_sifir_ve_sema_tasir():
    yakala = {}
    _yorumcu.yorumla("x", gonder=lambda g: yakala.update(g) or _sahte(GECERLI)(g))
    assert yakala["temperature"] == 0 and yakala["response_format"]["type"] == "json_schema"

def test_bozuk_json_yorum_hatasi_verir():
    with pytest.raises(_yorumcu.YorumHatasi):
        _yorumcu.yorumla("x", gonder=lambda g: {"choices": [{"message": {"content": '{"plan_turu": "dar'}}]})

def test_sema_disi_tur_yorum_hatasi_verir():
    with pytest.raises(_yorumcu.YorumHatasi):
        _yorumcu.yorumla("x", gonder=_sahte({**GECERLI, "plan_turu": "patlama"}))

def test_sunucu_kapaliyken_hata_kart_yolunu_hatirlatir(monkeypatch):
    monkeypatch.setenv("MLX_SERVE_URL", "http://127.0.0.1:9")
    with pytest.raises(_yorumcu.YorumHatasi, match="--kart"):
        _yorumcu.yorumla("x")

def test_bos_soz_modele_gitmeden_reddedilir():
    with pytest.raises(_yorumcu.YorumHatasi):
        _yorumcu.yorumla("   ", gonder=lambda g: pytest.fail("model cagrildi"))

def test_duzeltmede_mevcut_kart_istege_eklenir():
    yakala = {}
    _yorumcu.yorumla("daha yukarıdan", mevcut=GECERLI, gonder=lambda g: yakala.update(g) or _sahte(GECERLI)(g))
    assert "darbe" in json.dumps(yakala["messages"], ensure_ascii=False)
```

`tests/eval_niyet.py`: 19 tarif + beklenenler; `python tests/eval_niyet.py [model]`; çıktı "tür N/19, sert kontrol M/9"; eşik tür ≥ 17, sert ≥ 8, altındaysa çıkış 1; sonunda `bosalt()`.

- [ ] **Step 2: Kırmızı gör.**
- [ ] **Step 3: `_yorumcu.py`'yi yaz.** Zaman aşımı 120 sn. Ağ hatası, HTTP hatası, JSON hatası ve şema hatası tek tip `YorumHatasi`'na çevrilir.
- [ ] **Step 4: Yeşil gör.**
- [ ] **Step 5: Tam test + ruff.** (`eval_niyet.py` burada çalıştırılmaz; Görev 9.)

### Task 4: `niyet` komutu (`niyet.py`)

**Files:**
- Create: `scripts/niyet.py`
- Modify: `scripts/sinema.py` (belge dizesi + `KOMUT["niyet"] = "niyet.py"`)
- Test: `tests/test_niyet_komutu.py`

**Interfaces:**
- Consumes: Görev 1-3'ün tümü.
- Produces (içe aktarılabilir, CLI bunları sarar):
  - `yaz(film, shot_id, soz, kart_dosyasi=None, yorumla=_yorumcu.yorumla) -> dict` : `{"kart": ..., "soru": str, "durum": "tamam"|"eksik"}`; kartı ve tarifin ürettiği plan alanlarını yazar
  - `duzelt(film, shot_id, soz=None, alan=None, deger=None, yorumla=...) -> dict`
  - `an_isaretle(film, shot_id, take, kare) -> str` : sorun yoksa `""`; `an = {take, kare, sn}` (sn = kare / take'in kare hızı)
  - `goster(film, shot_id=None) -> list[dict]`
- CLI: `niyet yaz|goster|duzelt|an` (spec 7.2). `--json` ile tek satır JSON. Etkileşimli soru yok: soru basılır, çıkış 0.

- [ ] **Step 1: Testleri yaz**

```python
def test_yaz_karti_ve_ingilizce_plan_alanlarini_kaydeder(tmp_path):
    film = _film(tmp_path, shots=["a"]); r = niyet.yaz(film, "a", "çekiç çiviye iner", yorumla=lambda s, mevcut=None: DARBE)
    shot = _shot(film, "a")
    assert r["durum"] == "tamam" and shot["niyet"]["soz"] == "çekiç çiviye iner" and "firm contact" in shot["end_prompt"]

def test_eksik_alanda_durum_eksik_ve_tek_soru(tmp_path):
    r = niyet.yaz(_film(tmp_path, shots=["a"]), "a", "çekiç iner", yorumla=lambda s, mevcut=None: {**DARBE, "ses_olayi": ""})
    assert r["durum"] == "eksik" and r["soru"].count("?") == 1

def test_duragan_plan_sorusuz_tamamlanir(tmp_path):
    r = niyet.yaz(_film(tmp_path, shots=["a"]), "a", "dolunay altında kule", yorumla=lambda s, mevcut=None: DURAGAN)
    assert r["durum"] == "tamam" and r["soru"] == ""

def test_kart_dosyasi_modeli_atlar(tmp_path):
    kd = tmp_path / "k.json"; kd.write_text(json.dumps(DARBE), encoding="utf-8")
    niyet.yaz(_film(tmp_path, shots=["a"]), "a", "çekiç çiviye iner", kart_dosyasi=kd, yorumla=lambda *a, **k: pytest.fail("model"))

def test_model_hatasinda_shotlist_degismez(tmp_path):
    film = _film(tmp_path, shots=["a"]); once = (film / "03_previz/shotlist.json").read_text()
    def patla(s, mevcut=None): raise _yorumcu.YorumHatasi("kapali")
    with pytest.raises(SystemExit): niyet.yaz(film, "a", "x", yorumla=patla)
    assert (film / "03_previz/shotlist.json").read_text() == once

def test_alan_duzeltmesi_modelsiz_ve_kaynak_yonetmen(tmp_path):
    film = _film(tmp_path, shots=["a"]); niyet.yaz(film, "a", "x y", yorumla=lambda s, mevcut=None: {**DARBE, "plan_turu": "takip"})
    niyet.duzelt(film, "a", alan="plan_turu", deger="darbe", yorumla=lambda *a, **k: pytest.fail("model"))
    k = _shot(film, "a")["niyet"]; assert k["plan_turu"] == "darbe" and k["kaynak"]["plan_turu"] == "yonetmen"

def test_soz_duzeltmesi_ilk_sozu_korur_ve_listeye_eklenir(tmp_path):
    film = _film(tmp_path, shots=["a"]); niyet.yaz(film, "a", "ilk söz", yorumla=lambda s, mevcut=None: DARBE)
    niyet.duzelt(film, "a", soz="çekiç daha yukarıdan", yorumla=lambda s, mevcut=None: {**DARBE, "baslangic": "çekiç tepede"})
    k = _shot(film, "a")["niyet"]; assert k["soz"] == "ilk söz" and k["duzeltmeler"][0]["soz"] == "çekiç daha yukarıdan"

def test_an_olmayan_take_icin_sorun_doner(tmp_path):
    film = _film(tmp_path, shots=["a"]); niyet.yaz(film, "a", "x y", yorumla=lambda s, mevcut=None: DARBE)
    assert "take" in niyet.an_isaretle(film, "a", "yok_take", 12)

def test_sinema_niyet_komutunu_tanir():
    assert sinema.KOMUT["niyet"] == "niyet.py"
```

- [ ] **Step 2: Kırmızı gör.**
- [ ] **Step 3: `niyet.py`'yi yaz ve `sinema.py`'ye kaydet.** `yaz`: önce yorumla (ya da kart dosyası), sonra `kart_sorunu`, sonra `plana_uygula`, en son tek seferde yaz. `YorumHatasi` → `_ortak.hata(mesaj, 2)`.
- [ ] **Step 4: Yeşil gör.**
- [ ] **Step 5: Tam test + ruff.**

### Task 5: Niyet onayı ve çekim kapısı

**Files:**
- Modify: `scripts/_kapi.py`, `scripts/onay.py`, `scripts/cekim_kuyrugu.py`, `scripts/motor.py`, `scripts/film_baslat.py` (yalnız `SURUM` üzerinden)
- Test: `tests/test_kapilar.py` (ekleme)

**Interfaces:**
- Consumes: `_niyet.kart_oku`, `_niyet.icerik_ozeti`, `_tarif.tarif`, `_tarif.eksik_soru`.
- Produces:
  - `_kapi.zorunlu_mu(film, en_az=(2, 4)) -> bool` (yeni isteğe bağlı parametre; mevcut çağrılar değişmez)
  - `_kapi.NIYET_SURUM = (2, 6)`
  - `_kapi.niyet_durumlari(film) -> dict[str, str]` : plan başına `"yok" | "eksik" | "onaysiz" | "bayat" | "ok"`
  - `_kapi.niyet_sorunu(film, shotlar: set[str] | None = None) -> str`
  - `_kapi.bitis_karesi_sorunu(film, shotlar=None) -> str` : `iki_kare` türünde `end_keyframe` yoksa
  - `onay.ver_niyet(film, shot_id, not_) -> str` ; `onay ver --kapi niyet --shot ID --not "..."`; `onay geri-al --kapi niyet --shot ID`
  - `onay.durum_ozeti` çıktısına `"niyet": {shot: durum}` ve kapı satırı `{"ad": "niyet", "sorun": ...}`

Sıra (spec 7.7 madde 4): niyet → keyframe → storyboard → çekim. `ver_storyboard`, 2.6 filmde `niyet_sorunu` doluysa reddeder. `cekim` ve `motor` 2.6 filmde `NIYET` ve `BITIS KARESI` kapılarını `uygula` ile çağırır.

- [ ] **Step 1: Testleri yaz**

```python
def test_karti_olmayan_plan_yok_sayilir(tmp_path):
    assert _kapi.niyet_durumlari(_film26(tmp_path, shots=["a"])) == {"a": "yok"}

def test_onayli_kart_ok_olur_ve_icerik_degisince_bayatlar(tmp_path):
    film = _film26(tmp_path, shots=["a"]); _kartla(film, "a", DARBE)
    assert onay.ver_niyet(film, "a", "evet") == "" and _kapi.niyet_durumlari(film)["a"] == "ok"
    _kartla(film, "a", {**DARBE, "asil_an": "başka an"}); assert _kapi.niyet_durumlari(film)["a"] == "bayat"

def test_yalniz_ses_kaynagi_notu_degisince_onay_bayatlamaz(tmp_path):
    film = _film26(tmp_path, shots=["a"]); _kartla(film, "a", DARBE); onay.ver_niyet(film, "a", "evet")
    _kartla(film, "a", {**DARBE, "duzeltmeler": [{"soz": "not"}]}); assert _kapi.niyet_durumlari(film)["a"] == "ok"

def test_eksik_kart_onaylanamaz(tmp_path):
    film = _film26(tmp_path, shots=["a"]); _kartla(film, "a", {**DARBE, "ses_olayi": ""})
    assert onay.ver_niyet(film, "a", "evet")

def test_sozsuz_niyet_onayi_verilmez(tmp_path):
    film = _film26(tmp_path, shots=["a"]); _kartla(film, "a", DARBE); assert onay.ver_niyet(film, "a", " ")

def test_iki_kare_planinda_bitis_karesi_yoksa_sorun(tmp_path):
    film = _film26(tmp_path, shots=["a"]); _kartla(film, "a", DARBE); assert "a" in _kapi.bitis_karesi_sorunu(film)

def test_duragan_planda_bitis_karesi_aranmaz(tmp_path):
    film = _film26(tmp_path, shots=["a"]); _kartla(film, "a", DURAGAN); assert _kapi.bitis_karesi_sorunu(film) == ""

def test_niyet_onaysizken_storyboard_onaylanmaz(tmp_path):
    film = _film26(tmp_path, shots=["a"]); _tahta(film); _kartla(film, "a", DARBE)
    assert "niyet" in onay.ver_storyboard(film, "evet")

def test_2_5_filminde_niyet_kapisi_zorunlu_degil(tmp_path):
    assert _kapi.zorunlu_mu(_film(tmp_path, surum="2.5.1"), en_az=_kapi.NIYET_SURUM) is False

def test_niyet_alani_olmayan_eski_shotlist_hata_vermez(tmp_path):
    assert _kapi.niyet_durumlari(_film(tmp_path, surum=None)) == {}
```

- [ ] **Step 2: Kırmızı gör.**
- [ ] **Step 3: Uygula.** `niyet_durumlari` hat sürümü < 2.6 ise boş sözlük döner. Onay kaydı `onaylar.niyet[shot] = {ozet, not, zaman}`.
- [ ] **Step 4: Yeşil gör.** Mevcut 2.4 ve 2.5 testleri değişmeden geçmeli.
- [ ] **Step 5: Tam test + ruff.**

### Task 6: Kareleri karttan üretmek (`gorsel kare`)

**Files:**
- Modify: `scripts/gorsel.py` (`k_kare` ve argümanları)
- Test: `tests/test_gorsel_niyet.py`

**Interfaces:**
- Consumes: plan alanları `start_state`, `end_prompt` (Görev 2).
- Produces: `gorsel.kare_sahnesi(shot: dict, hangi: str) -> str` (`hangi`: `"baslangic"` | `"bitis"`); `gorsel kare --hangi baslangic|bitis|ikisi` (varsayılan: kartta `iki_kare` ise `ikisi`, değilse `baslangic`). Bitiş adayı dosya adı: `<id>__ref__s<seed>__bitis.png`. Seçilen bitiş karesi `shotlist` `end_keyframe` alanına elle ya da arayüzden yazılır (mevcut `keyframe` düzeniyle aynı).

- [ ] **Step 1: Testleri yaz**

```python
def test_baslangic_sahnesi_start_state_ile_kurulur():
    s = {"size": "Close-up", "start_state": "the hammer raised at the peak of the swing", "action": "x"}
    assert "raised at the peak" in gorsel.kare_sahnesi(s, "baslangic")

def test_bitis_sahnesi_end_prompt_ile_kurulur():
    assert "firm contact" in gorsel.kare_sahnesi({"size": "Close-up", "end_prompt": "the hammer in firm contact"}, "bitis")

def test_karti_olmayan_planda_sahne_eski_bicimde_kalir():
    s = {"size": "Wide shot", "angle": "low", "action": "a slow walk"}
    assert gorsel.kare_sahnesi(s, "baslangic") == "Wide shot, low, a slow walk"

def test_end_prompt_olmayan_planda_bitis_istenirse_hata():
    with pytest.raises(SystemExit):
        gorsel.kare_sahnesi({"id": "a", "size": "Wide shot"}, "bitis")
```

- [ ] **Step 2: Kırmızı gör.**
- [ ] **Step 3: `k_kare` içindeki `sahne` kurulumunu `kare_sahnesi`'ne çıkar, `--hangi`'yi ekle.** Duman testindeki sahte görsel motoruyla `--dry-run` çalışmalı.
- [ ] **Step 4: Yeşil gör.**
- [ ] **Step 5: Tam test + ruff + `tests/smoke.py`.**

### Task 7: Kurgu kapısı (kesilemez an)

**Files:**
- Modify: `scripts/_kapi.py`, `scripts/kurgu_cikar.py`
- Test: `tests/test_kapilar.py` (ekleme)

**Interfaces:**
- Consumes: `_tarif.kesilemez_penceresi`, `_niyet.kart_oku`.
- Produces: `_kapi.kesilemez_sorunu(film, klipler: list[dict], fps: int) -> str`. `klipler` öğesi: `{"shot", "take" (stem), "giris", "cikis"}` (kare). Kurallar: (a) `kesilemez` kart + `an` yok → "an işaretlenmemiş"; (b) `an.take` ≠ klibin take'i → "an bayat: başka take üzerinde işaretli"; (c) pencere `[giris/fps, cikis/fps]` içinde değil → "asıl an kurgu dışında". `kesilemez` olmayan plan atlanır.

- [ ] **Step 1: Testleri yaz**

```python
def test_penceresi_klibin_icindeyse_sorun_yok(tmp_path):
    film = _zirve_filmi(tmp_path, an={"take": "t1", "kare": 48, "sn": 2.0})
    assert _kapi.kesilemez_sorunu(film, [{"shot": "a", "take": "t1", "giris": 0, "cikis": 96}], 24) == ""

def test_asil_ani_kesen_kurgu_raporlanir(tmp_path):
    film = _zirve_filmi(tmp_path, an={"take": "t1", "kare": 48, "sn": 2.0})
    assert "a" in _kapi.kesilemez_sorunu(film, [{"shot": "a", "take": "t1", "giris": 0, "cikis": 40}], 24)

def test_baska_take_uzerindeki_an_bayat_sayilir(tmp_path):
    film = _zirve_filmi(tmp_path, an={"take": "t1", "kare": 48, "sn": 2.0})
    assert "bayat" in _kapi.kesilemez_sorunu(film, [{"shot": "a", "take": "t2_kilit", "giris": 0, "cikis": 96}], 24)

def test_ani_isaretlenmemis_kesilemez_plan_raporlanir(tmp_path):
    assert "işaretlenmemiş" in _kapi.kesilemez_sorunu(_zirve_filmi(tmp_path, an=None), [{"shot": "a", "take": "t1", "giris": 0, "cikis": 96}], 24)

def test_kesilemez_olmayan_plan_atlanir(tmp_path):
    assert _kapi.kesilemez_sorunu(_duragan_filmi(tmp_path), [{"shot": "a", "take": "t1", "giris": 0, "cikis": 5}], 24) == ""
```

- [ ] **Step 2: Kırmızı gör.**
- [ ] **Step 3: Uygula.** `kurgu_cikar.py` klip listesini çözdükten sonra (take ve giriş/çıkış belli olunca) `uygula(film, "KESILEMEZ AN", ...)` çağırır; hem `taslak` hem `master` sürümünde.
- [ ] **Step 4: Yeşil gör.**
- [ ] **Step 5: Tam test + ruff + smoke.**

### Task 8: Ses bağı ve karmaşıklık uyarıları (`_gramer.py`)

**Files:**
- Modify: `scripts/_gramer.py`, `templates/mix.json` (örnek katmana `shot`, `olay` alanları)
- Test: `tests/test_gramer.py` (ekleme)

**Interfaces:**
- Produces:
  - `_gramer.ses_olayi_uyarilari(film) -> list[str]` : `ses_olayi` dolu ve `ses_kaynagi != "klip"` olan her plan için `mix.json`'da `shot == id` ve `olay == "asil_an"` katmanı arar; yoksa uyarı. Varsa beklenen zaman = kurgu çizgisinde planın başı + `an.sn` − `jcut_kare / fps`; `|at − beklenen| > 2 / fps` ise uyarı. Zaman çizgisi `_ortak.kesmeler`.
  - `_gramer.karmasiklik_uyarilari(shots) -> list[str]` : planın `move` alanında tarif sözlüğündeki kamera hareketlerinden birden fazlası geçiyorsa "tek plan, tek kamera hareketi" uyarısı (Seedance rehberindeki karmaşıklık bütçesi; H3 için doğrulanmadı, bu yüzden uyarı düzeyinde). Susturma: plan `karmasiklik_kabul`.
  - `film_uyarilari` ikisini de toplar.

- [ ] **Step 1: Testleri yaz**

```python
def test_ses_olayi_katmani_olmayan_plan_uyari_alir(tmp_path):
    assert any("a" in u for u in _gramer.ses_olayi_uyarilari(_darbe_filmi(tmp_path, katmanlar=[])))

def test_ana_oturan_ses_gecer(tmp_path):   # plan 0 sn'de baslar, an 2.0 sn, jcut 6 kare @24 -> 1.75
    film = _darbe_filmi(tmp_path, katmanlar=[{"file": "x.wav", "at": 1.75, "shot": "a", "olay": "asil_an"}])
    assert _gramer.ses_olayi_uyarilari(film) == []

def test_uc_kare_kayan_ses_uyari_alir(tmp_path):
    film = _darbe_filmi(tmp_path, katmanlar=[{"file": "x.wav", "at": 1.90, "shot": "a", "olay": "asil_an"}])
    assert _gramer.ses_olayi_uyarilari(film)

def test_klibin_kendi_sesini_kullanan_plan_uyari_almaz(tmp_path):
    assert _gramer.ses_olayi_uyarilari(_darbe_filmi(tmp_path, katmanlar=[], ses_kaynagi="klip")) == []

def test_iki_kamera_hareketi_uyari_verir():
    assert _gramer.karmasiklik_uyarilari([{"id": "a", "move": "slow orbit while craning down"}])

def test_tek_kamera_hareketi_gecer():
    assert _gramer.karmasiklik_uyarilari([{"id": "a", "move": "slow dolly in"}]) == []
```

- [ ] **Step 2: Kırmızı gör.**
- [ ] **Step 3: Uygula.**
- [ ] **Step 4: Yeşil gör.**
- [ ] **Step 5: Tam test + ruff.**

### Task 9: Görünümler, belgeler, sürüm, değerlendirme

**Files:**
- Modify: `scripts/storyboard.py` (hücre alt şeridi: kart varsa asıl an cümlesi), `scripts/durum.py` (aşama 4 kanıtına "niyet N/M onaylı"; `ADIM[4]` metnine `niyet yaz` ve `onay ver --kapi niyet`), `scripts/onay.py` (`k_liste` niyet satırı), `templates/shotlist.json` (örnek plana `"niyet": null`), `tests/smoke.py`, `SKILL.md`, `references/ogrenilenler.md`, `CHANGELOG.md`, `scripts/_ortak.py` (`SURUM = "2.6.0"`)
- Test: `tests/test_niyet_gorunum.py`, mevcut `tests/test_gramer.py` belge testleri

- [ ] **Step 1: Testleri yaz**

```python
def test_storyboard_hucresi_kartin_asil_an_cumlesini_tasir():
    assert "çekiç çiviye iner" in storyboard.hucre_metni({"id": "a", "size": "CU", "niyet": {"asil_an": "çekiç çiviye iner"}})

def test_karti_olmayan_plan_hucresi_eski_metni_korur():
    assert storyboard.hucre_metni({"id": "a", "size": "CU", "purpose": "amaç"}) == storyboard.hucre_metni({"id": "a", "size": "CU", "purpose": "amaç", "niyet": None})

def test_durum_previz_kaniti_niyet_sayisini_gosterir(tmp_path):
    film = _film26(tmp_path, shots=["a", "b"]); _kartla(film, "a", DARBE); onay.ver_niyet(film, "a", "evet")
    assert "niyet 1/2" in dict((a[0], a[2]) for a in durum.tara(film)[0])["4 Previz"]
```

`hucre_metni(shot: dict) -> str` mevcut `hucre` içindeki alt şerit metninden çıkarılır.

- [ ] **Step 2: Kırmızı gör.**
- [ ] **Step 3: Uygula.** Duman testine ekle: `niyet yaz --kart` (darbe), `onay ver --kapi niyet` öncesi `cekim` çıkış 3, niyet onayı, `niyet an`, asıl anı kesen `edit.json` ile `kurgu` çıkış 3, düzeltilmiş `edit.json` ile `kurgu` çıkış 0.
- [ ] **Step 4: Yeşil gör.** Belge testleri (`sinema.py <komut>` var mı) yeni `niyet` komutuyla geçmeli.
- [ ] **Step 5: Belgeler.** `SKILL.md`: komut tablosuna `niyet`, kapı tablosuna "Niyet onayı", "Bitiş karesi", "Kesilemez an"; çalışma kuralı: "plan tarifi `niyet yaz` ile bir kez alınır; düzeltme `niyet duzelt`; yönetmenin sözünü yeniden yazma". `ogrenilenler.md` 18. madde: "Bir derste öğrenilen kalıp `tarifler.json`'a işlenir; yalnız deftere yazılan ders bir sonraki filmde uygulanmaz." `CHANGELOG.md` 2.6.0.
- [ ] **Step 6: Tam test + ruff + smoke.**
- [ ] **Step 7: Değerlendirme (kullanıcı onayıyla, MLX-Serve açıkken, çekim çalışmıyorken).** `pgrep -f sd-cli` boşsa `python tests/eval_niyet.py`. Beklenen: tür ≥ 17/19, sert ≥ 8/9; bittiğinde model boşalmış olmalı (`/v1/models` hepsi `unloaded`).
- [ ] **Step 8: `bash scripts/skills-sync.sh` ve 7 hedefte fark 0.**

### Task 10: Kabul denemesi ve açık ölçüm (ayrı onay)

Bu görev kod değil, doğrulamadır ve kullanıcıyla birlikte yapılır.

- [ ] **Step 1: GPU'suz kabul.** Geçici film köküyle (`--kok <scratchpad>`) üç planlık film: durağan, darbe, açılış. Yönetmenin üç cümlesi `niyet yaz` ile (MLX-Serve açık). Beklenen: durağan plan sorusuz `tamam`; darbe ve açılışta `start_state` ve `end_prompt` dolu; `onay liste` üç kapıyı sırayla gösteriyor. Film kökü sonra silinir.
- [ ] **Step 2: Üç basamaklı onayın gerçek denemesi (GPU; kullanıcıdan süre tahminiyle ayrı onay).** Aynı üç planla kareler → taslak çekim → `niyet an`.
- [ ] **Step 3: [Açık] 2'den 3'e geçiş ölçümü (GPU; ayrı onay).** Üç planda taslak ile aynı seed ve karelerle kilit yan yana; hareket aynı mı gözle ve `dinamik hareket` eğrisiyle karşılaştır. Sonuç spec 7.4'e yazılır ve karar verilir.

---

## Kapsam dışı (bu planda yok)

Arayüz, açılış taraması, açık kaynak hazırlığı, AMAT'ın karta taşınması, diyalog plan türü, `an` için otomatik öneri.
