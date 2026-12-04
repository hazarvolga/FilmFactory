# Renk Bilimi: Itten Kontrastları, Çıkarmalı Film Yoğunluğu, ACES 2.0 ve DaVinci Resolve

Bu modül, `kurgu-renk-teslim.md` §4 ve `scripts/color.py` için bilimsel renk düzenleme temelini verir. `FilmFactory`'de kaynak ve temiz master her zaman `LOOK=0` (10-bit HEVC, grain/LUT gömülmeden) üretilir. Renk ayrı katmandadır (`07_renk/grade.json`): varsayılan teslim, bu katmanın LUT'larıyla ikinci geçişte üretilen iç renkli master'dır (`_RENK`); DaVinci seçmelidir ve temiz master + aynı LUT'larla yapılır.

## 1. Johannes Itten'in 7 Renk Kontrastı ve Hafıza Renkleri

Renk yalnızca estetik değil, 3B derinlik ve anlatı hiyerarşisi aracıdır:

| Kontrast | Mekanizma | Sinematik Kullanım |
|---|---|---|
| **Açık-Koyu (Light-Dark)** | Parlaklık (luminance) farkı | 3B hacim ve göz hiyerarşisi (en güçlü derinlik aracı) |
| **Sıcak-Soğuk (Cool-Warm)** | Sıcak (kırmızı/turuncu) öne çıkar, soğuk (mavi/turkuaz) geriye çekilir | Derinlik illüzyonu, konfor vs yabancılaşma ikiliği |
| **Tamamlayıcı (Complementary)** | Renk çarkında karşıt renkler (turkuaz-turuncu) | Sıcak cilt tonunu soğuk arka plandan organik ayırma |
| **Doygunluk (Saturation)** | Saf renk vs grileşmiş/desatüre fon | İzleyici odağını tek objeye kilitleme |
| **Miktar/Oran (Extension)** | Küçük parlak vurgu + dev nötr karanlık alan | Karanlık sahnede tek fener veya kızıl kaftan dengesi |
| **Yalın Renk (Hue)** | Saf ana renklerin bir aradalığı | Yüksek enerjili, stilize anlatı |
| **Eşzamanlı (Simultaneous)** | Gözün bir rengin tamamlayıcısını fonda zihinsel üretmesi | Çevre rengine göre cilt/nesne algısı yönetimi |

- **Hafıza Renkleri (Memory Colors):** İnsan ten rengi, gökyüzü mavisi ve bitki yeşili izleyicinin bilinçaltı kalibrasyon çıpalarıdır. Bağlamsız ten kayması anında yapaylık (uncanny) hissi yaratır; Vectorscope üzerindeki ten rengi çizgisi korunur.

## 2. Eklemeli (RGB) vs Çıkarmalı (CMY) Renk ve H-D Eğrisi

- **Eklemeli RGB (dijital sensör/monitör):** Siyah zeminde ışık eklenir; RGB doygunluğu artırıldığında piksel daha parlak ve neon/sentetik görünür (`scripts/color.py` varsayılan RGB satürasyonu bu etkiyi taşır).
- **Çıkarmalı CMY (selüloit film / Kodak 2383, Fuji 3513):** Boya bulutları ışığı emer; doygunluk arttıkça renk **daha koyu, yoğun ve derin** olur. Dijital görüntüyü sinematik kılmak için RGB içinde çıkarmalı yoğunluk (subtractive density) simüle edilir.
- **Hurter-Driffield (H-D) Eğrisi:** 5 bölge: `base+fog` -> `toe` (yumuşak gölge yuvarlanması) -> `linear` -> `shoulder` (organik parlak alan sönümlemesi) -> aşırı pozlama. Sert lineer kesme (clipping) yerine yumuşak toe/shoulder S-eğrisi kullanılır.

## 3. ACES 2.0, LMT vs 3D LUT ve AMF/ASC-CDL

| Uzay | Primaries / Beyaz Nokta | Transfer | Kullanım |
|---|---|---|---|
| **ACES2065-1** | AP0 (Ultra Geniş) / D60 | Lineer | Arşiv (16-bit half-float OpenEXR) |
| **ACEScg** | AP1 / D60 | Lineer | CGI / VFX / lineer kompozitleme |
| **ACEScct** | AP1 / D60 | Log + film toe | DaVinci Resolve / Baselight renk düzenleme |
| **Rec.709** | HD TV / D65 | Gamma 2.4 | SDR yayın ve web teslimi (Mac/QuickTime: Rec.709-A) |

- **ACES 2.0 (Nisan 2024; ASWF açık kaynak, Resolve 20 / OCIO 2.4.2):**
  - ACES 1.x'teki parlak neon/alev renk kaymalarını (mavi->macenta, parlak ten->sarı) çözer.
  - Eski ayrı RRT+ODT yerine **Hellwig 2022 (JMh) CAM16** tabanlı tek **Unified Output Transform** kullanır; dönüşümler tersine çevrilebilir (invertible), gamut sıkıştırma renk tonunu (hue) bozmaz, SDR ve HDR tutarlıdır. (Bağımsız alternatifler: **AgX**, **OpenDRT**.)
- **LMT vs 3D LUT (`.cube`):**
  - **3D LUT (`color.py` `.cube`, 33^3/65^3):** `0.0-1.0` aralığına kilitlidir (clipping riski, kayıplı); **yalnızca hızlı önizleme** için uygundur.
  - **LMT (Look Modification Transform) + AMF (ACES Metadata File) + ASC-CDL (Slope/Offset/Power/Sat):** Kayan noktalı, sınırsız HDR uyumlu ve geri alınabilir; final Resolve / VFX hattının standardıdır.

## 4. HDR, ICtCp ve Kalibrasyon Standartları

| Teslim Hedefi | Tepe Parlaklık | Renk Gamutu | Bit Derinliği | Metadata |
|---|---|---|---|---|
| **SDR (YouTube/Web)** | 100 nit | Rec.709 (Gamma 2.4) | 8-bit / 10-bit | Statik |
| **HDR10** | 1000-4000 nit | Rec.2020 (PQ ST 2084) | 10-bit | Statik (MaxCLL/FALL) |
| **Dolby Vision** | 4000-10000 nit | Rec.2020 (PQ ST 2084) | 12-bit | Dinamik (kare bazlı) |

- **Barten CSF Eğrisi -> PQ (SMPTE ST 2084):** 10/12-bit kod kelimelerini insan gözünün fark eşiği (JND) altında dağıtarak HDR bantlanmasını (banding) önler.
- **ICtCp (ITU-R BT.2100):** Luma-kroma karışmasını giderir (`I` parlaklık korelasyonu `0.998` vs YCbCr `0.819`).
- **MacAdam Elipsleri (SDCM) ve Stüdyo Ortamı:** Göz yeşilde toleranslı, mavide aşırı hassastır (1-step referans monitör, 2-step lab, 3-step standart). **SMPTE ST 2080-1:** Kromatik adaptasyon hatasını önlemek için renk odası **D65 (6500K)** bias ışığı ve %18 nötr gri çevre ile kalibre edilir.

## 5. DaVinci Resolve Düğüm (Node) Sırası ve `LOOK=0` Gerekçesi

Neden `LOOK=0` zorunludur? Kontrast, grain veya stilize LUT'u 8-bit/sıkıştırılmış AI klibe önceden gömmek dijital gölge gürültüsünü büyütür, Düğüm 0 gürültü temizliğini ve çekim eşlemeyi bozar. Bu yüzden renk kaynağa değil, temiz master'dan türetilen ayrı bir teslime uygulanır; temiz master her zaman korunur.

1. **Düğüm 0 - Gürültü Azaltma (NR - daima kontrasttan ÖNCE):**
   - Önce **Temporal NR** (1-5 kare hareket kestirimli luma temizliği; hayaletlenmeye karşı düşük eşik).
   - Ardından gerekirse çok hafif **Spatial NR** (kroma kirliliği için; aşırı eşik yüzleri plastik muma çevirir).
2. **Düğüm 1 - Birincil Denge (Primary):** Waveform, Vectorscope ve RGB Parade ile siyah/orta gri/beyaz normalizasyonu.
3. **Düğüm 2 - Çekim Eşleme (Shot Matching):** Aynı sahnedeki farklı AI take'lerinin renk sıcaklığı ve zamansal titreme (flicker) tutarlılığı.
4. **Düğüm 3 - İkincil Düzeltme (Secondary):** Power Windows / Qualifier ile cilt tonu koruması ve gökyüzü/ışık kaynağı kontrolü.
5. **Düğüm 4 - Yaratıcı Stil / Çıkarmalı Film Emülasyonu (PFE):** Group Post-Clip seviyesinde Kodak 2383 / Fuji 3513 çıkarımsal yoğunluk.
6. **Düğüm 5 - Fiziksel Film Dokusu (EN SON):**
   - **Halation:** Yüksek kontrastlı parlak ışık kenarlarında (fener, mum) ince kırmızı-turuncu anti-halation yansıması.
   - **Film Grain:** Dijital gölge gürültüsünün aksine yoğunlukla **orta tonlarda (midtones)** yaşayan organik 3B gren.
   - **Bloom & Gate Weave:** İnce parlak alan difüzyonu ve mikroskobik 24 fps mekanik hareket.
