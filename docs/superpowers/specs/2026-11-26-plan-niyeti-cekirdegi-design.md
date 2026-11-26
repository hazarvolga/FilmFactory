# Plan Niyeti Çekirdeği: Tasarım

**Tarih:** 2026-11-26 · **Durum:** onay bekliyor · **Kapsam:** beş parçalı yol haritasının 1. parçası
**Hedef sürüm:** sinema-studyo 2.6.0

Etiketler: **[Yönetmen]** Yönetmenin söylediği ya da seçtiği. **[Öneri]** tasarımcının kararı, itiraz edilebilir.
**[Ölçüldü]** bu oturumda ölçülen. **[Açık]** henüz karar verilmemiş.

## 1. Niyet ve neden

**[Yönetmen]** AMAT'ı yaparken tek bir sekansı pek çok kez tarif etmek zorunda kaldım. Sistemde sinema ve filmle
ilgili çok bilgi var; bu bilgi kullanılabilmeli ki kullanıcı aynı sekansı tekrar tekrar anlatmasın.

Üç somut örnek **[Yönetmen]**:

- `sc01_sh04`: "Ayaklardan başlayalım" dendi, çekim gövdeden başladı.
- `sc02_sh03`: Çekicin çiviye inişi için doğru pozisyon defalarca tarif edildi; darbeden sonraki çakma efekti konmadı.
- Savaş sekansı: en önemli an olan sondaki patlamayı kurgu kesti.

Tespit **[Öneri]**: Storyboard satırı tek bir fotoğrafı tarif ediyor. Üç sorun da zamanla ilgili: plan nerede başlar,
nerede biter, asıl an hangisi. Bu bilgi hiçbir dosyada tutulmuyor; çekim, ses ve kurgu onu birbirinden devralmıyor.
Çözümlerin bir kısmı `references/ogrenilenler.md` içinde yazılı (madde 13: başlangıç ve bitiş karesiyle çekim), ama
yeni bir planda kendiliğinden devreye girmiyor.

## 2. Hedefler

1. Yönetmen bir planı **bir kez**, kendi cümlesiyle yazar **[Yönetmen]**.
2. Sistem cümleyi bir **plan niyeti kartına** çevirir ve çekime tek saniye harcamadan gösterir.
3. Çekim, ses ve kurgu karta uyar; uymayan adım yönetmene haber verir.
4. Düzeltme "yalnızca şunu değiştir" biçimindedir; plan baştan anlatılmaz.
5. Onay üç basamaklıdır **[Yönetmen]**: durağan kareler → düşük çözünürlüklü hareket → yüksek çözünürlük.
6. Her şey yerelde çalışır; buluta para gitmez **[Yönetmen]**.

## 3. Hedef olmayanlar

- Arayüzün yeniden kurulması, açılış taraması, açık kaynağa hazırlık (2-5. parçalar; ayrı tasarımlar).
- AMAT, SECTOR 09 ve BIMMetraj: dokunulmaz, taşınmaz. Yeni katman yalnız 2.6.0 ile açılan filmde zorunludur.
- Senaryo yazımı, müzik, renk. Kart yalnız plan düzeyindedir.

## 4. Başarısızlık sayılacak durumlar

- Dil modeli çekim istemini kendi kafasından yazarsa (hata çekimde görünür, GPU harcanır).
- Kart yönetmenin söylemediği ayrıntıyla doldurulursa.
- Durağan planlar için de soru sorulursa (17 planın çoğu tek satırla çekilebilir).
- Yönetmen kartı onaylamadan GPU işi başlarsa.

## 5. Kısıtlar

- Tek hat: her şey `sinema.py` alt komutu; hat dışı betik yok.
- Bellek (48 GB): dil modeli ve H3 birlikte sığmaz. MLX-Serve aynı anda tek model tutar; boşaltma çağrısı var
  (`POST /v1/unload-model`) **[Ölçüldü]**. Akış iki evrelidir: yaz ve onayla, boşalt, çek.
- Kapı sözleşmesi (2.4.0): engelleyen kontroller `_kapi.py`, uyaranlar `_gramer.py`; çıkış kodu 3; `--dry-run`
  engellemez; `--kapi-atla "gerekçe"` kayda geçer.
- İstemler İngilizce, yönetmenin sözü ve kart Türkçe.
- Dosyalar 400 satırın altında; yeni bağımlılık yok.

## 6. Yaklaşımlar

| | Yaklaşım | Artı | Eksi |
|---|---|---|---|
| A | Yerel dil modeli (MLX-Serve) kartı doldurur | Tek başına çalışır, ücretsiz, hedef kitleye uyar | Belleği H3 ile paylaşamaz; Türkçe kalitesi sınırlı örnekle ölçüldü |
| B | Yapay zekâ asistanı (Claude Code vb.) doldurur | En iyi anlama, bellek harcamaz | Ücretli bulut ister; arayüz tek başına çalışmaz |
| C | Model yok; anahtar kelime ve yönlendirme | Hafif, öngörülebilir | Serbest yazı olmaz |

**Seçilen: A [Yönetmen].** C elendi çünkü yönetmen kendi cümleleriyle yazmak istiyor. B ayrıca yazılmaz ama bedavaya
gelir: kart biçimi sabit olduğundan asistan aynı kartı `--kart` ile verebilir.

**Deneme [Ölçüldü]** (19 tarif, tek çalıştırma, sıcaklık 0, beklenenler önceden yazıldı):

| Model | Tür doğru | Sert kontrol | Bozuk yanıt | Plan başına |
|---|---|---|---|---|
| `gemma-4-e4b-it-4bit` (5 GB) | 18/19 | 8/9 | 0 | ~1,2 sn |
| `Qwen3-Coder-30B` (17 GB) | 13/19 | 4/6 | 4 | ~1,1 sn |

Gemma'nın zayıflıkları: bir etiket hatası (kareler doğru, tür yanlış), 19 tarifin 15'inde gereksiz soru, gevşek kare
tarifi, bir uydurma ses. Tasarım bu zayıflıklara göre kuruldu (bkz. 7.3).

## 7. Tasarım

### 7.1 Plan niyeti kartı

`shotlist.json` içinde her planın `niyet` alanı **[Öneri: ayrı dosya yerine aynı dosya; tek kaynak kalsın]**:

| Alan | Anlam |
|---|---|
| `soz` | Yönetmenin cümlesi, harfi harfine. Asla yeniden yazılmaz |
| `plan_turu` | `duragan`, `takip`, `yaklasma`, `acilis`, `darbe`, `zirve`, `kalabalik` |
| `asil_an` | Planın var oluş sebebi, bir cümle. Durağan planda boş |
| `baslangic`, `bitis` | İlk ve son karede ne görünür |
| `ses_olayi` | Asıl ana bağlı tek ses |
| `kesilemez` | Kurgu asıl anı dışarıda bırakamaz |
| `an` | Asıl anın yeri: `{take, kare, sn}`. Hangi take üzerinde işaretlendiyse ona bağlıdır (2. basamaktan sonra dolar) |
| `en` | Kart alanlarının İngilizce kısa karşılıkları (`ozne`, `eylem`, `baslangic`, `bitis`, `ses`); bkz. 7.7 madde 1 |
| `kaynak` | Her alan için: `yonetmen`, `model`, `tarif` |
| `duzeltmeler` | Yönetmenin sonradan söylediği her düzeltme, sırayla |

`kaynak` alanı 4. bölümdeki "uydurma" riskine karşıdır: modelin doldurduğu alan kartta ayrı görünür.

### 7.2 Yorumlayıcı

Yeni komut `sinema.py niyet`:

- `niyet yaz <film> --shot ID --soz "..."`: cümleyi yerel modele verir, kart taslağını yazar.
- `niyet yaz ... --kart kart.json`: modeli atlar; asistan ya da test kartı doğrudan verir (yaklaşım B).
- `niyet goster <film> [--shot ID]`: kartı ve eksikleri gösterir.
- `niyet duzelt <film> --shot ID --soz "çekiç daha yukarıdan insin"`: yalnız ilgili alanları günceller, `duzeltmeler`e ekler.
- `niyet duzelt <film> --shot ID --alan plan_turu --deger darbe`: tek alanı modelsiz değiştirir.
- `niyet an <film> --shot ID --take T --kare N`: asıl anın yerini o take üzerinde kaydeder.

Model çağrısı: MLX-Serve sohbet ucu, sabit şema (`json_schema`), sıcaklık 0. Varsayılan model
`gemma-4-e4b-it-4bit`, ayardan değişir **[Öneri]**. İş bitince model boşaltılır. MLX-Serve kapalıysa komut açık bir
hata verir ve `--kart` yolunu hatırlatır.

Model **yalnızca** şunları yapar: türü seçer, yönetmenin sözünü alanlara taşır ve bu alanların kısa İngilizce
karşılıklarını verir. Cümle kurmaz, teknik terim eklemez, soru üretmez (bkz. 7.7 madde 1).

### 7.3 Tarif defteri

`references/tarifler.json`: plan türü başına veri, kod değil. Her tarif şunları taşır:

- **Zorunlu alanlar.** Eksikse sorulacak tek soru, sabit metin. (`duragan` için zorunlu alan yok: soru sorulmaz.)
- **Kare kalıpları.** Başlangıç ve bitiş karesi için İngilizce istem parçaları; kartın alanlarıyla doldurulur.
  Örnek `darbe`: önce "tool raised at peak of swing, not yet touching", sonra "tool in firm contact with target".
- **Teknik.** `iki_kare`: bitiş karesi üretilir ve `end_keyframe` olarak çekime bağlanır (ogrenilenler 13).
- **Kurgu kuralı.** `kesilemez` penceresi: `an` çevresinde tarifin verdiği süre (saniye; take'in kare hızından bağımsız).
- **Ses kuralı.** Ses olayı `an`'a oturur; J-cut payı tariften gelir (ogrenilenler 7).
- **Bilinen tuzaklar.** O türe özgü öğrenilmiş kalıplar (ör. `kalabalik`: mikro-asenkronluk, ogrenilenler 16).

İlk içerik `ogrenilenler.md` 2, 4, 7, 10, 13, 14, 15, 16. maddelerden derlenir. Yeni ders çıktığında deftere eklenir;
böylece bir filmde öğrenilen sonraki filmde kendiliğinden uygulanır.

Model türü yanlış seçerse (denemede 1/19) yönetmen kartta görür ve `niyet duzelt --tur` ile değiştirir; kareler
yeni tarife göre yeniden kurulur.

### 7.4 Üç basamaklı onay

| Basamak | Ne gösterilir | Maliyet | Kayıt |
|---|---|---|---|
| 1 Kareler | Başlangıç ve (gerekirse) bitiş karesi + tek cümle: asıl an, ses, kesilemez | Saniyeler, GPU'suz ya da görsel motoru | `onay ver --kapi niyet --shot ID` |
| 2 Hareket | Düşük çözünürlüklü çekim (taslak katmanı, ~1,5 dk) | Düşük | take seçimi + `niyet an` |
| 3 Final | Yüksek çözünürlük | Yüksek | mevcut kilit akışı |

Basamak 1 mevcut keyframe göz kapısıyla birleşir: aynı karelere iki kez bakılmaz.

**[Açık] 2'den 3'e geçiş.** Onaylanan taslağı büyütmek hareketi korur ama ayrıntıyı yumuşatır (ogrenilenler 6).
Yeniden çekmek keskindir ama hareketin aynı çıkacağı ölçülmedi. Uygulamadan önce üç planla ölçülür (aynı seed ve
kareler, taslak ile kilit yan yana); karar o sonuçla verilir. Ölçüm GPU ister, ayrı onayla yapılır.

### 7.5 Bölümlerin karta uyması

| Bölüm | Davranış | Tür |
|---|---|---|
| `gorsel kare` | Kareleri kart + tarif kalıplarından üretir; `iki_kare` ise bitiş karesini de | yeni davranış |
| `cekim` | Niyet kartı olmayan ya da kartı onaysız planı çekmez; `iki_kare` planda `end_keyframe` yoksa çekmez | engeller (`_kapi`) |
| `kurgu` | `kesilemez` planın klibi `an` penceresini dışarıda bırakıyorsa ya da `an` kurgudaki take üzerinde işaretli değilse durur | engeller (`_kapi`) |
| `miks` | `ses_olayi` olan planın sesi yoksa ya da `an`'a oturmuyorsa uyarır | uyarır (`_gramer`) |
| `storyboard tahta` | Hücrede kartın tek cümlesini gösterir | görünüm |
| `durum`, `onay liste` | Niyeti eksik ya da onaysız planları sayar | görünüm |

`kesilemez` engeller, çünkü yaratıcı gramer değil, yönetmenin açık talimatıdır **[Öneri]**.

### 7.6 Düzeltme

`niyet duzelt` hangi alanın değiştiğine bakar ve yalnız ona bağlı işi bayatlatır: kare alanı değiştiyse kare onayı,
yalnız ses değiştiyse hiçbir görüntü işi. Mevcut bayatlama düzeni (onaylanan şeyin özeti) kullanılır.

### 7.7 Gözden geçirme sonrası netleşenler

Bağımsız bir uygulayıcı belgeyi okudu ve altı soru sordu. Hepsi **[Öneri]** olarak karara bağlandı; hiçbiri
yönetmenin söylediği bir şeyi değiştirmiyor, ama ilk ikisi onun gözüne görünür.

1. **Türkçe kart, İngilizce istem.** Çekim ve kare istemleri bugün `shotlist.json`'daki İngilizce `action`,
   `start_state`, `audio` alanlarından kurulur. Kart bu alanların **kaynağı** olur: tarif, kalıbını kartın `en`
   alanlarıyla doldurup bu alanları yazar; mevcut istem kurucu değişmeden çalışır. `en` karşılıklarını model verir,
   çünkü Türkçe içeriği ("dövme demir çivi") İngilizceye çevirecek başka bir şey yok. Bu, "model istem yazmaz"
   kuralının sınırıdır: model yalnız kısa ad ve eylem öbeği çevirir; cümle yapısı, kamera ve teknik terimler
   tariften gelir. Kart Türkçe gösterilir; İngilizce karşılıklar ayrıntıda görünür ve elle düzeltilebilir.
   Kart hem kareleri hem video istemini etkiler.
2. **Her planın bir kartı olur.** 2.6.0 filminde kartı olmayan plan çekilmez. Bu ek bir adım değildir: yönetmenin
   plan için yazdığı tek cümle kartın kendisidir ve bugün elle doldurulan `shotlist.json` satırının yerini alır.
   "Durağan plana soru sorulmaz" kuralı aynen geçerli: durağan planda kart tek cümleden sorusuz tamamlanır.
3. **Asıl an hangi take'e bağlı.** `an` işaretlendiği take'e bağlıdır ve saniye olarak tutulur. Kurguda başka bir
   take kullanılıyorsa (ör. master'da kilit take'i) `an` bayat sayılır ve o take üzerinde yeniden işaretlenene
   kadar `kurgu` durur. 7.4'teki ölçüm "yeniden çekimde hareket aynı kalıyor" derse bu adım otomatik eşlemeye
   çevrilebilir; o zamana kadar elle işaretleme güvenli yoldur.
4. **Onay kayıtları ve sıra.** İki ayrı kayıt, tek bakış: `onay ver --kapi niyet --shot ID --not "<söz>"` kartı
   (asıl an, ses, kesilemez) yönetmenin sözüyle onaylar; mevcut keyframe göz denetimi (bakış, anatomi, fizik) ayrı
   kayıt olarak kalır. Sıra: niyet → keyframe → storyboard → çekim. Storyboard onayı, tüm planlarda ikisi de tamam
   değilse verilmez. Niyet onayının özeti kartın içerik alanlarından alınır (`kaynak` ve `duzeltmeler` hariç).
5. **Ses olayının dosyayla bağı.** `mix.json` katmanına isteğe bağlı `shot` ve `olay: "asil_an"` alanları eklenir;
   konumu kurgu zaman çizgisinden hesaplanır, tarifin J-cut payından sonra ±2 kare toleransla denetlenir. Ses klibin
   kendi sesinden geliyorsa kartta `ses_kaynagi: "klip"` yazılır ve uyarı aranmaz.
6. **Sorular etkileşimsiz.** `niyet yaz` kartı ve varsa tek eksik soruyu basar, durumu `eksik` olarak kaydeder ve
   çıkar; yanıt `niyet duzelt --soz` ile verilir. Böylece asistan ve arayüz aynı komutu kullanır. `niyet duzelt
   --soz` modeli yeniden çağırır (mevcut kart + düzeltme) ve yalnız değişen alanları alır; `--alan/--deger` modelsizdir.

## 8. Doğrulama

- **Birim testleri:** sahte yorumlayıcıyla; kart şeması, tarif uygulaması, kapılar, bayatlama, eski filmde yalnız uyarı.
- **Değerlendirme seti:** denemedeki 19 tarif `tests/eval_niyet.py` olarak kalır; MLX-Serve ister, olağan test
  koşusuna girmez. Model ya da istem değişince çalıştırılır; eşik: tür 17/19, sert kontrol 8/9.
- **Kabul:** üç planlık deneme filmi (durağan, darbe, açılış). Yönetmen her planı bir kez yazar. Başarı: durağan
  plan sorusuz geçer; darbe planında iki doğru kare gelir; kurgu asıl anı kesemez; ikinci kez tarif gerekmez.

## 9. Uygulayana bırakılanlar

Yorumlayıcı talimatının kesin metni, modül bölünmesi, tarif kalıplarının İngilizce metinleri, `an` için
hareket ölçümünden otomatik öneri (`dinamik hareket`) eklenip eklenmeyeceği.

## 10. Riskler

- Değerlendirme küçük (19 örnek, tek film dili). Farklı türde filmlerde tür seçimi düşebilir; eşik ve set büyütülür.
- 7 plan türü AMAT'tan çıkarıldı; diyalog planı yok. İlk diyaloglu filmde tür eklemek gerekir.
- Gemma'nın lisans ve dağıtım koşulları açık kaynak hazırlığında (5. parça) doğrulanacak.
