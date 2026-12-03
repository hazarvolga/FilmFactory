# Karar Odası: Cinema Studio Hub kalitesine taşıma (tasarım)

Tarih: 2026-12-03. Dal: `claude/karar-kuyrugu-yeni-on-yuz`. Durum: onay bekliyor. `main`e alma bu işin kapsamında değil.
İlgili: `docs/superpowers/audits/2026-12-03-karar-odasi-ui-gap-raporu.md` (bulgular ve EK bölümü), `docs/superpowers/plans/2026-12-03-karar-odasi-parite.md` (işlev paritesi, tamamlandı).
Referans görseller: `FilmFactory/HUB/*.png` (14 dosya, Hazar'ın konsept tasarımları; koda bağlı değil).

## 1. Niyet ve neden

Karar Odası işlevce eski Studio ile eşitlendi (EKSİK/DOĞRULA satırı yok). Ama görünüm ve etkileşim bir form paneli gibi: 1000–2500 px uzunluğunda kart yığınları, çift kontroller, 17 açılır liste, Proje özeti yok. Hazar'ın istediği, `HUB/` görsellerindeki sinema stüdyosu kalitesine ulaşmak. "Birebir kopya" aranmıyor; çıta kalite: sade, tek bakışta okunur, karar odağı net, sinematik.

Başarı, yönetmenin her ekranda "şimdi ne karar vereceğim" sorusunun cevabını ilk bakışta görmesi ve ağır işlerin (kare, video, ses) merkezde, küçük resimli ve izlenebilir durmasıdır.

## 2. Hedefler, hedef olmayanlar, kaçınılacaklar

**Hedefler**
- Her ekran kendi `HUB/` görselinin düzenini izler (tek ortak şablon dayatılmaz).
- Her ekran tek bir viewport'a sığar; uzun kaydırma yok.
- Her eylem tek yerde bulunur (bugünkü çift kontroller kalkar).
- Proje özeti film açılınca ilk ekrandır; "Kararlar" ve "İş kuyruğu" sekmeleri vardır.
- Görselde olmayan hiçbir işlev kaybolmaz; ilgili ekranın sağ panelinde "Gelişmiş" sekmesinde durur.

**Hedef olmayanlar**
- `main`e alma, push.
- Görsellerdeki arka ucu olmayan özellikleri bu işte yazmak (bkz. §6 "sonra").
- Pano / Projeler / Kurulum sayfalarının işlevsel değişikliği (yalnız görsel dil hizası, §5 son aşama).
- Yeni film üretim mantığı, GPU işleri, model değişiklikleri.

**Kaçınılacaklar (anti-goal)**
- Eski bileşenleri baştan yazmak; çalışan mimari korunur, yeniden yerleştirilir.
- Tahminle tasarlanmış, görselde karşılığı olmayan yeni arayüz öğeleri.
- İşlev kırpmak ("hiçbir kart eksik olmasın" kuralı bozulamaz).
- Görsellerdeki konsept ögeleri (KinoGen 2.1, 5.1, HDR Rec. 2020) gerçekmiş gibi sunmak.

## 3. Kısıtlar

- Ön yüz: React + Vite + Vitest + tsc, `gui/frontend`; Karar Odası `src/karar/` altında, ayrı giriş `karar.html` / `vite.karar.config.ts`. Eski Studio bileşenleri `src/components/`, `src/pages/`.
- Eski bileşenler `<EskiUyum>` (`src/karar/eskiUyum.tsx`, `@scope (.eski-uyum)`) içinde kullanılır; eski bileşenlere yalnız **isteğe bağlı** prop eklenir. Kararlı `notify` (useCallback + ref) zorunludur.
- Mevcut testler (1278) geçmeli; çift kontrol kalkarken testler `within(region)` ile uyarlanır.
- Her ekran: kırmızı test → uygulama → tam vitest + `npx tsc -b --noEmit` → 5178'de **yeni sekmede** gözle doğrulama → ayrı commit → parite belgesine işleme.
- Hazar'ın açık 5178 sekmelerine tıklanmaz; canlı sunucu 8742 dokunulmaz, `npm run build` ve 8742 yeniden başlatma yok. Doğrulama izole 8747 kökünde.
- GPU yoğun işler (çekim, 4K) Hazar'ın açık onayı olmadan çalıştırılmaz.
- Seçenek alanları: **6 ve altı seçenek çip** (radiogroup, "pick" çipi), uzun veya açık uçlu listeler (hedef konum, film seçici, uzun model listeleri) açılır liste.
- CLAUDE.md: Türkçe arayüz metni, anti-slop, uzun tire yok, gizli bilgi koda girmez.

## 4. Yaklaşımlar

Üç yol değerlendirildi:
- **A. Tek seferde hepsini yeniden yaz:** tutarlı ama dev tek değişiklik, 1278 testin hepsini birden kırar, doğrulaması çok zor. Elendi.
- **B. Ortak iskelet önce, sonra ekran ekran (seçildi, Hazar onayladı):** çalışan ve testli uygulama her adımda; ara dönemde karışık görünüm olur, ama Karar Odası henüz `main`de olmadığı için kullanıcıya ulaşmaz.
- **C. Yan yana ikinci `hub.html`:** eskisi bozulmaz ama iki arayüzü taşımak ve test kopyalamak gereksiz yük. Elendi.

Seçim gerekçesi: B, A'nın riskini ve C'nin ikiletme maliyetini taşımaz.

## 5. Tasarım kararları (Hazar'ın verdikleri)

1. **Ekran başına HUB düzeni.** Önizleme merkezde yalnız: Storyboard, Animatik, Çekim, Dailies, Kurgu, Skor ve ses, Master. Başlangıç, Hikâye, Teslim, Proje özeti, Pano, Projeler, Kurulum görsellerindeki form/metin/liste düzenini izler.
2. **"Gelişmiş" = sağ panelde sekme** (seçenek B): sağ panelde `Ayrıntı | Gelişmiş`. Görselde olmayan her kontrol/kart (Hareket Analizi, An Havuzu, Kinetik Fragman, Kaba Kurgu + EDL/FCPXML, pickup, yedek üretim yolları, eski kart kümeleri) ilgili ekranın Gelişmiş sekmesine taşınır. Hiçbiri silinmez.
3. **Seçenek alanları:** ≤6 seçenek çip, uzun liste açılır liste (bkz. §3).
4. **Üst şerit sabit:** solda "Cinema Studio Hub" + film seçici, ortada 10 adım (`Başlangıç … Teslim`), sağda "N iş sırada" sayacı (tıklanınca Proje özeti > İş kuyruğu). Dailies görselindeki gruplu şerit (Geliştirme / Ön prodüksiyon / Çekim / Dailies / Kurgu / Post) uygulanmaz.
5. **Proje özeti** film açılınca ilk ekran. İçerik: Üretim akışı (Hazırlık / Prodüksiyon / Post ve teslim), Ön prodüksiyon kilidi ve Görüntü kilidi durumu, "Karar bekleyenler" (bugünkü karar günlüğü + pilotun bekleyen kararları), "İş kuyruğu" (Çekim kuyruğu + sistem işleri), "Son çıktı" şeridi. Sekmeler: `Proje özeti | Kararlar | İş kuyruğu`. Sağ üstteki "Uyarılar ve karar günlüğü" düğmesi ve pilot kontrolü bu sekmelere taşınır. Başlangıç, özetten tek tıkla açılır ve brief eksikken öne çıkarılır.
6. **Arka uç dağılımı:**
   - *Bağla:* Take A/B/C yan yana karşılaştırma (arayüz işi, veri `/dailies` takes), "Ek çekim (B-roll)" durumu (pickup kuyruğundan türetilir), gerçek motor listesi (bizim motorlar çıkar, "KinoGen 2.1" örnek isimdir), "Yeniden çekim iste" (RED oyu + kurtarma planı tek düğmede), Proje özeti verisi (mevcut uçlar istemcide birleştirilir: `/adimlar`, `/kararlar`, `/uretim-durum`, `/pilot`, `/queue`, `/dailies`).
   - *Sonra:* kanal bazlı dalga formu (müzik şimdi, Diyalog/Efekt/Ortam yer tutucu), canlı VU ve fader (şimdilik `/audio/measure` LUFS sonucu), künye ve "Teslim paketini hazırla" (Teslim'de yeri ayrılır, düğme devre dışı + açıklama).
   - *Çıkar:* 5.1 ses ve HDR Rec. 2020 ifadeleri; yerine gerçek çıktımız (stereo, Rec.709) yazılır.

## 6. Uygulama aşamaları (Yaklaşım B)

Her aşama ayrı commit; aşama sonunda tam test, tsc ve 5178 gözle doğrulama.

1. **Görsel temel ve ortak iskelet.** `src/karar/tema.css` içindeki renk (koyu yüzey + tek amber vurgu), tipografi (büyük başlık, nefes alan boşluk), rozet (Hazır/Seçili/Bekliyor), ilerleme çubuğu, ana eylem düğmesi ve çip dili HUB görsellerine göre toplanır. Ortak yerleşim bileşenleri: üç kolon (`sol liste | orta tuval | sağ panel`), sağ panel `Ayrıntı | Gelişmiş` sekmesi, yer tutucu çerçeve (içerik yokken aynı boyut + tek eylem).
2. **Üst şerit ve Proje özeti** (§5.4, §5.5), "Kararlar" ve "İş kuyruğu" sekmeleri; karar günlüğü ve pilot taşınır.
3. **Ekranlar, HUB'dan en uzaktan başlayarak:** Storyboard, Çekim, Dailies, Animatik, Skor ve ses, Master, Teslim; sonra Başlangıç ve Hikâye; en son Kurgu cilası (en yakın ekran). Her ekranda: görsel düzeni kur, eski kartları Gelişmiş sekmesine taşı, çift kontrolleri tek yere indir, ≤6 seçenekli alanları çipe çevir.
4. **Arka uç bağları** (§5.6 "bağla"), ilgili ekranla birlikte.
5. **Pano, Projeler, Kurulum** görsel dil hizası (işlev değişmez).

Aşama 3 ekran başına bağımsız bir iştir; sırası ve parçalanması uygulama planında (writing-plans) netleşir.

## 7. Doğrulama ve bitti ölçütü

- Her ekran: tam vitest geçer, `npx tsc -b --noEmit` temiz, 5178'de yeni sekmede 1440x900'de tek viewport'a sığar (kaydırma çubuğu yok veya yalnız listelerde), konsolda hata yok, ekran görüntüsü `HUB/` görseliyle yan yana karşılaştırılır.
- Çift kontrol sayımı (GAP raporundaki DOM sayımı betiği) tekrar çalıştırılır; tekrar eden etiket kalmaz (Gelişmiş sekmesi hariç, orada tek kez).
- Açılır liste sayısı: yalnız uzun/açık uçlu listeler kalır; ≤6 seçenekli alanlar çip.
- Parite belgesindeki hiçbir VAR satırı geriye düşmez (Gelişmiş sekmesinde erişilebilir kalır).
- İzole 8747 kökünde veri yazan uçlar (Dailies kararı, Kurgu kaydet) yeni düzende tekrar canlı doğrulanır; GPU uçları yalnız Hazar onayıyla.

## 8. Yapıcıya bırakılanlar

- Sol liste, tuval, sağ panel oranları ve duyarlı davranış (dar ekranda kolonların istiflenmesi).
- Küçük resim üretimi için mevcut medya uçlarının (keyframe, take, kare) kullanımı; ek uç gerekiyorsa isteğe bağlı küçük çıkarım.
- Gelişmiş sekmesinde bölüm başlıkları ve sırası (mevcut kart başlıkları korunur).
- Sekans gruplaması (Animatik sol liste) veriden türetilir.
- Yer tutucu çerçevelerin metni (Türkçe, tek eylem).

## 9. Açık noktalar ve varsayımlar

- **Varsayım (builder kararı):** Proje özeti verisi için yeni bir arka uç ucu açılmaz; mevcut uçlar istemcide birleştirilir. Yük sorun olursa tek özet ucu önerilir.
- **Varsayım:** "N iş sırada" sayacı `/api/queue` sayımından gelir.
- **Hazar'a açık:** `HUB/` görselleri konsepttir; piksel düzeyinde kopya aranmaz, ama her ekranın ilk taslağı uygulamadan önce kısa bir görselle (mockup) teyit edilebilir.

## 10. Yapıcı kontrolünden gelen sorular ve yanıtlar

Bağımsız okuyucu 7 soru sordu. Aşağıdaki yanıtların "benim kararım" olarak işaretlenenleri Hazar'ın okuyup düzeltebileceği çağrılardır.

1. **Kurgu zaten ne içeriyor?** Belgede eksikti, düzeltildi. Kurgu'da çalışan çok kanallı zaman çizelgesi var (V2/V1, giriş/çıkış kare, geçiş, Böl/Sil/Geri Al, yakınlaştırma, Oynat; 5178'de gözle doğrulandı). Eksik olanlar: klip küçük resimli sol liste, önizleme videosu, "Kurgu vN" sürüm seçici ve A1/A2 ses kanalları. Sürüm seçici ve ses kanalları **sonra** (yer tutucu), klip listesi ve önizleme **bağla**. *(benim kararım, bulgu gerçek veriye dayanıyor)*
2. **Karar nasıl görünür?** Hazar'a soruldu (§11).
3. **Üst şerit.** Şerit bugün 10 adım: Başlangıç … Teslim (Look ve Kimlikler Hikâye'nin içinde birleşik, 5178'de sayıldı). Proje özeti şeridin **solunda ayrı bir ilk öğe** olarak durur ("Proje özeti"), `Kararlar | İş kuyruğu` onun sekmeleridir; 10 adımın sayısı değişmez. Mevcut ilerleme, "bayat" ve kilitli ("Önce X tamamlanmalı") durumları korunur, yalnız görsel dili HUB'a göre güncellenir. *(benim kararım)*
4. **Teslim/Master gerçek mi?** Yalnız bugünkü `TeslimEkrani`/`MasterEkrani` durumuna bağlı olanlar canlı gösterilir: master özeti, kalite kontrol listesi, lisans, altyazı, çıktı ayarı. Paket içeriği onay kutuları yalnız arka ucu olan kalemler için seçilebilir (Master, Altyazı, Lisans raporu); Künye ve "Teslim paketini hazırla" devre dışı + açıklamalı. Süs olan hiçbir kontrol gösterilmez. *(benim kararım)*
5. **Take medyası.** Dailies'te take videosu oynatılabilir bugün; küçük resim için video ilk karesi (poster) kullanılır, ek uç açılmaz. Küçük resmi olmayan plan/take için yer tutucu çerçeve her listede standarttır. "A/B karşılaştır" yan yana iki oynatıcıdır. *(benim kararım)*
6. **Testler.** Eski düzeni sabitleyen testler (çift kontrol, açılır liste sayısı) yeni düzene göre **yeniden yazılır**; sayı sabit tutulmaz ama davranış kapsamı düşmez: her silinen test yerine aynı davranışı yeni yerde doğrulayan test gelir ve işlev sayısı korunur. *(benim kararım)*
7. **Doğrulama ortamı.** `deneme-bosta` izole kökte (8747) kullanılır; dolu ekranlar için her aşamanın başında tohum adımı vardır: 1 take (ffmpeg testsrc), `take-log.csv`, 2 klipli `edit.json`, 1 cue (`music auto-plan`), birkaç plan ve kuyruk öğesi. Boş durum görünümleri ayrıca yer tutucu çerçeve olarak doğrulanır. 8747 ve 5178 başlatma komutları uygulama planında yazılır. *(benim kararım)*

## 11. Açık karar: bekleyen karar nasıl görünür (devam oturumunda Hazar'a sorulacak)

Bugün pilot "karar bekliyor" durumuna geçince tüm sahne `SecimKarari`/`OnayKarari`/`MasterKarari`/`SinopsisKarari` kartıyla değişiyor. HUB görsellerinde karar, çalışma ekranının sağ panelinde ("Yönetmen kararı", "Take B'yi kurguya al") duruyor.

**Önerim (henüz onaylanmadı):** bekleyen karar ilgili çalışma ekranını açar ve sağ panelin `Ayrıntı` sekmesinde karar kartı olarak görünür; Proje özeti'ndeki "Kararı aç" oraya götürür; "Kararlar" sekmesi bekleyen kararlar listesi + geçmiş günlüğüdür. Pilot durumları (`calisiyor`, `duraklatildi`, `hata`, `bosta`) üst şeritte rozet olarak, sahneyi kaplamadan görünür. Bu karar verilmeden Proje özeti ve Dailies/Master/Hikâye karar bölümleri planlanamaz; aşama 2 ve 3'ün başında netleşmelidir.
