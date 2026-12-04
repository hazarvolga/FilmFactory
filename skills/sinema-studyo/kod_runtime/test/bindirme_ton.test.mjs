// Bindirme cikti matematigi (saf JS esleri; TSL dugumleri ff-host'ta ayni sirayi izler):
// I1 ton esleme duz (on-carpilmamis) renge uygulanir, ortalama on-carpilmis uzayda alinir;
// I2 alfa esigi 2x2 ortalamadan SONRA uygulanir (ciktida 1/255 alfa kalmaz).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { ALFA_ESIK, neutralTon, bindirmeTexel, bindirmeIndir } from '../host/bindirme.js';

const srgb = (v) => Math.round(255 * (v <= 0.0031308 ? 12.92 * v : 1.055 * v ** (1 / 2.4) - 0.055));

test('neutralTon three r187 NeutralToneMapping ile ayni egri (bilinen degerler)', () => {
  assert.equal(srgb(neutralTon([0.8, 0.8, 0.8])[0]), 226);
  assert.deepEqual(neutralTon([0, 0, 0]), [0, 0, 0]);
  const [r, g, b] = neutralTon([0.05, 0.3, 0.6]);
  assert.ok(r < g && g < b, 'renk sirasi korunur');
});

test('I1: alfasi 0.05 beyaz tane esleme sonrasi acik kalir (duz renk alfadan bagimsiz)', () => {
  const C = 0.8;
  const tam = bindirmeIndir(Array(4).fill(bindirmeTexel([C, C, C], 1)));
  for (const a of [0.5, 0.2, 0.1, 0.05, 0.02]) {
    const px = bindirmeIndir(Array(4).fill(bindirmeTexel([C * a, C * a, C * a], a)));
    assert.ok(Math.abs(px[3] - a) < 1e-9, `alfa ${a}`);
    assert.ok(Math.abs(srgb(px[0]) - srgb(tam[0])) <= 0.05 * srgb(tam[0]), `alfa ${a}: ${srgb(px[0])} ~ ${srgb(tam[0])}`);
  }
});

test('I1: rampa kenarli beyaz diskte duz renk rampa boyunca sabit (+-%5)', () => {
  const C = 0.8;
  const degerler = [];
  for (let i = 1; i <= 20; i++) {
    const a = i / 20;
    const dort = [a, a * 0.9, a * 0.8, a * 0.7].map((x) => bindirmeTexel([C * x, C * x, C * x], x));
    const px = bindirmeIndir(dort);
    if (px[3] > 0) degerler.push(srgb(px[0]));
  }
  assert.ok(Math.max(...degerler) - Math.min(...degerler) <= 0.05 * Math.max(...degerler), degerler.join(','));
});

test('I2: esik ortalamadan sonra; tek texel 3/255 + uc bos -> ciktida alfa 0, rgb 0', () => {
  const bos = bindirmeTexel([0, 0, 0], 0);
  const kenar = bindirmeTexel([3 / 255, 3 / 255, 3 / 255], 3 / 255);
  const px = bindirmeIndir([kenar, bos, bos, bos]);
  assert.deepEqual(px, [0, 0, 0, 0]);
  for (let k = 0; k <= 8; k++) {
    const t = bindirmeTexel([k / 255, k / 255, k / 255], k / 255);
    const a = bindirmeIndir([t, bos, bos, bos])[3];
    assert.ok(a === 0 || a >= ALFA_ESIK, `k=${k}: cikti alfa ${a * 255}/255`);
  }
});

test('bloom isigi alfa tasimaz: alfa = max(a, rgb) ile gorunur kalir', () => {
  const px = bindirmeIndir(Array(4).fill(bindirmeTexel([0.4, 0.5, 0.6], 0)));
  assert.ok(Math.abs(px[3] - 0.6) < 1e-9);
  assert.ok(px[2] > px[0]);
});
