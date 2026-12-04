# Plan başına kodla motion sahnesi (AI yazar, headless Chrome yakalar): açık kaynak araştırması

Tarih: 2026-12-04. Kapsam: yalnızca web araştırması (klonlama/kurulum yok). Lisans, yıldız ve tarih bilgileri repo sayfalarından alındı. Doğrulanamayanlar **[doğrulanmadı]** diye işaretli. Yıldız sayıları sayfanın açıldığı ana aittir.

---

## 0. Kısa özet: ilk 5 öneri (sıralı)

| # | Aday | Lisans | Neden |
|---|------|--------|-------|
| 1 | **HyperFrames**: https://github.com/heygen-com/hyperframes | Apache-2.0 | Bizim hattın neredeyse aynısı: HTML kompozisyon, headless Chrome'da kare kare seek, FFmpeg. GSAP, CSS, Anime.js, Lottie, Three.js, WAAPI ve TypeGPU için hazır frame adapter'ları; linter; ajan skill'leri var. Son commit 2026-12-04, 95.7k yıldız. Adapter sözleşmesi ve linter kuralları = bizim sahne protokolümüz. |
| 2 | **motion-prompt**: https://github.com/showheyohtaki/motion-prompt | MIT (öğe kodunu kullanırken ilk atıf satırı korunmalı) | 11 pakette 264 adlandırılmış hareket/kamera/UI/web efekti/foto/stil/diyagram terimi var. Her terimde anlam, örnek AI istemi, spec ve **deterministik Canvas 2D kodu** (`cells[i](ctx,w,h,u)`, yalnız zamana `u` bağlı) bulunuyor. JSON/TSV katalog, `api/v1`, skill ve CLI de var. Son commit 2026-11-25, 2.8k yıldız. Plan açıklamasını kodlayıcıdan önce bu ortak sözlüğe çevirmek ve few-shot olarak kullanmak için ideal. |
| 3 | **MengTo/Skills** (+ **MengTo/threeui**): https://github.com/MengTo/Skills, https://github.com/MengTo/threeui | MIT (ikisi de) | Kullanıcının beğendiği `hover-particle-dissolve` ve `3d-feature-objects` skill'leri burada. 257 skill, her birinde SKILL.md + `demo/index.html` + `PROMPT.md`. Serbest 3B katmanı için en iyi few-shot kaynağı. Ancak interaktif (pointer, rAF, dt) yazılmışlar; deterministik hale getirilmeleri gerekir. |
| 4 | **Three-Live (Google)**: https://github.com/google/three-live | Apache-2.0 | LLM'in yazdığı Three.js kodunu güvenilmez kabul ediyor: katı `THREE.*` allowlist, `connect-src 'none'` sandbox, CPU ve bellek kotası, `validate`, MCP. Beta, son commit 2026-12-03. Doğrulama/sandbox katmanı için en doğrudan referans. |
| 5 | **dream-loop**: https://github.com/achimala/dream-loop | MIT | Akış: hedef görseli üret, inşa et, ayrı bir eleştirmen ekran görüntüsünü hedefle karşılaştırsın, eleştirmen tatmin olana kadar döngü. Örnek çıktısı Three.js, Blender opsiyonel. 2.6k yıldız. Serbest katmanın (Three.js ve Blender) self-repair/critic döngüsü için kalıp. Son commit 2026-09-09, yani 2 aydan eski; kod değil kalıp olarak alınmalı. |

Yedekte duranlar (sıra dışı kalan güçlü adaylar):
- majidmanzarpour/threejs-game-skills (MIT; deterministik VFX kit + canvas inceleme script'i)
- patch-gg/pixelfx (MIT; seed'li `draw(p,t,o)`)
- DisturbedMediaGroup/claude-animation-skill (MIT; 11 kamera hareketi, headless bpy tarifleri; tek commit)
- ESCAPEMENT (MIT kod; tam hat referansı)
- scottstts/Threejs-Awesome-Graphics-Agent-Skills **[GitHub sayfası doğrudan açılmadı]**
- CloudAI-X/threejs-skills, anime.js, Playwright `page.clock`

**Lisans uyarıları:**
- **Remotion**: ücretsiz lisans yalnız bireyler, ≤3 çalışanlı şirketler ve kâr amacı gütmeyenler için. Daha büyük şirketler **ücretli Company License** almak zorunda.
- **GSAP**: ücretsiz ve ticari kullanıma açık ama OSI açık kaynak değil. Webflow lisansı, "no-code görsel animasyon aracı" yapımını yasaklıyor; Webflow lisansı sonlandırabilir.
- **Theatre.js studio**: AGPL-3.0 (core Apache-2.0); geliştirme şu an özel repoda.
- **mcp-for-blender**: v2.4.0'dan itibaren GPL-3.0.
- **OpenMontage**: **AGPL-3.0**. Yalnızca okunarak referans alınabilir; kod vendor edilmemeli.
- **Blender betikleri hakkında not:** Blender Vakfı'nın genel tutumu, `bpy` kullanan dağıtılmış eklentilerin GPL uyumlu olması gerektiği yönünde **[bu oturumda resmi sayfadan doğrulanmadı]**. MIT, GPL ile uyumlu olduğundan aşağıdaki MIT betiklerini vendor etmek sorun yaratmaz. GPL betikler (ör. mcp-for-blender ≥2.4.0) vendor edilirse bizim dağıttığımız ilgili kod GPL yükümlülüğüne girer.

---

## 1. Kullanıcının beğendiği içerik: Meng To skill'leri ve "Astra 6.2"

| Konu | Doğrulanan bilgi | Kaynak |
|------|------------------|--------|
| Repo | **MengTo/Skills**: MIT, 9.1k yıldız, 1.0k fork, 217 commit, 2026-12-04'te güncellenmiş. 257 skill, 11 kategori (3B 31, oyun 37, web tasarım 106, video 10...). | https://github.com/MengTo/Skills |
| "Particle dissolve" | `agent-skills/3d/hover-particle-dissolve/SKILL.md`. Pointer'ın değdiği yüzeyi tanelere ayırıp sonra siluete geri topluyor. Fragment clipping, depth-test'li point pass ve shadow pass kullanıyor. Örnekleme `random()` ile yapılıyor ve her örnek "stable seed" saklıyor; easing `1-exp(-rate*dt)`. Torus knot demosu `demo/index.html` içinde. GLB yüklemesinden söz edilmiyor. | raw SKILL.md |
| "3D objects" | `agent-skills/3d/3d-feature-objects/SKILL.md`. Gösterge, debimetre ve prob gibi prosedürel enstrümanlardan bir raf; hover'da dönüyorlar. Ortak key/edge/fill ışık, roughness ve specular ile malzeme ayrımı var. Paylaşılan WebGL renderer'ın çıktısı kartlardaki 2D canvas'lara kopyalanıyor. dt'ye bağlı yumuşatma kullanıyor ve hareket durunca rAF'ı kesiyor. Demo `demo/index.html` içinde. Referans olarak "Saltmere feature section" anılıyor. | raw SKILL.md |
| threeui.com "saltm..." | Kesilmiş link büyük olasılıkla **Saltmere** sayfası; `3d-feature-objects` skill'i bu sayfayı referans gösteriyor **[çıkarım, threeui.com sayfası açılmadı]**. | |
| ThreeUI | **MengTo/threeui**: MIT (fontlar OFL 1.1), 7.6k yıldız, 2026-11-17'de güncellenmiş. Vite + React + shader + three.js; 50 Community bileşeni, 164 sonuç. Pro/Beta bileşenler ve MCP **dahil değil**. R3F mi vanilla mı olduğu sayfada yazmıyor. | https://github.com/MengTo/threeui |
| Diğer Meng To repoları | `sylva` (prosedürel yosun dünyası), `seijaku`, `kage`, `towers` (prosedürel mimari), `a-long-expected-party` (prosedürel kısa film, MIT). Lisanssız olanlar yalnızca **okuma referansı** olabilir, kopyalanamaz. | MengTo repo listesi |
| "Astra 6.2" | Büyük olasılıkla **OpenAI GPT-6.2 Astra** (2026-11 civarı çıktı; API kimliği `gpt-6.2-astra`, kodlama, web ve 3B tasarımda iyileştirme iddiası). Bilgiler üçüncü taraf kaynaklardan (Digital Trends, Vercel AI Gateway listesi). Meng To'nun gönderisinde kastedilen modelin bu olduğu ve Threads gönderisinin kendisi **[doğrulanmadı]**. | vercel.com/ai-gateway/models/gpt-6.2-astra, digitaltrends.com |

**MengTo skill'lerinin hattımıza uyumu:**
- **Few-shot / skill paketi (serbest 3B katmanı):** Çok uygun. Her skill'in `SKILL.md` + `PROMPT.md` + `demo/index.html` üçlüsü, "istem → çalışan HTML" örnek çifti olarak kullanılabilir. Işık reçeteleri (key/edge/fill), malzeme ayrımı ve prosedürel parça modelleme Qwen3-Coder ve Claude için güçlü şablon olur.
- **Determinizm riski:** Skill'ler interaktif web için yazılmış (pointer hit-test, `dt`, rAF ve "dur" mantığı, `random()`). Headless yakalamada şu dönüşümler gerekir:
  1. `dt` yerine `t = frame / fps` ile kapalı form durum hesabı (exp easing'i t'ye göre analitik hesaplamak).
  2. Pointer yerine plan JSON'undaki scripted "brush path / yaw keyframe" verisi.
  3. `random()` yerine seed'li PRNG (mulberry32 gibi).
  4. "Hareket durunca rAF kes" mantığının kaldırılması, render'ı host'un çağırması.

  Bunları bir "adaptasyon kuralları" eki olarak skill'lere eklemek önerilir; skill'leri olduğu gibi çalıştırmak titreşim ve tekrarlanamaz kare üretir.

### 1b. motion-prompt (kullanıcının paylaştığı site)

| Konu | Doğrulanan bilgi |
|---|---|
| Site / repo | https://showheyohtaki.github.io/motion-prompt/, https://github.com/showheyohtaki/motion-prompt |
| Lisans | MIT © 2026 Shohei Ohtaki. Ticari kullanım serbest; bir öğenin kodu kullanılırken ilk atıf satırı korunmalı. |
| Aktivite | 18 commit, 2026-10-13 ile 2026-11-25 arası (son: "lp3 pack #241-264"). 2.8k yıldız, 262 fork. |
| Ne | Motion design için bir "isim sözlüğü": motion graphics, kamera, UI, landing page/web efektleri, fotoğraf görünümleri, sanat stilleri, diyagramlar. 11 paket × 24 = 264 terim. Her terimde ad, tek satırlık anlam, AI'a örnek istek, spec ve etiketler var; ayrıca canlı demo ile kopyalanabilir kod. |
| Kod biçimi | Her öğe tek fonksiyon: `cells[i](ctx, w, h, u)`. Canvas 2D, dış kütüphane yok, çıktı yalnız zamana `u` bağlı. Site bunun "kare kare video için render edilebilir" olduğunu söylüyor. **Bizim seek protokolümüzle birebir uyumlu.** |
| Yapı | `packs/`, `api/v1/` (statik JSON), `skills/motion-prompt/` (skill + CLI + taşıma notları), `make-your-own/` (başka alanlar için kütüphane üretme istemleri), `FORMAT.md`. Diller: EN, JA, ES, zh-Hans, zh-Hant. |

**Hattımıza uyumu:**
1. **Ara sözlük katmanı:** Plan açıklaması önce motion-prompt terimlerine eşlenir (ör. "#045 + kamera paketi X"). Kodlayıcı model, serbest metin yerine adlandırılmış ve spec'li hareketlerden çalışır. Bu, özellikle Qwen3-Coder gibi küçük modellerde tutarlılığı artırır.
2. **Few-shot:** Seçilen terimin `cells[i]` kodu doğrudan örnek olarak verilir. 2B katmanda doğrudan yeniden kullanım da mümkün (atıf satırı korunarak).
3. **Kendi sözlüğümüz:** `make-your-own/` istemleriyle 3B kamera ve ışık sözlüğü (DisturbedMediaGroup kamera hareketleriyle birlikte) aynı formatta üretilebilir.

Risk: Yalnız 2B Canvas; 3B kod yok. Gelecekte `FORMAT.md` değişebilir, sürüm pinlenmeli.

---

## 2. Kategori tabloları

### 2.1 LLM'den motion graphics / video kodu üreten araçlar

| Ad / URL | Lisans | Aktivite | Ne yapar | Hattımıza uyumu | Risk |
|---|---|---|---|---|---|
| HyperFrames: https://github.com/heygen-com/hyperframes | Apache-2.0 | Son commit 2026-12-04, 95.7k yıldız | HTML/CSS/JS'ten MP4 üretiyor; kareleri headless Chrome'da seek edip FFmpeg ile kodluyor. Skill'ler: `/hyperframes`, `/hyperframes-cli`, `/hyperframes-registry`, `/style-sampling`, `/remotion-to-hyperframes` vb. Three.js için `hf-seek` olayı ve `window.__hfThreeTime`; kök elemanda `data-duration` zorunlu, yoksa linter hata veriyor. | **Yakalama + şablon + lint.** Adapter sözleşmesi (idempotent seek, rastgele sıralı seek, wall-clock yok, seed'siz rastgelelik yok, async iş kare öncesi bitmeli) doğrudan bizim "sahne protokolü" olabilir. Ya cinecode capture'ı bu protokole uydururuz ya da hyperframes render'ı ikinci yakalayıcı olarak denenir. | Adapter API'si v0 (deneysel). Node 22.19+. Repo çok hızlı değişiyor, sürüm pinlemek gerekir. |
| Remotion + Agent Skills: https://www.remotion.dev/docs/ai/coding-agents | **Ücretli Company License** (>3 çalışan) | Aktif | React tabanlı video. `@remotion/three` ThreeCanvas render sırasında `frameloop='never'`; animasyon `useCurrentFrame` ile sürülmeli, `useFrame` yasak. | Kalıp referansı ("animasyon yalnız frame'den türetilir" kuralı). Doğrudan benimseme önerilmez. | Lisans maliyeti; React bağımlılığı; hattımız düz HTML. |
| Motion Canvas: https://github.com/motion-canvas/motion-canvas | MIT | Son commit 2026-07-02, 20.7k yıldız | Generator tabanlı TS animasyon ve editör. | 2B kinetik tipografi için olgun ama son 2 ayda commit yok. | Yavaşlamış bakım. |
| Revideo: https://github.com/redotvideo/revideo | MIT | Son commit 2026-07-15, 4.3k yıldız | Motion Canvas fork'u, headless render, `<Player/>`. | 2B için alternatif runtime. | Telemetri (PostHog) varsayılan açık, `DISABLE_TELEMETRY=true` gerekir; son 2 ayda aktivite yok. |
| Code2Video: https://github.com/showlab/Code2Video | MIT | 2.5k yıldız; son tarihli not 2026-08-23 | Planner → Coder → Critic üçlü ajan; Manim kodu üretiyor; Critic bir VLM ile anchor tabanlı yerleşim düzeltmesi yapıyor. Doğrudan üretime göre %40 iyileşme bildiriyor. | **Mimari kalıp:** planla, kod yaz, ekran görüntüsünü VLM'e eleştirt. Manim'i benimsemek gerekmez. | Python/Manim; Critic için Gemini öneriliyor. |

### 2.2 LLM'den Three.js sahnesi / skill paketleri / doğrulama

| Ad / URL | Lisans | Aktivite | Ne yapar | Uyum | Risk |
|---|---|---|---|---|---|
| Three-Live: https://github.com/google/three-live | Apache-2.0 | Son commit 2026-12-03, 558 yıldız, Beta (v1.5.0) | AI'ın yazdığı Three.js'i derleyip Web (WebGL2/WebXR), Android ve iOS'ta çalıştırıyor. Katı `THREE.*` allowlist (`docs/llm-guide.md`). Web'de Worker ya da opaque-origin iframe + `connect-src 'none'`; network ve storage global'leri siliniyor, `Object.prototype` donduruluyor, CPU fuel ve bellek kotası var. `validate` komutu TL401/TL403 hatalarını veriyor. MCP sunucusu (`three_live_validate`, `three_live_render`...). Headless PNG render için GPU gerekmiyor. | **Doğrulama/sandbox katmanı** ve "güvenli alt küme" fikri. `llm-guide.md` allowlist'i, bizim üretim istemine eklenecek API sınırı olarak kullanılabilir. | Kendi runtime'ına özgü alt küme olabilir. Bizim kare-seek yakalamamızla uyumu **[doğrulanmadı]**. Beta. |
| MengTo/Skills: §1 | MIT | 2026-12-04 | 31 adet 3B skill + demo. | Few-shot. | Determinizm adaptasyonu gerekir. |
| threejs-game-skills: https://github.com/majidmanzarpour/threejs-game-skills | MIT | 2026-11-27, 3.4k yıldız | 10 skill (aaa-graphics, aaa-vfx, debug-profiler, qa-release, 3d-generator...). VFX kit'te deterministik timeline eğrileri var. | VFX kit'in bazı parçaları doğrudan alınabilir. `inspect-threejs-canvas.mjs` boş/siyah canvas tespiti için iyi bir QA fikri. | Oyun odaklı. 3d/image/audio generator'lar ücretli API'lere bağlı (Tripo, Gemini, ElevenLabs). |
| CloudAI-X/threejs-skills: https://github.com/CloudAI-X/threejs-skills | MIT | 2026-10-19, 4.8k yıldız | 13 temel skill, three r186. | Temel referans. | Sinematik/deterministik değil. |
| scottstts/Threejs-Awesome-Graphics-Agent-Skills | MIT **[ayna sitelerden; GitHub sayfası açılmadı]** | ? | Atmosfer/aerial perspective, volumetrik bulut, `threejs-visual-validation` (temporal stabilite kontrolleri). | Sistemde kurulu görünen `threejs-*` skill'leriyle aynı aile olabilir. Arazi, atmosfer ve doğrulama için ana referans. | Kaynağı doğrulanmalı. |
| awesome-gamedev-agent-skills: https://github.com/gamedev-skills/awesome-gamedev-agent-skills | Apache-2.0 | 13.2k yıldız, 2026-11-11 sürüm kontrolü | 79 skill; Three.js için 3 skill (r187): scene-setup, gltf-loading (DRACO/Meshopt/KTX2), materials-lighting. Validator script'i var. | GLB yükleme skill'i doğrudan işe yarar. Skill validator'ı bizim skill formatımız için örnek. | Çoğu motor odaklı. |
| Scene-graph JSON yaklaşımı | three.js `ObjectLoader` JSON formatı (MIT; three.js'in kendisi) **[bilinen API, bu oturumda sayfası açılmadı]**. ThreeJSON (alpha, repo URL'si bulunamadı) **[doğrulanmadı]**. | | LLM ham kod yerine JSON üretir, şema doğrulanır, host tarafında sahne kurulur. | **Şablon katmanı için en güvenli yol:** zod/JSON-Schema ile doğrulanan "shot spec" → bizim yazdığımız runtime. | İfade gücü sınırlı; serbest katman yine kod üretimi ister. |

### 2.3 Deterministik kare yakalama ve seek edilebilen animasyon

| Ad / URL | Lisans | Aktivite | Not | Uyum | Risk |
|---|---|---|---|---|---|
| HyperFrames renderer | Apache-2.0 | Aktif | Seek, bekle, yakala; host yakalamayı yönetir, adapter durumu yönetir. | Referans protokol. | — |
| puppeteer-capture: https://github.com/alexey-pelykh/puppeteer-capture | MIT | 22 yıldız | CDP `HeadlessExperimental.beginFrame` ile gerçek deterministik kare. | CSS ve video gibi JS dışı zamanlamalar için güçlü yöntem. | Platform tablosunda **yalnız Linux/Windows var, macOS yok**. API deneysel. Küçük proje. |
| timecut / timesnap: https://github.com/tungs/timecut | BSD-3 | 657 yıldız; tarih yok | JS zaman fonksiyonlarını override ediyor. | Eski referans. | Belgelere göre CSS animasyonu ve video için güvenilmez. |
| Playwright `page.clock`: https://playwright.dev/docs/clock | Apache-2.0 | Aktif | `install` / `pauseAt` / `runFor`; `requestAnimationFrame` ve `Date` override ediliyor. `performance.now` "performance" altında listeleniyor ama adıyla anılmıyor **[doğrulanmalı]**. | §3'teki QA/kanıt adımı ve "LLM kodu yanlışlıkla rAF kullanırsa" diye bir güvenlik ağı. | `install` her şeyden önce çağrılmalı. |
| Mediabunny: https://mediabunny.dev/ | **[lisans doğrulanmadı]** | | WebCodecs ile tarayıcı içinde MP4 yazıyor. | Ekran görüntüsü + FFmpeg yerine in-page encode seçeneği (hız). | Renk/bit derinliği kontrolü bizim 10-bit HEVC standardımızla çakışabilir; FFmpeg yolunu korumak daha güvenli. |
| canvas-record: https://github.com/dmnsgn/canvas-record | **[lisans doğrulanmadı]** | | WebCodecs/Mediabunny sarmalayıcı. | Önizleme amaçlı. | Aynı. |
| GSAP: https://gsap.com/licensing/ | Webflow standart lisansı (ücretsiz, ticari kullanıma açık, OSI değil) | Aktif | Paused timeline + `seek()`. HyperFrames'in birincil adapter'ı. AI'ın ürettiği GSAP kodu yasak kullanım sayılmıyor. | 2B kinetik tipografi için en güçlü timeline. | Lisans koşulları değişebilir; görsel no-code animasyon aracı yapma yasağı var (bizim GUI'miz animasyon editörü olursa dikkat). |
| anime.js: https://github.com/juliangarnier/anime | MIT | 75.5k yıldız; güncel majör V5 | HyperFrames'te adapter'ı var. | GSAP'ın MIT alternatifi. | V4/V5'te manuel engine döngüsü API'si **[doğrulanmadı]** (ilgili doküman sayfası 404 verdi). |
| Theatre.js: https://github.com/theatre-js/theatre | core Apache-2.0, **studio AGPL-3.0** | Geliştirme "geçici olarak" özel repoda | Keyframe sequence editörü. | Kamera yolu için ilham kaynağı. | Bakım belirsiz, AGPL studio. |

### 2.4 LLM'in ürettiği HTML'i sandbox'lama ve statik doğrulama

| Kaynak | Bulgu | Uyum |
|---|---|---|
| Agent Patterns: https://www.agentpatterns.ai/security/browser-sandbox-agent-generated-html/ | 3 katman: (1) `sandbox="allow-scripts"`, **`allow-same-origin` yok**; (2) en başa enjekte edilen değişmez meta CSP `default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:`; (3) yalnız allowlist'li MessageChannel API'si. Sandbox ağ isteğini engellemez, bunu CSP yapar. | GUI önizlemesi. Bizde yerel GLB/HDRI gerektiğinden `img-src`/`connect-src` yalnız yerel asset origin'ine açılır (ör. `blob:` ya da tek bir yerel port). |
| Three-Live sandbox | `connect-src 'none'`, global silme, `Object.prototype` dondurma, CPU fuel. | Aynı model + render worker'ı için kota. |
| Statik determinizm denetimi | Hazır bir "Math.random / Date.now yasaklayan LLM-HTML linter" **bulunamadı**. HyperFrames kuralları yazılı ("wall-clock yok, seed'siz rastgele yok") ama linter'ın bunu kontrol edip etmediği **[doğrulanmadı]**. | **Kendimiz yazmalıyız:** ESLint `no-restricted-properties` / `no-restricted-globals` kuralları (`Math.random`, `Date.now`, `performance.now`, `fetch`, `XMLHttpRequest`, `WebSocket`, `setTimeout` vb.) + acorn AST taraması + import allowlist (yalnız yerel `three` ve `gsap`). Çalışma zamanında da ikinci savunma: `Math.random` seed'li PRNG ile değiştirilir, Playwright `clock.install()` uygulanır. |

### 2.5 Few-shot galerileri / veri setleri

| Kaynak | Lisans | Kullanım |
|---|---|---|
| MengTo/Skills `demo/` + `PROMPT.md` | MIT | İstem → HTML çiftleri (3B, VFX, web). |
| MengTo/threeui | MIT | 50 bileşen; shader ve sahne örnekleri. |
| patch-gg/pixelfx | MIT | 244 seed'li 2B efekt, `draw(p,t,o)` kalıbı. |
| HyperFrames registry (`/hyperframes-registry`) | Apache-2.0 | Hazır kompozisyon blokları **[içeriği ayrıca incelenmedi]**. |
| threejs-game-skills VFX kit | MIT | Deterministik VFX primitifleri. |
| three.js resmi examples | MIT | Klasik referans **[bu oturumda açılmadı]**. |
| Poly Haven | CC0 | HDRI ve doku (mcp-for-blender'ın da bildirdiği üzere CC0). |

---

## 3. Kullanıcının paylaştığı liste ("AI oyun stüdyoları için 20 açık kaynak repo")

Gönderideki yıldız sayıları gönderinin iddiası; aşağıdakiler repo sayfasından okundu.

| # | Repo | Lisans | Aktivite (doğrulanan) | Karar | Gerekçe |
|---|---|---|---|---|---|
| 1 | majidmanzarpour/threejs-game-skills | MIT | Son commit 2026-11-27, 3.4k yıldız | **Benimse (kısmi)** | VFX kit'te deterministik eğriler var; `inspect-threejs-canvas.mjs` canvas piksel metrikleri ve Playwright görsel regresyonu, bizim "boş kare / siyah kare" kapısı için doğrudan fikir veriyor. Generator skill'leri ücretli API'lere bağlı, onlar atlanır. |
| 2 | patch-gg/pixelfx | MIT (Patch Pixel fontu hariç, NOTICE.md) | 2026-10-30 ile 2026-11-12 arası; 11.1k yıldız | **Benimse (2B katman)** | "Frame 40 is the same every time" diyor; pure efektler `draw(p,t,o)` ile seek ediliyor. Simüle efektler 120 Hz adımlıyor, geri seek için baştan adımlamak gerekir. Claude Code skill'i var. Piksel estetiği her filme uymaz. |
| 3 | gamedev-skills/awesome-gamedev-agent-skills | Apache-2.0 | 13.2k yıldız; 2026-11-11 sürüm kontrolü | **Few-shot referans** | Yalnızca 3 Three.js skill'i (özellikle glTF/KTX2 yükleme) ve skill validator'ı işimize yarar; gerisi motor odaklı. |
| 4 | htdt/godogen | MIT | 7.5k yıldız; tarih yok | **Fikir referansı / atla** | Engine-guide içinde three.js ve düz HTML seçeneği, "headless capture to screenshots and video" var. Yerel 3B üretimi (`godogen_assets`) **NVIDIA GPU gerektiriyor**, M5 Max'te yok. Screenshot puanlama (Gemini) yaklaşımı repo tarafından "superseded" ilan edilmiş. |
| 5 | arjun988/blender-skills | MIT | 5.9k yıldız, 16 commit; tarih yok | **Karşılaştırmalı referans** | 94 skill, 11 kategori (stil, mood, era, korku paketleri). BlenderMCP üzerinden çalışıyor; bpy script dosyası olarak gelmiyor. Bizim vendor ettiğimiz EL4CTEO/blender-skills ise betik tabanlı ve `sinema.py` hattına uygun (bizim notlarımıza göre). Bu paketin stil/mood istem metinleri "look" prompt kütüphanesi olarak okunabilir, hatta alınmaz. |
| 6 | ahujasid/mcp-for-blender | **GPL-3.0 (v2.4.0+)**; ≤2.3.4 MIT | 37.2k yıldız | **Atla** | Zaten bir Blender MCP'miz var. Bu araç kimlik doğrulamasız socket ile keyfi Python çalıştırıyor (`BLENDER_MCP_SAFE_MODE=1` seçeneği var), varsayılan anonim telemetri gönderiyor ve GPL. Poly Haven entegrasyonu fikri bizde `polyhaven_ara` / `polyhaven_ice_aktar` olarak zaten var. |
| 7 | microsoft/TRELLIS.2 | MIT (nvdiffrast/nvdiffrec ayrı NVlabs lisansı) | 13.4k yıldız | **Atla (Apple Silicon)** | Yalnız Linux'ta test edilmiş, **≥24 GB NVIDIA GPU**, CUDA 12.4, flash-attn/xformers gerekiyor. MPS/MLX desteğinden söz yok. hunyuan3d-mlx ile devam. NVlabs bileşenlerinin lisansı ticari kullanımı kısıtlayabilir **[ayrıca doğrulanmalı]**. |
| 8 | microsoft/playwright | Apache-2.0 | Aktif | **QA/kanıt için benimse, capture.mjs'nin yerine değil** | `page.clock` (install/pauseAt/runFor, rAF override) ve görsel regresyon, LLM'in ürettiği sahnenin "tekrarlanabilir mi" testine uygun (aynı kare iki kez render edilip piksel diff alınır). Ana yakalama mevcut seek protokolüyle kalır. |
| 9a | Donchitos/Claude-Code-Game-Studios | MIT | 41.9k yıldız | **İş akışı fikri** | 3 katmanlı ajan rolleri. Kural: "görünür değişiklik ancak çalıştırılıp ekran görüntüsü `production/qa/evidence/` altına kaydedilince kapanır; parse check sayılmaz." Bu kural bizim plan kapısına birebir uyar. |
| 9b | WhiteTowerAI/ohmygame | Apache-2.0 (isim ve logo hariç) | 5.3k yıldız, 3,281 commit, beta | **Atla (fikir: ajan kendi önizlemesini oynatır)** | Tam bir uygulama; bize sadece "ajan kırılınca düzeltir" döngüsü fikri lazım. |
| 9c | ZSeven-W/dsh-game-studio | MIT | 1.1k yıldız | **Fikir** | `game_studio_playtest` headless Chrome'da script hatası, FPS ve ekran görüntüsü raporluyor; `window.__autoplay` hook'u var. Bizdeki karşılığı: `window.__shot = {duration, seek}` sözleşmesi + hata/FPS raporu. |

Atlananlar (talimat gereği): Unity/Unreal/Godot MCP'leri, Godot, Phaser, Rapier, Universal Modder, ACE-Step (zaten kullanılıyor).

---

## 3b. Blender ve sinematik liste

Bağlam: Hattımız headless Blender 5.3'ü Python'dan sürüyor, EL4CTEO/blender-skills'ten 9 betiği vendor ediyor ve bir Blender MCP'miz var.

| Repo | Lisans | Aktivite | Ne | Karar | Gerekçe |
|---|---|---|---|---|---|
| HoldMyBeer-gg/blenderwright: https://github.com/HoldMyBeer-gg/blenderwright | MIT | 272 commit, 218 yıldız; tarih yok | Blender 5.2 LTS'e özel MCP (5.1 ve öncesi desteklenmiyor). 13 uzman istem (`lighting_principles`, `topology_best_practices`...). `auto_critique_workflow` ile hızlı OpenGL viewport ekran görüntüsü kontrolü. Mesh kalite raporu (non-manifold, loose, zero-area, duplicate) ve onarım. | **Güvenlik modeli ve istemler için referans; mesh QC fikrini benimse** | Raw Python **varsayılan kapalı**: oturum bazında açılıyor, .blend'e kaydedilmiyor, her parça loglanıyor. Socket HMAC-SHA256 ile imzalı, numaralı mesajlar kullanıyor ve yalnız 127.0.0.1'e bağlanıyor. Kendisi de "namespace bir güvenlik sınırı değil" diyor. mcp-for-blender'a (GPL, kimlik doğrulamasız socket) göre çok daha iyi. 5.3 uyumu **[doğrulanmadı]**. |
| RobLe3/cc-blender-skill: https://github.com/RobLe3/cc-blender-skill | MIT | v1.4.0, 33 commit, 215 yıldız | `text-to-blender` orkestratörü alt skill'leri zincirliyor (modeling → materials → lighting → camera → render → export); `blender-skill-harmonizer` öncelik çakışmalarını yönetiyor. Sayı tutarsız: README "30", klasörler 29, About "10". | **Few-shot referans** | MCP üzerinden çalışıyor, ayrı betik dosyası yok. Bizim `sinema.py` betik hattına doğrudan uymuyor; zincirleme ve öncelik fikri işe yarar. |
| DisturbedMediaGroup/claude-animation-skill: https://github.com/DisturbedMediaGroup/claude-animation-skill | MIT | **1 commit, 7 yıldız** | 11 kamera hareketi (orbit, reveal arc, turntable, dolly-in, push-in, arc+push, crane, parallax slide, rack focus, whip pan, hero hold). 24–100 mm lens anlamları, çekim tipine göre diyafram, 3–8 kare ofset kuralı, easing/handle tipleri. `scripts/anim_lib.py` + 5 tarif; `blender -b -P` ile headless çalışıyor (`bpy.ops`/`bpy.context` bilerek kullanılmıyor). | **Plan kamera katmanı için benimse (gözden geçirip uyarlayarak)** | Plan kamera katmanımıza en doğrudan uyan içerik. Ancak Blender 4.1.1'de test edilmiş; 5.x API farkları kontrol edilmeli. Tek kişilik ve olgunlaşmamış. Kamera hareketi sözlüğü Three.js katmanına da taşınabilir (aynı terimler, aynı easing). |
| mromidev/claude-blender-skills: https://github.com/mromidev/claude-blender-skills | MIT (atıf rica ediliyor) | 1 commit, 285 yıldız | `blender-film` (FPV drone), `blender-forest`, `blender-car-film` (20 sn karlı gece, 6 plan, 17 betik, Poly Haven, CC BY 4.0 araç). Render süresi 5-8 saatten ~1 saate inmiş: adaptive sampling + OptiX denoise, az bounce, kar partiküllerini diske bake (158 sn'den 6 sn/kareye), culling. 128 sample + denoise ≈ 256. | **Few-shot + render optimizasyon notlarını benimse** | Canlı köprü `127.0.0.1:9876` kimlik doğrulamasız **[README'den çıkarım]**; köprüyü değil betikleri ve notları alın. OptiX NVIDIA'ya özgü; Mac'te Metal ve OIDN karşılıkları kullanılmalı. |
| Leonxlnx/escapement: https://github.com/Leonxlnx/escapement | Kod MIT; müzik Mixkit lisansı, SFX Freesound CC0 | 1 commit (2026-11-08), 239 yıldız | 36 sn film; Claude Code (Opus 5.5) Blender 5.2'yi headless sürüyor. Ayrıntı §3c'de. | **Tam hat referansı; GPU kilidi, exposure_check ve beat-grid fikirlerini benimse** | Bkz. §3c. |
| achimala/dream-loop: https://github.com/achimala/dream-loop | MIT | 5 commit, son 2026-09-09; 2.6k yıldız | Hedef görsel üret, inşa et, ayrı subagent eleştirmen ekran görüntüsünü hedefle karşılaştırsın, tatmin olana kadar döngü; istenirse yeni hedef. Örnek çıktı Three.js, Blender opsiyonel. Yalnız "GPT-6 Astra in Codex" ile test edilmiş. | **Kalıbı benimse (top-5 #5)** | Sabit iterasyon sınırı veya sayısal durma kriteri yok; biz eklemeliyiz (N tur sınırı, SSIM/LPIPS eşiği + VLM kararı). Hedef görsel olarak storyboard keyframe'imiz zaten mevcut, bu yüzden "hedef üret" adımı bizde onaylı keyframe'e dönüşür. |
| arjun988/blender-skills (§3'te de var) | MIT | 5.9k yıldız | Doğrulanan klasörler arasında **`blender-director`** (yönlendirici), **`camera-cinematography`** (tam adı "cinematography" değil), **`compositing`**, **`lookdev`**, `lighting`, `rendering`, `qa-review`, `scene-assembly`, `set-dressing`, `vegetation-artist`, `geometry-nodes` ve çok sayıda stil/mood/era skill'i var. | **Referans (istem metni kaynağı)** | MCP üzerinden çalışıyor, betik değil. `camera-cinematography`, `lookdev` ve `compositing` metinleri look-DNA ve kamera katmanı istemleri için okunmalı. |
| ahujasid/mcp-for-blender (§3'te de var) | **GPL-3.0 (≥2.4.0)** | 37.2k yıldız | | **Atla** | GPL, kimlik doğrulamasız exec socket, telemetri. |

## 3c. Bütün hat karşılaştırması (ESCAPEMENT ve OpenMontage)

**Bizim hat:** brief → hikaye (anlatım, sinopsis, sahne) → storyboard → keyframe → çekim (H3 / Blender / kod) → kurgu → renk (LOOK=0 + ayrı katman) → müzik/VO → miks (-14 LUFS) → 4K teslim. Yönetmen onay kapıları ve lisans raporu var.

| Aşama | Bizim hat | ESCAPEMENT (MIT) | OpenMontage (**AGPL-3.0**) |
|---|---|---|---|
| Brief / hikaye | `anlatim.md` → sinopsis → sahne, `hikaye baglanti` denetimi | `BRIEF.md` (production bible) | research → proposal → script (onaylı) |
| Plan listesi | continuity kimlikleri + plan JSON | `shotlist.json` (id, script, cut length, handles) | scene_plan (onaylı) |
| Storyboard / keyframe | Var, 3 maddelik keyframe kapısı | Yok; doğrudan Python sahne | assets aşamasında sahne sahne storyboard onayı |
| Çekim | H3 + Blender + kod | Tamamen prosedürel Blender Python, model/doku indirilmiyor; `rb.py` + `gpu_guard.py` global GPU kilidi, `render_queue.py` ile tek Blender süreci | 20+ video sağlayıcısı (çoğu ücretli; yerelde WAN, Hunyuan, LTX, CogVideo), Remotion + HyperFrames |
| Eleştiri döngüsü | Yönetmen kapıları | 5 paralel builder ajan (her perde için bir) + director ajan eleştirisi + düzeltme turu (`notes/act*.md`) | meta reviewer, checkpoint protokolü, render sonrası self-review (ffprobe, kare örnekleme, ses analizi) |
| Kurgu | `sinema.py kurgu`/`vurus`, FCPXML/EDL | `edit.py` (numpy + ffmpeg; match cut, luma dissolve), `make_edl.py` | edit → compose |
| Renk | LOOK=0 + `grade.json`/LUT ayrı katman | Grade, halation ve grain kurguda **basılıyor**; `exposure_check.py` kareleri clipped highlight, lifted black ve donuk renk için puanlıyor | LUT tabanlı grading aracı |
| Müzik / ses | ACE-Step, Kokoro/Chatterbox, -14 LUFS | Hazır müzik; 120 BPM grid (12 kare/vuruş), `make_cues.py`, `mix.py` | Suno/ElevenLabs (ücretli), Piper (ücretsiz, offline) |
| Lisans | Lisans raporu | `audio/` manifest'inde kaynak + lisans | Belirtilmemiş **[doğrulanmadı]** |
| Kapılar | Sert kapılar + uyarılar | Yok (ajan iç eleştirisi) | proposal, script, scene_plan, assets, publish; onaysız aşamayı checkpoint writer reddediyor; $0.50 üstü bütçe onayı |

**ESCAPEMENT'ten alınacaklar (MIT):**
- `gpu_guard` global GPU kilidi ve tek süreçli render kuyruğu (48 GB bellek güvenliği kuralımızla örtüşüyor).
- `exposure_check.py` tarzı otomatik still QC'si: renk katmanından önce kaynak kare için "clip / lifted black" kapısı.
- Ses grid'ine kilitli kurgu (12 kare/vuruş): `vurus` ile karşılaştırılmalı.
- Perde başına builder + director ajan kalıbı.
- Dikkat: Grade'i kurguda basması bizim LOOK=0 kuralımıza aykırı; bu kısım alınmaz.

**OpenMontage değerlendirmesi:**
- Doğrulanan: **AGPL-3.0**, 85.5k yıldız, 11.7k fork, 726 commit, son commit 2026-12-01. Katkıcı sayısı sayfada görünmedi (kartın "116" iddiası **[doğrulanmadı]**). About "12 pipeline" diyor, tabloda 11 tane var (Animated Explainer, Animation, Avatar Spokesperson, Cinematic, Clip Factory, Documentary Montage, Hybrid, Localization & Dub, Podcast Repurpose, Screen Demo, Talking Head); 12.'si büyük olasılıkla `character-animation`.
- Yapı: `skills/pipelines/` (aşama director skill'leri), `skills/creative/`, `skills/core/` (ör. `hyperframes.md`), `skills/meta/` (reviewer, checkpoint), `.agents/skills/`, `styles/` (Clean Professional, Flat Motion Graphics, Minimalist Diagram). Three.js geçmiyor; Blender yalnız vitrin videosunda anılıyor.
- **(a) Serbest motion/3B kod katmanı için:** `skills/core/hyperframes.md` ve `styles/` playbook'ları, render öncesi "renderer governance / slideshow risk" doğrulaması (statik slayt gibi duran planları yakalama fikri) okunmaya değer.
- **(b) Diğer aşamalar için:** checkpoint protokolü (onaysız aşamayı reddetme; bizim sert kapılarla aynı fikir), render sonrası self-review (ffprobe, kare örnekleme, ses analizi), Localization & Dub ve Clip Factory (9:16) akışları, bütçe onay eşiği.
- Apple Silicon: kurulum macOS/Linux'u kapsıyor; yerel GPU modelleri `make install-gpu` gerektiriyor; Apple Silicon/MLX'ten söz edilmiyor **[doğrulanmadı]**. Sıfır anahtar yolu (Piper + stok + Remotion/FFmpeg) var ama Remotion lisansı ayrıca geçerli.
- **Benimseme riski:** AGPL. Kodu vendor eder ya da ağ üzerinden sunulan bir GUI'ye gömersek tüm türev kodu açma yükümlülüğü doğar. Ayrıca hızlı değişiyor (269 açık PR) ve bulut sağlayıcıları merkezde. **Karar: yalnız okuma referansı.** Fikirler (aşama adları, checkpoint, self-review) kendi kodumuzla yeniden yazılır, metin ya da kod kopyalanmaz.

## 4. Önerilen mimari taslağı (ne alınır, ne yazılır)

```
Plan açıklaması + stil rehberi (look DNA) + continuity kimlikleri
        │
        ▼
[A] Yönlendirici: plan tipi → {2B şablon | 2B serbest | 3B şablon | 3B serbest}
        │
        ├─ Şablon katmanı (önerilen varsayılan)
        │    LLM yalnız "shot spec" JSON'u üretir (zod/JSON-Schema):
        │    kamera yolu keyframe'leri, ışık preset'i, HDRI id, GLB yolları,
        │    tipografi/veri alanları, süre/fps, seed
        │    → BİZİM runtime'ımız (Three.js / Canvas2D + GSAP|anime.js paused timeline)
        │
        └─ Serbest katman
             LLM HTML/JS modülü yazar; istemde:
             - sahne sözleşmesi: export {duration, init(ctx), renderAt(t)}  (HyperFrames adapter kuralları)
             - API allowlist'i (Three-Live llm-guide yaklaşımı)
             - ara sözlük: plan açıklaması → motion-prompt terimleri (+ kamera hareketi sözlüğü)
             - few-shot: motion-prompt cells(ctx,w,h,u), MengTo/Skills demo+PROMPT, pixelfx draw(p,t,o), threejs-game-skills VFX kit
             - adaptasyon eki: dt yerine t, pointer yerine scripted path, random yerine seed PRNG
        │
        ▼
[B] Statik doğrulama (bizim yazacağımız)
     ESLint no-restricted-* + AST: Math.random, Date.now, performance.now,
     fetch/XHR/WebSocket, setTimeout/rAF, dış URL importu YASAK; import allowlist
        │
        ▼
[C] Sandbox önizleme (GUI)
     iframe sandbox="allow-scripts" (allow-same-origin YOK) + değişmez meta CSP
     default-src 'none'; yalnız yerel asset origin'i; MessageChannel ile seek/kontrol
        │
        ▼
[D] Dinamik doğrulama / kendi kendini onarma döngüsü
     Playwright (clock.install) → kare 0, orta, son: konsol hatası, boş/siyah canvas
     (inspect-threejs-canvas fikri), aynı kare iki kez render + piksel diff (determinizm),
     dream-loop eleştirmeni: onaylı keyframe = hedef görsel; render kare ↔ hedef (SSIM/LPIPS + VLM),
     ayrı subagent eleştirir → hata/eleştiri LLM'e geri, en fazla N tur (Blender için de aynı döngü;
     Blender tarafında blenderwright mesh QC + ESCAPEMENT exposure_check)
        │
        ▼
[E] Yakalama: mevcut cinecode capture (seek-by-frame) → PNG/raw → FFmpeg 10-bit HEVC, LOOK=0
     (alternatif deneme: hyperframes render; macOS'ta puppeteer-capture beginFrame desteklenmiyor)
        │
        ▼
[F] Kanıt: ekran görüntüleri qa/evidence altına (Claude-Code-Game-Studios kuralı); yönetmen kapısı
```

**Benimse:**
- HyperFrames adapter sözleşmesi ve linter kuralları (gerekirse runtime'ı ikinci renderer olarak).
- Three-Live sandbox/allowlist fikri ve `llm-guide.md`.
- Playwright clock + görsel diff.
- motion-prompt sözlüğü ve kodları (MIT, atıf satırı korunarak).
- dream-loop eleştirmen kalıbı.
- DisturbedMediaGroup kamera tarifleri (5.x'e uyarlanarak).
- ESCAPEMENT'in GPU kilidi ve exposure QC fikirleri.
- MengTo/Skills, pixelfx ve threejs-game-skills'ten MIT lisanslı örnekler (atıf korunarak).
- GSAP (lisans notuyla) ya da anime.js (MIT).

**Kendimiz yaz:**
- Shot-spec şeması ve şablon runtime'ı.
- Determinizm linter'ı.
- Seed'li PRNG enjeksiyonu.
- Onarım döngüsü orkestrasyonu (`sinema.py` alt komutu olarak).
- MengTo skill'leri için "headless adaptasyon" eki.

**Kaçın:**
- Remotion (ücretli Company License).
- Theatre studio (AGPL).
- mcp-for-blender (GPL ve kimlik doğrulamasız exec).
- TRELLIS.2 ve godogen yerel 3B (NVIDIA zorunlu).
- OpenMontage kodu (AGPL; yalnız okuma referansı).

---

## Kaynaklar
- https://github.com/showheyohtaki/motion-prompt, https://showheyohtaki.github.io/motion-prompt/
- https://github.com/HoldMyBeer-gg/blenderwright, https://github.com/RobLe3/cc-blender-skill, https://github.com/DisturbedMediaGroup/claude-animation-skill
- https://github.com/mromidev/claude-blender-skills, https://github.com/Leonxlnx/escapement, https://github.com/achimala/dream-loop
- https://github.com/OpenMontageInc/OpenMontage, https://github.com/arjun988/blender-skills/tree/main/.claude/skills
- https://github.com/heygen-com/hyperframes, https://hyperframes.heygen.com/concepts/frame-adapters
- https://github.com/MengTo/Skills, https://github.com/MengTo/threeui, https://github.com/MengTo?tab=repositories
- https://vercel.com/ai-gateway/models/gpt-6.2-astra.md, https://www.digitaltrends.com/computing/openai-gpt-6-2-astra-sol-launch/
- https://github.com/google/three-live, https://opensource.googleblog.com/2026/11/
- https://github.com/remotion-dev/remotion/blob/main/LICENSE.md, https://www.remotion.dev/docs/three-canvas
- https://github.com/motion-canvas/motion-canvas, https://github.com/redotvideo/revideo, https://github.com/showlab/Code2Video
- https://github.com/CloudAI-X/threejs-skills, https://github.com/majidmanzarpour/threejs-game-skills, https://github.com/patch-gg/pixelfx
- https://github.com/gamedev-skills/awesome-gamedev-agent-skills, https://github.com/htdt/godogen, https://github.com/arjun988/blender-skills
- https://github.com/ahujasid/mcp-for-blender, https://github.com/microsoft/TRELLIS.2, https://playwright.dev/docs/clock
- https://github.com/Donchitos/Claude-Code-Game-Studios, https://github.com/WhiteTowerAI/ohmygame, https://github.com/ZSeven-W/dsh-game-studio
- https://github.com/alexey-pelykh/puppeteer-capture, https://github.com/tungs/timecut, https://github.com/theatre-js/theatre
- https://gsap.com/licensing/, https://github.com/juliangarnier/anime, https://mediabunny.dev/
- https://www.agentpatterns.ai/security/browser-sandbox-agent-generated-html/

## Ek: kullanıcının sonradan paylaştığı örnekler (incelenmedi, X giriş istiyor)
- https://x.com/akella/status/2128476776074768684 (akella: Three.js / shader creative coding)
- https://x.com/niorasa47/status/2128306852962369684
- https://github.com/xikhar/papercraft — MIT, 2.9k yıldız, son push 2026-11-28. Pop-up kâğıt stilinde oyun/sahne/animasyon/video üreten agent skill; three.js paperkit kütüphanesi, `capture.py` (Playwright+ffmpeg, MP4, 4K/9:16, --verify-frames), ölç-eleştir döngüsü. "Stil paketi" biçimi için şablon adayı. Belirlenimcilik doğrulanmadı.
- https://github.com/ttillberg/codevember-2026 — MIT, son push 2026-12-04. Claude Code ile her gün bir Three.js işi; `docs/AGENTS.md` iş akışı, `.claude/skills/demo`, `pnpm grab NN --clip` MP4 yakalama. Gün 24 README'si: çevrimdışı fizik bake + periyodik hareket + pul shader'ı; serbest katmanın "ağır simülasyonu önceden bake et" kuralına doğrudan örnek.
- https://github.com/mrdoob/codevember-2026 — MIT (Three.js'in yaratıcısı), her gün bir sahne; kanyon, katedral, Mirage. Few-shot ve teknik referans.
- https://github.com/gkjohnson/three-gpu-pathtracer — MIT, 2.1k yıldız, son push 2026-12-03. three.js için GPU path tracer (three-mesh-bvh üstünde); şu anki sürüm **WebGPU gerektiriyor**, WebGPU yolu README'ye göre "henüz kararlı değil", three-mesh-bvh sürümü kilitlenmeli; denoise/upscale örneği var. Bizde kullanım: fotogerçekçi durağan iç mekânlar için tarayıcıda dolaylı ışık (yatak odası 30 tipi). Yakalama: kare başına sabit örnek sayısı `renderSample()` ile birikir; belirlenimcilik (örnekleme tohumu) ve headless Chrome'da WebGPU doğrulanmalı. Blender Cycles'a alternatif değil, hızlı önizleme/orta kalite seçeneği.
