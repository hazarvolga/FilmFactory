# Eski GUI ile SPA eksik denetimi (2026-12-05, salt okunur)

Kapsam: `docs/superpowers/eski-gui-spa-envanter.md` (2026-12-04 sabahı) içindeki YOK ve KISMİ satırlar, `2026-12-03-hub-ekranlar-animatik-skor-master-teslim-plan.md` sapma notu ve ekleri, `specs/2026-12-03-hub-kalitesi-karar-odasi-design.md` §5.6 ve §10, `HUB/*.png` görselleri ve Paket 1-4, Faz A-E planlarının "Kapsam dışı" bölümleri. Bugünkü durum `codex-gui-spa` main (`1c57cd1`) ve FilmFactory main (`cc89858`) üzerinde `git grep` ve dosya okumayla doğrulandı. Tarayıcıda çalıştırma yapılmadı, hiçbir kaynak dosya değişmedi.

Yollar: SPA `codex-gui-spa/`, eski GUI `gui/frontend/src/`, arka uç `gui/backend/routes/`. Eski GUI satır numaraları çoğunlukla envanterden alındı; yeni eklenen satırlarda yeniden okundu.

Durum dili: **Kapandı** (SPA'da çalışan karşılık var; hangi paketle kapandığı yazılı), **Kısmi**, **Yok**. Arka uç sütunu: **Hazır** (rota var, yalnız proxy kuralı ve arayüz eksik), **Gerekmez** (salt arayüz işi), **YOK** (GUI rotası yok; varsa skill komutu not edildi), **Doğrulanamadı**.

Öncelik: envanterdeki P1/P2/P3. "(öneri)" yazanlar benim önerimdir.

## 1. Özet

| Ekran | Kapandı | Kısmi | Yok | Açık kalemlerde arka uç hazır ya da gerekmez | Arka uç YOK | Doğrulanamadı |
|---|---|---|---|---|---|---|
| Başlangıç | 0 | 10 | 10 | 18 | 0 | 2 |
| Hikâye (Kimlik, Look dahil) | 5 | 4 | 15 | 17 | 0 | 2 |
| Storyboard | 4 | 4 | 9 | 12 | 0 | 1 |
| Animatik | 0 | 0 | 2 | 2 | 0 | 0 |
| Çekim | 8 | 4 | 4 | 8 | 0 | 0 |
| Dailies | 2 | 2 | 5 | 7 | 0 | 0 |
| Kurgu | 5 | 4 | 7 | 10 | 0 | 1 |
| Skor ve ses | 5 | 6 | 12 | 12 | 5 | 1 |
| Renk | eksik yok | 0 | 0 | 0 | 0 | 0 |
| Master | 2 | 0 | 1 | 1 | 0 | 0 |
| Teslim | 2 | 1 | 4 | 3 | 2 | 0 |
| Pano ve Proje Özeti | 1 | 3 | 2 | 5 | 0 | 0 |
| Projeler | 2 | 0 | 2 | 2 | 0 | 0 |
| Kurulum | 2 | 4 | 1 | 5 | 0 | 0 |
| Kabuk (ortak katman) | 2 | 11 | 5 | 16 | 0 | 0 |
| **Toplam** | **40** | **53** | **79** | **118** | **7** | **7** |

Ana bulgular:

- **Açık 132 kalemin 118'i yalnız arayüz işi.** Arka ucu gerçekten olmayanlar yedi kalem: canlı VU, ducking, dudak senkronu, SFX üretimi, dinleme profili ve ana çıkış kanalı (Ses), Künye ve "Teslim paketini hazırla" (Teslim).
- **Envanterin P1 listesinin çoğu kapandı:** Look DNA kilidi, pilot geri sar ve karar günlüğü (Paket 2), kod render, tam H3 başlat ve durdur (Paket 2), RED oyu ve harici take yükleme (Paket 3), klip böl, sil, geri al (Paket 3), cue planı ve cue üretimi (Paket 3), Kontroller sekmesi, öneri terfisi, sahne sil ve sırala (Paket 4), MLX aç ve boşalt, proje temizliği (Paket 4), bölgesel düzeltme ve göz kapıları (`078fe48`), kod canlı önizleme ve 3B/mimari formları (serbest motion `bb56f5c`, `fca925b`).
- **Hâlâ açık P1'ler:** plan başına süreklilik çipleri ve `shots/links`, Başlangıç'ta `brief/draft`, bölüm hata sınırı, kaydedilmemiş çalışma koruması. Bunlara (öneri) Ses'te tema onayı, kanal fader, M/S ve kanal dalga formu eklenmeli.
- **Ses masası SPA'da eski GUI'nin gerisinde.** Eski GUI `SkorSesHub` 2026-12-03 ekiyle kanal fader, M/S ve dalga formunu gerçek arka uca bağladı (`karar/ekranlar/SkorSesHub.tsx:172`, `SkorSesKanal.tsx:23,109,140-143`). SPA'da yalnız katman başına dB alanı var (`components/sound.tsx:63`); `PATCH audio/mix-plan/bus/{bus}` proxy'de yok.
- **Tema onayı elle akışta müzik üretimini kilitleyebilir.** `music/cues/{id}/generate`, onayların zorunlu olduğu filmlerde tema kapısı kapalıysa 409 döndürür (`routes/music.py:128-133`). SPA'da `approvals/tema` çağrısı yok; pilot bu onayı `--kaynak otomatik` ile veriyor (`scripts/oto.py:1894,2065`). Pilotsuz kullanıcı Müzik üret düğmesini kullanamayabilir. Gerçek bir filmde denenmedi.
- **Kurgu'nun Gelişmiş araçları taşınmadı:** Hareket Analizi, An Havuzu, Kinetik Fragman (`edit/kinetic`), kinetik ritim stili seçici, kaba kurgu seçenekleri, pickup. Arka ucun hepsi hazır.

## 2. Ekran ekran tablolar

### 2.1 Başlangıç

| Özellik | Eski GUI | SPA bugün | Arka uç | Ö |
|---|---|---|---|---|
| Anlatımdan ya da tek cümleden brief taslağı | `BriefForm.tsx:231-254` POST `brief/draft` | Yok | Hazır `projects.py:136` | P1 |
| Senaryodan ton/kurgu önerisi (`draft-from-script` ile `suggest` eşdeğer değil) | `BriefForm.tsx:285` | Kısmi `production.tsx:86-99` POST `brief/suggest`, öneri kaynağı yazılmıyor | Hazır `projects.py:164,170`, `brief_draft.py:206` | P3 |
| Öneri çakışması: Koru / Değiştir | `BriefOneriPenceresi.tsx` | Kısmi: boş alana yazıyor, dolu alanda yalnız "Öneri ·" satırı, değiştir düğmesi yok `production.tsx:99,134` | Gerekmez | P2 |
| Anlatım türü seçici ve rozeti | `TurSecici.tsx:32`, `AnlatimTurRozet.tsx`, `HikayeEkrani.tsx:198` | Yok | Hazır `story.py:147` | P2 |
| Sosyal yayın hedefi listesi | `TurSecici.tsx:54-65` | Kısmi: serbest metin `production.tsx:21,116` | Hazır `story.py:138` (`/sosyal/profiller`) | P2 |
| Sosyal ölçü kartı (en-boy, süre, güvenli alan) | `SosyalOlculer.tsx:16-30` | Yok | Hazır `story.py:138` | P2 |
| Kayıt sonrası "Otomatik ayarlandı" (`sosyal_uygulama`) | `BriefView.tsx:172-175` | Yok | Hazır `editors/brief.py:97` | P2 |
| Tempo ipucu (plan başına 2-8 sn) | `TempoIpucu.tsx:11-18` | Yok | Gerekmez | P2 |
| Dramaturji paketi satırı | `briefTemel.ts:63-71` | Yok | Doğrulanamadı (skill `_dramaturji_yuvasi.py` var, GUI rotası bulunamadı) | P3 |
| Süre/Platform/GPU hızlı çipleri | `brief.ts:28-31` | Yok | Gerekmez | P3 |
| Zorunlu alan işareti, `aria-invalid` | `BriefForm.tsx:325-327` | Yok | Gerekmez | P2 |
| Eksik adım listesi, ilk eksik alana git | `BriefView.tsx:307-350` | Kısmi: yalnız `brief_gate_error` metni | Gerekmez | P2 |
| **Kurgucu tarzı seçici (15 kurgucu + Düz + özel)** | `BriefForm.tsx:85-101,330-379` | Kısmi: düz metin alanı `production.tsx:23` | Gerekmez (brief alanı) | P2 |
| "Bağlı değil" dürüstlük notları | `BriefForm.tsx:65-73` | Yok | Gerekmez | P3 |
| Bayat öneri uyarısı (`oneri_kaynak`) | `BriefForm.tsx:168-175` | Yok | Hazır `brief_draft.py:206` | P3 |
| Anlatım kutusu Başlangıç'ta, otomatik kayıt | `BriefForm.tsx:177-224` | Kısmi: yalnız Hikâye sekmesinde, elle kayıt `story.tsx:227-231` | Gerekmez | P2 |
| Gösterim bölgesi ayırma ve büyük harf | `BriefView.tsx:142-148` | Kısmi: yalnız virgül, büyük harf yok `production.tsx:81` | Gerekmez | P2 |
| H3 lisans kabulünün ayrı kaydı | `BriefView.tsx:197-216` | Kısmi: "Brief'i kaydet" ile yazılıyor; `h3_gerekli` notu artık var `production.tsx:131-134` | Gerekmez | P2 |
| En-boyu platformdan senkronlama | `BriefView.tsx:176-184` | Kısmi: ayrı `AspectPicker` `production.tsx:145` | Gerekmez | P2 |
| Temel bilgiler değişti, Hikâye'de bayat uyarısı | `HikayeUst.tsx:20-26` | Yok | Doğrulanamadı | P2 |

### 2.2 Hikâye (Kimlikler ve Look dahil)

| Özellik | Eski GUI | SPA bugün | Arka uç | Ö |
|---|---|---|---|---|
| Sinopsis üret / yeniden üret | `StoryPanel.tsx:89` | Yok (yalnız PUT `story.tsx:230`) | Hazır `story.py:167` | P2 (pilotsuz kullanım, envanter §17) |
| Sinopsis onayı (elle) | `StoryPanel.tsx:118` | Yok; pilot karar kartıyla verilebiliyor `pilot-decision.tsx` | Hazır `story.py:199` | P2 |
| Sahne listesi üret | `ScenarioTab.tsx:71` | Yok | Hazır `story.py:243` | P2 |
| Sahne ayrıntısı yaz, tek sahneyi notla yeniden yaz | `ScenarioTab.tsx:95,157` | Yok | Hazır `story.py:262` | P2 |
| Senaryo onayı | `ScenarioTab.tsx:174` | Yok | Hazır `story.py:304` | P2 |
| Zincir bayatlığı rozeti (anlatım, sinopsis, senaryo) | `StoryPanel.tsx:189-191` | Yok | Doğrulanamadı (`GET story/durumlar` `story.py:371` var, kapsamı okunmadı) | P2 |
| Sahneleri metinden içe aktar | `ScenarioTab.tsx:56,80` | Yok | Hazır `story.py:385` | P2 |
| Plan içe aktar | `PlanIceAktar.tsx:23` | Yok | Hazır `story.py:157` | P2 |
| Sahne zenginleştirme | `SahneZenginlestir.tsx:44` | Yok | Hazır `story.py:316` | P2 |
| Plan hazırlık özeti | `PlanHazirlik.tsx:10` | **Kapandı (Paket 4 G2)** `story-checks.tsx:53` | Hazır | - |
| Kontroller sekmesi, bağlantı denetimi | `LinksTab.tsx:34-105` | **Kapandı (Paket 4 G2)** `story-checks.tsx:52`, `story.tsx:343` | Hazır | - |
| Ses ve müzik taslağı | `LinksTab.tsx:139,141` | Yok | Hazır `story.py:416` | P2 |
| Kapsama haritası | `CoverageMapCard.tsx:17,26` | Yok | Hazır `story.py:440,447` | P3 |
| Replik listesi ve sahne ses notu düzenleyicisi | `SahneKarti.tsx:35-52,140-150` | Kısmi: alanlar korunuyor (`story.tsx:236` yayma, Paket 4 G1 testi) ama düzenleyici yok | Hazır (PUT `story/senaryo`) | P2 (veri kaybı riski kapandı) |
| Sahnede kayıtlı mekân/saat/karakter/nesne çipleri | `SahneKarti.tsx:13-33` | Yok | Gerekmez | P2 |
| Sahne sırala ve sil | `ScenarioTab.tsx:45-51,118-120` | **Kapandı (Paket 4 G4)** `scene-order.tsx:43-46` | - | - |
| Kayıtsız öneri terfisi ve yok sayma | `PromoteSuggestions.tsx:41-65` | **Kapandı (Paket 4 G3)** `promote-suggestions.tsx:44-46` | Hazır | - |
| Zincir şeridi (11 halka) | `hikayeZinciri.tsx:15-27` | Kısmi: pilot paneli | Doğrulanamadı | P2 |
| Brief'ten toplu kimlik önerisinde alan alan seçme | `ContinuitySuggest.tsx:232-257` | Kısmi `story.tsx:191-220` | Gerekmez | P2 |
| Yasaklar TR→EN çeviri | `ContinuityForm.tsx:96`, `cast/RuleCards.tsx:45` | Yok | Hazır `cast.py:290` | P2 |
| Gerçekçilik paneli (kritik nesne, kaynak ara/seç, iskelet) | `cast/RealismPanel.tsx:34-186` | Yok | Hazır `cast_realism.py:108-244` | P2 |
| Look DNA AI önerisi | `LookEkrani.tsx:210` | Yok | Hazır `look_dna.py:84` (Paket 1 G6 MLX kilidi eklendi) | P2 |
| Look DNA kilitle / gerekçeyle aç | `LookEkrani.tsx:270,284` | **Kapandı (Paket 2 G2)** `look-lock.tsx:30`, `story.tsx:375` | Hazır | - |
| Sekanslar: "tek perde" notu, süre çipi | `SekanslarPaneli.tsx:9-41` | Kısmi `story.tsx:253` | Gerekmez | P3 |

### 2.3 Storyboard

| Özellik | Eski GUI | SPA bugün | Arka uç | Ö |
|---|---|---|---|---|
| Plan karesi bölgesel düzeltme | `StoryboardView.tsx:237-262,626-745` | **Kapandı (`078fe48`, Faz D ile `islem=bolge`)** `region-edit.tsx:97-100`, `shot-triptych.tsx:99,107` | Hazır | - |
| **Göz denetimi kapıları işaretleme `PATCH shots/{id}/gate`** | `StoryboardView.tsx:540-565` | **Kapandı (`078fe48`)** `shot-gates.tsx:22`, `storyboard.tsx:272` | Hazır `storyboard.py:170` | - |
| Plan kartı rozetleri (son kare, niyet, 3/3, bayat) | `StoryboardView.tsx:477-509` | **Kapandı (`078fe48`)** `plan-badges.tsx:25-33` | - | - |
| Kod şablonu (plan düzeyi) | `KodSablonSecici.tsx` | **Kapandı (Paket 2 G3, serbest motion)** `kod-render.tsx:68`, `kod-uret.tsx:123` | Hazır | - |
| Plan niyeti yazma Storyboard'da | `NiyetPanel.tsx:60` | Kısmi: Çekim'de `gates.tsx:88`; Storyboard'da yalnız `plan_turu` etiketi `storyboard.tsx:287` | Hazır `intent.py:151` | P2 |
| Niyet düzelt (cümle ya da alan), soruya yanıt | `NiyetPanel.tsx:66,72,95-184` | Yok | Hazır `intent.py:167` | P2 |
| Tüm niyetleri toplu onayla | `StoryboardSteps.tsx:64-68` | Yok, proxy kuralı yok | Hazır `intent.py:211` | P2 |
| "Bu kare asıl an" | `MomentMarker.tsx:42` | Yok | Hazır `intent.py:188` | P2 |
| Önceki plana geçiş seçici | `ShotGecisSecici.tsx:31-46` | Yok (geçiş yalnız Kurgu'da `editing.tsx:48`) | Hazır (PATCH `meta` `storyboard.py:182`, proxy açık) | P3 |
| **Plan–mekân/saat bağlama `shots/links`** | `ContinuitySuggest.tsx:158-163` | Yok | Hazır `projects.py:299` | P1 |
| **Plan başına süreklilik (kimlik) çipleri** | `ShotContinuityChips.tsx:40,167,225` | Yok | Hazır (PATCH `meta`) | P1 |
| Plan sırası değişince animatik ve pafta bayat uyarısı | `StoryboardView.tsx:295,359-372` | Yok (Animatik'te de yok) | Doğrulanamadı | P2 |
| Filtre: HERO / ESSENTIAL / onay bekleyen | `StoryboardView.tsx:387-409` | Kısmi: metin arama `storyboard.tsx:239` | Gerekmez | P3 |
| 5 adımlı rehber (Niyet, Kare, Göz, Pafta, Onay) | `StoryboardSteps.tsx:37-48` | Yok (yalnız `GateSummary`) | Gerekmez | P2 |
| Plan süresi aralık denetimi (0,5-120 sn) | `ShotEngineControls.tsx:118-147` | Kısmi | Gerekmez | P3 |
| **Izgara görünümü (sekansı bir bakışta)** | `StoryboardView.tsx:458-603`; `HUB/Storyboard.png` 2x2 ızgara | Kısmi: "Kareler" görünümü yalnız seçili planın üçlü karesi (`ShotTriptych`) ve alt şerit `storyboard.tsx:249-266` | Gerekmez | P2 (öneri P1, yönetmen istiyor) |
| Lightbox / büyütme ve aday karşılaştırma | `Lightbox.tsx:21-94` | Yok, görseller yeni sekmede açılıyor `storyboard.tsx:253` | Gerekmez | P2 |

Doğrulanamadı: animatikte plana atlama (`ShotViewer.tsx:219-330` karşılığı).

### 2.4 Animatik

| Özellik | Eski GUI | SPA bugün | Arka uç | Ö |
|---|---|---|---|---|
| Kamera yakınlaştırma (1.0-1.5) | `AnimatikEkrani.tsx:56,92-93` | Yok: gövdede `zoom` yok `animatic.tsx:260-261` | Hazır `storyboard.py:103,552` | P2 |
| Finder'da göster | `ShotViewer.tsx:244` | Yok | Hazır `system.py:598` (proxy açık) | P3 |

Not: cue repaint ve plan sırası bayatlığı sırasıyla Ses ve Storyboard tablolarında sayıldı.

### 2.5 Çekim

| Özellik | Eski GUI | SPA bugün | Arka uç | Ö |
|---|---|---|---|---|
| H3 ön kontrol belirteci | `CekimKuyrukView.tsx:201` | **Kapandı (Paket 2 G4)** `shoot-controls.tsx:25` | Hazır | - |
| H3 çekimini onaylı başlat | `CekimKuyrukView.tsx:215` | **Kapandı (Paket 2 G4)** `capture.tsx:143` | Hazır `shoot.py:314` | - |
| Çekimi durdur | `CekimKuyrukView.tsx:239` | **Kapandı (Paket 2 G4)** `shoot-controls.tsx:60`, `capture.tsx:215` | Hazır `shoot.py:401` | - |
| Kod render | `ShotEngineControls.tsx:230` | **Kapandı (Paket 2 G3)** `kod-render.tsx:51`; `fps` alanı yok | Hazır `shoot.py:763` | - |
| Kod canlı önizleme | `KodCanliOnizleme.tsx:37` | **Kapandı (serbest motion `bb56f5c`)** `kod-onizleme.tsx:40` (`kod-onizleme-belge`) | Hazır `kod_uret.py:283` | - |
| Kod şablon seçici | `KodSablonSecici.tsx` | **Kapandı** `kod-render.tsx:68` | - | - |
| 3B sahne nesne ayarları | `Sahne3DNesneAyarlari.tsx` | **Kapandı (`fca925b`)** `kod-render.tsx:71` | - | - |
| Mimari parametre formu | `MimariParamsForm.tsx:44` | **Kapandı (`fca925b`)** `kod-render.tsx:72` | - | - |
| Toplu H3 çekimi (tüm planlar, seçilenler, öncelik) | `CekimKuyrukView.tsx:244-262` | Yok, tek plan | Hazır `queue.py:172`, `shoot.py:314` (`secilenler`) | P2 |
| Biten işleri temizle | `QueueTools.tsx:25` | Yok | Hazır `queue.py:204` | P2 |
| Bulut video çekimi | `CekimKuyrukView.tsx:343` | Yok | Hazır `shoot.py:854` (Paket 1 G3 belirteç ve ücret uyarısı) | P2 |
| MLX boşalt çekim ekranından | `CekimKuyrukView.tsx:323` | Kısmi: `bellek_devri` bayrağı `capture.tsx:104`; ayrı düğme yalnız Kurulum'da | Hazır `system.py:364` | P3 |
| Kalite katmanı sunucu politikasından | `CekimKuyrukView.tsx:126` | Kısmi: seçenekler sabit `capture.tsx:123` | Hazır `system.py:496` | P3 |
| Kinetik yazı alanı | `ShotEngineControls.tsx:157,177,262` | Yok: `kod/render` gövdesinde `yazi` yok, yalnız saydam bindirme `kod-render.tsx:79` | Hazır (`kod/render {yazi}`) | P3 |
| Motor seçimi Çekim ekranından | `ShotEngineControls.tsx:210` | Kısmi: yalnız Storyboard | Gerekmez | P3 |
| GPU meşgul etiketi (sıra, MLX ayrımı) | `TopBar.tsx:26-35` | Kısmi | Gerekmez | P3 |

Çekim sapma notundaki (2026-12-03 Storyboard-Çekim-Dailies planı) seed ve kamera hareketi seçicisi SPA'da var: seed `capture.tsx:104`, kamera `camera-field.tsx:43`, `storyboard.tsx:59`.

### 2.6 Dailies

| Özellik | Eski GUI | SPA bugün | Arka uç | Ö |
|---|---|---|---|---|
| RED oyu, RED kapılı take için gerekçe | `DailiesView.tsx:50-58` | **Kapandı (Paket 3 G2)** `take-vote.tsx:32,61` | Hazır | - |
| Harici take yükleme | `DailiesView.tsx:166` | **Kapandı (Paket 3 G3)** `take-upload.tsx:32`, `proxy-policy.ts` `UPLOAD_MAX_BYTES` 250 MB | Hazır `shoot.py:608` | - |
| Otomatik öneri | `DailiesView.tsx:78` | Yok | Hazır `shoot.py:454` | P2 |
| RED'leri Çöp'e taşı | `DailiesView.tsx:120` | Yok | Hazır `shoot.py:440` | P2 |
| Take bölme (parti, atama, silme) | `TakeSplitTools.tsx:57-116` | Yok | Hazır `take_split.py:92-185` | P2 |
| Kurtarma planı | `RecoveryPanel.tsx:27` | Yok | Hazır `kurtarma.py:40` | P2 |
| "Yeniden çekim iste" (RED + kurtarma tek düğme, spec §5.6) | yok (spec) | Kısmi: RED var, kurtarma yok | Hazır | P2 |
| Take A/B/C yan yana | spec §5.6, `HUB/Dailies.png` | Kısmi: iki oynatıcılı A/B `dailies.tsx:221` | Gerekmez | P3 |
| Finder'da göster | `DailiesView.tsx:147,347` | Yok | Hazır | P3 |

### 2.7 Kurgu

| Özellik | Eski GUI | SPA bugün | Arka uç | Ö |
|---|---|---|---|---|
| Geri al / ileri al (Cmd/Ctrl+Z) | `EditTimeline.tsx:116-164` | **Kapandı (Paket 3 G4)** `edit-tools.tsx:54-58,86-87` | - | - |
| Klibi oynatma başlığında böl | `EditTimeline.tsx:202-229` | **Kapandı (Paket 3 G4)** `edit-tools.tsx:77-79` | - | - |
| Klip sil | `EditTimeline.tsx:231-253` | **Kapandı (Paket 3 G4)** `edit-tools.tsx:81-91` | - | - |
| "Kurgu vN" sürüm seçici (spec §10 "sonra") | yok | **Kapandı** `editing.tsx:358` | - | - |
| Resolve çıktıları (EDL/FCPXML indirme) | `KurguEkrani.tsx:193,416` | **Var** `editing.tsx:256,381` | Hazır | - |
| Seçili take'leri eşitle (`sync-selected`) | `KurguView.tsx:160`, `KurguHub.tsx:128` | Kısmi: "N take ekle" PUT `edit` `editing.tsx:344`; kaldırma ve güncelleme yok; proxy kuralı var, çağıran yok | Hazır `master.py:213` | P2 |
| **Kaba kurgu seçenekleri `render_yok`, `katman_bindir`, `mute_clip_audio`** | `KurguEkrani.tsx:183-189`, `KurguHub.tsx:26` | Kısmi: boş gövde `editing.tsx:324` | Hazır `master.py:221` | P2 |
| **Hareket Analizi, An Havuzu, Kinetik Fragman (`edit/kinetic`)** | `KurguEkrani.tsx:205-219,462-482` | Yok | Hazır `master.py:238` | P2 |
| **Kurgucu (kinetik ritim) stili seçici** | `KurguEkrani.tsx:15,70,122-123,445-457` | Yok | Hazır (`GET edit` `oneriler.stil`, `edit/kinetic {stil}`) | P2 |
| Pickup çekimleri ve "Ek çekim (B-roll)" durumu | `PickupPanel.tsx:29,42`, `KurguEkrani.tsx:77-81,283,309`, `KurguHub.tsx:87,110,203` | Yok: GET kuralı var, çağıran yok; POST/PUT kuralı yok | Hazır `pickup.py:46,57,70` | P2 |
| Kısayollar: Boşluk oynat, S böl, Delete sil | `EditTimeline.tsx:328-374` | Yok (yalnız Cmd+Z, ←/→, Esc `editing.tsx:163-178`) | Gerekmez | P2 |
| Zaman çizelgesi zoom (100-300 %) | `EditTimeline.tsx:79,659-676`; `HUB/Kurgu.png` kaydırıcı | Yok | Gerekmez | P3 |
| V2 katman (bindirme planları) | `EditTimeline.tsx:174,688,741` | Yok (yalnız V1 `editing.tsx:152`) | Doğrulanamadı: bindirme planları `readers/production.py:392` (`_find_overlay_shots`) ve master'da kullanılıyor | P3 |
| Ses şeritleri A1-A4 rolleri ve sessize alma | `EditTimeline.tsx:41-45,501-520` | Kısmi: A1 klip sesi ve A2 ses planı salt okunur `editing.tsx:152,190-192` | Hazır (`mute_clip_audio`, `audio/mix-plan/bus` mute) | P2 |
| Ses bloğunu kurgu ekranından düzenleme | `EditTimeline.tsx:439-499` | Kısmi: Ses ekranında var `sound.tsx:182-224` | Gerekmez | P3 |
| Finder'da göster | `KurguView.tsx:296,344` | Yok | Hazır | P3 |

Ripple, J/L-cut ve video snap eski GUI'de de yok (envanter §21.5); boşluk sayılmadı.

### 2.8 Skor ve ses

| Özellik | Eski GUI | SPA bugün | Arka uç | Ö |
|---|---|---|---|---|
| Cue planı (auto-plan) | `SkorSesEkrani.tsx:128` | **Kapandı (Paket 3 G5)** `cue-tools.tsx:25`; yalnız cue yokken görünür `sound.tsx:241-242` | Hazır `music.py:72` | - |
| Cue müzik üretimi (ön kontrol, belirteç, iş) | `SkorSesEkrani.tsx:172,183` | **Kapandı (Paket 3 G5)** `cue-tools.tsx:62-77` | Hazır `music.py:136` | - |
| Kanal şeritleri (Diyalog, Efekt, Foley, Ortam, Müzik, cue) | `SkorSesHub.tsx:36-42` | **Var** `sound.tsx:13-18,275-301` | Hazır | - |
| Miks render, ölçüm, LUFS gösterimi | `SkorSesEkrani.tsx:290,309` | **Var** `sound.tsx:226-230,346-362` | Hazır | - |
| TTS, ses tedavisi, diyalog kilidi | `SkorSesEkrani.tsx:269`, `AudioTools.tsx:31` | **Var** `voiceover.tsx:58,155`, `dialogue-lock.tsx:35-65` | Hazır | - |
| **Tema onayı** | `SkorSesEkrani.tsx:150`, `ApprovalPanel.tsx:94` | Yok | Hazır `approvals.py:99` | P2 (öneri P1: tema kapısı müzik üretimini kilitliyor `music.py:128-133`) |
| Cue QC | `SkorSesEkrani.tsx:235` | Yok | Hazır `music.py:229` | P2 |
| Cue düzenle (süre, prompt, bpm, ton) | `BesteciView.tsx:187` | Yok, PUT kuralı yok | Hazır `music.py:80` | P2 |
| Cue'ları birleştir | `SkorSesEkrani.tsx:252` | Yok; proxy kuralı var, çağıran yok | Hazır `music.py:258` | P2 |
| Repaint (ACE-Step zaman aralığı) | `MusicCueTools.tsx:47` | Yok | Hazır `music.py:181` (Paket 1 G2 belirteç) | P3 |
| Tempo Ses ekranında | `MusicCueTools.tsx:29` | Kısmi: yalnız Animatik `animatic.tsx:185,296` | Hazır `music.py:100` | P3 |
| **Kanal fader (bus gain)** | `SkorSesHub.tsx:172,186`, `SkorSesKanal.tsx:109` | Kısmi: yalnız katman başına dB alanı `sound.tsx:63` | Hazır `audio.py:170`; proxy PATCH yalnız `audio/mix-layer` | P2 (öneri P1, yönetmen istiyor) |
| **M/S (sessiz, solo)** | `SkorSesKanal.tsx:140-143` | Yok | Hazır `audio.py:170`, `mix.py:169-188` (`bus_uygula`) | P2 (öneri P1) |
| **Kanal dalga formu (Diyalog/Efekt/Ortam)** | `SkorSesKanal.tsx:23`, `SkorSesHub.tsx:260` | Yok: dalga formu yalnız seçili cue bloğunda `sound.tsx:115,298` | Hazır `audio.py:178` (`rel_path`, `points`); proxy kuralı ve sorgu doğrulayıcı yok | P3 (öneri P1) |
| Miks master (-14 LUFS) | `SkorSesEkrani.tsx:330` | Yok; proxy kuralı var, çağıran yok | Hazır `audio.py:198` | P2 |
| Hedef LUFS seçici (mockup "Hedef: -14 LUFS") | `SkorSesHub.tsx:47,269` (sabit) | Kısmi: sabit −14 gösterimi `sound.tsx:347` | Hazır (kısmen): `audio/mix/master` `target` alıyor `audio.py:205` | P3 |
| SFX listesi, önizleme, üretim | `SfxList.tsx`, `SesMiksView.tsx:147` | Kısmi: `sfx_items` yalnız kaynak listesinde `sound.tsx:143` | **Üretim için GUI rotası YOK** (skill `mlx_medya.py efekt`, `hikaye.py sfx-oner/olay-sfx`; plan `story/ses-taslagi` `story.py:416`) | P2 |
| Stem listesi ve indirme | `SkorSesEkrani.tsx:627-643` | Kısmi: DX/MX/FX/FOL/AMB stemleri süzülüyor `sound.tsx:141` | Hazır: miks render stem üretir `mix.py:181-203`, `GET audio` `stems` | P2 |
| Ducking (müzik diyalog altında) | yok | Yok | **YOK** (skill `mix.py duck` `mix.py:154`) | P3 |
| Çok kanallı canlı VU | spec §5.6 "sonra" | Yok | **YOK** | P3 |
| Dudak senkronu | yok (yalnız kilit uyarısı) | Yok; diyalog kilidi uyarı metni `dialogue-lock.tsx:108` | **YOK** (skill `ses.py dudak` `ses.py:330`, `dublaj.py dudak` `dublaj.py:327`) | P3 |
| Dinleme profili ("Stüdyo") ve Ana çıkış kanalı | `HUB/SkorveSes.png` | Yok | **YOK** | P3 |
| Miks planını toplu kurma | `AudioTools.tsx:58` | Kısmi: katman katman yazım (`route.ts` sentezlediği `audio/mix-layer`) | Doğrulanamadı: arka uçta yalnız PUT `audio/mix-plan` `audio.py:164` var | P3 |

### 2.9 Renk

SPA'ya özgü ekran (Faz A). Arka uçtaki sekiz renk ucunun hepsi bağlı: `color-grade.tsx:95,99`, `color-scopes.tsx:65,80,89`, `color-delivery.tsx:83,88,94`. Eski GUI'de karşılığı yok. Bilinçli bırakılanlar Faz E defterinde: eq/colorbalance'ın DaVinci LUT'una gömülmesi (A1), Python/TS doğrulayıcı eşlik fixture'ı (A2), `lib/pilot.ts` renk aşaması (A3).

### 2.10 Master

| Özellik | Eski GUI | SPA bugün | Arka uç | Ö |
|---|---|---|---|---|
| Conform, upscale, interp, QC, export, Finder | `MasterEkrani.tsx:152-235` | **Var** `master-tools.tsx:112-142,47`, `finishing.tsx:67,156` | Hazır | - |
| Sürüm seçici (mockup "Master v01") | yok | **Kapandı** (master listesi `finishing.tsx:40-47,168`) | Hazır | - |
| Colab not defteri ve Finder'da göster | `MasterTeslimView.tsx:71` | Yok | Hazır `master.py:448,462` | P3 |

### 2.11 Teslim

| Özellik | Eski GUI | SPA bugün | Arka uç | Ö |
|---|---|---|---|---|
| Yayın profili (format) seçici | `TeslimEkrani.tsx` | **Kapandı** `finishing.tsx:14-18,208` | Hazır (`master/export` `preset`) | - |
| Lisans raporu, altyazı | `TeslimEkrani.tsx:177`, `SubtitleTools.tsx:41` | **Var** `finishing.tsx:95-105`, `master-tools.tsx:250` | Hazır | - |
| Kapılar raporu (dört grup, "geçti" satırları) | `TeslimEkrani.tsx:141` | Kısmi: dört gruptan yalnız blok ve uyarı maddeleri `finishing.tsx:92-93` | Hazır `kapilar.py:17` | P3 |
| Sosyal merkez (hazırlık, hesaplar, taslak) | `SosyalMerkezPanel.tsx:53,70,106` | Yok | Hazır `sosyal.py:39-61` | P2 |
| Sosyal profiller (9:16 vb.) | `SosyalMerkezPanel.tsx` | Yok | Hazır `story.py:138` | P3 |
| Künye | spec §5.6 "sonra" | Yok | **YOK** | P3 |
| "Teslim paketini hazırla" ve paket onay kutuları | spec §10/4 | Yok | **YOK** (renk teslimi `renk/teslim` ayrı iştir) | P3 |

### 2.12 Pano ve Proje Özeti

| Özellik | Eski GUI | SPA bugün | Arka uç | Ö |
|---|---|---|---|---|
| Karar günlüğü / geçmiş | `GecmisEkran.tsx` | **Kapandı (Paket 2 G1)** `pilot-history.tsx:18-34` | Hazır | - |
| Telemetri SSE | `TelemetriBandi.tsx:23` | Kısmi: 6,5 sn yoklama `studio.tsx:103` | Hazır `system.py:580` | P3 |
| Otomatik pilot `/oto` uçları | `AutopilotBar.tsx` | Kısmi: pilot motoru yerine geçiyor `pilot.tsx` | Hazır `oto.py:75-191` | P3 |
| Proje Özeti: Kararlar ve İş kuyruğu sekmeleri, ön prodüksiyon ve görüntü kilidi durumu | spec §5.5, `HUB/ProjeOzeti.png` | Kısmi: "Kaldığın yer", "Üretim durumu", iş kuyruğu bağlantısı `production.tsx:155-222` | Hazır (`approvals`, `pilot`, `queue`) | P2 |
| Üst şeritte "N iş sırada" sayacı (film içinde) | spec §5.4 | Yok: sağ üstte yalnız motor durumu `studio.tsx:133` | Hazır `queue.py:167` | P2 |
| Tema, intro | `AffeXFILMIntro.tsx` | Yok | Gerekmez | P3 |

### 2.13 Projeler

| Özellik | Eski GUI | SPA bugün | Arka uç | Ö |
|---|---|---|---|---|
| Disk bilgisi | `ProjectCleanupModal.tsx:46` | **Kapandı (Paket 4 G6)** `project-cleanup.tsx:42` | Hazır | - |
| Proje temizleme (yalnız Çöp) | `ProjectCleanupModal.tsx:77` | **Kapandı (Paket 4 G6)** `project-cleanup.tsx:51` | Hazır | - |
| Durum yenile | `FilmWorkspace.tsx:63` | Yok | Hazır `projects.py:104` | P3 |
| Film klasörünü Finder'da aç | `UstCubuk.tsx:55-61` | Yok | Hazır `system.py:598` | P3 |

### 2.14 Kurulum

| Özellik | Eski GUI | SPA bugün | Arka uç | Ö |
|---|---|---|---|---|
| MLX başlat | `KurulumPage.tsx:70` | **Kapandı (Paket 4 G5)** `mlx-controls.tsx:48` | Hazır | - |
| MLX boşalt (`force` yok) | `KurulumPage.tsx:84` | **Kapandı (Paket 4 G5)** `mlx-controls.tsx:37` | Hazır | - |
| Kalite politikası yaz | `KurulumPage.tsx:102` | Kısmi: salt okuma `workspace.tsx:251` | Hazır `system.py:501` | P2 |
| Model seç ve kaydet | `ModelsCard.tsx:45,58` | Kısmi: liste `workspace.tsx:259` | Hazır `models.py:25` | P2 |
| **Bulut API ekle, sil, test** | `CloudApisPanel.tsx:31-85` | Kısmi: salt liste `workspace.tsx:260` | Hazır `system.py:416,431,442` | P2 |
| MCP kurulumu | `McpSetupPanel.tsx:38,53` | Kısmi: durum `workspace.tsx:261` | Hazır `system.py:793` | P3 |
| Kurulum sekmelerinde `role="tab"` | `lib/tabKeys.ts` | Yok `workspace.tsx:257` | Gerekmez | P3 |

### 2.15 Kabuk (ortak katman)

| Özellik | Eski GUI | SPA bugün | Arka uç | Ö |
|---|---|---|---|---|
| Pilot geri sar ("Bu aşamadan yeniden ilerle") | `GecmisEkran.tsx:84-110` | **Kapandı (Paket 2 G1)** `pilot-history.tsx:34` | Hazır | - |
| Kayıtsız öneri "yok say" | `OmurgaPaneli.tsx:70-95` | **Kapandı (Paket 4 G3)** `promote-suggestions.tsx:44` | Hazır | - |
| **Kaydedilmemiş çalışma koruması** | `KararOdasi.tsx:61`, `ProjeCalismaAlani.tsx:148-151` | Kısmi: `beforeunload` ve aşama değişimi koruması yok (grep boş) | Gerekmez | P1 |
| **Bölüm hata sınırı** | `AkisHataSiniri.tsx:15-43` | Yok: `app/` altında `error.tsx` yok, ErrorBoundary yok | Gerekmez | P1 |
| Aşama durumu rozeti ve ilerleme çubuğu | `karar/ekranlar.ts:18-75` | Kısmi: yalnız `aria-current` `studio.tsx:137` | Hazır (`pilot`, `uretim-durum`) | P2 |
| Durum satırı ("adım 5/20 · neden") | `ekranlar.ts:77-110` | Kısmi `pilot.tsx` | Hazır | P3 |
| Film seçici (aşamayı koruyarak) | `TopBar.tsx:63-70` | Yok: yalnız film adı bağlantısı `studio.tsx:135` | Gerekmez | P3 |
| Omurga paneli: kalan adımlar | `OmurgaPaneli.tsx:20-32` | Kısmi | Hazır | P2 |
| Telemetri bandı film içinde | `TelemetriBandi.tsx:16-59` | Kısmi: veri her ekranda yükleniyor (`studio.tsx:18`), film içinde gösterilmiyor | Hazır | P2 |
| Arka plan işleri penceresi film içinden | `JobsModal.tsx` | Kısmi: yalnız Pano | Hazır | P2 |
| Genel iş bitişi bildirimi | `App.tsx:72-100` | Kısmi: işi başlatan bileşen gösteriyor | Gerekmez | P2 |
| 409 "GPU meşgul" bandı | `BusyBandi.tsx` | Kısmi: ham hata metni | Gerekmez | P3 |
| Canlı yenileme: gizli sekmede durdurma, kirli formu ezmeme | `canliVeri.ts:11-25` | Kısmi: `setInterval` var, görünürlük denetimi yok `pilot.tsx:128`, `studio.tsx:103` | Gerekmez | P2 |
| Toast yığını | `App.tsx:72-76` | Kısmi: tek `OperationNote` | Gerekmez | P3 |
| Veri hatasında "Yeniden dene" | `VeriDurumu.tsx` | Kısmi: bilgi notu var, düğme yok `studio.tsx:141` | Gerekmez | P3 |
| InfoTip (modelin gördüğü İngilizce metin) | `InfoTip.tsx:11-33` | Yok | Gerekmez | P3 |
| İlk açılışta Kurulum'a yönlendirme | `App.tsx:121-123` | Yok | Gerekmez | P3 |
| Eski Akış kilidi (`akis-kilit`) | `KilitAcma.tsx:20-66` | Yok | Hazır `akis_sayfa.py:33,45` | P3 (pilot modeli yerine geçiyorsa gerekmez) |

Doğrulanamadı: Karar A'da söz zorunluluğu (`OmurgaPaneli.tsx:46-70` karşılığı).

## 3. Ertelenen mockup ve spec kalemleri

Kaynak: hub plan sapma notu (`2026-12-03-hub-ekranlar-animatik-skor-master-teslim-plan.md:132`), aynı planın 2026-12-03 gece eki (`:138-154`), spec §5.6 ve §10, `HUB/*.png`. Önemli not: sapma notundaki fader, M/S ve dalga formu sonradan **eski GUI'de** gerçek arka uçla uygulandı (ek, "ONAYLANDI ve UYGULANDI"). SPA bu ekten pay almadı.

| Kalem | Kaynak | Eski GUI bugün | SPA bugün | Arka uç |
|---|---|---|---|---|
| Kanal fader | sapma notu, `HUB/SkorveSes.png` | Var `SkorSesKanal.tsx:109` | Kısmi (katman dB alanı) | Hazır `audio.py:170` |
| M/S düğmeleri | sapma notu | Var `SkorSesKanal.tsx:140-143` | Yok | Hazır `audio.py:170`, `mix.py:169` |
| Kanal bazlı dalga formu | sapma notu, spec §5.6 | Var `SkorSesKanal.tsx:23` | Yok (yalnız cue) | Hazır `audio.py:178` |
| Çok kanallı canlı VU | sapma notu, spec §5.6 | Yok | Yok | YOK |
| Hedef LUFS seçicisi | sapma notu | Sabit −14 | Sabit −14 | Kısmen (`mix/master target`) |
| Format seçicisi | sapma notu | `MasterEkrani.tsx:397` | Var (yayın profili `finishing.tsx:208`, codec `master-tools.tsx:18`) | Hazır |
| Künye | sapma notu, spec §5.6 | Devre dışı satır | Yok | YOK |
| Teslim paketi onay kutuları ve "Teslim paketini hazırla" | sapma notu, spec §10/4 | Devre dışı | Yok | YOK |
| Kurgu ve Master sürüm seçicileri | sapma notu | Dosya listeleri | Var (`editing.tsx:358`, `finishing.tsx:168`) | Hazır |
| Kurgu A1/A2 ses kanalları | spec §10/1 "sonra" | Var (A1-A4) | Kısmi (salt okunur) | Kısmen |
| Kurgu V2, göz ve kilit simgeleri, zoom kaydırıcısı | `HUB/Kurgu.png` | Var (V2, zoom) | Yok | V2 için doğrulanamadı |
| Ek çekim (B-roll) durumu | spec §5.6 "bağla" | Var `KurguHub.tsx:110,203` | Yok | Hazır `pickup.py` |
| Take A/B/C | spec §5.6 "bağla" | Var | Kısmi (A/B) | Gerekmez |
| "Yeniden çekim iste" | spec §5.6 "bağla" | Doğrulanamadı | Kısmi (RED var, kurtarma yok) | Hazır |
| Üst şeritte "N iş sırada" | spec §5.4 | Var (HUB üst şerit) | Yok (film içinde) | Hazır |
| Proje Özeti sekmeleri, kilit durumu | spec §5.5 | Var (`OzetSekme`, `kilitDurumu`) | Kısmi | Hazır |
| Storyboard çok planlı ızgara | `HUB/Storyboard.png` | Var (`StoryboardView.tsx`) | Kısmi (tek plan + şerit) | Gerekmez |
| Dinleme profili, Ana çıkış | `HUB/SkorveSes.png` | Yok | Yok | YOK |
| Seed ve kamera hareketi (Çekim sapma notu) | Storyboard-Çekim-Dailies planı `:134` | Gelişmiş'te | Var | Hazır |

## 4. Önerilen paketleme

Süreler kaba tahmindir: Paket 2-4 dörder-altışar görevle yaklaşık birer günde kapandı; aynı TDD, inceleme ve canlı ön kontrol düzeni varsayıldı. Her pakette proxy kuralı ve arayüz birlikte eklenir (`proxy-policy.ts` başlık yorumu).

### Yerleşim ilkesi

Yönetmen kararı: üç sütun zorunlu değil, her ekranın düzeni o ekranın görevine göre seçilir. Bugün SPA'da Storyboard, Animatik, Çekim, Dailies ve Kurgu `columns three` kullanıyor (`storyboard.tsx:237`, `animatic.tsx:268`, `capture.tsx:192`, `dailies.tsx:209`, `editing.tsx:337`); Ses kendi üç sütununu kullanıyor (`sound.tsx:233`, `studio.css:34`). Üç sütunun görevle çeliştiği ekranlar:

- **Kurgu:** çizelge sol liste ve monitör sütunlarına yayılıyor ama sağ ayrıntı sütunu yanında sürüyor (`grid-template-areas: "rail monitor inspector" "timeline timeline inspector"`, `studio.css:29`; `editing.tsx:377`); zaman ekseni sağ sütun kadar daralıyor. Mockup'ta (`HUB/Kurgu.png`) çizelge tam genişlikte ve araç çubuklu.
- **Skor ve ses:** ses çizelgesi orta sütunda (`sound.tsx:268-311`); mockup tam genişlikte kanal şeritleri ve üstte mikser istiyor (`HUB/SkorveSes.png`).
- **Storyboard:** orta sütun tek planın üçlü karesini gösteriyor; sekansı bir bakışta görmek için ızgara gerekiyor (eski GUI `StoryboardView.tsx`, `HUB/Storyboard.png`). Sağ sütunda sekize yakın panel üst üste (`storyboard.tsx:270-301`).
- **Animatik:** zaman çizelgesi orta sütunda (`animatic.tsx:268`, `studio.css:19`); izleme ve zamanlama ekranı olduğu için geniş çizelge daha uygun.
- Çekim ve Dailies için üç sütun (plan listesi, önizleme, ayar/karar) görevle uyumlu; Dailies'te A/B/C karşılaştırma açıkken orta alan genişlemeli.

### Tam genişlik engelleri

Yönetmen ekranların tam genişlikte kullanılmasını istiyor. SPA'da içeriği sınırlayan kurallar (tümü `codex-gui-spa/app/studio.css`):

| Kural | Yer | Etkilediği ekranlar |
|---|---|---|
| `.main{width:min(100%,1720px);margin:auto}` | `studio.css:4` | **Tüm ekranlar.** 1720 px üstü ekranda içerik ortada kalır, kenarlar boş. En büyük tek engel. |
| `.columns{grid-template-columns:minmax(0,1fr) minmax(250px,.36fr)}` ve `.columns.three{minmax(150px,.23fr) minmax(0,1fr) minmax(190px,.31fr)}` | `studio.css:4` | Başlangıç (`production.tsx:113`), Renk (`color-screen.tsx:15`) ve `three` alan beş ekran |
| Ekran başına üç sütun: `.storyboard-layout` `:17`, `.animatic-workbench` `:19`, `.capture-layout` `:22`, `.dailies-layout` `:25`, `.edit-workbench` `:27,29`, `.sound-columns` `:34`, `.finish-layout` `:126` | `studio.css` | Storyboard, Animatik, Çekim, Dailies, Kurgu, Skor ve ses, Master ve Teslim: orta alan iki yan sütunun payı kadar daralır; Kurgu'da çizelge sağ sütun kadar kısalır, Ses'te çizelge orta sütuna sıkışır |
| `.story-columns{minmax(175px,.34fr) minmax(0,1fr)}` | `studio.css:15` | Hikâye senaryo ve kimlik sekmeleri |
| `.columns.even{1.2fr 1fr}`, `.overview{minmax(0,1.62fr) minmax(280px,1fr)}`, `.metrics`/`.system-grid` dört sabit sütun | `studio.css:4,6,8` | Pano, Proje Özeti, Kurulum |
| Oynatıcı yükseklik tavanları: `max-height:clamp(...)` | `studio.css:21,22,25,27` | Animatik (440 px), Çekim (410 px), Dailies (460 px), Kurgu (385 px) monitörleri geniş ekranda büyümez |
| Liste kutusu tavanları: `.sound-cues` 180 px `:121`, `.finish-assets` 290 px `:135`, `.voiceover-files` 180 px `:462`, `.identity-frame-lists` 46vh `:407`, `.pano-log pre` 240 px `:207`, `.floorplan-preview` 360 px `:451` | `studio.css` | Ses cue listesi, Master/Teslim kaynak listesi, VO dosyaları, kimlik kare listeleri, Pano günlüğü, kat planı önizlemesi |
| Küçük sınırlar: `.search` 420 px `:10`, `.dailies-pair-select .field` 320 px `:25`, `.dialog` 460 px `:432`, `.region-dialog` 760 px `:471`, `.section-title p` 70ch `:12` | `studio.css` | Arama kutuları, Dailies eş seçici, onay pencereleri, bölgesel düzeltme penceresi (büyük karede ayrıntı küçük kalır), başlık açıklamaları |

Bileşenlerde satır içi `maxWidth` bulunmadı (`git grep maxWidth` boş). Önerim: `.main` sınırı kaldırılır ya da çalışma ekranlarında (`?film=`) kapatılır; masa düzenli ekranlarda (Kurgu, Ses, Animatik) çizelge ayrı bir tam genişlik satırına alınır; oynatıcı tavanları `vh` tabanlı tek bir değişkene bağlanır. Bu iş Paket 6'ya (kabuk) ya da her ekranın kendi paketine eklenebilir; arka uç gerekmez.

### Paketler

| # | Paket | İçerik | Ekran düzeni önerisi | Arka uç işi | Tahmin |
|---|---|---|---|---|---|
| 1 | **Ses masası** | Kanal fader ve M/S (`audio/mix-plan/bus` kuralı), kanal dalga formu (`audio/waveform`, sorgu doğrulayıcı), tema onayı, miks master −14 LUFS, cue düzenle, QC, birleştir, repaint, Ses'te tempo, stem listesi ve indirme, cue varken yeniden planla | Masa düzeni: üstte monitör ve mikser şeridi, altta tam genişlik kanal şeritleri ve araç çubuğu; cue listesi ve ayrıntılar açılır yan çekmece | Yok (hepsi hazır) | 2 gün |
| 1b | **Ses masası arka uç ekleri** (karar gerekir) | Canlı VU, ducking (`mix.py duck`), dudak senkronu (`ses.py dudak`), SFX üretimi (`mlx_medya.py efekt`), dinleme profili, ana çıkış kanalı | Paket 1 düzenine eklenir | Var: yeni rotalar `sinema.py` hattı üzerinden | 2-3 gün |
| 2 | **Kurgu masası** | Hareket Analizi, An Havuzu, Kinetik Fragman, kinetik ritim stili seçici, kaba kurgu seçenekleri, `sync-selected`, pickup paneli ve "Ek çekim" durumu, Boşluk/S/Delete kısayolları, zoom, A1-A4 rol ve sessize alma, V2 (bindirme), Finder; Başlangıç'taki kurgucu tarzı seçici de bu pakete | Masa düzeni: üstte klip listesi, monitör ve plan ayrıntısı; altta tam genişlik çok izli çizelge ve araç çubuğu; Gelişmiş araçlar (kinetik, pickup) sekmede | Yok; V2 kaynağı önce doğrulanmalı | 2-2,5 gün |
| 3 | **Storyboard ızgarası ve plan bağları** | Çok planlı ızgara, lightbox, plan başına süreklilik çipleri ve `shots/links` (P1), niyet düzelt, toplu niyet onayı, asıl an, plan geçişi, 5 adımlı rehber, HERO/ESSENTIAL filtresi, sıra değişince bayatlık uyarısı (Animatik dahil), Animatik zoom ve Finder | Izgara düzeni: sekansı bir bakışta gösteren kart ızgarası, sahne seçici solda dar; plan seçilince ayrıntı çekmecesi (üçlü kare, göz kapıları, prompt) | Yok; bayatlık alanı doğrulanmalı | 2 gün |
| 4 | **Hikâye ve Başlangıç elle yönetim** | `brief/draft` (P1), anlatım türü, sosyal profil ve ölçü kartı, form denetimleri; sinopsis, sahne, senaryo üret ve onayla, içe aktar, sahne zenginleştir, ses taslağı, kapsama haritası, replik ve ses notu düzenleyicisi, sahne kimlik çipleri, yasak çevirisi, Gerçekçilik paneli, Look DNA önerisi | Form ve metin düzeni: Başlangıç tek sütun form ve sağda durum; Hikâye'de liste ve ayrıntı (sahne listesi, sahne düzenleyici), metin sekmeleri tam genişlik okuma alanı | Yok | 2,5-3 gün |
| 5 | **Çekim, Dailies, Teslim operasyonları ve bulut** | Toplu çekim, `queue/clean`, bulut çekim ve Kurulum'da bulut API paneli (ekle, sil, test), model seçimi, kalite politikası, MCP kurulumu; Dailies otomatik öneri, RED'leri Çöp'e, take bölme, kurtarma planı ve "Yeniden çekim iste", A/B/C; sosyal merkez, Colab, kapılar raporu, durum yenile | Çekim ve Dailies'te üç sütun kalır (liste, önizleme, karar); Dailies'te karşılaştırma açıkken orta alan geniş; Kurulum ve Teslim'de liste ve ayrıntı | Yok (bulut ücretli uçlar Paket 1'de belirteçli) | 2-2,5 gün |
| 6 | **Kabuk güvenliği ve Proje Özeti** | Bölüm hata sınırı ve kaydedilmemiş çalışma koruması (P1), aşama durum rozetleri, "N iş sırada", film içinden iş penceresi, genel bildirim, gizli sekmede yoklamayı durdurma, film seçici, Proje Özeti Kararlar ve İş kuyruğu sekmeleri ile kilit durumu | Proje Özeti pano düzeni (büyük önizleme ve özet kartları); kabuk değişikliği tüm ekranlara ortak | Yok | 1-1,5 gün |

Arka uç gerektiren ve karar bekleyen kalemler: Künye, "Teslim paketini hazırla" ve onay kutuları (Teslim), Paket 1b'deki altı ses kalemi. Bunlar için yeni rota `sinema.py` alt komutu üzerinden yazılmalı (FilmFactory kuralı).

Önerilen sıra: 6 (P1 güvenlik, küçük) → 1 (yönetmenin açık talebi, tema kapısı riski) → 2 → 3 (P1 süreklilik bağları) → 4 → 5. 1b ve Teslim arka uç kalemleri ayrı kararla.
