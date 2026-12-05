# Storyboard: eski GUI ile SPA karşılaştırması (2026-12-05, salt okunur)

Kapsam: eski GUI (AffeXFILM, `gui/frontend/src`) Storyboard ekranı ile SPA (Cinema Studio Hub, `codex-gui-spa`, main `a8dc31d`; ray ve yan panel `0ac1686` ile geldi). Kaynak dosyalara dokunulmadı. Tarayıcıda canlı ölçüm yapılmadı; tüm bulgular kaynak koddan.

Kısaltmalar: `SV` = `components/StoryboardView.tsx`, `SE` = `karar/ekranlar/StoryboardEkrani.tsx`, `SD` = `components/ShotDetail.tsx`, `VW` = `components/ShotViewer.tsx`, `st` = `styles.css`, `tm` = `tema.css` (eski GUI). SPA tarafı dosya adıyla verildi (`components/...`, `lib/...`, `app/studio.css`).

Not (eski GUI'de iki giriş var): Karar Odası rotası (`karar/ProjeCalismaAlani.tsx:88`) önce `StoryboardHub` (üç kolon: plan listesi, büyük kare + küçük ızgara, sağda ayrıntı ve tek düğmeli "Kareyi onayla", `StoryboardHub.tsx:85-120,136-189`) açar. Yönetmenin "eski storyboard" dediği tam ekran, aynı rotanın Gelişmiş sekmesinde değişmeden duran `StoryboardEkrani` + `StoryboardView` bileşenidir (`StoryboardHub.tsx:184`). Bu rapor ikincisini esas alır.

Yönetmenin paylaştığı iki ekran görüntüsü (eski Studio akış sayfası, `sc01_sh02 · 02. Ufukta Umut` seçili, 16:9, 4 plan) bu rapordaki kod okumasını doğruluyor; aşağıda "Ekran görüntüsü" diye anılır.

---

## 1. Eski ekranın yapısı (yukarıdan aşağı)

### 1.0 Sayfa çerçevesi (ekran görüntüsünden; Storyboard bileşeninin dışı)

Eski Studio akış sayfası (`pages/AkisSayfa/`) Storyboard'u şu çerçevenin içinde gösterir:

- Üstte 12 adımlı akış şeridi, K1 / K2 kilit sütunları.
- Pilot şeridi: "Pilot · Çalışıyor", sıradaki adım, Otomatik Onay sayısı, ilerleme 3/4, "Adımları göster", Durdur / İncele.
- Adım başlığı satırı: `4 Storyboard ‹ Süreklilik ve görünüm · özet › 5 Animatik için · Planlar 4 plan · 30 sn · Tahta 1 tahta  TAMAM · ADIM 4/12`.
- Altta yapışkan gezinme: "← Geri: 3 Süreklilik", "Şimdiki adıma dön", "Devam → 5 Animatik" (`pages/AkisSayfa/ucKolon/kolonTipleri.ts:47`).

SPA'da bu çerçevenin karşılığı kabuk ve pilot çubuğudur (`a8dc31d`: pilot her aşamada tek satır, ayrıntı çekmecede). Bu rapor çerçeveyi ayrıntılı karşılaştırmaz; yalnız şunu not eder: eski çerçeve Storyboard içeriğine dikey olarak yaklaşık 4 satır harcar ve "plan sayısı · toplam süre · tahta sayısı" özetini adım başlığında verir. SPA'da toplam süre ve tahta sayısı Storyboard üstünde tek satırda görünmüyor (tablo satır 39).

### 1.1 Üst özet (`SE`)

| Öğe | Yer | Ne yapar | Uç |
|---|---|---|---|
| Başlık satırı | `SE:128-137` | "Storyboard ve Plan Niyetleri", altında mono `aspect · fps · N plan`; sağda Yenile | - |
| Veri yükleme | `SE:69-82` | Üç istek paralel | `GET /storyboard`, `GET /intent`, `GET /approvals` |
| Hata ve bildirim kutusu | `SE:139-140` | Kırmızı hata, yeşil `role=status` bildirim; alt bileşenlerin her `notify` çağrısı da buraya düşer ve özeti tazeler (`SE:89-93`) | - |
| 4 sayaç | `SE:142-150` | Plan sayısı, Keyframe hazır x/N, Niyet onaylı x/N, Kilit 1 Onaylı/Bekliyor (yeşil) | - |
| Kilit 1 kartı | `SE:152-178` | Kapı sorunu düz dille (`plainIssue`), rozet; onaysızken satır içi not alanı + "Storyboard'u onayla (Kilit 1)" (not boş da olur); onaylıyken "Kilit 1 onayını geri al" | `POST /approvals/storyboard {note}`, `DELETE /approvals/storyboard` (`SE:98-120`) |
| Pafta önizlemesi | `SE:180-192` | Katlanır `<details>`, paftalar 2 sütun görsel, mono ad | medya |
| Gömülü görünüm | `SE:194-197` | `StoryboardView` `kfKatmanSecimi` ile | - |

### 1.2 Görünüm başlığı ve katlanır araçlar (`SV`)

| Öğe | Yer | Ne yapar | Uç |
|---|---|---|---|
| Başlık | `SV:311-321` | "Storyboard (N Plan)"; araçlar kapalıyken 15 px | - |
| Pafta Oluştur | `SV:323`, `SV:154-172` | İş başlatır, iş akışına abone olur, bitince yeniden yükler | `POST /storyboard/board` |
| Animatik Derle | `SV:324`, `SV:174-193` | `zoom 1.06` ile iş | `POST /storyboard/animatic` |
| "Onay & Adımları Göster/Gizle" | `SV:325-332`, `SV:55-64` | Adım şeridi + onay panelini aç/kapa; `localStorage ff_sb_header`, varsayılan kapalı | - |
| Adım şeridi | `StoryboardSteps.tsx:37-73` | 5 adım (Niyet, Kareler, Göz, Pafta, Onay); "Sıradaki" ipucu; "Tüm niyetleri onayla (n)" ve "Pafta Oluştur" düğmesi | `POST /approvals/niyet/all` (`SV:137-152`) |
| Onay paneli | `ApprovalPanel.tsx:55-187` | Kompakt onay çubuğu + engellemeyen dil bilgisi uyarı grupları | `GET /approvals`, `POST /approvals/storyboard` |
| Sıra uyarısı | `SV:359-373` | Sıra değişti / animatik eski sırada; "Animatiği yeniden derle", "Paftayı yeniden oluştur", "Son sıra değişikliğini geri al" | `POST /shots/order/undo` (`useShotOrder.ts:35-45`) |

### 1.3 İzleme alanı (`VW`, sayfanın tam genişliğinde, ızgaranın üstünde)

Ekran görüntüsü: plan seçilince sayfanın üstündeki alan animatikten üçlüye dönüşür ve tam genişlikte durur. Başlık `sc01_sh02 · 02. Ufukta Umut` (`VW:210-212`); sağda amber birincil "Taslak Video Önizle (4 adım)" ve "Animatiğe dön" (`VW:227-239`). Altında üç eşit sütun:
- "1 · İlk Kare": sağda mono `1344x768`, karenin köşesinde "Düzelt" ve büyüt (`VW:270-311`).
- "2 · Video Ön İzleme": take dosya adı `sc01_sh02__orta__s42__pba0c9b6.mp4` + "Yeniden üret", oynatıcı (`VW:313-374`).
- "3 · Son Kare (FLF2V)": son kare yoksa "Tek kare (I2V) · Son kare opsiyonel" (`VW:376-421`).

Sıra şöyledir: izleme alanı, sonra süzgeç şeridi (sağda `16:9 · Keyframe 1344x768 · Master 3840x2160`), en altta ray + Plan Ayrıntıları.

| Öğe | Yer | Ne yapar | Uç |
|---|---|---|---|
| Seçim yokken animatik | `VW:254-267` | Son animatik oynatıcı; plan sırasıyla örtüşmüyorsa açıklama | medya |
| Animatikte plana atlama | `VW:92-102,178-193` | Animatik plan sürelerinin toplamıyla %3 içinde örtüşüyorsa karta tıklayınca o planın başına sarar, planın sonunda durur | - |
| Seçimde üçlü izleme | `VW:269-422` | 3 eşit sütun: 1 İlk Kare (çözünürlük mono), 2 Video Ön İzleme (dosya adı), 3 Son Kare (FLF2V, "eksik" rozeti) | `GET /dailies` (`VW:67-81`) seçili/son take |
| Köşe düğmeleri | `VW:283-305,389-411` | Karenin üstünde "Düzelt" (bölgesel modal) ve "⤢" (ilk+son kare lightbox) | - |
| Taslak Video Önizle (4 adım) | `VW:106-176,227-236,318-329,360-367` | Ön kontrol, kapı nedenleri banner'da, GPU işi, saniye sayacı, canlı log satırı, bitince otomatik oynat | `POST /shoot/dry-run`, `POST /shoot/start` (`onizleme, taslak, adim 4`) |
| Animatiğe dön / Seçimi Kapat / Finder | `VW:237-245` | - | `POST /system/reveal` (`SV:195-204`) |
| Bölgesel iş günlüğü | `SV:391-395` | Son 15 satır log konsolu | - |

### 1.4 Süzgeç çubuğu (`SV:397-417`)

Hap düğmeler: Tüm Planlar (N), HERO, ESSENTIAL, Onay Bekleyenler (göz kapıları tam değil). Sağda mono `aspect · Keyframe 1344x576 · Master ...`. Metin arama yok. Süzgeç `ALL` dışındayken sıralama kapanır (`SV:293`).

### 1.5 Izgara ve kart anatomisi (`SV:419-611`)

Izgara 3 / 2 / 1 sütun (`st:259-265`). Kart `<article role=button tabIndex=0>`, kartın herhangi bir yerine tıklamak (düğme, select, input hariç) seçer; Enter da seçer (`SV:431-435`). Kart sürüklenebilir (`useShotOrder.ts:53-80`).

Kart öğeleri, yukarıdan aşağı:

| # | Öğe | Yer | Ne yapar | Uç |
|---|---|---|---|---|
| 1 | Medya | `SV:436-474` | Blender planı: son Blender mp4; kod planı: son kod mp4; diğer: keyframe; yoksa motora göre bekleme metni. Oran `ratio-21x9` / `ratio-16x9` filmin `aspect` alanından (`SV:291-292`) | medya |
| 2 | Büyüt ⤢ | `SV:458-459`, `SV:299-303` | Görünen tüm planların kareleriyle lightbox; ← → ile sekans boyunca gezinti | - |
| 3 | Üst sol etiketler | `SV:476-482` | `sc01_sh01 · HERO` (HERO amber), `3s`, `3B sahne · durum` | - |
| 4 | Üst sağ etiketler | `SV:483-493` | `FLF2V` / `FLF2V · son kare eksik` (amber zemin), `niyet: onaylı/yok/...` (onaylı sage, diğerleri ochre) | - |
| 5 | Alt etiketler | `SV:495-507` | "Denetim gerekli" (title içinde maddeler ve gözlemler), "3/3 Geçti" (yeşil) veya "Bayat" | - |
| 6 | Amaç + kamera | `SV:512-517` | Tek satır amaç (kalın), tek satır `size · angle · move`, taşanlar üç nokta | - |
| 7 | Motor seçici (compact) | `SV:518-528`, `ShotEngineControls.tsx:316-345` | 3 segment düğme: AI ile üret / Kodla üret / Blender ile üret; tek tık yazar | `PATCH /shots/{id}/meta {engine}` |
| 8 | Süreklilik çipleri (compact) | `SV:531-538`, `ShotContinuityChips.tsx:90-152` | Yalnız bağlı karakter (mavi), mekân (yeşil), nesne (mor), silinmiş kart (kırmızı ×); "Düzenle ▾" / "+ Bağla" tam listeyi açar | `PATCH /shots/{id}/meta {characters|location|props}` |
| 9 | Önceki plana geçiş | `SV:540-542`, `ShotGecisSecici.tsx:44-55` | Otomatik / Kesme / Yumuşak geçiş; ilk planda yok | `PATCH /shots/{id}/meta {gecis}` |
| 10 | Göz kapıları | `SV:544-565`, `SV:105-119` | 3 eşit genişlikte düğme: "✓ Bakış Yönü / · Bakış Yönü", Anatomi, Fizik / Prop; pass yeşil, flag kırmızı; Blender planında yok | `PATCH /shots/{id}/gate {gates}` |
| 11 | Sıra okları | `SV:569-576` | ← → bir öne / arkaya | `PUT /shots/order` |
| 12 | Katman + Keyframe üret | `SV:577-580`, `KeyframeGenerate.tsx:37-53` | Taslak/Orta/Kilit seçimi + düğme; ön kontrol onay kipi; her onayda tohum +1 | `POST /keyframes/generate {shot_id, katman, seed}` |
| 13 | Bölgesel Düzelt | `SV:581-588` | Modalı açar | - |
| 14 | Aday seçimi | `SV:590-605`, `SV:121-135` | Birden çok aday varsa mono açılır liste, seçim anında aktif kareyi yazar; tek adayda dosya adı ya da "Blender take sayısı" | `PATCH /shots/{id}/gate {keyframe}` |

### 1.6 Ray modu ve ayrıntı paneli

Ekran görüntüsündeki ray kartı (yukarıdan aşağı): mono rozetler `sc01_sh01 · ESSENTIAL`, `6s`, `3B sahne · yok`, `niyet: onaylı`; başlık "01. Kışın Bekleyişi" ve sağında kartın içinde motor segmenti (AI ile üret / Kodla üret / Blender ile üret); renkli kimlik çipleri (karakter mavi, mekân yeşil, nesne mor) + "Düzenle ▾"; kırmızı çerçeveli göz düğmeleri (Bakış Yönü / Anatomi / Fizik / Prop); ← →, Keyframe uret, Bölgesel Düzelt; en altta aktif referans dosya adı açılır listesi (`sc01_sh01__ref__s276… ▾`).

Kod düzeltmesi: kartın ← → düğmeleri aday okları değil, **plan sırası** düğmeleridir ("bir öne taşı / bir arkaya taşı", `PUT /shots/order`, `SV:569-576`). Aday değiştirme yalnız en alttaki dosya adı listesindendir (`SV:590-595`) ve tek seçimde plana yazılır.

Ekran görüntüsündeki Plan Ayrıntıları paneli: Plan niyeti tablosu (tür, asıl an, ilk kare, son kare, ses, kesilemez; her satırda `model` kaynak etiketi); Üretim motoru; Plan süresi; Yazı başlığı / alt metin / konum (`ShotEngineControls.tsx:509-572`); Kamera ölçek / açı / hareket + Kaydet; 3B plan sahnesi; 3B blockout. Panelde kare yoktur.

Seçim olunca `storyboard-workspace has-detail` iki kolona döner: solda 380 px ray, sağda yapışkan ayrıntı (`SV:419-420,614-631`; `st:1730-1750`). Ray kendi kaydırması olan tek sütun (`max-height: calc(100vh - 180px)`), panel `position: sticky; top: 12px` ve kendi kaydırması yok (sayfa kayar). 1120 px altında tek sütun, panel üstte (`st:1845-1857`). Önemli: raydaki kartlar küçülmez, tam anatomiyle kalır (motor, çipler, geçiş, göz, oklar, Keyframe üret, Düzelt, aday listesi). Üçlü izleme alanı ise rayın değil sayfanın üstünde, tam genişliktedir.

Ayrıntı paneli (`SD:71-150`, `inline`):

| Bölge | Öğe | Yer | Ne yapar | Uç |
|---|---|---|---|---|
| Başlık | `<plan> · Plan Ayrıntıları` + amaç + Kapat | `SD:74-82` | - | - |
| Kirli uyarı | "Geri dön / Yine de kapat" | `SD:83-91`, `SD:47-63` | Esc ve Kapat niyet panelinde yazılmış ama gönderilmemiş metin varsa sorar | - |
| Sol sütun (1.15 fr) | Plan niyeti | `NiyetPanel.tsx:86-189` | Kart yoksa cümle yaz; varsa alıntı cümle, 6 alan (Plan türü, Asıl an, İlk kare, Son kare, Ses, Kesilemez) her biri tıklayınca yerinde düzenlenir (select ya da input), yanında `siz` / `model` kaynak etiketi; soru varsa satır içi yanıt; onay notu + "Niyeti onayla" (not zorunlu); "Onayı geri al"; "Baştan yeniden yaz" katlanır | `POST /shots/{id}/intent {soz, yeniden}`, `POST /shots/{id}/intent/correct {soz}` ya da `{alan, deger}`, `POST /approvals/niyet {shot_id, note}`, `DELETE /approvals/niyet/{id}` |
| Sol sütun | Süreklilik referansları | `SD:99-109` | Çiplerin tam listesi | `PATCH meta` |
| Sağ sütun (1 fr) | Üretim motoru | `SD:113-129`, `ShotEngineControls.tsx` | 3 segment; kodda şablon seçici, kalite, fps, 3B kamera/ortam/sürü/animasyon/kadraj/ışık geçişi, süre, yazı bindirmesi (`ShotEngineControls.tsx:347-590`) | `PATCH meta`, `POST /kod/render` (ön kontrol + onay) |
| Sağ sütun | Blender çekimi | `SD:130-132`, `BlenderShootButton.tsx:78,102` | Motor seçimi, ön kontrol, GPU meşgul uyarısı, onay kipi | `POST /shoot/blender/dry-run`, `/shoot/blender/start` |
| Sağ sütun | Kamera | `ShotCameraControls.tsx:13-73` | Ölçek / Açı / Hareket hazır listeleri, 3 kolon; değişince Kaydet; ölçek ve hareket boşsa uyarı | `PATCH /shots/{id}/meta {size, angle, move}` |
| Sağ sütun | 3B Plan Sahnesi | `BlenderSceneButton.tsx:9-37` | Sahne durumu, varlıklar (GLB var/yok), kamera ve ışık özeti, ilk/son Blender kadraj küçük resimleri; kur ya da "yedekle ve güncelle" | `POST /shots/{id}/blender-scene` |
| Sağ sütun | 3B Blockout -> FLUX ilk+son kare | `BlenderKeyframesButton.tsx:27,92-118` | Ön kontrol, onay, yeni tohum | `POST /shots/{id}/blender-keyframes` |
| Sağ sütun | Bitiş karesi (iki kareli planda) | `EndFramePicker.tsx:31-62` | Aday görsel ızgarası, tek tık seçim, "Bitiş karesi adayı üret" (2 aday) | `PATCH /shots/{id}/end-keyframe`, `POST .../end-keyframe/generate` |
| Sağ sütun | Önceki planın devamı | `ChainToggle.tsx:13-44` | Tek onay kutusu | `PATCH /shots/{id}/chain` |
| Sağ sütun | Asıl an (kesilemez planda) | `MomentMarker.tsx:14-81` | Take seç, oynat, ±1 kare, "Bu kare asıl an" | `GET /dailies`, `POST /shots/{id}/intent/moment` |

Ayrıntı panelinde kare yoktur: kareler üstteki üçlü izleme alanındadır. (Çekmece modu `SD:153-281` kendi karesini çizer, ama Storyboard bunu kullanmaz.)

### 1.7 Modallar ve katmanlar

| Öğe | Yer | Ne yapar | Uç |
|---|---|---|---|
| Bölgesel düzeltme | `SV:634-748`, `SV:206-282` | İlk / son kare seçimi (FLF2V'de), açılışta hazır kutu (%25,%20,%35,%45), fareyle sürükleyerek kutu, mono `--bolge x,y,w,h`, Düzelt / Yüksek Detay, İngilizce talimat; kuru çalıştırma belirteci sonra iş | `POST /keyframes/regional-edit` (dry_run, sonra confirm_token) |
| Lightbox | `Lightbox.tsx:21-104` | Yerel `<dialog>`, ← →, `+ - 0` yakınlaştırma (x4), tıkla 2x, yeni sekmede aç, sayaç | - |
| İş onay kipi | `ConfirmJobModal` (KeyframeGenerate, EndFramePicker) | Tahmin ve stdout, onay | ön kontrol ucu |

---

## 2. Etkileşimler

| Etkileşim | Eski GUI | Kanıt |
|---|---|---|
| Kart seçimi | Kartın her yerine tıklama; ikinci tıklama seçimi kapatmaz | `SV:431-434` |
| Klavye | Kartta Enter seçer; Esc ayrıntıyı kapatır (kirli kapıyla); lightbox'ta ← → + - 0 | `SV:435`, `SD:59-63`, `Lightbox.tsx:45-51` |
| Sürükle-bırak | Kartın kendisi HTML5 sürüklenir; hedefin solunda/sağında amber çizgi; sürüklenen kart %45 saydam; yalnız "Tüm planlar" süzgecinde | `useShotOrder.ts:53-80`, `st:558-561`, `tm:282-291` |
| Sıra düğmeleri | Her kartta ← →; banner'da son değişikliği geri al | `SV:569-576`, `SV:368-370` |
| Büyütme | Kartta ⤢ tüm sekans; üçlüde ⤢ ilk+son kare | `SV:299-303`, `VW:204-207` |
| Aday gezinme | Kart altında açılır liste, seçim tek adımda plana yazılır | `SV:590-595` |
| Gönderilmemiş metin | Kapat ve Esc'te uyarı; yalnız NiyetPanel alanları sayılır | `SD:47-57`, `NiyetPanel.tsx:40-43` |
| Seçim adres senkronu | `onPlanSec` ile Karar Odası adres çubuğu; açılışta `ilkPlan`, yoksa ilk plan seçili açılır (üçlü dolu) | `SV:47-52,88` |
| İş başlatma | Her iş `subscribeJob` ile izlenir; bitince yeniden yükler ve `notify` ile üst bildirime yazar; taslak videoda saniye sayacı ve son log satırı | `SV:161-168`, `VW:149-166,220-226` |
| Animatik eşlemesi | Karta tıklayınca hizalı animatikte o planın aralığı oynar | `VW:178-193` |

---

## 3. Görsel tasarım

- Yoğunluk: kart gövdesi 10-12 px dolgu, 8 px aralık (`st:1409-1412`); etiketler 10-10.5 px; köşe 2 px, yeni temada 0 (`st:1354-1372`, `tm:68-93`). Kart başına bilgi çoğu karenin üstünde bindirme olarak durur, gövde yalnız eylemler içindir.
- Tipografi: kare etiketleri `var(--font-mono)` 10 px, koyu yarı saydam zemin (`st:277-282`); dosya adı, çözünürlük, `--bolge` koordinatı mono.
- Renk dili: HERO amber (`st:282`); niyet onaylı sage, eksik/bayat ochre (`st:386-387`); FLF2V amber zemin (`st:657`); göz kapısı pass yeşil, flag kırmızı, iki durum da her zaman görünür (`st:291-292`); seçili kart amber 2 px çerçeve (`tm:260-265`); motor seçili amber, kod mavi (`st:795-796`, `tm:242-251`); süreklilik çipleri türe göre renk (karakter mavi, mekân yeşil, nesne mor, öksüz kırmızı) (`st:809-811,1344-1345`).
- Kart oranı: filmin en-boyu (21:9 ya da 16:9) kartta, üçlüde ve düzeltme sahnesinde aynı (`st:272-273,358-359,1573-1574`).
- Kaydırma: ray `max-height: calc(100vh - 180px)` kendi kaydırması; ayrıntı yapışkan ama içeriği sayfayla kayar (`st:1736-1747`).
- Yapışkanlar: yalnız ayrıntı paneli (`st:1743-1747`) ve sekme şeridi (`st:1822-1828`).
- Kırılımlar: ızgara 1180 / 720 (`st:260-265`); üçlü 960'ta tek sütun (`st:1524-1528`); ayrıntı iç ızgarası 1020'de tek sütun (`st:1618-1622`); ray/panel 1120'de üst üste (`st:1845-1857`).
- Durum gösterimi: taslak video sırasında amber kayan şerit + mm:ss (`st:1767-1820`), üçlü orta sütun amber çerçeveli (`st:1570-1572`).

---

## 4. Karşılaştırma tablosu

Durum: **aynı** / **farklı** / **eksik** / **SPA'da daha iyi**.

| # | Öğe | Eski GUI | SPA bugün | Durum | Öneri |
|---|---|---|---|---|---|
| 1 | Üçlü izleme alanının yeri | Sayfa genişliğinde, ızgaranın üstünde; aynı alan seçim yokken animatik; ray + panel altında (`SV:375-389`, `VW:269-422`; ekran görüntüsü) | Yan panelin içinde, "Üç kare" alt paneli olarak (`storyboard-detail.tsx:95-100`); genişlik = ekran - 380 px ray - panel dolgusu; panel kendi kaydırmasıyla aşağı inince kareler görünmez olur | farklı | P1: seçimde üçlüyü panelin dışına, animatik alanının yerine tam genişlik taşı |
| 1a | İzleme alanı başlığı ve eylemleri | Başlık `plan · amaç`; sağda amber "Taslak Video Önizle (4 adım)" ve "Animatiğe dön" (`VW:217-247`) | Panel başlığı `plan · Plan Ayrıntıları` + Kapat (`storyboard-detail.tsx:87-90`); taslak önizleme düğmesi orta sütunda (`motion-preview.tsx`) | farklı | P1: izleme alanı başlığına taşı; "Animatiğe dön" = seçimi kapat |
| 1b | Kare çözünürlüğü ve take adı | İlk karede mono `1344x768`; ortada take dosya adı + "Yeniden üret" (`VW:271-274,315-330`) | Sütun başlıkları yalnız metin (`shot-triptych.tsx:26,97-107`) | eksik | P2: başlık satırına çözünürlük ve take adı |
| 1c | Son kare boş metni | İki kareli değilse "Tek kare (I2V) · Son kare opsiyonel"; iki kareliyse "eksik" rozeti (`VW:379,414-418`) | "Kayıtlı son kare yok." (`shot-triptych.tsx:41`) | farklı | P3: I2V / FLF2V ayrımını metne taşı |
| 2 | Seçim yokken izleme alanı | Animatik; karta tıklayınca hizalıysa o plana sarar (`VW:178-193`) | Animatik ayrı panel, plana atlama yok (`storyboard.tsx:164-174`) | eksik | P2: `AnimaticPreview`'a plan aralığı oynatma (arka uç gerekmez) |
| 3 | Kare oranı | Filmin `aspect` alanı, 21:9 / 16:9 (`SV:291-292`, `st:272-273`) | Sabit 1.85 kart, 2.2 ray, 1.92 üçlü (`studio.css:504,557,17`); `aspect` okunmuyor | farklı | P1: oran `board.aspect`tan; ray kartı aynı oran |
| 4 | Ray kartının içeriği | Tam kart: motor, çipler, geçiş, göz, oklar, Keyframe üret, Düzelt, aday listesi (`SV:510-607`) | Kompakt: kare, kimlik, rozetler, göz (`shot-card.tsx:107-127`) | farklı | P2: rayda en az aday seçimi ve Keyframe üret kalsın; yönetmenle karar |
| 5 | Kare bindirme etiketleri | Kimlik·önem, süre, 3B sahne, FLF2V, niyet (üst); denetim, 3/3, bayat (alt) (`SV:475-507`) | Karede yalnız önem + süre (`shot-card.tsx:96-99`); diğerleri gövdede Tag satırı (`plan-badges.tsx:25-36`) | farklı | P2: rozetleri karenin üstüne bindir; gövde kısalır, rayda daha çok kart görünür |
| 6 | Aday seçimi | Açılır liste, tek adım (`SV:590-595`) | Oklarla gez + "Bu kareyi plana yaz" (`shot-card.tsx:117-123`); rayda yok; panelde üçlü altında aday şeridi + yaz (`shot-triptych.tsx:43-52`) | farklı / SPA'da daha iyi (görsel şerit) | P3: rayda kompakt "n / m" + oklar; şerit panelde kalsın |
| 7 | Göz kapıları | Her zaman iki renkli (pass yeşil / flag kırmızı) tam etiket (`SV:544-565`, `st:291-292`) | `chosen` sınıflı nötr düğme, kısa etiket; kayıtsız karede basılı görünmez (`shot-gates.tsx:22-29`) | farklı | P2: işaretsiz durum kırmızımsı, işaretli yeşil; "Bakış yönü / Anatomi / Fizik-Prop" tam ad |
| 8 | Motor seçimi | 3 segment düğme, tek tık (`ShotEngineControls.tsx:318-345`) | Kartta ve panelde açılır liste (`shot-card.tsx:20-29`), üçlüde ayrıca `EnginePicker` (`shot-triptych.tsx:91`) | farklı | P3: segmente dön; panelde çift seçiciyi teke indir |
| 9 | Kart tıklama | Kartın her yeri + Enter; ikinci tık seçimi korur (`SV:431-435`) | Kare alanı ya da başlık düğmesi; ikinci tık paneli kapatır (`shot-card.tsx:88-90`, `storyboard.tsx:239-242`) | farklı | P2: ikinci tık seçimi korusun (kapatma yalnız Kapat/Esc) |
| 10 | Sıralama | Kart sürüklenir, kartta ← →, banner'da geri al (`useShotOrder.ts`, `SV:569-576`) | Altta ayrı "Plan şeridi" tutamaçla, seçili plan öne/arkaya, geri al (`storyboard.tsx:28-130`) | farklı | P3: ızgara kartlarına da tutamaç; şerit kalabilir |
| 11 | Süzgeç | Tüm / HERO / ESSENTIAL / Onay bekleyenler (`SV:397-413`) | Aynı dört + sayılar + metin arama + sahneye göre grupla (`storyboard.tsx:284-291`, `storyboard-grid.ts:5-33`) | SPA'da daha iyi | - |
| 12 | Teknik bilgi satırı | Mono `aspect · Keyframe res · Master res` (`SV:414-416`) | Yok | eksik | P3: süzgeç satırına ekle (`aspect_specs` okuyucuda var) |
| 13 | Üst özet | 4 sayaç + Kilit 1 satır içi (`SE:142-178`); adımlar varsayılan gizli (`SV:55-57`) | Animatik (36vh) + 5 adım + onay her zaman üstte (`storyboard.tsx:257-264`, `studio.css:491-497`) | farklı | P2: adım/onay bloğunu katlanabilir yap, sayaçları tek satıra indir; ızgara ekranın üst yarısında başlasın |
| 14 | Kilit 1 onayı | Satır içi not + tek tık; geri alma tek tık (`SE:164-177`) | Düğme -> not kipi -> onay; geri alma da kipli (`gates.tsx:126-142`) | farklı | Olduğu gibi kalsın (onay kipi bilinçli); not satır içi gösterilebilir |
| 15 | Toplu niyet onayı | "Tüm niyetleri onayla (n)" (`StoryboardSteps.tsx:64-68`) | Yok, proxy'de `approvals/niyet/all` yok (`proxy-policy.ts:56`); HANDOFF "Toplu niyet onayı yok" | eksik (bilinçli) | Ürün kararı: yönetmen isterse P2, arka uç hazır |
| 16 | Niyet paneli | Alanlar yerinde tıkla-düzelt, `siz/model` kaynak etiketi, soru satır içi yanıt, onay notu satır içi (`NiyetPanel.tsx:109-178`) | İki ayrı panel: IntentPanel (yaz, onay kipi) + IntentCorrect (alan "Düzelt") (`gates.tsx:77-113`, `intent-tools.tsx:11-62`); kaynak etiketi yok | farklı | P2: tek panelde birleştir, alan değerine tıklayınca düzenle, kaynak etiketi ekle |
| 17 | Kamera | Hazır listeler, 3 kolon, Kaydet (`ShotCameraControls.tsx`) | `CameraField` katalog + süre, "Planı kaydet", pilot önerisi işareti (`shot-inspector.tsx:20-53`) | SPA'da daha iyi | - |
| 18 | Bitiş karesi | Aday görsel ızgarası + üret (`EndFramePicker.tsx:40-56`) | Üçlü son kare sütununda aday şeridi + "Son kare olarak seç"; üretim KeyframePanel'de (`shot-triptych.tsx:105-107`, `keyframe.tsx:79-81`) | aynı (yeri farklı) | - |
| 19 | Önceki planın devamı | Onay kutusu (`ChainToggle.tsx`) | Zincir + hareket kuyruğu + kuyruk referansı (`shot-chain.tsx:20-57`) | SPA'da daha iyi | - |
| 20 | Asıl an | Take, oynat, ±1 kare (`MomentMarker.tsx`) | `MomentMarker` panelde (`storyboard-detail.tsx:105-106`) | aynı | - |
| 21 | Süreklilik çipleri | Karakter/mekân/nesne, renkli (`ShotContinuityChips.tsx`) | Aynısı + gün saati (`PUT shots/links`) + öksüz nesne; tek renk ailesi (`shot-continuity.tsx:32-84`, `studio.css:519-520`) | SPA'da daha iyi (işlev), farklı (renk) | P3: türe göre renk |
| 22 | Geçiş seçici | Kartta ve panelde değil, yalnız kartta (`SV:540-542`) | Kartta (ızgara) ve panelde (`shot-card.tsx:113`, `storyboard-detail.tsx:109`) | aynı | - |
| 23 | Keyframe üret | Kartta katman seçimi + üret (`KeyframeGenerate.tsx`) | Kartta tek tık taslak; panelde katman + tohum (`keyframe.tsx:26-105`) | SPA'da daha iyi | - |
| 24 | Bölgesel düzeltme | Modal, hazır kutu, sürükle, ilk/son seçimi modalda (`SV:634-748`) | Her kare sütununda ayrı, sayısal kutu alanları, yumuşatma, `islem=bolge` ile açık başlar (`region-edit.tsx:31-122`) | SPA'da daha iyi | P3: açılışta hazır kutu |
| 25 | Kare üstü "Düzelt" ve "⤢" | Üçlü karelerin köşesinde (`VW:283-305`) | Düzelt karenin altında; üçlüde büyütme yok, yalnız kartta (`shot-card.tsx:64-65`) | eksik | P2: üçlü karelere köşe büyütme (ilk+son kare lightbox) |
| 26 | Taslak video önizleme | Üçlü başlığında + orta sütunda, saniye sayacı, log satırı, bitince otomatik oynat (`VW:106-176,220-236`) | `MotionPreview` orta sütunda, ön kontrol + iş akışı (`motion-preview.tsx:25-48`) | aynı (görünürlük daha düşük) | P3: süre sayacı ve canlı satır görünürlüğünü doğrula |
| 27 | Kod canlı önizleme | iframe + kare sürgüsü (`KodCanliOnizleme.tsx`) | `KodOnizleme` + `KodUret` + `KodRender` üçlüde (`shot-triptych.tsx:92-95`) | SPA'da daha iyi | - |
| 28 | Blender sahne bilgisi | Durum, varlıklar GLB var/yok, kamera/ışık özeti, iki kadraj küçük resmi (`BlenderSceneButton.tsx:22-29`) | `ShotSceneBuild`, `ShotBlenderTools` (`storyboard-detail.tsx:123-124`) | Doğrulanamadı (içerik ayrıntısı okunmadı) | Kontrol et |
| 29 | Kaydırma | Ray kendi kaydırması, panel sayfayla (tek iç kaydırma) (`st:1736-1747`) | Ray ve panel ikisi de kendi kaydırması (`studio.css:553,558`) | farklı | P2: panelin iç kaydırmasını kaldır ya da üçlüyü dışarı alınca panel kısalır |
| 30 | Kirli metin kapısı | Yalnız niyet alanları (`SD:47-57`) | Niyet, niyet düzeltme, plan ayarları, prompt taslağı; açık pencere varken Esc paneli kapatmaz (`storyboard-detail.tsx:51-69`, `storyboard-grid.ts:157-159`) | SPA'da daha iyi | - |
| 31 | Adres senkronu | `onPlanSec` (`SV:49-52`); açılışta ilk plan seçili | `plan=` ile açılır, ayrıntıya ve raydaki karta kayar (`storyboard.tsx:133-143,224-237`); açılışta seçim yok | farklı | P3: yönetmen isterse açılışta ilk plan seçili |
| 32 | Sahne işaretleri | Yok | Sahne adı kartta, yeni sahne sol kenar (`storyboard-grid.ts:131-145`, `studio.css:544-545`) | SPA'da daha iyi | - |
| 33 | Uyarılar ve sıradaki iş | Yok | Panelde "Uyarılar" ve "Animatiğe geç / Çekimde aç" (`storyboard-detail.tsx:41-48,111,125-128`) | SPA'da daha iyi | - |
| 34 | Çekim promptu | Yok | `CekimPromptu` (`storyboard-detail.tsx:118`) | SPA'da daha iyi | - |
| 35 | Pafta | `SE` katlanır önizleme + `SV` Pafta Oluştur | "Paftalar" görünümü, seçici + oluştur (`storyboard.tsx:277-282`) | aynı | - |
| 36 | Sıra bayatlığı | Banner, animatik ve pafta düğmeleri, geri al (`SV:359-373`) | `OrderStaleNotice` (animatik ekranına link, pafta) (`storyboard-guide.tsx:21-32`) | aynı | - |
| 37 | Kart medyası (Blender/kod video) | Video oynatıcı kartta (`SV:437-454`) | Aynı kural (`storyboard-grid.ts:65-74`, `shot-card.tsx:59`) | aynı | - |
| 39 | Plan sayısı · toplam süre · tahta sayısı özeti | Adım başlığında `Planlar 4 plan · 30 sn · Tahta 1 tahta` (ekran görüntüsü, sayfa çerçevesi) ve `SE:131-133` | Storyboard üstünde tek satır özet yok; sayılar adım ipuçlarına dağılmış (`storyboard-guide.tsx:13`) | eksik | P3: süzgeç satırına ya da rehbere ekle |
| 40 | Plan süresi ve yazı bindirmesi panelde | Üretim motorunun altında süre, yazı başlığı / alt metin / konum (`ShotEngineControls.tsx:509-572`) | Süre `ShotInspector`'da (`shot-inspector.tsx:39`); yazı bindirmesi Storyboard panelinde görünmüyor | Doğrulanamadı (SPA'da başka ekranda olabilir) | Kontrol et |
| 38 | Gramer uyarıları | Onay panelinde gruplu engellemeyen uyarılar (`ApprovalPanel.tsx:73-77,127-170`) | Yok | eksik | P3 (arka uç `approvals.gramer` hazır) |

---

## 5. Eski ekranın iyi çalışmasının nedenleri

1. **Bir planı incelerken her şey aynı ekranda.** Seçimde üstte tam genişlik ilk kare · video · son kare, altında solda sekansın geri kalanı (ray), sağda niyet ve üretim ayarları. Yönetmen kareyi büyük görür, komşu planları rayda görür, niyet cümlesini yanında okur. SPA'da kareler panelin içine sıkıştığı için ekranın yaklaşık üçte ikisinin üçte biri kadar genişlikte kalır ve panelin kendi kaydırması içinde aşağı inince kaybolur.
2. **Kare durumu karenin üstünde okunur.** Niyet, FLF2V, 3/3, denetim gerekli, bayat bindirme etiketleri gözün zaten baktığı yerde. Yönetmen rayda kaydırırken hangi planın eksik olduğunu kartın gövdesini okumadan görür.
3. **Ray kartları "işlevsiz küçük resim" değil.** Rayda bir sonraki planın adayını değiştirmek, kare üretmek, göz kapısını işaretlemek için o planı açmak gerekmez. Tipik akış "rayda göz denetimi yap, gerekirse aday değiştir, bir sonrakine geç" tek tıklarla ilerler.
4. **Tıklama sayıları (bir plan için tipik inceleme):**
   - Aday kareyi değiştirmek: eski 1 (liste) / SPA 2+ (ok ok ... + "Bu kareyi plana yaz"; rayda yapılamaz, panel üçlüsünde aday + yaz = 2).
   - Göz denetimi: eski 3 / SPA 3 (aynı).
   - Niyet alanını düzeltmek: eski 2 (değere tıkla, Kaydet) / SPA 2-3 (Düzelt, değer, Kaydet; ayrı panelde).
   - Niyet onayı: eski 1 + not yazma / SPA 2 + kipte not (not isteğe bağlı).
   - Kilit 1: eski 1 / SPA 2.
   - Motor değiştirmek: eski 1 / SPA 2 (liste aç, seç).
   - Bir sonraki plana geçmek: eski 1 (rayda kart) / SPA 1 (aynı), ama SPA'da aynı karta ikinci tık paneli kapatır.
5. **Oran doğruluğu.** 21:9 film 21:9 kartta görünür; kompozisyon kararı gerçek kadrajla verilir. SPA sabit oranla kırptığı için kenar kompozisyonu (karakterin kadraja girişi, ufuk) yanlış okunabilir.
6. **Düşük üst yük.** Adımlar ve onay varsayılan gizli, başlık 15 px; ızgara ekranın üstünde başlar. SPA'da animatik + adımlar + onay ızgaradan önce dikey yer kaplar.
7. **Tutarlı renk kodu.** Göz kapısı yeşil/kırmızı, niyet sage/ochre, HERO amber, çip türleri renkli. Bir bakışta durum okunur. SPA'da göz düğmeleri ve çipler nötr tonda.

SPA'nın daha iyi olduğu yerler korunmalı: arama + sayılı süzgeç + sahne işaretleri, plan= bağlantısı, geniş kirli metin kapısı, Esc'in açık pencereye saygısı, katman/tohum seçimli kare üretimi, kutu alanlı bölgesel düzeltme, zincir kuyruğu, gün saati bağı, Uyarılar ve Sıradaki iş, çekim promptu.

---

## 6. SPA'ya taşınması önerilen değişiklikler

| Ö | Değişiklik | Dosyalar | Arka uç |
|---|---|---|---|
| P1 | **Üçlüyü panelden çıkar, tam genişlik üste al (ekran görüntüsündeki düzen).** Tek bir "izleme alanı": seçim yokken animatik, seçimde başlığı `plan · amaç` olan üçlü (ilk kare · hareket önizlemesi · son kare), sağ üstte "Taslak Video Önizle" ve "Animatiğe dön". Altında süzgeç şeridi (sağda `aspect · Keyframe · Master`), en altta ray + panel. Panel yalnız niyet + üretim ayarlarını taşır. Mevcut `AnimaticPreview` ve `ShotTriptych` yeniden kullanılır; ayrı "Üç kare" paneli kalkar. | `storyboard.tsx:257-306`, `storyboard-detail.tsx:95-100`, `studio.css:491,558` | Gerekmez |
| P1 | **Film oranını kullan.** `board.aspect` (21:9 / 16:9) kart medyası, ray kartı, üçlü ve bölge sahnesinde ortak oran; sabit 1.85 / 2.2 / 1.92 kalkar. | `shot-card.tsx:94`, `shot-triptych.tsx:40`, `studio.css:17,504,557` | Gerekmez (okuyucuda `aspect`, `aspect_specs` var) |
| P1 | **Durum rozetlerini karenin üstüne bindir.** `planBadges` çıktısı kare üst/alt köşelerinde (FLF2V ve niyet sağ üst; denetim, 3/3, bayat sol alt), gövde kısalır. | `shot-card.tsx:96-111`, `plan-badges.tsx`, `studio.css:507` | Gerekmez |
| P2 | Raydaki karta aday "n / m" okları ve "Keyframe üret" geri gelsin (yönetmenle doğrulanmalı); motor ve çipler panelde kalabilir. | `shot-card.tsx:107-127` | Gerekmez |
| P2 | Göz düğmeleri iki renkli: işaretsiz kırmızımsı, işaretli yeşil; tam adlar. | `shot-gates.tsx:26-29`, `studio.css:517` | Gerekmez |
| P2 | Aynı karta ikinci tıklama seçimi korusun; kapatma yalnız Kapat/Esc. Kart gövdesinin boş alanına tıklama da açsın. | `storyboard.tsx:239-242`, `shot-card.tsx:88-94` | Gerekmez |
| P2 | Niyeti tek panelde birleştir: alan değerine tıkla-düzelt, `siz/model` kaynak etiketi, soru yanıtı satır içi. | `gates.tsx:77-113`, `intent-tools.tsx` | Gerekmez (`intent/correct` hazır, proxy açık) |
| P2 | Üst bloğu katlanabilir yap: adımlar + onay tek satır özet (sayaçlar), animatik varsayılan kapalı ya da seçimde üçlünün yerine geçer. | `storyboard.tsx:257-264`, `storyboard-guide.tsx` | Gerekmez |
| P2 | Panelin iç kaydırmasını kaldır (P1 sonrası panel kısalır), ray tek iç kaydırma olarak kalsın. | `studio.css:553,558` | Gerekmez |
| P2 | Üçlü karelerine köşe büyütme (ilk + son kare lightbox) ve "Düzelt". | `shot-triptych.tsx:30-54`, `lightbox.tsx` | Gerekmez |
| P2 | Animatikte plana atlama (sürelerin toplamı %3 içinde örtüşürse seçili planın aralığını oynat). | `storyboard.tsx:164-174` | Gerekmez |
| P2 | Toplu niyet onayı: yalnız yönetmen açıkça isterse. | `storyboard-guide.tsx`, `proxy-policy.ts:56` | Hazır (`POST approvals/niyet/all`), proxy kuralı gerekir |
| P3 | Motor seçimi segment düğme; panel ve üçlüdeki çift seçici teke insin. | `shot-card.tsx:20-29`, `shot-triptych.tsx:91`, `storyboard-detail.tsx:114-116` | Gerekmez |
| P3 | Süzgeç satırına mono `aspect · Keyframe res · Master res`. | `storyboard.tsx:284-291` | Gerekmez |
| P3 | Çip renkleri türe göre (karakter, mekân, nesne, saat). | `studio.css:519-520` | Gerekmez |
| P3 | Izgara kartlarında da sürükleme tutamacı (şerit kalır). | `storyboard.tsx:28-130`, `shot-card.tsx` | Gerekmez (`PUT shots/order` açık) |
| P3 | Bölgesel düzeltmede açılışta hazır kutu. | `region-edit.tsx:68` | Gerekmez |
| P3 | Onay panelinde gramer uyarı grupları. | `gates.tsx:126-142` | Hazır (`approvals.gramer`) |
| P3 | Açılışta ilk plan seçili (isteğe bağlı, yönetmen tercihi). | `storyboard.tsx:133-143` | Gerekmez |

Doğrulanamadı: SPA Blender sahne özetinin (`ShotSceneBuild`, `ShotBlenderTools`) eski `BlenderSceneButton` bilgi satırlarını (GLB var/yok, iki kadraj küçük resmi) karşılayıp karşılamadığı; `MotionPreview` saniye sayacı ve canlı log satırı. Kart yoğunluğu ve oranlar tarayıcıda gözle ölçülmedi.
