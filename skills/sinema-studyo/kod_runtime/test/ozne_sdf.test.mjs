// Gorsel kalite turu B: SDF yapi taslari ve yuzey aglari (surface nets) saf, kapali ve belirlenimci.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { elipsoid, konikKapsul, kure, scikar, smin, yuvarlakKutu, yuzeyAgi } from '../ozne/sdf.js';

test('sdf ilkelleri: icerde negatif, yuzeyde sifir, disarida pozitif', () => {
  assert.ok(Math.abs(kure(1, 0, 0, [0, 0, 0], 1)) < 1e-9);
  assert.ok(elipsoid(0, 0, 0, [0, 0, 0], [1, 2, 3]) < 0);
  assert.ok(Math.abs(elipsoid(0, 2, 0, [0, 0, 0], [1, 2, 3])) < 1e-6);
  assert.ok(konikKapsul(0, 0.5, 0, [0, 0, 0], [0, 1, 0], 0.2, 0.01) < 0);
  assert.ok(Math.abs(konikKapsul(0.2, 0, 0, [0, 0, 0], [0, 1, 0], 0.2, 0.01)) < 1e-9);
  assert.ok(yuvarlakKutu(0, 0, 0, [0, 0, 0], [1, 1, 1], 0.1) < 0);
  assert.ok(Math.abs(yuvarlakKutu(1, 0, 0, [0, 0, 0], [1, 1, 1], 0.1)) < 1e-9);
});

test('smin min degerinin altinda kalir; k=0 ise tam min; scikar oyar', () => {
  assert.equal(smin(0.3, 0.5, 0), 0.3);
  assert.ok(smin(0.3, 0.3, 0.1) < 0.3);
  assert.equal(smin(0.3, 0.9, 0.1), 0.3);
  assert.ok(scikar(-0.5, -0.2, 0.05) > 0);
});

test('yuzey agi: kure yaricapta, kapali (her kenar iki yuzde), normaller disari', () => {
  const ag = yuzeyAgi((x, y, z) => kure(x, y, z, [0, 0, 0], 0.5), [-0.7, -0.7, -0.7], [0.7, 0.7, 0.7], 0.05);
  const v = ag.konum.length / 3;
  assert.ok(v > 500, `tepe ${v}`);
  for (let i = 0; i < ag.konum.length; i += 3) {
    const r = Math.hypot(ag.konum[i], ag.konum[i + 1], ag.konum[i + 2]);
    assert.ok(Math.abs(r - 0.5) < 0.02, `r ${r}`);
    const d = (ag.konum[i] * ag.normal[i] + ag.konum[i + 1] * ag.normal[i + 1] + ag.konum[i + 2] * ag.normal[i + 2]) / r;
    assert.ok(d > 0.95, `normal ${d}`);
  }
  const kenar = new Map();
  let disari = 0;
  for (let f = 0; f < ag.indeks.length; f += 3) {
    const t = [ag.indeks[f], ag.indeks[f + 1], ag.indeks[f + 2]];
    for (let e = 0; e < 3; e++) {
      const a = t[e], b = t[(e + 1) % 3];
      const ad = a < b ? `${a}-${b}` : `${b}-${a}`;
      kenar.set(ad, (kenar.get(ad) ?? 0) + 1);
    }
    const p = t.map((i) => [ag.konum[i * 3], ag.konum[i * 3 + 1], ag.konum[i * 3 + 2]]);
    const u = p[1].map((x, i) => x - p[0][i]), w = p[2].map((x, i) => x - p[0][i]);
    const n = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]];
    if (n[0] * p[0][0] + n[1] * p[0][1] + n[2] * p[0][2] > 0) disari++;
  }
  assert.ok([...kenar.values()].every((s) => s === 2), 'ag kapali degil');
  assert.equal(disari, ag.indeks.length / 3, 'yuz yonu tutarsiz');
});

test('yuzey agi belirlenimci', () => {
  const f = (x, y, z) => smin(kure(x, y, z, [0, 0, 0], 0.3), kure(x, y, z, [0.3, 0.1, 0], 0.2), 0.1);
  const a = yuzeyAgi(f, [-0.5, -0.5, -0.5], [0.7, 0.5, 0.5], 0.04);
  const b = yuzeyAgi(f, [-0.5, -0.5, -0.5], [0.7, 0.5, 0.5], 0.04);
  assert.deepEqual(a.konum, b.konum);
  assert.deepEqual(a.indeks, b.indeks);
});

test('kaba blok taramasi tam taramayla ayni agi verir (kedi)', async () => {
  const { kediSdf, KUTU } = await import('../ozne/kedi_siluet.js');
  const a = yuzeyAgi(kediSdf, KUTU.min, KUTU.max, 0.012);
  const b = yuzeyAgi(kediSdf, KUTU.min, KUTU.max, 0.012, { kaba: false });
  assert.deepEqual(a.indeks, b.indeks);
  assert.deepEqual(a.konum, b.konum);
});

test('kedi: kulak uclari, kuyruk ve bas SDF icinde; kafa ustu bosluk disarida', async () => {
  const { kediSdf, kediAgi, YUKSEKLIK } = await import('../ozne/kedi_siluet.js');
  for (const s of [-1, 1]) assert.ok(kediSdf(s * 0.0816, 0.673, 0.0945) < 0, 'kulak ucu');
  assert.ok(kediSdf(0, 0.69, 0.1) > 0, 'kulaklar arasi bosluk');
  assert.ok(kediSdf(0, 0.53, 0.11) < 0, 'bas');
  assert.ok(kediSdf(0.25, 0.022, -0.02) < 0, 'kuyruk');
  const ag = kediAgi(0.012);
  let ymax = -1;
  for (let i = 1; i < ag.konum.length; i += 3) ymax = Math.max(ymax, ag.konum[i]);
  assert.ok(Math.abs(ymax - YUKSEKLIK) < 0.04, `boy ${ymax}`);
});
