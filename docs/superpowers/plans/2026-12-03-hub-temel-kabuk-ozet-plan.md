# HUB Temeli, Kabuk, Proje Özeti ve Sağ Panelde Karar: Uygulama Planı (Plan 1/4)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Karar Odası'na HUB görsel temelini, ortak üç kolon iskeletini, yeni üst şeridi, Proje özeti ekranını ve sağ panelde bekleyen karar düzenini eklemek.

**Architecture:** Yeni bileşenler `gui/frontend/src/karar/hub/` ve `gui/frontend/src/karar/ozet/` altında, mevcut `KararOdasi.tsx` kabuğuna bağlanır. Ekranların kendi içleri bu planda değişmez (sonraki planlar). Eski bileşenler `<EskiUyum>` içinde aynen kalır, yalnız isteğe bağlı prop eklenir.

**Tech Stack:** React + TypeScript, Vite (`vite.karar.config.ts`), Vitest + Testing Library, `tsc -b`.

**Spec:** `docs/superpowers/specs/2026-12-03-hub-kalitesi-karar-odasi-design.md` (§5.4, §5.5, §6 aşama 1-2, §10, §11). Referans görseller: `FilmFactory/HUB/*.png` (özellikle `ProjeOzeti.png`, `Pano.png`). Bulgular: `docs/superpowers/audits/2026-12-03-karar-odasi-ui-gap-raporu.md`.

**Planlar:** Plan 1 (bu belge): temel, kabuk, özet, sağ panelde karar. Plan 2: Storyboard, Çekim, Dailies. Plan 3: Animatik, Skor ve ses, Master, Teslim. Plan 4: Başlangıç, Hikâye, Kurgu cilası, Pano/Projeler/Kurulum hizası. Plan 2-4 bu planın `UcKolon`, `SagPanel`, `YerTutucu`, `Rozet` bileşenlerini kullanır; bu yüzden imzalar burada sabitlenir.

## Global Constraints

- Çalışma dizini: `/Users/hazarvolgaekiz/dev/shared/FilmFactory-wt/karar-kuyrugu`, dal `claude/karar-kuyrugu-yeni-on-yuz`. Push ve `main`e alma yok. Her görev ayrı commit; commit mesajı `feat|fix|test|docs(karar): ...` ve sonunda `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`.
- Her görevde sıra: kırmızı test, uygulama, `cd gui/frontend && npx vitest run` (tamamı), `npx tsc -b --noEmit`, sonra 5178'de **yeni sekmede** gözle doğrulama. Hazar'ın açık sekmelerine tıklanmaz.
- Eski bileşenlere yalnız **isteğe bağlı** prop eklenir; eski bileşenler `<EskiUyum>` (`src/karar/eskiUyum.tsx`) içinde kullanılır; `notify` kararlı (useCallback + ref) olmalı.
- Seçenek alanları: 6 ve altı seçenek çip (`role="radiogroup"` + `role="radio"`, sınıf `pick`), uzun liste açılır liste.
- Dil: Türkçe arayüz metni, uzun tire (`—`) yok, "adeta/büyüleyici" gibi klişe yok. Gizli bilgi koda girmez.
- Ortam: Vite 5178 (`vite.karar.config.ts`, `KARAR_API_TARGET=http://127.0.0.1:8747`), arka uç 8747 izole `SINEMA_FILMLER` kökünde. 8742 (canlı) ve 8746 dokunulmaz; `npm run build` yok. macOS: `sed -i ''`.
- Dosya boyutu: yeni dosyalar 400 satırı geçmez; `KararOdasi.tsx` büyümez, mantık yeni dosyalara çıkarılır. Tüm yeni değerler değişmez (immutable) güncellenir.
- Parite belgesindeki hiçbir VAR özellik kaybolmaz; kırılan/çift test, yerine aynı davranışı doğrulayan testle değiştirilir.

## Review Focus

Spec'in ima ettiği ama görevlerin testlerinin kapsamadığı durumlar; her biri sahibi görevde bir testle sabitlenmiştir:

1. Pilot `hata` veya `bitti` durumunda Proje özeti ve şerit çökmez; rozet doğru metni gösterir (Görev 4, 5).
2. İş kuyruğu ucu hata verir / boş döner: sayaç "0 iş sırada" değil, gizlenir ya da "?" gösterir, şerit çalışmaya devam eder (Görev 3).
3. Film adımları henüz yok (`omurga.adimlar` boş) veya `k1`/`k2` adımı bulunmaz: kilit satırı "Bilinmiyor" gösterir, çökmez (Görev 2).
4. Bekleyen kararın adımı hiçbir ekrana eşlenemez (`ekran` yok): karar kartı yine sağ panelde, orta alan Proje özeti olur, karar kaybolmaz (Görev 6).
5. Kaydedilmemiş çalışma varken Proje özeti'ne geçiş: mevcut `ayrilabilir()` onayı sorulur, veri kaybı olmaz (Görev 5).

---

## Dosya yapısı

Yeni:
- `src/karar/hub/UcKolon.tsx`: sol / orta / sağ yerleşim iskeleti.
- `src/karar/hub/SagPanel.tsx`: `Ayrıntı | Gelişmiş` sekmeli sağ panel.
- `src/karar/hub/YerTutucu.tsx`: içerik yokken aynı boyutlu çerçeve + tek eylem.
- `src/karar/hub/Rozet.tsx`: Hazır / Seçili / Bekliyor / Hata rozeti.
- `src/karar/hub/hub.css`: HUB token ve sınıfları (yalnız `hub-` önekli, `tema.css`'e dokunmaz).
- `src/karar/hub/isSayaci.ts` + `useIsSayaci.ts`: "N iş sırada" sayımı.
- `src/karar/hub/HubUstSerit.tsx`: yeni üst şerit.
- `src/karar/ozet/akis.ts`: üretim akışı grupları ve kilit durumları (saf fonksiyonlar).
- `src/karar/ozet/ProjeOzetiEkrani.tsx`: `Proje özeti | Kararlar | İş kuyruğu`.
- `src/karar/hub/KararSahnesi.tsx`: bekleyen karar sağ panelde.

Değişen: `src/karar/KararOdasi.tsx` (kabuk bağlama), `src/karar/main.tsx` (hub.css içe aktarımı), `src/karar/KararOdasi.test.tsx` ve ilgili testler, `docs/superpowers/plans/2026-12-03-karar-odasi-parite.md` (not).

---

### Görev 1: HUB temeli ve ortak iskelet bileşenleri

**Files:**
- Create: `src/karar/hub/UcKolon.tsx`, `SagPanel.tsx`, `YerTutucu.tsx`, `Rozet.tsx`, `hub.css`
- Test: `src/karar/hub/hub.test.tsx`
- Modify: `src/karar/main.tsx` (yalnız `import './hub/hub.css';` satırı, `tema.css`'ten sonra)

**Interfaces:**
- Produces:
  - `UcKolon({ sol?: ReactNode; solBaslik?: string; orta: ReactNode; ortaBaslik?: string; sag: ReactNode }): JSX.Element` (bölgeler `role="region"` ve Türkçe `aria-label`: `solBaslik ?? 'Liste'`, `ortaBaslik ?? 'Çalışma alanı'`, `'Ayrıntı paneli'`; `sol` yoksa iki kolon).
  - `SagPanel({ baslik?: string; ayrinti: ReactNode; gelismis?: ReactNode; eylem?: ReactNode }): JSX.Element` (`role="tablist"` `Ayrıntı | Gelişmiş`; `gelismis` yoksa "Gelişmiş" sekmesi hiç çizilmez; `eylem` panelin altında sabit durur, tek ana eylem düğmesi alanı).
  - `YerTutucu({ baslik: string; aciklama?: string; eylem?: { etiket: string; onClick: () => void; devreDisi?: boolean }; oran?: '16/9' | '4/3' | '1/1' }): JSX.Element`.
  - `Rozet({ durum: 'hazir' | 'secili' | 'bekliyor' | 'hata'; children?: ReactNode }): JSX.Element` (varsayılan metin: Hazır, Seçili, Bekliyor, Hata).

- [ ] **Step 1: Write the failing test** in `hub.test.tsx`: `UcKolon sol verilmezse iki bölge çizer` (3 region vs 2 region sayımı), `UcKolon bölgelere Türkçe aria-label verir`, `SagPanel varsayılan olarak Ayrıntı sekmesini gösterir ve Gelişmiş sekmesine tıklayınca içerik değişir` (`getByRole('tab', { name: 'Gelişmiş' })`, `aria-selected`), `SagPanel gelismis verilmezse Gelişmiş sekmesi yoktur`, `SagPanel eylem alanını sekmeden bağımsız gösterir`, `YerTutucu eylem düğmesi tıklanınca onClick çağrılır ve devreDisi iken çağrılmaz`, `Rozet durum metnini ve sınıfını verir` (`hub-rozet hub-rozet--hazir`).
- [ ] **Step 2: Run** `cd gui/frontend && npx vitest run src/karar/hub/hub.test.tsx`. Expected: FAIL (modül yok).
- [ ] **Step 3: Implement** dört bileşeni imzalarıyla. Sekme durumu yerel `useState`; sekme paneli `role="tabpanel"`. `hub.css`: `--bg:#12100e`, `--accent:#e8a13a` mevcut `tema.css` değişkenlerini yeniden kullanır (yeni renk eklenmez); sınıflar `hub-uckolon` (grid `minmax(220px,22%) 1fr minmax(280px,26%)`, yükseklik `calc(100dvh - var(--hub-ust-yukseklik, 132px))`, bölgeler kendi kaydırmasıyla), `hub-sagpanel`, `hub-yertutucu` (kesik çizgili çerçeve, `aspect-ratio` oran prop'undan), `hub-rozet*`. Ana eylem düğmesi mevcut `btn main` sınıfını kullanır.
- [ ] **Step 4: Run** testler; Expected: PASS. Ardından tam `npx vitest run` ve `npx tsc -b --noEmit` temiz.
- [ ] **Step 5: Commit** `feat(karar): HUB temel bilesenleri (UcKolon, SagPanel, YerTutucu, Rozet)`.

### Görev 2: Üretim akışı grupları ve kilit durumları (saf fonksiyonlar)

**Files:**
- Create: `src/karar/ozet/akis.ts`
- Test: `src/karar/ozet/akis.test.ts`

**Interfaces:**
- Consumes: `OmurgaAdim` (`src/karar/api.ts`: `{ id, ad, durum, ekran, neden?, girdiler? }`).
- Produces:
  - `type AkisGrupAdi = 'Hazırlık' | 'Prodüksiyon' | 'Post ve teslim'`
  - `interface AkisSatiri { ad: string; durum: 'bitti' | 'simdi' | 'bekliyor' | 'bayat'; ozet: string }`
  - `akisGruplari(adimlar: OmurgaAdim[], ekranlar: Record<string, string>): { ad: AkisGrupAdi; satirlar: AkisSatiri[] }[]` (gruplama **ekran adıyla**: Hazırlık = Başlangıç, Hikâye, Storyboard, Animatik; Prodüksiyon = Çekim, Dailies, Kurgu; Post ve teslim = Skor ve ses, Master, Teslim. Look ve Kimlikler Hikâye'ye katılır, ayrı satır olmaz).
  - `kilitDurumu(adimlar: OmurgaAdim[]): { onProduksiyon: 'onayli' | 'acik' | 'bilinmiyor'; goruntu: 'onayli' | 'acik' | 'bilinmiyor' }` (`k1` adımı = Ön prodüksiyon kilidi, `k2` adımı = Görüntü kilidi; `gecti`/`onayli` → `onayli`, adım yoksa `bilinmiyor`, diğer → `acik`).

- [ ] **Step 1: Write the failing test**: `akisGruplari üç grup ve on ekran adını doğru sıralar` (gerçek pilot yanıtı örneğiyle: ekran 1-12 adları Başlangıç…Teslim), `Look ve Kimlikler adımları Hikâye satırına katılır`, `bayat adım satırı bayat olur`, `adimlar boşken üç grup boş satırla döner ve çökmez`, `kilitDurumu k1 gecti ise onProduksiyon onayli`, `kilitDurumu k2 yoksa goruntu bilinmiyor` (Review Focus 3).
- [ ] **Step 2: Run** `npx vitest run src/karar/ozet/akis.test.ts`. Expected: FAIL.
- [ ] **Step 3: Implement** yukarıdaki imzalarla; `BITMIS_DURUMLAR` (`src/karar/ekranlar.ts`) yeniden kullanılır, kopyalanmaz.
- [ ] **Step 4: Run** testler + tam vitest + tsc. Expected: PASS.
- [ ] **Step 5: Commit** `feat(karar): uretim akisi gruplari ve kilit durumu hesabi`.

### Görev 3: "N iş sırada" sayacı

**Files:**
- Create: `src/karar/hub/isSayaci.ts`, `src/karar/hub/useIsSayaci.ts`
- Test: `src/karar/hub/isSayaci.test.ts`, `src/karar/hub/useIsSayaci.test.tsx`

**Interfaces:**
- Consumes: `kuyrukOku(): Promise<KuyrukVerisi>`, `isleriOku(): Promise<IsOzeti[]>` (`src/karar/api.ts`); `KuyrukVerisi.items[].durum`, `IsOzeti.status`.
- Produces:
  - `isSirasi(kuyruk: KuyrukVerisi | null, isler: IsOzeti[] | null): number | null` (bekleyen kuyruk öğeleri + `status === 'running'` işler; ikisi de `null` ise `null`).
  - `useIsSayaci(aralikMs?: number): number | null` (varsayılan 10 000 ms; iki uç da hata verirse `null`; bileşen kalkınca zamanlayıcı temizlenir).

- [ ] **Step 1: Write the failing test**: `isSirasi bekleyen ve çalışan işleri toplar` (örn. 2 bekleyen + 1 running → 3), `isSirasi ikisi de null ise null`, `useIsSayaci uçlar hata verirse null döner ve atmaz` (fetch reddeder; Review Focus 2), `useIsSayaci unmount sonrası zamanlayıcıyı temizler` (fake timers).
- [ ] **Step 2: Run** ilgili test dosyaları. Expected: FAIL.
- [ ] **Step 3: Implement** imzalarla; `useEffect` + `setInterval`, iptal bayrağı, `kuyrukOku` ve `isleriOku` `Promise.allSettled` ile.
- [ ] **Step 4: Run** testler + tam vitest + tsc. Expected: PASS.
- [ ] **Step 5: Commit** `feat(karar): is sirasi sayaci`.

### Görev 4: Proje özeti ekranı

**Files:**
- Create: `src/karar/ozet/ProjeOzetiEkrani.tsx`
- Test: `src/karar/ozet/ProjeOzetiEkrani.test.tsx`

**Interfaces:**
- Consumes: Görev 1 `Rozet`; Görev 2 `akisGruplari`, `kilitDurumu`; `PilotYaniti` (`veri`), `KayitSatiri`; mevcut `UyariCekmecesi`-içeriği için `pilot.gecmis` / `pilot.uyarilar`; mevcut `PilotKontrolu` bileşeni `KararOdasi.tsx` içinde olduğundan **`src/karar/PilotKontrolu.tsx` dosyasına taşınır** (davranış aynı, `export function PilotKontrolu` aynı props).
- Produces: `ProjeOzetiEkrani({ slug, veri, gonderiliyor, onGonder, onEkranAc, onBaslangicAc, sekme, onSekme }): JSX.Element` ile `type OzetSekme = 'ozet' | 'kararlar' | 'is-kuyrugu'`. `onEkranAc(no: number)` bir akış satırına tıklanınca; `onBaslangicAc()` Başlangıç'ı açar; `onGonder` mevcut `gonder(ad, veri?)` imzasıyla aynı.

İçerik: **Proje özeti** sekmesi: başlıkta film adı (`slug`), Üretim akışı (üç grup kartı, her satırda `Rozet` ve ok), kilit satırları ("Ön prodüksiyon kilidi · Onaylı", "Görüntü kilidi · Açık"), "Karar bekleyenler" ve "İş kuyruğu" özet kartları (üçer satıra kadar), brief eksikken Başlangıç'ı öne çıkaran uyarı ("Brief eksik" + "Başlangıç'ı aç"). **Kararlar** sekmesi: bekleyen karar listesi ve geçmiş günlüğü (`pilot.gecmis`, `pilot.uyarilar`), `PilotKontrolu` burada. **İş kuyruğu** sekmesi: `kuyrukOku` ve `isleriOku` listeleri.

- [ ] **Step 1: Write the failing test**: `Proje özeti üç grubu ve kilit durumlarını gösterir` (`getByText('Hazırlık')`, `Prodüksiyon`, `Post ve teslim`, `Ön prodüksiyon kilidi`), `akış satırına tıklayınca onEkranAc ekran numarasıyla çağrılır`, `Kararlar sekmesi pilot geçmişini ve PilotKontrolu gösterir`, `pilot hata durumunda çökmez ve Hata rozeti görünür` (Review Focus 1), `pilot bitti durumunda Teslim satırı bitti rozeti alır`, `brief eksikken Başlangıç'ı aç düğmesi onBaslangicAc çağırır`.
- [ ] **Step 2: Run** `npx vitest run src/karar/ozet/ProjeOzetiEkrani.test.tsx`. Expected: FAIL.
- [ ] **Step 3: Implement** `PilotKontrolu.tsx` taşıması (önce yalnız taşıma, `KararOdasi.tsx` içe aktarır, mevcut testler yeşil kalır), sonra `ProjeOzetiEkrani`. Sekmeler `role="tablist"` (Görev 1'deki `SagPanel` değil, ayrı üst sekme şeridi; sınıf `hub-sekmeler`).
- [ ] **Step 4: Run** testler + tam vitest + tsc. Expected: PASS.
- [ ] **Step 5: Commit** `feat(karar): Proje ozeti ekrani ve PilotKontrolu ayri dosya`.

### Görev 5: Yeni üst şerit ve kabuk bağlama

**Files:**
- Create: `src/karar/hub/HubUstSerit.tsx`
- Modify: `src/karar/KararOdasi.tsx` (üst `<header>` bloğu ve `sahneCiz` girişi), `src/karar/KararOdasi.test.tsx` ve başlığa bağımlı diğer testler
- Test: `src/karar/hub/HubUstSerit.test.tsx`

**Interfaces:**
- Consumes: `EkranSeridi` (değişmez), `TelemetriBandi`, Görev 3 `useIsSayaci`, `UstGezinme`/`PilotDurum` rozeti için mevcut `usePilot` çıktısı.
- Produces: `HubUstSerit({ slug, aktifSayfa, ozetAcik, ozetAdi?: string, ekranlar, gozdeki, serbestGezinme, pilotDurum, isSayisi, onSayfaSec, onOzetAc, onEkranSec, onIsKuyrugu }): JSX.Element`: soldan sağa `Cinema Studio Hub` başlığı, film adı, `Proje özeti` öğesi (şeridin ilk öğesi, sayıya dahil değil), 10 adımlı `EkranSeridi`, sağda pilot durum rozeti (Çalışıyor / Duraklatıldı / Karar bekliyor / Hata / Bitti / Boşta), `TelemetriBandi` ve "N iş sırada" düğmesi (`isSayisi` null ise gizli; tıklanınca `onIsKuyrugu()`).
- `KararOdasi.tsx` kabuk durumu: yeni `ozetSekme: OzetSekme | null` state'i; film açılınca varsayılan `'ozet'`; `ozetSekme !== null` iken `sahneCiz()` yerine `ProjeOzetiEkrani` çizilir; `ekranSec` ve `onBaslangicAc` `ozetSekme`'yi `null` yapar. Proje özeti'ne geçişte mevcut `ayrilabilir()` onayı çalışır (Review Focus 5).

- [ ] **Step 1: Write the failing test**: `HubUstSerit on adımlık şeridi ve Proje özeti öğesini çizer` (şerit `Ekranlar` nav'ı 10 düğme, `Proje özeti` ayrı), `isSayisi null iken sayaç yok`, `isSayisi 3 iken '3 iş sırada' düğmesi onIsKuyrugu çağırır`, `pilot durumu rozeti karar_bekliyor için 'Karar bekliyor' der`, ve `KararOdasi.test.tsx` içinde: `film açılınca ilk ekran Proje özeti` (üç grup görünür), `Başlangıç'ı aç ile Başlangıç ekranı açılır`, `kirli çalışmada Proje özeti'ne geçişte onay sorulur` (window.confirm mock).
- [ ] **Step 2: Run** `npx vitest run src/karar`. Expected: FAIL (yeni testler), mevcut testler Başlangıç'ı ilk ekran varsaydığı için kırılabilir.
- [ ] **Step 3: Implement** `HubUstSerit`; `KararOdasi.tsx` içinde eski `<header>` gövdesini ona taşı. `UyariCekmecesi` ve `PilotKontrolu` üst şeritten kalkar (Proje özeti > Kararlar'a taşındı; `UyariCekmecesi` dosyası silinmez, Kararlar sekmesi kullanır). Mevcut testlerin "ilk ekran Başlangıç" varsayımı: testler `ozetSekme`'yi `null`'a getiren yardımcıyla (örn. `render` sonrası `Başlangıç'ı aç` tıklaması) uyarlanır; davranış kapsamı düşmez.
- [ ] **Step 4: Run** tam vitest + tsc. Expected: PASS. 5178'de yeni sekmede: film açılışı Proje özeti, şerit 10 adım + "N iş sırada", konsol temiz.
- [ ] **Step 5: Commit** `feat(karar): HUB ust seridi ve Proje ozeti acilis ekrani`.

### Görev 6: Bekleyen karar sağ panelde

**Files:**
- Create: `src/karar/hub/KararSahnesi.tsx`
- Modify: `src/karar/KararOdasi.tsx` (`sahneCiz` içindeki `pilot.durum === 'karar_bekliyor'` dalı)
- Test: `src/karar/hub/KararSahnesi.test.tsx`, mevcut `KararOdasi.test.tsx` karar testleri

**Interfaces:**
- Consumes: Görev 1 `UcKolon`, `SagPanel`; `kararBileseni(karar)` (`src/karar/kararlar/index.ts`); `SinopsisKarari`, `MasterKarari`, `SecimKarari`, `OnayKarari` (mevcut props'larıyla, değişmez); `ProjeCalismaAlani` (`saltOkunur`).
- Produces: `KararSahnesi({ slug, veri, gonderiliyor, onGonder, calismaAlani }): JSX.Element` ile `calismaAlani: ReactNode | null`. Orta bölge: `calismaAlani` (karar adımının ekranı, `saltOkunur`) ya da `null` iken Proje özeti kısayolu; sağ bölge: `SagPanel` `ayrinti` = mevcut karar bileşeni (anahtar `${pilot.karar}:${pilot.adim}` aynı), başlık "Yönetmen kararı".
- `KararOdasi.tsx`: `karar_bekliyor` dalı tek bileşene indirgenir: `<KararSahnesi … calismaAlani={ekranNo ? <ProjeCalismaAlani … saltOkunur /> : null} />`; `ekranNo = omurga.adimlar.find(a => a.id === pilot.adim)?.ekran`.

- [ ] **Step 1: Write the failing test**: `karar bekliyorken karar kartı sağ panelde ve çalışma alanı ortada görünür` (`getByRole('region', { name: 'Ayrıntı paneli' })` içinde karar metni), `adım ekrana eşlenemezse karar yine sağ panelde ve orta alan Proje özeti kısayoludur` (Review Focus 4), `karar_ver olayı mevcut onKarar ile aynı yükle gönderilir` (SecimKarari örneğiyle `gonder('karar_ver', …)` argümanı birebir), `sinopsis, master, secim, onay dört tür de render edilir`.
- [ ] **Step 2: Run** `npx vitest run src/karar/hub/KararSahnesi.test.tsx src/karar/KararOdasi.test.tsx`. Expected: FAIL.
- [ ] **Step 3: Implement** `KararSahnesi`; `KararOdasi.tsx` karar dalını ona indir (mevcut dört bileşen çağrısı `KararSahnesi` içine taşınır, props eşlemesi birebir).
- [ ] **Step 4: Run** tam vitest + tsc. Expected: PASS. 5178'de: izole kökte pilotu karar bekleyen duruma getirmek GPU gerektiriyorsa yalnız birim test ve bileşen düzeyinde doğrula, Hazar'a "canlı doğrulama için karar bekleyen film gerekir" notu düş.
- [ ] **Step 5: Commit** `feat(karar): bekleyen karar sag panelde (KararSahnesi)`.

### Görev 7: Doğrulama, belge ve devir notu

**Files:**
- Modify: `docs/superpowers/plans/2026-12-03-karar-odasi-parite.md` (yeni bölüm "HUB Plan 1 durumu"), `FilmFactory/HANDOFF.md` (en üst bölüm)

- [ ] **Step 1:** `cd gui/frontend && npx vitest run && npx tsc -b --noEmit`. Expected: tüm test geçer, tsc temiz.
- [ ] **Step 2:** 5178'de yeni sekmede 1440x900: Proje özeti, Kararlar, İş kuyruğu sekmeleri, şerit, sayaç; `HUB/ProjeOzeti.png` ile yan yana karşılaştır, fark listesi belgeye yazılır. Konsol temiz.
- [ ] **Step 3:** GAP raporundaki DOM sayımı betiği çalıştırılır; Proje özeti ve şerit tekrarsız.
- [ ] **Step 4: Commit** `docs(karar): HUB Plan 1 dogrulama kaydi ve devir notu`.

---

## Self-review

- **Spec kapsamı:** §5.4 üst şerit (Görev 5), §5.5 Proje özeti, Kararlar, İş kuyruğu (Görev 4), §6 aşama 1 temel ve iskelet (Görev 1), §6 aşama 2 (Görev 3-5), §11 bekleyen karar sağ panelde (Görev 6), §10/3 şerit durumları korunur (Görev 5: `EkranSeridi` değişmez). §5.1-5.3, §5.6 ve §6 aşama 3-5 sonraki planlarda.
- **Sapma notu:** Spec §5.5 "pilot kontrolü Kararlar/Proje özeti sekmelerine taşınır" der; burada pilot **durum rozeti** üst şeritte kalır, **kontrol düğmeleri** (kip, başlat/duraklat) Kararlar sekmesine taşınır. Hazar onayı: §11'deki "pilot durumları üst şeritte rozet" ile uyumlu.
- **Tip tutarlılığı:** `OzetSekme`, `UcKolon`, `SagPanel`, `YerTutucu`, `Rozet`, `akisGruplari`, `kilitDurumu`, `isSirasi`, `useIsSayaci`, `HubUstSerit`, `KararSahnesi` adları görevler arasında aynıdır.
- **Oran:** Görev başına kod gövdesi yok; imza, test adı ve doğrulama komutu var.
