// Gorsel kalite turu B: kup izgarasi boyut cesitliligi, cekirdek ve patlamanin cekirdegi guclendirmesi.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import * as ozne from '../ozne/index.js';
import { boyutCarpani } from '../ozne/kup_izgara.js';
import * as donusum from '../donusum/index.js';
import { cekirdekParlakligi } from '../donusum/patlama_toplanma.js';
import { sahteCtx } from './_ctx.mjs';

test('kup boyut carpani 0.5..1.12, surekli ve artan', () => {
  let once = -1;
  for (let i = 0; i < 100; i++) {
    const b = boyutCarpani(i / 100);
    assert.ok(b >= 0.5 && b <= 1.12 && b >= once, `${b}`);
    once = b;
  }
});

test('cekirdek parlakligi dagilmayla artar, 0.35..1', () => {
  assert.equal(cekirdekParlakligi(0), 0.35);
  assert.equal(cekirdekParlakligi(1), 1);
  assert.ok(cekirdekParlakligi(0.5) > cekirdekParlakligi(0.2));
  assert.equal(cekirdekParlakligi(3), 1);
});

test('kup izgarasi cekirdekli; patlama cekirdek isigini t ile surer', async () => {
  const ctx = await sahteCtx();
  const o = await ozne.kur(ctx, { tur: 'prosedurel', ad: 'kup_izgara', olcek: 1, konum: [0, 0, 0] });
  let isik = null;
  o.nesne.traverse((n) => { if (n.isPointLight) isik = n; });
  assert.ok(isik, 'cekirdek isigi yok');
  const d = donusum.kur(ctx, 'patlama_toplanma', o.nesne, { baslangic_s: 0, bitis_s: 2, yon: 'disari' });
  d.guncelle(0);
  const kapali = isik.intensity;
  d.guncelle(0.9);
  assert.ok(isik.intensity > kapali * 2, `${kapali} -> ${isik.intensity}`);
});
