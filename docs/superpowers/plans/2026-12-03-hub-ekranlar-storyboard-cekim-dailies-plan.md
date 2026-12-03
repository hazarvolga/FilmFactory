# HUB Plan 2: Storyboard, Çekim, Dailies Ekranları Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Başlıklar `### Task N:` biçimindedir (yürütme betikleri yalnız bu sözcüğü tanır).

**Goal:** Karar Odası'nın Storyboard, Çekim ve Dailies ekranlarını `HUB/Storyboard.png`, `HUB/Çekim.png`, `HUB/Dailies.png` kalitesinde üç kolonlu (sol plan listesi küçük görselli, orta tuval, sağ panel + tek amber ana eylem) ekranlara çevirmek; mevcut eski kartları kaybetmeden Gelişmiş sekmesine taşımak.

**Architecture:** Plan 1'in `UcKolon`, `SagPanel`, `YerTutucu`, `Rozet` bileşenleri üstüne ortak `PlanListesi` kurulur; her ekran için yeni bir `*Hub.tsx` bileşeni mevcut arka uç uçlarını okur/yazar. Eski ekran bileşenleri (`StoryboardEkrani`, `CekimEkrani`, `DailiesEkrani`) **değişmeden** `SagPanel` > Gelişmiş sekmesinde durur (parite VAR satırları geriye düşmez). `ProjeCalismaAlani` ekran adına göre yeni Hub bileşenini seçer.

**Tech Stack:** React + TypeScript + Vite, Vitest + Testing Library, `gui/frontend/src/karar/`; doğrulama 5178 (Vite) + 8747 (izole backend, `deneme-bosta`).

**Spec:** `docs/superpowers/specs/2026-12-03-hub-kalitesi-karar-odasi-design.md` (§5 kararlar, §5.6 arka uç dağılımı, §6 aşama 3, §10/5 take medyası). Önceki plan: `docs/superpowers/plans/2026-12-03-hub-temel-kabuk-ozet-plan.md` (tamam). Çalışma dalı/worktree: `FilmFactory-wt/karar-kuyrugu`.

## Global Constraints

- Yeni renk eklenmez; `tema.css` değişkenleri (`--bg`, `--accent` vb.) yeniden kullanılır. Yeni CSS yalnız `src/karar/hub/hub.css` içine, `hub-` önekli.
- Eski bileşenlere (`StoryboardView`, `DailiesView`, `CekimKuyrukView`, `RecoveryPanel`) yalnız **opsiyonel** prop eklenir; `notify` kararlı (`useCallback` + ref) kalır; eski bileşen `EskiUyum` sarmalı içinde çizilir.
- Süs kontrol yok: arka ucu olmayan hiçbir düğme/değer gösterilmez (motor listesi gerçek motorlardan: `h3`, `kod`, `blender`; "KinoGen 2.1" örnek isimdir).
- Her ekran 1440x900'de tek viewport'a sığar (kaydırma yalnız listelerde ve panellerde); küçük görsel yoksa `YerTutucu`/küçük yer tutucu çerçeve.
- ≤6 seçenekli alanlar çip (`role="radiogroup"` + `className="pick"`), açılır liste yalnız uzun listelerde.
- GPU uçları (çekim üret/çek) test edilirken **çağrılmaz**; yalnız uç çağrısı vitest'te sahte `fetch` ile doğrulanır. Hazar onayı olmadan canlı GPU yok. Push/merge yok.
- Her eski test yerine aynı davranışı yeni yerde doğrulayan test gelir; VAR satırı düşmez. Plan sonunda tam `npx vitest run` ve `npx tsc -b --noEmit` temiz.
- Türkçe arayüz metni; "—" (uzun tire) ve "adeta/büyüleyici" gibi klişe ifadeler kullanılmaz.

## Review Focus

1. Plansız film (boş `shots`/`groups`): üç ekran da çökmez, tek eylemli yer tutucu gösterir.
2. Seçili plan silinir/listeden düşerse (yenileme sonrası) seçim ilk plana düşer, panel boş kalmaz.
3. Küçük görseli (keyframe/take) olmayan plan: bozuk `<img>` yok, yer tutucu çerçeve.
4. Arka uç hatası (`/storyboard`, `/dailies`, `/api/queue` 500): hata iletisi görünür, Gelişmiş sekmesindeki eski kartlar yine açılır.
5. `saltOkunur` (pilot karar sahnesinde orta alan): hiçbir yazan düğme (Kareyi onayla, Kuyruğa ekle, Take'i kurguya al, Yeniden çekim iste) etkin değildir.
6. Dailies'te seçili take yoksa "Take'i kurguya al" devre dışı; take sayısı 1 iken A/B karşılaştır gizli; RED + kurtarma tek düğmede iki uç çağırıyorsa ilki başarısız olunca ikincisi çağrılmaz.

---

### Task 1: Ortak plan listesi ve küçük görsel bileşenleri

**Files:**
- Create: `src/karar/hub/PlanListesi.tsx`, `src/karar/hub/KucukGorsel.tsx`, `src/karar/hub/usePlanSecimi.ts`
- Modify: `src/karar/hub/hub.css` (sınıflar: `hub-planliste`, `hub-plansatir`, `hub-kucukgorsel`)
- Test: `src/karar/hub/PlanListesi.test.tsx`, `src/karar/hub/usePlanSecimi.test.ts`

**Interfaces:**
- Consumes: Plan 1 `Rozet`, `YerTutucu`.
- Produces:
  - `interface PlanSatiri { id: string; baslik: string; altBaslik?: string; rozet?: { durum: 'hazir'|'secili'|'bekliyor'|'hata'; metin?: string }; gorselUrl?: string | null; gorselTuru?: 'resim' | 'video' }`
  - `PlanListesi({ baslik?: string; satirlar: PlanSatiri[]; secili: string | null; onSec: (id: string) => void; bos?: ReactNode }): JSX.Element` (`role="listbox"`, satırlar `role="option"` `aria-selected`; boş listede `bos` ya da "Plan yok" yer tutucu).
  - `KucukGorsel({ url?: string | null; tur?: 'resim' | 'video'; alt: string }): JSX.Element` (`resim` → `<img loading="lazy">`, `video` → `<video preload="metadata" muted>` poster kare; url yoksa küçük yer tutucu kutu; `onError` yer tutucuya düşer).
  - `usePlanSecimi(idler: string[], ilk?: string | null): { secili: string | null; sec: (id: string) => void }` (`idler` değişince seçili artık yoksa ilk id'ye düşer; boş listede `null`).

- [ ] **Step 1: Write the failing test**: `PlanListesi satırları ve seçili işaretini çizer` (`aria-selected`), `PlanListesi satıra tıklayınca onSec id ile çağrılır`, `PlanListesi boş listede yer tutucu gösterir`, `KucukGorsel url yoksa yer tutucu çizer, img yok`, `KucukGorsel resim hata verirse yer tutucuya düşer` (`fireEvent.error`), `usePlanSecimi seçili plan listeden düşünce ilk plana döner` (Review Focus 2), `usePlanSecimi boş listede null`.
- [ ] **Step 2: Run** `cd gui/frontend && npx vitest run src/karar/hub/PlanListesi.test.tsx src/karar/hub/usePlanSecimi.test.ts`. Expected: FAIL (modül yok).
- [ ] **Step 3: Implement** üç dosya imzalarıyla ve `hub.css` sınıfları (satır: 56px küçük görsel solda, id + ad sağda, rozet altta; seçili satır amber çerçeve). `usePlanSecimi` `useState` + `useEffect` ile idler izler.
- [ ] **Step 4: Run** testler + tam vitest + tsc. Expected: PASS.
- [ ] **Step 5: Commit** `feat(karar): HUB ortak plan listesi ve kucuk gorsel bilesenleri`.

### Task 2: Storyboard HUB ekranı

**Files:**
- Create: `src/karar/ekranlar/StoryboardHub.tsx`
- Modify: `src/karar/hub/hub.css` (`hub-sb-izgara`, `hub-sb-kart`)
- Test: `src/karar/ekranlar/StoryboardHub.test.tsx`

**Interfaces:**
- Consumes: Task 1 `PlanListesi`, `KucukGorsel`, `usePlanSecimi`; Plan 1 `UcKolon`, `SagPanel`, `Rozet`, `YerTutucu`; mevcut `StoryboardEkrani` (Gelişmiş sekmesinde değişmeden); uçlar `GET /api/projects/{slug}/storyboard` (`shots[]`: `id, priority, engine, size, angle, move, duration_s, purpose, action, keyframe, gates{bakis_yonu,anatomi,fizik}`), `POST /api/projects/{slug}/shots/{id}/gate` (gövde `{ bakis_yonu, anatomi, fizik }`), `mediaUrl(slug, rel)`.
- Produces: `StoryboardHub({ slug, onDegisti?, saltOkunur? }): JSX.Element`.

Düzen (`HUB/Storyboard.png`): sol `PlanListesi` (küçük keyframe, id + amaç, rozet: üç kapı da açık → Hazır, keyframe var ama kapı bekliyor → Bekliyor, keyframe yok → yer tutucu); orta: seçili planın büyük karesi ve altında 2 sütunlu plan kare ızgarası (kart: kare + "P07 · amaç" + "Süre: 6 sn", seçili kart amber çerçeve, tıklayınca seçer); sağ `SagPanel` başlık "Plan ayrıntısı": `Kamera` (`move`), `Ölçek` (`size`), `Açı` (`angle`), `Süre` (`duration_s` sn), "Çekim niyeti" (`purpose` + `action`), ana eylem **"Kareyi onayla"** = üç kapıyı da `true` yapan tek `gate` çağrısı (keyframe yoksa ya da `saltOkunur` ise devre dışı; kapılar zaten açıksa "Onaylandı" rozeti ve eylem yerine "Onayı geri al"). `gelismis` = mevcut `<StoryboardEkrani slug onDegisti />` (Kilit 1 onayı, tahta önizlemesi ve eski storyboard bu sekmede).

- [ ] **Step 1: Write the failing test**: `Storyboard HUB plan listesini ve ilk planın ayrıntısını gösterir` (sahte `fetch` `/storyboard`: 3 plan), `Kareyi onayla üç kapıyı açan gate isteğini gönderir` (gövde birebir), `keyframe yoksa Kareyi onayla devre dışı ve yer tutucu görünür` (Review Focus 3), `saltOkunur iken Kareyi onayla devre dışı` (Focus 5), `plansız filmde yer tutucu ve çökme yok` (Focus 1), `/storyboard 500 ise hata görünür ve Gelişmiş sekmesi açılır` (Focus 4: sekmeye tıkla, "Storyboard çalışma alanı" bölgesi görünür), `plana tıklayınca sağ panel o planı gösterir`.
- [ ] **Step 2: Run** `npx vitest run src/karar/ekranlar/StoryboardHub.test.tsx`. Expected: FAIL.
- [ ] **Step 3: Implement** `StoryboardHub`; veri yükleme `useCallback` + `useEffect`; yazan istek sonrası yeniden yükle ve `onDegisti?.()`. Ortak `istekJson` yardımcısı bu dosyada yerel kalır (kopya `StoryboardEkrani` ile aynı hata ayıklama davranışı: `detail` mesajı).
- [ ] **Step 4: Run** testler + tam vitest + tsc. Expected: PASS.
- [ ] **Step 5: Commit** `feat(karar): Storyboard HUB ekrani (plan listesi, kare izgarasi, plan ayrintisi)`.

### Task 3: Çekim HUB ekranı

**Files:**
- Create: `src/karar/ekranlar/CekimHub.tsx`
- Modify: `src/karar/hub/hub.css` (`hub-cekim-kareler`, `hub-kuyruk-tablo`)
- Test: `src/karar/ekranlar/CekimHub.test.tsx`

**Interfaces:**
- Consumes: Task 1 bileşenleri; Plan 1 bileşenleri; `useIsSayaci` yok (kendi `GET /api/queue`); uçlar `GET /api/projects/{slug}/storyboard` (plan başına `engine`, `duration_s`, `keyframe`, `priority`), `GET /api/queue` (`items[]: id, ad, durum, tahmin_dk`; `pending_minutes`), `POST /api/queue/items` (gövde `{ ad, tahmin_dk, komut }` — `CekimEkrani` içindeki `kuyrugaEkle` ile **aynı komut kuruluşu**: `komut` dizisi ve `--sadece <planId>`; mevcut kodu okuyup birebir aynı biçimi üret), mevcut `CekimEkrani` (Gelişmiş'te değişmeden).
- Produces: `CekimHub({ slug, onDegisti?, saltOkunur? }): JSX.Element`.

Düzen (`HUB/Çekim.png`): sol "Plan listesi" (küçük keyframe, id + amaç, rozet: kuyrukta çalışan → Çalışıyor/Seçili, kuyrukta bekleyen → Bekliyor, keyframe var → Hazır); orta: seçili plan başlığı, büyük keyframe, altında "İlk kare" ve "Son kare" iki kutu (ilk kare = `keyframe`; son kare için arka ucu olan alan yoksa yer tutucu "Son kare yok" gösterilir, uydurma görsel yok); sağ `SagPanel` "Çekim ayarları": **Motor** çipi (`h3` / `kod` / `blender`, planın mevcut `engine` değeri seçili, salt gösterim; değiştirme yalnız Gelişmiş'te), **Süre** (`duration_s` sn), ana eylem **"Kuyruğa ekle"** (seçili plan için `POST /api/queue/items`; `saltOkunur` iken devre dışı); `gelismis` = mevcut `<CekimEkrani />`. Alt şerit "İş kuyruğu" tablosu (Plan, Açıklama = `ad`, Durum = rozet; en çok 5 satır; boşsa "Kuyruk boş."). Seed (`Seed`) alanı arka uçta plan başına olmadığı için **gösterilmez** (kuyruk komutunda seed Gelişmiş'tedir).

- [ ] **Step 1: Write the failing test**: `Çekim HUB plan listesi, seçili plan ve motor çipini gösterir`, `Kuyruğa ekle seçili plan için /api/queue/items'a --sadece planId ile POST eder` (gövde `komut` içinde `--sadece` ve plan id), `kuyruk satırları tabloda rozetle görünür`, `/api/queue 500 iken hata görünür, Kuyruğa ekle yine plan listesi bozulmadan çalışır` (Focus 4), `saltOkunur iken Kuyruğa ekle devre dışı` (Focus 5), `plansız filmde yer tutucu` (Focus 1), `Gelişmiş sekmesi eski Çekim çalışma alanını açar`.
- [ ] **Step 2: Run** `npx vitest run src/karar/ekranlar/CekimHub.test.tsx`. Expected: FAIL.
- [ ] **Step 3: Implement** `CekimHub`; kuyruk her yazıdan sonra ve 10 sn aralıkla tazelenir (iptal bayraklı, unmount'ta temizlenir).
- [ ] **Step 4: Run** testler + tam vitest + tsc. Expected: PASS.
- [ ] **Step 5: Commit** `feat(karar): Cekim HUB ekrani (plan listesi, cekim ayarlari, is kuyrugu)`.

### Task 4: Dailies HUB ekranı

**Files:**
- Create: `src/karar/ekranlar/DailiesHub.tsx`
- Modify: `src/karar/hub/hub.css` (`hub-dailies-take`, `hub-dailies-karsilastir`)
- Test: `src/karar/ekranlar/DailiesHub.test.tsx`

**Interfaces:**
- Consumes: Task 1 bileşenleri; Plan 1 bileşenleri; `GET /api/projects/{slug}/dailies` (`groups[]: shot_id, purpose, priority, selected_take, takes[]: take, katman, mp4_rel, karar, not, izlendi`), take seçme/RED yazan uçlar (`DailiesEkrani.tsx` içindeki mevcut `istekJson` çağrıları: seçme ve oy uçlarını oradan **birebir** kopyala), `RecoveryPanel` kurtarma ucu (`components/RecoveryPanel.tsx` içindeki çağrı), `mediaUrl`; mevcut `DailiesEkrani` (Gelişmiş'te değişmeden).
- Produces: `DailiesHub({ slug, onDegisti?, saltOkunur? }): JSX.Element`.

Düzen (`HUB/Dailies.png`): sol "Planlar" (küçük görsel = planın seçili/ilk take'inin video ilk karesi, "P07 · amaç", altmetin "3 take · Karar bekliyor" / "Seçildi" / "Çekim bekliyor" — durum `selected_take` ve take sayısından türetilir); orta: seçili take'in oynatıcısı (`<video controls>`; take yoksa `YerTutucu`), altında "Take'ler" şeridi (Take A/B/C küçük görsel çipleri; seçili take amber çerçeve + onay işareti), sağ üstte "A/B karşılaştır" (yalnız ≥2 take; iki oynatıcıyı yan yana açar); sağ `SagPanel` "Yönetmen kararı": "Çekim niyeti" (`purpose`), "Yönetmen notu" (seçili take `not`, boşsa gösterilmez), "Kararın etkisi" ("Take B kurguya gider."), "Görüntü kilidi: N plan seçim bekliyor." (`selected_take === null` olan grup sayısı); ana eylem **"Take B'yi kurguya al"** (mevcut seçme ucu), ikincil **"Yeniden çekim iste"** (seçili take için mevcut RED oyu ucu, ardından o plan için mevcut kurtarma planı ucu; ilk istek hatalıysa ikincisi çağrılmaz). Arka uca bağlı olmayan "Yönetmen notu" yazma alanı eklenmez (not yalnız okunur; yazma Gelişmiş'te). `saltOkunur` iken iki eylem de devre dışı. `gelismis` = mevcut `<DailiesEkrani />` (+ eski görünüm).

- [ ] **Step 1: Write the failing test**: `Dailies HUB planları ve seçili take oynatıcısını gösterir`, `Take'i kurguya al mevcut seçme isteğini gönderir` (URL ve gövde mevcut uçla aynı), `Yeniden çekim iste RED oyunu ve ardından kurtarma planını çağırır; RED başarısızsa kurtarma çağrılmaz` (Focus 6), `tek take iken A/B karşılaştır yok, iki take iken iki video açar`, `take yokken oynatıcı yerine yer tutucu ve Take'i kurguya al devre dışı`, `saltOkunur iken eylemler devre dışı` (Focus 5), `/dailies 500 iken hata görünür ve Gelişmiş açılır` (Focus 4), `plansız filmde çökmez` (Focus 1).
- [ ] **Step 2: Run** `npx vitest run src/karar/ekranlar/DailiesHub.test.tsx`. Expected: FAIL.
- [ ] **Step 3: Implement** `DailiesHub`; take adları "Take A/B/C" etiketi take sırasından türetilir (kayıt adı `title` olarak kalır). Oynatıcı `key` = take adı (take değişince yeniden kurulur).
- [ ] **Step 4: Run** testler + tam vitest + tsc. Expected: PASS.
- [ ] **Step 5: Commit** `feat(karar): Dailies HUB ekrani (take karsilastirma, yonetmen karari)`.

### Task 5: Bağlama, eski test uyarlaması, canlı doğrulama ve belge

**Files:**
- Modify: `src/karar/ProjeCalismaAlani.tsx` (`Storyboard`, `Çekim`, `Dailies` dalları yeni Hub bileşenlerini çizer; `saltOkunur` iletilir), `src/karar/ProjeCalismaAlani.test.tsx` ve eski ekranların testleri gerekirse, `docs/superpowers/plans/2026-12-03-karar-odasi-parite.md` ("HUB Plan 2 durumu"), `FilmFactory/HANDOFF.md` (en üst)
- Test: `src/karar/ProjeCalismaAlani.test.tsx` (yeni durumlar)

**Interfaces:**
- Consumes: Task 2-4 `StoryboardHub`, `CekimHub`, `DailiesHub` (ortak props `{ slug, onDegisti?, saltOkunur? }`).
- Produces: ekran adına göre Hub seçimi; eski `StoryboardEkrani`/`CekimEkrani`/`DailiesEkrani` yalnız Gelişmiş sekmesinden erişilir.

- [ ] **Step 1: Write the failing test**: `ProjeCalismaAlani Storyboard/Çekim/Dailies ekranlarında Hub düzenini (Plan listesi + Ayrıntı paneli bölgeleri) çizer`, `saltOkunur Hub'a iletilir`, `eski ekran kontrolleri Gelişmiş sekmesinden erişilebilir` (her üç ekran için bir eski kontrol: Kilit 1 onay notu, "Gece Kuyruğuna Ekle", RED gerekçesi).
- [ ] **Step 2: Run** `npx vitest run src/karar`. Expected: FAIL (yeni testler); eski ekran testleri etkilenirse **aynı davranışı Gelişmiş sekmesine tıklayarak** doğrulayacak biçimde uyarlanır, kapsam düşmez.
- [ ] **Step 3: Implement** bağlama. Tohum (yalnız izole kök): `deneme-bosta` için `ffmpeg -f lavfi -i testsrc` ile 3 küçük PNG keyframe ve plan kayıtları (mevcut `sc01_sh01` planının tanımlandığı dosyayı bul: `grep -rl sc01_sh01 <izole kök>`; aynı biçimle 2 plan daha ekle ve keyframe yollarını bağla); Dailies için mevcut take'e iki take daha (`ffmpeg testsrc` mp4 + `take-log.csv` satırı). Gerçek filmlere ve 8742'ye dokunulmaz.
- [ ] **Step 4: Run** tam `npx vitest run` ve `npx tsc -b --noEmit` (Expected: temiz). 5178'de **yeni sekmede** 1440x900: Storyboard, Çekim, Dailies, her biri `HUB/*.png` ile yan yana; kaydırma çubuğu yok (listeler hariç), konsol temiz; DOM tekrar sayımı (görünür düğme adları) Gelişmiş sekmesi hariç tekrarsız. Yazan uç canlı doğrulama: Storyboard "Kareyi onayla" (gate dosyasına yazar) ve Dailies "Take'i kurguya al" (`take-log.csv`). **GPU uçları (Çekim "Kuyruğa ekle" kuyruğa yazar ama çalıştırmaz; yine de canlı tıklanmaz, yalnız vitest) çağrılmaz.**
- [ ] **Step 5: Docs** parite belgesine "HUB Plan 2 durumu" (yapılanlar, `HUB/*.png` fark listesi, canlı doğrulananlar/doğrulanmayanlar) ve HANDOFF.md notu; **Commit** `feat(karar): Storyboard, Cekim, Dailies HUB duzenine baglandi` ve ayrı `docs(karar): HUB Plan 2 dogrulama kaydi ve devir notu`.

---

## Self-review

- **Spec kapsamı:** §6 aşama 3 ilk üç ekran (Storyboard, Çekim, Dailies), §5.6 "bağla" (Take A/B/C karşılaştırma, "Yeniden çekim iste" tek düğme, gerçek motor listesi), §10/5 take küçük görseli = video ilk karesi, ek uç yok (Task 1 `KucukGorsel`), §7 doğrulama (Task 5). Animatik, Skor ve ses, Master, Teslim, Başlangıç, Hikâye, Kurgu, Pano/Projeler/Kurulum Plan 3-4'te; "Ek çekim (B-roll)" durumu ve Seed alanı bu planda yok (Çekim'de seed arka uçta plan bazlı olmadığı için gösterilmez, B-roll Plan 3'e bırakıldı).
- **Sapma notu:** Spec "Seed" ve "kamera hareketi" seçicisi gösterir; mevcut arka uç plan başına kamera hareketi/seed yazmıyor. Burada motor/süre salt gösterim ve "Kuyruğa ekle" vardır; düzenleme Gelişmiş'te kalır. Hazar onayı gereken tek nokta bu daraltma.
- **Tip tutarlılığı:** `PlanSatiri`, `PlanListesi`, `KucukGorsel`, `usePlanSecimi`, `StoryboardHub`, `CekimHub`, `DailiesHub` adları görevler arasında aynıdır; ortak props `{ slug, onDegisti?, saltOkunur? }`.
- **Oran:** Görev başına imza, düzen kararı, test adı ve komut var; kod gövdesi yok. Uç gövdeleri "mevcut koddan birebir" diye işaret edilir (gövdeyi yeniden yazmak plan uzunluğunu şişirirdi, yürütücü ilgili dosyayı okur).
