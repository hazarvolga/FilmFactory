// Gorev 1B.4: parca katalogu kimlikleri S4 ile birebir; her kimligin Faz 2/3 dosyasi var.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, existsSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const KOK = join(dirname(fileURLToPath(import.meta.url)), '..');
const katalog = JSON.parse(readFileSync(join(KOK, 'katalog.json'), 'utf8'));

const S4 = {
  atmosfer: ['sis', 'kar_firtinasi', 'orman_isigi', 'sualti', 'gece_okyanus', 'bulut_ustu', 'col_tozu', 'gece_sehir', 'uzay', 'yok'],
  donusum: ['akan_malzeme', 'parcaciga_dagilma', 'patlama_toplanma', 'nokta_bulutu', 'yok'],
  kamera: ['sabit', 'orbit', 'dolly_in', 'dolly_out', 'push_in', 'crane', 'fly_through', 'takip', 'rack_focus', 'el_kamerasi'],
  ozne: ['heykel', 'kup_izgara', 'karahindiba', 'arazi', 'kedi_siluet'],
  stil: ['manga', 'hologram'],
};

test('katalog kimlik kumesi S4 ile birebir', () => {
  assert.equal(katalog.surum, 1);
  for (const [grup, kimlikler] of Object.entries(S4)) {
    assert.deepEqual(Object.keys(katalog[grup]).sort(), [...kimlikler].sort(), grup);
  }
  assert.deepEqual(katalog.rendererler.sort(), ['webgl', 'webgpu', 'webgpu-forcewebgl']);
  assert.equal(katalog.renderer_varsayilan, 'webgpu-forcewebgl');
});

test('her kimligin ad_tr ve parametre semasi var', () => {
  for (const grup of Object.keys(S4)) {
    for (const [id, girdi] of Object.entries(katalog[grup])) {
      assert.ok(girdi.ad_tr && typeof girdi.ad_tr === 'string', `${grup}.${id}`);
      for (const [ad, p] of Object.entries(girdi.parametreler)) {
        assert.ok(['sayi', 'tamsayi', 'vektor3', 'secim'].includes(p.tur), `${grup}.${id}.${ad}`);
        if (p.tur === 'secim') assert.ok(p.secenekler.includes(p.varsayilan));
        else if (p.tur !== 'vektor3') assert.ok(p.min <= p.varsayilan && p.varsayilan <= p.max, `${grup}.${id}.${ad}`);
      }
    }
  }
});

const dosyaYolu = {
  atmosfer: (id) => `atmosfer/${id}.js`,
  donusum: (id) => `donusum/${id}.js`,
  ozne: (id) => `ozne/${id}.js`,
  stil: (id) => `stiller/${id}/paket.json`,
};

test('her kimlik icin parca dosyasi var', { todo: 'Faz 2 sonunda yesil' }, () => {
  for (const [grup, yol] of Object.entries(dosyaYolu)) {
    for (const id of S4[grup].filter((x) => x !== 'yok')) {
      assert.ok(existsSync(join(KOK, yol(id))), `${yol(id)} yok`);
    }
  }
});

test('her kamera hareketi kamera.js icinde tanimli', { todo: 'Faz 2 sonunda yesil' }, async () => {
  const { HAREKETLER } = await import('../kamera/kamera.js');
  assert.deepEqual([...HAREKETLER].sort(), [...S4.kamera].sort());
});
