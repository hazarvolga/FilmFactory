# Süreklilik: karakter, mekân ve kamera kilidi

AI filmleri tek tek kötü görüntüden değil, kopan süreklilikten batar. Bu dosya CAPP'in
"AI sequence consistency protocol" bölümünü bu Mac'in araçlarıyla uygular.

## 1. `continuity.json`: tek doğruluk kaynağı

Görünüm bible'ı onaylandığında kilitler buraya **İngilizce ve kelimesi kelimesine** yazılır.
Çekim kuyruğu prompt'u bu token'lardan kurar; prompt'ta kilidi başka kelimelerle anlatmak kaymaya
(drift) yol açar.

```json
{
  "capture_lock": "Shot on a large-format digital cinema camera, 35mm lens feel, natural motion blur, realistic natural light",
  "grade_lock": "neutral natural color, soft contrast, no stylized color grade",
  "characters": {
    "ayse": "a Turkish woman in her early 30s, shoulder-length dark brown hair tied back, white hard hat, orange high-visibility vest over a navy work jacket"
  },
  "locations": {
    "santiye": "a modern concrete and glass high-rise construction site in Istanbul, two yellow tower cranes, orange safety netting on the upper floors"
  },
  "time_of_day": {
    "aksam": "golden hour, low warm sun from screen left, long soft shadows"
  },
  "audio_default": "natural ambience only, no dialogue, no speech, no voices, no music."
}
```

Kurallar:
- `grade_lock` grade'e alan bırakır: **nötr renk, yumuşak kontrast**. Filmin renk tonunu
  (teal-orange, soğuk, solgun) prompt'a gömme; renk katmanında (`07_renk/grade.json`) verilir. İstisna: sahnenin ışığı
  hikâyenin parçasıysa (gün batımı, neon gece) onu `time_of_day` ile yaz.
- Karakter Kimlik Kilidi (13 alan: `tur` + 12 görsel alan): `tur` (`insan | hayvan | yaratik`) ve şu sırayla 12 görsel alan (`yas`, `yapi`, `yuz`, `goz`, `sac`, `ten`, `kiyafet`, `ayakkabi`, `eller`, `tasinan`, `palet`, `ayirt`). `continuity.json` kaydı derlenmiş İngilizce `description` (insan için 45-90 kelime), Türkçe `tr`, `tur`, `alanlar` (EN), `alanlar_tr` (TR, isteğe bağlı) ve modelin dönem/senaryodan önerdiği `onerilen_alanlar` anahtarlarını taşır; eski 7 alanlı veya yalnız `description`/string kayıtlarla tam geriye uyumludur. Mekân, eylem, hava/saat sözcükleri, belirsiz benzetmeler (`-like`, `gibi`, `ghostly`, `monstrous`), dönemle çelişen modern giysiler, ünlü veya yaşayan yönetmen adları karakter kilidine girmez. 10 panelli karakter sayfası (`gorsel sayfa`) detay panellerini (`goz`, `eller`, `ayakkabi`, `prop`, `yuz_on`, `yuz_profil`) doğrudan bu alanlardan besler.
- Çoklu durum (`asset_state`): karakter veya mekân sahneler arasında durum değiştiriyorsa (ör. `cabin_dry` / `storm_wet`, yaralı, farklı kostüm) tek metne yığma; ayrı durum anahtarı olarak tanımla.
- Mekânsal düzen (`GEO SPATIAL LAYOUT` / `direction_lock`): sahnenin sabit sol/sağ nirengilerini, bakış çizgisini, baskın eli ve aksesuar elini kilitle.
- Mekân kilidi: mimari, yüzeyler, sabit ışık kaynakları, hava. Saat bilgisini ayrı tut.
- Ekran yönü (screen direction), bakış çizgisi, aksesuar konumu `shotlist.json`'da çekim
  bazında yazılır (`continuity_note`).
- Referans rolü (`gorsel kare`): çoklu görsel düzenlemede her görselin rolünü ayır (`kimlik` vs `doku/mekân: kadrajı miras alma` vs `başlangıç karesi`).
- 3 deneme -> Recovery Shot: tek parametreyi değiştirerek (minimal-diff) 3 denemede oturmayan planda siluet, omuz üstü, tepki veya insert kurtarma çekimine geç.
- Oynatılmış kabul: pafta ve tek kare yalnız ön elemedir; hareket, fizik, dudak ve ses kusurları klip oynatılarak onaylanır. Hata sınıfını (`failure_class`) ve değişen alanı `take-log.csv` notuna yaz.
- Bölgesel düzeltme ve ekran kompozitleme tekniği (lineer ışık harmanı, light-wrap, grain eşleme) için: `references/vfx-kompozit.md`.

## 2. Keyframe hattı (en güçlü tutarlılık yolu)

1. Önce **karakter sayfası** (ön, profil, 3/4) ve **mekân plakası** (geniş kuruluş planı) üret.
   Onaylanan kareler `03_previz/keyframes/_ref/` altına.
2. Her HERO ve ESSENTIAL çekim için başlangıç karesi (keyframe) üret: aynı token'lar +
   `cinematic film still` + çekimin kompozisyonu.
3. Onaylanan keyframe `shotlist.json` → `keyframe` alanına yazılır. Çekim kuyruğu onu
   görselden videoya (i2v) başlangıç karesi yapar; prompt artık **yalnız hareket ve kamerayı**
   anlatır, kimliği kare taşır.

Üretim (MLX-Serve açık olmalı, `image` yetenekli model yüklü):

```bash
python3 <scripts>/mlx_medya.py gorsel --film Filmler/<slug> --shot sc01_sh02 --katman taslak --seed 42
python3 <scripts>/mlx_medya.py gorsel --prompt "<İngilizce still prompt>" --size 1344x768 --out <yol>.png
```

FLUX 1024×1024 üretir; betik görseli hedef boyuta **kaplayıp ortadan kırpar**. Kompozisyonu
ortada kur. Ekran metni, logo, el-nesne detayı keyframe'de bile zayıftır; bunları kodla ekle.

Görsel stil ve still prompt şablonları için kuruluysa `creative-visual-master` skill'ine bakılabilir (yalnız still için; video prompt'u CAPP mimarisiyle yazılır).

## 3. Taslak ve kilit arasındaki fark (dürüst sınır)

Aynı prompt ve seed, farklı çözünürlükte **farklı hareket** üretir. Taslakta beğenilen take,
kilit çözünürlükte birebir tekrar etmez. Bu yüzden:
- Kompozisyonu keyframe ile sabitle (i2v): kilitte de aynı kare başlangıç olur.
- HERO çekimlerde kilitte 2-3 seed çek, en iyisini seç (`--seed 42,7,1234`).
- Kilit çözünürlüğe gerek görülmeyen destek çekimlerde (B-roll) taslağı doğrudan 4K'ya yükseltmek
  bir seçenektir; netlik daha düşük olur, kullanıcıya göster ve karar ona bırak.

## 4. Klip zinciri (8,7 saniyeden uzun kesintisiz plan)

- `shotlist.json` → `"chain_from": "<önceki çekim id>"`. Kuyruk, önceki çekimin **seçilmiş**
  take'inin gerçek son karesini (kare sayarak, zaman tahmin etmeden) çıkarır ve başlangıç karesi yapar.
  (VideoTurko'nun `zincir.py son-kare` komutu FFmpeg 9'da kaldırılan `-vsync` bayrağı yüzünden bu
  Mac'te hata verir; kuyruk kendi çıkarıcısını kullanır.)
- Her ek klip en fazla 192 kare (i2v tavanı). Kurguda devam klibinin ilk karesi atılır.
- **Hareket kuyruğu** (`"chain_tail_s": 0.5` ile `1.0` arası, yalnız `chain_from` ile): istem sonuna
  `motion_continuity:` satırı eklenir; önceki planın `end_state` metni varsa onu taşır, ses aktarılmaz.
  Varsayılan olarak sd-cli'ye ek kare verilmez. `"chain_tail_ref": true` (deneysel, chain_tail_s ister,
  planın `ref_video`'su ile birlikte olamaz) önceki take'in son chain_tail_s saniyesini 24 fps karelere açar ve
  `--ref-video` olarak verir: açılış karesi (I2VA) ile Ref2VA birlikte ölçülmedi [denenmedi]; GPU denemesi
  yönetmen onayı ve süre tahminiyle yapılır, take-log `not` sütununa `kuyruk_ref=<sn>` yazılır. Alanlar
  yalnız doluyken take hash'ine girer, var olan take'ler ezilmez. Ekrandan `PATCH shots/<plan>/meta`
  (`chain_tail_s`, `chain_tail_ref`, `ref_video`) ile yazılır; zincir kaldırılınca kuyruk alanları da kalkar.
- **Geçiş farkı:** zincirli her take'te önceki take'in son karesi ile yeni take'in ilk karesi 32x18 gri
  kareyle karşılaştırılır, `take-log.csv` `gecis_farki` sütununa (0-1) yazılır; 0.12 üstü uyarı verir.
- Prompt'ta sahne, karakter, ışık ve kamera dili **aynen tekrarlanır**, yalnız olay ilerler.
  **Kamera hareketini ve hızını değiştirme:** önceki klip "slow steady orbit to the right" ise devam
  klibi de `continues the same slow steady orbit to the right at the same speed` demeli. Testte
  devam klibine "push-in" yazılınca kimlik ve ışık tutarlı kaldı ama kamera neredeyse durdu
  (dikiş hareket oranı 0,10, kapı RED) [ölçüldü, 24.11.2026].
- Dikişi `<VT_ROOT>/.venv/bin/python -I <VT_ROOT>/scripts/dikis_denetim.py klip1.mp4 klip2.mp4` (veya görsel: `sinema.py kare seam klip1.mp4 klip2.mp4`)
  ile ölç (hareket büyüklüğü oranı 0,7-1,4 olmalı), kesme noktasının ±6 karesini paftada gözle de kontrol et.
- Sinema tavsiyesi: tek planı 30 sn zincirlemek yerine 3-8 sn'lik açılarla (geniş, orta, detay,
  ters açı) kurgula. Daha hızlı, daha tutarlı.

## 5. Take log (kamera raporunun AI karşılığı)

`04_cekim/take-log.csv` çekim kuyruğu tarafından yazılır. Sütunlar:
`zaman, shot, katman, genislik, yukseklik, kare, seed, prompt_hash, baslangic_karesi, sure_sn,
kapi, gurultu, orta_akis, take, karar, not`.

`karar` sütununu kullanıcının seçimiyle sen doldurursun: `SECILDI`, `YEDEK` veya `RED`. Zincir ve
kurgu yalnız `SECILDI` take'leri kullanır. Kazanan seed sahnenin çapası olur; sonraki çekimlerde
aynı sahnede önce o seed denenir.

## 6. Süreklilik kontrol listesi (her sahne)

- [ ] Saat ve ışık yönü tüm çekimlerde aynı (en sık hata: zaman kayması).
- [ ] Kıyafet, saç, aksesuar durumu çekimden çekime tutarlı.
- [ ] Ekran yönü ve 180° kuralı korunuyor veya bilinçli kırılıyor.
- [ ] Geniş/kuruluş planı yakın planlardan önce üretildi.
- [ ] Her sahnede kurtarma çekimi var (insert, siluet, omuz üstü, atmosfer, tepki).

## 6. Görsel masası: referanstan üretim, bölgesel düzeltme, ekran katmanı

Yerel görsel modelleri her kareyi sıfırdan metinle ürettiğinde iki şey olur: karakter ve mekân her karede biraz
değişir, ve tek bir ayrıntıyı değiştirmek için tüm sahne yeniden üretilir. Çözüm, profesyonel VFX'in yaptığı gibi
**katmanlarla ve referanslarla** çalışmaktır (`scripts/gorsel.py`).

### 6.1 Referanslar

```bash
S="<skill>/scripts"; F=Filmler/<slug>
python3 $S/sinema.py gorsel karakter $F --ad ayse --aday 3          # karakter kartı: ön, 3/4, profil, portre
python3 $S/sinema.py gorsel karakter $F --ad ayse --kaynak ref.jpg  # elindeki bir görselden kart (Qwen-Image-Edit)
python3 $S/sinema.py gorsel mekan $F --ad guvenlik_odasi --aday 3    # insansız plaka, ekranlar gri
python3 $S/sinema.py gorsel onayla $F --karakter ayse --dosya 01_bible/referans/karakter/ayse__kart__s43.png
python3 $S/sinema.py gorsel kare $F --shot sc02_sh03 --aday 2        # referanslardan keyframe (düzenleme)
python3 $S/sinema.py gorsel kare $F --shot sc02_sh03 --mod eskiz     # storyboard için kurşun kalem eskiz
```

Keyframe istemi referansları adıyla bağlar ("the person from image 1 … in the place shown in image 2") ve yüz,
saç, kıyafet ile mekân düzeninin korunmasını ister. Motor: `mflux-generate-qwen-edit` (Qwen-Image-Edit-2511,
Apache-2.0, çoklu görsel). Metinden ilk keşif için MLX-Serve FLUX veya `mflux-zimage`. Motorlar ve bayraklar
`config.json → gorsel`; ilk kullanımda `gorsel motorlar` ve `--dry-run` ile doğrula [denenmedi].

### 6.2 Bölgesel düzeltme ve detay

```bash
python3 $S/sinema.py gorsel duzelt kare.png --bolge 880,96,240,150 --talimat "the monitor shows an empty corridor at night"
python3 $S/sinema.py gorsel duzelt kare.png --maske el_maske.png --talimat "natural relaxed hand with five fingers"
python3 $S/sinema.py gorsel detay  kare.png --bolge 420,300,180,180 --talimat "worn metal control panel with small LEDs"
```

Bölge (ve çevresinde bağlam payı) kırpılır, modele yüksek çözünürlükte verilir, sonuç yumuşak kenarlı maskeyle yerine
konur. **Bölge dışındaki pikseller birebir aynı kalır**; betik bunu ölçüp raporlar. Koordinatları, kareyi Read ile
açıp gözle okuyarak veya bir görüntü düzenleyicide imleçle ölçerek belirle.

### 6.3 Ekran katmanı (monitör, TV, telefon, gösterge)

Ekranlar plakaya gömülü üretilmez; plaka gri/siyah ekranlarla üretilir, içerik ayrı katmandır:

```bash
python3 $S/sinema.py gorsel ekran tanimla $F --shot sc02_sh03 --ad M3 --koseler 750,445,1150,430,1155,680,745,700 --tarama
python3 $S/sinema.py gorsel ekran icerik  $F --shot sc02_sh03 --ad M3 --uret "grainy CCTV feed of an empty stairwell, timestamp"
python3 $S/sinema.py gorsel ekran icerik  $F --shot sc02_sh03 --ad M1 --dosya 04_cekim/takes/<koridor_take>.mp4
python3 $S/sinema.py gorsel ekran bindir  $F --shot sc02_sh03 --kaynak 04_cekim/takes/<oda_take>.mp4
```

Köşeler sol-üst, sağ-üst, sağ-alt, sol-alt sırasıyladır. İçerik resim veya video olabilir (ör. başka bir H3 planı,
güvenlik kamerası görüntüsü). Tek bir monitörü değiştirmek = yalnız o içeriği değiştirip yeniden bindirmek; GPU yok,
sahnenin geri kalanı aynı. Videoda kamera **sabit** olmalı; kamera hareket ediyorsa Resolve/Fusion planar tracker kullan.
