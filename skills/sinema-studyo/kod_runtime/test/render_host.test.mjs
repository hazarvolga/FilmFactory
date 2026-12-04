// Gorev 1B.2 gercek render dumani (FF_KOD_TESTS=1): en kucuk modul host'tan gecer, belirlenimci ve okunur.
import { test } from 'node:test';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { dumanAtla, modulDumani } from './_duman.mjs';
import { renderEt } from '../araclar/render.mjs';
import { cfgYap, modulUrl } from '../araclar/html_kur.mjs';
import { akis } from '../cekirdek/prng.js';

const KOK = join(dirname(fileURLToPath(import.meta.url)), '..');

test('host: ornekler/kup.mjs render dumani', { skip: dumanAtla() }, () => {
  modulDumani(join(KOK, 'ornekler', 'kup.mjs'));
});

// w-py sozlesmesi (_kod_alt._bake_calistir): ?bake=1 iken tek kare; captureFrame(0) bake verisini data URL olarak
// dondurur ve capture.mjs onu ham bayt olarak 000000.png'ye yazar.
test('host: ?bake=1 kipi bake(ctx) verisini ham bayt olarak verir', { skip: dumanAtla() }, () => {
  const cfg = cfgYap({ mod: 'serbest', modul_url: modulUrl(join(KOK, 'test', 'sahneler', 'bake_modul.mjs')), frames: 24 });
  const r = renderEt(cfg, { kareler: '0', params: 'bake=1' });
  assert.equal(r.kareler.length, 1, r.kareCikti?.cikti.slice(-800));
  const b = readFileSync(r.kareler[0]);
  assert.equal(b.length, 64 * 4);
  const f = new Float32Array(b.buffer.slice(b.byteOffset, b.byteOffset + b.length));
  const r2 = akis(cfg.seed, 'bake');
  assert.equal(f[0], Math.fround(r2()));
});
