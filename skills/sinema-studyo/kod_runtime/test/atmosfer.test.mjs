// Gorev 2.2: atmosfer on ayarlari kayitli, konumlar t'nin saf fonksiyonu, LOOK=0 ihlalsiz.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import * as atmosfer from '../atmosfer/index.js';
import { alanKur } from '../atmosfer/parcacik_alani.js';
import { dalgalar, dalga } from '../atmosfer/gece_okyanus.js';
import { mulberry32 } from '../cekirdek/prng.js';
import { gurultuKur } from '../cekirdek/gurultu.js';
import { denetle } from '../denetim/statik.mjs';
import { sahteCtx } from './_ctx.mjs';

const KOK = join(dirname(fileURLToPath(import.meta.url)), '..');
const ADLAR = ['sis', 'kar_firtinasi', 'orman_isigi', 'sualti', 'gece_okyanus', 'bulut_ustu', 'col_tozu', 'gece_sehir', 'uzay'];

test('her atmosfer adi index.js te kayitli', () => {
  assert.deepEqual(Object.keys(atmosfer.KAYIT).sort(), [...ADLAR].sort());
  assert.ok(atmosfer.ADLAR.includes('yok'));
});

test('bilinmeyen atmosfer acik hata verir', async () => {
  const ctx = await sahteCtx();
  assert.throws(() => atmosfer.kur(ctx, 'duman', {}), /bilinmeyen atmosfer: duman/);
});

test('kar_firtinasi guncelle(1.5) iki kez ayni konumlar', async () => {
  const ctx = await sahteCtx();
  const kar = atmosfer.kur(ctx, 'kar_firtinasi', { yogunluk: 0.7, ruzgar: [1, 0, 0.2] });
  const a = kar.konumlar(1.5);
  kar.konumlar(0.2);
  const b = kar.konumlar(1.5);
  assert.deepEqual(a, b);
  assert.notDeepEqual(a, kar.konumlar(1.0));
  kar.guncelle(1.5);
});

test('ayni tohumla iki ctx ayni kar alani', async () => {
  const a = atmosfer.kur(await sahteCtx(), 'kar_firtinasi', {}).konumlar(2);
  const b = atmosfer.kur(await sahteCtx(), 'kar_firtinasi', {}).konumlar(2);
  assert.deepEqual(a, b);
  const c = atmosfer.kur(await sahteCtx({ seed: 7 }), 'kar_firtinasi', {}).konumlar(2);
  assert.notDeepEqual(a, c);
});

test('parcacik alani kutu icinde kalir (mod sarma)', () => {
  const alan = alanKur({ sayi: 500, kutu: [4, 2, 4], merkez: [1, 1, 1], ruzgar: [3, 0, 0], dusus: 2, gurultuGenlik: 0.3 },
    mulberry32(1), gurultuKur(1));
  for (const t of [0, 3.7, 59]) {
    const p = alan.konumlar(t);
    for (let i = 0; i < 500; i++) {
      assert.ok(p[i * 3] >= -1 && p[i * 3] <= 3);
      assert.ok(p[i * 3 + 1] >= 0 && p[i * 3 + 1] <= 2);
    }
  }
});

test('her atmosfer sahneye eklenir, guncelle saf calisir', async () => {
  for (const ad of ADLAR) {
    const ctx = await sahteCtx();
    const a = atmosfer.kur(ctx, ad, {});
    assert.ok(a.nesne && ctx.scene.children.includes(a.nesne), ad);
    a.guncelle(0.5);
    a.guncelle(0.5);
    assert.ok(a.isik_onerisi && typeof a.isik_onerisi.carpan === 'number', ad);
  }
});

test('Gerstner dalgasi t ile ilerler, saf', () => {
  const takim = dalgalar([1, 0, 0.3], 0.5, mulberry32(3));
  assert.deepEqual(dalga(takim, 2, 3, 1.25), dalga(takim, 2, 3, 1.25));
  assert.notDeepEqual(dalga(takim, 2, 3, 1.25), dalga(takim, 2, 3, 1.5));
});

test('atmosfer dosyalari LOOK=0 ve zaman kurallarindan gecer', () => {
  for (const ad of [...ADLAR, 'index', 'ortak', 'parcacik_alani']) {
    const s = denetle(readFileSync(join(KOK, 'atmosfer', `${ad}.js`), 'utf8'), 'set', { kutuphane: true });
    assert.deepEqual(s.ihlaller, [], ad);
  }
});

test('gok kubbesi gok renklerini isik icin sahneye kaydeder', async () => {
  const ctx = await sahteCtx();
  atmosfer.kur(ctx, 'sis', {});
  const g = ctx.scene.userData.ffGok;
  assert.ok(g && g.ust.length === 3 && g.alt.length === 3);
});
