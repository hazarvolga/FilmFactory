// Gorev 1B.2: PRNG, tohumlu gurultu ve zaman egrileri saf ve belirlenimci.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mulberry32, fnv1a32, akis } from '../cekirdek/prng.js';
import { gurultuKur } from '../cekirdek/gurultu.js';
import { egri, aralik } from '../cekirdek/zaman.js';

test('mulberry32 ayni tohum ayni dizi', () => {
  const r = mulberry32(42);
  const ilk5 = [r(), r(), r(), r(), r()];
  assert.deepEqual(ilk5, [0.6011037519201636, 0.44829055899754167, 0.8524657934904099,
    0.6697340414393693, 0.17481389874592423]);
  const r2 = mulberry32(42);
  assert.equal(r2(), ilk5[0]);
});

test('fnv1a32 bilinen vektor', () => {
  assert.equal(fnv1a32(''), 0x811c9dc5);
  assert.equal(fnv1a32('a'), 0xe40c292c);
  assert.equal(fnv1a32('foobar'), 0xbf9cf968);
});

test('akis farkli adlar bagimsiz', () => {
  const a = akis(42, 'kar'), b = akis(42, 'sis'), a2 = akis(42, 'kar');
  const da = [a(), a(), a()], db = [b(), b(), b()];
  assert.notDeepEqual(da, db);
  assert.deepEqual([a2(), a2(), a2()], da);
  for (const v of [...da, ...db]) assert.ok(v >= 0 && v < 1);
});

test('gurultu tohumla belirlenimci', () => {
  const g1 = gurultuKur(7), g2 = gurultuKur(7), g3 = gurultuKur(8);
  const n = [0.3, 1.7, -2.2];
  assert.equal(g1.simplex3(...n), g2.simplex3(...n));
  assert.notEqual(g1.simplex3(...n), g3.simplex3(...n));
  assert.equal(g1.simplex4(0.1, 0.2, 0.3, 0.4), g2.simplex4(0.1, 0.2, 0.3, 0.4));
  assert.equal(g1.fbm3(1, 2, 3, 4), g2.fbm3(1, 2, 3, 4));
});

test('gurultu araligi ve surekliligi', () => {
  const g = gurultuKur(3);
  let enk = Infinity, enb = -Infinity;
  for (let i = 0; i < 4000; i++) {
    const v = g.simplex3(i * 0.137, i * 0.071, i * 0.029);
    enk = Math.min(enk, v); enb = Math.max(enb, v);
    const w = g.simplex4(i * 0.11, i * 0.05, i * 0.03, i * 0.02);
    assert.ok(w >= -1.0001 && w <= 1.0001);
  }
  assert.ok(enk >= -1.0001 && enb <= 1.0001, `${enk} ${enb}`);
  assert.ok(enb - enk > 1, 'gurultu duz degil');
  assert.ok(Math.abs(g.simplex3(1, 1, 1) - g.simplex3(1.0001, 1, 1)) < 0.01, 'surekli');
});

test('aralik sinirli', () => {
  assert.equal(aralik(-1, 0, 2), 0);
  assert.equal(aralik(1, 0, 2), 0.5);
  assert.equal(aralik(5, 0, 2), 1);
  assert.equal(aralik(1, 1, 1), 1);
});

test('egriler uclarda 0 ve 1', () => {
  for (const [ad, f] of Object.entries(egri)) {
    assert.ok(Math.abs(f(0)) < 1e-9, ad);
    assert.ok(Math.abs(f(1) - 1) < 1e-9, ad);
  }
  assert.ok(egri.girisCikis(0.5) > 0.49 && egri.girisCikis(0.5) < 0.51);
});
