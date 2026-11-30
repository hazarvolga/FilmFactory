# 🖥️ Sanal Prodüksiyon (Virtual Production) ve ICVFX

> **Kaynak**: Kapsamlı Sinema Ve Film Rehberi.docx + Forge Virtual Studios + Netflix Partner Help + Entertainment Partners + DVS LED Systems

---

## 1. Sanal Prodüksiyon Nedir?

### Tanım
Sanal prodüksiyon; gerçek zamanlı (real-time) oyun motorları, LED ekran duvarları (LED Volume) ve kamera takip sistemleri kullanılarak **dijital dünyaların fiziksel sette** bir araya getirilmesi teknolojisidir.

### Geleneksel Yeşil Perde (Green Screen) Sorunları
| Sorun | Açıklama |
|---|---|
| Post-prodüksiyon süresi | Aylarca süren kompozitleme işlemi |
| Spill (renk yayılması) | Saç ve giysideki yeşil yansımalar |
| Oyuncu performansı | Hayali mekanlara tepki vermek zor |
| Işık tutarsızlığı | Yeşil perde gerçekçi ışıklandırma sağlamaz |
| Renk düzeltme süresi | Her kare ayrı ayrı düzeltme |

### Sanal Prodüksiyonun Avantajları
- ✅ **Gerçek zamanlı ışık**: LED duvar gerçek ışık kaynağı gibi davranır
- ✅ **Anında feedback**: Yönetmen canlı final görüntüyü görür
- ✅ **Oyuncu odağı**: Gerçekçi çevre → daha iyi performans
- ✅ **Post süre tasarrufu**: %70-80 VFX post süresi azalır
- ✅ **Esneklik**: Aynı gün farklı mekanlar/saatler

---

## 2. ICVFX Sistemi — In-Camera Visual Effects

### Sistem Bileşenleri

```
Unreal Engine (Sahne) 
    ↓ gerçek zamanlı render
LED Volume (Duvar + Tavan)
    ↓ fiziksel ışık + görüntü
Kamera (Cinema + Takip sistemi)
    ↓ parallax hesaplama
Optik Takip Sistemi (Camera Tracking)
    ↓ konum+açı verisi
Unreal Engine (Perspective Güncelleme)
    → Sonsuz döngü, milisaniyeler içinde
```

### Motion Parallax Prensibi
- Kameraman seti kameraya sağa hareket ettirdiğinde → LED ekrandaki 3D dünya da sağa kaymaz
- Oyun motoru, kameranın yeni konumunu hesaplar → perspektif **gerçek zamanlı güncellenir**
- Sonuç: Kamera, gerçek bir lokasyonda çekiyormuş gibi davranır

---

## 3. LED Volume Teknik Parametreleri

### Pixel Pitch (Piksel Aralığı)

> **Tanım**: Her LED diyot arasındaki milimetrik mesafe

| Pitch | Çözünürlük | Minimum Kamera Mesafesi | Kullanım |
|---|---|---|---|
| **0.9mm** | Çok yüksek | ~1m | Extreme close-up |
| **1.5mm** | Yüksek | ~1.5m | Close-up, medium |
| **1.8mm** | Yüksek | ~2m | Endüstri standardı |
| **2.6mm** | Orta | ~3m | Wide shot arka plan |
| **3.9mm** | Orta-düşük | ~5m+ | Uzak arka plan |

> **Twickenham Stüdyoları (Londra)**: 1.8mm pixel pitch → endüstri referans noktası

### Refresh Rate ve Genlock Senkronizasyonu

**Problem**: Kameranın FPS'i ile LED'in yenileme hızı uyuşmazsa → **flicker (titreme)** oluşur

**Çözüm: Genlock**
- Harici sinyal jeneratörü ile kamera + LED ekran donanımsal olarak kilitlenir
- LED ekranlar modern modellerde **7.680 Hz** gibi aşırı yüksek yenileme hızı sunar
- 120fps/240fps ağır çekim kameralarda bile flicker olmaz

**Standart Sync Değerleri:**

| Kamera FPS | Şutter Hızı | Gerekli LED Refresh |
|---|---|---|
| 24 fps | 1/48 | >1000 Hz |
| 25 fps | 1/50 | >1000 Hz |
| 48 fps | 1/96 | >2000 Hz |
| 120 fps | 1/240 | >5000 Hz |

### Scan Rate ve Multiplexing Sorunu

**Sorun:**
- LED paneller pikselleri **satır satır** yeniler (top-to-bottom tarama)
- Düşük parlaklıkta tarama → kamera ile faz farkı → yatay siyah çizgiler

**Çözüm:**
```
1. LED ekranın parlaklığını artır → Multiplexing Zone eşiğini aş
2. Lens önüne ND filtre tak → aşırı parlaklığı kamera önünde kes
3. Diyaframı kıs → orijinal low-key estetik korunur
4. Alternatif: PWM frekansını artır (LED driver seviyesinde)
```

### PWM (Pulse Width Modulation) Prensibi
- LED ampuller gibi **kısılarak kararmaz** — yanıp sönme frekansı düşürülerek kararır
- Yüksek PWM → yüksek frekans → kamera faz farkını "göremez"
- Düşük parlaklık sahnelerde kritik

---

## 4. LED Volume Stüdyo Tasarımı

### Fiziksel Yapı

```
Tavan Panelleri (Ceiling/Lid)  ← Gerçekçi gökyüzü simülasyonu
Arka Duvar (Back Wall)         ← Ana arka plan görüntüsü
Yan Duvarlar (Wings)           ← Yan perspektif + yansıma
Zemin (Floor) [opsiyonel]      ← Yansımalı yüzeyler için
```

### Önerilen Minimum Boyutlar
- **Genişlik**: 15m+
- **Yükseklik**: 5m+ (araç sahneleri için 8m+)
- **Kavislilik (Curvature)**: Köşe yansımalarını önlemek için

### Dünya'daki Başlıca LED Volume Stüdyoları
| Stüdyo | Lokasyon | Özellik |
|---|---|---|
| Manhattan Beach Studios | Los Angeles | The Mandalorian burada çekildi |
| Twickenham Studios | Londra | 1.8mm pitch, 2000m² |
| Warner Bros. Virtual | Londra | 30m genişlik |
| Film City | Glasgow | UK'nin en büyüğü |

---

## 5. Renk Yönetimi — LED Volume + ACES

### LED Volume için ACES Entegrasyonu

```
Unreal Engine → ACEScg (linear) render çıktısı
LED İşlemci  → ACES ODT → DCI-P3 veya Rec.2020 display
LED Panel    → 12-bit renk derinliği, HDR10 uyumlu
ACES 2.0 ODT → Kamera ile renk tutarlılığı garantisi
```

### DCI-P3 + LED Önemi
- LED panellerin **DCI-P3** renk gamet kapsamı olması gerekir
- Kameranın çektiği gerçek dünya ile LED dünyası arasında renk uyumu
- ACES 2.0 ODT kuralları → milimetrik renk sapması engellenir

---

## 6. Real-Time VFX Araçları

### Unreal Engine (Epic Games)
- **Kullanım**: ICVFX için en yaygın platform
- **nDisplay**: Çoklu LED ekran yönetim sistemi
- **Live Link**: Kamera tracking ile direkt entegrasyon
- **Lumen**: Gerçek zamanlı global illumination
- **Nanite**: Milyarlarca poligon, gerçekçi geometri

### Disguise (d3) Platform
- **ACES Renk Yönetimi**: Tam ACES ODT desteği
- **Multi-display**: Karmaşık LED konfigürasyonları
- **Kullanım**: The Mandalorian, Thor: Love and Thunder

### Camera Tracking Sistemleri
| Sistem | Teknoloji | Hassasiyet |
|---|---|---|
| **Mo-Sys StarTracker** | Kızılötesi + optik | <0.1mm |
| **Stype RedSpy** | IMU + encoder | <0.5mm |
| **OptiTrack** | IR motion capture | <0.1mm |
| **Ncam** | Optik feature tracking | <1mm |

---

## 7. Yaygın Sorunlar ve Çözümler

### Moiré Efekti
- **Sorun**: Kamera sensörü ile LED piksel deseni frekans çakışması → dalgalı örüntü
- **Çözüm 1**: Düşük pixel pitch ekran kullan (1.5mm veya altı)
- **Çözüm 2**: Kamerayı uzaklaştır
- **Çözüm 3**: Lens aperture'ü biraz aç → hafif yumuşama

### Renk Uyumsuzluğu
- **Sorun**: LED duvar ve gerçek objeler farklı renk sıcaklığı/gamet
- **Çözüm**: LED duvar için kamera white balance kalibrasyonu
- **Çözüm**: ACES 2.0 ODT ile LED çıkışını kalibre et

### İçerik Hazırlama Gereksinimleri
```
Format:     Unreal Engine nDisplay sequence
Çözünürlük: LED boyutuna göre (genellikle 7680x2160+)
Frame Rate: Kamera FPS ile eşleşmeli
Renk Uzayı: ACEScg linear veya DCI-P3
```

---

## 8. Referans Kaynaklar

- [How ICVFX Works — Forge Virtual Studios](https://forgevirtualstudios.com/blog/real-time-vfx-in-led-volume-studios-tools-and-techniques)
- [Common VP Challenges — Netflix Partner Help](https://partnerhelp.netflixstudios.com/hc/en-us/articles/1500002086641-Common-Virtual-Production-Challenges-Potential-Solutions)
- [Producer's Guide to VP — Entertainment Partners](https://www.ep.com/blog/the-producers-guide-to-virtual-production-space-in-the-uk/)
- [LED Volume Systems — DVS LED](https://dvsledsystems.com/virtual-production-led-wall/)

---

## URL Araştırması Eklentileri — ICVFX Derinlemesine (Forge Virtual Studios + Netflix + EP.com)

### A. Unreal Engine nDisplay Ekosistemi (Forge Virtual Studios)

| Araç | İşlev |
|---|---|
| **nDisplay** | UE plugin — LED wall multi-display çıkış yönetimi, perspektif + mekansal eşleme |
| **Live Link** | Gerçek zamanlı kamera tracking verisi (konum, rotasyon, odak) motora aktarım |
| **Multi-User Editing** | Birden fazla ekip üyesi aynı anda set üzerinde sanal sahneyi düzenleyebilir |
| **Remote Control** | DP/yönetmenin editöre girmeden sahne parametrelerini ayarlaması |
| **Lumen** | Dinamik global aydınlatma (fotogerçekçi ışık geri yansıması) |
| **Nanite** | Sanallaştırılmış geometri (aşırı asset detayı, manuel LOD yok) |

### B. Inner vs Outer Frustum

```
LED Wall
┌─────────────────────────────────┐
│    OUTER FRUSTUM (ambient)      │
│  ┌───────────────────────────┐  │
│  │   INNER FRUSTUM (parallax)│  │
│  │   Camera sees this         │  │
│  └───────────────────────────┘  │
└─────────────────────────────────┘

Inner Frustum → Tam çözünürlük, perspektif doğru parallax
Outer Frustum → Çevresel ışık, yansımalar, periferik bağlam
```

### C. Netflix VP Yaygın Sorunlar ve Çözümler

| Sorun | Çözüm |
|---|---|
| Hızlı hareketlerde kamera kayması | Hibrit tracking: optik IR + IMU |
| "Kayan" varlık (floating) | 2-3 saat tam kalibrasyon: lens + mekanik offset + XR wall hizalama |
| Moiré desenleri | DOF yönetimi — LED wall hafif bulanık; pixel pitch ≥ mesafe (m) |
| Renk kaymaları (açı/ısı) | Kamerayla paralel panel açısı; lineer renk uzayı tüm pipeline boyunca |
| Flicker/scan lines | Genlock: kamera obtüratörünü LED yenileme hızına senkronize et |
| Practical ışıkla duvar solması | LED wall'ı ışık kaynağı gibi kullan, ASLA doğrudan aydınlatma |

**Teknik Spec Özeti:**
- Önerilen pixel pitch: **2.3mm – 2.6mm** (8-15m aktör-duvar mesafesi)
- Kalibrasyon süresi: **minimum 2-3 saat/oturum**

### D. UK VP Tax Credit (EP.com)

| Öğe | Detay |
|---|---|
| Teşvik | AVEC (Audio-Visual Expenditure Credit) |
| VFX Kredi Oranı | **%39** — UK VP harcamaları için |
| Önemi | VP'nin VFX harcaması olarak sayılması UK'yi küresel lider yapıyor |

**Stage Teknik Değerlendirme Kriterleri:**

| Spec | Öneri |
|---|---|
| Pixel Pitch | 2.3mm – 2.6mm |
| Konfigürasyon | 360° veya yarım daire + tavan LED |
| Render Engine | Unreal Engine |
| Motion Tracking | OptiTrack veya eşdeğer |
| Perspektif Düzeltme | Gerçek zamanlı mekansal hesaplama |

**Sahne Seçim Kontrol Listesi:**
```
1. Tesis Teknik Şartnamesini iste (Stage Spec Sheet)
2. Pixel pitch'i çekim mesafelerine göre doğrula
3. UK muhasebecisiyle AVEC uygunluğunu teyit et
4. VAD uzmanlarını ve donanım sağlayıcılarını (ROE Visual vb.) pre-prodüksiyonda dahil et
```

### E. VP Prodüksiyon Workflow Özeti

```
Pre-Prodüksiyon:
├── VAD ortamı inşa eder
├── Virtual scouting (VR)
└── Fiziksel sete uyum planlaması

Set:
├── DIT + VAD renk pipeline kalibrasyonu
├── Brain Bar ekibi (render + tracking + LED processor)
└── Gerçek zamanlı iterasyon ile çekim

Post:
└── Minimal compositing (ICVFX = "final pixel" sette yakalanır)
```
