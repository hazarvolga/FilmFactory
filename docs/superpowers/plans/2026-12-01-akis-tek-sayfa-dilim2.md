# Akış Tek Sayfa, Dilim 2 (Adım İçerikleri) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Yeni sayfanın (`#/film/<slug>/akis2`) çalışma alanında 8 adımın gerçek araçlarını çalıştırmak: kullanıcı adımlar arasında sayfa değiştirmeden, kayıt ve onayı ayrı, görünür geri bildirimle, kaydedince sıradaki adıma yönlenerek filmi ilerletsin.

**Architecture:** Mevcut `BriefView` (Brief ve Görsel dünya) bileşeni `gomulu` kipiyle çalışma alanına gömülür (kendi üst başlığını ve sekme şeritlerini gizler, adımın alt sekmesini gösterir); iki örnek (brief, mimari) bir kez açılınca bağlı kalır, `hidden` ile saklanır, böylece yarım form adım değişince kaybolmaz. Onay ekranı, kilit geri kapatma, otomatik ilerleme ve canlı yenileme yeni sayfa tarafında yazılır; sunucuda yalnız `kilit_temizle` bağlanır ve 409 iletisi iyileştirilir. Eski ekranlar kalır; dokunuş yalnız `gomulu` prop'u kadardır.

**Tech Stack:** FastAPI (gui/backend), React + Vite + TypeScript (gui/frontend), vitest, pytest (`vendor/videoturko/.venv/bin/python -m pytest skills/sinema-studyo/tests gui/backend/tests mcp/tests`), ruff, tsc, `npm run build`.

**Spec:** `docs/superpowers/specs/2026-12-01-akis-tek-sayfa-design.md` (§7 durumlar, §8 davranış, §9 mimari, §11 dilim 2, §12 kabul). Önceki plan: `docs/superpowers/plans/2026-12-01-akis-tek-sayfa.md` (Dilim 0-1, commitler `6a10d1f..c899a5a`). Gözlem kanıtı: `docs/superpowers/ux-gozlem-amat-7.md`.

## Global Constraints

- `git push` yok; yalnız yerel commit, her görev tek küçük commit, mesaj biçimi `<type>: <description>`.
- `CODEX-HAT.md`'ye dokunulmaz; `docs/superpowers/*.png` izlenmeyen dosyalar olarak kalır; `.superpowers/` izlenmez (rapor dosyası commit edilmez).
- Onay uydurulmaz: hiçbir onay (`akis_onay.json`, `onaylar.json`, `/story/*/approve`, `/akis/onay`) mount, otomatik ilerleme, kilit açma ya da yenileme sırasında çağrılmaz; yalnız kullanıcının açık tıklamasıyla. Testler gerçek film klasörüne değil `tmp_path`/geçici kök kullanır.
- Sert kapılar (bölge, H3 lisans kabulü, GPU) sıra kilidiyle, otomatik ilerlemeyle ya da "geçmek için" tıklamasıyla geçilmez; `kapilar` adımının kilidi arayüzden açılamaz.
- Kullanıcının kaydedilmemiş form girdisi hiçbir yeniden okumayla ezilmez (spec §8).
- Düz, köşeli (border-radius 0), gölgesiz tasarım; renk jetonları mevcut `--as-*`/uygulama jetonları; durum yalnız renkle değil yazıyla.
- Kullanıcıya görünen metin Türkçe, doğru diyakritikle ("Önce", "ayrıntı", "mekân").
- Mevcut ekranlara minimum dokunuş: `BriefView`, `StoryPanel`, `ContinuityForm` yalnız isteğe bağlı `gomulu`/`sekmeKilitli` prop'u alır; varsayılan davranış ve mevcut testler değişmez.
- Ruff'taki 3 eski ilgisiz hata (test_audit_pipeline_fixes, test_iki_gecis_senaryo, test_uretim_kapilari) kapsam dışı.

## Review Focus

- Adım A'da yazılmış, kaydedilmemiş metin varken adım B'ye gidip dönülürse metin korunur (iki örnek bağlı kalır); canlı yenileme aynı metni ezmez.
- Onay notu boşken onay yapılabilir ama ekranda "Not yok" uyarısı görünür ve kayıtta `not: ""` kalır; hiçbir akışta (mount, ilerleme, kilit açma) onay isteği kendiliğinden gitmez.
- GPU meşgul (409) iken ileti "kim, kaç saniyedir, otomatik yeniden denenmez, bitince tekrar basın" bilgisini taşır; sayfa 409'da sonsuz yeniden deneme döngüsüne girmez.
- Otomatik ilerleme yalnız kullanıcı eyleminden sonra ve yalnız seçili adım eski "şimdi" iken olur; arka plan yenilemesi ya da başka adımı gezen kullanıcı yerinden oynatılmaz.
- Tüm adımlar yapılınca (`simdi === null`) ilerleme ve menü çökmez, son adım seçili kalır; sert kapı adımı hiçbir koşulda atlanmaz.
- Gizlenmiş `BriefView` örneği odak çalmaz, `notify` gürültüsü üretmez, iş başlatmaz (yalnız görünür örnek kullanıcıya konuşur).

---

## Task 1: Sunucuda `kilit_temizle` bağlanır ve temizleme ucu

**Files:**
- Modify: `gui/backend/routes/akis.py` (`post_akis_onay`), `gui/backend/routes/story.py` (`approve_synopsis`, `approve_scenario`), `gui/backend/routes/akis_sayfa.py` (yeni uç)
- Test: `gui/backend/tests/test_akis_sayfa_route.py` (ekle), gerekirse `gui/backend/tests/test_akis_onay*.py`

**Interfaces:**
- Consumes: `_akis_sayfa.kilit_temizle(film: Path) -> bool` (Dilim 1).
- Produces: `POST /api/projects/{slug}/akis-kilit/temizle` → `hesapla_sayfa(film)` (200; idempotent; yalnız kilit dosyasını yazabilir); onay uçları başarılı yazımdan sonra `kilit_temizle` çağırır, hata verirse onay yanıtını bozmaz (temizleme hatası yutulmaz, `logging` ile yazılır, onay 200 kalır).

- [ ] **Step 1:** Testler: (a) kilit açık `senaryo` + senaryo onaylanınca (`/story/senaryo/approve` çağrısı, test `film_baslat` filmiyle ve sahte `_hikaye`) `akis_kilit.json` içinde o adım kalmaz; (b) `POST /akis/onay` sonrası aynı; (c) `POST /akis-kilit/temizle` yapılmış adımı temizler, bilinmeyen slug 404, yapılmamış adımın kilidine dokunmaz, kilit dosyası yokken 200 ve dosya oluşturmaz.
- [ ] **Step 2:** Kırmızı gör (`pytest gui/backend/tests/test_akis_sayfa_route.py -q`).
- [ ] **Step 3:** `kilit_temizle` çağrılarını üç onay ucuna ekle (yazım başarılı olduktan sonra, `asyncio.to_thread`); `post_akis_kilit_temizle` ucunu ekle.
- [ ] **Step 4:** Yeşil; `pytest gui/backend/tests skills/sinema-studyo/tests -q` ve `ruff check` değişen dosyalar.
- [ ] **Step 5:** Commit `feat: kilit temizligi onay uclarina ve temizleme ucuna baglandi`.

## Task 2: Kilidi geri kapat, `kilitTemizle` ve canlı yenileme aralığı

**Files:**
- Modify: `gui/frontend/src/lib/akisSayfa.ts`, `gui/frontend/src/pages/AkisSayfa/KilitAcma.tsx`, `gui/frontend/src/pages/AkisSayfa/CalismaAlani.tsx`
- Test: `gui/frontend/src/lib/akisSayfa.test.ts` (ekle), `gui/frontend/src/pages/AkisSayfa/AkisSayfa.test.tsx` (ekle)

**Interfaces:**
- Consumes: `akisKilitYaz(slug, adim, acik, neden): Promise<AkisSayfa>`; yeni `POST /akis-kilit/temizle`.
- Produces: `akisKilitTemizle(slug: string): Promise<AkisSayfa>`; `akisKilitKapat(slug, adim): Promise<AkisSayfa>` (`akisKilitYaz(slug, adim, false, 'Kilit geri kapatıldı')`); `useAkisSayfa(slug: string, secenek?: { aralikMs?: number | null })` → aynı dönüş; `aralikMs` verilirse ve belge görünürken, istek aralığı ≥ 5 000 ms olacak şekilde yinelenir (mevcut kısma kuralı korunur); `null`/yok = zamanlayıcı yok; unmount ya da slug değişiminde zamanlayıcı temizlenir.
- UI: kilidi açık bir "sırada/eskimiş" adımda "Kilidi geri kapat" düğmesi (kilit `acik`, adım `sert_kapi` değil).

- [ ] **Step 1:** Testler: `akisKilitKapat` doğru PUT gövdesini yollar; `aralikMs: 5000` ile sahte zamanlayıcıda 5 sn sonra yeni istek, 4 sn'de yok; `aralikMs: null` ile istek yok; unmount sonrası zamanlayıcı kalmaz; belge gizliyken (`visibilityState === 'hidden'`) istek yok; sayfa testi: kilidi açık adımda "Kilidi geri kapat" görünür, tıklanınca PUT gider ve düğme kaybolur; `sert_kapi` adımında görünmez.
- [ ] **Step 2:** Kırmızı gör (`npx vitest run src/lib/akisSayfa.test.ts src/pages/AkisSayfa`).
- [ ] **Step 3:** İki yardımcı fonksiyonu ve `aralikMs` seçeneğini uygula (zamanlayıcı mevcut tek-uçuş/kısma mantığını kullanır); `CalismaAlani` içinde geri kapat düğmesi.
- [ ] **Step 4:** Yeşil + `npx tsc --noEmit` + tam `npx vitest run`.
- [ ] **Step 5:** Commit `feat: kilidi geri kapat, kilitTemizle ve canli yenileme araligi`.

## Task 3: `BriefView` ve alt bileşenlerde `gomulu` kipi

**Files:**
- Modify: `gui/frontend/src/components/BriefView.tsx`, `gui/frontend/src/components/StoryPanel.tsx`, `gui/frontend/src/components/ContinuityForm.tsx`
- Test: `gui/frontend/src/components/BriefViewGomulu.test.tsx` (yeni)

**Interfaces:**
- Produces: `BriefView` isteğe bağlı `gomulu?: boolean` prop'u; `gomulu` iken: `mode: 'brief'` için sticky başlık, `brief-tabs` şeridi ve durum cümlesi gizlenir, `acilis.alt` (`temel | hikaye | lisans`) sabit etkin sekme olur ve `acilis.hikaye_sekmesi` (`anlatim | sinopsis | senaryo | baglanti`) `StoryPanel`'e `sekmeKilitli` ile iletilir; `mode: 'mimari'` için "Görsel dünya" başlığı gizlenir, `ContinuityForm` kendi sekme şeridini göstermez (`sekmeKilitli`) ve `acilis.alt` sekmesini gösterir. Kaydet düğmesi ve "Kaydedilmemiş değişiklik" ipucu `gomulu` kipinde de görünür kalır (kayıt işlevi korunur). `StoryPanel` ve `ContinuityForm` için `sekmeKilitli?: boolean`. `gomulu` verilmezse hiçbir şey değişmez.

- [ ] **Step 1:** Testler: `gomulu` iken `role="tablist"` "Brief bölümleri" yok ve `acilis={alt:'temel'}` temel formu gösterir; `acilis={alt:'hikaye', hikaye_sekmesi:'senaryo'}` yalnız senaryo içeriğini gösterir ve StoryPanel sekme şeridi yok; `mode:'mimari'` + `alt:'rules'` kural sekmesi; `gomulu` yokken eski görünüm (sekme şeridi var) — mevcut `BriefView*.test.tsx` yeşil kalır.
- [ ] **Step 2:** Kırmızı gör.
- [ ] **Step 3:** `gomulu`/`sekmeKilitli` prop'larını ekle; kodu kopyalamak yerine mevcut koşullara `!gomulu &&` ekle; dosyalar büyüyorsa `DONE_WITH_CONCERNS` bildir.
- [ ] **Step 4:** Yeşil + tsc + tam vitest.
- [ ] **Step 5:** Commit `feat: BriefView gomulu kipi (sekme seritleri gizli, adim sekmesi sabit)`.

## Task 4: Çalışma alanı adım içeriğini gömer (kalıcı iki örnek)

**Files:**
- Create: `gui/frontend/src/pages/AkisSayfa/AdimIcerigi.tsx`
- Modify: `gui/frontend/src/pages/AkisSayfa/CalismaAlani.tsx`, `gui/frontend/src/pages/AkisSayfa/index.tsx`, `gui/frontend/src/pages/FilmWorkspace.tsx` (yalnız `akis2` dalı: gerekli prop'ları geçirir)
- Test: `gui/frontend/src/pages/AkisSayfa/AdimIcerigi.test.tsx` (yeni)

**Interfaces:**
- Consumes: `SayfaAdim.hedef` (`{sekme: 'brief'|'mimari', alt: string, hikaye_sekmesi?: string}`; tip daraltması burada yazılır: `hedefCozumle(h: unknown): Hedef | null`), `BriefView` `gomulu` kipi (Task 3).
- Produces: `AdimIcerigi({slug, adim, notify, refreshTick, onKirli, onPilotChanged, onSaved})` — `hedef.sekme` `brief` ise brief örneğini, `mimari` ise mimari örneğini görünür yapar; ikisi de ilk görülmede bir kez bağlanır ve sonra `hidden` ile saklanır (gizli örnekte odak yok); `hedef` çözülemezse "Bu adımın aracı bulunamadı" ve eski ekran bağlantısı. `AkisSayfaGorunumu` yeni prop'lar alır: `notify`, `onPilotChanged`, `onSaved`, `refreshTick`; `FilmWorkspace` bunları mevcut state'inden geçirir. Yer tutucu cümle ("Bu adımın aracı ... taşınacak") kalkar; "Eski ekranda aç" bağlantısı alt çubuğa küçük bir kaçış yolu olarak kalır.

- [ ] **Step 1:** Testler: `temel` adımı brief örneğini, `gorsel_kurallar` mimari örneği gösterir; adım `temel` → `kimlikler` → `temel` gidince temel formuna yazılan metin korunur (kullanıcı yazar, kaydetmez); gizli örnek `hidden` ve içinde odaklanılabilir öğe yok (`inert` ya da `hidden`); çözülemeyen hedefte yedek ileti; `notify` yalnız görünür örnekten geçer.
- [ ] **Step 2:** Kırmızı gör.
- [ ] **Step 3:** Bileşeni ve prop zincirini yaz; `BriefView` testlerde sahte fetch ile bağlanır (mevcut `BriefView.test.tsx` kalıbı).
- [ ] **Step 4:** Yeşil + tsc + tam vitest + `npm run build`.
- [ ] **Step 5:** Commit `feat: akis sayfasi adim iceriklerini gomer (kalici brief ve mimari ornekleri)`.

## Task 5: Onay ekranı: neyi onayladığınız, görünür not, "not yok" uyarısı

**Files:**
- Create: `gui/frontend/src/pages/AkisSayfa/OnayKutusu.tsx`
- Modify: `gui/frontend/src/pages/AkisSayfa/CalismaAlani.tsx`, `gui/frontend/src/lib/akisSayfa.ts`
- Test: `gui/frontend/src/pages/AkisSayfa/OnayKutusu.test.tsx` (yeni)

**Interfaces:**
- Consumes: mevcut uçlar `POST /api/projects/{slug}/akis/onay` gövde `{adim, not_}` (adım `gorsel_kurallar`) ve `POST /api/projects/{slug}/story/senaryo/approve` gövde `{not_}`; `SayfaAdim.onay` / `onay_eylem` (`unknown` → `onayBilgisi(adim): {adim: string, eylem: string} | null` ile daraltılır).
- Produces: `OnayKutusu({slug, adim, onOnaylandi})`; yalnız `adim.onay === true` olan adımlarda (şimdilik `gorsel_kurallar`) ve `senaryo` adımında görünür; içerik: "Neyi onaylıyorsunuz" özeti (`adim.ozet`), çok satırlı not alanı (görünür, zorunlu değil), not boşken "Not yok: onay notsuz kaydedilir." uyarısı (aria `role="status"`), yalnız tıklamayla çalışan "Onayla" düğmesi; onay sonrası `onOnaylandi()` çağrılır; hata iletisi adım panelinde gösterilir (`role="alert"`, string ya da liste detay güvenli biçimlenir). `lib/akisSayfa.ts` içine `akisOnayVer(slug, adim, not): Promise<void>`.

- [ ] **Step 1:** Testler: not boşken uyarı görünür ve onay yine yapılabilir, gövdede `not_: ""`; not yazılınca uyarı kalkar ve gövdede metin (kırpılmış) gider; mount ve yeniden çizimde hiç POST yok; çift tıklamada tek istek; sunucu 422 verirse iletisi görünür; `senaryo` adımı doğru uca gider; `onay` olmayan adımda kutu yok; `sirada` adımda "Önce: ..." nedeniyle düğme pasif ve neden yazılı.
- [ ] **Step 2:** Kırmızı gör.
- [ ] **Step 3:** Bileşeni ve `akisOnayVer`'i yaz; CalismaAlani'nda adım içeriğinin üstünde ya da altında yerleştir (spec §8: onay ekranı adım aracından ayrı, görünür).
- [ ] **Step 4:** Yeşil + tsc + tam vitest.
- [ ] **Step 5:** Commit `feat: onay kutusu (ozet, gorunur not, not yok uyarisi)`.

## Task 6: Kaydet sonrası sıradaki adıma yönlendirme

**Files:**
- Create: `gui/frontend/src/pages/AkisSayfa/otomatikIlerle.ts`
- Modify: `gui/frontend/src/pages/AkisSayfa/index.tsx`
- Test: `gui/frontend/src/pages/AkisSayfa/otomatikIlerle.test.ts` (yeni), `gui/frontend/src/pages/AkisSayfa/AkisSayfa.test.tsx` (ekle)

**Interfaces:**
- Produces: `sonrakiSecim(onceki: AkisSayfa | null, yeni: AkisSayfa, seciliId: string, eylemSonrasi: boolean): { secilecek: string | null; ileti: string | null }` saf fonksiyon: yalnız `eylemSonrasi` doğruysa, `seciliId === onceki.simdi` ve `yeni.simdi` farklı bir adımsa `secilecek = yeni.simdi`, `ileti = "Sıradaki adıma geçildi: <ad>"`; `yeni.simdi === null` (hepsi yapıldı) iken `secilecek = null`, `ileti = "Tüm adımlar tamam."`. `index.tsx` bu işlevi `onSaved`/`onOnaylandi`/kilit eylemi sonrası yenilemeden sonra uygular; arka plan yenilemesi (`eylemSonrasi = false`) seçimi değiştirmez. İleti `role="status"` ile alt çubuğun üstünde görünür ve "Geri dön: <önceki adım>" düğmesi önceki seçimi geri getirir.

- [ ] **Step 1:** Saf fonksiyon testleri (tablo): eylem sonrası + seçili=eski şimdi + yeni şimdi başka → geçer; seçili başka adım → kalır; eylem sonrası değil → kalır; yeni şimdi aynı → kalır; hepsi yapıldı → son adımda kalır ve "Tüm adımlar tamam."; sert kapı adımı `yeni.simdi` ise de seçilir ama hiçbir istek yapılmaz (otomatik onay yok). Sayfa testi: kaydet sonrası yenileme yeni şimdiyi getirince seçim ilerler, ileti ve "Geri dön" görünür, "Geri dön" önceki adımı seçer; sekme odağı yenilemesinde seçim değişmez.
- [ ] **Step 2:** Kırmızı gör.
- [ ] **Step 3:** Fonksiyonu yaz; `index.tsx`'e `eylemBitti()` bağla (onay, kilit eylemi, gömülü `onSaved` sonrası `yenile()` ardından fonksiyon).
- [ ] **Step 4:** Yeşil + tsc + tam vitest.
- [ ] **Step 5:** Commit `feat: kayit ve onay sonrasi siradaki adima yonlendirme`.

## Task 7: GPU meşgul (409) iletisi: kim, ne kadar, ne yapmalı

**Files:**
- Modify: `gui/backend/guards.py` (`busy_error`), `gui/frontend/src/api.ts` (yardımcı), `gui/frontend/src/components/ContinuitySuggest.tsx` (yalnız ileti kullanımı), `gui/frontend/src/pages/AkisSayfa/index.tsx` (meşgul bandı)
- Test: `gui/backend/tests/test_mlx_coordination.py`, `gui/frontend/src/components/BusyConflict.test.tsx`, `gui/frontend/src/pages/AkisSayfa/AkisSayfa.test.tsx`

**Interfaces:**
- Produces: `busy_error` iletisi: `"Yerel AI/GPU motoru meşgul: <etiket> (<n> sn). Otomatik yeniden denenmez; iş bitince aynı düğmeye tekrar basın. Kimin başlattığını ve kuyruğu 'Arka plan işleri' penceresinde görebilirsiniz."` (HTTP 409 aynı); `api.ts` içinde `busyAyrintisi(err: unknown): { etiket: string; sn: number } | null` (iletiden çözer, çözemezse `null`); akış sayfasında `409` alan bir eylemden sonra çalışma alanı üstünde "GPU meşgul: <etiket>, <n> sn" bandı ve "Tekrar dene" düğmesi yerine (yalnız kullanıcı tıklamasıyla) sayfa yenilemesi; otomatik yeniden deneme yok.

- [ ] **Step 1:** Testler: sunucu 409 iletisi yeni metni taşır ve `etiket`/süre bilgisini içerir; eski testlerin aradığı "meşgul" ve "Bitince" ifadeleri güncellenir (grep ile başka tüketici olmadığı doğrulanır); `busyAyrintisi` örnek iletiyi çözer, alakasız iletiyi `null` yapar; 409 gelince bant görünür, sayfa kendiliğinden ikinci istek göndermez (sahte zamanlayıcı ile 30 sn ilerlet, istek sayısı artmaz).
- [ ] **Step 2:** Kırmızı gör.
- [ ] **Step 3:** Metni, yardımcıyı ve bandı yaz.
- [ ] **Step 4:** Yeşil (`pytest gui/backend/tests -q`, vitest, tsc).
- [ ] **Step 5:** Commit `fix: gpu mesgul iletisi kimin isi ve ne yapilacagini soyler`.

## Task 8: Canlı yenileme ve "Durum değişti" şeridi

**Files:**
- Modify: `gui/frontend/src/pages/AkisSayfa/index.tsx`, `gui/frontend/src/pages/FilmWorkspace.tsx` (yalnız `akis2` dalına `isCalisiyor` prop'u)
- Test: `gui/frontend/src/pages/AkisSayfa/AkisSayfa.test.tsx` (ekle)

**Interfaces:**
- Consumes: `useAkisSayfa(slug, {aralikMs})` (Task 2); `telemetry.gpu.busy` (FilmWorkspace `telemetry`) ya da `jobDoneTick` değişimi.
- Produces: `AkisSayfaGorunumu` prop'u `isCalisiyor?: boolean`; true iken `aralikMs = 5000`, false iken `null`. Gömülü formda kaydedilmemiş değişiklik varken (`onKirli(true)`) arka planda `simdi` ya da herhangi bir adımın `durum`'u değişirse çalışma alanı üstünde "Durum değişti. Yenile" şeridi çıkar ve değişiklik uygulanmaz (menü eski veriyle kalır) ta ki kullanıcı "Yenile"ye basana ya da formu kaydedene dek; form temizken yeni veri doğrudan uygulanır. Form girdisi hiçbir koşulda sıfırlanmaz (`refreshTick` canlı yenilemeyle artmaz).

- [ ] **Step 1:** Testler: `isCalisiyor` true iken sahte zamanlayıcı ile 5 sn'de yeniden okuma; false iken yok; form kirliyken gelen farklı durum şerit gösterir ve menüyü değiştirmez, "Yenile" uygular; form temizken doğrudan uygular; `refreshTick` prop'u canlı yenilemeyle değişmez (BriefView testte bir yazılı metin korunur).
- [ ] **Step 2:** Kırmızı gör.
- [ ] **Step 3:** Uygula; `onKirli` zinciri Task 4'te `AdimIcerigi` üzerinden geçer.
- [ ] **Step 4:** Yeşil + tsc + tam vitest + `npm run build`.
- [ ] **Step 5:** Commit `feat: akis sayfasi canli yenileme ve durum degisti seridi`.

## Task 9: Boş adım ve kabul geçişi

**Files:**
- Modify: `gui/frontend/src/pages/AkisSayfa/AdimMenusu.tsx` (yalnız ihtiyaç duyulursa), `gui/frontend/src/pages/AkisSayfa/index.tsx`, `docs/superpowers/ux-gozlem-amat-7.md` (kabul tablosu)
- Test: `gui/frontend/src/pages/AkisSayfa/AkisSayfa.test.tsx` (ekle)

**Interfaces:** Yok yeni; Dilim 0-1 inceleme notlarından yalnız bu dilimi doğrudan etkileyenler: tüm adımlar yapılınca (`simdi === null`) seçili adım son adım olur ve başlıkta "Yapıldı · adım 8/8" yazar (`index.tsx` sıra hesabı), "Yeniden dene" tıklanınca görünür yükleniyor geri bildirimi.

- [ ] **Step 1:** Testler: `simdi: null` iken son adım seçili, "adım 8/8", çökme yok; yeniden dene tıklanınca "yükleniyor" metni.
- [ ] **Step 2:** Kırmızı gör; **Step 3:** uygula; **Step 4:** yeşil + tsc + tam vitest + `npm run build` + `pytest` tam paket.
- [ ] **Step 5:** Commit `fix: tum adimlar tamam durumu ve yeniden dene geri bildirimi`.
- [ ] **Step 6 (denetleyici, kodlayıcı değil):** Studio'yu `preview_stop`/`preview_start "studio"` ile yeniden başlat (iş yokken), yeni sekmede amat-7 benzeri sıfırdan bir film ve `demo-10sn` ile `#/film/<slug>/akis2` üzerinde: (a) 8 adım boyunca sayfa değişimi 0, (b) gözlem tablosu 1-11 maddeleri kapandı mı, (d) her kayıtta görünür geri bildirim, (e) "geçmek için" boş onay ekranda "Not yok" ile işaretli; ekran görüntüleriyle `ux-gozlem-amat-7.md` sonuna "Dilim 2 kabul" tablosu ekle ve commit et (`docs: akis dilim 2 kabul tablosu`). Film üretimi ya da onay yapılmaz; yalnız salt okunur gezinme ve kaydet/onay yapılacaksa kullanıcının sözüyle.

---

## Kapsam dışı (Dilim 3-4)

- Eski sayfayı varsayılan yapmak ve kaldırmak (Dilim 3); eskimişlik yayılımı için `bagli_oldugu` grafiğinin kullanımı, bağlam satırı ("bağlı olduğu adımlar"), klavye/dar ekran/kontrast cilası ve Dilim 1 inceleme notlarındaki diğer küçük maddeler (Dilim 4).
- Çekim ve sonrası adımları, müzik modu, Look bible (ayrı tasarım).

## Self-Review

1. **Spec kapsamı (§8-§9, §11 dilim 2, §12):** adım içerikleri gömme → T3-T4; Kaydet/Onayla ayrımı, onay neyi onayladığını gösterir, görünür not, "not yok" → T5; kilit geri kapat → T2; `kilit_temizle` bağlama → T1; kaydet sonrası yönlendirme → T6; 409 iletisi → T7; canlı yenileme (5 sn) ve form ezilmez + "Durum değişti" şeridi → T2/T8; kabul ölçütleri (a)(b)(d)(e) → T9 Step 6; (c) 5 saniye testi Hazar'ın gözüyle T9 sonrası. Boşluk: spec "Kaydet sonrası görünür geri bildirim" mevcut Dilim 0 çalışmasıyla Anlatım'da var, diğer adımlarda eski ekranların kendi bildirimine dayanır (ruling: Dilim 2'de ek bir genel kayıt bildirimi yazılmaz; gömülü `BriefView` kendi "Kaydedildi" bildirimini taşır).
2. **Adım taraması:** Her adım test adlarıyla ve imzalarla belirli; gövde yazılmadı. T3 ve T4 dosyaları büyür riski var: `DONE_WITH_CONCERNS` bildirme kuralı konuldu.
3. **Tür tutarlılığı:** `akisKilitTemizle`, `akisKilitKapat`, `akisOnayVer`, `sonrakiSecim`, `busyAyrintisi`, `hedefCozumle`, `useAkisSayfa(slug, {aralikMs})` adları T2, T4-T8'de aynı; durum anahtarları Dilim 1 ile aynı.
4. **Review Focus:** form korunumu → T4 testi; boş not/otomatik onay yok → T5; 409 döngü yok → T7; otomatik ilerleme sınırı → T6; sert kapı → T6 (istek yok) ve Global Constraints; gizli örnek → T4.
5. **Oran:** Belge Dilim 0-1 planından kısa; kod bloğu yok.
