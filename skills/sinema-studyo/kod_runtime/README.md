# kod_runtime: "Code ile Üret" çalışma zamanı

Statik JS dosyaları. Hem capture'da (`file://` importmap) hem önizlemede (token'lı asset yolu) aynen sunulur.
Sözleşmeler: `docs/superpowers/plans/2026-12-04-serbest-motion.md` S1 ile S7 (donuk).
Faz 0 kararı (Dal F): host `new WebGPURenderer({forceWebGL: true})`, parçalar TSL, kare yalnız
RenderTarget + `readRenderTargetPixelsAsync` yoluyla okunur.

## Dosya düzeni

| Yol | İçerik |
|---|---|
| `host/sahne.html` | S2 yer tutuculu host belgesi (`__FF_CSP__`, `__FF_IMPORTMAP__`, `__FF_CFG__`) |
| `host/ff-host.js` | READY, `captureFrame`, tuzaklar, S3 MessageChannel, post zinciri, RT okuma |
| `host/cfg.js` | saf yardımcılar: cfg doğrulama, kare saati, tuzak kurulumu |
| `cekirdek/` | `prng.js` (mulberry32, fnv1a32, akis), `gurultu.js` (tohumlu simplex, fbm), `zaman.js` (eğriler), `ctx.js` |
| `denetim/` | `statik.mjs` (acorn, S7 G/Ç), `kurallar.json` |
| `katalog.json` | parça kimlikleri ve parametre sınırları (S4) |
| `post/`, `isik/` | bloom, DOF, kontur; anahtar/dolgu/arka ışık ve ortam |
| `atmosfer/`, `donusum/`, `kamera/`, `ozne/` | Faz 2 parça kütüphanesi |
| `tarif/calistir.js` | S4 tarifini parçalara bağlar |
| `stiller/<id>/` | stil paketleri (manga, hologram) |
| `ornekler/` | serbest katman few-shot örnekleri |
| `araclar/html_kur.mjs` | test ve ölçüm için host HTML kurucu (Python `_kod_runtime.host_html` ile aynı kural) |
| `API.md` | kod modelinin isteminde aynen kullanılan API belgesi |

## Importmap beklentisi

`three`, `three/webgpu` ikisi de `node_modules/three/build/three.webgpu.js`'e, `three/tsl` `three.tsl.js`'e,
`three/addons/` `examples/jsm/`'e, `ff/` bu klasöre çözülür. Kütüphane dosyaları birbirini göreli yolla, three'yi
yalnız `three/webgpu` ve `three/tsl` ile içe aktarır; böylece Node testlerinde de aynı dosyalar yüklenir.

## Testler

```
node --test skills/sinema-studyo/kod_runtime/test/
FF_KOD_TESTS=1 node --test skills/sinema-studyo/kod_runtime/test/   # gerçek render dumanları (tmp, capture.mjs)
```
