# Serbest motion ("Code ile Üret") Uygulama Planı

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development. Adımlar `- [ ]` ile izlenir.

**Hedef (Goal):** Storyboard'daki "Code ile Üret" alanı tipografik şablonların ötesine geçsin: doğrulanmış sahne tarifi (şablon katmanı) ya da yerel kod modelinin yazdığı denetlenmiş sahne modülü (serbest katman) ile Three.js 2B/3B dünyalar üretilsin. Render yine `sinema.py kod` tek hattından geçer. Her sahne render öncesi statik ve dinamik denetimden geçer, iki render'da piksel aynı çıkar.

**Mimari (Architecture):**
- Statik JS çalışma zamanı `skills/sinema-studyo/kod_runtime/` (host, PRNG, parça kütüphanesi, stil paketleri, acorn tabanlı statik denetleyici). Bu dosyalar hem capture'da (`file://` importmap) hem önizlemede (token'lı asset yolu) aynen sunulur.
- Python katmanı (`_kod_tarif.py`, `_kod_runtime.py`, `_kod_denetim.py`, `_kod_serbest.py`, `_kod_elestirmen.py`, `_kod_onarim.py`, `_kod_yonlendirici.py`, `_kod_alt.py`) HTML'i kurar, denetimi ve onarım döngüsünü yürütür.
- `kod.py` ilk argümana göre alt komutlara dağıtır. Eski `sinema.py kod <film>` çağrısı aynen çalışır.
- Arka uç yeni `routes/kod_uret.py` (dry-run + confirm token), sandbox önizleme belgesi ve token'lı asset yolu sağlar.
- SPA yeni `kod-uret.tsx`, `kod-onizleme.tsx` (sandbox iframe + MessageChannel), taşınan 3B/mimari formları ve dar proxy doğrulayıcılarını ekler.

**Teknoloji (Tech stack):** Python 3 (`vendor/videoturko/.venv/bin/python`, pytest, numpy, cv2); Node 22, three@0.187.0 (`three/webgpu` + TSL, WebGL yedeği), acorn + acorn-walk (MIT); cinecode `capture.mjs` (READY / `captureFrame(i)` seek sözleşmesi, `awaitPromise: true`); MLX-Serve `http://127.0.0.1:11234` (`mlx-community/Qwen3-Coder-30B-A3B-Instruct-4bit` kurulu, VLM `mlx_medya.model_sec("vision")`); FastAPI arka uç (8742); Next 16 SPA (`codex-gui-spa`, vitest).

**Spec:** `docs/superpowers/specs/2026-12-04-serbest-motion-spec.md` (bağlayıcı). Araştırma: `docs/superpowers/motion-arastirma-2026-12-04.md` §4. Referanslar: `docs/superpowers/referans/threejs-2026-12-04/NOTLAR.md`.

## Genel Kısıtlar (Global Constraints, spec'ten aynen)
- "Üretim yalnız `sinema.py` alt komutlarıyla; Python `vendor/videoturko/.venv/bin/python`."
- "Ajan film onayı yazmaz, not uydurmaz, `--kapi-atla` yok; `remotion_lisans_kabul` otomatik geçmez."
- "GPU/LLM ağır işler ön kontrol + onay belirteci ile başlar; MLX-Serve yerel; testlerde model çağrısı mock."
- "Testler canlı film verisine dokunmaz. Gerçek render testleri yalnız tmp klasörde ve `FF_KOD_TESTS=1` ile."
- "Alınan açık kaynak yalnız MIT/Apache (atıf korunur): motion-prompt, dream-loop kalıbı, Three-Live fikri, claude-animation-skill, papercraft, mrdoob/codevember-2026, ttillberg/codevember-2026, MengTo/Skills, pixelfx, threejs-game-skills. Kaçın: OpenMontage (AGPL), mcp-for-blender ≥2.4 (GPL), Theatre studio (AGPL), Remotion (ücretli), TRELLIS.2/godogen (NVIDIA). GSAP lisans notuyla ya da anime.js (MIT)."
- "Türkçe arayüz metni, CLI bayrağı yok, uzun tire yok."
- Sahne sözleşmesi: "`export {duration, init(ctx), renderAt(t)}` (HyperFrames adapter kuralları); API allowlist'i istemde."
- Statik yasaklar: "`Math.random`, `Date.now`, `performance.now`, `fetch/XHR/WebSocket`, dış URL importu, `setTimeout`/rAF zaman kaynağı yasak; import allowlist. Rastgele her şey tohumlu PRNG'den."
- Dinamik: "kare 0/orta/son render, konsol hatası, boş/siyah kare, aynı kare iki kez render edilip piksel farkı (belirlenimcilik)."
- "LOOK=0: sahne renk tonu/grade/grain basmaz; bloom ve DOF optik efekt olarak kalabilir. Stil paketi ışığı tarif eder, rengi renk katmanına bırakır."
- Düzeltme döngüsü "en fazla N tur (varsayılan 3)".
- Önizleme: "iframe `sandbox="allow-scripts"` (allow-same-origin yok) + değişmez CSP (`default-src 'none'`, yalnız yerel asset origin'i); kontrol MessageChannel ile."
- Motor yönlendirici: "{2B şablon, 2B serbest, 3B şablon, 3B serbest, Blender}".
- Stil paketleri ilk sürümde 2: "manga / çizgi roman" ve "hologram nokta bulutu".
- Bu plana özgü sabitler (aşağıda gerekçeli):
  - PRNG `mulberry32`, alt akış tohumu `fnv1a32(seed + ":" + ad)`.
  - Host ton eşleme `THREE.NeutralToneMapping` (sahne değiştiremez).
  - Belirlenimcilik eşiği 0 farklı bayt (PNG) ve eşit `framemd5` (MP4).
  - Onarım `MAX_TUR = 3`.
  - Önizleme token ömrü 600 sn; dry-run token ömrü mevcut 5 dk.
  - Modül boyutu en fazla 64 KB; `duration` 0.5 ile 60 sn arası sayı literali.

## İnceleme Odağı (Review Focus)
1. Belirlenimcilik: `renderAt(t)` yalnız `t = i / fps` ve init durumuna bağlı mı; host `Math.random`'ı tohumlu akışla, `performance.now`/`Date.now`'u kare saatiyle değiştiriyor mu; iki render `framemd5` aynı mı?
2. Denetim kapalı kapı (fail closed) mı: düğüm (node) ya da acorn yoksa, denetim raporu bayatsa (`html_sha256` uyuşmuyorsa) `kod.py` serbest planı render etmiyor mu?
3. Önizleme yalıtımı: iframe'de `allow-same-origin` yok, CSP meta değişmez ve hash'li; asset yolu token'sız, süresi geçmiş ya da beyaz liste dışı yolda 404; SPA'nın diğer yollarında `X-Frame-Options: DENY` duruyor mu?
4. LOOK=0: `look0` kuralı grade/LUT/grain/film/sepia/hue/saturation düğümlerini ve `renderer.toneMapping`/`outputColorSpace` atamasını yakalıyor; bloom/DOF yalnız `ctx.post` üzerinden mi?
5. Onay: `kod sahne-uret` yalnız dry-run token'la ve arka uçta `is_gpu=True` iş olarak başlıyor; testlerde gerçek LLM/VLM çağrısı yok; ajan hiçbir onay yazmıyor mu?

## Paralellik Haritası
| Faz | Worktree / oturum | Sahip olduğu yollar | Bağımlılık |
|---|---|---|---|
| 0 | `spike` (tek, ilk) | `docs/superpowers/kararlar/2026-12-serbest-motion-faz0.md`, spike dosyaları yalnız tmp | yok |
| 1A | `w-py` | `skills/sinema-studyo/scripts/{_kod_tarif,_kod_runtime,_kod_denetim,_kod_alt}.py`, `kod.py`, `tests/test_kod_{tarif,runtime,denetim,alt}.py` | 0 |
| 1B | `w-js` | `skills/sinema-studyo/kod_runtime/{host,cekirdek,denetim}/**`, `kod_runtime/{API.md,ATIF.md,katalog.json,LICENSES/**}`, kök `package.json`/`package-lock.json`, `skills/sinema-studyo/CREDITS.md` | 0 |
| 2 | `w-js` | `kod_runtime/{atmosfer,donusum,kamera,post,ozne,tarif}/**`, `kod_runtime/ornekler/**` | 1B |
| 3 | `w-js` | `kod_runtime/stiller/**` | 2 (post ve malzeme API'si) |
| 4 | `w-py` | `scripts/{_kod_serbest,_kod_elestirmen,_kod_onarim,_kod_yonlendirici}.py`, `_modeller.py`, `_ortak.py` (yalnız `kod_modeli`), `kod.py`/`_kod_alt.py` ekleri, `tests/test_kod_{serbest,elestirmen,onarim,yonlendirici}.py`, `tests/fixtures/kod_serbest/**` | 1A (1B/2 için sahte runtime kökü) |
| 5 | `w-api` | `gui/backend/routes/kod_uret.py`, `gui/backend/kod_onizleme.py`, `gui/backend/app.py` (1 satır), `gui/backend/routes/shoot.py` (yalnız `sablon` Literal'i), `gui/backend/tests/test_kod_uret*.py` | 1A merge; CLI çıktısı mock |
| 6 | `w-spa` (ayrı git deposu `codex-gui-spa`) | `components/{kod-uret,kod-onizleme,sahne3d-ayarlari,mimari-ayarlari}.tsx`, `components/kod-render.tsx`, `components/shot-triptych.tsx` (montaj), `lib/kod-policy.ts`, `lib/proxy-policy.ts`, `app/api/studio/[...path]/route.ts`, `lib/security-headers.ts` (yalnız B dalında), `test/kod-*.test.ts(x)` | 5'in API sözleşmesi (bu plandaki şemalar); fetch mock |
| 7 | `final` (tek, son) | `tests/test_kod_basari.py`, `tests/fixtures/kod_basari/**`, `skills/sinema-studyo/references/kod-serbest.md`, `SKILL.md`, `references/ogrenilenler.md` | hepsi |

Sıralı olması gerekenler: 0 → (1A ∥ 1B) → (2 → 3 ∥ 4 ∥ 5) → 6 (5 sözleşmesi donunca, 5 ile paralel olabilir) → 7.

---

## Faz 0: Spike ve kapı (WebGPU, belirlenimcilik, önizleme yolu)

Amaç: üç kararı ölçerek vermek. Kod deposuna yalnız karar belgesi girer; spike HTML'leri `$TMPDIR/ff-faz0/` altında kalır. `capture.mjs`'e dokunulmaz (dış skill); ek Chrome bayrakları `--flags` ile verilir.

### Görev 0.1: Headless Chrome (macOS/Metal) WebGPU yakalama denemesi
- Files: create (tmp) `$TMPDIR/ff-faz0/webgpu_kup.html`, `webgl_kup.html`, `webgpu_forcewebgl_kup.html`. Hepsi 48 kare, 24 fps, 1280x720 ve aynı içerikte: dönen `MeshStandardMaterial` küp, `InstancedMesh` 2000 parçacık, bloom.
- Interfaces:
  - consumes: `capture.mjs` READY `{frames,fps,width,height,renderer}`, `captureFrame(i, mime, quality)`. `captureFrame` Promise döndürebilir (capture `awaitPromise: true` ile değerlendirir).
  - produces (karar belgesine): `renderer` dizesi (READY.renderer; `navigator.gpu.requestAdapter()` sonucu, `adapter.info.vendor/architecture`).
- Denenecek bayrak setleri (sırayla, ilk çalışan kazanır):
  1. yok (capture varsayılanı `--use-angle=metal --enable-gpu --ignore-gpu-blocklist`)
  2. `--flags "--enable-unsafe-webgpu"`
  3. `--flags "--enable-unsafe-webgpu --enable-features=WebGPUService"`
- Okuma yolu adayları (WebGPU kanvasından PNG):
  - (a) `renderer.render` sonrası `await renderer.waitForGPU?.()` ya da `device.queue.onSubmittedWorkDone()`, sonra aynı görevde 2D kanvasa `drawImage` ve `toDataURL`;
  - (b) `RenderTarget` + `await renderer.readRenderTargetPixelsAsync(...)` ile `ImageData`.
  - Hangisinin r187'de var ve çalışır olduğu kaydedilir.
- Ölçüm: `node capture.mjs --url <html> --probe`, ardından `--out <tmp> --format png --fresh`; kare başına süre; siyah kare yok.
- Commit: yok (tmp). Sonuç Görev 0.4'e.

### Görev 0.2: Belirlenimcilik ölçümü (üç renderer yolu)
- Her HTML için: `--verify` çıktısı (`deterministic: yes`), ayrıca iki ayrı süreçte `--frames 0,24,47 --out a/` ve `b/`, bayt bayt karşılaştırma (`cmp`). İki tam `--video` render, `ffmpeg -i x.mp4 -f framemd5 -` listeleri eşit mi?
- Ek denetim: `InstancedMesh` + `SimplexNoise({random: mulberry32(42)})` ile; `MeshPhysicalMaterial transmission` ile (WebGPU'da sıralama/kesinlik farkı var mı?).
- Kayıt alanları: `webgpu_calisiyor`, `webgpu_belirlenimci`, `forcewebgl_belirlenimci`, `webgl_belirlenimci`, `ms_kare_{webgpu,forcewebgl,webgl}`, `cozunurluk_ust_sinir` (1080p/4K kanvas sınırı).

### Görev 0.3: Önizleme yolu tasarımı (X-Frame-Options DENY ile uyum)
- Gerçek: SPA tüm yollara `X-Frame-Options: DENY` basar (`codex-gui-spa/lib/security-headers.ts:8`). Proxy yanıt başlıklarını beyaz listeyle geçirir (`app/api/studio/[...path]/route.ts`, `respond()`).
- Dal A (tercih): `<iframe sandbox="allow-scripts" srcdoc=...>`. srcdoc belgesine XFO uygulanmaz, köken opak olur.
  - CSP meta: `default-src 'none'; script-src 'sha256-<importmap>' 'sha256-<host-boot>' <ASSET>; connect-src <ASSET>; img-src <ASSET> data: blob:; style-src 'unsafe-inline'; worker-src blob:; base-uri 'none'; form-action 'none'`.
  - `<ASSET>` = `<SPA origin>/api/studio/kod-varlik/<token>/`.
  - Modül betikleri opak kökenden CORS modunda istenir; asset yanıtı `Access-Control-Allow-Origin: *` ve `Cross-Origin-Resource-Policy: cross-origin` taşımalı, proxy bu iki başlığı yalnız `kod-varlik` yolunda geçirmeli.
  - Spike: elle yazılmış srcdoc ile importmap + module script + GLB fetch + WebGL/WebGPU kanvası opak kökende çalışıyor mu (Chrome)?
- Dal B (A çalışmazsa): SPA'da tek yol `/kod-onizleme/:slug/:shot`. `next.config.ts` başlıklarında bu yol XFO'suz, onun yerine `Content-Security-Policy: <aynı ilke>; frame-ancestors 'self'`; iframe yine `sandbox="allow-scripts"`. Diğer bütün yollarda XFO DENY kalır.
- MessageChannel el sıkışması spike'ta denenir: ebeveyn `iframe.contentWindow.postMessage({tur:'ff-baglan', surum:1}, '*', [port2])`.

### Görev 0.4: Karar belgesi
- Files: create `docs/superpowers/kararlar/2026-12-serbest-motion-faz0.md`.
- İçerik (kesin alanlar):
  - `RENDERER_VARSAYILAN`: `"webgpu"` | `"webgpu-forcewebgl"` | `"webgl"`
  - `RENDERER_YEDEK`
  - `CHROME_EK_BAYRAK`: dize ya da boş
  - `OKUMA_YOLU`: `"kanvas-kopya"` | `"rt-async"`
  - `ONIZLEME_DALI`: `"A-srcdoc"` | `"B-ayri-yol"`
  - `PATHTRACER_SECENEGI`: true yalnız WebGPU belirlenimci ise
  - ölçüm tablosu (0.1, 0.2)
- Dallanma kuralı (sonraki fazlar buna uyar):
  - **Dal W (WebGPU belirlenimci):** host `WebGPURenderer()`; parçalar TSL; `PostProcessing` + `bloom()`/`dof()` düğümleri; three-gpu-pathtracer ileride seçenek.
  - **Dal F (WebGPU yok ama forceWebGL belirlenimci):** aynı TSL kodu, host `new WebGPURenderer({forceWebGL: true})`. Parça kütüphanesi değişmez.
  - **Dal G (ikisi de değil):** host klasik `WebGLRenderer({preserveDrawingBuffer:true})`; `ctx.post` uygulaması `kod_runtime/post/post-webgl.js` (EffectComposer, UnrealBloomPass, BokehPass); özel malzemeler `kod_runtime/malzeme-glsl/` (onBeforeCompile). Faz 2 görevlerinde her TSL dosyasının G karşılığı aynı adla `-glsl.js` sonekiyle yazılır.
- Commit: `docs(kod): serbest motion faz 0 karari (renderer, belirlenimcilik, onizleme yolu)`

---

## Sözleşmeler (Faz 1A ve 1B'nin ikisi de buna bağlı; bu bölüm donuk)

### S1. Sahne modülü (serbest katman), `.mjs`
```js
export const duration = 4.0;                    // sayı literali, 0.5 <= x <= 60
export async function init(ctx) { /* dünya kur */ }
export function renderAt(t) { /* t saniye; yalniz t ve init durumundan */ }
// istege bagli:
export function bake(ctx) { return Float32Array /* Faz 4.6 */ }
```
- `ctx` alanları:
  - `{ THREE, TSL, renderer, scene, camera, width, height, fps, frames, seed, rand, prng, gurultu, parca, post, kamera, varlik, bake, look, set, kameraHost }`
  - `rand(): number` [0,1) mulberry32
  - `prng(ad: string): () => number` (bağımsız akış)
  - `gurultu`: `{ simplex3(x,y,z), simplex4(x,y,z,w), fbm3(x,y,z,oktav) }`, tohumlu
  - `parca`: Faz 2 ad alanı (`parca.atmosfer.kur(ad, ayar)`, `parca.donusum.kur(ad, hedef, ayar)`, `parca.kamera.yol(tarif)`, `parca.ozne.kur(ad, ayar)`)
  - `post`: `{ bloom({esik, guc, yaricap}), dof({odak_m, f_stop, lens_mm}) }`
  - `kamera`: host kamera yolu varsa `{ uygula(t) }`
  - `varlik`: `{ glb(id): Promise<THREE.Group> }` (yalnız kayıtlı continuity GLB'leri)
  - `look`: yalnız ışık alanları
  - `kameraHost`: plan kamerası host'ta ise true; modül kamerayı hareket ettirmez
- Import allowlist (yalnız bunlar):
  - `three`, `three/webgpu`, `three/tsl`
  - `three/addons/math/MeshSurfaceSampler.js`, `three/addons/math/ImprovedNoise.js`, `three/addons/geometries/RoundedBoxGeometry.js`, `three/addons/utils/BufferGeometryUtils.js`, `three/addons/loaders/GLTFLoader.js`
  - `ff/*` (kod_runtime içi)
  - Dal G'de `three/addons/postprocessing/*` yalnız `ff/post` içinden; modülden değil.

### S2. Host HTML yer tutucuları (`kod_runtime/host/sahne.html`)
- `__FF_CSP__`: önizlemede `<meta http-equiv="Content-Security-Policy" ...>`, capture'da boş.
- `__FF_IMPORTMAP__`: JSON.
- `__FF_CFG__`: JSON; şeması:
  `{surum:1, mod:"tarif"|"serbest", width, height, fps, frames, seed, renderer:"webgpu"|"webgpu-forcewebgl"|"webgl", overlay:bool, onizleme:bool, modul_url:string|null, tarif:object|null, set:object|null, kamera:object|null, zaman:{baslangic_s:number}, look:object, varliklar:[{id,url}], bake_url:string|null}`
- Host global'leri:
  - capture için `window.READY`, `window.captureFrame(i, mime, quality)`
  - önizleme için `window.__ffHatalar: string[]` ve MessageChannel dinleyicisi
- Host tuzakları (modül yüklenmeden önce):
  - `Math.random = prng("__host")`. three'nin uuid'leri belirlenimci olur; modül kaynağında yine yasak.
  - `performance.now = Date.now = () => kareIndeksi * 1000 / fps`
  - `console.error` sarılır, `__ffHatalar`'a eklenir. `captureFrame` yeni hata görürse `throw new Error("FF konsol hatasi: " + ...)`.

### S3. MessageChannel protokolü (`surum: 1`)
- ebeveyn → çocuk: `{tur:"kare", i}`, `{tur:"oynat"}`, `{tur:"durdur"}`
- çocuk → ebeveyn: `{tur:"hazir", frames, fps, width, height, renderer}`, `{tur:"kare-tamam", i}`, `{tur:"hata", mesaj}`, `{tur:"konsol", seviye, mesaj}`
- Önizlemede oynatma host rAF'ıyla kare indeksini ilerletir; zaman yine `i / fps`.

### S4. Sahne tarifi (şablon katmanı) `kod_tarif` (shotlist plan alanı), surum 1
```json
{"surum":1,"katman":"3b","set_id":"vadi","sure_s":4.0,"seed":42,
 "atmosfer":{"ad":"kar_firtinasi","yogunluk":0.7,"ruzgar":[1.0,0.0,0.2]},
 "ozne":{"tur":"prosedurel","ad":"heykel","glb_id":null,"olcek":1.0,"konum":[0,0,0]},
 "donusum":{"ad":"akan_malzeme","baslangic_s":0.5,"bitis_s":3.5,"malzeme":"altin","yon":"asagi","parca_sayisi":20000},
 "kamera":{"hareket":"push_in","lens_mm":50,"baslangic_mesafe":6.0,"bitis_mesafe":4.0,"yukselme_derece":8.0,
           "dof":{"acik":true,"f_stop":2.8,"odak_m":4.5},"rack_focus":null,"salinim":0.0},
 "isik":{"anahtar_derece":[35,40],"anahtar_guc":1.0,"dolgu_orani":0.3,"arka_isik":true},
 "stil":null,"zaman":{"baslangic_s":0.0}}
```
- Kimlikler `katalog.json`'dan gelir:
  - `atmosfer.ad` ∈ {`sis`,`kar_firtinasi`,`orman_isigi`,`sualti`,`gece_okyanus`,`bulut_ustu`,`col_tozu`,`gece_sehir`,`uzay`,`yok`}
  - `donusum.ad` ∈ {`akan_malzeme`,`parcaciga_dagilma`,`patlama_toplanma`,`nokta_bulutu`,`yok`}
  - `kamera.hareket` ∈ {`sabit`,`orbit`,`dolly_in`,`dolly_out`,`push_in`,`crane`,`fly_through`,`takip`,`rack_focus`,`el_kamerasi`}
  - `ozne.ad` (prosedürel) ∈ {`heykel`,`kup_izgara`,`karahindiba`,`arazi`,`kedi_siluet`}
  - `stil` ∈ {`manga`,`hologram`,null}
- Sınırlar:
  - `lens_mm` 12 ile 200; `f_stop` 1.2 ile 22; `salinim` 0 ile 1; `yogunluk` 0 ile 1
  - `parca_sayisi` 100 ile 200000; `sure_s` 0.5 ile 60; `seed` 0 ile 2147483647
- Kamera terimleri Blender katmanıyla aynı kökler: `_blender_kamera.kamera_plani` mesafe/yükselme alanları aynen kullanılır.
- Set dosyası `03_previz/kod/setler/<set_id>.json`:
  `{surum:1, set_id, katman, atmosfer, ozne, isik, stil, seed, serbest_modul: "setler/<set_id>.mjs"|null, continuity:{location:id|null, objects:[id]}}`
- Birleşim: plan ⊕ set; planda yalnız `kamera`, `zaman`, `isik`, `donusum` set'i ezer.
- `set_id` deseni `^[a-z0-9][a-z0-9_-]{0,31}$`.

### S5. Yeni plan alanları (shotlist.json)
- `kod_mod`: `"sablon"` | `"serbest"` (yoksa `"sablon"`)
- `kod_sablon`: mevcut 6'ya `"tarif"` eklenir
- `kod_tarif` (S4), `kod_set` (set_id), `kod_stil`

### S6. Dosya düzeni (`<film>/03_previz/kod/`)
- `serbest/<plan>.mjs`: doğruluk kaynağı
- `serbest/<plan>.json`: köken ve denetim:
  `{surum:1, model, istem_sha256, stil, seed, turlar:[{tur, durum, ihlaller, elestiri}], denetim:{durum:"gecti"|"kaldi", html_sha256, modul_sha256, zaman}}`
- `<plan>.html`: capture için kurulmuş host; mevcut "özel HTML" yolu
- `serbest/<plan>.taslak.mjs`: döngü tükenirse; render edilmez
- `serbest/arsiv/<plan>_<YYYYmmdd_HHMMSS>/`: şablona dönüşte taşınır, silinmez
- `denetim/<plan>.json`, `bake/<plan>.bin`

### S7. Statik denetleyici G/Ç (`kod_runtime/denetim/statik.mjs`)
- stdin: modül kaynağı. argv: `--mod serbest|set`.
- stdout JSON: `{"ok":bool,"ihlaller":[{"kural":str,"satir":int,"sutun":int,"mesaj":str}]}`. Çıkış kodu 0 = ok, 1 = ihlal, 2 = ayrıştırma hatası.
- Kural kimlikleri (donuk):
  - `math_random`, `date_now`, `performance_now`
  - `ag_erisimi` (fetch, XMLHttpRequest, WebSocket, EventSource, sendBeacon, importScripts)
  - `dis_import` (http:, https:, `//`, data:, blob: ve dinamik `import()`)
  - `import_disi` (S1 allowlist dışı)
  - `zamanlayici` (setTimeout, setInterval, requestAnimationFrame, requestIdleCallback, setAnimationLoop, Clock)
  - `eval` (eval, Function, new Function, string'li setTimeout)
  - `dom_disi` (document.cookie, localStorage, sessionStorage, indexedDB, window.parent, top, opener, postMessage)
  - `look0`
  - `sozlesme` (duration/init/renderAt eksik ya da duration literal değil ya da aralık dışı)
  - `boyut` (> 65536 bayt)
  - `ayristirma`
- `look0` yasak listesi:
  - tanımlayıcılar: `FilmPass`, `FilmShader`, `LUTPass`, `LUT3dlLoader`, `LUTCubeLoader`, `LUTImageLoader`, `ColorCorrectionShader`, `HueSaturationShader`, `SepiaShader`, `VignetteShader`, `BrightnessContrastShader`, `ColorifyShader`, `DotScreenPass`, `GammaCorrectionShader`
  - TSL çağrıları: `film`, `lut3D`, `sepia`, `grayscale`, `saturation`, `vibrance`, `hue`, `posterize`, `colorTemperature`
  - atamalar: `renderer.toneMapping`, `renderer.toneMappingExposure`, `renderer.outputColorSpace`, `scene.backgroundIntensity`
  - bloom ve DOF yalnız `ctx.post` üzerinden.

---

## Faz 1A: Python temeli (tarif, host kurulumu, denetim sarmalayıcı, kod.py tümleşimi), worktree `w-py`

### Görev 1A.1: Tarif şeması ve doğrulayıcı
- Files: create `skills/sinema-studyo/scripts/_kod_tarif.py`; test `skills/sinema-studyo/tests/test_kod_tarif.py`, fixture `tests/fixtures/kod_runtime_kok/katalog.json` (1B'deki gerçek katalogla aynı kimlikler).
- Interfaces (produces):
  - `TARIF_SURUM = 1`
  - `SET_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")`
  - `def katalog_yukle(kok: Path | None = None) -> dict[str, Any]`: `kod_runtime/katalog.json`; kök `FF_KOD_RUNTIME_KOK` env ya da `Path(__file__).parents[1] / "kod_runtime"`
  - `def tarif_dogrula(ham: dict[str, Any], katalog: dict[str, Any]) -> tuple[dict[str, Any], list[str]]`: (normalize tarif, hata listesi Türkçe). Aralık dışı sayı sınırlanmaz, hata olur.
  - `def set_oku(film: Path, set_id: str) -> dict[str, Any] | None`
  - `def set_yaz(film: Path, veri: dict[str, Any]) -> Path`: `_ortak.json_yaz`
  - `def birlesik_tarif(shot: dict[str, Any], film: Path, katalog: dict[str, Any]) -> dict[str, Any]`: S4 birleşim kuralı
  - `def kamera_varsayilan(shot: dict[str, Any], kare: int) -> dict[str, Any]`: `_blender_kamera.kamera_plani(size, angle, move, kare)` sonucunu S4 kamera alanlarına çevirir
- Tests:
  - `test_tarif_dogrula_gecerli_ornek_normalize_eder`: S4 örneği hatasız; eksik alanlar varsayılanla dolar.
  - `test_tarif_bilinmeyen_atmosfer_hata`: `atmosfer.ad="duman"` hata verir, katalog kimlikleri mesajda listelenir.
  - `test_tarif_aralik_disi_lens_hata`: `lens_mm=8` hata verir.
  - `test_birlesik_tarif_plan_kamerasi_seti_ezer_atmosferi_ezmez`
  - `test_set_id_deseni_yol_kacisini_reddeder`: `"../x"` için ValueError.
  - `test_kamera_varsayilan_blender_terimleriyle_ayni`: `"slow push in"` olunca `bitis_mesafe = taban*0.8`.
- Commit: `feat(kod): sahne tarifi semasi ve set birlesimi (_kod_tarif)`

### Görev 1A.2: Host HTML kurucu (tarif ve serbest, capture ve önizleme kipleri)
- Files: create `scripts/_kod_runtime.py`; test `tests/test_kod_runtime.py`, fixture `tests/fixtures/kod_runtime_kok/host/sahne.html` (yer tutuculu sahte).
- Interfaces:
  - consumes: S2 yer tutucuları, `_kod_mimari.THREE_KOK`, Faz 0 kararı
  - produces:
    - `RENDERER_VARSAYILAN: str`: Faz 0 kararındaki değer
    - `RENDERER_SECENEKLERI = ("webgpu", "webgpu-forcewebgl", "webgl")`
    - `CHROME_EK_BAYRAK: str`: Faz 0'dan; boş olabilir
    - `MODUL_MAKS_BAYT = 65536`
    - `def runtime_kok() -> Path`
    - `def importmap(asset_kok: str | None) -> dict[str, Any]`: None ise `file://` URI'ler (three, three/webgpu, three/tsl, three/addons/, ff/), değilse `asset_kok + "three/..."`, `asset_kok + "ff/..."`
    - `def host_html(cfg: dict[str, Any], asset_kok: str | None = None, csp: str | None = None) -> str`: `</` kaçışı mevcut `kod.html_uret` ile aynı
    - `def tarif_html(shot: dict, film: Path, width: int, height: int, fps: int, overlay: bool = False, asset_kok: str | None = None) -> str`
    - `def serbest_html(shot: dict, film: Path, modul_yol: Path, width: int, height: int, fps: int, overlay: bool = False, asset_kok: str | None = None) -> str`
    - `def onizleme_csp(asset_kok: str, betik_hashleri: list[str]) -> str`: S0.3 ilkesi, sabit sıra
    - `def satir_ici_hashler(html: str) -> list[str]`: `'sha256-<b64>'`
- Tests:
  - `test_importmap_capture_kipinde_file_uri`
  - `test_importmap_onizleme_kipinde_asset_kok_onekli`
  - `test_host_html_cfg_kacisli_ve_yer_tutucu_kalmaz`: `__FF_` kalmaz, `</script>` enjeksiyonu kaçar.
  - `test_onizleme_csp_default_src_none_ve_frame_yok`: `default-src 'none'` ile başlar; `unsafe-eval` yok.
  - `test_satir_ici_hash_csp_ile_eslesir`
  - `test_serbest_html_modul_boyutu_siniri`: 65537 bayt için ValueError.
  - `test_renderer_varsayilan_faz0_secenegi`: `RENDERER_VARSAYILAN in RENDERER_SECENEKLERI`.
- Commit: `feat(kod): tarif ve serbest host HTML kurucu (_kod_runtime)`

### Görev 1A.3: Denetim sarmalayıcı (statik + dinamik), kapalı kapı
- Files: create `scripts/_kod_denetim.py`; test `tests/test_kod_denetim.py`.
- Interfaces:
  - consumes: S7 (node + `kod_runtime/denetim/statik.mjs`), `kod.capture_bul()`, `kod.node_bul()`, `_kod_dogrula.kareleri_dogrula`
  - produces:
    - `def statik_denetle(kaynak: str, mod: str = "serbest", calistir=subprocess.run) -> dict[str, Any]`: node ya da betik yoksa `{"ok": False, "ihlaller":[{"kural":"denetleyici_yok", ...}]}`
    - `def dinamik_denetle(html_yol: Path, tmp: Path, frames: int, calistir=subprocess.run) -> dict[str, Any]`: üç kare `--frames 0,{frames//2},{frames-1} --out tmp/a --format png --fresh`, ikinci süreçte aynı üç kare `tmp/b`, bayt eşitliği; `--verify`; `kareleri_dogrula` ile boş/siyah; stderr'de `FF konsol hatasi` ya da `page error` ise ihlal. Dönüş: `{"ok", "ihlaller":[{"kural": "konsol"|"siyah_kare"|"belirlenimci_degil"|"capture_hata", "mesaj", "kare"}], "kareler":[str]}`. `CHROME_EK_BAYRAK` doluysa `--flags` eklenir.
    - `def look0_dinamik_uyari(kareler: list[Path]) -> list[str]`: yalnız uyarı; ardışık karelerde statik kamera altında yüksek frekans gürültü enerjisi eşiği `GRAIN_ESIK = 0.015`
    - `def denetim_yaz(film: Path, plan: str, rapor: dict[str, Any]) -> Path`: `denetim/<plan>.json`
    - `def denetim_gecerli_mi(film: Path, plan: str, html_yol: Path) -> tuple[bool, str]`: `serbest/<plan>.json.denetim.durum == "gecti"` ve `html_sha256` eşleşmesi
- Tests:
  - `test_statik_node_yoksa_kapali_kapi`
  - `test_statik_ihlal_json_ayristirilir`: sahte subprocess çıktısı `math_random` döner.
  - `test_dinamik_iki_surec_farkli_bayt_belirlenimci_degil`: sahte capture farklı PNG yazar, kural `belirlenimci_degil`.
  - `test_dinamik_konsol_hatasi_ihlal`
  - `test_denetim_gecerli_mi_html_degisince_bayat`
  - `@pytest.mark.kod_render test_dinamik_gercek_basit_sahne_gecer`: `FF_KOD_TESTS=1`, tmp, 1B'nin `ornekler/kup.mjs`'i; 1B merge edilmeden atlanır.
- Commit: `feat(kod): statik/dinamik denetim sarmalayici, kapali kapi (_kod_denetim)`

### Görev 1A.4: `kod.py` alt komut dağıtımı ve render tümleşimi
- Files: create `scripts/_kod_alt.py`; modify `scripts/kod.py`; test `tests/test_kod_alt.py`, ayrıca `tests/test_kod.py`'ye regresyon.
- Interfaces:
  - `kod.py`:
    - `ALT_KOMUTLAR = ("katalog", "tarif", "set", "denetle", "yonlendir", "sahne-uret", "sablona-don", "bake")`
    - `calistir(argv)` başında `if argv and argv[0] in ALT_KOMUTLAR: return _kod_alt.calistir(argv)`
    - `SABLONLAR` sonuna `"tarif"`; `_GPU_SABLONLAR` = {"sahne3d", "mimari", "tarif"}
    - `html_uret(...)` içinde `sablon == "tarif"` ise `_kod_runtime.tarif_html(...)`
    - Render döngüsünde `kaynak == "ozel"` ve `serbest/<plan>.json` varsa `_kod_denetim.denetim_gecerli_mi` false olunca `kayit["durum"] = "denetim_gerekli"`, `kayit["hata"]="Sahne denetimden geçmedi; önce sahneyi yeniden üretin."`, iş atlanır, `hatali = True`.
    - Serbest/tarif işinde `CHROME_EK_BAYRAK` doluysa `komut`'a `--flags` eklenir; işçi sayısı 1.
  - `_kod_alt.py`:
    - `def calistir(argv: list[str]) -> int`. Bu fazda `katalog`, `tarif`, `set`, `denetle` gelir; `yonlendir`, `sahne-uret`, `sablona-don`, `bake` Faz 4'te eklenir (şimdilik çıkış 2 ve "henuz yok").
    - `sinema.py kod katalog [--json]`: `{katalog, stiller:[{id, ad_tr}], rendererler, renderer_varsayilan}`
    - `sinema.py kod tarif <film> --plan ID [--tarif-json '<json>' | --goster] [--mod sablon|serbest] [--set ID] [--stil ID] [--json]`: doğrular, plana `kod_tarif`, `kod_sablon="tarif"`, `kod_mod`, `kod_set`, `kod_stil` yazar; JSON en fazla 16384 bayt
    - `sinema.py kod set <film> --set ID [--set-json '<json>' | --goster] [--json]`
    - `sinema.py kod denetle <film> --plan ID [--dinamik] [--json]`: modül varsa statik (+dinamik), raporu yazar, `serbest/<plan>.json.denetim`'i günceller. Ancak yalnız denetim geçerse `durum="gecti"` olur.
- Tests:
  - `test_eski_cagri_degismez_dry_run`: `kod.calistir([film, "--dry-run", "--json"])` önceki JSON anahtarlarıyla aynı.
  - `test_alt_komut_katalog_json`
  - `test_tarif_yaz_shotlista_alanlari_ekler`: tmp film; `kod_sablon == "tarif"`.
  - `test_tarif_json_boyut_siniri_reddeder`
  - `test_denetimsiz_serbest_plan_render_edilmez`: dry-run olmayan çağrıda sahte capture hiç çağrılmaz, `durum == "denetim_gerekli"`.
  - `test_tarif_sablonu_gpu_tek_isci`: komutta `--workers 1`.
  - `test_sinema_py_kod_katalog_alt_komutu`: `sinema.py kod katalog --json` runpy ile.
- Commit: `feat(kod): kod alt komutlari (katalog/tarif/set/denetle) ve denetim kapili render`

---

## Faz 1B: JS çalışma zamanı çekirdeği ve statik denetleyici, worktree `w-js`

Testler Node'un yerleşik `node --test` koşucusuyla (`kod_runtime/test/*.test.mjs`) ve pytest köprüsüyle. Pytest köprüsü `tests/test_kod_runtime_js.py` dosyasıdır; Faz 7'de eklenir, 1B'de yalnız `node --test` kullanılır ve `w-py` dosyalarına dokunulmaz.

### Görev 1B.1: Paket iskeleti, lisans ve atıf
- Files:
  - create `skills/sinema-studyo/kod_runtime/ATIF.md` (alınan her kaynak: ad, URL, lisans, commit, hangi dosya), `kod_runtime/LICENSES/` (her alıntı kaynağın LICENSE metni)
  - create `kod_runtime/README.md` (dosya düzeni, sözleşme S1 ile S3'e bağlantı)
  - modify kök `package.json`: `dependencies` içine `"acorn": "^8"` ve `"acorn-walk": "^8"` (zaten transitif kurulu, doğrudan bağımlılık yapılır), ve `package-lock.json`
  - modify `skills/sinema-studyo/CREDITS.md` (three.js MIT, acorn MIT, alınan örnekler)
- Kural: GSAP kullanılmaz (lisans notu gerekmesin); yumuşatma eğrileri kendi `ff/zaman.js`'te.
- Test: `kod_runtime/test/lisans.test.mjs`. `ATIF.md`'deki her satırın lisansı `MIT|Apache-2.0`; `LICENSES/` dosyası var mı; yasak adlar (OpenMontage, Theatre, Remotion, TRELLIS, godogen) geçmez.
- Commit: `chore(kod-runtime): paket iskeleti, lisans ve atif dosyalari`

### Görev 1B.2: Host ve çekirdek
- Files: create
  - `kod_runtime/host/sahne.html` (S2)
  - `kod_runtime/host/ff-host.js` (READY/captureFrame, tuzaklar, önizleme MessageChannel S3, renderer seçimi `cfg.renderer` + Faz 0 `OKUMA_YOLU`)
  - `kod_runtime/cekirdek/prng.js`: `export function mulberry32(seed: number): () => number`, `export function fnv1a32(s: string): number`, `export function akis(seed, ad)`
  - `kod_runtime/cekirdek/gurultu.js`: tohumlu simplex 3D/4D + `fbm3`, kendi kodu
  - `kod_runtime/cekirdek/zaman.js`: `export const egri = {lineer, girisCikis, cikis, giris, yay}`, `export function aralik(t, a, b): number` (0..1 sınırlı)
  - `kod_runtime/cekirdek/ctx.js`: `export async function ctxKur(cfg, renderer, scene, camera): Promise<Ctx>`
  - `kod_runtime/ornekler/kup.mjs`: en küçük geçerli modül
  - `kod_runtime/API.md`: istemde aynen kullanılacak allowlist ve ctx belgesi, en fazla 250 satır
- Tests (`kod_runtime/test/cekirdek.test.mjs`):
  - `mulberry32 ayni tohum ayni dizi`: ilk 5 değer sabit vektöre eşit (kilitli test vektörü).
  - `akis farkli adlar bagimsiz`
  - `gurultu tohumla belirlenimci`
  - `aralik sinirli`
- Tests (`kod_runtime/test/host.test.mjs`, jsdom yok; saf fonksiyonlar):
  - `cfg dogrulama eksik frames reddeder`
  - `kare saati performance.now yerine i*1000/fps`
- Commit: `feat(kod-runtime): host, mulberry32 PRNG, tohumlu gurultu, ctx`

### Görev 1B.3: Statik denetleyici (acorn)
- Files: create `kod_runtime/denetim/statik.mjs`, `kod_runtime/denetim/kurallar.json` (S7 listeleri, `look0` listesi, import allowlist); test `kod_runtime/test/statik.test.mjs` ve `kod_runtime/test/vakalar/*.mjs` (her kural için bir ihlal vakası + bir temiz vaka).
- Interfaces: S7 G/Ç; `export function denetle(kaynak: string, mod: "serbest"|"set"): {ok, ihlaller}` (birim testi için de dışa açık).
- Tests:
  - `math_random yakalanir (Math["random"] dahil)`
  - `globalThis.Math.random takma adi yakalanir`
  - `dinamik import ve http import dis_import`
  - `three/addons allowlist disi import_disi`
  - `setAnimationLoop zamanlayici`
  - `new Function eval`
  - `FilmPass ve TSL saturation look0`
  - `renderer.toneMapping atamasi look0`
  - `duration literal degil sozlesme`
  - `65537 bayt boyut`
  - `temiz kup.mjs ok`
- Commit: `feat(kod-runtime): acorn tabanli statik denetleyici ve LOOK=0 kurali`

### Görev 1B.4: Parça kataloğu (kimlikler donuk)
- Files: create `kod_runtime/katalog.json`; şema: `{surum:1, atmosfer:{<id>:{ad_tr, parametreler:{<ad>:{tur, min, max, varsayilan}}}}, donusum:{...}, kamera:{...}, ozne:{...}, stil:{...}, rendererler:[...]}`. Kimlikler S4'tekilerle aynı.
- Test: `katalog.test.mjs`. Her kimlik için Faz 2'de dosya var mı? Bu test Faz 2 sonunda yeşile döner; 1B'de `todo` olarak işaretli. Kimlik kümesi S4 ile birebir eşleşir.
- Commit: `feat(kod-runtime): parca katalogu (atmosfer, donusum, kamera, ozne, stil kimlikleri)`

---

## Faz 2: Three.js parça kütüphanesi (statik JS), worktree `w-js`

Ortak kural: her parça `export function kur(ctx, ayar): { guncelle(t: number): void, at?(): void }`. `guncelle` saf: aynı `t` aynı durum, önceki çağrıya bağımlılık yok. Parçacık konumları `t`'den analitik ya da init'te sabit adımla önceden hesaplanmış tablodan okunur. Rastgelelik yalnız `ctx.prng("<parca>:<ad>")`. Dal G'de her TSL malzemesinin `-glsl.js` eşi aynı dışa aktarım adıyla yazılır.

### Görev 2.1: Post (bloom, DOF) ve ışık temeli
- Files: create `kod_runtime/post/post.js` (Dal W/F: `PostProcessing`, TSL `bloom()`, `dof()`), `kod_runtime/post/post-webgl.js` (yalnız Dal G), `kod_runtime/isik/isik.js` (`export function isikKur(ctx, isikTarifi)`: anahtar + dolgu + arka, gölge texel snapping mevcut sahne3d'deki gibi).
- Interfaces: `ctx.post.bloom({esik=0.85, guc=0.6, yaricap=0.4})`, `ctx.post.dof({odak_m, f_stop, lens_mm})`. Ton eşleme host'ta `NeutralToneMapping`; post içinde renk düğümü yok.
- Test: `post.test.mjs`. `post.js` kaynağı statik denetimden `look0` ihlalsiz geçer (kütüphane de kurala tabi); dışa aktarım adları.
- Commit: `feat(kod-runtime): bloom/DOF post ve isik temeli`

### Görev 2.2: Atmosfer ön ayarları (9)
- Files: create `kod_runtime/atmosfer/{sis,kar_firtinasi,orman_isigi,sualti,gece_okyanus,bulut_ustu,col_tozu,gece_sehir,uzay}.js`, `kod_runtime/atmosfer/index.js` (`export function kur(ctx, ad, ayar)`), ortak `kod_runtime/atmosfer/parcacik_alani.js`.
  - `parcacik_alani.js`: `InstancedMesh`; konum `(baslangic + ruzgar*t + gurultu(t)) mod kutu`, analitik.
- Teknik notlar:
  - `orman_isigi`: god rays için ekran uzayı radyal örnekleme ya da hacim koni mesh (additive).
  - `sualti`: mesafe soğurması sis + kostik projeksiyon dokusu (`t` ile kayan prosedürel).
  - `gece_okyanus`: Gerstner dalgaları `t` ile.
  - `bulut_ustu`: katmanlı sprite bulut.
  - `uzay`: tohumlu yıldız alanı.
  - Sis rengi ışık tarifinden türetilir; grade yok.
- Test: `atmosfer.test.mjs`. Her ad `index.js`'te kayıtlı; `kar_firtinasi` için `guncelle(1.5)` iki kez aynı instanceMatrix dizisini üretir (headless gerektirmeyen saf konum fonksiyonu `konumlar(t)` dışa açık).
- Commit: `feat(kod-runtime): 9 atmosfer on ayari (kar firtinasi, orman isigi, sualti...)`

### Görev 2.3: Dönüşüm efektleri (4)
- Files: create `kod_runtime/donusum/{akan_malzeme,parcaciga_dagilma,patlama_toplanma,nokta_bulutu}.js`, `kod_runtime/donusum/index.js`.
- Davranış:
  - `akan_malzeme`: iki malzeme karışımı (mat beyaz ve metalik altın); maske = `fbm3(konum) + yon·konum` ile ilerleme eşiği `aralik(t, baslangic_s, bitis_s)`; TSL `mix`.
  - `parcaciga_dagilma`: MeshSurfaceSampler ile init'te N nokta (tohumlu sampler, `random` olarak `ctx.prng`); her parçacık yolu analitik (rüzgâr + gürültü + gecikme = f(yükseklik)).
  - `patlama_toplanma`: instanced parçalar; konum = `lerp(ev, ev + yon*mesafe*egri(p))`, `p = aralik(...)`; ters yön toplanma.
  - `nokta_bulutu`: MeshSurfaceSampler noktaları + additive `PointsMaterial` ya da TSL nokta malzemesi; iskeletli GLB için kare zamanına bağlı `AnimationMixer.setTime(t)` sonrası yeniden örnekleme yok, bağlı skin ağırlığıyla taşıma.
- Test: `donusum.test.mjs`. Her efektin saf `durum(t)` yardımcısı için iki çağrı aynı; `p` 0 ve 1 uçlarında beklenen değer.
- Commit: `feat(kod-runtime): donusum efektleri (akan malzeme, dagilma, patlama/toplanma, nokta bulutu)`

### Görev 2.4: Kamera ve lens sözlüğü
- Files: create `kod_runtime/kamera/kamera.js`: `export function yol(tarif, hedef): { uygula(camera, t, sure) }`; hareketler S4 listesi; `lens_mm`'den FOV için `fov = 2*atan(24/(2*lens_mm))` (35 mm tam kare dikey 24 mm); `el_kamerasi` salınımı `gurultu.simplex3(t*f, ...)` ile; `rack_focus` `ctx.post.dof` odak geçişi. Ayrıca `kod_runtime/kamera/sozluk.json` (TR ad, EN ad, Blender `move` kökü eşlemesi, `_blender_kamera` anahtar sözcükleri).
- Test: `kamera.test.mjs`. `lens_mm=50` için fov ≈ 26.99°; `push_in` t=0 ve t=sure mesafeleri; `el_kamerasi` aynı t aynı ofset; `sozluk.json` kökleri `_blender_kamera`'daki `push`, `dolly in`, `orbit`, `pull` sözcüklerini kapsar.
- Commit: `feat(kod-runtime): kamera/lens sozlugu (Blender terimleriyle ayni)`

### Görev 2.5: Prosedürel özneler ve tarif çalıştırıcı
- Files: create
  - `kod_runtime/ozne/{heykel,kup_izgara,karahindiba,arazi,kedi_siluet}.js`, `kod_runtime/ozne/index.js`
    - `heykel`: lathe + gürültü yer değiştirme büst/vazo
    - `karahindiba`: instanced sap + şemsiye tohum
    - `arazi`: heightmap fbm + kar malzemesi, vadi kesiti
    - `kedi_siluet`: basit prosedürel hacim, hologram için
  - `kod_runtime/tarif/calistir.js`: `export async function tarifKur(ctx, tarif): { renderAt(t) }`, S4'ü parçalara bağlar; GLB öznesi `ctx.varlik.glb(id)`
  - `kod_runtime/ornekler/{karahindiba,kar_vadisi,patlayan_kupler}.mjs`: serbest few-shot örnekleri; kütüphaneyi kullanır, denetimden geçer
- Test: `tarif.test.mjs`. S4 örnek tarifinin parça seçimi; her örnek `.mjs` statik denetimden `ok`; `katalog.test.mjs` artık tam yeşil.
- Commit: `feat(kod-runtime): prosedurel ozneler, tarif calistirici ve few-shot ornekleri`

---

## Faz 3: Stil paketleri (manga, hologram), worktree `w-js`

Paket biçimi (papercraft düzeninden esinli, kod alınmaz): `kod_runtime/stiller/<id>/`
- `paket.json`: `{id, ad_tr, surum:1, kurallar:{isik_basamaklari:int, kontur:{acik, kalinlik_px}, palet_ipucu_isik:[hex], malzeme:"toon"|"emissive_nokta", kamera_egilimi:[hareket]}, denetim:{gerekli_parcalar:[...], yasak_parcalar:[...]}}`
- `istem.md`: en fazla 80 satır; yalnız ışık ve biçim, renk derecelendirme yok
- `ornek1.mjs`, `ornek2.mjs`
- `malzeme.js`
- `palet_ipucu_isik` yalnız ışık renkleri için kullanılır; renk katmanına (grade) değil.

### Görev 3.1: "manga / çizgi roman" paketi
- Files: create `kod_runtime/stiller/manga/{paket.json,istem.md,malzeme.js,ornek1.mjs,ornek2.mjs}`.
  - `malzeme.js`: TSL toon basamaklı ışık (`isik_basamaklari=3`), ters kabuk ya da normal/derinlik kenar algılamalı kontur (post, `ctx.post.kontur` ekler; renk düğümü değil, çizgi).
  - Dal G: `malzeme-glsl.js`.
- Not: kontur çizgisi grade sayılmaz. `look0` listesine girmez, ama `ctx.post` dışı post yasak kalır. `post.js`'e `kontur()` eklemek Faz 2 dosyasıdır; Faz 3 aynı worktree'de sıralı, çakışma yok.
- Test: `stiller.test.mjs`. `paket.json` şeması; örnekler statik denetimden geçer; `istem.md` "grade", "LUT", "renk tonu" sözcüklerini içermez.
- Commit: `feat(kod-runtime): manga stil paketi (toon isik, kontur)`

### Görev 3.2: "hologram nokta bulutu" paketi
- Files: create `kod_runtime/stiller/hologram/{paket.json,istem.md,malzeme.js,ornek1.mjs,ornek2.mjs}`. Emissive additive noktalar + neon ızgara zemin + bloom; `gerekli_parcalar: ["donusum.nokta_bulutu"]`.
- Test: `stiller.test.mjs` hologram vakaları.
- Commit: `feat(kod-runtime): hologram nokta bulutu stil paketi`

---

## Faz 4: Serbest katman, eleştirmen, onarım döngüsü, yönlendirici, worktree `w-py`

Bağımlılık: 1A merge edilmiş olmalı. 1B/2/3 dosyaları henüz yoksa testler `tests/fixtures/kod_runtime_kok/` sahte köküyle (`FF_KOD_RUNTIME_KOK`) koşar.

### Görev 4.1: Kod modeli rolü
- Files: modify `scripts/_modeller.py`, `scripts/_ortak.py`; test `tests/test_kod_serbest.py::test_kod_rolu_*`.
- Interfaces:
  - `_modeller.ROLES["kod"] = ("Kod üretimi", "Code ile Üret serbest sahne modülü için yerel kod modeli.", ("kod_modeli",))`
  - `_ortak.VARSAYILAN["kod_modeli"] = "mlx-community/Qwen3-Coder-30B-A3B-Instruct-4bit"`
- Tests: `test_kod_rolu_listede`, `test_kod_modeli_varsayilan`.
- Commit: `feat(kod): kod modeli rolu (Qwen3-Coder varsayilan)`

### Görev 4.2: İstem kurucu ve LLM çağrısı
- Files: create `scripts/_kod_serbest.py`; test `tests/test_kod_serbest.py`; fixtures `tests/fixtures/kod_serbest/{basit_kup.yanit.json,ihlalli.yanit.json,duzeltilmis.yanit.json}`.
- Interfaces:
  - `MAX_TOKEN = 6000`, `SICAKLIK = 0.2`, `ZAMAN_ASIMI_SN = 300`
  - `YANIT_SEMASI = {"type":"object","properties":{"modul":{"type":"string"},"aciklama":{"type":"string"},"kullanilan_parcalar":{"type":"array","items":{"type":"string"}}},"required":["modul","aciklama","kullanilan_parcalar"],"additionalProperties":False}`
  - `def baglam_topla(film: Path, shot: dict) -> dict[str, Any]`:
    - `{plan_metni` (`kod.plan_metni`), `look_isik` (`_look_dna.yukle` yalnız ışık alanları), `continuity` (plan kimlikleri ve kayıtlı GLB'leri, `_kod_sahne3d.glb_varliklari_bul`), `stil` (`paket.json` + `istem.md`), `set` (`_kod_tarif.set_oku`), `sure_s`, `seed}`
  - `def istem_kur(baglam: dict, onceki: list[dict] | None = None, duzeltme: str | None = None) -> list[dict[str, str]]`:
    - sistem: S1 sözleşmesi + `kod_runtime/API.md` aynen + kurallar listesi (S7 kural adları Türkçe açıklamayla) + "renk tonu/grade/grain yok"
    - few-shot: `ornekler/*.mjs` en fazla 2 + stil örnekleri en fazla 2
    - kullanıcı: bağlam JSON
    - önceki turların ihlal ve eleştiri notları
  - `def modul_iste(mesajlar: list[dict], gonder=None, model: str | None = None) -> dict[str, Any]`:
    - `_yorumcu._post("/v1/chat/completions", govde, timeout=ZAMAN_ASIMI_SN)`
    - `response_format` json_schema `kod_sahne_modulu`
    - JSON ayrıştırılamazsa ilk ```js bloğuna düşer
    - Dönüş `{modul, aciklama, kullanilan_parcalar}`
  - `def kayitli_gonder(dizin: Path) -> Callable`: `--kayitli-yanit` için; sıradaki `<n>.yanit.json`'ı döndürür, ağ yok
  - `def model_bosalt(model: str | None = None) -> None`: `_yorumcu.bosalt`
- Tests:
  - `test_istem_api_md_ve_sozlesme_icerir`
  - `test_istem_look_yalniz_isik_alanlari`: renk/grade alanı istemde yok.
  - `test_istem_onceki_ihlaller_eklenir`
  - `test_modul_iste_json_sema_govdesi`: sahte gonder; `model == kod_modeli`, `response_format.json_schema.name == "kod_sahne_modulu"`.
  - `test_modul_iste_kod_blogu_yedegi`
  - `test_kayitli_gonder_sirali_ve_agsiz`: `urllib.request.urlopen` monkeypatch ile patlatılır, çağrılmaz.
- Commit: `feat(kod): serbest katman istem kurucu ve yerel kod modeli cagrisi`

### Görev 4.3: Eleştirmen (keyframe benzerliği + VLM)
- Files: create `scripts/_kod_elestirmen.py`; test `tests/test_kod_elestirmen.py`.
- Interfaces:
  - `SSIM_ESIK = 0.35`, `KARSILASTIRMA_PX = 512`
  - `def hedef_keyframe(film: Path, shot: dict) -> Path | None`: planın `keyframe` alanı; yalnız onaylı/seçili kare, onay yazılmaz
  - `def benzerlik(kare: Path, hedef: Path) -> float`: cv2 gri tonlu SSIM, 512 px uzun kenar
  - `def vlm_karar(kare: Path, plan_metni: str, hedef: Path | None, stil: str | None, gonder=None) -> dict[str, Any]`:
    - `{"karar":"uygun"|"duzelt"|"vlm_yok", "notlar":[str]}`
    - model `mlx_medya.model_sec("vision")`; image_url data URI (`_referans.py` kalıbı)
    - sonra `gorsel._vlm_bosalt` eşi
  - `def elestir(kareler: list[Path], film: Path, shot: dict, stil: str | None, gonder=None) -> dict[str, Any]`:
    - `{"benzerlik": float|None, "vlm": {...}, "gecti": bool}`
    - `gecti = vlm.karar in ("uygun","vlm_yok") and (benzerlik is None or benzerlik >= SSIM_ESIK)`
    - `vlm_yok` engellemez, uyarı olur
- Tests:
  - `test_benzerlik_ayni_gorsel_1`
  - `test_benzerlik_farkli_dusuk`
  - `test_keyframe_yoksa_yalniz_vlm`
  - `test_vlm_ulasilamaz_vlm_yok_engellemez`
  - `test_vlm_duzelt_notlari_doner`: sahte gonder.
- Commit: `feat(kod): serbest sahne elestirmeni (SSIM + VLM karari)`

### Görev 4.4: Onarım döngüsü ve `sahne-uret` / `sablona-don`
- Files: create `scripts/_kod_onarim.py`; modify `scripts/_kod_alt.py`; test `tests/test_kod_onarim.py`.
- Interfaces:
  - `MAX_TUR = 3`
  - `@dataclass(frozen=True) class TurSonucu: tur: int; durum: str; ihlaller: tuple[dict, ...]; elestiri: dict | None`
    - `durum` ∈ {"statik_kaldi","dinamik_kaldi","elestiri_duzelt","gecti"}
  - `@dataclass(frozen=True) class DonguSonucu: durum: str; turlar: tuple[TurSonucu, ...]; modul_yol: Path | None; html_yol: Path | None`
    - `durum` ∈ {"gecti","basarisiz"}
  - `def dongu(film: Path, shot: dict, *, max_tur: int = MAX_TUR, stil: str | None, duzeltme: str | None, gonder=None, vlm_gonder=None, denetle_statik=..., denetle_dinamik=..., width: int = 1280, height: int = 720, fps: int = 24) -> DonguSonucu`
    - Akış: istem, modül, statik, host html (tmp), dinamik, eleştirmen.
    - Başarıda `serbest/<plan>.mjs`, `<plan>.html` (capture kipi, plan boyutunda yeniden kurulur), `serbest/<plan>.json` (S6, `denetim.durum="gecti"`, `html_sha256`) yazılır.
    - Tükenirse `serbest/<plan>.taslak.mjs` ve köken JSON `durum="kaldi"`; `<plan>.html` yazılmaz ya da var olan eski HTML'e dokunulmaz.
    - Bitişte `model_bosalt()`.
  - CLI:
    - `sinema.py kod sahne-uret <film> (--plan ID | --set ID) [--stil manga|hologram] [--tur 1..3] [--duzeltme "metin"] [--kayitli-yanit DIZIN] [--dry-run] [--json]`
      - dry-run çıktısı: `{durum:"dry-run", plan, model, model_hazir, stil, tur, tahmin_dk, uyarilar}`; yazma yok
      - `--set` set modülünü üretir (`setler/<id>.mjs`); plan kamerası host'ta (`kameraHost=true`)
    - `sinema.py kod sablona-don <film> --plan ID [--json]`: serbest dosyaları `serbest/arsiv/<plan>_<ts>/`'e taşır, `<plan>.html`'i de taşır, `kod_mod="sablon"`; silme yok
- Tests:
  - `test_dongu_ilk_turda_gecer`: kayıtlı `basit_kup`, sahte denetimler ok; dosyalar yazıldı, `denetim.durum == "gecti"`.
  - `test_dongu_statik_ihlal_sonra_duzelir`: `ihlalli` sonra `duzeltilmis`; tur 2'de geçer; 2. istemde ihlal adı var.
  - `test_dongu_uc_turda_tukenir_html_yazmaz`
  - `test_dongu_vlm_duzelt_notu_modele_doner`
  - `test_sahne_uret_dry_run_yazmaz`
  - `test_sablona_don_arsive_tasir_silmez`
  - `test_dongu_bitince_model_bosaltilir`
- Commit: `feat(kod): serbest sahne onarim dongusu, sahne-uret ve sablona-don alt komutlari`

### Görev 4.5: Motor yönlendirici
- Files: create `scripts/_kod_yonlendirici.py`; modify `_kod_alt.py` (`yonlendir`); test `tests/test_kod_yonlendirici.py`.
- Interfaces:
  - `KATMANLAR = ("2b_sablon", "2b_serbest", "3b_sablon", "3b_serbest", "blender")`
  - `def yonlendir(shot: dict, cont: dict, tarif_katalog: dict) -> dict[str, Any]`:
    - `{"shot_id", "katman", "gerekce", "guven", "oneri_tarif": dict|None}`
    - Kurallar sıralı:
      - `_kod_oneri.plan_kod_onerileri` eşleşirse `2b_sablon`
      - fotogerçekçi + durağan sözcükleri ("fotogercekci", "gercekci", "ic mekan", "urun cekimi", hareket yok) varsa `blender`
      - katalog atmosfer/dönüşüm/stil anahtar sözcüğü eşleşirse `3b_sablon`, `oneri_tarif` dolu
      - "stilize", "efekt", "parcacik", "hologram", "manga", "dagil", "patla" varsa ve şablon karşılamıyorsa `3b_serbest`
      - yazı/grafik ağırlıklı ama şablon dışıysa `2b_serbest`
  - CLI `sinema.py kod yonlendir <film> [--plan ID] [--json]`, salt okunur.
- Tests: `test_baslik_karti_2b_sablon`, `test_fotogercekci_ic_mekan_blender`, `test_kar_firtinasi_3b_sablon_tarif_onerir`, `test_manga_ark_3b_serbest`, `test_yonlendir_dosya_yazmaz`.
- Commit: `feat(kod): motor yonlendirici (2B/3B sablon/serbest, Blender)`

### Görev 4.6: Ağır simülasyon bake
- Files: modify `_kod_alt.py` (`bake`), `_kod_runtime.py` (cfg `bake_url`); test `tests/test_kod_alt.py::test_bake_*`.
- Interfaces: `sinema.py kod bake <film> --plan ID [--json]`. Modülde `export function bake(ctx)` varsa capture `--probe` kipi yerine host'un `?bake=1` kipinde tek seferlik çalıştırılır; host `window.FF_BAKE` Float32Array'ini data URL'e çevirir; `bake/<plan>.bin` ve `sha256` köken JSON'a `bake_sha256` olarak yazılır. Render'da `ctx.bake` = ArrayBuffer. Bake değişirse denetim bayatlar.
- Tests: `test_bake_yoksa_atlanir`, `test_bake_sha_denetimi_bayatlatir` (sahte).
- Commit: `feat(kod): agir simulasyon icin onceden bake (kod bake)`

---

## Faz 5: Arka uç rotaları, worktree `w-api`

Desen: `routes/shoot.py` kod rotaları. Gövde doğrulama, sonra `argv`, sonra dry-run'da `runner.run_capture("kod", [...,"--dry-run","--json"])` ve `dry_run_store.issue(["kod", *argv])`, gerçek istekte `dry_run_store.verify`, sonra `runner.start_job`, sonra `consume`.

### Görev 5.1: Tarif/katalog/yönlendirici uçları
- Files: create `gui/backend/routes/kod_uret.py`; modify `gui/backend/app.py` (router listesine `kod_uret.router`); test `gui/backend/tests/test_kod_uret.py`.
- Uçlar:
  - `GET /api/kod/katalog`: `run_capture("kod", ["katalog","--json"])` sonucu
  - `GET /api/projects/{slug}/kod/yonlendir?plan=ID`: `["yonlendir", film, "--plan", ID, "--json"]`
  - `PUT /api/projects/{slug}/shots/{shot_id}/kod-tarif`:
    - gövde `KodTarifRequest {mod: Literal["sablon","serbest"], tarif: dict | None, set_id: str | None, stil: Literal["manga","hologram"] | None}`, `model_config = ConfigDict(extra="forbid")`
    - `tarif` JSON uzunluğu en fazla 16384
    - `["tarif", film, "--plan", sid, "--tarif-json", json, "--mod", mod, ...]`
  - `GET /api/projects/{slug}/kod/denetim/{shot_id}`: `03_previz/kod/serbest/<plan>.json` özetini okur (`durum, turlar[].durum, ihlaller`), yazmaz
- Tests:
  - `test_kod_tarif_bilinmeyen_anahtar_422`
  - `test_kod_tarif_argv_kanonik`: runner mock.
  - `test_katalog_cli_cikti_gecer`
  - `test_denetim_dosyasi_yoksa_404`
  - `test_plan_kimligi_deseni_400`
- Commit: `feat(gui): kod tarif, katalog, yonlendirici ve denetim uclari`

### Görev 5.2: Sahne üret / düzelt / şablona dön (dry-run + token)
- Files: modify `routes/kod_uret.py`; test `gui/backend/tests/test_kod_uret_token.py`.
- Uçlar:
  - `POST /api/projects/{slug}/kod/sahne-uret`:
    - gövde `SahneUretRequest {plan: str, stil: Literal["manga","hologram"] | None, duzeltme: str | None (<= 500, kontrol karakteri yok), dry_run: bool = False, confirm_token: str | None}`, extra forbid
    - `argv = ["sahne-uret", film, "--plan", plan, ...]`
    - `--kayitli-yanit` asla eklenmez
    - dry-run yanıtı `{dry_run, ok, confirm_token, estimate: "Yerel kod modeli · GPU kullanır · ~N dk", data, stdout, stderr}`
    - gerçek istekte `runner.start_job("kod", argv, label="Sahne üret: ...", is_gpu=True)`
    - RAM ön kontrolü `check_ram_preflight` (H3 ile aynı anda koşmaz)
  - `duzeltme` aynı uçla (metinle düzeltme isteği).
  - `POST /api/projects/{slug}/kod/sablona-don`: `{plan}`, token gerektirmez (taşıma, geri alınabilir); `run_capture`.
- Tests:
  - `test_sahne_uret_tokensiz_403_ya_da_422`: mevcut verify davranışıyla aynı kod.
  - `test_sahne_uret_token_argv_degisince_gecersiz`: stil değişti, verify başarısız.
  - `test_sahne_uret_is_gpu_true`
  - `test_kayitli_yanit_argvde_yok`
  - `test_duzeltme_uzunluk_siniri_422`
  - `test_token_yalniz_is_baslayinca_harcanir`
- Commit: `feat(gui): sahne uret ve duzeltme (on kontrol + onay belirteci), sablona don`

### Görev 5.3: Sandbox önizleme belgesi ve token'lı asset yolu
- Files: create `gui/backend/kod_onizleme.py`; modify `routes/kod_uret.py`; test `gui/backend/tests/test_kod_onizleme.py`.
- Interfaces:
  - `class OnizlemeTokenleri`: süreç içi; `ONIZLEME_TTL_SN = 600`
    - `def ver(self, kokler: dict[str, Path]) -> str`: `secrets.token_urlsafe(16)`
    - `def coz(self, token: str, yol: str) -> Path | None`: yalnız kayıtlı köklerin altı; `..`, mutlak yol, sembolik bağ dışarı çıkışı reddedilir
  - Kökler (beyaz liste):
    - `three/`: `node_modules/three/build` + `examples/jsm`
    - `ff/`: `kod_runtime`
    - `modul/`: yalnız o planın `serbest/<plan>.mjs`'i
    - `glb/<n>`: planın kayıtlı GLB'leri
  - `GET /api/projects/{slug}/shots/{shot_id}/kod-onizleme-belge?fps=24`:
    - JSON `{srcdoc: str, token: str, ttl_sn: 600, renderer}`
    - `srcdoc` = `_kod_runtime.serbest_html|tarif_html(..., asset_kok=ASSET, onizleme=True)` + `onizleme_csp(ASSET, satir_ici_hashler)`
    - `ASSET = "/api/studio/kod-varlik/<token>/"` (SPA kökeni; mutlak köken SPA'nın `Host`'undan değil, SPA'nın kendisinin eklediği yoldan; belge göreli değil mutlak ister, bu yüzden istemci `origin` + bu yol)
    - Dal B'de bu uç yerine SPA sayfası aynı içeriği HTML olarak sunar
  - `GET /api/kod-varlik/{token}/{yol:path}`:
    - `Content-Type` uzantıdan (`.js`/`.mjs` için `text/javascript`, `.glb` için `model/gltf-binary`, `.bin` için `application/octet-stream`)
    - `Access-Control-Allow-Origin: *`, `Cross-Origin-Resource-Policy: cross-origin`, `Cache-Control: no-store`
    - token yok, süresi geçmiş ya da yol dışarıda ise 404
  - Eski `shots/{id}/kod-onizleme` (HTMLResponse) değişmez; SPA onu kullanmaz.
- Tests:
  - `test_belge_csp_default_src_none_ve_hash_eslesir`
  - `test_belge_allow_same_origin_icermez`: srcdoc'ta sandbox yok; iframe özniteliği SPA'da.
  - `test_varlik_token_suresi_dolunca_404`: zaman enjekte.
  - `test_varlik_yol_kacisi_404`: `../../continuity.json`.
  - `test_varlik_baska_planin_modulu_404`
  - `test_varlik_cors_basliklari`
- Commit: `feat(gui): sandbox kod onizleme belgesi ve tokenli yerel asset yolu`

### Görev 5.4: `kod/render` şablon listesine `tarif`
- Files: modify `gui/backend/routes/shoot.py` (yalnız `KodRenderRequest.sablon` Literal'ine `"tarif"`); test `gui/backend/tests/test_kod_render_token.py`'ye `test_tarif_sablonu_kabul`.
- Commit: `feat(gui): kod render tarif sablonunu kabul eder`

---

## Faz 6: SPA arayüzü, worktree `w-spa` (`codex-gui-spa` deposu)

Kurallar: dosya en fazla 400 satır; Türkçe metin, CLI bayrağı ve uzun tire yok; `pnpm tsc --noEmit` ve `pnpm vitest run`; `node_modules/next/dist/docs/` okunmadan Next API'sine dokunulmaz (AGENTS.md).

### Görev 6.1: Dar proxy kuralları ve gövde doğrulayıcıları
- Files: create `lib/kod-policy.ts`; modify `lib/proxy-policy.ts` (RULES satırları), `app/api/studio/[...path]/route.ts` (gövde doğrulayıcı bağlama; `kod-varlik` yolunda yanıt başlık beyaz listesine `access-control-allow-origin`, `cross-origin-resource-policy`, `content-type`); test `test/kod-policy.test.ts`.
- Interfaces:
  - `validKodTarif(body): boolean`: anahtarlar {mod, tarif, set_id, stil}; JSON en fazla 16384 bayt; `set_id` deseni S4
  - `validSahneUret(body): boolean`: {plan, stil, duzeltme, dry_run, confirm_token}; `duzeltme` en fazla 500; `dry_run !== true` ise dolu token; `kayitli_yanit` anahtarı reddedilir
  - `validSablonaDon(body): boolean`: {plan}
  - RULES:
    - GET: `kod/katalog`, `projects/${slug}/kod/yonlendir`, `projects/${slug}/kod/denetim/${planId}`, `projects/${slug}/shots/${planId}/kod-onizleme-belge`, `kod-varlik/${token}/[A-Za-z0-9_./-]{1,200}` (`..` içermez)
    - PUT: `projects/${slug}/shots/${planId}/kod-tarif`
    - POST: `projects/${slug}/kod/(sahne-uret|sablona-don)`
  - `KOD_ENUMS.sablon`'a `'tarif'`
- Tests:
  - `sahne-uret bilinmeyen anahtar reddedilir`
  - `tokensiz gercek istek reddedilir`
  - `kod-varlik .. iceren yol reddedilir`
  - `kod-tarif 16KB ustu reddedilir`
  - `kod/render tarif sablonu kabul`
- Commit: `feat(spa): kod uret, tarif ve onizleme icin dar proxy kurallari`

### Görev 6.2: Sandbox önizleme bileşeni
- Files: create `components/kod-onizleme.tsx`, `lib/kod-kanal.ts` (S3 protokol türleri ve `baglan(iframe): KodKanal`); test `test/kod-onizleme.test.tsx`.
- Interfaces:
  - `<KodOnizleme slug shotId />`: `kod-onizleme-belge` çeker; `<iframe sandbox="allow-scripts" srcDoc={srcdoc} referrerPolicy="no-referrer" title="Kod sahnesi önizlemesi">`; yükte `MessageChannel` kurar
  - Denetimler: oynat/durdur, kare sürgüsü (`{tur:"kare", i}`)
  - Hata/konsol mesajlarını `Notice` olarak gösterir
  - Token süresi dolunca belgeyi yeniden çeker
  - Dal B: `src="/kod-onizleme/{slug}/{shot}"`, sandbox aynı
- Tests:
  - `iframe sandbox yalniz allow-scripts`: `allow-same-origin` yok.
  - `hazir mesaji kare sayisini gosterir`: sahte port.
  - `hata mesaji Notice olur`
  - `token suresi dolunca yeniden ister`
- Commit: `feat(spa): sandbox kod onizleme (MessageChannel ile kare kontrolu)`

### Görev 6.3: "Code ile Üret" alanı
- Files: create `components/kod-uret.tsx` (en fazla 400 satır; gerekirse `components/kod-uret-secimler.tsx`); modify `components/shot-triptych.tsx` (kod motorlu planda `KodUret` + `KodOnizleme` + mevcut `KodRender` montajı); test `test/kod-uret.test.tsx`.
- Davranış:
  - Mod seçimi (Şablon / Serbest).
  - Stil paketi, atmosfer, dönüşüm efekti, kamera hareketi + lens mm seçimleri `GET kod/katalog`'dan; yönlendirici önerisi `GET kod/yonlendir` ile rozet ("Önerilen: 3B şablon").
  - Değişiklik `PUT kod-tarif` ile kaydedilir.
  - "Sahne üret": `useApprovedJob` (dry-run, tahmin, `ConfirmDialog`, token'lı ikinci istek); iş `useStudioJob` ile izlenir.
  - "Düzeltme iste" metin kutusu en fazla 500 karakter, aynı akış.
  - "Şablona dön": düz onay penceresi.
  - Denetim özeti `GET kod/denetim` (tur sayısı, son ihlaller Türkçe).
  - Render mevcut `KodRender` ile.
- Kural: form alanı değişince açık onay penceresi kapanır ve eski token kullanılmaz (paket2 İnceleme Odağı 1 ile aynı).
- Tests:
  - `alan degisince eski tokenla istek atilmaz`
  - `serbest modda stil secimi zorunlu degil`
  - `sahne uret on kontrol penceresi tahmini gosterir`
  - `demo filmde dugmeler kapali`
  - `metinlerde uzun tire ve CLI bayragi yok`: render edilen metinde `—` ve `--` yok.
- Commit: `feat(spa): storyboard Code ile Uret alani (mod, stil, atmosfer, donusum, kamera)`

### Görev 6.4: 3B sahne ve mimari formlarının taşınması
- Files: create `components/sahne3d-ayarlari.tsx` (eski `Sahne3DNesneAyarlari.tsx` alanları: renk anahtarı listesi aynı 10 ASCII anahtar, emisyon 0 ile 5, hareket {sabit,yukselme,alcalma,yorunge}, mesafe 0 ile 50, varsayılan 1.5), `components/mimari-ayarlari.tsx` (kat 3 ile 120, varsayılan 32; plan {kare,dikdortgen,L}; hareket {crane,orbit,dolly,sabit}); her ikisi `PATCH shots/{id}/meta` ile (mevcut kural); modify `components/kod-render.tsx` (`TEMPLATES`'e `tarif`; şablon `sahne3d` ya da `mimari` iken ilgili form); test `test/sahne3d-ayarlari.test.tsx`, `test/mimari-ayarlari.test.tsx`.
- Tests:
  - `hex gecersizse kaydetmez`
  - `kat sinir disi kaydetmez`
  - `patch govdesi tum sozlugu gonderir`: sunucu sözlüğü bütünüyle değiştirir.
- Commit: `feat(spa): 3B sahne ve mimari parametre formlari SPA'ya tasindi`

### Görev 6.5 (yalnız Dal B): Ayrı önizleme yolu başlıkları
- Files: modify `lib/security-headers.ts` (iki dizi: `SECURITY_HEADERS` ve `KOD_ONIZLEME_HEADERS`; ikincisinde XFO yok, CSP `frame-ancestors 'self'`), `next.config.ts` (`source: '/kod-onizleme/:path*'` ayrı; genel kural bu yolu dışlar); create `app/kod-onizleme/[slug]/[shot]/route.ts`; test `test/security-headers.test.ts`.
- Test: `diger tum yollarda XFO DENY kalir`, `onizleme yolunda frame-ancestors self ve default-src none`.
- Commit: `feat(spa): kod onizleme icin ayri, frame-ancestors self yolu`

---

## Faz 7: İlk sürüm başarı ölçütü sahneleri ve belgeler, oturum `final`

Hepsi `@pytest.mark.kod_render` (`FF_KOD_TESTS=1`, node, capture.mjs, three yoksa atlanır); tmp film (`tests/fixtures/kod_basari/film_iskelet/` kopyası); gerçek LLM yerine `--kayitli-yanit`; VLM `vlm_yok` (ağ kapalı, monkeypatch). Her sahne için:
1. Hazırlık: tarif yaz ya da `sahne-uret --kayitli-yanit`.
2. `kod denetle --dinamik` geçer.
3. `sinema.py kod <tmp> --plan X --size 640x360 --fps 24` iki kez (iki ayrı take).
4. İki MP4'ün `ffmpeg -f framemd5` listeleri eşit.
5. `_kod_dogrula.video_dogrula` ok.

Ortak yardımcı: `tests/test_kod_basari.py::_iki_render_ayni(film, plan) -> None`.

### Görev 7.1: Yedi sahne
- Files: create `tests/test_kod_basari.py`; fixtures `tests/fixtures/kod_basari/{shotlist.json,continuity.json,yanitlar/<sahne>/1.yanit.json,tarifler/<sahne>.json}`.
- Sahne → katman → test:

| Sahne | Katman | Hazırlık | Test adı | Ek doğrulama |
|---|---|---|---|---|
| karahindiba dağılması | 3B serbest | `yanitlar/karahindiba` (`ornekler/karahindiba.mjs` tabanlı, `donusum.parcaciga_dagilma`) | `test_basari_karahindiba_dagilmasi` | statik `ok`; kare 0 ile son kare farklı (hareket var) |
| heykelde akan altın | 3B şablon | `tarifler/heykel_altin.json` (`ozne.heykel`, `donusum.akan_malzeme`, `malzeme:"altin"`) | `test_basari_heykel_akan_altin` | yerel GLB varyantı `test_basari_heykel_akan_altin_glb` (fixture'daki küçük MIT GLB ya da prosedürel olarak export edilmiş test GLB) |
| patlayan küpler | 3B şablon | `tarifler/patlayan_kupler.json` (`ozne.kup_izgara`, `donusum.patlama_toplanma`) | `test_basari_patlayan_kupler` | orta karede parça yayılımı (siyah olmayan piksel oranı > %5) |
| kar fırtınası | 3B şablon | `tarifler/kar_firtinasi.json` (`atmosfer.kar_firtinasi`) | `test_basari_kar_firtinasi` | LOOK=0 dinamik grain uyarısı yok |
| karlı vadi uçuşu | 3B serbest + set | `kod set` (`ozne.arazi`, `atmosfer.sis`), `yanitlar/kar_vadisi`, plan kamerası `fly_through` | `test_basari_karli_vadi_ucusu` | iki plan aynı set'ten; `zaman.baslangic_s` farklı iki plan ayrı ayrı belirlenimci |
| hologram nokta bulutu | 3B şablon + stil | `tarifler/hologram.json` (`ozne.kedi_siluet`, `donusum.nokta_bulutu`, `stil:"hologram"`) | `test_basari_hologram_nokta_bulutu` | stil paketi `gerekli_parcalar` denetimi geçer |
| manga stilinde basit sahne | 3B serbest + stil | `yanitlar/manga` (`stiller/manga/ornek1.mjs` tabanlı) | `test_basari_manga_basit_sahne` | statik `look0` ihlalsiz; kontur post'u var |

- Ek negatif testler:
  - `test_basari_ihlalli_modul_render_edilmez`: `Math.random` içeren kayıtlı yanıt, 3 turda tükenir, `kod` render `denetim_gerekli` verir.
  - `test_basari_iki_renderer_varsa_yedek_calisir`: `RENDERER_YEDEK` ile de iki render aynı.
- Ek köprü: `tests/test_kod_runtime_js.py::test_node_test_suite_gecer` (`node --test kod_runtime/test/`).
- Commit: `test(kod): ilk surum basari olcutu, yedi sahne iki render piksel ayni`

### Görev 7.2: Belgeler ve skill senkronu
- Files:
  - create `skills/sinema-studyo/references/kod-serbest.md` (mimari, alt komutlar, sözleşme S1 ile S7'ye bağlantı, LOOK=0 kuralı)
  - modify `skills/sinema-studyo/SKILL.md` (kod bölümüne `sahne-uret`, `tarif`, `denetle`, `yonlendir`, `sablona-don`, `bake`)
  - modify `skills/sinema-studyo/references/ogrenilenler.md` (Faz 0 dersleri: WebGPU sonucu, okuma yolu)
  - modify `scripts/sinema.py` docstring satırı: `kod  HTML/Three.js kod sahnesi; tarif, serbest, denetim (kod.py)`. Yalnız metin.
  - `bash scripts/skills-sync.sh`
- Test: mevcut `tests/smoke.py` geçer.
- Commit: `docs(kod): serbest motion referansi, SKILL.md ve ogrenilenler`

---

## Riskler ve önlemler
- **WebGPU headless'te kararsız:** Faz 0 dalları (W/F/G) ve tek `ctx.post` soyutlaması. Parça kütüphanesi renderer'dan bağımsız API sunar.
- **three'nin iç `Math.random` kullanımı:** host tohumlu akışla değiştirir; modül kaynağında yine statik yasak.
- **Opak kökenli iframe'de modül CORS'u:** asset yanıtında ACAO `*`; proxy başlık beyaz listesi yalnız `kod-varlik` yolunda genişler. Faz 0.3 doğrular, çalışmazsa Dal B.
- **48 GB bellek:** `sahne-uret` `is_gpu=True` ve RAM ön kontrolü; döngü sonunda kod modeli ve VLM bellekten boşaltılır; H3 ile aynı anda başlamaz.
- **Kayıtlı yanıtların bayatlaması:** few-shot ya da API.md değişince `test_basari_*` kırılır. Kayıtlı yanıtlar `API.md` sürüm satırını taşır; uyuşmazlıkta test açık mesajla düşer.

### Critical Files for Implementation
- /Users/hazarvolgaekiz/dev/shared/FilmFactory/skills/sinema-studyo/scripts/kod.py
- /Users/hazarvolgaekiz/dev/shared/FilmFactory/skills/sinema-studyo/kod_runtime/host/ff-host.js (yeni)
- /Users/hazarvolgaekiz/dev/shared/FilmFactory/skills/sinema-studyo/scripts/_kod_onarim.py (yeni)
- /Users/hazarvolgaekiz/dev/shared/FilmFactory/gui/backend/routes/kod_uret.py (yeni)
- /Users/hazarvolgaekiz/dev/shared/FilmFactory/codex-gui-spa/components/kod-uret.tsx (yeni)

## Kontrolcü notları (2026-12-04)
- Spec kapsamı denetlendi: 11 gereksinimin her biri bir göreve bağlı (1: 1A.1, 6.4; 2: Faz 2; 3: S4 + 7.1 vadi; 4: 4.2; 5: 1A.3, 1B.3; 6: 4.3, 4.4; 7: 5.3, 6.2; 8: 4.5; 9: Faz 0; 10: Faz 3; 11: 6.3). Yedi başarı sahnesi 7.1'de.
- Doğrulanan gerçekler: kökte `node_modules/three` 0.187.0 ve `acorn` var; `_kod_mimari.THREE_KOK` var; SPA'da `useApprovedJob` var.
- Karar: Faz 0 bu oturumda yürür. Faz 0 kararı commit edildikten sonra `w-py` (1A sonra 4) ve `w-js` (1B, 2, 3) ayrı worktree oturumlarında paralel koşar; Faz 5 ve 6 sözleşme donunca dağıtılır; Faz 7 ve birleştirmeler bu oturumda.
- Karar: worktree oturumları main'e birleştirmez ve push etmez; kendi dallarında commit edip rapor verir. Birleştirme, bütün dal incelemesinden sonra bu oturumda `--no-ff` ile yapılır.
