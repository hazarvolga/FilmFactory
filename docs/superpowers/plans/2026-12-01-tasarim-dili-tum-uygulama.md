# Tasarım Dili, Tüm Uygulamaya Yayma Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Akış tek sayfa için onaylanan görünüm dilini (düz, köşeli, gölgesiz, tek satır başlık, durum yazı ve şeritle) Pano, Projeler, Kurulum, üst çubuk, film çalışma alanı çerçevesi ve üretim ekranları dahil tüm arayüze, geri alınabilir bir anahtarla yaymak.

**Architecture:** Yeni dil, `.app-shell` köküne eklenen bir `tema-yeni` sınıfının arkasında, `styles.css`'ten sonra yüklenen tek bir `tema.css` dosyasında yaşar. Önce tasarım jetonları (yarıçap, gölge) kök sınıfta sıfırlanır; bu, `var(--radius-*)` kullanan her kuralı tek hamlede düzleştirir. Sabit pikselli yarıçaplar, gölge ve gradyan taşıyan sınıflar ve seçili durum göstergeleri sınıf sınıf ele alınır. Sınıfı kaldırmak eski görünümü birebir geri getirir. Sayfa yerleşimleri (Pano, Projeler, Kurulum) tam ekran ızgaraya, görünüm dili üzerinde ayrı görevlerle taşınır. Üretim ekranlarının akışa dönüştürülmesi bu planın kapsamı dışıdır (ayrı tasarım).

**Tech Stack:** React + Vite + TypeScript (gui/frontend), vitest (jsdom, `css:false`: CSS testleri yakalamaz), `npx tsc --noEmit`, `npm run build`, canlı doğrulama için uygulama içi tarayıcı (ekran görüntüsü).

**Spec:** Görünüm dili referansı: `docs/superpowers/specs/2026-12-01-akis-tek-sayfa-design.md` (§5-§7), kabul edilen taslak `docs/superpowers/specs/akis-tek-sayfa-taslak.html` ve uygulanmış hâli `gui/frontend/src/pages/AkisSayfa/akisSayfa.css` (jeton eşlemesi `--as-*`). Önceki işler: `docs/superpowers/plans/2026-12-01-akis-tek-sayfa*.md`.

## Global Constraints

- `git push` yok; yalnız yerel commit, her görev tek küçük commit, mesaj biçimi `<type>: <description>`.
- `CODEX-HAT.md`'ye dokunulmaz; `docs/superpowers/*.png` izlenmeyen kalır; `.superpowers/` izlenmez (`git add -f` yok).
- Davranış değişmez: bu iş yalnız görünüm ve yerleşimdir. Hiçbir onay, iş başlatma ya da kayıt akışı değiştirilmez; mevcut testler yeşil kalır.
- jsdom testleri CSS'i yüklemez (`css:false`), bu yüzden her görevin kabulü **ekran görüntüsüyle canlı doğrulamayı** da içerir (uygulama içi tarayıcıda yeni sekme; Hazar'ın açık sekmesine dokunulmaz, sunucu yeniden başlatılmaz: `npm run build` yeterli, sunucu `dist` dosyalarını doğrudan sunar).
- Yeni dilin kuralları (spec ve `akisSayfa.css` ile aynı): köşe yarıçapı 0, gölge ve gradyan yok, bulanıklaştırma (`backdrop-filter`) yok, durum yalnız renkle değil yazı ya da şekille, odak halkası `2px solid var(--amber-bright)` (offset 1px), `prefers-reduced-motion: reduce` altında geçişler kapalı, kontrast >= 4.5:1, yeni renk paleti yok (mevcut `--bg-*`, `--sage`, `--crimson`, `--ochre`, `--amber` jetonları).
- Yuvarlak kalması gerekenler (düzleştirilmez): durum noktaları (`.dot*`, `.tab-dot`), ilerleme ve RAM ölçerleri, renk örnek kutuları, dönen göstergeler.
- Seçili durumu yalnız `box-shadow` ile gösteren kurallar (`.shot-card.selected`, `.cast-card.*`, `.nle-clip.*`, `.proj-btn.active`, `.seg-btn.on`, `.drop-before/after`) gölge kalkınca gösterge kaybetmemeli: kenarlık ya da 3px şerit ile yerine konur.
- Kullanıcıya görünen metin Türkçe, doğru diyakritik; yeni CSS yalnız `tema.css` içinde, `.tema-yeni` ile kapsanmış.

## Review Focus

- `tema-yeni` sınıfı kaldırılınca (`tema=eski`) eski görünüm birebir döner: `tema.css` dışında hiçbir stil dosyası değiştirilmez, bileşenlerde yalnız sınıf adı ve satır içi stil taşıma değişiklikleri yapılır ve bunlar eski temada aynı görünür.
- Seçili öğeler (film kartı, plan kartı, NLE klibi, proje düğmesi, `seg` düğmesi, sürükle-bırak hedefi) gölge kalktıktan sonra da seçili olduğu görülebilir.
- Odak halkası her etkileşimli öğede (düğme, bağlantı, sekme, giriş, modal kapatma) görünür; modal ve toast arka planlarında bulanıklık kalkınca metin kontrastı >= 4.5:1.
- Durum noktaları ve ölçerler yuvarlak kalır; durum her yerde renk dışında yazı ya da şekille de verilir (üst çubuk hap rozetleri).
- Satır içi `borderRadius` taşıyan 5 dosyadaki 10 yer (`CekimKuyrukView` 5, `MasterTeslimView` 2, `KurguView` 1, `McpSetupPanel` 1, `Sahne3DNesneAyarlari` 1 renk örneği) yeni temada düz, eski temada aynı kalır.
- Pano, Projeler, Kurulum yeni yerleşimde dar pencerede (640px altı) yatay kaydırma çıkmaz, başlık satırı alt alta iner.

---

## Task 1: Tema anahtarı ve boş `tema.css`

**Files:**
- Create: `gui/frontend/src/lib/tema.ts`, `gui/frontend/src/tema.css`
- Modify: `gui/frontend/src/App.tsx` (`app-shell` sınıf listesi), `gui/frontend/src/main.tsx` (`tema.css` içe aktarma, `styles.css`'ten sonra), `gui/frontend/src/pages/KurulumPage.tsx` ("Arayüz teması" anahtarı)
- Test: `gui/frontend/src/lib/tema.test.ts` (yeni), `gui/frontend/src/App.test.tsx` ya da mevcut kabuk testi (ekle)

**Interfaces:**
- Produces: `type Tema = 'yeni' | 'eski'`; `okuTema(depo?: Pick<Storage,'getItem'>): Tema` (anahtar `filmfactory.tema`; yalnız değer `'eski'` ise `eski`, diğer her durum ve her hata `yeni`); `yazTema(t: Tema, depo?: Pick<Storage,'setItem'>): void` (hata yutulur). `App` kökü `tema-yeni` sınıfını `okuTema() === 'yeni'` iken taşır. Kurulum sayfasında "Arayüz teması: Yeni / Eski" iki konumlu anahtar (düğme çifti, `aria-pressed`), değişince `yazTema` çağırır ve sayfayı yeniden yüklemeden sınıfı günceller.

- [ ] **Step 1:** Testler: `okuTema` boş depoda `yeni`, `'eski'` değerinde `eski`, `getItem` istisna atınca `yeni`; `yazTema` istisnayı yutar; kabuk `tema-yeni` sınıfını varsayılanda taşır, `eski` tercihinde taşımaz; Kurulum anahtarı tıklanınca sınıf değişir ve tercih yazılır.
- [ ] **Step 2:** Kırmızı gör (`npx vitest run src/lib/tema.test.ts src/App`).
- [ ] **Step 3:** Yardımcıyı, boş (yorumlu) `tema.css`'i ve anahtarı yaz; `tema.css` içe aktarması `styles.css`'ten sonra gelir.
- [ ] **Step 4:** Yeşil + `npx tsc --noEmit` + tam `npx vitest run` + `npm run build`.
- [ ] **Step 5:** Commit `feat: arayuz tema anahtari (tema-yeni sinifi, kurulumda yeni/eski)`.

## Task 2: Jetonlar ve genel düzleştirme (`tema.css` çekirdeği)

**Files:**
- Modify: `gui/frontend/src/tema.css`
- Test: canlı doğrulama (CSS testi yok); `gui/frontend/src/tema.css.test.ts` (yeni; dosya içeriğini okuyup kuralları denetler: her kural `.tema-yeni` ile başlar)

**Interfaces:**
- Produces: `.tema-yeni` kökünde `--radius-sm`, `--radius-md`, `--radius-lg` değerleri `0`, `--shadow-elevated: none`; genel kural `.tema-yeni :where(*) { box-shadow: none; text-shadow: none; backdrop-filter: none; }` (düşük özgüllük için `:where`) ve yarıçap için aynı biçimde `border-radius: 0` ile birlikte **istisna listesi**: `.dot, [class*="dot-"], .tab-dot, .ram-meter, .ram-meter > *, .swatch, [data-yuvarlak]` yuvarlak kalır; `.tema-yeni` altında `transition: none` `@media (prefers-reduced-motion: reduce)` içinde; gradyanlı arka planlar (`.workspace`, `.cand-card.selected`, `.suggest-panel.suggest-empty`, `.brand-mark`, satır 874 ilerleme çubuğu) düz renklere çevrilir; odak halkası `.tema-yeni :focus-visible { outline: 2px solid var(--amber-bright); outline-offset: 1px; }`.
- Not: `!important` yalnız satır içi stil çakışması gerekirse, gerekçe yorumuyla.

- [ ] **Step 1:** Test (dosya tabanlı): `tema.css` içindeki her seçici `.tema-yeni` ile başlar ya da `@media` içindedir; istisna listesi `dot` ve ölçer seçicilerini içerir; `styles.css` içeriği bu görevde değişmemiştir (git farkı yok). Canlı: ekran görüntüleri (Pano, Projeler, Kurulum, bir film) öncesi/sonrası.
- [ ] **Step 2:** Kırmızı gör (test dosyası yok).
- [ ] **Step 3:** Kuralları yaz; gölge ya da gradyan taşıyan sınıfların listesini (`styles.css` satırlarıyla) raporda ver.
- [ ] **Step 4:** Yeşil + tsc + tam vitest + `npm run build`; uygulama içi tarayıcıda yeni sekmede dört ekranın ekran görüntüsü, `tema=eski` tercihinde eski görünümün birebir geldiğinin doğrulanması.
- [ ] **Step 5:** Commit `feat: tema.css cekirdegi (jetonlar, genel duzlestirme, odak halkasi)`.

## Task 3: Seçili durum göstergeleri ve ortak yapı taşları

**Files:**
- Modify: `gui/frontend/src/tema.css`
- Test: `gui/frontend/src/tema.css.test.ts` (ekle); canlı doğrulama

**Interfaces:**
- Produces: `.tema-yeni` altında şu sınıflar için yeni biçim: `.btn`, `.btn-primary`, `.btn-sm`, `.btn-ghost`, `.panel`, `.input-field`, `.banner-warn`, `.modal` (kenarlık, gölgesiz, düz arka plan), `.modal-backdrop` (bulanıklık yok, koyu yarı saydam katman), `.toast`, `.infotip-pop`, `.seg`/`.seg-btn.on` (şerit ya da dolu arka plan), `.tab-btn.active::after` (düz 3px şerit), `.proj-btn.active` (3px alt şerit), `.shot-card.selected`, `.cast-card.*`, `.cand-card.selected`, `.nle-clip.*`, `.drop-before/.drop-after` (kenarlık ya da 3px çizgi). Seçili gösterge `box-shadow` yerine `outline`/`border-color`/şerit ile verilir.
- Kural: bu görev yalnız `tema.css` değiştirir.

- [ ] **Step 1:** Test: `tema.css` listelenen seçicileri içerir ve hiçbirinin seçili durumu yalnız `box-shadow` ile tanımlı değildir (dosya tabanlı denetim). Canlı: seçili plan kartı, seçili adaylar, NLE klibi, `seg` düğmesi, proje düğmesi için ekran görüntüsü; her birinde seçili durumun ayırt edilebildiğini rapora yaz.
- [ ] **Step 2:** Kırmızı gör.
- [ ] **Step 3:** Kuralları yaz.
- [ ] **Step 4:** Yeşil + tsc + tam vitest + build + canlı doğrulama; kontrast için başlıca metin/arka plan çiftleri hesaplanır (>= 4.5:1) ve rapora yazılır.
- [ ] **Step 5:** Commit `feat: tema.css secili durum gostergeleri ve ortak yapi taslari`.

## Task 4: Üst çubuk ve kabuk

**Files:**
- Modify: `gui/frontend/src/tema.css`, gerekirse `gui/frontend/src/components/TopBar.tsx` (yalnız sınıf adı ve yazı etiketi, davranış yok)
- Test: `gui/frontend/src/components/TopBar.test.tsx` (mevcut; `.telemetry-pill`, `.dot`, `dot-*`, `health-badge` testid'i korunur), canlı doğrulama

**Interfaces:**
- Produces: üst çubuk tek satır 56px, düz; `.brand-mark` düz kare; `.project-switcher`, `.nav-btn`, `.telemetry-pill`/`.doctor-btn` (999px hap yerine köşeli etiket, nokta + yazı korunur), `.main-nav` aktif durumu 3px alt şerit; dar ekranda sarma davranışı (640px altı) korunur. DOM yapısı ve testid'ler değişmez.

- [ ] **Step 1:** Testler: mevcut `TopBar.test.tsx` yeşil kalır; durum rozetleri yazı içerir (renk dışında) — gerekirse bir etiket metni eklenir ve test edilir; canlı ekran görüntüsü.
- [ ] **Step 2-4:** Kırmızı (varsa yeni test) → uygula → yeşil + tsc + tam vitest + build + canlı.
- [ ] **Step 5:** Commit `feat: ust cubuk yeni tasarim dili`.

## Task 5: Pano, Projeler, Kurulum yerleşimi (tam ekran ızgara, tek satır başlık)

**Files:**
- Create: `gui/frontend/src/components/SayfaKabugu.tsx` (ortak iskelet)
- Modify: `gui/frontend/src/pages/PanoPage.tsx`, `gui/frontend/src/pages/ProjelerPage.tsx`, `gui/frontend/src/pages/KurulumPage.tsx`, `gui/frontend/src/tema.css`
- Test: `gui/frontend/src/components/SayfaKabugu.test.tsx` (yeni), mevcut `KurulumUnload.test.tsx` ve Pano/Projeler testleri yeşil; canlı doğrulama

**Interfaces:**
- Produces: `SayfaKabugu({baslik, aciklama, eylemler, children})` — `header` tek satırda üç sütun (başlık · açıklama · eylemler; 760px altında alt alta), altında kaydırılan içerik alanı; içerik genişliği `max-width: 1180px` sınırı yeni temada kalkar (tam ekran); eski temada `SayfaKabugu` mevcut `.page` + `.view-header` yapısıyla aynı DOM'u üretir (sınıf adları korunur, yeni tema yalnız CSS ile yeniden düzenler). Kurulum sekmeleri (`.kurulum-tabs .tab-btn`) yeni temada düz sekme şeridi (3px şerit) olur, `role="tablist"` ve ok tuşu davranışı değişmez. Pano `cards-3` KPI kartları ve film ızgarası düz panel olur.

- [ ] **Step 1:** Testler: `SayfaKabugu` başlık, açıklama ve eylemleri üç ayrı bölgede verir; üç sayfa mevcut içeriğini (yeni film düğmesi, arama kutusu, görünüm anahtarı, kurulum sekmeleri) aynen gösterir; mevcut sayfa testleri yeşil; canlı: üç sayfanın ekran görüntüsü (geniş ve 640px), yatay kaydırma yok.
- [ ] **Step 2:** Kırmızı gör.
- [ ] **Step 3:** Bileşeni yaz; üç sayfayı kullanıma geçir (içerik ve davranış aynı); CSS `tema.css`'te.
- [ ] **Step 4:** Yeşil + tsc + tam vitest + build + canlı doğrulama (yeni ve eski tema).
- [ ] **Step 5:** Commit `feat: pano, projeler, kurulum yeni yerlesim (sayfa kabugu)`.

## Task 6: Film çalışma alanı çerçevesi ve satır içi yarıçaplar

**Files:**
- Modify: `gui/frontend/src/tema.css`, `gui/frontend/src/components/CekimKuyrukView.tsx`, `gui/frontend/src/components/MasterTeslimView.tsx`, `gui/frontend/src/components/KurguView.tsx`, `gui/frontend/src/components/McpSetupPanel.tsx` (satır içi `borderRadius` → sınıf), `gui/frontend/src/components/actions/Sahne3DNesneAyarlari.tsx` (renk örneği için `data-yuvarlak`)
- Test: mevcut `FilmWorkspace*`, `lib/tabKeys` testleri yeşil; canlı doğrulama

**Interfaces:**
- Produces: film şeridi (`.film-strip`), sekme şeridi (`.workspace-tabs`, `.tab-btn`: durum noktası + numara + ad korunur, aktif sekme 3px alt şerit), pilot çubuğu (`AutopilotBar`) ve `.rec709-badge` düz; satır içi `borderRadius` taşıyan 9 yer `className` ile taşınır (`tema.css`'te `.tema-yeni` altında 0, eski temada aynı değeri veren bir sınıf `styles.css`'e DEĞİL, aynı bileşende satır içi kalan değerle korunur: yani eski tema için satır içi stil bırakılır, yeni tema `.tema-yeni [data-yuvarlak-yok]` işaretiyle ezer); renk örneği yuvarlak kalır. `role=tab` ve roving tabindex yapısı değişmez.

- [ ] **Step 1:** Testler: sekme şeridi rolleri ve ok tuşu testleri yeşil; satır içi yarıçap taşıyan öğelere `data-yuvarlak-yok` işareti eklenmiş (bileşen testleriyle ya da DOM sorgusuyla doğrulanır) ve işaretsiz renk örneği korunur; canlı: bir filmin her üretim sekmesinin ekran görüntüsü (Storyboard, Müzik, Ses, Çekim, Dailies, Kurgu, 4K Master, Lisans) yeni ve eski temada, seçili plan kartı ve NLE klibi görünür.
- [ ] **Step 2:** Kırmızı gör.
- [ ] **Step 3:** Uygula.
- [ ] **Step 4:** Yeşil + tsc + tam vitest + build + canlı doğrulama.
- [ ] **Step 5:** Commit `feat: film calisma alani cercevesi ve uretim ekranlari yeni tasarim dili`.

## Task 7: Kabul ve son doğrulama (denetleyici, kodlayıcı değil)

**Files:**
- Create: `docs/superpowers/ux-tasarim-dili-kabul.md`

- [ ] **Step 1:** Her ekran ve modal için (Pano, Projeler, Kurulum 4 sekme, film çalışma alanı 10 sekme, Yeni film, Arka plan işleri, Onay penceresi, toast) yeni temada ekran görüntüsü; ölçütler: köşe yarıçapı 0 (durum noktaları hariç), gölge ve gradyan yok, seçili durum görülüyor, odak halkası görülüyor, kontrast >= 4.5:1, 640px'te yatay kaydırma yok, `tema=eski`te eski görünüm aynen.
- [ ] **Step 2:** Tam test paketi: `npx tsc --noEmit`, `npx vitest run`, `npm run build`, `vendor/videoturko/.venv/bin/python -m pytest skills/sinema-studyo/tests gui/backend/tests mcp/tests -q`.
- [ ] **Step 3:** Sonuç tablosunu yaz ve commit et: `docs: tasarim dili kabul tablosu`.

---

## Hazar'a ait kararlar (plan bunları varsaymaz)

1. **Üretim ekranlarının tek sayfa, adım adım akışa dönüşümü** bu planda yok; ayrı tasarım belgesi ve plan ister (önceden kabul edilen 13 adımlı öneri temel alınır).
2. **Otomatik pilot çubuğu** yeni tek sayfa akışında yok, üretim ekranlarında duruyor; taşınması o ayrı tasarımın parçası.
3. **Eski temanın ömrü:** `tema=eski` anahtarı bu plan boyunca kalır; kaldırılması için sizin açık sözünüz gerekir.

## Kapsam dışı

- Üretim akışı yeniden kurgusu, müzik modu, Look bible, pilot çubuğunun taşınması; açık tema (ışık) desteği (uygulama yalnız koyu temadır); animasyon dili (yalnız geçişleri kapatma kuralı).

## Self-Review

1. **Kapsam:** anahtar (T1), jeton ve genel düzleştirme (T2), seçili durum ve ortak yapı taşları (T3), üst çubuk (T4), üç genel sayfa (T5), çalışma alanı çerçevesi ve satır içi yarıçaplar (T6), kabul (T7). Kullanıcının "Pano, Projeler, Kurulum etc." isteği T4-T6'da; "tüm proje" için üretim ekranlarının iç düzeni yalnız görünüm diliyle (T2-T3 sınıfları üzerinden) kapsanır, yerleşim dönüşümü bilinçli dışarıda.
2. **Adım taraması:** Her adım test adı, imza ya da sınıf listesiyle belirli; CSS gövdesi yazılmadı.
3. **Tür tutarlılığı:** `Tema`, `okuTema`, `yazTema`, `tema-yeni`, `SayfaKabugu`, `data-yuvarlak`, `data-yuvarlak-yok` adları görevler arasında tutarlı; T6 satır içi yarıçap yaklaşımı T2'deki `data-yuvarlak` istisnasıyla çakışmıyor (`data-yuvarlak` = yuvarlak kal, `data-yuvarlak-yok` = yeni temada düz).
4. **Review Focus:** eski tema birebir → T1/T2 testi ve T7; seçili gösterge → T3; odak ve kontrast → T2/T3/T7; noktalar ve ölçerler → T2 istisna listesi; satır içi yarıçap → T6; dar ekran → T5.
5. **Oran:** Dilim planlarıyla aynı boyutta; kod bloğu yok.
