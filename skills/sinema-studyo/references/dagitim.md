# Dağıtım: dil sürümleri, sosyal kesimler, afiş ve basın kiti

Film bittiğinde iş bitmez: her dil, her oran ve her platform ayrı bir teslimdir ve her biri için
`sinema.py lisans <film>` yeniden çalıştırılır. Bu dosyadaki her şey yerel ve ücretsizdir.

## 1. Dublaj, altyazı, dil sürümü (`dublaj.py`)

Çeviriyi ajan yazar, betik seslendirir ve zamanlar. Akış:

```bash
S="<skill>/scripts"; F=Filmler/<slug>
python3 $S/sinema.py dublaj hazirla $F                 # 06_ses/dublaj.json: edit.json diyalog şeritleri + sound.json metinleri
python3 $S/sinema.py dublaj yazi $F/06_ses/vo/VO3.wav  # metni olmayan satır için yerel transkripsiyon (mlx-whisper)
#   -> ajan dublaj.json'da her satıra "ceviri": {"en": "..."} yazar; dudak eşlemesi gereken planlar "yuzler"e
python3 $S/sinema.py dublaj uret  $F --dil en --dry-run
python3 $S/sinema.py dublaj uret  $F --dil en           # Chatterbox, orijinal sesle (klonlayarak); süre yuvaya sığdırılır
python3 $S/sinema.py dublaj srt   $F --dil tr           # kaynak dil altyazısı (işitme engelliler ve sessiz izleme)
python3 $S/sinema.py dublaj srt   $F --dil en
python3 $S/sinema.py dublaj surum $F --dil en           # 05_kurgu/edit_en.json
python3 $S/sinema.py dublaj dudak $F --dil en --dry-run # 'yuzler' planları MuseTalk ile
python3 $S/sinema.py kurgu $F --edit 05_kurgu/edit_en.json   # rough_en, FCPXML _en
```

Çeviri kuralları:
- **Süre bütçesi:** İngilizce Türkçeden genelde kısa, Almanca uzundur. Betik tempoyu 0,80-1,25 aralığında ayarlar;
  sınırda kalırsa hedef karakter sayısını söyler. Çeviriyi yeniden yazarak düzelt, tempoyu zorlama.
- **Altyazı:** satır başına en fazla 42 karakter, blok başına 2 satır, okuma hızı ≤ 17 karakter/sn. Betik aşanı uyarır.
- **Dudak eşlemesi** yalnız yüzün net ve konuşmanın görünür olduğu planlarda; VO ve arkadan planlarda gereksizdir.
- **Rıza:** dublaj orijinal seslendirenin sesiyle yapılır. Başka dilde konuşturmak da klonlamadır: izin `rights.json → people`.
- Kokoro yalnız İngilizce; diğer diller Chatterbox (23 dil). Yedek: `--saglayici google`.

## 2. Sosyal kesimler (`sosyal.py`)

```bash
python3 $S/sinema.py sosyal kisa $F --sure 15 --oran 9:16         # 05_kurgu/edit_15s.json + 08_teslim/sosyal/<slug>_15s_9x16.mp4
python3 $S/sinema.py sosyal kisa $F --sure 30 --oran 4:5 --mod bulanik
python3 $S/sinema.py sosyal cerceve <rough.mp4> --oran 9:16 --film $F -o dikey.mp4   # tüm filmi dikeye
python3 $S/sinema.py sosyal guvenli dikey.mp4 --platform reels -o kontrol.png       # arayüz örtüsünü göster
python3 $S/sinema.py bitir export dikey.mp4 -o 08_teslim/sosyal/<slug>_reels --preset instagram_reels
```

- **`izle` modu** her plan için görüntü detayı ve hareketin ağırlık merkezini bulur ve kırpmayı o plan boyunca sabit
  tutar (plan içinde kamera kayması yok). Yüz tespiti yapmaz; yanlış yeri seçen plan için `--mod merkez` veya
  `bulanik` kullan, ya da planı yeniden çekerken kompozisyonu ortaya kur (H3 notu: önemli aksiyon merkezde).
- **Kısa kesim** öncelik sırasıyla (HERO > ESSENTIAL > ...) planları seçer, ilk ve son planı daima tutar, her planın
  ortasından alır. Müzik kesimi düzdür; Music-First kısa kesimde `vurus snap ... --grid bar` ile ölçüye oturt.
- 6 sn bumper: tek fikir, tek plan + logo kartı. 15 sn: kanca 0-2 sn içinde. 30 sn: üç vuruş (dünya, çatışma, kart).
- Güvenli alan değerleri yaklaşıktır [tahmin]; platform arayüzleri değişir, yayından önce telefonda izle.

## 3. Afiş, ana görsel, basın kiti (`afis.py`)

```bash
python3 $S/sinema.py afis afis $F --baslik "GECE" --slogan "Bir karar, bir şehir" --tarih "Yakında" --plan sc02_sh03
python3 $S/sinema.py afis afis $F --baslik "GECE" --uret "lone figure on a rooftop above a sleeping Istanbul, cold blue night, single warm window"
python3 $S/sinema.py afis basin $F       # 08_teslim/basin_kiti/
```

- Formatlar: `2x3` (afiş, 2000×3000), `16x9` (ana görsel, 4K), `1x1`, `4x5`, `9x16`.
- Afiş görseli için en iyi kaynak, 4K master'dan seçilmiş tek ve güçlü bir kare ya da `--uret` ile başlığa yer
  bırakan FLUX görseli. Gerçek kişi benzerliği ve marka logosu üretilmez.
- Künye bloğu `08_teslim/kunye.txt`'den gelir; `[İSİM]` kalırsa afişe eklenmez. H3 kullanıldıysa AI ibaresi zorunlu.
- Basın kiti `basin_kiti.md`: logline, teknik bilgi tablosu, yapay zekâ beyanı, künye, görsel listesi, festival kontrol
  listesi. `[YAZILACAK]` bölümlerini (kısa/uzun sinopsis, yönetmen notu, biyografi) ajan yönetmenle birlikte yazar.
- **Festival:** her festivalin AI içerik kuralını oku. H3 çıktısı AB, Birleşik Krallık, Güney Kore ve ABD'deki
  festivallerde gösterilemez; `afis basin` bu durumu uyarır.
- **Festival Premiere-Status merdiveni:** Büyük festivaller (Cannes, Sundance, Berlinale, Venedik, TIFF,
  SXSW, Tribeca) prömiyer statüsü ister. Sıra: (1) Dünya Prömiyeri -> (2) Uluslararası/Kıtasal Prömiyer
  -> (3) Ulusal/Bölgesel Gösterim -> (4) Çevrimiçi/Streaming yayın. Festival turu bitmeden filmi herkese
  açık yayınlamak prömiyer statüsünü yakar.
- **Platform şartnamesi güncelliği:** Streaming teknik tabloları (codec, bitrate, HDR, loudness) tarih
  bağımlıdır; teslim öncesi hedef platformun resmî belgesini `source_url`, `verified_date` ve `scope`
  notuyla doğrula.
- **9:16 dikey güvenli kolon:** `sosyal cerceve` ile kör merkez kırpma özneyi kesebilir; çekim öncesi
  `shotlist.json`'da merkez güvenli kolon planla veya kırpmada x-ofset kullan.
