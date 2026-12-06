# Sinema Studyo — Yasayan Ogrenilenler Defteri (Kalici Hafiza)

Bu dosya her yeni film/fragman projesinde ve her yeni oturumda **ilk is olarak okunur**.
Uretim sirasinda yeni bir gorsel, ses, kurgu veya teknik hata yasandiginda ve cozuldugunde, ayni hatanin bir sonraki projede tekrarlanmamasi icin buraya yeni bir madde eklenir ve `scripts/skills-sync.sh` ile tum ajan klasorlerine senkronize edilir.

---

## 1. Gorsel Sureklilik: "Fotokopinin Fotokopisi" Yasagi
- **Sorun:** Yonetmen begenilen bir keyframe'de kucuk/bolgesel bir duzeltme istediginde metinden sifirdan yeni gorsel (text-to-image) uretmek tum odayi, kadraji ve isigi bozuyor.
- **Kalici Kural (SKILL.md "Gorsel masasi kurallari" ile ayni, tek kaynak orasi):**
  - Once referans: `sinema.py gorsel karakter` ve `gorsel mekan`, yonetmen onayindan sonra `gorsel onayla`. Sahne kareleri bu referanslardan duzenlemeyle uretilir: `sinema.py gorsel kare`. Metinden sifirdan uretim (`sinema.py medya gorsel`, yerel FLUX) yalniz referans oncesi ilk kesif icindir.
  - Begenilen bir karede bolgesel duzeltme istendiginde ("sadece sol ekrandaki figur degissin", "su nesneyi cikar") **asla sifirdan uretilmez**; orijinal kare temel alinarak `sinema.py gorsel duzelt --bolge` (bolge disi piksel-piksel korunur), kaba bolge icin `gorsel detay --bolge`, ekranlar icin `gorsel ekran` kullanilir. Eski kareler asla silinmez (`_eski_vN/` altina arsivlenir).

## 2. Bakis Yonu (Eye-Line) Kilidi
- **Sorun:** "Kameraya bakma" gibi negatif ifadeler FLUX/video modellerinde siklikla goz ardi ediliyor; karakterler aksiyon yerine objektife poz veriyor.
- **Kalici Kural:** Promptlarda daima **fiziksel pozitif kamera acisi** yazilir:
  - Gorev basindaki karakterler icin: `viewed strictly from behind, backs turned to camera, facing up toward the helicopter` veya `tight three-quarter side-profile looking off-frame directly at the green monitors`.
  - Karakter sadece senaryoda acikca POV dehset tepkisi olarak istendiyse kameraya bakar.

## 3. Anatomi ve Siluet Kilidi (`continuity.json`)
- **Sorun:** "Creature / monster" kelimesi tek basina verildiginde model bazi sahnelerde dort ayakli (quadruped), bazi sahnelerde insansi uretebiliyor.
- **Kalici Kural:** Proje basinda (`sinema.py baslat`) `continuity.json` icine anatomi kilidi yazilir: ornegin `strictly upright bipedal two-legged humanoid posture, walking vertically on two legs, never four-legged or quadruped`.

## 4. Fiziksel Prop, Mekanik ve Isik Tutarliligi
- **Sorun:** Bulkhead kapi kapatma sahnesinde kivilcim (`sparks`) eklemek iki kisinin kapiya kaynak yapiyormus gibi gorunmesine, belirsiz tarif ise havada donen tekerlek hatasina yol acti; cam catlamasinda "spiderweb" kelimesi yapay orumcek agi deseni cikardi.
- **Kalici Kural:**
  - Mekanik sahnelerde prop'un fiziksel montaji acik yazilir (`mounted firmly on a closed steel bulkhead door, zero welding sparks, zero bright flash`).
  - Dogal cam kirigi icin `spiderweb` yerine `natural irregular jagged vertical fracture line` kullanilir.
  - Her keyframe tahtasi yonetmene sunulmadan once 3 maddelik gozle kontrol kapisi uygulanir: **(1) Bakis yonu, (2) Anatomi, (3) Fiziksel mekanik tutarlilik.**

## 5. Muzik Hikaye Butunlugu ve Final Kesmesi (`besteci.py`)
- **Sorun:** Prompt'a 10+ celiskili tur etiketi doldurmak duz ve hikayesiz donguler uretiyor; iki ayri `--mod metin` cue'su yan yana koymak muzik turunu ortada degistiriyor; AI muzik modelleri son 5-6 saniyede kendiliginden yumusayip sonumleniyor.
- **Kalici Kural:**
  - Fragman skoru tek parca ve sade **3 perdeli hikaye yayi** (`[intro] -> [build] -> [climax]`, ornegin `[0.0, 2] -> [0.30, 5] -> [0.65, 8] -> [0.95, 10]`) ile uretilir.
  - Finalde erken yumusamayi onlemek icin parca hedef sureden **+7-8 sn uzun** uretilir, 3 perde RMS dB yukselisi olculur, tam zirvedeyken bicak gibi kesilir (`cikis_bicimi: "sert"`) ve tam o milisaniyeye `final_slam_tail.wav` (+4 sn yanki kuyrugu) baglanir.

## 6. Gercek 4K Kalitesi ve 10-bit HEVC Standardi (`LOOK=0`)
- **Sorun:** `taslak (640x384)` katmanindan dogrudan 4K'ya 6x buyutmek detaylari yumusatir; birlestirme sirasinda 8-bit `libx264` kullanmak karanlik sahnelerde banding/bloklanma yapar.
- **Kalici Kural:**
  - `taslak (640x384)` yalnizca hareket/kurgu onayi icindir.
  - Kilit katmani en-boy oranina gore degisir (tek kaynak `cekim_kuyrugu.py` `KATMAN` / `KATMAN_ORAN`): **16:9 = 1344x768**, **21:9 ve 2.39:1 = 1344x576**, **9:16 = 768x1344**. Taslak: 16:9 = 640x384, 21:9 = 768x320, 9:16 = 384x640.
  - Gercek 4K final her zaman **`kilit`** katmanindan Real-ESRGAN temiz 4K (`LOOK=0`) olarak uretilir ve `kurgu_cikar.py` 4K master ciktisini bastan sona **10-bit HEVC (`yuv420p10le`, `hvc1`)** koruyarak yazar.

## 7. Dinamik / Kinetik Kurgu (Duz Yapıştırma Yasagi)
- **Sorun:** Klipleri yalnizca duz kesmeyle uc uca eklemek fragman gerilimini dusurur; saldiri sahneleri 56 karede (2.33 sn) agir cekim gibi kalir.
- **Kalici Kural:**
  - `sinema.py vurus` ile muzik vuruslarina oturan kesmeler, **J-cut / L-cut ses kopruleri** (patlama sesi tepki kesmesinden 6-8 kare once baslar), kritik yakin planlarda **punch-in zoom**, darbe anlarinda **impact shake** ve ani sok saldirilarinda **hiz rampasi (`2.0x-2.2x`)** uygulanir.

## 8. Yerel Ortam ve Arac Kisitlari (Apple M5 Max, 48 GB)
- **Python:** Her zaman VideoTurko ortami: `$FILMFACTORY_ROOT/vendor/videoturko/.venv/bin/python` (numpy + cv2 kurulu).
- **FFmpeg 9.0.2:** `-vsync` yerine `-fps_mode passthrough`. Homebrew derlemesinde `drawtext` ve `subtitles` (libass) yok: tum yazilar (storyboard, kart, jenerik, AI etiketi, afis, gomulu altyazi, fragman kartlari) `scripts/_metin.py` ile seffaf PNG (Headless Chrome, yedek OpenCV) + `overlay` olarak basilir. Yeni betikte `drawtext` kullanma.
- **MLX-Serve ACE-Step:** `fsq.safetensors` eksikse `cover`/`repaint` HTTP 400 doner; `--mod metin` kullanilir.
- **RAM Guvenligi:** MiniMax H3 cekimine baslamadan once `MLX-Serve` RAM kullanimi kontrol edilir (`ps -o rss,comm -ax | sort -rn`).

## 9. Kendi Kendine Ogrenme Dongusu
- Her yeni proje veya revizyon turunda tekrarlanabilecek yeni bir teknik/gorsel ders ciktiginda bu dosyaya yeni bir madde eklenir ve `bash scripts/skills-sync.sh` calistirilir.

## 10. Uzuv/Anatomi Deformasyonu ve Nesne Butunlugu Kapisi (Video Paftasi)
- **Sorun:** Keyframe temiz olsa bile video hareketinde insan kollari/elleri deforme olabiliyor (`sc01_sh02`), cam tup ortadan ikiye ayrilabiliyor (`sc02_sh01`), kapali celik duvarda istenmeyen yaratik/delik cikabiliyor (`sc02_sh03`) veya iki karakter ortak bir kapiyi tek yone itmek yerine karsilikli itisiyor gibi durabiliyor (`sc03_sh01`).
- **Kalici Kural:**
  - Her video cekiminden sonra `04_cekim/sheets/` icindeki **8 hareket karesinin tamami** uzuv deformasyonu (kol, el, bilek, yuz) ve nesne butunlugu (cam tup/duvar parcalanmasi) acisindan gozle kontrol edilir; deformasyon varsa take `RED` edilip daha kontrollu aksiyon ve yeni seed ile tekrar cekilir.
  - Ortak fiziksel eylem (kapi kapatma/itme) sahnelerinde karakterler karsilikli degil, **ayni tarafta yan yana (`side-by-side pushing in the same direction`)** konumlandirilir.
  - Gorunmez darbe sahnelerinde duvar tamamen kapali ve saglam (`solid unbroken steel wall, zero holes, zero creature visible`) tarif edilir.

## 11. 10-bit HEVC Sahte HDR, Cift JPEG ve Plastik GAN Upscale Onlemi (Gercek Rec.709 + Optik Master)
- **Sorun (SECTOR 09 Otopsisi):**
  1. MiniMax H3 ham klipleri `yuvj420p` (`color_range=pc`, `color_space=bt470bg`, `transfer/primaries=unknown`) cikarir; bu pikseller `out_range=tv:out_color_matrix=bt709` ile matematiksel olarak donusturulmeden `yuv420p10le` HEVC'e basildiginda macOS QuickTime sahte HDR / asiri kontrast uygular.
  2. Eski `videoturko-upscale.sh` iki kez kayipli JPEG (`frame_%04d.jpg` + `-f jpg`) ve 2021 model `realesrgan-x4plus` kullandigi icin karanlik sahnelerde mikro doku oluyordu (mumsu/plastik yagli boya + lamba halesi).
  3. `kurgu_cikar.py --surum master` 21:9 projeleri bile zorla `3840x2160` yapiyordu.
- **Kalici Kural:**
  - Tum 4K ve 1080p render'larda piksel seviyesinde **`scale=...:out_range=tv:out_color_matrix=bt709`** + HEVC VUI **`-x265-params "colorprim=bt709:transfer=bt709:colormatrix=bt709:range=limited"`** + stream etiketleri (`-colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv`) zorunludur.
  - 4K yukseltme skill icinden yapilir: `sinema.py bitir upscale <in> -o <out> --size 3840x2160|3840x1608` (varsayilan `--engine optical`, `--codec hevc10`; AI gerekirse `--engine hybrid`). Eski `videoturko-upscale.sh` ayni mantigi tasir; varsayilan modu **`MODE=optical`** (tek gecisli Lanczos + hafif optik `unsharp=5:5:0.35`, `CRF=13`, sifir JPEG, sifir plastik GAN) olarak calisir; AI upscale gerekirse yalnizca kayipsiz **PNG** + `MODE=hybrid` (%55 optik + %45 PNG AI) kullanilir.
  - 21:9 Cinemascope projelerde master cozunurlugu otomatik **`3840x1608`** olarak korunur (`TARGET_SIZE=3840x1608`).

## 12. Kapilar Kodla Uygulanir (Brief, Bolge, Durum)
- **Sorun (SECTOR 09 denetimi, 25.11.2026):** Brief ve bible sablonlari bos kaldigi halde film 4K teslime kadar gitti; storyboard `drawtext` eksikligi yuzunden hat disinda elle uretildi; `territory` metin olarak yazildiginda lisans raporu ulkeyi harf harf okuyordu.
- **Kalici Kural:**
  - `cekim` ve `motor` brief doldurulmadan (`_ortak.brief_sorunu`, en az 5 icerikli satir) gercek cekim yapmaz (cikis kodu 3); `--dry-run` yalniz uyarir.
  - Bolge kontrolu tek kaynaktan: `_ortak.h3_bolge_sorunu` / `_ortak.H3_YASAKLI_BOLGE`. `territory` liste veya `"TR, AZ"` metni olabilir.
  - `durum` sonraki asamasi tamam olan eksik asamayi `ATLANDI` diye isaretler; geriye donuk tamamlanir.
  - Storyboard yalniz `sinema.py storyboard tahta` ile (`storyboard_p*.png`); elle uretilen tahta durum raporunda "hat disi" gorunur.
  - **2.4.0 eki (26.11.2026):** storyboard onayi, keyframe 3 maddelik goz denetimi, tema onayi, gerekcesiz `RED` + `SECILDI` take, Rec.709 etiketleri, teslim (lisans + inceleme notlari) ve MLX-Serve bellegi de kodla denetlenir (`scripts/_kapi.py`, kayit `onaylar.json`, komut `sinema.py onay`). Belgeye yazilan her yeni kapi ayni surumde `_kapi.py`'ye ve `tests/test_kapilar.py`'ye eklenir; yalniz belgede duran kapi kapi sayilmaz.
  - Yeni kapi yalniz o surumle acilan filmde engeller (`onaylar.json -> hat_surumu`); suren filmde uyarir. Boylece hat guncellemesi devam eden uretimi yarida birakmaz.

## 13. FLF2V (`end_keyframe` / `--end-img`) ile Fiziksel Kesinlik ve Reveal Kontrolu
- **Sorun (AMAT `sc01_sh04`, `sc02_sh03`, `sc03_sh01`, `sc03_sh01b`):** Tek baslangic karesiyle (`--init-img`) cok genis kamera acilimlari (ornegin cizmelerden baslayip yuze cikma), mekanik isabet (cekicin civi basina tam inmesi), sisten yavas hayalet siluet cikisi veya en ondeki topun final patlamasi istendiginde I2V modeli ya ilk kareden hedefi "kabak gibi" gosterir ya da yuz/mekanik sapmasi uretir.
- **Kalici Kural:**
  - `cekim_kuyrugu.py`, `shotlist.json` icindeki istege bagli **`end_keyframe`** alanini otomatik olarak `sd-cli --end-img` (MiniMax H3 FL2VA) parametresine baglar.
  - Kesin baslangic-bitis gecisi gereken hero planlarda iki uyumlu `1344x576` kare (`keyframe` -> `end_keyframe`) hazirlanir: ornegin **ayaklar -> govde+bakis+kalyon**, **cekic havada -> cekic civi basinda**, **yogun sis silueti -> sisten suzulen gemi**, **hazir top guvertesi -> en ondeki topun alevli patlamasi**. Son kare kilitli oldugu icin yuz ve fizik sifir bozulmayla oturur.

## 14. 180 Derece Eksen Kurali (Savas ve Karsilasma Yon Tutarliligi)
- **Sorun (AMAT deniz savasi):** Bizim kara kalyon ile dusman kalyonu ayni ekran yonune baktiginda izleyici iki geminin birbirleriyle savastigini degil, ayni gemiyi veya yan yana giden gemileri goruyormus gibi algilar; ayni sekilde yanan geminin hangi tarafa ait oldugu kopar.
- **Kalici Kural:**
  - Karsilikli savas/catisma sekanslarinda eksen proje basinda kilitlenir: **Taraf A (bizim gemi ve toplarimiz)** her zaman tek yone (orn. saga `->`), **Taraf B (dusman gemisi cikista ve vurulup yanarken)** karsi yone (sola `<-`) bakar.
  - Yazisiz ve simetrik karelerde eksen duzeltmesi kayipsiz yatay cevirme (`hflip`) ile sifir maliyetle uygulanir.

## 15. Sifir Klip Tekrari ve 3 Perdeli Neden-Sonuc Kurgusu
- **Sorun (AMAT v2):** Kilitli muzik suresini (`58.50 sn`) doldurmak icin mevcut 6 plani bolup araya tekrar eklemek ve top ateslemesini dusman gemisinden onceye koymak fragmanin 3 perdeli dengesini ve hikaye mantigini bozdu.
- **Kalici Kural:**
  - Fragman suresini doldurmak icin **asla mevcut klipler tekrar edilmez veya bolunup baska yere yapistirilmaz**. Kurgu %100 onayli storyboard sirasina ve ozgun planlara sadik kalir.
  - Sure ihtiyaci ya onemli dramatik planlari uzatarak (`90-114` kare), ya yeni ozgun plan ekleyerek ya da muzik/baslik karti suresini plana uyarlayarak cozulur.
  - Aksiyon neden-sonuc sirasi bozulmaz: **tehdit gorunur -> silah/top ateslenir -> hedef hasar alir/yanar -> sonuc yasanir**.

## 16. Kalabalik ve Aksiyon Sahnelerinde Mikro-Asenkronluk
- **Sorun (AMAT `sc03_sh01b` tavlon top guvertesi):** Firtinali denizde tum topcularin fitilleri ayni anda robot gibi senkron indirmesi gercekciligi bozar.
- **Kalici Kural:**
  - Kalabalik insan/ekip aksiyonlarinda (topcular, tayfa, yuruyen birlikler) prompt'ta **asenkron mikro-davranis** acikca tarif edilir (her figür farkli milisaniyede dengesini kurar ve tepki verir).
  - Coklu patlama/atesleme sahnelerinde **en arkadan kameraya en yakin olana dogru sirali dalga** kurgulanir; kameraya en yakin son patlama bir sonraki sahneye dogal **pik kesme (smash-cut)** noktasi olusturur.

## 17. Tek Mum / Tek Kaynak Fiziksel Isik Gercekciligi ve Hava/Deniz Surekliligi
- **Sorun (AMAT `sc02_sh04`, `sc03_sh05`, `sc03_sh01`):** Tek mumlu karanlik sahnelerde yapay ust/yan studyo isigi, kitaplik icinde tuhaf ek lambalar veya aydinlik gunduz penceresi atmosferi bozar; ayrica bir sahnede sutliman deniz varken sonraki sahnede kiyamet firtinasi gorunmesi surekliligi kirar.
- **Kalici Kural:**
  - Tek mum / kandil sahnelerinde isik **yalnizca gercek kaynagin yonunden** (orn. alttan ~2000K) gelir; ortam geri kalani Caravaggio chiaroscuro karanligina duser, gereksiz arka plan lambalari ve cift objeler (orn. iki keman) bolgesel duzenlemeyle temizlenir.
  - Ayni deniz/hava sekansindaki ardisik planlar (dusman gemisi cikisi, top guvertesi, yanan gemi, ana gemi) ayni deniz dalga siddeti ve karanlik firtina atmosferini paylasir.

## 18. Dersler tarife islenir, deftere yazilmakla kalmaz
- **Sorun:** Bir derste ogrenilen kalip yalniz bu deftere yazilinca sonraki filmde kimse okumadigi icin uygulanmadi; ayni hata (kesilen darbe, bitis karesiz hero plan, cift kamera hareketi) filmden filme tekrar etti.
- **Kalici Kural:**
  - Bir derste ogrenilen kalip `references/tarifler.json`'a (plan turu tarifi: iki kare, J-cut payi, kesilemez pencere) islenir; yalniz deftere yazilan ders bir sonraki filmde uygulanmaz.
  - Yonetmen plani `niyet yaz` ile bir kez anlatir; kapilar (niyet onayi, bitis karesi, kesilemez an) tarifi kodla zorlar.


## 19. Cam Gibi Master: AI Ham Take'e, Kurgu Sonra (Take Bazli Upscale) ve Mimari Cizgi Dalgalanmasi
- **Sorun (bimmetraj-reels, 27.11.2026):** Durak 3 AI yukseltmeyi kaba kurguya uyguluyordu. Kurgu her take'i once Lanczos ile 1080'e buyutup 8-bit H.264 CRF 17 yaziyordu; Real-ESRGAN bu zaten yumusamis kareyi x4 buyutup geri kucultuyor, sonuc %55 Lanczos ile harmanlaniyordu. Tipografi katmani da GAN'dan geciyordu.
- **Olcum (ayni ham take 544x960 -> 1080x1920, Laplacian keskinlik):** optik 122, hibrit 149, saf AI animevideov3 236 (22 sn / 56 kare), saf AI x4plus 331 (111 sn / 56 kare); titreme hepsinde ayni duzeyde.
- **Kalici Kural:**
  - Final master `kurgu --surum master --master-boyut WxH --motor realesrgan --upscale-eksik --loudnorm --cikti ...` ile kurulur: AI ham take'e (`08_teslim/up_<WxH>_<motor>/`), kurgu ve tipografi final cozunurlukte, 10-bit HEVC tek kodlama. Varsayilan model `realesr-animevideov3`; en yuksek netlik gerekirse `realesrgan-x4plus`.
  - Hedefi zaten karsilayan take (kod / still render) GAN'a sokulmaz. Hibrit karisim varsayilan degildir.
  - 1440p (2560x1440 / 1440x2560) bir teslim secenegidir.
  - **Mimari cizgi dalgalanmasi H3'ten gelir, upscale duzeltmez:** pencere izgarasi ve dikey hatlar ham take'te kareden kareye egriliyor. Duz cizgi sart olan mimari planlarda: (1) gercek geometri icin `kod --sablon mimari` (three.js; plan `mimari` alani: kat, plan kare/dikdortgen/L, hareket crane/orbit/dolly/sabit, gecis; olculen: dikey kenarlarin %87'si duz dogru uzerinde, aci sapmasi 0,06 derece; H3'te %3 ve 1,79 derece; `capture --verify` deterministik), (2) ya da yuksek cozunurluklu FLUX keyframe + `still` 2.5D kamera hareketi, (3) H3 kullanilacaksa `kilit` katman, i2v, kucuk kamera hareketi ve "rectilinear, perfectly straight vertical lines, orthogonal window grid" promptu.

## 20. Otonom On-Produksiyon: Sureklilik Senaryodan Once, Keyframe Tek Acili Referansla ve Kisi Kapisiyla
- **Sorun (oto-debug denemesi, 27.11.2026):** Pilot senaryoyu sureklilik onerisi olmadan yaziyordu; senaryo yalniz kayitli kimlikleri kullanabildigi icin 8 sahnede 0 karakter/nesne cikti. Sablon plan "plan var" sayildi, baglanti denetimi kisayolla atlandi. Keyframe istemi bos Ingilizce alanlardan kuruldugu icin 5 kare ayniydi; 3 gorunumlu karakter panosu referans verilince 8/8 karede ayni kisi ikilendi, nesne panosu tableti insan boyunda kutu yapti. Istemle duzeltme ("exactly one person", "real-world size") tutarsizdi: biri duzelince oteki bozuldu.
- **Kalici Kural:**
  - Durak 1 sirasi: brief (anlatim yoksa brief'ten turetilir) -> sinopsis -> `hikaye sureklilik --yaz --kaynak otomatik` -> sahneler -> senaryo -> baglanti (kayitsiz oge: sureklilik bir kez daha, kalirsa uyari) -> plan taslagi (bos ornek plan once silinir) -> `niyet yaz` (Turkce not -> Ingilizce kart) -> referans onizleme + `gorsel onayla --kaynak otomatik` -> keyframe -> ses taslagi -> storyboard tahtasi.
  - Keyframe'e karakter/nesne panosunun YALNIZ ilk gorunusu verilir (`_referans.tek_gorunum`, `<ad>__tek.png`); pano galeride kalir.
  - Her keyframe `gorsel denetle --kisi N` ile yerel goru modeline saydirilir (gemma-4 vision: etiketli 11 karede 11/11 [olculdu]); tutmazsa seed 43 ile bir kez yeniden, yine tutmazsa `keyframe_kontrol: gerekli` + uyari.
  - Isik referansi, mekan referansi varsa ayni mekanin yeniden isiklandirilmasidir (`gorsel isik --mekan`); deniz kiyisi icat edilmez. Yapi elemanlari (kolon, duvar) mekanin parcasidir, nesne degildir.

## 21. Efekt Seviyesi: Tepeye Normalize ve Efekt Aninda Muzigi Kis
- **Sorun (v03, 27.11.2026):** Olay efektleri farkli seviyelerde uretildi (olay01 tepe -13,5 dB); sabit `gain_db: -6` ile karisima girince muzigin ~11 dB altinda kaldi ve duyulmadi. Kullanici bunu "efekt denk gelmiyor / alakasiz" diye algiladi.
- **Kalici Kural:**
  - Kurgu `rol: effects` seritlerinin tepesini olcer ve kazanctan once `efekt_tepe_db` (varsayilan -3 dBFS) hedefine tasir (`_ses_seviye.py`, sinir -12/+24 dB).
  - Efekt suresince muzik `muzik_kisma_db` (varsayilan 5 dB) kisilir; 80 ms rampa. `edit.json`'da ikisi de ayarlanir, `muzik_kisma_db: 0` kapatir. Ortam (`ambience`) dokunulmaz.
  - Olculen sonuc (v03): efekt-muzik farki olay01 -10,7 -> +4,8 dB, olay02 -1,9 -> +3,6 dB; efektsiz bolge degismedi.
  - Senkronu ve "alakali mi" sorusunu olcum cozemez: kulakla onay yonetmendedir. Eski kurgu surumleri `05_kurgu/rough/_arsiv/` altina tasinir; surum numarasi arsivi de sayar, geri donmez.

## 22. Gerceklik Kritik Nesne: Referans Gercek Kaynaktan Turetilir, Kareler Yapi Kartina Gore Denetlenir
- **Sorun (Kalyon kabul denemesi, 27.11.2026):** Gorsel model (FLUX.2 klein 4B) gemi yapisini bilmiyor; nesne referansi ayni modelle sifirdan cizilince karikatur her kareye kopyalandi. Tarif/istem duzeltmesi cozmedi (ders 20).
- **Kalici Kural:**
  - Nesne turu (`tasit`, `yapi`, `silah`, `donem_esya` = gerceklik kritik; `urun`, `arac_gerec`, `diger` = sicradan) sureklilik onerisinde modelden alinir ama KARAR sabit listeye aittir (`_sureklilik.KRITIK_TURLER`); yonetmen GUI'den degistirir (`kritik_kaynak: yonetmen`).
  - Kritik nesnede pilot `kaynaklar` adimi: Commons'ta lisansli (PD/CC0/CC BY/CC BY-SA, NC/ND yok) gercek gorsel ara -> goru modeliyle 0-10 puanla -> >= 6 ise otomatik sec -> kaynaktan yapi karti (`_yapi.py`) -> referans `revize --foto` ile KAYNAKTAN turetilir (`__f<n>`, sifirdan cizim yok). Kaynak yok/ag yok pilotu durdurmaz: sicradan akisa duser, uyari + GUI'de "fotograf ekleyin".
  - Keyframe kapisi kisi sayisina ek olarak nesneyi yapi kartina gore madde madde denetler (`gorsel denetle --kart`, esik %60); tutmazsa seed 43, sonra `keyframe_kontrol: gerekli` + `keyframe_denetim` (GUI'de neden gorunur).
  - Kamera cumlesi (kadraj/aci/hareket) kare isteminin BASINDA (ortada kayboluyordu).
- **Gercek Commons bulgulari (28.11.2026) [olculdu]:** "Ottoman galleon" Kosova Hora koy fotograflari dondurdu; "galleon ship painting" gercek kamu malı gemi resimleri; sonuclara PDF/tarama sayfalari karisir (mime suzgeci sart); 5 kelimelik sorgular bos doner. Bu yuzden sorgular kisa ve sade uretilir, adaylar sorgular arasinda DONUSUMLU puanlanir (gurultulu ilk sorgu butceyi doldurmasin), goru modeli elemesi zorunludur.
- **Sinir:** yerel kucuk modelle tarihsel dogruluk garanti edilmez; sistem "kaynaga benzer ve karta uyar" der. Kalici yol olculu 3B model (GLB/IFC, lisans onayi bekliyor). Goru modeli puanlamasi ve yapi karti kalitesi bu oturumda MLX-Serve kapali oldugu icin gercek modelle DENENMEDI.

## 23. Turkce Ses Tasarimi: VoxCPM2 (Tarifle Ses, Sabit Tohum, Cumle Cumle Okuma)
- **Sorun (28.11.2026):** Kokoro Turkce okumuyor; Chatterbox yalniz var olan bir sesi klonluyor. Karaktere sifirdan, tarifle ses tasarlayan ve filmin basindan sonuna ayni kalan bir motor yoktu.
- **Kalici Kural:**
  - `ses.py tts --saglayici voxcpm2 --ses hazir/<ad>|<ad>/<cesit>` (motor: `vendor/voxcpm2`, ayri `.venv`, alt surec `python -m ses_tasarim.oku`). Kurulu degilse durur, baska motora SESSIZCE GECMEZ (`_voxcpm2.kurulu`).
  - Sesi tarif degil tasarim kaydi + tohum tasir: ayni ses + ayni tohum = bayt bayt ayni WAV [okuduk: upstream `docs/mac.md`]. Karakter sesi bir kez secilir, `ses` alaninda sabit kalir.
  - VoxCPM2 ~30 sn ustu tek uretimde kayar: metin cumle cumle (satir satir) yazilir (`_voxcpm2.cumlelere_bol`). Rakam ve tirnak yazma, sayilari yaziyla yaz (motor `okunamayan isaret` verir).
  - Kalite sabit: 16 adim, cfg 2.0; hiz icin dusurulmez.
  - Kelime zamani yan dosyada: `<out>.kelimeler.json` (altyazi ve dudak esleme icin). Yan `.wav.json` `lisans: Apache-2.0`, `yapay: true` tasir; `lisans_raporu` ZORUNLU "yapay ses" satiri yazar.
  - Bellek: motor ~5,3 GB RAM ve GPU'yu doldurur [okuduk: M4 Air olcumu]. GUI'de GPU kuyruguna girer (`is_gpu`); MiniMax H3 cekimiyle ayni anda calistirilmaz, tek GPU isi kurali.
  - Kurulum kokunu (`kur.sh --kok`) baska bir git deposunun icine koyma: audio.cpp yamasi `git apply` ile sessizce atlanabilir. Varsayilan `~/vox`; `.venv` ve sesler `vendor/voxcpm2` altinda kalir (vendor/ git disi).
  - Mac kurulum tuzaklari (28.11.2026) [olculdu]: (1) `kur.sh` model indirmesi kopunca yedek `curl` `-C -` OLMADAN dosyayi sifirdan indirir; kopuk baglantida modeli elle `curl -C -` ile tamamla, sha256 dogrula, sonra `kur.sh` dogru dosyayi atlar. (2) Yama 0003 (yalniz CUDA dosyalari) temiz v0.7.2'ye de uygulanmaz: kaynak `.cu` dosyalari CRLF, yama LF; `git apply --ignore-whitespace` ile uygulanir, `.yama_imzasi` betigin bicimiyle yazilir. (3) Command Line Tools'ta `metal` derleyicisi yok, Xcode yoksa `kur.sh derle` durur; gomulu kutuphane modu (`GGML_METAL_EMBED_LIBRARY=ON`, varsayilan) derleyiciye ihtiyac duymaz, yalniz betiklerin denetimi engeller.
  - Derleme ve hiz [olculdu, M5 Max, 28.11.2026]: Xcode olmadan `cmake` dogrudan (Metal ON, CUDA/Vulkan OFF, `GGML_METAL_EMBED_LIBRARY=ON`, `AUDIOCPP_MODEL_SET=custom`, `AUDIOCPP_MODELS=voxcpm2`, Release, hedef `audiocpp_cli`, cikti `~/vox/motor/build/bin/audiocpp_cli`) calisiyor; `kur.sh --adim kontrol` `MTL:0 Apple M5 Max` goruyor. Ilk okuma: 2,97 sn / 48 kHz mono WAV, soguk acilis dahil 18,5 sn duvar suresi.

## 24. Kritik Tasit Referansi: Sahne Karesi + Muhendislik Tablosu (28.11.2026)
- **Sorun:** Kalyon referansi 3 gorunumlu panoda onden/arkadan, kicsiz, yelkensiz ve ipleri birbirine girmis cikiyordu. AMAT referansi (yerel FLUX ile uretilmisti, model sinir degil) tek sinematik sahne karesiydi.
- **Kalici Kural:**
  - Kritik tasitta `gorsel nesne` panoyu degil tek sahne karesi uretir (`<ad>__sahne__s<seed>.png`): gemide kic ceyreginden bakis, kic kasarasi ve fenerler; mekan/saat filmin TARIFINDEN gelir. `__sahne__` adi korunur (revize de `__sahne__`); `__gorunum__` adi genis kareyi keyframe'de pano gibi kirptirir.
  - Olcum [olculdu, 6 bicim x 3 tohum]: pano zayif; tek yan profil + sartname 3 direk ve kic verdi; sahne karesi + AMAT dili en iyisi.
  - `zenginlestir` tasitta tabloya (`references/nesne_muhendisligi.json`, `_muhendislik.py`) gore denetlenir: kelime alt siniri ve eksik alan (kic, yelken, donanim...) geri bildirimle en fazla 3 kez yeniden istenir; "silhouette" yasak (gövde yerine siluet cizdiriyor).
  - Tablodaki tarihsel gercekler kaynakli TASLAKTIR (`dogrulandi: false`) ve onaylanana kadar modele GITMEZ; onay yonetmen/uzmaninindir. Ottoman kalyon icin kic diregi (lateen) dogrulanmadi.
  - AMAT karesi baska filmde kaynak olarak `gorsel foto-ekle` ile kopyalanir (AMAT'a yazilmaz) ve "Seçili fotoğrafı referans alarak üret" ile turetilir: kompozisyon korunur, ip duzeni ve kic fenerleri biraz zayiflar.
- **Sinir:** Yerel kucuk model ip duzenini (ratline/stay mantigi) garanti etmez; tablo tarifi ve sayilabilir madde denetimini guclendirir, son karar gozdedir.

## 25. Nesne Iskeleti: Yapiyi Kod Kurar, FLUX Yalniz Boyar (28.11.2026)
- **Sorun:** Yerel kucuk gorsel model ipin nereye baglandigini, serenin kac yelken tasidigini metinden kuramaz; ne kadar ayrintili tarif yazilirsa yazilsin ipler birbirine girdi (Kalyon olcumu). Sorun tek bir film degil, her kritik nesne icin gecerli.
- **Kalici Kural:**
  - Kritik tasit referansi `gorsel nesne` ile (varsayilan `--yol otomatik`) kural tabanli iskeletten uretilir: `_iskelet.py` + `_iskelet_gemi.html` (three.js, yerel, internetsiz) yapiyi geometriyle kurar (sudalar kuvvet plakasindan direk topuna, komsu sudalar arasi paralel ratline, stay'ler, serenler, kic galerisi, fenerler); FLUX duzenlemesi yalniz boyar (`__iskelet__<tohum>.png`). Ham kareler `01_bible/referans/nesne/_iskelet/` altinda, aday listesine girmez.
  - Yol karari gorunur ve degistirilebilir: yan dosyada `yol`, `aci`, `iskelet_param`, `guvence` (yuksek denetim gecti, orta denetlenemedi, dusuk sahne karesi ya da denetim kaldi), nesne kaydinda `referans_yolu` ve `iskelet_param` (GUI). Denetim yalniz tabloda `sayilabilir` alanlari sorar (direk, top deligi, fener, kic); ip duzeni gibi ince seyler gozle denetlenir.
  - Denetim tutmazsa bir kez `+17` tohumla yeniden denenir; iki kez tutmazsa `kontrol_gerekli`. Pilot ilk `aday:` satirini secer: en guvenli aday ilk yazilir.
  - Bilesen eksikse (three.js, node, capture.mjs, Chrome) ya da aile yoksa sahne karesine dusulur ve neden yazilir. Kaynak aramasi (Commons) artik varsayilan degil (`kaynak_arama: false`); hat tamamen cevrimdisi calisir.
  - Yeni aile eklemek: `_iskelet.AILELER`'e ad, sablon, sayisal parametreler ve `koru` metni; tabloda alt tur `sayilabilir` alanlari.
- **Olcum [olculdu, 28.11.2026, tek aile]:** ratline merdivenleri duzenli, ayni gemi uc kamera acisinda tutarli; yelkenler tup gibi, FLUX bazen parca ekler/dusurur. AMAT kalitesi tam yakalanmadi.

## 26. Uctan Uca Test: Hayvan Insan Cizilmesin, Keyframe Tabaga Oturmasin (28.11.2026)
- **Sorun:** Yalniz bir cumlelik hikayeyle (kedi fareyi kovalar, kurtadama doner) pilot: kedi gomlekli insan cocugu, fare orta yasli adam cikti; kurtadam karakter olmadi; 5 plan ayni metin; `none`/`unknown_setting` icin gorsel uretildi; keyframe'lerde karakterler ormanin ortasinda beyaz bir tabagin ustundeydi; "Brief'i doldur" GPU butcesine "3 gun" yazdi.
- **Kalici Kural:**
  - Karakter `tur` (insan | hayvan | yaratik; `_karakter.py`) sunucu alanidir; referans istemi, negatif liste, film anatomi kurali ve KEYFRAME istemi turune gore kurulur. "person", "clothing", "Correct human anatomy" yalniz insan varsa. Kisi kapisi (`oto.beklenen_insan`) yalniz insani sayar.
  - Hayvan/yaratik karelerinde olumlu zemin cumlesi ("natural real-world size, standing directly on the ground; no plate, platform, pedestal, studio floor or backdrop") bulunur. [olculdu] MLX-Serve edit ucu `negative_prompt`'u hatasiz kabul eder ama tabagi ENGELLEMEZ; edit cagrilarinda kisit olumlu cumleyle yazilir.
  - Onayli `time_of_day` referansi keyframe'e gorsel olarak girer (mekan hep son gorsel); `capture_lock`/`grade_lock` istemin sonuna eklenir [olculdu: soguk sis plakasi atmosferi tasidi].
  - Surekliliktir: yer tutucu kayit (`none`, `unknown_*`, "Undefined ...") kaydedilmez ve referansi uretilmez; hikayede gecen yaratik (kurtadam, vampir ...) karakter degilse bir kez geri bildirimle istenir, yine yoksa standart kayit eklenir.
  - Senaryo sahneleri ayni acilis cumlesini kopyalayabilir: niyet karti sozu onceki planlarda gecen cumleleri atar, plan basligini tasir; ayni baslangic durumlu planlar uyari verir.
  - Brief doldurma normalle edilir (GPU 30 dk/1/2/4 saat, sure makul aralik, platform metinde gecmiyorsa YouTube 16:9, dayanagi olmayan alan bos). Pilot Durak 1 bos brief'i anlatimdan kendisi doldurur (bolge ve H3 lisansi yonetmenin); anlatim yazildikca diske kaydedilir.
- **Acik:** karakterin donusum formlari ayni planda birlikte listelenebiliyor (kedi + kurtadam); plan metinleri hala kisa; karakter/mekan tarif zenginlestirme (P1).

## 27. Hikayeden Gorsele 12 Katmanli Denetim ve Fail-Closed Pilot (28.11.2026)
- **Sorun (`kedi-alti` + `kalyon-v02` vs `amat` denetimi):** Tarif zenginlestirmesi tek basina keyframe kalitesini kurtarmadi cunku (1) `gorsel.py` yakin planlarda bile genis `mekan` + `mekan` turevli `isik` plakasini `islem="edit"` icine verip kadraji kilitliyordu; (2) `kare_sahnesi` `start_state` varken `action`/`move`'u, `k_kare` ise karakter/nesne Ingilizce tarifini ve `gorsel_kurallar`'i dusuruyordu; `ref_roles` aramasi kimlik yerine tarif metniyle yapildigi icin olu koddu; (3) `_senaryo.py` `sira % 4` sabit kamera dongusu kullaniyor, `_yorumcu.py` 2. LLM cevirisini `continuity.json` baglami olmadan yapiyordu; (4) `oto.py` basarisiz referansi yine de kilitliyor, VLM kapaliyken fail-open geciyor, `uyarilar`'i `oto.json`'a yazmiyor ve `routes/oto.py` `is_gpu=False` ile GPU kilidini atliyordu; (5) pilot bitince GUI sekmeleri yenilenmedigi icin bayat form diski ezebiliyordu.
- **Kalici Kural:**
  - **Kadraja duyarli `edit` plaka kapisi (`gorsel.py`):** Yakin planlarda (`CU`/`ECU`/`MCU`) genis `mekan` plakasi `image[]` disinda tutulur; `mekan` ve ondan turetilen `isik` plakasi ayni cagrida birlikte verilmez. `loc_id`/`loc_desc` ayrilir (`ref_roles` kimlikle eslesir); `capture_lock`/`grade_lock` istemin basina, karakter/nesne Ingilizce tarifleri + `gorsel_kurallar` + `action` + `relative_scale` isteme eklenir.
  - **Sahne odacli kamera ve donusum kimligi (`_senaryo.py`, `_yorumcu.py`, `_tarif.py`):** `sira % 4` yerine `sahne_kapsama()`; 2. LLM cevirisi `continuity.json` baglami (`baglam_hazirla()`) ve tipli gorsel alanlarla (`staging`, `gaze_direction`, `lighting`, `relative_scale`) calisir; donusumlu sahnelerde `form_transition` (`start_characters`/`end_characters`) eski ve yeni formu ayni kareden ayirir; Turkce taslak ses `audio_tr` alaninda durur.
  - **Fail-closed pilot ve kalici uyarilar (`oto.py`, `_kapi.py`, `gui`):** `_tur_kapisi` basarisiz/cevrimdisi kaldiginda referans OTOMATIK KILITLENMEZ (`kontrol_gerekli: True`); `_kapili_kare` `beklenen == 0` iken de insan denetimi yapar ve VLM yanitsizsa fail-closed olur; `_kapi.keyframe_sorunu` `keyframe_kontrol == "gerekli"` plani engeller; `uyarilar` `oto.json`'a yazilip GUI'de gosterilir; `start_oto` `is_gpu=True` ile calisir; pilot bitiminde tum GUI sekmeleri `refreshTick` ile yenilenir.
- **Acik (`den` polis kovalamacasi canli testi, 28.11.2026):** (1) Arac/tasit (`polis otosu`, `kacis arabasi`) referanslarinda deformasyon (iskelet yalniz gemide var); (2) mekan-aksiyon uyumsuzlugu (araba kovalamacasina dar arnavut kaldirimi sokak uretilmesi); (3) baglanan planlardan "Keyframe uret" dediginde bos sablon `start_state` / sabit tohumla alakasiz mekan ve onceki denemeyle ayni gorselin gelmesi; (4) Plan niyetinin (`niyet`) otomatik doldurulmamasi yuzunden `sc01_sh01` niyet karti eksigiyle pilotun ve Storyboard onayinin patlamasi.

## 28. Yerel Tutarlilik Yukseltmesi: Otomatik Niyet, Arac Iskeleti, Yakin Yuz ve Cerrahi Revize (28.11.2026)
- **Cozulen (`den` canli testi + 10 video yerel sentezi):**
  - **Otomatik niyet & sifir bos sablon (`_tarif.py`, `_senaryo.py`, `niyet.py`, `oto.py`):** `plan_taslagi`, `niyet.yaz` ve `oto._niyet_yurut` artik LLM kapali olsa veya `"establish the place and the scale"` donse bile sahne/sureklilik temelli `varsayilan_niyet_karti()` uretir ve Durak 1 pilotta `onay ver --kapi niyet --kaynak otomatik` kaydeder; yonetmen GUI'den diledigi zaman duzenler.
  - **Aksiyon-mekan fiziksel uyumu (`_sureklilik.py`):** `aksiyon_mekan_uyumu_duzelt()` araba/polis kovalamacasi gecen hikayelerde dar/arnavut kaldirimi sokaklari (`narrow_city_streets`, `cobblestone alley`) genis cok seritli asfalt cadde/bulvara yukseltir.
  - **3B otomobil/polis araci iskeleti (`_iskelet.py`, `_iskelet_arac.html`, `nesne_muhendisligi.json`):** Cevrimdisi Three.js otomobil geometrisi (4 hizali tekerlek, sasi, farlar, polis tepe lambasi) ve sayilabilir dogrulama kurallari; FLUX yalniz boyar.
  - **Cift girdi yakin yuz + film/plan tohumu + cerrahi revize (`_referans.py`, `gorsel.py`, `routes/storyboard.py`, `KeyframeGenerate.tsx`):** Insan `CU`/`ECU`/`MCU` planlari icin `yuz_kirp()` (`__yuz.png`); film+plan bazli deterministik tohum (`plan_tohumu` / `_default_shot_seed`); `k_revize()` varsayilan `MODIFY ONLY` + `PRESERVE UNCHANGED` zarfi ve `--cerrahi` VLM 5 alanli JSON ayristirma; `_shot_has_locked_refs` tum 4 grubu kontrol eder ve uretim oncesi bos `start_state`'i doldurur.
  - **MiniMax H3 `ref_mod` hazirlik kancasi (`cekim_kuyrugu.py`):** `ref_mod` kaydi varsa `"as seen in picture N"` + `__ref_mods.json` yan dosyasi ekler (yoksa no-op).
- **Sonraki yerel arastirma:** `vendor/ComfyUI` kurulu ama `custom_nodes/` altinda `ComfyUI-Flux2Klein-Enhancer`, `ComfyUI-NKD-Klein-Tools` ve H3 `Ref Mods` dugumleri henuz yuklu degil; bulut opsiyonu (`Seedance 2.5` / `Soul ID`) en son opsiyonel katman olarak ertelenmistir.

## 29. MiniMax H3 Tek Blok Fragman Tarifi & SeedVR2-3B Colab A100 Plani (29.11.2026)
- **Resmi MiniMax H3 Tek Blok Fragman Kalibi (`Epic Space Opera Teaser` referansi):**
  - H3 tek bir uzun/ritmik prompt blogunda yalniz kamera degil, kurgu temposu, isik patlamalari ve tipografik baslik karti animasyonunu birlikte yonetebiliyor: *"Keep the pace fast and the scale enormous without letting the edit drag. Use sharp hard cuts, a shaking command deck, white-hot flashes, split-second black frames, and a violent jump-to-warp impact. Title cards should use wide-tracked cinematic typography—not pure white—with restrained material texture, subtle illumination, and a faint edge glow. Animate the titles by emerging from deep-space shadow, catching a sweep of starlight, opening their letter spacing, leaving a slight afterimage, and flashing briefly against black."*
  - Fragman sablonlarinda ve tek hareketli orbit/kamera planlarinda (1 cekim = 1 acik hareket + ozne merkezde + arka plan paralaksi) dogrudan referans kalip olarak kullanilir.
- **SeedVR2-3B Zamansal Video Upscale & AMAT Final Plani:**
  - `vendor/videoturko/model/seedvr2/` (`seedvr2_3b_int8_convrot.safetensors` + `ema_vae_fp16.safetensors`) diskte hazir ve `sd-cli -M vid_upscale` tarafindan destekleniyor; ancak M5 Max Metal uzerinde 4K'da `12.3 dk/kare` surdugu icin yerel otomatik hatta baglanmadi.
  - **Yonetmen Karari (29.11.2026):** **AMAT** filminin 4K final yukseltmesi **Google AI Ultra Colab A100 CUDA (~30–90 sn)** uzerinde `SeedVR2-3B` zamansal upscale ile denenecek (`docs/google-ai-ultra-plani.md` §1).


## 30. Donem Anahtari, Kiyafet, Mekan Zamani ve Pilot Referans Duragi (29.11.2026, `amat-v2`)
- **Sorun (AMAT V2 ilk pilot):** Referanslar yanlis cikti: Suleyman Reis kot pantolon ve mavi gomlekle, Galata gunduz ve modern binalarla, gemi guvertesi kapali koridor gibi; hayalet gemi icin uydurma `ghost` karakteri; 17 maddelik anlatimdan 15 sahne. Kok neden kodda ve verideydi: karakter karti sablonu "plain clothing details" diyordu; donem hicbir istemde yoktu (05-look-bible.md okunmuyor); mekan plakasi gunun saatini bilmiyordu; `hayalet*` kurali "hayalet gemi"yi yaratik sandi; kucuk model sahne listesini kisaltti.
- **Kalici Kural:**
  - `continuity.json` `donem` (Ingilizce, tek satir; GUI: Mimari > Cekim dili ve kurallar > "Donem ve dunya"). Karakter karti ve keyframe istemine `Period: ...` olarak girer; mekan plakasi ve nesne istemlerine KOSTUMSUZ hali (`_ortak.donem_mekan`) girer [olculdu 29.11.2026: "period-accurate costumes" bos Galata plakasina onlarca kostumlu insan cizdirdi].
  - Karakter karti: "clothing exactly as described" (sade giysi degil). Mekan plakasi: mekanin planlarda en cok kullanildigi gunun saati `Time and weather:` ile eklenir ve sonda `No people.` tekrarlanir. [olculdu] Suleyman Reis donem kaftani ve kemerle, Galata gece ve dolunayla cikti.
  - Surekliliklik talimati: insanlar icin 25-45 kelime (yas, yuz, kiyafet parca parca, malzeme, renk); iki ayri kisi ayni sozlerle anlatilmaz; "ghost ship/hayalet gemi" karakter degildir; mekanda acik/kapali ve yapi parcalari (direk, halat) yazilir; `donem` alani onerilir.
  - Anlatimda en az iki numarali pik satiri (`N. scXX_shYY · Baslik: aciklama`) varsa sahne listesi BIREBIR onlardan kurulur, model kisaltamaz.
  - Pilot Durak 1 referans onizlemelerinden sonra keyframe oncesi DURUR (`oto.json referans_bekliyor`); ikinci baslatma yonetmenin "devam" demesidir (`referans_onay`). Kapatmak: config `referans_duraklat: false`.
- **Acik:** Kalyonun iskelet referansi bilerek sahne baglamiyla uretilir (olculmus tasarim); `.glb` ise metinden ayri bir "3d_kaynak" ciziminden uretilir ve 2D referansla ayni tasarim olmayabilir. Keyframe asamasinda olculmeden degistirilmedi. Ship deck/gemi mekani tarifleri hala modelin yazdigi kisa tarifi tasir (veri, kod degil).

## 31. Blender Koprusu Faz 1: `sinema.py blender durum|cekim` (29.11.2026)
- **Ne yapar:** Unity koprusunun ikizi. `blender_kopru.py` + `_blender_render.py` (Blender icinde) + `_blender_kamera.py` (saf Python kamera plani). Plan `size/angle/move` alanlarindan kamera yolu, planin nesne/karakter/mekan `glb`'lerinden sahne (yoksa yer tutucu kup), kareler `04_cekim/blender/<plan>/frames/frame_00001.png` (16 bit PNG), mp4'e paketlenir (`unity_kopru._kareleri_paketle`), `04_cekim/takes/` + `take-log.csv` `katman=blender`.
- **Renk (LOOK=0):** `view_transform=Standard`, `look=None`; renk ayri katmanda verilir (`07_renk/grade.json`, bkz. §49). Cikti mp4 Rec.709 (bt709).
- **Agir is kurali:** `--onay` olmadan calismaz, once tahmini sureyi soyler; calismadan once MLX modelleri bosaltilir.
- **[olculdu, Blender 5.3.0]** Motor adlari `BLENDER_EEVEE` (NEXT yok) ve `CYCLES`; Cycles Metal GPU (Apple M5 Max 40 cekirdek) acilir; 2 karelik Cycles 32 ornek 320x180 ~165 sn surdu (Eevee 6 kare 480x270 birkac sn). Blender'in `--python-exit-code 1` olmadan betik hatasi cikis kodunu 0 birakir. Dunya rengi Blender 5'te `world.color` ile degil Background dugumuyle ayarlanir.
- **Kapsam disi (sonraki fazlar):** plan motoru olarak `blender` (`plan_ayarla`/GUI/oto/MCP), `glb-al`/`glb-ver`, `blender-mcp`, Geometry Nodes sablonlari.

## 32. "AI ile Oner" Karta Ozel + Kartin .glb'sini Blender'da Ac / Geri Al (29.11.2026)
- **Sorun:** GUI'de "AI ile Oner" Karakter/Mekan kartlarinin hepsine ayni uc hikaye ani (Galata, Kalyon, Parsomen) getiriyordu. Kok neden: istem modele yalniz brief + hikaye + kimlik veriyordu ve "yalniz bu ogeyi anlat" demiyordu; kucuk model hikayenin en gurultulu anlarina kacti; cevap dogrulanmiyordu.
- **Kalici Kural (`gui/backend/cast_suggest.py`):** Istem kartin baglamini tasir (mevcut Ingilizce tarif, planlarda ne yaptigi, hikayede ADININ gectigi satirlar, `donem`, kardes kartlar); talimat "yalniz bu ogeyi, baska kart ya da sahne degil, karakterde donemine uygun kiyafet". Cevap dogrulanir: baska kartin kimlik sozcugunu anan ya da bu kartin adi/tarifinden en az iki sozcuk tasimayan oneri elenir; 3'e tamamlanamazsa bir kez daha sorulur; yine olmazsa kartin KENDI tarifinden + donem anahtarindan turetilen yedek gelir (eski jenerik yedekteki "plain clothing" kaldirildi). Ortak unvan ('Kaptan') baska kartin hikaye satirini getirmez; donem sozcukleri ('Ottoman') yabanci sayilmaz.
- **Blender kopru faz 1b:** `sinema.py blender ac <film> --grup nesne|karakter|mekan --ad <id>` kartin .glb'sini Blender'da acar (`--arka`: ice al + disa aktar + kapat); duzenleyince Dosya > Disa Aktar > glTF 2.0 ile `_blender_cikis/<ad>.glb`'ye kaydedilir (yol panoya kopyalanir); `blender glb-al` dosyayi dogrular (glTF basligi), kartin glb yoluna koyar, eskisini `.bak` yapar, `continuity.json`'a `kaynak_glb: blender` yazar. GUI: kartta "Blender'da ac" / "Blender'dan al" (yalniz .glb'si olan kartlarda). Unity icin ayri dugme yok: mevcut "3D .glb Yukle" Unity/Mixamo/Meshy cikislarini ayni dogrulamayla alir.
- **[olculdu]** Gercek Blender 5.3 ile kupten GLB -> ac(--arka) -> glb-al gidis-donusu gecti; kalyon kartinda GUI rotasi Blender'i gercekten acti.
- **Acik:** Modelin onerileri bazen yine eleniyor (Suleyman Reis'te 3 denemede yedege dusuldu); asil sebep kartin kendi tarifinin jenerik olmasi ("Middle-aged man of commanding presence..."). Gemi guvertesi tarifi "enclosed" kelimesini hala tasiyor (veri).

## 33. Gemi Donanimi: `sinema.py blender donanim` (29.11.2026, amat-v2 kalyonu)
- **Sorun:** Hunyuan3D kalyonu TEK birlesik mesh (152.909 kose, UV/malzeme yok): govde ve kasaralar iyi, direkler ince boru, serenler cubuk, yelken yok denecek kadar az, direk diplerinde erimis ip, govdenin altinda genis bir zemin tablasi.
- **Cozum:** `blender donanim <film> --ad <id>` govdeyi korur, `z > kesim` (govde+kasara ustu, boyun %34'u) her seyi ve levhayi siler, donanimi prosedurel kurar: direk, seren, siskin kare yelken (pruvaya dogru, taban kavisli), civadra + 2 bas yelkeni, kic yelkeni, halat/stay; adli parcalar (`govde`, `direk_N`, `seren_N_K`, `yelken_N_K`, `ip_*`), duz PBR malzeme (koyu ahsap, mat kara kumas). Cikti `_blender_cikis/<ad>.glb` + 3 onizleme PNG; kartin kendi .glb'si DEGISMEZ, kilitleme yonetmenin "Blender'dan al" dugmesiyle.
- **Olculen heuristikler (saf, testli: `_blender_donanim_plan.py`):** Direkler "en yuksek nokta" ile degil, ust bantta merkez hat nokta SAYIMIYLA bulunur (stay hatlari tepe profilini bozar; kalyonda y=-0.40, 0.00, 0.44). Pruva = kic kasarasinin buyuk kutlesinin tersi (kalyonda pruva -Y). Zemin levhasi = en alt %12'de govdeden 1.35x genis ince katman. Guverte genisligi levha disarida olculur (kalyonda 0.30; levha yuzunden 0.73 sanilmisti).
- **Acik:** Govde uzerinde Hunyuan'dan kalma erimis "chainwale" kabartilari duruyor; malzemeler duz renk (doku yok, dokulu ahsap icin pisirme adimi gerekir); yelkenlerin yelken-ip baglari basitlestirilmis; 3D -> keyframe -> video zinciri (`glb_acilar_render` -> FLUX `image 1` -> H3/Higgsfield ilk-son kare) bu yeni GLB ile henuz olculmedi.
- **glb-al onizlemeyi yeniler:** `blender glb-al` kilitledikten sonra karttaki 3 acili onizleme resimlerini (`<ad>__glb_onizleme/kareler`) yeni modelden yeniden uretir (render basarisizsa kilitleme yine gecerli, sonucta `onizleme_uyari`); `--dosya` olarak kartin KENDI .glb'si verilirse kopyalama ve `.bak` yapilmaz, yalniz onizleme yenilenir.

## 34. GUI Lightbox: Buyuk Pencerede Gorsel Inceleme (29.11.2026)
- **Sorun:** Kadro kartlari, aday cekmecesi ve storyboard kartlari gorselleri kucuk gosteriyordu; kalite (kiyafet, yelken, cift gemi gibi hatalar) kucuk onizlemede okunmuyordu.
- **Kalici Kural (`gui/frontend/src/components/Lightbox.tsx`):** Yerel `<dialog>` (`showModal()`, `closedby="any"`; Esc, odak, arka plan kilidi tarayicidan; `dialog:modal`/`::backdrop` icin `overscroll-behavior: contain`), ekranin ~%95'i. Oklar (← →) ayni kumedeki gorseller arasinda gezer ve sarar; `+`/`-`/`0` ve yakinlastirma dugmeleri %100-400; gorsele tiklamak sigdir/%200 arasi gecer; gezince zoom sifirlanir; "Yeni sekmede ac". `useLightbox()` kancasi: `lb.open(items, start, title)` + `{lb.node}`.
- **Baglandigi yerler:** Kadro kartlari ("⤢ Buyut": once kilitli referans, sonra tum adaylar), aday cekmecesi (secili aday), storyboard kartlari (gorunen tum planlarin keyframe'leri sirayla), plan ayrinti paneli (ilk/son kare). Cekmecenin pencere-duzeyi Esc kapatici, acik bir `dialog[open]` varken calismaz (yoksa Esc iki katmani birden kapatirdi).
- **Olculdu (gercek tarayici):** kart -> lightbox 1/3, ok tusu 2/3, zoom 200%, Esc yalniz lightbox'i kapatir cekmece acik kalir, storyboard lightbox'i keyframe'i 1344x576 tam boyutta gosterir. Acik: "Buyut" yalniz gorsel varken cikar; videolar (kod cekimi) bu surumde kapsam disi.

## 35. Kart Tarifi Sekme Profilleri: Tek Cekirdek (AI ile Oner, Brief'ten Oner, Pilot) (29.11.2026)
- **Sorun:** "AI ile Oner" dort sekmeye tek sema ve tek talimatla soruyordu, `senaryo.json` sahnelerini hic okumuyordu; model yetersiz kalinca her sekmenin sabit 3 jenerik yedegi ("Dogal Gercekci Portre") geliyor, iki karaktere ayni oneriler dusuyordu. Yedek metinleri uygulandikca kart tarifini kirletiyordu (`boatyard_quay` tarifinde ayni kalip iki kez).
- **Kalici Kural (`scripts/_kart_profil.py`, `scripts/_kart_oner.py`):** Her grup kendi alanlarini doldurur (karakter: yas, yapi, yuz, sac, kiyafet, ifade, ayirt; mekan: ortam, mimari, malzeme, olcek, atmosfer, ayirt; nesne: bicim, malzeme, renk, parcalar, durum, olcek; saat: kaynak, yon, renk, gokyuzu, golge, atmosfer). Model her alani Ingilizce + Turkce (`<alan>_tr`) cift olarak yazar; Ingilizce FLUX tarifi ve karta uygulanan Turkce metin alanlardan KODLA birlesir. Kanit once senaryo sahnelerinden (kimlikle bagli `mekan/saat/karakterler/nesneler`, `olay`, `replik`, `ses.ortam`), sonra plan satirlari ve hikaye cumlelerinden gelir.
- **Eleme:** bos alan; Ingilizce alanda Turkce harf; kardes kartin adinin TUM sozcukleri; nesnede mevcut tarifteki sayinin (58 top) dusmesi; hayvanda giysi/insan ozelligi; tekrar. En cok 3 deneme (sicaklik 0.5/0.8/0.9). Jenerik yedek YOK: gecerli tasarim cikmazsa yalniz "mevcut tarif + donem".
- **[olculdu, gemma-4-e4b, amat-v2]** Kardes adi kurali once kimlikteki/etiketteki her sozcugu yasakliyordu ("black", "heavy", "genis", "yogun"): 9 adaydan 1'i geciyordu. "Adin tum sozcukleri gecerse" kuralina inince dort sekmede tek cagrida 3/3 gecerli tasarim, 6-12 sn. Model ilk surumde mekan alanlarina Turkce yazdi; "ENGLISH ONLY" talimati + harf denetimiyle duzeldi.
- **Tek cekirdek:** GUI "AI ile Oner" (`gui/backend/cast_suggest*.py` yalniz yeniden disa aktarir), "Brief'ten oner" (`_kart_oner.toplu_zenginlestir`: her kart icin 1 tasarim, hicbir sey kaydetmez, basarisiz kart kisa tarifle kalir ve uyarilir, model yoksa ilk hatada durur) ve pilot (`oto._zenginlestir_kimlik`: once profil, gecerli tasarim yoksa eski `zenginlestir_genel`).
- **Acik:** Kucuk model kiyafette bazen donem disina kayiyor ("tunic", "fibula"); Turkce alanlarda "58 toplar", "savas hazir" gibi bozuk ifadeler; kisa adi olmayan mekan/nesnede Turkce metin adsiz ve kucuk harfle baslar. GUI test tarayicisinda ayni adrese 6'dan fazla sekme acilirsa canli telemetri baglantilari tarayici sinirini doldurur ve istekler askida kalir.

## 36. Kelime Senkronlu Altyazi: Metin Senaryodan, Zaman Sesten (29.11.2026)
- **Sorun:** `dublaj.py srt` zamani sesten degil, senaryo metnini satir suresine esit bolerek veriyordu; duraksamali repliklerde altyazi konusmadan once ya da sonra beliriyordu. Arayuzde altyazi dugmesi hic yoktu.
- **Kalici Kural (`scripts/_altyazi.py`, `dublaj.py srt --kelime`):** Ekrana yazilan kelimeler HER ZAMAN senaryodan (`dublaj.json` `metin` / `ceviri.<dil>`) gelir; mlx-whisper (`--word-timestamps True`) yalniz zamani verir. Eslestirme aksansiz/noktalamasiz anahtarla (`difflib`); yanlis duyulan ya da sayiya cevrilen kelimeler ("two hundred and thirty-four" -> "234") ayni zaman araligini harf sayisiyla paylasir, taninmayan kelime komsularinin arasina girer. Blok kurali: 42 karakter x 2 satir, 0.6 sn duraksamada / cumle sonunda / yeni replikte yeni blok, en az 1 sn ekranda, bloklar arasi 0.04 sn.
- **[olculdu, amat VO, whisper-large-v3-turbo]** Whisper, duraksamadan sonraki kelimenin basini sessizligin icine koyuyor: "Under" 3.04 sn, gercek konusma 3.39 sn (0.35 sn erken); ilk kelime 0.00 sn, gercek 0.28 sn. Cozum: `ffmpeg silencedetect` (-35 dB, 0.2 sn) ile basi sessizlikte kalan kelime sessizligin bittigi ana cekilir (`_altyazi.sessizlige_yasla`). Sonra iki blok basi olculen konusma basiyla ayni milisaniyeye oturdu. 8.6 sn'lik satirin taninmasi ~3 sn.
- **Ciktilar:** `08_teslim/altyazi/<film>.<dil>.srt` + kelime vurgulu `.ass` (`{\k}` karaoke, pysubs2 MIT; kurulu degilse yalniz SRT). `.ass` yan dosyadir: bu makinedeki FFmpeg'de libass yok, goruntuye gomme hala `finish.py subs --burn` (PNG katmani) ile ve kelime vurgusuz. Bayraksiz `srt` davranisi degismedi.
- **GUI:** Master ve Teslim > "Altyazi" paneli (`routes/subtitles.py`, `actions/SubtitleTools.tsx`): `dublaj.json` yoksa once `dublaj hazirla` calisir; kurguda diyalog seridi yoksa bos hazirlik silinir ve 422 doner.
- **Acik:** Yalniz 4 Ingilizce Kokoro satirinda olculdu; Turkce ses, muzik altindaki diyalog ve cok hizli konusma olculmedi. Blok sonu sessizlige yaslanmiyor (son kelimenin bitisi whisper'dan).

## 37. Harici Klibi Sahnelere Bolme: Kesimi Makine Bulur, Plani Yonetmen Secer (29.11.2026)
- **Sorun:** Higgsfield / Flow / Kling'den gelen uzun bir klip birden cok plan icerebiliyor; "Harici Take Yukle" butun dosyayi tek plana tek take olarak ekliyor ve hemen SECILDI isaretliyordu.
- **Kalici Kural (`scripts/_sahne_bol.py`, `sinema.py kare split <video> -o <klasor>`):** Kesimler PySceneDetect `ContentDetector` (esik 27) ile bulunur; 0.5 sn'den kisa parca (flas, tek kare patlamasi) komsusuna katilir. Parcalar ffmpeg ile `-ss` giristen once + yeniden kodlama (libx264 crf 14) ile kare hassas kesilir: akis kopyasi yalniz anahtar karede kesebilir. Renk donusumu ya da filtre yok (LOOK=0), kaynak piksel bicimi korunur.
- **Atama yonetmenindir:** Parcalar `04_cekim/harici_bolme/<tarih_saat>/` altinda bekler, `take-log.csv`'ye HICBIR sey otomatik yazilmaz. Yonetmen Dailies'te her parcaya plan secer; atanan parca o planin **YEDEK** take'i olur (SECILDI'yi yine yonetmen verir). Atamalar once topluca dogrulanir: biri gecersizse hicbiri tasinmaz. "Kalani kaldir" Cop Sepeti'ne tasir, kalici silmez.
- **[olculdu]** `amat_taslak_fragman_v1.mp4` (58.5 sn, 1920x804, hizli kesimli fragman): 35 parca, tespit + 35 kesim toplam 13 sn (M5 Max). Iki renkli sentetik videoda kesim 2.00 sn'de bulundu, parca sureleri 2.0 sn (+-0.1).
- **Bulunan eski hata:** `take-log.csv`'ye harici take satiri SABIT 18 sutunla yaziliyordu; `amat`'in gunlugu 16 sutunlu (`hata_sinifi`, `izlendi` yok), yani satirlar basliktan uzun oluyordu. Artik satir, dosyanin KENDI baslik sirasina yazilir (`shoot.log_external_take`).
- **Kurulum dersi:** `uv pip install scenedetect` yaninda `opencv-python` getirdi ve kurulu `opencv-python-headless` ile ayni `cv2` klasorune yazdi (iki paket ayni dosyalarin sahibi). `uv pip uninstall opencv-python` + `uv pip install --reinstall --no-deps opencv-python-headless==5.1.0.95` ile tek pakete donuldu; scenedetect headless ile calisiyor. Yeniden kurarken `--no-deps` kullan.
- **Acik:** Dissolve / fade gecisleri `ContentDetector` ile kacabilir (yalniz sert kesim olculdu). Esik arayuzden ayarlanamiyor. Yukleme siniri 250 MB (mevcut harici take siniri).

## 38. Kare Akicilastirma: RIFE Vendor Altinda, Cikti Master Kodlamasinda (29.11.2026)
- **Sorun:** `finish.py interp` RIFE'yi yalniz PATH'te ariyor ve model klasorunu (`-m`) vermiyordu; rife varsayilan modeli calisma dizinine gore aradigi icin kurulsa bile calismazdi. Cikti 8-bit H.264, Rec.709 etiketsizdi (master standardi degil). `doctor` Real-ESRGAN'i yalniz PATH'te aradigi icin `vendor/videoturko/upscaler/` altindaki CALISAN kurulumu "yok" gosteriyordu.
- **Kalici Kural (`finish._rife_bul`, `finish.rife_hedef_kare`, `doctor.yukseltme_araclari`):** RIFE `config.rife` -> PATH -> `vendor/videoturko/tools/rife/rife-ncnn-vulkan` sirasiyla aranir; model klasoru (`rife-v4.6`) ikilinin yaninda degilse kurulu SAYILMAZ (sessizce bozuk calismasin, ffmpeg'e dussun). v4 modeli hedef kare sayisini (`-n`) serbest alir: 16->24, 24->48, 24->60. `--codec hevc10|prores` ile cikti 10-bit HEVC `hvc1`, Rec.709 sinirli aralik (PNG zinciri icin `scale=...:out_range=tv:out_color_matrix=bt709`). `doctor` iki araci `finish.py`'nin baktigi yerde arar.
- **Kurulum:** `nihui/rife-ncnn-vulkan` 20221029 macOS zip (436.5 MB, MIT, sha256 `4a63a1f3...4400b595`), `vendor/videoturko/tools/rife/` (466 MB, git disi). Homebrew'da yok. M5 Max'te evrensel ikili calisti.
- **[olculdu, amat `sc03_sh01` taslak take, 768x320, 124 kare, 24 -> 48 fps]** RIFE 4.7 sn (248 kare, tam 2x), ffmpeg `minterpolate` 3.1 sn (245 kare: sondan 3 kare eksik). Yavas hareketli bu planda (firtinada gemi) tek ara karede goz ile fark GORULMEDI; RIFE'nin kalite ustunlugu hizli hareketli planda olculmedi.
- **GUI:** Master ve Teslim > "Akicilastirma (ara kare)" paneli (`POST /api/projects/{slug}/master/interp`, `actions/InterpTools.tsx`); kaynagin yanina `_<fps>fps` ekiyle yeni dosya yazar, kaynak degismez; kendi ciktisini yeniden islemeyi reddeder.
- **Acik:** RIFE 8-bit PNG uzerinden calisir (10-bit kaynakta ara adim 8-bit). Agir cekim (sureyi uzatma) secenegi yok. 4K kaynakta sure ve bellek olculmedi.

## 39. sahne3d: Yuksek Yapi Kadraji, Animasyon Baslangici ve Draco (29.11.2026, `meridian-tower-bim`)
- **Sorun:** sahne3d kule gibi yuksek bir mekan modelini ve plandan plana suren bir kurulum animasyonunu tasiyamiyordu: `GLTFLoader` Draco'suz kuruluydu (Draco'lu .glb sessizce atlaniyordu), her plan animasyonu 0. saniyeden baslatiyordu, mekan 9 birime kucultulup kamera en cok 2,6 birime bakiyordu.
- **Kalici Kural (`_kod_sahne3d.py` + `.html`, `gui/backend/editors.py::sahne3d_dogrula`, GUI plan formu, MCP `plan_ayarla`):**
  - `sahne3d.kadraj: yuksek_yapi` mekani 18 birim boya olcekler, kamerayi modelin boyunun oranlariyla gezdirir (orbit, crane, push_in, dolly, low_angle), golge alanini buyutur, sisi azaltir ve insan olcegindeki sokak lambalarini eklemez. Varsayilan `standart` eski davranistir.
  - `sahne3d.anim_baslangic_s` klibi plan basinda o saniyeden surdurur ve klip bitince son karede tutar (dongu yok). Verilmezse eski davranis (0'dan, dongulu). Ardisik planlarda her plana onceki planlarin toplam suresi yazilir.
  - Draco: .glb `KHR_draco_mesh_compression` kullaniyorsa cozucu (`node_modules/three/examples/jsm/libs/draco/gltf/`) sayfaya base64 gomulur; sayfa `file://` ile acildigi icin cozucu diskten ya da agdan cekilemez.
  - Kurulum animasyonunda ilk karede parcalar olcek 0'dir: `anim_baslangic_s` verilmisse olcek ve kadraj klibin SON karesinden olculur (`bitmisPoz`).
- **[olculdu, Blender 5.3 glTF disa aktarimi]** `export_animation_mode='SCENE'` varsayilan olarak NESNE BASINA ayri klip yazar ve sablon yalniz birini oynatir: tek klip icin `export_anim_scene_split_object=False`. Dugumlerin dinlenme donusumu ilk kareden yazilir (olcek 0), disa aktarirken bulunulan kareden degil. Kanallar kare kare orneklenir (10 sn = 241 anahtar/kanal). 21 animasyonlu kutu + Draco = 155 KB; 960x540'ta kare basina ~0,3-0,7 sn.
- **Yuksek yapi gorunumu (ayni gun, ikinci tur):** Ilk denemede `altin_saat` neredeyse siyah, `gun_isigi` soluk, `gece_sis` karanlikti; kule kadrajda ince ve uzakti. `yuksek_yapi` kipinde artik: ortama gore gokyuzu kubbesi (`GOK_AYAR`: zenit/ufuk gradyani, gunes yonu ve rengi, poz, sis), ayni kubbeden yansima ortami, ufka kadar mat zemin (3000 birim), modelin boyuna gore golge kutusu; toz parcaciklari ve ikinci vinyet yok. `gece_sis` bu kipte mavi saattir: saydam (cam) malzemeler sicak isima alir, isimali malzemeler guclenir ve bunlar klibin %85-95'i arasinda yanar (`isikOrani`; bloom yok).
  - **Kamera yukselen yapiyi izler:** kadraj o karede var olan parcalarin en ust kotuna gore kurulur (`guncelTepe`: olcegi sifir olmayan mesh'lerin kutusu), en az yapinin %30'u. Yalniz o karenin durumundan hesaplanir; kareler hangi sirayla cizilirse cizilsin ayni sonucu verir.
  - **[olculdu] Uzak cekimde ince cephe ayrintisi rengi belirler:** kat basina 96 parlak aluminyum kanat, kule kadrajda ~90 piksel genislikteyken cami tamamen ortup kuleyi beyaza bogdu; cam isimasi 6 kat artirilsa bile gorunmedi. Cozum modelde: koyu, yansitici cam (taban rengi 0.09/0.16/0.25, metal 0.9, alfa 0.86), koyu eloksal kanat ve spandrel, kanat derinligi 0,26 m.
  - Sablon betiginin sozdizimi testte `node --check` ile denetlenir (bir fazla `}` sayfayi tumden dusurdu, pytest'in metin testleri yakalamadi).
  - **Plan ici isik gecisi:** `sahne3d.ortam_son` verilirse gok, gunes, sis, poz, zemin ve yansima ortami plan boyunca `ortam`dan `ortam_son`a karisir (`gokKaris` / `gokUygula`, yansima her karede yeniden uretilir). Ardisik planlarda bir planin `ortam_son`u sonraki planin `ortam`i olursa kesmede isik sicramaz. Yalniz `yuksek_yapi` kadrajinda etkilidir.
  - **Yuzey dokusu:** dokusuz opak malzemelere dunya konumuna bagli, dusuk frekansli ton oynamasi eklenir (`yuzeyDokusuEkle`, UV gerekmez); frekans bilerek dusuk, yuksek frekans uzak cekimde kare kare titrer.
  - **[olculdu] Gece isigi rengi:** cam isimasi yuksek siddette (1,15) ton eslemede soluk sariya dondu; daha doygun renk (1.0/0.40/0.09) ve dusuk siddet (0,8) amber kaldi.
- **Acik:** Malzemeler gercek doku tasimiyor (yalniz ton oynamasi). Model `box.min.y` ile zemine oturur: zemin alti parcalar (kazik) modeli sablon zemininin ustune kaldirir.

## 40. Kinetik Yazi Bindirmesi: Plan `yazi` Alani ve `kod --yazi` (29.11.2026, `meridian-tower-bim`)
- **Sorun:** Kod ile uretilen bir filmde (BIM anlatimi) her planin ustune kinetik tipografi istendi. Bindirme katmanini kurgu zaten tasiyordu (`03_previz/kod/overlays/<plan>/` doluysa pilot kurguya `--katman-bindir` ekler), ama bindirmeyi ureten yol yalniz komut satirindaydi; `baslik` sablonu yaziyi ortaya (modelin ustune) koyuyor ve ustune "SAHNE 01 · SC01_SH01" etiketi basiyordu.
- **Kalici Kural:**
  - Plan `yazi: {baslik, alt, konum: sol|sag}` tasir (GUI ucu `PATCH .../shots/<id>/meta`, MCP `plan_ayarla(yazi=...)`; bos sozluk kaldirir; uzun tire reddedilir). `yazi` bir `kod_sablon` DEGILDIR: plan `sahne3d` kalir, yazi ayri saydam katmandir.
  - `sinema.py kod <film> --yazi` yalniz yazili planlar icin saydam PNG sekansi uretir (kenar ucte bir, etiketsiz; baslik harf harf oturur, amber cizgi uzar, alt satir daktilo gibi yazilir, plan sonunda solar). Pilot Durak 2'de `kod_cekim`den sonra `kod_yazi` adimini kendisi calistirir.
  - Yazi tipleri (Space Grotesk, IBM Plex Mono; SIL OFL 1.1) `templates/fonts/` altindadir ve sayfaya base64 gomulur; sayfa `document.fonts.load` bitmeden kare cizmez (yoksa ilk kareler sistem yazi tipiyle cikar).
  - `sahne3d` + `kadraj: yuksek_yapi` planinda yazi varsa model yazinin KARSI tarafina kayar (`camera.setViewOffset`, genisligin %13'u): goruntu merkezi kayar, perspektif bozulmaz.
- **[olculdu]** `baslik` 96 px'ten baslar, en uzun sozcuk kenar genisligine (%27) sigana kadar kuculur: "5D Maliyet · 6D Sürdürülebilirlik" iki satira ~56 px ile sigdi.
- **MCP hatasi (duzeltildi):** `kod_render_baslat` plani `shot_id` adiyla gonderiyordu; sunucu `plan` bekledigi icin alani yok sayip TUM kod planlarini render ediyordu.
- **Acik:** GUI plan formunda `yazi` alani yok (yalniz uc ve MCP). Yazi yalniz kod ile uretilen planlarda pilotca uretilir.

## 41. Yalniz Kod ile Uretilen Film: Referans Adimi ve Gosterim Bolgesi (29.11.2026, `meridian-tower-bim`)
- **Sorun:** Hic AI (H3) plani olmayan filmde pilot Durak 1 yine de mekanin referans onizlemesini uretmeye calisti ve "mekan tarifi yok" hatasiyla durdu. Ayrica brief ucu `GLOBAL` gibi H3 lisansinin yasakladigi bolgeleri filmde H3 olsun olmasin reddediyordu; kod ile uretilen film dunya geneline isaretlenemiyordu.
- **Kalici Kural:**
  - `oto.durum_hesapla`: gercek planlarin hicbiri `engine=h3` degilse "Referans Onizlemeleri" adimi tamam sayilir (ozet: "AI plani yok"). Keyframe adimi zaten ayni kuralla geciyordu. Tek bir AI plani varsa eski davranis surer.
  - `gui/backend/editors.save_brief`: yasakli bolge yalniz `film_uses_h3` dogruysa reddedilir. H3 lisansi yalniz H3 ciktisini baglar.
  - Guvence ters yonde de var: yasakli bolgeli filmde bir plan `engine=h3` yapilamaz (`update_shot_meta` 400); `_ortak.h3_bolge_sorunu` cekim kapisi ve lisans raporu degismedi.
- **Not:** Pilot planlari varsayilan `h3` motoruyla cikarir; kod filmi icin planlar Durak 1'in plan taslagindan SONRA `plan_ayarla` ile `kod`a cevrilir. Bu yuzden ilk calistirmada pilot referans adiminda hata verir; planlar cevrilip pilot yeniden baslatilinca gecer.

## 42. Blender Kutu Blockout -> FLUX Ilk/Son Kare Boyama -> H3 FLF2V vs Ref2VA (30.11.2026, `blockout-test`)
- **Deney (640x384, 56 kare, seed 42, ayni kalyon sahnesi, M5 Max 48 GB) [olculdu]:**
  - **Blender kutu blockout (`sinema.py blender cekim`, EEVEE):** 5 sn.
  - **A (yalniz metin, H3 T2V):** 64 sn. Gercekci ama karanlik; kamera acisini model kendi secti.
  - **B (Blender ilk + son kare -> `sinema.py gorsel duzelt --bolge 0,0,W,H --sert` FLUX boyama -> H3 `--init-img` + `--end-img`):** **128 sn (~2 dk)** — **KESIN KAZANAN (kalici çalışma bicimi).** Sifir kutu dokusu; sinematik siyah kalyon, dolunay, amber fenerler, dalgalar, bastan sona tutarli kamera donusu ve yakinlasma. (`gurultu=2.03` yogun halat/dalga dokusunda yanlis `RED` alarmi verdi, goruntu gozle temiz.)
  - **C (H3 Ref2VA `--ref-video` + `-r`, `cekim_kuyrugu.py` `ref_video`/`ref_image`):** **1207 sn (~20 dk, B'den 9,4x yavas).** 56 kare 3B VAE encode (`conv3d direct: off`) ~16 dk surdu; ustelik H3 `--ref-video` ControlNet/Depth degil **gorunum/nesne kopyalama** referansi oldugu icin Blender'daki duz kahverengi kutuyu "korunmasi gereken obje" sanip firtinada yuzen karton kutu gemi uretti.
- **Kalici Kural:**
  - Kaba/low-poly 3B blockout sahneden fotogercekci AI video uretirken **H3 `--ref-video` KULLANILMAZ**. Standart yol **Yontem B**'dir: Blender'dan ilk + son kare al -> FLUX ile fotogercekci boya (`gorsel duzelt --bolge 0,0,W,H --sert`, dikkat: `--bolge` piksel koordinati alir, `0..1` oran degil) -> H3 `--init-img` + `--end-img` (FLF2V) ile cek.
  - `cekim_kuyrugu.py` `ref_video` / `ref_image` alanlari yalnizca **zaten fotogercekci** referans kliplerden nesne/kimlik tasimak icin kullanilir.
  - Tam video hareket/derinlik takibi (kutu dokusunu kopyalamadan) icin Blender'dan renkli kutu degil **Depth (derinlik) videosu** + `--control-video` destekli motor (**Wan 2.2 VACE** veya bulut motion-control) gerekir.

### 43. Blender Blockout Boyamada `--ref` Sahne Kopyasi Korumasi (30.11.2026)
- **Gözlem (`amat-v2`, `sc01_sh03`):** Karakter referansi olarak baska bir planin 21:9 tam sahne keyframe'i (`03_previz/keyframes/sc01_sh02__b3d_ilk__s42.png`) kilitlendiginde, FLUX/Qwen-Image-Edit koyu gri Blender blockout'u birakip 2. gorseldeki hazir sahneyi arka planiyla birlikte birebir kopyaladi.
- **Kalici kural (`blender_kopru.py` -> `_sureklilik_refleri`):**
  - Blender 3B blockout boyamaya yalniz **`01_bible/referans/`** altindaki **karakter ve nesne** kartlari `--ref` olarak verilir.
  - Baska planlarin **`03_previz/keyframes/`** tam sahneleri ve 2B **`locations`** plakalari Blender kamerasiyla catismamasi icin otomatik dislanir; bir kareden karakter begenildiginde yalniz figur kirpilarak `01_bible/referans/karakter/` altina kaydedilir.
  - Prompt'ta *"1. gorsel (Blender) kamera acisini ve mekan yerlesimini belirler; ek referanslardan yalniz karakter yuzu/kostumu ve obje tasarimini al, arka plani kopyalama"* kurali zorunlu tutulur.

### 44. Gercek Dunya Fizigi ve Sabit Mimari Kilidi (`GERCEK_DUNYA_FIZIK_KILIDI`, 30.11.2026)
- **Gozlem (`amat-v2`, `sc01_sh01`):** FLF2V iki kareyi birlestirirken arka plandaki sabit tas kuleler yukari dogru yukseliyormus/buyuyormus gibi morph olusturdu.
- **Kalici cozum:**
  - `cekim_kuyrugu.py` (`prompt_kur`): Tum projelerin her cekim prompt'una otomatik `GERCEK_DUNYA_FIZIK_KILIDI` eklenir (tas kuleler, kiyi binalari, duvarlar, arazi, ay ve ufuk cizgisi tamamen katı ve sabit kalir; yalniz gercek dinamik ogeler yercekimi altinda hareket eder).
  - `blender_kopru.py` (`kareler`): Son kare boyanirken kule boyu, siluet olcegi ve ufuk cizgisinin ilk kareyle ayni sabit mimari olcekte tutulmasi zorunlu kilinir.

### 45. Blender Blockout'ta Taninabilir Insan Silueti ve `end_prompt` Zorunlulugu (30.11.2026)
- **Gozlem (`amat-v2`, `sc01_sh02`):** Blender'da insan karakteri kafasiz/kolsuz duz silindir olarak birakildiginda ve son kare de `start_state` ile boyandiginda, FLUX silindiri insan olarak okuyamadi; iki farkli Blender karesine ragmen ayni seed + metinle ilk ve son karede karakteri neredeyse ayni yere boyadi.
- **Kalici kural:**
  - Blender blockout sahnelerindeki tum insan karakterleri en azindan **bas kuresi + omuz/pelerin konisi + iki kol + adim atan iki bacak** siluetiyle kurulur (duz silindir yasak).
  - `blender_kopru.py` (`_boyama_talimati(..., son=True)`): Ilk kare `start_state`, son kare `end_prompt` ile boyanir ki FLUX kapanis anindaki yeni konum ve yakinlasmayi dogrudan gorsun.

### 46. Brief & Senaryo Asamasinda Yonetmen / DP / Kurgu / Kamera Kisiligi Kilidi ve Blender Uyumu (30.11.2026)
- **Gozlem (`amat-v2`):** `brief.md`, `02-film-dna.md` ve `05-look-bible.md` bos birakilip dogrudan storyboard/Blender uretimine gecildiginde 15 planin 7'sine ayni tekduze `slow push-in` yazildi; Blender sahneleri (`sh03`, `sh04`, `sh05`) `shotlist.json`'daki kamera niyetiyle celisti veya hareketsiz kaldi.
- **Kalici kural (her yeni film ve fragmanda ZORUNLU):**
  - **Brief + Senaryo ile birlikte kilitlenir:** Plan listesine (`shotlist.json`), keyframe'e veya Blender sahnesine gecmeden once `references/kutuphane/INDEX.md` (sifir kirpma tam sinema kutuphanesi: `11-yonetmen-stilleri`, `06-senaryo-storyboard-mizansen`, `09-aydinlatma-isik-tasarimi`, `02-goruntu-yonetimi-ve-kamera`, `07-ai-video-uretimi-prompt-sistemi`, `08-kurgu-ve-post-produksiyon`, `04-film-ses-tasarimi`), `references/capp/directors-styles.md`, `references/kurgucu-stilleri.md` ve `references/kamera-hareketleri.json` analiz edilerek projeye en uygun **1 ana yonetmen gorsel dili + 1 DP/isik dili + kurgu stili (`--stil`) + temel kamera kisiligi** secilir ve `00_brief/brief.md`, `01_bible/02-film-dna.md` ile `01_bible/05-look-bible.md` dosyalarina yazilir.
  - **Promptlara isim degil nitelik:** Secilen yonetmen ve DP adlari yalnizca brief/DNA analiz etiketidir; `continuity.json` ve `shotlist.json` uretim promptlarina yalnizca gozlenebilir gorsel/isik nitelikleri yazilir.
  - **Kamera haritasi ve H3 uyumu:** Her planin kamera hareketi tekduze tekrardan (`slow push-in` yigini) kacinilarak secilen yonetmen diline ve `kamera-hareketleri.json` `h3_uyum: "guclu"` listesine (`dolly-in/out`, `push-in`, `pull-out`, `arc-left/right`, `orbit`, `crane-up/down`) gore motivasyonla atanir; `static-shot` yalniz gerilim/tepkide bilincli kullanilir.
  - **Blender uretimi bu kilide gore kurulur:** Blender `.blend` sahnesi kurulacaksa kamera hareketi (`crane`, `dolly`, `arc`, `static`), lens odagi, tek kaynak isik yonu ve ozne blokaji tahminle degil, **kilitlenmis Look Bible + `shotlist.json` kamera haritasina birebir uyumlu** sekilde uretilir.


### 47. MiniMax H3 FL2VA Prompt Kalıbı, 4B vs 32B Kodlayıcı ve Uzun Kuyruk Bellek Dersleri (02.12.2026, kaynak: `kizilsakaldev/h3-6gb-laptop`)
- **FL2VA Zaman Damgalı Hizalama ve Saniye Blokları:**
  - İlk + son kare video promptu şu hizalama satırıyla açılır: `How the reference pictures align with the target video — Picture 1 (from Shot 1) aligns with the 0.00-second mark of the target video; Picture 2 (from Shot 1) aligns with the <S>.00-second mark of the target video.`
  - Eylem saniye bloklarıyla (`[0–2 s]`, `[2–5 s]`, `[5–6 s]`) tarif edilir; hareket klip bitmeden ~1 sn önce tamamlanıp son kareye (`Picture 2`) oturur.
  - Arka plana küçük bir ortam hareketi (perde kıpırtısı, buhar, ışık titremesi) yazılır; yoksa karakterin arkası sabit fotoğraf gibi donar.
  - Maksimum tek klip uzunluğu **10 sn** (12 sn'de OOM riski); uzun sahneler bir klibin son karesi sonrakinin ilk karesi olacak şekilde zincirlenir.
- **Sessiz Sahne, Anatomi ve Fizik Kuralları:**
  - Konuşmayan karakterde prompt `Silent film. One single continuous shot, locked-off camera, no cuts, no zoom.` ile başlar ve `His/Her mouth stays closed.` eklenir (H3'ün rastgele dudak oynatmasını ve son karede istenmeyen açık gülüşü engeller).
  - İki karede gövde yönü tutarlı tutulur, aynı anda tek uzuv hareket ettirilir; gerekirse `exactly two arms, two hands` eklenir.
  - Değişen her nesnenin son hâli somut yazılır (*"kum saati boş"* yerine *"üst hazne boş, kumun hepsi altta"*); ilk karede olmayan nesne son karede aniden belirmez.
  - Karakter referansı için **4 açı** (önden, 3/4 çapraz, yan profil, tam boy) kullanılır; son kare üretiminde ilk kare referans geri verilip yalnızca tek bir unsur değiştirilir.
- **4B vs 32B Metin Kodlayıcı Kuralı:**
  - **Diyalogsuz görsel & video:** Varsayılan **4B** kodlayıcı karakter referansına daha sadık kalır (32B görselde karakteri çocuksulaştırabilir).
  - **Türkçe konuşmalı klip:** `<d>[Turkish] ...</d>` diyalog etiketi **yalnız 32B kodlayıcıda** çalışır; 4B bu etiketi reddeder ve tırnak içi Türkçeyi bozuk telaffuz eder.
- **Uzun Kuyruk Bellek Temizliği ve PI-H3 Notu:**
  - Art arda 3+ H3 çekiminde RAM/VRAM parçalanması süreyi katlayabilir (ölçülen: 12 dk → 56 dk). Toplu gece kuyruklarında klipler arasında bellek boşaltma (`filmfactory_ram_bosalt` / sunucu tazeleme) uygulanır.
  - `Lakonik/pi-H3` 2-step adaptörü (37 GB yerine HTTP `Range` ile yalnız 54 AdaLN tensörü, ~18.6 MB) CUDA'da 3 aşamayı 2 aşamaya indirir (%27 hızlanma); MLX-Serve desteği geldiğinde aynı minimal çekim deseni izlenebilir.

### 48. Endüstriyel Prop & 3B `.glb` Hattı: 2B Karttan Kaynak, Zıt Fon, `rembg` Kesim ve Çözünürlük Ölçümü (02.12.2026)
- **Sorun:** `gorsel glb` yalnızca `__foto__` kartlarında 2B referansı kullanıyor, diğer onaylı nesne kartlarında metinden sıfırdan `__3d_kaynak.png` üretip tasarımı kaydırıyordu. Sabit `light grey` fon açık renkli/cam prop'larda arka plan kesimini bozuyor, köşe RGB eşiği alt gölge tablası bırakıyordu; varsayılan `256` çözünürlükte ince torna/dudak detayları yumuşuyor ve mevcut `.glb` yedeksiz eziliyordu.
- **Kalıcı kurallar (Faz 1, `gorsel.py`, `_glb_kamera.py`, `references/endustriyel-prop-tasarimi.md`):**
  - Onaylı 2B karttan (`--gorsel` veya `continuity.json -> ref`) `edit` motoruyla `__3d_kaynak.png` türetilir; 2B kart yoksa açık uyarıyla `t2i` yedeğe düşülür.
  - `_glb_zit_fon` hem parlaklık ölçümüne hem açık/saydam anahtar sözcüklere (`white`, `porcelain`, `ivory`, `glass`, `crystal`, `silver`, `chrome`, `pearl`, `cream`, `ceramic`) bakarak orta-koyu mat gri veya açık mat gri fon seçer.
  - Kesim önce çevrimdışı `rembg` (`bria-rmbg` / `u2net`), yoksa CIE-Lab kenar medyanı + taşma dolgusu + alt gölge bandı budama ile yapılır; `maske_saglik_kontrol` sonucu `CUTOUT_RAPOR:` olarak basılır ve `<ad>.cutout.png` GUI'de önizlenir.
  - Var olan `.glb` üzerine yazılmadan önce `<ad>.glb.bak` olarak yedeklenir; uzun prop'ların 3 açı önizlemesinde kırpılmaması için kamera mesafesi `2.75` yapılır.
  - Varsayılan `--cozunurluk` değeri **`384`** (`config.json -> glb.cozunurluk`): `256`'ya göre yalnız `+0,97 sn` (+%1,5) farkla belirgin daha keskin geometri verir, `512`'nin 27 MB GLB / 38 MB HTML şişmesini önler.
- **Çözünürlük ölçümü (`kum_saati`, tam `sinema.py gorsel glb` süresi, Apple M5 Max 40 GPU / 48 GB) `[ölçüldü, 02.12.2026]`:**

| Çözünürlük | Toplam süre | Köşe (verts) | Yüz (faces) | GLB boyutu | `.glb.bak` | Görsel yargı |
|---|---:|---:|---:|---:|---|---|
| `256` | 63,70 sn | 192.395 | 384.808 | 6,61 MB | — (ilk) | İyi: 2 torna sütun ve dar boğaz ayrık, bilezik ve üst dudakta hafif yumuşama |
| **`384` (varsayılan)** | **64,67 sn (+0,97 sn)** | **443.661** | **887.344** | **15,23 MB** | **GEÇTİ** (6,61 MB korundu) | **En iyi:** belirgin daha keskin sütun bilezikleri, üst cam dudak oluğu ve temiz boğaz |
| `512` | 72,73 sn (+9,03 sn) | 793.491 | 1.587.020 | 27,24 MB | **GEÇTİ** (15,23 MB korundu) | Azalan verim: önizlemede `384`'e çok yakın, 4,1× dosya (`glb_kamera.html` 38,1 MB), tabanda hafif dalga |

- **3 prop kabul testi (`Filmler/prop-faz1-test`, `--cozunurluk 256`, tümünde `rembg` ve `saglikli=true`, zemin tablası 0) `[ölçüldü, 02.12.2026]`:**
  - `kum_saati` (`63,70 sn`, `192.395 / 384.808 / 6,61 MB`, `fg=0.2657`, `edge=0`, `shadow=false`): **GEÇTİ** — 2B karta 1:1 uyum, dik duruş, dar boğaz ve sütunlar ayrık, dönem uyumlu.
  - `deniz_topu` (`65,32 sn`, `141.374 / 282.972 / 4,86 MB`, `fg=0.3714`, `edge=0`, `shadow=false`): **GEÇTİ** — 2B karta 1:1 uyum, 4 teker üzerinde dik, teker parmaklıkları ve namlu halkaları ayrık.
  - `beyaz_surahi` (`66,61 sn`, `142.724 / 285.448 / 4,90 MB`, `fg=0.242`, `edge=0`, `shadow=false`): **GEÇTİ** — 2B karttaki çift kulp kusurunu tek temiz emzik + kavisli kulpa düzeltti, kulp içi boşaltılmış; ilk koşuda açık gri fon seçtiği görülünce `_glb_zit_fon` anahtar sözcük önceliği ve uzun prop kamera mesafesi (`2.75`) düzeltildi.
- **Açık kalanlar (Faz 2):** parametrik Blender `prop-kur` (dönel simetrik, kutu, ince parçalı prop'lar), YAML model tarifi (`§4`) otomatik `3b_yolu` yönlendirmesi ve Hunyuan3D çıktısı için PBR doku pişirme.

## 30. Onay Kademeleri (03.12.2026)

- 2026-12-03: Her onayı engel yapmak iş akışını dağıttı. Kademe: sert yalnız güvenlik/yasal/teslim; gerisi uyarı. Kademe tablosu `_kapi_kademe.py`.

### 49. Renk İki Katman: Temiz Kaynak, Ayrı Renk, Varsayılan İç Renkli Master (04.12.2026)
- **Sorun:** `07_renk/grade.json` yalnız `color.py grade` önizlemesinde okunuyordu; yazan kod, master'a bağlantı ve teslim seçimi yoktu. Belgeler "renk yalnız DaVinci'de" diyordu, `AGENTS.md` §3 ise "varsayılan iç renkli master" diyordu. `extra` ham ffmpeg metniydi (filtre enjeksiyonu açığı) ve LUT yolu denetlenmiyordu.
- **Kalıcı kurallar (`_renk.py`, `color.py`, `kurgu_cikar.py --renk`, `oto.py` Durak 3, `gui/backend/routes/renk.py`):**
  - Tek renk dosyası `07_renk/grade.json`; doğrulama tek yerde (`_renk.dogrula`). `extra` yalnız `eq=`/`colorbalance=` sayısal ve sınırlı; LUT yalnız `07_renk/luts/` altında `.cube`. Kayıtsız plan uyarıdır, çökme değildir; bozuk dosya anlaşılır hata verir (GUI 422).
  - Güç LUT'a gömülür (`.onbellek/<ad>_s<NNN>.cube`): geçişli kurguda her klip tek `lut3d` ile kendi LUT'unu alır, `split/blend` etiket çakışması olmaz.
  - Temiz master (`_LOOK0`) her zaman önce üretilir ve korunur; iç renkli master ikinci kurgu geçişidir (`_RENK`). `--renk` ile `_LOOK0` adlı çıktı reddedilir.
  - Başlangıç LUT'u Look DNA'dan deterministik türetilir (AI yok); dolu default yalnız `--yeniden` ile ezilir.
  - `color.py match` önerisi sınır dışı değerleri kırpar ve `kirpilan` listesinde bildirir (sentetik testte doygunluk 3,43 çıktı).

### 50. Blender Paketi: Upstream scene_mood AgX/look/ENV_Grade Yazar, LOOK=0 Dağıtıcıda Kilitlenir (04.12.2026)
- **Sorun:** EL4CTEO/blender-skills `scene_mood.py` `--keep-view` verilmezse `view_transform="AgX"` ve mood'a göre `look` ("AgX - Punchy" vb.) yazar, `--use-exposure` ile `view_settings.exposure` değiştirir, `grade` açıkken `ENV_Grade` kompozitör ağacı kurar (`use_compositing=True`). Upstream `--save` ise kaynak `.blend`'i yerinde ezebilir.
- **Kalıcı kurallar (`_blender_paket_kurallar.py`, `_blender_paket.py`, `_blender_paket_ic.py`):**
  - Vendor betikleri birebir kalır; davranış farkı yalnız dağıtıcıda: scene_mood her zaman `keep_view=True, grade=False, use_exposure=False, mood="none"`; bu anahtarlar CLI/GUI'den verilemez.
  - Dağıtıcı her işten önce Standard / None / exposure 0 / gamma 1 yapar, her adımdan sonra `look0_ihlalleri()` ile denetler; ihlalde kayıt yok, `{"ok": false, "error": "LOOK=0 ihlali: ..."}`.
  - Kayıt yalnız yeni yola `save_as_mainfile(copy=True)`; çıktı girdiye eşitse hata. Upstream `_bpyx.cli` ve `save` hiç geçmez.
  - Renk niyeti `07_renk/grade.json` `scenes` önerisidir, yalnız boş otomatik katmanda yazılır (§49 renk iki katman kuralı).

### 51. Karakter Sayfası: Ayrı Paneller, `on`'dan Edit Zinciri, Keyframe'e Tek Panel (04.12.2026) [denenmedi: gerçek FLUX]
- **Sorun:** Tek istemli pano (2026-11-26 ölçümü) dördüncü yakın plan panosunda bölme çizgisi ve tutarsız yüz verdi; profil görünümü 3/4 ile aynı çıktı. 10 paneli tek istemde istemek daha kötü olur. Birleşik pano keyframe'e bütün verilince aynı kişi ikileniyordu (§20).
- **Kalıcı kurallar (`_karakter_sayfa.py`, `_karakter_sayfa_komut.py`, `_referans.py`, `gui/backend/routes/cast_sheet.py`):**
  - `gorsel sayfa`: `on` (önden tam boy) metinden, sabit tohum S ve negatif listeyle; kalan 9 panel `on.png`'den edit (tohum S+i). İstemler pozitif fiziksel kamera dili kullanır (`exact side profile ... only one eye visible`, `seen from behind ... face not visible`); fon ve ışık tek sabitte (`ORTAK`). Hayvan/yaratıkta eller ve ayakkabı panelleri pençe olur, yaratıkta uzuv kilidi her panelde.
  - 3B yolu: Faz B turntable kareleri yalnız poz/siluet/açı referansıdır (görüntü 1), sayfaya ham konmaz; yüz ve kostüm `on.png`'den (görüntü 2). Turntable yolları elle yazılmaz, `_blender_paket.plan_kur(..., sadece_plan=True)` çıktısından okunur; eksik ya da 3B modelden eskiyse otomatik yol FLUX'a düşer, neden `sayfa.json`'a yazılır.
  - Depolama: `01_bible/referans/karakter/<ad>__sayfa__s<S>/` (10 panel + `sayfa.json`), birleşik PNG klasörün yanında (aday akışı aynen çalışır). Panel hatası `.yarim` klasör bırakır, PNG yazılmaz. Yerleşim yazısızdır (2048x1488, kenar 32, ara 16, gri fon); etiketler yalnız arayüzde.
  - Fotokopi yasağı: `gorsel sayfa-panel` hiçbir zaman t2i yapmaz; panelin kendisinden (ya da `--temel on`) edit veya `--bolge` ile `duzelt`. Düzeltme yeni sürümdür (`_r<n>`), kilitli sayfanın baytı değişmez.
  - Aşağı akış: kilitli sayfa keyframe'e bütün gitmez; normal planda `on.png`, insan CU/ECU/MCU'da `yuz_on.png` kopyası (`<sayfa>__tek.png` / `__yuz.png`) gider. `gorsel glb` ve `blender_kopru` aynı kancadan geçer; `__kart__` davranışı değişmedi.
  - Kilit yalnız yönetmenin Kilitle düğmesiyle; `gorsel onayla` ve editörün taslak seçimi sayfayı doğrular (kimlik eşleşmeli, 10 panel klasör içinde). Ajan sayfa kilitlemez.
  - Kapsam dışı (sonraki işler): pilot (`oto.py`) sayfa üretimi, MCP aracı, mekân ve nesne sayfası, fotoğraftan sayfa, H3'e çoklu panel referansı, panellerin göz modeliyle otomatik denetimi.

### 52. VLM Kişi Sayacı: Tek Tamsayı Şeması Boş Sahnede 1 Uydurur; Yapılandırılmış Tespit ve Belirsiz Durumu (04.12.2026) [denenmedi: gerçek VLM]
- **Sorun:** `p3-kuyruk-testi`'nde yalnız tekne ve iskele olan iki planın karesi (`beklenen 0`) "1 kişi" sayıldı; iki seed de aynı sonucu verdi, pilot göz denetiminde durdu. Kare gözle incelendi: insan yok, sütunlu yapı ve tekne kabini figür sanılmış olabilir. Şema `{"kisi": integer}` idi; istem "count every person, including duplicates" diye olumlu sayıma itiyordu, "hiç yoksa 0" demiyor ve heykel/yansıma/sütun gibi benzerleri dışlamıyordu. `temperature: 0` hatayı seed'ler arasında aynen tekrarlar, ikinci seed boşa gider.
- **Kalıcı kurallar (`_referans.kisi_tespit`, `gorsel denetle`, `oto.kisi_durumu`, `oto._kapili_kare`):**
  - Şema yapılandırılmış liste: `kisiler[{konum, boyut: buyuk|orta|kucuk|cok_kucuk, net}]`. İstem gerçek insanları ister, heykel, resim, manken, yansıma, gölge, sütun/direk/yapı ve belirsiz uzak lekeyi dışlar, insan yoksa boş liste ister.
  - `kesin` = net ve `cok_kucuk` olmayanlar; `belirsiz` = geri kalanı. `kisi_say` geriye uyumlu olarak `kesin` döner.
  - Durum: `kesin == beklenen` ve `belirsiz == 0` geçer; `kesin <= beklenen <= kesin + belirsiz` belirsizdir (kontrol gerekli kalır, ek seed denenmez); diğer her durum uyuşmuyor (en fazla iki seed). Görü modeli yanıtsızsa `vlm_yok`.
  - Sert kapı gevşemez: belirsiz kare de `keyframe_kontrol: gerekli` alır. Sonuç plana `keyframe_kisi` olarak yazılır; kare değişince `_kapi.KARE_DENETIM_IZLERI` (kontrol, denetim, kisi) birlikte silinir (oto, pilot kararı, GUI kare seçimi).
  - Göz kapısı pilotta hata değil, `keyframes` karar kartıdır: nedenler plan bazında `karar_verisi.planlar`'da, kapı metni uyarılar listesine yazılmaz. Kabul yalnız yönetmen düğmesiyle (`karar_ver`, `kabul: true`, yalnız seçili kare); pilot kabul yazmaz.
- **Açık (prompt kayması, uygulanmadı):** "ahşap iskele" sütunlu taş köşk çizildi; `ahsap_iskele` gerçeklik kritik nesne olmadığı için `nesne_denetle` çalışmadı. Yapı kartı olan hikâye proplarında da denetim açılabilir (plan başına bir VLM çağrısı daha; karar yönetmenin). `gorsel kare` isteminde niyet metni ("docking structure presence") prop adını eziyor; prop adı istem başında tutulmalı.

### 53. Zengin H3 Promptu: Kuru Kurucu Yerine Yerel Dil Modeli, CAPP Sırası ve Belirlenimci Öz-Denetim (04.12.2026) [denenmedi: gerçek model çağrısı]
- **Sorun:** `prompt_kur` plan alanlarını tek satıra yapıştırıyordu; Türkçe eylem metni çevrilmeden H3'e gidiyor, ışık, ortam ve bitiş durumu boş kalıyordu. Yönetmenin Gemini ile elle yazdığı bölümlü prompt (AMAT, gölgedeki gözcü) çok daha iyi sonuç veriyordu ve bu bilgi zaten `references/capp/` içindeydi.
- **Kalıcı kurallar (`_prompt_zengin`, `_prompt_denetim`, `sinema.py prompt`):**
  - İstem kuralları kopya şablon değildir; `capp-ai-production.md` §2/3/4/7/8 ve `capp-templates.md` §10 çalışma anında okunur. Sıra: Continuity lock, kadraj, Subject & Action, Environment, Camera Motion & Dynamics (bitiş durumu, süre ve en-boy burada), Lighting & Atmosphere, Image Quality, Avoid.
  - Model yalnız JSON döner, metni kod birleştirir. "Continuity lock:" satırı ve süre cümlesi belirlenimcidir; model kimlik uyduramaz, plan insansızken insan tarifi uyarı alır.
  - Öz-denetim: boş bölüm, birden fazla eylem, çelişen kamera (static + push-in, 3+ hareket), bitiş durumu yok, anahtar kelime çorbası. Düşerse hata ve §7 düzeltme satırı modele bir kez geri verilir; yine düşerse kayıt yazılmaz, çekime eski kurucu gider ve pilot uyarı yazar.
  - LOOK=0: Image Quality her zaman temiz kaynak cümlesi taşır. Avoid dışındaki grain, LUT ve renk tonu cümlecikleri (tint, palette, desaturated, muted tones, color cast) silinir ve uyarılır; ışık rengi tarifi ("warm amber lamplight") serbesttir. 7000 karakter sınırı, uzun tire yok.
  - Kütüphane 09 §4 zengin yolda da geçerlidir (düzeltme, 04.12.2026): Avoid dışındaki bölümlerde Kelvin değeri gözlenebilir karşılığına çevrilir (2000K → mum ve yağ lambası kehribarı), oran, ekipman/marka ve yönetmen/DP adları `_isik_cevirici` ile temizlenir; filmin `yasakli_terimler` listesi de uygulanır. İstem Kelvin istemez, gözlenebilir ışık tarifi ister. İlk taslaktaki "Kelvin serbest" kararı yanlıştı.
  - Kayıt `prompt_zengin` alanındadır (girdi imzası sha256); `prompt_override`'a hiç yazılmaz. Girdi değişince kayıt bayat olur ve kullanılmaz (`durum`/`doctor` uyarır). Elle kayıt (`kaynak: elle`) pilot tarafından ezilmez.
  - Pilot keyframe ve H3 öncesinde yalnız bayat/eksik planları tazeler; bu bir onay değildir, hata pilotu durdurmaz.
- **Açık:** pilotun `gorsel kare` keyframe istemi henüz zengin metni kullanmıyor (yalnız `mlx_medya.still_prompt` kullanıyor). Gerçek modelle kalite ve süre (plan başına ~1 dk tahmini) ölçülmedi.

### 54. Pilot Karakter Referansı Artık 10 Panelli Sayfa (05.12.2026) [denenmedi: gerçek FLUX/MLX]
- Pilot karakter kimlikleri için `gorsel karakter --aday 1` yerine `gorsel sayfa --ad X` kullanır (`config.json -> karakter_sayfasi_pilot`, varsayılan `true`; `false` eski yol). Tür kapısı sayfanın önden panelinde çalışır, tutmazsa `--seed` verilmeden bir kez yenilenir (`gorsel sayfa` kullanılmamış tohumu kendisi seçer; tek görüntülü yolda +17 tohum sürer), birleşik sayfa `--kaynak otomatik` ile ön-kilitlenir. Sayfa üretilemezse uyarı yazılır ve tek görüntülü yola düşülür. Keyframe tarafı `tek_gorunum`/`yuz_kirp` ile sayfadan önden paneli ve yüzü zaten alır. Mekan, nesne, ışık ve saat yolu değişmedi.

### 55. Miks Planı Ducking/Ana Çıkış, Dinleme Profili, Dudak Senkronu Take'i, Künye ve Teslim Paketi (05.12.2026) [denenmedi: gerçek MuseTalk ve Stable Audio]
- **Miks (`mix.py`):** `mix.json.ducking` (`acik`, `duck_db`, `attack_ms`, `release_ms`, `esik`) render'da MX'i DX'e göre sidechain ile bastırır; filtre `duck_filtre` ile `miks duck` aynı kaynaktır. `bus_durum.master` (seviye/sessiz) render sonunda uygulanır, kanal solo/sessiz mantığına karışmaz. Sıra: ducking, amix, alt bas mono, ana çıkış. −14 LUFS ölçümü `miks master` ile bunun üstünde yapılır. `stems/MX.wav` bastırma öncesidir.
- **Dinleme profili yalnız önizlemedir:** `miks onizle` çıktısı `06_ses/onizleme/<profil>.wav`; master ve mix-vN'ye profil filtresi asla uygulanmaz. Son miks sürümü sayısal sırayla seçilir (v10 > v9; sözlük sırası yanılır).
- **Seviye şeridi:** `miks seviye` ebur128 M/S serisini seyrek kovalara indirir; −70 LUFS altı `null`.
- **Dudak senkronu kaynağı ezmez:** `ses dudak --film --shot` çıktıyı `<take>_dudakN.mp4` yeni take olarak yazar, take-log'a `kapi=UYARI` (göz kontrolü) ile ekler, MuseTalk 1.5 (MIT) `rights.json other_models`'a girer. `-o` kaynakla aynıysa durur.
- **Künye tek kaynak `08_teslim/kunye.json` (`_kunye`):** kunye.txt (afiş bloğu) ondan üretilir, elle yazılmaz. AI etiketi satırı sunucu sabitidir, değiştirilemez; jeneriğin son satırıdır (`bitir credits --film`). Türkçe büyük harf `tr_buyuk` ile (i→İ).
- **Teslim paketi (`teslim paket`):** dosyalar kopyalanır, manifest sha256/boyut/kaynak taşır; master ve lisans raporu zorunlu (kod 3), H3 bölge/kabul ve lisans raporundaki her `KRITIK:` satırı paketi durdurur (kod 4). Paket `08_teslim/paket-<tarih>/` altındadır; master tarayıcıları yalnız kendi klasörlerini alt klasörsüz taradığı için paketteki kopyalar ikinci master sayılmaz.

### 56. Teslim Master Seçimi Renk Tercihine Göre, Bozuk Künye 409, SFX Modeli Haklara (05.12.2026)
- **Teslim master (`_teslim_master`):** "en yeni dosya" küçük bir taslağı seçebiliyordu. Kural: `07_renk/grade.json` `teslim` (ic ya da yok: `_RENK`; davinci: `_LOOK0` + en yeni `08_teslim/davinci/<damga>/` ya da `07_renk` LUT/CDL dosyaları pakette `renk/`), sonra addaki çözünürlük (2160p > 1080p, 4k = 2160), sonra boyut. Açık seçim `teslim paket --master <08_teslim/masters/...>` (kod 5).
- **Manifest uyarıları paketi durdurmaz:** ducking açıkken `stemler` seçiliyse MX stem uyarısı; LICENSE_REPORT.md rights.json'dan eskiyse "bayat olabilir, yeniden üret". KRITIK eşleşmesi `_sosyal_merkez.KRITIK_SATIRI` ile (satır başı, KRİTİK yazımı da); satır içinde geçen kelime engel değildir.
- **Bozuk kunye.json `sys.exit` ile değil `_kunye.KunyeBozuk` ile bildirilir:** GUI 409 + Türkçe neden, PUT yeniden yazarak düzeltir; `_ortak.json_oku` bozuk dosyada süreci kapattığı için GUI'nin çağırdığı okumalarda kullanılmaz.
- **SFX lisansı:** `medya efekt --film` başarılı üretimde modeli `rights.json other_models`'a yazar (Stable Audio: Stability AI Community License; bilinmeyen modele lisans uydurulmaz). Dudak senkronu ve SFX işleri başlamadan dil modeli boşaltılır.

### 57. Kimlik Tekilliği, Sahnelere Karakter Bağlama, Pilotta Sekans (05.12.2026, `arka-sokak` canlı testi)
- **Kök neden (kopyalar):** `oneri-terfi` yalnız birebir kimliğe bakıyordu (`pirinc_masa_saati` kayıtlı `pirinc_masa_saat` varken yeni kayıt oldu); `Brief'ten öner` taslağı kayıtlı kimlikleri modele vermiyordu (`aksam` varken `evening`); taslak temizliği plan kimliğini (`sc01_sh01`) nesne sayıyordu; `temiz_id` 40. karakterde kesip `_` ile bitiriyordu.
- **Kural (`_kimlik_ad`):** plan/sahne kimliği (`sc\d+_sh\d+`, `s\d+`) kimlik olmaz; aynı türde ad Türkçe harf katlanıp ek/iyelik/çoğul farkı atılınca aynıysa (sözcük sayısı eşit) var olana eşlenir; saat dilimleri tek sözlükte (`aksam` = `evening`); kimlik sözcük sınırında kesilir. Fazladan sözcük (dükkân / dükkânın vitrini) ayrı varlık olabilir: eşlenmez, yalnız `baglanti` içinde `olasi_kopyalar` uyarısı olur. Var olan kopyalar otomatik birleştirilmez.
- **Karakter bağlama:** küçük model (gemma-4-e4b) geçiş 2'de `karakterler: []` döndürdü. Senaryo yazımı artık sahne metninde (başlık, özet, olay, replik sahibi) adı geçen kayıtlı karakteri kuralla bağlar; kayıtlı olan yeni öneriye düşmez. Mevcut senaryo için `hikaye karakter-bagla [--yaz]`.
- **Sekans:** sekans `perde` alanından türer; LLM akışı perde yazmıyordu. `hikaye sekans-oner [--yaz]` perdesiz senaryoya üç perde önerir (ilk çeyrek kurulum, son çeyrek doruk), perde varsa dokunmaz.
- **Pilot eşiği ve plan kimliği:** plan taslağı kimliği perdeye göre kurulur (`sc{perde:02d}_shNN`: perde 2 sahnesinin planı `sc02_sh01`). Pilot perdeyi yalnız senaryoda en az 6 sahne varsa yazar; daha kısa filmde (reklam) yazmaz, tek satır uyarı bırakır ve plan kimlikleri `sc01_*` kalır. Elle `hikaye sekans-oner` ve GUI ucu (`story/sequences/suggest`) bu eşikten etkilenmez. Pilotun deneme listesi (`--dry-run`) `sekans-oner`i yine gösterir; eşik yalnız gerçek koşuda uygulanır.
- **Tek sözcüklü karakter adı:** "Deniz kenarında", "yaşlı kadın", "umut" sıradan sözcüktür. Tek sözcüklü ad yalnız cümle içinde büyük harfle (ya da replik sahibi olarak) geçerse bağlanır; tek sözcüklü kimlik (`deniz`) düz eşleşmez. Cümle başındaki tek büyük harfli geçiş, ad sahnede ikinci kez büyük harfle ya da replik sahibi/serbest beyan karakteri olarak geçerse kanıt olur; bu ad alanlarında tek sözcüklü kimlik de eşleşir. `karakter-bagla --yaz` yalnız önizlemede listelenen karakterleri ekler ve onlara çözülen karakter önerilerini (`cozulen_oneri`) düşer; mekân/saat/nesne önerileri kalır.
- **Onay korunur:** iki düzeltme de senaryo içeriğini değiştirir, onay özeti bayatlar. Pilot bunları senaryo onayından ÖNCE yürütür; onaylı senaryoya pilot (`--kaynak otomatik`) yazmaz, yalnız uyarı bırakır. Yönetmen uygularsa senaryoyu yeniden onaylar. Başarısız düzeltme pilotu durdurmaz.

### 58. Arka Uç Açıkları: Dikey 4K Preset, Otomatik Şablonda GPU Kilidi, Sinopsis Yedeği, Kurgu Kilidi Durumu (05.12.2026)
- **9:16 master:** arka uç dikey film için `youtube_4k_9x16` öneriyordu ama `finish.py PRESETS` içinde yoktu, `export --preset` argparse hatası veriyordu. Preset eklendi (2160x3840, `youtube_4k` ile aynı H.264 + AAC 384k). Kural: `ASPECT_SPECS` içindeki her `master_preset` `PRESETS` içinde olmalı (arka uç testi bunu sınar).
- **GPU kilidi tek karar kaynağı:** şablonsuz plan, planlı varlığın `.glb`'si ve three.js varsa `kod.py`'de `sahne3d`ye düşer. GUI kilidi artık şablonu kendisi çıkarmaz; `kod.planlari_sec` + `kod.sablon_sec` kullanır (`--plan` motor filtrelemez, plansız toplu yalnız `engine: kod`).
- **Pilot `geri_sar sinopsis`:** sinopsis silinmeden önce `sinopsis.md.bak`a kopyalanır (`hikaye._sinopsis_yaz` ile aynı yedek adı).
- **Kurgu kilidi:** `picture_lock: yok|ok|bayat` yalnız GUI `GET approvals` yanıtındadır, GUI sürecinde `_kapi.picture_lock_durumu` ile hesaplanır (`_miks_kaynak` süreç içi özet önbelleği). `onay liste --json` (`durum_ozeti`) bunu hesaplamaz: kapı denetimi yapan her çağrı kurgu imzasını (take özetleri) ödemesin.

### 59. Tarif Motoru v2 (Karakter Dalgası): 13 Alanlı Kimlik Kilidi, Yapılandırma, Öz-Denetim ve Alan Bazlı Sayfa Panelleri (06.12.2026)
- **Kök neden (`amat` canlı verisi):** serbest çeviride `"Arnavut kaldırımları"` karakter tarifine `"wet Albanian cobblestones"` olarak sızdı; `"ghost-like"` benzetmesi `_karakter.karakter_turu`'nda insan karakteri `"yaratik"` saydı; `"waxed mustache"` gösterim çevirisi `"balmumu kokulu bıyık"` çıktı; 10 panelli karakter sayfasının göz/el/ayakkabı/prop detay panelleri tek yığın metin alıyordu.
- **13 alanlı Karakter Kimlik Kilidi (`_kart_profil.py`, `references/tarif-ornek-karakter.json`):** açık `tur` (`insan | hayvan | yaratik`) + 12 görsel alan (`yas`, `yapi`, `yuz`, `goz`, `sac`, `ten`, `kiyafet`, `ayakkabi`, `eller`, `tasinan`, `palet`, `ayirt`). `continuity.json` kaydı `description`, `tr`, `tur`, `alanlar`, `alanlar_tr`, `onerilen_alanlar` taşır; eski 7 alanlı veya yalnız `description`/string kayıtlar `karakter_alanlari()` ile hatasız okunur. Altın düzey örneği (`tarif-ornek-karakter.json`) içerik kopyalanmadan few-shot olarak verilir.
- **Yapılandırma ve `en2tr` (`cast_ai.py`, `routes/cast.py`):** `POST /cast/translate` (`mode="tr2en"`, `kind="karakter"`, isteğe bağlı `item_id`) yönetmenin Türkçe metnini proje bağlamıyla 13 alana ayrıştırır; mekân/eylem/hava parçaları `ayiklanan` listesine ayrılır, önerilen boş alanlar `onerilen_alanlar`'da işaretlenir. `en2tr` doğal deyimsel Türkçe kuralı taşır. Tüm çağrılar `_yorumcu.hikaye_modeli` / `hikaye_sohbet` / `hikaye_bosalt` kullanır (BYOK seçiliyken MLX-Serve'e dokunmaz).
- **Belirlenimci öz-denetim (`_tarif_denetim.py`, `_kart_oner.py`):** sıfır LLM; boş alan, kelime eşiği (insan 45-90, hayvan/yaratık 20-90), sabit sözlük + mekân kartı sızıntısı, benzetme/tür hijyeni (`-like`, `gibi`, `ghostly`, `monstrous`), tarihsel dönemle çelişen modern sözcükler + Look DNA `yasakli_terimler`, sayı korunumu ve kardeş kart örtüşmesi denetlenir. Düşerse modele bir kez İngilizce geri bildirimle tekrar sorulur; yine düşerse kayıt yazılmaz (`cast/translate` HTTP 422, `continuity/suggest` boş liste + Türkçe `neden`).
- **Benzetme-tür hatası (`_karakter.py`) ve alan bazlı paneller (`_karakter_sayfa.py`, `_karakter_sayfa_komut.py`):** sezgisel tür yedeklemesi `-like`, `gibi`, `ghostly`, `monstrous`, `beastly` benzetmelerini atar (`deli_marangoz` artık `insan`). `panel_istemi(..., alanlar=None)` verildiğinde `goz`, `eller`, `ayakkabi`, `prop` (`tasinan` > `prop_sec`), `yuz_on` ve `yuz_profil` (`yuz` + `sac` + `ten`) panelleri kendi alanına odaklanır; tam boy paneller tam `tarif` ile kalır. `editors/brief.py` formdan gelen geçerli `tur` değerini kabul eder, boş/geçersiz/eksik bayat formda diskteki `tur` değerini korur.

### 60. Karakter Sayfası Panel Kalitesi: Tarif Temizliği, Odaklı Detaylar, Yakın Kaynak Zinciri ve Arka Plan Sıfırlama (06.12.2026)
- **Panel öncesi tarif temizliği (`_tarif_denetim.tarif_temizle`, `_karakter_sayfa.tarif_ve_alan_temizle`):** `_tarif_denetim` mekan, eylem, hava ve benzetme desenleri kopyalanmadan yeniden kullanılır; `"wet"`, `"rain-soaked"`, `"muddy"`, `"drenched"`, `"soaked"`, `"albanian"`, `"cobblestones"` gibi hava/zemin sızıntıları ve `"ghost-like"`/`"ghostly"` benzetmeleri (`gaunt` karşılığıyla) panel isteminden önce temizlenir. Ayıklanan parçalar `sayfa.json` içindeki `ayiklanan` listesine yazılır; `tarif_sha` ise bayatlık kontrolü için özgün tarifle kalır.
- **Detay paneli yalnız ilgili alan (`_karakter_sayfa.panel_istemi`):** `ALT` panellerinde parantez içi tam tarif ve `"garments exactly as described"` cümlesi yer almaz (yalnız tam boy `UST` panellerinde kalır). `goz` (`goz` + `yas` + `ten`), `eller` (`eller` + `yas` + `ten` + varsa kol ucu/manşet), `ayakkabi` (`ayakkabi` + varsa alt giysi/paça), `yuz_on`/`yuz_profil` (`yuz` + `sac` + `ten` + `goz`) ve `prop` (`tasinan` yoksa göğüs üstü dış giysi dokusu yedeği) yalnız kendi alanını alır; eksik alanda temizlenmiş tarifin ilgili cümleciği veya kısa kimlik kullanılır. `ayakkabi` isteminden döneme uymayan `"laces"` kaldırıldı; insan karakterlerde `arka`, `profil` ve `yuz_profil` panellerine saç/sakal tutarlılığı eklendi (hayvan/yaratığa sızmaz).
- **Yakın kaynak zinciri ve arka plan sıfırlama (`_karakter_sayfa.py`, `_karakter_sayfa_komut.py`):** `goz` ve `yuz_profil` panelleri `on.png` yerine yakın yüz kaynağı `yuz_on.png`'den üretilir (`yuz_on` üretim sırası önce garanti edilir, her panelin `kaynak_panel` alanı `sayfa.json`'a yazılır; `sayfa-panel` de `yuz_on.png` varsa onu, eski sayfalarda yoksa `on.png`'yi alır). Tüm edit ve 3B panellerinde zemin/arka plan kesintisiz stüdyo grisine sıfırlanır (`on` t2i panelinde `plain seamless grey floor` eklenir).


### 61. Hikâye -> Storyboard Kimlik Bağlama, Nesne Yedeği Yasağı, Özel Ad Kilidi, Pilot 12-Alan Ön-Doldurma ve Uydurma Kimlik Süzgeci (06.12.2026)
- **Kök neden (`amat-v02` incelemesi):** `plan_listesi` akışında 17 planın tümü `characters: []`, `location: ""`, `time: ""`, `props: []` olarak kalıyordu. Bağsız planlara `gorsel.py`'deki `_film_kilitli_yedek(..., "objects")` yedeği filmdeki tüm nesneleri (uydurma `smartphone_or_camera` dâhil) körlemesine ekliyordu; `niyet` ve zengin istem `"Deli Marangoz"` özel adını `"Mad Hatter"` diye çeviriyordu; pilot süreklilik adımında karakterlerin 12 görsel alanı doldurulmadığı için eylem sızıntıları (`emerges from the mist`, `ascends the gangplank`, `traces a course`) ham tarifte kalıyordu.
- **4 gruplu belirlenimci plan -> kimlik bağlama (`_plan_bagla.py`, `hikaye.py`, `oto.py`, `routes/story.py`):** plan metinlerinden (`kaynak_satir`, `purpose`, `notes_tr`, `action`, `start_state`, `end_state`, taslak olmayan `niyet`) `continuity.json` kimliklerine `characters`, `location`, `time`, `props` 4 grubunda eşleme yapılır. Elle bağlanmış dolu alanlar ezilmez; model düşünce üretilen taslak niyet dump'ları taranmaz; sinematografi kamera ifadeleri (`kamera yaklaşımı`, `kameraya hücum`) ve `... yerine` ile dışlanan yerler bağlanmaz. Pilot süreklilik adımında ve referans/niyet/keyframe öncesinde otomatik çalışır; `POST /api/projects/{slug}/story/bind-characters` ve `hikaye plan-bagla` aynı çekirdeği kullanır.
- **Bağsız planda nesne yedeği yasağı (`gorsel.py`, `oto.py`):** `_film_kilitli_yedek(film, cont, "objects")` yedeği kaldırıldı; bağsız plana nesne referansı eklenmez. Hiç kimlik bağı olmayan planlarda keyframe yan `.json` dosyasındaki `uyarilar` listesine ve pilot uyarılarına `"plan kimliklere bagli degil"` yazılır. Bağlı planlarda karakter sayfası (`__sayfa__` -> `on.png` / yakın planda `yuz_on.png`), mekân plakası ve ışık referansı keyframe `girdiler` listesine doğrudan girer.
- **Özel ad çevirisi kilidi (`_yorumcu.py`, `_prompt_zengin.py`):** `continuity` kimlik adları ve yönetmen notundaki özel adlar `proper_name_lock` / `PROPER_NAME_LOCK` olarak LLM'e verilir; çıktı tarafında bilinen deyim hataları (`Mad Hatter` -> `Deli Marangoz`, `Devil Pasha` -> `Diyavol Pasa`, `Albanian cobblestones` -> `cobblestone street`) belirlenimci olarak düzeltilir ve kilitli özel adlar Türkçe kalıntı hatasına düşmez.
- **Pilot 12-alan ön-doldurma ve eylem sızıntısı temizliği (`_karakter_yapilandir.py`, `_tarif_denetim.py`, `oto.py`):** `cast_ai.structure_character` çekirdeği skill tarafında `_karakter_yapilandir.py` olarak paylaşıldı. Pilot süreklilik adımında yeni karakterlerin 12 görsel alanı (`alanlar`, `alanlar_tr`, `tur`, `description`) doldurulur ve tüm dolu alanlar `onerilen_alanlar` olarak işaretlenir; `_tarif_denetim.tarif_temizle` sonlu sahne fiillerini (`emerges from the mist`, `ascends the gangplank`, `traces a course`) ayıklar. Model 422/503 hatasında karakter atlanır, pilot durmaz ve neden uyarılara yazılır.
- **Uydurma kimlik süzgeci (`_sureklilik_kalite.py`, `_sureklilik.py`, `hikaye.py`):** tarihsel dönemlerde sinematografi kamera sözcükleri `smartphone_or_camera` kapsama uyarısını tetiklemez; dönemle çelişen modern nesneler ve hiçbir plana bağlanamayıp anlatım/brief/plan metinlerinde geçmeyen uydurma kimlikler `continuity.json`'a yazılmaz, `yeni_oneriler` listesine düşer ve uyarı üretilir.
