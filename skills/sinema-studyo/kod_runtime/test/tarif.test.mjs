// Gorev 2.5: tarif calistirici parca secimi, ozneler, few-shot ornekleri statik denetimden gecer.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { tarifKur, parcaSecimi, atmosferAyari, isikBirlestir, donusumAyari } from '../tarif/calistir.js';
import * as ozne from '../ozne/index.js';
import { yukseklik } from '../ozne/arazi.js';
import { kupMerkezi } from '../ozne/kup_izgara.js';
import { tohumYonu } from '../ozne/karahindiba.js';
import { parcaKur } from '../host/parcalar.js';
import { gurultuKur } from '../cekirdek/gurultu.js';
import { denetle } from '../denetim/statik.mjs';
import { sahteCtx } from './_ctx.mjs';

const KOK = join(dirname(fileURLToPath(import.meta.url)), '..');
const katalog = JSON.parse(readFileSync(join(KOK, 'katalog.json'), 'utf8'));

// _kod_tarif.tarif_dogrula ciktisi biciminde ornek (S4).
const S4_ORNEK = {
  surum: 1, katman: '3b', set_id: null, sure_s: 4, seed: 42,
  atmosfer: { ad: 'sis', yogunluk: 0.5, ruzgar: [0, 0, 0] },
  ozne: { tur: 'prosedurel', ad: 'heykel', glb_id: null, olcek: 1, konum: [0, 0, 0] },
  donusum: { ad: 'akan_malzeme', baslangic_s: 0.5, bitis_s: 3.5, malzeme: 'altin', yon: 'asagi', parca_sayisi: 20000 },
  kamera: { hareket: 'push_in', lens_mm: 50, baslangic_mesafe: 6, bitis_mesafe: 4, yukselme_derece: 4,
    dof: { acik: false, f_stop: 2.8, odak_m: 4.5 }, rack_focus: null, salinim: 0 },
  isik: { anahtar_derece: [35, 40], anahtar_guc: 1, dolgu_orani: 0.3, arka_isik: true },
  stil: null, zaman: { baslangic_s: 0 },
};

test('ozne kaydi katalogla birebir', () => {
  assert.deepEqual([...ozne.ADLAR].sort(), Object.keys(katalog.ozne).sort());
});

test('S4 ornek tarifinin parca secimi', () => {
  assert.deepEqual(parcaSecimi(S4_ORNEK), { atmosfer: 'sis', ozne: 'heykel', donusum: 'akan_malzeme', kamera: 'push_in', stil: null });
  assert.equal(parcaSecimi({ ...S4_ORNEK, ozne: { tur: 'glb', glb_id: 'kedi' } }).ozne, 'glb:kedi');
});

test('atmosfer ayari: ruzgar verilmemisse (null) atmosfer varsayilani, acik sifir ruzgar korunur', () => {
  assert.deepEqual(atmosferAyari({ yogunluk: 0.3, ruzgar: null }), { yogunluk: 0.3 });
  assert.deepEqual(atmosferAyari({ yogunluk: 0.3 }), { yogunluk: 0.3 });
  assert.deepEqual(atmosferAyari({ yogunluk: 0.3, ruzgar: [0, 0, 0] }), { yogunluk: 0.3, ruzgar: [0, 0, 0] });
  assert.deepEqual(atmosferAyari({ yogunluk: 0.3, ruzgar: [1, 0, 0] }), { yogunluk: 0.3, ruzgar: [1, 0, 0] });
});

test('isik birlesimi: atmosfer carpani ve rengi uygulanir, acik derece korunur', () => {
  const o = { carpan: 0.5, isik_rengi: '#aabbff', ortam_guc: 0.2, anahtar_derece: [10, 20] };
  const a = isikBirlestir(S4_ORNEK.isik, o);
  assert.equal(a.anahtar_guc, 0.5);
  assert.equal(a.isik_rengi, '#aabbff');
  assert.deepEqual(a.anahtar_derece, [10, 20]);
  assert.deepEqual(isikBirlestir({ ...S4_ORNEK.isik, anahtar_derece: [80, 15] }, o).anahtar_derece, [80, 15]);
  assert.equal(isikBirlestir(S4_ORNEK.isik, null).anahtar_guc, 1, 'atmosfer yok: oneri null');
});

test('donusum ayari: bitis bos ise sure, gecersiz yon efekt varsayilanina doner', () => {
  assert.equal(donusumAyari({ ad: 'akan_malzeme', bitis_s: null }, 5).bitis_s, 5);
  assert.equal(donusumAyari({ ad: 'patlama_toplanma', yon: 'asagi' }, 4).yon, undefined);
  assert.equal(donusumAyari({ ad: 'patlama_toplanma', yon: 'iceri' }, 4).yon, 'iceri');
  assert.equal(donusumAyari({ ad: 'akan_malzeme', yon: null }, 4).yon, undefined, 'null: efektin kendi yonu');
});

test('donusum ayari: gecikme_payi yalniz parcaciga dagilmaya gecer; null efektin kendi varsayilani', () => {
  assert.equal(donusumAyari({ ad: 'parcaciga_dagilma', gecikme_payi: 0.3 }, 4).gecikme_payi, 0.3);
  assert.equal('gecikme_payi' in donusumAyari({ ad: 'parcaciga_dagilma', gecikme_payi: null }, 4), false);
  assert.equal('gecikme_payi' in donusumAyari({ ad: 'akan_malzeme', gecikme_payi: 0.3 }, 4), false);
});

test('ozne yardimcilari saf', () => {
  const g = gurultuKur(42);
  assert.equal(yukseklik(g, 3, -7), yukseklik(g, 3, -7));
  assert.ok(yukseklik(g, 50, 0) > yukseklik(g, 0, 0) + 5, 'yamac vadi tabanindan yuksek');
  assert.deepEqual(kupMerkezi(0), kupMerkezi(0));
  const d = tohumYonu(17);
  assert.ok(Math.abs(Math.hypot(...d) - 1) < 1e-9);
});

for (const ad of Object.keys(katalog.ozne)) {
  test(`ozne ${ad} kurulur ve sahneye eklenir`, async () => {
    const ctx = await sahteCtx({}, { parcaKur });
    const o = await ozne.kur(ctx, { tur: 'prosedurel', ad, olcek: 1, konum: [0, 0, 0] });
    assert.ok(ctx.scene.children.includes(o.nesne));
    assert.equal(o.hedef.length, 3);
    if (ad === 'kup_izgara' || ad === 'karahindiba') assert.ok(o.nesne.userData.ffParcalar.mesh.isInstancedMesh);
  });
}

test('tarifKur S4 ornegini kurar ve renderAt calisir', async () => {
  const ctx = await sahteCtx({}, { parcaKur });
  const s = await tarifKur(ctx, S4_ORNEK);
  assert.equal(s.duration, 4);
  s.renderAt(0);
  const a = ctx.camera.position.toArray();
  s.renderAt(4);
  assert.ok(ctx.camera.position.distanceTo({ x: a[0], y: a[1], z: a[2] }) > 1, 'push_in kamerayi yaklastirir');
});

test('donusum var ozne yok ise acik hata', async () => {
  const ctx = await sahteCtx({}, { parcaKur });
  await assert.rejects(tarifKur(ctx, { ...S4_ORNEK, ozne: { tur: 'yok' } }), /ozne gerekli/);
});

test('ozne ve tarif kutuphanesi LOOK=0 temiz', () => {
  for (const kl of ['ozne', 'tarif', 'stiller']) {
    for (const f of readdirSync(join(KOK, kl)).filter((x) => x.endsWith('.js'))) {
      const r = denetle(readFileSync(join(KOK, kl, f), 'utf8'), 'serbest', { kutuphane: true });
      assert.deepEqual(r.ihlaller, [], `${kl}/${f}: ${JSON.stringify(r.ihlaller)}`);
    }
  }
});

test('her ornek .mjs serbest statik denetimden ok', () => {
  const dosyalar = readdirSync(join(KOK, 'ornekler')).filter((x) => x.endsWith('.mjs'));
  for (const ad of ['karahindiba.mjs', 'kar_vadisi.mjs', 'patlayan_kupler.mjs']) assert.ok(dosyalar.includes(ad), ad);
  for (const f of dosyalar) {
    const r = denetle(readFileSync(join(KOK, 'ornekler', f), 'utf8'), 'serbest');
    assert.equal(r.ok, true, `${f}: ${JSON.stringify(r.ihlaller)}`);
  }
});

test('isikBirlestir atmosferin renk sicakligi onerisini isiga tasir (yalniz isik rengi)', () => {
  assert.equal(isikBirlestir({}, { carpan: 1, sicaklik_k: 4200 }).sicaklik_k, 4200);
  assert.equal('sicaklik_k' in isikBirlestir({}, { carpan: 1 }), false);
});
