# Akış Tek Sayfa Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Filmi baştan sona tek sayfada, doğrusal ve yönlendirmeli bir akışla yürütmek; önce mevcut ekranlardaki çıkmazları gidermek (dilim 0), sonra yeni sayfanın kabuğunu ve salt okunur durum ucunu kurmak (dilim 1).

**Architecture:** Mevcut rehber (`_akis.hesapla`, `workflow.json`) tek doğruluk kaynağı kalır; yeni `_akis_sayfa.py` onun üstüne 4 görünür durum (yapıldı / sizden bekleniyor / eskimiş / sırada) ve bağımlılık verisini ekler, yeni `GET /api/projects/{slug}/akis-sayfa` ucu bunu sunar. Yeni sayfa ayrı bir rota olarak açılır (opt-in), mevcut bileşenler yeniden kullanılır, eski görünüm dilim 3'e kadar varsayılan kalır. Dördüncü bir sayaç yazılmaz.

**Tech Stack:** FastAPI (gui/backend), React + Vite + TypeScript (gui/frontend), vitest, pytest (`vendor/videoturko/.venv/bin/python -m pytest skills/sinema-studyo/tests gui/backend/tests mcp/tests`), ruff, tsc.

**Spec:** `docs/superpowers/specs/2026-12-01-akis-tek-sayfa-design.md` (onaylı). Gözlem kanıtı: `docs/superpowers/ux-gozlem-amat-7.md`. Görsel taslak: `docs/superpowers/specs/akis-tek-sayfa-taslak.html`.

## Global Constraints

- `git push` yok; yalnız yerel commit, her dilim/görev tek küçük commit, mesaj biçimi `<type>: <description>`.
- `CODEX-HAT.md`'ye dokunulmaz; `docs/superpowers/*.png` izlenmeyen dosyalar olarak kalır.
- Onay uydurulmaz: yönetmen onayı (`akis_onay.json`, `onaylar.json`) yalnız Hazar'ın sözüyle yazılır; testler gerçek film klasörüne değil `tmp_path` filmlerine yazar.
- Sert kapılar (bölge, H3 lisans kabulü, GPU) arayüz kilidiyle açılamaz.
- Mevcut ekranlara dilim 0 dışında dokunulmaz; yeni sayfa ayrı rota.
- Üç.js yok. Düz, köşeli, flat tasarım; yuvarlak düğme yok; okunurluk öncelikli.
- Ruff'taki 3 eski ilgisiz hata (test_audit_pipeline_fixes, test_iki_gecis_senaryo, test_uretim_kapilari) bu işin kapsamı dışı.
- Kullanıcıya görünen metin Türkçe, doğru diakritik ile.

## Review Focus

- Boş film (hiç dosya yok): `akis-sayfa` 500 vermez, tek "şimdi" = Temel bilgiler.
- İki adım aynı anda "eskimiş" ve biri "şimdi": yalnız ilk yapılmamış adım "şimdi" olur, diğerleri turuncu eskimiş kalır.
- `akis_kilit.json` bozuk/yarım JSON: uç düşmez, kilit varsayılan (sıralı) kabul edilir.
- Sert kapı adımı (kapılar) kullanıcı kilidi açsa bile "sırada" olarak kilitli döner.
- Plan listesi girdisiyle (sinopsis yok) Senaryo adımı "Önce sinopsisi onaylayın" demez.
- Aktarım sonrası tekrar basılan "Plan ve sahneleri oluştur": yapılacak iş yoksa açık mesaj, sessiz başarı değil.
- Kimlik yokken "Sahne ayrıntılarını yaz": tıklamadan önce neden pasif olduğu ve nereye gidileceği yazar.

## File Structure

| Dosya | Sorumluluk |
|---|---|
| `skills/sinema-studyo/scripts/_akis_sayfa.py` (yeni) | `_akis.hesapla` çıktısını 4 duruma, `bagli_adimlar` ve kilit bilgisine çevirir; salt okunur |
| `skills/sinema-studyo/workflow.json` (değişir) | her adıma `bagli_oldugu: [adim_id]`, `sert_kapi: bool` |
| `skills/sinema-studyo/scripts/_miks_kaynak.py` (değişir) | `_dosya_ozeti` önbelleği (yol, boyut, mtime_ns) |
| `gui/backend/routes/akis_sayfa.py` (yeni) | `GET /projects/{slug}/akis-sayfa`, `PUT /projects/{slug}/akis-kilit` |
| `gui/backend/app.py` (değişir) | yeni router kaydı |
| `gui/frontend/src/lib/akisSayfa.ts` (yeni) | tipler + `useAkisSayfa(slug)` kancası |
| `gui/frontend/src/pages/AkisSayfa/` (yeni) | `index.tsx`, `AdimMenusu.tsx`, `BaslikSatiri.tsx`, `AksiyonCubugu.tsx`, `CalismaAlani.tsx` |
| `gui/frontend/src/hooks/useRoute.ts` (değişir) | `#/film/<slug>/akis2` aşaması |
| dilim 0 dosyaları | `PlanIceAktar.tsx`, `ScenarioTab.tsx`, `SahneZenginlestir.tsx`, `StoryPanel.tsx`, `_sahne_zengin.py`, `_sureklilik.py` ve testleri |

---

## Dilim 0: Mevcut ekranlardaki çıkmazlar (gözlem satırları 2, 4, 8, 11, amat-6 günlüğü)

### Task 1: Senaryo sekmesi girdi türüne bakar (satır 4)

**Files:**
- Modify: `gui/frontend/src/components/story/ScenarioTab.tsx` (`sinOk` satırı), `gui/frontend/src/lib/story.ts` (`yapisalMi` zaten var)
- Test: `gui/frontend/src/components/story/ScenarioTabSade.test.tsx`

**Interfaces:**
- Consumes: `yapisalMi(story: Story): boolean` (`lib/story.ts`), `story.sinopsis.durum`.
- Produces: `ScenarioTab` içinde `sinOk = yapisalMi(story) || story.sinopsis.durum === 'onayli'`.

- [ ] **Step 1:** Test yaz: `plan_listesi` girdili story (sinopsis `durum: 'yok'`) ile "Sahne listesini yaz" düğmesi etkin ve "Önce sinopsisi onaylayın" metni yok; düz anlatım girdili story'de pasif ve metin var.
- [ ] **Step 2:** `npx vitest run ScenarioTabSade` ile kırmızı gör.
- [ ] **Step 3:** `sinOk` ifadesini `yapisalMi`'yi hesaba katacak şekilde düzelt (backend `hikaye.py:_onayli_sinopsis` doğrudan yolda sinopsis aramıyor; davranış eşleşmeli).
- [ ] **Step 4:** Test yeşil; `npx tsc --noEmit`.
- [ ] **Step 5:** Commit `fix: senaryo sekmesi yapisal girdide sinopsis onayi istemez`.

### Task 2: Plan ve sahneleri oluştur, çıkmaz kalmasın (satır 11, amat-6 günlüğü)

**Files:**
- Modify: `gui/frontend/src/components/story/PlanIceAktar.tsx` (onay düğmesi ~satır 72)
- Test: `gui/frontend/src/components/story/PlanIceAktarGuvenli.test.tsx`

**Interfaces:**
- Consumes: önizleme gövdesi `{yazildi, planlar: string[], sahneler: number, atlanan: [], yedek}`.
- Produces: onay düğmesi `planlar.length > 0 || sahneler > 0` iken görünür; ikisi de 0 ise "Aktarılacak yeni plan ya da sahne yok; her şey zaten aktarılmış." metni; `atlanan` nedenleri her zaman listelenir.

- [ ] **Step 1:** İki test: (a) önizleme `planlar: []`, `sahneler: 2` iken onay düğmesi var; (b) ikisi de boşken açıklayıcı metin var, düğme yok, `atlanan` nedeni görünüyor.
- [ ] **Step 2:** Kırmızı gör (`npx vitest run PlanIceAktarGuvenli`).
- [ ] **Step 3:** Koşulu ve metni uygula.
- [ ] **Step 4:** Yeşil + tsc.
- [ ] **Step 5:** Commit `fix: plan aktarma onayi yalniz sahne olsa da gorunur, bos durumda aciklar`.

### Task 3: Sahne ayrıntısı ön koşulu tıklamadan önce görünür (amat-6: 422 ×3)

**Files:**
- Modify: `gui/frontend/src/components/story/SahneZenginlestir.tsx`, `skills/sinema-studyo/scripts/_sahne_zengin.py:122` (iletinin yönlendirmesi)
- Test: `gui/frontend/src/components/story/SahneZenginlestir.test.tsx`, `skills/sinema-studyo/tests/test_sahne_zengin.py`

**Interfaces:**
- Consumes: kayıtlı kimlik sayısı için `story` içinde ya da `/story/hazirlik` yanıtında bulunan mevcut alan (yoksa `GET /projects/{slug}/continuity` yanıtındaki karakter+mekân+nesne toplamı).
- Produces: kimlik toplamı 0 iken düğme pasif ve yanında "Önce Görsel dünya > Kadro ve mekânlar bölümünde kimlikleri kabul edin" bağlantısı; backend 422 iletisi aynı yolu söyler.

- [ ] **Step 1:** Frontend testi: kimlik yok → düğme `disabled` ve yönlendirme bağlantısı; kimlik var → etkin. Backend testi: `oner` kimliksiz 422 ve iletide "Görsel dünya > Kadro ve mekânlar" geçer.
- [ ] **Step 2:** Kırmızı gör (vitest + `pytest skills/sinema-studyo/tests/test_sahne_zengin.py`).
- [ ] **Step 3:** Uygula: iletiyi `_sahne_zengin.py:122`'de güncelle, bileşende ön koşulu hesapla.
- [ ] **Step 4:** İkisi de yeşil.
- [ ] **Step 5:** Commit `fix: sahne ayrintisi on kosulu tiklamadan once gorunur ve dogru yeri gosterir`.

### Task 4: Anlatım kaydı görünür geri bildirim verir (satır 2, 8 kez Kaydet)

**Files:**
- Modify: `gui/frontend/src/components/StoryPanel.tsx:60` (`saveAnlatim`) ve Kaydet düğmesinin bulunduğu bileşen
- Test: `gui/frontend/src/components/StoryPanelKaydet.test.tsx` (yeni)

**Interfaces:**
- Produces: kayıttan sonra düğme yanında "Kaydedildi · HH:MM" (değişiklik yoksa "Değişiklik yok"); kayıt sırasında düğme pasif.

- [ ] **Step 1:** Test: Kaydet'e basınca `PUT /brief/anlatim` çağrılır ve "Kaydedildi" metni belirir; metin değişmeden ikinci basışta "Değişiklik yok".
- [ ] **Step 2:** Kırmızı gör.
- [ ] **Step 3:** `saveAnlatim` son kaydedilen metni tutar ve durum metnini döndürür.
- [ ] **Step 4:** Yeşil + tsc.
- [ ] **Step 5:** Commit `fix: anlatim kaydi gorunur geri bildirim verir`.

### Task 5: Dönüşüm uyarısı anlaşılır (satır 8)

**Files:**
- Modify: `skills/sinema-studyo/scripts/_sureklilik.py:423`
- Test: `skills/sinema-studyo/tests/` içindeki mevcut `_sureklilik` önerisi testi (uyarı metnini arayan test varsa güncellenir, yoksa yeni `test_sureklilik_donusum_uyari.py`)

**Interfaces:** Uyarı metni: "Dönüşüm: hikâyede bir dönüşüm geçiyor ama 2'den az karakter kayıtlı. Dönüşüm sonrası biçimi ayrı bir karakter olarak ekleyin (Kadro ve mekânlar > Karakter ekle). Zorunlu değil, öneridir." Başka kodun bu metne eşleşmediği `grep` ile doğrulanır.

- [ ] **Step 1:** Test: kayıtsız dönüşümlü hikâyede uyarı "öneridir" ve "Karakter ekle" içerir.
- [ ] **Step 2:** Kırmızı gör.
- [ ] **Step 3:** Metni değiştir.
- [ ] **Step 4:** Tüm `skills/sinema-studyo/tests` yeşil.
- [ ] **Step 5:** Commit `fix: donusum uyarisi Turkce ve yonlendirici`.

---

## Dilim 1: Kabuk + durum ucu (yeni rota, salt okunur)

### Task 6: `_dosya_ozeti` önbelleği

**Files:**
- Modify: `skills/sinema-studyo/scripts/_miks_kaynak.py`
- Test: `skills/sinema-studyo/tests/test_miks_kaynak.py`

**Interfaces:** `_dosya_ozeti(p: Path) -> dict` aynı imza; anahtar `(str(p), size, mtime_ns)`; dosya değişince yeniden hesaplanır.

- [ ] **Step 1:** Test: iki çağrıda hash fonksiyonu bir kez çalışır (sayaç mock'u); dosya yazılınca tekrar çalışır.
- [ ] **Step 2:** Kırmızı gör.
- [ ] **Step 3:** `functools`/sözlük ile önbellek; fail-closed davranışı değişmez (mevcut testler yeşil).
- [ ] **Step 4:** Yeşil.
- [ ] **Step 5:** Commit `perf: miks kaynak ozeti onbellegi`.

### Task 7: `workflow.json` bağımlılık verisi

**Files:**
- Modify: `skills/sinema-studyo/workflow.json`
- Test: `skills/sinema-studyo/tests/test_akis.py`

**Interfaces:** Her adımda `bagli_oldugu: list[str]` (üst adım kimlikleri; yalnız gerçek sinyali olanlar) ve `sert_kapi: bool` (yalnız `kapilar` true).

- [ ] **Step 1:** Test: `tanim()["adimlar"]` içinde her adım `bagli_oldugu` listesine sahip, tüm kimlikler mevcut adımlara işaret eder, döngü yok, yalnız `kapilar` `sert_kapi`.
- [ ] **Step 2:** Kırmızı; **Step 3:** veriyi ekle (örn. `senaryo` → `[anlatim, kimlikler]`, `gorsel_kimlik` → `[kimlikler, senaryo]`); **Step 4:** `test_akis.py` yeşil; **Step 5:** Commit `feat: workflow adimlarina bagli_oldugu ve sert_kapi`.

### Task 8: `_akis_sayfa.py` 4 durumlu model

**Files:**
- Create: `skills/sinema-studyo/scripts/_akis_sayfa.py`
- Test: `skills/sinema-studyo/tests/test_akis_sayfa.py`

**Interfaces:**
- Consumes: `_akis.hesapla(film) -> dict` (adımlar: `id`, `durum` yapildi/simdi/kilitli, `bayat`).
- Produces: `hesapla_sayfa(film: Path) -> dict` = `{"adimlar": [{"id","ad","aciklama","durum": "yapildi"|"bekleniyor"|"eskimis"|"sirada","bagli_adimlar":[...],"sert_kapi":bool,"kilit":"sirali"|"acik"}], "simdi": str|None, "toplam": int, "yapilan": int}` ve `kilit_yaz(film, adim_id|None, acik: bool, neden: str)` → `00_brief/akis_kilit.json`.
- Kurallar: tek "bekleniyor" = ilk yapılmamış adım (eskimiş adım yapılmamış sayılır); diğer eskimişler "eskimis"; sonrakiler "sirada"; kullanıcı kilidi açtığı adım "sirada" yerine tıklanabilir ama durumu aynı kalır; `sert_kapi` adımı kilit açık olsa da "sirada".

- [ ] **Step 1:** Testler (hepsi `tmp_path` filmleri): boş film → `simdi == "temel"`; 3 yapıldı + 1 bayat → simdi bayat adımdır, sonraki "sirada"; iki bayat → biri bekleniyor, biri eskimis; `kilit_yaz` sonrası kayıt neden ile okunur; bozuk `akis_kilit.json` → varsayılan "sirali"; sert kapı kilit açıkken de "sirada".
- [ ] **Step 2:** Kırmızı gör.
- [ ] **Step 3:** Modülü yaz; `_akis.hesapla` çıktısını yeniden hesaplamaz, yalnız dönüştürür (dördüncü sayaç yok).
- [ ] **Step 4:** Yeşil.
- [ ] **Step 5:** Commit `feat: akis sayfa modeli (4 gorunur durum, kilit kaydi)`.

### Task 9: `akis-sayfa` ve `akis-kilit` uçları

**Files:**
- Create: `gui/backend/routes/akis_sayfa.py`
- Modify: `gui/backend/app.py` (router kaydı, `akis` ile aynı desen)
- Test: `gui/backend/tests/test_akis_sayfa_route.py`

**Interfaces:** `GET /projects/{slug}/akis-sayfa` → `hesapla_sayfa`; `PUT /projects/{slug}/akis-kilit` gövde `{adim: str|null, acik: bool, neden: str}` → güncel sayfa durumu. `asyncio.to_thread`, `validate_slug`, `get_project_dir` kullanılır; salt okunur uç dosya yazmaz.

- [ ] **Step 1:** Testler: GET 200 ve şema; bilinmeyen slug 404; PUT kilit yazar, `neden` boşsa 422; GET sonrası film klasöründe yeni dosya oluşmaz.
- [ ] **Step 2:** Kırmızı; **Step 3:** uygula; **Step 4:** `pytest gui/backend/tests` yeşil; **Step 5:** Commit `feat: akis-sayfa ve akis-kilit uclari`.

### Task 10: Frontend tipleri ve veri kancası

**Files:**
- Create: `gui/frontend/src/lib/akisSayfa.ts`
- Test: `gui/frontend/src/lib/akisSayfa.test.ts`

**Interfaces:** `type AkisSayfa`, `type SayfaAdim` (`durum: 'yapildi'|'bekleniyor'|'eskimis'|'sirada'`); `useAkisSayfa(slug): { veri, yukleniyor, hata, yenile }`; adım değişiminde, kayıt/onay sonrası ve sekme odağa dönünce `yenile`, 5 sn'den sık değil.

- [ ] **Step 1:** Test: kanca fetch'i çağırır, hatada `hata` doluyken eski `veri` korunur, `yenile` çağrısı aralığa uyar (fake timers).
- [ ] **Step 2-4:** Kırmızı → uygula → yeşil + tsc.
- [ ] **Step 5:** Commit `feat: akisSayfa tipleri ve useAkisSayfa`.

### Task 11: Sayfa kabuğu ve rota

**Files:**
- Create: `gui/frontend/src/pages/AkisSayfa/{index.tsx,AdimMenusu.tsx,BaslikSatiri.tsx,AksiyonCubugu.tsx,CalismaAlani.tsx}` ve stil
- Modify: `gui/frontend/src/hooks/useRoute.ts` (yeni aşama `akis2`), eski Akış sayfasına "Yeni görünüm" bağlantısı, yeni sayfaya "Eski görünüm" bağlantısı
- Test: `gui/frontend/src/pages/AkisSayfa/AkisSayfa.test.tsx`

**Interfaces:** Yerleşim taslağa uyar: üst menü (yapıldı = yeşil alt şerit, bekleniyor = kırmızı şerit + "sizden bekleniyor", eskimiş = turuncu, sırada = ⊘); menünün altında tek satır üç sütun (adım adı · açıklama · "Şimdi · adım n/8"); çalışma alanı; yapışkan alt eylem çubuğu. Bu dilimde çalışma alanı yalnız ilgili eski ekrana giden bağlantı + adımın `neden` metnini gösterir (içerik dilim 2).

- [ ] **Step 1:** Testler: 8 adım menüde, tek "bekleniyor" şeridi; "sırada" adım tıklanınca neden metni ve "kilidi aç" görünür; eskimiş adım turuncu sınıf; rota `#/film/f/akis2` sayfayı açar, `#/film/f/akis` eskisini.
- [ ] **Step 2:** Kırmızı; **Step 3:** uygula (yuvarlak köşe yok, flat); **Step 4:** `npx vitest run`, `npx tsc --noEmit`, `npm run build` yeşil; tarayıcıda (Studio, tab-4 dışı yeni sekme) görsel kontrol ve ekran görüntüsü.
- [ ] **Step 5:** Commit `feat: akis tek sayfa kabugu (opt-in rota)`.

---

## Dilim 2-4 (özet; her biri kendi plan/kabul turunda ayrıntılanır)

- **Dilim 2: Adım içerikleri.** Çalışma alanına adım adım mevcut bileşenler gömülür (Temel bilgiler, Anlatım, Ton ve stil, Sahneler, Kadro ve mekânlar, Senaryo, Önizleme ve kilit, Kapılar); her adımda "Kaydet" ile "Onayla" ayrımı, onay ekranı neyi onayladığını gösterir, not alanı görünür ("not yok" uyarısı); GPU meşgul 409 iletisi kimin işi olduğunu ve bekleme yolunu söyler; kaydet sonrası otomatik sıradaki adıma yönlendirme.
- **Dilim 3: Varsayılan yap.** Yeni sayfa varsayılan, "Eski görünüm" bağlantısı kalır; kabul ölçütleri (tasarım belgesi bölüm 12) amat-8 gibi sıfırdan bir filmle uçtan uca doğrulanır; eski sayfa yalnız 8 adım içeriği + kabul ölçütleri sağlandıktan sonra kaldırılır.
- **Dilim 4: Eskimiş sinyalleri ve cila.** `bagli_oldugu` grafiği üzerinden yalnız gerçek sinyali olan bağımlılıklarda eskimiş; "bağlı adımlar" satırı; klavye gezinmesi, mobil/dar ekran, erişilebilirlik gözden geçirmesi.

## Self-Review

1. **Spec kapsamı:** 4 durum, tek "şimdi", yumuşak kilit + neden kaydı, sert kapılar, `bagli_oldugu`, `akis-sayfa` ucu, yenileme kuralları, opt-in rota → Task 7-11. Dilim 2-4 özet olarak kapsandı. Kapsam dışı: Three.js (yok).
2. **Adım taraması:** Her adım test/imza/komut ile belirli; gövde yazılmadı.
3. **Tür tutarlılığı:** Durum anahtarları `yapildi|bekleniyor|eskimis|sirada` Task 8, 9, 10, 11'de aynı; `hesapla_sayfa`/`kilit_yaz` adları sabit.
4. **Review Focus:** Her satırın testi: boş film, çift eskimiş, bozuk kilit, sert kapı → Task 8; plan listesi → Task 1; tekrar aktarım → Task 2; kimlik yok → Task 3.
5. **Oran:** Belge tasarım belgesinden kısa; kod blokları yok.
