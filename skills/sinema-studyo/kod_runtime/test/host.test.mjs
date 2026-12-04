// Gorev 1B.2: host saf yardimcilari (jsdom yok).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { runInNewContext } from 'node:vm';
import { cfgDogrula, kareSaati, kareZamani, tuzakKur, EPOK } from '../host/cfg.js';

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

// Her testte ayri realm: tuzaklar gercek Date/crypto'yu degistirir, node'un kendi global'ine dokunulmaz.
function realmOrtam() {
  const r = runInNewContext('({ Math, Date, crypto: { getRandomValues() { throw new Error("gercek"); }, randomUUID() { return "gercek"; } } })');
  return { Math: r.Math, Date: r.Date, crypto: r.crypto, performance: { now: () => 456 } };
}

test('tuzaklar Math.random, Date.now ve performance.now degistirir', () => {
  const ortam = realmOrtam();
  const durum = tuzakKur(ortam, 42, 24);
  durum.kare = 48;
  assert.equal(ortam.Date.now(), EPOK + 2000);
  assert.equal(ortam.performance.now(), 2000);
  const a = ortam.Math.random();
  const ortam2 = realmOrtam();
  tuzakKur(ortam2, 42, 24);
  assert.equal(ortam2.Math.random(), a, 'tohumlu ve tekrarlanabilir');
});

test('Date: argumansiz new Date() ve Date() kare saatini verir; argumanli Date dokunulmaz', () => {
  const ortam = realmOrtam();
  const durum = tuzakKur(ortam, 42, 24);
  durum.kare = 24;
  assert.equal(EPOK, Date.UTC(2026, 0, 1));
  const d = new ortam.Date();
  assert.equal(d.getTime(), EPOK + 1000);
  assert.equal(d.toISOString(), '2026-01-01T00:00:01.000Z');
  assert.ok(d instanceof ortam.Date);
  assert.equal(ortam.Date(), new ortam.Date(EPOK + 1000).toString());
  assert.equal(new ortam.Date(0).getTime(), 0);
  assert.equal(new ortam.Date(2020, 1, 2).getFullYear(), 2020);
  assert.equal(ortam.Date.UTC(2026, 0, 1), EPOK);
  assert.equal(ortam.Date.parse('2026-01-01T00:00:00Z'), EPOK);
  assert.equal(new (d.constructor)().getTime(), EPOK + 1000, 'constructor uzerinden gercek saate kacilmaz');
  durum.kare = 48;
  assert.equal(new ortam.Date().getTime(), EPOK + 2000);
});

test('crypto.getRandomValues ve randomUUID tohumlu, tekrarlanabilir', () => {
  const a = realmOrtam();
  tuzakKur(a, 7, 24);
  const b = realmOrtam();
  tuzakKur(b, 7, 24);
  const c = realmOrtam();
  tuzakKur(c, 8, 24);
  const dizi = new Uint8Array(16);
  assert.equal(a.crypto.getRandomValues(dizi), dizi);
  assert.deepEqual([...dizi], [...b.crypto.getRandomValues(new Uint8Array(16))]);
  assert.notDeepEqual([...dizi], [...c.crypto.getRandomValues(new Uint8Array(16))]);
  assert.ok(dizi.some((x) => x !== 0));
  const u32 = a.crypto.getRandomValues(new Uint32Array(4));
  assert.ok([...u32].some((x) => x > 0xffff), '32 bit dizi tum genisligi doldurur');
  const ua = a.crypto.randomUUID();
  assert.match(ua, /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
  assert.equal(ua, (b.crypto.getRandomValues(new Uint32Array(4)), b.crypto.randomUUID()));
  assert.throws(() => a.crypto.getRandomValues(new Float32Array(2)), /tamsayi/);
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

test('ssaaOlcegi: 2x super ornekleme, en buyuk doku sinirinda 1x', async () => {
  const { ssaaOlcegi, MAKS_DOKU } = await import('../host/cfg.js');
  assert.equal(ssaaOlcegi(640, 360), 2);
  assert.equal(ssaaOlcegi(3840, 2160), 2);
  assert.equal(ssaaOlcegi(MAKS_DOKU / 2 + 1, 100), 1);
  assert.equal(ssaaOlcegi(100, MAKS_DOKU), 1);
});
