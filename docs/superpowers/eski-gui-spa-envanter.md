# Eski GUI → SPA envanteri (salt okunur analiz)

Tarih: 2026-12-04. Kapsam: eski Vite GUI (`gui/frontend/src`) ile yeni Next SPA (`codex-gui-spa`) karşılaştırması. Hiçbir dosya değiştirilmedi, sunucu yeniden başlatılmadı.

Yöntem: üç salt okunur ajan eski GUI'yi aşama gruplarına göre taradı, SPA karşılığını `codex-gui-spa` içinde grep ve okumayla doğruladı. Proxy eksikleri `codex-gui-spa/lib/proxy-policy.ts` içindeki `RULES` regex'leriyle karşılaştırıldı. Eski GUI yolları `gui/frontend/src/`, SPA yolları `codex-gui-spa/` altındadır. Uç yolları `/api/projects/{slug}/` önekini taşır. `VAR` olanlar yalnız çalışan karşılık anlamına gelir. Her satırı tarayıcıda çalıştırarak denemedim. `doğrulanamadı` yazan yerler gerçekten bakılamadı.

Öncelik: **P1** günlük akışı bozan ya da iş kaybettiren eksik, **P2** önemli kolaylık, **P3** süs ya da nadir.

## 1. Özet

- **Eksiklerin çekirdeği Hikâye üretim zinciri.** Eski GUI sinopsis üretimi, onayı, sahne listesi üretimi, ayrıntı yazımı ve senaryo onayını düğmelerle yapıyor. SPA'da bunların hiçbiri ve proxy kuralları yok, yalnız elle düzenleme (PUT) var. Pilot bu işi arka planda yapıyor olabilir. Elle yönetmek isteyen kullanıcı için boşluk P1.
- **Look DNA kilidi arayüzden konamıyor ve açılamıyor.** SPA yalnız "kilitli, salt okunur" uyarısı gösteriyor (`story.tsx:392`).
- **Plan kareleri için bölgesel düzeltme yok** (`keyframes/regional-edit`). SPA'daki bölgesel düzeltme yalnız kimlik kartı içindir (`identity-card.tsx:195`).
- **Çekim:** tekil H3 çekimini başlatma ve durdurma (`shoot/start`, `shoot/stop`) ile kod render (`kod/render`) yok. H3 yalnız kuyruğa ekleniyor (`capture.tsx:117`).
- **Dailies:** RED oyu, otomatik öneri, RED'leri toplama, take yükleme ve take bölme yok. Yükleme için ayrıca gövde sınırı yok, varsayılan 1 MB (`proxy-policy.ts:106`) video sığdırmaz.
- **Ses:** cue üretimi, auto-plan, QC, birleştirme ve tema onayı yok. SPA yalnız cue seçme, maket, waveform ve miks katmanlarını yapıyor.
- **Kurulum SPA'da salt okunur.** MLX başlat/boşalt, kalite politikası yazma, bulut API anahtarı, model seçimi ve MCP kurulumu bağlanmamış.
- **Projeler:** proje temizleme ve disk bilgisi yok. **Teslim:** sosyal merkez yok.
- **SPA'ya özgü ve eski GUI'de olmayan:** diyalog kilidi (`dialogue-lock.tsx`), miks katmanı PATCH'i (`sound.tsx:163`), Poly Haven kitaplığı (eski GUI'de de var, SPA'da ayrı bileşen), pilot karar ekranı (`pilot-decision.tsx`).
- **Yapısal fark:** SPA'da Kimlikler ve Look ayrı aşama değil, Hikâye aşamasının sekmeleri (`story.tsx:17-22`). Eski GUI'de `ekranlariBirlestir` aynı birleştirmeyi yapıyor (`karar/ekranlar.ts`), yani davranış korunmuş.

## 2. Başlangıç

| Özellik | Eski GUI | SPA | Eksik / gerekli | Ö |
|---|---|---|---|---|
| Brief temel ve yaratıcı alan kaydı | `karar/ekranlar/BaslangicEkrani.tsx:120` PUT `brief` | VAR `components/production.tsx:77` | – | – |
| En-boy oranı | `components/BriefView.tsx:178` PUT `aspect` | VAR `gates.tsx:152`, `production.tsx:137` | – | – |
| H3 lisans kabulü, gösterim bölgesi | `BaslangicEkrani.tsx:58,120` PUT `brief` | VAR `production.tsx:125-129` | – | – |
| Senaryodan ton ve kurgu önerisi | `BriefForm.tsx:285` POST `brief/draft-from-script` | VAR `production.tsx:83` POST `brief/suggest` | İki rotanın eşdeğerliği doğrulanamadı | P3 |
| Tek cümleden brief taslağı | `BriefForm.tsx:234` POST `brief/draft` | YOK | Uç ve arayüz | P2 |
| Öneri penceresi (fark onayı, öneri tazeliği) | `BriefOneriPenceresi.tsx`, `BaslangicEkrani.tsx:91` GET `story` | KISMİ `production.tsx:91-102` | Öneri boş alanlara doğrudan yazılıyor, fark onayı ve "öneri eskidi" uyarısı yok | P3 |
| Anlatım türü, sosyal profil seçici | `brief/TurSecici.tsx:32` GET `/api/sosyal/profiller`; `HikayeEkrani.tsx:198` POST `story/anlatim-tur` | YOK | Tür, sinopsis ve senaryo tonunu belirliyor. İki uç da proxy'de yok | P2 |
| Anlatım metni | `BriefForm.tsx:194` PUT `brief/anlatim` | VAR `story.tsx:242` | – | – |
| Anlatım turu ve rozeti | `AnlatimTurRozet.tsx` | YOK | Kullanıcı yönlendirmesi | P3 |

## 3. Hikâye (Kimlikler ve Look dahil)

| Özellik | Eski GUI | SPA | Eksik / gerekli | Ö |
|---|---|---|---|---|
| Sinopsis düzenle ve kaydet | `StoryPanel.tsx:111` PUT `story/sinopsis` | VAR `story.tsx:242` | – | – |
| **Sinopsis üret / yeniden üret** | `StoryPanel.tsx:89`, `HikayeEkrani.tsx:230` POST `story/sinopsis` | YOK | Üretim düğmesi ve proxy kuralı | P1 |
| **Sinopsis onayı** | `StoryPanel.tsx:118`, `HikayeEkrani.tsx:256` POST `story/sinopsis/approve` | YOK | Onay kapısı arayüzden verilemiyor | P1 |
| **Sahne listesi üret** | `HikayeEkrani.tsx:271`, `story/ScenarioTab.tsx:71` POST `story/sahneler` | YOK | Sahneler yalnız elle ekleniyor | P1 |
| **Sahne ayrıntısı yaz, tek sahneyi yeniden yaz** | `HikayeEkrani.tsx:284`, `ScenarioTab.tsx:95,157` POST `story/senaryo` | YOK | Yalnız PUT var, POST proxy'de yok | P1 |
| **Senaryo onayı** | `HikayeEkrani.tsx:325`, `ScenarioTab.tsx:174` POST `story/senaryo/approve` | YOK | – | P1 |
| Senaryo ve sahne düzenleyici kaydı | `ScenarioTab.tsx:98` PUT `story/senaryo` | VAR `story.tsx:259` | – | – |
| Sahneleri metinden içe aktar | `ScenarioTab.tsx:56,80` POST `story/ice-aktar` | YOK | – | P2 |
| Plan içe aktarma (önizle, yaz) | `story/PlanIceAktar.tsx:23` POST `story/plan-ice-aktar` | YOK | – | P2 |
| Sahne zenginleştirme | `story/SahneZenginlestir.tsx:44` POST `story/sahne-zenginlestir` | YOK | Önizleme ve yazma | P2 |
| Plan hazırlık özeti | `story/PlanHazirlik.tsx:10` GET `story/hazirlik` | YOK | – | P3 |
| Bağlantı denetimi, plan ve ses taslağı | `story/LinksTab.tsx:34,126,139,141` GET `story/baglanti`, POST `story/plan-taslagi`, `story/ses-taslagi` | KISMİ: `plan-taslagi` var `storyboard.tsx:306,313` | `baglanti` ve `ses-taslagi` yok | P2 |
| Kapsama haritası | `story/CoverageMapCard.tsx:17,26` GET ve POST `story/coverage-map` | YOK | – | P3 |
| Sekanslar (perdeye göre gruplama) | `SekanslarPaneli.tsx`, `SenaryoPaneli.tsx` | VAR, salt okunur `story.tsx:271` | – | – |
| Sahne kartı alanları | `SahneKarti.tsx` | KISMİ `story.tsx:246-270` | Alan alan karşılaştırılmadı | P3 |
| Brief'ten toplu kimlik önerisi | `KimliklerEkrani.tsx:165` POST `continuity/draft` | VAR `story.tsx:207` | – | – |
| Kimlik başına öneri | `cast/CastGallery.tsx:263` POST `continuity/suggest` | VAR `story.tsx:305` | – | – |
| Kimlik kartı kaydı | `KimliklerEkrani.tsx:124` PUT `continuity` | VAR `story.tsx:194` | – | – |
| Yasaklar TR→EN çeviri | `ContinuityForm.tsx:96`, `cast/RuleCards.tsx:45` POST `cast/translate` | YOK | SPA iki alanı elle dolduruyor (`story.tsx:376`) | P2 |
| Aday üret, düzelt, fotoğraftan | `CastGallery.tsx:151,190,204` POST `cast/{g}/{id}/preview, revise, from-photo` | VAR `identity-card.tsx:80,87,95` | – | – |
| Referans kilitle, aç, yükle, kareden aday al | `CastGallery.tsx:218,232`, `cast/DrawerSources.tsx:29,40` | VAR `identity-card.tsx:109,133,137,138` | – | – |
| Karakter türü, kaynak nesne, nesne–plan eşleme | `cast/CharacterKind.tsx:23`, `ObjectPlans.tsx:16`, `CastGallery.tsx:301` PUT | VAR `model3d.tsx:142,194,208` | – | – |
| 3B GLB üret, yükle, Blender aç ve al | `CastGallery.tsx:325,364,382` | VAR `model3d.tsx:70,88,121,124` | – | – |
| Gerçekçilik paneli (açıklama, kritik, referans yolu, iskelet, kaynak ara ve seç, yapı) | `cast/RealismPanel.tsx:34-186` GET `cast/objects/{id}/realism`; POST `enrich`, `sources/search`, `sources/select`; PUT `description`, `critical`, `reference-path`, `skeleton`, `structure` | YOK | Hiçbiri proxy'de yok | P2 |
| Look DNA alanları düzenle, kaydet | `LookEkrani.tsx:259` PUT `look-dna` | VAR `story.tsx:219` | – | – |
| Look DNA AI önerisi | `LookEkrani.tsx:210`, `LookDnaPanel.tsx:61` POST `look-dna/suggest` | YOK | – | P2 |
| **Look DNA kilitle / aç (gerekçeyle)** | `LookEkrani.tsx:270,284`, `LookDnaPanel.tsx:83,87` POST `look-dna/lock`, `look-dna/unlock` | YOK | SPA yalnız uyarı gösteriyor (`story.tsx:392`) | P1 |
| Look sekmeleri | `LookSekmeleri.tsx` | VAR `story.tsx:21-22,390-413` | – | – |
| Kimlik sekmeleri | `KimliklerEkrani.tsx` | VAR `story.tsx:17-25` | – | – |
| Varlık kitaplığı (Poly Haven) | `actions/Blender3DPanel.tsx:81,90` | VAR `asset-library.tsx:37,46` | – | – |
| Mekân seti, kat planı | `Blender3DPanel.tsx:46` POST `locations/{id}/blender-set` | VAR `blender.tsx:113,129` | – | – |

## 4. Storyboard

| Özellik | Eski GUI | SPA | Eksik / gerekli | Ö |
|---|---|---|---|---|
| Plan şeridi: ilk kare, son kare, hareket önizlemesi | `StoryboardView.tsx:458-603` | VAR `storyboard.tsx:259-269` | – | – |
| Sürükleyerek sıralama ve geri alma | `hooks/useShotOrder.ts:24,38` PUT `shots/order`, POST `shots/order/undo` | VAR `storyboard.tsx:151-170,229-230` | – | – |
| Kare üret (katman, tohum, onay) | `actions/KeyframeGenerate.tsx:46` POST `keyframes/generate` | VAR `keyframe.tsx:39` | – | – |
| Son kare üret ve seç | `EndFramePicker.tsx:22` PATCH `shots/{id}/end-keyframe` | VAR `keyframe.tsx:49,91` | – | – |
| **Plan karesi bölgesel düzeltme (kutu çizimi, dry-run, `confirm_token`)** | `StoryboardView.tsx:237-252` POST `keyframes/regional-edit` | YOK | Uç proxy'de yok. SPA'daki bölgesel düzeltme yalnız kimlik kartı için | P1 |
| Plan niyeti yaz | `NiyetPanel.tsx:60` POST `shots/{id}/intent` | VAR, Çekim ekranında `gates.tsx:88`, `capture.tsx:205` | Storyboard'da yalnız `plan_turu` etiketi (`storyboard.tsx:302`) | P2 |
| Niyet düzelt (cümle ya da alan) | `NiyetPanel.tsx:66,72` POST `shots/{id}/intent/correct` | YOK | – | P2 |
| Niyet onayla, geri al | `NiyetPanel.tsx:78,81` POST ve DELETE `approvals/niyet` | VAR `gates.tsx:84,106` | – | – |
| Tüm niyetleri toplu onayla | `StoryboardView.tsx:141` POST `approvals/niyet/all` | YOK | Proxy regex'i bu yolu geçirmiyor | P2 |
| Moment marker (asıl an) | `MomentMarker.tsx:42` POST `shots/{id}/intent/moment` | YOK | – | P2 |
| Storyboard onayı (Kilit 1) ver, geri al | `ApprovalPanel.tsx:94` POST ve DELETE `approvals/storyboard` | VAR `gates.tsx:114-142`, `storyboard.tsx:301` | – | – |
| Tema onayı | `ApprovalPanel.tsx:94` POST `approvals/tema` | YOK | – | P2 |
| Kapı özeti | `GatesPanel.tsx:26` GET `kapilar` | VAR `gates.tsx:21`, `storyboard.tsx:288` | – | – |
| Plan kapılarını yaz | `StoryboardHub.tsx:89` PATCH `shots/{id}/gate` `{gates}` | KISMİ | SPA yalnız `{keyframe}` gönderiyor (`keyframe.tsx:92`) | P3 |
| Pafta üret | `StoryboardView.tsx:156` POST `storyboard/board` | VAR `storyboard.tsx:257` | – | – |
| Süre, motor, meta, geçiş | `ShotEngineControls.tsx:102`, `ShotGecisSecici.tsx:31` PATCH `shots/{id}/meta` | KISMİ `storyboard.tsx:213`, `animatic.tsx:244` | Plan düzeyinde `gecis` ve kod şablonu yok | P3 |
| Plan–mekân/saat bağlama | `ContinuitySuggest.tsx:158` PUT `shots/links` | YOK | – | P2 |
| Blender plan sahnesi ve 3B kareler | `BlenderSceneButton.tsx:13`, `BlenderKeyframesButton.tsx:32` | VAR `blender.tsx:92,169` | – | – |
| Plan süreklilik zinciri | `ChainToggle.tsx:21` PATCH `shots/{id}/chain` | VAR `shot-chain.tsx:28-32` | – | – |
| Plan taslağı | `LinksTab.tsx:126` POST `story/plan-taslagi` | VAR `storyboard.tsx:306,313` | – | – |

## 5. Animatik

| Özellik | Eski GUI | SPA | Eksik / gerekli | Ö |
|---|---|---|---|---|
| Animatik oluştur (müzik yerleşimiyle) | `AnimatikEkrani.tsx:98` POST `storyboard/animatic` | VAR `animatic.tsx:261` | – | – |
| Kamera yakınlaştırma seçenekleri (1.0–1.5) | `AnimatikEkrani.tsx:56,92-93` | KISMİ | Gövdede `zoom` gönderilmiyor (`animatic.tsx:261-262`) | P2 |
| Önizleme: kaynak seçimi, video, plan şeridi | `AnimatikHub.tsx:189-199` | VAR `animatic.tsx:138-146` | – | – |
| Müzik kartı: tempo, maket | `AnimatikMuzikKarti.tsx`, `MusicCueTools.tsx:29` | VAR `animatic.tsx:183-185` | – | – |
| Cue seç, yerleşimi kaydet, dalga formu | `AnimatikMuzikKarti.tsx:29` GET `music` | VAR `animatic.tsx:154,195` | – | – |
| Cue repaint (ACE-Step zaman aralığı) | `MusicCueTools.tsx:47` POST `music/cues/{id}/repaint` | YOK | – | P3 |
| Süreyi zaman çizelgesinden sürükle | `AnimatikEkrani.tsx` | VAR `animatic.tsx:244,254` | – | – |
| Finder'da göster | `StoryboardView.tsx:197` POST `system/reveal` | KISMİ `master-tools.tsx:40` | Animatik ekranında düğme olup olmadığı doğrulanamadı | P3 |
| Hub özet kartları ("çekim sırası") | `AnimatikHub.tsx`, `StoryboardHub.tsx` | KISMİ (Proje Özeti) | Eski GUI'deki yeri doğrulanamadı | – |

## 6. Çekim

| Özellik | Eski GUI | SPA | Eksik / gerekli | Ö |
|---|---|---|---|---|
| H3 ön kontrol (dry-run) | `CekimKuyrukView.tsx:201`, `CekimEkrani.tsx:209` POST `shoot/dry-run` | VAR `capture.tsx:111` | `confirm_token` yalnız gösteriliyor | P3 |
| **H3 çekimini onaylı başlat** | `CekimKuyrukView.tsx:215`, `CekimEkrani.tsx:234` POST `shoot/start` | YOK, H3 yalnız kuyruğa (`capture.tsx:117`) | Düğme ve proxy kuralı | P1 |
| **Çekimi durdur** | `CekimKuyrukView.tsx:239`, `CekimEkrani.tsx:255` POST `shoot/stop` | YOK | Çalışan tekil çekim iptal edilemiyor (yalnız `queue/stop`) | P1 |
| Toplu H3 çekimi (katman, adım, seçilenler, öncelik, zorla) | `CekimKuyrukView.tsx:244-262` POST `queue/items` | KISMİ, tek plan `capture.tsx:117` | Filmin tüm planlarını toplu kuyruğa alma | P2 |
| Kuyruğa ekle | `CekimKuyrukView.tsx:256` | VAR `capture.tsx:117,90` | – | – |
| Kuyruk öğesi sil | `CekimKuyrukView.tsx:273` DELETE `queue/items/{id}` | VAR `queue-control.tsx:80` | – | – |
| Gece kuyruğunu başlat | `QueueTools.tsx:38` POST `queue/start` | VAR `queue-control.tsx:26` | – | – |
| Kuyruğu durdur | `CekimKuyrukView.tsx:282` POST `queue/stop` | VAR `queue-control.tsx:43` | – | – |
| Biten işleri temizle | `QueueTools.tsx:25`, `CekimEkrani.tsx:434` POST `queue/clean` | YOK | Biten ve hatalı işler birikiyor | P2 |
| Bulut video çekimi | `CekimKuyrukView.tsx:343` POST `shoot/cloud` | YOK | GET `system/cloud-apis` proxy'de var, çağıran UI yok | P2 |
| MLX modellerini çekim öncesi boşalt | `CekimKuyrukView.tsx:323` POST `system/mlx/unload` | KISMİ, `bellek_devri` bayrağı `capture.tsx:112,128` | Ayrı düğme ve `auto_manage_mlx` | P3 |
| Kalite katmanı politikası | `CekimKuyrukView.tsx:126` GET `system/quality-policy` | KISMİ, katmanlar sabit `capture.tsx:14-18` | Sunucu varsayılanı değişirse uyuşmaz | P3 |
| **Kod render (Canvas/Three.js)** | `ShotEngineControls.tsx:230`, `CekimKuyrukView.tsx:301` POST `kod/render` | KISMİ, yalnız kuyruğa `kod --plan` `capture.tsx:98` | Şablon, seviye, fps ile doğrudan render | P1 |
| Kod canlı önizleme (iframe) | `KodCanliOnizleme.tsx:37` GET `shots/{id}/kod-onizleme` | YOK | HTML yanıtı için proxy kuralı | P2 |
| Kod şablon seçici | `KodSablonSecici.tsx` PATCH `meta {kod_sablon}` | YOK | PATCH kuralı var, alan formda yok | P2 |
| 3B sahne nesne ayarları | `Sahne3DNesneAyarlari.tsx` PATCH `meta {sahne3d}` | YOK | – | P2 |
| Mimari parametre formu | `MimariParamsForm.tsx:44` PATCH `meta {mimari}` | YOK | – | P3 |
| Kinetik yazı alanı ve render | `ShotEngineControls.tsx:157,177,262` | YOK | – | P3 |
| Motor seçimi | `ShotEngineControls.tsx:210` | VAR, Storyboard'da `storyboard.tsx:52,213` | Çekim ekranından değişmiyor | P3 |
| Kamera alanları | `ShotCameraControls.tsx:31` PATCH `meta` | VAR, Storyboard'da `storyboard.tsx:18,57` | – | – |
| Süreklilik çipleri (mekân, nesne, karakter) | `actions/ShotContinuityChips.tsx:40` PATCH `meta` | YOK | – | P2 |
| Zincir | `ChainToggle.tsx:21` | VAR `shot-chain.tsx:28` | – | – |
| Son kare seçimi, kare üretimi | `EndFramePicker.tsx`, `KeyframeGenerate.tsx` | VAR `keyframe.tsx:39,49,91` | – | – |
| Blender çekimi, kareler, sahne, set, kat planı | `BlenderShootButton.tsx:78,102` ve diğerleri | VAR `blender.tsx:92,113,129,161,169` | – | – |
| İş günlüğü (canlı akış) | `hooks/useJob.ts`, `JobsModal.tsx` | VAR `workspace.tsx:59,71`, `use-studio-job.ts:15` | – | – |

## 7. Dailies

| Özellik | Eski GUI | SPA | Eksik / gerekli | Ö |
|---|---|---|---|---|
| Oylama SECILDI / YEDEK + not | `DailiesView.tsx:64` PATCH `dailies/{take}/vote` | VAR `dailies.tsx:207` | – | – |
| **RED oyu, RED kapılı take için zorunlu gerekçe** | `DailiesView.tsx:50-58` | KISMİ, RED yalnız uyarı | RED düğmesi ve gerekçe zorunluluğu. Boş not yanıtı doğrulanamadı | P1 |
| Otomatik öneri | `DailiesView.tsx:78` POST `dailies/recommend` | YOK | – | P2 |
| RED'leri çöpe taşı | `DailiesView.tsx:120` POST `dailies/purge-rejected` | YOK | – | P2 |
| Take sil | `DailiesView.tsx:102` DELETE `dailies/{take}` | VAR `take-delete.tsx:20` | – | – |
| İzlendi işareti | `DailiesView.tsx:136` POST `takes/{id}/watched` | VAR `dailies.tsx:192` | – | – |
| **Harici take yükleme** | `DailiesView.tsx:166` POST `dailies/upload-take?shot_id&source` | YOK | UI, proxy kuralı ve `maxBodyBytes` (şu an 1 MB) | P1 |
| Take bölme (parti, atama, silme) | `TakeSplitTools.tsx:57,73,97,116` | YOK | Aynı gövde sınırı sorunu | P2 |
| A/B karşılaştırma, take şeridi | `DailiesView.tsx` | VAR `dailies.tsx:207-250` | – | – |
| Finder'da göster | `DailiesView.tsx:147` | KISMİ `master-tools.tsx:44` (Master'da) | Dailies'te düğme yok | P3 |
| Kurtarma planı | `RecoveryPanel.tsx:27` POST `kurtarma/plan` | YOK | – | P2 |

## 8. Kurgu

| Özellik | Eski GUI | SPA | Eksik / gerekli | Ö |
|---|---|---|---|---|
| Zaman çizelgesi, klip listesi, monitör | `EditTimeline.tsx`, `KurguView.tsx:44` GET `edit` | VAR `editing.tsx:316-400` | – | – |
| Kırpma ve sıralama, geçiş | `KurguView.tsx:71` PUT `edit` | VAR `editing.tsx:316,327-345,69` | – | – |
| Seçili take'leri eşitle (sync-selected) | `KurguView.tsx:160` POST `edit/sync-selected` | KISMİ, "N take ekle" `editing.tsx:380` PUT `edit` | Kaldırma ve güncelleme yok. Proxy kuralı var, UI çağırmıyor | P2 |
| Kaba kurgu | `KurguView.tsx:111` POST `edit/rough` | KISMİ `editing.tsx:350` boş gövde | `render_yok`, `katman_bindir`, `mute_clip_audio` seçenekleri yok | P2 |
| Kinetik kurgu | `KurguView.tsx:139` POST `edit/kinetic` | YOK | – | P3 |
| Kurgu kilidi (picture-lock) ver, geri al | `KurguEkrani.tsx:237,262` | VAR `editing.tsx:393`, `gates.tsx:118` | – | – |
| Pickup çekimleri | `PickupPanel.tsx:29,42`, `KurguEkrani.tsx:283,309` GET, POST `pickup`, PUT `pickup/{id}` | YOK, GET kuralı var ama çağıran yok | Panel ve POST, PUT kuralları | P2 |
| Ses zaman çizelgesi, SFX (kurgu bağlamı) | `SoundTimeline.tsx`, `SfxList.tsx` | KISMİ `editing.tsx` | Eski bileşenlerin kullanım yeri doğrulanamadı | P3 |

## 9. Ses

| Özellik | Eski GUI | SPA | Eksik / gerekli | Ö |
|---|---|---|---|---|
| **Cue planı otomatik (auto-plan)** | `SkorSesEkrani.tsx:128`, `BesteciView.tsx:164` POST `music/auto-plan` | YOK | – | P1 |
| **Cue müzik üretimi (dry-run, onay, iş)** | `SkorSesEkrani.tsx:172,183`, `BesteciView.tsx:224-233` POST `music/cues/{id}/generate` | YOK | Üretim paneli, onay belirteci, SSE | P1 |
| Cue QC | `SkorSesEkrani.tsx:235` POST `…/qc` | YOK | – | P2 |
| Cue seç | `SkorSesEkrani.tsx:213` POST `…/select` | VAR `sound.tsx:253` | – | – |
| Tempo, maket | `MusicCueTools.tsx:29` | KISMİ, maket `sound.tsx:258`; tempo `animatic.tsx:185` | Ses ekranında tempo yok | P3 |
| Cue düzenle (süre, prompt) | `BesteciView.tsx:187` PUT `music/cues/{id}` | YOK | – | P2 |
| Repaint | `MusicCueTools.tsx:47` | YOK | – | P3 |
| Cue'ları birleştir | `SkorSesEkrani.tsx:252` POST `music/merge` | YOK, kural var, UI yok | Düğme | P2 |
| Tema onayı | `SkorSesEkrani.tsx:150` POST `approvals/tema` | YOK | – | P2 |
| Waveform (cue) | `BesteciView.tsx:79` | VAR `sound.tsx:113` | – | – |
| Kanal waveform (`rel_path`) | `SkorSesKanal.tsx:36` GET `audio/waveform?rel_path` | YOK | – | P3 |
| TTS | `SkorSesEkrani.tsx:269` POST `audio/tts` | VAR `voiceover.tsx:58` | – | – |
| Ses tedavisi | `AudioTools.tsx:31` POST `audio/treat` | VAR `voiceover.tsx:155` | – | – |
| Miks planı (toplu) | `AudioTools.tsx:58` POST `audio/mix-plan` | YOK | – | P3 |
| Kanal (bus) gain, mute | `SkorSesHub.tsx:172` PATCH `audio/mix-plan/bus/{kanal}` | YOK, SPA katman modeli kullanıyor | – | P2 |
| Miks render | `SkorSesEkrani.tsx:290` POST `audio/mix/render` | VAR `sound.tsx:225` | – | – |
| Ölçüm | `SkorSesEkrani.tsx:309` POST `audio/measure` | VAR `sound.tsx:352` | – | – |
| Miks master (-14 LUFS) | `SkorSesEkrani.tsx:330` POST `audio/mix/master` | YOK, kural var, UI yok | Düğme | P2 |
| SFX listesi | `SfxList.tsx`, `SesMiksView.tsx:147` | KISMİ `sound.tsx:141` | Ayrı liste ve önizleme yok | P3 |
| Diyalog kilidi, miks katmanları | eski GUI'de doğrulanamadı | VAR `dialogue-lock.tsx:35,65`, `sound.tsx:163` | SPA'ya özgü | – |

## 10. Master

| Özellik | Eski GUI | SPA | Eksik | Ö |
|---|---|---|---|---|
| Conform (4K, take bazlı) | `MasterEkrani.tsx:152` | VAR `master-tools.tsx:123` | – | – |
| Upscale (dry-run, belirteç) | `MasterEkrani.tsx:184,202` | VAR `master-tools.tsx:102` | – | – |
| Interp | `InterpTools.tsx:47` | VAR `master-tools.tsx:112` | – | – |
| QC | `MasterEkrani.tsx:235` | VAR `finishing.tsx:67` | – | – |
| Export | `MasterTools.tsx:38` | VAR `finishing.tsx:156` | – | – |
| Colab reveal | `MasterTeslimView.tsx:71` POST `master/colab-reveal` | YOK | – | P3 |
| Finder'da göster | `MasterTeslimView.tsx:60` | VAR `master-tools.tsx:44` | – | – |

## 11. Teslim

| Özellik | Eski GUI | SPA | Eksik | Ö |
|---|---|---|---|---|
| Lisans raporu | `TeslimEkrani.tsx:177` | VAR `finishing.tsx:95` | – | – |
| Kapılar raporu | `TeslimEkrani.tsx:141`, `GatesPanel.tsx:26` | KISMİ, yalnız lisans uyarıları `finishing.tsx:93` | Teslimde tam kapı raporu yok | P2 |
| Altyazı üret, durum | `SubtitleTools.tsx:41,61` | VAR `master-tools.tsx:209`, `finishing.tsx:236` | – | – |
| Sosyal merkez (hazırlık, hesaplar, taslak) | `TeslimEkrani.tsx:144,223,253`, `sosyal/SosyalMerkezPanel.tsx:53,70,106` | YOK | Panel ve 3 proxy kuralı | P2 |
| Sosyal profiller (9:16 vb.) | `SosyalMerkezPanel.tsx` | YOK | Ek uç doğrulanamadı | P3 |

## 12. Pano

| Özellik | Eski GUI | SPA | Eksik | Ö |
|---|---|---|---|---|
| Telemetri (anlık) | `App.tsx:105` | VAR `workspace.tsx:225` | – | – |
| Telemetri SSE | `TelemetriBandi.tsx:23` GET `system/telemetry/stream` | KISMİ, 6,5 sn polling `studio.tsx:102` | SSE yok, kabul edilebilir | P3 |
| İş listesi ve günlük | `JobsModal.tsx` | VAR `workspace.tsx:59-110` | – | – |
| Kuyruk (liste, başlat, durdur, sil) | `PanoPage.tsx:231` | VAR `workspace.tsx:120`, `queue-control.tsx` | – | – |
| Kuyruk temizle | `QueueTools.tsx:25` | YOK | – | P2 |
| Sağlık ve RAM | `karar/api.ts:320` | VAR `workspace.tsx:226` | – | – |
| Otomatik pilot / autopilot (oto, start, step, stop) | `AutopilotBar.tsx:162,193,269,293,364` | KISMİ, pilot motoru `pilot.tsx:26`, `pilot/olay` | `/oto` uçları taşınmadı, pilot yerine geçiyor | P3 |
| Geçmiş ekranı, uyarı çekmecesi | `GecmisEkran.tsx`, `UyariCekmecesi.tsx` | doğrulanamadı | – | P3 |
| Tema, intro, lightbox | `AffeXFILMIntro.tsx`, `Lightbox.tsx` | YOK | Süs | P3 |

## 13. Projeler

| Özellik | Eski GUI | SPA | Eksik | Ö |
|---|---|---|---|---|
| Liste | `App.tsx:80` | VAR `workspace.tsx:150` | – | – |
| Yeni film | `NewFilmModal.tsx:49` | VAR `workspace.tsx:200` | – | – |
| Disk bilgisi | `ProjectCleanupModal.tsx:46` GET `projects/{s}/disk` | YOK | – | P2 |
| **Proje temizleme** | `ProjectCleanupModal.tsx:77` POST `projects/{s}/cleanup` | YOK | Onaylı temizleme. Disk dolduğunda tek yol | P1 |
| Durum yenile | `FilmWorkspace.tsx:63` POST `durum/refresh` | YOK | – | P3 |

## 14. Kurulum

| Özellik | Eski GUI | SPA | Eksik | Ö |
|---|---|---|---|---|
| Doctor | `KurulumPage.tsx:53` | VAR `workspace.tsx:245,258` | – | – |
| **MLX başlat** | `KurulumPage.tsx:70` POST `system/mlx/launch` | YOK | – | P1 |
| **MLX boşalt (RAM)** | `KurulumPage.tsx:84` POST `system/mlx/unload` | YOK | 48 GB bellek güvenliği için gerekli | P1 |
| Kalite politikası yaz | `KurulumPage.tsx:102` PUT `system/quality-policy` | KISMİ, yalnız okuma `workspace.tsx:244` | – | P2 |
| Model seç ve kaydet | `ModelsCard.tsx:45,58` PUT `settings/models` | KISMİ, yalnız liste `workspace.tsx:260` | – | P2 |
| Bulut API ekle, sil, test | `CloudApisPanel.tsx:31,49,67,85` | KISMİ, yalnız liste `workspace.tsx:261` | 3 yazma kuralı | P2 |
| MCP kurulumu | `McpSetupPanel.tsx:38,53` POST `system/mcp/install` | KISMİ, yalnız durum `workspace.tsx:262` | – | P3 |

## 15. `proxy-policy` izin listesinde olmayan, eski GUI'nin kullandığı uçlar

Tüm yollar `projects/{slug}/` önekiyle okunur, aksi belirtilmedikçe. Aşama etiketi eski GUI'de kullanıldığı yerdir.

**GET**
- `story/hazirlik`, `story/baglanti`, `story/coverage-map` (Hikâye)
- `cast/objects/{id}/realism` (Hikâye)
- `/api/sosyal/profiller` (Başlangıç), `sosyal/hazirlik`, `/api/sosyal/hesaplar` (Teslim)
- `shots/{id}/kod-onizleme` (Çekim, HTML iframe)
- `dailies/split-batches` (Dailies)
- `audio/waveform?rel_path` (Ses; kural yalnız `audio` ve `audio/dialogue` kapsıyor)
- `disk` (Projeler)
- `oto` (autopilot)
- `system/telemetry/stream` (Pano; SPA polling yaptığı için gerekmeyebilir)

**POST**
- Brief: `brief/draft`, `brief/draft-from-script` (SPA `brief/suggest` kullanıyor, eşdeğerliği doğrulanamadı)
- Hikâye: `story/sinopsis`, `story/sinopsis/approve`, `story/sahneler`, `story/senaryo`, `story/senaryo/approve`, `story/anlatim-tur`, `story/ice-aktar`, `story/plan-ice-aktar`, `story/ses-taslagi`, `story/sahne-zenginlestir`, `story/coverage-map`
- Kimlik: `cast/translate`, `cast/objects/{id}/enrich`, `cast/objects/{id}/sources/search`, `cast/objects/{id}/sources/select`
- Look: `look-dna/suggest`, `look-dna/lock`, `look-dna/unlock`
- Storyboard: `keyframes/regional-edit`, `shots/{id}/intent/correct`, `shots/{id}/intent/moment`, `approvals/niyet/all`, `approvals/tema`
- Çekim: `shoot/start`, `shoot/stop`, `shoot/cloud`, `kod/render`, `queue/clean` (kök), `system/mlx/unload`, `system/mlx/launch` (kök)
- Dailies: `dailies/recommend`, `dailies/purge-rejected`, `dailies/upload-take` (sorgu `shot_id`, `source`; gövde sınırı da yok), `dailies/split-take`, `dailies/split-batches/{n}/assign`, `kurtarma/plan`
- Kurgu: `edit/kinetic`, `pickup`
- Ses: `music/auto-plan`, `music/cues/{id}/generate`, `music/cues/{id}/qc`, `music/cues/{id}/repaint`, `audio/mix-plan`
- Master ve Teslim: `master/colab-reveal`, `sosyal/taslak`
- Projeler: `cleanup`, `durum/refresh`
- Autopilot: `oto/start`, `oto/step`, `oto/stop`
- Kurulum: `system/mcp/install`, `system/cloud-apis/{provider}/test`

**PUT**
- `shots/links`, `music/cues/{id}` (PUT), `pickup/{id}`
- `cast/objects/{id}/description`, `critical`, `reference-path`, `skeleton`, `structure`
- `settings/models`, `system/quality-policy`, `system/cloud-apis/{provider}` (kök yollar)

**DELETE**
- `dailies/split-batches/{n}` (mevcut `dailies/${token}` kalıbı tek segment eşler, bu yolu eşlemez)
- `system/cloud-apis/{provider}` (kök)

**PATCH**
- `audio/mix-plan/bus/{kanal}` (kural yalnız `audio/mix-layer`)

**Proxy'de kuralı var, ama SPA'da çağıranı olmayan uçlar** (yalnız UI eksik): POST `edit/sync-selected` (kısmen), `music/merge`, `audio/mix/master`; GET `pickup`, `system/cloud-apis`, `system/quality-policy`.

**Proxy'de var, eski GUI'de bulunamayan (SPA'ya özgü):** `audio/dialogue`, `audio/dialogue/lock`, `audio/mix-layer`, `pilot`, `pilot/olay`.

**Gövde sınırı notu:** `maxBodyBytes` yalnız `cast/*` için özel sınır tanıyor, diğer her yazma 1 MB (`proxy-policy.ts:104-110`). `dailies/upload-take` ve `dailies/split-take` video taşıdığı için taşınırken ayrı sınır gerekir.

## 16. Taşıma sırası önerisi

1. **P1 Hikâye üretim zinciri** (sinopsis, sahne, senaryo üret ve onayla) ile **Look DNA kilidi**. Pilotun bu adımları yaptığı doğrulanırsa eksik "elle yönetim" olarak kalır.
2. **P1 Çekim:** `shoot/start`, `shoot/stop`, `kod/render`.
3. **P1 Dailies:** RED oyu ve `upload-take` (gövde sınırıyla birlikte).
4. **P1 Ses:** auto-plan ve cue üretimi.
5. **P1 Storyboard:** plan karesi bölgesel düzeltme.
6. **P1 Kurulum ve Projeler:** MLX başlat ve boşalt, proje temizleme.
7. Ardından P2 grupları: kuyruk temizle, bulut çekim, take bölme, pickup, kurtarma planı, sosyal merkez, Gerçekçilik paneli, anlatım türü, niyet düzeltme, toplu niyet onayı, `shots/links`.

Not: proxy izin listesine uç eklemek yeterli değil. `proxy-policy.ts` her satırı onu kullanan bileşenle birlikte eklemeyi şart koşuyor (dosya başındaki yorum), yani kural ve arayüz birlikte taşınmalı.

## 17. Ek: Pilot Hikâye adımlarını arka planda yapıyor mu?

Kısa cevap: **Evet, üretimi pilot yapıyor; onay kararlarını yönetmen veriyor.** Bu yüzden §3'teki Hikâye P1 maddeleri "SPA'da yapılamıyor" değil, "elle ve tekil tetiklenemiyor" anlamına gelir. Pilotu kullanan akışta işlev kaybı yok. Pilotsuz, adım adım elle yönetmek isteyen kullanıcı için boşluk sürüyor.

Kanıt (yalnız okuma):

- `skills/sinema-studyo/workflow.json` omurgası sırasıyla `anlatim` → `sinopsis` → `sahneler` → `senaryo_gecis1` → `look_oneri` → `sureklilik` → ... → `senaryo_gecis2` → `baglanti` → `karar_a` adımlarını tanımlıyor.
- `scripts/_pilot_uretici.py:29-30` bu adımları üretici komutlara eşliyor: `sinopsis`, `sahneler`, `senaryo_gecis1/2` → `senaryo`. `calistir` (`:185`) bunları `oto._durak1_adim_yurut` ile koşuyor.
- `scripts/oto.py:661-675` (`_durak1_komutlari`): sinopsis için `hikaye sinopsis`, sahneler için `hikaye sahneler`, senaryo için `hikaye senaryo --gecis 1`, `oneri-terfi`, `sureklilik`, `--gecis 2` (`oto.py:583-609`). Bunlar eski GUI'nin POST `story/sinopsis`, `story/sahneler`, `story/senaryo` uçlarının çağırdığı üretimle aynı komut ailesi.
- **Sinopsis onayı pilotta otomatik verilmez.** `ONAYSIZ_ADIMLAR = ("sinopsis", "niyet")` (`_pilot_uretici.py:41`) ve `_onaysiz` süzgeci (`:136-146`) sinopsis onay komutunu çalıştırmada eler. Onay yönetmen kararıdır: `karar_uygula` → `_sinopsis_uygula` (`:278-284`) metni kaydedip `hikaye onayla ... sinopsis` çalıştırır. SPA'da karşılığı `POST pilot/olay {ad:'karar_ver', karar:'sinopsis'}`; `NOTU_ISTEGE_BAGLI_KARARLAR` içinde (`gui/backend/routes/pilot.py:40`).
- **Senaryo onayı pilot tarafından `--kaynak otomatik` ile veriliyor** (`oto.py:596,607`); sinopsis gibi süzülmüyor. Bunun kasıtlı olup olmadığı doğrulanamadı, ana oturumun bilmesi gereken bir tutarsızlık olabilir: `_pilot_uretici.py` başlığı "onaylar oto_karar / karar_uygula'nin isi" diyor.
- `karar_a` (hikâye, look, kimlikler kapısı) `_oto_karar_a` ile pilot ön onayına, yönetmen kararıyla `_onay_uygula("karar_a")`'ya bağlı (`_pilot_uretici.py:425`).
- SPA tarafı: `codex-gui-spa/components/pilot.tsx:26-28` her olayı `projects/{slug}/pilot/olay` ile gönderiyor (proxy'de `PUT/POST pilot/olay` izinli, `proxy-policy.ts`). `pilot-decision.tsx:98-104` `keyframes`, `cekim`, `master_teslim`, `dailies` için özel kart, geri kalan her karar (sinopsis, karar_a, k1, k2, look_oneri) için genel `Approval` kartı (not + "Onayla ve ilerle") çiziyor. Look önerisi `kilit_notu` ile ayrı işleniyor (`:23,103`).

Sonuçlar:

1. **Hikâye üretimi için P1 boşluk, pilotsuz kullanıma düşürülmeli (P2):** sinopsis/sahne/senaryo üretim düğmeleri pilot yürürken gerekmiyor.
2. **Pilot kararının yetersiz kaldığı yerler hâlâ P1:** (a) sinopsis kararında SPA yalnız not alıyor, metni düzenleyip kaydetme yolu `story.tsx:242` ile ayrı sayfada; karar kartında `karar_verisi` (`_pilot_uretici.py:506`) sinopsis metnini veriyor mu SPA'da gösteriliyor mu doğrulanamadı. (b) Sinopsis ya da senaryo kötü çıkarsa **yeniden üret** için SPA'da yol yok; pilot yalnız adım "hazır" değilse üretir (`oto.py:665`), `--yeniden` ayrı bir komut ve SPA proxy'sinde karşılığı yok.
3. **Look DNA kilidi** pilot dışı: `look_oneri` kararı `_look_uygula` (`_pilot_uretici.py:292`) ile kilit koyabiliyor, ama kilit sonradan açılamıyor (`look-dna/unlock` proxy'de yok). P1 olarak kalır.
4. **Bağlantı denetimi, plan ve ses taslağı** pilotun adımları (`baglanti`, `plan_taslagi`, `ses_taslagi`); SPA'da elle çalıştırma gerekmedikçe P3'e iner. `story/baglanti` sonucunu görmek için GET kuralı yine eksik (P2).

Doğrulanamadı: pilotun canlı bir filmde bu adımları gerçekten uçtan uca koşturduğu. Yalnız kod yolu okundu, çalıştırılmadı.

---

# Ek bölümler (tam envanter, 2. tur)

2. turda üç ek tarama yapıldı: kabuk ve ortak katman (§18), alan düzeyi derinleştirme (§19), arka uç uç sözleşmeleri (§20). §21 önceki bölümlere düzeltmeleri, §22 birleşik P1 listesini verir.

## 18. Kabuk ve ortak katman

Eski GUI'de iki kabuk var: hash rotalı Akış sayfası + `AutopilotBar` (`App.tsx`) ve sorgu parametreli Karar Odası (`karar/KararOdasi.tsx`). SPA yalnız `?film=&ekran=&sayfa=` kullanır ve pilot modelini temel alır.

| Alan | Eski GUI | SPA | Eksik / gerekli | Ö |
|---|---|---|---|---|
| Üst gezinme (Pano, Projeler, Kurulum) | `karar/hub/UstGezinme.tsx:20-40`, `TopBar.tsx:55-62` | VAR `studio.tsx:131` | – | – |
| Aşama şeridi, önceki/sonraki | `karar/EkranSeridi.tsx`, `CalismaBilesenleri.tsx:34` | VAR `studio.tsx:134-152` | – | – |
| Ekran durumu rozeti (bitti, şimdi, bayat, gelecek) ve ilerleme çubuğu | `karar/ekranlar.ts:18-75`, `EkranSeridi.tsx:30-38` | KISMİ: yalnız `aria-current` `studio.tsx:136` | Pilot omurgasından durum şeride yazılmalı | P2 |
| Durum satırı ("Ekran 3/12 … adım 5/20 · neden") | `ekranlar.ts:77-110` | KISMİ `pilot.tsx:42` | Adım sırası ve neden | P3 |
| Rota, geri tuşu | `hooks/useRoute.ts:26-67` | VAR (Next `Link`) `studio.tsx:37-47` | Eski `#/film/<slug>/akis2` yer imleri açılmaz | P3 |
| Film seçici (film içinde değiştir) | `TopBar.tsx:63-70` | YOK, yalnız film adı rozeti `studio.tsx:135` | Aşamayı koruyan açılır seçici | P3 |
| **Kaydedilmemiş çalışma koruması** | `KararOdasi.tsx:61`, `ProjeCalismaAlani.tsx:148-151`, `GecmisEkran.tsx:79,96` | KISMİ: yalnız kurgu kırpmada kirliyse sıralama kapanır `editing.tsx:50,80`; aşama değişimi ve `beforeunload` koruması yok | Kirli taslakta aşama/film/sekme değişimini uyaran ortak koruma | P1 |
| **Bölüm hata sınırı** | `AkisSayfa/AkisHataSiniri.tsx:15-43` | YOK (`error.tsx` ve error boundary yok) | Bir aşama çökerse sayfanın tamamı düşer; aşama içeriği için hata sınırı | P1 |
| **Pilot geri sar ("Bu aşamadan yeniden ilerle")** | `GecmisEkran.tsx:84-110`, `KararOdasi.tsx:143-151` POST `pilot/olay {ad:'geri_sar'}` | YOK (`geri_sar` hiç çağrılmıyor; `pilot/olay` zaten proxy'de açık) | Düğme, ek onay diyaloğu (`ConfirmDialog` var) | P1 |
| Karar günlüğü ve uyarı çekmecesi | `UyariCekmecesi.tsx:33-82` | KISMİ: yalnız uyarılar `pilot.tsx:61` | `pilot.gecmis` listesi | P2 |
| Pilot başlat/duraklat/devam/durdur, hata ve "Yeniden dene" | `PilotKontrolu.tsx:57-116`, `HataEkrani.tsx` | VAR `pilot.tsx:53-59,46,55` | – | – |
| Karar kipi (Otomatik/Yönetmen) | `PilotKontrolu.tsx:4-35` | VAR `pilot.tsx:35-37` | Eski ipucu metni yok | P3 |
| Karar A'da söz zorunluluğu | `OmurgaPaneli.tsx:46-70` | KISMİ: not isteğe bağlı `pilot-decision.tsx:22-23` | `karar_a` için zorunluluk doğrulanamadı | P2 |
| Omurga paneli: kalan adımlar, "önerilen düzeltme" | `OmurgaPaneli.tsx:20-32,181-196` | KISMİ: "ekranında düzelt" yalnız karar anında `pilot.tsx:49` | `omurga.adimlar` içinden `kaldi` listesi | P2 |
| Kayıtsız öneriler "Yok say" | `OmurgaPaneli.tsx:70-95`, `lib/omurga.ts:144` | YOK, proxy'de `kayitsiz-oneriler` yok | Liste ve yok say | P2 |
| Önizleme kaynağı (FLUX/3B/ikisi), `onizleme_sec` | eski GUI'de bulunamadı | VAR `pilot.tsx:38-40`, `lib/pilot.ts:14` | SPA'ya özgü | – |
| Telemetri bandı (RAM, MLX, GPU; SSE + 3 sn yedek) | `TelemetriBandi.tsx:16-59`, `App.tsx:106` | KISMİ: yalnız Pano/Kurulum'da 6,5 sn yoklama `studio.tsx:85,100-104`; film içinde band yok | GPU meşgulken iş başlatılabilir | P2 |
| GPU meşgul etiketi (sıra sayısı, MLX ayrımı) | `TopBar.tsx:26-35` | KISMİ `capture.tsx:64` | – | P3 |
| Sağlık rozeti ve sorun listesi | `TopBar.tsx:74-80`, `lib/health.ts` | KISMİ (Pano) | `issues` listesi doğrulanamadı | P3 |
| Arka plan işleri penceresi | `JobsModal.tsx`, `App.tsx:167` | KISMİ: yalnız Pano `workspace.tsx:64-122` | Film içinden erişim, üstte "n iş sürüyor" | P2 |
| İş bitişi bildirimi (toast, liste yenileme) | `App.tsx:72-100`, `hooks/jobBitis.ts` | KISMİ: işi başlatan bileşen kendi sonucunu gösterir `use-studio-job.ts:19-28` | Genel bildirim, başka ekrandan bitiş | P2 |
| 409 "GPU meşgul": etiket, saniye, bant, "Yenile" | `api.ts:9-20`, `BusyBandi.tsx` | KISMİ: ham hata `OperationNote`; ayrı bant yok `lib/studio.ts:61-71` | Eylem düğmesi | P3 |
| Canlı yenileme: kirli formu koruma, gizli sekmede durdurma | `AkisSayfa/canliVeri.ts:11-25`, `useCanliYenileme.ts` | KISMİ: pilot çalışırken 3 sn yoklama `pilot.tsx:89-95` | Gizli sekmede yoklamayı durdur, kirliyse veriyi ezme | P2 |
| Film klasörünü Finder'da aç, `durum/refresh` | `UstCubuk.tsx:55-61`, `FilmWorkspace.tsx:58-89` | KISMİ: dosya bazlı `master-tools.tsx:40-44` | Film kökü düğmesi | P3 |
| Toast yığını | `App.tsx:72-76` | KISMİ: tek `OperationNote` | Önceki mesaj ezilir | P3 |
| Lightbox (←/→, +/−, Esc) | `Lightbox.tsx:21-94` | YOK: görseller yeni sekmede `storyboard.tsx:234`, `capture.tsx:235` | `<dialog>` ile büyütme ve aday karşılaştırma | P2 |
| Plan çekmecesi (`<dialog>`) | `AkisSayfa/cekmece/PlanCekmecesi.tsx:26-96` | KISMİ (aşama içinde) | – | P3 |
| Öneri çakışma penceresi (Koru/Değiştir) | `OneriPenceresi.tsx` | YOK `production.tsx:91-102` | Dolu alan varken fark penceresi | P2 |
| Veri yükleme/hata şeridi, "Yeniden dene" | `YuklemeSeridi.tsx`, `VeriDurumu.tsx` | KISMİ `studio.tsx:141`, yeniden dene düğmesi yok | Düğme | P2 |
| Sekme klavye gezinmesi | `lib/tabKeys.ts:5-26` | VAR yalnız Hikâye `story.tsx:140` | Kurulum sekmelerinde `role="tab"` yok | P3 |
| InfoTip (modelin gördüğü İngilizce metin) | `InfoTip.tsx:11-33` | YOK | Gerekirse | P3 |
| Tema, "Sade/Ayrıntı", intro, pilot çubuğu göster/gizle | `lib/tema.ts`, `AffeXFILMIntro.tsx`, `lib/pilotPref.ts` | YOK | Süs / tercih | P3 |
| İlk açılışta Kurulum'a yönlendirme | `App.tsx:121-123` | YOK | – | P3 |
| Eski Akış kilidi (`akis-kilit`, gerekçeli aç/kapat) | `AkisSayfa/KilitAcma.tsx:20-66` | YOK | Pilot modeli yerine geçiyorsa gerekmez; karar sizin | P3 |

**SPA'da olup eski GUI'de olmayan kabuk özellikleri** (dosya:satır): güvenlik başlıkları `lib/security-headers.ts:5-9`; yalnız loopback `proxy-policy.ts` `isLoopbackAuthority`, `route.ts:61-64`; aynı-köken yazma koruması `route.ts:65-67`; `STUDIO_ENABLE_WRITES=1` anahtarı `route.ts:68`; backend yalnız loopback `route.ts:69-75`; izin listesi ve yol gezinmesi koruması; gövde sınırları (1 MB, GLB 40 MB, kimlik fotoğrafı 16 MB); özel sorgu denetimi (GLB, Poly Haven); yanıt başlığı filtresi ve `redirect:'error'` `route.ts:105-114`; demo film KIYI `lib/studio.ts:19-21`; `busyRef` tek işlem kilidi `studio.tsx:55-56`; ortak `ConfirmDialog` `confirm.tsx:14-76`; onaylı iş akışı `lib/use-approved-job.ts:1-60`; atlama bağlantısı ve odak yönetimi `studio.tsx:65-70,128`; FastAPI doğrulama hatası ayrıştırma `lib/studio.ts:61-71`; proje arama ve kart/tablo görünümü; miks katmanı için sunucu tarafı yazma kilidi `route.ts:9-46,90-96`; dar ekran yerleşimi.

## 19. Alan düzeyi derinleştirme

### 19.1 Başlangıç / Brief formu

| Alan / davranış | Eski GUI | SPA | Eksik | Ö |
|---|---|---|---|---|
| Tür çipleri, "listede yok" ve varsayılan mantığı | `briefTemel.ts:6-9,76`, `TurSecici.tsx:49-53` | VAR `production.tsx:113` | Varsayılan mantığı yok | P3 |
| Sosyal medya: yayın hedefi seçimi | `briefTemel.ts:12`, `TurSecici.tsx:54-65` | KISMİ `production.tsx:114` (serbest metin) | Hedef listesi; sunucu en-boy/süre doldurması bu satıra bağlı | P2 |
| Sosyal ölçü kartı (en-boy, master, önizleme, süre, kanca, güvenli alan) | `SosyalOlculer.tsx:16-30`, GET `sosyal/profiller` | YOK | Kart + uç; `byStage.baslangic` `story.sosyal_profil` yüklemiyor `studio.ts:31` | P2 |
| Kayıt sonrası "Otomatik ayarlandı: en-boy…" (`sosyal_uygulama`) | `BriefView.tsx:172-175` | YOK | Sunucu yanıtı gösterilmiyor | P2 |
| Tempo ipucu (plan başına 2–8 sn) | `briefTemel.ts:60-61`, `TempoIpucu.tsx:11-18` | YOK | Süre/plan tutarlılık denetimi | P2 |
| Dramaturji paketi satırı | `briefTemel.ts:63-71` | YOK | – | P3 |
| Süre/Platform/GPU hızlı çipleri | `brief.ts:28-31,43-44` | YOK | – | P3 |
| Zorunlu alan işareti, `aria-invalid`, alan yardımı | `brief.ts:25-45`, `BriefForm.tsx:325-327` | YOK | Yalnız sunucu `brief_gate_error` var | P2 |
| Eksik adım listesi, sekme rozetleri, "Kapı kapalı" çipi | `BriefView.tsx:307-350,436,461-476` | KISMİ `production.tsx:138` | İlk eksik alana git | P2 |
| Kurgu tarzı: 15 kurgucu + "Düz kurgu" + özel tarz | `BriefForm.tsx:85-101,330-379` | KISMİ `production.tsx:21-24` (düz metin) | Seçici | P2 |
| "Bağlı değil" dürüstlük notları | `BriefForm.tsx:65-73,400` | YOK | – | P3 |
| Senaryodan ton/kurgu öner; dolu alanla çakışmada Koru/Değiştir | `BriefForm.tsx:249-317` POST `brief/draft-from-script` | KISMİ `production.tsx:82-96` POST `brief/suggest` | Çakışma penceresi yok. İki uç **eşdeğer değil** (§20 notu) | P2 |
| Bayat öneri uyarısı (`oneri_kaynak`) | `BriefForm.tsx:168-175,319` | YOK | – | P3 |
| **Anlatımdan Başlangıç alanlarını doldur** | `BriefForm.tsx:231-254` POST `brief/draft` | YOK | Uç kapalı, düğme yok | P1 |
| Anlatım kutusu: 600 ms otomatik kayıt, 30.000 karakter sınırı, "Kaydedildi" | `BriefForm.tsx:177-224` | KISMİ `story.tsx:239-245` | Yalnız Hikâye'de ve elle kayıt; Başlangıç'ta anlatım yok | P2 |
| Anlatım türü rozeti, elle tür seçimi | `AnlatimTurRozet.tsx`, POST `story/anlatim-tur` | YOK | Rozet ve uç | P2 |
| Gösterim bölgesi: `[,;\s]+` ayırma, büyük harf, `aria-invalid` | `BriefView.tsx:142-148` | KISMİ `production.tsx:60,125` | Yalnız virgül, büyük harf yok | P2 |
| H3 lisans onayı: anında ayrı kayıt, "gerekmez" notu | `BriefView.tsx:197-216,563-580` | KISMİ: yalnız "Brief'i kaydet" ile yazılıyor `production.tsx:78,125-135` | Yarım brief değişikliğiyle karışır; `h3_gerekli=false` gösterimi yok | P2 |
| Kayıtta en-boyu platformdan senkronlama | `BriefView.tsx:176-184` | KISMİ `production.tsx:137` | Ayrı "Oranı uygula" gerekiyor | P2 |
| Temel bilgiler değişti → Hikâye'de "Gözden geçir / Şimdilik yoksay" | `HikayeUst.tsx:20-26` | YOK | Bayat denetimi | P2 |

### 19.2 Hikâye

| Alan / davranış | Eski GUI | SPA | Eksik | Ö |
|---|---|---|---|---|
| Sinopsis üret/yeniden üret | `StoryPanel.tsx:85-97` POST `story/sinopsis` | YOK (yalnız PUT `story.tsx:239-245`) | Pilot dışında tetiklenemiyor (§17) | P1 pilotsuz kullanım için |
| Sinopsis/senaryo onayı, durum rozeti | `StoryPanel.tsx:115-123`, `ScenarioTab.tsx:170-177` | YOK | – | P1 pilotsuz |
| Zincir bayatlığı (anlatım→sinopsis→senaryo) | `StoryPanel.tsx:189-191` | YOK | – | P2 |
| Sahne listesi yaz; ayrıntı yaz; tek sahneyi notla yeniden yaz | `ScenarioTab.tsx:61-99,152-165` | YOK | – | P1 pilotsuz |
| İçe aktar: mevcut plandan / plan listesinden | `ScenarioTab.tsx:53-82`, `PlanIceAktar.tsx` | YOK | – | P2 |
| Sahne alanları (başlık, perde, süre, olay, özet, slugline) | `lib/story.ts:5-12` | VAR `story.tsx:261-266` | – | – |
| Replik listesi, sahne ses notu | `SahneKarti.tsx:35-52,140-150` | YOK | PUT `story/senaryo` sahne nesnesini tüm alanlarıyla geri yazıyor mu doğrulanmadı | P1 (veri kaybı riski) |
| Kayıtlı mekân/saat/karakter/nesne çipleri | `SahneKarti.tsx:13-33` | YOK | – | P2 |
| Sahne sırala (↑/↓), sil | `ScenarioTab.tsx:45-51,118-120` | KISMİ: yalnız ekleme `story.tsx:247-252` | `no` yeniden numaralanmıyor | P1 |
| Sahne zenginleştirme | `SahneZenginlestir.tsx:44-90` | YOK | – | P2 |
| **Kontroller sekmesi:** sayaç kartları, "senaryoda var süreklilikte yok" + "Süreklilik'e ekle", "süreklilikte var sahnede yok", bağlı olmayan planlar, plan hazırlık tablosu, film kilitleri uyarısı | `LinksTab.tsx:59-105`, `PlanHazirlik.tsx` GET `story/baglanti`, `story/hazirlik` | YOK | Sekme ve 2 GET kuralı | P1 |
| Kapsama haritası; ses ve müzik taslağı | `CoverageMapCard.tsx`, `LinksTab.tsx:132-146` | YOK | – | P3 / P2 |
| Plan taslağı | `LinksTab.tsx:118-131` | VAR `storyboard.tsx:271,278` | "Plansız N sahne" sayacı yok | P3 |
| **Kayıtsız öneri terfisi** (seç, hepsini terfi et, tek tek `+ ad`) | `PromoteSuggestions.tsx:41-65`, `lib/promote.ts:24` POST `story/promote-suggestions` | YOK | Uç kapalı | P1 |
| Kayıtsız öneri "yok say" | `omurga.ts:133-148` | YOK | – | P2 |
| Sekanslar (perde gruplama) | `SekanslarPaneli.tsx:9-41` | VAR `story.tsx:271-276` | "Tek perde" notu, süre çipi | P3 |
| Zincir şeridi (11 halka) | `hikayeZinciri.tsx:15-27` | KISMİ (pilot paneli) | Halka durumu şeridi | P2 |
| Kimlik ve Look sekmeleri | `HikayeEkrani.tsx:654-662` | VAR `story.tsx:18-23` | SPA'da ek olarak varlık kitaplığı, 3B model, FLUX adayı | – |
| Brief'ten toplu kimlik önerisi; Kabul/Sil/Kullan, "Tümünü kabul et" | `ContinuitySuggest.tsx:76,232-257` | KISMİ `story.tsx:203-220` | Yalnız yeni kimlik id'leri birleşiyor, alan alan seçme yok | P2 |

### 19.3 Storyboard / Çekim planı

| Alan / davranış | Eski GUI | SPA | Eksik | Ö |
|---|---|---|---|---|
| Sürükle-sırala, ←/→, geri al | `StoryboardView.tsx:571-575,369` | VAR `storyboard.tsx:210` | – | – |
| Plan sırası değişti: animatik ve pafta bayat uyarısı + yeniden derle | `StoryboardView.tsx:295,359-372` | YOK | Aynı eksik Animatik'te de (`animatic.tsx`'te `stale` yok) | P2 |
| Filtre: HERO / ESSENTIAL / onay bekleyenler | `StoryboardView.tsx:387-409` | KISMİ `storyboard.tsx:219` (yalnız metin arama) | – | P3 |
| Plan kartı rozetleri (FLF2V son kare eksik, niyet, "3/3 Geçti/Bayat", 3B durumu) | `StoryboardView.tsx:477-509` | KISMİ `storyboard.tsx:25-29` | – | P3 |
| **Göz denetimi kapıları (Bakış Yönü/Anatomi/Fizik) işaretleme** | `StoryboardView.tsx:540-565` PATCH `shots/{id}/gate {gates}` | YOK (`keyframe.tsx:92` yalnız `keyframe` yazıyor) | Uç açık, UI yok | P1 |
| Aday kare seçimi | `StoryboardView.tsx:592-600` | VAR `keyframe.tsx:84-93` | – | – |
| 5 adımlı rehber (Niyet→Kare→Göz→Pafta→Onay) | `StoryboardSteps.tsx:37-48` | YOK (yalnız `GateSummary`) | – | P2 |
| Tüm niyetleri onayla (N) | `StoryboardSteps.tsx:64-68` | YOK | Proxy regex'i yakalamıyor | P2 |
| Niyet: cümleden kart, alan düzenleme, soruya yanıt, "Baştan yeniden yaz" | `NiyetPanel.tsx:95-184` | KISMİ `gates.tsx:92-110` | Alan düzenleme ve soru yanıtı yok | P2 |
| Kamera alanları | `ShotCameraControls.tsx:44-63` | VAR `storyboard.tsx:33-60` | – | – |
| Plan süresi aralık denetimi (0,5–120 sn) | `ShotEngineControls.tsx:118-147` | KISMİ `storyboard.tsx:40` (yalnız >0) | – | P3 |
| Motor seçimi | `ShotEngineControls.tsx:206-224` | VAR `engine-picker.tsx` | – | – |
| **Kod motoru:** şablon, kalite, fps, "Kodla üret", canlı önizleme | `ShotEngineControls.tsx:11-12,54-58,187-204,226+` | YOK (Kod seçilebiliyor ama şablon ve render yok) | – | P1 |
| Kod: mimari/sahne3d parametreleri; yazı bindirme | `ShotEngineControls.tsx:89-185` | YOK | – | P2 |
| **Plan başına süreklilik bağları (çipler)** | `ShotContinuityChips.tsx:40,167,225` | YOK | – | P1 |
| "Planlara bağla" (`plan_baglari`) | `ContinuitySuggest.tsx:158-163` PUT `shots/links` | YOK | – | P1 |
| Önceki plana geçiş seçici | `ShotGecisSecici.tsx:31-46` | YOK | – | P3 |
| Chain / hareket kuyruğu | `ChainToggle.tsx:21-40` | VAR `shot-chain.tsx:21-24` (SPA daha ayrıntılı) | – | – |
| Bitiş karesi | `EndFramePicker.tsx:22-34` | VAR `keyframe.tsx:36-51,84-93` | – | – |
| "Bu kare asıl an" | `MomentMarker.tsx:42-76` | YOK | – | P2 |
| **Bölgesel keyframe düzeltme** | `StoryboardView.tsx:237-262,626-745` | YOK (proxy kuralı artık var, §21; UI yok) | Ekran | P1 |
| Taslak video önizleme | `ShotViewer.tsx:219-330` | VAR `storyboard.tsx` | Animatikte plana atlama doğrulanmadı | P3 |
| Blender | `BlenderSceneButton`, `BlenderKeyframesButton`, `BlenderShootButton` | VAR `blender.tsx`, `storyboard.tsx:262` | – | – |

### 19.4 Kurgu zaman çizelgesi (`EditTimeline.tsx` ↔ `editing.tsx`)

| Davranış | Eski GUI | SPA | Eksik | Ö |
|---|---|---|---|---|
| **Geri al / ileri al (50 adım), Cmd/Ctrl+Z** | `EditTimeline.tsx:49-50,116-164,342-349` | YOK (her değişiklik doğrudan PUT `edit`) | – | P1 |
| Kısayollar: Boşluk oynat, S böl, Delete sil | `EditTimeline.tsx:328-374` | YOK (yalnız ←/→ ±1 kare, Esc `editing.tsx:193-199`) | – | P2 |
| **Klibi oynatma başlığında böl (min 4 kare)** | `EditTimeline.tsx:202-229` | YOK | – | P1 |
| **Klip sil (en az 1 kalır)** | `EditTimeline.tsx:231-253` | YOK | – | P1 |
| Kırpma (kare), sürükle sıralama | `EditTimeline.tsx:376-437,298-315` | VAR `editing.tsx:95-` | – | – |
| Geçişler (kesme/çözülme, 0,25–0,75 sn) | `EditTimeline.tsx:284-296` | VAR, daha geniş `editing.tsx:44-80` (kararma, 0,05–2 sn) | – | – |
| Üst üste biniş hesabı | `EditTimeline.tsx:186-195` | VAR `editing.tsx:23-33` | – | – |
| Zoom 100–300 % | `EditTimeline.tsx:659-676` | YOK | – | P3 |
| V2 katman (overlay planlar) | `EditTimeline.tsx:174,688,741` | YOK | – | P3 |
| Ses şeritleri A1–A4 (müzik/efekt/ortam/diğer), sessize al | `EditTimeline.tsx:41-45,501-520` | KISMİ `editing.tsx:173` (A1 klip sesi + A2 ses planı, salt okunur) | Rol ayrımı ve sessize alma | P2 |
| Ses bloğunu sürükle/kırp (0,05 sn ızgara), kazanç | `EditTimeline.tsx:439-499,1010-1070` | KISMİ: Ses ekranında VAR `sound.tsx:267-310` | Kurgu ekranından `ses` düzenlenmiyor | P2 |
| Ripple, J/L-cut, video snap | – | – | **Eski GUI'de de yok**, boşluk değil | – |

### 19.5 Önceki "doğrulanamadı" maddelerinin sonucu

| Madde | Sonuç | Ö |
|---|---|---|
| Finder'da göster | Eski GUI'de Master, Kurgu (`KurguView.tsx:296,344`), Dailies (`DailiesView.tsx:347`), Animatik (`ShotViewer.tsx:244`), altyazı, film kökü (`UstCubuk.tsx:60`), Pano/Projeler'de var. SPA'da yalnız Master/Teslim (`finishing.tsx:181-184`) ve altyazı (`master-tools.tsx:235`). **Kurgu, Dailies, Animatik, film kökü, proje listesi: YOK** | P3 |
| SoundTimeline / SfxList | SoundTimeline: SPA'da VAR (üst küme) `sound.tsx:267-310`. **SfxList YOK** (efekt/ortam kartı: not, prompt, rol, kazanç, olay, üretildi n/m, "senaryodan öneri") | P2 |
| Animatik 'çekim sırası' | Eski GUI'de bu ifade yok. En yakını plan sırası bayatlık uyarısı (§19.3), SPA'da YOK | P2 |
| Geçmiş / uyarı çekmecesi | Uyarılar KISMİ, **karar günlüğü ve `geri_sar` YOK** (§18) | P1 |
| Sosyal profiller / Sosyal Merkez | İkisi de YOK | P2 |

Hâlâ doğrulanamayanlar: `brief/suggest` ile `draft-from-script` yan etki farkı (ikincisi öneri kaynak işareti yazıyor, birincisi yazmıyor; sunucu kodu `routes/projects.py:148-169`); sahne nesnesinin replik/ses alanlarının SPA geri yazımında korunması; SPA'da lightbox karşılığı; animatikte plana atlama; `animatic.tsx` içi bayat denetimi (yalnız grep ile); V2 katmanın kaynağı.

## 20. Arka uç uç sözleşmeleri

Her uç gerçek router kodundan doğrulandı. Eski GUI'nin çağırıp arka uçta karşılığı olmayan uç **yok**. Kısaltmalar: **Kilit-409** = `guards.py:138` `busy_error()` (MLX/GPU koordinatörü meşgul; MLX tutan işte 15 sn bekler). **428** = `confirm_token` eksik, süresi geçmiş (5 dk) ya da argv uyuşmuyor (`guards.py:321-346`). `P` = `projects/{slug}/`. Sunucu gövde sınırı yalnız `dailies/upload-take` ve `split-take` uçlarında var (250 MB); diğer JSON uçlarında yok.

### 20.1 Hikâye, Brief, Kimlik, Look

| Yöntem + yol | Arka uç | Gövde (zorunlu *) | İş / senkron | Dry-run + token | Kilit-409 |
|---|---|---|---|---|---|
| POST `P brief/draft` | projects.py:135 | `{cumle*, kaydet=True}` | senkron, MLX lease | yok | evet; `kaydet=True` `anlatim.md` yazar |
| POST `P brief/draft-from-script` | projects.py:163 | gövdesiz | senkron, MLX lease | yok | evet |
| POST `P story/sinopsis` | story.py:167 | `{yeniden, async_job}` | `async_job` ise **iş**, değilse senkron 300 sn | yok | evet; var ve `yeniden` yoksa 409 |
| POST `P story/sinopsis/approve`, `story/senaryo/approve` | story.py:199, 304 | `{not_=""}` | senkron | yok | lease yok; exit 5 → 409 |
| POST `P story/sahneler` | story.py:243 | `{yeniden, async_job}` | iş veya senkron | yok | evet; süreklilik boşsa ek MLX adımı |
| POST `P story/senaryo` | story.py:262 | `{gecis:1\|2, sahne, not_, yeniden, async_job}` | iş veya senkron 1200 sn | yok | evet |
| POST `P story/anlatim-tur` | story.py:147 | `{tur*: fikir\|sinopsis\|plan_listesi\|tam_senaryo}` | senkron | yok | lease yok |
| POST `P story/ice-aktar`, `plan-ice-aktar`, `ses-taslagi` | story.py:385, 157, 416 | `{yaz, yeniden, cue_uygula}` | senkron | `yaz:false` önizleme, token yok | yok |
| POST `P story/sahne-zenginlestir` | story.py:316 | `{yaz=False}` | senkron, MLX lease | `yaz:false` önizleme | evet |
| GET/POST `P story/coverage-map` | story.py:440/447 | POST gövdesiz (`--yaz`) | senkron | yok | yok |
| GET `P story/hazirlik`, `story/baglanti` | story.py:338/346 | – | senkron, salt okuma | – | yok |
| POST `P story/promote-suggestions` | story.py:424 | `{adlar?, ids?, tumu}` | senkron, `continuity.json` yazar (yedek) | yok | yok |
| GET `P kayitsiz-oneriler`, POST `…/yok-say` | adimlar.py:89/97 | `{ad*, tur?}` | senkron | yok | 409 yalnız bozuk JSON / komut reddi |
| POST `P look-dna/suggest` | look_dna.py:83 | gövdesiz | senkron, **MLX'i lease almadan** çağırır | yok | **kilit yok**; 409 = DNA kilitli |
| POST `P look-dna/lock`, `unlock` | look_dna.py:93, 103 | lock `{not_}`; unlock `{neden*}` | senkron | yok | yok |
| POST `P cast/translate` | cast.py:281 | `{text* ≤2000, mode*, kind}` | senkron, MLX lease | yok | evet |
| GET `P cast/objects/{id}/realism` | cast_realism.py:108 | – | senkron | – | yok |
| POST `…/enrich`, `…/sources/search`, `…/sources/select` | cast_realism.py:170, 143, 157 | `sources/search {sorgu?}` (dışarı ağ, Wikimedia), `select {dosya*}` | senkron, MLX lease | yok | evet; ağ yoksa 503 |
| PUT `…/critical`, `description`, `structure`, `reference-path`, `skeleton` | cast_realism.py:113-244 | `{kritik}`, `{en*}` (3-N kelime İngilizce), `{ogeler*}`, `{yol*}`, `{param*}` | senkron | – | yok |

`brief/suggest` (SPA) ile `draft-from-script` aynı çekirdeği kullanıyor ama **eşdeğer değil**: `suggest` hiçbir şey yazmıyor, `draft-from-script` öneri kaynak işaretini yazıyor (projects.py:148-169).

### 20.2 Storyboard, niyet, onay

| Yöntem + yol | Arka uç | Gövde | İş / senkron | Dry-run + token | Kilit-409 |
|---|---|---|---|---|---|
| POST `P keyframes/regional-edit` | storyboard.py:410 | `{shot_id*, source_rel_path*, box*{x,y,w,h}, instruction_en*, mode, feather_px, dry_run, confirm_token}` | **iş** (GPU) | `dry_run:true` token verir; gerçek çağrıda zorunlu (428) | evet; eski PNG `_eski_vN` olarak yedeklenir |
| POST `P shots/{id}/intent/correct` | intent.py:167 | `{soz? \| alan+deger}` | senkron; `soz` yolu MLX lease | yok | yalnız `soz` yolunda |
| POST `P shots/{id}/intent/moment` | intent.py:188 | `{take*, kare*}` | senkron | yok | yok |
| POST `P approvals/niyet/all` | intent.py:211 | `{note}` | senkron döngü | yok | 409 = onay reddi |
| POST `P approvals/tema` | approvals.py:99 | `{tema="A", note}` | senkron | yok | 409 = kapı reddi |
| PUT `P shots/links` | projects.py:298 | `{links*:[{shot, location?, time?, characters?}]}` | senkron | yok | yok; kayıtsız kimlik 422 |

### 20.3 Çekim, kod, kuyruk, sistem

| Yöntem + yol | Arka uç | Gövde | İş / senkron | Dry-run + token | Kilit-409 |
|---|---|---|---|---|---|
| POST `P shoot/start` (tam) | shoot.py:283 | `{katman, adim, sadece, oncelik, seed, secilenler, zorla, onizleme, confirm_token, auto_manage_mlx, bellek_devri}` | **iş**, `pre_start` MLX boşaltır, RAM 412 | **token zorunlu** (önce `shoot/dry-run`) | evet; ek 403 (H3 lisans/onay kapıları) |
| POST `P shoot/stop` | shoot.py:363 | gövdesiz | senkron; `04_cekim/DUR` dosyası (iş öldürmez, temiz durdurma) | yok | yok |
| POST `P shoot/cloud` | shoot.py:743 | `{provider*: google_ai\|minimax_h3\|fal_ai\|higgsfield, shot_id?}` | **iş**, GPU değil, **ücretli bulut** | **yok** | **yok** |
| POST `P kod/render` | shoot.py:675 | `{plan?, sablon?, size?, seviye?, fps?, codec?, dry_run, yazi}` (boş gövde geçerli) | `dry_run:true` senkron; aksi **iş** (GPU yalnız `sahne3d`/`mimari`) | `dry_run` var, **token yok** | yalnız GPU şablonlarında |
| GET `P shots/{id}/kod-onizleme` | shoot.py:643 | sorgu `fps` | senkron, **`text/html`** (script içerir, SPA'da `sandbox` iframe şart) | – | yok |
| POST `queue/clean` | queue.py:187 | gövdesiz | senkron | yok | yok |
| POST `system/mlx/unload` | system.py:364 | sorgu `force` | senkron | yok | evet; `force=true` kilidi atlar (proxy'de reddedilmeli) |
| POST `system/mlx/launch` | system.py:391 | gövdesiz | senkron, `open -a MLX-Serve` | yok | yok |
| POST `system/mcp/install` | system.py:788 | gövdesiz | senkron; Antigravity, Claude Desktop, Claude Code, Codex yapılandırmalarını **değiştirir** | yok | yok |
| PUT/DELETE `system/cloud-apis/{p}`, POST `…/test` | system.py:416/431/442 | `{api_key* ≥8}` | senkron; anahtar kasası yazar; test **dışarı ağ** | yok | yok |
| PUT `settings/models` | models.py:25 | `{secimler*}` | senkron | – | yok |
| PUT `system/quality-policy` | system.py:501 | `{prova_katman, prova_adim, final_katman, final_adim}` (taslak\|orta\|kilit; 4/6/8) | senkron | – | yok |
| GET `system/telemetry/stream` | system.py:580 | – | **SSE** | – | – |

### 20.4 Dailies, kurgu, ses, master, diğer

| Yöntem + yol | Arka uç | Gövde | İş / senkron | Dry-run + token | Kilit-409 / sınır |
|---|---|---|---|---|---|
| POST `P dailies/recommend`, `purge-rejected` | shoot.py:416, 402 | `{force}` / gövdesiz | senkron; purge RED take'leri Çöp'e taşır | yok | yok |
| POST `P dailies/upload-take` | shoot.py:557 | sorgu `shot_id*`, `source`; ham video | senkron | yok | **250 MB** üst (413), 128 B alt (422) |
| POST `P dailies/split-take` | take_split.py:98 | sorgu `source`; ham video | senkron, ffmpeg 900 sn | yok | 250 MB, 128 B |
| GET `P dailies/split-batches`; POST `…/{n}/assign`; DELETE `…/{n}` | take_split.py:92/167/185 | `{atamalar*:[{dosya*, shot_id*}]}` (1-200) | senkron; assign hep ya da hiç, take olarak `YEDEK` | yok | aynı take varsa 409 (kilit değil) |
| POST `P kurtarma/plan` | kurtarma.py:40 | `{shot_id*, hata_sinifi, deneme_no}` | senkron, salt hesap | yok | yok |
| POST `P edit/kinetic` | master.py:236 | `{mode, stil, oran?, muzik_rel_path?, sure}` | **iş** (GPU yok) | yok | yok |
| POST `P pickup`; PUT `pickup/{id}` | pickup.py:57/70 | `{kaynak_shot*, coverage_turu*, gerekce*, oncelik, hedef_sure_s}`; `{durum*}` | senkron | yok | yok |
| POST `P music/auto-plan` | music.py:70 | gövdesiz | senkron | yok | yok |
| PUT `P music/cues/{id}` | music.py:78 | `{prompt?, bpm?, keyscale?, giris?, cikis?, palet?, gorev?}` | senkron | – | yok |
| POST `…/cues/{id}/generate` | music.py:134 | `{mod, aday, seed, yapi, dry_run=True, confirm_token}` | **iş** (ACE-Step, GPU) | `dry_run` varsayılan true; gerçek çağrıda token (428) | evet; tema kapısı kapalıysa ve `cover` için dosya yoksa ek 409 |
| POST `…/cues/{id}/repaint` | music.py:179 | `{dosya*, bas*, son*, prompt}` | **iş** (GPU) | **yok** | evet |
| POST `…/cues/{id}/qc` | music.py:213 | gövdesiz | senkron 90 sn CPU | yok | yok |
| PATCH `P audio/mix-plan/bus/{bus}` | audio.py:170 | `{gain_db -60..12, mute, solo}`; bus: dialogue\|music\|effects\|ambience\|foley | senkron | – | `mix.json` bozuksa 409 |
| GET `P audio/waveform` | audio.py:178 | sorgu `rel_path*`, `points` | senkron | – | – |
| POST `P master/colab-reveal` | master.py:439 | gövdesiz | senkron, Finder | yok | yok |
| POST `P sosyal/taslak`; GET `sosyal/hazirlik`; kök GET `sosyal/durum\|hesaplar\|profiller` | sosyal.py:61/52/39/44; story.py:138 | `{hesap_id*, kind*, govde*, planli_zaman?, dry_run=True, onay=False}` | senkron; dış Sosyal Merkez'de **taslak** açar, yayınlamaz | `dry_run` varsayılan true; gerçek çağrıda `onay:true` (token yok) | 503/504/502/403/422 |
| GET `P disk`; POST `P cleanup` | projects.py:338/349 | `{mode*: ara_dosyalar\|tum_proje, confirm_slug, permanent}` | senkron 60 sn | `tum_proje` için `confirm_slug == slug` (422) | evet, o filmde çalışan iş varsa 409 (`_slug_busy`) |
| POST `P durum/refresh` | projects.py:103 | gövdesiz | senkron 20 sn | yok | yok |
| GET `P oto`; POST `P oto/start`, `oto/step`, `oto/stop` | oto.py:75/98/156/191 | start `{durak, dry_run, katman, adim, boyut, blender_onay}`; step `{onayla, not_, otomatik_onay}` | start `dry_run` ise senkron plan, aksi **iş** | `dry_run` var, **token yok** | evet; RAM 412 |
| (eski Akış) `adimlar`, `kararlar/{k}`, `kip`, `akis-sayfa`, `akis-kilit`(+`/temizle`), `akis/onay`(+`/{adim}`), `muzik-modu` | adimlar.py:43/50/61, akis_sayfa.py:26/33/45, akis.py:23/35/51, uretim_durum.py:32 | – | – | – | Arka uçta var, proxy'de yok (pilot modeli yerine geçiyorsa gerekmez) |

`audio/mix-layer` arka uçta yok: `route.ts:90` içinde SPA proxy'sinin sentezlediği uç (`GET audio` okuyup `PUT audio/mix-plan` yazar, proje başına `mixWrites` kilidi tutar). `pilot`, `pilot/olay`, `audio/dialogue`, `audio/dialogue/lock` arka uçta var (pilot.py:92/99, audio.py:115/125).

### 20.5 Taşıma için riskli uçlar

- **GPU/bellek harcayan, iş başlatan:** tam `shoot/start`, `keyframes/regional-edit`, `music/.../generate` ve `repaint`, `oto/start` ve `oto/step`, `story/sinopsis|sahneler|senaryo` (`async_job:true`), `kod/render` (yalnız `sahne3d`/`mimari`). MLX lease alan senkron uçlar: `sahne-zenginlestir`, `brief/draft`, `brief/draft-from-script`, `cast/translate`, `enrich`, `sources/*`, `intent/correct` (`soz`).
- **Koruması zayıf:** `music/.../repaint` (dry-run ve token yok, GPU), `kod/render` (boş gövde `{}` doğrudan iş başlatır, `dry_run` varsayılanı false, token yok), `shoot/cloud` (ücretli bulut işi, kilit ve token yok), `oto/start` (dry-run var, token yok), `look-dna/suggest` (MLX'i lease almadan çağırır).
- **Geri dönüşsüz / dış sistemi değiştiren:** `cleanup` (`tum_proje` ya da `permanent:true`), `system/cloud-apis/{p}` PUT/DELETE, `system/mcp/install`, `system/mlx/unload?force=true`, `system/mlx/launch`, `shoot/start` + `auto_manage_mlx` (osascript ile MLX-Serve'i kapatır), `sosyal/taslak` gerçek mod, `dailies/purge-rejected` ve `split-batches` DELETE (Çöp'e taşır, kurtarılabilir), `story/promote-suggestions` ve `yaz:true` uçları (continuity ve senaryo yazar, yedek alır).
- **Proxy tarafı:** `route.ts:98` gövdeyi `await request.arrayBuffer()` ile tamamen belleğe alıyor. 250 MB `upload-take` ve `split-take` için `maxBodyBytes`'a dal eklemek yetmez; akış (`duplex:'half'`) ya da ayrı yol gerekir. `request.nextUrl.search` yalnız Poly Haven ve GLB'de doğrulanıyor; eklenecek uçlara sorgu doğrulayıcı şart: `system/mlx/unload` (`force` reddedilmeli), `dailies/upload-take` ve `split-take` (`shot_id`, `source`), `audio/waveform` (`rel_path`, `points`), `kod-onizleme` (`fps`). API anahtarı taşıyan `PUT system/cloud-apis/{p}` gövdesinin proxy günlüğüne düşmediği ayrıca doğrulanmalı.

## 21. Önceki bölümlere düzeltmeler

1. **Proxy izin listesi güncellendi (oturum sırasında başka oturum değiştirdi).** İlk okumada olmayıp şimdi `proxy-policy.ts` `RULES` içinde olanlar: `POST shoot/start` (yalnız `validPreviewShoot`: panelden yalnız tek plan taslak önizleme), `POST keyframes/regional-edit`, `GET kamera/katalog`. §15'teki `keyframes/regional-edit` ve `shoot/start` satırları artık **proxy eksiği değil, UI eksiği**. Tam (token'lı) çekim başlatma için ayrı bir doğrulayıcı gerekir.
2. **§6 ("H3 çekimini onaylı başlat YOK")** doğru kalır: SPA'da tam çekim düğmesi yok, `shoot/start` yalnız taslak önizleme için açık.
3. **§15'e eklenecek, eski GUI'nin kullandığı ama listede geçmeyen uçlar** (hepsi arka uçta var, proxy'de yok): `adimlar`, `kararlar/{karar}`, `kip`, `akis-sayfa`, `akis-kilit`, `akis-kilit/temizle`, `akis/onay`, `akis/onay/{adim}`, `muzik-modu`, `kayitsiz-oneriler`, `kayitsiz-oneriler/yok-say`, `story/promote-suggestions`, `PUT music/cues/{id}`, `GET/POST sosyal/*` kök yolları, `GET system/telemetry/stream`.
4. **§3 ve §19.2 farkı:** Kimlik/Look'ta "Look DNA kilit/aç" hâlâ P1; ayrıca `look-dna/suggest` MLX lease almıyor (§20.5).
5. **§8 / §19.4:** Kurgu zaman çizelgesinde ripple, J/L-cut ve video snap eski GUI'de de yok. Bunlar boşluk sayılmamalı.
6. **`brief/suggest` ↔ `draft-from-script`** eşdeğer değil (§20.1).

## 22. Birleşik P1 listesi (pilotsuz ve pilotlu kullanım ayrımıyla)

**Pilotlu akışta da işlev kaybı olanlar (kesin P1):**
- Pilot `geri_sar` ("Bu aşamadan yeniden ilerle") ve karar günlüğü (§18).
- Kaydedilmemiş çalışma koruması ve bölüm hata sınırı (§18).
- Look DNA kilidini açma; `look-dna/lock`/`unlock` (§3).
- Plan karesi bölgesel düzeltme: arayüz (§19.3).
- Göz denetimi kapıları işaretleme: `PATCH shots/{id}/gate {gates}` arayüzü.
- Kod motoru: şablon, render, canlı önizleme (`kod/render`, `kod-onizleme`).
- Plan başına süreklilik bağları ve `shots/links`.
- Kurgu: klip bölme, klip silme, geri al/ileri al.
- Dailies: RED oyu ve RED-kapılı gerekçe, harici take yükleme (gövde sınırı dahil).
- Ses: cue auto-plan ve cue üretimi.
- Tam çekim başlatma/durdurma (`shoot/start` token'lı, `shoot/stop`).
- Kurulum: MLX başlat/boşalt. Projeler: proje temizleme.
- Brief: anlatımdan alanları doldur (`brief/draft`).
- Hikâye: "Kontroller" (bağlantı denetimi) sekmesi, kayıtsız öneri terfisi, sahne sil/sırala, replik ve ses notu alanları (geri yazım riski).

**Yalnız pilotsuz/elle kullanım için P1 (pilot yürürken gerekmiyor):** sinopsis üret ve onayla, sahne listesi üret, ayrıntı yaz, senaryo onayı (§17).

Not: arka uç sözleşmeleri §20'de; taşıma sırası önerisi §16'dır, ancak §22 ile birlikte okunmalıdır.
