# Paket 3: Dailies, Kurgu ve Skor kontrolleri Uygulama Planı

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development. Adımlar `- [ ]` ile izlenir.

**Hedef:** Pilotlu akışta da eksik kalan P1'ler SPA'ya gelsin: RED oyu ve RED kapılı seçimde gerekçe, harici take yükleme, kurguda klip bölme/silme/geri al, skor cue planı ve cue müzik üretimi.

**Mimari:** Arka uçta iki küçük güvenlik düzeltmesi (müzik üretim belirteci, yüklenen dosyanın MP4 olduğunun denetimi), geri kalanı `codex-gui-spa` içinde. Her görev kendi proxy kuralını onu kullanan bileşenle birlikte ekler. GPU işi (ACE-Step) `useApprovedJob` + `ConfirmDialog` + `useStudioJob` ile yürür. Take yükleme proxy'de belleğe alınmadan akışla iletilir. Kurgu düzenlemeleri saf fonksiyonlarda (`lib/edit-ops.ts`), geri alma geçmişi istemcide tutulur ve her adım var olan `PUT edit` ile yazılır.

**Teknoloji:** Python (FastAPI, pytest), Next 16 SPA (vitest).

**Kaynak:** `docs/superpowers/eski-gui-spa-envanter.md` §7, §8, §9, §19.4, §20.4, §20.5, §22. Arka uç: `gui/backend/routes/shoot.py:413-416,545-623`, `gui/backend/editors/dailies.py:31-70`, `gui/backend/routes/music.py:35-41,71-76,134-176`. Eski GUI davranışı: `gui/frontend/src/components/DailiesView.tsx:50-72,158-185`, `EditTimeline.tsx:116-164,202-253`.

## Genel Kısıtlar
- Dal: `feat/paket3-dailies-kurgu-ses` (FilmFactory ve SPA, main'den).
- Ajan onay yazmaz, not uydurmaz, `--kapi-atla` kullanmaz. Gerekçe ve oy yalnız yönetmenin yazdığı metindir; arayüz varsayılan gerekçe doldurmaz (eski GUI'deki "Görsel olarak kabul edilebilir" ön dolgusu alınmaz).
- GPU işi yalnız: ön kontrol → `confirm_token` → onay penceresi → ikinci istek. Belirteç yoksa onay kapalı.
- Proxy kuralları dar; gövde ya da sorgu doğrulayıcısı olan uçlarda bilinmeyen anahtar 422 ile reddedilir, arka uca gitmez.
- Gerçek GPU işi, sunucu yeniden başlatma, push yok. Testlerde `runner.start_job` sahtelenir; sahte çağrılırsa test düşer. Testler canlı film verisine (`codex-gui-spa/.runtime/filmler`) dokunmaz.
- `pnpm run build` / `pnpm typecheck` yok; `pnpm tsc --noEmit`, `pnpm vitest run`, arka uç için `vendor/videoturko/.venv/bin/python -m pytest`.
- Türkçe metin; "adeta", "büyüleyici" ve uzun tire yok. Yeni dosyalar 400 satırı geçmez; `components/editing.tsx` (408) bu paketle büyümez, yeni parçalar ayrı dosyaya.
- Commit sonu `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Kapsam dışı (bilerek)
- Take bölme (`split-take`, parti atama), otomatik öneri, RED'leri çöpe taşıma, kurtarma planı, cue QC/düzenle/birleştir/tema onayı, kurgu kısayolları S/Delete/Boşluk, zoom ve V2 katmanı: P2/P3, sonraki paketler.
- Arka uçta RED kapılı seçim için gerekçe zorunluluğu: pilotun otomatik take seçimini etkileyebileceği için bu pakette yalnız arayüz şartı. Ayrı karar.

## İnceleme Odağı
1. 250 MB'lık take yüklemesi proxy'de belleğe alınmaz; yarıda kesilen ya da sınırı aşan yükleme arka uçta take bırakmaz. Test: yükleme yolu `request.body` akışını iletir (`arrayBuffer` çağrılmaz); `content-length` 250 MB'ı aşıyorsa 413 ve `fetch` yok.
2. Uzantısı `.mp4` yapılmış video olmayan dosya → arka uç 422 "MP4 video dosyası değil"; geçici dosya kalmaz.
3. Kurgu başka yerden değişmişken (pilot, ikinci sekme) "Geri al" → eski kurgu üstüne yazılmaz; geçmiş temizlenir ve "Kurgu başka yerde değişti; geri alma geçmişi temizlendi." görünür.
4. Klip bölme oynatma başlığı klip sınırına 4 kareden yakınken ya da kurgu çıktısı kipinde değilken → düğme kapalı ve neden görünür; tek klip kalmışken "Klibi sil" kapalı.
5. Tema onayı kapalı cue için "Müzik üret" → belirteç yok, pencerede kapı nedeni; komut başarısız olduğunda da belirteç yok (arka uç düzeltmesi).

---

### Görev 1: Arka uç: müzik üretim belirteci ve MP4 denetimi
**Dosyalar:** `gui/backend/routes/music.py:155-166`, `gui/backend/routes/shoot.py:545-623`; test `gui/backend/tests/test_music_generate_token.py`, `gui/backend/tests/test_upload_take_mp4.py`.

**Arayüzler:**
- `generate_music` dry-run: `confirm_token` yalnız `code == 0` ve `gate_error` boşken; aksi `None` (Paket 1 fix 4 ile aynı ilke).
- `post_upload_external_take`: akış yazıldıktan sonra, `log_external_take`'ten önce dosyanın 4.–8. baytı `b"ftyp"` değilse dosya silinir ve 422 `"MP4 video dosyası değil."`.

- [ ] Kırmızı testler: dry-run komutu 1 ile biterse `confirm_token is None`; tema kapısı kapalıysa `None`; ikisi de temizse dolu. Yükleme: 200 bayt rastgele veri → 422 ve `04_cekim/takes` altında `.mp4` ya da `.tmp` kalmaz, `take-log.csv` değişmez; `ftyp` başlıklı geçerli küçük MP4 baytı → 200 ve take kaydı. `runner.run_capture`/`start_job` sahte; geçici film dizini (`tmp_path`).
- [ ] Uygula; testler yeşil, `ruff` temiz; commit `fix(guvenlik): muzik uretim belireci ve harici take MP4 denetimi (Paket3 G1)`.

### Görev 2: Dailies RED oyu ve RED kapılı seçimde gerekçe
**Dosyalar:** Oluştur `components/take-vote.tsx`; değiştir `components/dailies.tsx:196-263` (oy düğmeleri bileşene taşınır); test `test/take-vote.test.tsx`.

**Arayüzler:**
- Üretir: `TakeVote({ slug, take, note, decision, demo, busy, run, onSaved })`; `onSaved(decision, note)` var olan `setLastSaved` yerine geçer. Oy ucu ve proxy kuralı var (`PATCH dailies/{take}/vote`).
- Gövde: `{ karar: 'SECILDI' | 'YEDEK' | 'RED', not_: <not> }`.

- [ ] Kırmızı testler:
  - "Ele" (RED) düğmesi gövdesi `{ karar: 'RED', not_ }`; demo'da kapalı.
  - Take'in kare denetimi `RED` iken "Take'i kurguya al" önce pencere açar: "Bu take kalite denetiminden RED aldı. Kurguya almak için gerekçenizi yazın." Gerekçe alanı boş başlar; boş ya da yalnız boşlukken onay kapalı; onayda `{ karar: 'SECILDI', not_: '<kırpılmış gerekçe>' }`. Pencere kapatılırsa istek yok.
  - Denetim `UYARI` ya da boşken seçim penceresiz gider (bugünkü davranış).
  - `run` `undefined` dönerse `onSaved` çağrılmaz, pencere açık kalır ve "Oy kaydedilemedi. Ayrıntı sayfanın üstünde." görünür.
- [ ] Uygula; `dailies.tsx` yalnız bileşeni çağırır ve satır sayısı artmaz. Testler yeşil; commit `feat(dailies): RED oyu ve RED kapili secimde gerekce (Paket3 G2)`.

### Görev 3: Harici take yükleme (akışlı proxy)
**Dosyalar:** Oluştur `components/take-upload.tsx`; değiştir `components/dailies.tsx` (Sıradaki adım panelinin üstüne), `lib/proxy-policy.ts`, `app/api/studio/[...path]/route.ts`; test `test/take-upload.test.tsx`, `test/proxy-policy.test.ts`, `test/route-writes.test.ts`.

**Arayüzler:**
- Proxy: POST `^projects/{slug}/dailies/upload-take$`; `validUploadQuery(query: URLSearchParams): boolean`: `shot_id` zorunlu `^[a-zA-Z0-9_-]{1,64}$`, `source` isteğe bağlı `^(higgsfield|flow|kling|harici)$` (eski GUI değerleri), her anahtar en çok bir kez, başka anahtar yok. `UPLOAD_MAX_BYTES = 250 * 1024 * 1024`.
- Route: bu yolda gövde **okunmaz**; `content-type` `video/mp4` ya da `application/octet-stream` değilse 415; `content-length` yoksa 411, `UPLOAD_MAX_BYTES`'ı aşıyorsa 413 (ikisinde de `fetch` yok); geçerse `fetch(target, { body: request.body, duplex: 'half', ... })`. Akış sayacı (`TransformStream`) sınırı aşınca akışı hata ile keser.
- Üretir: `TakeUpload({ slug, shotId, demo, busy, onUploaded })`. Dosya seçici `accept="video/mp4"`; dosya 250 MB'ı aşarsa istek atılmadan "Dosya en fazla 250 MB olabilir." Kaynak seçimi: Higgsfield (`higgsfield`), Google Flow (`flow`), Kling (`kling`), Harici (`harici`). Arka uç yüklenen take'i `SECILDI` kaydeder (`shoot.py:496`); dosya seçicinin yanında bu yazılır: "Yüklenen take bu planda kurguya seçili olarak eklenir." Yükleme düğmesi bu yüzden onay penceresi açar (plan, dosya adı, boyut, bu cümle); onaysız istek yok. Yükleme var olan `run` yerine doğrudan `fetch` ile yapılır (gövde JSON değil); hata metni yanıttaki `detail`'den gösterilir; başarıda `onUploaded()` (Dailies verisini yeniler).

- [ ] Kırmızı testler:
  - `validUploadQuery`: geçerli sorgu true; `shot_id` yok false; `source=evil` false; ek anahtar false; tekrarlı `shot_id` false.
  - Route: büyük `content-length` 413 ve `fetch` çağrılmaz; `content-type: application/json` 415; geçerli istekte `fetch` `body` olarak akışı alır ve `request.arrayBuffer` çağrılmaz; diğer yazma yollarının 1 MB sınırı değişmez.
  - `TakeUpload`: onay penceresi kapatılırsa istek yok; 251 MB dosyada istek yok ve uyarı; geçerli dosyada URL `…/dailies/upload-take?shot_id=<id>&source=<kaynak>`, yöntem POST, `Content-Type: video/mp4`; 422 yanıtında `detail` metni görünür; başarıda `onUploaded` bir kez.
- [ ] Uygula; testler yeşil; commit `feat(dailies): harici take yukleme, akisli proxy (Paket3 G3)`.

### Görev 4: Kurgu: klip böl, klip sil, geri al / ileri al
**Dosyalar:** Oluştur `lib/edit-ops.ts`, `lib/use-edit-history.ts`, `components/edit-tools.tsx`; değiştir `components/editing.tsx` (`toTimeline` ve `frameTime` `lib/edit-ops.ts`'e taşınır, satır sayısı düşer); test `test/edit-ops.test.ts`, `test/edit-tools.test.tsx`.

**Arayüzler:**
- Üretir (`lib/edit-ops.ts`): `MIN_SPLIT_FRAMES = 4`; `splitAt(klipler: Data[], index: number, frame: number): Data[] | string` (başarıda yeni dizi; aksi Türkçe neden: "Bölme noktası klip sınırına 4 kareden yakın."); ikinci parça `giris: frame`, ilk parça `cikis: frame`, ikinci parçanın `gecis`/`gecis_sn` alanı `null`. `removeAt(klipler: Data[], index: number): Data[] | string` (tek klip kaldıysa "Kurguda en az bir klip kalmalı."). Girdi dizisi değiştirilmez.
- Üretir (`lib/use-edit-history.ts`): `useEditHistory(current: Data[], save: (klipler: Data[], message: string) => Promise<Data | undefined>)` → `{ apply(next, message), undo(), redo(), canUndo, canRedo, notice }`. En çok 50 adım. Her adım `{ before, after }`; `undo` yalnız `current` JSON olarak son `after`'a eşitse `before`'u yazar, değilse geçmişi temizler ve `notice = 'Kurgu başka yerde değişti; geri alma geçmişi temizlendi.'`. Kaydetme başarısızsa (`undefined`) geçmiş değişmez. Var olan sıralama ve kırpma kayıtları da `apply` üzerinden geçer, böylece geri alınabilir.
- Üretir: `EditTools({ ... })`: "Oynatma başlığında böl", "Klibi sil" (onay penceresi, destructive), "Geri al", "İleri al". Bölme yalnız "Kurgu çıktısı" kipinde, oynatma başlığının denk geldiği klipte; kare `entry + round((saniye - start) * fps)`. Kısayollar: Cmd/Ctrl+Z geri al, Shift+Cmd/Ctrl+Z ileri al; odak `input`, `textarea`, `select` içindeyken çalışmaz.

- [ ] Kırmızı testler (`edit-ops`): bölme sonrası iki parça kare toplamı aynı; sınıra 3 kare → neden metni; ilk parça geçişini korur, ikinci `null`; `removeAt` tek klipte neden; girdi diziler değişmez (`Object.freeze` ile).
- [ ] Kırmızı testler (`edit-tools`/hook): böl → `PUT edit` gövdesi `{ klipler: [...] }` iki parçalı; geri al → önceki `klipler`; ileri al → yeniden bölünmüş; dışarıdan değişmiş `current` ile geri al → istek yok ve uyarı (İnceleme Odağı 3); 51. adımda en eski düşer; `textarea` odaktayken Cmd+Z istek atmaz; sil penceresinde Vazgeç istek atmaz.
- [ ] Uygula; testler yeşil; commit `feat(kurgu): klip bol, sil, geri al ve ileri al (Paket3 G4)`.

### Görev 5: Skor: cue planı ve cue müzik üretimi
**Dosyalar:** Oluştur `components/cue-tools.tsx`; değiştir `components/sound.tsx` (cue paneli), `lib/proxy-policy.ts`, `app/api/studio/[...path]/route.ts`; test `test/cue-tools.test.tsx`, `test/proxy-policy.test.ts`, `test/route-writes.test.ts`.

**Arayüzler:**
- Proxy: POST `^projects/{slug}/music/auto-plan$` ve `^projects/{slug}/music/cues/{token}/generate$`. `validMusicGenerate(body: unknown): boolean`: `mod` (`metin|cover`), `aday` (tam sayı 1–4), `seed` (tam sayı 0–2147483647), `yapi` (boolean), `dry_run` (boolean), `confirm_token` (dolu string); `dry_run !== true` iken token zorunlu; başka anahtar yok. Route geçersizde 422 "Müzik üretim isteği geçersiz."
- Üretir: `CuePlan({ slug, hasCues, demo, busy, run, onChanged })`: yalnız cue yokken "Cue planı oluştur" (arka uç yalnız eksik dosyaları yaratır). `CueGenerate({ slug, cueId, demo, busy, run, stream })`: mod (Metin; Cover yalnız ön kontrol izin verirse arka uç karar verir), aday 1–4 (varsayılan 2), yapı (varsayılan açık), seed (boş = otomatik). Ön kontrol satırları: `gate_error`, `stderr`/`stdout` ilk satırları. `job_id` → `useStudioJob('Müzik üretimi', reload)`.

- [ ] Kırmızı testler:
  - `CuePlan`: cue varken çizilmez; tıklamada POST `music/auto-plan`, başarıda `onChanged`.
  - `CueGenerate`: ön kontrol gövdesi `{ mod: 'metin', aday: 2, yapi: true, dry_run: true }` (seed boşsa anahtar yok); `gate_error` doluyken onay kapalı ve neden satırı; onayda aynı gövde `dry_run: false` + token; `job_id` akışa verilir; başarısız onayda pencere açık kalır.
  - `validMusicGenerate`: geçerli true; `aday: 9` false; `mod: 'x'` false; token yok ve `dry_run: false` false; ek anahtar false. Route geçersiz gövdede 422 ve `fetch` yok.
- [ ] Uygula; testler yeşil; commit `feat(ses): cue plani ve cue muzik uretimi (Paket3 G5)`.

### Kapanış
- [ ] Tüm testler: arka uç, SPA vitest + `pnpm tsc --noEmit`, `ruff`. Bilinen düşen yalnız `test_onyuz_sozlesmesi`.
- [ ] Bağımsız son inceleme (en güçlü model) ve tek dalga düzeltme.
- [ ] 8756'yı yeniden başlatmak için yönetmene sor (Görev 1 arka uçta). 5182'de yalnız okuma ve ön kontrol: RED ve gerekçe penceresi açılıp Vazgeç ile kapanır; müzik ön kontrol penceresi açılıp kapanır; take yükleme, oy, bölme, silme ve üretim onayına basılmaz.
- [ ] main'e birleştirme için yönetmene sor.
