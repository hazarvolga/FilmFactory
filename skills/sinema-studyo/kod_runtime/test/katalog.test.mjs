// Gorev 1B.4: parca katalogu kimlikleri S4 ile birebir; her kimligin Faz 2/3 dosyasi var.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, existsSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const KOK = join(dirname(fileURLToPath(import.meta.url)), '..');
const katalog = JSON.parse(readFileSync(join(KOK, 'katalog.json'), 'utf8'));
import { VARSAYILAN as DAGILMA_VARSAYILAN } from '../donusum/parcaciga_dagilma.js';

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

// w-py sozlesmesi: sinirlar scripts/_kod_tarif.py _SINIR ile birebir; rack_focus yalniz iki odak alani tasir.
const PY_SINIR = {
  'atmosfer.yogunluk': [0, 1], 'atmosfer.ruzgar': [-5, 5], 'ozne.olcek': [0.01, 100], 'ozne.konum': [-1000, 1000],
  'donusum.baslangic_s': [0, 60], 'donusum.bitis_s': [0, 60], 'donusum.parca_sayisi': [100, 200000],
  'donusum.gecikme_payi': [0.2, 0.9],
  'kamera.odak_baslangic_m': [0.05, 1000], 'kamera.odak_bitis_m': [0.05, 1000],
  'kamera_ortak.lens_mm': [12, 200], 'kamera_ortak.baslangic_mesafe': [0.1, 1000], 'kamera_ortak.bitis_mesafe': [0.1, 1000],
  'kamera_ortak.yukselme_derece': [-89, 89], 'kamera_ortak.salinim': [0, 1], 'kamera_ortak.f_stop': [1.2, 22],
  'kamera_ortak.odak_m': [0.05, 1000],
};

test('parametre sinirlari _kod_tarif.py dogrulayicisiyla ayni', () => {
  for (const grup of ['atmosfer', 'donusum', 'ozne', 'kamera']) {
    for (const [id, girdi] of Object.entries(katalog[grup])) {
      for (const [ad, p] of Object.entries(girdi.parametreler)) {
        const s = PY_SINIR[`${grup}.${ad}`];
        assert.ok(s || p.tur === 'secim', `${grup}.${id}.${ad} Python dogrulayicisinda yok`);
        if (s) assert.deepEqual([p.min, p.max], s, `${grup}.${id}.${ad}`);
      }
    }
  }
  for (const [ad, p] of Object.entries(katalog.kamera_ortak)) assert.deepEqual([p.min, p.max], PY_SINIR[`kamera_ortak.${ad}`], ad);
  assert.deepEqual(Object.keys(katalog.kamera.rack_focus.parametreler).sort(), ['odak_baslangic_m', 'odak_bitis_m']);
});

const dosyaYolu = {
  atmosfer: (id) => `atmosfer/${id}.js`,
  donusum: (id) => `donusum/${id}.js`,
  ozne: (id) => `ozne/${id}.js`,
  stil: (id) => `stiller/${id}/paket.json`,
};

for (const [grup, yol] of Object.entries(dosyaYolu)) {
  test(`her ${grup} kimligi icin parca dosyasi var`, () => {
    for (const id of S4[grup].filter((x) => x !== 'yok')) {
      assert.ok(existsSync(join(KOK, yol(id))), `${yol(id)} yok`);
    }
  });
}

test('her kamera hareketi kamera.js icinde tanimli', async () => {
  const { HAREKETLER } = await import('../kamera/kamera.js');
  assert.deepEqual([...HAREKETLER].sort(), [...S4.kamera].sort());
});

test('parcaciga dagilma gecikme_payi katalog varsayilani calisma zamaniyla ayni', () => {
  const p = katalog.donusum.parcaciga_dagilma.parametreler.gecikme_payi;
  assert.equal(p.tur, 'sayi');
  assert.equal(p.varsayilan, DAGILMA_VARSAYILAN.gecikme_payi);
});
