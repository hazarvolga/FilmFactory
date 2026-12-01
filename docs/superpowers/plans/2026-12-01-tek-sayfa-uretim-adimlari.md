# Tek Sayfa: Üretim Adımları ve Eksik Arayüzler Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Tek sayfa akışını (`akis2`) filmin tamamını kapsayacak şekilde genişletmek: rehberin 8 hazırlık adımının ardına 8 üretim adımı (Niyet & Storyboard, Müzik, Ses & Miks, Çekim, Dailies, Kurgu, 4K Master, Lisans) aynı kabukta, mevcut ekran bileşenleri gömülerek; otomatik pilot çubuğu ve film bilgisi de aynı sayfada; arayüzü olmayan arka uç işlevlerine arayüz eklemek.

**Architecture:** Yeni sayfa, hazırlık adımlarını `GET /akis-sayfa`'dan (değişmez), üretim adımlarını mevcut `GET /state` yanıtındaki `gui_stages` + `tabInfo()` ile aynı kaynaktan okur (yeni sayaç yazılmaz). Üretim adımlarının çalışma alanı, bugünkü `FilmWorkspace` sekmelerinin kullandığı bileşenlerin (`StoryboardView`, `BesteciView`, `SesMiksView`, `CekimKuyrukView`, `DailiesView`, `KurguView`, `MasterTeslimView`) aynı prop'larla gömülmesidir: davranış ve arka uç çağrıları birebir aynı kalır. Üretim adımlarında sıra kilidi yoktur (bugünkü sekmeler gibi serbest gezilir); sunucunun kendi kapıları olduğu gibi çalışır. Eski sekmeli çalışma alanı adresleri (`#/film/<slug>/storyboard` vb.) çalışmaya devam eder ve "Eski görünüm" çıkışı kalır.

**Tech Stack:** FastAPI (gui/backend), React + Vite + TypeScript (gui/frontend), vitest, pytest (`vendor/videoturko/.venv/bin/python -m pytest skills/sinema-studyo/tests gui/backend/tests mcp/tests`), ruff, tsc.

**Spec:** `docs/superpowers/specs/2026-12-01-akis-tek-sayfa-design.md` (§6 yerleşim, §7 durumlar, §8 davranış, §9 mimari "yeniden kullanım, yeniden yazım değil", §11 madde 4 "Çekim ve sonrası adımları"). Hazar'ın oturum hedefi: "one page app tasarımını tüm projeye eksiksiz hatasız uygula, mevcut fonksiyonları koru, backende bağlanmamış bir fonksiyon kalmamalı". Bağlantı denetimi sonucu (2026-12-01): 193 arka uç rotası, 221 ön yüz çağrısı, eşleşmeyen 0; arayüzü olmayan rotalar: `POST shoot/blender/dry-run` + `/start`, `DELETE akis/onay/{adim}`, `GET blender/status`, `GET master/colab-notebook`, `GET sosyal/durum`.

## Global Constraints

- `git push` yok; yalnız yerel commit, her görev tek küçük commit, mesaj biçimi `<type>: <description>`.
- `CODEX-HAT.md`'ye dokunulmaz; `docs/superpowers/*.png` izlenmeyen kalır; `.superpowers/` izlenmez.
- Derleme denetimi `cd gui/frontend && npx vite build --outDir ../../.superpowers/build-check --emptyOutDir` ile yapılır; `npm run build` ÇALIŞTIRILMAZ (canlı sunucunun `dist` klasörünü ezer, açık sekmeleri bozar). Sunucu yeniden başlatılmaz.
- Mevcut işlevler korunur: gömülen üretim bileşenleri aynı prop'ları, aynı arka uç çağrılarını ve aynı onay/kapı davranışını kullanır; bileşenlerin kendi kodu yalnız görevin adını verdiği yerde değişir. Eski sekmeli adresler ve "Eski görünüm" çalışmaya devam eder.
- Onay uydurulmaz: hiçbir onay, iş başlatma, GPU işi ya da H3/4K çekimi mount, gezinme, yenileme ya da test sırasında kendiliğinden tetiklenmez; testler sahte fetch ve geçici kök kullanır.
- Sert kapılar (bölge, H3 lisans kabulü, GPU onayı) hiçbir kısayolla atlanmaz; GPU yoğun işler mevcut onay pencereleri (`ConfirmJobModal`, dry-run + onay jetonu) üzerinden başlar.
- Tasarım dili: düz, köşeli, gölgesiz; durum yalnız renkle değil yazı ya da şekille; odak halkası görünür; yeni CSS `pages/AkisSayfa/akisSayfa.css` içinde `.akis-` ön ekiyle.
- Kullanıcıya görünen metin Türkçe, doğru diyakritikle.
- Her dosya 200 satırın altında tutulur (test dosyaları hariç); aşarsa yeni dosyaya bölünür.

## Review Focus

- Üretim adımı açıldığında, eski sekmede o ekranın yaptığı her şey (iş başlatma, onay penceresi, GPU meşgul uyarısı, Finder'da göster, kuyruk) aynı çalışır; eksik prop yüzünden pasif kalan düğme olmaz.
- Üretim adımları arasında gezinirken devam eden iş aboneliği (job stream) ve yarım form kaybolmaz ya da bilinçli olarak yeniden yüklenir; iki adımı art arda açmak çift istek fırtınası yaratmaz.
- Üretim adımı durumu (`Tamam / Sıradaki / Bekliyor / Atlandı`) eski sekme şeridiyle aynı kaynaktan ve aynı sonucu verir; durum yoksa (`unknown`) sayfa çökmez.
- Otomatik pilot çubuğu yeni sayfada eski sayfadakiyle aynı eylemleri sunar; pilotun "git" yönlendirmesi yeni sayfada ilgili adımı seçer, eski sekmeye atmaz.
- Onayı geri alma yalnız açık tıklamayla çalışır, geri alınan onay adımı yeniden "sizden bekleniyor" yapar ve kilit kayıtlarını bozmaz.
- Blender 3B ilk+son kare düğmesi, plana bağlı `.glb` yokken tıklanmadan önce nedenini ve gidilecek yeri söyler (amat filmindeki üç hatalı iş).

---

## Task 1: Sayfa adım modeli: hazırlık + üretim fazları

**Files:**
- Create: `gui/frontend/src/pages/AkisSayfa/adimModeli.ts`
- Test: `gui/frontend/src/pages/AkisSayfa/adimModeli.test.ts`

**Interfaces:**
- Consumes: `AkisSayfa`/`SayfaAdim` (`lib/akisSayfa.ts`), `tabInfo(tabId, stages)`/`TabStatus`/`STATUS_TEXT` (`lib/stages.ts`), `GuiStage` (`types.ts`).
- Produces: `type Faz = 'hazirlik' | 'uretim'`; `type UretimDurum = 'tamam' | 'siradaki' | 'bekliyor' | 'atlandi' | 'bilinmiyor'`; `interface BirlesikAdim { id: string; ad: string; faz: Faz; sira: number; hazirlik?: SayfaAdim; uretim?: { sekme: string; durum: UretimDurum; etiket: string; ozet: string } }`; `URETIM_SEKMELERI: ReadonlyArray<{ id: 'storyboard'|'besteci'|'ses'|'cekim'|'dailies'|'kurgu'|'master'|'lisans'; ad: string }>` (adlar eski sekme etiketleriyle aynı: "Niyet & Storyboard", "Müzik", "Ses & Miks", "Çekim", "Dailies", "Kurgu", "4K Master", "Lisans"); `birlesikAdimlar(sayfa: AkisSayfa, stages: GuiStage[] | undefined): BirlesikAdim[]` (önce hazırlık adımları sunucu sırasıyla, sonra 8 üretim adımı; üretim adımı kimliği `uretim:<sekme>`); `ilkAcikAdim(adimlar, sayfa): string` (hazırlıkta `simdi` varsa o, yoksa durumu `siradaki` olan ilk üretim adımı, o da yoksa `bekliyor` olan ilk, hepsi tamam ise son adım).

- [ ] **Step 1:** Testler: 8 + 8 = 16 adım ve sıra; `gui_stages` yokken üretim adımları `bilinmiyor` ve çökme yok; `tabInfo` sonuçları `tamam/siradaki/bekliyor/atlandi` olarak eşlenir ve `etiket` `STATUS_TEXT` ile aynı; `ilkAcikAdim` dört durumu da doğru seçer; hazırlık adımı kimlikleri değişmez (mevcut seçim mantığı bozulmaz).
- [ ] **Step 2:** Kırmızı gör. **Step 3:** uygula. **Step 4:** yeşil + `npx tsc --noEmit`.
- [ ] **Step 5:** Commit `feat: akis sayfasi birlesik adim modeli (hazirlik + uretim)`.

## Task 2: İki fazlı adım menüsü

**Files:**
- Modify: `gui/frontend/src/pages/AkisSayfa/AdimMenusu.tsx`, `gui/frontend/src/pages/AkisSayfa/akisSayfa.css`
- Test: `gui/frontend/src/pages/AkisSayfa/AdimMenusu.test.tsx` (yeni)

**Interfaces:**
- Consumes: `BirlesikAdim[]` (Task 1).
- Produces: `AdimMenusu({ adimlar: BirlesikAdim[]; seciliId; onSec })`: iki etiketli grup ("Hazırlık", "Üretim"), her grup kendi `aria-label`'lı liste; hazırlık adımları bugünkü görünüm ve durum yazıları (yapıldı = yalnız yeşil şerit; bekleniyor = kırmızı şerit + "sizden bekleniyor"; eskimiş = turuncu; sırada = ⊘); üretim adımları: tamam = yeşil şerit (yazısız, erişilebilir adda "tamam"), sıradaki = amber şerit + "sıradaki", bekliyor = nötr + "bekliyor", atlandı = "atlandı", bilinmiyor = yazısız; numaralar 1-16 kesintisiz; dar ekranda yatay kaydırma menü içinde kalır (sayfa taşmaz); ok tuşlarıyla gezinme (sol/sağ, Home/End) ve `aria-current="step"`.

- [ ] **Step 1:** Testler: iki grup ve 16 düğme; her durumun sınıfı ve erişilebilir adı; `yapıldı`/`tamam` adımlarında görünür durum yazısı yok; ok tuşları odağı taşır, Enter/Space seçer; mevcut `AkisSayfa.test.tsx` menü beklentileri uyarlanır ama zayıflatılmaz.
- [ ] **Step 2-4:** Kırmızı → uygula → yeşil + tsc + tam vitest + yedek derleme.
- [ ] **Step 5:** Commit `feat: akis menusu iki fazli (hazirlik ve uretim)`.

## Task 3: Üretim adımı içeriği (mevcut ekranları gömme)

**Files:**
- Create: `gui/frontend/src/pages/AkisSayfa/UretimIcerigi.tsx`
- Modify: `gui/frontend/src/pages/AkisSayfa/CalismaAlani.tsx`, `gui/frontend/src/pages/AkisSayfa/index.tsx`, `gui/frontend/src/pages/FilmWorkspace.tsx` (yalnız `akis2` dalı)
- Test: `gui/frontend/src/pages/AkisSayfa/UretimIcerigi.test.tsx` (yeni)

**Interfaces:**
- Consumes: `FilmWorkspace`'in bugün her sekmeye verdiği prop'lar (kaynak: `FilmWorkspace.tsx` `stage === 'storyboard' …` satırları): `StoryboardView{slug, refreshTick, notify, onJobStarted}`, `BesteciView{…aynı}`, `SesMiksView{…aynı}`, `CekimKuyrukView{slug, refreshTick, projectState, telemetry, notify, onJobStarted}`, `DailiesView{slug, refreshTick, aspect, notify}`, `KurguView{slug, refreshTick, notify, onJobStarted}`, `MasterTeslimView{slug, mode: 'master'|'lisans', refreshTick, notify, onJobStarted}`.
- Produces: `UretimIcerigi({ slug, sekme, refreshTick, notify, onJobStarted, projectState, telemetry })`: `sekme`'ye göre aynı bileşeni AYNI prop'larla çizer; bileşenler `React.lazy` + `Suspense` ile yüklenir (yüklenirken `role="status"` "Yükleniyor…"); yalnız seçili üretim adımı bağlıdır (gizli tutulmaz: bu ekranlar ağır ve kendi durumlarını sunucudan yeniden okur); bilinmeyen `sekme` için "Bu adımın aracı bulunamadı." `AkisSayfaGorunumu` yeni prop'lar alır: `projectState`, `telemetry`, `onJobStarted`; `FilmWorkspace` `akis2` dalı bunları mevcut state'inden geçirir (`state`, `telemetry`, `jobStarted`). `CalismaAlani`, seçili adım üretim fazındaysa `UretimIcerigi`'ni, hazırlık fazındaysa bugünkü içeriği (durum şeridi, onay kutusu, `AdimIcerigi`) gösterir; hazırlık bileşen örnekleri (brief/mimari) üretim adımındayken bağlı ve gizli kalır (yarım form korunur).
- Seçim ve ilerleme: `index.tsx` seçimi `BirlesikAdim.id` üzerinden tutar; ilk seçim `ilkAcikAdim`; otomatik ilerleme (`sonrakiSecim`) yalnız hazırlık fazında çalışır, rehber bitince ("Tüm adımlar tamam.") seçim ilk açık üretim adımına geçmez (kullanıcı "Niyet ve storyboard →" ile geçer: mevcut alt çubuk düğmesi artık hash yerine ilgili üretim adımını seçer).

- [ ] **Step 1:** Testler: sekiz `sekme` değerinin her biri doğru bileşeni doğru prop'larla çizer (bileşenler `vi.mock` ile hafif sahteleriyle değiştirilir ve aldıkları prop'lar doğrulanır: `slug`, `refreshTick`, `notify`, `onJobStarted`, `projectState`, `telemetry`, `aspect`, `mode`); bilinmeyen sekme yedek iletisi; hazırlık adımından üretim adımına geçip dönünce hazırlık formuna yazılan metin korunur; üretim adımına geçiş hiçbir POST göndermez; "Niyet ve storyboard →" tıklanınca `uretim:storyboard` seçilir (hash değişmez).
- [ ] **Step 2-4:** Kırmızı → uygula → yeşil + tsc + tam vitest + yedek derleme.
- [ ] **Step 5:** Commit `feat: uretim adimlari tek sayfada (mevcut ekranlar gomulu)`.

## Task 4: Üretim adımı başlığı, alt çubuk ve durum şeridi

**Files:**
- Modify: `gui/frontend/src/pages/AkisSayfa/BaslikSatiri.tsx`, `gui/frontend/src/pages/AkisSayfa/AksiyonCubugu.tsx`, `gui/frontend/src/pages/AkisSayfa/UstCubuk.tsx`, `gui/frontend/src/pages/AkisSayfa/UretimGecisi.tsx` (kaldırılır ya da sadeleşir), `gui/frontend/src/pages/AkisSayfa/akisSayfa.css`
- Test: `gui/frontend/src/pages/AkisSayfa/AkisSayfa.test.tsx` (ekle), `UretimGecisi.test.tsx` (güncelle ya da sil)

**Interfaces:**
- Produces: başlık satırı üretim adımında "<ad> · <özet (gui_stages meta)> · <Tamam|Sıradaki|Bekliyor|Atlandı> · adım n/16"; hazırlık adımında bugünkü metin, toplam 16 üzerinden; alt çubuk "Geri/İleri" 16 adım boyunca çalışır, "Şimdiki adıma dön" hazırlıkta `simdi`'ye, rehber bitmişse ilk açık üretim adımına götürür; üst çubuktaki "Üretim ekranları" açılır menüsü kalkar (adımlar artık menüde), yerine "Eski görünüm" bağlantısı korunur; üst çubuk film başlığını (`projectState.title`), en-boy ve fps bilgisini, "Finder'da aç" ve "Yenile" (durum dosyasını yeniden tara) eylemlerini taşır (eski `film-strip` ile aynı uçlar: `POST /api/system/reveal`, `POST /api/projects/{slug}/durum/refresh`).

- [ ] **Step 1:** Testler: üretim adımında başlık metni ve "adım n/16"; İleri/Geri faz sınırını geçer; "Şimdiki adıma dön" iki durumda doğru hedef; "Finder'da aç" ve "Yenile" doğru uçları doğru gövdeyle çağırır ve hata iletisini gösterir; "Üretim ekranları" menüsü artık yok.
- [ ] **Step 2-4:** Kırmızı → uygula → yeşil + tsc + tam vitest + yedek derleme.
- [ ] **Step 5:** Commit `feat: tek sayfa baslik ve alt cubuk 16 adimi kapsar, film bilgisi ust cubukta`.

## Task 5: Otomatik pilot çubuğu yeni sayfada

**Files:**
- Modify: `gui/frontend/src/pages/AkisSayfa/index.tsx`, `gui/frontend/src/pages/FilmWorkspace.tsx` (yalnız `akis2` dalı), `gui/frontend/src/pages/AkisSayfa/akisSayfa.css`
- Test: `gui/frontend/src/pages/AkisSayfa/AkisSayfaPilot.test.tsx` (yeni)

**Interfaces:**
- Consumes: `AutopilotBar({ slug, refreshTick, onNavigateStage, onJobStarted, onStateChanged, notify })` (bugünkü prop'lar, `FilmWorkspace.tsx`), `PILOT_STORAGE_KEY`/`readShowPilot` (pilot çubuğunu göster/gizle tercihi).
- Produces: yeni sayfada adım menüsünün altında, açılıp kapanabilen (mevcut tercih anahtarıyla) pilot çubuğu; `onNavigateStage(sekme)` yeni sayfada ilgili adımı seçer: `brief`/`mimari` → o sekmeye bağlı ilk hazırlık adımı (hedefi o sekme olan ve `simdi` olan adım, yoksa o sekmenin ilk adımı), üretim sekmeleri → `uretim:<sekme>`; eşleşme yoksa seçim değişmez ve bildirim gösterilir; `onStateChanged` mevcut `onEylemBitti` ile aynı etkileri yapar; pilot kendi başına hiçbir onay vermez (mevcut davranış korunur, değiştirilmez).

- [ ] **Step 1:** Testler (`AutopilotBar` `vi.mock` ile sahte, aldığı prop'lar yakalanır): pilot çubuğu görünür ve aynı prop'ları alır; `onNavigateStage('storyboard')` `uretim:storyboard` adımını seçer, `onNavigateStage('brief')` doğru hazırlık adımını seçer, bilinmeyen sekme seçimi değiştirmez; gizle/göster tercihi saklanır; sayfa açılışında hiçbir POST yok.
- [ ] **Step 2-4:** Kırmızı → uygula → yeşil + tsc + tam vitest + yedek derleme.
- [ ] **Step 5:** Commit `feat: otomatik pilot cubugu tek sayfa akista`.

## Task 6: Onayı geri al (arayüzü olmayan `DELETE /akis/onay/{adim}`)

**Files:**
- Modify: `gui/frontend/src/lib/akisSayfa.ts`, `gui/frontend/src/pages/AkisSayfa/OnayKutusu.tsx`
- Test: `gui/frontend/src/pages/AkisSayfa/OnayKutusu.test.tsx` (ekle), `gui/backend/tests/test_akis_sayfa_route.py` ya da mevcut akis onay testi (uç davranışı zaten testliyse yalnız doğrulanır)

**Interfaces:**
- Consumes: `DELETE /api/projects/{slug}/akis/onay/{adim}` (`gui/backend/routes/akis.py`; yalnız `onay: true` adımlar: `gorsel_kurallar`).
- Produces: `akisOnayGeriAl(slug: string, adim: string): Promise<void>`; `OnayKutusu` onaylı (`yapildi`) `gorsel_kurallar` adımında ikincil "Onayı geri al" düğmesi: tıklanınca satır içi onay sorusu ("Onay geri alınsın mı? Adım yeniden sizden beklenecek." Evet / Vazgeç), Evet → DELETE → `onOnaylandi()` (sayfa yeniden okur); `senaryo` adımında bu düğme yok (arka uçta karşılığı yok); hata `role="alert"`.

- [ ] **Step 1:** Testler: düğme yalnız onaylı `gorsel_kurallar`'da; ilk tıklama istek göndermez, "Evet" tek DELETE gönderir; "Vazgeç" hiçbir şey göndermez; hata iletisi görünür; `senaryo`'da düğme yok.
- [ ] **Step 2-4:** Kırmızı → uygula → yeşil + tsc + tam vitest.
- [ ] **Step 5:** Commit `feat: ton ve stil onayi geri alinabilir`.

## Task 7: Blender ilk+son kare ön koşulu görünür (amat hatası)

**Files:**
- Modify: `gui/frontend/src/components/actions/BlenderKeyframesButton.tsx`, onu çağıran bileşen (plana bağlı `.glb` bilgisini geçirmek için; `ShotDetail.tsx` ya da ilgili üst bileşen)
- Test: `gui/frontend/src/components/actions/BlenderKeyframesButton.test.tsx` (yeni ya da mevcut `BlenderCalls.test.tsx`'e ek)

**Interfaces:**
- Consumes: plan verisindeki `.glb` bağı (kaynak: `blender_kopru.py:434` hatası "…planina bagli .glb 3B model yok. Once Kadro'dan bir nesne/mekana .glb ekleyip plana baglayin."; ön yüzde plana bağlı nesne/mekân kimliklerinin `.glb` durumu `ShotContinuityChips`/kadro verisinden okunur; yoksa mevcut bir uçtan okunur, yeni uç eklenmez).
- Produces: `.glb` bağı yokken düğme pasif ve altında neden + "Görsel dünya > Kadro ve mekânlar" bağlantısı; bağ bilgisi okunamıyorsa düğme etkin kalır (sunucu reddederse nedeni gösterilir); iş hata ile biterse bildirim "Günlüğe bakın" yerine işin son hata satırını gösterir (job stream'deki son `log` satırı).

- [ ] **Step 1:** Testler: `.glb` yok → pasif + neden + bağlantı, istek yok; `.glb` var → etkin ve POST; iş `error` ile biterse bildirim son günlük satırını içerir ("…planina bagli .glb 3B model yok…").
- [ ] **Step 2-4:** Kırmızı → uygula → yeşil + tsc + tam vitest.
- [ ] **Step 5:** Commit `fix: blender ilk+son kare on kosulu tiklamadan once gorunur, hata nedeni bildirimde`.

## Task 8: Blender çekim arayüzü (arayüzü olmayan `shoot/blender/dry-run` + `/start`) — karar görevi

**Files:**
- Read: `gui/backend/routes/blender.py` (dry-run + start), `gui/frontend/src/components/CekimKuyrukView.tsx` (motoru Blender olan planların bugün nasıl çekildiği), `gui/backend/routes/shoot.py`
- Create/Modify: karara göre

- [ ] **Step 1:** Bugün Blender motorlu planların çekimi hangi uçtan başlıyor, bul (kuyruk `shoot/*` uçları Blender planlarını da çalıştırıyorsa `shoot/blender/*` gereksiz bir ikinci yol olabilir). Raporla: iki uç da aynı işi mi yapıyor, hangisi canlı kullanılıyor (MCP `kod_render_baslat` dahil).
- [ ] **Step 2:** Karar (uygulayıcı önerir, denetleyici ruling verir): (a) uçlar başka yolun kopyasıysa: kaldırılmaz, `docs/` altında "CLI/MCP-yalnız" olarak belgelenir ve bağlantı sözleşme testinde izinli listeye alınır; (b) arayüzde karşılığı olmayan gerçek bir işlevse: `CekimKuyrukView` içinde mevcut onay penceresi (`ConfirmJobModal`) kalıbıyla "Blender çekimi: önce prova (dry-run), sonra başlat" düğmesi eklenir, testleriyle.
- [ ] **Step 3:** Commit (karara göre `docs:` ya da `feat:`).

## Task 9: Bağlantı sözleşme testi (ön yüz çağrıları ↔ arka uç rotaları)

**Files:**
- Create: `gui/backend/tests/test_onyuz_sozlesmesi.py`
- Read: denetim betikleri `…/scratchpad/extract.py` (yöntem referansı)

**Interfaces:**
- Produces: bir pytest testi: `gui/frontend/src` altındaki (test olmayan) dosyalardan `/api/...` çağrılarını (yol + metot; `${...}` → `{param}`) çıkarır, `app.openapi()` rotalarıyla karşılaştırır; eşleşmeyen çağrı ya da metot uyumsuzluğu varsa test düşer; arayüzü olmayan arka uç rotaları için açık bir izinli liste (`ARAYUZSUZ_ROTALAR`, her biri gerekçesiyle) tutulur, listede olmayan yeni arayüzsüz rota testi düşürür. Dinamik son ekli çağrılar (ör. `blender-ac|blender-al`, `conform|export`) için küçük bir açılım tablosu test içinde tutulur.

- [ ] **Step 1:** Testi yaz; bugünkü durumda yeşil olmalı (denetim: eşleşmeyen 0). Doğruluğunu kanıtlamak için geçici olarak sahte bir çağrı ekleyip kırmızı gör, geri al (commit'e girmez).
- [ ] **Step 2:** `pytest gui/backend/tests/test_onyuz_sozlesmesi.py -q` + `ruff check`.
- [ ] **Step 3:** Commit `test: on yuz cagrilari ile arka uc rotalari sozlesme testi`.

## Task 10: Kabul turu (denetleyici, kodlayıcı değil)

- [ ] **Step 1:** `:5173` önizlemesinde (salt okunur) `amat` ve `demo-10sn` ile 16 adımın her biri açılır; her üretim adımında ekranın eski sekmedekiyle aynı içerik ve eylemleri gösterdiği ekran görüntüsüyle karşılaştırılır; pilot çubuğu, film bilgisi, Finder/Yenile, onayı geri al (yalnız görünürlük; onay ya da iş başlatılmaz).
- [ ] **Step 2:** Tam paket: `npx tsc --noEmit`, `npx vitest run`, yedek derleme, tam pytest, `ruff check`.
- [ ] **Step 3:** Sonuç tablosu `docs/superpowers/ux-tek-sayfa-uretim-kabul.md`, commit `docs: tek sayfa uretim adimlari kabul tablosu`.

---

## Hazar'a ait kararlar (plan bunları varsaymaz)

1. Üretim adımlarının iç düzeninin yeniden kurgusu (13 adımlı öneri: müziğin ikiye ayrılması, Look bible adımı, pickup döngüsü, üç kolonlu ekran) bu planda yok; bu plan mevcut ekranları tek sayfaya taşır, yeniden tasarlamaz.
2. Eski sekmeli çalışma alanının kaldırılması: yalnız sizin açık sözünüzle (Dilim 3 Task 6 ile birlikte).
3. Canlı sunucunun yeniden başlatılması ve `dist` derlemesi: siz uygun dediğinizde.

## Self-Review

1. **Kapsam:** "tek sayfa tasarımı tüm projeye" → T1-T5 (üretim adımları, pilot, film bilgisi); "mevcut fonksiyonları koru" → T3 aynı prop'lar + Review Focus + T10 karşılaştırma; "backende bağlanmamış fonksiyon kalmamalı" → denetim sonucu + T6, T8, T9; ek olarak canlıda görülen hata → T7. Genel ekranların (Pano, Projeler, Kurulum) görünüm dili ayrı planda (`2026-12-01-tasarim-dili-tum-uygulama.md`).
2. **Adım taraması:** Her görev test adları ve imzalarla belirli; T8 bilinçli olarak karar görevi (iki sonuç da tanımlı).
3. **Tür tutarlılığı:** `BirlesikAdim`, `Faz`, `UretimDurum`, `URETIM_SEKMELERI`, `birlesikAdimlar`, `ilkAcikAdim`, `UretimIcerigi`, `akisOnayGeriAl`, `ARAYUZSUZ_ROTALAR`; üretim adım kimliği her yerde `uretim:<sekme>`.
4. **Review Focus:** işlev eşliği → T3 prop testleri + T10; gezinme ve abonelik → T3 (yalnız seçili adım bağlı) + T10; durum kaynağı → T1; pilot yönlendirme → T5; onay geri alma → T6; glb ön koşulu → T7.
5. **Oran:** kod bloğu yok; önceki dilim planlarıyla aynı boyutta.
