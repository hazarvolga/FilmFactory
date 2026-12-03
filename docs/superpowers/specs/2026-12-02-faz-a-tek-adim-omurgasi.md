# Faz A: Tek adım omurgası (spec)

**Tarih:** 02.12.2026 · **Karar veren:** Hazar, kararları Claude'a devretti ("süreç kullanıcı açısından su gibi aksın").
**Bağlam:** `docs/superpowers/plans/2026-12-02-otopilot-uctan-uca-duzeltme.md` (akış analizi + K1–K44).

## 1. Amaç

Brief'ten teslime kadar Studio'nun önerdiği her adımın **doğru** sonuç verdiğini otomatik pilotla kanıtlamak. Pilot ve elle ilerleyen kullanıcı aynı adım tanımını, aynı doğrulayıcıyı ve aynı "sıradaki öneri"yi görür. Pilotta geçen doğrulayıcı elle akışta da geçer.

**Başarı ölçütü:** Kalyon denemesi (AMAT GLB, fırtına, 10 sn, Blender taslak) yeni bir projede yalnız 4 yönetmen kararında söz verilerek teslime varır. Her adımın "tamam"ı ölçülebilir bir doğrulayıcının geçmesidir. Bilerek bozulan bir girdi (siyah take, 2 m'lik gemi, iki gemi) ilgili adımda "kaldı" olur ve pilot orada durur.

**Kapsam dışı:** Yeni üretim motoru, yeni model, görsel yeniden tasarım (tasarım dili korunur).

## 2. Bugünkü durum (sorun)

| Durum motoru | Dosya | Ne sayar |
|---|---|---|
| Hazırlık akışı | `scripts/_akis.py` + `workflow.json` (8 adım) | Dosya/onay var mı |
| Otopilot | `scripts/oto.py` (~satır 300–520, satır içi) | Dosya var mı (`len(takes) > 0`, `LICENSE_REPORT.md exists`) |
| Üretim durumu | `scripts/_uretim_durum.py` | Sayaçlar |
| Kapılar | `scripts/_uretim_kapilari.py` | Kalite maddeleri, ama yalnız uyarı |
| Arayüz şeridi | `gui/frontend/src/pages/AkisSayfa/onUcAdim/adim13.ts` | Sabit 12+2 gruplama |

Sonuç: aynı film için dört ayrı "tamam" tanımı var. Pilot "Film teslime hazır" derken kapılar blok, şerit K1'i "yapıldı" gösteriyor, take'ler siyah.

## 3. Tasarım

### 3.1 Tek adım kaydı: `workflow.json` sürüm 2

Var olan `skills/sinema-studyo/workflow.json` genişletilir. Tek kaynak budur; diğer tüm listeler buradan türer.

```jsonc
{
  "surum": 2,
  "kararlar": [
    {"id": "karar_a", "ad": "Hikâye, Look ve Kimlik onayı"},
    {"id": "k1", "ad": "Ön prodüksiyon onayı"},
    {"id": "k2", "ad": "Picture lock"},
    {"id": "k3", "ad": "Teslim ve lisans onayı"}
  ],
  "adimlar": [
    {
      "id": "referanslar",
      "no": 4, "ekran_adimi": "kimlikler", "faz": "on_produksiyon",
      "ad": "Referans önizlemeleri",
      "girdiler": ["sureklilik", "look", "gercek_boy"],
      "uretici": {"komut": ["gorsel", "onizle", "{film}", "--tumu"], "gpu": true},
      "dogrulayici": "referans_tam",
      "onay": "yok",            // yok | otomatik | yonetmen
      "karar": "karar_a",       // bu adımın sonucu hangi kararda incelenir
      "pilot": true,
      "kosul": null             // ör. {"motor": "h3"}: koşul tutmazsa adım "uygulanmaz" (tamam DEĞİL)
    }
  ]
}
```

Zorunlu alanlar `_akis.tanim()` içinde doğrulanır (benzersiz kimlik, girdiler var olan adımlar, döngü yok, her `karar` tanımlı).

### 3.2 Adım sırası (yeni)

| No | Ekran adımı | Alt adımlar (kayıt kimlikleri) | Karar |
|---|---|---|---|
| 1 | Başlangıç | temel, bolge_lisans | — |
| 2 | Hikâye | anlatim, sinopsis, sahneler, senaryo_gecis1 | Karar A |
| 3 | Look | look_oneri, look_tutarlilik | Karar A |
| 4 | Kimlikler | sureklilik, kaynaklar, gercek_boy, referanslar, senaryo_gecis2, baglanti | Karar A |
| — | **Karar A** | hikâye + look + kimlik onayı (tek ekran, yönetmen sözü) | |
| 5 | Storyboard | plan_taslagi, motor_secimi, niyet, keyframes, goz_denetimi, storyboard_tahta | K1 |
| 6 | Animatik | animatik, ses_taslagi | K1 |
| — | **K1** | ön prodüksiyon onayı | |
| 7 | Çekim | cekim, take_qc | K2 |
| 8 | Dailies | dailies_izleme, take_secimi | K2 |
| 9 | Kurgu | kurgu, kesilemez_an | K2 |
| — | **K2** | picture lock | |
| 10 | Skor & ses | muzik, sfx, miks | K3 |
| 11 | Master | master, master_olcum | K3 |
| — | **K3** | teslim + lisans onayı | |
| 12 | Teslim | lisans_raporu | K3 |

Değişen noktalar: Look ayrı adım ve pilotta; senaryo onayı Karar A'ya taşındı (geçiş 2 süreklilikten sonra, K25 döngüsü kapanır); Animatik gerçek animatik; Dailies pilotta inceleme ekranı olarak var; müzik taslağı Durak 2'de üretilebilir ama onayı K3'te.

### 3.3 Durum modeli

Her adım için tek durum:

| Durum | Anlamı |
|---|---|
| `bekliyor` | Girdileri hazır değil |
| `sirada` | Girdiler hazır, üretilmedi |
| `kaldi` | Üretildi, doğrulayıcı geçmedi (neden + önerilen düzeltme) |
| `gecti` | Doğrulayıcı geçti, onay gerekmiyor ya da otomatik |
| `onay_bekliyor` | Doğrulayıcı geçti, yönetmen onayı gerekiyor |
| `onayli` | Yönetmen onayı var ve girdiler değişmedi |
| `bayat` | Bir girdisi değişti; yeniden üretilmeli/onaylanmalı |
| `uygulanmaz` | `kosul` tutmuyor (ör. H3'süz filmde H3 lisansı); gerekçesi ekranda |

"Tamam" yalnız `gecti` ve `onayli`. `uygulanmaz` hiçbir zaman sessizce geçilmez: ekranda gerekçe yazar ve bağlı adımlar kendi doğrulayıcısını yine çalıştırır (Blender yolu referans ve göz denetimini atlayamaz; göz denetimi Blender karesine de uygulanır).

**Bayatlık:** Her adım çıktısının yanına `girdi_ozeti` (girdilerin içerik özeti) yazılır; `hikaye.json`'daki `ust_ozet` deseninin genelleştirilmiş hali. Girdi özeti değişen adım `bayat`.

### 3.4 Doğrulayıcılar: `scripts/_dogrulayici.py`

Saf fonksiyonlar: `dogrula_<ad>(film) -> Sonuc(durum: "gecti"|"kaldi", neden: str, oneri: {eylem, hedef_adim}|None, olcum: dict)`. Yazmaz; ölçüm önbelleği `.qc.json` deseniyle.

İlk set (Faz 0'ın karşılığı):

| Doğrulayıcı | Ölçüt | Bulgu |
|---|---|---|
| `take_gorunur` | Örneklenen karelerde ort. parlaklık ≥ 24/255 ve std ≥ 4; Blender'da kahraman nesne kadrajda | K32 |
| `gercek_boy` | Her nesnede `gercek_boy_m` var; kaynak tarif-sayı/tip-tablosu ise geçer, model ise "kontrol edin" uyarısıyla geçer | K33 |
| `blender_sahne` | Nesne bbox gerçek boya ±%25, su hattına oturmuş, kamera kadrajında | K33 |
| `tek_kimlik` | Sahnedeki nesneler arasında aynı varlığın iki kaydı yok (ad/tarif çakışması) | K8, K12 |
| `istem_tutarlilik` | Eylem şablonu tarif sözcükleriyle uyumlu (fener sözcüğü yoksa fener eylemi yok); hedef ≠ özne | K20, K21 |
| `plan_olcegi` | Anlatımdaki plan sırası (geniş/yakın) plan ölçekleriyle uyumlu | K13 |
| `mekan_plakasi` | Mekân istemi nesne/karakter adı içermez | K10 |
| `kesilemez_an` | Asıl an penceresi klip içinde; otomatik işaret klip sonuna konmaz | K34, K36 |
| `master_olcum` | HEVC Main10 `hvc1`, süre = kurgu, -14 ± 0.5 LUFS, 4K atlandıysa gerekçe | K40, K41 |
| `kapi_temiz` | K-kararından önce o karara bağlı blok madde yok | K42 |

### 3.5 Pilot: kapıdan kapıya koşu

- `oto.py` adım listesini kayıttan okur; satır içi durum hesabı kaldırılır, `_adim_durumu.hesapla(film)` çağrılır.
- **Koşu:** "Sonraki karara kadar ilerle". Sıradaki adımları sırayla üretir ve doğrular; `kaldi` olan ilk adımda durur. Her kararın önünde durur ve inceleme ekranını açar.
- Durak 1/2/3 adları kalkar; `--durak` bayrağı eski çağrılar için takma ad olarak kalır (1→Karar A + K1 öncesi, 2→K2 öncesi, 3→K3 öncesi).
- Pilot hiçbir zaman `onay: yonetmen` adımına söz yazmaz. Otomatik ön-onay (`kaynak=otomatik`) yalnız `onay: otomatik` adımlarda.
- Durum metni gerçeği söyler: "Karar A bekliyor (3 madde)", asla blok varken "teslime hazır" demez.

### 3.6 API

- `GET /api/projects/{slug}/adimlar` → `{kararlar, adimlar:[{id, no, ekran_adimi, ad, durum, neden, oneri, olcum, karar, kaynak, girdi_ozeti}], siradaki, kosu}`.
- `/akis`, `/akis-sayfa`, `/oto` (GET), `/uretim-durum` bu tek hesaptan türeyen uyumluluk görünümleri olur (yanıt şekilleri korunur, testleri kırılmaz).
- `POST /api/projects/{slug}/adimlar/{id}/geri-don` → adımı ve altındakileri `bayat` yapar, ekran hedefini döner.

### 3.7 Arayüz

- `adim13.ts` sabit tanımı kaldırılır; şerit `/adimlar`'dan çizilir (faz, no, karar).
- Pilot çubuğu tek birincil düğme: **"Sonraki karara kadar ilerle: Karar A"**; ikincil "Tek adım". Sayaç "Karar A'ya 7/11 adım".
- Her alt adım kartında doğrulayıcı satırı: ✓ geçti (ölçüm) / ✕ kaldı (neden) + **"Önerilen düzeltme"** düğmesi (hedef ekrana götürür).
- **Karar ekranı** (Karar A, K1, K2, K3): o karara bağlı adımların sonuçları (storyboard tahtası, kaba kurgu oynatıcı, master oynatıcı), "Beğendim, onayla" (söz zorunlu) ve **"Şuraya dön"** menüsü (girdiler listesinden).
- Animatik ekranı gerçek animatiği açar; besteci yalnız Skor & ses'te. `kapilar` ekranı bölünür: bölge/lisans 1. adımda, karar ekranları ayrı.

## 4. Geçiş (eski filmler)

- Eski onaylar eşlenir: `akis_onay.json` `gorsel_kurallar` → Karar A'nın look parçası; `hikaye.json` senaryo onayı (kaynak yönetmen) → Karar A'nın hikâye parçası; kilit_1/kilit_2 → K1/K2.
- Doğrulayıcı ölçümleri ilk açılışta hesaplanır; eski filmde `kaldi` çıkan adım engel değil uyarı olarak gösterilir (`eski_film: true`), yeni filmde engel.
- `--durak` takma adı ve eski API şekilleri bir sürüm boyunca korunur.

## 5. Test

- Kayıt doğrulama: benzersizlik, döngü, eksik karar → hata.
- Her doğrulayıcı için kırmızı/yeşil fikstür (siyah mp4, 1 m GLB, iki gemi kaydı, fener/şimşek metni, 5 sn darbe klibi, -13.3 LUFS master).
- Pilot dry-run: `tests/fixtures/kalyon_mini/` (anlatım, continuity, 1 m GLB) üzerinde Karar A'ya kadar komut planı; bozuk girdide doğru adımda `kaldi`.
- Uyumluluk: mevcut `/akis`, `/akis-sayfa`, `/oto`, `/uretim-durum` testleri değişmeden geçer.
- Arayüz: şerit kayıttan çizilir; karar ekranı "Şuraya dön" adımı bayatlatır (RTL).

## 6. Dilimler (her biri ayrı PR, TDD)

| Dilim | İçerik | Bağımlılık |
|---|---|---|
| A1 | `workflow.json` v2 + `_adim_durumu.hesapla` + `/adimlar` uç noktası; eski görünümler adaptör | — |
| A2 | `_dogrulayici.py` ilk set (3.4) + Faz 0 kök neden düzeltmeleri (ölçek, tek kimlik, fener kuralı, mekân istemi, kesilemez an, master ölçümü) | A1 |
| A3 | Pilot koşu modeli (kapıdan kapıya, `kaldi`'da durma, dürüst durum metni) | A1, A2 |
| A4 | Sıra değişikliği: Look adımı, senaryo onayı Karar A'da, geçiş 2 kimliklerden sonra, kayıtsız öğe düzeltmesi (K25/K27) | A1 |
| A5 | Arayüz: şerit kayıttan, pilot çubuğu, doğrulayıcı satırı, karar ekranları, "Şuraya dön" + bayatlık | A1–A4 |
| A6 | Kabul: yeni projede kalyon denemesi, bulgu tablosu yeniden | A1–A5 |

Canlı 8742'ye yayın her dilimden sonra değil, A5 bitince Hazar'ın onayıyla.

## 7. Verilen kararlar (Claude, Hazar'ın devriyle)

1. Faz A, Faz 0'dan önce: doğrulayıcılar omurgaya bağlanarak yazılır, iki kez yazılmaz.
2. Var olan `workflow.json` genişletilir; yeni bir dosya/çerçeve açılmaz.
3. Yönetmen kararı 4'e iner (Karar A, K1, K2, K3); ton-stil ve senaryo onayı Karar A'da birleşir.
4. Durak 1/2/3 kalkar, yerine "sonraki karara kadar". Eski bayrak bir sürüm takma ad.
5. Gerçek boy tariften otomatik; kullanıcı kartta düzeltir (Hazar'ın kararı).
6. Eski filmlerde doğrulayıcı uyarıdır, yeni filmlerde engel.
