// Gorsel kalite turu B: karahindiba tohumu (gaga + semsiye lifleri), suzulme yonelimi, es mesh senkronu.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import * as ozne from '../ozne/index.js';
import { LIF, TOHUM, lifKaplama } from '../ozne/karahindiba.js';
import * as donusum from '../donusum/index.js';
import { suzulme } from '../donusum/parcaciga_dagilma.js';
import { sahteCtx } from './_ctx.mjs';

test('lif deseni: lif merkezinde tam, lifler arasinda bos, LIF adet', () => {
  assert.equal(lifKaplama(0), 1);
  assert.equal(lifKaplama(0.5 / LIF), 0);
  let lif = 0;
  for (let i = 0; i < 4000; i++) if (lifKaplama(i / 4000, 0.06) > 0.5 && lifKaplama((i - 1) / 4000, 0.06) <= 0.5) lif++;
  assert.equal(lif, LIF);
});

test('suzulme: baslangicta ev yonelimi, ucusta dik; saf ve sinirli', () => {
  assert.equal(suzulme(0, 3.3).karisim, 0);
  assert.equal(suzulme(0.5, 3.3).karisim, 1);
  assert.deepEqual(suzulme(0.4, 7.1), suzulme(0.4, 7.1));
  for (const q of [0, 0.1, 0.5, 1]) assert.ok(Math.abs(suzulme(q, 2).egim) <= 0.28);
});

test('karahindiba: tohum govdesi + semsiye esleri; dagilma esleri ayni matrise getirir', async () => {
  const ctx = await sahteCtx();
  const o = await ozne.kur(ctx, { tur: 'prosedurel', ad: 'karahindiba', olcek: 1, konum: [0, 0, 0] });
  const ff = o.nesne.userData.ffParcalar;
  assert.equal(ff.mesh.count, TOHUM);
  assert.equal(ff.esler.length, 1);
  assert.equal(ff.suzulme, true);
  const d = donusum.kur(ctx, 'parcaciga_dagilma', o.nesne, { baslangic_s: 0, bitis_s: 2 });
  d.guncelle(1.5);
  assert.deepEqual(Array.from(ff.esler[0].instanceMatrix.array), Array.from(ff.mesh.instanceMatrix.array));
  const a = Array.from(ff.mesh.instanceMatrix.array);
  d.guncelle(0.7);
  d.guncelle(1.5);
  assert.deepEqual(Array.from(ff.mesh.instanceMatrix.array), a, 'guncelle t icin saf degil');
});
