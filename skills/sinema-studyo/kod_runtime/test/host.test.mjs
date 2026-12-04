// Gorev 1B.2: host saf yardimcilari (jsdom yok).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { cfgDogrula, kareSaati, kareZamani, tuzakKur } from '../host/cfg.js';

const GECERLI = {
  surum: 1, mod: 'tarif', width: 640, height: 360, fps: 24, frames: 48, seed: 42,
  renderer: 'webgpu-forcewebgl', overlay: false, onizleme: false, modul_url: null,
  tarif: { surum: 1 }, set: null, kamera: null, zaman: { baslangic_s: 0 }, look: {}, varliklar: [], bake_url: null,
};

test('cfg dogrulama gecerli cfg kabul eder', () => {
  const sonuc = cfgDogrula(GECERLI);
  assert.equal(sonuc.frames, 48);
  assert.equal(sonuc.zaman.baslangic_s, 0);
});

test('cfg dogrulama eksik frames reddeder', () => {
  const { frames, ...eksik } = GECERLI;
  assert.throws(() => cfgDogrula(eksik), /frames/);
  assert.throws(() => cfgDogrula({ ...GECERLI, frames: 0 }), /frames/);
});

test('cfg dogrulama mod ve renderer kumesi', () => {
  assert.throws(() => cfgDogrula({ ...GECERLI, mod: 'baska' }), /mod/);
  assert.throws(() => cfgDogrula({ ...GECERLI, renderer: 'vulkan' }), /renderer/);
  assert.throws(() => cfgDogrula({ ...GECERLI, mod: 'serbest', modul_url: null }), /modul_url/);
  assert.throws(() => cfgDogrula({ ...GECERLI, mod: 'tarif', tarif: null }), /tarif/);
  assert.throws(() => cfgDogrula({ ...GECERLI, surum: 2 }), /surum/);
});

test('cfg dogrulama girdiyi degistirmez ve varsayilan doldurur', () => {
  const ham = { ...GECERLI };
  delete ham.zaman; delete ham.varliklar;
  const kopya = JSON.stringify(ham);
  const sonuc = cfgDogrula(ham);
  assert.equal(JSON.stringify(ham), kopya);
  assert.deepEqual(sonuc.zaman, { baslangic_s: 0 });
  assert.deepEqual(sonuc.varliklar, []);
});

test('kare saati performance.now yerine i*1000/fps', () => {
  assert.equal(kareSaati(0, 24), 0);
  assert.equal(kareSaati(24, 24), 1000);
  assert.equal(kareSaati(3, 30), 100);
});

test('kare zamani baslangic ofsetini ekler', () => {
  assert.equal(kareZamani(12, 24, 0), 0.5);
  assert.equal(kareZamani(12, 24, 2), 2.5);
});

test('tuzaklar Math.random, Date.now ve performance.now degistirir', () => {
  const sahteMath = Object.create(Math);
  const ortam = { Math: sahteMath, Date: { now: () => 123 }, performance: { now: () => 456 } };
  const durum = tuzakKur(ortam, 42, 24);
  durum.kare = 48;
  assert.equal(ortam.Date.now(), 2000);
  assert.equal(ortam.performance.now(), 2000);
  const a = ortam.Math.random();
  const ortam2 = { Math: Object.create(Math), Date: {}, performance: {} };
  tuzakKur(ortam2, 42, 24);
  assert.equal(ortam2.Math.random(), a, 'tohumlu ve tekrarlanabilir');
});

test('satirlariCevir alttan uste satirlari ters cevirir, girdiyi degistirmez', async () => {
  const { satirlariCevir } = await import('../host/cfg.js');
  const kaynak = new Uint8ClampedArray([1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3]);
  const sonuc = satirlariCevir(kaynak, 1, 3);
  assert.deepEqual([...sonuc], [3, 3, 3, 3, 2, 2, 2, 2, 1, 1, 1, 1]);
  assert.equal(kaynak[0], 1);
});

test('bake kipi yalniz ?bake=1 ile acilir', async () => {
  const { bakeKipiMi } = await import('../host/cfg.js');
  assert.equal(bakeKipiMi('?bake=1'), true);
  assert.equal(bakeKipiMi('?a=2&bake=1'), true);
  assert.equal(bakeKipiMi('?bake=0'), false);
  assert.equal(bakeKipiMi(''), false);
});

test('bake verisi data URL olarak bayt bayt geri cozulur', async () => {
  const { bakeVeriUrl } = await import('../host/cfg.js');
  const f = new Float32Array([1.5, -2, 3.25, 0]);
  const url = bakeVeriUrl(f);
  assert.match(url, /^data:application\/octet-stream;base64,/);
  const geri = Buffer.from(url.slice(url.indexOf(',') + 1), 'base64');
  assert.deepEqual(new Float32Array(geri.buffer.slice(geri.byteOffset, geri.byteOffset + 16)), f);
  assert.equal(bakeVeriUrl(f.buffer), url);
  const buyuk = new Uint8Array(200000).map((_, i) => i % 251);
  const g2 = Buffer.from(bakeVeriUrl(buyuk).split(',')[1], 'base64');
  assert.deepEqual(new Uint8Array(g2), buyuk);
  assert.throws(() => bakeVeriUrl([1, 2]), /ArrayBuffer ya da tipli dizi/);
});
