# cinema-make — İçerik Denetimi (MODE C)

_Tarih: 21 Ağustos 2026_
_Yöntem: `cinema-director-master` MODE C — sinema bilgisinin mesleki doğruluk denetimi._
_Kapsam: 02, 08, 09, 11 numaralı dosyaların tam okunması; 01, 03, 04, 05, 06, 07, 10, 12 taranması._
_Not: Bu belge kapsam/eksik-konu analizi değildir. Burada sorulan tek soru şudur: **yazılanlar doğru mu?**_

---

_**DURUM: KAPANDI — 21 Ağustos 2026.** Aşağıdaki 18 bulgunun tamamı ilgili dosyalara işlendi._
_Her düzeltilmiş dosyanın sonunda bir `## Düzeltme Kaydı` bölümü vardır; bu rapor artık açık iş listesi değil, **kayıt**tır._

| Dosya | İşlenen bulgu |
|---|---|
| `film-theory/11-yonetmen-stilleri-ve-gorsel-diller.md` | 1.1 · 3.8 · 3.9 · 3.10 |
| `cinematography/02-goruntu-yonetimi-ve-kamera.md` | 1.3 · 1.4 · 2.1 · 2.2 · 2.3 · 2.4 · 2.5 · 2.6 · 3.6 · 3.7 |
| `editing/08-kurgu-ve-post-produksiyon.md` | 1.2 · 3.4 · 3.5 · 3.11 · 3.12 · 3.13 |
| `cinematography/09-aydinlatma-isik-tasarimi.md` | 3.1 · 3.2 · 3.3 |

---

## 0. Genel hüküm

Kütüphanenin sinema bilgisi **ortalamanın belirgin üstünde.** Yaygın hataların birçoğuna düşmemiş: ışığın sertliğini kaynağın *görünen* boyutuna bağlaması doğru; Murch'ün altı kriterinin yüzdeleri doğru; ışık oranı ↔ stop tablosu doğru; step-printing tarifi doğru; Toland'ın Oscar'ı, ofis boy başlangıcı ve Welles'in ortak jenerik kartı doğru; `deep focus` ile `deep space staging` ayrımını yapması ise çoğu popüler kaynağın atladığı bir incelik.

Buna karşılık **18 hata veya kusur** tespit ettim. Bunların dördü ciddi, altısı içerik hatası, kalanı kusur veya iç tutarsızlık. En önemlisi bir bilgi hatası değil, bir **iç çelişki**: kütüphanenin 11 numaralı dosyası, aynı kütüphanenin 07 numaralı dosyasının açıkça yasakladığı şeyi yapıyor.

---

## 1. CİDDİ — önce bunlar

### 1.1 Dosya 11, dosya 07 ile doğrudan çelişiyor (yaşayan yönetmen adıyla prompt)

11 numaralı dosyadaki her yönetmen bölümü bir **"AI Prompt Parçası"** ile bitiyor ve bu parçalar yönetmen/görüntü yönetmeni adını doğrudan taklit komutu olarak kullanıyor:

- `Stanley Kubrick style, ... Kubrick stare expression`
- `Wong Kar-wai style, Christopher Doyle cinematography`
- `Denis Villeneuve and Roger Deakins aesthetic`
- `David Fincher style`
- `Wes Anderson aesthetic`

Oysa aynı kütüphanenin **07 §"Yaşayan sanatçı ve eser adı kullanımı"** bölümü şunu yazıyor:

> "Yönetmen veya korunan eser adını doğrudan taklit komutu olarak kullanmak yerine gözlenebilir görsel nitelikleri yazmak tercih edilmelidir: kompozisyon, lens, ışık yönü, kamera ritmi, renk ilişkisi ve materyal dokusu."

`cinema-director-master`'ın 7. çekirdek ilkesi de aynı şeyi söylüyor: *akımlar ve yönetmenler kostüm değil sözlüktür.*

Villeneuve, Deakins, Fincher, Wes Anderson, Wong Kar-wai ve Doyle **yaşıyor.** Bu üç ayrı sorun üretiyor:

1. **Politika riski** — sağlayıcılar adlandırılmış sanatçı stili taleplerini giderek daha sık engelliyor. Bu proje zaten "prominent people" reddi yedi.
2. **Zanaat zayıflığı** — bir isim, modelin eğitim verisindeki ortalama çağrışıma çözünür. "Deakins aesthetic" hangi ışık yönünü, hangi kontrast oranını, hangi lens boyunu ister? Belirsiz. Model her seferinde farklı yorumlar; kontrol edilemez.
3. **Kütüphane kendi kendini yalanlıyor** — hangi dosya doğru?

**Düzeltmesi ucuz ve kayıpsız:** doğru betimlemeler zaten her bölümün içinde var (Kompozisyon, Lens & Optik, Aydınlatma, Renk Paleti satırları). Yapılacak tek şey prompt parçasından **isim token'larını silmek**, kalan gözlenebilir nitelikleri bırakmak. Örnek — Villeneuve satırı için:

- Şu an: `Denis Villeneuve and Roger Deakins aesthetic, massive brutalist architecture, miniature silhouette protagonist, volumetric dust haze, monochromatic warm amber grade, ultra-sharp large format look`
- Olması gereken: `massive brutalist architecture dwarfing a small silhouetted figure, volumetric dust haze revealing light beams, monochromatic warm amber grade, ultra-sharp large-format rendering, deep negative space`

İkincisi daha uzun değil, daha **belirleyici** — ve hiçbir hak sahibinin adını taşımıyor.

### 1.2 HDR/SDR trim yönü ters (08 §8)

DI süreç listesinde:

> `5. HDR Trim → SDR'dan HDR versiyonu türetme`

**Yön ters.** Standart DI pratiği HDR master'da derecelendirip **HDR'dan SDR'ı türetmektir** (SDR trim pass). Tersi fiziksel olarak mümkün değil: SDR master'da kırpılmış olan highlight bilgisi yoktur, yoktan HDR üretemezsiniz.

Doğrusu: *HDR master → SDR trim pass → her ikisi ayrı QC.*

Bu, kod yazarken doğrudan yanlış bir boru hattı kurdurabilecek bir hata.

### 1.3 Lens kaplama tablosu ters — ve dosya kendisiyle çelişiyor (02 §4)

| Tablodaki hâli | Sorun |
|---|---|
| `Vintage coated → Flare, vignette, sıcak` | Vintage lensler tipik olarak **kaplamasız veya tek kat kaplamalı**; flare'ın sebebi tam da kaplamanın yokluğu |
| `Modern uncoated → Flare kontrolsüz` | **Böyle bir kategori yok.** Hiçbir üretici kaplamasız modern sinema lensi üretmiyor |

Doğru üçlü şudur: *kaplamasız / tek kat (vintage) → düşük kontrast, güçlü flare* · *çok katlı (modern) → yüksek kontrast, kontrollü flare* · *kasıtlı düşük kontrast (modern "vintage-ized" seriler, difüzyon filtreleri)*.

Üstelik **aynı dosyanın §8.2'si doğrusunu söylüyor**: Toland'ın "Kaplamalı Lensler (Coated Lenses): Parlamayı (flare) **önleyip** ışık geçirgenliğini artıran erken AR kaplamalar". §4 ile §8.2 birbirini yalanlıyor.

### 1.4 Shot ölçeği merdiveni eksik — ve bu bir lint kuralını bozuyor (02 §1)

Listelenen: `EWS → WS → MS → MCU → CU → ECU` (6 kademe).

Eksik olanlar: **FS/LS (Full Shot / Long Shot)** ve **MLS / Cowboy (Amerikan planı)**. Ayrıca `Two-shot` gibi ilişkisel tanımlar yok.

Bu yalnızca eksiklik değil, **hesap bozuyor.** Hem `cinema-director-master`'ın kalite listesi hem de bizim §14'te tasarladığımız lint kuralı şunu söylüyor: *kesmede boyutlar en az 2 kademe değişmeli.* Eksik merdivende "2 kademe" yanlış hesaplanır — gerçekte komşu olan iki plan sistem tarafından "yeterince farklı" sayılır ve tersi de olur.

Standart merdiven: `ECU · CU · MCU · MS · MLS · FS · WS · EWS` (8 kademe).

---

## 2. İÇERİK HATALARI

### 2.1 Anamorfik bokeh yönü yanlış (02 §4)

Tabloda: `Bokeh şekli | Anamorfik: Yatay oval`.

Anamorfik bokeh **dikey ovaldir** — boyu eninden uzun. Sebep: lens yatay ekseni sıkıştırarak kaydeder; desqueeze aşamasında görüntü yatay olarak gerildiğinde odak dışı daireler dikey elips olarak kalır. Bu, anamorfiğin en tanınan görsel imzalarından biri, dolayısıyla yön hatası fark edilir bir hata.

(Aynı satırdaki `Lens flare | Yatay mavi/amber` **doğru** — flare gerçekten yatay.)

### 2.2 "Anamorfik = 2.39:1" eşitlemesi (02 §4)

Anamorfik bir **sıkıştırma oranıdır** (2x, 1.8x, 1.5x, 1.33x), en-boy oranı değil. 4-perf S35 üzerinde 2x anamorfik 2.39:1 verir; ancak 16:9 sensörler üzerinde 1.33x veya 1.5x anamorfik bambaşka hesapla aynı sonuca ulaşır. Modern cam kullanıldığında bu eşitleme kırılır. Doğrusu: *sıkıştırma oranı × sensör en-boy oranı = teslim oranı.*

### 2.3 Waveform birimi hatalı (02 §6)

Tabloda: `Waveform | Luma seviye monitörü | 0-1023 IRE arası`.

**IRE 0–100 aralığında bir yüzde birimidir.** `0–1023` ise 10-bit **kod değeri** aralığıdır. İkisi aynı satırda birleştirilemez. Doğrusu: "0–100 IRE" ya da "0–1023 kod değeri (10-bit)".

### 2.4 Zebra tarifi yanlış (02 §6)

`Zebra | Aşırı pozlama uyarısı | %70-100 arası kırmızı`.

Zebra **kırmızı değildir** — adı üstünde, diyagonal siyah-beyaz şeritlerdir. Ayrıca iki farklı amacı karıştırıyor: **%70 civarı** cilt tonu referansı içindir (aşırı pozlama uyarısı değil), **%95–100** clipping uyarısıdır. Tek bir aralık olarak yazmak ikisini de bozuyor.

### 2.5 ISO/EI tavsiyesi fotoğrafçılık alışkanlığı (02 §6)

`ISO/EI | 400-800 (gün ışığı), 1600+ (gece)`.

Sinema kameralarında EI gün/gece diye değiştirilmez. ALEXA'nın native EI'si 800'dür ve **base EI'de kalmak** dinamik aralığın highlight/shadow arasındaki dağılımını korur; ışık ND ve diyaframla yönetilir. EI'yi yükseltmek highlight payını azaltır. Bu tavsiye, dosyanın kendi §3'ündeki "EI 160–6400, Enhanced Sensitivity 2560–6400" bilgisiyle de örtüşmüyor.

Aynı satırdaki `Histogram → ETTR` de tartışmalı: ETTR bir **RAW fotoğraf** tekniğidir; log kaydında standart pratik false color ile orta gri ve cilt tonunu yerine oturtmaktır. Log'da ETTR uygulamak highlight kırpma riski yaratır.

### 2.6 "f/22 → Toland seviyesi derin odak" (02 §5)

Aynı dosyanın §8.2'si Toland'ın **f/8 – f/16** aralığında çalıştığını yazıyor. §5 ise f/22'yi "Toland seviyesi" diye etiketliyor — iç çelişki.

Teknik olarak da yanlış yönlendirici: 35mm formatta f/16'nın ötesinde **kırınım (diffraction)** devreye girer ve görüntü *bütün olarak* yumuşamaya başlar. Yani f/22, "daha derin odak" karşılığında genel keskinliği düşürür. Derin odağın bedeli sonsuz değildir.

---

## 3. KUSURLAR VE İÇ TUTARSIZLIKLAR

### 3.1 Üç noktalı ışık şeması kendi etiketiyle çelişiyor (09 §2.1)

ASCII şemada `[Back Light / Rim Light]` **kameranın altına**, yani karakterin *önüne* çizilmiş. Etiket ise doğru şeyi söylüyor: "(Karakterin arkasında)". Şema ile etiket birbirini yalanlıyor; şemaya bakarak öğrenen biri backlight'ı yanlış yere kurar.

Ayrıca Key ve Fill simetrik olarak 45°'de çizilmiş; bu görsel olarak 1:1 oran ima ediyor ve §1.4'teki oran tablosuyla çelişiyor. Fill tipik olarak daha zayıf ve çoğu zaman lens eksenine daha yakındır.

### 3.2 Kicker ile eye light aynı madde sayılmış (09 §2.1)

`4. Kicker / Eye Light (Catchlight)` — bunlar **iki farklı ışık**:

- **Kicker**: key'in karşı tarafından, arka-yandan gelen kenar ışığı; yüzü arka plandan ayırır.
- **Eye light**: lense yakın, çok düşük seviyeli küçük kaynak; yalnızca gözde catchlight üretir, pozlamayı neredeyse hiç değiştirmez.

### 3.3 AI ışık promptlarında sayısal oran kullanılıyor (09 §4)

Prompt kütüphanesindeki örnekler `4:1 contrast ratio` ve `16:1 lighting ratio` ifadelerini **prompt metninin içine** koyuyor.

Video modelleri stop hesabı yapmaz. Bu token'lar en iyi ihtimalle gürültü, en kötü ihtimalle prompt'un ağırlığını asıl tanımlayıcı ifadelerden çalar — `cinema-director-master`'ın "sıfat spam'i" uyarısının tam da örneği.

Sayısal oran **look bible'da** durmalı (insan kararı), prompt'a ise **gözlenebilir sonucu** yazılmalı: `deep shadow on the fill side, only the edge of the cheek reading against black` gibi.

### 3.4 Murch, ağırlıklı puan kartı gibi sunulmuş (08 §1)

Yüzdeler doğru (51/23/10/7/5/4). Ama tablo başlığı "Kesme Kuralları" ve sunum bir skor kartı gibi. Murch'ün asıl operasyonel önermesi bu değil: altısını birden tutturamıyorsan **alttan feda et** — ve duygu (%51) tek başına alttaki beşinin toplamından (%49) ağır basar. Yüzdeler bir puanlama şeması değil, bir **feda hiyerarşisidir.** Şu hâliyle asıl kullanım bilgisi kayboluyor.

### 3.5 J-Cut / L-Cut'a sabit duygu atanmış (08 §2)

Tanımlar doğru. Ama "Dramatik Etki" sütunu J-Cut'a "merak", L-Cut'a **"pişmanlık, echo"** atıyor. J ve L kesme birer **ses yerleştirme tekniğidir**, duygusal değil işlevseldir; aynı L-cut bir sahnede pişmanlık, diğerinde tehdit, üçüncüsünde komedi üretir. Sabit duygu ataması öğreneni yanlış yönlendirir.

### 3.6 ALEXA 35 ile ALEXA 35 Xtreme karışmış (02 §3)

Doküman "ARRI ALEXA 35" başlığı altında `Sensor Overdrive: 2K'da 660 fps (ARRICORE codec ile)` yazıyor. ARRICORE ve yüksek kare hızları ARRI'nin **ALEXA 35 Xtreme** modeliyle duyurulan özellikler; temel ALEXA 35'in kare hızı bundan belirgin düşüktür.

Bu satır, model adı ve **doğrulama tarihi** ile birlikte yeniden yazılmalı — hangi gövde, hangi mod, hangi codec.

### 3.7 "Hollywood tarihinde ilk kez tavanlı setler" (02 §8.2)

Yaygın bir efsane. *Citizen Kane* tavanlı setleri **yaygınlaştırdı**, icat etmedi — Stroheim'in *Greed*'i (1924) dahil daha önceki örnekler var. "İlk kez" yerine "yaygınlaştırdı / kanonlaştırdı" doğru ifadedir.

Aynı bölümdeki diğer iddialar (Oscar, ofis boy başlangıcı, ortak jenerik kartı) doğru — sadece bu tek cümle abartılı.

### 3.8 Kurosawa "eksen kuralını asla şaşırmaz" (11 §2.9)

Tartışmalı, hatta tersi savunulabilir. Kurosawa çoklu kamera ve uzun lens kullanımıyla, özellikle savaş sahnelerinde **kasıtlı eksen kırmalarıyla** bilinir; *Yedi Samuray*'da bunun ders kitabına giren örnekleri var. Kurosawa'nın imzası "eksene sadakat" değil, **yön ve hareket enerjisinin kesmede korunmasıdır** — bu farklı ve daha doğru bir ifadedir.

### 3.9 Dolly zoom tarifi belirsiz (11 §2.8)

`Kamera geri giderken zoom in yapılmasıyla oluşan arka plan genleşmesi.`

Efektin **iki varyantı** var ve duygusal okumaları zıt:

| Varyant | Sonuç |
|---|---|
| Dolly **out** + zoom **in** | Arka plan büyür, mekân özneye doğru **kapanır** — sıkışma, boğulma |
| Dolly **in** + zoom **out** | Arka plan uzaklaşır, mekân **açılır/gerilir** — zemin kayması, baş dönmesi |

Doküman birinci varyantı yazıp ikincisinin duygusunu ("genleşme") tarif ediyor. Prompt üretmek için kullanılacak bir kaynakta bu ayrım yapılmalı, çünkü yanlış varyant tam ters duyguyu verir.

### 3.10 Nolan matriste var, gövdede yok (11)

§2'de 9 yönetmen bölümü var; §3'teki karşılaştırma matrisinde 10 satır — Nolan yalnızca matriste. Ya bölümü yazılmalı ya matristen çıkarılmalı.

### 3.11 ffmpeg — üç pratik kusur (08 §5)

| Komut | Sorun |
|---|---|
| `-i raw.mp4 -ss … -to … -c copy` | `-c copy` ile kesme yalnız **keyframe**'de olur; istenen zaman kodundan kayar. Kare hassas kesim için yeniden kodlama gerekir. Uyarı yok |
| `crop=ih*9/16:ih` (16:9 → 9:16) | Kör merkez kırpma. Özne merkezde değilse kadraj dışında kalır. Doğrusu: 9:16 kadrajı **shot list aşamasında** planlamak ve kritik aksiyonu merkeze almak |
| `loudnorm=I=-16` | Tek geçişli mod daha az isabetli (profesyonel kullanım iki geçişlidir). Ayrıca **-16 LUFS**, dokümanın kendi teslimat bölümündeki EBU R128 (-23 LUFS) ve Netflix (-27 LKFS) hedefleriyle çelişiyor |

### 3.12 DCP bit rate ve renk ifadesi (08 §7)

- `Bit Rate: 250 Mbps (2K) / 500 Mbps (4K)` — DCI spesifikasyonu paket için **250 Mbit/s** tavan koyar; çözünürlükten bağımsızdır. 500 standart değil.
- `Renk: DCI-P3, XYZ renk uzayı` — ikisi aynı şey değil. DCP **X'Y'Z'** olarak kodlanır (gamma 2.6); **DCI-P3** ise projeksiyon hedefidir. "X'Y'Z' kodlama, DCI-P3 hedef" şeklinde ayrılmalı.

### 3.13 RED "IPP2" log formatı sanılmış (08 §8)

Tabloda `RED | Log Formatı: IPP2`. IPP2 bir **görüntü işleme boru hattıdır** (Image Processing Pipeline 2), log eğrisi değil. RED'in log eğrisi **Log3G10**, renk uzayı **REDWideGamutRGB**'dir.

---

## 4. Öncelik sırası

| Sıra | Bulgu | Neden önce |
|---:|---|---|
| 1 | **1.1** dosya 11'in isimli prompt'ları | Kopyala-yapıştır edilmeye en yatkın içerik; politika + zanaat + iç çelişki üçlüsü. Düzeltme kayıpsız |
| 2 | **1.4** eksik shot merdiveni | Doğrudan lint kuralını bozuyor; şu an 28 planlık sekans üretiliyor |
| 3 | **1.2** HDR/SDR trim yönü | Yanlış boru hattı kurdurur |
| 4 | **1.3** lens kaplama tablosu | Dosya kendisiyle çelişiyor; öğrenen hangisine inanacağını bilemez |
| 5 | **3.3** prompt içindeki sayısal oranlar | Her ışık prompt'unu kirletiyor |
| 6 | **2.1 · 2.3 · 2.4 · 2.5 · 2.6** teknik hatalar | Tek satırlık düzeltmeler |
| 7 | **3.1 · 3.2** ışık şeması ve kicker/eye light | Şema yeniden çizilmeli |
| 8 | **3.11 · 3.12 · 3.13** ffmpeg ve teslimat | Uyarı satırı + üç düzeltme |
| 9 | **3.4 · 3.5** Murch ve J/L sunumu | Pedagojik; bilgi doğru, çerçeve yanlış |
| 10 | **3.6 · 3.7 · 3.8 · 3.9 · 3.10** atıf ve nüans | Kalite cilası |

---

## 5. Doğru olduğu için kayda geçirilenler

Denetim raporları yalnız hatayı listelediğinde kaynağın gerçek değeri görünmez. Aşağıdakiler **doğru** ve çoğu popüler kaynakta yanlış:

- **Işığın sertliği kaynağın görünen boyutuna bağlıdır** (09 §1.1) — "güçlü ışık = sert ışık" sanısına düşmemiş.
- **Işık oranı ↔ stop tablosu** (09 §1.4) — 1:1=0, 2:1=1, 4:1=2, 8:1=3, 16:1=4 stop; oranın `(key+fill):fill` olarak tanımlanması da doğru.
- **Murch yüzdeleri** (08 §1) — 51/23/10/7/5/4, kaynağına sadık.
- **Deep Focus ≠ Deep Space Staging** ayrımı (02 §8.1) — çoğu kaynağın atladığı, Bazin tartışmasını anlamak için zorunlu ayrım.
- **Step-printing tarifi** (11 §2.3) — düşük kare hızında çekip çoğaltma, doğru.
- **C-47'nin ahşap mandal olduğu** (09 §3.2) — sahici set bilgisi.
- **Toland biyografisi** (02 §8.2) — Oscar (*Wuthering Heights*, 1939), ofis boy başlangıcı, Welles'in eşit boyutlu ortak jenerik kartı: üçü de doğru.
- **07 §11'in tamamı** — sağlayıcı taktiğini evrensel kurala terfi ettirmeme disiplini ve "oynatılmış insan kabulü" ölçütü, kütüphanenin en olgun sayfası.

---

## 6. Tek cümlelik hüküm

Kütüphanenin sinema bilgisi sağlam; sorun **teknik ayrıntılarda birikmiş 18 kusur** ve bunların en ciddisi bir bilgi eksikliği değil, 11 numaralı dosyanın 07 numaralı dosyanın kendi kuralını çiğnemesi — düzeltilmesi en kolay, bekletilmesi en pahalı hata.
