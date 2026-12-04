// Bindirme (cfg.overlay): arka plani dolduran atmosfer parcalari gizlenir; parcacik, ozne ve efekt kalir.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import * as atmosfer from '../atmosfer/index.js';
import { arkaPlaniGizle, ARKA_PLAN_ISARETI, toplamaliAlfasiz } from '../host/bindirme.js';
import { sahteCtx } from './_ctx.mjs';
import { dumanAtla } from './_duman.mjs';
import { renderEt, kareRgba } from '../araclar/render.mjs';
import { cfgYap } from '../araclar/html_kur.mjs';

const ADLAR = ['sis', 'kar_firtinasi', 'orman_isigi', 'sualti', 'gece_okyanus', 'bulut_ustu', 'col_tozu', 'gece_sehir', 'uzay'];

function gorunenler(scene) {
  const ad = [];
  scene.traverseVisible((o) => { if (o !== scene) ad.push(o); });
  return ad;
}

test('arkaPlaniGizle: scene.background bosalir, isaretli nesne gizlenir, digerleri kalir', async () => {
  const ctx = await sahteCtx({ overlay: true });
  const { THREE, scene } = ctx;
  scene.background = new THREE.Color(1, 0, 0);
  const gok = new THREE.Mesh(new THREE.BoxGeometry(), new THREE.MeshBasicMaterial());
  gok.userData[ARKA_PLAN_ISARETI] = true;
  const ozne = new THREE.Mesh(new THREE.BoxGeometry(), new THREE.MeshBasicMaterial());
  scene.add(gok, ozne);
  assert.equal(arkaPlaniGizle(scene), 1);
  assert.equal(scene.background, null);
  assert.equal(gok.visible, false);
  assert.equal(ozne.visible, true);
});

test('toplamali malzeme bindirmede alfaya yazmaz (renk eklenir, alfa korunur)', async () => {
  const ctx = await sahteCtx({ overlay: true });
  const { THREE, scene } = ctx;
  const mat = new THREE.MeshBasicMaterial({ transparent: true, blending: THREE.AdditiveBlending });
  const duz = new THREE.MeshBasicMaterial({ transparent: true });
  scene.add(new THREE.Mesh(new THREE.BoxGeometry(), mat), new THREE.Mesh(new THREE.BoxGeometry(), duz));
  assert.equal(toplamaliAlfasiz(scene, THREE), 1);
  assert.equal(mat.blending, THREE.CustomBlending);
  assert.deepEqual([mat.blendSrc, mat.blendDst, mat.blendSrcAlpha, mat.blendDstAlpha],
    [THREE.SrcAlphaFactor, THREE.OneFactor, THREE.ZeroFactor, THREE.OneFactor]);
  assert.equal(duz.blending, THREE.NormalBlending);
  assert.equal(toplamaliAlfasiz(scene, THREE), 0, 'ikinci cagri bir sey degistirmez');
});

test('ctx.overlay cfg.overlay ile gelir', async () => {
  assert.equal((await sahteCtx({ overlay: true })).overlay, true);
  assert.equal((await sahteCtx()).overlay, false);
});

for (const ad of ADLAR) {
  test(`${ad}: bindirmede gok ve duz zemin gizlenir, parcacik ya da nesne kalir`, async () => {
    const ctx = await sahteCtx({ overlay: true });
    atmosfer.kur(ctx, ad, {});
    arkaPlaniGizle(ctx.scene);
    const kalan = gorunenler(ctx.scene).filter((o) => o.isMesh || o.isPoints);
    assert.equal(ctx.scene.background, null);
    assert.ok(!kalan.some((o) => o.name === 'ff-gok' || o.name === 'ff-zemin'), ad);
    // bulut_ustu yalniz gok ve bulut altligindan olusur: bindirmede bos kalir (parcayi ozne ve efekt verir).
    if (ad !== 'bulut_ustu') assert.ok(kalan.length > 0, `${ad}: hic parca kalmadi`);
  });
}

test('bulut_ustu: bulut altligi arka plandir', async () => {
  const ctx = await sahteCtx({ overlay: true });
  atmosfer.kur(ctx, 'bulut_ustu', {});
  const bulutlar = [];
  ctx.scene.traverse((o) => { if (/bulut/.test(o.name) && o.isMesh) bulutlar.push(o); });
  assert.ok(bulutlar.length >= 3);
  assert.ok(bulutlar.every((o) => o.userData[ARKA_PLAN_ISARETI] === true));
});

test('bindirme render: kose saydam, parcacik bolgesinde alfa var', { skip: dumanAtla() }, () => {
  const tarif = { surum: 1, katman: '3b', sure_s: 1, seed: 42, set_id: null,
    atmosfer: { ad: 'kar_firtinasi', yogunluk: 0.7, ruzgar: null },
    ozne: { tur: 'prosedurel', ad: 'kedi_siluet', glb_id: null, olcek: 1, konum: [0, 0, 0] },
    donusum: { ad: 'yok', baslangic_s: 0, bitis_s: 1, malzeme: 'altin', yon: null, parca_sayisi: 20000 },
    kamera: { hareket: 'sabit', lens_mm: 50, baslangic_mesafe: 6, bitis_mesafe: 6, yukselme_derece: 4,
      dof: { acik: false, f_stop: 2.8, odak_m: 4.5 }, rack_focus: null, salinim: 0 },
    isik: { anahtar_derece: [35, 40], anahtar_guc: 1, dolgu_orani: 0.3, arka_isik: true },
    stil: null, zaman: { baslangic_s: 0 } };
  const r = renderEt(cfgYap({ mod: 'tarif', tarif, frames: 24, width: 320, height: 180, overlay: true }), { kareler: '0' });
  assert.equal(r.kareler.length, 1, r.kareCikti?.cikti.slice(-600));
  const { w, h, px } = kareRgba(r.kareler[0], 320, 180);
  const alfa = (x, y) => px[(y * w + x) * 4 + 3];
  // Fon cizilmez: kenar cercevesi buyuk olcude tam saydam. Tek tek koseler yogun kar katmaninda bir tanenin
  // altinda kalabilir (kalite turu: uc katmanli, izli kar), bu yuzden tek piksel yerine cerceve orani denetlenir.
  let kenar = 0, bos = 0;
  for (let x = 0; x < w; x++) for (const y of [0, h - 1]) { kenar++; if (alfa(x, y) === 0) bos++; }
  for (let y = 1; y < h - 1; y++) for (const x of [0, w - 1]) { kenar++; if (alfa(x, y) === 0) bos++; }
  assert.ok(bos / kenar > 0.6, `kenar cercevesinde saydam oran ${(bos / kenar).toFixed(2)}`);
  // Dort kose 5x5 blogunun ortancasi tam saydam (Python test_kod_bindirme ile ayni olcu; tek tane bir koseyi
  // ortecek kadar iri degil, sizan pus ya da bloom ise blogu doldurur).
  const ortanca = (x0, y0) => {
    const v = [];
    for (let y = y0; y < y0 + 5; y++) for (let x = x0; x < x0 + 5; x++) v.push(alfa(x, y));
    return v.sort((a, b) => a - b)[12];
  };
  for (const [x0, y0] of [[0, 0], [w - 5, 0], [0, h - 5], [w - 5, h - 5]]) assert.equal(ortanca(x0, y0), 0, `kose ${x0},${y0}`);
  let dolu = 0, kirli = 0, yariSay = 0, yariParlak = 0;
  for (let i = 3; i < px.length; i += 4) {
    if (px[i] > 0) dolu++;
    if (px[i] === 1) kirli++; // esik (2/255) ortalamadan sonra: 1/255 alfa kalmaz
    if (px[i] >= 2 && px[i] <= 60) { yariSay++; yariParlak += Math.min(px[i - 3], px[i - 2], px[i - 1]); }
  }
  assert.ok(dolu > 0 && dolu < w * h, `alfa>0 piksel: ${dolu}`);
  assert.equal(kirli, 0, `alfa 1/255 piksel: ${kirli}`);
  // Yari saydam kar kenari duz renkte acik kalir (ton esleme duz renge): ortalama en koyu kanal sRGB >= 150.
  assert.ok(yariSay > 0 && yariParlak / yariSay >= 150, `yari saydam kenar parlakligi ${(yariParlak / Math.max(1, yariSay)).toFixed(0)}`);
});
