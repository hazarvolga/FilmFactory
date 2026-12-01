# Akış yeniden kurgusu: tek sayfa, doğrusal, odaklı akış

Tarih: 2026-12-01 · Durum: ONAY BEKLİYOR · Kapsam: proje (dilimli) · Geri dönüş: `restore/2026-12-01-akis-yeniden-kurgu-oncesi`
Yerine geçtiği belge: `2026-12-01-akis-durum-modeli-design.md` (yalnız durum modeli, paralel sayfa; bu belgeyle birleştirildi)
Görsel taslak (kabul edilen yerleşim): `docs/superpowers/specs/akis-tek-sayfa-taslak.html`
Gözlem kanıtı: `docs/superpowers/ux-gozlem-amat-7.md`

## 1. Niyet ve neden
Kullanıcı (Hazar, hikâye anlatıcısı) mevcut arayüzde rahat ilerleyemiyor. Sıfırdan film (amat-7) izlenerek bulunanlar:
- **Zikzak:** Rehber (`workflow.json`) doğrusal ama adımların ekranları değil. 8 adımda 6 kez Brief ve Görsel dünya sayfaları arasında gidip geliniyor (Temel→Anlatım Brief; Ton Görsel dünya; Sahneler Brief; Kadro Görsel dünya; Senaryo Brief; Önizleme Görsel dünya; Kapılar Brief). Kullanıcı: "bunun linear bir süreç olması gerek".
- **Kaybolma:** "Plan ve sahneleri oluştur"dan sonra başka sayfaya atılıyor; bildirim ("Senaryo sekmesinde okuyup onaylayın") rehberle ("önce Sahne ayrıntılarını yaz") çelişiyor.
- **Yanlış ön koşul:** Senaryo sekmesi plan listesi filmde bile "önce sinopsisi onaylayın" diyor (backend doğrudan yolda aramıyor, arayüz girdi türüne bakmıyor). "Sahne ayrıntılarını yaz" kimlik ön koşulunu tıkladıktan sonra söylüyor.
- **Geri bildirim eksikliği:** Anlatım kaydı 8 kez başarılı (200) ama ekranda görünür onay yok; kullanıcı "kayıt edemiyorum" sanıyor.
- **Onay = ilerleme anahtarı:** Ton ve stil onayı "bir sonraki adıma geçmek için" boş notla verilmiş.
- **Durum sözlüğü:** Üç ayrı model var (komut hattı 0–10, GUI 10 sekme, rehber 8 adım) ve sıraları tutmuyor.

## 2. Hedefler
- **Doğrusal tek sayfa uygulaması:** Karar/iş gerektiren adım önde; iş o adımın içinde (gerçek araçla) yapılır; bitince sıradaki adıma yönlendirilir; gerektiğinde ilgili adıma atlanır, geri dönülür.
- Sayfa değişimi sıfır: bir film için adımlar arası gezinmede uygulama içinde sayfa/rota değişmez.
- Her an "neredeyim, sırada ne var, neye bağlı" okunur.
- Sıra rehberin (`workflow.json`) sırasıdır; yeni sıra icat edilmez.

## 3. Hedef dışı
- Three.js/3B arayüz (gerekçe: metin ağırlıklı iş, okunurluk, GPU çakışması, teknik borç).
- İlk sürümde rehberin 8 adımından sonrası (Çekim, Dailies, Kurgu, Miks, 4K Master, Lisans raporu): mevcut ekranlar olduğu gibi kalır (bkz. Açık kararlar).
- Müzik modu anahtarı (Music-First / Picture-First) ve Look bible'ı ayrı adım yapmak: sonraki sürüm.
- Pilotun (`oto.py`) iç sırası ve onay yazma yolları.

## 4. Kaçınılacaklar (yapılırsa başarısızlık)
- Yeni, dördüncü bir sıra/sayaç üretmek: sıra ve "şimdi" rehberden okunur.
- Eskimişliği tahmin etmek: gerçek sinyal yoksa durum "güncel" demez (fail-closed).
- Onayı gizlemek ya da uydurmak: değişen kaydın onayı "eskimiş" görünür, silinmez, yeniden yönetmen sözüyle verilir. Ajan onay uydurmaz.
- Sıra kilidini sert kapıların (bölge, H3 lisans kabulü, GPU onayı) önüne geçirmek: sıra kilidi yumuşaktır, kapılar açılamaz.
- Mevcut ekranları bozmak; iki sayfayı kalıcı olarak bakımda tutmak.

## 5. Kullanıcı kararları (kabul edilmiş, değiştirilmez)
- **Yön:** one page app; sıradaki karar adımı önüme gelsin; gerekirse ilgili adıma geçerim; bir adıma atlayınca akış beni sıradaki adıma yönlendirir ama geri dönebileceğim bir yapı olur.
- **Sıra:** doğrusal, varsayılan sıralı; kullanıcı isterse kilidi açabilir (tek adım ya da tüm sıra).
- **Görünüm:** flat, minimal, modern; sekmeli yapılar; compact yoğunluk; yuvarlak (rounded) buton yok; okunurluk öncelikli; **kenar çubuğu yok, üst menü**; içerik ekranın tamamını kullanır (ortada küçük kutu yok).
- **Üst menü (adım menüsü):** 8 adım yatay; yapılan adımda yazı ve ikon yok, alt şerit **yeşil**; sizden beklenen adımın alt şeridi **kırmızı**; sırada olanlar soluk "⊘ sırada"; seçili adım arka plan ve kalın yazıyla ayırt edilir (alt çizgi durum rengini taşır).
- **Başlık satırı:** üst menünün hemen altında, tek satır, üç sütun, soldan sağa: **adım adı · açıklama · "Şimdi · adım n/8"** (durum etiketi en sağda).

## 6. Yerleşim (kabul edilen taslağa göre)
Tam ekran, dikey kayma yalnız çalışma alanında:
1. **Üst çubuk (ince):** film adı, "şimdiki adım", "Sırayı aç" kutusu, "Eski görünüm" bağlantısı.
2. **Adım menüsü:** 8 adım, yatay sekmeler.
3. **Başlık satırı:** adım adı, açıklama, durum ve adım numarası.
4. **Çalışma alanı (tam genişlik):** en üstte "bağlı olduğu adımlar / buna bağlı" tek satırı (her biri "Git" bağlantılı), sonra bilgilendirme şeridi (sıra kilidi, eskimiş, yapıldı), sonra adımın gerçek aracı.
5. **Alt eylem çubuğu (tam genişlik, sabit):** solda "← Geri: …" ve "Bu adımı düzenle"; sağda "Şimdiki adıma dön: …" ve tek ana düğme ("Kaydet ve devam: …" ya da "Onayla ve devam: …").
Dar ekranda (<980 px) menü yatay kayar; başlık satırı alt alta iner.

## 7. Durum modeli
Menüde dört durum görünür (ayrıntı panelde):
| Durum | Anlamı | Menüde |
|---|---|---|
| yapıldı | çıktı var ve geçerli (onay gereken adımda yönetmen onayı geçerli) | yeşil alt şerit, ikon/yazı yok |
| sizden bekleniyor | rehberin "şimdi" adımı (ilk bitmemiş) | kırmızı alt şerit, "sizden bekleniyor" |
| eskimiş | çıktı var ama dayandığı üst adım/dosya sonradan değişti | ▲ + "eskimiş" (şerit rengi: bkz. Açık kararlar) |
| sırada | rehberde "şimdi"den sonra gelen | ⊘ + "sırada", soluk |
**Tek "şimdi" kuralı:** "şimdi" = sırada **yapıldı olmayan ilk adım** (eskimiş adımlar yapıldı sayılmaz). Şimdi adımı her zaman kırmızı şerit taşır; şimdi olmayan eskimiş adımlar turuncu şerit alır. Tamamlanmış bir adım düzenlenirse o adım şimdi olur (sırada ilk yapıldı-olmayan o olduğu için), ona bağlı sinyalli adımlar eskimiş olur. Düzenleme bitip devam edilince şimdi sıradaki ilk eskimiş adıma geçer (gözden geçirme); eskimişler bitince şimdi kaldığı adıma döner. "Şimdiki adıma dön" her an "şimdi"nin gösterdiği adıma götürür (taslakta doğrulandı: aynı anda tek kırmızı adım).
**Adım eşlemesi (bugünkü kodda `_akis._olc` zaten üretir; yeni sayfa bunu okur, yeniden hesaplamaz):**
| Adım (workflow.json kimliği) | "yapıldı" sinyali | Onay gerektirir mi | "eskimiş" sinyali (bugün var olan) |
|---|---|---|---|
| Temel bilgiler (`temel`) | brief zorunlu alanlar dolu (`_temel`) | hayır | yok (yalnız başka adımların "temele bağlı" bayrağı bunu etkiler) |
| Anlatım (`anlatim`) | anlatım metni var | hayır | yok |
| Ton ve stil (`gorsel_kurallar`) | `akis_onay.json` onay özeti güncel kurallarla eşleşir | **evet** (yönetmen) | "Kurallar onaydan sonra değişti" (özet uyuşmaz) |
| Sahneler (`sahneler`) | sahne listesi var (`senaryo.json`) | hayır | hikâye halkası bayat (`hikaye.json`: anlatım değişti) |
| Kadro ve mekânlar (`kimlikler`) | en az bir kayıtlı kimlik (`continuity.json`) | hayır (kabul = kayıt) | yok |
| Senaryo (`senaryo`) | `senaryo.durum == onayli` (yönetmen sözü) | **evet** | `bayat` (sinopsis/anlatım değişti) |
| Önizleme ve kilit (`gorsel_kimlik`) | tüm kimlikler kilitli (H3 planı yoksa otomatik tamam) | **evet** (kilit) | yok |
| Kapılar (`kapilar`) | bölge, lisans ve bütçe kapıları | **evet** (H3 lisansı yalnız kullanıcı) | yok |
Bugün kodda iki eskimişlik biçimi var: (a) "temele bağlı" adımlar için brief temeli değişince `bayat` bayrağı, (b) onay adımlarında kayıtlı özet uyuşmazlığı ("yeniden onaylayın"). Diğer adımlar için sinyal yoktur; bunlarda **eskimiş iddia edilmez** (güncel de denmez, iddia hiç gösterilmez). Eskimişliği genişletmek (ör. kimlik değişince Senaryo) yeni bir bağlılık grafiği ister:
- **Bağlılık grafiği tek veri kaynağıdır:** `workflow.json` adımlarına `bagli_oldugu` alanı eklenir (başlangıç: Anlatım←Temel; Ton ve stil←Anlatım; Sahneler←Anlatım; Kadro←Anlatım, Ton; Senaryo←Sahneler, Kadro; Önizleme ve kilit←Ton, Kadro, Senaryo; Kapılar←Senaryo, Önizleme ve kilit). Menü, bağlam satırı ve eskimişlik yayılımı buradan okunur. Bir değişiklik yalnızca **sinyali olan** adımları eskimişe çevirir.

## 8. Davranış kuralları
- **Sıra kaynağı:** `workflow.json` + `_akis.py` (`yapildi | simdi | kilitli`). Yeni sayfa bunu okur, kendi sırasını hesaplamaz.
- **Yumuşak sıra kilidi:** "sırada" adım görülebilir, işlem yapılamaz; kullanıcı kilidi "Bu adımın kilidini aç" (tek adım) ya da "Sırayı aç" (hepsi) ile açar; açılış **gerekçesiyle kayda** yazılır (mevcut `--kapi-atla` ilkesi gibi). Kilit açık adımda eskimişlik uyarıları görünür kalır.
  - **Arayüz kilidi sunucu kurallarını geçersiz kılmaz:** sunucunun kendi ön koşulları (ör. kimlik yokken `sahne-zenginlestir` 422 verir) olduğu gibi çalışır; kilit açıkken sunucu reddederse sebep adım panelinde, ilgili adıma "Git" bağlantısıyla gösterilir.
  - **Kayıt yeri (benim kararım):** `00_brief/akis_kilit.json` (film başına, adım başına: gerekçe, zaman); adım yapıldı olunca ya da "Kilidi geri kapat" ile silinir. `_akis.py` değişmez; yeni modül bunu okur.
- **Sert kapılar:** bölge, H3 lisans kabulü, GPU onayı sıra kilidiyle açılamaz.
- **Onay ekranı:** neyi onayladığınız özetlenir; not kutusu görünür; not boşsa "not yok" uyarısı. Onay adımlarının notu zorunlu mu: bkz. Açık kararlar.
- **Geri bildirim:** her kayıt görünür bir onay verir ("Kaydedildi 06:46"); engelli kontrol nedenini ve gideceği yeri söyler; tıklandıktan sonra çıkan ön koşul hatası olmaz.
- **Girdi türü bilinçli:** plan listesi/tam senaryo filmde sinopsis ön koşulu gösterilmez.
- **Canlılık (benim kararım):** sayfa durumu kendi eylemlerinden sonra, pencereye dönüldüğünde ve bir iş (pilot, model) çalışırken 5 sn'de bir yeniden okur. Kullanıcının kaydedilmemiş form girdisi hiçbir yeniden okumayla ezilmez; arka planda durum değiştiyse çalışma alanının üstünde "Durum değişti, yenile" şeridi çıkar.
- **Bağlı adım geçişi:** "Git" ile başka adıma geçilir; "Şimdiki adıma dön" geri getirir; yarım kalan form durumu korunur.

## 9. Mimari
- **Yeni rota** (mevcut `FilmWorkspace`'in yanında), eski ekranlar yerinde. Adım içerikleri mevcut bileşenlerin yeniden kullanımıdır, yeniden yazım değil: Temel bilgiler (`BriefView`/temel), Anlatım ve Hikâye (`StoryPanel`, `PlanIceAktar`), Ton ve stil, Kadro ve mekânlar (cast), Senaryo (`ScenarioTab`, `SahneZenginlestir`), Önizleme ve kilit (`LookDnaPanel`, kimlik önizlemeleri), Kapılar (lisans paneli).
- **Sunucu:** yeni salt okunur uç (`GET /api/projects/{slug}/akis-sayfa`): rehber durumu + yukarıdaki sinyallerden adım durumu, neden, bağlılıklar. Durum mantığı saf Python modülde (testli); arayüz yalnız çizer. Mevcut uçlara dokunulmaz. Yazan eylemler (kaydet, onayla, kilit aç) mevcut uçları kullanır; yalnız "kilit açma gerekçesi" için küçük bir yazma ucu eklenir.
- **Maliyet:** durum hesabı dosya içeriği özetleri kullanır; `(boyut, değişiklik zamanı)` anahtarlı önbellek şarttır (büyük filmlerde her istekte özet hesaplamak yavaştır; ölçülmedi).
- **Erişilebilirlik:** menü sekmeleri `tablist`, ok tuşları (roving tabindex), odak halkası, durum yalnız renkle değil yazıyla/şekille, ekran okuyucu etiketleri ("Anlatım, yapıldı").
- **Geçiş (benim kararım):** 1.–2. dilimde yeni sayfa isteğe bağlıdır ("Yeni görünüm" bağlantısı); 3. dilim bitince film açılışında varsayılan olur, "Eski görünüm" çıkış yolu kalır. Yeni sayfa eskinin yerine geçecek şekilde tasarlanır; iki sayfa kalıcı olmaz. Eski sayfanın kaldırılma ölçütü: Açık kararlar.

## 10. Yaklaşımlar
- **A. Yeni rota + yeniden kullanılan bileşenler (SEÇİLEN, önerilen):** Mevcut ekranlar korunur, borç yok; adım içerikleri mevcut bileşenlerle çalışır. Risk: bileşenlerin kendi sayfa bağımlılıkları (rota hedefleri, `onGoContinuity` gibi geri çağrılar) tek sayfa kabuğuna uyarlanmalı.
- **B. Mevcut sayfayı yerinde dönüştürmek:** "mevcut sayfayı koru" kararıyla çelişir, riskli, geri dönüşü zor. Elendi.
- **C. Three.js/3B sahne:** metin işine uygun değil, GPU çakışması, borç. Elendi; isteğe bağlı küçük bir "film şeridi" ilerleme göstergesi ileride ayrı deney olarak değerlendirilebilir.

## 11. Dilimler (küçükten büyüğe; her biri tek commit, testli, kullanıcıya gösterilir)
0. **Çıkmaz düzeltmeleri (mevcut ekranlarda):** plan aktarma çıkmazı, kimlik ön koşulu tıklamadan önce açıklanır, Senaryo sekmesi sinopsis uyarısı girdi türüne göre, mesajdaki ekran adı, Anlatım kaydı için görünür geri bildirim. Anında değer, yeni sayfadan bağımsız.
1. **Kabuk ve durum ucu:** yeni rota, üst menü, başlık satırı, alt eylem çubuğu, durum ucu ve önbellek; adım içeriği yer tutucu ("eski ekranı aç").
2. **Adım içerikleri, tek tek:** Temel, Anlatım, Ton ve stil, Sahneler, Kadro ve mekânlar, Senaryo, Önizleme ve kilit, Kapılar (sırayla, her biri ayrı dilim).
3. **Eskimiş + sıra kilidi açma + geri dönüş davranışı** (gerekçe kaydı dahil) ve onay ekranı.
4. **Sonrası:** müzik modu anahtarı, Look bible adımı, Çekim ve sonrası adımları (ayrı tasarım belgesi).

## 12. Doğrulama ve kabul
- Birim: durum modülü (4 durum, eskimişlik, fail-closed, kilit açma), uç salt okunur (dosya değişmez), önbellek.
- Arayüz: vitest bileşen testleri; klavye gezintisi; dar ekran.
- Canlı GUI: amat-7 türü sıfırdan film (plan listesi) ve `demo-10sn` ile uçtan uca.
- **Kabul ölçütleri:** (a) amat-7 türü akışta adımlar arası sayfa değişimi 0; (b) `ux-gozlem-amat-7.md` tablosundaki 1–11 numaralı takılmalar kapanmış (düzeltme ya da sayfada çözüm); (c) 5 saniye testi: ekrana ilk bakışta "şimdi ne yapacağım" cevaplanıyor; (d) kayıt sonrası görünür geri bildirim; (e) "geçmek için" boş onay ekranda açıkça işaretli.

## 13. Açık kararlar (Hazar'a ait)
1. **İlk sürüm kapsamı:** Rehberin 8 adımı (Kapılar'a kadar) mı, yoksa Çekim ve sonrası da mı? Önerim: 8 adım, sonrası ayrı belge.
2. **Eskimiş adımın alt şerit rengi:** önerim turuncu (şimdi olmayan eskimiş adımlar turuncu, şimdi adımı kırmızı; bkz. §7).
3. **Onay notu:** yönetmen kararı adımlarında (Ton ve stil, Senaryo, Önizleme ve kilit, Kapılar) not zorunlu mu, yoksa boşsa açık uyarıyla geçilebilir mi? Önerim: geçilebilir ama kayıtta "not yok" görünür.
4. **Eski sayfanın akıbeti:** hangi ölçütte kaldırılır? Önerim: 2. dilimin tüm adımları ve kabul ölçütleri geçince.

## 14. Builder'a bırakılanlar
Renk tonları ve tipografi (kontrast kurallarına uyarak), bileşen sınırları, uç yanıt şeması, önbellek biçimi, animasyonların ayrıntısı (hareket azaltma tercihine uyarak).

## 15. Bağımsız okuma (builder check) sonucu
Belgeyi bağlamı görmeyen bir okuyucu inceledi; altı soru çıktı. Hepsi bu belgeye işlendi: adım-sinyal eşlemesi ve bağlılık grafiği kaynağı (§7), "yapıldı" tanımı ve hangi adımların onay gerektirdiği (§7 tablo), tek "şimdi" kuralı (§7), sıra kilidi ve sunucu ilişkisi ile kayıt yeri (§8), canlılık (§8), yeni rotanın varsayılan olma zamanı (§9). Okuyucu dört açık kararda önerilen cevapları kabul edilebilir buldu. Hazar'a yeni soru kalmadı; benim kararlarım belgede "(benim kararım)" ile işaretli.
