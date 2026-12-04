# Serbest motion Faz 0 kararı (2026-12-04)

Plan: `docs/superpowers/plans/2026-12-04-serbest-motion.md` Faz 0. Spike dosyaları yalnız tmp klasörde kaldı. Ortam: Apple M5 Max, macOS, cinecode `capture.mjs` varsayılan bayrakları (`--use-angle=metal`), three 0.187.0, sahne 640x360, 48 kare, 24 fps. Sahnede dönen metalik küp, `MeshPhysicalMaterial` cam küre (transmission), 2000 parçacıklı `InstancedMesh` ve TSL bloom vardı.

## Kesin değerler

| Alan | Değer |
|---|---|
| `RENDERER_VARSAYILAN` | `"webgpu-forcewebgl"` |
| `RENDERER_YEDEK` | `"webgl"` (klasik `WebGLRenderer`, mevcut sahne3d şablonu bu yolla belirlenimci render ediyor) |
| `CHROME_EK_BAYRAK` | boş |
| `OKUMA_YOLU` | `"rt-async"` |
| `ONIZLEME_DALI` | `"A-srcdoc"` |
| `PATHTRACER_SECENEGI` | false |

Plan dallanma kuralına göre **Dal F** geçerlidir: parçalar TSL ile yazılır, host `new WebGPURenderer({forceWebGL: true})` kullanır, post işlemler `PostProcessing` ve TSL düğümleriyledir. Dal G dosyaları (`-glsl.js`) yazılmaz; yedek yalnız host düzeyinde düşünülür.

## Ölçümler

| Yol | Açılıyor mu | `--verify` (5 çalıştırma) | 5 süreçte kare 0/24/47 | 3 tam video `framemd5` |
|---|---|---|---|---|
| WebGPU, kanvas kopyası | evet, `apple/metal-3` | kararsız | kare 47 bazen kare 24'ün aynısı | farklı |
| WebGPU, RenderTarget + `readRenderTargetPixelsAsync` | evet | 2/3 | kare 47 bazen önceki karenin aynısı | farklı |
| WebGPU, iki okuma eşit olana dek yeniden render | evet | 5/5 | eşit | 3 farklı sonuç |
| forceWebGL, kanvas kopyası | evet | kararsız | kare 47 farklı | farklı |
| **forceWebGL, RenderTarget + `readRenderTargetPixelsAsync`** | evet | **5/5** | **bayt bayt eşit** | **3/3 eşit** |

Hız: 48 karelik video yaklaşık 1,5 saniye (forceWebGL), yani ölçüm sahnesinde saniyede 30 karenin üstü.

## Bulgular

1. WebGPU başsız Chrome'da ek bayraksız açılıyor, ama ardışık karelerde okunan görüntü zaman zaman bir önceki karenin aynısı oluyor. Fark hassasiyet değil, bayat kare. GPU kuyruğu beklense bile tam video belirlenimci çıkmadı. Bu yüzden WebGPU arka ucu bu sürümde kullanılmaz.
2. Kanvastan `drawImage` ile kopya iki arka uçta da bayat kare verebiliyor. Tek güvenilir okuma yolu: son görüntüyü `renderOutput(...)` ile bir `RenderTarget`'a çizip `await renderer.readRenderTargetPixelsAsync(...)` ile okumak. Host bunu zorunlu kılar.
3. Transmission ve bloom forceWebGL yolunda belirlenimcilik bozmadı.
4. Önizleme A yolu (srcdoc + `sandbox="allow-scripts"` + hash'li CSP meta) gerçek başsız Chrome'da çalıştı: köken `null`, `document.cookie`, `localStorage` ve `parent.document` SecurityError veriyor, dış adrese istek engelli, `three` modülleri `Access-Control-Allow-Origin: *` taşıyan yerel varlık yolundan yükleniyor, MessageChannel el sıkışması (`hazir`, `kare`, `kare-tamam`) çalışıyor. Ebeveyn sayfanın `X-Frame-Options: DENY` başlığı kalıyor; B yoluna gerek yok.
5. Uygulama içi tarayıcı paneli alt çerçevelerin ağ isteklerini göndermiyor (srcdoc ve `src` iframe'i ikisi de). Önizleme bileşeninin canlı denetimi panelde yapılamaz; doğrulama başsız Chrome probu ve birim testleriyle yapılır, kullanıcı kendi tarayıcısında görür.

## Sonraki fazlara etkisi

- 1A.2: `RENDERER_VARSAYILAN = "webgpu-forcewebgl"`, `CHROME_EK_BAYRAK = ""`.
- 1B.2: `ff-host.js` `captureFrame` yalnız RT + async okuma yoluyla görüntü döndürür; kanvas kopyası yasak.
- 1A.3 dinamik denetim: iki ayrı süreç karşılaştırması ve `--verify` birlikte zorunlu kalır (tek süreç doğrulaması bayat kareyi kaçırabilir).
- 6.5 (Dal B) yapılmaz.
