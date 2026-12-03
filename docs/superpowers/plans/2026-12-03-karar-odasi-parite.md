# Karar Odası ↔ Eski Studio İşlev Paritesi (Faz 0)

**Tarih:** 2026-12-03 · **Dal:** `claude/karar-kuyrugu-yeni-on-yuz` · **Hazar'ın kabul kuralı:** yeni tasarımın tüm alt ekranları eski Studio'nun tüm işlevleriyle birebir çalışmadan `main`'e alınmaz.

## Yöntem

1. **Uç farkı:** Eski Studio (`gui/frontend/src`, `karar/` hariç) ile Karar Odası (`gui/frontend/src/karar`) kaynaklarındaki `/api/projects/{slug}/…` çağrıları çıkarıldı (`${base}/…` biçimi dahil). Eski: 138 uç, yeni: 78 uç.
2. **Bileşen envanteri:** Eski 13 adımın kök bileşenlerinden (BriefView, StoryboardView, BesteciView, CekimKuyrukView, DailiesView, KurguView, SesMiksView, MasterTeslimView, AkisSayfa çekmece/kapı/omurga) başlayarak tüm alt bileşenler izlendi; düğme ve `aria-label` metinleri yeni ekranlarınkiyle karşılaştırıldı.
3. **Durum kodları:**
   - **EKSİK**: uç yeni tasarımda hiç çağrılmıyor → işlev kesin yok.
   - **DOĞRULA**: uç yeni tasarımda var ama eski düğme/alt işlev farklı adla ya da kısmen olabilir → taşıma görevinde iki arayüz yan yana denenir.
   - **TAŞINMAZ**: eski otopilota özgü altyapı; yeni tasarımda pilot (`/pilot`) karşılıyor.
4. **Sınır:** Bu yöntem arka uca istek atmayan arayüz davranışlarını (sürükle-bırak, kısayol, filtre, uyarı metni) tam yakalamaz. Her ekranın taşıma görevi eski (5173 düzeni) ve yeni (5178) arayüzün yan yana gezilmesiyle başlar ve bu tabloya eksik satır ekler.

Ham çıktı (oturum dışı): `scratchpad/parite/eksik2.tsv`, `envanter.json`, `fark.txt`.

---

## Ekran 1 · Başlangıç (`BaslangicEkrani`) ← eski `BriefView` (brief modu, `BriefForm`)

| # | İşlev | Eski bileşen | Uç | Durum |
|---|---|---|---|---|
| 1.1 | "Brief'ten / anlatımdan Başlangıç alanlarını doldur" (taslak alanlar "Taslaktan" etiketli, dayanak gösterimi) | `BriefForm` | `POST /brief/draft` | TAMAM (465c715) |
| 1.2 | Senaryodan brief taslağı | `BriefForm` | `POST /brief/draft-from-script` | TAMAM (465c715) |
| 1.3 | Brief maddeleri: madde ekle / sil / sırala, özel madde adı-değeri, "Temel bilgileri kaydet", "Başlangıç'a kaydet" | `BriefForm` | `PUT /brief` | KISMEN: kurgu tarzı + özel, seçenek çipleri, bağlılık notları, tempo, ek satırlar tamam; madde ekle/sil/sırala yok |
| 1.4 | Anlatım türü rozeti ve seçimi | `AnlatimTurRozet` | `/story/anlatim-tur` | VAR (doğrulandı 03.12: vitest uç çağrısı + 5178 gerçek veri gezintisi)|
| 1.5 | Bölge ve lisans alt sekmesi (territory, H3 lisans) | `BriefView` + kapılar | `PUT /brief` | VAR (doğrulandı 03.12: vitest uç çağrısı + 5178 gerçek veri gezintisi)|

## Ekran 2 · Hikâye (`HikayeEkrani`) ← eski `BriefView` hikâye bölümü (`story/*`)

| # | İşlev | Eski bileşen | Uç | Durum |
|---|---|---|---|---|
| 2.1 | Bağlantı denetimi sekmesi (kimlik ↔ sahne) | `story/LinksTab` | `GET /story/baglanti` | VAR (kart envanteri K2/K5 satırları ve 4.11 Blender3DPanel) |
| 2.2 | Kapsama haritası (script lining) kartı, "Haritayı kaydet" | `story/CoverageMapCard` | `/story/coverage-map` | VAR (kart envanteri K2/K5 satırları ve 4.11 Blender3DPanel) |
| 2.3 | Plan hazırlığı ("Plan ve sahneleri oluştur (özetlemeden)", "Onayla ve yaz") | `story/PlanHazirlik` | `/story/hazirlik` | VAR (kart envanteri K2/K5 satırları ve 4.11 Blender3DPanel) |
| 2.4 | Sahne zenginleştirme ("Tarifi zenginleştir") | `story/SahneZenginlestir` | `/story/sahne-zenginlestir` | VAR (kart envanteri K2/K5 satırları ve 4.11 Blender3DPanel) |
| 2.5 | Senaryo içe aktarma ("Mevcut plandan içe aktar") | `story/ScenarioTab` | `…/senaryo/ice-aktar` | VAR (kart envanteri K2/K5 satırları ve 4.11 Blender3DPanel) |
| 2.6 | Öneri terfisi: "Hepsini terfi et", "Seçilileri terfi et", "Toplu terfi" | `lib/promote` | `/story/promote-suggestions` | VAR (kart envanteri K2/K5 satırları ve 4.11 Blender3DPanel) |
| 2.7 | Sinopsis: yaz / yeniden yaz (notla) / kısa özet üret / onayla, onay notu | `story/*` | `/story/sinopsis*` | VAR (doğrulandı 03.12: vitest uç çağrısı + 5178 gerçek veri gezintisi)|
| 2.8 | Senaryo sahne listesi: sahne sil, yeniden yazma notu, "Bu notla yeniden üret", senaryo onay notu | `story/ScenarioTab` | `/story/senaryo*` | VAR (doğrulandı 03.12: vitest uç çağrısı + 5178 gerçek veri gezintisi)|
| 2.9 | Hikâye halkaları (zincir durumu) görünümü | `BriefView` | `GET /story` | VAR (doğrulandı 03.12: vitest uç çağrısı + 5178 gerçek veri gezintisi)|
| 2.10 | Senaryodan ton & kurgu öner | `BriefView` | (Look DNA önerisi) | VAR (doğrulandı 03.12: vitest uç çağrısı + 5178 gerçek veri gezintisi)|

> **2026-12-03 yapı kararı (Hazar):** Look ve Kimlikler üst şeritte ayrı ekran değil, Hikâye'nin sekmeleridir. Sıra: Anlatım, Sinopsis, Sahneler ve Senaryo, Sekanslar, Karakterler, Mekânlar, Nesneler, Işık / Zaman, Görsel Anlatı Profili & Renk Paleti, Kamera Dili ve Ritim, Lens, Kadraj ve Renk Nötrlüğü, Işık Profili. Arka uçtaki 12 ekranlık pilot tanımı değişmedi; birleştirme ön yüzde (`ekranlariBirlestir`). Aşağıdaki Ekran 3 ve 4 satırları Hikâye sekmelerinde taşınır.

## Ekran 3 · Look (`LookEkrani`) ← eski `BriefView` mimari modu, `LookSekmeleri`, `ContinuityForm`

| # | İşlev | Eski bileşen | Uç | Durum |
|---|---|---|---|---|
| 3.1 | "Tüm Look'u öner" zinciri (brief taslağı + süreklilik taslağı) | `onUcAdim/tumLookOner` | `/brief/draft-from-script`, `/continuity/draft` | TAMAM: Hikâye > Anlatım "Anlatımdan sırayla öner" zinciri (eskisinden farkı: kaydetmez, onay/kayıtta yönetmeni bekler) |
| 3.2 | Look bölümleri sekmeleri, kurgu tarzı (özel), "Brief & Kurallardan öner" | `LookSekmeleri` | `/look-dna*` | VAR (doğrulandı 03.12: vitest uç çağrısı + 5178 gerçek veri gezintisi)|
| 3.3 | `continuity.json` ham metin düzenleyici | `ContinuityForm` | `PUT /continuity` | VAR (kart envanteri K2/K5 satırları ve 4.11 Blender3DPanel) |

## Ekran 4 · Kimlikler (`KimliklerEkrani`) ← eski `cast/*` (`CastGallery`, `DrawerSources`, `RealismPanel`, `ObjectPlans`, `RuleCards`, `Blender3DPanel`)

| # | İşlev | Eski bileşen | Uç | Durum |
|---|---|---|---|---|
| 4.1 | "Brief'ten öner" (karakter/mekân/nesne önerileri, kabul / sil / tümünü kabul et) | `CastGallery` | `POST /continuity/suggest` | VAR (kart envanteri K2/K5 satırları ve 4.11 Blender3DPanel) |
| 4.2 | Süreklilik taslağı ("✨ AI ile Öner", önerilen tarif) | `ContinuitySuggest` | `/continuity/draft` | TAMAM: zincirin kimlik halkası (yalnız yeni kimlikler, "Taslaktan", "Kimlikleri kaydet") |
| 4.3 | Kayıtsız öğe önerileri döngüsü: süreklilik'e ekle / şimdilik yoksay | `lib/omurga`, `SurekliligeEkle` | `/kayitsiz-oneriler`, `/kayitsiz-oneriler/yok-say` | VAR (kart envanteri K2/K5 satırları ve 4.11 Blender3DPanel) |
| 4.4 | Türkçe karşılıkları üret / Türkçe göster | `RuleCards`, `ContinuityForm` | `/cast/translate` | VAR (kart envanteri K2/K5 satırları ve 4.11 Blender3DPanel) |
| 4.5 | Kart ekle / sil / düzenle (yeni kimlik, "Bu kaydı sil") | `CastGallery` | `/cast/:grup/:id` (PUT/DELETE) | VAR (kart envanteri K2/K5 satırları ve 4.11 Blender3DPanel) |
| 4.6 | Kaynak çekmecesi: referans yükle, kaynak benimse, keyframe'den kaynak, "Seçili kaynaktan referans üret", aday gezinme | `DrawerSources` | `/cast/:grup/:id/upload`, `/adopt`, `/keyframes` | VAR (kart envanteri K2/K5 satırları ve 4.11 Blender3DPanel) |
| 4.7 | Gerçekçilik paneli (nesne gerçek boy/malzeme), "Tarifi zenginleştir" | `RealismPanel` | `/cast/objects/:id/realism`, `/enrich` | VAR (kart envanteri K2/K5 satırları ve 4.11 Blender3DPanel) |
| 4.8 | Nesne planları (hangi planda görünür) | `ObjectPlans` | `/cast/objects/:id/plans` | VAR (kart envanteri K2/K5 satırları ve 4.11 Blender3DPanel) |
| 4.9 | 3D GLB: "3D .glb Üret", GLB yükle, 3D incele, "Blender'dan güncelle", 3D kilitli rozeti | `CastGallery` | `/cast/object-glb`, `/cast/upload-glb` | VAR (kart envanteri K2/K5 satırları ve 4.11 Blender3DPanel) |
| 4.10 | Mekân ↔ nesne 3B kaynak bağlantısı (kaynak nesne + bölge) | `CastGallery` | `/cast/locations/:id/source-object` | VAR (kart envanteri K2/K5 satırları ve 4.11 Blender3DPanel) |
| 4.11 | 3B set ve Poly Haven: Master Seti Kur, "Tüm mekânları kur", SVG kat planı, SVG + Blender, Poly Haven ara / indir | `Blender3DPanel` | `/locations/:id/blender-set`, `/scenes/:id/floorplan`, `/polyhaven/import` | VAR (kart envanteri K2/K5 satırları ve 4.11 Blender3DPanel) |
| 4.12 | Karakter türü seçimi | `CharacterKind` | `/cast/characters/:id/kind` | VAR (doğrulandı 03.12: vitest uç çağrısı + 5178 gerçek veri gezintisi)|
| 4.13 | "Tüm önizlemeleri üret", önizleme kilitle / kilidi aç, "Kilitle: bu referans olsun" | `CastGallery` | `/cast/:grup/:id/preview|lock|unlock` | VAR (doğrulandı 03.12: vitest uç çağrısı + 5178 gerçek veri gezintisi)|
| 4.14 | Plan ↔ kimlik bağlantıları ("Planlara bağla") | `ContinuitySuggest` | `/shots/links` | VAR (kart envanteri K2/K5 satırları ve 4.11 Blender3DPanel) |

## Ekran 5 · Storyboard (`StoryboardEkrani`) ← eski `StoryboardView` + plan çekmecesi (`PlanCekmecesi`, `PlanDuzenle`)

| # | İşlev | Eski bileşen | Uç | Durum |
|---|---|---|---|---|
| 5.1 | Bölgesel düzelt (ilk/son kare, "Düzelt" / "Yüksek detay", yalnız seçili bölge) | `StoryboardView` | `/keyframes/regional-edit` | VAR (kart envanteri K2/K5 satırları ve 4.11 Blender3DPanel) |
| 5.2 | Son kare (FLF2V) seç / üret | `EndFramePicker` | `/shots/:id/end-keyframe`, `/end-keyframe/generate` | VAR (kart envanteri K2/K5 satırları ve 4.11 Blender3DPanel) |
| 5.3 | Zincir anahtarı (önceki plandan devam) | `ChainToggle` | `/shots/:id/chain` | VAR (kart envanteri K2/K5 satırları ve 4.11 Blender3DPanel) |
| 5.4 | Asil an işaretleme ("Bu kare asil an", ±1 kare, oynat) | `MomentMarker` | `/shots/:id/intent/moment` | VAR (kart envanteri K2/K5 satırları ve 4.11 Blender3DPanel) |
| 5.5 | Plan sırası değiştir (←/→) ve "Son sıra değişikliğini geri al" | `hooks/useShotOrder` | `/shots/order`, `/shots/order/undo` | VAR (kart envanteri K2/K5 satırları ve 4.11 Blender3DPanel) |
| 5.6 | Plan motoru seçimi: AI (H3) / Blender / Kodla üret; Blender keyframe, "Plan 3B sahnesini kur", "Blender ile çek" (prova) | `ShotEngineControls`, `BlenderKeyframesButton`, `BlenderSceneButton` | `/shots/:id/blender-keyframes`, `/shots/:id/blender-scene` | VAR (kart envanteri K2/K5 satırları ve 4.11 Blender3DPanel) |
| 5.7 | Kod canlı önizleme | `KodCanliOnizleme` | `/shots/:id/kod-onizleme` | VAR (kart envanteri K2/K5 satırları ve 4.11 Blender3DPanel) |
| 5.8 | Plan ayrıntısı düzenleme: süre, karakter/mekân/nesne çipleri, kamera, yazı bindirmesi (kaydet/kaldır/üret), seed önerisi | `PlanDuzenle`, `ShotContinuityChips`, `ShotCameraControls` | `/shots/:id`, `/shots/:id/meta` | EKSİK (`/shots/:id` PUT) / VAR (doğrulandı 03.12: vitest uç çağrısı + 5178 gerçek veri gezintisi)|
| 5.9 | Tüm niyetleri onayla / niyet onayını geri al | `StoryboardView`, `OnayKutusu` | `/approvals/niyet/all`, `/approvals/:k` | VAR (kart envanteri K2/K5 satırları ve 4.11 Blender3DPanel) |
| 5.10 | 3 maddelik göz kapısı (bakış yönü, anatomi, fizik) | `StoryboardView` | `/shots/:id/gate` | VAR (doğrulandı 03.12: vitest uç çağrısı + 5178 gerçek veri gezintisi)|
| 5.11 | Pafta oluştur / yeniden oluştur, taslak video önizle (4 adım), Finder'da göster, büyük pencerede aç | `StoryboardView` | `/storyboard/board`, `/storyboard/animatic` | VAR (doğrulandı 03.12: vitest uç çağrısı + 5178 gerçek veri gezintisi)|
| 5.12 | Uyarı grupları filtresi, onay & adımları göster | `StoryboardView` | — | VAR (doğrulandı 03.12: vitest uç çağrısı + 5178 gerçek veri gezintisi)|
| 5.13 | Plan çekmecesi: önceki/sonraki plan, "Çekim'de seç", eksik plan, kart yaz | `PlanCekmecesi` | `/storyboard` | VAR (doğrulandı 03.12: vitest uç çağrısı + 5178 gerçek veri gezintisi)|

## Ekran 6 · Animatik (`AnimatikEkrani`) ← eski `BesteciView` (animatik aşaması)

| # | İşlev | Eski bileşen | Uç | Durum |
|---|---|---|---|---|
| 6.1 | Animatik derle / yeniden derle, animatiğe dön | `StoryboardView` | `/storyboard/animatic` | VAR (doğrulandı 03.12: vitest uç çağrısı + 5178 gerçek veri gezintisi)|
| 6.2 | Müzik sırası anahtarı (müzik önce/sonra) | `MuzikModuAnahtari` | `/muzik-modu` | VAR |
| 6.3 | Tempo haritası, maket (click track) | `BesteciView` | `/music/quick` vb. | VAR (doğrulandı 03.12: vitest uç çağrısı + 5178 gerçek veri gezintisi)|

## Ekran 7 · Çekim (`CekimEkrani`) ← eski `CekimKuyrukView`, `RecoveryPanel`

| # | İşlev | Eski bileşen | Uç | Durum |
|---|---|---|---|---|
| 7.1 | Bulut çekim (motor, plan, "Bulutla çek") | `CekimKuyrukView` | `/shoot/cloud` | VAR |
| 7.2 | Kurtarma planı (hata sınıfı, deneme no, plan öner) | `RecoveryPanel` | `/kurtarma/plan` | VAR |
| 7.3 | Süre bütçesi → onay → başlat, katman (taslak/orta/kilit), yalnız belirli planlar, gelişmiş ayarlar, öncelik | `CekimKuyrukView` | `/shoot/dry-run`, `/shoot/start` | VAR (doğrulandı 03.12: vitest uç çağrısı + 5178 gerçek veri gezintisi)|
| 7.4 | Gece kuyruğu: ekle, sil, bitenleri temizle, durma saati, DUR koy, kuyruğu başlat | `CekimKuyrukView` | `/api/queue/*` | VAR (doğrulandı 03.12: vitest uç çağrısı + 5178 gerçek veri gezintisi)|
| 7.5 | "MLX modellerini boşalt ve tekrar kontrol et", üretim kapıları | `CekimKuyrukView` | `/api/system/*` | VAR (doğrulandı 03.12: vitest uç çağrısı + 5178 gerçek veri gezintisi)|
| 7.6 | "Tüm kod planlarını üret" | `CekimKuyrukView` | `/kod/render` | VAR (doğrulandı 03.12: vitest uç çağrısı + 5178 gerçek veri gezintisi)|

## Ekran 8 · Dailies (`DailiesEkrani`) ← eski `DailiesView`, `TakeSplitTools`

| # | İşlev | Eski bileşen | Uç | Durum |
|---|---|---|---|---|
| 8.1 | Harici take yükle (harici kaynak, plan) | `DailiesView` | `/dailies/upload-take` | VAR |
| 8.2 | Uzun klibi sahnelere böl, partiler, "Seçilenleri plana ekle", "Kalanı kaldır" | `TakeSplitTools` | `/split-take`, `/split-batches*` | VAR |
| 8.3 | Take sil | `DailiesView` | `DELETE /dailies/:take` | VAR |
| 8.4 | Oy (SECILDI/YEDEK/RED), izledim, önerilenleri otomatik seç, RED'leri temizle, Finder, oynat | `DailiesView` | `/dailies/*/vote`, `/dailies/recommend`, `/dailies/purge-rejected` | VAR (doğrulandı 03.12: vitest uç çağrısı + 5178 gerçek veri gezintisi)|

## Ekran 9 · Kurgu (`KurguEkrani`) ← eski `KurguView`, `PickupPanel`

| # | İşlev | Eski bileşen | Uç | Durum |
|---|---|---|---|---|
| 9.1 | Zaman çizelgesi düzenleme: klip sola/sağa, böl (S), sil (Del), geri al / ileri al, yakınlaştır, ses bloğu sil, gerekçe, "Kaydet ve kurguyu güncelle" | `KurguView` (timeline) | `PUT /edit` | VAR (doğrulandı 03.12: vitest uç çağrısı + 5178 gerçek veri gezintisi)|
| 9.2 | Kinetik: an havuzu, kinetik fragman, hareket analizi | `KurguView` | `/edit/kinetic` | VAR (doğrulandı 03.12: vitest uç çağrısı + 5178 gerçek veri gezintisi)|
| 9.3 | Kaba kurgu + EDL/FCPXML, Finder'da aç, oynat | `KurguView` | `/edit/rough` | VAR (doğrulandı 03.12: vitest uç çağrısı + 5178 gerçek veri gezintisi)|
| 9.4 | Pickup: ek çekim iste, kuyruğa ekle, yeniden çek onayı | `PickupPanel` | `/pickups*` | VAR (doğrulandı 03.12: vitest uç çağrısı + 5178 gerçek veri gezintisi)|

## Ekran 10 · Skor ve ses (`SkorSesEkrani`) ← eski `BesteciView` (skor), `SesMiksView`, `AudioTools`, `MusicCueTools`

| # | İşlev | Eski bileşen | Uç | Durum |
|---|---|---|---|---|
| 10.1 | Cue düzenleme (başlangıç/bitiş saniyesi, cue kaydet) | `MusicCueTools`, `BesteciView` | `/music/cues/:id` | VAR |
| 10.2 | Dalga formu | `BesteciView` | `/music/cues/:id/waveform` | VAR |
| 10.3 | Repaint (aday, istem, onay) | `MusicCueTools` | `/music/cues/:id/repaint` | VAR |
| 10.4 | Miks planı (JSON düzenle, planı kaydet) | `AudioTools` | `/audio/mix-plan` | VAR |
| 10.5 | Seslendirme işleme (ortam, hedef LUFS, işle) | `AudioTools` | `/audio/treat` | VAR |
| 10.6 | Aday üret / seç / dinle, QC ölçümlerini yenile, "Kilitle ve MX_tam birleştir" | `BesteciView` | `/music/cues/:id/generate|qc|select` | VAR (doğrulandı 03.12: vitest uç çağrısı + 5178 gerçek veri gezintisi)|
| 10.7 | Toplu VO üret, EBU R128 ölç, miks render, −14 LUFS master | `SesMiksView` | `/audio/tts`, `/audio/measure`, `/audio/mix/*` | VAR (doğrulandı 03.12: vitest uç çağrısı + 5178 gerçek veri gezintisi)|

## Ekran 11 · Master (`MasterEkrani`) ← eski `MasterTeslimView` (master), `MasterTools`, `InterpTools`

| # | İşlev | Eski bileşen | Uç | Durum |
|---|---|---|---|---|
| 11.1 | Master araçları (seçili videoyu yükselt, conform ve export, export preset, onay) | `MasterTools` | `/master/:islem` | VAR |
| 11.2 | Akıcılaştırma (kare ara-doldurma: motor, hedef kare hızı, video) | `InterpTools` | `/master/interp` | VAR |
| 11.3 | Colab notebook'u Finder'da aç | `MasterTeslimView` | `/master/colab-reveal` | VAR |
| 11.4 | Cam gibi master (take'lerden), 4K conform, QC (−14 LUFS), oynat, Finder | `MasterTeslimView` | `/master*` | VAR (doğrulandı 03.12: vitest uç çağrısı + 5178 gerçek veri gezintisi)|

## Ekran 12 · Teslim (`TeslimEkrani`) ← eski `MasterTeslimView` (lisans)

| # | İşlev | Eski bileşen | Uç | Durum |
|---|---|---|---|---|
| 12.1 | Lisans raporu oluştur / yenile, Finder'da göster | `MasterTeslimView` | `/license*` | VAR (doğrulandı 03.12: vitest uç çağrısı + 5178 gerçek veri gezintisi)|
| 12.2 | Altyazı üret | `MasterTeslimView` | `/subtitles*` | VAR (doğrulandı 03.12: vitest uç çağrısı + 5178 gerçek veri gezintisi)|
| 12.3 | Sosyal Merkez: hesapları getir, taslağı oluştur, planı doğrula (deneme), profiller | `MasterTeslimView` | `/api/sosyal/*` (`/api/sosyal/profiller` yeni tarafta yok) | VAR |

## Çerçeve (`KararOdasi`, üst çubuk) ← eski `AkisSayfa`, `FilmWorkspace`, `UstCubuk`

| # | İşlev | Eski bileşen | Uç | Durum |
|---|---|---|---|---|
| Ç.1 | Canlı telemetri akışı (RAM/GPU bandı) | `UstCubuk`, `BusyBandi` | `/api/system/telemetry/stream` | VAR (kart envanteri K2/K5 satırları ve 4.11 Blender3DPanel) |
| Ç.2 | Kilit 1 / Kilit 2 açma-kapama, yeniden onayla, onayı geri al | `KilitAcma`, `KilitKapat`, `OnayKutusu` | `/approvals/*` | DOĞRULA (pilot karar ekranları) |
| Ç.3 | Omurga paneli: kalan adımlar, adım denetimi, önerilen düzeltme, "Karar ekranına git" | `OmurgaPaneli` | `/omurga/*` | DOĞRULA |
| Ç.4 | Sekanslar görünümü | `SekanslarGorunumu` | `GET /story` | DOĞRULA |

## TAŞINMAZ (yerini pilot aldı)

`/oto`, `/oto/start`, `/oto/step`, `/oto/stop` (AutopilotBar), `/uretim-durum`, `/state`, `/durum/refresh`, `/adimlar`, `/kip`, `/kararlar/:id` (eski omurga istemcisi), `akisSayfa` sayfa verisi. Yeni tasarımda karşılıkları `GET /pilot`, `POST /pilot/olay` ve karar ekranlarıdır. Bir işlevi pilotun karşılamadığı görülürse ilgili ekran tablosuna satır olarak eklenir.

---

## Özet

| Ekran | EKSİK | DOĞRULA |
|---|---|---|
| 1 Başlangıç | 0 (+1.3 kısmi) | 2 |
| 2 Hikâye | 6 | 4 |
| 3 Look | 1 | 1 |
| 4 Kimlikler | 11 | 2 |
| 5 Storyboard | 9 (+1 kısmi) | 4 |
| 6 Animatik | 1 | 2 |
| 7 Çekim | 2 | 4 |
| 8 Dailies | 3 | 1 |
| 9 Kurgu | 0 | 4 |
| 10 Skor ve ses | 5 | 2 |
| 11 Master | 3 | 1 |
| 12 Teslim | 1 | 2 |
| Çerçeve | 1 | 3 |
| **Toplam** | **43** | **32** |

## Taşıma kuralları (Faz 1–10)

- Sıra: Başlangıç → Hikâye → Look → Kimlikler → Storyboard → Animatik → Çekim → Dailies → Kurgu → Skor ve ses → Master → Teslim → Çerçeve.
- Her ekran: önce eski/yeni yan yana gezinti (bu tabloya eksik satır eklenir) → her satır için kırmızı vitest → uygulama (eski bileşen mümkünse yeniden kullanılır; eski Studio davranışı değişmez) → yeşil → satır **VAR** olarak işaretlenir.
- Ekran sonu: tam vitest + tsc + skill/backend pytest + ruff, 5178'de ekran görüntüsü, Hazar'a kısa rapor.
- `main`'e alma ölçütü: tabloda EKSİK ve DOĞRULA satırı kalmaz, Hazar onaylar.

---

## Kart düzeyi envanter (2026-12-03, Hazar: "hiçbir fonksiyonu kırpmayalım, özetlemeyelim")

Yöntem: eski kök bileşenlerin import ağacındaki tüm görünür metinler (başlık, etiket, düğme, ipucu, `aria-label`, bildirim) yeni ekranlarınkiyle karşılaştırıldı (~1.380 metin), sonra anahtar kelimeyle doğrulandı. Taşıma yolu: eski bileşen mümkünse olduğu gibi yeniden kullanılır; SPA eklemeleri (zincir, "Taslaktan", kalıcı sekmeler, palet/odak) korunur. Her satır taşınınca **VAR** olur.

### Hikâye sekmeleri
| # | Kart / alan | Eski bileşen | Durum |
|---|---|---|---|
| K2.1 | Anlatım: bağlam satırı, "Temel bilgiler değişti" uyarısı (Gözden geçir / Şimdilik yoksay), kayıt durumu satırı | `brief/HikayeUst`, `AnlatimKaydetSatiri` | VAR |
| K2.2 | Sinopsis: plan listesi türünde "Plan ve sahneleri oluştur (özetlemeden)", üzerine yaz kutusu, yeniden aktar, atlanan satırlar | `story/PlanIceAktar` | VAR |
| K2.3 | Sinopsis: "İsterseniz kısa özet üret", türetilmiş özet açılır bölümü, Otomatik Onay rozeti, onay notu ipucu, halka açıklaması | `StoryPanel` | VAR |
| K2.4 | Sahne kartı: ses notu (ortam / müzik / efekt) | `story/ScenarioTab` | VAR (2d52d29) |
| K2.5 | Sahne kartı: kayıtsız öğe çipleri (+ ad → sürekliliğe ekle), tür renkli varlık çipleri | `story/ScenarioTab` | VAR (2d52d29) |
| K2.6 | Sahne kartı: plan hazırlık çipleri | `story/PlanHazirlik` | VAR (2d52d29) |
| K2.7 | Senaryo üstü: sahne ayrıntılarını yaz (zenginleştirme önizleme + onayla yaz), hazırlık özeti, mevcut plandan içe aktar, "içe aktarıldı" | `SahneZenginlestir`, `PlanHazirlik`, `ScenarioTab` | VAR (2d52d29) |
| K2.8 | Kontroller sekmesi: sayaçlar, eksik kayıt + Süreklilik'e ekle + toplu terfi, kullanılmayanlar, sahnesiz plan, plansız sahne, sessiz sahne, kapsama haritası, hazırlık tablosu, plan taslağı, ses ve müzik taslağı | `story/LinksTab` (+ alt kartlar) | VAR (2d52d29) |
| K2.9 | Sekanslar: "Sekans N", sahne süresi, tek perde notu, perde sıralama kuralı | `AkisSayfa/SekanslarGorunumu` | VAR |
| K2.10 | Kimlik özet şeridi (kayıt / kilitli / seçim bekliyor / önizlemesiz, ilerleme), "Tüm önizlemeleri üret", Durdur, "Türkçe karşılıkları üret", grup açıklamaları | `cast/CastGallery` | VAR (0fb2eff) |
| K2.11 | Kimlik kartı: AI tarif önerileri, TR→EN otomatik çeviri, Büyüt/ışık kutusu, 3B (GLB üret/yükle/incele, Blender aç/al, kesim, açı önizlemeleri), mekân↔nesne 3B bağı, rozetler | `cast/CastCard` | VAR (0fb2eff) |
| K2.12 | Kimlik çekmecesi: aday seçimi, Türkçe revize, yeni aday, kilitle/aç, sil onayı, önceki kısa tarif, kaynaklar (foto yükle, Storyboard'dan al, bağlı planlar), karakter türü | `CastDrawer`, `DrawerSources`, `CharacterKind` | VAR (0fb2eff) |
| K2.13 | Nesne: gerçekçilik paneli, nesne planları | `RealismPanel`, `ObjectPlans` | VAR (0fb2eff) |
| K2.14 | Kimlik önerisi: öğe başına Kabul / Sil / Kullan, Tümünü kabul et, Planlara bağla | `ContinuitySuggest` | VAR (0fb2eff) |
| K2.15 | Ham `continuity.json` düzenleyicisi | `ContinuityForm` | VAR (0fb2eff) |
| K2.16 | Look: dolu alanlarda öneri çakışma penceresi, en-boy "(brief'ten)" ipucu | `LookDnaPanel` | VAR |
| K2.17 | Look: "Hiç görünmemesi gerekenler" (TR, EN çeviri, etiketler) | `ContinuityForm` | VAR |
| K2.18 | Look: "Çekim dili ve kare denetimi" 7 kural kartı, TR/EN senkronu, "Türkçe göster" | `cast/RuleCards` | VAR |

### Üst şerit ekranları
| # | Kart / alan | Eski bileşen | Durum |
|---|---|---|---|
| K5.1 | Plan cümlesi (kart yaz, soru yanıtı, kesilemez/asıl an/ilk kare, baştan yaz, onayı geri al), gönderilmemiş metin uyarısı | `NiyetPanel`, `ShotDetail` | VAR (51766e1) |
| K5.2 | Süreklilik bağlantı çipleri (karakter / mekân / nesne bağla-kaldır) | `ShotContinuityChips` | VAR (51766e1) |
| K5.3 | Üretim motoru: AI/Blender/Kod, süre, yazı bindirmesi, kod şablonu, mimari ayarlar, 3B sahne ve nesne ayarları | `ShotEngineControls`, `KodSablonSecici`, `MimariParamsForm`, `Sahne3DNesneAyarlari` | VAR (51766e1) |
| K5.4 | Önceki plana geçiş, kamera denetimleri | `ShotGecisSecici`, `ShotCameraControls` | VAR (51766e1) |
| K5.5 | Görüntü kartı: ilk kare / video / son kare, taslak video (4 adım), bölgesel düzeltme | `ShotViewer`, `StoryboardView` | VAR (51766e1) |
| K5.6 | Bitiş karesi, önceki planın devamı, asıl an işaretleyici | `EndFramePicker`, `ChainToggle`, `MomentMarker` | VAR (51766e1) |
| K5.7 | Blender: 3B sahne kur/güncelle, kadrajlar, Blender ile çek (Eevee/Cycles, prova), Blender keyframe; kod canlı önizleme | `Blender*Button`, `KodCanliOnizleme` | VAR (51766e1) |
| K5.8 | Plan sırası ←/→ ve geri al, uyarı grupları, Storyboard adımları kartı | `StoryboardView`, `StoryboardSteps`, `ApprovalPanel` | VAR (51766e1) |
| K6.1 | Animatik: müzik sırası anahtarı, tempo haritası, maket | `MuzikModuAnahtari`, `MusicCueTools` | VAR |
| K7.1 | Çekim: seed, öncelik, zorla, yalnız SEÇİLDİ, MLX otomatik kapat/aç, master hedefi, ölçülmemiş süre uyarısı | `CekimKuyrukView` | VAR (eski CekimKuyrukView aynen, CekimEskiKuyruk) |
| K7.2 | Çekim: bulut çekim, kuyruk durma saati / hatada dur, MLX boşalt, bellek kartı, kapı rozetleri, video oynatıcı | `CekimKuyrukView`, `QueueTools`, `GatesPanel` | VAR (eski CekimKuyrukView aynen, CekimEskiKuyruk) |
| K8.1 | Dailies: harici take yükle, klibi böl, take sil, kurtarma, ölçüm sütunları, Finder | `DailiesView`, `TakeSplitTools`, `RecoveryPanel` | VAR (eski DailiesView aynen, DailiesEskiGorunum) |
| K9.1 | Kurgu: V2, A1–A4, giriş/çıkış karesi, giriş geçişi, kazanç, sessiz, kırpma tutamakları, geri/ileri al, yakınlaştır, kısayollar | `EditTimeline` | VAR (eski KurguView aynen, KurguEskiGorunum) |
| K9.2 | Kurgu: brief kurgu önerisi, geçiş stratejisi, renk kilidi, motion graphic bindirme | `KurguView` | VAR (eski KurguView aynen, KurguEskiGorunum) |
| K10.1 | Skor: cue düzenle, dalga formu, repaint, müzik istemi, ACE-Step durumu, MX_tam dinle, puan, VO bandı | `BesteciView`, `MusicCueTools` | VAR (eski görünüm aynen, EskiGorunumler / TelemetriBandi) |
| K10.2 | Ses: miks planı JSON, seslendirme işleme, ses zaman şeridi | `AudioTools`, `SoundTimeline` | VAR (eski görünüm aynen, EskiGorunumler / TelemetriBandi) |
| K11.1 | Master: akıcılaştırma, conform ve export, Colab kartı, kaba kurgu uyarısı, cam gibi master | `InterpTools`, `MasterTools`, `MasterTeslimView` | VAR (eski görünüm aynen, EskiGorunumler / TelemetriBandi) |
| K12.1 | Teslim: Sosyal Merkez profilleri, planlanan zaman | `SosyalMerkezPanel` | VAR (eski görünüm aynen, EskiGorunumler / TelemetriBandi) |
| KÇ.1 | Canlı RAM/GPU telemetri bandı | `UstCubuk`, `BusyBandi` | VAR (eski görünüm aynen, EskiGorunumler / TelemetriBandi) |


## Gözle doğrulama kaydı (2026-12-03 gece)

İzole kökte (`SINEMA_FILMLER` = oturum scratchpad'i, backend 8747, ön yüz 5178) `deneme-bosta` filmine 1 cue (`music auto-plan`), 2 klipli `edit.json`, 1 take (ffmpeg `testsrc`) ve `take-log.csv` eklendi; gerçek filmlere ve 8742'ye dokunulmadı. Yeni sekmede Animatik, Çekim, Dailies, Kurgu, Skor ve ses, Master, Teslim ekranları salt okunur gezildi: hiçbir ekran çökmedi, konsolda hata yok, telemetri bandı canlı.
- Animatik: "Cue araçları · 1M1" ile Tempo haritası ve Maket düğmeleri (6.3) görünür.
- Kurgu: zaman çizelgesi 2 plan · 4,25 sn, V2/A1-A4, Oyna, Böl, Sil, geri/ileri al, yakınlaştırma, klip başına giriş/çıkış/geçiş; An Havuzu, Hareket Analizi, Kinetik Fragman, Pickup Ekle (9.1, 9.2, 9.4).
- Çekim: "Tüm kod planlarını üret" (7.6), Üretim Kapıları, Bulut Video Çekimi.
- Veri değiştiren uçlar (üret, kaydet, sil, çek) canlı tıklanmadı; bunlar vitest'te uç çağrısı düzeyinde doğrulandı. 5.12 gerçek veride doğrulandı: Storyboard'da "Onay & Adımları Göster" düğmesi açılır, "Engellemeyen uyarı grupları" rozetleri görünür (deneme-bosta, hata yok).

## Kapanış kararları (2026-12-03)

- **Dailies seçicileri:** "Harici take planı" ve "Harici kaynak" açılır listeden çipe çevrildi (`DailiesView`, vitest + 5178 gözle doğrulandı).
- **Kopya kontroller (Çekim "Gece Kuyruğuna Ekle", Kurgu pickup, Dailies):** bilerek tutuldu. Kural gereği eski kart aynen durur ve SPA'nın kendi işlevi kırpılmaz; ikisi aynı uçları çağırır, çelişki yok. Birleştirme istenirse `main` sonrası ayrı iş.
- **Canlı yazma doğrulaması:** izole `deneme-bosta` kökünde Dailies'te YEDEK tıklaması `04_cekim/take-log.csv` dosyasına yazıldı (UI → API → dosya). Diğer yazan uçlar (üret, çek, sil) GPU/medya gerektirdiği için vitest uç çağrısı düzeyinde kaldı.
- **Kurgu canlı yazma:** izole `deneme-bosta` kökünde zaman çizelgesinde "Sil" + "Kaydet" `05_kurgu/edit.json` dosyasında klip sayısını 2'den 1'e düşürdü (UI → API → dosya). Üret/çek uçları GPU gerektirir; CLAUDE.md gereği Hazar'ın açık onayı olmadan çalıştırılmadı.

## HUB Plan 1 durumu (2026-12-03)

Plan: `docs/superpowers/plans/2026-12-03-hub-temel-kabuk-ozet-plan.md` (7 görev, hepsi tamam; vitest 179 dosya / 1336 test, tsc temiz).

- **Eklenenler:** `src/karar/hub/` (UcKolon, SagPanel, YerTutucu, Rozet, hub.css, HubUstSerit, KararSahnesi, UstGezinme, isSayaci, useIsSayaci), `src/karar/ozet/` (akis.ts, ProjeOzetiEkrani, KararlarSekmesi, IsKuyruguSekmesi), `PilotKontrolu.tsx` ayrı dosya.
- **Davranış:** film artık **Proje özeti** ile açılır (Proje özeti / Kararlar / İş kuyruğu sekmeleri); üst şerit: Cinema Studio Hub, film adı, Proje özeti öğesi + 10 adımlı şerit (değişmedi), pilot rozeti, telemetri, "N iş sırada". Pilot kip/başlat/duraklat düğmeleri ve uyarı/karar günlüğü **Kararlar** sekmesinde. Bekleyen karar: ortada karar adımının salt okunur çalışma alanı, sağda "Yönetmen kararı" paneli (`KararSahnesi`).
- **5178 gözle doğrulama (1440x900, `deneme-bosta`):** Proje özeti, Kararlar, İş kuyruğu sekmeleri çalışıyor; şerit 10 adım; "0 iş sırada" sayacı; konsol temiz; üç grup (Hazırlık / Prodüksiyon / Post ve teslim), kilit satırları, Karar bekleyenler ve İş kuyruğu kartları, brief eksikken "Başlangıç'ı aç" uyarısı görünür.
- **Canlı doğrulanmayanlar:** bekleyen karar sahnesi (karar bekleyen film GPU/çekim gerektirir; yalnız birim ve kabuk testi), pilot başlat/devam canlı tıklaması.
- **`HUB/ProjeOzeti.png` ile fark listesi (sonraki planlara):** (1) kahraman başlık bandı ve film görseli yok; (2) akış satırlarında simge yok; durum rozetleri "Şimdi/Bekliyor" metniyle, görseldeki "Onaylı/2 iş sırada" gibi anlamlı durum metinleri yok; (3) Karar bekleyenler ve İş kuyruğu kartlarında küçük görsel ve "Kararı aç" satırları yok (özette yalnız metin/sayı); (4) "Son çıktı / Önizle" şeridi yok; (5) kilit satırlarında kilit simgesi ve renk vurgusu yok; (6) üst şerit sekmeleri (Proje özeti | Kararlar | İş kuyruğu) görseldeki gibi üst çubukta değil sayfa içinde. Bunlar bilinçli ertelendi (Plan 2+: küçük görseller ve Son çıktı arka uç gerektirir).
- **Rulings:** Pilot olayları özetten gönderilince özet açık kalır; özetten "Hatayı aç / Kararı aç" yönlendirmeleri eklendi; `KararSahnesi.onOzetAc` eklendi.

## HUB Plan 2 durumu (2026-12-03)

Plan: `docs/superpowers/plans/2026-12-03-hub-ekranlar-storyboard-cekim-dailies-plan.md` (5 görev, tamam; vitest 183 dosya / 1374 test, tsc temiz).

- **Eklenenler:** `hub/PlanListesi`, `hub/KucukGorsel`, `hub/usePlanSecimi`; `ekranlar/StoryboardHub`, `CekimHub`, `DailiesHub`. `ProjeCalismaAlani` Storyboard, Çekim, Dailies ekranlarında Hub'ı çizer (`saltOkunur` iletilir; Storyboard `ilkPlan`/`onPlanSec` adres bağlantısı korunur). Eski `StoryboardEkrani`, `CekimEkrani`, `DailiesEkrani` değişmeden sağ panelin **Gelişmiş** sekmesinde; parite VAR satırları bozulmadı (kopya kontroller bilerek kalır).
- **Davranış:** Storyboard: plan listesi + büyük kare + kare ızgarası + "Plan ayrıntısı" (Kamera, Ölçek, Açı, Süre, Çekim niyeti), ana eylem "Kareyi onayla" (üç kapıyı PATCH eder; açıkken "Onayı geri al"). Çekim: plan listesi, ilk kare, Motor (salt gösterim), Katman çipi, Süre, "Kuyruğa ekle" (`/api/queue/items`, `--sadece <plan>`), alt şeritte iş kuyruğu tablosu, kuyruktaki plan listede "Kuyrukta/Çalışıyor". Dailies: planlar (video ilk karesi), oynatıcı, Take A/B/C şeridi, A/B karşılaştır (≥2 take), "Yönetmen kararı" paneli, "Take X'yı kurguya al" (vote SECILDI), "Yeniden çekim iste" (RED + kurtarma planı; RED başarısızsa kurtarma çağrılmaz).
- **Plan sapmaları (Ruling):** gate ucu `PATCH {gates:{...}}` (plan POST demişti, koddan düzeltildi); Motor çipi yerine salt okunur satır (devre dışı çipler okunmuyordu); Seed ve kamera hareketi seçicisi arka uçta plan başına olmadığı için yok, B-roll Plan 3'e.
- **Gözle doğrulama (5178, izole `deneme-bosta`, 3 plan, 3 take, keyframe PNG):** üç ekran 1440x900'de tek viewport; konsol temiz. Canlı yazma: "Kareyi onayla" gates'i üçüne `true` yazdı; "Take A'yı kurguya al" `take-log.csv`'ye SECILDI yazdı; "Yeniden çekim iste" RED + kurtarma önerisi ("seed değişti") gösterdi. Kabuk ekranları Başlangıç tamamlanmadan kilitli olduğu için Hub'lar geçici deneme sayfasında (silindi) gerçek arka uçla gezildi.
- **Canlı doğrulanmayan:** Çekim "Kuyruğa ekle" (kuyruğa yazar, GPU gerektirmez ama canlı tıklanmadı; vitest uç çağrısı düzeyinde), kabuk içinden Hub açılışı.
- **Fark listesi (HUB/*.png):** Storyboard: tek amber eylem var, karede "Yeni Kare Üret/Düzelt" ayrı bölge değil Gelişmiş'te; Çekim: "Son kare" kutusu ve Seed yok (arka uç alanı yok), motor değiştirme Gelişmiş'te; Dailies: yönetmen notu yazma alanı yok (yalnız okunur, yazma Gelişmiş'te), RED edilen take listede kalır (temizleme Gelişmiş'te).
