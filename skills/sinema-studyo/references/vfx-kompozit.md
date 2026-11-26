# VFX, Lineer Kompozitleme, Algısal Gerçeklik ve Sanal Prodüksiyon (ICVFX)

Bu modül, `scripts/gorsel.py` (`duzelt`, `detay`, `ekran bindir`) ve `references/sureklilik.md` §6 için kompozitleme fiziği, Tekinsiz Vadi koruması ve ICVFX mühendislik kurallarını tanımlar.

## 1. Dijital Kompozitleme Fiziği: Lineer Uzay ve Porter-Duff Cebiri

- **Porter-Duff `over` Operatörü (1984):**
  - Pre-multiplied alpha: `C_out = C_fg + C_bg * (1 - alpha_fg)`
  - Unpremultiplied alpha: `C_out = C_fg * alpha + C_bg * (1 - alpha)`
- **Kritik Hata: Gamma (`uint8`) Uzayında Harmanlama:**
  - sRGB/Rec.709 gamma kodlu piksellerde (`0-255`) doğrudan alfa harmanı, yumuşatılmış maske kenarlarında (`gorsel.py yumusat`) ve ekran köşelerinde **koyu hale (dark edge halo)** ve fiziksel olarak yanlış ışık geçişi üretir.
  - **Doğru Kural (ACEScg / Scene-Linear):** Kompozit, bulanıklaştırma (Gaussian blur), parlama (flare), ışık ekleme ve kenar yumuşatma işlemleri mutlaka **doğrusal ışık uzayında** (16-bit half-float ACEScg veya en azından `2.2` gamma decode -> harman -> `1/2.2` encode) yapılmalıdır.
- **Kenar Entegrasyonu (Perceptual Realism Kontrolü):**
  - **Light-Wrap:** Parlak ekran (`gorsel.py ekran bindir`) veya yüksek parlaklıklı yama (`duzelt`) kenarındaki ışık, çevredeki koyu piksel sınırına hafifçe sarmalanmalıdır.
  - **Plaka Gren/Gürültü Eşleme:** Yeni eklenen ekran veya onarılan bölge, çevre plakanın keskinlik ve gürültü profiline eşlenmezse "yapıştırma" (pasted) hissi doğar.
  - **Hareketli Kamera ve Hacimsel Örtüşme:** Sabit homografi (`gorsel.py ekran bindir`) hareketli kamerada kayar (Resolve/Fusion **Planar Tracker** gerekir). Sis, duman, ateş veya yağmur gibi yarı saydam hacimsel öğeler yama/ekranın önünden geçiyorsa, 2D katman yerine **Deep Compositing** (OpenEXR 2.0+ z-derinlik numune dizileri ve Tom Duff 2017 Lie Cebiri operatörleri) veya ön plan duman katmanının üstten yeniden bindirilmesi gerekir.

## 2. Optik/Kimyasal Miras (Kısa Referans)

- **Schüfftan İşlemi (45 derece yarı yansıtıcı ayna, *Metropolis*):** Minyatür + canlı oyuncunun kamera içi optik birleşimi.
- **Sodyum Buharı (589.00/589.59 nm dar bant, *Mary Poppins*):** Prizma bölücü ile sıfır renk sıçraması (spill) ve kusursuz saç/duman matı.
- **Petro Vlahos Renk Farkı (Mavi/Yeşil Ekran):** Dijital Bayer sensörlerde yeşil piksel yoğunluğu yüksek olduğu için yeşil ekran daha temiz luminance verir; dış mekânda mavi gökyüzüyle karışmaz.

## 3. Sinema Kuramı: Algısal Gerçeklik ve Tekinsiz Vadi (Uncanny Valley)

- **Stephen Prince - Algısal Gerçeklik (Perceptual Realism):** Sentetik/AI görüntünün inandırıcılığı fiziksel kamerayla çekilmesinden değil, fiziksel dünyanın **izomorfik ipuçlarını** doğru simüle etmesinden gelir: yerçekimi, ışık yansıma/kırılması, hareket paralaksı, yüzey mikro dokusu ve gölge saçılımı.
- **Shilo T. McClean - Dijital Hikâye Anlatıcılığı:** VFX sonradan eklenen gösteri (spectacle) değil, senaryodan itibaren neden-sonuç anlatısının parçasıdır.
- **Masahiro Mori - Tekinsiz Vadi (Uncanny Valley, 1970):**
  - İnsana benzerlik **%85-95** aralığına ulaşıp mikro kusurları kaçırdığında (plastik cilt, donuk/ölü gözler, eksik mikromimik) ayna nöron uyuşmazlığı tetiklenir ve empati yerini ürküntüye bırakır.
  - **AI Film Üretiminde Korunma Kuralları (`continuity.json` + 3 Maddelik Keyframe Kapısı):**
    1. Yakın planlarda kameraya dik bakan donuk "sentetik aktör" pozlarından kaçın; karakteri fiziksel bir eyleme/nesneye yönlendir (`three-quarter profile`, `seen from behind`).
    2. Ciltte gözenek, hafif asimetri, mum/fener altında deri altı ışık saçılımı (`subsurface scattering`) ve gözde hafif `eye light` parıltısı tarif et.
    3. Fotogerçekçilik şart değilse bilinçli stilizasyona (bkz. `animasyon-prensipleri.md`) geç.

## 4. Sanal Prodüksiyon (LED Volume / ICVFX) Mühendislik Özeti

Gelecek hibrit canlı çekim + UE5/AI projeleri için özet teknik şartname:

- **Inner vs Outer Frustum:** `Inner Frustum` kameranın gördüğü tam çözünürlüklü gerçek zamanlı paralaks alanıdır; `Outer Frustum` setteki oyuncuların tenine ve aksesuarlarına gerçekçi çevresel ışık/yansıma verir (yeşil ekran despill ihtiyacını kaldırır).
- **Pixel Pitch ve Mesafe:** `0.9mm` (~1m ECU), `1.5mm` (~1.5m CU), `1.8mm` (~2m stüdyo referansı), `2.3-2.6mm` (Netflix 8-15m aktör-duvar önerisi), `3.9mm` (5m+ uzak fon). Moiré önlemek için LED duvar sığ alan derinliğinde hafif bulanık tutulur.
- **Genlock, PWM ve Multiplexing:** Kamera obtüratörü LED yenileme hızıyla **Genlock** üzerinden kilitlenir (`24 fps / 1/48 -> >1000 Hz`, `120 fps -> >5000 Hz`; modern paneller `7680 Hz`). Düşük parlaklıkta yatay tarama çizgileri (multiplexing) çıkarsa: LED parlaklığını eşik üstüne çıkar + lens önüne **ND filtre** tak + diyaframı kıs (low-key estetik korunur).
- **Kamera Takibi & Renk:** Mo-Sys StarTracker (`<0.1mm`), OptiTrack (`<0.1mm`), Stype RedSpy (`<0.5mm`), Ncam (`<1mm`); çekim öncesi 2-3 saat lens/offset kalibrasyonu. UE5 (`nDisplay`, `Live Link`, `Lumen`, `Nanite`) / Disguise d3 -> **ACEScg (linear)** -> **ACES 2.0 ODT** -> 12-bit **DCI-P3 / Rec.2020** LED panel.
- **Not (3D Gaussian Splatting + SDF):** Poligon mesh yerine anizotropik 3B Gauss dağılımlarıyla 1080p 30-100+ fps gerçek zamanlı yeni açı sentezi ve yeniden aydınlatma (relighting) sağlayan yeni nesil VFX hattıdır.
