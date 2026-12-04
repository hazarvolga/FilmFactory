// Gorev 1B.2 gercek render dumani (FF_KOD_TESTS=1): en kucuk modul host'tan gecer, belirlenimci ve okunur.
import { test } from 'node:test';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import assert from 'node:assert/strict';
import { mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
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

// I3: Chrome'da argumansiz Date kare saatini, crypto tohumlu akisi verir; tutmazsa modul konsola hata yazar.
test('host: tarayicida Date ve crypto tuzaklari kare saatine ve tohuma bagli', { skip: dumanAtla() }, () => {
  const kl = mkdtempSync(join(tmpdir(), 'ff-saat-'));
  const modul = join(kl, 'saat.mjs');
  writeFileSync(modul, [
    'export const duration = 1.0;',
    'const bekle = (ad, a, b) => { if (a !== b) console.error(`tuzak tutmadi: ${ad} ${a} != ${b}`); };',
    'export async function init(ctx) {',
    "  bekle('new Date', new Date().getTime(), Date.UTC(2026, 0, 1));",
    "  bekle('Date()', Date(), new Date(Date.UTC(2026, 0, 1)).toString());",
    "  bekle('Date.now', Date.now(), Date.UTC(2026, 0, 1));",
    "  bekle('ctor', new (new Date(5).constructor)().getTime(), Date.UTC(2026, 0, 1));",
    "  bekle('uuid', /^[0-9a-f-]{36}$/.test(crypto.randomUUID()), true);",
    '}',
    'export function renderAt(t) {',
    "  bekle('kare saati', Math.abs(new Date().getTime() - Date.UTC(2026, 0, 1) - t * 1000) <= 1, true);",
    '}',
  ].join('\n'));
  const r = renderEt(cfgYap({ mod: 'serbest', modul_url: modulUrl(modul), frames: 24, width: 160, height: 90 }),
    { klasor: kl, kareler: '0,mid,last' });
  assert.equal(r.kareCikti.kod, 0, r.kareCikti.cikti.slice(-800));
  assert.equal(r.kareler.length, 3);
});
