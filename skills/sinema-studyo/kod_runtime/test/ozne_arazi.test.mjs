// Gorsel kalite turu B: arazi sirtli gurultu, uzak sirt profili ve siluet katmanlari.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { gurultuKur } from '../cekirdek/gurultu.js';
import { SIRTLAR, sirtli, sirtProfili, yukseklik } from '../ozne/arazi.js';
import * as ozne from '../ozne/index.js';
import { ARKA_PLAN_ISARETI } from '../host/bindirme.js';
import { sahteCtx } from './_ctx.mjs';

test('sirtli gurultu [0,1] araliginda ve belirlenimci', () => {
  const g = gurultuKur(7);
  let enk = 1, enb = 0;
  for (let i = 0; i < 400; i++) {
    const v = sirtli(g, i * 0.173, i * -0.091);
    enk = Math.min(enk, v); enb = Math.max(enb, v);
    assert.equal(v, sirtli(g, i * 0.173, i * -0.091));
  }
  assert.ok(enk >= 0 && enb <= 1 && enb - enk > 0.3, `${enk}..${enb}`);
});

test('yamaclar vadiden yuksek; uzak sirt profili 0..h ve katmana gore farkli', () => {
  const g = gurultuKur(42);
  assert.ok(yukseklik(g, 55, -10) > yukseklik(g, 0, -10) + 10);
  for (let x = -150; x <= 150; x += 7) {
    const h = sirtProfili(g, x, 1, 30);
    assert.ok(h >= 0 && h <= 30);
  }
  assert.notEqual(sirtProfili(g, 10, 0, 30), sirtProfili(g, 10, 2, 30));
});

test('arazi: ana yuzey + uzak sirtlar (arka plan isaretli)', async () => {
  const ctx = await sahteCtx();
  const o = await ozne.kur(ctx, { tur: 'prosedurel', ad: 'arazi', olcek: 1, konum: [0, 0, 0] });
  const sirt = o.nesne.children.filter((m) => m.name.startsWith('ff-arazi-sirt'));
  assert.equal(sirt.length, SIRTLAR.length);
  assert.ok(sirt.every((m) => m.userData[ARKA_PLAN_ISARETI] === true));
  assert.ok(Number.isFinite(o.zeminYuksekligi));
});
