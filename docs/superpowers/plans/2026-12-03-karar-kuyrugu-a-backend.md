# Karar kuyruğu A: pilot durum makinesi (backend) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Otomatik pilotu omurga adımları üzerinde yürüyen tek bir durum makinesine çevirmek; otomatik kipte yalnız sinopsis ve master teslim kararında durmak.

**Architecture:** Saf bir karar fonksiyonu (`_kuyruk.sonraki_eylem`) omurga durumuna (`_adim_durumu.hesapla`) ve pilot kaydına (`pilot.json`) bakıp sıradaki eylemi söyler. Yeni `sinema.py pilot` alt komutu bu eylemleri bugünkü `oto.py` üreticilerini çağırarak yürütür; `oto.py` silinmez, eski ön yüz çalışmaya devam eder. GUI backend'e `/projects/{slug}/pilot` ve `/projects/{slug}/pilot/olay` uçları eklenir.

**Tech Stack:** Python 3 (skill betikleri, pytest), FastAPI (GUI backend, pytest + TestClient).

**Spec:** `docs/superpowers/specs/2026-12-03-karar-kuyrugu-on-yuz-design.md` (§5, §6, §8). Ön yüz ayrı planda: `docs/superpowers/plans/2026-12-03-karar-kuyrugu-b-on-yuz.md`.

## Global Constraints

- Tüm üretim `sinema.py` alt komutlarıyla; Python `vendor/videoturko/.venv/bin/python` (depo kökünden).
- Otomatik ön-onay yalnız `--kaynak otomatik` ile ve yalnız pilot içinden yazılır; `h3_lisans_kabul` ve `--kapi-atla` asla otomatik geçilmez.
- Sinopsis onayı yönetmenin notuyla (`hikaye onayla ... --not "<not>"`) kaydedilir; not boşsa onay reddedilir.
- Master temiz: `LOOK=0`, ses -14 LUFS. Varsayılan teslim: codec `hevc10`, boyut `3840x2160`.
- Teslim seçenekleri: codec `hevc10 | prores | h264`; boyut `1920x1080 | 2560x1440 | 3840x2160` (16:9), `1920x804 | 3840x1608` (21:9).
- Çekim katmanı: `orta` (960×544 sınıfı); GPU bütçesi brief'teki "GPU bütçesi (en fazla kaç saat üretim)" satırından okunur.
- Canlı sunucu 8742'ye dokunulmaz; testler ve elle doğrulama 8745 backend ile.
- Kod Türkçe ASCII adlandırma (mevcut betiklerle aynı), yorumlar kısa.

## Review Focus

1. Sinopsis notu boş ya da yalnız boşlukla gönderilirse: onay kaydedilmez, pilot `karar_bekliyor` kalır (Task 4'e test eklendi).
2. H3 lisansı kabul edilmemiş filmde pilot `cekim` adımına gelirse: GPU işi başlamaz, durum `hata`, neden "H3 lisansı kabul edilmedi" (Task 4).
3. Brief'te GPU bütçesi yoksa ya da tahmin bütçeyi aşarsa: çekim başlamaz, `hata` ve neden metni (Task 4).
4. Pilot çalışırken ikinci bir `basla` olayı gelirse: ikinci yürütme başlamaz, 409 döner (Task 6).
5. `geri_sar` gelecekteki ya da bilinmeyen bir adıma gönderilirse: kayıt değişmez, 400 döner (Task 2 ve Task 6).

---

### Task 1: Saf karar fonksiyonu `_kuyruk.py`

**Files:**
- Create: `skills/sinema-studyo/scripts/_kuyruk.py`
- Test: `skills/sinema-studyo/tests/test_kuyruk.py`

**Interfaces:**
- Consumes: `_adim_durumu.hesapla(film)` çıktısının biçimi: `{"adimlar": [{"id","durum",...}], "siradaki": str|None, "bitti": bool, "kip": "otomatik"|"yonetmen"}`; `_adim_durumu.tanim()["adimlar"]` (`onay` alanı).
- Produces:
  - `OTOMATIK_KARARLAR: dict[str, str] = {"sinopsis": "sinopsis", "k3": "master_teslim"}`
  - `SECIM_ADIMLARI: tuple[str, ...] = ("look_oneri", "keyframes", "cekim", "dailies")`
  - `def karar_noktalari(tan: dict, kip: str, sor: list[str]) -> dict[str, str]`: adım id → karar türü. Otomatik: `OTOMATIK_KARARLAR` + `sor` içindeki adımlar (tür = adım id). Yönetmen: bunlara ek olarak `SECIM_ADIMLARI` ve `onay == "yonetmen"` olan her adım.
  - `def sonraki_eylem(omurga: dict, pilot: dict, tan: dict) -> dict`: `{"tur": "calistir"|"karar_bekle"|"oto_karar"|"bekle"|"hata"|"bitti", "adim": str|None, "karar": str|None, "neden": str}`.

Kurallar (sırayla, ilk tutan kazanır):
1. `pilot["durum"] == "duraklatildi"` → `bekle`.
2. Omurgada `durum == "kaldi"` olan ilk adım → `hata`, `neden` = adımın `neden` alanı.
3. `siradaki` yok ve `bitti` → `bitti`.
4. `siradaki == "k3"` ve `pilot["teslim"]` boş → `karar_bekle`, `karar="master_teslim"`.
5. `siradaki` karar noktasıysa ve adım durumu `onay_bekliyor` (ya da seçim adımıysa üretimi bitmiş: `URETILMIS`) → `karar_bekle`.
6. `siradaki` durumu `onay_bekliyor` ve karar noktası değil → `oto_karar`.
7. Diğer → `calistir`.

- [ ] **Step 1: Write the failing tests** (`omurga` sözlüklerini elle kur; `tan` için gerçek `_adim_durumu.tanim()`)

```python
def test_otomatik_kipte_sinopsis_taslagi_hazirsa_karar_bekler():
    e = _kuyruk.sonraki_eylem(om("sinopsis", "onay_bekliyor"), pilot(), TAN)
    assert e == {"tur": "karar_bekle", "adim": "sinopsis", "karar": "sinopsis", "neden": ANY}

def test_otomatik_kipte_karar_a_onay_bekliyorsa_pilot_kendisi_verir():
    assert _kuyruk.sonraki_eylem(om("karar_a", "onay_bekliyor"), pilot(), TAN)["tur"] == "oto_karar"

def test_yonetmen_kipinde_karar_a_durur():
    assert _kuyruk.sonraki_eylem(om("karar_a", "onay_bekliyor", kip="yonetmen"), pilot(), TAN)["tur"] == "karar_bekle"

def test_k3_sirada_teslim_secilmemisse_master_teslim_bekler():
    e = _kuyruk.sonraki_eylem(om("k3", "onay_bekliyor"), pilot(teslim=None), TAN)
    assert (e["tur"], e["karar"]) == ("karar_bekle", "master_teslim")

def test_k3_sirada_teslim_secildiyse_oto_karar():
    assert _kuyruk.sonraki_eylem(om("k3", "onay_bekliyor"), pilot(teslim={"codec": "hevc10", "boyut": "3840x2160"}), TAN)["tur"] == "oto_karar"

def test_kaldi_olan_adim_hata_doner_ve_nedeni_tasir():
    e = _kuyruk.sonraki_eylem(om("keyframes", "kaldi", neden="siyah kare"), pilot(), TAN)
    assert (e["tur"], e["adim"], e["neden"]) == ("hata", "keyframes", "siyah kare")

def test_duraklatilmis_pilot_bekler():
    assert _kuyruk.sonraki_eylem(om("plan_taslagi", "bekliyor"), pilot(durum="duraklatildi"), TAN)["tur"] == "bekle"

def test_sor_listesindeki_secim_adimi_otomatik_kipte_de_kullaniciya_sorulur():
    e = _kuyruk.sonraki_eylem(om("keyframes", "gecti"), pilot(sor=["keyframes"]), TAN)
    assert (e["tur"], e["karar"]) == ("karar_bekle", "keyframes")

def test_bitti():
    assert _kuyruk.sonraki_eylem({"adimlar": [], "siradaki": None, "bitti": True, "kip": "otomatik"}, pilot(), TAN)["tur"] == "bitti"
```

- [ ] **Step 2: Run and see them fail**

Run: `vendor/videoturko/.venv/bin/python -m pytest skills/sinema-studyo/tests/test_kuyruk.py -q`
Expected: FAIL, `ModuleNotFoundError: _kuyruk`

- [ ] **Step 3: Implement `_kuyruk.py`** with the signatures above; dosya yazmaz, I/O yok.

- [ ] **Step 4: Run tests**: same command, Expected: all PASS.

- [ ] **Step 5: Commit**

```bash
git add skills/sinema-studyo/scripts/_kuyruk.py skills/sinema-studyo/tests/test_kuyruk.py
git commit -m "feat(sinema-studyo): karar kuyrugu saf karar fonksiyonu"
```

---

### Task 2: Pilot kaydı `_pilot_kayit.py`

**Files:**
- Create: `skills/sinema-studyo/scripts/_pilot_kayit.py`
- Test: `skills/sinema-studyo/tests/test_pilot_kayit.py`

**Interfaces:**
- Produces:
  - `DOSYA = "pilot.json"` (film kökünde; `oto.json`'a dokunulmaz)
  - `VARSAYILAN = {"durum": "bosta", "adim": None, "karar": None, "is": None, "sor": [], "gecmis": [], "uyarilar": [], "teslim": None, "son_hata": None, "bekleyen_geri_sar": None, "guncelleme": None}`
  - `DURUMLAR = ("bosta", "calisiyor", "karar_bekliyor", "duraklatildi", "hata", "bitti")`
  - `def oku(film: Path) -> dict` (dosya yok/bozuksa `VARSAYILAN` kopyası)
  - `def yaz(film: Path, kayit: dict) -> dict` (`_ortak.json_yaz`, `guncelleme` damgalı yeni sözlük döner)
  - `def karar_ekle(kayit: dict, adim: str, ad: str, soz: str, kaynak: str) -> dict` (`gecmis`e `{"adim","ad","soz","kaynak","zaman"}`; `kaynak` ∈ `("yonetmen","otomatik")`)
  - `def uyari_ekle(kayit: dict, adim: str, metin: str) -> dict`
  - `def olay(kayit: dict, ad: str, veri: dict, sira: list[str]) -> dict`: `sira` = omurga adım id'leri sırayla. Olaylar: `basla`/`devam` → `calisiyor`; `duraklat` → `duraklatildi`; `durdur` → `bosta`; `geri_sar {"adim"}` → o adımın ekranındaki karar adımları (`_kuyruk.SECIM_ADIMLARI` ∪ `_kuyruk.OTOMATIK_KARARLAR` anahtarları) `sor`a eklenir, `gecmis` ve `uyarilar`dan sırası ≥ hedef olanlar düşer, hedef ≤ `k3` ise `teslim = None`, `durum = "calisiyor"`. Bilinmeyen olay ya da `sira`da olmayan adım → `ValueError`.
- Hepsi saf: girdiyi değiştirmez, yeni sözlük döner (`oku`/`yaz` hariç).

- [ ] **Step 1: Write the failing tests**

```python
def test_oku_dosya_yoksa_varsayilan_doner(tmp_path):
    assert _pilot_kayit.oku(tmp_path) == _pilot_kayit.VARSAYILAN

def test_geri_sar_sonraki_kararlari_ve_uyarilari_duser():
    k = {**V, "gecmis": [g("sinopsis"), g("keyframes"), g("k2")], "uyarilar": [u("karar_a"), u("k1")], "teslim": {"codec": "hevc10", "boyut": "3840x2160"}}
    y = _pilot_kayit.olay(k, "geri_sar", {"adim": "keyframes"}, SIRA)
    assert [x["adim"] for x in y["gecmis"]] == ["sinopsis"]
    assert [x["adim"] for x in y["uyarilar"]] == ["karar_a"]
    assert y["teslim"] is None and "keyframes" in y["sor"] and y["durum"] == "calisiyor"

def test_olay_girdiyi_degistirmez():
    k = dict(V); _pilot_kayit.olay(k, "duraklat", {}, SIRA); assert k == V

def test_geri_sar_bilinmeyen_adim_hata():
    with pytest.raises(ValueError): _pilot_kayit.olay(V, "geri_sar", {"adim": "yok"}, SIRA)

def test_karar_ekle_kaynak_disi_deger_reddedilir():
    with pytest.raises(ValueError): _pilot_kayit.karar_ekle(V, "k2", "K2", "", "ajan")
```

- [ ] **Step 2: Run, expect FAIL** (`pytest skills/sinema-studyo/tests/test_pilot_kayit.py -q`)
- [ ] **Step 3: Implement** with the signatures above.
- [ ] **Step 4: Run, expect PASS**
- [ ] **Step 5: Commit** `feat(sinema-studyo): pilot.json kaydi ve olaylari`

---

### Task 3: Üretici köprüsü `_pilot_uretici.py` ve teslim codec'i

**Files:**
- Create: `skills/sinema-studyo/scripts/_pilot_uretici.py`
- Modify: `skills/sinema-studyo/scripts/kurgu_cikar.py` (argparse ~satır 462–470 ve master kodlama çağrısı): `--codec {hevc10,prores,h264}`, varsayılan `hevc10`, yalnız `--surum master` için geçerli.
- Modify: `skills/sinema-studyo/scripts/oto.py:2010` `_durak3_plan(film, boyut)` → `_durak3_plan(film, boyut, codec="hevc10")`; `kurgu_args`a `--codec codec` eklenir. Mevcut çağrılar değişmez.
- Test: `skills/sinema-studyo/tests/test_pilot_uretici.py`, `skills/sinema-studyo/tests/test_kurgu_codec.py`

**Interfaces:**
- Consumes: `oto._durak1_adim_yurut`, `oto.baslat(film, durak=2|3, calistir=..., katman=..., boyut=...)`, `oto._dailies_oto_sec`, `oto._durak3_plan`, `oto.durum_hesapla(film)["h3_lisans_gerekli"]`, `oto._durak2_plan(...)` (GPU dakika tahmini).
- Produces:
  - `SEGMENT: dict[str, str]`: omurga adımı → yürütme birimi. `temel … storyboard_tahta, animatik, ses_taslagi` → `"durak1"`; `cekim, take_qc, dailies, kurgu, kesilemez_an, muzik, sfx, miks` → `"durak2"`; `master, master_olcum, lisans_raporu` → `"durak3"`.
  - `def calistir(film: Path, adim: str, runner_fn) -> tuple[int, list[str]]`: `durak1` adımı için `oto._durak1_adim_yurut(..., otomatik_onay=False)` (sinopsis yalnız taslak üretir); `durak2` için tek seferde `oto.baslat(film, durak=2, calistir=runner_fn, katman="orta")`; `durak3` için `oto.baslat(film, durak=3, calistir=runner_fn, boyut="1920x1080")` (önizleme masteri). Döner: (çıkış kodu, uyarı metinleri).
  - `def oto_karar(film: Path, adim: str, runner_fn) -> tuple[str, str]`: pilotun kararı, `--kaynak otomatik` ile kaydeder ve `(ad, soz)` döner. Adım → bugünkü `oto.py`'nin otomatik kipte kullandığı yol: `karar_a` → `oto._karar_a_kapisi`'nin yazdığı ön-onay; `niyet` → `oto._niyet_yurut`; `goz_denetimi` → `onay ver keyframe ... --kaynak otomatik`; `k1` → `onay ver storyboard --kaynak otomatik`; `k2` → kilit 2 onayı `--kaynak otomatik`; `k3` → teslim onayı `--kaynak otomatik`. Tanımsız eşleme → `KeyError` (sessiz geçiş yok).
  - `def karar_uygula(film: Path, karar: str, veri: dict, runner_fn) -> tuple[str, str]`: kullanıcı kararını `--kaynak yonetmen` ile kaydeder. `sinopsis`: `veri["not"]` boşsa `ValueError`; aksi `hikaye onayla <film> sinopsis --not <not>`; düzenlenmiş metin varsa önce kaydedilir. `master_teslim`: `veri["codec"]`, `veri["boyut"]` Global Constraints listesinde değilse `ValueError`. Seçim adımları: `look_oneri {"kilit_notu"}`, `keyframes {"aday"}`, `cekim {"katman"}`, `dailies {"take", "durum"}`.
  - `def teslim(film: Path, codec: str, boyut: str, runner_fn) -> int`: `oto._durak3_plan(film, boyut, codec)` adımlarını sırayla koşar.
  - `def karar_verisi(film: Path, karar: str) -> dict`: ön yüzün çizeceği veri. `sinopsis` → `{"metin"}` (`02_senaryo/sinopsis.md`); `master_teslim` → `{"master": "<08_teslim/masters altındaki en yeni önizleme, film köküne göre yol>", "olcum": <qc özeti>, "codecler": [...], "boyutlar": [...]}` (boyutlar filmin en-boy oranına göre); `look_oneri` → `{"look_dna"}`; `keyframes` → `{"adaylar": [{"yol", "sorunlar"}]}`; `dailies` → `{"takeler": [{"yol", "shot", "kapi"}]}`; `cekim` → `{"katmanlar": ["orta", "kilit"], "gpu_tahmin_dk"}`; onay adımları → `{"ozet"}`.
  - `def gpu_butcesi_dk(film: Path) -> int | None`: brief satırından saat × 60; yoksa `None`.

- [ ] **Step 1: Write failing tests** (sahte `runner_fn` komutları listeye yazar; `oto` fonksiyonları `monkeypatch` ile)

```python
def test_cekim_durak2yi_orta_katmanla_bir_kez_calistirir(monkeypatch, film): ...
    assert cagri == [("baslat", 2, "orta")]

def test_sinopsis_bos_notla_onaylanmaz(film):
    with pytest.raises(ValueError): _pilot_uretici.karar_uygula(film, "sinopsis", {"not": "  "}, fake)

def test_sinopsis_notla_hikaye_onayla_cagirir(film):
    _pilot_uretici.karar_uygula(film, "sinopsis", {"not": "Uygun"}, fake)
    assert ("hikaye", ["onayla", str(film), "sinopsis", "--not", "Uygun"]) in fake.komutlar

def test_master_teslim_gecersiz_codec_reddedilir(film):
    with pytest.raises(ValueError): _pilot_uretici.karar_uygula(film, "master_teslim", {"codec": "vp9", "boyut": "3840x2160"}, fake)

def test_teslim_codec_kurguya_gecer(film):
    _pilot_uretici.teslim(film, "prores", "2560x1440", fake)
    kurgu = next(a for k, a in fake.komutlar if k == "kurgu")
    assert kurgu[kurgu.index("--codec") + 1] == "prores" and "2560x1440" in kurgu

def test_oto_karar_tanimsiz_adim_keyerror(film):
    with pytest.raises(KeyError): _pilot_uretici.oto_karar(film, "sinopsis", fake)

def test_gpu_butcesi_brief_satirindan_okunur(film):  # brief: "GPU bütçesi (en fazla kaç saat üretim): 4 saat"
    assert _pilot_uretici.gpu_butcesi_dk(film) == 240
```

`test_kurgu_codec.py`: `kurgu_cikar` argparse `--codec prores --surum master` kabul eder; `--codec vp9` `SystemExit(2)`; kodlayıcı çağrısına `prores` geçer (kodlama fonksiyonu monkeypatch).

- [ ] **Step 2: Run, expect FAIL**
- [ ] **Step 3: Implement** `_pilot_uretici.py`; `kurgu_cikar.py --codec`; `_durak3_plan` codec parametresi.
- [ ] **Step 4: Run new tests and the existing oto/kurgu suites**: `pytest skills/sinema-studyo/tests -q -k "pilot_uretici or kurgu or oto"`, Expected: PASS, eski testler kırılmaz.
- [ ] **Step 5: Commit** `feat(sinema-studyo): pilot uretici koprusu ve master teslim codec secimi`

---

### Task 4: `sinema.py pilot` alt komutu

**Files:**
- Create: `skills/sinema-studyo/scripts/pilot.py`
- Modify: `skills/sinema-studyo/scripts/sinema.py:55-60` komut tablosuna `"pilot": "pilot.py"`
- Test: `skills/sinema-studyo/tests/test_pilot.py`

**Interfaces:**
- Consumes: Task 1 `sonraki_eylem`, Task 2 `oku/yaz/olay/karar_ekle/uyari_ekle`, Task 3 `calistir/oto_karar/karar_uygula/teslim/karar_verisi/gpu_butcesi_dk`, `_adim_durumu.hesapla/tanim`.
- Produces:
  - `def durum(film: Path) -> dict`: `{"pilot": <kayıt>, "omurga": <hesapla çıktısı, her adıma "ekran" (=no, karar adımlarında bir önceki adımın no'su) eklenmiş>, "ekranlar": <workflow.json omurga.ekranlar>, "karar_verisi": <karar_bekliyorsa karar_verisi(...)>}`
  - `def yurut(film: Path, calistir=None, en_fazla: int = 200) -> dict`: döngü: `sonraki_eylem` → `calistir` ise üret (çekimden önce koruma: H3 lisansı yoksa `hata` "H3 lisansı kabul edilmedi"; `gpu_butcesi_dk` yok ya da tahmin aşıyorsa `hata` "Brief'teki GPU bütçesi yetmiyor"); `oto_karar` ise kaydet + `karar_ekle(..., "otomatik")` + `uyari_ekle("Pilot karar verdi: …")`; `karar_bekle` → `durum="karar_bekliyor"`, `karar=<tür>`, dön; `bekle`/`hata`/`bitti` → kaydet, dön. Her turda `oto.json`'daki `durdur_istendi` gibi bir durdurma bayrağına değil, `pilot.json` `durum`una bakar (duraklat olayı yürütme sırasında gelebilir).
  - `def olay_isle(film: Path, ad: str, veri: dict, calistir=None) -> dict`: `karar_ver` → `karar_uygula` + `karar_ekle(..., "yonetmen")`, `master_teslim` ise `teslim` kaydı + `teslim(...)`, sonra `sor`dan düşer ve `durum="calisiyor"`; diğerleri `_pilot_kayit.olay`. Kaydı yazar ve döner. Yürütmeyi kendisi başlatmaz. Kayıtta `is.gpu` doluyken (çekim sürüyor) gelen `geri_sar` uygulanmaz, `bekleyen_geri_sar` alanına yazılır; `yurut` GPU birimi bittikten sonra onu uygular (spec §8.4: iş kesilmez).
  - Teknik uyarılar: `yurut` her `calistir` sonrasında `_pilot_uretici.calistir`ın döndürdüğü uyarıları ve omurgada yeni `tanimsiz` olan adımları (`"<ad>: kaynağı tanımsız, tamam sayılmaz."`) `uyari_ekle` ile yazar; aynı metin ikinci kez eklenmez.
  - CLI: `pilot durum <film> --json`, `pilot olay <film> <ad> [--veri '<json>'] --json`, `pilot yurut <film> --json`. Hata çıkışı `_ortak.hata(mesaj, 2)`.

- [ ] **Step 1: Write failing tests** (gerçek `tmp_path` film iskeleti `film_root` yardımcısıyla; `_pilot_uretici` fonksiyonları monkeypatch)

```python
def test_otomatik_kipte_yurut_sinopsiste_durur(film): ...
    assert r["pilot"]["durum"] == "karar_bekliyor" and r["pilot"]["karar"] == "sinopsis"

def test_sinopsis_onayindan_sonra_master_teslime_kadar_durmaz(film):
    pilot.olay_isle(film, "karar_ver", {"karar": "sinopsis", "not": "Uygun"}); r = pilot.yurut(film, calistir=sahte)
    assert r["pilot"]["karar"] == "master_teslim"
    assert [g["kaynak"] for g in r["pilot"]["gecmis"]][0] == "yonetmen"
    assert all(g["kaynak"] == "otomatik" for g in r["pilot"]["gecmis"][1:])

def test_bos_notla_karar_ver_kaydi_degistirmez(film):
    with pytest.raises(ValueError): pilot.olay_isle(film, "karar_ver", {"karar": "sinopsis", "not": ""})
    assert _pilot_kayit.oku(film)["gecmis"] == []

def test_h3_lisansi_yoksa_cekim_baslamaz(film_lisanssiz):
    r = pilot.yurut(film_lisanssiz, calistir=sahte)
    assert r["pilot"]["durum"] == "hata" and "H3 lisansı" in r["pilot"]["son_hata"] and "baslat2" not in sahte.cagrilar

def test_gpu_butcesi_yoksa_cekim_baslamaz(film_butcesiz): ...

def test_duraklat_olayinda_yurut_bekler(film): ...

def test_cekim_surerken_geri_sar_bekletilir_ve_sonra_uygulanir(film):
    # kayitta is={"gpu": True}; geri_sar kaydi degistirmez, bekleyen_geri_sar dolar; yurut cekim bitince uygular
    ...

def test_ayni_uyari_iki_kez_eklenmez(film): ...

def test_master_teslim_secimi_teslimi_calistirir_ve_bitirir(film): ...
    assert r["pilot"]["durum"] == "bitti" and r["pilot"]["teslim"] == {"codec": "hevc10", "boyut": "3840x2160"}
```

- [ ] **Step 2: Run, expect FAIL**
- [ ] **Step 3: Implement** `pilot.py` and register in `sinema.py`.
- [ ] **Step 4: Run** `pytest skills/sinema-studyo/tests/test_pilot.py -q` (PASS) ve CLI duman testi: `vendor/videoturko/.venv/bin/python skills/sinema-studyo/scripts/sinema.py pilot durum <tmp film> --json` geçerli JSON basar.
- [ ] **Step 5: Commit** `feat(sinema-studyo): sinema.py pilot alt komutu (karar kuyrugu)`

---

### Task 5: Kaynağı tanımsız adımlar

**Files:**
- Modify: `skills/sinema-studyo/workflow.json` (`omurga.adimlar`: `motor_secimi`, `animatik`, `k3`)
- Modify: `skills/sinema-studyo/scripts/_dogrulayici.py` (yeni doğrulayıcılar)
- Test: `skills/sinema-studyo/tests/test_tanimsiz_adimlar.py`

**Interfaces:**
- Produces: doğrulayıcılar `motor_secili` (shotlist'teki her planın `engine` alanı dolu ve `h3|kod|blender` içinde), `animatik_var` (`03_previz` altında animatik mp4 var ve süresi > 0); `k3` için `"kaynak": "karar:k3"` ve `_adim_durumu.karar_durumu` içinde `k3` okuması (`onaylar.json` teslim onayı).

- [ ] **Step 1: Failing tests**: test-001 benzeri iskelette `_adim_durumu.hesapla` bu üç adım için artık `tanimsiz` dönmez; motorsuz plan → `motor_secimi` `kaldi`; animatiksiz → `animatik` `bekliyor`.
- [ ] **Step 2: Run, expect FAIL**
- [ ] **Step 3: Implement**
- [ ] **Step 4: Run** `pytest skills/sinema-studyo/tests -q -k "adim_durumu or dogrulayici or tanimsiz"` PASS
- [ ] **Step 5: Commit** `feat(sinema-studyo): motor_secimi, animatik ve k3 icin kaynak`

---

### Task 6: GUI backend uçları

**Files:**
- Create: `gui/backend/routes/pilot.py`
- Modify: `gui/backend/app.py` (router kaydı, mevcut `oto` router'ının yanına)
- Test: `gui/backend/tests/test_pilot_route.py`

**Interfaces:**
- Consumes: `runner.run_capture("pilot", [...])`, `guards.validate_slug/get_project_dir/film_arg/gpu_coordinator/check_ram_preflight/unload_mlx_and_wait`.
- Produces:
  - `GET /api/projects/{slug}/pilot` → `pilot durum --json` çıktısı (Task 4 `durum` biçimi).
  - `POST /api/projects/{slug}/pilot/olay` gövde `{"ad": Literal["basla","duraklat","devam","durdur","geri_sar","karar_ver"], "veri": dict = {}}`. `pilot olay` çalıştırır; `ad` `basla|devam|geri_sar|karar_ver` ise arka planda `pilot yurut` başlatır (GPU koordinatörüyle; çekim RAM ön kontrolü mevcut `oto` başlatıcısındaki gibi). Yanıt: güncel `durum`.
  - Hatalar: geçersiz `ad` 422; `pilot olay` çıkış 2 → 400 ve mesaj; yürütme zaten sürüyorsa `basla` → 409.

- [ ] **Step 1: Failing tests** (`conftest` film kökü; `runner` sahte)

```python
def test_pilot_durum_okunur(client, film): assert client.get("/api/projects/f/pilot").json()["pilot"]["durum"] == "bosta"
def test_bilinmeyen_olay_422(client): assert client.post("/api/projects/f/pilot/olay", json={"ad": "uc"}).status_code == 422
def test_calisirken_ikinci_basla_409(client, ...): ...
def test_gecersiz_geri_sar_400(client, ...): ...
def test_karar_ver_arkaplan_yurutmeyi_baslatir(client, ...): ...
```

- [ ] **Step 2: Run** `vendor/videoturko/.venv/bin/python -m pytest gui/backend/tests/test_pilot_route.py -q`, expect FAIL
- [ ] **Step 3: Implement**
- [ ] **Step 4: Run** route testleri ve tüm backend testleri: `pytest gui/backend/tests -q`, PASS
- [ ] **Step 5: Commit** `feat(gui): pilot durum ve olay uclari`

---

### Task 7: Uçtan uca doğrulama (GPU'suz)

**Files:**
- Test: `skills/sinema-studyo/tests/test_pilot_uctan_uca.py`

- [ ] **Step 1:** test-001 iskeletini (brief, anlatım, `onaylar.json` `kip: otomatik`, `h3_lisans_kabul: evet`) kuran ve tüm `runner_fn` komutlarını başarılı sayıp beklenen dosyaları yazan sahte çalıştırıcıyla `yurut → karar_ver sinopsis → yurut → karar_ver master_teslim → yurut` zincirini koşan test. Beklenen: tam iki `karar_bekliyor` (sinopsis, master_teslim), son durum `bitti`, `gecmis`te yönetmen kaynaklı tam iki kayıt.
- [ ] **Step 2:** `geri_sar keyframes` sonrası `yurut`un `keyframes` kararında durduğunu, sonra pilotun yeniden master teslime kadar gittiğini doğrulayan test.
- [ ] **Step 3: Run** `pytest skills/sinema-studyo/tests -q` ve `ruff check skills/sinema-studyo/scripts gui/backend`: PASS, yeni uyarı yok.
- [ ] **Step 4: Commit** `test(sinema-studyo): karar kuyrugu uctan uca`
