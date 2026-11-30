# ✂️ Kurgu (Editing) ve Post-Prodüksiyon

> **Kaynak**: CAPP Pipeline Skill + Video Editing Skill + Endüstri standartları

---

## 1. Kurgu Felsefesi

> **Her kesme bir gerekçe taşır. Her çekim neyin önünde, neyin arkasında olduğunu bilir.**

### Walter Murch'ün Altı Kriteri — bir puan kartı değil, bir FEDA HİYERARŞİSİ

Yüzdeler bir skorlama şeması değildir. Murch'ün önermesi şudur: **ideal kesme altısını birden
tutturur; tutturamıyorsan ALTTAN feda et.** Yüzdelerin işlevi, neyin ne pahasına
bırakılabileceğini söylemektir.

| Öncelik | Kriter | Ağırlık | Feda edilebilir mi? |
|---|---|---|---|
| 1 | **Duygu** — İzleyicide doğru hissi uyandırıyor mu? | %51 | **Asla.** Tek başına alttaki beşinin toplamından (%49) ağır basar |
| 2 | **Hikaye** — Anlatıyı doğru ilerletiyor mu? | %23 | Neredeyse hiç |
| 3 | **Ritim** — Doğru anda mı kesiliyor? | %10 | Zorlarsa |
| 4 | **Bakış izi (Eye-trace)** — İzleyicinin gözü kadrajda nereye odaklanmış, kesmeden sonra nereye düşüyor? | %7 | Evet |
| 5 | **2D düzlem** — Ekran yönü ve 180° aks korunuyor mu? | %5 | Evet |
| 6 | **3D mekân** — Fiziksel uzamsal süreklilik korunuyor mu? | %4 | Önce bundan feda et |

> **Operasyonel okuma**: Doğru duyguyu veren ama aksı kıran bir kesme, aksa sadık ama duygusu
> ölü bir kesmeden **iyidir**. Murch'ün asıl söylediği budur ve tablonun tek başına yüzde
> listesi olarak okunması bu bilgiyi yok eder.

---

## 2. Kesme Türleri (Cut Types)

### Temel Kesme Türleri

| Kesme | Tanım | Dramatik Etki |
|---|---|---|
| **Hard Cut** | Anında geçiş | Enerji, ritim, abrupt değişim |
| **Match Cut** | Şekil/hareket eşleşmesi | Görsel zeka, tema bağlantısı |
| **Jump Cut** | Aynı shot içinde zaman atlama | Kaygı, ritim kırma, modernizm |
| **J-Cut** | Sonraki sahnenin sesi görüntüsünden **önce** başlar | *İşlevsel*: izleyiciyi bir sonraki mekâna hazırlar, geçişi yumuşatır. Duygusu sahneye göre değişir |
| **L-Cut** | Önceki sahnenin sesi yeni görüntünün **üstünde devam eder** | *İşlevsel*: biten sahnenin ağırlığını yeni kadraja taşır. Duygusu sahneye göre değişir |
| **Cross-Cut** | İki paralel aksiyon | Gerilim, zaman yarışı |
| **Cutaway** | Mekan dışı kesme | Bilgi, zaman atlama |
| **Insert** | Nesne/detay yakını | Önem vurgusu |
| **Reaction Shot** | Tepki çekimi | Empati, duygu transferi |
| **Invisible Cut** | Kusursuz sürekliliğe sahip kesme | Doğal akış |
| **Smash Cut** | Extreme contrast kesme | Şok, komedi, vurgu |

> **J/L kesme hakkında not**: Bunlar birer **ses yerleştirme tekniğidir**, duygusal değil
> işlevseldir. Aynı L-cut bir sahnede pişmanlık, diğerinde tehdit, üçüncüsünde komedi üretir.
> Sabit duygu ataması yanlış yönlendirir — duyguyu belirleyen kesmenin türü değil, iki
> sahnenin içeriğidir.

### Transition (Geçiş) Türleri

```
DISSOLVE (Çözünme) → Zamansal geçiş, rüya, anı
FADE TO BLACK     → Bölüm sonu, güçlü duraklama
IRIS IN/OUT       → Klasik sinema, odak noktası
WIPE              → Enerji, aksiyon, genre film
WHIP PAN          → Hızlı ortam değişimi, komedi
MATCH DISSOLVE    → İki benzer şekil arasında
```

---

## 3. Kurgu Ritmi ve Tempo

### Kesme Hızı ve Duygusal Etki

```
Hızlı Kesme (0.5-2 sn): Aksiyon, panik, kargaşa, enerji
Orta Kesme  (2-5 sn):   Diyalog, standart sahne
Yavaş Kesme (5-15 sn):  Drama, yalnızlık, düşünce
Uzun Plan (15sn+):      Gerçekçilik, meditasyon, sinematik güç
```

### Ritim İnşası Prensipleri

1. **Momentum**: Kesme hızını sahneden sahneye değiştir → nefes ver
2. **Kontrast**: Hızlı sahnenin ardından yavaş plan → amplifiye etki
3. **Beat**: Müzik ve diyalogla kesmeyi hizala
4. **Exhale/Inhale**: İzleyiciye nefes aldıran sahneler ekle

---

## 4. Kurgu İş Akışı (Workflow)

### Assembly → Fine Cut → Picture Lock

```
ASSEMBLY CUT    → Tüm çekimler kronolojik sırada, ham
    ↓
ROUGH CUT       → En iyi take seçildi, gereksizler çıktı
    ↓
FINE CUT        → Sahne ritmleri, diyalog temposu ayarlı
    ↓
DIRECTOR'S CUT  → Yönetmen versiyonu
    ↓
PICTURE LOCK    → Değişmez, ses ve renk için teslim
    ↓
SOUND MIX       → Mix + Atmos
    ↓
COLOR GRADE     → DI (Digital Intermediate)
    ↓
DELIVERY MASTER → Final teslimat
```

### Paper Edit (Kurgu Planı)

```
Transkripti oku → En güçlü anları işaretle
Anlatı sırası → Kronolojik mi? Fragmanlı mı?
Act structure → Perde 1/2/3 hizalaması
Beat eşleştirme → Müzik noktaları
Süre hesabı → Her sahne kaç dakika?
```

---

## 5. FFmpeg — Pratik Komutlar

### Temel Kesme ve Birleştirme

> ⚠️ **`-c copy` kare hassas DEĞİLDİR.** Stream copy ile kesme yalnız **keyframe**'lerde
> gerçekleşebilir; istenen zaman kodundan saniyenin bir kesri kadar kayar ve bu kayma her
> segmentte farklıdır. 28 planlık bir sekansta birikimli senkron kaybı üretir.
>
> - **Hızlı önizleme / kabaca ayıklama** → `-c copy` uygundur, hızlıdır.
> - **Kurguya girecek kare hassas kesim** → yeniden kodlama gerekir (aşağıdaki ikinci komut).

```bash
# HIZLI ama kare hassas DEĞİL (keyframe'e yuvarlar) — sadece önizleme için
ffmpeg -i raw.mp4 -ss 00:12:30 -to 00:15:45 -c copy segment_preview.mp4

# KARE HASSAS kesim (yeniden kodlar, yavaştır) — kurguya girecek malzeme için
ffmpeg -i raw.mp4 -ss 00:12:30 -to 00:15:45 \
  -c:v prores_ks -profile:v 3 -c:a pcm_s24le segment_01.mov

# Batch kesme (cuts.txt: start,end,label formatında)
while IFS=, read -r start end label; do
  ffmpeg -i raw.mp4 -ss "$start" -to "$end" -c copy "segments/${label}.mp4"
done < cuts.txt

# Segmentleri birleştir
for f in segments/*.mp4; do echo "file '$f'"; done > concat.txt
ffmpeg -f concat -safe 0 -i concat.txt -c copy assembled.mp4

# Proxy oluştur (hızlı editing için)
ffmpeg -i raw.mp4 -vf "scale=960:-2" -c:v libx264 -preset ultrafast -crf 28 proxy.mp4

# Ses çıkar (transcription için)
ffmpeg -i raw.mp4 -vn -acodec pcm_s16le -ar 16000 audio.wav

# Ses normalize et — HEDEFİ TESLİMAT PLATFORMUNA GÖRE SEÇ (aşağıdaki tabloya bak)
# Tek geçiş = hızlı ama daha az isabetli. Profesyonel kullanım İKİ GEÇİŞLİDİR:
#   1) ölç:  ffmpeg -i in.mov -af loudnorm=I=-23:TP=-1:LRA=7:print_format=json -f null -
#   2) uygula: ölçülen measured_* değerlerini ikinci çağrıya parametre olarak geçir
ffmpeg -i segment.mov -af loudnorm=I=-23:TP=-1:LRA=7 -c:v copy normalized.mov
```

| Teslimat hedefi | Integrated | True Peak |
|---|---|---|
| EBU R128 (Avrupa yayın, sinema teslimatı) | **-23 LUFS** | -1 dBTP |
| Netflix | **-27 LKFS** (dialog-gated) | -2 dBTP |
| YouTube / Spotify / genel streaming | **-14 LUFS** | -1 dBTP |
| Podcast / sosyal medya | -16 LUFS | -1 dBTP |

> Dokümanda daha önce örnek komutta sabit `-16` vardı; bu değer §7'deki kendi teslimat
> hedefleriyle (EBU -23, Netflix -27) çelişiyordu. **Hedef projeye göre seçilir, örnekten
> kopyalanmaz.** Netflix'in -27 LKFS'i ayrıca **dialog-gated** ölçümdür (konuşma bölümleri
> üzerinden), basit integrated değil.

### Format Dönüşümü

```bash
# ProRes'e çevir (color grade için)
ffmpeg -i input.mp4 -c:v prores_ks -profile:v 3 -c:a pcm_s16le output.mov

# DCI 4K'ya çevir
ffmpeg -i input.mp4 -vf "scale=4096:2160" -c:v libx264 -crf 18 dci_4k.mp4

# Sosyal medya reformat — KÖR MERKEZ KIRPMA, aşağıdaki uyarıyı oku
# 16:9 → 9:16 (TikTok/Reels)
ffmpeg -i input.mp4 -vf "crop=ih*9/16:ih,scale=1080:1920" vertical.mp4
# 16:9 → 1:1 (Instagram)
ffmpeg -i input.mp4 -vf "crop=ih:ih,scale=1080:1080" square.mp4

# Kırpma noktasını kaydırmak için x ofseti ver (özne solda ise):
ffmpeg -i input.mp4 -vf "crop=ih*9/16:ih:(iw-ih*9/16)*0.25:0,scale=1080:1920" vertical.mp4
```

> ⚠️ **Merkez kırpma bir çözüm değil, bir varsayımdır.** Özne kadrajın merkezinde değilse
> 9:16'da kadraj dışında kalır. Doğru yaklaşım **shot list aşamasında** 9:16 kadrajını
> planlamaktır: kritik aksiyonu merkez sütuna al, 16:9'un kenarlarını feda edilebilir
> bilgiye ayır. Sonradan kırpmak her zaman kayıptır; hangi kaybın kabul edilebilir olduğuna
> çekimden **önce** karar verilir.

### Scene Detection

```bash
# Sahne değişim tespiti (threshold 0.3)
ffmpeg -i input.mp4 -vf "select='gt(scene,0.3)',showinfo" -vsync vfr -f null - 2>&1 | grep showinfo

# Sessizlik tespiti (otomatik kesim için)
ffmpeg -i input.mp4 -af silencedetect=noise=-30dB:d=2 -f null - 2>&1 | grep silence
```

---

## 6. Sosyal Medya Platform Spesifikasyonları

| Platform | Aspect Ratio | Çözünürlük | Max Süre | Önerilen FPS |
|---|---|---|---|---|
| **YouTube** | 16:9 | 3840×2160 (4K) | Sınırsız | 24/30/60 |
| **TikTok** | 9:16 | 1080×1920 | 10 dk | 30/60 |
| **Instagram Reels** | 9:16 | 1080×1920 | 90 sn | 30 |
| **Instagram Feed** | 1:1 veya 4:5 | 1080×1080 | 60 sn | 30 |
| **Instagram Stories** | 9:16 | 1080×1920 | 60 sn | 30 |
| **X (Twitter)** | 16:9 veya 1:1 | 1280×720 | 2:20 dk | 30/60 |
| **LinkedIn** | 16:9 | 1920×1080 | 10 dk | 30 |
| **Facebook** | 16:9 | 1920×1080 | 240 dk | 30 |

---

## 7. Teslimat Standartları (Delivery)

### Sinema DCP (Digital Cinema Package)

```
Çözünürlük: 2K (2048×1080) veya 4K (4096×2160)
Codec:       JPEG2000
Bit Rate:    250 Mbit/s TAVAN — çözünürlükten BAĞIMSIZ (DCI spesifikasyonu)
Frame Rate:  24 fps (25 ve 48 de destekli)
Audio:       PCM, 48kHz, 24-bit, 5.1/7.1/Atmos
Renk:        Kodlama X'Y'Z' (gamma 2.6) · Projeksiyon hedefi DCI-P3
             → ikisi aynı şey DEĞİLDİR: X'Y'Z' konteyner, DCI-P3 hedef gamut
HDR:         İsteğe bağlı (Dolby Vision Cinema)
Paket:       DCP (DCDM format + MXF container)
```

### Netflix Teknik Spesifikasyonları

```
Video:        ProRes 4444 veya DNxHR/DNxHD
Çözünürlük:   4K UHD (3840×2160) tercihli
Frame Rate:   Orijinal prodüksiyon FPS
Renk:         Rec.2020 / Dolby Vision (HDR) veya Rec.709 (SDR)
Bit Derinliği: 10-bit minimum
Audio:        5.1 veya Dolby Atmos
Loudness:     -27 LKFS integrated
Altyazı:      SRT veya TTML
Master:       IMF (Interoperable Master Format)
```

### YouTube / Streaming Genel

```
Codec:    H.264 (SDR) / HEVC H.265 (HDR)
Bit Rate: 35-68 Mbps (4K HDR)
Renk:     BT.2020 / BT.709
HDR:      HDR10 veya Dolby Vision
Container: MP4
Audio:     AAC, 320kbps
```

---

## 8. Renk Sınıflandırması (Color Grading) İş Akışı

### DI (Digital Intermediate) Süreci

```
1. Conform        → Offline proxy → Online yüksek çözünürlük eşleştirme
2. Primary Grade  → Global renk düzeltme (exposure, white balance)
3. Secondary Grade → Nesne/alan bazlı düzeltme (masks, power windows)
4. Creative Look  → Sanatsal stil uygulama
5. SDR Trim Pass  → HDR master'dan SDR versiyonunu türetme (yön: HDR → SDR)
6. QC (Quality Check) → Hata kontrolü (HDR ve SDR ayrı ayrı)
7. Export         → Platform bazlı teslimat
```

> ⚠️ **Düzeltme (21 Ağustos 2026)**: 5. adımda daha önce "SDR'dan HDR versiyonu türetme"
> yazıyordu. **Yön terstir ve tersi fiziksel olarak mümkün değildir**: SDR master'da
> kırpılmış olan highlight bilgisi yoktur, yoktan HDR üretilemez.
>
> Doğru sıra: **HDR master'da derecelendir → SDR trim pass ile SDR'ı türet → ikisini ayrı
> QC'den geçir.** Trim pass, HDR'ın geniş dinamik aralığını SDR'ın dar aralığına yönetmenin
> onayıyla sıkıştırma işidir; otomatik bir dönüşüm değildir.
>
> *Yalnız SDR teslim edilecekse* HDR aşaması atlanır ve doğrudan SDR'da derecelendirilir —
> bu da geçerli bir iş akışıdır, sadece "HDR türetme" adımı hiç yoktur.

### Kamera Log Dönüşüm Tablosu

| Kamera | Log Formatı | LUT/IDT |
|---|---|---|
| ARRI | LogC3 / LogC4 | ARRI Log C → Rec.709 LUT |
| RED | **Log3G10** (renk uzayı: REDWideGamutRGB) | RED IDT → ACES. *Not*: **IPP2 bir log eğrisi değil, RED'in görüntü işleme hattıdır** (Image Processing Pipeline 2) |
| Sony | S-Log2 / S-Log3 | SGamut3 → Rec.709 |
| Canon | C-Log / C-Log3 | Canon Cinema Gamut LUT |
| Blackmagic | Film Gen5 | BMPCC Film → Rec.709 |
| DJI | D-Log M | D-Log M → Rec.709 |

---

## 9. Referans Araçlar

### NLE (Non-Linear Editor) Karşılaştırması

| Yazılım | Platform | Güçlü Yön | Kullanım |
|---|---|---|---|
| **DaVinci Resolve** | Win/Mac/Linux | Color grade, ücretsiz | Prodüksiyon standardı |
| **Premiere Pro** | Win/Mac | Ekosistem, yaygın | Broadcast, YouTube |
| **Final Cut Pro X** | Mac only | Hız, Apple Silicon | Mac kullanıcıları |
| **Avid Media Composer** | Win/Mac | Broadcast, team | TV, büyük stüdyo |
| **Capcut** | Win/Mac/Mobile | AI araçlar, hız | Sosyal medya |

### Ses Post Araçları

```
Pro Tools     → Broadcast standard DAW
Nuendo        → Film/TV mix standard  
Logic Pro     → Mac, müzik prodüksiyonu
Reaper        → Fiyat/performans
DaVinci Fairlight → Resolve içinde entegre
```

---

## 10. Rough Cut → Pickup Geri Besleme Döngüsü

Kurgu, üretim tamamlandıktan sonra başlayan tek yönlü bir aşama değildir. Assembly ve rough cut,
eksik görsel bilgi ile süreklilik sorunlarını üretim sürerken ortaya çıkarmalıdır.

### Pickup kaydı

| Alan | Açıklama |
|---|---|
| Kaynak sahne/shot | Sorunun görüldüğü yer |
| İstenen coverage | Insert, reaction, cutaway, alternate angle, wild line veya ambience |
| Gerekçe | Hikâye, ritim, mekân, performans, continuity, ses veya teknik QC |
| Öncelik | Blocker, önemli veya polish |
| Hedef süre/bağlam | Öncesi ve sonrası ile gerekli handle |
| Durum | Açık, planlandı, üretildi, rough cut'a eklendi, kabul edildi |

### Review ilkeleri

- Review yüzeyi oynatma, A/B take karşılaştırma ve zaman kodlu not üretmelidir.
- “Onaylandı” verdict'i kaynak asset'i değiştirmez; seçilen take ve karar kaydı ekler.
- Bir pickup yeni shot olarak izlenmeli, eski sonucu sessizce üzerine yazmamalıdır.
- Teknik QC, yaratıcı kabul ve maliyet uzlaştırması farklı durumlar olarak tutulmalıdır.
- Hareket, lip-sync, fizik ve ses kusurları yalnız still kareyle kabul edilmemelidir.

---

## Düzeltme Kaydı

_21 Ağustos 2026 · `cinema-director-master` MODE C denetimi (bkz. `ICERIK-DENETIMI.md`)_

- **DI adım 5'te HDR/SDR yönü düzeltildi**: doğru yön HDR master → SDR trim pass. Tersi fiziksel olarak mümkün değil (SDR'da kırpılmış highlight yoktan var edilemez).
- **Murch'ün altı kriteri yeniden çerçevelendi**: puan kartı değil **feda hiyerarşisi**. Hangi kriterin ne pahasına bırakılabileceği sütunu eklendi.
- **J-Cut / L-Cut'a atanan sabit duygular kaldırıldı** — bunlar işlevsel ses yerleştirme teknikleridir; duyguyu iki sahnenin içeriği belirler.
- **`-c copy` kare hassasiyeti uyarısı eklendi** ve kurguya girecek malzeme için kare hassas (yeniden kodlayan) ikinci komut verildi.
- **loudnorm hedefi sabit -16'dan çıkarıldı**: platform tablosu (EBU -23 / Netflix -27 dialog-gated / streaming -14) ve iki geçişli ölçüm yöntemi eklendi. Dokümanın §7'siyle çelişki giderildi.
- **Sosyal medya kırpmasına uyarı ve x-ofset örneği eklendi** — kör merkez kırpma özneyi kadraj dışında bırakır; 9:16 shot list aşamasında planlanmalı.
- **DCP bit rate düzeltildi**: DCI tavanı 250 Mbit/s, çözünürlükten bağımsız ("500 Mbps (4K)" yanlıştı). Renk satırı X'Y'Z' kodlama ile DCI-P3 hedefi olarak ayrıldı.
- **RED log formatı düzeltildi**: IPP2 bir log eğrisi değil, görüntü işleme hattıdır. RED'in log eğrisi Log3G10, renk uzayı REDWideGamutRGB.
