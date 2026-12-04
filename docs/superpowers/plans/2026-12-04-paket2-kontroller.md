# Paket 2: Pilot geçmişi, Look DNA kilidi, kod render ve tam çekim (SPA) Uygulama Planı

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development. Adımlar `- [ ]` ile izlenir.

**Hedef:** Pilotlu akışta da eksik kalan dört kontrol SPA'ya gelsin: karar günlüğü ve "bu aşamadan yeniden ilerle", Look DNA kilitle/aç, kod planı render, tek plan tam H3 çekimi başlat/durdur.

**Mimari:** Arka uç değişmez; uçların hepsi var ve Paket 1 ile belirteçli (`kod/render`, `shoot/start`). İş yalnız `codex-gui-spa` içinde: her görev kendi proxy kuralını, onu kullanan bileşenle birlikte ekler (`lib/proxy-policy.ts` dosya başı kuralı). GPU işleri var olan `useApprovedJob` (ön kontrol → kanıt → açık onay → iş) ve `ConfirmDialog` ile yürür; iş akışı `useStudioJob` ile izlenir.

**Teknoloji:** Next 16 SPA, React, vitest.

**Kaynak:** `docs/superpowers/eski-gui-spa-envanter.md` §6, §18, §20.3, §22 (kesin P1 maddeleri). Arka uç sözleşmeleri: `gui/backend/routes/pilot.py:28` (`geri_sar` olayı, `veri.adim`), `skills/sinema-studyo/scripts/pilot.py:229-246`, `gui/backend/routes/look_dna.py:40-46,99-121`, `gui/backend/routes/shoot.py:60-71,96-106,398-405,717-775`.

## Genel Kısıtlar
- Dal: `feat/paket2-kontroller` (SPA deposunda ve plan belgesi için FilmFactory'de, main'den).
- Arka uç, skill ve eski GUI'ye dokunulmaz. 8742 ve 8756 yeniden başlatılmaz; SPA 5182 sıcak yenilenir.
- Ajan onay yazmaz, not uydurmaz, `--kapi-atla` kullanmaz; `h3_lisans_kabul` asla otomatik geçmez. Düğmeleri yönetmen basar; testler ve canlı denetim hiçbir onay ya da iş başlatma düğmesine basmaz.
- GPU işi yalnız: ön kontrol (dry-run) → `confirm_token` → onay penceresi → ikinci istek. Belirteç yoksa onay düğmesi kapalı.
- Proxy kuralları dar: yalnız gereken yöntem + yol; gövde doğrulayıcısı olan uçlarda bilinmeyen anahtar reddedilir (422, arka uca gitmez).
- `auto_manage_mlx` (osascript ile MLX-Serve'i kapatır) panelden gönderilemez.
- `pnpm run build` ve `pnpm typecheck` yok; `pnpm tsc --noEmit` ve `pnpm vitest run`.
- Metinler Türkçe, "adeta", "büyüleyici" ve uzun tire yok. Dosyalar 400 satırı geçmez: yeni parçalar ayrı bileşen dosyasına.
- Commit sonu: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Push yok.

## Kapsam dışı (bilerek)
- Kod canlı önizleme iframe'i (`shots/{id}/kod-onizleme`): tüm yollara basılan `X-Frame-Options: DENY` (`lib/security-headers.ts`) ve betikli HTML için ayrı güvenlik kararı gerekir. Ayrı iş.
- `look-dna/suggest`, toplu kuyruk, `queue/clean`, bulut çekim düğmesi: P2, sonraki paketler.

## İnceleme Odağı
1. Ön kontrolden sonra yönetmen formdaki bir alanı (şablon, katman, adım, seed) değiştirirse eski belirteç kullanılmamalı: pencere kapanır ya da yeniden ön kontrol ister. Test: alan değişince `confirm` çağrısı eski token'la istek atmaz.
2. Elle yazılmış bir istekle tam çekim gövdesine `auto_manage_mlx` ya da bilinmeyen anahtar eklenirse proxy 422 döner, arka uca istek gitmez. `confirm_token` boş gövde de 422.
3. GPU işi sürerken "Bu aşamadan yeniden ilerle": arka uç `bekleyen_geri_sar` yazar; panel "GPU işi bitince bu aşamaya dönülecek" der, düğme ikinci kez basılamaz, döngü yok.
4. Kilit açma nedeni yalnız boşluksa düğme kapalı; arka uç yine 422 verirse hata metni görünür, kilit durumu değişmez.
5. Çalışan çekim yokken "Çekimi durdur" görünmez: bırakılan `04_cekim/DUR` dosyası sonraki kuyruk çekimini hemen durdurur (`cekim_kuyrugu.py:1052`; yalnız `shoot/start` bu dosyayı siler).

---

### Görev 1: Karar günlüğü ve "Bu aşamadan yeniden ilerle"
**Dosyalar:** Oluştur `components/pilot-history.tsx`; değiştir `components/pilot.tsx` (panelin altına), `lib/pilot.ts` (yardımcı); test `test/pilot-history.test.tsx`.

**Arayüzler:**
- Üretir: `historyRows(state: Data): HistoryRow[]` (`lib/pilot.ts`), `type HistoryRow = { adim: string; ad: string; soz: string; kaynak: 'yonetmen' | 'otomatik' | string; zaman: string; geriSarilabilir: boolean }`. Kaynak: `state.pilot.gecmis` (alanlar `adim, ad, soz, kaynak, zaman`), en yeni üstte. `geriSarilabilir`: adım omurgada var ve sırası `omurga.siradaki`'den sonra değil (arka uç kuralı `pilot.py:233-237`).
- Üretir: `PilotHistory({ state, busy, olay })` bileşeni; `olay(ad, label, veri)` `PilotPanel`'deki fonksiyonun aynısı.

- [ ] Kırmızı testler (`test/pilot-history.test.tsx`):
  - `historyRows` sırası: en yeni üstte; `kaynak: 'otomatik'` satırı "Otomatik" etiketi, `yonetmen` "Yönetmen".
  - Satırdaki "Bu aşamadan yeniden ilerle" önce `ConfirmDialog` açar (destructive), onaysız istek yok; onayda tam olarak `{ ad: 'geri_sar', veri: { adim: '<adim>' } }` gönderilir.
  - `adim === 'sinopsis'` iken pencerede "Sinopsis metni sıfırlanır" satırı var.
  - `state.pilot.bekleyen_geri_sar` doluyken "GPU işi bitince <ad> aşamasına dönülecek." notu görünür ve tüm geri sar düğmeleri kapalı.
  - Gelecekteki adım (siradaki'den sonra) için düğme yok.
- [ ] Uygula: `<details>` "Karar günlüğü (n)"; kart başına ad, söz, kaynak etiketi, saat (`tr-TR`). `pilot.tsx` yalnız `<PilotHistory/>` satırını ekler.
- [ ] `pnpm vitest run test/pilot-history.test.tsx test/pilot.test.tsx` yeşil; commit `feat(pilot): karar gunlugu ve asamadan yeniden ilerle (Paket2 G1)`.

### Görev 2: Look DNA kilitle / kilidi aç
**Dosyalar:** Oluştur `components/look-lock.tsx`; değiştir `components/story.tsx:376-378` (kilit uyarısının yerine bileşen), `lib/proxy-policy.ts` (POST kuralı); test `test/look-lock.test.tsx`, `test/proxy-policy.test.ts`.

**Arayüzler:**
- Üretir: `LookLock({ slug, locked, demo, busy, run, onChanged })`.
- Proxy: POST `^projects/{slug}/look-dna/(lock|unlock)$`.

- [ ] Kırmızı testler:
  - Kilitli değilken "Görsel profili kilitle" → pencerede isteğe bağlı not alanı; onayda gövde `{ not_: '<girilen>' }`, not boşsa `{ not_: '' }`. Pencere açılmadan istek yok.
  - Kilitliyken "Kilidi aç" → zorunlu "Neden" alanı; boş ya da yalnız boşluksa onay düğmesi kapalı; onayda `{ neden: '<kırpılmış>' }` `look-dna/unlock`'a gider.
  - 422 yanıtında hata metni pencerede görünür, `onChanged` çağrılmaz.
  - `demo` iken iki düğme de kapalı.
  - Proxy: `look-dna/lock` ve `look-dna/unlock` POST izinli; `look-dna/suggest` hâlâ izinsiz.
- [ ] Uygula; `story.tsx`'teki "kilitli, salt okunur" uyarısı korunur, yanına bileşen gelir. Başarılı yanıttan sonra `onChanged()` (Hikâye verisini yeniler).
- [ ] Testler yeşil; commit `feat(look): Look DNA kilitle ve gerekceyle kilidi ac (Paket2 G2)`.

### Görev 3: Kod planı render
**Dosyalar:** Oluştur `components/kod-render.tsx`; değiştir `components/capture.tsx` (yalnız `engine === 'kod'` dalında bileşeni çizer), `lib/proxy-policy.ts` (kural + `validKodRender`), `app/api/studio/[...path]/route.ts` (gövde denetimi); test `test/kod-render.test.tsx`, `test/proxy-policy.test.ts`, `test/route-writes.test.ts`.

**Arayüzler:**
- Üretir: `validKodRender(body: unknown): boolean` (`lib/proxy-policy.ts`). İzinli anahtarlar: `plan` (zorunlu, `^[a-z0-9_]+$`i), `sablon` (`pafta|baslik|veri|jenerik|mimari|sahne3d`), `seviye` (`1080p|1440p|4k`), `fps` (tam sayı 1–120), `codec` (`h264|hevc10|prores4444`), `motor` (`cinecode|hyperframes|remotion`), `yazi` (boolean), `dry_run` (boolean), `confirm_token` (dolu string). `dry_run !== true` iken `confirm_token` zorunlu. Başka anahtar yok.
- Proxy: POST `^projects/{slug}/kod/render$`; route bu yolda gövdeyi `validKodRender` ile denetler, geçmezse 422 "Kod render isteği geçersiz."
- Üretir: `KodRender({ slug, shot, raw, demo, busy, run, stream })`. Varsayılanlar: şablon `raw.kod_sablon` yoksa boş (sunucu plan şablonunu seçer), seviye `1080p`, codec `h264`, motor planın `kod_motoru` alanı (yoksa gönderilmez).
- Tüketir: `useApprovedJob` (gövdeye `dry_run` ekleyen varsayılan yol), `useStudioJob` (iş akışı).

- [ ] Kırmızı testler:
  - "Render'ı denetle" → `kod/render` gövdesi `{ plan, sablon?, seviye, codec, motor?, dry_run: true }`; pencerede `estimate` satırı ve `data.uyarilar` satırları.
  - `confirm_token: null` yanıtında onay düğmesi kapalı, `hata`/`stderr` ilk satırı görünür.
  - Onayda aynı gövde `dry_run: false` + `confirm_token` ile gider; dönen `job_id` `stream.setJobId`'ye verilir.
  - Pencere açıkken alan değiştirilemez (pencere modal); kapatılıp alan değiştirilince yeni ön kontrol gerekir (İnceleme Odağı 1).
  - `validKodRender`: geçerli dry-run gövdesi true; `dry_run:false` ve token yok false; bilinmeyen anahtar false; `fps: 0` false; `plan` yok false.
  - Route: geçersiz gövde 422 ve `fetch` çağrılmaz (`test/route-writes.test.ts` deseni).
- [ ] Uygula; `capture.tsx`'teki kod "Kuyruğa ekle" düğmesi kalır, yanına "Render'ı denetle" gelir. Remotion ve şablon kısıtlarını arayüz yeniden yazmaz, ön kontrolün döndürdüğü hata gösterilir.
- [ ] Testler yeşil; commit `feat(cekim): kod plani render, onizleme ve onay (Paket2 G3)`.

### Görev 4: Tek plan tam H3 çekimi başlat / durdur
**Dosyalar:** Oluştur `components/shoot-controls.tsx`; değiştir `components/capture.tsx` (h3 dalı ve kuyruk paneli), `lib/proxy-policy.ts` (`validFullShoot`, `shoot/stop` kuralı), `app/api/studio/[...path]/route.ts`; test `test/shoot-controls.test.tsx`, `test/proxy-policy.test.ts`, `test/route-writes.test.ts`.

**Arayüzler:**
- Üretir: `validFullShoot(body: unknown): boolean`. İzinli anahtarlar: `sadece` (zorunlu, tek plan kimliği `^[a-z0-9_]+$`i), `katman` (`taslak|orta|kilit`), `adim` (`4|6|8`; 4 yalnız `taslak`), `seed` (`^[0-9]{1,20}$`), `zorla` (boolean), `bellek_devri` (boolean), `confirm_token` (dolu string, zorunlu), `onizleme` (yalnız `false`). `auto_manage_mlx`, `secilenler`, `oncelik` yok.
- Route: `shoot/start` gövdesi `previewShoot || fullShoot` ise geçer; değilse 422 "Panelden yalnız tek plan çekimi başlatılabilir."
- Proxy: POST `^projects/{slug}/shoot/stop$`.
- Üretir: `ShootStart({ slug, shot, layer, steps, seed, handoff, demo, busy, run, stream })` ve `ShootStop({ slug, running, demo, busy, run, onChanged })`.
- Tüketir: `useApprovedJob` `preflightRoute: shoot/dry-run`, `route: shoot/start` (Blender deseni, `components/blender.tsx:172-178`).

- [ ] Kırmızı testler:
  - "Çekimi başlat" → önce `shoot/dry-run` gövdesi `{ sadece, katman, adim, seed?, bellek_devri? }`; pencerede çözünürlük, tahmini dakika, boş RAM ve kapalı kapı satırları (`Preparation` ile aynı alanlar). Token yoksa onay kapalı ve kapı/RAM nedeni görünür.
  - Onayda `shoot/start` gövdesi aynı alanlar + `confirm_token`; `auto_manage_mlx` asla yok; dönen `job_id` akışa verilir.
  - `ShootStop` yalnız `running === true` iken çizilir; tıklama pencere açar ("Çalışan take bitince çekim temiz durur."), onayda gövdesiz POST `shoot/stop`.
  - `validFullShoot`: geçerli gövde true; `auto_manage_mlx: true` false; token yok false; `adim: 4` + `katman: 'orta'` false; virgüllü `sadece` false; `onizleme: true` false (o yol `validPreviewShoot`).
  - Route: önizleme gövdesi ve tam gövde geçer, ikisine de uymayan 422 ve `fetch` yok.
- [ ] Uygula; `running`: bu filmin `jobs` listesinde durumu `running` olan çekim işi (`capture.tsx` `jobRows` süzgeci). Kuyruk başlığına `ShootStop` gelir.
- [ ] Testler yeşil; commit `feat(cekim): tek plan tam H3 cekimi baslat ve durdur (Paket2 G4)`.

### Kapanış
- [ ] `pnpm vitest run` (tümü) ve `pnpm tsc --noEmit` temiz.
- [ ] Bağımsız son inceleme (en güçlü model), bulguların tek dalgada düzeltilmesi.
- [ ] 5182'de canlı denetim, yalnız okuma ve ön kontrol: karar günlüğü görünür; kod ve H3 ön kontrol pencereleri açılır, "Vazgeç" ile kapatılır. Onay, kilit, geri sar ve durdur düğmelerine basılmaz.
- [ ] main'e birleştirme için yönetmene sor.
