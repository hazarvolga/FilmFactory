# Akış Tek Sayfa, Dilim 3 (Varsayılan Yap) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Yeni tek sayfa akışını (`akis2`) filmin açılış sayfası yapmak, eski görünümü çıkış yolu olarak korumak, yeni sayfadan üretim ekranlarına (Storyboard ... Lisans) kesintisiz geçiş sağlamak ve varsayılan yapmadan önce veri kaybı riski taşıyan Anlatım yenileme açığını kapatmak.

**Architecture:** Görünüm tercihi (`yeni`/`eski`) tarayıcıda küçük bir yardımcıyla tutulur; rota çözümlemesi aşama verilmemişse tercihe göre `akis2` ya da `akis` açar, açıkça yazılmış aşama (`#/film/<slug>/akis`) her zaman olduğu gibi çalışır. Yeni sayfa, rehber bitince ve her an üretim ekranlarına giden bir geçiş sunar. Eski Akış sayfasının kaldırılması bu planın son, Hazar onayı bekleyen kapı görevidir.

**Tech Stack:** FastAPI (gui/backend), React + Vite + TypeScript (gui/frontend), vitest, pytest (`vendor/videoturko/.venv/bin/python -m pytest skills/sinema-studyo/tests gui/backend/tests mcp/tests`), ruff, tsc, `npm run build`.

**Spec:** `docs/superpowers/specs/2026-12-01-akis-tek-sayfa-design.md` (§9 geçiş kararı: "3. dilim bitince film açılışında varsayılan olur, 'Eski görünüm' çıkış yolu kalır"; §12 kabul ölçütleri; §13 karar 4 eski sayfanın akıbeti). Önceki planlar: `docs/superpowers/plans/2026-12-01-akis-tek-sayfa.md` (Dilim 0-1), `docs/superpowers/plans/2026-12-01-akis-tek-sayfa-dilim2.md` (Dilim 2, commitler `f3581ef..90cf499`, kabul tablosu `docs/superpowers/ux-gozlem-amat-7.md`).

## Global Constraints

- `git push` yok; yalnız yerel commit, her görev tek küçük commit, mesaj biçimi `<type>: <description>`.
- `CODEX-HAT.md`'ye dokunulmaz; `docs/superpowers/*.png` izlenmeyen dosyalar olarak kalır; `.superpowers/` izlenmez (rapor dosyası commit edilmez, `git add -f` yok).
- Onay uydurulmaz: hiçbir onay (`akis_onay.json`, `onaylar.json`, `/story/*/approve`, `/akis/onay`) mount, yönlendirme, tercih değişimi ya da yenileme sırasında çağrılmaz; yalnız kullanıcının açık tıklamasıyla. Testler gerçek film klasörüne yazmaz (geçici kök, sahte fetch).
- Sert kapılar (bölge, H3 lisans kabulü, GPU) hiçbir yönlendirme ya da kısayolla atlanmaz; `kapilar` adımının kilidi arayüzden açılamaz.
- Mevcut ekranlara minimum dokunuş: `BriefView`, `FilmWorkspace` ve eski Akış bileşenlerinde yalnız bu planın görevlerinin adını verdiği değişiklikler; açıkça yazılmış `#/film/<slug>/akis` adresi eskisi gibi eski sayfayı açar.
- Kullanıcıya görünen metin Türkçe, doğru diyakritikle; düz, köşeli, gölgesiz tasarım; durum yalnız renkle değil yazıyla; yeni CSS `.akis-` ön ekiyle ve `.akis-sayfa` altında kapsanır.
- Tarayıcı depolaması (`localStorage`) her okuma ve yazımda `try/catch` içindedir; erişilemezse varsayılan davranış çalışır.
- Ruff'taki 3 eski ilgisiz hata (test_audit_pipeline_fixes, test_iki_gecis_senaryo, test_uretim_kapilari) kapsam dışı.

## Review Focus

- Aşamasız adres (`#/film/<slug>`) ve Projeler/Pano'dan film açma, tercih yokken yeni sayfayı açar; açıkça yazılmış `#/film/<slug>/akis` eski sayfayı açar ve tercih bunu ezmez.
- `localStorage` okuma ya da yazma hata verirse (gizli pencere, kota) çökme olmaz, varsayılan `yeni` olur.
- Kullanıcı "Eski görünüm"ü seçince sonraki film açılışları ve eski ekranlardaki "Tüm adımlar" bağlantısı eskiyi izler; "Yeni görünüm" tercihi geri alır; `akis` ↔ `akis2` arasında yönlendirme döngüsü olmaz.
- Rehberin 8 adımı bitince (`simdi === null`) ve her an, yeni sayfadan Storyboard, Müzik, Ses, Çekim, Dailies, Kurgu, 4K Master, Lisans ekranlarına tek tıkla geçilir; yeni sayfa çıkmaz sokak değildir.
- Kaydedilmemiş Anlatım metni, onay ya da iş bitişiyle gelen `refreshTick` artışında ezilmez (veri kaybı).
- Dilim 2'den taşınan açık kalem: kayıt, onay ve yenileme akışlarında hiçbir onay kendiliğinden gitmez (mevcut testler korunur, bu planın görevleri onları zayıflatmaz).

---

## Task 1: Sunucu sayfa durumuna `sonraki_ekran` ekler

**Files:**
- Modify: `skills/sinema-studyo/scripts/_akis_sayfa.py` (`hesapla_sayfa` çıktısı)
- Test: `skills/sinema-studyo/tests/test_akis_sayfa.py` (ekle), `gui/backend/tests/test_akis_sayfa_route.py` (şema)

**Interfaces:**
- Consumes: `_akis.hesapla(film)["sonraki_ekran"]` (`{sekme: str, ad: str}`; `workflow.json` içinde `{"sekme": "storyboard", "ad": "Niyet ve storyboard"}`).
- Produces: `hesapla_sayfa(film)` çıktısında yeni anahtar `"sonraki_ekran": {"sekme": str, "ad": str}`; mevcut anahtarlar ve davranış değişmez; `GET /akis-sayfa` aynı alanı döndürür.

- [ ] **Step 1:** Testler: `hesapla_sayfa` çıktısında `sonraki_ekran.sekme == 'storyboard'` ve `ad` dolu (sahte `_akis.hesapla` ve gerçek şablon filmle); alan her koşulda vardır (boş film, tüm adımlar yapıldı); route şemasına `sonraki_ekran` eklenir; GET yine dosya yazmaz.
- [ ] **Step 2:** Kırmızı gör (`pytest skills/sinema-studyo/tests/test_akis_sayfa.py gui/backend/tests/test_akis_sayfa_route.py -q`).
- [ ] **Step 3:** `_akis.hesapla` çıktısındaki `sonraki_ekran` değerini aynen geçir (yeniden hesaplama yok); eksikse `workflow.json` varsayılanı.
- [ ] **Step 4:** Yeşil + tam `pytest skills/sinema-studyo/tests gui/backend/tests -q` + `ruff check` değişen dosyalar.
- [ ] **Step 5:** Commit `feat: akis sayfa durumu sonraki ekrani tasir`.

## Task 2: Görünüm tercihi ve varsayılan yönlendirme

**Files:**
- Create: `gui/frontend/src/lib/akisGorunum.ts`
- Modify: `gui/frontend/src/hooks/useRoute.ts`, `gui/frontend/src/App.tsx` (`openFilm`), `gui/frontend/src/pages/FilmWorkspace.tsx` (tab şeridinde "Akış" sekmesi ve "Yeni görünüm" bağlantısı, `RehberSeridi onTumAdimlar`), `gui/frontend/src/pages/AkisSayfa/index.tsx` ("Eski görünüm" bağlantısı), `gui/frontend/src/pages/AkisSayfa/AdimIcerigi.tsx` (yedek bağlantı)
- Test: `gui/frontend/src/lib/akisGorunum.test.ts` (yeni), `gui/frontend/src/hooks/useRoute.test.ts` (yeni), `gui/frontend/src/pages/FilmWorkspaceAkis.test.tsx` (ekle)

**Interfaces:**
- Produces: `type AkisGorunum = 'yeni' | 'eski'`; `okuGorunum(depo?: Pick<Storage,'getItem'>): AkisGorunum` (anahtar `filmfactory.akisGorunum`; değer `'eski'` ise `eski`, diğer her durum ve her hata `yeni`); `yazGorunum(g: AkisGorunum, depo?: Pick<Storage,'setItem'>): void` (hata yutulur); `varsayilanAkisAsamasi(depo?): 'akis2' | 'akis'` (`yeni` → `akis2`, `eski` → `akis`). `useRoute.ts`: `DEFAULT_STAGE` sabiti kalkar; `parseHash` aşama verilmediğinde `varsayilanAkisAsamasi()` kullanır, verilmişse olduğu gibi döndürür; `routeHash` değişmez.
- Davranış: "Eski görünüm" bağlantısına tıklamak `yazGorunum('eski')` çağırır, "Yeni görünüm" `yazGorunum('yeni')`; eski sayfadaki "Akış" sekmesi ve `RehberSeridi`'nin "Tüm adımlar" düğmesi tercihe göre `akis2` ya da `akis` aşamasına gider; `AdimIcerigi` yedek bağlantısı (çözülemeyen hedef) tercihten bağımsız olarak eski ekranlara gitmez, `akis` yerine ilgili sekme bilinmiyorsa `akis` kalır. `App.tsx openFilm` aşamasız `varsayilanAkisAsamasi()` kullanır.

- [ ] **Step 1:** Testler: `okuGorunum` boş depoda `yeni`, `'eski'` değerinde `eski`, `getItem` istisna atınca `yeni`; `yazGorunum` istisnayı yutar; `parseHash('#/film/f')` tercih yokken `akis2`, tercih `eski` iken `akis`; `parseHash('#/film/f/akis')` tercihten bağımsız `akis`, `.../akis2` bağımsız `akis2`, `.../brief` bağımsız `brief`; sayfa testi: "Eski görünüm" tıklanınca tercih `eski` yazılır, eski sayfadaki "Yeni görünüm" `yeni` yazar; `RehberSeridi`'ndeki "Tüm adımlar" tercih `yeni` iken `akis2` hash'ini üretir; `akis` ve `akis2` arasında kendiliğinden yönlendirme yok (hash değişimi yalnız tıklamayla).
- [ ] **Step 2:** Kırmızı gör (`npx vitest run src/lib/akisGorunum.test.ts src/hooks/useRoute.test.ts src/pages`).
- [ ] **Step 3:** Yardımcıyı yaz; `useRoute.ts` ve çağıranları (`DEFAULT_STAGE` kullanan yerler: `App.tsx`; testlerdeki kullanım güncellenir) uyarla; bağlantı tıklamalarında tercihi yaz (bağlantı `href` olarak kalır, `onClick` yalnız tercihi yazar).
- [ ] **Step 4:** Yeşil + `npx tsc --noEmit` + tam `npx vitest run` + `npm run build`.
- [ ] **Step 5:** Commit `feat: akis gorunum tercihi, yeni sayfa varsayilan acilis`.

## Task 3: Yeni sayfadan üretim ekranlarına geçiş

**Files:**
- Create: `gui/frontend/src/pages/AkisSayfa/UretimGecisi.tsx`
- Modify: `gui/frontend/src/pages/AkisSayfa/index.tsx` (üst çubuk), `gui/frontend/src/pages/AkisSayfa/AksiyonCubugu.tsx` (rehber bitince ana eylem), `gui/frontend/src/lib/akisSayfa.ts` (`AkisSayfa` tipine `sonraki_ekran`), `gui/frontend/src/pages/FilmWorkspace.tsx` (yalnız `akis2` dalı: `uretimEkranlari` listesini geçirir)
- Test: `gui/frontend/src/pages/AkisSayfa/UretimGecisi.test.tsx` (yeni), `gui/frontend/src/pages/AkisSayfa/AkisSayfa.test.tsx` (ekle)

**Interfaces:**
- Consumes: `AkisSayfa.sonraki_ekran: { sekme: string; ad: string }` (Task 1); `WORKSPACE_TABS` içinden üretim sekmeleri: `storyboard` "Niyet & Storyboard", `besteci` "Müzik", `ses` "Ses & Miks", `cekim` "Çekim", `dailies` "Dailies", `kurgu` "Kurgu", `master` "4K Master", `lisans` "Lisans".
- Produces: `UretimGecisi({slug, ekranlar: Array<{id: string; ad: string}>})` — üst çubukta "Üretim ekranları" açılır menüsü (düğme + liste, `aria-expanded`, Escape ile kapanır, her öğe `#/film/<slug>/<id>` bağlantısı); `AksiyonCubugu` yeni isteğe bağlı `sonrakiEkran?: {sekme: string; ad: string}` ve `bitti?: boolean`: `bitti` iken "İleri" yerine ana düğme "<ad> →" (`#/film/<slug>/<sekme>`), rehber bitmemişken görünmez; `FilmWorkspace` `akis2` dalı `WORKSPACE_TABS`'tan son sekmeleri (`brief` ve `mimari` hariç) üretim listesi olarak geçirir.

- [ ] **Step 1:** Testler: üst çubukta "Üretim ekranları" menüsü açılır, 8 bağlantı ve doğru hash'ler; Escape kapatır, odak düğmeye döner; `simdi === null` iken alt çubukta "Niyet ve storyboard →" ana düğmesi ve doğru bağlantı, rehber bitmemişken yok; menü her durumda (rehber bitmemişken de) erişilebilir; bağlantılara tıklamak hiçbir POST göndermez.
- [ ] **Step 2:** Kırmızı gör.
- [ ] **Step 3:** Bileşeni ve prop zincirini yaz; menü, kapılar adımı bitmeden de açık kalır (üretim ekranlarının kendi koruması sunucu tarafında; bu sayfa yalnız yönlendirir, kapıyı atlatmaz ve bilgi şeridi eklemez).
- [ ] **Step 4:** Yeşil + tsc + tam vitest + `npm run build`.
- [ ] **Step 5:** Commit `feat: yeni akis sayfasindan uretim ekranlarina gecis`.

## Task 4: Anlatım metni yenilemede ezilmez

**Files:**
- Modify: `gui/frontend/src/components/BriefView.tsx` (`dirtyRef`/yükleme efekti)
- Test: `gui/frontend/src/components/BriefViewAnlatimKoruma.test.tsx` (yeni)

**Interfaces:**
- Consumes: mevcut `saved.anlatim`, `anlatim`, `dirtyRef` (kaydedilmiş Anlatım değerinin `saved.anlatim` ile tutulduğu yer).
- Produces: `dirtyRef.current.brief` Anlatım değişikliğini de kapsar (`anlatim !== saved.anlatim`); yükleme efekti kirli Anlatımı sunucudaki eski değerle ezmez; kaydedilmiş Anlatım `saved.anlatim`'e doğru yansır (kayıt sonrası kirli sayılmaz); `onKirli` Anlatım değişikliğinde de `true` olur. Varsayılan davranış (kirli değilken yeniden yükleme) aynen kalır.

- [ ] **Step 1:** Testler (sahte fetch, `BriefView.test.tsx` kalıbı): kullanıcı Anlatım metnini değiştirir (kaydetmeden), `refreshTick` artar → metin korunur ve ikinci `GET /brief` yanıtındaki eski metin yazılmaz; Anlatım kaydedilince (otomatik ya da blur) yeniden yükleme sonrası sunucudaki yeni metin görünür ve `onKirli(false)` döner; hiç değişiklik yokken yeniden yükleme eskisi gibi sunucu değerini uygular; `gomulu` kipinde de aynı.
- [ ] **Step 2:** Kırmızı gör (`npx vitest run src/components/BriefView`).
- [ ] **Step 3:** `dirtyRef.current.brief` hesabına Anlatım farkını ekle; `saved.anlatim`'in kayıt sonrası güncellendiğini doğrula (güncellenmiyorsa kayıt yolunda `setSaved` ile güncelle; kodu çoğaltma).
- [ ] **Step 4:** Yeşil + mevcut `BriefView*`, `BriefForm*`, `StoryPanel*` testleri + tsc + tam vitest.
- [ ] **Step 5:** Commit `fix: anlatim metni yenilemede ezilmez`.

## Task 5: Kabul turu ve varsayılan geçiş doğrulaması (denetleyici + Hazar, kodlayıcı değil)

**Files:**
- Modify: `docs/superpowers/ux-gozlem-amat-7.md` (sonuna "Dilim 3 kabul" tablosu; dosya adı tarihsel, içerik amat-8 gibi yeni filmi de kapsar)

- [ ] **Step 1 (denetleyici):** Studio'yu `preview_stop`/`preview_start "studio"` ile yeniden başlat (iş yokken, `is_durumu` boş), yeni sekmede: aşamasız `#/film/<slug>` ve Projeler'den film açma yeni sayfayı açar; "Eski görünüm" tıklanınca eski sayfa açılır ve tercih sonraki açılışta eskiyi korur; "Yeni görünüm" tercihi geri alır; `#/film/<slug>/akis` açıkça yazılınca eski sayfa; üretim ekranları menüsü ve tüm adımlar bitmiş film (`demo-10sn`) için "Niyet ve storyboard →". Salt okunur gezinme; kayıt ya da onay yapılmaz.
- [ ] **Step 2 (Hazar):** Hazar sıfırdan bir filmi (amat-8) yeni sayfada baştan sona yürütür; Claude önceki turdaki gibi yalnız izler ve not alır (`izle_film.py` günlüğü, müdahale yok). Ölçütler (spec §12): (a) adımlar arası sayfa değişimi 0, (b) gözlem tablosu 1-11 maddeleri kapalı, (c) 5 saniye testi "şimdi ne yapacağım" cevaplanıyor, (d) her kayıtta görünür geri bildirim, (e) boş onay "Not yok" ile işaretli.
- [ ] **Step 3:** Sonuçları tabloya yaz ve commit et: `docs: akis dilim 3 kabul tablosu`.

## Task 6: Eski Akış sayfasını kaldır (KAPI: yalnız Hazar'ın açık "eski sayfayı kaldır" sözüyle)

Bu görev **otomatik çalıştırılmaz**. Çalıştırma koşulu: Task 5 Step 2'de tüm ölçütler (a)-(e) geçmiş ve Hazar bunu yazılı söylemiş olmalı (spec §13 karar 4). Koşul sağlanmazsa uygulama burada durur ve Hazar'a sorulur.

**Files:**
- Delete: `gui/frontend/src/components/AkisRehberi.tsx`, `gui/frontend/src/components/AkisRehberi.test.tsx`
- Modify: `gui/frontend/src/pages/FilmWorkspace.tsx` (`stage === 'akis'` dalı, "Akış" sekmesi, "Yeni görünüm" bağlantısı kalkar; `akis` aşaması `akis2`'ye yönlenir), `gui/frontend/src/hooks/useRoute.ts` (`akis` → `akis2` eşlemesi), `gui/frontend/src/lib/akisGorunum.ts` (eski tercihi kaldır: tercih her zaman yeni), `gui/frontend/src/pages/AkisSayfa/index.tsx` ("Eski görünüm" bağlantısı kalkar), `gui/frontend/src/pages/AkisSayfa/AdimIcerigi.tsx` (yedek bağlantı)
- Keep: `RehberSeridi` ve `/api/projects/{slug}/akis` ucu (eski üretim ekranlarının üstünde kullanılıyor)
- Test: `gui/frontend/src/pages/FilmWorkspaceAkis.test.tsx` (güncelle), `gui/frontend/src/hooks/useRoute.test.ts` (güncelle)

**Interfaces:** `#/film/<slug>/akis` adresi geriye dönük uyum için `akis2`'ye yönlenir (404 değil); `okuGorunum` her zaman `yeni` döner ya da yardımcı dosya silinir.

- [ ] **Step 1:** Testler: `#/film/f/akis` `akis2` sayfasını açar; "Akış" sekmesi (eski) ve "Yeni/Eski görünüm" bağlantıları yok; `RehberSeridi` hâlâ çalışır ve "Tüm adımlar" `akis2`'ye gider.
- [ ] **Step 2-4:** Kırmızı → sil ve düzenle → yeşil + tsc + tam vitest + `npm run build` + tam pytest.
- [ ] **Step 5:** Commit `refactor: eski akis sayfasi kaldirildi`.

---

## Hazar'a ait kararlar (plan bunları varsaymaz)

1. **Otomatik pilot çubuğu ve film şeridi (başlık, en-boy, bölge, "Finder'da aç")** yeni sayfada yok; üretim ekranlarında duruyor. Yeni sayfaya taşınması ayrı tasarım ister (Dilim 4+); bu planda yalnız üretim ekranlarına geçiş eklenir.
2. **Senaryo onayı:** Sahne ayrıntıları yazılmadan da "Onayla" görünüyor (sunucu engellemiyor); özet "17/17 sahnenin ayrıntısı yok" diyor. İsterseniz onay, ayrıntı yazılana kadar pasif olabilir; bu bir ürün kararı olduğu için plana konmadı.
3. **Kilit temizliği kapsamı:** Hikâye düzenlemeleri de kilit kayıtlarını temizliyor (Dilim 2'de onaylanan davranış). Başka adımda bilerek açılmış kilit silinirse yeniden açmak gerekir; istenirse yalnız onay sonrası temizlik bırakılır.
4. **Eski sayfanın kaldırılması:** Task 6 yalnız sizin açık sözünüzle çalışır.

## Kapsam dışı (Dilim 4)

- Eskimişlik yayılımı (`bagli_oldugu` grafiği), "bağlı adımlar" satırı, klavye ve dar ekran cilası, Dilim 1-2 inceleme notlarındaki küçük maddeler (seçili adım kontrastı, "Yeniden dene" odak yönetimi, `index.tsx` bölme, eylem sonucu gecikmesi vb.); müzik modu ve Look bible; Çekim ve sonrası adımlarının yeni sayfaya taşınması.

## Self-Review

1. **Spec kapsamı (§9 geçiş, §11 dilim 3, §12 kabul, §13 karar 4):** varsayılan yapma ve "Eski görünüm" çıkışı → T2; üretim ekranlarına geçiş (spec "Çekim ve sonrası ayrı belge" dediği için yalnız geçiş) → T3 (+T1 veri); kabul ölçütleri (a)-(e) → T5; eski sayfanın kaldırılması ve onay kapısı → T6. Spec §11-3'ün "eskimiş + kilit açma + geri dönüş + onay ekranı" maddeleri Dilim 2'de teslim edildi (kilit açma/geri kapatma, onay ekranı, gerekçe kaydı); eskimişlik yayılımı Dilim 4'te kalıyor (planın başında "kapsam dışı" olarak yazılı, bu bir sapma: Dilim 2 planıyla tutarlı).
2. **Adım taraması:** Her adım test adlarıyla ve imzalarla belirli; gövde yazılmadı.
3. **Tür tutarlılığı:** `AkisGorunum`, `okuGorunum`, `yazGorunum`, `varsayilanAkisAsamasi`, `sonraki_ekran`, `UretimGecisi`, `sonrakiEkran`/`bitti` adları T1-T3 ve T6'da aynı; aşama kimlikleri `akis`/`akis2` Dilim 1-2 ile aynı.
4. **Review Focus:** aşamasız adres ve açık aşama → T2 testleri; depolama hatası → T2; tercih/döngü → T2; çıkmaz sokak yok → T3; Anlatım kaybı → T4; otomatik onay yok → Global Constraints ve T3 ("hiçbir POST yok") testleri.
5. **Oran:** Belge Dilim 2 planıyla aynı boyutta; kod bloğu yok.
