# 🔊 Film Ses Tasarımı ve İşitsel Anlatım

> **Kaynak**: Kapsamlı Sinema Ve Film Rehberi.docx + FilmSound.org + Pixflow + Fiveable

---

## 1. Ses Tasarımının Temel Felsefesi

> **Ses, görüntüyü tamamlayan dekoratif bir unsur değildir.**  
> Ses; çerçevenin **dışındaki dünyayı** inşa eder, seyircinin **bilinçaltına** doğrudan nüfuz eder  
> ve görselin **anlamını** kökten değiştirebilir.

### Ses'in Temel Fonksiyonları
1. **Mekansal gerçeklik** inşası (off-screen space)
2. **Dramatik vurgu** ve ritim
3. **Bilinçaltı yönlendirme** (psikolojik manipülasyon)
4. **Görsel-işitsel duygu birleşimi** (audio-visual synthesis)
5. **Sahne geçişlerini** köprüleme (sound bridge)

---

## 2. Ses Sınıflandırması: Diegetik vs Non-Diegetik

### Diegetik Ses (Diegetic Sound)
- **Tanım**: Kaynağı filmin fiziksel evreninde olan, karakterlerin duyabildiği sesler
- **Örnekler**:
  - Çalan bir telefon
  - Karakterin ayak sesleri
  - Sahnedeki bir arabadan müzik
  - Diyalog

**Diegetik ses türleri:**
```
On-screen diegetic:  Kaynağı görüntüde olan ses
Off-screen diegetic: Kaynağı görüntü dışında ama hikaye içinde
Internal diegetic:   Karakterin kendi zihninde duyduğu ses (iç ses)
```

### Non-Diegetik Ses (Non-Diegetic Sound)
- **Tanım**: Filmin hikaye dünyasının dışında yer alan, karakterlerin duymadığı sesler
- **Amaç**: Seyircinin algısını ve psikolojisini yönlendirmek
- **Örnekler**:
  - Film müziği (score/soundtrack)
  - Anlatıcı (narrator) sesi
  - Dramatik efektler

### Anempatik Ses
- **Tanım**: Ekrandaki dramatik eyleme **zıt** duygu yüklü müzik kullanımı
- **Etki**: İroni, soğukkanlılık, psikolojik tedirginlik
- **Örnek**: Kubrick'in *A Clockwork Orange*'ındaki şiddet sahnelerinde neşeli müzik

### Sound Bridge (Ses Köprüsü)
- Sonraki sahnenin sesinin önceki sahnede başlaması
- Geçişi yumuşatır veya kontrast yaratır
- Zaman atlamalarını birleştirir

---

## 3. Film Seti'nde Ses Kaydı (Production Sound)

### Mikrofon Türleri

| Mikrofon | Tip | Kullanım |
|---|---|---|
| **Boom (Shotgun)** | Hypercardioid/Supercardioid | Ana diyalog, sete asılı |
| **Lavalier (Lav)** | Omni/Cardioid | Yaka mikrofonu, saklı |
| **Wireless System** | Transmitter + Receiver | Hareketli sahneler |
| **Stereo Pair** | ORTF/XY | Ambiyans, atmosfer |
| **Contact Mic** | Piezoelectric | Yüzey titreşimleri, SFX |

### Production Sound Mixer Ekipmanları
```
Sound Recorder    → Zoom F8n Pro, Sound Devices MixPre-10
Boom Pole         → K-Tek, Ambient
Wireless Systems  → Lectrosonics, Sennheiser EW-DP
Headphones        → Sony MDR-7506 (standart referans)
Slate (Clapper)   → Sync başlatmak için
Timecode          → Denecke slate, senkronizasyon
```

---

## 4. Post-Prodüksiyon Ses Zinciri

### Foley Sanatı
- Oyuncuların **ayak sesleri**, kumaş hışırtıları, nesne etkileşimleri stüdyoda yeniden üretilir
- Foley sanatçıları özel zemin yüzeyleri kullanır (parke, çakıl, beton)
- Görüntüyle senkronize olarak kaydedilir
- **Foley Pit**: Farklı zemin türleri olan özel stüdyo alanı

### ADR (Automated Dialogue Replacement)
- Set'te alınan diyalogların stüdyoda yeniden kaydedilmesi
- Ses kalitesi, gürültü veya yanlış sözler için kullanılır
- Actor reference görüntüyle dudak senkronu yapılır

### Ses Tasarım Katmanları

```
Diyalog (Dialog)    → ADR + Production sound + Boomloop
Foley               → Ayak, giysi, prop sesleri
SFX / Sound Effects → Hard effects (silah, patlama, araba)
Ambiyans (BG)       → Room tone, atmosfer, çevre sesi
Müzik (Score)       → Orkestra, elektronik, hybrid
```

---

## 5. DSP (Dijital Sinyal İşleme) Teknikleri

### Temel DSP Araçları

**EQ (Equalization — Frekans Dengeleme)**
```
Sub-bass:  20-60 Hz   → Sinema gümbürtüsü, güç hissi
Bass:      60-250 Hz  → Beden hissi, sıcaklık
Midrange:  250-2kHz   → Konuşma netliği
Presence:  2-5kHz     → Netlik, saldırganlık
Air:       5kHz+      → Açıklık, hava
```

**Compression (Dinamik Aralık Kontrolü)**
```
Threshold → Ne zaman sıkıştırma başlar
Ratio     → Ne kadar sıkıştırılır (2:1, 4:1, 10:1)
Attack    → Ne kadar çabuk devreye girer
Release   → Ne kadar sürede bırakır
Makeup Gain → Ses seviyesini geri yükler
```

**Reverb (Yankı) ve Delay (Gecikme)**
```
Room Reverb   → Küçük oda, yakın mesafe
Hall Reverb   → Büyük alan, konser salonu
Chamber       → Doğal taş/beton yankı
Plate Reverb  → Klasik stüdyo sesi
Convolution   → Gerçek mekan IR (impulse response)
```

**"Worldizing" Tekniği**
- Walter Murch tarafından geliştirilen teknik
- Stüdyoda kaydedilen sesi gerçek bir mekana hoparlörle çalarak yeniden kaydetme
- Mekan akustiğini gerçekçi şekilde ekler

---

## 6. Ses Miksaj Formatları

### Dolby Atmos
- **Yıl**: 2012 (sinema), 2014 (ev sinema)
- **Sistem Tipi**: Nesne tabanlı (object-based) 3D ses
- **Geleneksel**: 5.1/7.1 — ses kanallara hapsedilir
- **Atmos**: X, Y, Z koordinatlarında bağımsız ses nesneleri
- **Etki**: Yağmur damlaları, helikopter → gerçekten seyircinin üzerinden geçer
- **Kanal yapısı**: 7.1.4 (7 yatay + 4 tavan hoparlörü) temel

### Ses Format Karşılaştırması

| Format | Kanallar | Tip | Kullanım |
|---|---|---|---|
| **Mono** | 1 | Kanal | Vintage, single speaker |
| **Stereo** | 2 (L+R) | Kanal | Streaming, web |
| **5.1** | 6 | Kanal | DVD, Blu-ray, TV |
| **7.1** | 8 | Kanal | Blu-ray, premium |
| **Dolby Atmos** | 7.1.4 + objects | Nesne | Sinema, IMAX, Apple TV+ |
| **DTS:X** | Flexible | Nesne | Rakip format |
| **IMAX 12.0** | 12 | Kanal | IMAX sinema |

### Ses Miksaj Teknikleri

**Panning (Yönlendirme)**
- Sesi stereofonik / surround alanda konumlandırma
- "Magnetization" — sesin uzaysal hareket hissi

**Mixing & Layering (Katmanlama)**
- Diyalog, SFX, Foley, ambiyans, müziği "dokurcasına" birleştirme
- "Weaving" prensibi — sesler birbirini ezmemeli
- Silah sesi = minimum 3 farklı ses katmanı

**Fade/Crossfade**
- Fade-in: Sessizlikten yükselen ses → sahne başlangıcı
- Fade-out: Sessizliğe inen ses → sahne bitişi
- Crossfade: İki ses aynı anda → psikolojik geçiş

---

## 7. Müzik ve Skor (Score)

### Film Müziği Türleri

| Tür | Tanım | Örnek |
|---|---|---|
| **Orchestral Score** | Canlı orkestra | John Williams tarzı |
| **Electronic Score** | Synthesizer, elektronik | Trent Reznor, Cliff Martinez |
| **Hybrid Score** | Orkestra + elektronik | Hans Zimmer stili |
| **Source Music** | Diegetik (karakter duyar) | Radyodan çalan şarkı |
| **Temp Track** | Kurgu için geçici müzik | Yönetmen referansı |

### Leitmotif Sistemi
- **Tanım**: Bir karakter, yer veya tema için tekrarlanan müzikal motif
- **Wagner'den Gelen Gelenek**: Film müziğinin temeli
- **Örnek**: Star Wars (John Williams) — her karakter kendi temasına sahip

### Müzik Zamanlaması (Spotting Session)
```
Spotting Session → Yönetmen + besteci birlikte izler
Music Editorial  → Müzik nereye giriyor, nereye çıkıyor
Temp Love       → Geçici müziğe çok bağımlı olma riski
Hit Point       → Müziğin görüntüyle eşleştiği anlık nokta
Underscoring    → Diyalog altında alçak müzik
```

---

## 8. Ses Standartları ve Teslimat

### Loudness Standartları

| Platform | Standart | Hedef Loudness |
|---|---|---|
| **Sinema** | SMPTE ST 202 | 85 dB SPL referans |
| **Netflix** | Netflix Loudness Spec | -27 LKFS integrated |
| **YouTube** | YouTube Loudness | -14 LUFS integrated |
| **Broadcast (EU)** | EBU R128 | -23 LUFS ±1 |
| **Broadcast (US)** | ATSC A/85 | -24 LKFS |
| **Apple Podcasts** | Apple Spec | -16 LUFS |

### Teslimat Formatları

```
WAV 24-bit 48kHz  → Standart film ses teslimatı
WAV 24-bit 96kHz  → Yüksek çözünürlük, mastering
Dolby Atmos ADM   → Atmos master format
IMF (Interop)     → DCP (Digital Cinema Package) için
```

---

## 9. Referans Kaynaklar

- [Sound Design for Film — Pixflow](https://pixflow.net/blog/sound-design-for-film/)
- [Film Sound Glossaries — FilmSound.org](http://www.filmsound.org/terminology.htm)
- [Sound Design — Fiveable (Understanding Film)](https://fiveable.me/understanding-film/unit-8)
- [Diegetic vs Non-Diegetic Sound — Fiveable](https://fiveable.me/film-aesthetics/unit-8)

---

## URL Araştırması Eklentileri — Foley, ADR ve Chion Kavramları (pixflow.net + filmsound.org)

### Foley — Derinlemesine (pixflow.net)

| Öğe | Detay |
|---|---|
| **Köken** | Jack Foley (Universal Studios) adına |
| **Süreç** | Sanatçılar filmi izlerken senkronize ses performansı gösterir |
| **Yaygın sesler** | Adım, giysi hışırtısı, prop manipülasyonu |
| **Yaratıcı teknikler** | Kereviz kırmak → kemik kırılma; mısır nişastası → kar ayak sesi |
| **Neden gerekli** | Lokasyon kayıtları netlikten ve dramatik yoğunluktan yoksun |

### ADR — Automated Dialogue Replacement

| Öğe | Detay |
|---|---|
| **Diğer adlar** | "Looping" veya "dubbing" |
| **Süreç** | Oyuncu orijinal görüntüyü izlerken dudak senkronuyla yeniden kaydeder |
| **Kullanım senaryoları** | Kötü set sesi, yaratıcı değişiklikler, günler arası tutarlılık |
| **Post araç** | Convolution reverb → ADR'yi orijinal akustik mekana uyarlama |

### Michel Chion'un Kavramları (filmsound.org kapsamlı)

| Kavram | Tanım |
|---|---|
| **Akusmatik Ses** | Kaynağını görmeden duyulan ses — gizem ve yönelim bozukluğu yaratır |
| **Acousmêtre** | Görünmez ses karakteri (HAL 9000, Oz Büyücüsü) — sınırsız varlık hissi |
| **Synchresis** | Ses ve eş zamanlı görüntünün otomatik zihinsel birleşimi — ses editörünün temel birimi |
| **Eklenen Değer (Added Value)** | Sesin görüntüye kattığı duygusal/bilgisel artı |
| **Anempathetic Ses** | Filmin duygusal durumuna kayıtsız müzik/efekt — ironi/korku etkisi |
| **Rendering** | Durumu gerçeğine yakın yansıtmak yerine HİSSETTİRMEK için ses kullanımı |

### Walter Murch — Ses Felsefesi

- **"Dense Clarity" vs. "Clear Density"** dengesi: Ses panoramasında katmanlı yoğunluk ama netlik
- Her katman kendi frekans ve dinamik alanında yaşamalı
- Sessizlik, sesten daha güçlü bir araçtır

### Set ve Post-Prodüksiyon Terminolojisi (Tamamlayıcı)

| Terim | Tanım |
|---|---|
| **MOS** | "Mit Out Sound" — ses kaydı olmadan çekim |
| **Room Tone** | Düzenleme kesimlerini pürüzsüzleştiren lokasyon ortam sessizliği |
| **Crystal Sync** | Kamera ve ses kayıt cihazını aynı frekansa kilitleme |
| **Foleying** | Foley sesi gerçekleştirme ve kaydetme eylemi |

### Pratik Set Kuralları

```
✓ HER lokasyonda, HER gün Room Tone kaydet (son karıştırmanın "yapıştırıcısı")
✓ Ses tasarımını pre-prodüksiyonda planla — son dakika kararı değil
✓ Trans-diegetik müzik geçişleri (score → source) karmaşık anlatım aracı
✓ Foley genellikle mükemmel lokasyon sesi peşinden koşmaktan uygun maliyetli
```
