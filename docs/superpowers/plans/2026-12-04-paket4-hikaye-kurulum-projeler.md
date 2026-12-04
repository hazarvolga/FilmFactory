# Paket 4: Hikâye denetimleri, sahne sırası, MLX ve proje temizliği Uygulama Planı

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development. Adımlar `- [ ]` ile izlenir.

**Hedef:** Envanterde kalan son P1'ler SPA'ya gelsin. Bunlar şunlar:
- Hikâye'de "Kontroller" sekmesi: bağlantı denetimi ve plan hazırlığı.
- Kayıtsız önerileri Süreklilik'e terfi ettirme ya da yok sayma.
- Sahne silme ve sıralama.
- Kurulum'da MLX-Serve başlatma ve modelleri boşaltma.
- Projeler'de onaylı proje temizliği.

**Mimari:** Arka uç değişmez, yalnız sahne kaydının alan korumasını sabitleyen bir test eklenir. Geri kalanı `codex-gui-spa` içinde. Her görev kendi proxy kuralını onu kullanan bileşenle birlikte ekler. Gövde ya da sorgu taşıyan her yeni yazma ucunun dar bir doğrulayıcısı olur; bilinmeyen anahtar 422 ile reddedilir ve arka uca gitmez. Yazma yapan her eylem `ConfirmDialog` ile onaylanır. `run` `undefined` dönerse pencere hata satırıyla açık kalır.

**Teknoloji:** Python (FastAPI, pytest), Next 16 SPA (vitest).

**Kaynak:**
- Envanter: `docs/superpowers/eski-gui-spa-envanter.md` §3, §13, §14, §19.2, §20.1, §20.3, §20.5, §22.
- Arka uç:
  - `gui/backend/routes/story.py:291,338,346,424`
  - `gui/backend/routes/adimlar.py:89,97`
  - `gui/backend/routes/system.py:364-407`
  - `gui/backend/routes/projects.py:339-350`
  - `skills/sinema-studyo/scripts/hikaye.py:518-537`
  - `_senaryo.py:563-592`
  - `_hazirlik.py:31-65`
  - `_sureklilik.py:823-912`
- Eski GUI davranışı:
  - `gui/frontend/src/components/story/LinksTab.tsx:56-105`
  - `PromoteSuggestions.tsx`, `lib/promote.ts`
  - `ScenarioTab.tsx:45-51,118-120`
  - `KurulumPage.tsx:70-84`
  - `ProjectCleanupModal.tsx`

## Genel Kısıtlar
- Dal: `feat/paket4-hikaye-kurulum-projeler` (FilmFactory ve SPA, main'den).
- Ajan onay yazmaz, not uydurmaz, `--kapi-atla` kullanmaz. Terfi, yok sayma, sahne silme, MLX boşaltma ve temizlik yalnız yönetmenin onay penceresinde bastığı düğmeyle olur. Arayüz kendiliğinden toplu terfi ya da temizlik yapmaz.
- **Kalıcı silme SPA'dan yapılmaz.** Temizlik her zaman Çöp Sepeti'ne taşır. Proxy `permanent: true` gövdesini 422 ile reddeder.
- **MLX `force` kapalı.** Proxy `system/mlx/unload` isteğinde herhangi bir sorgu anahtarını (`force` dahil) 422 ile reddeder. GPU kilidi varken arka ucun 409'u olduğu gibi gösterilir.
- Doğrulayıcılarda anahtar denetimi `Object.hasOwn` ile yapılır. Prototip anahtarı (`constructor`, `__proto__`) false döner, istisna fırlatmaz.
- Gerçek GPU işi, sunucu yeniden başlatma ve push yok. Testler canlı film verisine (`codex-gui-spa/.runtime/filmler`) dokunmaz.
- `pnpm run build` / `pnpm typecheck` yok. Kullanılacak komutlar: `pnpm tsc --noEmit`, `pnpm vitest run`, arka uç için `vendor/videoturko/.venv/bin/python -m pytest`.
- Türkçe metin; "adeta", "büyüleyici" ve uzun tire yok. Yeni dosyalar 400 satırı geçmez. `components/story.tsx` (423) bu paketle büyümez; yeni parçalar ayrı dosyalara gider.
- Commit sonu `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Kapsam dışı (bilerek)
Aşağıdakiler P2/P3 ve sonraki paketlere kalıyor:
- Sinopsis/sahne/senaryo üretim ve onay düğmeleri (pilotsuz kullanım).
- Replik ve ses notu alanlarının düzenleyicisi.
- Kapsama haritası, ses taslağı.
- Kalite politikası ve model seçimi yazımı, bulut API yazımı, MCP kurulumu.
- Sahne silinince ona bağlı planların otomatik taşınması. Bu pakette yalnız uyarılır; planlar Kontroller'de "sahnesiz plan" olarak görünür.

## İnceleme Odağı
1. Sahne silme ya da sıralamadan sonra kayıt, ekranda görünmeyen alanları (`replik`, `ses`, `karakterler`, `planlar`, `detay`) düşürmez. Test: arka uçta bu alanlarla `PUT story/senaryo` → alanlar korunur, `no` 1..N olur. SPA'da `moveScene`/`removeScene` nesneleri bütün taşır.
2. Son kalan sahne silinemez; arka uç boş listeyi reddediyor. Düğme kapalıdır ve "En az bir sahne kalmalı." görünür.
3. Temizlikte kalıcı silme yolu yoktur. Test: `validCleanup({ mode: 'ara_dosyalar', confirm_slug: '', permanent: true })` false ve route 422 döner, `fetch` çağrılmaz. "Tüm proje" modunda yazılan ad film adıyla aynı değilse onay kapalıdır.
4. `system/mlx/unload?force=true` proxy'de 422 alır ve arka uca gitmez. GPU meşgulken gelen 409 metni pencerede görünür, pencere açık kalır.
5. Terfi başarısız olursa (`run` undefined) liste değişmez ve hata görünür. "Hepsini terfi et" onay penceresinde yedek alındığı yazılır. Başarıda gelen `eklenen`/`atlanan` sayıları gösterilir.

---

### Görev 1: Arka uç: sahne kaydının alan korumasını sabitle
**Dosyalar:** test `gui/backend/tests/test_story_scenes_roundtrip.py` (yalnız test; üretim kodu değişmez).

**Arayüzler:**
- Kullanır: `PUT /api/projects/{slug}/story/senaryo` gövdesi `{ sahneler: [...] }`.
- Davranış: `hikaye kaydet senaryo` `no`'yu 1..N yeniden numaralar, `id`'yi korur ve gönderilen `replik`, `ses`, `karakterler`, `planlar` alanlarını korur.

- [ ] Test (geçici film kökü, `tmp_path` ile; var olan story testlerinin fikstürünü izle). Üç sahne gönder; ikincisinde `replik: [{karakter, metin}]`, `ses: {ortam, muzik, efekt}`, `planlar: ['p1']` olsun. Sıra `[s3, s1, s2]` olsun.
  - Kayıttan sonra `senaryo.json` sahne sırası `s3, s1, s2` ve `no` değerleri `1, 2, 3`.
  - `s2`'nin `replik`, `ses` ve `planlar` alanları aynen duruyor.
- [ ] Boş liste 4xx döner (mevcut davranış).
- [ ] Test önce çalıştırılır. Arka uç zaten doğruysa yeşil geçer; rapora "davranış sabitlendi" yazılır. Kırmızı çıkarsa durulur ve controller'a bildirilir, üretim kodu düzeltilmez.
- [ ] `ruff` temiz; commit `test(hikaye): sahne kaydi alan korumasi ve yeniden numaralama (Paket4 G1)`.

### Görev 2: Hikâye "Kontroller" sekmesi (salt okuma)
**Dosyalar:**
- Oluştur: `lib/story-checks.ts`, `components/story-checks.tsx`.
- Değiştir: `components/story.tsx` (yeni sekme `kontroller`, yalnız bileşeni çağırır), `lib/proxy-policy.ts`.
- Test: `test/story-checks.test.tsx`, `test/proxy-policy.test.ts`.

**Arayüzler:**
- Proxy: GET `^projects/{slug}/story/baglanti$` ve GET `^projects/{slug}/story/hazirlik$`.
- `lib/story-checks.ts`:
  - `checkSummary(baglanti: Data): { counters: { label: string; value: number }[]; missing: Data[]; unused: { tur: string; adlar: string[] }[]; plansWithoutScene: string[]; scenesWithoutPlan: string[]; scenesWithoutSound: string[]; clean: boolean }`.
  - Sayaç etiketleri: Sahne, Plan, Karakter, Mekân, Saat, Nesne (`sayilar` anahtarlarından).
  - `clean` şu dört liste boşken true: `eksik_kayit`, `kullanilmayan`, `planlar_sahnesiz`, `sahne_planisiz`.
- `StoryChecks({ slug, demo })`:
  - Sekme açılınca iki GET.
  - Sayaç kartları, "Senaryoda var, Süreklilik'te yok" listesi (`eksik_kayit`: ad, tür, sahne numaraları), "Süreklilik'te var, sahnede yok", "Planı olmayan sahneler", "Sahnesi olmayan planlar".
  - Plan hazırlık tablosu (`hazirlik.planlar`: kimlik, ışık, kamera, ses, niyet; tamamlananlar işaretli).
  - `film_kilitleri_sablon` true ise "Film kilitleri şablon hâlinde." uyarısı.
  - Temizse "Bağlantılar temiz." görünür.
  - Satır eylemleri yok; onlar Görev 3'te `missing` satırlarına eklenir.
  - Bir GET başarısızsa sekmede "Denetim yüklenemedi." görünür ve diğer sekmeler etkilenmez.

- [ ] Kırmızı testler:
  - `checkSummary` örnek veride doğru sayaç ve listeleri üretir.
  - `kullanilmayan` içinde boş gruplar atlanır.
  - Tüm listeler boşken `clean` true.
  - Bileşen iki GET'i doğru yola atar.
  - `eksik_kayit` satırında ad ve "Sahne 2, 4" görünür.
  - Şablon kilit uyarısı görünür.
  - GET başarısızken hata satırı görünür.
  - Proxy: iki GET izinli; aynı yollara POST izinsiz.
- [ ] Uygula; `story.tsx` satır sayısı artmaz (sekme listesine bir girdi ve bir çağrı; gerekirse küçük bir parça dışarı taşınır). Testler yeşil; commit `feat(hikaye): kontroller sekmesi, baglanti ve plan hazirligi (Paket4 G2)`.

### Görev 3: Kayıtsız öneri terfisi ve yok sayma
**Dosyalar:**
- Oluştur: `components/promote-suggestions.tsx`.
- Değiştir: `components/story-checks.tsx` (her `missing` satırına eylemler ve üstte toplu çubuk), `lib/proxy-policy.ts`, `app/api/studio/[...path]/route.ts`.
- Test: `test/promote-suggestions.test.tsx`, `test/proxy-policy.test.ts`, `test/route-writes.test.ts`.

**Arayüzler:**
- Proxy:
  - POST `^projects/{slug}/story/promote-suggestions$`. `validPromote(body: unknown): boolean`: ya `{ adlar: string[] }` (1–50 öğe, her biri kırpılınca 1–80 karakter) ya da `{ tumu: true }`; ikisi birden ya da başka anahtar false.
  - POST `^projects/{slug}/kayitsiz-oneriler/yok-say$`. `validIgnoreSuggestion(body: unknown): boolean`: `ad` 1–80 karakter, `tur` isteğe bağlı ve `karakter|mekan|saat|nesne` olur, başka anahtar olamaz.
  - Route iki uçta geçersiz gövdeye 422 döner: "Öneri isteği geçersiz."
- Satır eylemleri:
  - "Süreklilik'e ekle" → onay penceresi: "<ad> Süreklilik'e <tür> olarak eklenir. continuity.json'un yedeği alınır." Onayda `{ adlar: [ad] }` gönderilir.
  - "Yok say" → onay penceresi: "<ad> bu filmde öneri listesinden çıkarılır." Onayda `{ ad, tur }` gönderilir.
- Toplu çubuk: "Hepsini terfi et (N)" → onay penceresi, "N öneri Süreklilik'e eklenir. continuity.json'un yedeği alınır." Onayda `{ tumu: true }` gönderilir.
- Başarıda "N öğe eklendi, M öğe zaten kayıtlıydı." görünür ve iki denetim GET'i yenilenir. `run` undefined dönerse pencere açık kalır: "İşlem tamamlanamadı. Ayrıntı sayfanın üstünde."
- Demo'da tüm eylemler kapalı.

- [ ] Kırmızı testler:
  - Tek ekle gövdesi `{ adlar: ['Ayşe'] }`.
  - Vazgeç isteği atmaz.
  - Toplu terfi gövdesi `{ tumu: true }`.
  - Yok say gövdesi `{ ad, tur }`.
  - Başarıda sonuç metni ve yenileme çağrısı.
  - `undefined` dönüşte pencere açık ve hata metni.
  - `validPromote` için: `{adlar:[]}` false, 51 öğe false, `{adlar:['a'],tumu:true}` false, `{tumu:false}` false, `constructor` anahtarı false (istisna yok).
  - `validIgnoreSuggestion` için: `tur:'x'` false, boş `ad` false.
  - Route geçersiz gövdede 422 döner, `fetch` çağrılmaz.
- [ ] Uygula; testler yeşil; commit `feat(hikaye): kayitsiz oneri terfisi ve yok sayma (Paket4 G3)`.

### Görev 4: Sahne silme ve sıralama
**Dosyalar:**
- Oluştur: `lib/scene-ops.ts`, `components/scene-order.tsx`.
- Değiştir: `components/story.tsx` (sahne listesi satırları bileşene taşınır; satır sayısı düşer).
- Test: `test/scene-ops.test.ts`, `test/scene-order.test.tsx`.

**Arayüzler:**
- `lib/scene-ops.ts`:
  - `moveScene(sahneler: Data[], index: number, dir: -1 | 1): Data[]`: komşuyla yer değiştirir. Sınırda girdiyle aynı içerikte yeni dizi döner.
  - `removeScene(sahneler: Data[], index: number): Data[] | string`: tek sahne kaldıysa "En az bir sahne kalmalı." döner.
  - İki işlem de sonunda `no`'yu 1..N yeniden numaralar. Diğer tüm alanlar nesneyle birlikte taşınır. Girdi diziler değişmez.
- `SceneOrder({ scenes, selected, onSelect, onChange, demo, approved })`:
  - Her satırda "Yukarı taşı", "Aşağı taşı", "Sahneyi sil".
  - Silme onay penceresi açar (destructive). Pencerede sahne başlığı yazar. Sahnenin `planlar` alanında N > 0 plan varsa "Bu sahneye bağlı N plan sahnesiz kalır." yazar. `approved` ise "Kaydedince senaryo onayı bayatlar." yazar.
  - Değişiklikler var olan taslak durumuna (`setScenes`) yazılır. Kalıcı kayıt mevcut "Sahneleri kaydet" düğmesiyle olur.
  - Silmeden sonra seçim geçerli bir sahneye kayar.

- [ ] Kırmızı testler:
  - `moveScene` için: sıra ve `no` doğru; `replik`/`ses`/`planlar` korunur; sınırda değişiklik yok; `Object.freeze` girdiyle istisna yok.
  - `removeScene` için: numaralama doğru; tek sahnede neden metni.
  - Bileşen için:
    - Yukarı/aşağı `onChange`'i yeni sırayla çağırır.
    - Sil penceresinde Vazgeç değişiklik yapmaz.
    - Bağlı plan uyarısı ve onay bayatlama satırı koşula göre görünür.
    - Tek sahnede sil kapalı ve neden görünür.
    - Demo'da düğmeler kapalı.
- [ ] Uygula; `story.tsx` satır sayısı düşer. Testler yeşil; commit `feat(hikaye): sahne silme ve siralama (Paket4 G4)`.

### Görev 5: Kurulum'da MLX-Serve başlat ve modelleri boşalt
**Dosyalar:**
- Oluştur: `components/mlx-controls.tsx`.
- Değiştir: `components/workspace.tsx` (Kurulum'daki bellek kartının altına), `lib/proxy-policy.ts`, `app/api/studio/[...path]/route.ts`.
- Test: `test/mlx-controls.test.tsx`, `test/proxy-policy.test.ts` (satır ~156'daki "unload izinsiz" beklentisi yeni kurala göre değişir), `test/route-writes.test.ts`.

**Arayüzler:**
- Proxy: POST `^system/mlx/unload$` ve POST `^system/mlx/launch$`. `validEmptyQuery(query: URLSearchParams): boolean`: anahtar yoksa true. İki yolda da sorgu doluysa route 422 döner ("Bu istek sorgu kabul etmez."). Gövde gönderilmez.
- `MlxControls({ online, busy, run, reload })`:
  - "RAM / Modelleri Boşalt" → onay penceresi: "MLX-Serve'deki yüklü modeller bellekten çıkarılır. Çalışan bir GPU işi varsa işlem yapılmaz."
  - Başarıda "N model boşaltıldı · X GB serbest kaldı." görünür (`count`, `mlx_rss_freed_gb`). `bellek_serbest_birakilmadi` true ise arka ucun `bellek_ipucu` metni de görünür.
  - 409 ya da başka hatada pencere açık kalır ve yanıttaki `detail` görünür.
  - "MLX-Serve'i aç" yalnız `online` false iken görünür. Onay penceresi gerekmez (uygulama açar, veri değiştirmez). Başarıda telemetri yenilenir.
- `lib/preparation.ts`'teki `RAM_LOW_LINE` metni ("Kurulum'da RAM / Modelleri Boşalt'ı kullanın") böylece gerçek bir düğmeyi gösterir hâle gelir. Metin değişmez.

- [ ] Kırmızı testler:
  - Boşalt penceresinde Vazgeç istek atmaz.
  - Onayda POST `system/mlx/unload` sorgusuz gider.
  - Sonuç metni sayı ve GB ile görünür; ipucu koşula göre görünür.
  - 409'da pencere açık ve `detail` görünür.
  - Aç düğmesi `online` true iken yok, false iken POST `system/mlx/launch` atar.
  - Proxy: iki POST izinli; `?force=true` route'ta 422 ve `fetch` yok; GET izinsiz.
- [ ] Uygula; testler yeşil; commit `feat(kurulum): MLX-Serve ac ve modelleri bosalt (Paket4 G5)`.

### Görev 6: Projeler'de onaylı proje temizliği (yalnız Çöp Sepeti)
**Dosyalar:**
- Oluştur: `components/project-cleanup.tsx`.
- Değiştir: `components/workspace.tsx` (Projeler listesindeki satıra "Temizle"), `lib/proxy-policy.ts`, `app/api/studio/[...path]/route.ts`.
- Test: `test/project-cleanup.test.tsx`, `test/proxy-policy.test.ts`, `test/route-writes.test.ts`.

**Arayüzler:**
- Proxy:
  - GET `^projects/{slug}/disk$`.
  - POST `^projects/{slug}/cleanup$`. `validCleanup(body: unknown): boolean`: `mode` `ara_dosyalar|tum_proje` olur; `confirm_slug` string olur; `permanent` yoksa ya da `false` ise geçer; başka anahtar olamaz.
  - Route geçersiz gövdeye 422 döner: "Temizlik isteği geçersiz."
- `ProjectCleanup({ slug, title, demo, run, reload })`: "Temizle" düğmesi pencere açar, pencere açılınca `GET disk` gelir. İki seçenek var:
  - **Ara dosyalar** (varsayılan):
    - Pencerede "X temizlenecek · Y korunacak" yazar (`temizlenebilir_bayt`, `korunacak_bayt`; okunur MB/GB biçimi). Ayrıca "Ara çekimler, keyframe'ler ve geçici sesler Çöp Sepeti'ne taşınır. Teslim, arşiv, brief ve senaryo korunur." yazar.
    - `temizlenebilir_bayt` 0 ise onay kapalıdır ve "Temizlenecek ara dosya yok." görünür.
    - Onayda gövde `{ mode: 'ara_dosyalar', confirm_slug: '', permanent: false }`.
  - **Tüm proje**:
    - Pencerede "Filmin tüm klasörü Çöp Sepeti'ne taşınır. Onaylamak için film adını yazın: <slug>" yazar ve bir metin alanı vardır.
    - Yazılan, slug ile birebir aynı değilse onay kapalıdır.
    - Onayda gövde `{ mode: 'tum_proje', confirm_slug: <slug>, permanent: false }`.
    - Başarıda proje listesi yenilenir.
  - Kalıcı silme seçeneği yoktur.
  - Başarıda pencerede "Çöp Sepeti'ne taşındı: <cop_yolu>" yazar.
  - 409'da (GPU ya da iş meşgul) pencere açık kalır ve `detail` görünür.
- Demo ve örnek film (kilitli) için "Temizle" görünmez.

- [ ] Kırmızı testler:
  - Pencere açılınca GET `disk` atılır.
  - Ara dosyalarda gövde doğru gider.
  - 0 baytta onay kapalı ve metin görünür.
  - Tüm projede yanlış adla onay kapalı, doğru adla gövde doğru gider.
  - Vazgeç istek atmaz.
  - 409'da pencere açık ve `detail` görünür.
  - Başarıda `reload`.
  - Proxy için:
    - `validCleanup` `permanent:true` → false.
    - `mode:'x'` → false.
    - Ek anahtar → false.
    - `constructor` → false (istisna yok).
    - Route `permanent:true`'da 422 döner, `fetch` çağrılmaz.
- [ ] Uygula; testler yeşil; commit `feat(projeler): onayli proje temizligi, yalniz Cop Sepeti (Paket4 G6)`.

---

## Kapanış
- [ ] İki depoda tüm testler, `pnpm tsc --noEmit`, `ruff`.
- [ ] Bütün dal için son inceleme (en güçlü model) ve tek düzeltme dalgası.
- [ ] 8756'yı yeniden başlatmadan önce Hazar'a sor. Ardından 5182'de canlı kontrol: Kontroller sekmesi okunur; terfi, yok say, boşalt ve temizle pencereleri açılıp yalnız Vazgeç ile kapatılır. Karar düğmelerine basılmaz.
- [ ] Birleştirmeden önce onay iste. Push yok.
