# Değişiklikler

## 2.11.0 (2026-12-02)

Endüstriyel prop ve 3B `.glb` üretim hattı (Faz 1) kılavuz, motor, kesim ve GUI düzeyinde birleştirildi; Apple M5 Max
üzerinde 256 / 384 / 512 çözünürlük ve 3 prop kabul testiyle ölçüldü.

- **Yeni `references/endustriyel-prop-tasarimi.md`:** 2B/3B prop tasarım kılavuzu (kesin fonksiyonel nesne adı, çalışma
  anatomisi, CMF ve dönem dışlama, YAML model tarifi, nesne türüne göre 3B yolu kararı, 3B kaynak kuralları, 3 açılı
  kalite kapısı). `SKILL.md` departman tablosuna ("Prop ve endüstriyel tasarım" ve "Görsel masası") bağlandı.
- **Onaylı 2B karttan 3B kaynak (`gorsel.py`):** `gorsel glb` artık yalnız `__foto__` değil, tüm onaylı 2B referans
  kartlarından `edit` motoruyla `__3d_kaynak.png` üretir (karakter `__kart__` üç görünümden tek görünüm kırpar); 2B kart
  yoksa uyarıyla `t2i` yedeğe düşer. Mevcut `.glb` üzerine yazılmadan önce `.glb.bak` olarak yedeklenir.
- **Zıt fon otomasyonu (`_glb_zit_fon`):** parlaklık ölçümü ve açık/saydam anahtar sözcüklerle (`white`, `porcelain`,
  `glass`, `silver`, `ceramic` vb.) açık renkli nesneler için orta-koyu mat gri, koyu nesneler için açık mat gri fon
  seçilir; 17. yüzyıl dönem dışlama isteme eklenir.
- **Arka plan kesimi ve GUI önizleme (`_glb_kamera.py`, `CastGallery`/`CastCard`):** çevrimdışı önbellekli `rembg`
  (`bria-rmbg` / `u2net`) birincil yol, CIE-Lab kenar medyanı + taşma dolgusu + alt gölge bandı budama yedek yol;
  `maske_saglik_kontrol` (`CUTOUT_RAPOR`/`CUTOUT_UYARI`) ve `<ad>.cutout.png` GUI önizlemesi eklendi.
- **Çözünürlük varsayılanı ve ölçümler (`SKILL.md`, `ogrenilenler.md` §48):** `config.json -> glb.cozunurluk` varsayılanı
  `384` yapıldı (ölçüldü: `256` ~64 sn / 6,6 MB, `384` ~65 sn / 15,2 MB, `512` ~73 sn / 27,2 MB). Uzun prop önizleme
  kamera mesafesi `2.75`'e çıkarıldı.
- Açık kalanlar (Faz 2): parametrik Blender `prop-kur`, YAML model tarifi otomatik yönlendirme, PBR doku pişirme.

## 2.10.0 (2026-12-02)

Blender departmanı skill'e bağlandı. Kod 29-30.11.2026'da gelmişti (`blender_kopru.py`, `_blender_sahne_kur.py`,
`_blender_kamera.py`, `_blender_floorplan.py`, `_polyhaven.py`, GUI `routes/blender.py`) ama SKILL.md onu hiç anmıyordu;
ajanlar departmanı bulamıyordu.

- **Yeni `references/blender-sahne.md`:** komut tablosu, iki katman (Master Set / plan sahnesi) ve sahiplik, kamera sözlüğü
  (size/angle/move → mesafe, yükseklik, hareket; tanınmayan hareketin `static-shot`a düşmesi), lens kilidi, motive ışık ve
  HDRI hakları, Yöntem B (blockout → FLUX ilk/son kare → H3 FLF2V), `.glb` döngüsü, onay ve güvenlik kuralları, aşama yerleşimi.
- **SKILL.md:** sürüm alanı; açıklamaya Blender tetikleyicileri; departman satırı; Aşama 2 (Master Set onayı) ve Aşama 4
  (Blender keyframe); motor seçimi tablosuna iki satır; ölçülmüş Blender süreleri; kırmızı çizgilere Blender kuralları.
- Bilinen açık (kodda, bu sürümde değişmedi): `blender set-kur` var olan master set'in üstüne korumasız yazar. Şimdilik
  koruma yalnız skill kuralıdır (sor, yedekle).
- **Kod tabanı:** repo `main` (`f18aabe`, 02.12.2026). Bu sürüm 2.9.0 sonrası gelen kodu da içerir: `_kod_dogrula` (görsel ve
  temporal flicker kapısı), `_kod_oneri` (Story-to-Motion önerileri), `_kod_manifest`, `_kod_asset_sunucu` (yerel GLB akışı).

## 2.9.0 (2026-11-26)

H3 çekiminde var olan seçenekler arayüze açıldı; adım ön ayarı eklendi.

- **`cekim --adim 4|6|8`:** adım sayısı ve ona bağlı sigma ön ayarı (`hyperflow-h3-flash-N`) birlikte değişir. Varsayılan 6
  (ölçüldü, bugünkü davranış). 4 adım yalnız taslak katmanda (çıkış 2); 4 ve 8 bu makinede **denenmedi**, süre tahmini
  6 adıma göredir. 6 dışındaki adımda take adının sonuna `__a<adım>` eklenir: 6 adımlı take ezilmez, "var" sayılmaz.
  Take günlüğünün `not` alanına `adim=N` yazılır.
- **GUI Çekim sayfası:** Orta katman, adım seçimi, öncelik (HERO, ESSENTIAL, SUPPORT, RECOVERY, OPTIONAL) ve Zorla
  seçenekleri; gece kuyruğuna ekleme aynı seçenekleri taşır. Ölçülmemiş ayarda süre "ölçülmedi" uyarısıyla gösterilir.
  21:9 orta katman boyutu arayüzde skill ile eşitlendi (1152x480).
- `engines/videoturko-h3.json` kuralı netleşti: ajan adımı kendiliğinden düşürmez; 4 ya da 8 adımı yalnız yönetmen seçer.
- Açılmayanlar: referanstan üretim (Ref2VA) ve SeedVR2 video yükseltme; önce ölçülü deneme gerekir.

## 2.8.0 (2026-11-26)

Kamera hareketi kataloğu: plan yazarken seçilecek hareket sayısı 9 kökten 92 harekete çıktı.

- **`kamera` komutu (`kamera.py`, `_kamera.py`, `references/kamera-hareketleri.json`):** `liste`, `ara`, `goster`; salt okunur,
  dosya yazmaz. Her hareket: Türkçe ad, planın `move` alanına yazılacak kısa İngilizce istem, ne zaman kullanılır, modelin
  bozduğu yer ve düzeltmesi, H3 uyumu. Arama Türkçe ve İngilizce adla, aksansız yazımla çalışır.
- **H3 uyumu dürüst:** yalnız `h3-cekim.md` ve `ogrenilenler.md` kanıtı olan hareketler `guclu` (yavaş dolly, yay, yörünge,
  vinç) ya da `riskli` (geniş açılımlı yukarı tilt: bitiş karesi ister) işaretli; kalan 81 hareket `denenmedi`.
- **Çift hareket uyarısı (`_tarif.KAMERA_HAREKETLERI`) katalogdan gelir:** eski dokuz grup aynı sırada durur; `slider`
  (truck grubu), `jib` (vinç grubu), `pedestal` ve `dutch roll / camera roll / barrel roll` eklendi. `dolly zoom` ve
  `vertigo` artık tek hareket sayılır (önceden dolly + zoom diye uyarı veriyordu).
- Katalog metinleri kendi sözlerimizle yazıldı; örnek videolar pakete girmez. Hareket listesinin kaynağı `CREDITS.md`'de.

## 2.7.0 (2026-11-26)

Hikâye hattı, görsel süreklilik masası ve model seçimi: GUI'de yaşayan akış skill'e sabitlendi (GUI ve ajanlar aynı kodu kullanır).

- **`hikaye` komutu (`hikaye.py`, `_senaryo.py`):** anlatım → sinopsis → senaryo sahneleri → bağlantı denetimi → plan ve ses taslağı.
  Her halka notlu onayla ilerler, üst değişirse alttaki bayat olur. Sahne kimlikleri yalnız `continuity.json`'dan seçilir
  (JSON şemasında sabit liste); kayıtsız öğe `yeni_oneriler`e gider. `ice-aktar` mevcut plan ve anlatımdaki pik satırlarından
  sahne kurar. Ayrıntı: `references/hikaye-akisi.md`.
- **`gorsel` yeni alt komutlar:** `nesne` (gemi, taşıt, eşya panosu), `isik` (gün saati ışık plakası), `revize` (seçili adaydan
  düzenleme, `--foto` ile gerçek fotoğraftan), `kare-al` (storyboard karesini aday yap), `foto-ekle`, `nesne-plan`; `onayla`
  `--nesne` ve `--saat` kabul eder. Karakter panosu 3 görünüm (ön, ¾, arka); sabit negatif listeler ve guidance (MLX-Serve
  negatifi yalnız guidance varsayılandan farklıysa uygular); filme özel `kacinilacaklar_en`.
- **`ayar modeller` (`ayar.py`, `_modeller.py`):** kurulu modelleri rollere eşler, rol bazında seçimi `config.json`'a yazar
  (`modeller.image|music|sound`, `niyet_modeli`, `video_motoru`, `gorsel.edit`, `tts.varsayilan`, `whisper_model`).
  `mlx_medya.model_sec` seçimi okur; kurulu değilse eski davranışa düşer.
- **`durum`:** Senaryo aşaması hikâye zincirinden (onaylı senaryo) okunur; zincir atlanırsa uyarır, engellemez.
  Varsayılan video motoru `config.video_motoru` (varsayılan `h3`).
- Mekân plakası isteminden modern ofis kalıntısı (gri ekranlar) çıkarıldı; yalnız tarif ekran geçiyorsa eklenir.

## 2.6.0 (2026-11-26)

Plan niyeti çekirdeği: yönetmenin plan cümlesi karta, kart kapılara ve üretime bağlanır.

- **Niyet kartı (`_niyet.py`):** yönetmenin sözü harfi harfine saklanır; plan türü, asıl an, başlangıç, bitiş, ses olayı
  ve kesilemez bayrağı karta yazılır. Düzeltmeler kayda geçer, ilk söz değişmez.
- **Tarif defteri (`_tarif.py`, `references/tarifler.json`):** `duragan`, `takip`, `yaklasma`, `acilis`, `darbe`,
  `zirve`, `kalabalik` türleri; her tür İngilizce plan alanlarını, iki kare ihtiyacını ve kesilemez pencereyi tarifler.
- **Yorumlayıcı (`_yorumcu.py`):** yerel modelle (`niyet_modeli`, varsayılan `gemma-4-e4b-it-4bit`) sıcaklık 0 ve
  `json_schema` ile kart kurar; iş bitince model boşaltılır. Değerlendirme seti: `tests/eval_niyet.py`.
- **`niyet` komutu:** `yaz`, `goster`, `duzelt`, `an`; `--kart` modeli atlar.
- **Üç yeni kapı (yalnız `hat_surumu >= 2.6` filmde engeller, eskide uyarır):** niyet onayı (`cekim`, `motor`,
  `onay ver --kapi storyboard`), bitiş karesi (`cekim`, `motor`), kesilemez an (`kurgu`). `onay ver|geri-al --kapi niyet`.
- **Kareler karttan:** `gorsel kare --hangi baslangic|bitis|ikisi`.
- **İki yeni uyarı (`_gramer.py`):** ses olayı zamanı (2 kare), tek kamera hareketi (`karmasiklik_kabul`).
- **Görünümler:** storyboard hücresi asıl an cümlesini taşır; `durum` önizleme kanıtında "niyet N/M onaylı";
  `shotlist.json` şablonunda `niyet: null`.
- **Test:** `tests/test_niyet*.py`, `test_tarif.py`, `test_yorumcu.py`, `test_gorsel_niyet.py`,
  `test_niyet_gorunum.py`; duman testi yeni kapıları çalıştırır.

## 2.5.1 (2026-11-26)

Arayüz bağlantısı için onay kaydı uçları.

- **onay liste --json:** kapılar, plan bazında keyframe durumu (`ok`, `eksik`, `bayat`), atlamalar ve gramer uyarıları
  tek sözlükte; FilmFactory Studio arayüzü bunu okur.
- **onay geri-al:** keyframe, storyboard veya tema onayını siler.
- **Bellek eşiği:** H3 öncesi MLX-Serve sınırı 4 GB (arayüzle aynı değer; `config.h3_mlx_rss_gb_max`).

## 2.5.0 (2026-11-26)

Yaratıcı gramer uyarıları ve belge tutarlılığı.

- **_gramer.py (yeni):** komut durdurmayan uyarılar; `storyboard tahta`, `onay liste` ve `durum` gösterir.
  Güvenlik, lisans ve maliyet engeller (`_kapi.py`); yaratıcı gramer yalnız uyarır, yönetmen gerekçeyle susturur.
  - Ölçek merdiveni: aynı sahnede ardışık iki plan en az 2 kademe farklı olmalı (8 kademe; insert, OTS, two-shot ve
    tanınmayan ölçek sayılmaz). Susturma: plana `olcek_kabul`.
  - Coverage: `shotlist.json` şablonuna `beat` ve `coverage`; çok karakterli sahnede tepki/yakın plan yoksa ve beat
    boşsa uyarı. Susturma: plana `coverage_kabul`.
  - Take kaydı: yeni `take-log.csv` dosyalarında `hata_sinifi` ve `izlendi` sütunları; oynatılıp izlenmeden `SECILDI`
    yapılan take uyarı alır. Var olan kayıt dosyası kendi başlığıyla sürer.
  - Stres testi: `gorsel onayla --stres <kare> <kare>`; referans en az 2 farklı koşulda denenmeden kilitlenirse uyarı.
  - Senaryo: `07-scene-breakdown.md` içinde giriş/çıkış değeri boş veya aynı olan sahne uyarı alır.
- **Belgeler tek kaynağa indi:** bölgesel düzeltme her yerde `gorsel duzelt --bolge` (olmayan `image-generator` aracı
  kaldırıldı); kilit çözünürlüğü en-boy oranına göre tek tabloda (`ogrenilenler.md` 6).
- **Test:** `tests/test_gramer.py`: gramer kuralları, eski take-log başlığının korunması, belgede geçen her
  `sinema.py <komut>` gerçekten var, kilit çözünürlük tablosu kodla aynı.

## 2.4.0 (2026-11-26)

Kapılar kodla uygulanır: belgede duran onay kapıları artık komutları durdurur.

- **_kapi.py (yeni):** tüm kapı kontrolleri tek modülde; sorun varsa çıkış 3. Kapılar yalnız 2.4.0 ile `baslat`
  edilen filmlerde engeller (`onaylar.json → hat_surumu`); daha eski filmlerde aynı kontrol uyarı basar ve devam eder.
- **onay (yeni komut):** `onay ver --kapi keyframe|storyboard|tema`, `onay liste`. Onay, onaylanan şeyin sha256
  özetiyle `<film>/onaylar.json`'a yazılır; tahta, kare veya tema sonradan değişirse onay bayatlar. Storyboard ve tema
  onayı yönetmenin sözüyle (`--not`) verilir.
- **Keyframe göz kapısı:** her keyframe için bakış, anatomi, fizik denetimi kayıt altında; üçü de `ok` değilse kayıt
  yazılmaz, denetimsiz kare varken storyboard onaylanamaz.
- **cekim / motor:** storyboard onayı olmadan çekmez; `cekim --katman kilit` gerekçesiz `RED` + `SECILDI` take ile
  başlamaz; H3 öncesi MLX-Serve belleği ölçülür (`config.h3_mlx_rss_gb_max`, varsayılan 6 GB).
- **besteci uret:** tema onayı olmadan üretmez. **kurgu:** gerekçesiz `RED` + `SECILDI` take'i kurguya almaz
  (gerekçe `take-log.csv → not`).
- **bitir qc:** piksel biçimi ve Rec.709 etiketlerini (aralık, matris, transfer, primaries) denetler; yanlışsa `FAIL`
  ve çıkış 2. `--master` 10-bit de ister.
- **arsiv paketle:** güncel lisans raporu, kapalı inceleme notları ve Rec.709 etiketli teslim dosyaları olmadan paketlemez.
- **Brief:** yeni filmde satır sayısı yerine zorunlu alanlar aranır (amaç, süre, platform, gösterim bölgesi, GPU bütçesi).
- **durum:** `SKILL.md` ile aynı 11 aşama (0-10; Müzik 7, Dağıtım/Arşiv 10), "Sıradaki tek adım" önerisi, gerekçesiz
  `RED` seçimi ve atlanan kapılar otomatik blokta. `templates/STATE.md`'den elle tutulan aşama tablosu kalktı.
- **--kapi-atla "gerekçe":** her kapıda yönetmenin açık isteğiyle atlama; `onaylar.json` ve durum raporuna yazılır.
  Brief ve bölge/lisans kapısı atlanamaz.
- **Düzeltme (kurgu):** kaba kurgu MP4'ü `concat` sonrası transfer ve primaries etiketini kaybediyordu; `setparams`
  ile yazılıyor (yeni `bitir qc` denetimi yakaladı).
- **Test:** `tests/test_kapilar.py` (43 birim testi), duman testine onay akışı ve kapı adımları.

## 2.3.0 (2026-11-25)

Denetim düzeltmeleri: drawtext'siz metin katmanı, kodla uygulanan kapılar, tek Rec.709 standardı.

- **_metin.py (yeni):** tüm yazılar şeffaf PNG (Headless Chrome, yedek OpenCV) + `overlay`. FFmpeg `drawtext` ve
  `subtitles` (libass) olmayan derlemelerde (Homebrew FFmpeg 9) storyboard tahtası, animatic, kart, jenerik, AI etiketi,
  afiş, an paftası, fragman kartları ve gömülü altyazı artık çalışıyor; Türkçe karakterler tam.
- **Kapılar:** `cekim` ve `motor` brief doldurulmadan gerçek çekim yapmaz (çıkış 3). Bölge kontrolü tek kaynakta
  (`_ortak.h3_bolge_sorunu`, `H3_YASAKLI_BOLGE`); `territory` metin olarak da doğru okunur (lisans raporu ve afiş
  uyarısı artık tek tek AB ülkelerini de yakalar).
- **durum.py:** sonraki aşaması bitmiş eksik aşamayı `ATLANDI` olarak işaretler; bölge ve H3 lisans kabulünü otomatik
  bloğa yazar; hat dışı storyboard dosyalarını ayrıca gösterir.
- **Rec.709:** `_ortak.REC709_*`, `rec709_h264`, `rec709_hevc10`; fragman, sosyal kesim ve H3 önizleme MP4'leri de
  gerçek bt709 dönüşümü ve etiketleriyle yazılır.
- **bitir upscale:** varsayılan `--engine optical` (Lanczos + mikro netlik), `--codec hevc10`, `hybrid` (%55 optik +
  %45 PNG AI), `config.realesrgan` yolu ve models klasörü; `kurgu --upscale-eksik` dış betik yerine bunu kullanır.
- **doctor:** `overlay` ve metin katmanı (Chrome/OpenCV) zorunlu kontrol; drawtext artık gerekmez.
- **Test ve lint:** `pyproject.toml` (ruff E9/F/B), `tests/test_birim.py` (44 pytest birim testi: kapılar, durum,
  zaman kodu, haklar, SRT, metin katmanı); kullanılmayan import'lar temizlendi.
- **dublaj:** mlx-whisper `python -m mlx_whisper.cli` ile çağrılır (eski `-m mlx_whisper` çalışmıyordu).
- **storyboard tahta:** hücre yüksekliği filmin en-boy oranını izler (21:9 keyframe'ler kırpılmaz).
- Chatterbox (Türkçe) ve mlx-whisper süreleri ölçüldü, SKILL.md bütçe tablosuna işlendi.
- Küçük düzeltmeler: `gorsel kare` 21:9 / 1:1 / 4:5 boyutları, `haklar_ekle` `file`'sız kayıtlar, `mlx_medya` bozuk
  shotlist'i sessizce 16:9'a düşürmüyor, an paftasında alınamayan kare uyarı veriyor.

## 2.2.0 (2026-11-24)

Görsel masası ve kurgucu.

- **gorsel.py:** karakter kartı ve mekân plakası referansları (`onayla` ile continuity.json'a), referanslardan
  düzenlemeyle keyframe (Qwen-Image-Edit-2511 / mflux), storyboard eskiz modu, bölgesel düzeltme (bölge dışı
  piksel-piksel korunur ve ölçülür), detay geçişi (kırp → 1536 px → yerine oturt), ekran katmanı (homografiyle köşe
  sabitleme; resim ve sabit kameralı video; tek ekranı GPU'suz değiştirme), değiştirilebilir görsel motorları.
- **dinamik.py:** hareket eğrisi ölçümü, an havuzu (sekans başına çakışmayan anlar + pafta), anlara duygu/favori/yasak
  etiketi, müzik vuruşuna göre hızlanan fragman kurgusu (fragman/teaser/aksiyon), hikâye bağı (bölüm konumu + bölüm
  içi hikâye sırası), dijital kamera efektleri (itme, sarsıntı, flaş, glitch, hız), karartma darbeleri, başlık kartları,
  Resolve için düz kesme `edit_fragman.json`; `ritim` ile hikâye kurgusunu vuruşa ve en canlı anlara oturtma.
- Kurgucu stilleri: `--stil` murch, schoonmaker, kahn, menke, lee-smith, sixel, walker, machliss, allen, eisenstein,
  fragman-evi (kesme çarpanı, efekt havuzu, duygu/hikâye ağırlığı, paralel ve çarpışma montajı, dondurulmuş kare);
  references/kurgucu-stilleri.md.
- SKILL.md: görsel masası ve kurgucu kuralları; references/dinamik-kurgu.md, sureklilik.md §6.

## 2.1.0 (2026-11-24)

Dağıtım departmanı ve yapım ofisi.

- **dublaj.py:** dublaj.json (diyalog satırları + ajan çevirileri), mlx-whisper transkripsiyon, Chatterbox ile orijinal
  sesle dublaj, 0,80-1,25 tempo ile yuvaya sığdırma ve uyarı, SRT (42 karakter / 2 satır / 17 cps), dil sürümü
  `edit_<dil>.json`, MuseTalk ile plan bazlı dudak eşleme.
- **sosyal.py:** plan başına ağırlık merkezli 9:16 / 4:5 / 1:1 çerçeveleme (izle, merkez, bulanık), öncelik tabanlı
  6/15/30 sn kısa kesimler, platform güvenli alan kontrol görseli.
- **afis.py:** 2x3, 16x9, 1x1, 4x5, 9x16 afiş ve ana görsel (seçili kare veya FLUX), künye bloğu, AI ibaresi; basın kiti.
- **inceleme.py:** TC notları plan/cue'ya bağlanır, Resolve marker EDL içe ve dışa aktarma, departman iş listesi.
- **kuyruk.py:** gece GPU kuyruğu, bitiş saati, DUR dosyası, caffeinate, bildirim, sabah raporu (gerçek/tahmin oranı).
- **arsiv.py:** sha256 manifestli arşiv, sürüm kaydı, YENIDEN_URET.md, doğrulama.
- kurgu_cikar.py: `--edit` ile dil/kısa sürümler (`_en`, `_15s` ekleri), ses şeritlerinde trim/sure/fade.
- Yeni klasörler: 06_ses/dublaj, 08_teslim/{sosyal,afis,altyazi,basin_kiti}, 09_arsiv; şablon kunye.txt.
- Belgeler: references/dagitim.md, references/yapim-ofisi.md. Duman testi 61 adım.

## 2.0.0 (2026-11-24)

Tek stüdyo yapısı ve besteci departmanı.

- **Tek giriş noktası:** `scripts/sinema.py <komut>`; tüm betikler `_ortak.py` ile yol ve ayarları çözer
  (`~/.config/sinema-studyo/config.json`, ortam değişkenleri). FilmFactory ve `cinecode` bağımlılığı kalktı.
- **Besteci (yalnız ACE-Step):** `besteci.py` spot, tempo haritası (hit point → ölçü başı), maket WAV + MIDI,
  ACE-Step cover/repaint üretimi, müzik QC (tempo, hit hatası, ton, tema benzerliği, LUFS, VO bandı), seçim ve
  birleştirme. Yeni: `score_plan.json`, `cue_sheet.json`, `references/besteci-zanaati.md`.
- **mlx_medya.py:** toplu modda ton/ölçü/referans/aday alanları artık iletiliyor; `--src-audio`, `--lyrics`,
  `--ekstra`; yeni `muzik-duzelt` (repaint) ve `muzik-ayir` (extract); her çıktı için `.wav.json` yan kaydı.
- **Ses:** `ses.py` (Chatterbox Multilingual, Kokoro, Google TTS; VO tedavisi; MuseTalk dudak senkronu).
- **Miks:** `mix.py plan` (mix.json → miks + gerçek DX/MX/FX/AMB stem), `mix.py sahne` (sahne loudness sıçraması).
- **Kurgu:** edit.json `ses` şeritleri FCPXML'de rol etiketli; rough MP4'te miksli. 4K upscale VideoTurko betiği
  yoksa `finish.py` + 10-bit HEVC'ye düşer.
- **Şema onarımları:** `beats.py snap` ve `color.py grade` artık paketin kendi `edit.json` / `take-log.csv` yapısıyla çalışıyor;
  `beats.py analyze --meter` ve olçü başı tespiti.
- **Yeni araçlar:** `motor.py` (engines/*.json profillerini çalıştırır: cli + ComfyUI), `storyboard.py` (tahta + animatic),
  `durum.py` (STATE.md otomatik bölüm), `doctor.py`.
- **Lisans:** yan kayıtlardan ticari olmayan üretim tespiti, ses klonlama rıza kontrolü, motor lisans hatırlatması,
  seçili cue'ların rights.json kontrolü. Yeni `references/lisans.md`, `CREDITS.md`.
- **Kurulum:** Claude Code, Codex, OpenCode ve Antigravity (IDE, CLI, eski yol) dizinleri; `--link` geliştirme modu.
- **Test:** `tests/smoke.py` (GPU ve model gerektirmez).

## 1.x

İlk birleşik paket (CAPP + VideoTurko H3 hattı + stüdyo post araçları).
