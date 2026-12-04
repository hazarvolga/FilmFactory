// Atmosfer kalite turu: yukseklik sisi, katmanli parcaciklar, hiza gore uzayan kar, firtina ruzgari (saf fonksiyonlar)
// ve dokuz on ayarin yeni parcalari (huzme, bulut katmani, nebula) sahte ctx ile.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import * as atmosfer from '../atmosfer/index.js';
import { yukseklikSisi } from '../atmosfer/ortak.js';
import { alanKur, katmanAyarlari, izUzunlugu, yakinSoluklugu, aciSinirliBoyut, YAKIN_SINIR } from '../atmosfer/parcacik_alani.js';
import { firtinaRuzgari } from '../atmosfer/kar_firtinasi.js';
import { mulberry32 } from '../cekirdek/prng.js';
import { gurultuKur } from '../cekirdek/gurultu.js';
import { arkaPlaniGizle } from '../host/bindirme.js';
import { sahteCtx } from './_ctx.mjs';
import { readFileSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { denetle } from '../denetim/statik.mjs';

const KOK = join(dirname(fileURLToPath(import.meta.url)), '..');

const SIS = { yogunluk: 0.05, taban: 0, dusus: 0.15 };

test('yukseklik sisi: zeminde FogExp2 ile ayni, yukseldikce incelir, mesafeyle artar', () => {
  const zemin = yukseklikSisi(0, 0, 10, SIS);
  assert.ok(Math.abs(zemin - (1 - Math.exp(-((0.05 * 10) ** 2)))) < 1e-9);
  assert.ok(yukseklikSisi(0, 0, 20, SIS) > zemin);
  assert.ok(yukseklikSisi(8, 8, 10, SIS) < zemin, 'yuksekte ince');
  assert.ok(yukseklikSisi(0, 12, 10, SIS) < zemin, 'yukari bakan isin daha az sis gorur');
  assert.ok(yukseklikSisi(0, 12, 10, SIS) > yukseklikSisi(12, 12, 10, SIS));
  const kucuk = yukseklikSisi(2, 2 + 1e-7, 10, SIS), duz = yukseklikSisi(2, 2, 10, SIS);
  assert.ok(Math.abs(kucuk - duz) < 1e-6, 'dikey fark sifira giderken sureklilik');
  assert.equal(yukseklikSisi(0, 0, 0, SIS), 0);
});

test('katmanli parcacik: on katman iri, hizli ve kameraya yakin; arka katman ince ve yavas', () => {
  const k = katmanAyarlari({ sayi: 1000, kutu: [10, 6, 10], merkez: [0, 2, 0], ruzgar: [1, 0, 0], dusus: 1 },
    { boyut: 0.04, opaklik: 0.9 });
  assert.deepEqual(k.map((x) => x.ad), ['on', 'orta', 'arka']);
  const [on, orta, arka] = k;
  assert.ok(on.cizim.boyut > orta.cizim.boyut && orta.cizim.boyut > arka.cizim.boyut);
  assert.ok(on.alan.dusus > orta.alan.dusus && orta.alan.dusus > arka.alan.dusus);
  assert.ok(on.alan.merkez[2] > orta.alan.merkez[2] && orta.alan.merkez[2] > arka.alan.merkez[2]);
  assert.ok(on.cizim.yumusaklik >= orta.cizim.yumusaklik, 'on katman odak disi yumusak');
  assert.ok(on.alan.ruzgar[0] > arka.alan.ruzgar[0]);
});

test('yakin parcacik: kameraya cok yakin tane solar ve gorunen boyutu acisal sinirla kirpilir', () => {
  const { soluk, maks_aci: maksAci } = YAKIN_SINIR;
  assert.equal(yakinSoluklugu(0), 0, 'kamerada gorunmez');
  assert.equal(yakinSoluklugu(soluk[0] * 0.5), 0);
  assert.equal(yakinSoluklugu(soluk[1] + 1), 1, 'uzakta etkisiz');
  assert.ok(yakinSoluklugu((soluk[0] + soluk[1]) / 2) > 0 && yakinSoluklugu((soluk[0] + soluk[1]) / 2) < 1);
  assert.equal(aciSinirliBoyut(0.03, 10), 0.03, 'uzak tane boyutu degismez');
  assert.ok(Math.abs(aciSinirliBoyut(0.08, 0.5) - 0.5 * maksAci) < 1e-12, 'yakin tane kirpilir');
  for (const d of [0.2, 0.6, 1.5, 4]) assert.ok(aciSinirliBoyut(1, d) / d <= maksAci + 1e-12);
});

test('katmanli parcacigin her katmani yakin sinirini acar (dev on plan tanesi yok)', () => {
  const k = katmanAyarlari({ sayi: 100, kutu: [10, 6, 10] }, { boyut: 0.03 });
  for (const x of k) assert.equal(x.cizim.yakin, true, x.ad);
  assert.equal(katmanAyarlari({ sayi: 10, kutu: [1, 1, 1] }, { yakin: false })[0].cizim.yakin, false, 'acikca kapatilabilir');
});

test('parcacik hizlari analitik: ruzgar*hiz ve dusus; konumun zaman turevine esit', () => {
  const alan = alanKur({ sayi: 50, kutu: [100, 100, 100], ruzgar: [2, 0, 1], dusus: 1.5, gurultuGenlik: 0 },
    mulberry32(4), gurultuKur(4));
  const v = alan.hizlar();
  const a = alan.konumlar(1), b = alan.konumlar(1.01);
  for (let i = 0; i < 50; i++) {
    for (let c = 0; c < 3; c++) {
      const tur = (b[i * 3 + c] - a[i * 3 + c]) / 0.01;
      if (Math.abs(tur) < 50) assert.ok(Math.abs(tur - v[i * 3 + c]) < 1e-3, `${i}:${c}`);
    }
  }
});

test('iz uzunlugu = hiz * pozlama suresi (180 derece obtrurator 1/(2 fps))', () => {
  assert.ok(Math.abs(izUzunlugu([3, -4, 0], 24) - 5 / 48) < 1e-12);
  assert.equal(izUzunlugu([0, 0, 0], 24), 0);
});

test('firtina ruzgari (I4): ruzgar verilmezse yogunlukla artan esinti; acikca verilen ruzgar aynen korunur', () => {
  const r0 = firtinaRuzgari(null, 0.7);
  assert.ok(Math.hypot(r0[0], r0[2]) > 0.8, 'verilmeyen ruzgar: kar egilir');
  assert.ok(Math.hypot(...firtinaRuzgari(undefined, 1)) > Math.hypot(...firtinaRuzgari(undefined, 0.1)));
  assert.deepEqual(firtinaRuzgari([0, 0, 0], 0.7), [0, 0, 0], 'acik [0,0,0]: dik kar');
  assert.deepEqual(firtinaRuzgari([0.2, 0, 0.1], 0.7), [0.2, 0, 0.1], 'acik zayif ruzgar ezilmez');
  assert.deepEqual(firtinaRuzgari([3, 0, 1], 0.7), [3, 0, 1]);
});

test('kar_firtinasi: acik ruzgar [0,0,0] ile kar taneleri yatayda kaymaz (dik duser)', async () => {
  const ctx = await sahteCtx();
  const a = atmosfer.kur(ctx, 'kar_firtinasi', { yogunluk: 0.7, ruzgar: [0, 0, 0] });
  const p0 = a.konumlar(1), p1 = a.konumlar(1.01);
  // Ortalama yatay suruklenme (salinim isaretli toplanir, birbirini goturur): ruzgar yoksa ~0, eski esintide ~3 m/s.
  let sx = 0, sz = 0, n = 0;
  for (let i = 0; i < p0.length; i += 3) {
    const dx = p1[i] - p0[i], dz = p1[i + 2] - p0[i + 2];
    if (Math.abs(dx) < 1 && Math.abs(dz) < 1) { sx += dx / 0.01; sz += dz / 0.01; n++; }
  }
  const suruklenme = Math.hypot(sx / n, sz / n);
  assert.ok(suruklenme < 0.3, `ortalama yatay suruklenme ${suruklenme.toFixed(2)} m/s`);
});

test('sis dugumu: on ayarlar sahneye yukseklik sisi kurar (uzay haric)', async () => {
  for (const ad of ['sis', 'kar_firtinasi', 'orman_isigi', 'col_tozu', 'gece_sehir', 'bulut_ustu', 'sualti', 'gece_okyanus']) {
    const ctx = await sahteCtx();
    atmosfer.kur(ctx, ad, {});
    assert.ok(ctx.scene.fogNode, ad);
  }
  const ctx = await sahteCtx();
  atmosfer.kur(ctx, 'uzay', {});
  assert.equal(ctx.scene.fogNode ?? null, null);
});

function adlar(nesne) {
  const s = [];
  nesne.traverse((o) => s.push(o.name));
  return s;
}

test('yeni parcalar: orman huzme, bulut katmanlari, uzay nebula, kar katmanlari; nebula bindirmede gizlenir', async () => {
  const beklenen = { orman_isigi: ['ff-huzme'], bulut_ustu: ['ff-bulut-katman'], uzay: ['ff-nebula'],
    kar_firtinasi: ['ff-kar_on', 'ff-kar_orta', 'ff-kar_arka'] };
  for (const [ad, parcalar] of Object.entries(beklenen)) {
    const ctx = await sahteCtx();
    const a = atmosfer.kur(ctx, ad, {});
    const s = adlar(a.nesne);
    for (const p of parcalar) assert.ok(s.some((x) => x.startsWith(p)), `${ad}: ${p} yok (${s.join(',')})`);
    a.guncelle(1.25);
  }
  const ctx = await sahteCtx();
  const u = atmosfer.kur(ctx, 'uzay', {});
  arkaPlaniGizle(ctx.scene);
  let nebula = null;
  u.nesne.traverse((o) => { if (o.name === 'ff-nebula') nebula = o; });
  assert.equal(nebula.visible, false);
});

test('huzme.js ve isik.js kutuphane statik denetiminden gecer (LOOK=0, zaman, ag)', () => {
  for (const yol of ['atmosfer/huzme.js', 'isik/isik.js', 'post/post.js']) {
    assert.deepEqual(denetle(readFileSync(join(KOK, yol), 'utf8'), 'set', { kutuphane: true }).ihlaller, [], yol);
  }
});

test('sis isik onerisi: ortam dolgusu kisik, anahtar hafif sicak (yalniz isik, LOOK=0)', async () => {
  const ctx = await sahteCtx();
  const o = atmosfer.kur(ctx, 'sis', {}).isik_onerisi;
  assert.ok(o.ortam_guc > 0 && o.ortam_guc < 1, 'golge tarafi fon parlakligina dolmasin');
  assert.ok(o.sicaklik_k >= 5000 && o.sicaklik_k <= 6500);
});
