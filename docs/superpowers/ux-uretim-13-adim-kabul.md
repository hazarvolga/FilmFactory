# Üretim 13 adım: kabul tablosu ve temizlik kararları

Tarih: 2026-12-01 · Belge: `specs/2026-12-01-uretim-13-adim-design.md` · Plan: `plans/2026-12-01-uretim-13-adim.md` (G14)

Durum sütunu: **testle doğrulandı** (otomatik testle kanıtlı) ya da **canlı kontrol bekliyor** (yalnız tarayıcıda görülebilir). "Canlı" sütununu denetleyici doldurur; bu belge canlı doğrulama iddia etmez. Canlı kontrol için 8742 arka ucunun yeniden başlatılması gerekir (yeni uçlar `uretim-durum`, `muzik-modu`, `approvals/picture-lock`, `DELETE approvals/storyboard` eski süreçte yok).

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
