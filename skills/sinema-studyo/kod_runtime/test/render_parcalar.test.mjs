// Faz 2 ve 3 gercek render dumanlari (FF_KOD_TESTS=1): her parca icin tmp klasorde --verify ve 0/orta/son kare.
import { test } from 'node:test';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { dumanAtla, modulDumani, duman } from './_duman.mjs';
import { modulUrl } from '../araclar/html_kur.mjs';

const KOK = join(dirname(fileURLToPath(import.meta.url)), '..');
const atla = dumanAtla();

test('post: isik + bloom + DOF dumani', { skip: atla }, () => {
  modulDumani(join(KOK, 'test', 'sahneler', 'post_dumani.mjs'));
});

const ATMOSFERLER = ['sis', 'kar_firtinasi', 'orman_isigi', 'sualti', 'gece_okyanus', 'bulut_ustu', 'col_tozu', 'gece_sehir', 'uzay'];
for (const ad of ATMOSFERLER) {
  test(`atmosfer ${ad} dumani`, { skip: atla }, () => {
    duman({ mod: 'serbest', modul_url: modulUrl(join(KOK, 'test', 'sahneler', 'atmosfer_dumani.mjs')), set: { atmosfer: ad } });
  });
}

const DONUSUMLER = ['akan_malzeme', 'parcaciga_dagilma', 'patlama_toplanma', 'nokta_bulutu'];
for (const ad of DONUSUMLER) {
  test(`donusum ${ad} dumani`, { skip: atla }, () => {
    duman({ mod: 'serbest', modul_url: modulUrl(join(KOK, 'test', 'sahneler', 'donusum_dumani.mjs')), set: { donusum: ad } });
  });
}
