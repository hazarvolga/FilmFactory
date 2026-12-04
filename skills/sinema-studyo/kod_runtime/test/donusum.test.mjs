// Gorev 2.3: donusum efektleri kayitli, durum(t) saf, uclar beklenen, kutuphane LOOK=0 temiz.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import * as THREE from 'three/webgpu';
import * as donusum from '../donusum/index.js';
import * as akan from '../donusum/akan_malzeme.js';
import * as dagilma from '../donusum/parcaciga_dagilma.js';
import * as patlama from '../donusum/patlama_toplanma.js';
import * as nokta from '../donusum/nokta_bulutu.js';
import { gurultuKur } from '../cekirdek/gurultu.js';
import { denetle } from '../denetim/statik.mjs';
import { sahteCtx } from './_ctx.mjs';

const KOK = join(dirname(fileURLToPath(import.meta.url)), '..');
const ADLAR = ['akan_malzeme', 'parcaciga_dagilma', 'patlama_toplanma', 'nokta_bulutu'];
const MODULLER = { akan_malzeme: akan, parcaciga_dagilma: dagilma, patlama_toplanma: patlama, nokta_bulutu: nokta };
const AYAR = { baslangic_s: 1, bitis_s: 3 };

function kureHedef() {
  const g = new THREE.Group();
  g.add(new THREE.Mesh(new THREE.SphereGeometry(0.5, 24, 12), new THREE.MeshStandardNodeMaterial({ color: 0xcccccc })));
  g.updateMatrixWorld(true);
  return g;
}

test('donusum kaydi tam ve yok bos', async () => {
  assert.deepEqual(Object.keys(donusum.KAYIT).sort(), [...ADLAR].sort());
  assert.ok(donusum.ADLAR.includes('yok'));
  const ctx = await sahteCtx();
  assert.equal(donusum.kur(ctx, 'yok').nesne, null);
  assert.throws(() => donusum.kur(ctx, 'eritme', kureHedef()), /bilinmeyen donusum: eritme/);
  assert.throws(() => donusum.kur(ctx, 'akan_malzeme', null), /hedef nesne gerekli/);
});

for (const ad of ADLAR) {
  test(`${ad} durum(t) saf ve uclarda p 0/1`, () => {
    const m = MODULLER[ad];
    assert.deepEqual(m.durum(AYAR, 2.2), m.durum(AYAR, 2.2));
    assert.equal(m.durum(AYAR, 0).p, 0);
    assert.equal(m.durum(AYAR, 1).p, 0);
    assert.equal(m.durum(AYAR, 3).p, 1);
    assert.equal(m.durum(AYAR, 9).p, 1);
  });
}

test('patlama disari: basta ve sonda butun, ortada tam dagilmis; iceri sonda butun', () => {
  assert.equal(patlama.durum({ ...AYAR, yon: 'disari' }, 0).a, 0);
  assert.equal(patlama.durum({ ...AYAR, yon: 'disari' }, 2).a, 1);
  assert.ok(patlama.durum({ ...AYAR, yon: 'disari' }, 3).a < 1e-9);
  assert.equal(patlama.durum({ ...AYAR, yon: 'iceri' }, 0).a, 1);
  assert.ok(patlama.durum({ ...AYAR, yon: 'iceri' }, 3).a < 1e-9);
});

test('akan malzeme esigi basta yuzeyin altinda, sonda ustunde', () => {
  assert.ok(akan.durum(AYAR, 0).esik < 0);
  assert.ok(akan.durum(AYAR, 3).esik > 1);
});

test('dagilma yolu saf: ayni t ayni konum, basta ev konumu', () => {
  const tablo = { ev: new Float32Array([0, 0, 0, 1, 1, 1]), sira: new Float32Array([0, 0.9]), faz: new Float32Array([3, 7]) };
  const a = { ...dagilma.VARSAYILAN, ...AYAR };
  const g = gurultuKur(42);
  const y1 = dagilma.yol(a, tablo, g, 2.5);
  dagilma.yol(a, tablo, g, 1.2);
  const y2 = dagilma.yol(a, tablo, g, 2.5);
  assert.deepEqual(y1.konum, y2.konum);
  assert.deepEqual(Array.from(dagilma.yol(a, tablo, g, 0).konum), [0, 0, 0, 1, 1, 1]);
});

test('nokta bulutu belirme saf ve sinirli', () => {
  const e = new Float32Array([0, 0.5, 1]);
  assert.deepEqual(Array.from(nokta.belirme(e, 0)), [0, 0, 0]);
  assert.deepEqual(Array.from(nokta.belirme(e, 1)), [1, 1, 1]);
});

for (const ad of ADLAR) {
  test(`${ad} kur + guncelle ayni tohumla belirlenimci`, async () => {
    const yap = async () => {
      const ctx = await sahteCtx();
      const h = kureHedef();
      ctx.scene.add(h);
      const d = donusum.kur(ctx, ad, h, { ...AYAR, parca_sayisi: 300 });
      d.guncelle(2.1);
      return d;
    };
    const a = await yap(), b = await yap();
    assert.deepEqual(a.durum(2.1), b.durum(2.1));
    if (a.tablo) assert.deepEqual(a.tablo, b.tablo);
    if (a.ornek) assert.deepEqual(a.ornek.konum, b.ornek.konum);
  });
}

test('donusum kutuphanesi LOOK=0 ve zamanlayici temiz', () => {
  for (const f of readdirSync(join(KOK, 'donusum')).filter((x) => x.endsWith('.js'))) {
    const r = denetle(readFileSync(join(KOK, 'donusum', f), 'utf8'), 'serbest', { kutuphane: true });
    assert.deepEqual(r.ihlaller, [], `${f}: ${JSON.stringify(r.ihlaller)}`);
  }
});

test('nokta bulutu: boyut dagilimi carpik, kenar parlakligi siluette yuksek, kopma devirli ve sinirli', () => {
  const b = Array.from({ length: 1000 }, (_, i) => nokta.boyutCarpani(i / 1000));
  const orta = [...b].sort((x, y) => x - y)[500];
  assert.ok(orta < 0.75, `medyan ${orta}`);
  assert.ok(Math.max(...b) > 2.4);
  assert.ok(Math.min(...b) >= 0.6);
  assert.ok(nokta.kenarParlakligi(0) > 2 && nokta.kenarParlakligi(1) < 0.56);
  assert.ok(nokta.kenarParlakligi(-0.2) === nokta.kenarParlakligi(0.2));
  for (const t of [0, 0.3, 1.7, 5]) {
    const k = nokta.kopma(0.42, t);
    assert.ok(k.h >= 0 && k.h < 1 && k.g >= 0 && k.g <= 1);
    assert.deepEqual(nokta.kopma(0.42, t), k);
  }
  assert.ok(Math.abs(nokta.kopma(0.1, 0).h - nokta.kopma(0.1, 1 / 0.16).h) < 1e-9);
});

test('M7: parcaciga_dagilma gecikme_payi katalog araligina (0.2..0.9) sinirlanir', () => {
  assert.equal(dagilma.gecikmePayi({ gecikme_payi: 0.999 }), 0.9);
  assert.equal(dagilma.gecikmePayi({ gecikme_payi: 0 }), 0.2);
  assert.equal(dagilma.gecikmePayi({ gecikme_payi: 0.4 }), 0.4);
  const ayar = { baslangic_s: 0, bitis_s: 2 };
  assert.deepEqual(dagilma.durum({ ...ayar, gecikme_payi: 5 }, 1), dagilma.durum({ ...ayar, gecikme_payi: 0.9 }, 1));
});
