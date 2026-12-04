// Gorsel kalite turu B: heykel (amfora) yuzey ayrintisi saf; mermer ve kaide kurulur.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three/webgpu';
import { profil, yuzeyCarpani, kur } from '../ozne/heykel.js';
import { sahteCtx } from './_ctx.mjs';

test('heykel profili yumusak, yuksekligi 1.4 m civari, yaricap negatif degil', () => {
  const p = profil(THREE);
  assert.ok(p.length >= 100);
  assert.ok(p.every((v) => v.x >= 0));
  const ymax = Math.max(...p.map((v) => v.y));
  assert.ok(ymax > 1.35 && ymax < 1.5, `${ymax}`);
});

test('yuzey carpani: alt govdede yiv oyar, omuz kusaginda kabartir, boyunda 1', () => {
  const yivler = Array.from({ length: 64 }, (_, i) => yuzeyCarpani((i / 64) * Math.PI * 2, 0.45));
  assert.ok(Math.min(...yivler) < 0.97 && Math.max(...yivler) > 0.999);
  const kusak = Array.from({ length: 64 }, (_, i) => yuzeyCarpani((i / 64) * Math.PI * 2, 0.87));
  assert.ok(Math.max(...kusak) > 1.015);
  assert.ok(Math.abs(yuzeyCarpani(1.2, 1.2) - 1) < 1e-9);
});

test('heykel: govde + iki kulp mermer, kaide ek olarak', async () => {
  const ctx = await sahteCtx();
  const o = kur(ctx, { olcek: 1, konum: [0, 0, 0] });
  assert.equal(o.nesne.children.length, 3);
  assert.equal(o.ekler.length, 1);
  o.nesne.traverse((m) => { if (m.isMesh) assert.equal(m.material.name, 'ff-mermer'); });
  assert.ok(o.hedef[1] > 1.2 && o.hedef[1] < 1.9, `${o.hedef[1]}`);
});
