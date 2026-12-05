# Faz 4 arka uç uçları: ses, künye, teslim paketi

Tarih: 2026-12-05. Dal: `claude/faz4-arka-uc`. Kaynak: `docs/superpowers/eksik-denetimi-2026-12-05.md` §2.8, §2.11.

Bu belge arayüz (codex-gui-spa) işinin tek kaynağıdır. Tüm yollar `/api` önekiyle sunulur; `{slug}` film klasör adıdır.
Ortak hata kodları: `403` proje dışı yol, `404` dosya/öğe yok, `422` gövde/sorgu doğrulaması (Pydantic ya da Türkçe
`detail`), `400` skill komutu hata verdi (`detail` komut çıktısı).

İş kuyruğuna giren uçlar `{ok, job_id, stream_url}` döner; ilerleme `GET /api/jobs/{job_id}/stream` (SSE) ile izlenir.
"GPU kilidi: evet" yazan uçlar mevcut `gpu_coordinator` kalıbını kullanır: başka bir GPU işi (H3 çekimi vb.) kilidi
tutarken 15 sn beklenir, açılmazsa **409** döner (`detail` kilidi tutan işi anlatır).

Oynatma: proje dosyaları `GET /api/media/{slug}/{rel_path}` ile servis edilir; aşağıdaki `url` alanları bu adrestir.

---

## 1. Kurgu: ses köprüsü alanı korunur

`PUT /projects/{slug}/edit` (mevcut uç). `ses[]` öğesinde yeni izinli alan:

| alan | tür | anlam |
|---|---|---|
| `kopru` | `true` / `false` | J/L-cut ses köprüsü işareti (`_ses_gecis.hizala` yazar). `true` korunur, `false` yazılmaz. |

Bool dışı değer (`"evet"`, `1`, `0.25`, liste, nesne) **422** `ses[i]: 'kopru' true ya da false olmalidir.`
Arayüz bu alanı okuduğu gibi geri göndermeli; düşerse bir sonraki kurguda köprü ikinci kez kaydırılır.

## 2. Miks planı (06_ses/mix/mix.json)

Tüm miks planı ayarlarının etkisi bir sonraki `POST /projects/{slug}/audio/mix/render` (`sinema.py miks plan`) ile
duyulur. −14 LUFS yayın ölçümü değişmedi: `POST audio/mix/master` ana çıkış ve ducking sonrası miks üzerinde ölçer.

### 2.1 Ducking

`PATCH /projects/{slug}/audio/mix-plan/ducking` · GPU kilidi: hayır

Gövde (hepsi isteğe bağlı, verilmeyen alan önceki değerini ya da varsayılanını korur):

| alan | tür | aralık | varsayılan |
|---|---|---|---|
| `acik` | bool | | `false` |
| `duck_db` | sayı | 1..30 | 10 |
| `attack_ms` | sayı | 1..1000 | 20 |
| `release_ms` | sayı | 10..5000 | 400 |
| `esik` | sayı | 0.001..1 | 0.03 |

Yanıt: `{ok, ducking: {acik, duck_db, attack_ms, release_ms, esik}, audio}`. Sınır dışı **422**, dosya değişmez.
Render: müzik kanalı (MX) diyalog kanalına (DX) göre `sidechaincompress` ile bastırılır (oran `max(2, duck_db/2)`, `miks duck`
ile aynı filtre). DX ya da MX yoksa ducking atlanır. Not: `06_ses/stems/MX.wav` bastırma öncesi kanaldır.

### 2.2 Ana çıkış kanalı (master bus)

`PATCH /projects/{slug}/audio/mix-plan/bus/master` (mevcut `bus/{bus}` ucu) · GPU kilidi: hayır

Gövde: `{gain_db?: -60..12, mute?: bool}`. `solo` gönderilirse **422** (ana çıkışta solo yok). Kayıt
`mix.json.bus_durum.master = {gain_db, mute}`; kanal solo/sessiz mantığına karışmaz. Render sonunda (ducking, amix,
alt bas mono sonrası) `volume` olarak uygulanır; `mute: true` sessiz çıktı verir.

> Not: final master −14 LUFS'e normalleştirilir (`mix.py master`, iki geçişli loudnorm). Bu yüzden `gain_db` final
> master'da **duyulmaz** (normalleştirme kazancı geri alır); yalnız `mix-vN.wav` ara çıktısında ve önizlemede fark
> edilir. Ana çıkışın gerçek etkisi `mute`'tur. Arayüz bu sürgüyü "ön kazanç" olarak etiketlemelidir.

### 2.3 Dinleme profili (yalnız önizleme)

`PATCH /projects/{slug}/audio/mix-plan/dinleme-profili` · GPU kilidi: hayır
Gövde `{profil: "studyo" | "kulaklik" | "telefon" | "tv"}`; bilinmeyen **422**. Yanıt `{ok, dinleme_profili, audio}`.

`POST /projects/{slug}/audio/preview` · GPU kilidi: hayır · `sinema.py miks onizle`
Gövde `{profil?: str, kaynak_rel_path?: str}`. Profil boşsa `mix.json.dinleme_profili` (yoksa `studyo`); kaynak boşsa en
yüksek sürümlü `06_ses/mix/mix-vN.wav` (sayısal sıra). Çıktı **ayrı dosya** `06_ses/onizleme/<profil>.wav`; master ve
mix-vN değişmez.

Yanıt: `{ok, profil, rel_path: "06_ses/onizleme/tv.wav", url, output, audio}`. Miks yoksa **400**
(`Onizlenecek miks yok: once miks render alin`). Proje dışı kaynak **403**. Senkron çağrıdır (120 sn sınır);
ffmpeg zaman aşımında **504** (`Komut zaman asimina ugradi: miks`).

Profil filtreleri: studyo düz (`anull`); kulaklık `crossfeed`; telefon 300 Hz-3.4 kHz bant + mono + kompresör;
tv 80 Hz-12 kHz + hafif kompresör.

### 2.4 `GET /projects/{slug}/audio` ek alanları

```json
"stems": [{"name": "DX.wav", "rel_path": "06_ses/stems/DX.wav", "url": "/api/media/<slug>/06_ses/stems/DX.wav", "bus": "dialogue"}],
"onizlemeler": [{"profil": "telefon", "rel_path": "06_ses/onizleme/telefon.wav", "url": "/api/media/<slug>/06_ses/onizleme/telefon.wav"}],
"mix_plan": {"...": "...", "ducking": {...}, "dinleme_profili": "tv", "bus_durum": {"master": {"gain_db": -2, "mute": false}}}
```

`bus`: DX→dialogue, MX→music, FX→effects, FOL→foley, AMB→ambience (bilinmeyen stem `null`).

## 3. Canlı VU için seviye serisi

Arayüz canlı VU'yu Web Audio ile stem `url`'lerinden yapar. Statik seviye şeridi için:

`GET /projects/{slug}/audio/levels?rel_path=06_ses/stems/MX.wav&points=240` · GPU kilidi: hayır · `sinema.py miks seviye`

| sorgu | kural |
|---|---|
| `rel_path` | zorunlu (yoksa 422); proje dışı 403; dosya yok 404 |
| `points` | 60..600, varsayılan 240 (dışı 422) |

Yanıt:
```json
{"rel_path": "06_ses/stems/MX.wav", "sure": 12.3, "aralik_sn": 0.1, "birim": "LUFS",
 "noktalar": [{"t": 0.1, "m": -24.5, "s": null}, {"t": 0.6, "m": -18.0, "s": -20.1}]}
```
`m` momentary (400 ms), `s` short-term (3 sn) LUFS; −70 LUFS altı ve ilk 3 sn'lik short-term `null` (sessizlik).
Her nokta kovasındaki en yüksek değerdir. Ölçülemeyen dosya **422**. Senkron çağrıdır (60 sn sınır); çok uzun
dosyada zaman aşımı **504**.

## 4. Dudak senkronu

`POST /projects/{slug}/audio/lipsync` · GPU kilidi: **evet** · `sinema.py ses dudak <take.mp4> --ses <wav> --film <film> --shot <plan>`

Gövde: `{shot: "sc01_sh01", ses_rel_path: "06_ses/vo/VO1.wav", take?: "sc01_sh01__t2"}`. `take` boşsa planın SECILDI take'i.

Yanıt: `{ok, job_id, stream_url, kaynak_take, model: {name: "MuseTalk 1.5", license: "MIT"}}`.

Hatalar: geçersiz plan kimliği 422; ses dosyası değil (uzantı .wav/.mp3/.m4a/.flac/.aif/.aiff) 422; ses yok 404;
proje dışı 403; planda seçili take yok **409**; verilen take o planda yok 404; GPU meşgul **409**.
İş başlamadan dil modeli MLX-Serve'den boşaltılır (`_yorumcu.bosalt`, SFX ile aynı `pre_start`).

İş sonucu: **yeni take sürümü** `04_cekim/takes/<kaynak>_dudakN.mp4` (kaynak take ezilmez), take-log satırı
(`kapi=UYARI`, `karar` boş, katman kaynaktan; `not`: model, lisans, kaynak take, ses yolu, "goz kontrolu gerekli"),
`08_teslim/rights.json` `other_models`'a `{"name": "MuseTalk 1.5", "license": "MIT", "kullanim": "dudak senkronu"}`
(lisans raporunda görünür). Kilitli VO kilitten sonra değiştiyse iş çıkış kodu 3 ile durur (diyalog kilidi kuralı).
Yeni take Dailies'te görünür; seçim yönetmenindir.

## 5. Efekt (SFX)

### `GET /projects/{slug}/audio/sfx` · GPU kilidi: hayır
Yanıt `{ogeler: [...]}`; her öğe `GET audio` `sfx_items` alanları + `uretildi`, `url`, `mikste`:
```json
{"id": "sfx01", "not_tr": "Kapi carpmasi", "prompt": "heavy wooden door slam. TrackType: SFX", "rol": "effects",
 "sure": 1.5, "gain_db": -6, "yerlesim": [{"at": 2.5, "sure": 1.5}], "kaynak": "otomatik", "out": "06_ses/sfx/sfx01.wav",
 "rel_path": null, "uretildi": false, "url": null, "mikste": false}
```
Öneriler `06_ses/sound.json`'dan, öneri dışı dosyalar `06_ses/sfx/*.wav`'dan gelir (`kaynak: "dosya"`).

### `POST /projects/{slug}/audio/sfx/oner` · GPU kilidi: **evet** · `sinema.py hikaye sfx-oner|olay-sfx <film> --yaz`
Gövde `{kaynak: "not" | "olay"}` (not: ses taslağı notlarından; olay: kurgudaki take görüntüsünden). Başka değer 422.

### `POST /projects/{slug}/audio/sfx` · GPU kilidi: **evet** · `sinema.py medya efekt`
Gövde: `{id?: str, prompt?: str (≤500), sure_sn?: 0.5..30, seed?: int (42), yeniden?: bool}`.
- `id` verilirse öneriden üretilir (istem ve süre öneriden; gövdedeki değer önceliklidir), çıktı önerinin `out` yolu.
- `id` yoksa `prompt` zorunlu; yeni kimlik `sfx_elle_NN`, çıktı `06_ses/sfx/sfx_elle_NN.wav`.
- Çıktı zaten varsa ve `yeniden` değilse **409**.
- İş başlamadan dil modeli MLX-Serve'den boşaltılır (`_yorumcu.bosalt`).
- Komuta `--film` verilir: üretim başarılı olunca kullanılan model `rights.json other_models`'a yazılır
  (`{"name": <model id>, "license": "Stability AI Community License" | "bilinmiyor: model kartindan kontrol edin",
  "kullanim": "ses efekti"}`; aynı model tekrar yazılmaz).

Yanıt `{ok, job_id, stream_url, id, rel_path}`. Hatalar: istem boş 422, bilinmeyen id 404, geçersiz id 422, GPU meşgul 409.
Çıktı mikse **otomatik eklenmez**.

### `POST /projects/{slug}/audio/sfx/{sfx_id}/ekle` · GPU kilidi: hayır
Gövde `{at?: saniye, gain_db?: -60..12}`; boşsa önerinin ilk yerleşimi ve kazancı. `mix.json.katmanlar`'a
`{file, at, gain_db, bus (effects|ambience|foley), kaynak: "sfx", sfx_id}` eklenir. Aynı dosya aynı anda zaten varsa
eklenmez (`eklendi: false`). Yanıt `{ok, eklendi, katman, audio}`. Üretilmemiş **409**, bilinmeyen 404.

## 6. Künye

Tek kaynak `08_teslim/kunye.json`. `08_teslim/kunye.txt` (afiş künye bloğu) her kayıtta ondan yeniden üretilir; elle
düzenlenmez. kunye.json yoksa eski kunye.txt okunur (`kaynak: "kunye.txt"`), ilk kayıtta json'a geçer.

### `GET /projects/{slug}/kunye` · GPU kilidi: hayır
```json
{"kunye": {"baslik": "Gece Limani", "roller": [{"rol": "Kurgu", "isimler": ["Can Er"]}],
           "ai_araclari": [{"arac": "ACE-Step 1.5", "kullanim": "film muzigi"}],
           "ai_etiketi": "Bu filmde yapay zekâ araçları kullanılmıştır · AI-generated content", "kaynak": "kunye.json"},
 "eksikler": ["Ses Tasarimi"], "ai_etiketi_kilitli": true,
 "oneriler": {"ai_araclari": [{"arac": "Real-ESRGAN", "kullanim": "4K"}]},
 "jenerikler": [{"ad": "jenerik-v1.mp4", "rel_path": "08_teslim/jenerik/jenerik-v1.mp4", "url": "/api/media/..."}]}
```
`eksikler`: ismi girilmemiş roller. `oneriler.ai_araclari`: `rights.json other_models`'tan, otomatik yazılmaz.
Diskteki kunye.json bozuksa (JSON okunamıyor, nesne değil, AI etiketi değiştirilmiş) GET ve render **409** + Türkçe
neden döner; `PUT` geçerli gövdeyle dosyayı yeniden yazarak düzeltir. CLI (`bitir credits --film`) aynı nedenle
sıfırdan farklı kodla çıkar.

### `PUT /projects/{slug}/kunye` · GPU kilidi: hayır
Gövde `{baslik, roller: [{rol, isimler[]}], ai_araclari: [{arac, kullanim}], ai_etiketi?}`. Boş isimler atılır.
`ai_etiketi` sunucu sabitidir: gönderilmezse ya da aynı gelirse kabul, farklı/boş gelirse **422** (`AI etiketi satiri
degistirilemez ve silinemez`). Boş rol/araç adı, 200 karakteri aşan metin, 200'den uzun liste **422**.
Yanıt `{ok, ...GET yanıtı}`.

### `POST /projects/{slug}/kunye/render` · GPU kilidi: hayır · `sinema.py bitir credits --film <film> -o <out>`
Gövde `{size?: "1920x1080", saniye?: 5..180 (20)}`. `size` boşsa filmin en-boy oranının önizleme çözünürlüğü
(16:9 1920x1080, 21:9 1920x804, 9:16 1080x1920). Çıktı `08_teslim/jenerik/jenerik-vN.mp4` (yeni sürüm).
Yanıt `{ok, job_id, stream_url, rel_path, url, eksikler}`. Künye kaydedilmemiş **409**; geçersiz boyut/süre 422.
Jenerik metni: başlık, isimli roller, "YAPAY ZEKÂ ARAÇLARI" bloğu, en sonda AI etiketi satırı.

## 7. Teslim paketi

### `GET /projects/{slug}/teslim/paket` · GPU kilidi: hayır · `sinema.py teslim liste <film> --json`
```json
{"ogeler": [{"id": "master", "etiket": "Master video", "zorunlu": true, "var": true,
             "dosyalar": ["08_teslim/masters/film_2160p_ai_RENK.mp4"]}, "..."],
 "eksik_zorunlu": [], "engeller": [], "hazir": true, "renk_teslim": "ic",
 "master_onerilen": "08_teslim/masters/film_2160p_ai_RENK.mp4",
 "master_adaylari": [{"rel_path": "08_teslim/masters/film_2160p_ai_RENK.mp4", "renk": "renk", "cozunurluk": 2160,
                      "boyut": 123456, "onerilen": true},
                     {"rel_path": "08_teslim/masters/film_2160p_ai_LOOK0.mp4", "renk": "temiz", "cozunurluk": 2160,
                      "boyut": 120000, "onerilen": false}]}
```
Master seçimi (`_teslim_master.py`): önce `07_renk/grade.json` `teslim` tercihi (`ic` ya da kayıt yok: `_RENK` adlı iç
renkli master; `davinci`: temiz `_LOOK0` master), sonra addaki en büyük çözünürlük (`2160p`, `1080p`, `4k`), sonra
dosya boyutu, sonra en yeni. `renk`: `renk` | `temiz` | `null` (ad iki eki de taşımıyorsa); `cozunurluk` adda yoksa `null`.
Öğeler: `master` (zorunlu, yukarıdaki kural ya da açık seçim), `lisans_raporu` (zorunlu, `LICENSE_REPORT.md` +
`rights.json`), `altyazilar` (`08_teslim/altyazi` srt/vtt/ass), `stemler` (`06_ses/stems/*.wav`), `kunye`
(kunye.json, kunye.txt, en yeni jenerik), `kapilar_raporu` (paket anında üretilir, hep `var`), `afis`
(`08_teslim/afis` png/jpg), `sosyal` (`08_teslim/sosyal` video).
`engeller`: eksik zorunlu öğe ve lisans kapısı (film H3 kullanıyorsa bölge + `h3_lisans_kabul`; `LICENSE_REPORT.md`'deki
satır başındaki her `KRITIK:` / `KRİTİK:` / `Kritik:` satırı; eşleşme `_sosyal_merkez.KRITIK_SATIRI` ile aynı).

### `POST /projects/{slug}/teslim/paket` · GPU kilidi: hayır · `sinema.py teslim paket <film> --oge ...`
Gövde `{ogeler: ["stemler", "afis", ...], master?: "08_teslim/masters/<dosya>"}`. Zorunlu öğeler (master,
lisans_raporu) her pakete kendiliğinden girer. `master` verilirse skill'e `--master` geçer; proje dışı **403**, dosya
yok **404**, `08_teslim/masters` altında bir video değilse **422**.
Önce liste alınır; engel varsa iş başlatılmaz: **409** `{"detail": {"mesaj": "Teslim paketi kurulamaz.", "engeller": [...]}}`.
Bilinmeyen öğe **422**. Yanıt `{ok, job_id, stream_url}`.

İş sonucu: `08_teslim/paket-<YYYY-MM-DD>/` (aynı gün ikinci paket `-2`, `-3`), öğe başına alt klasör, dosyalar
**kopyalanır** (kaynak taşınmaz/silinmez), `manifest.json`:
```json
{"film": "gece-limani", "olusturma": "2026-12-05T10:00:00", "sinema_studyo": "x.y", "ogeler": ["master", "lisans_raporu", "stemler"],
 "master": "08_teslim/masters/film_1080p_LOOK0.mp4", "renk_teslim": "davinci",
 "dosyalar": [{"oge": "master", "yol": "master/film_1080p_LOOK0.mp4", "kaynak": "08_teslim/masters/film_1080p_LOOK0.mp4",
               "boyut": 123456, "sha256": "..."}],
 "uyarilar": ["afis: secildi ama dosya yok, pakete girmedi"]}
```
DaVinci teslimi: en yeni `08_teslim/davinci/<damga>/` paketinin dosyaları (LUT, grade.json, renk_haritasi.csv),
yoksa `07_renk/grade.json` ve `07_renk` altındaki `.cube/.cdl/.ccc/.cc` dosyaları pakette `renk/` altına (öğe `renk`)
kopyalanır.

`uyarilar` (paketi durdurmaz): tercih edilen türde master yoksa seçilen master notu; `stemler` seçili ve ducking açıksa
`MX stemi ducking öncesidir; stemlerin toplamı master'a eşit değildir`; `LICENSE_REPORT.md` `rights.json`'dan eskiyse
`lisans raporu bayat olabilir, yeniden üret`; seçili ama dosyası olmayan öğe.

Skill çıkış kodları: 3 zorunlu öğe eksik, 4 lisans kapısı geçilmedi, 5 açık master seçimi geçersiz (Türkçe neden
stderr'de).

---

## Uç özeti

| yöntem | yol | iş kuyruğu | GPU kilidi |
|---|---|---|---|
| PUT | `/projects/{slug}/edit` (`ses[].kopru`) | hayır | hayır |
| PATCH | `/projects/{slug}/audio/mix-plan/ducking` | hayır | hayır |
| PATCH | `/projects/{slug}/audio/mix-plan/bus/master` | hayır | hayır |
| PATCH | `/projects/{slug}/audio/mix-plan/dinleme-profili` | hayır | hayır |
| POST | `/projects/{slug}/audio/preview` | hayır (senkron) | hayır |
| GET | `/projects/{slug}/audio/levels` | hayır (senkron) | hayır |
| POST | `/projects/{slug}/audio/lipsync` | evet | evet |
| GET | `/projects/{slug}/audio/sfx` | hayır | hayır |
| POST | `/projects/{slug}/audio/sfx/oner` | evet | evet |
| POST | `/projects/{slug}/audio/sfx` | evet | evet |
| POST | `/projects/{slug}/audio/sfx/{sfx_id}/ekle` | hayır | hayır |
| GET / PUT | `/projects/{slug}/kunye` | hayır | hayır |
| POST | `/projects/{slug}/kunye/render` | evet | hayır |
| GET | `/projects/{slug}/teslim/paket` | hayır (senkron) | hayır |
| POST | `/projects/{slug}/teslim/paket` | evet | hayır |
