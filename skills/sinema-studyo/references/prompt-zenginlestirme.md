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

- Plan: `action`, `start_state`, `end_prompt`, `size`, `angle`, `move`, `slices`, `audio`, `lighting`, `mood`, süre, en-boy.
- Sahne metni (senaryo başlığı, slugline, olay), Look DNA, dönem, `gorsel_kurallar`, `capture_lock`, film kaçınılacakları.
- Süreklilik kimlikleri: karakter, mekân, saat, nesne, varlık durumları. Kayıtsız kimlik girdi hatasıdır (kod 2).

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

Düşerse hatalar ve ilgili §7 düzeltme satırı modele bir kez geri verilir. İkinci turda da düşerse kayıt yazılmaz (kod 422), çekime eski kurucu gider. Şema hatası da bir kez yeniden denenir (ikincisinde 502).

Teşhis için modelin son bölümleri JSON sonucunda plan başına `son_deneme` alanında döner. Düz çıktıda bölüm başına 200 karakterle kısaltılır; pilot uyarılarında `[prompt] <plan>: son deneme (…)` satırında eylem, kamera ve bitiş 140'ar karakterle kısaltılır. Plan kaydına yazılmaz; BYOK anahtarı model yansıtsa bile `***` olur.

Ölçüt: Hazar'ın Gemini ile yazdığı AMAT promptu (`tests/fixtures/gemini_amat_prompt.md`) öz-denetimden geçmelidir (`test_hazarin_gemini_promptu_oz_denetimden_gecer`).

## Kayıt ve öncelik

- Plan alanı `prompt_zengin`: `metin`, `bolumler`, `girdi_imzasi` (sha256), `model`, `tarih`, `uyarilar`, `kaynak` (`model` | `elle`), `oz_denetim`.
- `prompt_override`'a hiç yazılmaz. Var olan kayıt yalnız `--yeniden` ile ezilir; yazmadan önce `shotlist.json` v1 yedeği alınır.
- `prompt_kur` önceliği: `prompt_override` > taze `prompt_zengin` > eski kurucu. Bayat kayıt kullanılmaz; `durum` ve `doctor --film` uyarır (engellemez).
- Pilot keyframe ve H3 adımından önce yalnız eksik/bayat planları tazeler; elle kayıtlar ezilmez. Bu bir onay değildir; hata pilotu durdurmaz, `[prompt]` uyarısı yazar.

## Sınırlar

7000 karakter (bölümler oranlı kısaltılır, uyarı; sınır H3'e giden son metne uygulanır: sarmalayıcı, kilit paragrafı ve hareket kuyruğu satırı dahil, sonda kesin denetim), uzun tire yok, Avoid dışında grain/LUT/renk tonu cümleciği silinir (ışık rengi tarifi serbest), Türkçe harf kalırsa uyarı.

Avoid dışındaki bölümlerde `_isik_cevirici` uygulanır: Kelvin değeri gözlenebilir karşılığına çevrilir, oran, ekipman/marka ve yönetmen/DP adları temizlenir; filmin `look_dna.json → yasakli_terimler` listesi silinir. Liste ve karakter adları `girdi_imzasi`'na girer.

Kurucunun belirlenimci kilitleri zengin yolda da kodla eklenir (model yazmaz): varlık ve sahne durumu (`asset_states`, dinamik durum), mekân yerleşimi (`spatial_layouts`), insan cilt ve uzak plan kuralı, gerçek dünya fizik kilidi (`fizik_profili` fantastik değilse) ve çoklu referans kilidi (`ref_mod`). Paragraf Avoid bölümünden önce yer alır; metni ve referans yolları `girdi_imzasi`'na girer, değişince kayıt bayatlar.
