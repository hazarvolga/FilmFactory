# Sinema Ses Mühendisliği ve Psikoakustik Referansı

Bu modül, `references/ses-tasarimi.md` ve `references/capp/sound-music.md` uygulama hatlarını çağdaş sinema ses mühendisliği ilkeleriyle derinleştirir.

## 1. Michel Chion: Psikoakustik ve Üç Dinleme Modu

- **İşitsel-Görsel Sözleşme ve Sinkrezis (Synchresis):** Aynı karede eşleşen ses ve görüntü, fiziksel bağıntı olmasa bile beyinde tek olay olarak kaynaşır. AI kliplerde fiziksel ağırlık (Rendering) gerçek kayıttan çok doğru dokusal senkronla kurulur.
- **Akuzmatik Ses ve Acousmêtre:** Kaynağı kadraj dışında kalan ses (duvar ardı, üst kat, sis içi) en yüksek gerilim ve mekânsal genişlik üreticisidir.
- **Empatik / Anempatik Ses:** Sahnenin duygusunu destekleyen empatik sesin karşısında, trajediye kayıtsız kalan anempatik ses (sabit mekanik uğultu, neşeli radyo) soğuk ironi veya dehşet yaratır.
- **Üç Dinleme Modu:**
  1. **Nedensel (Causal):** Sesin fiziksel kaynağını belirleme (kapı, adım, rüzgâr).
  2. **Anlamsal (Semantic/Codal):** Konuşma, siren veya kod çözme.
  3. **İndirgenmiş (Reduced):** Kaynaktan bağımsız olarak yalnızca frekans, tını, zarf ve dokuyu analiz etme (ses tasarımcısının temel çalışma modu).

## 2. Miksaj Paradigmaları, SBR ve Spektral Oyma

- **Konuşma-Arka Plan Oranı (SBR):** Klasik **Verbokantrik** miksajda diyalog (DX) her zaman müzik ve efektlerin üzerinde tutulur; çağdaş **Empresyonist** (HDR Sound) miksajda ise atmosfer ve düşük frekanslı baskı bilinçli olarak diyalogla yarışır.

| Kriter | Klasik Verbokantrik | Çağdaş Empresyonist (HDR Sound) |
|---|---|---|
| Öncelik | Diyalog netliği (yüksek SBR) | Atmosfer ve bedensel titreşim |
| Diyalog rolü | Birincil anlatı kanalı | Sahnenin çevresel ses katmanlarından biri |
| Maskeleme riski | Düşük (1-3 kHz korunur) | Yüksek (100-500 Hz yoğunluğu vokali örter) |

- **Frekans Maskelemesi ve Spektral Oyma:** Yoğun 100-500 Hz müzik/efekt enerjisi insan sesinin temelini (150-300 Hz) ve anlaşılabilirlik formantlarını (1-3 kHz) baziler zar üzerinde maskeler. Geniş bantlı sidechain sıkıştırma tüm müziği pompalamak yerine, diyalog varken MX/FX/AMB bus'larında **1-3 kHz** ve gerekirse **200-350 Hz** bandı dinamik olarak 2-4 dB oyulur (`mix.py` / Fairlight).
- **5 Bantlı Sinema EQ Haritası:**
  - `20-60 Hz` (Sub-bass / LFE): Sinema gümbürtüsü, fiziksel ağırlık (DX ve AMB'de 80-100 Hz HPF ile temizlenir).
  - `60-250 Hz` (Bass): Beden ve sıcaklık (çamurlanma bölgesi; 150-300 Hz vokal temeliyle çakışır).
  - `250 Hz-2 kHz` (Midrange): Konuşma gövdesi ve temel enstrümanlar.
  - `2-5 kHz` (Presence): Vokal anlaşılabilirliği, sert saldırı ve yakınlık.
  - `5 kHz+` (Air): Açıklık, nefes, mekân parlaklığı.

## 3. 5-Bus Mimarisi, Murch "Rule of 2" ve Entegre Ses Kuşağı

- **5 Ayrı Bus (`DX / MX / FX / FOL / AMB`):** Foley (`FOL`: ayak, kumaş, el-nesne) sert efektlerden (`FX`: patlama, top, motor) ayrı bus'ta tutulur; böylece yakın alan materyal EQ'su ve oda yankısı bağımsız yönetilir.
- **Walter Murch "Rule of 2" (Yoğun Berraklık):** İnsan beyni aynı anda en fazla **iki** karmaşık ön plan ses kaynağını rasyonel olarak ayrıştırabilir; üçüncü ön plan katmanı dokusal gürültüye dönüşür. Oda tonu/ambiyans yatak sayılır, ön plan sayılmaz.
- **3 Katmanlı Sert Efekt ("Weaving"):** Etkili bir sert efekt (silah, top atışı, kapı çarpması) tek klipten kurulmaz; en az 3 tamamlayıcı katman dokunur: (1) keskin transient/darbe, (2) orta frekanslı mekanik gövde, (3) alt frekanslı (sub-bass) kuyruk ve mekân yankısı.
- **Entegre Ses Kuşağı (Kulezic-Wilson) ve Tonal Karşıtlık (Ben Burtt):** Müzik ile ses tasarımı arasındaki duvar eritilir (düşük frekanslı gemi/havalandırma uğultusu bas partisi, ritmik foley perküsyon görevi görür). Melodramatik skor yerine **Çekiniklik Estetiği (Aesthetics of Reticence)** uygulanabilir. Karşıt güçlerin efektleri bilinçli tonal gerilimle (minör/triton drone vs sıcak organik tını) ayrıştırılabilir.

## 4. Mekân Akustiği, Worldizing ve Mesafe Sönümlemesi

- **Worldizing ve Konvolüsyon IR (`afir`):** Ham TTS, ADR ve kuru foley sentetik `aecho` ile değil, sahnenin gerçek hacmine uyan ortak bir **Impulse Response (IR)** konvolüsyonuyla (FFmpeg `afir` veya Fairlight Convolution) aynı akustik mekâna yerleştirilir.
- **Atmosferik Emilim (Zone of Interest 150 m Kuralı):** Uzak bir ses kaynağı (ör. 150 m ötedeki liman veya duvar ardı) yalnızca desibel düşürülerek uzaklaştırılmaz. Hava molekülleri yüksek frekansları hızla emer, bas frekanslar ise duvarları aşar; mesafe arttıkça fiziksel **alçak geçiren filtre (LPF) kesimi** aşağı çekilir.
- **Room Tone ve J/L-Cut Köprüleri:** Sessizlik dijital sıfır değil, mekânın **Room Tone** yatağıdır. Sahne kesmelerinde J-cut (sonraki mekânın sesi önce girer) ve L-cut (önceki ses yeni karede sarkar) ile görsel geçişler akustik olarak dikilir; trans-diegetik geçişlerle (skor -> sahne içi kaynak veya tersi) anlatı akışı güçlendirilir.

## 5. Sub-Bas, Mono Uyumluluğu ve Teslimat Standartları

- **Sub-Bas Mono Toplama (`<100 Hz`) ve Faz Kontrolü (`aphasemeter`):** 80-100 Hz altındaki alt bas enerji merkeze (mono) toplanır; 5.1/Atmos'tan 2.0 stereo ve telefon hoparlörüne düşüşte (downmix) faz iptali ve bas kaybı önlenir. Final mikste `aphasemeter` ile faz korelasyonu (+0,5 üstü) doğrulanır.
- **Platform Loudness ve True-Peak Hedefleri:**

| Hedef | Loudness | True Peak | LRA / Not |
|---|---|---|---|
| YouTube / Web / Sosyal | `-14 LUFS` integrated | `-1.0 dBTP` | LRA 7-11; telefon/mono netliği zorunlu |
| EBU R128 (AB Yayın) | `-23 LUFS` (±1 LU) | `-1.0 dBTP` | LRA 10-15 |
| ATSC A/85 (ABD Yayın) | `-24 LKFS` | `-2.0 dBTP` | LRA 10-15 |
| Netflix | **`-27 LKFS` (dialog-gated)** | **`-2.0 dBTP`** | Düz integrated değil, konuşma kapılı ölçüm |
| Sinema Referans | `-27 LKFS` / 85 dB SPL | **`-2.0 dBTP`** | LRA 18-20 (geniş dinamik aralık) |

- **Dinamik Aralık Uyarısı:** Geniş aralıklı sinema miksi (LRA 18-20) doğrudan YouTube/mobil `-14 LUFS` hedefine tek geçişte basılmaz; ayrı streaming trim pass ile SBR korunur.
