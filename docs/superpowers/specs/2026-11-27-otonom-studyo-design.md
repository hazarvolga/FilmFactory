# Tasarım Belgesi: FilmFactory Otonom Stüdyo ("Tek Tık Onayla → İleri" + 3 Duraklı Pilot)

**Tarih:** 2026-11-27  
**Durum:** Onay Bekliyor  
**Seçilen Yaklaşım:** Yaklaşım A — Çift Modlu Otonom Stüdyo (Her sekmede sabit *"Onayla → İleri / İncele"* çubuğu + 3 Duraklı Tek-Tuş *"AI ile Üret"*)

---

## 1. Amaç ve Neden?
FilmFactory GUI bugün 10 aşamanın tamamını destekleyen güçlü bir üretim hattına sahip (`573` test, `AI ile üret` + `Kodla üret`, Motion Graphic overlay bindirme, `-14 LUFS` 1080p/4K master). Ancak mevcut akış **parçalı bir komut paneli** gibi çalışıyor: kullanıcı her sekmede elle form doldurmak, onay notu yazmak, önizleme tetiklemek ve sonraki sekmeye geçmek zorunda.

**Kuzey Yıldızı Hedefi:**  
Kullanıcı yalnızca Brief'i verdiğinde, sistem **1'den 10'a kadar her aşamada en iyi önerisini önizlemesiyle birlikte hazır olarak önüne koyar**. Kullanıcı isterse her aşamada durup sonucu inceler ve müdahale eder (*açık kapı*); hiç müdahale etmeden yalnızca **"Onayla → İleri"** dese bile tek bir kırılma yaşamadan yayın-hazır **1080p/4K `-14 LUFS` Master** elde eder.

---

## 2. Hedefler, Kapsam Dışı ve Anti-Hedefler

### Hedefler
- **Sıfır sürtünmeli varsayılan akış:** Her sekmede "boş ekran" yerine "hazır öneri + önizleme + tek tık Onayla → İleri".
- **Açık inceleme kapısı:** Kullanıcı istediği an **"Durdur / İncele"** diyerek çıktıyı inceleyebilir, beğenmediği kare/müzik/take'i elle değiştirebilir ve kaldığı yerden pilotu devam ettirebilir.
- **Tek kaynak (`sinema.py oto`):** Tüm orkestrasyon `skills/sinema-studyo/scripts/oto.py` içindedir; GUI yalnızca bu komutun görsel arayüzüdür (paralel mantık yok).
- **Güvenlik ve şeffaflık:** Otomatik onaylar `kaynak: "otomatik"` etiketiyle kaydedilir (yönetmen sözü taklit edilmez); **MiniMax H3 lisans beyanı asla otomatik verilmez**; 48 GB RAM (`MLX-Serve` ↔ `sd-cli`) otomatik yönetilir.

### Kapsam Dışı (Bu Tasarımda Yok)
- Yeni bir video/görsel/müzik üretim modeli eklemek.
- Bulut ödeme/faturalama entegrasyonu (`Veo` vb. — yol haritasında ayrı aşama).
- Mevcut `Filmler/amat`, `sektor-09`, `yagmurlu-sabah` projelerinin veri yapısını bozmak.

### Anti-Hedefler (Teknik Olarak Çalışsa Bile Başarısızlık Sayılır)
- Kullanıcının onayı/gözü olmadan 40–80 dakikalık GPU H3 çekimini sessizce başlatmak.
- Yönetmenin onay notunu ajan tarafından uydurulmuş gibi göstermek (`kaynak: "yonetmen"` sahteciliği).
- Sekme değiştirince çalışan önizleme/üretim kuyruğunun yarıda kopması.

---

## 3. Değerlendirilen Yaklaşımlar ve Seçim

| Yaklaşım | Özet | Artı / Eksi | Karar |
| :--- | :--- | :--- | :---: |
| **Yaklaşım A (Çift Modlu Otonom Stüdyo)** | Her sekmede sabit *"Öneri Hazır · Onayla ve İleri / İncele"* çubuğu + Brief'te 3 Duraklı *"AI ile Üret"* pilotu (`Durak 1` Ön-prodüksiyon · `Durak 2` Müzik/Çekim/Kurgu · `Durak 3` Master/Lisans). | Hem tek-tuş hızı hem her aşamada inceleme/müdahale açık kapısı; yanlış kare/müzikte boşa GPU yanmaz. | **✅ Seçildi** |
| **Yaklaşım B (Saf Kara Kutu)** | Brief'ten 1080p Master'a hiç durmadan tek tıkla yürür; sekmeler arası rehber çubuğu yok. | 2. aşamada yanlış bir görsel veya 4. aşamada yanlış müzik çıkarsa 40–80 dk boşa GPU harcar. | ❌ Elendi |

---

## 4. Sistem Mimarisi

### 4.1. Durum Makinesi: `skills/sinema-studyo/scripts/oto.py` (`sinema.py oto`)
- **Durum dosyası:** `<film>/oto.json` (her adım yinelenebilir / idempotent, hata veya kapıda güvenle durup kaldığı yerden devam eder).
- **Alt komutlar:**
  - `sinema.py oto durum <film> [--json]` — Hangi aşamada olunduğunu, sıradaki önerilen adımı, hazır önizlemeleri ve durak durumunu döner.
  - `sinema.py oto baslat <film> [--durak 1|2|3] [--dry-run] [--json]` — Seçilen durağa kadar tüm adımları mevcut `sinema.py` komutlarını çağırarak sırayla yürütür.
  - `sinema.py oto adim <film> [--onayla] [--not "..."] [--json]` — Yalnızca **mevcut aşamayı** onaylar ve **bir sonraki aşamanın öneri + önizlemesini** hazırlayıp durur (*"Onayla → İleri"* düğmesinin arkayüzü!).
  - `sinema.py oto durdur <film>` — Aktif pilotu geçerli alt-adım bittiğinde güvenle durdurur (`durum: "duraklatildi"`).
  - `sinema.py oto devam <film>` — Kullanıcının elle müdahalesinden sonra kaldığı adımdan devam eder.

### 4.2. Onay Kaynağı Ayrımı (`onaylar.json` & `hikaye.json`)
- Her onay kaydına isteğe bağlı `kaynak: "yonetmen" | "otomatik"` alanı eklenir (eski kayıtlar varsayılan `"yonetmen"` okunur, %100 geriye dönük uyumlu).
- Yalnızca kullanıcı tarafından başlatılan `sinema.py oto` komutu `kaynak: "otomatik"` yazar.
- GUI (`ApprovalPanel.tsx`, `StoryPanel.tsx`) `kaynak: "otomatik"` olan onayları belirgin bir **`Otomatik Onay`** rozetiyle gösterir; yönetmen istediği an kendi notuyla üzerine yazıp **`Yönetmen Onayı`** yapabilir.
- **Kırmızı Çizgi:** `h3_lisans_kabul` (MiniMax H3 lisans/bölge beyanı) pilot tarafından **asla** otomatik onaylanmaz; Durak 2'de eksikse pilot durur ve kullanıcıdan tek tık onay ister.

### 4.3. 10 Aşamalık Öneri + Önizleme Sözleşmesi

| Durak | Aşama | Pilotun Otomatik Hazırladığı Öneri & Önizleme | Kullanıcının İnceleyip Müdahale Edebileceği Yer |
| :---: | :--- | :--- | :--- |
| **Durak 1** *(H3 GPU yok, ~2–3 dk)* | **1. Brief & Hikâye** | Brief doldur + otomatik `brief.md` kaydı → Sinopsis → Senaryo (sahne + ayrıntı) → `plan-taslagi` + `ses-taslagi` + `cue_sheet` uygula. | Brief, Sinopsis veya herhangi bir sahneyi düzenleme / yeniden yazma. |
| **Durak 1** | **2. Görsel Süreklilik** | Karakter, Mekân, **Nesne (`objects`)** ve Saat önerisi → backend kuyruğunda FLUX önizlemeleri → ilk temiz adayı `kaynak: otomatik` olarak ön-kilitleme + planlara bağlama. | Çekmeceden başka aday seçme, Türkçe notla revize veya gerçek fotoğraf yükleme. |
| **Durak 1** | **3. Niyet & Storyboard** | `senaryo.json` → otomatik `niyet` kartları + `AI`/`Kod` motor önerisi → kilitli referanslarla toplu Keyframe (`gorsel kare`) + `kod` planları için HTML önizleme → `storyboard tahta` + animatik. | Herhangi bir planı `AI` ↔ `Kod` değiştirme, bölgesel düzeltme, kare yenileme. |
| **Durak 2** *(GPU / Müzik — başlangıçta süre & H3 lisans onayı)* | **4. Müzik & 5. Ses** | Brief'ten `score_plan.json` + `cue_sheet.json` → 2–3 ACE-Step adayı + otomatik QC → en yüksek QC puanlı adayı ön-seçim (`aday_s<seed>.wav`). | Adayları dinleyip başka aday seçme, BPM/tarz/prompt değiştirip yeniden üretme. |
| **Durak 2** | **6. Çekim (`AI` + `Kod`)** | `MLX-Serve` otomatik bellek boşaltma → `Kod` planlarını + şeffaf overlay'leri (`kod --overlay`) saniyeler içinde üretme → `AI` planlarını onaylı katmanda (`taslak`/`orta`/`kilit`) canlı adım akışıyla çekme. | Katman (`taslak`/`orta`/`kilit`) seçimi, belirli planı tekrar çekme, durdurma. |
| **Durak 2** | **7. Dailies & 8. Kurgu** | `dailies/recommend` ile her planın en iyi take'ini otomatik `SECILDI` önerme → `edit.json` otomatik klipler + seçili müzik + `klip_sesi_db: null` + overlay'lerle `Kaba Kurgu` üretme. | Dailies'te başka take seçme/silme, Kurgu'da overlay/ses ayarını değiştirme. |
| **Durak 3** *(Final Teslim)* | **9. 1080p/4K Master & 10. Lisans** | `1080p` veya `4K` (`LOOK=0`, `--loudnorm -14 LUFS`, Rec.709) master üretimi + otomatik QC + `LICENSE_REPORT.md` raporu. | Çözünürlük/codec seçimi, QC bulgularını ve lisans raporunu inceleme. |

### 4.4. GUI Katmanı (Minimum Sürtünme + Açık Kapı)
1. **Sabit Üst Rehber Çubuğu (`AutopilotBar.tsx` — `FilmWorkspace.tsx` içinde her sekmenin tepesinde):**
   - Sol: Mevcut aşama durumu (`"✨ Öneri hazır: 7 plan keyframe'i ve storyboard tahtası oluşturuldu"` veya `"⏳ Hazırlanıyor: Görsel Süreklilik önizlemeleri (2/4)..."`).
   - Sağ:
     - **`Onayla ve Sonraki Aşamaya Geç →`** *(birincil aksiyon: mevcut aşamayı onaylar, sıradaki sekmeye geçer, o aşamanın önerisi yoksa arka planda hemen üretir)*
     - **`Durdur / İncele`** *(pilot çalışırken anında duraklatıp kullanıcıya tam kontrol bırakır)*
2. **Brief Ekranında Tek Tuş Kartı:**
   - **`AI ile Üret (Durak 1: Storyboard'a Kadar)`** — GPU H3 yok, ~2–3 dk.
   - Durak 1 bitince kullanıcı Storyboard'u inceler ve tek tıkla **`Durak 2'ye Geç (Müzik + Çekim + Kurgu)`** (süre + H3 lisans özetiyle) veya **`Elle Devam Et`** seçer.
3. **Global İş Olay Veriyolu (`App.tsx`):**
   - Arka plan işleri sekme değişince kopmaz; herhangi bir iş bitince `FilmWorkspace` aşama noktaları, `AutopilotBar` ve aktif sekme otomatik yenilenir.

---

## 5. Uygulama Fazları (Kilometre Taşları)

- **Kilometre Taşı 1 (Temel + Durak 1 — `HANDOFF.md` §1A ile birebir uyumlu):**
  1. `onaylar.json` + `hikaye.json` `kaynak` alanı ve belge istisnaları (`SKILL.md`, `hikaye-akisi.md`, `CLAUDE.md`).
  2. `skills/sinema-studyo/scripts/oto.py` + `sinema.py oto` (`baslat`, `durum`, `adim`, `durdur`, `devam`, `--dry-run`, `--durak 1`, sahte çalıştırıcıyla tam birim testleri).
  3. Backend `/api/projects/{slug}/oto/*` uçları + global iş yenileme veriyolu.
  4. Frontend `AutopilotBar.tsx` + Brief'te `"AI ile Üret (Durak 1)"` + `"Otomatik Onay"` rozeti.
- **Kilometre Taşı 2 (Durak 2 & Durak 3 — Tam 10 Aşama Otonom Stüdyo):**
  1. `oto.py` içine `--durak 2` (Müzik oto-plan + aday + QC seçim → `MLX-Serve` boşaltma → Çekim H3/Kod/Overlay → Dailies oto-seçim → Kurgu) ve `--durak 3` (1080p/4K `-14 LUFS` Master + QC + Lisans).
  2. `AutopilotBar` üzerinde Durak 2 süre/H3 lisans onay kartı ve Durak 3 tek tık teslim.
  3. Uçtan uca gerçek test filmi üzerinde sıfırdan "Brief → Onayla → İleri → 1080p Master" doğrulaması.
