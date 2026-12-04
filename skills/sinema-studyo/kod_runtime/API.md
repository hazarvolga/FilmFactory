# FilmFactory sahne modülü API
API_SURUM: 1

Bir sahne modülü tek bir ES modül dosyasıdır. Her kare yalnız `t` saniyesinin ve `init` sırasında kurulan durumun
saf fonksiyonudur. Aynı kare iki kez render edilince piksel piksel aynı çıkmalıdır.

## Sözleşme

```js
export const duration = 4.0;                 // sayı literali, 0.5 ile 60 arası
export async function init(ctx) { /* dünyayı bir kez kur */ }
export function renderAt(t) { /* sahneyi t anına getir; önceki karelere bağlı kalma */ }
```

- `renderAt(t)` karelerin sırasız ve tekrar tekrar çağrılabileceğini varsayar: durum biriktirme (`x += hız`),
  yalnız `t`'den hesapla (`x = x0 + hız * t`).
- `t` = `zaman.baslangic_s + kare / fps`. Plan bir set'in ortasından başlıyorsa `t` sıfırdan büyük başlar.
- Renderer, ton eşleme (Neutral), renk uzayı ve kare okuma host'tadır. Sahne bunlara dokunmaz.

## İzinli içe aktarımlar

Yalnız bunlar: `three`, `three/webgpu`, `three/tsl`, `three/addons/math/MeshSurfaceSampler.js`,
`three/addons/math/ImprovedNoise.js`, `three/addons/geometries/RoundedBoxGeometry.js`,
`three/addons/utils/BufferGeometryUtils.js`, `three/addons/loaders/GLTFLoader.js`, `ff/...` (çalışma zamanı).
Çoğu sahne hiç içe aktarım gerektirmez: `ctx.THREE` ve `ctx.TSL` hazırdır.

## Yasaklar (statik denetim)

- `Math.random`, `Date.now`, `performance.now`: rastgelelik `ctx.rand()` ya da `ctx.prng(ad)` ile.
- `fetch`, `XMLHttpRequest`, `WebSocket`, dış URL ya da dinamik `import()`.
- `setTimeout`, `setInterval`, `requestAnimationFrame`, `setAnimationLoop`, `THREE.Clock`, TSL `time`.
- `eval`, `Function`; `document.cookie`, `localStorage`, `window.parent`, `postMessage`.
- LOOK=0: renk tonu, grade, LUT, film greni, sepya, doygunluk, `hue`, `posterize` yok;
  `renderer.toneMapping`, `renderer.outputColorSpace` atanmaz. Bloom ve DOF yalnız `ctx.post` ile.
- Modül en fazla 64 KB.

## ctx

| Alan | Açıklama |
|---|---|
| `THREE`, `TSL` | `three/webgpu` ve `three/tsl` ad alanları (node malzemeleri: `MeshStandardNodeMaterial` vb.) |
| `renderer`, `scene`, `camera` | host'un kurduğu nesneler; `camera` `PerspectiveCamera` |
| `width`, `height`, `fps`, `frames`, `sure` | çıktı boyutu ve süre (sn) |
| `seed`, `rand()` | tohum ve [0,1) tohumlu sayı |
| `prng(ad)` | bağımsız adlı akış: `const r = ctx.prng('kar')` |
| `gurultu` | `simplex3(x,y,z)`, `simplex4(x,y,z,w)`, `fbm3(x,y,z,oktav)`; tohumlu, [-1,1] |
| `post` | `bloom({esik, guc, yaricap})` (`bloom(null)` kapatır), `dof({odak_m, f_stop, lens_mm})` (dönen `.odak(m)`), `kontur({kalinlik_px, esik})` (siyah mürekkep çizgisi) |
| `parca` | hazır parça kütüphanesi (aşağıda) |
| `kamera`, `kameraHost` | `kameraHost` true ise plan kamerası host'tadır, modül kamerayı hareket ettirmez |
| `overlay` | true ise kare videonun üstüne bindirilecek saydam katmandır: `scene.background` ve gök/düz zemin host'ta gizlenir, toplamalı malzemeler alfaya yazmaz. Modül kendi gök ya da zeminini kuruyorsa bu bayrakla atlar |
| `varlik.glb(id)` | kayıtlı continuity GLB'sini `THREE.Group` olarak verir (Promise) |
| `bake` | önceden hesaplanmış `ArrayBuffer` ya da `null`. Modül `export function bake(ctx)` (tipli dizi döner) verirse `sinema.py kod bake` onu `?bake=1` kipinde bir kez çalıştırır |
| `look` | Look DNA'nın yalnız ışık alanları |
| `set` | sekans set'i ya da `null` |

## Parça kütüphanesi (`ctx.parca`)

Her `kur` çağrısı `{ guncelle(t), nesne? }` döner; `renderAt(t)` içinde `guncelle(t)` çağrılır. `guncelle` saf: aynı
`t` aynı durum.

| Çağrı | Kimlikler |
|---|---|
| `parca.isik.kur(isik)` | `{anahtar_derece:[yatay,dikey], anahtar_guc, dolgu_orani, arka_isik, hedef:[x,y,z], isik_rengi, ortam_guc, golge_alani}` |
| `parca.atmosfer.kur(ad, ayar)` | `sis`, `kar_firtinasi`, `orman_isigi`, `sualti`, `gece_okyanus`, `bulut_ustu`, `col_tozu`, `gece_sehir`, `uzay`; dönen `isik_onerisi` `{isik_rengi, carpan, ortam_guc?, anahtar_derece?}` ışığa verilir |
| `await parca.ozne.kur({tur, ad, glb_id, olcek, konum})` | `tur`: `prosedurel` (`ad`: `heykel`, `kup_izgara`, `karahindiba`, `arazi`, `kedi_siluet`), `glb` (`glb_id`), `yok`. Dönen `{nesne, ekler, hedef:[x,y,z]}` sahneye eklenmiştir |
| `parca.donusum.kur(ad, hedef, ayar)` | `akan_malzeme`, `parcaciga_dagilma`, `patlama_toplanma`, `nokta_bulutu`; `hedef` özne `nesne`si |
| `parca.kamera.yol(kamera, hedef)` | dönen `{ uygula(camera, t, sure), poz(t, sure) }`; `kameraHost` true ise kullanma |
| `parca.stil.uygula(id, {ozne, donusum})` | `manga`, `hologram`; bütün nesneler eklendikten sonra çağrılır. Paket kuralları `stiller/<id>/istem.md` |

Atmosfer ayarı: `{yogunluk: 0..1, ruzgar: [x,y,z]}`. Özne ayarı: `{olcek, konum:[x,y,z]}`.
Dönüşüm ayarı: `{baslangic_s, bitis_s, malzeme: "altin"|"gumus"|"bakir", yon: "asagi"|"yukari"|"sol"|"sag"
(patlama: "disari"|"iceri"), parca_sayisi}`. `kup_izgara` ve `karahindiba` kendi parçalarını verir (küpler, tohumlar). Kamera: `{hareket, lens_mm, baslangic_mesafe, bitis_mesafe, yukselme_derece, hedef:[x,y,z],
dof:{acik, f_stop, odak_m}, rack_focus:{odak_baslangic_m, odak_bitis_m}|null, salinim: 0..1}`. Odak kaydırma planın %15 ile %85'i arasında olur.
Hareketler: `sabit`, `orbit`, `dolly_in`, `dolly_out`, `push_in`, `crane`, `fly_through`, `takip`, `rack_focus`,
`el_kamerasi`. Lens: `fov = 2*atan(24/(2*lens_mm))`.

## Yardımcılar (`ff/...`)

- `ff/cekirdek/zaman.js`: `egri.{lineer, giris, cikis, girisCikis, yay}(p)`, `aralik(t, a, b)` (0..1 sınırlı),
  `lerp(a, b, p)`, `yumusakEsik(a, b, x)`.
- `ff/cekirdek/prng.js`: `mulberry32(seed)`, `akis(seed, ad)`.

## Örnek

```js
import { aralik, egri } from 'ff/cekirdek/zaman.js';
export const duration = 4.0;
let kar, kup;
export async function init(ctx) {
  const { THREE, scene, parca } = ctx;
  parca.isik.kur({ anahtar_derece: [35, 40], anahtar_guc: 1.0, dolgu_orani: 0.3, arka_isik: true });
  kar = parca.atmosfer.kur('kar_firtinasi', { yogunluk: 0.6, ruzgar: [1, 0, 0.2] });
  kup = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshStandardNodeMaterial({ color: 0xdddddd }));
  scene.add(kup);
  ctx.post.bloom({ esik: 0.9, guc: 0.4, yaricap: 0.3 });
}
export function renderAt(t) {
  kar.guncelle(t);
  kup.rotation.y = egri.girisCikis(aralik(t, 0, 4)) * Math.PI;
}
```
