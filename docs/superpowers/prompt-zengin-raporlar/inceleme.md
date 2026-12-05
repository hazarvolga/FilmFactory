# İnceleme: H3 prompt zenginleştirme (FilmFactory `ab445eb..dfa3bcb`, SPA `d368e56..8918449`)

- **Kapsam:** iki dalın tamamı, salt okunur. Testler yeniden koşulmadı. Yalnız bir kanıt betiği scratchpad'deki geçici filmde çalıştırıldı: `/private/tmp/claude-501/s/444991379489/scratchpad/prompt-zengin/inceleme_kanit/kanit.py`.
- **Not:** FilmFactory worktree'sinde commit'lenmemiş değişiklik var: `_prompt_saglayici.py` ve `test_prompt_saglayici.py`. Bu değişiklikte 20 yönlendirme sınırı, 303'te GET ve toplam süre bütçesi bulunuyor. İnceleme commit'lenmiş `dfa3bcb` sürümünü esas alır. F-raporundaki BYOK yönlendirme anlatımı ne commit'teki koda ne de çalışma ağacına tam uyuyor (M1).
- **Sayılar:** Critical 0 · Important 9 · Minor 10

Bağlayıcı kurallardan şunlar **temiz**:
- Ajan onay yazmıyor (yalnız `shotlist.json` → `prompt_zengin` yazılıyor; `onaylar.json` ve `hikaye.json`'a dokunulmuyor).
- `prompt_override` ezilmiyor; öncelik sırası doğru (`cekim_kuyrugu.py:417-425`).
- Belirteç akışı doğru: 422 (belirteç yok), 428 (geçersiz belirteç), 412 ve 409 kodları belirteci harcamıyor.
- 8 GB RAM kapısı ve `is_gpu` kirası var.
- Gerçek URL ya da anahtar repoda yok (`ornek.invalid`).
- Anahtar yalnız aynı şema ve host'a taşınıyor; hata mesajları maskeli.
- Testler `tmp_path` kullanıyor; model çağrıları mock'lu.
- SPA proxy'si dar izin listesi, `extra=forbid` eşdeğeri, sorgu reddi ve 64 KB gövde sınırı uyguluyor.

---

## Important

### I1. SPA "Eksik promptları yaz" bayat model kayıtlarını hiç yenilemiyor
- **Dosya:** SPA `components/prompt-zengin.tsx:78` (`body: { sadece_bayat: true }`, `yeniden` yok); FF `scripts/prompt.py:43` ve `:58`.
- **Kanıt:**
  - Gövde argv'ye `--hepsi --bayat --yaz` olarak gider; `--yeniden` eklenmez.
  - `hedefler(bayat=True)` bayat model kaydını seçer.
  - Ama `_on_kontrol_tek` ve `_zenginlestir_tek`, `prompt_zengin` dolu ve `yeniden` yoksa planı `durum: "var"` olarak döndürür.
  - Kanıt betiğinin çıktısı: `GUI toplu (yeniden yok) on-kontrol rc: 2 ['var'] Zengin prompt zaten var; ezmek için --yeniden.`
- **Etki:**
  - Toplu düğme yalnız kaydı olmayan planları yazar.
  - Bayat model kayıtlarında "Yazılacak plan yok" der; `sadeIleti` `--yeniden` ipucunu da gizler.
  - `TOPLU_SATIR` metni ("güncel olmayan H3 planları yazılır") ve sözleşmedeki §3 tanımı yanlış kalır.
  - Pilot `--yeniden` geçtiği için yalnız GUI yolu bozuk.
- **Düzeltme:** İki yoldan biri:
  - SPA toplu gövdede `yeniden: true` göndersin. `--bayat` elle kayıtları zaten dışarıda bırakıyor.
  - Ya da `prompt.py`, `--bayat` ile seçilen bayat **model** kayıtlarını `yeniden` varmış gibi işlesin.
  - Hangisi seçilirse seçilsin, "hepsi + bayat + yeniden yok" durumu için bir test eklenmeli.

### I2. Elle kayıt, model çağrısı sürerken pilotça ya da toplu işle ezilebiliyor
- **Dosya:** `_prompt_zengin.py:499-512` (`kaydet`), `prompt.py:49`, `oto.py:1323-1350`.
- **Kanıt:**
  - Hedefler T0 anında seçiliyor (`hedefler` → elle kayıt atlanıyor).
  - Model çağrısı plan başına ~1 dk sürüyor; planlar sırayla işlendiği için N. plana kadar dakikalar geçiyor.
  - `kaydet(..., yeniden=True, var_olani_koru=True)` kilit altında dosyayı yeniden okuyor. Ancak hedefteki **güncel** kaydın `kaynak == "elle"` olup olmadığına bakmıyor; `yeniden=True` olduğu için doğrudan eziyor.
- **Etki:** Yönetmen pilot ya da toplu iş sürerken bir planı elle kaydederse ("Kaydet" düğmesi `running` iken kapanmıyor, bkz. M7), model metni elle metni sessizce ezer. "Elle kayıt pilotça ezilmez" kuralı ihlal edilir.
- **Düzeltme:**
  - `kaydet`'e `elle_koru: bool` ekleyin.
  - `--bayat` yolundan `True` geçin.
  - Kilit altında `hedef.prompt_zengin.kaynak == "elle"` ise yazmayın (409 ya da atlandı uyarısı).
  - Tek plan "Otomatiğe dön" yolu bilinçli ezdiği için `False` kalsın.

### I3. Elle metin zaten sarmalanmışsa H3 sarmalayıcısı iki kez uygulanıyor
- **Dosya:** `cekim_kuyrugu.py:423-425`, `_prompt_zengin.py:532-544`, GUI `routes/prompt_zengin.py:135-141`.
- **Kanıt:**
  - Override yolu `"integrated_multimodal_description:"` ya da `"Audio:"` içeren metni sarmalamıyor.
  - Zengin yolu ise koşulsuz `_h3_sarmala` çağırıyor.
  - `elle_kaydet` sarmalanmış metni reddetmiyor.
  - Kanıt betiği `son_prompt`'u elle kaydetti; sonuçta `integrated_multimodal_description:` sayısı **2** oldu.
- **Etki:**
  - SPA'da metin alanı `kayit.metin` ile açılıyor (8918449). Yine de yönetmen aynı panelde görünen "Çekime gidecek tam metin" bloğunu kopyalayıp yapıştırabilir.
  - CLI `kaydet` ile MCP ve doğrudan API yolunda hiç koruma yok.
  - Sonuç: H3'e iki resim başlığı ve iki ses alanı gider, uzunluk da 7000'i aşabilir.
- **Düzeltme:** `elle_kaydet` şu alanları içeren metni 422 ile reddetsin ya da ayıklasın: `integrated_multimodal_description:`, `overall_soundscape:`, `non_diegetic_music:`, `<Picture 1>`. Ek olarak `prompt_kur` zengin yolunda override ile aynı koruma bulunsun.

### I4. H3 promptunun 7000 karakter sınırı son metinde garanti edilmiyor
- **Dosya:** `_prompt_zengin.py:435-449` (`_sinirla`), `cekim_kuyrugu.py:423-425` ve `:924-927`, `_prompt_zengin.py:538` (elle).
- **Kanıt:**
  - Sınır yalnız gövde metnine uygulanıyor.
  - `_sinirla` 4 turdan sonra son bir kesin denetim yapmıyor. `sureklilik` ve `avoid` kısaltılmıyor; esnek bölümlerin tabanı 60 karakter.
  - Ardından `_h3_sarmala` şunları ekliyor:
    - resim başlığı (~250 karakter),
    - `integrated_multimodal_description: [Shot 1] `,
    - serbest uzunlukta `overall_soundscape` ve `non_diegetic_music`.
  - Çekimde `kuyruk_satiri` de ekleniyor.
  - Downstream'de 7000 denetimi yok (`grep` ile doğrulandı).
- **Etki:** 6.5-7 bin karakterlik bir zengin ya da elle metin H3'e 7000'den uzun gider. Motorun bu durumda ne yaptığı bilinmiyor.
- **Düzeltme:** Bütçeyi `prompt_kur` anında hesaplayın: `7000 - len(sarmalayıcı) - len(kuyruk)`. Taşarsa `_sinirla` ya da `_kirp` ile kesin olarak kısaltın ve uyarı verin. `_sinirla` döngüsünden sonra da kesin bir `_kirp` olsun.

### I5. Zengin yol kurucunun belirlenimci kilitlerini düşürüyor; imza bu girdileri izlemiyor
- **Dosya:**
  - `cekim_kuyrugu.py:423-425`: zengin yol erken dönüyor.
  - `cekim_kuyrugu.py:458-495` ve `:505`: düşen satırlar.
  - `_prompt_zengin.py:147-174` (`girdi_kur`).
- **Kanıt:** Zengin metne giremeyen ve `girdi` ile imzada bulunmayan kurucu parçaları:
  - `ref_mod_ifadesi`: "Reference lock: X as seen in picture N" (çoklu referans bağı).
  - `_asset_state.durum_ozeti`: sahneye göre dinamik varlık durumu.
  - `spatial_layout_ozeti`: `cont.spatial_layouts`.
  - `_h3_insan_kurallari`: mat cilt; geniş planda arkadan görünüm.
  - `GERCEK_DUNYA_FIZIK_KILIDI`: `fizik_profili`, `shot.fizik_kilidi`.
  - Ek olarak `girdi_kur:162`, `asset_states` değerini `str()` ile alıyor. Sahne aralıklı dict kayıtlar modele Python repr'i olarak gidiyor.
- **Etki:**
  - Süreklilik kuralı ("kilit satırı belirlenimci kodla") kısmen karşılanıyor: karakter, mekân ve saat kilidi var ama durum, yerleşim ve referans kilidi yok.
  - `continuity.json`'da `asset_states`, `spatial_layouts`, `ref_mod` ya da `fizik_profili` değişince kayıt "taze" kalıyor. Bu yüzden eski metin çekime gidiyor; `durum` ve `doctor` bayat uyarısı vermiyor.
- **Düzeltme:**
  - Bu parçaları kodla, zengin gövdenin sonuna belirlenimci bir kuyruk olarak ekleyin; `prompt_kur` içindeki kurallar yeniden kullanılabilir.
  - Girdilerini `girdi_kur`'a ekleyin: `durum_ozeti(film, shot, cont)`, `spatial_layout_ozeti`, `ref_mod_ozeti`, `_fizik_kilidi_aktif`, insan kuralı. Böylece imza bunları izler.

### I6. Keyframe yolu açılış karesine eylem değişimini sokuyor ve açılış kurallarını atlıyor
- **Dosya:** `gorsel.py:1147-1152`, `mlx_medya.py:157-161`, `_prompt_zengin.py:60` ve `:200-211`.
- **Kanıt:**
  - `duragan_metin`, `subject_action` alanını içeriyor. İstem bu alanı şöyle tanımlıyor: "state at the start, **then the ONE dominant physical change**". Yani "durağan" metin bitişe giden hareketi de taşıyor.
  - `sahneler["baslangic"]` tamamen değiştiriliyor. Bu yüzden `kare_sahnesi`'nin şu kuralları kayboluyor:
    - `start_state`,
    - `durum_ozeti`,
    - `spatial_layout_ozeti`,
    - film düzeyindeki kilitli mekân ve saat yedeği (`s_etkin` loc ve zaman; `taze_kayit` ise `s` ile çağrılıyor).
  - `start_characters` alt kümesi (plana sonradan giren karakter) zengin metne girmiyor. Referans görseller `aktif_kar` ile kurulurken metin bütün karakterleri anlatıyor.
- **Etki:**
  - FLUX açılış karesi bitiş pozunu ya da sonradan giren karakteri çizebilir.
  - Metinle kimlik referansı arasında çelişki doğar.
  - Kimlik referansları ve `gorsel_kurallar` kuyruğu korunuyor (test var), ama açılış semantiği bozuluyor.
- **Düzeltme:**
  - Modelden ayrı bir `start_frame` alanı (değişimsiz açılış) isteyin, ya da keyframe'de `subject_action` yerine `kare_sahnesi`'nin özne parçasını koruyup yalnız kadraj, ortam ve ışık bölümlerini kullanın.
  - `start_characters != characters` ya da `s_etkin` yedek mekân kullandığında zengin yolu atlayın.

### I7. Öz-denetim sistematik yanlış pozitif üretiyor
- **Dosya:** `_prompt_denetim.py:27-28`, `:104`, `:109`; `_prompt_zengin.py:60`.
- **Kanıt:**
  - İstemin kendisi "start, **then** the ONE change" kalıbını öğretiyor; `tek_eylem` ise eylemde geçen her `then` sözcüğünde düşüyor.
    - Kanıt: `"The watcher is still, then his eyes narrow slowly."` → `['tek_eylem']`.
  - `_SABIT_RE`, kamera bölümünün herhangi bir yerinde geçen `static` sıfatını sabit kamera sayıyor.
    - Kanıt: `"A slow push-in toward the static crate wall"` → `['kamera_celiski']`.
- **Etki:**
  - İlk tur sık düşer, her plana bir model çağrısı daha eklenir (pilot süresi ve BYOK maliyeti artar).
  - İkinci turda model "then" sözcüğünü atmak için başlangıç durumunu silebilir; yine düşerse 422 olur ve eski kurucu kullanılır.
  - Geri dönüş yolu doğru çalışıyor: hata yalnız JSON'da raporlanıyor, kayıt yazılmıyor. Ama zengin promptun kullanılma oranı düşer.
- **Düzeltme:**
  - İstemde "start state" ile "change" ayrı cümlelerde olsun ve "then" kullanılmasın.
  - `tek_eylem` yalnız ikinci bir sıralama sözcüğü varsa ya da ilk "then"den sonra iki fiil öbeği varsa düşsün.
  - `_SABIT_RE`'yi kameraya bağlayın: `camera (is|remains|stays) static|static (camera|shot|frame)`.

### I8. "Grain" filtresi masum ahşap ve kum ifadelerini hâlâ siliyor
- **Dosya:** `_prompt_zengin.py:83-85` ve `:345-358`.
- **Kanıt:**
  - Kanıt betiğinin girdisi `renk_temizle("Light rakes across the grain of the oak planks. Sand grain glints.")`.
  - Çıktı: `('', ['grain', 'grain'])`. İki cümle de silindi.
  - Geriye bakış (`(?<!wood )` vb.) yalnız "wood grain" ve "oak grain" kalıplarını koruyor. "Grain of the wood/oak/planks", "sand grain" ve "rice grain" kalıpları korunmuyor.
- **Etki:** Kural "wood grain gibi masum kelimeler bozulmamalı" diyor. Ortam ya da ışık bölümünden dokuyu anlatan bütün cümle sessizce düşüyor; geriye yalnız bir uyarı kalıyor. Daha önceki düzeltme (a1ca6e8) bu kalıpları kapsamıyor.
- **Düzeltme:** Çıplak `grain` sözcüğünü yalnız görüntü bağlamında yakalayın: `film grain|grainy|grain (texture|overlay|structure)|(add|heavy|fine|subtle) grain`. Ya da `grain(?!s)(?! of )` ekleyip öncesindeki malzeme ve sayı sözcüklerini (`sand|rice|salt|of`) dışlayın.

### I9. Filmin `yasakli_terimler` listesi ve ışık çeviricisi zengin metne uygulanmıyor
- **Dosya:** `_prompt_zengin.py:452-475` (`birlestir`), `:56-73` (`ALANLAR`), karşılaştırma için `cekim_kuyrugu.py:513-526` ve `_isik_cevirici.py:373-416`.
- **Kanıt:**
  - Kurucu ve Look DNA, yönetmenin `look_dna.json → yasakli_terimler` listesini ve kütüphane 09 §4 kurallarını `_isik_cevirici` ile tarayıp temizliyor. Bu kurallar oranı, ekipmanı ya da markayı, DP adını ve Kelvin değerini kapsıyor.
  - Zengin yol bunların hiçbirini uygulamıyor.
  - İstem Kelvin'i açıkça istiyor; ders 53 "Kelvin serbest" diyor. Bu ifade kütüphane 09 §4 ile çelişiyor.
  - Renk filtresi ayrıca "warm amber tint", "desaturated palette" ve "muted teal tones" gibi renk tonu ifadelerini yakalamıyor.
- **Etki:** Yönetmenin film düzeyinde yasakladığı terimler, model çıktısıyla H3 ve FLUX'a gidebilir. LOOK=0 kuralının "renk tonu ifadesi yok" maddesi yalnız dar bir sözlükle korunuyor.
- **Düzeltme:**
  - `birlestir`'de, Avoid dışındaki bölümlere `_isik_cevirici.yasakli_terim_tara` ve `metin_temizle` uygulayın (`ek_yasaklar=dna.yasakli_terimler`, `koru_adlar=_karakter_adlari`).
  - Kelvin kararını Hazar'la netleştirin (kütüphane 09 mu, CAPP §8 mi öncelikli?).
  - `_RENK_RE`'ye `tint|palette|desaturat|colou?r tone|monochrome look` ekleyin.

---

## Minor

- **M1. BYOK yönlendirmesi (commit'lenmiş sürüm):** `_prompt_saglayici.py` (dfa3bcb) `:31-32`, `:124-138`.
  - Her yönlendirme adımı tam zaman aşımını yeniden alıyor; en kötü durumda 6×600 sn.
  - 301, 302 ve 303'te POST ve gövde korunuyor; bu HTTP anlamına aykırı.
  - `Location` şeması denetlenmiyor: varsayılan opener'da `FileHandler` olduğundan `file://` açılabiliyor.
  - Başka host'a yönlendirmede anahtar düşüyor ama film içeriği taşıyan gövde yine gönderiliyor.
  - Çalışma ağacındaki commit'lenmemiş sürüm sürenin bir kısmını düzeltiyor (toplam bütçe, 303'te GET), ama şema denetimi orada da yok.
  - **Düzeltme:** Yalnız http ve https kabul edin; başka host'a yönlendirmede gövdeyi de düşürün ya da hata verin; değişikliği commit'leyin ve raporu güncelleyin.
- **M2. URL'deki kullanıcı bilgisi mesajlara sızabiliyor:** `_prompt_saglayici.py:55-60`. `UcAyari.host`, `netloc` döndürüyor. `FF_PROMPT_BASE_URL=https://user:secret@host/v1` verilirse kimlik bilgisi her hata mesajına ve `__str__` çıktısına düşer. **Düzeltme:** `hostname` (ve `port`) kullanın.
- **M3. Pilotta plan hatası kayboluyor:** `oto.py:1343-1347`.
  - `--json` ile plan hataları stdout'ta; stderr boş. Bu yüzden `hata` alanına JSON'un son 200 karakteri yazılıyor.
  - Plan düzeyindeki `hata` (ör. öz-denetim 422) `[prompt]` satırı olarak gösterilmiyor.
  - **Düzeltme:** Her plan için `p.get("hata")` değerini `[prompt] <plan>: <hata>` olarak ekleyin.
- **M4. `tazelik` yalnız `ZenginPromptHatasi` yakalıyor:** `_prompt_zengin.py:187-190`. `durum.py`, `doctor --film`, pilot ve `prompt_kur` artık bu yolu çağırıyor. Bozuk veride (ör. kimlik listesinde dict) çıkan `TypeError` gibi beklenmeyen bir hata `durum` komutunu düşürür. **Düzeltme:** Bilgi amaçlı çağrılarda `Exception` yakalayın ve kaydı bayat sayın.
- **M5. Tire ile başlayan elle metin reddediliyor:** GUI `routes/prompt_zengin.py:140`. `["--metin", body.metin]` ile `-` ya da `--` ile başlayan metin (ör. madde imli satır) argparse hatasına döner (422). **Düzeltme:** `f"--metin={body.metin}"` kullanın.
- **M6. Türkçe uyarılar İngilizce işaretli:** SPA `components/prompt-zengin.tsx:146-147`. Uyarılar Türkçe ("Öz-denetim ilk turda düştü…") ama `<small lang="en">` ile veriliyor; ekran okuyucu yanlış dille okur. **Düzeltme:** `lang` özniteliğini kaldırın.
- **M7. SPA iş durumu ve kaydet düğmesi:** `components/prompt-zengin.tsx:144` ve `:155`, `components/storyboard.tsx:187`.
  - `promptJob` akışı paylaşılıyor; "Çekim promptu yazıldı." bildirimi başka bir plan seçilince o planda da görünüyor.
  - Toplu iş başlarken açık duran metin alanındaki "Kaydet" düğmesi `running` durumunda kapanmıyor (I2'yi tetikler).
  - Override etkinken elle düzenleme ve yazma düğmeleri, override'ın kazanacağını belirtmeden açık kalıyor.
- **M8. Yedek ve kilitsiz yazım:** `_prompt_zengin.py:509`.
  - Her plan yazımında tam bir `shotlist.json` v1 yedeği alınıyor; pilotun `--hepsi` turu N yedek bırakıyor ve temizlik yok.
  - Var olan `oto.py:1364-1371` yolu `shotlist.json`'u kilitsiz oku-yaz ile güncelliyor (önceden de vardı). Aradaki kilitli bir `prompt_zengin` yazımı bu sırada kaybolabilir.
  - **Düzeltme:** Tek turda tek yedek alın; oto yazımını `_ortak.json_guncelle` ile yapın.
- **M9. FLUX istemine olumsuz grain/LUT sözcükleri giriyor:** `mlx_medya.py:157-161`, `gorsel.py:1149-1152`. `duragan_metin` içine `image_quality` ile `TEMIZ_KAYNAK` cümlesi ("no film grain, no LUT look, no color grade") giriyor. FLUX olumsuzlamayı anlamaz; bu sözcükler istenmeyen etkiyi tetikleyebilir. **Düzeltme:** Keyframe istemi için `TEMIZ_KAYNAK` cümlesini düşürün.
- **M10. Uzun tire temizliği eksik:** `_prompt_zengin.py:82`. `_TIRE_RE` yalnız uzun tireyi (U+2014) ele alıyor. Modelin yerine kullanabileceği orta tire (U+2013) ve ` -- ` biçimi kalıyor. **Düzeltme:** `[–—]|\s--\s` deseni kullanın.

---

## Özellikle sorulanlar

- **`girdi_imzasi`:**
  - İmzalanan alanlar: plan alanları (`action`, `start_state`, `end_prompt`, `size`, `angle`, `move`, `slices`, `audio`, `lighting`, `mood`), süre, en-boy, sahne metni (ilk 1200 karakter), Look DNA parçası, dönem, kimlik tarifleri, `gorsel_kurallar`, `capture_lock` ve `kacinilacaklar_en`.
  - Eksik olanlar: `asset_states` dinamik durumu, `spatial_layouts`, `ref_mod`, `fizik_profili` ve `fizik_kilidi`, `start_characters` (I5, I6).
  - Elle kaydın imzası kayıt anındaki güncel girdiden doğru hesaplanıyor.
  - İstem değişikliği bilerek imzaya alınmadı.
- **`prompt_kur` önceliği:**
  - Sıra doğru: override > taze zengin > kurucu.
  - Çift sarmalama riski elle yolda var (I3).
- **Öz-denetim:** yanlış pozitifler I7'de. Geri dönüş yolu doğru: önce bir kez geri bildirimle yeniden deneniyor, yine düşerse 422 dönüyor, kayıt yazılmıyor ve eski kurucu kullanılıyor.
- **Keyframe yolu:** göz kapısı, `gorsel_kurallar` ve kimlik referansları korunuyor. Açılış semantiği bozuluyor (I6).
- **Pilot:**
  - Sıra doğru: keyframe adımında FLUX öncesi; Durak 2'de MLX boşaltmadan önce.
  - Hata pilotu durdurmuyor.
  - Hata mesajı eksik (M3).
  - Elle kaydın ezilme yarışı I2'de.
- **Yedek ve eşzamanlılık:** yazmadan önce kilit altında v-yedek alınıyor ve dosya yeniden okunuyor; başka bir kilitli yazıcı kayıp yaratmıyor. Kalan riskler I2 ve M8'de.
- **SPA:**
  - Belirteç akışı ve 412, 409, 428 yolları doğru.
  - Elle düzenleme sarmalayıcıyı kopyalamıyor.
  - Toplu düğme bozuk (I1).
  - Erişilebilirlik: düğmelerin metin etiketi ve `aria-label` var; `lang` hatası M6'da.
