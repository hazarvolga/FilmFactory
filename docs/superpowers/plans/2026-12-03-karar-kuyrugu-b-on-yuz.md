# Karar kuyruğu B: yeni ön yüz Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Pilot durumunu çizen, yalnız o anki karar ekranını gösteren, 12 ekran butonuyla geçmişe dönülebilen yeni tek sayfalık ön yüz.

**Architecture:** Mevcut Vite projesine ikinci bir giriş noktası (`karar.html` → `src/karar/`) eklenir; eski ön yüz dokunulmadan kalır. Ön yüz kendi hesap yapmaz: `GET /api/projects/{slug}/pilot` ne diyorsa onu çizer, kullanıcı eylemlerini `POST /api/projects/{slug}/pilot/olay` ile gönderir. Görünüş, spec'in yanındaki prototiple aynıdır.

**Tech Stack:** React 19, TypeScript, Vite, Vitest + Testing Library (jsdom).

**Spec:** `docs/superpowers/specs/2026-12-03-karar-kuyrugu-on-yuz-design.md` (§5); prototip `docs/superpowers/specs/2026-12-03-karar-kuyrugu-prototip/index.html`. **Önkoşul:** Plan A (`2026-12-03-karar-kuyrugu-a-backend.md`) Task 6 bitmiş olmalı (API biçimi oradan).

## Global Constraints

- Renk ve yazı tipi yalnız `src/karar/tema.css` içindeki `:root` tokenlarından; tokenlar prototipteki değerlerin aynısı (`--bg:#12100e`, `--panel:#1a1714`, `--panel-2:#221e1a`, `--text:#f2ece1`, `--muted:#a89f90`, `--accent:#e8a13a`, `--on-accent:#1b1305`, `--danger:#e58a78`, `--ok:#9cc98a`).
- Köşeler keskin: `border-radius: 0` her yerde (yalnız bekleme göstergesi yuvarlak).
- Tam ekran: içerik pencere genişliğinde (32 px kenar boşluğu), sayfa pencere boyunda; metin blokları en fazla `75ch`.
- Animasyonda yalnız `transform`/`opacity`; ekran geçişi View Transitions; `prefers-reduced-motion: reduce` ise animasyon yok. Her etkileşimli öğede anında görünen `:focus-visible`.
- Etiketler gerçek adlardır (backend'in döndürdüğü `ekranlar` ve `omurga.adimlar[].ad`); ön yüz adım adı uydurmaz.
- Metinlerde uzun tire ve klişe yok; büyük harfli takipli etiket yok.
- Canlı 8742 ve `npm run build` yok. Geliştirme: `npx vite --config vite.karar.config.ts` (port 5176, `/api` → `http://127.0.0.1:8745`).
- Testler: `cd gui/frontend && npx vitest run src/karar`; tip denetimi `npx tsc -b --noEmit`.

## Review Focus

1. Backend'e ulaşılamazsa ya da 5xx dönerse: sayfa boş kalmaz, "Pilot durumu okunamadı" ve yeniden dene butonu görünür (Task 2 testine eklendi).
2. Kullanıcı karar ekranındayken pilot durumu yoklamayla yenilenirse: yazdığı not ve seçimi kaybolmaz (Task 4 testine eklendi).
3. Aynı karar butonuna art arda iki kez basılırsa: tek olay gönderilir, buton istek sürerken kapalıdır (Task 4).
4. `karar_verisi` beklenen alanı içermezse (ör. master yolu yok): ekran çökmez, eksik parça yerine açıklama gösterilir (Task 5).
5. URL'de `?film=` yoksa: proje seçilmedi mesajı ve proje listesine bağlantı (Task 1).

---

### Task 1: Giriş noktası, tema ve iskelet

**Files:**
- Create: `gui/frontend/karar.html`, `gui/frontend/vite.karar.config.ts`, `gui/frontend/src/karar/main.tsx`, `gui/frontend/src/karar/tema.css`, `gui/frontend/src/karar/KararOdasi.tsx`
- Test: `gui/frontend/src/karar/KararOdasi.test.tsx`

**Interfaces:**
- Produces: `export function KararOdasi(props: { slug: string | null }): JSX.Element`; `main.tsx` slug'ı `new URLSearchParams(location.search).get('film')` ile okur.
- `vite.karar.config.ts`: `vite.config.ts`'teki react eklentisi ve test ayarı + `server.port 5176`, `strictPort`, proxy `/api` → `http://127.0.0.1:8745`, `build.rollupOptions.input = 'karar.html'`.

- [ ] **Step 1: Failing test**: `render(<KararOdasi slug={null} />)` → "Proje seçilmedi" metni ve `href="/"` bağlantısı.
- [ ] **Step 2: Run** `npx vitest run src/karar/KararOdasi.test.tsx`, expect FAIL
- [ ] **Step 3: Implement** iskelet (başlık satırı, şerit yeri, sahne yeri, alt bilgi), `tema.css` (prototipin CSS'i token adlarıyla, `--r:0`)
- [ ] **Step 4: Run, expect PASS**; `npx vite --config vite.karar.config.ts` açılıp `http://localhost:5176/karar.html?film=test-001` iskeleti gösterir
- [ ] **Step 5: Commit** `feat(gui): karar odasi giris noktasi ve tema`

---

### Task 2: API istemcisi ve `usePilot`

**Files:**
- Create: `gui/frontend/src/karar/api.ts`, `gui/frontend/src/karar/usePilot.ts`
- Test: `gui/frontend/src/karar/usePilot.test.tsx`

**Interfaces:**
- Produces (`api.ts`):

```ts
export type PilotDurum = 'bosta' | 'calisiyor' | 'karar_bekliyor' | 'duraklatildi' | 'hata' | 'bitti';
export type OlayAdi = 'basla' | 'duraklat' | 'devam' | 'durdur' | 'geri_sar' | 'karar_ver';
export interface KayitSatiri { adim: string; ad?: string; soz?: string; kaynak?: 'yonetmen' | 'otomatik'; metin?: string }
export interface Pilot { durum: PilotDurum; adim: string | null; karar: string | null; sor: string[];
  gecmis: KayitSatiri[]; uyarilar: KayitSatiri[]; teslim: { codec: string; boyut: string } | null; son_hata: string | null }
export interface OmurgaAdim { id: string; ad: string; durum: string; ekran: number; neden?: string }
export interface PilotYaniti { pilot: Pilot; omurga: { adimlar: OmurgaAdim[]; siradaki: string | null; kip: 'otomatik' | 'yonetmen' };
  ekranlar: Record<string, string>; karar_verisi?: Record<string, unknown> }
export function pilotOku(slug: string): Promise<PilotYaniti>;
export function olayGonder(slug: string, ad: OlayAdi, veri?: Record<string, unknown>): Promise<PilotYaniti>;
```

  Medya yolları için mevcut `mediaUrl` (`src/api.ts:94`) içe aktarılır.
- Produces (`usePilot.ts`): `export function usePilot(slug: string): { veri: PilotYaniti | null; hata: string | null; gonder: (ad: OlayAdi, veri?: Record<string, unknown>) => Promise<void>; gonderiliyor: boolean; yenile: () => void }`. Yoklama: `calisiyor` iken 1000 ms, diğer durumlarda 5000 ms; sekme gizliyken durur.

- [ ] **Step 1: Failing tests** (`fetch` sahte, sahte zamanlayıcı)
  - `calisiyor` yanıtında 1 sn sonra ikinci istek atılır; `karar_bekliyor`da 1 sn sonra atılmaz.
  - 500 yanıtında `hata === 'Pilot durumu okunamadı'`, `veri` önceki değerini korur.
  - `gonder` sürerken `gonderiliyor === true`; ikinci `gonder` çağrısı istek atmaz.
- [ ] **Step 2: Run, expect FAIL**
- [ ] **Step 3: Implement**
- [ ] **Step 4: Run, expect PASS**
- [ ] **Step 5: Commit** `feat(gui): karar odasi api istemcisi ve usePilot`

---

### Task 3: Ekran şeridi, sakin durum ve uyarı çekmecesi

**Files:**
- Create: `gui/frontend/src/karar/ekranlar.ts`, `gui/frontend/src/karar/EkranSeridi.tsx`, `gui/frontend/src/karar/SakinDurum.tsx`, `gui/frontend/src/karar/UyariCekmecesi.tsx`
- Test: `gui/frontend/src/karar/ekranlar.test.ts`, `gui/frontend/src/karar/EkranSeridi.test.tsx`, `gui/frontend/src/karar/UyariCekmecesi.test.tsx`

**Interfaces:**
- Produces:
  - `export interface EkranDurumu { no: number; ad: string; durum: 'bitti' | 'simdi' | 'gelecek'; oran: number; neden: string | null }`
  - `export function ekranOzeti(adimlar: OmurgaAdim[], ekranlar: Record<string, string>, simdiki: string | null): EkranDurumu[]` (12 öğe; `simdi` ekranın `oran`ı o ekranda bitmiş adım / toplam; `gelecek` için `neden = "Önce <şimdiki ekran adı> tamamlanmalı"`; `simdiki` null ve hepsi bitmişse hepsi `bitti`)
  - `export function durumSatiri(adimlar: OmurgaAdim[], ekranlar: Record<string,string>, simdiki: string | null, gozdeki: number | null): string` → `"Ekran 5 / 12: Storyboard. Adım 19 / 37: Keyframe'ler"`; geçmiş ekran açıkken `"Ekran 2: Hikâye (geçmiş). Pilot duraklatıldı, adım 19 / 37 bekliyor."`
  - `EkranSeridi({ ekranlar: EkranDurumu[]; gozdeki: number | null; onSec: (no: number) => void })`: 12 düz, keskin köşeli `button`; `gelecek` → `disabled` ve `title=neden`; `simdi` → `aria-current="step"` ve alt kenarda `transform: scaleX(oran)` çubuğu; `gozdeki` → ters renk.
  - `SakinDurum({ baslik: string; alt: string })`: dönen gösterge + iki satır; pilot `calisiyor` iken şu anki adımın adı ve `neden`/alt metni.
  - `UyariCekmecesi({ uyarilar: KayitSatiri[]; gecmis: KayitSatiri[] })`: buton "Uyarılar (n) ve karar günlüğü" ya da sayı yoksa "Uyarılar ve karar günlüğü"; `<dialog>` içinde "Teknik uyarılar" ve "Karar günlüğü"; otomatik kararlar "Pilot:" önekli.

- [ ] **Step 1: Failing tests**
  - `ekranOzeti` test-001 benzeri 37 adımlık listede `simdiki="keyframes"` için: ekran 1–4 `bitti`, 5 `simdi` (oran 4/7 yerine o ekrandaki gerçek sayı), 6–12 `gelecek` ve 6'nın nedeni "Önce Storyboard tamamlanmalı".
  - `durumSatiri` iki biçimi tam metinle.
  - `EkranSeridi`: gelecek buton tıklanınca `onSec` çağrılmaz; bitmiş buton tıklanınca `onSec(2)`.
  - `UyariCekmecesi`: 2 uyarı + 1 otomatik karar → buton metni "Uyarılar (2) ve karar günlüğü", günlükte "Pilot: K2: kurgu kilidi".
- [ ] **Step 2: Run, expect FAIL**
- [ ] **Step 3: Implement**
- [ ] **Step 4: Run, expect PASS**
- [ ] **Step 5: Commit** `feat(gui): ekran seridi, sakin durum, uyari cekmecesi`

---

### Task 4: Sinopsis kararı

**Files:**
- Create: `gui/frontend/src/karar/kararlar/SinopsisKarari.tsx`
- Test: `gui/frontend/src/karar/kararlar/SinopsisKarari.test.tsx`

**Interfaces:**
- Produces: `SinopsisKarari({ veri: { metin: string }; gonderiliyor: boolean; onKarar: (v: { karar: 'sinopsis'; not: string; metin?: string }) => void; onYenidenYaz: () => void })`.
- Metinler (spec §5.2): başlık "Sinopsis"; açıklama "Sinopsis taslağı yazıldı. Okuyup düzenleyin, sonra onaylayın. Onaylarsanız pilot mastera kadar durmaz; H3 çekimi GPU bütçesi içinde kendiliğinden başlar."; not alanı yer tutucusu "Onay notu zorunlu: hikâye onayı sizin sözünüzle kaydedilir."; ana buton "Sinopsisi onayla ve mastera kadar ilerle"; ikincil "Yeniden yaz". Metin düzenlenmişse `metin` alanıyla gönderilir.
- Not ve düzenleme durumu bileşen içinde tutulur; üst bileşen her yoklamada yeniden çizse de `key` aynı karar için sabit kalır (`key={pilot.karar + pilot.adim}`).

- [ ] **Step 1: Failing tests**
  - Not boşken ana buton `disabled`; "Uygun" yazınca açılır; tıklayınca `onKarar({karar:'sinopsis', not:'Uygun'})`.
  - Yalnız boşluk yazılırsa buton kapalı kalır.
  - `gonderiliyor` true iken buton kapalı (çift tıklama tek olay).
  - Aynı `veri` ile yeniden çizimde yazılan not korunur.
- [ ] **Step 2: Run, expect FAIL**
- [ ] **Step 3: Implement**
- [ ] **Step 4: Run, expect PASS**
- [ ] **Step 5: Commit** `feat(gui): sinopsis karar ekrani`

---

### Task 5: Master ve teslim formatı kararı

**Files:**
- Create: `gui/frontend/src/karar/kararlar/MasterKarari.tsx`, `gui/frontend/src/karar/kararlar/SecimKartlari.tsx`
- Test: `gui/frontend/src/karar/kararlar/MasterKarari.test.tsx`

**Interfaces:**
- Produces:
  - `SecimKartlari<T extends string>({ etiket: string; secenekler: { deger: T; ad: string }[]; secili: T; kapali?: boolean; onSec: (d: T) => void })`: `role="radiogroup"`, keskin köşeli kartlar; Task 6'da da kullanılır.
  - `MasterKarari({ slug: string; veri: { master?: string; olcum?: Record<string, unknown>; codecler: string[]; boyutlar: string[] }; gonderiliyor: boolean; onKarar: (v: { karar: 'master_teslim'; codec: string; boyut: string }) => void; onKurguyaDon: () => void })`.
- Codec görünen adları: `hevc10` → "10-bit HEVC (hvc1, yuv420p10le)", `prores` → "Apple ProRes 422 HQ", `h264` → "H.264 8-bit Rec.709". Boyut adları: `1920x1080` → "1080p (1920×1080)", `2560x1440` → "1440p / 2K (2560×1440)", `3840x2160` → "4K (3840×2160)", `1920x804` → "1080p (1920×804)", `3840x1608` → "4K (3840×1608)". Varsayılan seçim `hevc10` ve listedeki en büyük boyut.
- `<video controls src={mediaUrl(slug, veri.master)}>`; `ended` olayı gelene kadar seçim kartları ve "Bu formatta teslim et" kapalı, yanında "Format seçimi izledikten sonra açılır."; sonra "İzlendi ✓". `veri.master` yoksa video yerine "Master önizlemesi bulunamadı" ve seçim kapalı kalır.

- [ ] **Step 1: Failing tests**
  - Başlangıçta ana buton kapalı; `fireEvent.ended(video)` sonrası açık; varsayılan seçimle tıklayınca `onKarar({karar:'master_teslim', codec:'hevc10', boyut:'3840x2160'})`.
  - ProRes seçilince gönderilen codec `prores`.
  - `veri.master` yoksa "Master önizlemesi bulunamadı" görünür ve buton kapalı kalır.
- [ ] **Step 2: Run, expect FAIL**
- [ ] **Step 3: Implement**
- [ ] **Step 4: Run, expect PASS**
- [ ] **Step 5: Commit** `feat(gui): master onizleme ve teslim formati karari`

---

### Task 6: Seçim ve onay kararları (Değiştir ve yönetmen kipi için)

**Files:**
- Create: `gui/frontend/src/karar/kararlar/SecimKarari.tsx`, `gui/frontend/src/karar/kararlar/OnayKarari.tsx`, `gui/frontend/src/karar/kararlar/index.ts`
- Test: `gui/frontend/src/karar/kararlar/SecimKarari.test.tsx`, `gui/frontend/src/karar/kararlar/OnayKarari.test.tsx`

**Interfaces:**
- Produces:
  - `SecimKarari({ slug; karar: 'look_oneri' | 'keyframes' | 'cekim' | 'dailies'; veri; gonderiliyor; onKarar })`. Gönderilen `veri` Plan A Task 3 `karar_uygula` biçimiyle aynı: `look_oneri {kilit_notu}` (not zorunlu, ekranda Look DNA alanları tanım listesi), `keyframes {aday}` (aday görselleri ve `sorunlar` metni), `cekim {katman}` ("Orta (960×544)", "Kilit (1344×768)", GPU tahmini ve "GPU kullanır. Başka bir çekim çalışıyorsa sıra bekler."), `dailies {take, durum}` ("İzledim" demeden SECILDI/KARARSIZ/RED kapalı).
  - `OnayKarari({ karar: string; ad: string; veri: { ozet: string }; gonderiliyor; onKarar: (v: { karar: string; not: string }) => void })`: Karar A, niyet, K1, K2, K3 için; not zorunlu, ana buton "Onayla".
  - `kararlar/index.ts`: `export function kararBileseni(karar: string): 'sinopsis' | 'master' | 'secim' | 'onay'`.

- [ ] **Step 1: Failing tests**: her seçim türü için doğru alanla `onKarar`; dailies'te "İzledim" öncesi butonlar kapalı; OnayKarari'nda not zorunlu.
- [ ] **Step 2: Run, expect FAIL**
- [ ] **Step 3: Implement** (`SecimKartlari` Task 5'ten)
- [ ] **Step 4: Run, expect PASS**
- [ ] **Step 5: Commit** `feat(gui): secim ve onay karar ekranlari`

---

### Task 7: Geçmiş ekran, hata ekranı ve sayfanın birleşmesi

**Files:**
- Create: `gui/frontend/src/karar/GecmisEkran.tsx`, `gui/frontend/src/karar/HataEkrani.tsx`
- Modify: `gui/frontend/src/karar/KararOdasi.tsx`
- Test: `gui/frontend/src/karar/GecmisEkran.test.tsx`, `gui/frontend/src/karar/KararOdasi.test.tsx`

**Interfaces:**
- Produces:
  - `GecmisEkran({ no: number; ad: string; adimlar: OmurgaAdim[]; gecmis: KayitSatiri[]; uyarilar: KayitSatiri[]; onDon: () => void; onDegistir: (ilkAdim: string) => void })`: başlık ekran adı; açıklama "Bu ekran tamamlandı. Değiştirirseniz sonraki adımlar bayat olur ve pilot buradan yeniden ilerler."; adım listesi ("Tamam" / "Kararınız: …" / "Pilot, …" / uyarı); butonlar "Pilota dön" (ana) ve "Değiştir".
  - `HataEkrani({ adim: OmurgaAdim; neden: string; onYenidenDene: () => void })`.
  - `KararOdasi` akışı: `pilot.durum` → `bosta`: "Otomatik pilotu başlat" butonu (`basla`); `calisiyor`: `SakinDurum`; `karar_bekliyor`: `kararBileseni(pilot.karar)`; `hata`: `HataEkrani`; `bitti`: "Teslim hazır" ve teslim özeti. Şeritten geçmiş ekran seçilince önce `duraklat` gönderilir, `GecmisEkran` açılır; "Pilota dön" ya da şu anki ekran butonu `devam` gönderir; "Değiştir" `geri_sar {adim: ilkAdim}` gönderir.

- [ ] **Step 1: Failing tests** (`fetch` sahte, Plan A Task 4 `durum` biçiminde sabit yanıtlar)
  - `karar_bekliyor/sinopsis` yanıtında Sinopsis ekranı; onay → `POST .../pilot/olay` gövdesi `{"ad":"karar_ver","veri":{"karar":"sinopsis","not":"Uygun"}}`.
  - Bitmiş "Hikâye" butonuna tıklayınca önce `duraklat`, sonra Hikâye görünümü; "Değiştir" → `{"ad":"geri_sar","veri":{"adim":"anlatim"}}`.
  - `hata` yanıtında nedeni gösteren hata ekranı.
  - Backend 500 → "Pilot durumu okunamadı" ve "Yeniden dene".
- [ ] **Step 2: Run, expect FAIL**
- [ ] **Step 3: Implement**
- [ ] **Step 4: Run** `npx vitest run src/karar` ve `npx tsc -b --noEmit`: PASS, tip hatası yok
- [ ] **Step 5: Commit** `feat(gui): karar odasi akisi, gecmis ekran ve hata ekrani`

---

### Task 8: Tarayıcıda doğrulama

**Files:**
- Modify: `.claude/launch.json` (yerel, commit edilmez): `karar-onizleme` girdisi, `npx vite --config vite.karar.config.ts --host 127.0.0.1 --port 5176 --strictPort`

- [ ] **Step 1:** 8745 backend (worktree'den, `SINEMA_FILMLER` scratch kökü) ve 5176 ön yüz açılır; yeni bir test filmi GUI'den açılır, kip otomatik.
- [ ] **Step 2:** "Otomatik pilotu başlat" → sinopsis ekranı gelir; başka hiçbir ekranda durmadığı izlenir (GPU adımı gelmeden önce kullanıcıdan süre tahminiyle açık onay alınır, proje kuralı).
- [ ] **Step 3:** Hallmark sloplint: `node ~/.claude/skills/hallmark/scripts/sloplint.mjs gui/frontend/src/karar/tema.css --scope app` → 0 FAIL.
- [ ] **Step 4:** Ekran görüntüleriyle sonuç kullanıcıya gösterilir; commit yok (yalnız doğrulama).
