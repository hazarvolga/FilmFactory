// S3 onizleme protokolu: cizim surerken gelen kare istekleri dusmez; en son istek cizilir, her istek kendi
// `i` degeriyle tam bir yanit alir (H2).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { kareKuyrugu } from '../host/onizleme.js';
import { dumanAtla } from './_duman.mjs';
import { CAPTURE, FFMPEG_KLASOR } from '../araclar/render.mjs';
import { cfgYap, hostHtml } from '../araclar/html_kur.mjs';

function elleCizim() {
  const cizilen = [];
  const bekleyen = [];
  const kareCiz = (i) => new Promise((coz, red) => { cizilen.push(i); bekleyen.push({ coz, red }); });
  const bitir = async (hata = null) => {
    const b = bekleyen.shift();
    if (hata) b.red(hata); else b.coz();
    for (let k = 0; k < 5; k++) await Promise.resolve();
  };
  return { cizilen, kareCiz, bitir };
}

test('mesgulken gelen istekler birlestirilir: en son kare cizilir, her istek kendi i ile kare-tamam alir', async () => {
  const c = elleCizim();
  const giden = [];
  const k = kareKuyrugu(c.kareCiz, (m) => giden.push(m));
  const ilk = k.iste(0);
  const ara = [k.iste(24), k.iste(30), k.iste(31)];
  assert.deepEqual(c.cizilen, [0], 'cizim surerken yeni cizim baslamaz');
  await c.bitir();
  assert.deepEqual(c.cizilen, [0, 31], 'bekleyenlerden yalniz en sonuncu cizilir');
  assert.deepEqual(giden, [{ tur: 'kare-tamam', i: 0 }]);
  await c.bitir();
  assert.deepEqual(giden.map((m) => `${m.tur}:${m.i}`), ['kare-tamam:0', 'kare-tamam:24', 'kare-tamam:30', 'kare-tamam:31']);
  assert.deepEqual(await Promise.all([ilk, ...ara]), [true, true, true, true]);
  assert.equal(k.mesgulMu(), false);
});

test('cizim hatasi her istege kendi i ile tek hata yaniti verir; kuyruk sonra yine calisir', async () => {
  const c = elleCizim();
  const giden = [];
  const k = kareKuyrugu(c.kareCiz, (m) => giden.push(m));
  const a = k.iste(1);
  const b = k.iste(2);
  await c.bitir();
  await c.bitir(new Error('patladi'));
  assert.deepEqual(giden, [{ tur: 'kare-tamam', i: 1 }, { tur: 'hata', i: 2, mesaj: 'patladi' }]);
  assert.deepEqual([await a, await b], [true, false]);
  const s = k.iste(3);
  await c.bitir();
  assert.equal(await s, true);
  assert.deepEqual(giden.at(-1), { tur: 'kare-tamam', i: 3 });
});

// Ebeveyn sayfa: host bir iframe'de; `hazir` gelir gelmez kare 24 istenir, 5 sn icinde kare-tamam:24 beklenir.
// Sonuc ebeveynin READY bilgisinde (`renderer`) doner; capture.mjs --probe onu yazar.
const ebeveyn = (cocuk) => `<!DOCTYPE html><html><body>
<iframe id="c" src="${cocuk}" width="320" height="180"></iframe>
<script>
window.captureFrame = async () => "";
window.READY = new Promise((coz) => {
  const olaylar = [];
  const bitir = (ok) => coz({ frames: 1, fps: 24, width: 320, height: 180,
    renderer: 'SONUC:' + JSON.stringify({ ok, olaylar }) });
  document.getElementById('c').addEventListener('load', () => {
    const ch = new MessageChannel();
    ch.port1.onmessage = (m) => {
      olaylar.push(m.data.tur + ':' + (m.data.i ?? ''));
      if (m.data.tur === 'hazir') ch.port1.postMessage({ tur: 'kare', i: 24 });
      if (m.data.tur === 'kare-tamam' && m.data.i === 24) setTimeout(() => bitir(true), 300);
      if (m.data.tur === 'hata') bitir(false);
    };
    document.getElementById('c').contentWindow.postMessage({ tur: 'ff-baglan', surum: 1 }, '*', [ch.port2]);
    setTimeout(() => bitir(false), 15000);
  });
});
</script></body></html>`;

test('gercek tarayici: hazir sonrasi hemen gelen kare istegi kare-tamam alir', { skip: dumanAtla() }, () => {
  const kl = mkdtempSync(join(tmpdir(), 'ff-onizleme-'));
  const cocuk = join(kl, 'sahne.html');
  const html = join(kl, 'ebeveyn.html');
  const cfg = cfgYap({ onizleme: true, frames: 48, width: 320, height: 180,
    tarif: { atmosfer: { ad: 'kar_firtinasi', yogunluk: 0.7 }, ozne: { tur: 'prosedurel', ad: 'kedi_siluet' } } });
  writeFileSync(cocuk, hostHtml(cfg));
  writeFileSync(html, ebeveyn('sahne.html'));
  const r = spawnSync(process.execPath, [CAPTURE, '--url', html, '--probe'],
    { cwd: kl, encoding: 'utf8', timeout: 120000, env: { ...process.env, PATH: `${FFMPEG_KLASOR}:${process.env.PATH}` } });
  const cikti = `${r.stdout}\n${r.stderr}`;
  const m = cikti.match(/SONUC:(\{.*\})/);
  assert.ok(m, cikti.slice(-800));
  const sonuc = JSON.parse(m[1]);
  assert.equal(sonuc.ok, true, JSON.stringify(sonuc.olaylar));
  assert.equal(sonuc.olaylar.filter((o) => o === 'kare-tamam:24').length, 1);
});


// r187'de kaldirilan PCFSoftShadowMap her acilista konsola uyari dusuruyordu; host acilisi uyarisiz olmali.
const UYARI_TOPLA = '<script>window.__ffUyarilar = []; { const w = console.warn.bind(console); '
  + 'console.warn = (...a) => { window.__ffUyarilar.push(a.map(String).join(" ")); w(...a); }; }</script>';
const UYARI_RAPOR = '<script type="module">window.READY = window.READY.then((b) => '
  + '({ ...b, renderer: b.renderer + " UYARI:" + JSON.stringify(window.__ffUyarilar) }));</script>';

test('gercek tarayici: host acilisinda three uyarisi yok (PCFSoftShadowMap)', { skip: dumanAtla() }, () => {
  const kl = mkdtempSync(join(tmpdir(), 'ff-uyari-'));
  const html = join(kl, 'sahne.html');
  const cfg = cfgYap({ frames: 24, width: 160, height: 90,
    tarif: { atmosfer: { ad: 'kar_firtinasi', yogunluk: 0.7 }, ozne: { tur: 'prosedurel', ad: 'kedi_siluet' } } });
  writeFileSync(html, hostHtml(cfg).replace('<script type="importmap">', `${UYARI_TOPLA}\n<script type="importmap">`)
    .replace('</body>', `${UYARI_RAPOR}\n</body>`));
  const r = spawnSync(process.execPath, [CAPTURE, '--url', html, '--probe'],
    { cwd: kl, encoding: 'utf8', timeout: 120000, env: { ...process.env, PATH: `${FFMPEG_KLASOR}:${process.env.PATH}` } });
  const m = `${r.stdout}\n${r.stderr}`.match(/UYARI:(\[.*\])/);
  assert.ok(m, `${r.stdout}\n${r.stderr}`.slice(-800));
  const uyarilar = JSON.parse(m[1]).filter((u) => u.includes('THREE.'));
  assert.deepEqual(uyarilar, []);
});
