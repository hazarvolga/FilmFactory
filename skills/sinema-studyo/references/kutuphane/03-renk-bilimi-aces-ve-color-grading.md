# 🎨 Renk Bilimi: ACES, Color Grading ve Post-Prodüksiyon

> **Kaynak**: Kapsamlı Sinema Ve Film Rehberi.docx + Wikipedia ACES + Mixing Light + Chris Brejon + Cubiecolor + ACES Central

---

## 1. Renk Yönetimi'ne Giriş — Neden Gerekli?

Farklı kameralardan (ARRI, RED, Sony, Canon) gelen görüntüler ve Unreal Engine/Maya gibi CGI kaynaklar **farklı renk uzaylarına** sahiptir. Bunların **tek bir tutarlı renk uzayında** birleştirilmesi için **ACES** (Academy Color Encoding System) kullanılır.

---

## 2. ACES — Academy Color Encoding System

### Genel Bakış
- **Geliştiren**: Academy of Motion Picture Arts and Sciences (AMPAS)
- **Amaç**: Kameradan bağımsız, evrensel renk yönetimi
- **Sistem Tipi**: Scene-referred (sahne referanslı), doğrusal (linear)
- **Entegrasyon**: DaVinci Resolve, Nuke, Premiere, Maya, Unreal Engine (OCIO üzerinden)

### Geleneksel Sistem vs ACES

| Özellik | Geleneksel (sRGB/Rec.709) | ACES |
|---|---|---|
| Referans noktası | Ekran (display-referred) | Sahne (scene-referred) |
| Renk gameti | Dar | Çok geniş (AP0 = tüm görünür ışık) |
| Kamera bağımsızlık | Yok | Var (IDT ile) |
| HDR desteği | Sınırlı | Tam (ST.2084/PQ) |
| VFX entegrasyonu | Zor | OCIO üzerinden mükemmel |

---

## 3. ACES 1.x — Temel Kavramlar

### Transform Zinciri

```
Camera RAW/LOG
    ↓
IDT (Input Device Transform)
    ↓ Kamera-özgü versiyon → ACES doğrusal uzay
ACES AP0 (Working Space - Geniş Gamut)
    ↓
LMT (Look Modification Transform) [Opsiyonel]
    ↓ Sanatsal "look" ekleme
ACEScg / ACEScc / ACEScct (Working Spaces)
    ↓
RRT (Reference Rendering Transform)
    ↓
ODT (Output Device Transform)
    ↓ Hedef ekrana göre
Final Display (DCI-P3, Rec.709, Rec.2020)
```

### Çalışma Uzayları (Working Spaces)

| Uzay | Gamut | Kullanım |
|---|---|---|
| **ACEScg** | AP1 linear | VFX, 3D render, kompozitleme (Nuke, Maya) |
| **ACEScc** | AP1 logaritmik | Color grading (DaVinci, Baselight) |
| **ACEScct** | AP1 log + toe | Grading — film taramasına benzer gölge tepkisi |
| **ACES AP0** | Tüm görünür ışık | Arşiv master format |

### Transform Açıklamaları

**IDT (Input Device Transform)**
- Kameranın kaydettiği RAW/LOG verisini ACES doğrusal uzaya çevirir
- Her kamera markası/modeli için ayrı IDT mevcuttur
- Örn: ARRI LogC → ACES IDT, RED IPP2 → ACES IDT

**LMT (Look Modification Transform)**
- Tahribatsız (non-destructive) sanatsal "look" ekleme
- Film emülasyonu, özel grade, "director's look"
- AMF (ACES Metadata File) ile paketlenir → Netflix gereksinimi

**ODT (Output Device Transform)**
- SDR: Rec.709 (TV, streaming 1080p)
- Cinema: DCI-P3 (sinema perdesi)  
- HDR: Rec.2020 + ST.2084/PQ (HDR10, Dolby Vision)

---

## 4. ACES 2.0 — Devrimsel Güncelleme

### Neden ACES 2.0?
ACES 1.x'in bilinen sorunları:
- **Highlight rolloff**: Parlak alanlarda renk kayması (hue skew)
- **Gamut sıkışması**: Aşırı doygun pikseller çirkin renk dönüşümü yapardı
- **SDR/HDR tutarsızlığı**: İki versiyon çok farklı görünürdü
- **Tersine çevrilemezlik**: Bazı dönüşümler kayıpsız geri alınamazdı

### ACES 2.0 Temel Yenilikleri (Nisan 2024)

**CAM16 Tabanlı DRT (Display Rendering Transform)**
- Eski: Bir önceki RRT yaklaşımı
- Yeni: **Hellwig 2022 (JMh)** — İnsan Görsel Algı Modeli (Color Appearance Model)
- Geliştiren: Alex Fry (ILM) + Kevin Wheatley (Framestore)
- Destekleyen: DaVinci Resolve 20, OCIO 2.4.2

**Gamut Compression (Gamut Sıkıştırma)**
- Ekranın kapasitesini aşan parlak pikselleri **renk tonunu (hue) bozmadan** merkeze çeker
- Eski yöntemde renk tonu kayıyordu → kırmızı turuncu oluyor, cyan yeşil oluyor

**SDR/HDR Tutarlılığı**
- Yeni ton eşleme ile SDR ve HDR versiyonları birbirine çok daha yakın görünür
- "Daha düşük varsayılan kontrast" prensibi

**Tersine Çevrilebilirlik**
- Dönüşümler artık matematiksel olarak invertible (geri alınabilir)
- Workflow güvenliği arttı

---

## 5. ACES Workflow — Pratik Uygulama

### DaVinci Resolve Kurulumu

```
Proje Ayarları → Color Management
├── Color science: DaVinci YRGB Color Managed / ACES
├── ACES version: ACES 1.3 veya ACES 2.0
├── Input: Camera-specific IDT (ARRI LogC3, RED IPP2, etc.)
├── Timeline: ACEScct (grading için) / ACEScg (VFX için)
└── Output: Rec.709 (SDR) / P3-D65 (HDR)
```

### Unreal Engine + ACES

```
Engine → Project Settings → Rendering → Color
├── Tone Curve Amount: 0 (ACES'i devre dışı bırakmak için)
├── Filmic: Etkinleştir
└── OCIO Plugin ile harici ACES config yükle
```

OCIO (OpenColorIO) kütüphanesi üzerinden:
- Premiere Pro
- Nuke
- Maya
- Unreal Engine
hepsi aynı ACES config'i kullanır → tutarlılık

### Netflix ACES Gereksinimleri
- **AMF (ACES Metadata File)** ile LMT paketlenmesi zorunlu
- Teslim formatı: **ACES AP0** veya **ACEScg** master
- HDR master: **Rec.2020 / ST.2084**

---

## 6. Color Grading Terminolojisi

### Temel Araçlar

| Araç | Açıklama | Kullanım |
|---|---|---|
| **Lift** | Gölgeleri ayarlar | Siyah seviyesi |
| **Gamma** | Midtonları ayarlar | Orta tonlar |
| **Gain** | Parlakları ayarlar | Highlight kontrolü |
| **Offset** | Tüm gamayı kaydırır | Genel renk kayması |
| **Curves** | Özel eğri çekimi | Hassas kontrol |
| **Wheels** | Renk tekerlekleri | Hızlı renk dengesi |
| **Log Wheels** | Log uzayda tekerlek | Shadow/mid/highlight ayrı |

### Renk Uzayı Terminolojisi

```
Gamut (Renk Gameti): Bir sistem/ekranın üretebileceği renk aralığı
Color Primaries: R,G,B bileşenlerinin CIE diyagramındaki yeri
White Point: Beyaz referans noktası (D65=6500K standart)
Tone Mapping: Geniş dinamik aralığı ekrana sığdırma
Clipping: Değer limitinin ötesine geçen verilerin kesilmesi
```

### Önemli Renk Standartları

| Standart | Gamut | Kullanım |
|---|---|---|
| **Rec.709** | ~35% CIE | SDR TV, YouTube, streaming |
| **DCI-P3** | ~45% CIE | Sinema perdesi |
| **Rec.2020** | ~75% CIE | HDR TV, gelecek |
| **ACES AP0** | >100% CIE | Arşiv, teorik tüm ışık |
| **ACES AP1** | ~76% CIE | Pratik çalışma uzayı |

---

## 7. LUT (Look-Up Table) Sistemi

### LUT Türleri

**1D LUT**
- Sadece parlaklık (luma) değerlerini eşler
- Gamma düzeltme, basit renk transferi
- Küçük dosya boyutu

**3D LUT**
- R, G, B bağımsız olarak 3D uzayda eşler
- Creative grade, film emülasyonu, kamera dönüşümü
- Standart boyut: 17³, 33³, 65³ nokta

**CLUT (Color LUT)**
- 3D LUT'un başka adı

### LUT Zinciri (Standart Sıra)
```
Camera LOG → (IDT LUT) → Working Space
Working Space → (Creative LUT) → Sanatsal Look  
Sanatsal Look → (ODT LUT) → Display Output
```

### Ücretsiz LUT Kaynakları
- ARRI: ARRI Look Library (ücretsiz)
- Kodak: Film emülasyonu LUT'ları
- ACES: Resmi OCIO Config (GitHub)

---

## 8. HDR vs SDR — Pratik Üretim Kararları

| Parametre | SDR | HDR10 | Dolby Vision |
|---|---|---|---|
| Peak brightness | 100 nit | 1000-4000 nit | 4000-10000 nit |
| Color gamut | Rec.709 | Rec.2020 | Rec.2020 |
| Bit depth | 8-bit | 10-bit | 12-bit |
| Metadata | Statik | Statik (MaxCLL/FALL) | Dinamik (frame bazlı) |
| Platform | YouTube SDR | Netflix, Disney+ | Netflix, Apple TV+ |

---

## 9. Referans Kaynaklar

- [ACES Wikipedia](https://en.wikipedia.org/wiki/Academy_Color_Encoding_System)
- [Getting to Know ACES — Mixing Light](https://mixinglight.com/color-grading-tutorials/getting-know-aces/)
- [ACES 2.0 in DaVinci Resolve — Cubiecolor](https://www.cubiecolor.com/post/aces-2-0-davinci-resolve-color-grading)
- [ACES 2.0 VFX — Befores & Afters](https://beforesandafters.com/2025/04/16/getting-your-vfx-head-around-aces-2-0/)
- [Chris Brejon — CG Cinematography ACES](https://chrisbrejon.com/cg-cinematography/chapter-1-5-academy-color-encoding-system-aces/)
- [ACES + OCIO + UE5 — Medium](https://medium.com/@alexandrealvesdb/aces-ocio-and-ue5-part-1-ec293b3bc294)
- [Linear Light & ACES — Prolost](https://prolost.com/blog/aces)
- [Netflix AMF ACES Workflow](https://partnerhelp.netflixstudios.com/hc/en-us/articles/50323214402067-Achieving-Your-Look-Utilizing-AMF-in-an-ACES-Workflow)

---

## 10. URL Araştırması Eklentileri — ACES 2.0 Mimari Değişimleri ve Pomfort On-Set Workflow (fxguide + Pomfort)

### 10.1 ACES 2.0 Mimari Değişiklikleri (Alex Fry / ILM & fxguide)

- **Liderlik**: Alex Fry (ILM Sydney - Senior Color & Imaging Engineer) ve Kevin Wheatley (Framestore) eş başkanlığındaki çalışma grubu.
- **ASWF Açık Kaynak Geçişi**: ACES, Ağustos 2025 itibarıyla **Academy Software Foundation (ASWF)** bünyesinde resmi açık kaynak proje haline geldi.
- **Unified Output Transform**:
  - ACES 1.x'teki ayrı **RRT (Reference Rendering Transform)** + **ODT (Output Device Transform)** iki aşamalı yapısı kaldırıldı.
  - Tek ve optimize edilmiş **Unified Output Transform** mimarisine geçildi.
- **Gamut Mapping ve Hue Skew Probleminin Çözümü**:
  - Aşırı doygun ışıklarda (örneğin parlak mavi/mor LED'ler veya sarı alevler) ton kayması (hue shift) ve clipping yaşanıyordu.
  - ACES 2.0'daki yeni Gamut Mapping algoritması, doygun renklerin renk tonunu (hue) bozmadan güvenli hedef gamuta yumuşakça sıkıştırılmasını sağlar.
- **SDR / HDR Çapraz Tutarlılığı**:
  - Aynı sahne SDR (Rec.709 100 nit) ve HDR (Dolby Vision 1000+ nit) çıktılarında ton eğrisi ve kontrast bakımından birebir tutarlı algısal görünüm üretir.

### 10.2 Pomfort ile Sette Kapalı Döngü ACES Workflow (Pomfort Livegrade & Silverstack)

```
[KAMERA] ─── RAW / Log Sinyali (SDI)
   │
   ▼
[POMFORT LIVEGRADE] (DIT Arabası)
   ├── IDT: Kameraya özel (örn. ARRI LogC4, RED IPP2)
   ├── Çalışma Alanı: ACEScc / ACEScct
   ├── CDL Derecelendirmesi (Slope, Offset, Power, Saturation)
   ├── LMT (Look Modification Transform) entegrasyonu
   ├── ODT: Setteki referans monitöre göre (Rec.709 veya P3)
   └── DIŞA AKTARIM: AMF (ACES Metadata File) + ASC-CDL
   │
   ▼
[SILVERSTACK XT / LAB] (Offload & Checksum)
   ├── Kart offload (xxHash64 / MD5 checksum doğrulaması)
   ├── AMF dosyasını kurgu ve VFX dailies'lerine bağlama
   └── Kurgu proxy'leri (DNxHR / ProRes Proxy) üretimi
   │
   ▼
[POST-PRODÜKSİYON / DAVINCI RESOLVE / NUKE]
   └── AMF dosyası içe aktarılır → setteki renk kararı 0 kayıpla kurgu masasında ve VFX pipeline'ında canlanır!
```

### 10.3 LMT vs 3D LUT Karşılaştırması

| Özellik | 3D LUT (.cube) | LMT (Look Modification Transform) |
|---|---|---|
| **Matematiksel Yapı** | Sabit grid örnekleme (33x33x33 veya 65x65x65) | Saf analitik sahne-referanslı matematiksel dönüşüm |
| **Dinamik Aralık Sınırı** | 0.0 - 1.0 (clipping riski taşır) | Sınırsız kayan noktalı (floating-point) HDR uyumlu |
| **Tersine Çevrilebilirlik** | Genellikle geri döndürülemez (lossy) | Matematiksel olarak tersine çevrilebilir |
| **Kullanım Yeri** | Basit önizleme monitörleri | Profesyonel stüdyo ve VFX pipeline'ı |
