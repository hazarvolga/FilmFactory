# 🎬 Cinema-Make — Kapsamlı Sinema ve Film Üretim Rehberi

> **Sürüm**: 1.0 (Master Edition) | **Tarih**: Ağustos 2026  
> **Kaynaklar**: 
> - `Kapsamlı Sinema Ve Film Rehberi.docx` (176 Paragraf / 54 Akademik & Endüstriyel Kaynak)
> - [NoFilmSchool.com](https://nofilmschool.com) (Ryan Koo, 2010 - Güncel Sinematografi ve Kurgu Kılavuzları)
> - [NYFA Student Resources](https://www.nyfa.edu/student-resources/) (New York Film Academy)
> - `cinematic-ai-production-pipeline` & `video-editing` Geliştirici Kılavuzları

---

## 📁 Dizin ve Modül Haritası

```
cinema-make/
├── README.md                                          ← Ana Navigasyon ve Master İndeks
├── ICERIK-DENETIMI.md                                 ← MODE C içerik denetimi (21 Ağu 2026) · 18 bulgu · durum: KAPANDI
│
├── film-theory/                                       ← Sinema Kuramı, Tarih ve Anlatı
│   ├── 01-sinema-tarihi-ve-akimlar.md                 ← Ekspresyonizm, Auteur, Göstergebilim, Metz, Pasolini
│   ├── 06-senaryo-storyboard-mizansen.md              ← Senaryo formatı, 3 perdeli yapı, Mizansen, Bloklama
│   └── 11-yonetmen-stilleri-ve-gorsel-diller.md       ← Kubrick, Tarkovsky, Wong Kar-wai, Villeneuve, Fincher, Welles
│
├── cinematography/                                    ← Görüntü Yönetimi, Optik ve Işık
│   ├── 02-goruntu-yonetimi-ve-kamera.md               ← ARRI ALEXA 35, Lensler, Deep Focus, Gregg Toland
│   └── 09-aydinlatma-isik-tasarimi.md                 ← 4 Işık niteliği, Chiaroscuro, 3 noktalı ışık, Armatürler
│
├── color-science/                                     ← Renk Bilimi ve Dijital Grading
│   └── 03-renk-bilimi-aces-ve-color-grading.md        ← ACES 1.x & 2.0 (CAM16), Pomfort Livegrade AMF, DaVinci, HDR/SDR
│
├── sound-design/                                      ← Film Ses Tasarımı ve Akustik
│   └── 04-film-ses-tasarimi.md                        ← Diegetik/Non-diegetik, Foley, ADR, Michel Chion, Dolby Atmos
│
├── virtual-production/                                ← Sanal Prodüksiyon ve Gerçek Zamanlı VFX
│   └── 05-sanal-produksiyon-icvfx.md                  ← LED Volume, UE nDisplay, Genlock, Moiré çözümü, Netflix VP
│
├── ai-production/                                     ← Yapay Zeka Video ve CAPP Sistemi
│   ├── 07-ai-video-uretimi-prompt-sistemi.md          ← AI video motorları, Süreklilik kilitleri, Prompt anatomisi
│   └── 12-capp-ve-film-sablonlari.md                  ← Film DNA, Karakter İncili, Mekan İncili, Shot List, Beat Sheet
│
├── editing/                                           ← Kurgu Teorisi ve Post-Prodüksiyon
│   └── 08-kurgu-ve-post-produksiyon.md                ← Walter Murch 6 kriteri, Kesme türleri, FFmpeg, Teslimat
│
├── references/                                        ← Dış Kaynaklar ve Eğitim Hub'ları
│   └── 13-nofilmschool-nyfa-kaynaklar.md              ← NoFilmSchool ve NYFA kaynak haritası, Kitap listeleri
│
└── tools/                                             ← Yazılım, Donanım ve İş Akışları
    └── 10-uretim-araclari-ve-workflow.md              ← NLE, DIT, VFX, AI araçları karşılaştırması ve Checklist'ler
```

---

## 🗺️ Modül Detayları ve Doğrudan Bağlantılar

| Modül No | Konu Başlığı | Dosya Yolu | Temel İçerik |
|---|---|---|---|
| **01** | Sinema Tarihi ve Akımlar | [film-theory/01](film-theory/01-sinema-tarihi-ve-akimlar.md) | Alman Dışavurumculuğu, Auteur Teorisi (Sarris), Metz *Grande Syntagmatique*, Pasolini Şiirsel Sineması, Marksist Teori |
| **02** | Görüntü Yönetimi ve Kamera | [cinematography/02](cinematography/02-goruntu-yonetimi-ve-kamera.md) | ARRI ALEXA 35 tam spec, Lens türleri, Deep Focus kuramı, Gregg Toland inovasyonları, Z-ekseni bloklaması |
| **03** | Renk Bilimi & ACES | [color-science/03](color-science/03-renk-bilimi-aces-ve-color-grading.md) | ACES 1.x vs 2.0 (Unified Output Transform, Gamut Mapping), Pomfort Livegrade AMF workflow, DaVinci Resolve kurulumu, HDR10/Dolby Vision |
| **04** | Film Ses Tasarımı | [sound-design/04](sound-design/04-film-ses-tasarimi.md) | Diegesis teorisi, Foley sanatı, ADR, Michel Chion kavramları (Akusmatik, Synchresis), Dolby Atmos 7.1.4, EBU R128 |
| **05** | Sanal Prodüksiyon & ICVFX | [virtual-production/05](virtual-production/05-sanal-produksiyon-icvfx.md) | LED Volume, Unreal Engine nDisplay, Inner/Outer Frustum, Genlock, Moiré ve Scan Line çözümleri, Netflix VP rehberi, UK AVEC teşviki |
| **06** | Senaryo, Storyboard, Mizansen | [film-theory/06](film-theory/06-senaryo-storyboard-mizansen.md) | 3 perdeli dramatik yapı, Mizansen, Kamera Bloklama, Storyboard, Script Lining ve Coverage Map |
| **07** | AI Video Prompt Sistemi | [ai-production/07](ai-production/07-ai-video-uretimi-prompt-sistemi.md) | Tarih damgalı motor snapshot'ı, Karakter/Mekan/Çekim kilitleri, asset state, saha örüntüleri ve iterasyon kanıtı |
| **08** | Kurgu & Post-Prodüksiyon | [editing/08](editing/08-kurgu-ve-post-produksiyon.md) | Walter Murch 6 Kriteri, Kesme türleri, Ritim/Tempo, FFmpeg, teslimat ve Rough Cut→Pickup döngüsü |
| **09** | Aydınlatma & Işık Tasarımı | [cinematography/09](cinematography/09-aydinlatma-isik-tasarimi.md) | Işığın 4 niteliği (Sert/Yumuşak, Açı, Kelvin, Oranlar), 3 Noktalı Aydınlatma, Chiaroscuro, HMI/LED armatürler, AI ışık promptları |
| **10** | Üretim Araçları & Workflow | [tools/10](tools/10-uretim-araclari-ve-workflow.md) | NLE (DaVinci/Premiere), DIT (Pomfort), AI Ekosistemi, Donanım bütçe seviyeleri, DCP ve Netflix teslimat checklist'leri |
| **11** | Yönetmen Stilleri & Görsel Dil | [film-theory/11](film-theory/11-yonetmen-stilleri-ve-gorsel-diller.md) | Kubrick, Tarkovsky, Wong Kar-wai, Villeneuve, Fincher, Wes Anderson, Welles, Hitchcock, Kurosawa görsel dil sözlüğü |
| **12** | CAPP & Sinema Şablonları | [ai-production/12](ai-production/12-capp-ve-film-sablonlari.md) | Film DNA şablonu, Karakter İncili, Mekan İncili, Shot List, Blake Snyder Beat Sheet, 4 Aşamalı Production Gate Checklist |
| **13** | NoFilmSchool & NYFA Kaynaklar | [references/13](references/13-nofilmschool-nyfa-kaynaklar.md) | Kategori haritaları, hedefli crawl bulguları, kaynak güvenilirliği, güncellik politikası ve ürün alanı eşlemesi |

---

## ⚡ Hızlı Referans ve Karar Matrisleri

### 1. Pozlama ve Işık Oranı (Lighting Ratio)
```
1:1 (Flat / Sitcom)  ──►  2:1 (High-Key / Komedi)  ──►  4:1 (Standart Drama)  ──►  8:1 (Low-Key / Suç)  ──►  16:1+ (Chiaroscuro / Noir)
```

### 2. Kurguda Walter Murch Öncelik Hiyerarşisi
```
1. DUYGU (Emotion)      ──────► %51  (Seyircinin hissettiği şey)
2. HİKAYE (Story)       ──────► %23  (Anlatının ilerleyişi)
3. RİTİM (Rhythm)       ──────► %10  (Müzikalite ve nabız)
4. BAKIŞ İZİ (Eye-trace)──────► %7   (İzleyicinin göz odağının kadrajdaki yeri)
5. 2D DÜZLEM (2D Screen)──────► %5   (180° aks kuralı)
6. 3D MEKAN (3D Space)  ──────► %4   (Fiziksel uzamsal tutarlılık)
```

### 3. ACES Renk Dönüşüm Zinciri
```
Kamera Sensör RAW ──► IDT (Input Transform) ──► ACEScg / ACEScc ──► [LMT / CDL Grading] ──► Unified Output Transform ──► Monitör / Ekran (SDR/HDR)
```

### 4. CAPP Üretim Hattı Mimarisi
```
[GELİŞTİRME]  Film DNA + Beat Sheet (12)
     │
[TASARIM]     Karakter İncili + Mekan İncili + Look Bible (12)
     │
[ÜRETİM]      AI Video Motorları (07) + Işık/Kamera Promptları (09, 02)
     │
[POST/KURGU]  FFmpeg Proxy & Kesim (08) + DaVinci ACES Grading (03) + Fairlight / Atmos Ses (04)
     │
[TESLİMAT]    DCP / Netflix IMF / Web Formatları (08, 10)
```

---

## 💡 MovieStudio Uygulamasında Kullanım Rehberi

Bu kütüphanedeki tüm dokümanlar, MovieStudio uygulamasının yapay zeka arayüzleri, prompt jeneratörleri, senaryo editörleri, renk yönetimi motorları ve kurgu otomasyonları tarafından referans bilgi kaynağı olarak doğrudan tüketilebilir formatta (yapısal Markdown tabloları ve kod blokları) hazırlanmıştır.

---

## 🔧 Sürüm ve Düzeltme Geçmişi

### v1.1 — 21 Ağustos 2026 · İçerik denetimi

`cinema-director-master` MODE C denetiminden geçildi. **18 bulgu** tespit edildi ve tamamı
işlendi. Ayrıntılı gerekçeler: [ICERIK-DENETIMI.md](ICERIK-DENETIMI.md) · her düzeltilmiş
dosyanın sonunda ayrıca bir `## Düzeltme Kaydı` bölümü vardır.

| Değişiklik | Dosya |
|---|---|
| AI prompt parçalarından **kişi adları kaldırıldı**; isimler analiz etiketi olarak tanımlandı (§1.1). Dosya artık 07 ile çelişmiyor | `film-theory/11` |
| **Shot ölçeği merdiveni 6→8 kademe** (MLS + FS eklendi); "kesmede ≥2 kademe" kuralı hesaplanabilir hale geldi | `cinematography/02` |
| **DI'da HDR/SDR trim yönü** düzeltildi (HDR master → SDR trim) | `editing/08` |
| **Lens kaplama tablosu**, **anamorfik bokeh yönü**, **waveform/zebra/EI/ETTR**, **f/22 kırınım** düzeltmeleri | `cinematography/02` |
| **Üç noktalı ışık şeması** yeniden çizildi; kicker ile eye light ayrıldı; prompt'lardan sayısal oranlar çıkarıldı | `cinematography/09` |
| **Murch feda hiyerarşisi**, **J/L kesme**, **ffmpeg kare hassasiyeti**, **loudnorm hedefleri**, **DCP bit rate**, **RED log formatı** düzeltmeleri | `editing/08` |

### Numaralandırma değişikliği

`references/09-nofilmschool-nyfa-kaynaklar.md` → **`references/13-nofilmschool-nyfa-kaynaklar.md`**

Gerekçe: dosya, `cinematography/09-aydinlatma-isik-tasarimi.md` ile aynı numarayı taşıyordu.
İki `09` bulunması, numarayla indeksleyen her aracı (manifest, çapraz referans, sıralama)
kırıyordu. Kütüphane artık **01–13 arası çakışmasız** numaralandırılmıştır.
