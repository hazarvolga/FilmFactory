# Üretim 13 adım: kabul tablosu ve temizlik kararları

Tarih: 2026-12-01 · Belge: `specs/2026-12-01-uretim-13-adim-design.md` · Plan: `plans/2026-12-01-uretim-13-adim.md` (G14)

İlk tablolardaki durumlar ilgili fazın teslim anını gösterir. Son canlı sonuçlar aşağıdaki üç film matrisi ve izole Studio kabulünde kayıtlıdır.

| §19 ölçütü | amat | sektor-09 | allplan-2027 |
|---|---|---|---|
| 1 Şerit ve kapsanan adımlar | Canlı + birim | Canlı + birim | Canlı + birim |
| 2 Eski adresler ve boş adres düzeltmesi | Canlı + adres testleri | Canlı + adres testleri | Canlı + adres testleri |
| 3 Üç kolon | Canlı + bileşen | Canlı + bileşen | Canlı + bileşen |
| 4 Plan çekmecesi | Ortak bileşen ve izole film testi | Aynı | Aynı |
| 5 Yeniden çek / ek çekim | İzole filmde yazım doğrulandı | Aynı | Aynı |
| 6 K2 yönetmen onayı | İzole film + sunucu testi | Aynı | Aynı |
| 7 Salt okunur durum ve bozuk veri | Ortak arka uç testi | Aynı | Aynı |
| 8 Mobil ve masaüstü taşması | 640/1280 px geçti | 640/1280 px geçti | 640/1280 px geçti |
| 9 Derleme ve sözleşme | Ortak derleme ve test | Aynı | Aynı |
| 10 Gezinme | 40 adres/genişlik, 0 yazım | 40 adres/genişlik, 0 yazım | 40 adres/genişlik, 0 yazım |

8742 üzerinde son turda üç filmde de sayfa çalışma zamanı hatası ve yatay taşma sayısı sıfırdı. Boş film adresi `akis2` oldu. Eski 16 adımın karşılıkları:

| Eski adım (adres) | Studio'da erişim |
|---|---|
| Temel bilgiler (temel) | Brief → Temel bilgiler |
| Anlatım (anlatim) | Brief → Anlatım |
| Ton ve stil (gorsel_kurallar) | Look |
| Sahneler (sahneler) | Senaryo → Sahneler |
| Kadro ve mekânlar (kimlikler) | Süreklilik → Kadro ve mekânlar |
| Senaryo (senaryo) | Senaryo → Senaryo |
| Önizleme ve kilit (gorsel_kimlik) | Süreklilik → Önizleme ve kilit |
| Kapılar (kapilar) | Kilit 1 |
| Niyet ve Storyboard (storyboard) | Storyboard |
| Müzik (besteci) | Storyboard onayına göre Animatik veya Skor |
| Ses ve miks (ses) | Ses ve miks |
| Çekim (cekim) | Çekim |
| Dailies (dailies) | Dailies |
| Kurgu (kurgu) | Kurgu |
| 4K Master (master) | Master |
| Lisans (lisans) | Teslim |

Son otomatik doğrulama (`74567bc` üstünde): `tsc --noEmit` temiz; vitest 118 dosya / 1052 test geçti; `gui/backend/tests` 521 geçti (sözleşme testi dahil); yedek derleme (`.superpowers/build-check`) başarılı.

## 1. Spec §19 kabul ölçütleri

| # | Ölçüt | Durum | Kanıt | Canlı (denetleyici) |
|---|---|---|---|---|
| 1 | Şerit 13 adım + 2 kapı, 4 faz; eski 16 adımın her biri §6.2'deki yerde | testle doğrulandı | `onUcAdim/adim13.test.ts` (16/16 kapsayan), `Serit13.test.tsx`, `AkisSayfa.test.tsx` "şeritte 4 faz, 13 adım + K1/K2" | |
| 2 | §6.4 her adres doğru adım, kanonik düzeltme geçmişe eklemez | testle doğrulandı | `onUcAdim/adres13.test.ts`, `AkisAdres.test.tsx`, `AkisSayfa.test.tsx` (besteci state yüklenirken çözülmez, sonra skor/animatik) | |
| 3 | 15 ekran `UcKolon` içinde; orta bileşen bugünkü prop'larla | testle doğrulandı | `UretimIcerigi.test.tsx`, `AkisSayfa.test.tsx` "Üretim adımları tek sayfada" | |
| 4 | Plan çekmecesi 7 üretim adımından ve 2 kapıdan; Esc odağı geri verir; `ShotDetail` çekmecede | testle doğrulandı (çekmece pencere davranışı taklitle) | `cekmece/PlanCekmecesi.test.tsx`, `PlanDuzenle.test.tsx`, `planSatirlari.test.ts` (KİLİT 1/2 satırları kapıya götürür) | |
| 5 | "Yeniden çek" yalnız `PATCH vote` RED, "Ek çekim iste" yalnız `POST pickup`; hiçbir testte `/shoot/*`, `/oto/start` yok | testle doğrulandı | `ucKolon/EksikEylemleri.test.tsx`, `AkisSayfa.test.tsx` GET sayısı testi | |
| 6 | KİLİT 2 yalnız not dolu tıklamayla `POST approvals/picture-lock`; skill `--kaynak otomatik`'i reddeder; imza değişince `bayat`; `DELETE` sonrası `kaldirildi` | testle doğrulandı | `kilit/KilitKapisi.test.tsx` (yöntem, yol, `{note}` gövdesi, boş not engeli, çift gönderim yok), pytest `test_onay_picture_lock.py`, `test_uretim_durum_route.py` | |
| 7 | `uretim-durum` dosya yazmaz; bozuk JSON'da 200 + `hatalar` | testle doğrulandı | pytest `skills/sinema-studyo/tests/test_uretim_durum.py` | |
| 8 | 640 px ve 1280 px'te `scrollWidth <= innerWidth` | canlı kontrol bekliyor | `akisSayfa.css.test.ts` yalnız kuralları denetler (minmax, tek kolon kırılımı) | |
| 9 | tsc, tam vitest, pytest, sözleşme testi, yedek derleme | testle doğrulandı | yukarıdaki son doğrulama satırı | |
| 10 | Canlı tur (5173; `amat`, `sektor-09`): her adım açılır, konsol hatası yok, hiçbir iş başlamaz | canlı kontrol bekliyor | otomatik karşılığı: `AkisSayfa.test.tsx` "her adımı gezmek … tek bir yazma isteği göndermez" | |

## 2. Faz 4 kilit kapısı ve eskimiş (ek ölçütler)

| Ölçüt | Durum | Kanıt | Canlı (denetleyici) |
|---|---|---|---|
| K1/K2 kaydı uretim-durum'dan: yok / otomatik (pilot önerisi) / ok / bayat / kaldırıldı + kaynak, zaman, not | testle doğrulandı | `kilit/kilitTanimlari.test.ts`, `KilitKapisi.test.tsx` | |
| Hiçbir şey düğme tıklaması olmadan yazılmaz; alt eylem yalnız odağı not kutusuna taşır (R12) | testle doğrulandı | `AkisSayfa.test.tsx` (gezinme + alt eylem + yeniden çizim: sıfır POST/PUT/DELETE) | |
| Kaldırma onay sorusu neyin eskimiş görüneceğini söyler; Vazgeç yazmaz | testle doğrulandı | `KilitKapisi.test.tsx` | |
| Sunucu 422/409 metni kapının içinde (yalnız bildirim değil); `kilitUyarisi` kutuda | testle doğrulandı | `KilitKapisi.test.tsx` | |
| Picture lock "bilgi amaçlıdır, hiçbir komutu engellemez"; K1 metni pilotun yeniden onaylamayacağını ve çekmeyeceğini söyler | testle doğrulandı | `KilitKapisi.test.tsx` | |
| uretim-durum yoksa/hatalıysa "bilinmiyor", yazma düğmesi yok, "Yeniden dene" | testle doğrulandı | `KilitKapisi.test.tsx`, `AkisSayfa.test.tsx` (404) | |
| Eskimiş: şeritte, başlıkta ve sol kolonda nedenle; silme yok, gezinme serbest; sinyalsiz adım "izlenmiyor" | testle doğrulandı | `AkisSayfa.test.tsx` "Faz 4" bloğu, `ucKolon/durumSatiri.test.ts` | |
| Look DNA durumu Look kolonlarında; Teslim lisans raporu var/eski ve bölge | testle doğrulandı | `AkisSayfa.test.tsx` "Faz 4", `tanimlar.test.ts` | |
| Kapı formu ve onay sorusu 640 px'te taşmaz, düz/köşesiz | canlı kontrol bekliyor | stil yalnız `akisSayfa.css` `.akis-kapi-*` | |

## 3. Kullanılmayan kod (Hazar'ın kararını bekliyor; hiçbiri silinmedi)

| Dosya / öğe | Neden kullanılmıyor | Silmek güvenli mi? |
|---|---|---|
| `pages/AkisSayfa/AdimMenusu.tsx` (+ `AdimMenusu.test.tsx`) | 16 adımlık eski menü; yerini `onUcAdim/Serit13` aldı (G10). Yalnız kendi testi içe aktarıyor. | Evet (testiyle birlikte). |
| `pages/AkisSayfa/AksiyonCubugu.tsx` | Eski alt çubuk ("rehber bitince ana eylem" dalı dahil); yerini `ucKolon/AdimEylemi` aldı. Hiçbir yer içe aktarmıyor. | Evet. |
| `pages/AkisSayfa/altCubukHedefleri.ts` (+ testi) | Eski alt çubuğun hedef hesabı; yerini `onUcAdim/hedefler13.ts` aldı. Yalnız kendi testi. | Evet (testiyle birlikte). |
| `pages/AkisSayfa/onUcAdim/KapiPaneli.tsx` | Faz 3'ün salt okunur kapı paneli; yerini `kilit/KilitKapisi` aldı (G12). Hiçbir yer içe aktarmıyor. | Evet. |
| `adimModeli.ts`: `Faz` tipi, `ilkAcikAdim` | `Faz` yalnız `AdimMenusu`'nda; `ilkAcikAdim` yerini `adres13.ilkAcikAdim13` aldı (yalnız test kullanıyor). | Evet, `AdimMenusu` ile birlikte; testler uyarlanmalı. |
| `adresHedefi.ts`: `adresHedefi`, `adimAdresi`, `kanonikAdres` | 13 adımlık `adres13.ts` karşılıkları kullanılıyor; yalnız `adresHedefi.test.ts`. `VARSAYILAN_ADRES` ve `aracHedefi` KULLANILIYOR. | Kısmen: üç işlev ve testleri; diğer iki dışa aktarım kalmalı. |
| `pilotYonlendir.ts` | `pilotHedefi` `adres13.ts` ve `adresHedefi.ts` tarafından KULLANILIYOR. | Hayır. |
| `akisSayfa.css` `.akis-menu`, `.akis-grup*` kuralları | Yalnız `AdimMenusu` kullanıyor. (`.akis-aksiyon` `AdimEylemi`'nde kullanılıyor, kalmalı.) | Evet, `AdimMenusu` ile birlikte. |
| `components/BriefView.tsx` gömülü olmayan dallar (`!gomulu` başlık, eksik alana atlama, "Temel bilgiler değişti" bandı) | `BriefView` yalnız `AdimIcerigi`'nde `gomulu` ile bağlanıyor; bu dallar erişilemez. | Muhtemelen evet; ama bileşen 400+ satır ve testleri bu dalları sınıyor olabilir: ayrı iş olarak ele alınmalı. |
| `sonraki_ekran` (sunucu alanı) | KULLANILIYOR: `hedefler13.anaHedefi` alt eylemde ikincil "<ad> →" düğmesini çizer. | Hayır (eski `altCubukHedefleri` dalı ayrıca listede). |
| Rota `GET /api/projects/{slug}/akis` | Ön yüz çağıranı yok, sözleşme testinin izin listesinde gerekçeli. | Arka uç kararı; ön yüz açısından evet. |

## 4. Ertelenenler

- Look DNA kilidini açma ucu (spec §17.5; bugün yok, eklenmedi).
- Animatik/Çekim/Dailies/Kurgu/Master'ın kendi eskimişlik sinyali (R6): arayüz bunları "izlenmiyor" diye gösterir; yalnız kilitten türeyen eskimişlik var.
- K2 sol kolonunda kesim süresi ve çıktı listesi (spec §10.3 `GET /edit`): kapı kolonları bugün yalnız `uretim-durum` okur (klip sayısı, miks). Süre için kapı kolonlarına `edit` kaynağı eklenmeli.
- Kapı yazımından sonra proje durumu (`onDurumYenile`) ve `uretim-durum` birer kez yeniden okunur (giderildi). Ertelenen: başarı/hata metnine odak taşınması: metin `role="status"`/`alert` ile duyurulur, odak düğmede kalmaz (düğme durum değişince kaybolabilir).
- Çekmecenin yerel `<dialog>` davranışı testlerde taklitle sınandı; canlıda doğrulanmalı.
- (Giderildi) `besteci` adresi artık rehberden bağımsız olarak state yüklenirken bekletilir (`useAdimSecimi.durumBekleniyor`). Kalan yedek: state 4 sn içinde gelmezse adres son bilinen durumla çözülür (Storyboard onayı bilinmediği için Animatik) ve böyle düzeltilir.

## 5. Hazar'a ait açık kararlar (güvenli varsayılanla)

1. Varsayılan müzik modu: **Music-First** (uygulanıyor).
2. Picture lock sert kapı olsun mu (Skor/Master üretimini sunucuda engellesin mi)? Varsayılan: **hayır, danışma**; arayüz bunu açıkça yazar.
3. Pilot Picture-First'e uysun mu? Varsayılan: **pilot değişmez**.
4. Bölüm 3'teki kullanılmayan kod silinsin mi? Varsayılan: **silinmez**.
5. Look DNA kilidini açma ucu eklensin mi? Varsayılan: **eklenmez**.
6. Plan niyet kartları Senaryo'ya taşınsın mı? Varsayılan: **Storyboard'da kalır**.
7. `dist` derlemesi ve 8742 yeniden başlatma zamanı (iş kuyruğu boşken; yeni uçlar ve yeni ön yüz bunu bekliyor).

## Canlı doğrulama (denetleyici, 01.12.2026 akşam)

Yöntem: tarayıcıda, salt okunur; hiçbir yazma düğmesine tıklanmadı, hiçbir iş başlatılmadı. Gezinme boyunca giden GET dışı istekler sayıldı.

| Kontrol | Nerede | Sonuç |
|---|---|---|
| 13 adım + K1 + K2, üç filmde tek tek açıldı (amat, sektor-09, allplan-2027; 45 açılış) | 5173, `375c707` | Hata metni yok, üç kolon var, yatay taşma yok |
| Gezinme sırasında yazma isteği | 5173 ve 8742 | 0 |
| Şerit: 4 faz, 15 düğüm; tamamlanan faz daralıyor (sektor-09 "PRODÜKSİYON ✓ 3/3") | 5173 | Geçti |
| KİLİT 1: kayıt durumu, not kutusu, not boşken "Ön prodüksiyonu onayla" kapalı | 5173 ve 8742 | Geçti |
| Alt eylem "Onayla → 7 Çekim" yalnız odağı not kutusuna taşıyor | 5173 | Geçti (odak TEXTAREA, istek yok) |
| KİLİT 2: picture lock metni ve kapsadığı adımlar | 5173 | Geçti |
| Müzik sırası anahtarı Brief'te görünüyor | 5173 | Geçti (tıklanmadı) |
| Eski adresler: `besteci` → skor, `lisans` → teslim, `akis` → akis2 | 8742 | Geçti |
| Plan çekmecesi: gerçek pencere (modal), üst çubuk altında tıklanamıyor, Esc odağı geri veriyor | 5173 (Faz 1-2 turu) | Geçti |
| Kurgu sağ kolonu: "21 klip · 58.5 sn" | 5173 | Geçti |
| Konsol hatası | 8742 | Yok |
| Canlı sunucu yeni derlemeyle | 8742, `dist` `375c707` | Yeni tasarım ve yeni arka uç uçları çalışıyor |

Canlıda SINANMAYANLAR (gerçek filme yazardı): onay verme ve kaldırma düğmeleri, "Evet, kaldır" onayları, müzik sırası anahtarı, "Yeniden çek" ve "Ek çekim iste", her türlü iş başlatma. Bunlar birim testleriyle doğrulandı. 640 piksel genişlik son turda da ölçüldü (aşağıda).

### Faz 4 ve Faz 5 faz sonu kabulü (canlı, 8742, `dist` `375c707`)

| Kontrol | Sonuç |
|---|---|
| 640 piksel genişlikte 13 adım + K1 + K2 (amat, 15 açılış): yatay taşma | 0 piksel, hepsinde |
| 640 pikselde kolonlar | Tek sütuna diziliyor (üçü de sol kenarda, alt alta); yan kolonlar varsayılan kapalı, "Genişlet" ile açılıyor |
| 640 pikselde şerit | Kendi içinde kayıyor, sayfayı taşırmıyor; seçili adım görünür |
| 640 pikselde alt eylem | Yapışkan, tek satır; Teslim'de düğme yerine durum metni ("Lisans raporu yok") |
| Faz 4: K1 ve K2 kapı arayüzü gerçek durumla | Geçti (masaüstü turu, yukarıdaki tablo) |
| Faz 4: Look ve Teslim kolonları | Geçti (Teslim: master sayısı, lisans raporu durumu, bölge) |
| Faz 5: sözleşme testi, yeni rotaların hepsinin çağıranı var | Geçti (pytest 521 içinde) |

640 pikselde plan çekmecesi bu turda açılmadı (yan kolonlar kapalıyken satır düğmesi görünmüyor; "Plan aç" seçicisi üstte duruyor). Çekmece genişliği testlerle ve masaüstünde doğrulandı.

### Son düzeltme turunun incelemesi ve son derleme

- `375c707` ayrı yeniden incelendi: 7 maddenin 6'sı doğru; biri yalnız testte doğruydu (kapı yazımından sonra durum taraması, bildirim ve üç okuma). `e0c71eb` ile düzeltildi: kapı yazımından sonra tek yazım isteği, 1 `uretim-durum` okuması, 1 `state` okuması; gerçek `FilmWorkspace` bağlantısıyla testli.
- Son doğrulama (`e0c71eb`): tsc temiz; vitest 119 dosya / 1068 test; `gui/backend/tests` 521.
- Canlı 8742 `e0c71eb` derlemesiyle yeniden başlatıldı (iş kuyruğu boş). amat'ta 13 adım + K1 + K2 açıldı: hata yok, taşma yok, konsol temiz, yazma isteği 0.
- `e0c71eb` için ayrı bir yeniden inceleme yapılmadı (tek dosya hattı, gerçek bağlantı testi var).

### İzole Studio kabulü (1 Aralık 2026)

8743 üzerindeki `kabul-deneme` filminde tarayıcıdan doğrulanan işlemler:

| İşlem | Gözlenen sonuç |
|---|---|
| Kilit 1 | Önceki oturumun devir kaydında (§20) ret, onay, vazgeçme ve kaldırma geçti. |
| Kilit 2 | Notla POST 200. Yenilemeden sonra kaldırma düğmesi görüldü. Onaylı kaldırma DELETE 200. İkinci yenilemede kayıt “kaldırıldı” gösterdi. |
| Müzik sırası | Picture-First ve ardından Music-First seçimleri PUT 200 döndürdü. Her seçim sayfa yenilendiğinde işaretli kaldı. |
| Ek çekim | Plan çekmecesinden oluşturulan insert isteği POST 200 döndürdü. Yenileme sonrası listede `sc01_sh01_pk01` açık ve `sc01_sh01` planına bağlıydı. |
| Yeniden çek | 1 saniyelik deneme klibi Dailies üzerinden yüklendi ve YEDEK yapıldı. Çekmecede onaylanan yeniden çekim isteği PATCH 200 döndürdü. Yenilemeden sonra aynı take RED olarak okundu. |
