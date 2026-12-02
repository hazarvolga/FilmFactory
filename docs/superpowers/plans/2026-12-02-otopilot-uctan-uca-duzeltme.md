# Otopilot uçtan uca düzeltme planı (Kalyon 10 sn denemesi)

**Kaynak:** 02.12.2026 GUI denemesi, `Filmler/kalyon-firtina-10sn`. Bulgular `HANDOFF.md` sonunda K1–K44.
**Hedef:** Kullanıcı yalnız yönetmen kapılarında söz vererek (niyet, ton-stil, K1, K2, lisans) pilotla fikirden teslime ulaşır. Pilot duramazsa ekranda tek ve doğru bir "şimdi ne yapmalısın" düğmesi görür.
**Kabul testi:** Aynı deneme (AMAT GLB + "fırtınada kalyon, önce geniş sonra pruva, 10 sn, Blender taslak") yeni bir projede yalnız onay sözleriyle sona varır: tek gemi, görünür kare, kesintisiz kurgu, -14 LUFS, HEVC 10-bit master, lisans raporu.

## Denemenin özeti

| Aşama | Sonuç | Kullanıcının takıldığı yer |
|---|---|---|
| Durak 1 | Tamamlandı, 4 elle müdahaleyle | Look pilotta yok; kayıtsız öğe döngüsü (senaryo yeniden yazdırılarak aşıldı) |
| Durak 2 | Tamamlandı, 1 niyet değişikliğiyle | Blender çekimleri siyah ama "GEÇTİ"; kesilemez an kapısı kurguyu durdurdu |
| Durak 3 | "Tamam" dedi; yalnız 1080p master (HEVC Main10 hvc1), 4K yok, -13.3 LUFS, görüntü siyah | 13 dk ilerleme görünmedi; blok kapılara rağmen master ve lisans raporu üretildi |

**Ana sonuç:** Pilot üç durağı da "tamam" bitirebildi, ama teslim ettiği film siyah ekranlı, 4K'sız ve onaysız. Pilotun asıl sorunu durması değil, **yanlış çıktıyla durmadan ilerlemesi**. Kullanıcı ekranda "tamam" görür, sorunu ancak master'ı izleyince fark eder.

## Akış haritası analizi (Studio akis2, 02.12.2026)

Hazar'ın hedefi: brief'ten teslime kadar sistemin önerdiği her adımın doğru sonuç verdiğini pilotla kanıtlamak; böylece elle ilerleyen kullanıcı da doğru öneri alır. Bunun için pilot ve elle akış **aynı adım tanımını ve aynı doğrulayıcıyı** kullanmalı. Bugün kullanmıyor.

### Bugünkü yapı: aynı film için üç ayrı sözlük

| Katman | Kaynak | Birim |
|---|---|---|
| Akış şeridi | `onUcAdim/adim13.ts` | 4 faz, 12 adım + K1/K2 kilit |
| Hazırlık adımları | `/akis-sayfa` | 8 alt adım (temel, anlatim, gorsel_kurallar, sahneler, kimlikler, senaryo, gorsel_kimlik, kapilar) |
| Otopilot | `oto.py` | 3 durak, 19 adım (Durak 1'de 13) |
| Kapılar | `_uretim_kapilari.py` | 4 kapı (script/look/production/editorial) |

Ekranda aynı anda "12 adım", "Durak 1: 13 adım" ve "Kapılar" görünüyor; hiçbiri diğerine birebir denk değil.

### Pilot adımı → ekran eşlemesi ve boşluklar

| Pilot adımı (durak) | Ekrandaki adım | Sorun |
|---|---|---|
| brief, sinopsis, sahneler, senaryo (1) | 1 Başlangıç + 2 Senaryo & Look | "Brief" adı hem 1. adımda hem 2. adımın sekmesinde |
| (yok) | 2 Senaryo & Look → Look sekmeleri | **Look pilotta yok** (K5); "Ton ve stil" onayı senaryo onayına yapışık |
| sureklilik, baglanti, kaynaklar, referanslar (1) | 3 Süreklilik | **Sıra hatası:** senaryo 2. adımda onaylanıyor, süreklilik 3. adımda; senaryo geçiş 2 süreklilikten sonra gelmeli. Kayıtsız öğe döngüsü (K25/K27) ve "geçiş 2 tamamlanmadı" buradan |
| plan_taslagi, niyet, keyframes, storyboard_tahta (1) | 4 Storyboard | Motor seçimi burada ama pilot sormuyor (K31) |
| ses_taslagi (1) | 5 **Animatik** → besteci ekranı | Animatik adımı gerçek animatiği değil besteciyi açıyor; `03_previz/animatic` boş. Aynı besteci ekranı 9 Skor'da da |
| (yok) | K1 Ön prodüksiyon onayı → `kapilar` | `kapilar` hem 1. adımda "Bölge ve lisans" sekmesi hem K1; K1 hiç verilmeden `/akis` onu "yapıldı" gösteriyor |
| muzik, sfx (2) | 9 Skor, 10 Ses & miks | **Sıra çelişkisi:** pilot müziği çekimden önce yapıyor, şerit Picture lock'tan sonra gösteriyor |
| cekim (2) | 6 Çekim | Durum "2 take var" = tamam; take siyah olsa da (K32) |
| (yok) | 7 Dailies | Pilot izleme/seçimi atlıyor, seçili take hiç "izlendi" olmuyor → take_secimi blok |
| kurgu (2) | 8 Kurgu | — |
| (yok) | K2 Picture lock | Alt adımı yok, pilot hiç sormuyor |
| master (3) | 11 Master | "1080p / 4K" adı; 4K atlandığını söylemiyor (K40) |
| lisans (3) | 12 Teslim | Yönetmen onayı yok; pilot "Tum asamalar tamamlandi. Film teslime hazir." diyor (blok kapılar varken) |

### Kök sorun: "tamam" = dosya var, doğru değil

Pilotun ve şeridin durumları varlık sayıyor: "2 take" → tamam, "Rapor hazir" → tamam. Motor Blender'a geçince niyet, referans ve keyframe adımları "AI planı yok" diyerek kendiliğinden tamam oldu; Blender yolu referans ve göz denetimini tamamen atladı. Kapılar ise yalnız uyarı. Bu yüzden pilot "tamam" dediğinde sonucun doğru olduğu kanıtlanmış olmuyor.

### Önerilen omurga: tek adım sözleşmesi, kapıdan kapıya pilot

1. **Tek adım listesi (sunucuda):** Şerit, pilot ve kapılar aynı listeden türesin. Her adımın sözleşmesi: `girdi`, `çıktı`, `doğrulayıcı` (QC, ölçülebilir), `onay türü` (yok / otomatik / yönetmen), `ekran`. "Tamam" yalnız doğrulayıcı geçince.
2. **Düzeltilmiş sıra (12 adım, 4 yönetmen kararı):**
   - 1 Başlangıç (temel + bölge/lisans: H3 kabulü burada)
   - 2 Hikâye (brief anlatımı → sinopsis → senaryo geçiş 1)
   - 3 Look (Tüm Look'u Öner → tutarlılık denetimi)
   - 4 Kimlikler (süreklilik → kaynaklar → gerçek boy → referans önizlemeleri) → senaryo geçiş 2 → bağlantı
   - **Karar A: Hikâye, Look ve Kimlik onayı** (tek ekranda, yönetmen sözü)
   - 5 Storyboard (plan ölçeği anlatımdan, plan başına motor, niyet, keyframe, göz denetimi)
   - 6 Animatik (gerçek animatik + geçici ses taslağı)
   - **K1 Ön prodüksiyon onayı**
   - 7 Çekim → 8 Dailies (pilot izleme ekranını sunar, seçim yönetmenin) → 9 Kurgu
   - **K2 Picture lock**
   - 10 Skor ve ses (pilot taslağı Durak 2'de yapabilir ama onay K2'den sonra) → 11 Master (ölçüm + loudness)
   - **K3 Teslim ve lisans onayı**
3. **Pilot = "sonraki karara kadar ilerle":** Durak 1/2/3 yerine dört kapı arası dört koşu (Karar A, K1, K2, K3). Her koşu sonunda inceleme ekranı ("Beğendim, devam" / "Şuraya dön").
4. **Elle ilerleyen kullanıcı aynı doğrulayıcıyı görür:** Her adım kartında doğrulayıcının sonucu (geçti / şu nedenle kaldı) ve "Önerilen düzeltme" düğmesi. Pilotun kanıtladığı şey elle akışa da geçerli olur.
5. **Ekran tekilliği:** Animatik gerçek animatiği açar, besteci yalnız Skor'da; `kapilar` yalnız K1'de, bölge/lisans 1. adımda kendi sekmesinde; "Brief" adı yalnız bir yerde.

### Faz sıralamasına etkisi

Faz 0'daki doğrulayıcılar (siyah kare, ölçek, yinelenen nesne, master ölçümü, blok kapıda durma) bu omurganın ilk doğrulayıcılarıdır; boşa gitmez. Önerilen sıra: **Faz A (omurga sözleşmesi + sıra düzeltmesi, spec ve test iskeleti) → Faz 0 doğrulayıcıları omurgaya bağlanarak → Faz 1 → Faz 2 → Faz 3.** Faz A'nın kapsamı büyük; önce spec yazılıp Hazar'ın onayına sunulmalı.

## Faz 0: Sessizce yanlış çıktı (kritik, önce bunlar)

Pilot hata vermeden yanlış film üretiyor. Kullanıcı fark etmezse teslime kadar gider.

| # | Sorun | Kök neden | Düzeltme | Test |
|---|---|---|---|---|
| K32 | Blender take'leri siyah (ort. 16/255) ama kapı GEÇTİ, karar SEÇİLDİ | Take kalite kapısında boş/siyah kare denetimi yok | Take kapısına parlaklık + varyans denetimi: ort. < 24 veya std < 4 ise RED; Blender için kadrajda nesne var mı (maske/alfa) kontrolü | Siyah 5 sn mp4 ile RED; normal kare ile GEÇTİ |
| K33 | GLB ~2 m, deniz düzlemine gömülü, kamera 3 m | `_blender_sahne_kur.py` GLB'yi ölçeksiz, z hizasız yerleştiriyor | Nesne kartına `gercek_boy_m` (kalyon 50 m); içe aktarınca bbox'a göre ölçekle, su hattına otur; kamera mesafesini bbox'tan türet (geniş = 3x boy) | Fixture GLB 1 m → sahnede 50 m, z_min ≈ su hattı, kamera kadrajında |
| K8, K12, K20 | Senaryodaki "AMAT" adından ikinci nesne kartı `amat` + Hunyuan3D GLB; sahnede iki gemi | Senaryo geçiş 1 kayıtlı nesnenin TR tarifinde geçen özel adı yeni varlık sayıyor; `_tarif.py:303` hedef olarak öznenin kendi adını yazıyor ("spatial tension with AMAT") | Kimlik eşleştirme: aday ad mevcut kartın `tr`/`description` içinde geçiyorsa yeni kart açma, var olana bağla. `hedef == ozne` ise hedef bloğunu yazma. Hunyuan3D, kartta `glb` varken çalışmasın | "AMAT" adıyla senaryo → nesneler=[amat_kalyonu]; istemde "tension with" yok |
| K21, K14 | Plan 2'de fener ışık huzmesi | `_tarif.py:212` fener kuralı "Işığında" (başlık) + "aydınlat" ile eşleşiyor, şimşek kuralından önce geliyor | Fener kuralı yalnız `fener|lighthouse|lamba` sözcüğü varsa; şimşek kuralı öne alınsın; başlık metni eylem eşlemesine girmesin | "Şimşeğin Işığında ... aydınlatmakta" → lightning eylemi |
| K10, K28 | Mekân plakalarında gemi var | Mekân istemi sahne olayından besleniyor | Mekân plakası isteminde nesne/karakter adları çıkarılsın + negatif "empty location, no vessels, no people" | Plaka istemi nesne adı içermez |
| K13 | Anlatım "önce geniş sonra pruva" dedi; iki plan da close-up, sabit kare | Plan taslağı anlatımdaki plan sırası/ölçeğini okumuyor; çekim dili varsayılanı "locked-off" | Anlatımda "geniş/uzak/yakın/pruva" sırası varsa plan ölçeğine eşle; fırtına/deniz bağlamında sabit kare yerine "handheld sway/drift" | 2 planlı anlatım → [wide, close] |
| K42, K44 | Durak 3, blok kapılara (senaryo onayı, keyframe göz denetimi, izlenmemiş take, K2 yok) rağmen master üretti; siyah film teslime kadar gitti | `_kapi_uyarilari` yalnız uyarı ekliyor (bilinçli "ENGELLEMEZ"); master ve lisans adımları kapı durumuna bakmıyor | Master öncesi sert kapı: blok varsa pilot "teslim bekliyor: N madde" ile durur ve her maddeyi tıklanabilir listeler; `--kapi-atla` yalnız yönetmen sözüyle | Blok kapıyla Durak 3 → master yazılmaz, durum "bekliyor" |
| K40 | "1080p / 4K Master" adımı 4K üretmedi, nedenini söylemedi | Pilot katman/kalite politikası 4K'yı atlıyor (taslak?) ama raporda yok | Adım adı gerçek çıktıyı söylesin; 4K atlandıysa nedeni (katman=taslak) rapora ve ekrana yazılsın | Taslak katmanda rapor "4K atlandı: taslak" |
| K41 | Master -13.3 LUFS (kurgu -14.01) | Master yeniden kodlamadan sonra loudness ölçülmüyor | Master sonrası ölç + gerekirse normalize; `.qc.json` master için de yazılsın | Master ±0.5 LU içinde -14 |
| K43 | Lisans raporu yönetmen onayı istemeden yazıldı; 4K olmadığı halde Real-ESRGAN "4K" diye listelendi; AMAT GLB kaynağı envanterde yok | Rapor statik şablon; 3B varlıklar haklar envanterine girmiyor | Rapor gerçek kullanılan adımlardan üretilsin; `objects.*.glb` kaynakları (yüklenen/üretilen) envantere; lisans adımı yönetmen onay kutusuyla kapansın | Yüklenen GLB → envanterde "kullanıcı yüklemesi" |
| K19 | Niyet kartı alanları senaryo metninin kesik kopyası | Niyet üretimi `soz` metnini alanlara kırpıp kopyalıyor | Alanlar ayrı ayrı (ne, asıl an, başlangıç, bitiş) kısa üretilsin; kelime ortasında kesme yok; boşsa "tamam" denmesin | Kart alanları birbirinden farklı, ≤ 120 karakter |

## Faz 1: Pilotu durduran ölü uçlar

Kullanıcı burada ne yapacağını bilemiyor.

| # | Sorun | Kök neden | Düzeltme | Test |
|---|---|---|---|---|
| K25, K27, K18 | Kayıtsız öğe (aslında olay) yüzünden Bağlantı Denetimi hiç geçmiyor; "Süreklilik'ten ekleyin" önerisi işe yaramıyor | `_senaryo.yeni_oneri_topla` (`_senaryo.py:488`) continuity'ye bakmıyor; `oneri-terfi` senaryodaki öneriyi temizlemiyor; geçiş 1 olayları "mekân" önerisi yapıyor | (1) `eksik_kayit` continuity'de kayıtlı olanları düşsün; (2) terfi sonrası senaryodaki öneri temizlensin; (3) GUI'de öneri çipine "Yok say" düğmesi; (4) pilot tek kayıtsız öğe yüzünden döngüye girmesin, uyarı + devam | Kayıtlı ad → eksik_kayit boş; "yok say" → baglanti_tamam |
| K34, K36 | Kesilemez an kapısı kurguyu durduruyor | Pilot asıl anı otomatik son kareye koyuyor (kare 118/120); pencere klip sonuna kırpılmıyor; Eisenstein ritim kurgusu klibi asıl ana bakmadan kırpıyor | Otomatik an işareti klip ortasına (ya da hareket tepe noktasına) ve pencere klip içine sığacak şekilde; ritim kurgusu kırpmayı asıl an penceresine göre hizalasın | 5 sn klip, darbe tipi → kapı geçer; Eisenstein kırpması pencereyi korur |
| K17 | İş kaydında `hata=null`, oysa pilot hatayla durdu | `runner.py:83` yalnız satır başı "HATA:" yakalıyor; pilot "adım: HATA: ..." yazıyor | `"HATA:" in line` ile yakala, öneki ayıkla; ya da pilot `son_hata`'yı bitiş olayına koysun | "storyboard_tahta: HATA: x" → hata="x" |
| K4, K24, K26 | Pilot çubuğunda iki ayrı düğme ("Otomatik ilerle" tek adım, "AI ile Üret" tam durak); "▾" menü açmıyor; Durak 1 bitince Durak 2 düğmesi yerine "Önce karar" | Düğme anlamları belirsiz | Tek birincil düğme: "Durak N'yi çalıştır"; ikincil "Tek adım"; "▾" gerçekten menü açsın; bekleyen yönetmen kararı ayrı ve tıklanınca o karara götüren rozet | RTL testleri |
| K23 | Pilot sinopsis/senaryoyu otomatik onaylıyor ama kapı bunu "yönetmen onayı yok" sayıyor, kullanıcıya nereden onaylayacağı söylenmiyor | İki ayrı onay modeli | Kapı uyarısı tıklanabilir olsun ve onay ekranına götürsün; Durak 3 öncesi tek "otomatik onayları gözden geçir" ekranı | Uyarı tıklaması doğru sekmeye gider |

## Faz 2: Onay ve kapı tutarlılığı

| # | Sorun | Düzeltme |
|---|---|---|
| K16 | Pilotu yeniden başlatmak referansları "yönetmen" onayı saydı | Referans onayı yalnız Süreklilik'te açık "Referansları onayla" + söz ile; pilotu yeniden başlatmak `kaynak=otomatik` yazsın |
| K30 | Durak 2, K1 Ön prodüksiyon onayı olmadan başladı; keyframe göz denetimi blok iken çekim yapıldı | Durak 2 penceresi K1 ve göz denetimini önkoşul göstersin; eksikse "Onayla ve Başlat" yerine "Önce K1" |
| K22 | Durak 1 sonu kapı raporunda henüz sırası gelmemiş take/edit maddeleri "blok" | `_kapi_uyarilari(..., "durak1", haric=CEKIM_ONCESI_HENUZ_OLMAYAN)` |
| K29 | Sahne yeniden yazılınca keyframe/niyet bayat sayılmadı | Senaryo sahnesi değişince o sahnenin plan kartları ve keyframe'leri "bayat"; pilot onları yeniden üretsin |
| K5, K6 | Pilot "Tüm Look'u Öner"i içermiyor; look GET→PUT tarayıcıda, pilotla çakışırsa kayıp güncelleme | Durak 1'e `look` adımı (senaryo onayından önce, referanslardan önce); öneri sunucu tarafında tek uç noktada, dosya kilidiyle yazılsın |
| K7 | Look önerisi iç çelişkili (Eisenstein + sabit kamera; ışık yönü = "görkemli mücadele") | Look öneri sonrası tutarlılık denetimi: kurgu tarzı ↔ kamera mizacı, ışık yönü alan tipi, capture_lock ↔ Look DNA |
| K15, K31 | Planlar sorulmadan H3; motor seçimi yalnız plan kartında | Durak 2 penceresinde plan başına motor seçimi + "hepsini Blender yap" |

## Faz 3: Görünürlük ve metin kalitesi

| # | Sorun | Düzeltme |
|---|---|---|
| K39 | Durak 3 (Real-ESRGAN 720p→1080p, 10 sn için 13 dk) boyunca ~10 dk iş kaydında 0 satır | Master/upscale kare ilerlemesini (`n/toplam`) iş akışına yazsın; Durak 3 için süre tahmini penceresi |
| K35 | Durak 2 tahmini 5,4 dk, gerçek ~1 dk; senaryoda "Müzik: Yok" iken müzik cue üretildi | Tahmin katsayılarını Blender/ACE-Step ölçümüyle güncelle; sahne müzik "Yok" ise cue üretme ya da sor |
| K38 | Ritim kurgusu düşünce düz kurguya sessiz geçiş | Kurgu sonucu ekranında "kullanılan kurgu: düz (ritim kurgusu başarısız: neden)" |
| K2, K3 | "+ Nesne ekle" ayrı Kaydet istiyor; kart başlığı TR tarifi; istemsiz "AI meşgul: kadro önerisi" | Ekle anında kaydet; başlık = ad; arka plan önerisi kullanıcı eylemiyle |
| K1 | Yeni film 12 adım + K1/K2 (akis2), akış haritası 16 adımlı | Haritayı akis2'ye güncelle |
| K11 | Sinopsis klişe dili ("görkemli" x2, "-mektedir" zinciri) | Sinopsis istemine anti-slop yasak listesi + şimdiki zaman, kısa cümle |

## Uygulama sırası ve çalışma kuralları

1. **Faz 0 + Faz 1 tek dalda**, her madde için önce kırmızı test (TDD), sonra düzeltme. Ayrı worktree, main'e doğrudan commit yok.
2. **Regresyon fikstürü:** `kalyon-firtina-10sn`'in anlatımı, continuity'si ve 1 m'lik basit bir GLB ile sentetik test filmi; pilotun Durak 1–3 dry-run zinciri bu fikstürde koşar.
3. **Faz 2** ayrı dal (onay modeli değişikliği, GUI + backend).
4. **Faz 3** küçük UI/metin işleri, ayrı dal.
5. Her faz sonunda kabul testi: yeni proje, aynı istem, yalnız onay sözleri. Bulgu tablosu yeniden doldurulur.
6. Canlı 8742'ye yayın yalnız Hazar'ın onayıyla (build + yeniden başlatma).

## Karar: K33 gerçek boyut (Hazar, 02.12.2026)

**Tariften otomatik gelir, kullanıcı her zaman düzeltebilir.**

- **Tahmin:** Nesne kartının `tr`/`description` tarifinden tip ve boyut çıkarılır (önce açık sayı: "58 toplu", "40 metre"; sonra tip tablosu: kalyon 45–55 m, kadırga 40 m, sandal 4 m, araba 4.5 m, insan 1.75 m; tablo dışıysa dil modeli kısa cevap + gerekçe). Sonuç kartta `gercek_boy_m`, `boy_kaynagi` (tarif-sayi / tip-tablosu / model / kullanici) ve `boy_guven` olarak saklanır.
- **İyi sonuç ölçütü:** Tip tablosu ve açık sayıdan gelen tahmin doğrudan kullanılır. Model tahmini ya da düşük güven varsa pilot Durak 1 referans duraklamasında kartı "boyu kontrol edin" diye işaretler, durmaz. Testte en az 10 tipik nesne tarifi (kalyon, fener, araba, insan, sandal, kule, at, köprü, şişe, top) için tahmin ±%25 içinde olmalı.
- **Kullanıcı müdahalesi:** Nesne kartında görünür alan "Gerçek boy: 50 m (tariften)" + düzenle. Değiştirilince kaynak "kullanici" olur ve o nesneyi kullanan Blender sahneleri bayat işaretlenir.

## İlke: Pilot sonucu beğenilmezse geri dönüp müdahale

Pilot her durağı bitirdiğinde kullanıcı sonucu beğenmeyebilir. Bu, pilotun bir istisnası değil normal yolu olmalı:

1. **Her durak sonu bir inceleme ekranı:** Durak 1 → storyboard tahtası, Durak 2 → kaba kurgu oynatıcı, Durak 3 → master oynatıcı. Altında "Beğendim, devam" ve "Şuraya dön" düğmeleri.
2. **"Şuraya dön" menüsü** o sonucu üreten halkaları listeler (ör. kaba kurgu için: plan kartı, Blender sahnesi, nesne boyu, kamera, müzik, kurgu tarzı). Seçilen halka açılır; kullanıcı düzeltir.
3. **Bayatlık zinciri (K29 ile birlikte):** Düzeltilen halkanın altındaki her şey "bayat" işaretlenir ve pilot yalnız bayatları yeniden üretir; onaylı ve değişmemiş halkalara dokunmaz.
4. **Yeniden çalıştırma pilotla:** Düzeltmeden sonra kullanıcı yine tek düğmeyle "pilotla devam" der; elle komut ya da dosya düzenleme gerekmez.
5. **Kabul testi:** Kalyon denemesinde kaba kurgudan "nesne boyu"na dönülüp 50 m → 30 m yapılır; pilot yalnız Blender sahnesi, çekim, kurgu ve master'ı yeniden üretir, senaryo ve müzik onayları korunur.
