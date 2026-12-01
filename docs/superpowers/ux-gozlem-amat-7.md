# UX gözlem notları: amat-7 (sıfırdan film, mevcut arayüz)

Başlangıç: 2026-12-01 · Gözlemleyen: Claude · Kullanıcı: Hazar (hikâye anlatıcısı)
Amaç: mevcut arayüzde nerede ilerlenemediğini, neyin belirsiz olduğunu görmek. Bu notlar tasarım girdisidir; arayüze, filme ya da koda DOKUNULMAZ.

## Yöntem
- Kaynaklar: (1) kullanıcının anlattıkları ve "takıldım" mesajları, (2) `Filmler/amat-7` dosya olayları (arka plan izleyici günlüğü), (3) Studio sunucu istek günlüğü (4xx/5xx = engel), (4) istenirse GUI ekran görüntüsü.
- Sınır: Claude yalnız kullanıcı yazdığında ya da bir olay bildiriminde bakabilir; iki mesaj arasında gerçek zamanlı izleyemez. Kayıt her zaman günlükten yeniden kurulur.
- Sürtünme türleri: `ENGEL` (devam edilemedi), `BELIRSIZ` (ne yapacağını anlamadı), `HATA` (yanlış/yanıltıcı mesaj ya da durum), `GEZINME` (çok tıklama/yer değiştirme), `TERIM` (kelimeyi anlamadı), `GEC` (bekleme, geri bildirim yok).

## Gözlem tablosu
| # | Zaman | Ekran / adım | Ne yapmak istedi | Ne oldu | Tür | Önem (1-3) | Kanıt |
|---|---|---|---|---|---|---|---|
| 1 | 06:44:10 | Brief: Kaydet | Brief'i kaydetti | `brief.md`, `shotlist.json`, `STATE.md` yazıldı (yedek ve kilit dosyaları oluştu) | OK | - | günlük |
| 2 | 06:44:19–06:46:25 | Hikâye > Anlatım: Kaydet | Anlatımı (plan listesi, 17 pik satırı) kaydetmek, "kayıt edemiyorum" | **8 kez** `PUT /brief/anlatim` 200. `anlatim.md` boyutu hep 3040 B; her basışta ekranda görünür bir onay/değişiklik yok, kullanıcı kaydın olmadığını sanıyor. Her kayıt ardından 3 yeniden okuma (`story`, `akis`, `oto`) | BELIRSIZ / HATA | 3 | sunucu günlüğü, `anlatim.md` |
| 3 | 06:46:24 | Hikâye (arka plan) | - | Girdi türü yalnız 06:46:24'te `plan_listesi` olarak kaydedildi (17 pik satır, 407 kelime); ilk kayıttan (06:44:19) 2 dakika sonra. Bu sürede sekmeler ve rehber hangi yolda olduğunu söylemiyor olabilir | BELIRSIZ | 2 | `hikaye.json` |
| 4 | ~06:46 | Senaryo / "Sahneler ve senaryo" sekmesi | Senaryoya geçmek | "Önce sinopsisi onaylayın" uyarısı ve "Sahne listesini yaz" düğmesi **pasif**; oysa kullanıcı plan listesi verdi. Backend doğrudan yolda sinopsis onayı aramıyor (`hikaye.py:_onayli_sinopsis`), arayüz (`ScenarioTab.tsx`: `sinOk = sinopsis.durum === 'onayli'`) girdi türüne bakmıyor. Kullanıcıya yanlış ön koşul söyleniyor | HATA | 3 | `ScenarioTab.tsx`, `hikaye.py` |
| 5 | ~06:47 | Görsel dünya | Kadro ve mekânlar | "Brief'ten öner" tıklandı, yerel model çalışıyor ("hazırlanıyor") | GEC (süre ölçülecek) | ? | kullanıcı |
| 6 | ~06:48 | Görsel dünya > Brief'ten öner | Kadro, mekân, saat ve nesneleri brief'ten otomatik doldurmak | `POST /continuity/draft` **409**: "Yerel AI/GPU motoru şu anda meşgul: Kadro önizleme (galata_setting): amat-7 (24 sn). Bitince tekrar deneyin." Kullanıcı bu işi kendisi başlatmadığını/başlattığını bilmiyor; ne zaman biteceği, kuyrukta olup olmadığı, otomatik yeniden denenip denenmeyeceği belli değil; elle tekrar denemek gerekiyor | ENGEL / GEC | 3 | ekran görüntüsü, günlük (`continuity/draft` 409) |
| 7 | ~06:48 | Görsel dünya > Ton ve stil | Ton ve stil alanlarının brief'ten kendiliğinden dolması | "Brief'ten otomatik gelmedi": alanlar boş. Sebep: öneri isteği 409 ile reddedildi ama ekranda alanların neden boş kaldığı yazmıyor | BELIRSIZ | 2 | kullanıcı |
| 8 | ~06:48 | Görsel dünya (uyarı) | Uyarıyı anlamak | "donusum: hikayede donusum geciyor ama 2'den az karakter kaydi var; donusum formunu ayri karakter olarak ekleyin". Türkçe karakter yok (ASCII), "donusum" jargon, engelleyici mi öneri mi belli değil, nasıl düzeltileceği ("ayrı karakter olarak ekle") yönlendirmesiz. Kullanıcı "kaydet deyip geçiyorum" | TERIM / BELIRSIZ | 2 | ekran görüntüsü |
| 9 | 06:49:36 | Görsel dünya: "Kaydet" ile geçiş | Kaydedip sahnelere geçmek | `POST /akis/onay` 200 → `akis_onay.json`: `gorsel_kurallar` (Ton ve stil) onayı, **`not: ""` (yönetmen sözü boş)**. Kullanıcı "Kaydet deyip geçiyorum" dedi; Kaydet ile rehberin "Ton ve stili onayla" eylemi arasındaki ilişki belirsiz. **Kullanıcı doğruladı: onayı bilerek, "bir sonraki adıma geçmek için" verdi.** Yani onay içerik kararı değil, ilerleme anahtarı olarak kullanıldı (kapı onayı gezinme düğmesine dönüşüyor); not boş; onaylanan metin modelin önerisi ("17th Century Ottoman setting, period-accurate architecture and atmosphere.") | TASARIM (onay = ilerleme anahtarı) | 3 | `akis_onay.json`, günlük |
| 10 | 06:49:01–06:49:40 | Görsel dünya (arka plan) | - | Mekân, nesne ve gün saati için art arda önizleme işleri (`cast/.../preview`, aday başına ~2,5 MB PNG, s42 ve s43). Bu işleri kullanıcının mı başlattığı, yoksa kabul/öneriyle kendiliğinden mi çalıştığı belirsiz (doğrulanacak); GPU'yu tuttukları için bir sonraki adımı (6) engellediler | GEC / BELIRSIZ | 3 | günlük, dosya olayları |
| 11 | 06:51:41 | Görsel dünya > "sahneleri oluştur" > Hikâye | Kimlikler tamam, sıradaki adıma geçmek | `POST /story/plan-ice-aktar`: 17 plan (`engine: h3`) ve 17 sahne yazıldı (`senaryo.json` 16 KB, `shotlist.json` 16 KB). Arayüz kullanıcıyı başka bir sayfaya/sekmeye (Hikâye) taşıdı; neyin değiştiği ve sonraki adım söylenmedi. Bildirim "Sahneleri Senaryo sekmesinde okuyup siz onaylayın" diyor, ama rehber `şimdi = Senaryo: 17/17 sahnenin ayrıntısı yok → Sahne ayrıntılarını yaz` diyor (çelişki) ve sekmenin adı "Sahneler ve senaryo". Kullanıcı: "kayboldum, nereye gideceğim, ne yapacağım" | KAYBOLMA / GEZINME / BELIRSIZ | 3 | `akis` yanıtı, günlük, kullanıcı |

## İlk notlar
- 06:42:58 `Filmler/amat-7` oluştu: tek saniyede 24 şablon dosyası (brief, bible, senaryo, previz, kurgu, ses, teslim, `look_dna.json`, `continuity.json`, `onaylar.json`). `POST /api/projects` 200. Beklenen davranış; kullanıcı bu noktadan itibaren arayüzde.
- Başlangıç durumu: `onaylar.json` 64 B (boş), `edit.json` 85 B (boş), `shotlist.json` 841 B (yalnız şablon plan).

- 06:49:04 `continuity.json` ilk yazım: 1 mekân (`galata_setting`), 1 nesne (`ottoman_galleon`); 06:49:34 gün saati (`silver_full_moon`) eklendi. **Karakter: 0.** Uyarı (satır 8) bu yüzden çıkıyor.

- 06:51:41 Durum: 17 plan + 17 sahne (taslak, ayrıntı yok), `engine` hepsi `h3`. Rehber: yapıldı 5/8, şimdi `senaryo`, sonra `gorsel_kimlik` (0/3 kimlik kilitli), `kapilar` (H3 lisans kabulü bekler).

- **Tasarım çıkarımı (satır 9):** Yönetmen onayı kapı olarak konduğunda, kullanıcı içeriğe bakmadan "geçmek için" tıklıyor. Sonuç: onay kaydı var ama anlamı zayıf (boş not, model önerisi onaylanmış). Yeni akış tasarımında yönetmen kararı gerektiren sert onaylar ile yalnız sırayı belirleyen yumuşak adımlar ayrılmalı; onay ekranı neyi onayladığını açıkça göstermeli, notu zorunlu ya da en azından görünür kılmalı.

## KÖK NEDEN: zikzak (kullanıcı: "bunun lineer bir süreç olması gerek")
- Rehber (`workflow.json`) doğrusal ama adımların ekranları değil: Temel bilgiler (Brief) → Anlatım (Brief) → Ton ve stil (**Görsel dünya**) → Sahneler (**Brief**) → Kadro ve mekânlar (**Görsel dünya**) → Senaryo (**Brief**) → Önizleme ve kilit (**Görsel dünya**) → Kapılar (**Brief**). 8 adımda **6 sayfa değişimi**.
- Sonuç: kullanıcı doğru sırayı izlese bile iki sayfa arasında gidip geliyor; oturum içinde gözlenen kaybolma (satır 11) ve yanlış ön koşul uyarıları (satır 4) bunun belirtisi.
- Karar (kullanıcıdan): one page app. Şimdiki adımın çalışma alanı ortada, bitince sıradaki adıma yönlendirme, ilerleme şeridiyle geri dönüş, gerektiğinde ilgili adıma atlama. Three.js değil, sade arayüz (okunurluk, GPU çakışması, borç gerekçeleriyle). Taslak: `docs/superpowers/specs/akis-tek-sayfa-taslak.html`.

## Eski film (amat-6) sunucu günlüğünden geriye dönük kanıt
Silinmeden önceki oturumun istek satırları (zaman damgası yok, sıra korunuyor):
- `POST /story/sahne-zenginlestir` → **422 üç kez**, aralarında `plan-ice-aktar` 200 ve `plan-taslagi`/`ses-taslagi` 200. Yani "Sahne ayrıntılarını yaz" düğmesine en az üç kez basılmış ve her seferinde kimlik ön koşulu yüzünden reddedilmiş.
- `POST /story/plan-ice-aktar` 200 en az dört kez (önizleme ve yazma ayrımı günlükten anlaşılmıyor): aynı işlem tekrarlanıyor.
- Bu, daha önce koddan bulduğumuz iki kopukluğu (kimlik ön koşulunun tıklanınca söylenmesi; plan aktarma önizleme çıkmazı) gerçek kullanımla doğruluyor. Tür: `HATA`/`BELIRSIZ`, önem 3.

## Özet ve öneri
- (oturum sonunda doldurulur)

## Dilim 2 kabul turu (denetleyici, salt okunur gezinme)
Tarih: 2026-12-01 · Yöntem: stüdyo yeniden başlatıldı (iş yoktu), yeni sekmede `#/film/amat-7/akis2`, 8 adım gezildi. Hiçbir kayıt, onay ya da üretim yapılmadı; kaydet/onay davranışları birim testleriyle doğrulandı, canlıda yalnız görünüm denetlendi.

| Ölçüt | Sonuç | Kanıt |
|---|---|---|
| (a) Adımlar arası sayfa değişimi 0 | Geçti: 8 adımın hepsi `#/film/amat-7/akis2` içinde; Temel, Ton ve stil, Kadro ve mekânlar, Senaryo, Önizleme ve kilit, Kapılar gezildi, adres değişmedi | ekran görüntüleri |
| Menü durumları | Geçti: 5 adım yapıldı (yeşil şerit), Senaryo kırmızı "sizden bekleniyor", 2 adım "sırada" | ekran görüntüsü |
| (b) Gözlem 4: Senaryo yanlış sinopsis uyarısı | Geçti (Dilim 0): plan listesi girdisinde Senaryo adımında "Sahne ayrıntılarını yaz" ve sahne kartları açık, sinopsis ön koşulu yok | Senaryo adımı |
| (b) Gözlem 11: "sahnelerden sonra kayboldum" | Geçti: kullanıcı başka sayfaya taşınmıyor; sıradaki adım kırmızı, "Şimdi · adım 6/8" ve alt çubukta "İleri / Şimdiki adıma dön" | Senaryo adımı |
| (b) Gözlem 2: kayıt görünmüyor | Kısmen: Anlatım kaydı için Dilim 0 durum satırı gömülü formda; canlı kayıt yapılmadığı için gözle doğrulanmadı | birim test |
| (b) Gözlem 6-7: GPU meşgul / Ton ve stil boş | Birim testle: 409 iletisi kim/süre/otomatik yeniden denenmez bilgisini taşıyor; canlı GPU çakışması üretilmedi | test |
| (b) Gözlem 9: onay = ilerleme anahtarı | Geçti: Ton ve stil ve Senaryo adımlarında "Neyi onaylıyorsunuz" özeti, görünür not alanı ve "Not yok: onay notsuz kaydedilir." uyarısı | Senaryo ve Ton ve stil ekranı |
| (d) Kayıt sonrası görünür geri bildirim | Birim testle (BriefForm durum satırı, onay kutusu, "Sıradaki adıma geçildi" iletisi) | testler |
| (e) Boş onay açıkça işaretli | Geçti: "Not yok" uyarısı notsuz onayda görünür | ekran görüntüsü |
| Sert kapı | Geçti: Kapılar adımında kilit açma sunulmuyor | Kapılar ekranı |

Açık notlar: (1) Senaryo adımında onay kutusu, sahne ayrıntıları yazılmadan da "Onayla" gösteriyor ("17/17 sahnenin ayrıntısı yok" özeti yanında); sunucu bunu engellemiyor, yalnız görünürlük sağlandı. (2) Pilot GPU tutmuyorsa 5 sn yenileme çalışmaz; odak ve eylem sonrası okuma çalışır. (3) Kabul ölçütü (c) 5 saniye testi Hazar'ın gözüyle yapılacak.

## Dilim 3 kabul turu, Adım 1 (denetleyici, salt okunur)
Tarih: 2026-12-01 · Yöntem: `npm run build` sonrası canlı sunucu `dist` dosyalarını doğrudan sunuyor; sunucu yeniden BAŞLATILMADI (Hazar aynı anda başka filmlerde çalışıyordu), bu yüzden arka uç `sonraki_ekran` alanını henüz taşımıyor. Yeni sekmede `demo-10sn` ile gezildi, `localStorage` tercihi sonunda silinerek (varsayılan yeni) geri alındı.

| Ölçüt | Sonuç | Kanıt |
|---|---|---|
| Aşamasız adres `#/film/<slug>` yeni sayfayı açar | Geçti: `demo-10sn` için tek sayfa Akış açıldı, "tüm adımlar tamam", 8 adım yeşil, adres değişmedi | ekran görüntüsü |
| Üretim ekranları menüsü | Geçti: "Üretim ekranları" tıklanınca 8 bağlantı (Niyet & Storyboard … Lisans) açıldı, adım menüsünün üstünde, kesilmeden; `#/film/demo-10sn/storyboard` bağlantısı doğrulandı | ekran görüntüsü, bağlantı |
| "Eski görünüm" tercihi yazar, aşamasız adres eskiyi açar | Geçti: tıklama sonrası `filmfactory.akisGorunum = eski`, aşamasız adres eski Akış sayfasını (Hepsi tamam, "Niyet ve storyboard →") açtı; eski sayfada "Yeni görünüm" bağlantısı var | tarayıcı durumu |
| Tercih temizlenince varsayılan yeni | Geçti: değer silindi (`null`), tercih yokken yeni sayfa varsayılan | tarayıcı durumu |
| Rehber bitince alt çubukta "Niyet ve storyboard →" | **Doğrulanamadı canlıda**: arka uç yeniden başlatılmadığı için `sonraki_ekran` gelmiyor, alt çubukta yalnız "Geri" göründü; birim testle doğrulandı. Sunucu yeniden başlatılınca tekrar bakılacak | ekran görüntüsü |
| Açıkça yazılmış `#/film/<slug>/akis` | Birim testle (tercihten bağımsız); canlıda yalnız "Eski görünüm" yolu denendi | test |
