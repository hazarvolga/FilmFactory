// Host kaynak korumasi: fetch, XMLHttpRequest.open ve Image.src yalniz beyaz liste koklerine gider.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { izinliUrl, korumaKur, korumaKokleri } from '../host/koruma.js';
import { dumanAtla } from './_duman.mjs';
import { renderEt } from '../araclar/render.mjs';
import { cfgYap, modulUrl } from '../araclar/html_kur.mjs';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const KOKLER = {
  onekler: ['file:///depo/kod_runtime/', 'file:///depo/node_modules/three/'],
  tamlar: ['file:///film/varlik/kedi.glb', 'file:///film/bake/p1.bin'],
};

test('izinliUrl: kok altindakiler, kayitli varlik, data ve blob gecer', () => {
  assert.equal(izinliUrl('file:///depo/kod_runtime/host/cfg.js', KOKLER), true);
  assert.equal(izinliUrl('file:///depo/node_modules/three/build/three.webgpu.js', KOKLER), true);
  assert.equal(izinliUrl('file:///film/varlik/kedi.glb', KOKLER), true);
  assert.equal(izinliUrl('data:image/png;base64,AAAA', KOKLER), true);
  assert.equal(izinliUrl('blob:file:///abc', KOKLER), true);
});

test('izinliUrl: dis adres, kok disi file:// ve .. kacisi reddedilir', () => {
  assert.equal(izinliUrl('https://evil.example/x.png', KOKLER), false);
  assert.equal(izinliUrl('file:///Users/x/.ssh/id_rsa', KOKLER), false);
  assert.equal(izinliUrl('file:///depo/kod_runtime/../../etc/passwd', KOKLER), false);
  assert.equal(izinliUrl('file:///film/varlik/baska.glb', KOKLER), false);
  assert.equal(izinliUrl('not a url', KOKLER), false);
});

test('korumaKokleri: ff/, three/ ve cfg varliklari ile bake_url', () => {
  const k = korumaKokleri({ ff: 'file:///depo/kod_runtime/', three: 'file:///depo/node_modules/three/' },
    { varliklar: [{ id: 'kedi', url: 'file:///film/varlik/kedi.glb' }], bake_url: 'file:///film/bake/p1.bin' });
  assert.deepEqual(k, KOKLER);
});

function sahteOrtam() {
  const cagri = [];
  class XHR { open(m, u) { cagri.push(['xhr', u]); } }
  let src = '';
  const Img = function Img() {};
  Object.defineProperty(Img.prototype, 'src', { configurable: true, get() { return src; }, set(v) { src = v; cagri.push(['img', v]); } });
  return {
    cagri,
    ortam: { fetch: async (u) => { cagri.push(['fetch', String(u)]); return 'yanit'; }, XMLHttpRequest: XHR, HTMLImageElement: Img,
      location: { href: 'file:///depo/kod_runtime/host/sahne.html' } },
  };
}

test('korumaKur: izinsiz fetch, XHR ve Image.src FF konsol hatasi verir, izinliler gecer', async () => {
  const { ortam, cagri } = sahteOrtam();
  const hatalar = [];
  korumaKur(ortam, KOKLER, (m) => hatalar.push(m));
  assert.equal(await ortam.fetch('file:///depo/kod_runtime/katalog.json'), 'yanit');
  await assert.rejects(ortam.fetch('https://evil.example/'), /FF konsol hatasi/);
  await assert.rejects(ortam.fetch({ url: 'file:///etc/hosts' }), /FF konsol hatasi/);
  const x = new ortam.XMLHttpRequest();
  x.open('GET', 'file:///film/bake/p1.bin');
  assert.throws(() => x.open('GET', 'file:///Users/x/.ssh/id_rsa'), /FF konsol hatasi/);
  const img = new ortam.HTMLImageElement();
  img.src = 'data:image/png;base64,AAAA';
  assert.throws(() => { img.src = 'http://evil.example/x.png'; }, /FF konsol hatasi/);
  assert.equal(hatalar.length, 4);
  assert.ok(hatalar.every((m) => m.includes('FF konsol hatasi')));
  assert.deepEqual(cagri.map((c) => c[0]), ['fetch', 'xhr', 'img']);
});

test('host: modulun izinsiz fetch istegi render\'i FF konsol hatasiyla durdurur', { skip: dumanAtla() }, () => {
  const kl = mkdtempSync(join(tmpdir(), 'ff-koruma-'));
  const modul = join(kl, 'sizinti.mjs');
  writeFileSync(modul, [
    'export const duration = 1.0;',
    "export async function init(ctx) { try { await globalThis['fe' + 'tch']('https://evil.example/x'); } catch (e) {} }",
    'export function renderAt(t) {}',
  ].join('\n'));
  const r = renderEt(cfgYap({ mod: 'serbest', modul_url: modulUrl(modul), frames: 4, width: 160, height: 90 }),
    { klasor: kl, kareler: '0' });
  assert.notEqual(r.kareCikti.kod, 0, 'render basarili olmamali');
  assert.match(r.kareCikti.cikti, /FF konsol hatasi/);
});
