# S raporu: SPA çekim promptu alanı

- **Durum:** tamamlandı. Tarayıcıda canlı deneme yapılmadı; sunucular başlatılmadı.
- **Worktree:** `/Users/hazarvolgaekiz/dev/shared/spa-prompt-wt`, dal `prompt-zengin`. Push yok, main'e birleştirme yok.
- **Commit aralığı:** `d368e56..8918449` (5 commit)
- **Testler:**
  - `pnpm tsc --noEmit`: temiz
  - `pnpm vitest run`: 73 dosya, 1082 test geçti. Başlangıç 68 dosya ve 1031 testti; 51 test eklendi.

## Commitler

| Commit | İçerik |
|---|---|
| 0616986 | Proxy: `lib/prompt-zengin-policy.ts`, `RULES` satırları, 64 KB gövde sınırı, rota kancası, testler |
| c86cf54 | `lib/prompt-zengin.ts` (rozet, bölümler, ön kontrol satırları, hata metinleri, pilot uyarı ayrımı), `components/prompt-zengin.tsx` (`CekimPromptu`, `EksikPromptlar`), CSS |
| c39a05a | Storyboard bağlantısı: plan ayrıntısında alan (yalnız H3 ya da motoru boş plan), üst çubukta "Eksik promptları yaz" |
| bcf1f67 | Pilot paneli: `[prompt]` notları ayrı açılırda; karar günlüğünde `prompt_zengin` adımının adı "Çekim promptu" |
| 8918449 | Düzeltme: kayıt yokken elle düzenleme alanı boş açılır (`son_prompt` sarmalayıcı taşır; çift sarmalama olmasın) |

## Eklenen proxy kuralları

- `GET  ^projects/{slug}/shots/{planId}/prompt-zengin$`
- `POST ^projects/{slug}/(shots/{planId}/prompt-zengin|prompt-zengin/hepsi)$`
- `PUT  ^projects/{slug}/shots/{planId}/prompt-zengin$`
- `planId` sunucudaki `SHOT_ID_RE` ile aynı desen: `[A-Za-z0-9][A-Za-z0-9_-]{0,63}`, nokta yok. Diğer yöntemler kapalı.
- Gövde doğrulayıcıları `extra="forbid"` eşdeğeri. Bilinmeyen anahtar 422 alır; `__proto__` ve `kayitli_yanit` de bu kapsamda.
  - Tek plan: `yeniden`, `dry_run` ve `confirm_token`. Token en çok 128 karakter olabilir. `dry_run` true değilse dolu belirteç şart.
  - Toplu: aynı kurallar ve ek olarak `sadece_bayat` boolean.
  - Elle kayıt: yalnız `metin`. Boş olamaz, en çok 7000 karakter, NUL içeremez.
- Prompt uçlarında sorgu kabul edilmez (422). Gövde sınırı 64 KB (413); 7000 karakter en kötü JSON kaçışıyla buna sığar.

## Kararlar

- **Karar: rozet türetimi şöyle.**
  - `son_kaynak=override` her durumda önce gelir ve "Yönetmen promptu kullanılıyor" gösterilir.
  - Kayıt yoksa ya da `tazelik=yok` ise "Henüz yazılmadı".
  - Bayat model kaydı "Güncel değil, yeniden yazılacak".
  - Taze elle kayıt "Elle düzenlendi".
  - Taze model kaydı "Hazır (otomatik)".

  **Neden:** override H3'e gerçekten giden metindir. **Yanlışsa maliyeti:** tek fonksiyon (`rozetSec`).
- **Karar: bayat elle kayıtta rozet "Elle düzenlendi" kalır.** Yanına şu not eklenir: "Plan değişti; elle düzenlenen metin kendiliğinden yenilenmez. Çekime eski kurucu prompt gider." **Neden:** pilot elle kaydı ezmez. Bu durumda "yeniden yazılacak" demek yanlış olurdu. **Yanlışsa maliyeti:** yalnız metin.
- **Karar: tek düğme var.**
  - Kayıt yoksa "Yaz" (`yeniden: false`).
  - Model kaydı varsa "Yeniden yaz" (`yeniden: true`).
  - Elle kayıtta "Yeniden yaz" yerine "Otomatiğe dön" (`yeniden: true`) çıkar. Bu düğme ek bir satırla aynı onay penceresini açar.

  **Neden:** kayıt varken `yeniden: false` gönderilirse ön kontrol belirteç vermez (`durum: var`). Elle kayıtta yeniden yazmak zaten otomatiğe dönmektir. **Yanlışsa maliyeti:** düşük.
- **Karar: iş istekleri sayfa düzeyindeki `run` yerine doğrudan `send` ile gider.** Akış `useApprovedJob` ve özel `Send` ile kurulur (FLUX önizleme deseni). Hatalar pencerede kalır.
  - 412 ve 409'da düğme "Yeniden dene" olur ve aynı belirteçle yeniden dener. Arka uç belirteci yalnız iş başlayınca harcar, bu kodda doğrulandı.
  - 428'de düğme "Ön kontrolü yenile" olur ve yeni `dry_run` ister.

  **Yanlışsa maliyeti:** yok. Kalıp mevcut.
- **Karar: iş akışı (`useStudioJob('Çekim promptu')`) Storyboard düzeyinde tutulur.** Tek plan ve toplu iş aynı akışı paylaşır. İş bitince durum yeniden okunur ve sonuç alanda görünür. **Neden:** plan değişince akış kopmaz (`kodJob` deseni).
- **Karar: alan sağ inspector sütununda, `ShotChain`'den sonra ayrı bir panel olarak durur.** Panelde rozet ve uyarılar görünür. "Bölümler" ve "Çekime gidecek tam metin" ayrı, varsayılan kapalı `<details>` içindedir. Başlıklar Türkçe, metin `lang="en"`. `subject_etiket` ve `environment_etiket` gösterilmez.
- **Karar: elle düzenleme kayıtlı `kayit.metin` ile açılır; kayıt yoksa alan boş açılır.** **Neden:** `son_prompt` H3 sarmalayıcısını taşır ve çekimde zengin metin yeniden sarmalanır. Kopyalansaydı çift sarmalama olurdu. **Yanlışsa maliyeti:** kayıtsız planda yönetmen sıfırdan yazar.
- **Karar: pilot gösterimi `[prompt]` önekli uyarıları ayrı bir "Çekim promptu (n)" açılırına alır.**
  - Önek atılır ve satır adım adıyla gösterilir.
  - "yazılamadı" satırı `ink-bad` ile işaretlenir.
  - Diğer uyarılar eski "Uyarılar" listesinde kalır.
  - `historyRows` içinde `prompt_zengin` adımının adı yoksa "Çekim promptu" yazılır.
- Hiçbir kod onay, karar ya da pilot olayı yazmaz. Bu alan yalnız prompt üretir ya da kaydeder.

## Kaygılar

1. **`GET /pilot` yanıtı `oto.json` içindeki `prompt_zengin` bayrağını taşımıyor.** Bayrağın alanları `hedef`, `uretilen`, `hata` ve `tarih`. `calistirilan` listesi de yanıtta yok. Bu yüzden SPA pilot tarafında yalnız `[prompt]` uyarılarını gösterebiliyor; "N plan yazıldı" özeti yok. Arka uç bu bayrağı `pilot.durum()` çıktısına eklerse SPA'da tek satırlık bir özet eklenebilir.
2. **Tarayıcıda canlı deneme yapılmadı.** 5182/8756 başlatılmadı ve gerçek model çağrısı yapılmadı. Arka uç dalı da main'de değil. Bileşenler sözleşme örnekleriyle sahte `fetch` üzerinden sınandı.
3. **İş bitiş bildirimi yalnız rc'ye bakar.** Toplu işte bazı planlar `durum: hata` alıp rc 0 dönerse `useStudioJob` "Çekim promptu yazıldı." der. Plan hataları iş günlüğünde kalır; ilgili planın rozeti doğruyu gösterir.
4. **Tek ve toplu iş aynı akışı paylaşır.** Biri sürerken diğer düğmeler kapalıdır. Bu, arka uçtaki GPU kirasıyla tutarlı.
5. **`docs/CALISTIRMA-YUZEYI.md` güncellenmedi.** Önceki kod uçları commit'i de bu belgeyi güncellememişti.
6. **TDD notu:** bileşen ve kütüphane testleri koddan önce yazıldı. İlk kırmızı durumları "modül yok" idi. Testlerin anlamlı olduğunu iki davranışı bozarak denedim (`yeniden` gövdesi ve 428 yenileme); ikisinde de testler düştü. Storyboard, pilot ve elle düzenleme düzeltmesinin testleri davranış düzeyinde önce kırmızı koşuldu.

## Ek tur: inceleme düzeltmeleri (`8918449..8e02402`, 4 commit)

| Commit | İçerik |
|---|---|
| 9fc66ed | **I1:** "Eksik promptları yaz" gövdesi `{ sadece_bayat: true, yeniden: true }`. Arka uç argv'si `--hepsi --bayat --yaz --yeniden` olur; pilot da aynı çağrıyı kullanır. `--bayat` elle kayıtları `hedefler` aşamasında dışarıda bırakır. Sonuç: bayat model kayıtları yeniden yazılır, elle kayıtlar her durumda atlanır. |
| 21f3f9a | **Kaygı 2:** `useStudioJob` isteğe bağlı bir özetleyici alır. Özetleyici iş günlüğündeki çok satırlı JSON'dan `planlar` dizisini okur (`promptIsOzeti`). Bitiş metni yazılan plan sayısını ve hata alan her planı nedeniyle verir; neden 160 karakterde kısaltılır. Sonuç okunamazsa varsayılan metin kalır. Durdurulan iş özetlenmez. |
| 82c0e77 | **M6:** uyarılardaki `lang="en"` kaldırıldı. **M7:** iş sürerken elle "Kaydet" kapalı (I2 tetikleyicisini SPA'da kapatır). Yönetmen promptu etkinken "buradaki metin çekime gitmez" notu gösterilir. Plan değişince önceki işin bildirimi temizlenir. |
| 8e02402 | **Kaygı 4:** `docs/CALISTIRMA-YUZEYI.md` güncellendi: 64 KB sınırı, dar gövde kuralı, GET, POST (tek ve toplu) ve PUT satırları. |

- **Testler:** `pnpm tsc --noEmit` temiz. `pnpm vitest run` 74 dosya, 1094 test geçti.
- **Açık:** İnceleme bulguları I2–I9 ve M1–M5, M8–M10 arka uç/CLI işi; bu dalda dokunulmadı.
  - I2'nin kalıcı çözümü arka uçta gerekir: `kaydet`'te `elle_koru`.
  - I3'ün SPA tarafı yalnız boş başlangıçla korunuyor; yapıştırılan sarmalanmış metni arka uç reddetmeli.
- **Not:** İş günlüğünden JSON okuma, CLI'nin `indent=1` çıktısındaki `{` ve `}` satırlarına dayanır. Biçim değişirse özet düşer ve varsayılan metin gösterilir; işlev bozulmaz.
