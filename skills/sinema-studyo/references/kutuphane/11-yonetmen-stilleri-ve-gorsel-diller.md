# 🎭 Yönetmen Stilleri ve Görsel Dil Sözlüğü

> **Kaynak**: Kapsamlı Sinema Ve Film Rehberi.docx + Auteur Theory (StudioBinder) + NoFilmSchool Director Deep Dives + Film Estetiği Kaynakları

---

## 1. Yönetmen Görsel Dil Sistemi (Visual Signatures)

Bir filmin veya AI video üretiminin belirli bir estetiğe oturması; çerçeveleme geometrisi, lens seçimi, renk paleti, kamera hareketi, kurgu ritmi ve ses tasarımının birbiriyle uyumlu bir gramer oluşturmasına bağlıdır.

### 1.1 Kullanım kuralı — isim değil, nitelik

> **Bu dosyadaki yönetmen ve görüntü yönetmeni adları ANALİZ etiketidir, prompt komutu değildir.**

İsimler görsel dili **tanımlamak ve öğrenmek** için kullanılır; üretim prompt'una yazılmaz.
Gerekçe üç katmanlı:

1. **Zanaat** — Bir isim, modelin eğitim verisindeki ortalama çağrışıma çözünür. "Deakins
   aesthetic" hangi ışık yönünü, hangi kontrast oranını, hangi lens boyunu ister? Belirsiz;
   model her seferinde farklı yorumlar ve sonuç kontrol edilemez hale gelir. Gözlenebilir
   nitelik yazmak daha uzun değil, daha **belirleyicidir**.
2. **Politika** — Sağlayıcılar adlandırılmış sanatçı stili taleplerini giderek daha sık
   engelliyor. Reddedilen üretim zaman ve çoğu zaman kredi kaybıdır.
3. **Hak** — Bu bölümdeki isimlerin çoğu yaşayan kişilere aittir.

Kural, `07-ai-video-uretimi-prompt-sistemi.md` §"Yaşayan sanatçı ve eser adı kullanımı" ile
aynıdır ve iki dosya arasında bağlayıcıdır.

**Dönüştürme yöntemi:** her bölümün *Kompozisyon · Lens & Optik · Aydınlatma · Renk Paleti*
satırları zaten gözlenebilir nitelikleri içerir. Prompt yazarken isim token'ını at, bu
satırları kullan. Aşağıdaki "AI Prompt Parçası" alanları bu yönteme göre yazılmıştır —
hiçbiri kişi adı taşımaz.

---

## 2. Kanonik Yönetmenlerin Görsel İmzaları ve Teknik Parametreleri

### 2.1 Stanley Kubrick — "Soğuk Geometri ve Tek Noktadan Kaçış"
- **Kompozisyon**: Tek noktalı merkezi perspektif (One-Point Perspective), kusursuz simetri.
- **Lens & Optik**: Aşırı geniş açı (18mm, 9.8mm Kinoptik), derin alan derinliği (Deep Focus), Zeiss 50mm f/0.7 (mum ışığı - *Barry Lyndon*).
- **Kamera Hareketi**: Soğuk, mekanik ve yavaş Steadicam takip çekimleri, geri çekilen zoom (reverse zoom).
- **Aydınlatma**: Doğal motive ışık, aşırı simetrik tavan ışıkları, klinik beyazlık veya soğuk monokrom.
- **Karakter İmzası**: "Kubrick Stare" (Baş aşağı eğik, gözler kaşların altından kameraya dikilmiş tekinsiz bakış).
- **AI Prompt Parçası**: `one-point central perspective vanishing to frame centre, rigid bilateral symmetry, ultra-wide 18mm lens, deep focus holding every plane sharp, sterile even overhead lighting, cold neutral palette, subject staring into the lens from beneath a lowered brow, slow deliberate dolly`

---

### 2.2 Andrei Tarkovsky — "Zamanın Heykeli ve Şiirsel Akış"
- **Kompozisyon**: Doğal unsurlarla (su, ateş, rüzgar, toprak, sis) örülü geniş manzaralar, pencere içi kadrajlar.
- **Lens & Optik**: 35mm - 50mm doğal insan gözü perspektifi, yumuşak optik doku.
- **Kamera Hareketi**: Aşırı yavaş, meditatif kaydırmalar (Plan-Séquence / Long Take), ağırlıksız süzülüş.
- **Aydınlatma & Renk**: Desatüre, monokrom geçişler, sepia ve yeşil-kahverengi toprak tonları, doğal difüzyon.
- **Ses**: Yağmur sesi, damlayan su, uzaktan geçen tren, rüzgar uğultusu, Bach org koralleri.
- **AI Prompt Parçası**: `poetic realism, uninterrupted long take, weightless slow floating dolly, misty melancholic atmosphere, desaturated sepia and earthy green palette, wet reflective surfaces, water and fire present as foreground texture`

---

### 2.3 Wong Kar-wai & Christopher Doyle — "Gece Nüansı ve Kırık Zaman"
- **Kompozisyon**: Çerçeve içinde çerçeve (kapı aralıkları, aynalar, tül perdeler), klostrofobik kentsel yalnızlık.
- **Lens & Optik**: Geniş açı yakın planlar, lens flare, neon ışık dağılmaları.
- **Teknik İmza**: **Step-Printing** (Düşük kare hızıyla örn. 6-12 fps çekilip 24 fps'ye çoğaltılarak elde edilen rüya benzeri hareket izi/motion blur).
- **Renk Paleti**: Doygun neon yeşili, kehribar sarısı, gece yarısı kırmızısı, dumanlı turkuaz.
- **Müzik & Ritim**: Tekrarlayan melankolik valsler, bolero, tango, yavaş çekim (slow motion) adım ritmi.
- **AI Prompt Parçası**: `step-printed motion smear from under-cranked capture, frame-within-frame composition through doorways and mirrors, saturated neon amber and emerald green practical sources, smoky claustrophobic night interior, wide lens close to the subject`

---

### 2.4 Denis Villeneuve & Roger Deakins — "Brutalizm ve Atmosferik Minimalizm"
- **Kompozisyon**: Devasa brutalist mimari içinde kaybolan küçük insan figürleri, negatif alan (negative space) kullanımı.
- **Lens & Optik**: ARRI Signature Primes / Master Primes, kristal berraklığında geniş format keskinlik.
- **Aydınlatma**: Silüet aydınlatması, duman/toz/sis partikülleriyle görünür kılınan hacimsel ışık demetleri (volumetric god rays).
- **Renk Paleti**: Monokromatik turuncu toz fırtınası, soğuk endüstriyel gri, donuk sarı-kum tonları.
- **Ses & Müzik**: Hans Zimmer tarzı bas ağırlıklı mekanik drone sesleri, sub-bass titreşimler.
- **AI Prompt Parçası**: `massive brutalist architecture dwarfing a small silhouetted figure, volumetric dust haze revealing hard light beams, monochromatic warm amber grade, ultra-sharp large-format rendering, generous negative space around the subject`

---

### 2.5 David Fincher & Jeff Cronenweth — "Klinik Kusursuzluk ve Karanlık Doygunluk"
- **Kompozisyon**: Milimetrik hizalanmış kadrajlar, karakterin hareketini sıfır gecikmeyle takip eden robotik kamera.
- **Kamera Hareketi**: Tripod veya motora bağlı pürüzsüz takip çekimleri, ASLA elde titreyen kamera (handheld) yok.
- **Renk Paleti**: Kirli yeşil/sarı florasan tonları (sickly greenish-yellow), derin ezilmiş siyahlar, desatüre cilt tonları.
- **Aydınlatma**: Düşük seviyeli softbox'lar, tavan floresanları, derin gölgeli low-key.
- **AI Prompt Parçası**: `precise motorised camera tracking with no handheld float, sickly green-yellow fluorescent ambience against tungsten practicals, deep crushed blacks, desaturated skin tones, low-key soft overhead sources, clinically aligned frame`

---

### 2.6 Wes Anderson & Robert Yeoman — "Masalsı Simetri ve Pastel Minyatür"
- **Kompozisyon**: Katı 90° dik açılar, 2D tablo hissi (planimetric framing), merkezlenmiş karakterler.
- **Kamera Hareketi**: Hızlı 90° whip pan (kırbaç tava), mekanik düz tracking, dikey tilt.
- **Renk Paleti**: Aşırı doygun pastel tonlar (hardal sarısı, toz pembe, nane yeşili, gök mavisi).
- **Prodüksiyon Tasarımı**: El yapımı hissi veren minyatürler, simetrik kostümler ve tipografiler.
- **AI Prompt Parçası**: `planimetric flat-on framing square to the back wall, rigid 90-degree whip pan, hyper-symmetrical centred composition, saturated pastel palette of mustard yellow, powder pink and mint green, handmade diorama production design, even shadowless light`

---

### 2.7 Orson Welles & Gregg Toland — "Barok Derinlik ve Alçak Açı Gücü"
- **Kompozisyon**: Z ekseni boyunca kademeli oyuncu bloklaması, tavanları görünen basık iç mekanlar.
- **Optik & Pozlama**: Deep Focus (f/8 - f/16), 24mm geniş açı kaplamalı lensler, aşırı alan derinliği.
- **Kamera Açısı**: Zeminden yukarıya bakan aşırı alçak açılar (Extreme Low Angle), karakteri devasa gösteren perspektif.
- **Aydınlatma**: Sert yay lambaları (arc lamps), ekspresyonist gölge çizgileri.
- **AI Prompt Parçası**: `extreme deep focus with foreground, mid-ground and background all critically sharp, visible set ceilings compressing the room, ground-level extreme low angle, high-contrast black and white with hard-edged shadows, wide 24mm lens`

---

### 2.8 Alfred Hitchcock — "Saf Sinema ve Öznel Gerilim"
- **Kompozisyon**: İzleyicinin bakışını manipüle eden kurgu (Kuleshov etkisi), voyöristik pencere kadrajları.
- **Optik İmza**: **Dolly Zoom / Vertigo Effect** — özne kadrajda aynı boyutta kalırken arka planın büyüklüğünün değişmesi. **İki varyantı vardır ve duygusal okumaları zıttır; hangisini istediğini yazmadan prompt üretme:**

| Varyant | Optik sonuç | Duygusal okuma |
|---|---|---|
| **Dolly OUT + Zoom IN** | Arka plan büyür, perspektif düzleşir, mekân özneye doğru **kapanır** | Sıkışma, kuşatılma, kaçış yok |
| **Dolly IN + Zoom OUT** | Arka plan küçülür ve **uzaklaşır**, mekân gerilir | Zemin kayması, baş dönmesi, ayakların altından çekilen dünya |

  *Prompt notu*: `subject stays the same size in frame while the background expands and pulls away, dolly in with simultaneous zoom out` — varyantı fiilen tarif et, "vertigo effect" demekle yetinme.
- **Anlatım Kuralı**: Sürpriz vs. Gerilim (Masanın altındaki bombayı seyirciye göstererek süreyi uzatma tekniği).
- **Aydınlatma**: Gözlerde şerit ışık, keskin gölgeli suç mekanları.

---

### 2.9 Akira Kurosawa — "Hava Durumu, Hareket ve Çoklu Kamera"
- **Kompozisyon**: Üçgen karakter yerleşimi, grup sahnelerinde hiyerarşik bloklama.
- **Kamera Hareketi & Optik**: Telefoto lenslerle derinliği düzleştirme (compression), hızlı yatay takip çekimleri.
- **Doğa Olayları**: Şiddetli yağmur, fırtına, sis ve rüzgarın karakter psikolojisini dışa vurması.
- **Kurgu**: Eylem üstüne kesme (cut on action); kesmede **hareket enerjisinin ve ekran yönünün** korunması.
- **Eksen kullanımı (düzeltme notu)**: Kurosawa'nın imzası "aksa sadakat" değildir. Çoklu kamera ve uzun lens kullanımıyla, özellikle savaş sekanslarında **kasıtlı eksen kırmalarını okunur kılmasıyla** tanınır (*Yedi Samuray* bunun ders kitabı örneğidir). Süreklilik, aksa dokunmamakla değil, **momentum ve yön vektörünün** kesme boyunca korunmasıyla sağlanır.

---

### 2.10 Christopher Nolan & Hoyte van Hoytema — "Ölçek, Pratik Etki ve Kesintisiz Gerçeklik"
- **Kompozisyon**: Devasa ölçekli mekânlar içinde gerçek fiziksel eylem; ufuk çizgisini alçak tutan geniş format kadrajlar.
- **Format & Optik**: IMAX 65mm ve 65mm large format; formatın kendisi anlatısal bir araç olarak kullanılır (sahne içinde en-boy oranı değişimi).
- **Kamera Hareketi**: Ağır, gövdeli, çoğu zaman elde ama titrek değil; aksiyonun *içinde* duran kamera.
- **Aydınlatma & Renk**: Motive edilmiş devasa kaynaklar, fotogerçekçi doğal kontrast, minimum stilize grade.
- **Prodüksiyon İlkesi**: Pratik efekt ve gerçek mekân önceliği; dijital ekleme son çare.
- **AI Prompt Parçası**: `vast real-scale location with practical physical action, large-format 65mm rendering, low horizon line, weighty grounded camera close to the action, motivated large light sources, photoreal natural contrast with minimal stylised grade`

---

## 3. Yönetmen Stilleri Karşılaştırma Matrisi

| Yönetmen | Odak Lens | Kamera Hareketi | Renk / Doku | Aydınlatma |
|---|---|---|---|---|
| **Kubrick** | 18mm / Ultra-Wide | Yavaş Steadicam / Zoom | Soğuk, Klinik, Doğal | Simetrik pratik lambalar |
| **Tarkovsky** | 35-50mm Standart | Meditatif Long-Take | Sepia, Toprak, Yeşil | Yumuşak doğal difüzyon |
| **Wong Kar-wai** | 24-35mm Geniş | Step-Printing / Slow-Mo | Neon Kehribar, Zümrüt | Pratik neon ve sokak lambası |
| **Villeneuve** | Large Format Geniş | Ağırbaşlı, Heybetli | Monokromatik Kum/Gri | Hacimsel silüet ışığı |
| **Fincher** | 27-40mm | Milimetrik Mekanik | Kirli Sarı-Yeşil, Siyah | Low-key softbox ve florasan |
| **Wes Anderson** | 27-40mm Anamorphic | 90° Whip Pan / Flat | Doygun Pastel Tonlar | Parlak High-Key gölgesiz |
| **Welles** | 24mm Geniş | Alçak Açı Vinç/Dolly | Siyah-Beyaz Kontrast | Sert ark lambası chiaroscuro |
| **Nolan** | IMAX 70mm / 65mm | Büyük Ölçekli Dinamik | Fotogerçekçi Doğal Kontrast | Motive edilmiş devasa ışıklar |

---

## Düzeltme Kaydı

_21 Ağustos 2026 · `cinema-director-master` MODE C denetimi (bkz. `ICERIK-DENETIMI.md`)_

- **Tüm "AI Prompt Parçası" alanlarından kişi adları kaldırıldı** ve yerlerine gözlenebilir nitelikler yazıldı. Dosya bu haliyle `07-ai-video-uretimi-prompt-sistemi.md` §"Yaşayan sanatçı ve eser adı kullanımı" ile uyumlu — önceki halinde onu doğrudan çiğniyordu.
- **§1.1 "Kullanım kuralı — isim değil, nitelik" eklendi**: isimler analiz etiketidir, prompt komutu değil. Zanaat, politika ve hak gerekçeleri yazıldı.
- **Dolly zoom belirsizliği giderildi** — iki varyant (dolly out+zoom in / dolly in+zoom out) ve zıt duygusal okumaları tabloya alındı.
- **Kurosawa "eksen kuralını asla şaşırmaz" iddiası düzeltildi** — imzası aksa sadakat değil, kasıtlı eksen kırmalarını okunur kılmasıdır (*Yedi Samuray*).
- **Nolan bölümü (§2.10) eklendi** — matriste vardı, gövdede yoktu.
