// Gorev 2.4: kamera hareketleri, lens -> FOV, el kamerasi belirlenimi, sozluk Blender kokleriyle ayni.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import * as THREE from 'three/webgpu';
import { HAREKETLER, fovDerece, kameraTarifi, poz, yol } from '../kamera/kamera.js';
import { gurultuKur } from '../cekirdek/gurultu.js';
import { denetle } from '../denetim/statik.mjs';

const KOK = join(dirname(fileURLToPath(import.meta.url)), '..');
const katalog = JSON.parse(readFileSync(join(KOK, 'katalog.json'), 'utf8'));
const sozluk = JSON.parse(readFileSync(join(KOK, 'kamera', 'sozluk.json'), 'utf8'));
const G = gurultuKur(42);
const H = [0, 1, 0];
const uzaklik = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);

test('hareket listesi katalogla ayni', () => {
  assert.deepEqual([...HAREKETLER].sort(), Object.keys(katalog.kamera).sort());
});

test('lens 50 mm -> dikey FOV yaklasik 26.99 derece', () => {
  assert.ok(Math.abs(fovDerece(50) - 26.99) < 0.01);
  assert.ok(fovDerece(24) > fovDerece(85));
});

test('push_in: t=0 baslangic, t=sure bitis mesafesi', () => {
  const k = kameraTarifi({ hareket: 'push_in', baslangic_mesafe: 8, bitis_mesafe: 5, yukselme_derece: 0 });
  assert.ok(Math.abs(uzaklik(poz(k, H, 0, 4, G).konum, H) - 8) < 1e-9);
  assert.ok(Math.abs(uzaklik(poz(k, H, 4, 4, G).konum, H) - 5) < 1e-9);
  const orta = uzaklik(poz(k, H, 2, 4, G).konum, H);
  assert.ok(orta < 8 && orta > 5);
});

test('dolly_out mesafe her zaman buyur (ters verilse bile)', () => {
  const k = kameraTarifi({ hareket: 'dolly_out', baslangic_mesafe: 8, bitis_mesafe: 5 });
  assert.ok(uzaklik(poz(k, H, 4, 4, G).konum, H) > uzaklik(poz(k, H, 0, 4, G).konum, H));
});

test('el_kamerasi: ayni t ayni ofset, farkli t farkli', () => {
  const k = kameraTarifi({ hareket: 'el_kamerasi', salinim: 0.35 });
  assert.deepEqual(poz(k, H, 1.3, 4, G), poz(k, H, 1.3, 4, G));
  assert.notDeepEqual(poz(k, H, 1.3, 4, G).konum, poz(k, H, 1.4, 4, G).konum);
  const sabit = kameraTarifi({ hareket: 'sabit' });
  assert.deepEqual(poz(sabit, H, 0, 4, G).konum, poz(sabit, H, 3, 4, G).konum);
});

test('orbit acisi degisir, mesafe sabit kalir', () => {
  const k = kameraTarifi({ hareket: 'orbit', baslangic_mesafe: 6, bitis_mesafe: 6 });
  const a = poz(k, H, 0, 4, G).konum, b = poz(k, H, 4, 4, G).konum;
  assert.ok(Math.abs(uzaklik(a, H) - uzaklik(b, H)) < 1e-9);
  assert.ok(uzaklik(a, b) > 1);
});

test('rack_focus odak baslangictan bitise gecer', () => {
  const k = kameraTarifi({ hareket: 'rack_focus', rack_focus: { odak_baslangic_m: 2, odak_bitis_m: 7 } });
  assert.equal(poz(k, H, 0, 4, G).odak_m, 2);
  assert.equal(poz(k, H, 4, 4, G).odak_m, 7);
});

test('yol().uygula kamerayi yerlestirir ve FOV ayarlar; dof acikken post.dof odak alir', () => {
  const odaklar = [];
  const post = { dof: () => ({ odak: (m) => odaklar.push(m) }) };
  const y = yol({ hareket: 'rack_focus', lens_mm: 35, rack_focus: { odak_baslangic_m: 2, odak_bitis_m: 7 } }, H, { gurultu: G, post });
  const cam = new THREE.PerspectiveCamera(40, 16 / 9, 0.1, 100);
  y.uygula(cam, 2, 4);
  assert.ok(Math.abs(cam.fov - fovDerece(35)) < 1e-9);
  assert.equal(odaklar.length, 1);
  assert.ok(odaklar[0] > 2 && odaklar[0] < 7);
});

test('sozluk: her hareketin TR ve EN adi var, Blender kokleri kapsanir', () => {
  for (const h of HAREKETLER) assert.ok(sozluk.hareketler[h]?.tr && sozluk.hareketler[h]?.en, h);
  const kokler = Object.values(sozluk.hareketler).flatMap((x) => x.blender_kokleri);
  for (const s of ['push', 'dolly in', 'orbit', 'pull']) assert.ok(kokler.includes(s), s);
});

test('kamera.js LOOK=0 ve zamanlayici temiz', () => {
  const r = denetle(readFileSync(join(KOK, 'kamera', 'kamera.js'), 'utf8'), 'serbest', { kutuphane: true });
  assert.deepEqual(r.ihlaller, []);
});
