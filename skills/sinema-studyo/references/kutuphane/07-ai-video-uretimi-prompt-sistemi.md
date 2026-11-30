# 🤖 AI Video Üretimi — Prompt Yazımı ve Süreklilik Sistemi

> **Kaynak**: CAPP Pipeline Skill + Video Editing Skill + Endüstri standartları

---

## 1. AI Video Üretiminin Temel Felsefesi

> **Anlatı önce gelir. Her görüntünün dramatik bir görevi var.**  
> **Her prompt bir süreklilik sistemine aittir.**

### Temel İlkeler

1. **Tek baskın aksiyon**: Bir prompt = bir dominant eylem → bileşik eylemler model hatasına yol açar
2. **Süreklilik önce**: Kimlik, kostüm, çevre, zaman, bakış yönü korunmalı
3. **Kısa klipler + plan**: AI klipleri kısa tut, handle (geçiş payı), cutaway ve recovery shot planla
4. **Minimal diff iterasyon**: Hata olan katmanı düzelt → her şeyi yeniden tasarlama
5. **Referans strateji**: Her shot için onaylı referans frame veya prior shot belirle
6. **İngilizce prompt**: Açıklamalar kullanıcı dilinde, promptlar HER ZAMAN İngilizce

---

## 2. AI Video Motoru Seçimi

### AI Video Motorları — tarihsel çalışma snapshot'ı (2024-2025)

> **Uyarı:** Bu tablo Ağustos 2026 için güncel capability veya fiyat sözleşmesi değildir.
> Model adı, API erişimi, süre, çözünürlük, seed, ses, cancel ve fiyat bilgileri çağrıdan önce
> resmî sağlayıcı dokümanından tarih damgasıyla doğrulanmalıdır. Ürün kodu bu tabloya göre
> provider davranışı varsaymamalıdır.

| Motor | Güçlü Yönler | Zayıf Yönler | Ideal Kullanım |
|---|---|---|---|
| **Runway Gen-4** | Karakter tutarlılığı | Pahalı | Drama, karakter ağırlıklı |
| **Sora (OpenAI)** | Fizik simülasyonu | Kısıtlı erişim | Gerçekçi hareket |
| **Kling AI** | Uzun klip (2 dk+) | Karakter drift | Uzun sekanslar |
| **Luma Dream Machine** | Hızlı üretim | Tutarsızlık | Hızlı prototip |
| **Pika Labs** | Fotodan video | Sınırlı hareket | Statik-to-motion |
| **Wan (Alibaba)** | Açık kaynak | Teknik gereksinim | Local deployment |
| **Veo 2 (Google)** | Yüksek kalite | Kısıtlı erişim | Premium prodüksiyon |
| **fal.ai** | API, çok model | Kalite varyasyon | Programatik üretim |

---

## 3. Prompt Yapısı — Standart Format

### Temel Prompt Şablonu

```
[KARAKTER LOCK] [AKSIYON] [MEKAN LOCK] [KAMERA] [IŞIK] [ATMOSFER] [TEKNIK]
```

### Tam Örnek Prompt
```
A 30-year-old woman with short dark hair, wearing a weathered brown leather 
jacket and dark jeans, slowly turns toward the camera with a look of 
desperate resolve. Rain-soaked Tokyo alleyway, neon signs reflecting on 
wet cobblestones, midnight. Camera: medium close-up (MCU), slight handheld 
drift, eye-level. Lighting: motivated blue-cyan neon from screen-left, 
deep shadows on screen-right. Cinematic, 35mm film grain, anamorphic bokeh, 
16:9, 24fps, 6 seconds.
```

### Prompt Anatomisi

| Bölüm | İçerik | Neden Önemli |
|---|---|---|
| **Karakter Lock** | Yaş, saç, kostüm, fiziksel özellik | Süreklilik sağlar |
| **Aksiyon** | Tek, net eylem | Model hatasını önler |
| **Mekan Lock** | Yer, mimari, zemin, hava | Süreklilik sağlar |
| **Kamera** | Shot type, açı, hareket | Sinematik dil |
| **Işık** | Kaynak, yön, renk, yoğunluk | Mood ve süreklilik |
| **Atmosfer** | Sis, yağmur, duman, partikül | Derinlik ve his |
| **Teknik** | Film grain, bokeh, aspect ratio, fps | Görsel stil |

---

## 4. Süreklilik Kilitleri (Continuity Locks)

### Karakter Kimlik Kilidi (Character Identity Lock)

```markdown
CHARACTER LOCK — [Karakter Adı]
Age: 28-32
Hair: Short, dark brown, slightly wavy, often pushed behind left ear
Eyes: Dark brown
Build: Medium height, lean
Wardrobe: Worn dark brown leather jacket (no hood), black jeans, 
          white sneakers (scuffed left toe)
Anchor: Small scar above left eyebrow
Dominant Hand: Right
Voice/Vibe: Calm but intense
```

### Mekan Kilidi (Location Lock)

```markdown
LOCATION LOCK — Tokyo Alleyway
Architecture: Narrow 3m-wide alley, concrete walls, exposed pipes
Surfaces: Wet cobblestone floor, rain puddles
Lighting Sources: Neon signs (blue-cyan from left), vending machine (yellow-right)
Weather: Heavy rain, steam from grate
Time: Midnight (very dark ambient)
Scale Reference: Fire hydrant at left corner
```

### Çekim Teknik Kilidi (Capture Lock)

```markdown
CAPTURE LOCK
Camera Family: ARRI ALEXA-style digital cinema
Lens: Anamorphic, 40-50mm equivalent
Aspect Ratio: 2.39:1 (Scope)
Grain: Fine 35mm grain, moderate
Color: Desaturated with teal/cyan highlights, warm skin tones
Shutter Feel: 180° shutter blur (slight motion blur on action)
Grade: High contrast, dark shadows, slight underexposed
```

### Yön Kilidi (Direction Lock)

```markdown
DIRECTION LOCK — Scene 12
Screen Direction: Character moves LEFT to RIGHT throughout scene
Eye Line: Character looks screen-RIGHT (toward alley exit)
Dominant Hand: RIGHT (weapon always in right hand)
Props: Briefcase in LEFT hand, always
Geography: Alley entrance at screen-left, exit at screen-right
```

---

## 5. Çekim Üretim Planı

### Üretim Sırası Prensibi

```
1. Geniş/Master shot → önce üret (referans oluşturur)
2. Medium shot      → master ile tutarlı karakter/mekan
3. Close-up         → master'dan karakter lock al
4. Insert shot      → bağımsız nesne detayı
5. Recovery shot    → silüet, over-shoulder, atmosfer
```

### Her Çekim İçin Yanıt Ver

```
Purpose  → Neden bu çekim var?
Emotion  → Seyirci ne hissedecek?
Info     → Hangi yeni anlatı bilgisi iletiliyor?
Comp     → Bu boyut ve açı neden?
Lens     → Bu focal length neden?
Move     → Kamera neden statik/hareketli?
Duration → Neden bu süre?
Cut      → Öncesi ve sonrası ne, kesme neden çalışır?
```

---

## 6. Recovery Çekim Stratejisi

### Recovery Shot Türleri

| Tür | Kullanım | Süreklilik Gereksinimi |
|---|---|---|
| **Silhouette** | Karakter tanımlanamaz → body shape yeterli | Düşük |
| **Over-Shoulder** | Karakter arkadan → face gizli | Orta |
| **Reaction Shot** | Başka karakter tepkisi → ana karakter yok | Düşük |
| **Insert Shot** | Nesne, el, detay → genel shot yerine | Yok |
| **Atmosphere** | Çevre, hava, arka plan → geçiş için | Düşük |
| **Point of View** | Karakterin bakış açısı → subjektif | Orta |

### Recovery Shot Örnekleri

```
// Ana shot başarısız olursa:
RECOVERY_PROMPT = "Rain-soaked cobblestone alley, neon reflections 
in puddles, silhouette of a figure walking away screen-right. 
Midnight Tokyo. Wide angle, static, 35mm grain. 6 seconds."
```

---

## 7. Negatif Kısıtlamalar (Negative Constraints)

### Yaygın AI Video Hataları ve Önleme

| Hata | Negatif Constraint |
|---|---|
| Ekstra el/parmak | "no extra limbs, natural hand proportions" |
| Yüz deformasyonu | "consistent facial features throughout" |
| Kostüm değişimi | "same clothing as described, no wardrobe changes" |
| Karakter drift | "maintain consistent character appearance" |
| Gerçekçi olmayan fizik | "realistic physics, natural movement" |
| Çerçeve içi metin | "no text overlays, no subtitles" |
| Abartılı renk | "natural color grading, no oversaturation" |
| Şiddet/uygunsuz | "no graphic violence, safe content" |

---

## 8. Model Failure Kurtarma Protokolü

### Hata Teşhisi Önceliği

```
1. Karakter tutarsızlığı     → Character Lock'u sıkılaştır
2. Mekan tutarsızlığı        → Location Lock'a daha fazla detay
3. Fizik/hareket hatası      → Aksiyon basitleştir
4. Renk/grade hatası         → Capture Lock'a stil referansı ekle
5. Süre problemi             → Klibi iki shot'a böl
6. Bileşik hareket başarısız → Tek aksiyona indir
```

### Iteration Protokolü (Minimal Diff)

```
HATA TANI → Sadece başarısız katmanı değiştir
           → Başarılı elementleri kopyala (CTRL+C prompt)
           → Bir parametreyi değiştir, yeniden dene
           → Değişiklik etkisini izole et
           → 3 denemede çözülmezse recovery shot kullan
```

---

## 9. Editing Entegrasyonu

### Klip Gereksinimleri

```
Handle (geçiş payı): Her klibin başına ve sonuna +0.5-1sn ekle
Minimum klip süresi: 2 saniye (stabil görüntü için)
Maksimum önerilen: 8-10 saniye (model kalitesi düşer)
Format:       MP4/MOV, H.264 veya ProRes
Çözünürlük:   1080p minimum, 4K önerilen
FPS:          Proje FPS ile eşleşmeli (24/25/30)
```

### Paper Edit

```
1. Tüm klipleri timeline'a at
2. Sıralama: anlatı akışına göre düzenle
3. Kesme noktaları: ses/hareket momentum'una göre
4. Recovery shot yerleştir: sorunlu geçişlere
5. Sound bridge: görsel süreksizliği ses ile kapat
```

---

## 10. AI Prompt Kütüphanesi — Stil Referansları

### Film Tarzı Stil Promptları

```
NOIR STYLE:
"high contrast black and white, deep shadows, venetian blind light 
patterns, cigarette smoke atmosphere, 1940s film noir, 
expressionist angles"

BLADE RUNNER STYLE:
"retrofuturistic dystopia, heavy rain, neon advertisements, 
dense urban fog, cold blue-orange contrast, 
anamorphic lens flares, Roger Deakins-inspired"

WONG KAR-WAI STYLE:
"warm golden practical lights, shallow depth of field, 
slightly overexposed skin tones, 
slow motion with step printing effect, 
intimate and lonely urban atmosphere"

DOGME 95 / NATURALISTIC:
"handheld verité style, natural available light only, 
no artificial lighting, documentary intimacy, 
slightly underexposed, high film grain"

KUBRICK SYMMETRY:
"perfect one-point perspective, symmetric composition, 
dolly zoom effect, clinical cold lighting, 
institutional or brutalist setting"
```

### Yaşayan sanatçı ve eser adı kullanımı

Yönetmen veya korunan eser adını doğrudan taklit komutu olarak kullanmak yerine gözlenebilir
görsel nitelikleri yazmak tercih edilmelidir: kompozisyon, lens, ışık yönü, kamera ritmi,
renk ilişkisi ve materyal dokusu. Bu yaklaşım hem yaratıcı niyeti daha denetlenebilir yapar hem
de sağlayıcı politikasına ve hak durumuna bağlı sürprizleri azaltır.

---

## 11. Saha Örüntüleri — Hipotez, Evrensel Kural Değil

21 Ağustos 2026'da incelenen Higgsfield `HELL GRIND` vaka metni ve NYFA Cinematic AI program
içerikleri aşağıdaki pratik örüntüleri önerir. Bunlar sağlayıcıya özgü, kendi beyanına dayanan
deneyimlerdir; MovieStudio'da ancak proje/model bazlı benchmark sonrasında varsayılan olabilir.

### Asset kimliği ve durumları

- Karakter, mekân ve prop için açıklama ile referans görseli birlikte sakla.
- Islak, yaralı, farklı kostümlü veya farklı zaman/ışık koşulundaki hâlleri aynı açıklamada
  karıştırmak yerine ayrı **asset state** olarak yönet.
- Referansın rolünü açık yaz: karakter kimliği, mekân dokusu, kompozisyon, başlangıç frame'i
  veya renk referansı. Sağlayıcının rolü kendiliğinden doğru çıkarmasını bekleme.
- Asset'i kilitlemeden önce farklı poz, ışık ve birlikte görünme koşullarında stres testi yap;
  test sayısı ve başarı ölçütü model/proje profilinde tutulmalıdır.

### Mekân ve coğrafya

- Mekân referansını yalnız güzel bir cephe olarak değil, gelecekteki kamera açılarını taşıyan
  uzamsal bir kaynak olarak tasarla.
- Sahnede değişmeyen bir `GEO SPATIAL LAYOUT` tut: landmark'lar, frame-left/right ilişkileri,
  yaklaşık mesafeler, kamera tarafı ve eksen.
- Mekân referansının rolü “doku ve alan” ise kompozisyonu veya başlangıç frame'ini miras
  almaması açıkça belirtilmelidir.

### Performans ve prompt davranışı

- Duygu etiketinden önce gözlenebilir davranış yaz: nefes, bakış, kas gerilimi, el işi,
  ritim ve shot boyunca değişen fiziksel olay.
- Diyalog yalnız ses/diyalog alanında tutulmalı; aksiyon zamanlamasıyla karıştırılmamalıdır.
- Bir beat'e aşırı çok olay yüklenirse promptu uzatmak yerine shot'ı sadeleştir veya böl.
- “İlk saniye her zaman wide” gibi sağlayıcı taktikleri evrensel lint kuralı yapılmamalı;
  proje testinde yarar sağlıyorsa profile özgü öneriye dönüşmelidir.

### İterasyon kanıtı

Her deneme en az şu kayıtları taşımalıdır:

- yaratıcı shot sürümü ve derlenmiş prompt sürümü,
- kullanılan asset state/referans rolleri,
- model revision ve adapter sürümü,
- yalnızca değişen alanların özeti,
- sonuç verdict'i ve başarısızlık sınıfı,
- gerçek maliyet veya yerel kaynak tüketimi,
- başlangıç/orta/son frame yanında **oynatılmış insan kabulü**.

Dosyanın oluşması veya üç karenin iyi görünmesi hareket, dudak, ses, fizik ve süreklilik
kabulü değildir.

### Hak ve provenance

Gerçek kişi yüzü/sesi, lisanslı asset veya harici referans kullanılıyorsa kaynak, izin kapsamı,
kullanım amacı, sağlayıcı ve doğrulama tarihi kaydedilmelidir. Sistem hukuki karar vermez;
eksik kanıtı görünür kılar ve üretim öncesi onay ister.
