# Atıf (kod_runtime)

Bu klasördeki çalışma zamanı kendi kodumuzdur (MIT). Aşağıdaki açık kaynak projeler bağımlılık olarak kullanılır;
kaynak kodları bu klasöre kopyalanmaz, kökteki `node_modules/` içinden yüklenir. Lisans metinleri `LICENSES/`
altındadır. Yalnız MIT ya da Apache-2.0 lisanslı kaynak eklenebilir (`test/lisans.test.mjs` denetler).

| Ad | URL | Lisans | Sürüm | Nerede kullanılır | Lisans dosyası |
|---|---|---|---|---|---|
| three.js | https://github.com/mrdoob/three.js | MIT | 0.187.0 (npm) | `host/ff-host.js`, `post/`, `isik/`, `atmosfer/`, `donusum/`, `ozne/`, `stiller/` (WebGPURenderer, TSL, BloomNode, DepthOfFieldNode, MeshSurfaceSampler) | LICENSES/three.js-MIT.txt |
| acorn | https://github.com/acornjs/acorn | MIT | 8.19.0 (npm) | `denetim/statik.mjs` (modül ayrıştırma) | LICENSES/acorn-MIT.txt |
| acorn-walk | https://github.com/acornjs/acorn | MIT | 8.3.5 (npm) | `denetim/statik.mjs` (AST gezinme) | LICENSES/acorn-walk-MIT.txt |

Kendi uygulamalarımız (kod alınmadı): `cekirdek/prng.js` (mulberry32 ve FNV-1a 32 algoritmaları, kamu malı
tanımlar), `cekirdek/gurultu.js` (simplex gürültüsü, yayımlanmış algoritmanın sıfırdan yazımı), Gerstner dalgaları
(ders kitabı formülü). Stil paketlerinin klasör düzeni papercraft'tan (MIT) esinlenir; kod alınmadı.
