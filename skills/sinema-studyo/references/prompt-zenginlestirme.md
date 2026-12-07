# Zengin H3 Promptu (`sinema.py prompt`)

Yerel dil modeli (MLX-Serve, `prompt` rolü; boşsa `kod_modeli`, o da yoksa sunucudaki ilk hazır sohbet modeli) planın Türkçe alanlarından bölümlü İngilizce bir H3 promptu yazar. Bulut kodu yoktur.

## Komutlar

```
sinema.py prompt zenginlestir <film> --plan sc01_sh01            # kuru çalışma: yazar, gösterir, kaydetmez
sinema.py prompt zenginlestir <film> --plan sc01_sh01 --yaz      # plana kaydeder (kayıt varsa 409)
sinema.py prompt zenginlestir <film> --hepsi --bayat --yaz --yeniden   # pilotun çağrısı
sinema.py prompt zenginlestir <film> --hepsi --on-kontrol --json # modelsiz ön kontrol (GUI belirteci)
sinema.py prompt durum <film> [--plan ID] [--json]
sinema.py prompt kaydet <film> --plan ID --metin "..."           # elle düzenleme, kaynak: elle
```

## Girdi

- Plan: `action`, `start_state`, `end_prompt`, `size`, `angle`, `move`, `slices`, `audio`, `lighting`, `mood`, `lens_mm`, `lens`, süre, en-boy.
- Kilitli lens: plan `lens_mm` ya da `lens` ("85mm anamorphic"), yoksa Look DNA `dp_lens_kilidi.odak_araligi_mm` (birden çoksa plan boyuna göre, Blender sahne kurucusuyla aynı seçim). En-boy: plan > shotlist > Look DNA `dp_lens_kilidi.en_boy_orani` > 16:9. İkisi de istemde (`LOCKED_LENS_MM`, `ASPECT_RATIO`) ve `girdi_imzasi`'nda; kod kadrajdaki farklı odak ve oranı kilitli değerle değiştirir, kilitli lens hiç yoksa ekler ve uyarır. `capture_lock`'taki "35mm lens feel" bir kilit değildir; kadraj lens verirse kilit satırından düşer.
- Sahne metni (senaryo başlığı, slugline, olay), Look DNA, dönem, `gorsel_kurallar`, `capture_lock`, film kaçınılacakları.
- Süreklilik kimlikleri: karakter, mekân, saat, nesne, varlık durumları. Kayıtsız kimlik girdi hatasıdır (kod 2).

## Örnek çiftler (few-shot)

İstem, sistem metninden sonra iki örnek çifti önceki konuşma turları olarak verir: `references/prompt-ornek-gece-ic.json` (gece, iç mekân, tek karakter; Hazar'ın Gemini promptunun bölümlere çevrilmiş ve kurallarımıza uyarlanmış hali) ve `references/prompt-ornek-gunduz-dis.json` (gündüz, dış mekân, karaktersiz manzara). Örnekler koda gömülmez; `prompt-ornek-*.json` deseniyle okunur. Sistem metni ve her örnek girdisi "içeriği kopyalama, yalnız ayrıntı düzeyini ve yapıyı örnek al" der; iki farklı tür, modelin içerik değil düzey öğrenmesi içindir. Örnek çıktılar öz-denetimden ve stüdyo kurallarından (uzun tire, Kelvin, renk tonu, yasaklı terim yok) geçer; bunu test sınar.

## Bölümler ve sıra

Kural metni CAPP referanslarından çalışma anında okunur (`capp-ai-production.md` §2, §3, §4, §7, §8; `capp-templates.md` §10). Çıktı sırası:

1. `Continuity lock:` (kod yazar, model değil)
2. Kadraj paragrafı (başlıksız)
3. `Subject & Action (<etiket>):` tek baskın eylem
4. `Environment (<etiket>):`
5. `Camera Motion & Dynamics:` kamera + `End state: ...` + `Duration: N seconds. Aspect ratio X, one continuous take.`
6. `Lighting & Atmosphere:`
7. `Image Quality:` her zaman temiz kaynak cümlesiyle biter (LOOK=0)
8. `Avoid / Negative constraints:` film kaçınılacakları + varsayılanlar

Keyframe istemleri yalnız başlangıç durumunu çizer: kadraj, ortam, ışık, kalite. `Subject & Action` (bitişe giden değişim), kamera hareketi, End state ve Avoid girmez; temiz kaynak cümlesi de düşer (FLUX olumsuzlamayı anlamaz).
- `mlx_medya.still_prompt` özneyi kilit satırından alır ve onu başa ekler.
- Pilotun `gorsel kare` açılış karesi kilit satırını almaz; kimlik referans görsellerinden gelir. Özne `start_state` ya da yalnız açılış karakterleri (`start_characters`) ve nesnelerinin süreklilik tarifidir; varlık durumu ve mekân yerleşimi eklenir. Film düzeyi yedek mekân/saat kullanıldıysa zengin ortam ve ışık yerine kurucunun mekân, saat ve ışık bağlamı girer. `gorsel_kurallar`, ölçek ve stil ekleri ile göz kapısı aynen kalır.
- Kayıt yoksa ya da bayatsa, bitiş karesinde, eskiz ve grafik modda istem bugünkü gibi kurulur.

## Sağlayıcı: yerel MLX-Serve ya da OpenAI uyumlu uç (BYOK)

Varsayılan yerel MLX-Serve'dür. Ayar yalnız ortam değişkenlerinden okunur; dosyaya ya da ayara yazılmaz:

| Değişken | Anlam |
|---|---|
| `FF_PROMPT_BASE_URL` | `http(s)://…/v1`; sonuna `/chat/completions` eklenir |
| `FF_PROMPT_API_KEY` | Bearer anahtarı |
| `FF_PROMPT_MODEL` | uçtaki model adı (kayıtta `model` olarak görünür) |
| `FF_PROMPT_TIMEOUT_S` | istek zaman aşımı, varsayılan 600 sn |

- Üçü birlikte verilirse uç kullanılır. Biri eksikse yerel MLX-Serve kullanılır ve hangi değişkenin eksik olduğu uyarısı yazılır; değerler yazılmaz.
- Anahtar hiçbir günlüğe, hata mesajına, JSON çıktısına ya da plan kaydına düşmez. Hata metinlerinde `***` ile maskelenir.
- Yönlendirmeler HTTP anlamıyla izlenir. 303 (ve 301/302) sonucu yeni adreste gövdesiz GET ile alır. 307/308 POST'u gövdesiyle korur. Modal soğuk açılışta ve uzun işte zincirleme 303 verir; POST ile izlemek `bad redirect method` hatası verir.
- Zincir en fazla 20 yönlendirmedir. Toplam süre tek bir zaman aşımı bütçesi içinde kalır; her istek kalan süreyle sınırlıdır. Anahtar yalnız aynı şema ve host'a giden yönlendirmede taşınır.
- Bağlantı hatası, zaman aşımı ve HTTP hataları Türkçe mesaj olarak döner (kod 503 ya da 502). Pilot bu durumda eski kurucuya döner.
- `--on-kontrol` çıktısında `saglayici: openai_uyumlu | mlx` alanı bulunur; ağ çağrısı yapılmaz. GUI tahmini "yerel GPU kullanmaz" der. İş yine GPU kirasıyla (`is_gpu`) kuyruğa girer.

## Öz-denetim (`_prompt_denetim.oz_denetim`)

| Kural | Düşme koşulu |
|---|---|
| `bos_bolum` | herhangi bir bölüm boş |
| `tek_eylem` | iki ya da daha fazla sıralama bağlacı (then, after that, afterwards, finally, subsequently). Başlangıç durumunu eyleme bağlayan tek bir bağlaç serbest |
| `kamera_celiski` | kamera bağlamında static ile hareket birlikte, ya da 3+ hareket ailesi. Olumsuz cümlecikler sayılmaz. Özne fiilleri ("pulls back", "tilts his head", "stays static") ve aynı sözcüğü taşıyan nesneler (geminin boom'u, kamyon) aile sayılmaz. glide ve steady push-in ile aynı harekettir |
| `bitis_durumu` | bitiş durumu 4 kelimeden kısa |
| `kelime_corbasi` | 6+ virgüllü parçanın %60'tan fazlası 3 kelime ya da daha kısa (Gemini ölçüt promptunda en yüksek oran 0,44) |
| `ayrinti` | bölüm başına en az kelime ve en az ayrıntı öğesi (ayrık içerik sözcüğü) eşiğinin altında; eşikler Gemini promptunun yarısı civarı: kadraj 30/18, subject_action 45/25, environment 22/14, camera_motion 30/16, end_state 12/8, lighting 40/22, image_quality 20/14. `subject_action` ayrıca en az 2 cümle ve görünür ayrıntı (yüz, göz, el, ifade, cilt ya da yüzey dokusu) ister |
| `avoid_ozel` | Avoid 6 maddeden az, ya da plana özel madde 2'den az. Özne ya da ortam bölümündeki bir içerik sözcüğünü taşıyan madde plana özeldir; anatomy, anachronism, watermark gibi genel sözcükler sayılmaz |

Düşerse hatalar ve ilgili §7 düzeltme satırı modele bir kez geri verilir. İkinci turda da düşerse kayıt yazılmaz (kod 422), çekime eski kurucu gider. Şema hatası da bir kez yeniden denenir (ikincisinde 502).

Teşhis için modelin son bölümleri JSON sonucunda plan başına `son_deneme` alanında döner. Düz çıktıda bölüm başına 200 karakterle kısaltılır; pilot uyarılarında `[prompt] <plan>: son deneme (…)` satırında eylem, kamera ve bitiş 140'ar karakterle kısaltılır. Plan kaydına yazılmaz; BYOK anahtarı model yansıtsa bile `***` olur.

Ölçüt: Hazar'ın Gemini ile yazdığı AMAT promptu (`tests/fixtures/gemini_amat_prompt.md`) ayrıntı kuralları dahil öz-denetimden geçmelidir (`test_hazarin_gemini_promptu_oz_denetimden_gecer`, `test_gemini_olcut_promptu_ayrinti_kurallarini_da_gecer`). 2026-12-05 gerçek denemesinin zayıf çıktısı (`tests/fixtures/qwen_gercek_deneme_bolumler.json`) `ayrinti` ve `avoid_ozel` kurallarından düşmelidir.

## Teknik kart notları (`FF_TEKNIK_KART`, varsayılan kapalı)

`references/teknik-dosyalari.json` (kamera, ışık, lens, tür, kompozisyon, kurgu, zaman, atmosfer, renk) ve `references/plan-sozlugu.json` (ölçek, açı) kartlarından, planın kendi alanlarına uyan birkaçı modele kısa not olarak verilir. Seçimi model değil `_teknik_kart.sec` yapar: kamera hareketi, ölçek, açı, ışık, lens sırasıyla; aynı plan her zaman aynı kartları alır; iki kamera kartı birlikte girmez. Plan bir tekniği adlandırmıyorsa kart eklenmez.

| Değer | Anlamı |
|---|---|
| boş ya da `0` | kapalı: girdiye hiçbir şey girmez, mevcut `girdi_imzasi` değerleri aynen kalır |
| `2` | en fazla 2 kart |
| `5` | en fazla 5 kart |
| `5f` | 5 kart + her kartta "benzerlerinden fark" notu |

Her not `technique`, `fragment` (hazır İngilizce istem parçası), `pitfall` ve `check` taşır (`5f`: `differs_from`). Notlar `TECHNIQUE_NOTES` anahtarıyla istemin sonuna girer; sistem kuralı notu ilham olarak kullanmayı, planı geçersiz kılmamayı ve kartta olmayan tekniği eklememeyi söyler. Kart parçalarında mm, en-boy oranı ve renk kelimesi yoktur (kilitler plandan, renk `07_renk/grade.json` katmanından gelir). Açıkken notlar `girdi_imzasi`'na girer; kapatıp açmak kayıtları bayatlatır.

Ölçüm (2026-12-06, yerel Qwen3-Coder, 4 koşul): kartları not olarak vermek ölçülebilir fark yaratmadı (başarı oranı 61/50/67/61%, sözcük etkisi hepsinde ~0,15-0,18, kör karşılaştırma 2-2 berabere). Bu yüzden `FF_TEKNIK_KART` kapalı kalır; kart uygulaması aşağıdaki kod tarafı denetime taşındı.

## Kartı kodla uygulama (`FF_TEKNIK_KART_KOD`, varsayılan kapalı)

Modele güvenmek yerine kart kavramı kodla denetlenir. Değerler `FF_TEKNIK_KART` ile aynıdır (boş/`0` kapalı, `2`, `5`, `5f`). Seçim yine `_teknik_kart.sec` ile yapılır; seçilen kart kimlikleri girdiye `teknik_kod` olarak girer (kapalıyken anahtar hiç eklenmez, `girdi_imzasi` değişmez; açıkken imza değişir, kayıtlar bayatlar).

1. `references/teknik-kontrol.json` kartın kavramını bölüm bazında bir desenle tanımlar (kamera 23, ışık 9, iki açı kartı). Kartın kendi `istem_parcasi` kendi kontrolünü geçmek zorundadır (testle denetlenir).
2. Kavram eksikse `kart_eksik` yumuşak kuralı çalışır ve mevcut tek yeniden deneme turuna İngilizce geri bildirim olarak gider. Yumuşak olduğu için tek başına kaydı engellemez.
3. İkinci turda da eksikse `_teknik_kart.tamamla` kartın `istem_parcasi`'nı eksik kontrolün bölümüne ekler. Eklenen metin yeni bir sert kural doğuruyorsa (`kamera_celiski` vb.) ekleme geri alınır. Girdi bölümleri değiştirilmez, yeni kopya döner.
4. Koda eklenen kartlar kayıt `uyarilar` alanına yazılır ("Teknik kart kavramı modelde eksik kaldı; kart parçası koda eklendi: ...").

Kontrolü olmayan kartlar (tür, kompozisyon, kurgu, renk) sessiz geçilir; `prompt_override` hiçbir zaman dokunulmaz.

## Kayıt ve öncelik

- Plan alanı `prompt_zengin`: `metin`, `bolumler`, `girdi_imzasi` (sha256), `model`, `tarih`, `uyarilar`, `kaynak` (`model` | `elle`), `oz_denetim`.
- `prompt_override`'a hiç yazılmaz. Var olan kayıt yalnız `--yeniden` ile ezilir; yazmadan önce `shotlist.json` v1 yedeği alınır.
- `prompt_kur` önceliği: `prompt_override` > taze `prompt_zengin` > eski kurucu. Bayat kayıt kullanılmaz; `durum` ve `doctor --film` uyarır (engellemez).
- Pilot keyframe ve H3 adımından önce yalnız eksik/bayat planları tazeler; elle kayıtlar ezilmez. Bu bir onay değildir; hata pilotu durdurmaz, `[prompt]` uyarısı yazar.

## Sınırlar

7000 karakter (bölümler oranlı kısaltılır, uyarı; sınır H3'e giden son metne uygulanır: sarmalayıcı, kilit paragrafı ve hareket kuyruğu satırı dahil, sonda kesin denetim), uzun tire yok, Avoid dışında grain/LUT/renk tonu cümleciği silinir (ışık rengi tarifi serbest), Türkçe harf kalırsa uyarı.

Avoid dışındaki bölümlerde `_isik_cevirici` uygulanır: Kelvin değeri gözlenebilir karşılığına çevrilir, oran, ekipman/marka ve yönetmen/DP adları temizlenir; filmin `look_dna.json → yasakli_terimler` listesi silinir. Liste ve karakter adları `girdi_imzasi`'na girer.

Kurucunun belirlenimci kilitleri zengin yolda da kodla eklenir (model yazmaz): varlık ve sahne durumu (`asset_states`, dinamik durum), mekân yerleşimi (`spatial_layouts`), insan cilt ve uzak plan kuralı, gerçek dünya fizik kilidi (`fizik_profili` fantastik değilse) ve çoklu referans kilidi (`ref_mod`). Paragraf Avoid bölümünden önce yer alır; metni ve referans yolları `girdi_imzasi`'na girer, değişince kayıt bayatlar.

## Kalite ölçütü (PZ-2)

Hedef, elle yazılmış bölümlü bir H3 promptunun düzeyidir. Örnek metin modele verilmez (örnek sızıntısı AMAT gibi filmleri bozar); ölçüt `_prompt_zengin.ALANLAR` içinde üç soyut kuraldır:

1. **Dönem ve malzeme gerçekliği:** dönem bir kez adlandırılır, her nesne o dönemde nasıl yapıldığına göre anlatılır (malzeme, zanaat izi, aşınma, patina, küçük kusurlar). Sonraki döneme ait nesne ya da doku olmaz; olası anakronizmler `avoid`'a yazılır.
2. **Fiziksel bütünlük cümlesi:** önemli her nesne için tek parça, gerçek bir yüzeyde duran, havada ya da kopuk parçası olmayan bir cümle.
3. **Karaktersiz nesne planı:** el ve insan yok; hareket nesnenin ve çevresinin kendisinden gelir (akan madde, alev titremesi, cam ya da metal üstünde gezen ışık, süzülen parçacıklar) ve yerçekimine uyar.

Kelvin sayısı, ışık oranı ve yönetmen/ressam adı yasağı değişmedi; `_isik_cevirici` bunları çıktıdan zaten temizler. Çıktı kalitesi bu üç kural ve bölüm yapısı ile puanlanır, örneğin konusu ile değil. Gerçek model karşılaştırması (genel model, Gemini BYOK) ayrı bir canlı denemedir.
