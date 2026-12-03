# HUB Plan 3: Animatik, Skor ve ses, Master, Teslim Ekranları Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Başlıklar `### Task N:` biçimindedir (yürütme betikleri yalnız bu sözcüğü tanır).

**Goal:** Animatik, Skor ve ses, Master ve Teslim ekranlarını `HUB/Animatik.png`, `HUB/SkorveSes.png`, `HUB/Master.png`, `HUB/Teslim.png` kalitesinde HUB düzenine çevirmek; eski ekranlar Gelişmiş sekmesinde değişmeden kalır.

**Architecture:** Plan 1-2'nin `UcKolon`, `SagPanel`, `PlanListesi`, `KucukGorsel`, `usePlanSecimi`, `YerTutucu`, `Rozet` bileşenleri yeniden kullanılır; her ekran için `*Hub.tsx` mevcut arka uç uçlarını okur/yazar. `ProjeCalismaAlani` ekran adına göre Hub'ı seçer.

**Tech Stack:** React + TypeScript + Vite, Vitest + Testing Library, `gui/frontend/src/karar/`; doğrulama 5178 + izole backend 8747 (`deneme-bosta`).

**Spec:** `docs/superpowers/specs/2026-12-03-hub-kalitesi-karar-odasi-design.md` (§5.6 "bağla/sonra/çıkar", §6 aşama 3, §10/4 Teslim/Master gerçekliği). Önceki planlar: `2026-12-03-hub-temel-kabuk-ozet-plan.md`, `2026-12-03-hub-ekranlar-storyboard-cekim-dailies-plan.md` (ikisi tamam). Dal/worktree: `FilmFactory-wt/karar-kuyrugu`.

## Global Constraints

- Yeni renk yok; yeni CSS yalnız `src/karar/hub/hub.css` içine, `hub-` önekli. Uzun tire ve "adeta/büyüleyici" gibi klişeler yok; arayüz Türkçe.
- **Süs kontrol yok:** arka ucu olmayan düğme, fader, M/S, onay kutusu, değer gösterilmez. Spec §5.6 "sonra" kalemleri (dalga formu, canlı VU, fader, Künye, "Teslim paketini hazırla") ya gösterilmez ya devre dışı + açıklamalı yer tutucudur. **5.1 ses ve HDR Rec. 2020 ifadeleri yazılmaz**; gerçek çıktı yazılır (stereo, `color_standard` değeri, Rec.709).
- Her Hub `{ slug, onDegisti?, saltOkunur? }` alır (`HubEkranProps`, `StoryboardHub.tsx`'ten içe aktarılır). `saltOkunur` iken hiçbir yazan düğme etkin değildir. Gelişmiş sekmesi `<fieldset className="calisma-fieldset" disabled={saltOkunur}>` içinde (Plan 2 dersi); `ProjeCalismaAlani`'daki `HUB_EKRANLARI` kümesine ekran adı eklenir ki dıştan fieldset okuma etkileşimini kilitlemesin.
- Eski bileşenlere (`AnimatikEkrani`, `SkorSesEkrani`, `MasterEkrani`, `TeslimEkrani`) dokunulmaz; yalnız Gelişmiş sekmesinde çizilir. Eski testler silinmez.
- **GPU ve medya üreten uçlar canlı çağrılmaz** (4K upscale, çekim). Master "oluştur" ve Animatik "üret" vitest'te sahte `fetch` ile doğrulanır; canlıda tıklanmaz (Hazar onayı + süre tahmini gerekir). Push/merge yok.
- İstek yardımcısı (`istekJson`) her dosyada yerel kalır (Plan 2 deseni, `detail` mesajı). Medya URL'si `mediaUrl(slug, rel)`.
- Commit'te `git add` yalnız adı verilen dosyalarla yapılır (worktree'deki `gui/frontend/node_modules` sembolik bağı asla eklenmez).
- Tam `npx vitest run` ve `npx tsc -b --noEmit` her görev sonunda temiz.

## Review Focus

1. Planı/sekansı/cue'su/master'ı olmayan film: dört ekran çökmez, tek eylemli yer tutucu gösterir.
2. Seçili öğe (sekans, cue, master) yenilemeyle listeden düşerse seçim ilk öğeye döner (`usePlanSecimi`).
3. Görseli/videosu olmayan öğe: bozuk medya öğesi yok, yer tutucu.
4. Arka uç 500'ü (`/storyboard`, `/music`, `/audio`, `/master`, `/kapilar`): hata görünür, sol sütun "Plan yok" gibi yanıltıcı metin göstermez (yüklenemedi mesajı), Gelişmiş sekmesi açılır.
5. `saltOkunur`: yazan düğmeler kapalı, sekme ve oynatıcı gibi okuma etkileşimi açık.
6. Teslim'de arka ucu olmayan kalemler (Künye, paket hazırlama) devre dışı ve açıklamalı; kalite kontrol satırı veri gelmeden "geçti" işareti göstermez.

---

### Task 1: Animatik HUB ekranı

**Files:**
- Create: `src/karar/ekranlar/AnimatikHub.tsx`
- Modify: `src/karar/hub/hub.css` (`hub-anim-*`)
- Test: `src/karar/ekranlar/AnimatikHub.test.tsx`

**Interfaces:**
- Consumes: `PlanListesi`, `KucukGorsel`, `usePlanSecimi`, `UcKolon`, `SagPanel`, `YerTutucu`, `HubEkranProps`, `AnimatikEkrani` (Gelişmiş); uçlar `GET /api/projects/{slug}/storyboard` (`shots[]: id, scene, duration_s, purpose, keyframe`; `fps`; `animatics[]: name, rel_path`), `GET /api/projects/{slug}/music` (`MusicData`: `mx_tam_rel`, `cues[].maket`), `POST /api/projects/{slug}/storyboard/animatic` (gövde `{ zoom: number, muzik_rel_path?: string }`, yanıt `{ job_id }`; `AnimatikEkrani.animatikUret` ile birebir aynı gövde ve `isGunluguneAboneOl` bitişte yeniden yükler).
- Produces: `AnimatikHub(props: HubEkranProps): JSX.Element`.

Düzen (`HUB/Animatik.png`): sol "Sekanslar" (planlar `scene` alanına göre gruplanır: satır = sekans no + ilk planın amacı + toplam süre `mm:ss`, küçük görsel = sekansın ilk planının keyframe'i; `scene` null olan planlar tek "Sahnesiz" grubunda); orta: animatik video oynatıcı (`animatics[0]`, yoksa `YerTutucu` "Animatik üretilmedi" + eylem "Animatiği üret"), altında plan şeridi (planların keyframe'leri `duration_s` ile orantılı `flex-grow`, seçili sekansın planları amber çerçeve) ve "Müzik maketi" satırı (seçili müzik dosya adı ya da "Müzik seçilmedi"; dalga formu yok); sağ `SagPanel` "Tempo ve süre": FPS (salt gösterim), toplam süre `mm:ss`, **Kamera yakınlaştırma** çipleri (4 değer: `1.00`, `1.04`, `1.06`, `1.10`; `role="radiogroup"`), **Geçici müzik** (seçenekler: `mx_tam_rel` ve cue `maket` yolları, tekrarsız; ≤6 ise çip, değilse açılır liste; "Yok" seçeneği), ana eylem **"Animatiği üret"** (animatik varsa etiket "Animatiği yeniden üret"; `saltOkunur`/işlemde devre dışı). `gelismis` = `<AnimatikEkrani />`.

- [ ] **Step 1: Write the failing test**: `sekansları scene alanına göre gruplar ve süreyi toplar` (3 plan, scene 1,1,2 → 2 satır, "00:12" gibi), `Animatiği üret zoom ve müzik yoluyla /storyboard/animatic'e POST eder` (gövde `{ zoom: 1.06, muzik_rel_path }` ve zoom çipi değişince `1.1`), `animatik yoksa oynatıcı yerine yer tutucu`, `animatik varsa video öğesi çizer ve etiket yeniden üret olur`, `saltOkunur iken Animatiği üret devre dışı`, `plansız filmde yer tutucu` (Focus 1), `/storyboard 500 iken hata ve Gelişmiş açılır, sol sütun yüklenemedi der` (Focus 4), `keyframe'siz sekans için bozuk img yok` (Focus 3). `AnimatikEkrani` modül sahte (Plan 2 deseni).
- [ ] **Step 2: Run** `cd gui/frontend && npx vitest run src/karar/ekranlar/AnimatikHub.test.tsx`. Expected: FAIL (modül yok).
- [ ] **Step 3: Implement** `AnimatikHub`. Sekans türetme saf yardımcı `sekanslaraAyir(shots): { id: string; baslik: string; sureSn: number; kapak: string | null; planIdleri: string[] }[]` dosya içinde dışa aktarılır ve ayrıca test edilir. Sol sütun hata durumunda `PlanListesi`'nin `bos` prop'u ile "Sekanslar okunamadı" gösterir.
- [ ] **Step 4: Run** testler + tam vitest + tsc. Expected: PASS.
- [ ] **Step 5: Commit** `feat(karar): Animatik HUB ekrani (sekans listesi, plan seridi, tempo ve sure)`.

### Task 2: Skor ve ses HUB ekranı (TAMAMLANDI 2026-12-03)

**Files:**
- Create: `src/karar/ekranlar/SkorSesHub.tsx`
- Modify: `src/karar/hub/hub.css` (`hub-ses-*`)
- Test: `src/karar/ekranlar/SkorSesHub.test.tsx`

**Interfaces:**
- Consumes: Task 1 deseni; uçlar `GET /music` (`MusicData.cues[]: id, tema, sahne, giris, cikis, secili, maket, adaylar[]`), `GET /audio` (`AudioData.timeline.katmanlar[]: rol, ad, at, sure, gain_db, var`, `toplam_sn`, `latest_mix_rel`, `mix_renders[]`), `POST /audio/mix/render` ve `POST /audio/measure` (`SkorSesEkrani.tsx` içindeki çağrıların gövdesi ve yanıt işleme **birebir kopyalanır**: dosyayı okuyup aynı gövdeyi kur; ölçüm yanıtı `MeasureYaniti.measurement`), `SkorSesEkrani` (Gelişmiş).
- Produces: `SkorSesHub(props: HubEkranProps): JSX.Element`.

Düzen (`HUB/SkorveSes.png`): sol "Müzik cue'ları" (satır: `tema || id`, süre `cikis-giris` `mm:ss`, rozet: `secili` varsa Hazır "Seçili", maket varsa Bekliyor "Maket", aksi halde rozetsiz); orta üst: seçili cue'nun ses oynatıcısı (`<audio controls>`, öncelik `secili` sonra `maket`; ikisi de yoksa `YerTutucu`); orta alt: **kanal şeridi**: Diyalog, Efekt, Ortam, Müzik satırları; `timeline.katmanlar` `rol` ile kanala eşlenir (eşleme tablosu dosya içinde: `dialogue|vo → Diyalog`, `effects|sfx → Efekt`, `ambience → Ortam`, `music|muzik → Müzik`, bilinmeyen rol "Diğer" satırı), katman `at`/`sure` ile `toplam_sn` içinde orantılı blok olarak çizilir; **dalga formu, M/S ve fader yok**; kanalda katman yoksa satır soluk "Boş". Sağ `SagPanel` "Mikser": **Hedef** `-14 LUFS` salt gösterim (`MasterData.target_lufs` okunmaz; sabit metin yazılmaz: `/audio/measure` yanıtındaki `target_lufs` varsa o, yoksa "-14 LUFS (yayın hedefi)"), son ölçüm değeri (`measurement` içinden entegre LUFS; alan adı `SkorSesEkrani`'nın gösterdiği ile aynı), kanal başına gain değeri (`gain_db`, salt gösterim); ana eylem **"Miksi önizle"** (`/audio/mix/render`; bitince `latest_mix_rel` varsa oynatıcı altında "Son miks" `<audio>`), ikincil **"Ölçüm yap"** (`/audio/measure`). `saltOkunur` iken ikisi devre dışı. `gelismis` = `<SkorSesEkrani />`.

- [ ] **Step 1: Write the failing test**: `cue listesi ve rozetleri` (secili/maket), `seçili cue oynatıcısı secili dosyayı kullanır, yoksa maketi, ikisi de yoksa yer tutucu`, `kanal şeridi katmanları role göre eşler ve boş kanalı Boş yazar`, `fader/M/S yok` (queryByRole('slider') null, "M"/"S" düğmesi yok), `Miksi önizle mevcut mix/render ucunu aynı gövdeyle çağırır`, `Ölçüm yap measure ucunu çağırır ve LUFS değerini gösterir`, `saltOkunur iken eylemler devre dışı`, `cue'suz film için yer tutucu` (Focus 1), `/music 500 iken hata + Gelişmiş açılır` (Focus 4), `seçili cue yenilemede düşerse ilk cue` (Focus 2).
- [ ] **Step 2: Run** `npx vitest run src/karar/ekranlar/SkorSesHub.test.tsx`. Expected: FAIL.
- [ ] **Step 3: Implement.** Saf yardımcı `kanaligaAyir(katmanlar, toplamSn)` dışa aktarılır ve ayrıca test edilir.
- [ ] **Step 4: Run** testler + tam vitest + tsc. Expected: PASS.
- [ ] **Step 5: Commit** `feat(karar): Skor ve ses HUB ekrani (cue listesi, kanal seridi, mikser ozeti)`.

### Task 3: Master HUB ekranı (TAMAMLANDI 2026-12-03; master listesi solda, kalite kontrolü çıktısı kısa listeye çevrildi)

**Files:**
- Create: `src/karar/ekranlar/MasterHub.tsx`
- Modify: `src/karar/hub/hub.css` (`hub-master-*`)
- Test: `src/karar/ekranlar/MasterHub.test.tsx`

**Interfaces:**
- Consumes: uçlar `GET /master` (`MasterData`: `default_size`, `aspect`, `color_standard`, `target_lufs`, `masters[]`, `rough_cuts[]`, `clips_4k[]`), `GET /approvals` (görüntü kilidi: `kapilar[]` içinde `ad === 'goruntu'` veya `SkorSesEkrani`/`MasterEkrani`'nın okuduğu aynı kapı adı: `MasterEkrani.tsx` ve `Approvals` tipini okuyup adı doğrula), `POST /master/conform` (gövde `{ size, engine, loudnorm }`, `MasterEkrani.camGibiMasterBaslat` ile **birebir**; `engine` ve `loudnorm` varsayılanları eski ekrandaki ilk durum değerleridir), `POST /master/qc` (gövde `{ rel_path, target_lufs, master: true }`, yanıt `QcYaniti`), `MasterEkrani` (Gelişmiş; `boyutSecenekleri` mantığı dışa aktarılmış yardımcı gerekirse `MasterEkrani.tsx`'ten **içe aktarılmaz**, kopyalanmaz: yeniden yazılmış küçük saf yardımcı `cozunurlukSecenekleri(aspect, defaultSize)` `MasterHub.tsx` içinde, testle aynı tablo).
- Produces: `MasterHub(props: HubEkranProps): JSX.Element`.

Düzen (`HUB/Master.png`): orta: büyük önizleme oynatıcısı (seçili master `<video controls>`; master yoksa `YerTutucu` "Master yok" + açıklama), altında iki seçici: **Kaynak (kurgu)** (`rough_cuts`, açılır liste, boşsa "Kurgu yok") ve **Master adayı** (`masters`, açılır liste); sağ üst `SagPanel` "Master ayarları": **Çözünürlük** çipleri (≤3), **Renk** salt gösterim (`color_standard`, bilinmiyorsa "Rec.709"), **Görüntü kilidi** (Onaylı yeşil rozet / Bekliyor), sonra "Kalite kontrolü" bölümü: satırlar **Çözünürlük** (seçili boyut), **Ses yüksekliği** (`target_lufs` LUFS hedefi), **Konteyner** (seçili dosya uzantısı: `.mp4`/`.mov`/`.mkv`); satır başındaki onay işareti **yalnız** `/master/qc` yanıtı `ok: true` ise çıkar, aksi halde nötr nokta ("Henüz denetlenmedi"); ikincil eylem **"Kalite kontrolü çalıştır"** (`/master/qc`, seçili master yoksa devre dışı); ana eylem **"Master oluştur"** (`/master/conform`; görüntü kilidi açık değilse devre dışı + "Görüntü kilidi onaylanmadan master oluşturulamaz." açıklaması). 4K upscale ve codec seçimi Gelişmiş'te kalır (GPU). `saltOkunur` iken iki eylem devre dışı. `gelismis` = `<MasterEkrani />`.

- [ ] **Step 1: Write the failing test**: `master yokken yer tutucu`, `master varken video ve master adayı seçici`, `görüntü kilidi kapalıyken Master oluştur devre dışı ve açıklama görünür`, `kilit açıkken Master oluştur conform ucuna {size, engine, loudnorm} POST eder` (gövde `MasterEkrani` ile aynı), `çözünürlük çipi gövdedeki size'ı değiştirir`, `QC çalışmadan onay işareti yok; ok:true yanıtta üç satır işaretlenir; ok:false yanıtta işaret yok ve çıktı uyarısı görünür` (Focus 6), `saltOkunur iken eylemler devre dışı`, `/master 500 iken hata + Gelişmiş açılır` (Focus 4), `seçili master yenilemede düşerse ilk master` (Focus 2), `cozunurlukSecenekleri 21:9 ve 9:16 için ilgili tabloyu verir`.
- [ ] **Step 2: Run** `npx vitest run src/karar/ekranlar/MasterHub.test.tsx`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** testler + tam vitest + tsc. Expected: PASS.
- [ ] **Step 5: Commit** `feat(karar): Master HUB ekrani (onizleme, ayarlar, kalite kontrolu)`.

### Task 4: Teslim HUB ekranı (TAMAMLANDI 2026-12-03; Hazar onayıyla düzen: solda son kontroller, ortada maddeler, sağda teslim özeti; süs düğme yok)

**Files:**
- Create: `src/karar/ekranlar/TeslimHub.tsx`
- Modify: `src/karar/hub/hub.css` (`hub-teslim-*`)
- Test: `src/karar/ekranlar/TeslimHub.test.tsx`

**Interfaces:**
- Consumes: uçlar `GET /master` (`masters[]`, `license_report_exists`, `color_standard`, `default_size`), `GET /kapilar` (`KapilarRaporu`: `script_gate`, `look_gate`, `production_gate`, `editorial_gate`, her biri `{ durum, maddeler[], blok_sayisi, uyari_sayisi }`), `GET /subtitles` (`AltyaziDurumu`: `hazir`, `diller`, `dosyalar`), `POST /license/report` (`TeslimEkrani`'ndaki gövde ve işleme **birebir**), `TeslimEkrani` (Gelişmiş; Sosyal Merkez, altyazı üretimi ve eski kart kümeleri orada).
- Produces: `TeslimHub(props: HubEkranProps): JSX.Element`.

Düzen (`HUB/Teslim.png`; spec §10/4): sol: "Onaylı master" kartı (`masters[0]` adı, boyut `default_size`, renk `color_standard`; master yoksa `YerTutucu`; Süre ve Ses satırı yalnız veri varsa: **ses satırı "5.1" yazmaz**, yazmaz); orta "Teslim paketi": dört satır, her satırda durum rozeti ve (varsa) tek eylem: **Master video** (Hazır/Eksik), **Altyazı** (`hazir` ve diller listesi; eylem yok, Gelişmiş'e yönlendirme metni), **Lisans raporu** (`license_report_exists`; eylem "Raporu oluştur" `/license/report`), **Künye** (devre dışı satır, açıklama "Bu sürümde künye üretimi yok."); satırlarda **onay kutusu yok**; altında "Son kontroller": `/kapilar` dört grubu (Senaryo, Görünüm, Üretim, Kurgu ve Teslim) satır başına durum işareti (`ok` işaret, `uyari` uyarı, `blok` engel) ve blok/uyarı sayısı; `/kapilar` okunamazsa "Kontroller okunamadı" (işaret yok). Sağ `SagPanel` "Çıktı ayarları": teslim hedefi ve format arka uçta yazılmadığı için **gösterilmez**; yerine açıklama "Teslim paketi bu sürümde Gelişmiş sekmesindeki araçlarla hazırlanır." ve devre dışı ana düğme **"Teslim paketini hazırla"** + "Paket hazırlama henüz bağlı değil." açıklaması. `gelismis` = `<TeslimEkrani />`. `saltOkunur` iken "Raporu oluştur" devre dışı.

- [ ] **Step 1: Write the failing test**: `master kartı ve yer tutucu` (master yok), `paket satırları durum rozetleriyle; onay kutusu yok` (queryAllByRole('checkbox') boş), `Raporu oluştur license/report ucunu çağırır`, `Künye satırı ve Teslim paketini hazırla devre dışı ve açıklamalı` (Focus 6), `kapılar dört grup ve blok sayısını gösterir`, `/kapilar 500 iken Kontroller okunamadı ve işaret yok` (Focus 6), `saltOkunur iken Raporu oluştur devre dışı`, `/master 500 iken hata + Gelişmiş açılır` (Focus 4), `metinde 5.1 ve HDR geçmez` (container.textContent testi).
- [ ] **Step 2: Run** `npx vitest run src/karar/ekranlar/TeslimHub.test.tsx`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** testler + tam vitest + tsc. Expected: PASS.
- [ ] **Step 5: Commit** `feat(karar): Teslim HUB ekrani (paket durumu, son kontroller)`.

### Task 5: Bağlama, eski test uyarlaması, canlı doğrulama ve belge (TAMAMLANDI 2026-12-03; ek olarak Kurgu HUB ve üst şerit düzeltmesi)

**Files:**
- Modify: `src/karar/ProjeCalismaAlani.tsx` (`Animatik`, `Skor ve ses`, `Master`, `Teslim` dalları Hub çizer; `HUB_EKRANLARI` genişler), `src/karar/ProjeCalismaAlani.test.tsx`, gerekirse diğer eski testler, `docs/superpowers/plans/2026-12-03-karar-odasi-parite.md` ("HUB Plan 3 durumu"), `/Users/hazarvolgaekiz/dev/shared/FilmFactory/HANDOFF.md` (en üst, gitignored)
- Test: `src/karar/ProjeCalismaAlani.test.tsx`

**Interfaces:**
- Consumes: Task 1-4 `AnimatikHub`, `SkorSesHub`, `MasterHub`, `TeslimHub` (`HubEkranProps`).
- Produces: ekran adına göre Hub; eski ekranlar yalnız Gelişmiş'ten.

- [ ] **Step 1: Write the failing test**: `ProjeCalismaAlani` tablosunda `AnimatikEkrani/SkorSesEkrani/MasterEkrani/TeslimEkrani` beklentileri `*Hub` sahte bileşenlerine çevrilir (`vi.mock('./ekranlar/AnimatikHub', ...)` vb.), `saltOkunur Hub'a iletilir` (4 ekran), `saltOkunur iken Hub ekranları fieldset ile sarılmaz` (4 ekran).
- [ ] **Step 2: Run** `npx vitest run src/karar`. Expected: FAIL (yeni testler). Eski testler etkilenirse aynı davranış Gelişmiş'e tıklanarak doğrulanır, kapsam düşmez.
- [ ] **Step 3: Implement** bağlama + `HUB_EKRANLARI` = `Storyboard, Çekim, Dailies, Animatik, Skor ve ses, Master, Teslim`.
- [ ] **Step 4: Verify:** tam `npx vitest run` + `npx tsc -b --noEmit` temiz. 5178'de (Plan 2'deki gibi) kabuk ekranları Başlangıç bitmeden kilitli olduğundan **geçici** `hubdeneme.html` + `src/karar/_hubdeneme.tsx` kurulur (commit'e girmez, iş bitince silinir; Plan 2 deneme sayfasının aynısı, `?ekran=animatik|ses|master|teslim`). Tohum (yalnız izole kök `deneme-bosta`): Animatik için mevcut 3 plana `scene` değerleri ve 1 animatik mp4 (`03_previz/animatic/` altına `ffmpeg testsrc`), Master için `08_teslim/masters/` altına 1 mp4 ve `05_kurgu/` rough cut, Skor için mevcut cue 1M1'e `maket` wav (ffmpeg `sine`). Tarayıcıda 1440x900'de dört ekran `HUB/*.png` ile yan yana, konsol temiz. Canlı yazma doğrulaması: Teslim "Raporu oluştur" (`license/report`, GPU değil); Skor "Ölçüm yap" (`audio/measure`, ffmpeg); **Animatik üret, Master oluştur ve her GPU ucu canlı çağrılmaz** (yalnız vitest).
- [ ] **Step 5: Docs + Commit.** Parite belgesine "HUB Plan 3 durumu" (yapılanlar, Plan sapmaları, canlı doğrulananlar ve doğrulanmayanlar, `HUB/*.png` fark listesi) ve HANDOFF notu; commit `feat(karar): Animatik, Skor ve ses, Master, Teslim HUB duzenine baglandi` ve ayrı `docs(karar): HUB Plan 3 dogrulama kaydi ve devir notu`.

---

## Self-review

- **Spec kapsamı:** §6 aşama 3'ün kalan dört ekranı (Animatik, Skor ve ses, Master, Teslim); §5.6 "sonra" kalemleri (dalga formu, VU/fader, Künye, paket hazırlama) süssüz bırakıldı; "çıkar" kalemi (5.1, HDR) metinden temizlendi ve testle korundu; §10/4 Teslim/Master gerçekliği (QC işareti veriye bağlı, paket onay kutusu yok). Başlangıç, Hikâye, Kurgu cilası ve Pano/Projeler/Kurulum Plan 4'te; Plan 2'den ertelenen küçükler de Plan 4'te toplanır.
- **Sapma notu (Hazar'a açık):** Mockup'taki fader, M/S, dalga formu, Hedef/Format seçicisi, Künye ve çok kanallı canlı VU arka uçta yok; gösterilmez. Teslim "paket onay kutuları" yerine durum satırları gelir. Master'da codec ve 4K upscale (GPU) Gelişmiş'te kalır; HUB'ın ana eylemi take bazlı `conform`'dur. Mockup'taki "Kurgu v03/Master v01" sürüm seçicileri yerine `rough_cuts` ve `masters` dosya listeleri kullanılır.
- **Tip tutarlılığı:** Ortak `HubEkranProps` (`StoryboardHub.tsx`), `PlanSatiri`, `PlanListesi`, `KucukGorsel`, `usePlanSecimi`; yeni adlar `AnimatikHub`, `SkorSesHub`, `MasterHub`, `TeslimHub`, `sekanslaraAyir`, `kanaligaAyir`, `cozunurlukSecenekleri` görevler arasında aynıdır.
- **Oran:** Görev başına imza, düzen kararı, test adları ve komut var; uç gövdeleri "mevcut koddan birebir" diye işaret edilir (yürütücü ilgili dosyayı okur).

---

## Ek (2026-12-03 gece): Skor ve ses icin dalga formu, fader, M/S (ONAYLANDI ve UYGULANDI 2026-12-03; dalga formu canvas yerine SVG)

Hazar istedi: kanal seridi blok cizilmesin; dalga formu, fader ve M/S duzmelerinin arka uclari olussun ve kullanilsin. Bu ek Task 2'yi (SkorSesHub) degistirir; "suse kontrol yok" kurali bu uc kontrol icin istisnadir (artik gercek). Hazar 2026-12-03'te onayladi.

Kesif:
- Dalga: `GET /projects/{slug}/music/cues/{cue_id}/waveform?file=<rel>` var (`compute_waveform`, `gui/backend/readers/production.py`, ffmpeg + RMS, onbellekli) ama cue'ya bagli.
- Fader: `mix.json` katmanlarinda `gain_db` var; `skills/sinema-studyo/scripts/mix.py` `render_plan` (satir ~193) uyguluyor. `PUT /audio/mix-plan` tum plani yaziyor.
- M/S: `mix.json`'da `mute`/`solo` yok, `render_plan` okumuyor.

Kontrat:
1. `GET /projects/{slug}/audio/waveform?rel_path=&points=` : dosya bazli, `compute_waveform` cekirdegini yeniden kullanir. Test: sahte wav -> zarf; bozuk yol -> 400.
2. `PATCH /projects/{slug}/audio/mix-plan/bus/{bus}` govde `{gain_db?, mute?, solo?}`; `mix.json` icinde `bus_durum: {bus: {gain_db, mute, solo}}`; gain siniri -60..+12; atomik yazim. Test: yaz/oku, sinir disi -> 422.
3. `mix.py render_plan`: solo varsa yalniz solo kanallar, mute olanlar cikar, kanal `gain_db` katman kazancina eklenir; `bus_durum` yoksa cikti bugunkuyle ayni. Test: mute/solo kombinasyonlari, eski mix.json geriye uyum.
4. SkorSesHub: kanal seridinde canvas dalga formu, dikey fader (`input range`, dB etiketi), M ve S (`aria-pressed`); 300 ms debounce PATCH, hata olursa eski degere don + `role="alert"`; `saltOkunur` iken devre disi.
5. Kapsam disi: anlik (Web Audio) onizleme yok; etki "Miksi onizle" render'inda duyulur.
6. Eski ekranlara ve GPU uclarina dokunulmaz; canli dogrulamada yalniz sentetik kisa wav.
Siralama: backend TDD (pytest) -> frontend TDD (vitest) -> Task 2 SkorSesHub'a entegre.
