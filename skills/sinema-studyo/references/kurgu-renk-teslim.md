# Kurgu, conform, renk ve teslim

Kurgu kararları önce hızlıca `edit.json`'da alınır (ajan yönetir). Renk stüdyo içinde ayrı katmanda
(`07_renk/grade.json`) verilir; ince kurgu ve DaVinci Resolve teslimi seçmelidir (temiz master + aynı LUT'lar).
Bu dosya iki dünya arasındaki köprüyü anlatır.

## 1. Kâğıt kurgu ve animatic (çekimden önce)

- **Storyboard tahtası (onay kapısı):** `sinema.py storyboard tahta <film>` her plan için keyframe + plan ölçeği,
  açı, hareket, süre ve amaçla `03_previz/storyboard_pN.png` sayfaları üretir. Keyframe'i olmayan plan gri kalır.
- Animatic, filmin ilk kurgusudur: `sinema.py storyboard animatic <film> [--muzik 06_ses/muzik/temp.wav]`
  keyframe'leri `shotlist.json` sürelerinde hafif zoom ile dizer (`03_previz/animatic/animatic-vN.mp4`).
- Animatic'te ritim tutmuyorsa hiçbir üretim kalitesi filmi kurtarmaz; zamanlamayı burada düzelt.

## 2. `edit.json` ve kaba kurgu

```json
{
  "fps": 24,
  "baslik": "Film adi",
  "cozunurluk": [1920, 1080],
  "klip_sesi_db": 0,
  "ses": [
    {"dosya": "06_ses/muzik/MX_tam.wav", "at": 0, "rol": "music", "gain_db": -4},
    {"dosya": "06_ses/vo-t/VO1.wav", "at": 3.2, "rol": "dialogue"}
  ],
  "klipler": [
    {"shot": "sc01_sh01", "take": "04_cekim/takes/sc01_sh01__taslak__s42__p1a2b3c.mp4", "giris": 12, "cikis": 180, "not": "kurulus plani"},
    {"shot": "sc01_sh02", "take": "04_cekim/takes/sc01_sh02__taslak__s7__p9f8e7d.mp4"}
  ]
}
```

- `giris` / `cikis` **kare** cinsindendir (24 fps), `cikis` dahil değildir. Yazılmazsa tüm klip.
- `take` boşsa betik o çekimin take log'daki `SECILDI` take'ini kullanır.
- Kaba kurgu yalnız düz kesme yapar. Geçişler (çapraz geçiş, J/L kesme) Resolve'da yapılır. J-cut (sonraki ses önce) ve L-cut (önceki ses sarkar) sabit duygu etiketi değil, işlevsel ses yerleştirme aracıdır; duyguyu iki sahnenin içeriği belirler.
- **Kare hassas kesim uyarısı:** FFmpeg `-c copy` yalnızca keyframe'lerde keser ve çok planlı kurguda birikimli senkron kayması yaratır; hızlı önizleme dışında kurgu kesimleri yeniden kodlanarak (`prores_ks` + `pcm_s24le`) yapılır.
- **Rough Cut -> Pickup döngüsü:** Kaba kurgu eksik bilgi, tepki, insert veya süreklilik boşluklarını üretim sürerken yakalar; eksikler eski take'in üstüne yazılmadan `inceleme.py` notlarıyla yeni pickup çekimi olarak izlenir.
- `ses` şeritleri FCPXML'de rol etiketli (`dialogue`, `music`, `effects`) bağlı klip olarak gelir; rough MP4'te miksli
  duyulur. `besteci birlestir` müzik şeridini kendisi yazar. Müzik klibinde `"klip_sesi_db": null` çekim sesini kapatır.
- Her klipte baş ve sonda ~0,5 sn kurgu payı bırak: kesmeyi aksiyonun ortasına koy.
- **9:16 dikey güvenli kolon:** Sosyal kesim (9:16) için kör merkez kırpma özneyi dışarı atabilir; kritik aksiyonu `shotlist.json` aşamasında merkez güvenli kolonda planla veya `sosyal.py` kırpmasında x-ofset kullan.

```bash
S="${SKILL_DIR:-$HOME/.agents/skills/sinema-studyo}/scripts"
python3 $S/kurgu_cikar.py Filmler/<slug>                    # taslak: rough MP4 + EDL + FCPXML
python3 $S/kurgu_cikar.py Filmler/<slug> --surum master --upscale-eksik   # 4K master zaman çizelgesi
```

Çıktılar: `05_kurgu/rough/<slug>_rough_vN.mp4`, `05_kurgu/export/<slug>_<surum>.edl` ve `.fcpxml`.

## 3. DaVinci Resolve'a aktarma (GUI)

1. Resolve → **File → Import → Timeline** → `05_kurgu/export/<slug>_taslak.fcpxml`
   (FCPXML klip yollarını taşır, medya kendiliğinden bağlanır). EDL yedek yoldur: önce medyayı
   Media Pool'a at, sonra EDL'i içe aktar; Resolve klipleri `FROM CLIP NAME` satırıyla eşler.
2. İnce kurguyu Resolve'da yap.
3. **Conform (4K'ya geçiş):** `kurgu_cikar.py --surum master --upscale-eksik` seçilen her take'i
   `08_teslim/4k/<take adı>.mp4` olarak **aynı dosya adıyla** üretir. Resolve'da Media Pool'da
   klipleri seç → sağ tık **Relink Selected Clips** → `08_teslim/4k/` klasörünü göster. Ad aynı
   olduğu için Resolve 4K dosyalara bağlanır, kurgun bozulmaz.
   Kilit katmanda yeniden çekilen çekimler farklı take adı taşır: `--surum master` zaman
   çizelgesini (FCPXML) kullan veya Resolve'da o klibi elle değiştir.
4. Proje ayarı: zaman çizelgesi 3840×2160, 24 fps; giriş klipleri farklı boyuttaysa
   *Input Scaling: Scale full frame with crop*.

FCPXML 1.8 ve CMX3600 EDL biçiminde yazılır. Resolve'da içe aktarma bu Mac'te henüz
denenmedi [denenmedi]; sorun olursa EDL yolunu kullan ve bana hata mesajını göster.

## 4. Renk akışı (iki katman: temiz kaynak + ayrı renk)

Kaynak ve temiz master her zaman `LOOK=0` (grain yok, renk müdahalesi yok, 10-bit HEVC). Renk yalnız
`07_renk/` katmanında durur ve geri alınabilir.

**Tek renk dosyası `07_renk/grade.json`:**
`{"kaynak": "otomatik|yonetmen", "teslim": "ic|davinci", "default": {...}, "scenes": {"<no>": {...}}, "shots": {"<shot_id>": {...}}}`.
Öğe: `lut` (`07_renk/luts/` altında `.cube`), `strength` (0..1), isteğe bağlı `extra`. Çözüm sırası default < sahne < plan.
- `extra` serbest ffmpeg metni değildir: yalnız `eq=` (contrast, brightness, saturation, gamma) ve `colorbalance=`
  (rs..bh), sayısal ve sınırlı. LUT yolu `07_renk/luts/` dışına çıkamaz. Doğrulama tek yerde: `scripts/_renk.py`.
- Güç LUT'a gömülür (`07_renk/luts/.onbellek/<ad>_s<güç>_<içerik özeti>.cube`); kurguda her klip tek `lut3d` alır, geçişte karışmaz.
- Miras: alt katman yalnız verdiği anahtarı ezer (plan yalnız `extra` verirse LUT ve güç sahne/default'tan gelir). Bir planda
  miras LUT'u etkisizleştirmek için `strength: 0` verilir; `lut: null` "kapat" anlamına gelmez, yok sayılır.
- LUT adı yalnız harf (Türkçe dahil), rakam, boşluk, `_ . -` içerebilir; tırnak, virgül, köşeli parantez reddedilir (lut3d tırnaklaması).
- `extra` sayıları üssüz, en çok 6 ondalıkla saklanır (`1e-05` değil `0.00001`).
- CDL yok; DaVinci'ye LUT gider. `01_bible/renk_mirasi.json` yalnız rapor aracıdır.

**Akış:**
1. `sinema.py renk baslangic <film> [--yaz] [--yeniden]`: Look DNA'dan deterministik başlangıç LUT'u
   (`referans_etiket` -> hazır ayar; ışık sıcaklığı ±0.04 temp; kontrast ±0.08; güç 0.8). Dolu default yalnız `--yeniden` ile ezilir.
2. `sinema.py renk ayarla <film> --hedef default|sahne:N|plan:ID [--lut] [--strength] [--extra] [--sil]`,
   `renk match <ref> --film F --plan ID --yaz` (eşleme filtresi plana yazılır), `renk scopes <take> --film F`.
3. `sinema.py renk grade <film>`: SECILDI take'lerin hızlı LUT önizlemesi (`07_renk/graded/`).
4. Temiz master (`..._LOOK0`) üretildikten sonra iç renkli master ikinci kurgu geçişidir:
   `sinema.py kurgu <film> --surum master --renk` (ad `_RENK`; katman boşsa "Renk katmanı boş" hatası).
5. `sinema.py renk teslim <film> ic|davinci`. `ic` (varsayılan): iç renkli master teslim edilir, QC onda yapılır.
   `davinci`: `sinema.py renk davinci-paket <film>` -> `08_teslim/davinci/<zaman damgası>/` (LUT'lar, grade.json, `renk_haritasi.csv`; eski paketler silinmez); temiz master + aynı LUT'lar Resolve'a aktarılır. `extra` (eq/colorbalance) LUT'a gömülmez, Resolve'da elle verilir.
   Pilot, teslim açıkça seçilmiş ama hiç LUT yoksa ya da grade.json bozuksa temiz master'dan (GPU) önce açık hatayla durur.
Pilot (Durak 3) aynı sırayı izler: grade yoksa baslangic, temiz master, teslime göre iç renkli master ya da DaVinci paketi.

### DaVinci Resolve yolu (seçmeli)

Resolve renk yönetimi:
- Color science: DaVinci YRGB. Timeline color space: **Rec.709 Gamma 2.4**.
- AI klipleri Rec.709 kabul edilir. Çıkışta web/Mac için **Rec.709-A** etiketi QuickTime'da
  doğru görünüm verir; yayın teslimi için Rec.709 Gamma 2.4.

Node sırası (her klip; renk bilimi, ACES 2.0, LMT vs 3D LUT ve CMY yoğunluğu için bkz. `references/renk-bilimi.md`):
0. **Gürültü Temizliği (Node 0):** Önce hafif Temporal NR (1-5 kare, luma), ardından çok hafif Spatial NR (yalnız kroma; mumsu ten dokusundan kaçın).
1. **Denge:** pozlama, beyaz dengesi (çekimden çekime eşleme, `shot match`).
2. **Sahne görünümü:** gruplu node (Group Post-Clip). Film DNA'daki renk yayı burada uygulanır
   (ör. 1. perde sıcak, 3. perde soğuk).
3. **Film görünümü / LUT:** gerekiyorsa tek bir LUT, düşük opaklıkla.
4. **Doku en son:** grain (orta ton ağırlıklı), halation. Resolve'un Film Grain efekti Studio sürümündedir; ücretsiz
   sürümde final dışa aktarımdan sonra hafif grain FFmpeg ile verilir
   (`noise=alls=4:allf=t+u`; temiz master her zaman `LOOK=0`, grain kaynağa basılmaz, en son eklenir).

**Teslim teknik düzeltmeleri:** HDR/SDR iş akışında yön daima **HDR master -> SDR trim pass** olur (SDR'dan HDR türetilmez). Sinema DCP bit hızı çözünürlükten bağımsız 250 Mbit/s tavanlıdır; X'Y'Z' kodlama konteyneri, DCI-P3 ise projeksiyon hedef gamutudur. RED log eğrisi `Log3G10` (`REDWideGamutRGB`), `IPP2` ise görüntü işleme hattıdır. Netflix `-27 LKFS` hedefi dialog-gated ve `-2.0 dBTP` sınırlıdır (bkz. `references/ses-muhendisligi.md`).

AI kliplerine özgü notlar: sahneler arasında renk sıcaklığı kayabilir (en sık süreklilik hatası);
önce eşleme yap, sonra stil ver. Aşırı keskinleştirme Real-ESRGAN'ın plastik dokusunu artırır.

### Programatik renk, vuruş ve bitirme araçları (`scripts/`)

- **`.cube` 3D LUT + skoplar + plan eşleme (`color.py`):**
  - `python3 <scripts>/color.py make -o 07_renk/main.cube --preset filmic_soft` (DaVinci'ye doğrudan yüklenir)
  - `python3 <scripts>/color.py scopes <video> --at 2.0 -o 07_renk/scopes.png` (waveform + vectorscope + histogram)
  - `python3 <scripts>/color.py match <referans.mp4> <hedef.mp4>` (iki plan arası renk eşleme filtresi)
  - `python3 <scripts>/color.py grade Filmler/<slug> --dry-run` (07_renk/grade.json ile SECILDI take'lerin LUT önizlemesi)
  - `python3 <scripts>/color.py baslangic|ayarla|teslim|davinci-paket Filmler/<slug> ...` (renk katmanı; yukarıdaki akış)
- **Müzik klibinde vuruşa kesme (`beats.py`):**
  - `python3 <scripts>/beats.py analyze 06_ses/muzik/sarki.wav -o 05_kurgu/beats.json`
  - `python3 <scripts>/beats.py plan 05_kurgu/beats.json --every 2`
  - `python3 <scripts>/beats.py snap Filmler/<slug> --beats 05_kurgu/beats.json --grid bar --dry-run` (edit.json kesmelerini vuruşa/ölçüye taşır, `.bak` yedekler)
- **Bitirme, jenerik, zorunlu AI etiketi ve 8 platform export (`finish.py`):**
  - `python3 <scripts>/finish.py label <video> -o <etiketli.mp4>` (MiniMax H3 kamuya açık paylaşımda zorunlu)
  - `python3 <scripts>/finish.py card -o card.mp4 --text "BASLIK"` / `credits` / `subs` / `interp --fps 48`
  - `python3 <scripts>/finish.py export <video> -o 08_teslim/masters/<ad> --preset youtube_4k|instagram_reels|prores_master|archive_h265`
  - `python3 <scripts>/finish.py qc <video> --target-lufs -14`
- **Otomatik haklar ve lisans raporu (`lisans_raporu.py`):**
  - `python3 <scripts>/lisans_raporu.py Filmler/<slug> --gelir-usd 0` → `08_teslim/LICENSE_REPORT.md`

## 5. Teslim

| Hedef | Görüntü | Ses |
|---|---|---|
| YouTube / web 4K | 3840×2160, 24 fps, H.264 veya HEVC 10-bit, yüksek bitrate | AAC 48 kHz, **-14 LUFS**, -1 dBTP |
| Sosyal dikey | 2160×3840 veya 1080×1920 yeniden kadraj (Resolve'da ayrı zaman çizelgesi) | -14 LUFS |
| TV yayını (EBU R128) | kanalın teknik şartnamesi | **-23 LUFS**, -1 dBTP |
| Arşiv master | ProRes 422 HQ veya DNxHR HQX | WAV 48 kHz 24-bit, stem'ler ayrı |

Teslim kontrol listesi (`08_teslim/delivery-checklist.md`):
- [ ] Picture lock onaylı, eksik veya çift kare yok (`bitir qc <video>`: siyah ve donmuş kare, ses, çözünürlük).
- [ ] Çekimden çekime renk tutarlı.
- [ ] Diyalog anlaşılır; müzik ve efektler özgün veya lisanslı.
- [ ] Altyazı ve jenerik kontrol edildi.
- [ ] MiniMax H3 çıktısı varsa gösterim bölgesi lisansa uygun (AB, UK, Güney Kore, ABD değil).
- [ ] Prompt'lar, seed'ler, keyframe'ler ve take log arşivlendi.
