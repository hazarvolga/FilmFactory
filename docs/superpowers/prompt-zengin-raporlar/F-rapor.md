# F raporu: H3 prompt zenginleştirme (`sinema.py prompt`)

- **Durum:** tamamlandı (gerçek model çağrısı hariç; aşağıya bakın)
- **Dal:** `worktree-agent-a026bac7e5fd616a9` (worktree `.claude/worktrees/agent-a026bac7e5fd616a9`), main'e birleştirilmedi, push yok
- **Commit aralığı:** `ab445eb..dfa3bcb` (13 commit; ek işler `4847591..dfa3bcb`)
- **Testler:**
  - skill: 2953 geçti, 13 atlandı
  - backend: 946 geçti, 2 atlandı
  - node: 205 geçti, 38 atlandı, 0 düştü
  - mcp: 49 geçti
  - ruff temiz
- **Karşılaştırma:** `/private/tmp/claude-501/s/444991379489/scratchpad/prompt-zengin/karsilastirma.md`
- **Örnek prompt:** `/private/tmp/claude-501/s/444991379489/scratchpad/amat/ornek_prompt.md`

## Commitler

| Commit | İçerik |
|---|---|
| aae5d34 | `_prompt_zengin.py`, `prompt.py`, `sinema.py prompt`, `prompt` model rolü |
| 9ee471e | `prompt_kur` önceliği (override > taze zengin > kurucu), `still_prompt` durağan bölümler |
| 1e08609 | pilot kancası (keyframe ve H3 öncesi), `durum`/`doctor --film` bayat uyarısı |
| 6fa2bf9 | `--on-kontrol` (modelsiz ön kontrol, GUI belirteci için) |
| bd52a62 | GUI uçları (GET/POST/PUT plan, POST hepsi) |
| d59ace2 | CAPP referanslarından beslenen istem, yeni sıra, öz-denetim ve tek geri bildirim turu |
| 379afc6 | MCP: `prompt_zengin_durum`, `prompt_zengin_onizle`, `prompt_zengin_uret` |
| 1b3e029 | `references/prompt-zenginlestirme.md`, SKILL.md satırı, ders 53 |
| a1ca6e8 | karşılaştırmada bulunan iki hata: "wood grain" yanlış silinmesi ve yarım cümle; capture lensi ile kadraj lensinin çelişmesi |
| 4847591 | MCP araç özeti (system.py) 41 araç |

## Kararlar

- **Karar: istem kuralları çalışma anında CAPP dosyalarından okunur** (`capp-ai-production.md` §2/3/4/7/8, `capp-templates.md` §10). **Neden:** Hazar'ın ek yönlendirmesi; kopya şablon olmasın, referans güncellenince istem de güncellensin. **Yanlışsa maliyeti:** dosyadaki `## N.` başlık numaraları değişirse kural bloğu sessizce eksik kalır. `test_istem_kurallari_capp_referanslarindan_gelir` bunu yakalar.
- **Karar: bölüm sırası kilit, kadraj, Subject & Action, Environment, Camera Motion, Lighting, Image Quality, Avoid.** Bitiş durumu, süre ve en-boy Camera Motion içinde. **Neden:** CAPP §8 sırası, Hazar'ın başlıkları korunarak. **Yanlışsa maliyeti:** H3 başta gelen kilit satırına fazla ağırlık verirse kadraj zayıflar. Sıra `SIRA` sabitinde; değiştirmek tek satır.
- **Karar: süre ve en-boy cümlesi kodla yazılır, model yazmaz.** **Neden:** plan alanından belirlenimci; model sayı uydurmasın. **Yanlışsa maliyeti:** yok denecek kadar az.
- **Karar: öz-denetim anahtar kelime tabanlıdır.** Kurallar: then/finally zinciri, static + hareket, 3+ hareket ailesi, 4 kelimeden kısa bitiş, virgül oranı. **Neden:** belirlenimci, modelsiz ve hızlı olsun. **Yanlışsa maliyeti:** yanlış pozitif bir tur fazla model çağrısı demek; iki kez düşerse kurucu kullanılır (bugünkü davranış). Yanlış negatifte kötü metin geçer.
- **Karar: öz-denetim iki kez düşerse kayıt yazılmaz (kod 422, CLI rc 1) ve çekime eski kurucu gider.** **Neden:** Hazar'ın kuralı. Yarım kaliteli metin sessizce kullanılmasın. **Yanlışsa maliyeti:** o planda zengin prompt olmaz; pilot `[prompt]` uyarısı yazar.
- **Karar: uç yolu `shots/{shot_id}`, `plans/` değil.** **Neden:** mevcut `kod/sahne-uret` ve kare uçlarıyla aynı desen. **Yanlışsa maliyeti:** SPA'da tek yol sabiti.
- **Karar: CLI adı `prompt.py` (`sinema.py prompt zenginlestir|durum|kaydet`).** **Neden:** durum ve elle kayıt da aynı modülde. **Yanlışsa maliyeti:** düşük.
- **Karar: `--on-kontrol` ön kontrolü eklendi.** **Neden:** sahne-uret deseninde dry-run modelsiz olmalı; belirteç bu çıktıya bağlanır. **Yanlışsa maliyeti:** yok.
- **Karar: pilot kancası yalnız eksik/bayat ve model kaynaklı kayıtları `--bayat --yeniden` ile tazeler.** Elle kayıt atlanır. Hata pilotu durdurmaz. **Neden:** zengin prompt bir onay değil, kalite adımıdır; elle düzeltme ezilmemeli. **Yanlışsa maliyeti:** model yoksa pilot her keyframe adımında bir deneme yapar ve uyarı yazar.
- **Karar: şablon/istem değişikliği girdi imzasını değiştirmez.** İmza yalnız plan, sahne, Look DNA ve süreklilik girdisidir. **Neden:** istem sürümü her değişince tüm filmlerin bayat düşmesi istenmedi. **Yanlışsa maliyeti:** istem iyileşince eski kayıtlar kendiliğinden yenilenmez; `--yeniden` gerekir.
- **Karar: kadraj lens verdiğinde `capture_lock` içindeki lens ifadesi kilitten atılır.** **Neden:** karşılaştırmada "35mm lens feel" ile 85mm çelişti. **Yanlışsa maliyeti:** kamera ailesinin lens karakteri kilitte görünmez, kadrajdaki lens geçerli olur.
- **Karar: `gorsel kare` (pilotun keyframe kurucusu) değiştirilmedi; zengin metni yalnız `mlx_medya.still_prompt` kullanıyor.** **Neden:** `gorsel kare` kendi kapılarıyla (kişi sayısı, prop) karmaşık; kapsam dışı tutuldu. **Yanlışsa maliyeti:** pilot keyframe'leri zengin metinden yararlanmaz. Açık iş olarak ders 53'e yazıldı.
- **Karar: MCP üretim aracı belirteçli eklendi** (`prompt_zengin_onizle` + `prompt_zengin_uret`). **Neden:** ucuzdu; `kod_render` desenini izliyor. **Yanlışsa maliyeti:** yok.

## SPA sözleşmesi

Tüm yollar `/api` önekli. `slug` doğrulanır (`validate_slug`), `shot_id` `plan_dogrula` ile doğrulanır. Gövdelerde bilinmeyen alan reddedilir (`extra="forbid"`, 422).

### 1. `GET /api/projects/{slug}/shots/{shot_id}/prompt-zengin`

Salt okunur, model ve GPU yok. Yanıt:

```json
{
  "plan": "sc01_sh01",
  "tazelik": "yok | taze | bayat",
  "kaynak": "model | elle | null",
  "kayit": { "metin": "...", "bolumler": {"sureklilik": "...", "kadraj": "...", "subject_action": "...", "environment": "...",
             "camera_motion": "...", "end_state": "...", "lighting_atmosphere": "...", "image_quality": "...", "avoid": "...",
             "subject_etiket": "...", "environment_etiket": "..."},
             "girdi_imzasi": "sha256 hex", "model": "...", "tarih": "ISO", "uyarilar": ["..."], "kaynak": "model | elle",
             "oz_denetim": {"tur": 1, "ilk_tur_hatalari": []} },
  "son_prompt": "H3'e şu an gidecek tam metin (sarmalayıcılı)",
  "son_kaynak": "override | zengin | kurucu",
  "hata": null
}
```

- `kayit` yoksa `null`. Elle kayıtta `oz_denetim` ve `bolumler` bulunmayabilir.
- Hatalar: 404 (plan ya da film yok, CLI hatası), 502 (CLI JSON okunamadı).

### 2. `POST /api/projects/{slug}/shots/{shot_id}/prompt-zengin` (tek plan üretimi)

Gövde:

```json
{ "yeniden": false, "dry_run": false, "confirm_token": null }
```

**Ön kontrol (`dry_run: true`, model çağrılmaz):**

```json
{
  "dry_run": true, "ok": true, "exit_code": 0, "confirm_token": "… | null",
  "estimate": "Yerel dil modeli <model>[ (sunucuda bulunamadı)] · GPU kullanır · ~N dk",
  "data": { "durum": "on-kontrol", "film": "...", "model": "...", "model_hazir": true,
            "planlar": [{"plan": "sc01_sh01", "durum": "uretilecek | var | hata", "tazelik": "yok|taze|bayat", "hata": null}],
            "atlanan": ["..."], "tahmin_dk": 1.0, "mesaj": "..." },
  "stdout": "...", "stderr": "..."
}
```

- Üretilecek plan yoksa `ok: false`, `exit_code: 2` ve `confirm_token: null` döner. Örnek: kayıt var ve `yeniden` false.

**Üretim (`dry_run: false` + `confirm_token`):**

```json
{ "ok": true, "job_id": "…", "stream_url": "/api/jobs/{job_id}/stream" }
```

- İş tipi: alt komut `prompt`, argv `["zenginlestir", <film>, "--plan", id, "--yaz", ("--yeniden"), "--json"]`, `is_gpu=True` (GPU kirası). `pre_start` 8 GB RAM kapısıdır.
- İş çıktısı (stdout JSON):

```json
{ "planlar": [{"plan", "durum": "uretildi|var|hata", "yazildi", "metin", "model", "uyarilar", "karakter", "hata", "kod"}] }
```

- Hatalar:
  - **422:** belirteç yok, ya da gövde geçersiz
  - **428:** belirteç geçersiz, süresi dolmuş ya da farklı argv'ye ait (`yeniden` değeri ön kontrolle aynı olmalı)
  - **412:** RAM kapısı (8 GB altı)
  - **409:** başka GPU işi (runner)

### 3. `POST /api/projects/{slug}/prompt-zengin/hepsi` (toplu)

Gövde:

```json
{ "sadece_bayat": true, "yeniden": false, "dry_run": false, "confirm_token": null }
```

- `sadece_bayat` true ise yalnız kaydı olmayan ya da bayat model kaydı olan H3 planları hedeflenir; elle kayıtlar atlanır.
- argv: `["zenginlestir", film, "--hepsi", ("--bayat"), "--yaz", ("--yeniden")]`.
- Ön kontrol, üretim yanıtları ve hata kodları tek planla aynıdır. Ön kontrolde `data.planlar` birden fazla öğe içerir.

### 4. `PUT /api/projects/{slug}/shots/{shot_id}/prompt-zengin` (elle düzenleme, isteğe bağlı kaçış yolu)

Gövde:

```json
{ "metin": "..." }
```

- `metin` boş olamaz, en fazla 7000 karakter, NUL içeremez.
- Yanıt: `{ "ok": true, "plan": "sc01_sh01", "kayit": { ..., "kaynak": "elle" } }`.
- Model ve GPU yok. Girdi imzası güncellenir, böylece kayıt taze sayılır; pilot bu kaydı ezmez. `prompt_override`'a yazılmaz.
- Hatalar: 422 (doğrulama ya da CLI hatası).

### Pilot olayları (oto.py / pilot.py)

- `calistirilan` listesinde adım adı `prompt_zengin`. `_calistir_kaydet` ile kaydedilir; komut `prompt zenginlestir <film> --hepsi --bayat --yaz --yeniden --json`.
- Bu adım `keyframes` adımının başında ve Durak 2 `h3_cekim` öncesinde (MLX boşaltmadan önce) çalışır.
- Uyarılar `[prompt]` önekiyle pilot uyarılarına düşer. Atlanan elle kayıtlar, plan uyarıları ve hata metni şöyledir: "Zengin prompt yazilamadi (…); bu planlarda cekime eski kurucu prompt gider."
- `oto.json` bayrağı:

```json
"prompt_zengin": {"tarih", "adim": "keyframes | h3_cekim", "hedef", "uretilen", "hata"}
```

- Bu adım bir onay değildir ve pilotu durdurmaz.

### MCP

- `prompt_zengin_durum(slug, shot_id)` (GET)
- `prompt_zengin_onizle(slug, shot_id, yeniden=False)`: ön kontrol, belirteç döner
- `prompt_zengin_uret(slug, shot_id, confirm_token, yeniden=False)`: belirteç zorunlu; onayı ajan vermez

## Endişeler

1. **Gerçek model çağrısı yapılmadı.** Qwen3-Coder ve gemma `unloaded` durumdaydı. Karşılaştırmadaki (b) model JSON'u elle yazılmış temsilî bir yanıttır. Modelin bu kaliteyi, öz-denetimi ilk turda geçme oranını ve süreyi tutturduğu **[denenmedi]**. Plan başına ~1 dk tahmini de denenmedi.
2. ~~Pilotun `gorsel kare` keyframe istemi zengin metni kullanmıyor.~~ Ek iş 1'de kapatıldı (d5f0ce7).
3. **Öz-denetim anahtar kelime tabanlıdır.** "then" içeren meşru bir cümle tek eylem kuralına takılabilir. Static/hareket ayrımı olumsuz cümleciklere güvenir.
4. **Film `gorsel_kurallar.bakis_yonu` doğrudan kameraya bakışı yasaklıyor** (POV hariç). AMAT planı POV olduğu için geçerli, ama gerçek model kuralı görüp bakışı yumuşatabilir.
5. **`test_sosyal_merkez.py::test_zaman_asimi_ve_surec_kalmaz` tam koşuda bir kez düştü,** tek başına geçti. Zamanlama kaynaklı, bu işle ilgisiz.
6. **`mcp/` .gitignore'da** ama dosyaları izleniyor. Commit için `git add -u` gerekti.
7. **`node_modules` ana depoya symlink.** Yalnız worktree testleri için; commit edilmedi, gitignore'da.

## Ek işler (koordinatör, 2. tur)

| Commit | İçerik |
|---|---|
| d5f0ce7 | `gorsel kare` açılış karesi taze zengin promptun durağan bölümlerini kullanıyor |
| a8b8f25 | `_prompt_saglayici.py`: `prompt` rolü için isteğe bağlı OpenAI uyumlu uç (BYOK) |
| dfa3bcb | GUI tahmin metni, `configs/pipeline.env.example` yer tutucuları, referans belge |

### 1. Keyframe yolu (`gorsel.k_kare`)

- Taze `prompt_zengin` varsa açılış karesinin sahne metni `duragan_metin(kayit, kilit_satiri=False)` olur: kadraj, Subject, Environment, Lighting ve Image Quality. Kamera hareketi, Avoid ve kilit satırı girmez.
- Kimlik referansları, `gorsel_kurallar` eki, ölçek ve stil cümleleri ile göz kapısı aynen kalır. Test, kuralların ardındaki kuyruğun değişmediğini doğruluyor.
- Kayıt yoksa ya da bayatsa, eskiz ya da grafik modda ve bitiş karesinde istem bayt bayt aynı kalır (test).
- **Karar: bitiş karesi zengin metni kullanmıyor.** **Neden:** istenen yalnız durağan bölümlerdi. Bitiş karesinin kendi `end_prompt` kuralı ve açılış karesi referansı var. **Yanlışsa maliyeti:** bitiş karesi eski kurucuyla kalır; `end_state` bölümü ileride buraya bağlanabilir.
- **Karar: kilit satırı `gorsel kare`ye girmez.** **Neden:** kimliği orada referans görselleri ve "the person from image N" cümleleri kuruyor; aynı tarifi iki kez vermek istemi şişirir. **Yanlışsa maliyeti:** referansı olmayan karakterde tarif yalnız Subject bölümünden gelir.

### 2. BYOK OpenAI uyumlu uç

- **Ortam değişkenleri:** `FF_PROMPT_BASE_URL`, `FF_PROMPT_API_KEY`, `FF_PROMPT_MODEL`, isteğe bağlı `FF_PROMPT_TIMEOUT_S` (varsayılan 600).
  - Üçü birlikte verilirse uç kullanılır. Biri eksikse yerel MLX-Serve kullanılır ve hangi değişkenin eksik olduğu uyarısı yazılır; değerler yazılmaz.
  - Adres http(s) değilse kod 2.
- **İstek:** POST `{base}/chat/completions`, `Authorization: Bearer`. Gövdedeki model, uç modeliyle değiştirilir.
- **Yönlendirme:** 301/302/303/307/308 için POST ve gövde korunur, en fazla 5 yönlendirme izlenir. Bunun için urllib'in 303'te GET'e çeviren varsayılan yönlendirmesi kapatıldı.
- **Anahtar ve yönlendirme:** anahtar yalnız aynı şema ve host'a giden yönlendirmede taşınır.
  - **Karar:** başka host'a yönlendirmede anahtar düşer. **Neden:** anahtarın üçüncü bir sunucuya sızmaması. **Yanlışsa maliyeti:** sonucu başka host'tan Bearer ile veren bir sağlayıcıda 401 alınır. Modal aynı host'a yönlendirdiği için etkilenmez [denenmedi].
- **Hatalar:**
  - bağlantı: 503, "Prompt sağlayıcısına bağlanılamadı (<host>): …"
  - zaman aşımı: 503, "… sn içinde yanıt vermedi (zaman aşımı; soğuk açılış uzun sürebilir, FF_PROMPT_TIMEOUT_S ile artırın)"
  - HTTP 408/429/5xx: 503; diğer HTTP hataları ve JSON olmayan yanıt: 502
  - Tüm mesajlar `***` maskelidir ve `from None` ile zincirsizdir; böylece istisna zinciri ve traceback'te de anahtar görünmez.
- **Anahtarın sızmadığına dair testler** (`test_prompt_saglayici.py`):
  - CLI başarı ve hata yollarında stdout, stderr ve film klasöründeki her dosya taranır.
  - Uç anahtarı HTTP hata gövdesinde geri yansıttığında maskelenir.
  - `repr(UcAyari)` anahtarı içermez.
  - `--on-kontrol` JSON'u anahtarı içermez.
- **Testlerin yalıtımı:** `conftest` kullanıcının kabuğundaki `FF_PROMPT_*` değişkenlerini her testte temizler. Tüm değerler sahtedir (`https://ornek.invalid/v1`, `sahte-anahtar-…`).
- **Ön kontrol:** `--on-kontrol` çıktısına `saglayici: openai_uyumlu | mlx | gecersiz_ayar` alanı eklendi; ağ çağrısı yapılmaz, model `FF_PROMPT_MODEL` olur.
  - GUI tahmini: "OpenAI uyumlu uç <model> · yerel GPU kullanmaz · ~N dk".
- **Karar: uç kullanılsa da iş `is_gpu=True` ile kuyruğa girer.** **Neden:** backend ve CLI aynı ortamı paylaşıyor; kira davranışını ortama göre değiştirmek ayrı bir risk. **Yanlışsa maliyeti:** uç çağrısı sürerken başka bir GPU işi bekler.
- **Karar: `response_format: json_schema strict` uçta da gönderilir.** **Neden:** şema doğrulaması aynı kalsın. **Yanlışsa maliyeti:** bu biçimi desteklemeyen uç 400 döner (kod 502, Türkçe mesaj). Hangi sağlayıcının desteklediği [denenmedi].

### SPA sözleşmesine ek

- Ön kontrol `data` nesnesinde yeni alan: `saglayici` (`"openai_uyumlu" | "mlx" | "gecersiz_ayar"`). `mesaj` alanı eksik değişken uyarısını da taşıyabilir.
- `estimate` metni sağlayıcıya göre değişir. Uç yolunda `model_hazir` her zaman true'dur (ağ denetimi yok).
- Plan kaydının `uyarilar` listesi, eksik `FF_PROMPT_*` uyarısını içerebilir.

### Ek endişeler

8. BYOK yolu yalnız sahte uçla test edildi. Gerçek bir sağlayıcıda 303 akışı, soğuk açılış süresi ve json_schema desteği [denenmedi]; karşılaştırmayı koordinatör yapacak.
9. Ortam değişkenleri GUI sunucusu başlatılırken verilmelidir. Runner, sunucunun ortamını alt sürece kopyalar; sunucu yeniden başlatılmadan yeni değişkenler görünmez.

## Düzeltme 0e247d2 (gerçek denemede Modal 303 hatası)

- 303 (ve 301/302) artık sonucu gövdesiz GET ile alıyor. 307/308 POST'u gövdesiyle koruyor.
- Önceki davranış (POST'u gövdesiyle izlemek) Modal'da `HTTP 400 modal-http: bad redirect method` hatası verdi. Bu hatalı bir karardı.
- Zincirleme yönlendirme üst sınırı 5'ten 20'ye çıktı. Toplam süre tek zaman aşımı bütçesinde kalıyor; her istek kalan süreyle sınırlı.
- Anahtar kuralı değişmedi: aynı host'ta korunur, başka host'a düşer.


## Düzeltme 934ad90 (gerçek model denemesinde öz-denetim)

- Başlangıç durumunu eyleme bağlayan tek bir sıralama bağlacı ("then") serbest. İki ya da daha fazla bağlaç ya da iki ayrı "then" zinciri hata verir. İstem metni artık "then" kelimesini öğretmiyor.
- Kamera çelişkisi kuralında "static" yalnız kamera bağlamında sayılıyor ("static camera", "locked-off"). Kamera aileleri (pull, pan, tilt, truck, crane) sıkılaştırıldı.
- Öz-denetim iki turda düşüp kurucuya dönüldüğünde son model çıktısı JSON sonucunda `son_deneme` alanında döner. Günlükte kısaltılmış olarak görünür. Plan kaydına yazılmaz.
- Hazar'ın Gemini promptu bölümlere ayrılıp öz-denetimden geçiriliyor (fikstür testi). Prompt geçiyor.

## İnceleme düzeltmeleri

Kaynak: `inceleme.md`. I1 SPA tarafında olduğu için dokunulmadı. Her bulgu için önce kırmızı test yazıldı (`test_prompt_zengin_inceleme.py`, `test_prompt_zengin_kare.py`).

| Bulgu | Commit | Nasıl kapandı |
|---|---|---|
| I7 | 934ad90 | Tek "then" serbest. "static" yalnız kamera bağlamında sayılıyor. Kamera aileleri sıkılaştırıldı. |
| I8 | 5d2763b | Grain yalnız görüntü bağlamında siliniyor ("film grain", "grain texture"). "wood grain" ve "grain of" korunuyor. Renk tonu sözcükleri (tint, palette, desaturated, muted tones, color cast, monochrome) Avoid dışında siliniyor. |
| I9 | 5d2763b | `_isik_cevirici` zengin metne uygulanıyor: Kelvin gözlenebilir karşılığa çevriliyor (2000K mum ve yağ lambası kehribarı olur), oran, ekipman/marka ve DP adları siliniyor, filmin `yasakli_terimler` listesi uygulanıyor. Karakter adları korunuyor. İstem Kelvin yerine gözlenebilir ışık tarifi istiyor. Ders 53'teki "Kelvin serbest" düzeltildi. |
| I2 | 15c676e | `kaydet(elle_koru=True)` kilit altında güncel kaydı yeniden okuyor. Kayıt `kaynak: elle` ise yazmıyor (409, ElleKorunduHatasi). Toplu `--bayat` ve pilot yolu bunu kullanıyor; sonuç `durum: var, yazildi: false` oluyor. |
| I3 | 15c676e | `h3_sarmali_mi`: H3 alanlarını taşıyan metin ikinci kez sarmalanmıyor. `elle_kaydet` bu alanları taşıyan metni 422 ile reddediyor. |
| I5 | a654969 | Kurucunun belirlenimci kilitleri `zengin_kilit_kuyrugu` ile zengin yolda da ekleniyor: varlık ve dinamik durum, mekân yerleşimi, insan cilt kuralı, gerçek dünya fizik kilidi (fantastik profilde yok) ve `ref_mod` referans kilidi. Paragraf Avoid'dan önce yer alıyor. Kilit metni ve referans yolları `girdi_imzasi`'na giriyor. Sözlük değerli `asset_states` JSON olarak gidiyor, Python repr'i olarak değil. Kurucu aynı `_durum_parcalari` yardımcısını kullanıyor. |
| I4 | a654969 | `prompt_kur(ek_uzunluk=…)`: iki çağıran (çekim kuyruğu ve `plan_yeniden_kur`) hareket kuyruğu satırının uzunluğunu bütçeye katıyor. Zengin gövde şu bütçeye sığdırılıyor: 7000 eksi sarmalayıcı, kilit paragrafı ve kuyruk satırı. Model kaydı bölümlerden yeniden kuruluyor; elle kayıt cümle sınırında kesiliyor ve uyarı basılıyor. `_sinirla(sinir=…)` sonda kesin denetim yapıyor; gerekirse kilit ve Avoid de kısalıyor. Yönetmen `prompt_override`'ı ve kurucu metni kesilmiyor; 7000'i aşarsa UYARI basılıyor. |
| I6 (+M9) | eb19334 | Açılış karesi zengin kadraj, yalnız başlangıç durumu, zengin ortam ve ışık, durum ve yerleşim, kalite cümlesinden oluşuyor. Başlangıç durumu `start_state` ya da yalnız `start_characters` ve nesne tarifleri. `subject_action` (bitişe giden değişim) girmiyor. Yedek mekân/saat kullanıldıysa zengin ortam yerine kurucu bağlamı giriyor. Temiz kaynak olumsuzlaması FLUX istemine girmiyor. `mlx_medya.still_prompt` da `subject_action` almıyor. |

**Karar: I5 kilit paragrafını kod ekliyor, model yazmıyor.**
- Neden: kurucuyla aynı kurallar tek yerden gelsin ve model atlayamasın.
- Yanlışsa maliyeti: zengin metin 200 ile 600 karakter uzar ve bazı cümleler model metniyle tekrar eder. 7000 bütçesi bunu karşılıyor.

**Karar: 7000'i aşan `prompt_override` kesilmiyor, yalnız UYARI basılıyor.**
- Neden: yönetmen metnine sessizce dokunulmasın.
- Yanlışsa maliyeti: H3 uzun override'ı reddederse ya da kendisi keserse çekim tekrarlanır.

**Karar: I6'da yedek mekân kullanıldıysa zengin ortam ve ışık düşüyor.**
- Neden: zengin metin plan kaydındaki (boş) mekâna göre yazılmış olabilir.
- Yanlışsa maliyeti: o karede zengin ortam tarifi kaybolur, kurucu tarifi kullanılır.

**Test özeti (eb19334):**
- skill: 2994 passed, 13 skipped
- backend: 946 passed, 2 skipped
- mcp: 49 passed
- node: 243 testin 205'i geçti, 38'i atlandı, 0 hata
- ruff: temiz

Açık kalanlar (Minor, bu turda yapılmadı): M1 (http(s) dışı Location reddi), M2 (`hostname` karşılaştırması), M3 (pilotta plan düzeyi hata), M5 (`--metin=`), M10 (orta tire ve ` -- `).
