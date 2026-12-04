// Gorev 2.1: post (bloom, DOF) ve isik temeli. Kutuphane de LOOK=0 kuralina tabidir.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { denetle } from '../denetim/statik.mjs';
import * as post from '../post/post.js';
import * as isik from '../isik/isik.js';

const KOK = join(dirname(fileURLToPath(import.meta.url)), '..');
const look0 = (yol) => denetle(readFileSync(join(KOK, yol), 'utf8'), 'set', { kutuphane: true })
  .ihlaller.filter((i) => i.kural === 'look0');

test('post.js ve isik.js look0 ihlalsiz', () => {
  assert.deepEqual(look0('post/post.js'), []);
  assert.deepEqual(look0('isik/isik.js'), []);
});

test('kutuphane kipi yine de renk dugumunu yakalar', () => {
  const s = denetle('import { saturation } from "three/tsl";\nexport const x = saturation;\n', 'set', { kutuphane: true });
  assert.ok(s.ihlaller.some((i) => i.kural === 'look0'));
});

test('post disa aktarim adlari', () => {
  assert.equal(typeof post.zincirKur, 'function');
  assert.equal(typeof post.dofAraligi, 'function');
  assert.deepEqual(Object.keys(post.BLOOM_VARSAYILAN).sort(), ['esik', 'guc', 'yaricap']);
  assert.equal(typeof isik.isikKur, 'function');
  assert.equal(typeof isik.anahtarYonu, 'function');
});

test('DOF araligi fiziksel: diyafram kapaninca ve uzaklasinca genisler', () => {
  const a = post.dofAraligi({ odak_m: 4.5, f_stop: 2.8, lens_mm: 50 });
  assert.ok(a > 0.8 && a < 3, `${a}`);
  assert.ok(post.dofAraligi({ odak_m: 4.5, f_stop: 8, lens_mm: 50 }) > a);
  assert.ok(post.dofAraligi({ odak_m: 9, f_stop: 2.8, lens_mm: 50 }) > a);
  assert.ok(post.dofAraligi({ odak_m: 4.5, f_stop: 2.8, lens_mm: 100 }) < a);
});

test('anahtar isik yonu birim vektor ve yukseklikle artar', () => {
  const v = isik.anahtarYonu([35, 40]);
  assert.ok(Math.abs(Math.hypot(...v) - 1) < 1e-9);
  assert.ok(isik.anahtarYonu([35, 60])[1] > v[1]);
  assert.ok(Math.abs(isik.anahtarYonu([0, 0])[1]) < 1e-9);
});

test('isik tarifi varsayilanlari girdiyi degistirmeden doldurur', () => {
  const ham = { anahtar_guc: 2 };
  const t = isik.isikTarifi(ham);
  assert.deepEqual(ham, { anahtar_guc: 2 });
  assert.equal(t.anahtar_guc, 2);
  assert.deepEqual(t.anahtar_derece, [35, 40]);
  assert.equal(t.dolgu_orani, 0.3);
});

test('bulaniklik yaricapi cozunurlukle ve diyaframla olceklenir', () => {
  const a = post.bulaniklikYaricapPx({ odak_m: 3.2, f_stop: 1.8, lens_mm: 50 }, 360);
  assert.ok(a > 3 && a < 3.6, `${a}`);
  assert.ok(Math.abs(post.bulaniklikYaricapPx({ odak_m: 3.2, f_stop: 1.8, lens_mm: 50 }, 1080) - 3 * a) < 1e-9);
  assert.ok(post.bulaniklikYaricapPx({ odak_m: 3.2, f_stop: 8, lens_mm: 50 }, 360) < a);
});

test('ortam ortusu (GTAO) ayari: varsayilan acik, sinirli; ao(null) ve guc 0 kapatir', () => {
  assert.deepEqual(post.aoCoz(undefined), post.AO_VARSAYILAN);
  const a = post.aoCoz({ guc: 9, yaricap: -1 });
  assert.equal(a.guc, 1);
  assert.ok(a.yaricap > 0);
  assert.equal(post.aoCoz(null), null);
  assert.equal(post.aoCoz({ guc: 0 }), null);
});

test('zincir api ao fonksiyonu tasir', async () => {
  const TSL = await import('three/tsl');
  const z = post.zincirKur({ TSL, renderer: null, scene: null, camera: null });
  assert.equal(typeof z.api.ao, 'function');
  z.api.ao(null);
});

test('M1: ao() argumansiz varsayilani acar (bloom() gibi); yalniz ao(null) kapatir', async () => {
  const TSL = await import('three/tsl');
  const z = post.zincirKur({ TSL, renderer: null, scene: null, camera: null });
  z.api.ao(null);
  assert.equal(z.aoAyari(), null);
  z.api.ao();
  assert.deepEqual(z.aoAyari(), post.AO_VARSAYILAN);
  z.api.ao({ guc: 0.5 });
  assert.equal(z.aoAyari().guc, 0.5);
});
